# -*- coding: utf-8 -*-
"""先生用：映像の置き場（video-clips/library/）を点検して，ノートブックが読む一覧 catalog.json を作る．

新しい映像を足すとき：
  1. <競技>/<映像の名前>/ のフォルダを作り，映像（.mp4 を 1 本）を入れる．名前は半角の英数字と _ - だけ（例：badminton/aeo2025_g2r05/）
  2. python update_library.py を実行する．clip.json がなければひな形を作るので，title と source（と，あれば court）を書いて，もう一度実行する
     （サムネイル，AI の追跡結果，catalog.json を作る．映像に問題があれば知らせる）
  3. _check/ の画像で，黄色のコートの線が本物の線に重なっているか確かめてから，git add / commit / push
clip.json に書くこと：
  title（必須）     ドロップダウンに出す名前（例："全英オープン 2025 決勝 第 2 ゲーム ラリー 5"）
  source（必須）    出典（大会，映像の出どころ，何分何秒から何秒間）
  source_url        出典の URL
  court             コートの外側の線の四隅（ピクセル）[[x, y] × 4]．奥の左，奥の右，手前の右，手前の左（順がちがっても並べなおす）
                    court_picker.html をブラウザで開くと，映像の上をクリックして作れる
  court_size        コートの大きさ [横, 縦]（m）．書かなければ競技の大きさ（sports_clips.SPORTS）
  players_per_side  片側の選手の数（シングルス 1，ダブルス 2．書かなければ 1）
  lessons           この映像を使う回（例：["L1", "L3"]．書かなければ全部の回）
  settings          回ごとの設定（例：{"L2": {"imgsz": 1280}}．ノートブックは clip.settings で読む）
  match             同じ試合のラリーをまとめる名前（例："tennis_usopen2024_f"）．同じ match の映像を，宿題でくらべる（sc.choose_match）
  match_title       その試合の名前（ドロップダウンに出す．例："全米オープン 2024 男子シングルス決勝"）．同じ match の映像には同じ名前を書く
  rally             その試合の中のラリーの名前（"A"，"B"，"C" など）．match を書いたときは必須
  note              先生用のメモ（ノートブックには出ない）
映像のきまり：1 つのカメラの場面だけ（切りかわりなし），60 秒まで，H.264．コートを使う回の映像は，カメラが動かないもの．
使い方: python update_library.py [--force] [--no-track] [--only 名前]
  --force     サムネイルと AI の追跡結果を作りなおす（映像を入れかえたときは自動で作りなおす）
  --no-track  AI の追跡（YOLO11n + ByteTrack．GPU があると速い）をしない
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from sports_clips import SPORTS, court_lines  # noqa: E402

KEYS = {"title", "source", "source_url", "court", "court_size", "players_per_side", "lessons", "settings", "note",
        "match", "match_title", "rally"}
TEMPLATE = {"title": "", "source": "", "source_url": "", "court": None, "note": ""}
MOTION_OK, MOTION_MAX = 10, 25          # カメラの動き（コートの四隅が何ピクセル動くか）：これより大きいと注意／コートは使わない
MAX_SECONDS = 60
AI = dict(model="yolo11n.pt", tracker="bytetrack.yaml", imgsz=640)   # L1 課題 3 と同じ AI
CHECK = os.path.join(HERE, "_check")


def video_info(path):
    cap = cv2.VideoCapture(path)
    fps, frames = cap.get(cv2.CAP_PROP_FPS), int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    size = [int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))]
    cap.release()
    return fps, frames, size


def probe(path):
    """ffprobe で映像の形式（なければ None）"""
    if not shutil.which("ffprobe"):
        return None
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=codec_name,pix_fmt",
                          "-of", "json", path], capture_output=True, text=True)
    s = json.loads(out.stdout or "{}").get("streams") or [{}]
    return s[0]


def frames_of(path, idx):
    cap, out = cv2.VideoCapture(path), []
    for k in idx:
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(k))
        ok, img = cap.read()
        if ok:
            out.append((int(k), img))
    cap.release()
    return out


def cuts(path):
    """映像が切りかわったように見えるフレーム（となりのフレームとの差が大きいところ）"""
    cap, prev, found, k = cv2.VideoCapture(path), None, [], 0
    while True:
        ok, img = cap.read()
        if not ok:
            break
        g = cv2.resize(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), (160, 90))
        h = cv2.calcHist([g], [0], None, [32], [0, 256]).ravel()
        h /= h.sum()
        if prev is not None and (np.abs(g.astype(np.float32) - prev[0]).mean() > 25 or np.abs(h - prev[1]).sum() > 0.5):
            found.append(k)
        prev, k = (g.astype(np.float32), h), k + 1
    cap.release()
    return found


def order_corners(pts):
    """四隅を 奥の左，奥の右，手前の右，手前の左 の順にする（画面の上のほうが奥）"""
    p = sorted((list(map(float, q)) for q in pts), key=lambda q: q[1])
    far, near = sorted(p[:2]), sorted(p[2:])
    return [far[0], far[1], near[1], near[0]]


def camera_motion(path, corners, frames):
    """1 フレーム目からのカメラの動き：コートのまわりの特徴点で画面どうしの対応を取り，四隅が何ピクセル動くか（いちばん大きい値）"""
    c = np.float32(corners)
    shots = frames_of(path, np.linspace(0, frames - 1, 10).astype(int))
    grays = [(k, cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)) for k, img in shots]
    mask = np.zeros(grays[0][1].shape, np.uint8)
    cen = c.mean(0)
    cv2.fillConvexPoly(mask, np.int32(cen + (c - cen) * 1.25), 255)
    orb = cv2.ORB_create(3000)
    k0, d0 = orb.detectAndCompute(grays[0][1], mask)
    worst = 0.0
    for _, g in grays[1:]:
        k1, d1 = orb.detectAndCompute(g, mask)
        m = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True).match(d0, d1) if d0 is not None and d1 is not None else []
        if len(m) < 30:
            return float("inf")
        Hm, inl = cv2.findHomography(np.float32([k0[x.queryIdx].pt for x in m]), np.float32([k1[x.trainIdx].pt for x in m]),
                                     cv2.RANSAC, 3.0)
        if Hm is None or inl.sum() < 30:
            return float("inf")
        moved = cv2.perspectiveTransform(c.reshape(-1, 1, 2), Hm).reshape(-1, 2)
        worst = max(worst, float(np.abs(moved - c).max()))
    return worst


def draw_check(path, corners, sport, size, frames, out):
    """最初・まん中・最後のフレームに，四隅から引いたコートの線（黄色）を重ねた確認用の画像"""
    W, L = size
    H = cv2.getPerspectiveTransform(np.float32([[0, 0], [W, 0], [W, L], [0, L]]), np.float32(corners))
    tiles = []
    for k, img in frames_of(path, [0, frames // 2, frames - 1]):
        for a, b, net in court_lines(sport, size):
            p, q = cv2.perspectiveTransform(np.float32([[a], [b]]), H).reshape(-1, 2)
            cv2.line(img, tuple(int(round(v)) for v in p), tuple(int(round(v)) for v in q), (0, 212, 255), 3 if net else 2, cv2.LINE_AA)
        for i, (x, y) in enumerate(corners):
            cv2.circle(img, (int(round(x)), int(round(y))), 7, (0, 0, 255), -1)
            cv2.putText(img, str(i + 1), (int(x) + 9, int(y) - 9), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 0, 255), 2)
        cv2.putText(img, f"frame {k}", (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 0, 255), 3)
        tiles.append(cv2.resize(img, (960, int(960 * img.shape[0] / img.shape[1]))))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    cv2.imwrite(out, np.vstack(tiles), [cv2.IMWRITE_JPEG_QUALITY, 85])


def make_thumb(path, frames, out):
    (_, img), = frames_of(path, [frames // 3])
    img = cv2.resize(img, (480, int(480 * img.shape[0] / img.shape[1])), interpolation=cv2.INTER_AREA)
    cv2.imwrite(out, img, [cv2.IMWRITE_JPEG_QUALITY, 85])


def run_ai(path, out):
    """AI（YOLO11n で人を見つけ，ByteTrack で追いかける）を全部のフレームに走らせ，人の枠と ID を保存する"""
    import ultralytics
    from ultralytics import YOLO
    here, cache = os.getcwd(), os.path.join(os.path.expanduser("~"), ".cache", "sports_library")
    os.makedirs(cache, exist_ok=True)
    os.chdir(cache)                                  # 重みのファイルは，リポジトリの外（キャッシュ）にダウンロードする
    try:
        model = YOLO(AI["model"])
    finally:
        os.chdir(here)
    cap, boxes, t0 = cv2.VideoCapture(path), [], time.time()
    while True:
        ok, img = cap.read()
        if not ok:
            break
        r = model.track(img, persist=True, tracker=AI["tracker"], classes=[0], imgsz=AI["imgsz"], verbose=False)[0]
        b = r.boxes
        ids = b.id.int().tolist() if b.id is not None else [-1] * len(b)
        boxes.append([[ids[j]] + [round(float(v), 1) for v in b.xyxy[j].tolist()] + [round(float(b.conf[j]), 3)] for j in range(len(b))])
    cap.release()
    fps, frames, size = video_info(path)
    data = dict(model="YOLO11n（人を見つける）", tracker="ByteTrack（追いかける）", imgsz=AI["imgsz"], ultralytics=ultralytics.__version__,
                fps=round(fps, 5), size=size, frames=len(boxes),
                columns=["ID（-1 は ID がまだない）", "x1", "y1", "x2", "y2", "点数"], boxes=boxes)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    return time.time() - t0


def newer(a, b):
    """a がないか，b より古い"""
    return not os.path.exists(a) or os.path.getmtime(a) < os.path.getmtime(b)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--no-track", action="store_true")
    ap.add_argument("--only")
    args = ap.parse_args()
    order = list(SPORTS) + sorted(d for d in os.listdir(HERE) if os.path.isdir(os.path.join(HERE, d)) and d not in SPORTS
                                  and not d.startswith(("_", ".")))
    entries, notes, ids = [], [], {}
    for sport in order:
        sdir = os.path.join(HERE, sport)
        if not os.path.isdir(sdir):
            continue
        for cid in sorted(os.listdir(sdir)):
            folder = os.path.join(sdir, cid)
            if not os.path.isdir(folder) or cid.startswith(("_", ".")):
                continue
            say = lambda text, cid=cid: notes.append(f"{sport}/{cid}: {text}")
            if not re.fullmatch(r"[A-Za-z0-9_-]+", cid):
                say("フォルダの名前は半角の英数字と _ - だけにしよう（URL に使うため）．とばしました")
                continue
            if cid in ids:
                say(f"同じ名前のフォルダが {ids[cid]}/ にもあります．名前を変えよう．とばしました")
                continue
            ids[cid] = sport
            mp4 = sorted(f for f in os.listdir(folder) if f.lower().endswith(".mp4"))
            if len(mp4) != 1:
                say(f"映像（.mp4）は 1 本だけ入れよう（いま {len(mp4)} 本）．とばしました")
                continue
            video = os.path.join(folder, mp4[0])
            cfg_path = os.path.join(folder, "clip.json")
            if not os.path.exists(cfg_path):
                with open(cfg_path, "w", encoding="utf-8") as f:
                    json.dump(TEMPLATE, f, ensure_ascii=False, indent=2)
                say("clip.json のひな形を作りました．title と source を書いて，もう一度実行しよう．とばしました")
                continue
            cfg = json.load(open(cfg_path, encoding="utf-8"))
            if not str(cfg.get("title", "")).strip() or not str(cfg.get("source", "")).strip():
                say("clip.json に title と source（出典）を書こう．とばしました")
                continue
            for k in sorted(set(cfg) - KEYS):
                say(f"clip.json の {k!r} は使われません（書きまちがい？）")
            if sport not in SPORTS and not cfg.get("court_size") and cfg.get("court"):
                say(f"競技 {sport} のコートの大きさがわからないので，clip.json に court_size を書こう")
            fps, frames, size = video_info(video)
            if not fps or not frames:
                say("映像を読めません．とばしました")
                continue
            seconds = frames / fps
            pr = probe(video)
            if pr is not None and (pr.get("codec_name") != "h264" or pr.get("pix_fmt") != "yuv420p"):
                say(f"映像の形式が {pr.get('codec_name')} / {pr.get('pix_fmt')} です．ブラウザで再生できるように H.264 にしよう："
                    f"ffmpeg -i in.mp4 -c:v libx264 -pix_fmt yuv420p -crf 20 out.mp4")
            if seconds > MAX_SECONDS:
                say(f"映像が {seconds:.0f} 秒あります（{MAX_SECONDS} 秒までにしよう）")
            cut = cuts(video)
            if cut:
                say("映像が切りかわっているようです（" + "，".join(f"{k / fps:.1f} 秒目" for k in cut[:5]) +
                    "）．1 つのカメラの場面だけに切ろう（例：ffmpeg -i in.mp4 -t 秒 -c:v libx264 -crf 18 out.mp4）")
            court, motion, has_court = None, None, False
            csize = cfg.get("court_size") or list(SPORTS.get(sport, {}).get("size", [0, 0]))
            if cfg.get("court"):
                pts = cfg["court"]
                if len(pts) != 4 or any(len(p) != 2 for p in pts):
                    say("court は [[x, y], [x, y], [x, y], [x, y]] の形で書こう（コートは使いません）")
                else:
                    court = order_corners(pts)
                    if court != [list(map(float, p)) for p in pts]:
                        say("court の四隅を 奥の左，奥の右，手前の右，手前の左 の順に並べなおしました")
                    off = [p for p in court if not (-0.25 * size[0] <= p[0] <= 1.25 * size[0] and -0.25 * size[1] <= p[1] <= 1.25 * size[1])]
                    if off:
                        say(f"court の点 {off} が画面から遠くはなれています．確かめよう")
                    motion = camera_motion(video, court, frames)
                    if motion > MOTION_MAX:
                        say(f"カメラが動いています（四隅が最大 {motion:.0f} ピクセル動く）．この映像ではコートの四隅を使いません")
                    else:
                        has_court = True
                        if motion > MOTION_OK:
                            say(f"カメラが少し動きます（四隅が最大 {motion:.0f} ピクセル）．コートの上の位置の精度が少し下がります")
                    draw_check(video, court, sport, csize, frames, os.path.join(CHECK, f"{cid}.jpg"))
            thumb = os.path.join(folder, "thumb.jpg")
            if args.force or newer(thumb, video):
                make_thumb(video, frames, thumb)
            tracks = os.path.join(folder, "ai_tracks.json")
            if not args.no_track and (args.only in (None, cid)) and (args.force or newer(tracks, video)):
                try:
                    t = run_ai(video, tracks)
                    print(f"  {sport}/{cid}: AI の追跡 {frames} フレーム（{t:.0f} 秒）")
                except ImportError:
                    say("ultralytics がないので AI の追跡結果を作れませんでした（pip install ultralytics）")
            if os.path.exists(tracks) and json.load(open(tracks, encoding="utf-8"))["frames"] != frames:
                say("AI の追跡結果のフレームの数が映像とちがいます．--force で作りなおそう")
            files = dict(video=mp4[0], thumb="thumb.jpg", ai_tracks="ai_tracks.json" if os.path.exists(tracks) else None)
            entries.append(dict(
                id=cid, sport=sport, folder=f"{sport}/{cid}", title=cfg["title"].strip(), source=cfg["source"].strip(),
                source_url=cfg.get("source_url") or "", **files,
                bytes={k: os.path.getsize(os.path.join(folder, v)) for k, v in files.items() if v},
                fps=round(fps, 5), frames=frames, size=size, seconds=round(seconds, 2),
                court=[[round(x, 1), round(y, 1)] for x, y in court] if has_court else None, court_size=csize,
                camera_motion_px=None if motion is None else (round(motion, 1) if motion != float("inf") else "不明"),
                players_per_side=int(cfg.get("players_per_side", 1)), lessons=cfg.get("lessons"), settings=cfg.get("settings") or {},
                **({"match": str(cfg["match"]), "match_title": str(cfg.get("match_title") or cfg["match"]), "rally": str(cfg.get("rally") or "")}
                   if cfg.get("match") else {}),
                has=dict(court=has_court, ai_tracks=files["ai_tracks"] is not None, singles=int(cfg.get("players_per_side", 1)) == 1)))
            if cfg.get("match") and not str(cfg.get("rally") or "").strip():
                say("match を書いたときは，rally（そのラリーの名前．A，B，C など）も書こう")
    groups = {}
    for e in entries:                                   # 同じ試合のラリー：競技と試合の名前がそろっているか，ラリーの名前が重ならないか
        if e.get("match"):
            groups.setdefault(e["match"], []).append(e)
    for m, es in sorted(groups.items()):
        if len({e["sport"] for e in es}) > 1 or len({e["match_title"] for e in es}) > 1:
            notes.append(f"match {m}: 競技か match_title がそろっていません（" + "，".join(e["folder"] for e in es) + "）")
        names = [e["rally"] for e in es]
        if len(set(names)) != len(names):
            notes.append(f"match {m}: 同じ rally の名前があります（{names}）")
        if len(es) < 2:
            notes.append(f"match {m}: ラリーが 1 本だけです（宿題でくらべるには 2 本以上いる）")
    cat = dict(about="先生のスクリプト update_library.py が作る映像の一覧．手で書きかえない．",
               updated=time.strftime("%Y-%m-%d"), sports={k: dict(name=v["name"], size=list(v["size"])) for k, v in SPORTS.items()},
               clips=entries)
    with open(os.path.join(HERE, "catalog.json"), "w", encoding="utf-8") as f:
        json.dump(cat, f, ensure_ascii=False, indent=1)
    print(f"catalog.json：{len(entries)} 本" + (f"（同じ試合のラリーのまとまり {len(groups)} つ：" +
                                               "，".join(f"{m} {len(es)} 本" for m, es in sorted(groups.items())) + "）" if groups else ""))
    for e in entries:
        flags = " ".join(k for k, v in e["has"].items() if v)
        print(f"  {e['folder']:32s} {e['seconds']:5.1f} 秒 {e['fps']:6.2f} fps {e['size'][0]}×{e['size'][1]}  [{flags}]  {e['title']}")
    if notes:
        print("知らせ：", *notes, sep="\n  ")
    if any(e["court"] for e in entries):
        print(f"コートの線の確認用の画像：{CHECK}/")


if __name__ == "__main__":
    main()
