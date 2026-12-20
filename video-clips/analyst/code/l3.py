# -*- coding: utf-8 -*-
"""L3「スポーツアナリストの仕事」（先生が用意したコード）．

- Mission 1〜3：バドミントンの 1 ラリー（BFMD）．AI の出力は本物（YOLO11n + ByteTrack，TrackNet）で，まちがいも本物．
  正解データは BFMD の人の注釈（選手の枠，打った瞬間）と，シャトルの確認ずみのフレーム（truth.json の notes を見る）．
- Mission 4〜5：テニスのサーブの素振り（ASPset-510，CC0 1.0）．3 台のカメラで同時に撮ってあり，3D の関節の正解データがある．
  AI の出力は本物（YOLO11m-pose と HMR 2.0，どちらも既定の設定）．人体 Mesh は MHR（Meta，Apache License 2.0）を作りかえたもの．
- 生徒が直した結果は，部品（HTML）から Python に届き，WORK に入る（l3_work.json にも保存するので，セルを実行し直しても残る）．
- 合格の線（LINE）は，素材で実際に測って決めた値（先生用の L3_設計書.md を見る）．"""
import base64
import glob
import html as _html
import json
import math
import os
import uuid

import numpy as np
from IPython.display import HTML, display

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BAD = os.path.join(ROOT, "badminton")
FORM = os.path.join(ROOT, "form")
WORK_FILE = "l3_work.json"

R = {}                            # rally.json
AI_T = {}                         # ai_tracks.json
AI_S = {}                         # ai_shuttle.json
TRUTH = {}                        # truth.json（検査だけが使う）
AI_F = {}                         # ai_form.json（AI が出した，打つ瞬間の姿勢．関節だけ．なければ空）
F = {}                            # form.json
RIG = {}                          # rig（numpy）
WORK = {}                         # 生徒が直した結果

COLOR = {"A": "#D1495B", "B": "#2E6FBB"}
GREEN, RED, GREY = "#1B7F4B", "#B3261E", "#5F6368"
FONT = "font-family:Inter,'Hiragino Sans','Hiragino Kaku Gothic ProN','Noto Sans JP','Yu Gothic UI','Yu Gothic',Meiryo,system-ui,sans-serif"
BOLT = 12.4                       # ボルトの最高速度（m/秒，2009 年の 100 m 世界記録のとき）

# 合格の線（素材で測って決めた値．出どころは work/badminton_report.md，work/form_report.md）
LINE = dict(
    err_m=1.0,            # AI の位置が正解から何 m 以上ずれたら「まちがい」と数えるか
    rule_extra=3,         # M2-1：まちがいでないのに「あやしい」とした数の上限（MAX_SPEED 8〜68 m/秒で合格．work/badminton_calib.json）
    track_dist=0.15,      # M2-3：移動距離の誤差（割合）．「AI の枠が正しければ使い，ちがえば自分でかく」生徒は選手 B で 4〜12%，2 人で 1 つの枠を 1 フレーム残すと 20%
    track_mean=0.5,       # M2-3：位置の誤差の平均（m）．ていねいな生徒 0.2 m 前後
    track_max=3.5,        # M2-3：位置の誤差の最大（m）．選手 B の足が選手 A にかくれるフレーム（156，159）は AI の枠が短く 2.4 m．2 人で 1 つの枠を残すと 4.5 m 以上
    track_cover=0.97,     # M2-3：枠があるフレームの割合（97 フレームのうち 95 以上）
    shuttle_px=15,        # M3：シャトルの位置の誤差（px）
    shuttle_rate=0.8,     # M3：検査するフレームのうち，合っている割合（65 のうち 52 以上．AI そのまま 34，赤いフレームを全部直すと 56〜59）
    hit_tol=5,            # M3：打った瞬間のずれ（フレーム．BFMD の注釈は，ラケットに当たって見えるフレームより 0〜2 フレームおそい）
    hit_extra=1,          # M3：余分な印の数の上限（シャトルが床に落ちた瞬間に印をつけても合格できる）
    moment_tol=1,         # M4-1：ラケットがいちばん高い瞬間のずれ（フレーム）．となりのフレームとの高さの差は 4〜8 cm しかない
    joint_mean=0.035,     # M4-2：関節の誤差の平均（身長に対する割合）．AI そのまま 6.0%，拡大して目で置くと 1.8%
    joint_max=0.08,       # M4-2：関節 1 つの誤差の最大．AI そのまま 10.3%，目で置くと 3.4%
    mesh_mean=0.022,      # M4-4：Mesh の関節と，直した関節（M4-2）とのずれの平均．AI そのまま 2.5% 以上，「関節に合わせる」のあと 1.1〜1.9%
    mesh_max=0.09,        # M4-4：その最大（「関節に合わせる」のあと，ふつう 5% くらい，大きいときで 8%．AI の骨の長さが本人と違うため）
    two_cam1=0.035,       # M5-2：カメラ 1 の写真でのずれの平均（正解とくらべて）．1.5% の誤差で置く生徒は 2.3%
    two_cam2=0.035,       # M5-2：カメラ 2 の写真でのずれの平均．AI そのまま 37%，腰だけ直すと 4.3%，全部の丸を直すと 2.2%
    two_max=0.08,         # M5-2：カメラ 2 での，関節 1 つのずれの最大．腰だけ直すと 14%，全部の丸を直すと 5%
    big=0.05,             # M4-2，M4-4：「ずれが大きい」と名前を出す関節の線
    pose_cam=0.02,        # M5：2 つの姿勢の，カメラから見た差の上限（身長に対する割合．一番ずれた関節）
    pose_3d=0.10,         # M5：2 つの姿勢の，3D での差の下限（m．一番動いた関節．骨盤をそろえて）
)

EDIT = [("l_shoulder", "左肩", 16, 5), ("r_shoulder", "右肩", 17, 6), ("l_elbow", "左ひじ", 18, 7), ("r_elbow", "右ひじ", 19, 8),
        ("l_wrist", "左手首", 20, 9), ("r_wrist", "右手首", 21, 10), ("l_hip", "左の股関節", 1, 11), ("r_hip", "右の股関節", 2, 12),
        ("l_knee", "左ひざ", 4, 13), ("r_knee", "右ひざ", 5, 14), ("l_ankle", "左足首", 7, 15), ("r_ankle", "右足首", 8, 16)]
JOINT = {k: s for k, _, s, _ in EDIT}
JA_OF = {k: ja for k, ja, _, _ in EDIT}


# ───────────────────────────── 表示の小道具 ─────────────────────────────
PAPER = "background:#fff; color:#202124; border-radius:10px; padding:6px 14px; margin:6px 0; box-sizing:border-box"


def _box(kind, text):
    c = {"ok": ("#E6F4EA", GREEN), "ng": ("#FCE8E6", RED), "info": ("#F1F3F4", "#202124")}[kind]
    return (f'<div style="{FONT}; font-size:16px; line-height:1.7; padding:8px 14px; border-radius:8px; margin:6px 0; max-width:1000px; '
            f'background:{c[0]}; color:{c[1]}">{text}</div>')


def _say(kind, text):
    display(HTML(_box(kind, text)))


def _show(html):
    """表は白い紙の上に出す（Colab を暗いテーマにしている人も読めるように）"""
    display(HTML(f'<div style="{PAPER}; display:inline-block; max-width:100%; overflow-x:auto">{html}</div>'))


def _table(head, rows, note=""):
    th = "".join(f'<th style="text-align:left; padding:6px 14px 6px 0; color:{GREY}; font-weight:600; white-space:nowrap">{h}</th>' for h in head)
    tr = "".join("<tr>" + "".join(f'<td style="text-align:left; padding:6px 14px 6px 0; border-top:1px solid #E0E0E0">{c}</td>' for c in r) + "</tr>" for r in rows)
    return (f'<table style="{FONT}; border-collapse:collapse; font-size:16px; line-height:1.6; margin:6px 0; color:#202124"><tr>{th}</tr>{tr}</table>'
            + (f'<div style="{FONT}; font-size:15px; color:{GREY}; margin:2px 0 8px; max-width:1000px">{note}</div>' if note else ""))


def _mark(ok):
    return f'<b style="color:{GREEN}">✓</b>' if ok else f'<b style="color:{RED}">✗</b>'


def _png(fig, dpi=110):
    import io
    import matplotlib.pyplot as plt
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=dpi, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def _data_url(path):
    kind = {".mp4": "video/mp4", ".jpg": "image/jpeg", ".png": "image/png", ".bin": "application/octet-stream"}[os.path.splitext(path)[1]]
    return f"data:{kind};base64," + base64.b64encode(open(path, "rb").read()).decode()


# ───────────────────────────── 準備 ─────────────────────────────
def setup(quiet=False):
    """データを読みこみ，部品（HTML）からの結果を受けとる口を作る"""
    for name, target in (("rally.json", R), ("ai_tracks.json", AI_T), ("ai_shuttle.json", AI_S), ("truth.json", TRUTH)):
        target.clear()
        target.update(json.load(open(os.path.join(BAD, name), encoding="utf-8")))
    AI_F.clear()
    if os.path.exists(os.path.join(BAD, "ai_form.json")):
        AI_F.update(json.load(open(os.path.join(BAD, "ai_form.json"), encoding="utf-8")))
    _load_form()
    WORK.clear()
    if os.path.exists(WORK_FILE):
        try:
            WORK.update(json.load(open(WORK_FILE, encoding="utf-8")))
        except Exception:
            pass
    _register()
    _font()
    if not quiet:
        n = R["n_frames"]
        print(f"準備ができました（ラリー {n / R['fps']:.1f} 秒・{n} フレーム，AI が見つけた人の枠 {sum(len(v) for v in AI_T['frames'].values()):,} こ）")


def _load_form():
    F.clear()
    F.update(json.load(open(os.path.join(FORM, "form.json"), encoding="utf-8")))
    rig = json.load(open(os.path.join(FORM, "rig.json"), encoding="utf-8"))
    raw = open(os.path.join(FORM, "rig.bin"), "rb").read()
    n = rig["n_verts"]

    def part(name, dtype, shape):
        off = rig["bin"][name][0]
        count = int(np.prod(shape))
        return np.frombuffer(raw, dtype=dtype, count=count, offset=off).reshape(shape).copy()
    RIG.clear()
    RIG.update(meta=rig, parents=list(rig["parents"]), j_rest=np.array(rig["j_rest"], float),
               v_rest=part("v_rest", np.float32, (n, 3)).astype(float), faces=part("faces", np.uint16, (rig["n_faces"], 3)).astype(int),
               w_idx=part("w_idx", np.uint8, (n, 4)).astype(int), w_val=part("w_val", np.float32, (n, 4)).astype(float))


def _font():
    """図の中の日本語の字（L1 と同じ BIZ UDPGothic）"""
    try:
        import urllib.request
        import matplotlib.pyplot as plt
        from matplotlib import font_manager
        if not os.path.exists("font.ttf"):
            data = urllib.request.urlopen("https://github.com/google/fonts/raw/main/ofl/bizudpgothic/BIZUDPGothic-Regular.ttf", timeout=60).read()
            with open("font.ttf", "wb") as f:              # 全部読めてから書く（途中で切れたファイルを残さない）
                f.write(data)
        font_manager.fontManager.addfont("font.ttf")
        plt.rcParams.update({"font.family": "BIZ UDPGothic", "font.size": 13, "figure.dpi": 100})
    except Exception:
        pass


# ───────────────────────────── 部品（HTML）とのやりとり ─────────────────────────────
MSG = {"tracks": "保存しました", "shuttle": "保存しました", "hits": "保存しました", "moment": "保存しました",
       "joints2d": "保存しました", "pose3d": "保存しました", "poses": "保存しました", "pose2cam": "保存しました", "m1": "保存しました", "facts": "保存しました"}


def _save_work():
    try:
        json.dump(WORK, open(WORK_FILE, "w", encoding="utf-8"), ensure_ascii=False)
    except Exception:
        pass


def _receive(s):
    d = json.loads(s)
    WORK[d["key"]] = d["value"]
    _save_work()
    return {"ok": True, "msg": MSG.get(d["key"], "保存しました")}


def _register():
    try:
        from google.colab import output
        from IPython.display import JSON
        output.register_callback("l3_save", lambda s: JSON(_receive(s)))
    except ImportError:
        pass
    import __main__

    def l3_save_b64(b):
        print("L3JSON:" + json.dumps(_receive(base64.b64decode(b).decode("utf-8")), ensure_ascii=False))
    __main__.l3_save_b64 = l3_save_b64


_SEEN = {}


def _sync():
    """部品の「⬇ 保存」で保存したファイル（l3_….json）があれば読みこむ（Python に直接届かなかったときのため）．
    ファイルを左のファイル一覧（📁）に入れてから次のセルを実行すれば，自動で読みこまれる"""
    got = []
    for p in sorted(set(glob.glob("l3_*.json") + glob.glob("/content/l3_*.json")), key=os.path.getmtime):
        if os.path.basename(p) == WORK_FILE or _SEEN.get(p) == os.path.getmtime(p):
            continue
        _SEEN[p] = os.path.getmtime(p)
        try:
            d = json.load(open(p, encoding="utf-8"))
        except Exception:
            continue
        if isinstance(d, dict) and "key" in d and "value" in d:
            WORK[d["key"]] = d["value"]
            got.append(os.path.basename(p))
    if got:
        _save_work()
        _say("info", "保存したファイルを読みこみました：" + "，".join(got))
    return got


def load_file():
    """保存したファイル（l3_….json）を，今すぐ読みこむ"""
    if not _sync():
        _say("ng", "新しい l3_….json が見つかりません．部品の「⬇ 保存」で保存したファイルを，左のファイル一覧（📁）に入れてから実行しよう．")


def reset(key=None):
    """直した結果を消して，AI の結果にもどす（key を書かなければ全部）"""
    if key is None:
        WORK.clear()
    else:
        WORK.pop(key, None)
    _save_work()
    _say("info", "AI の結果にもどしました．部品のセルをもう一度実行しよう．")


def _widget(template, data, media):
    try:                                                # Colab では，背の高い出力は枠の中のスクロールになる．部品は全体を見せる
        from google.colab import output
        output.no_vertical_scroll()
    except Exception:
        pass
    html = open(os.path.join(HERE, "widgets", template), encoding="utf-8").read()
    html = html.replace("/*__BRIDGE__*/", open(os.path.join(HERE, "widgets", "_bridge.js"), encoding="utf-8").read())
    if "/*__THREE__*/" in html:
        html = html.replace("/*__THREE__*/", open(os.path.join(HERE, "widgets", "three.min.js"), encoding="utf-8").read())
    for key, value in (("__ID__", uuid.uuid4().hex[:8]), ("__MEDIA__", json.dumps(media)),
                       ("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"))):
        html = html.replace(key, value)
    display(HTML(html))


def _passed(key, ok=None):
    p = WORK.setdefault("passed", {})
    if ok is not None:
        p[key] = bool(ok)
        _save_work()
    return bool(p.get(key))


# ───────────────────────────── 計算（選手） ─────────────────────────────
def distance(p, q):
    """2 つの点 p，q の距離（L1 で作った関数と同じ）"""
    return math.hypot(q[0] - p[0], q[1] - p[1])


def edit_frames():
    return list(range(0, R["n_frames"], R["step"]))


def to_court(x, y):
    """画面の上の点（px）→ コートの上の位置（m）"""
    v = np.array(R["court_h"], float) @ np.array([x, y, 1.0])
    return float(v[0] / v[2]), float(v[1] / v[2])


def foot(box):
    """枠の下辺の中心（L1 で決めた「選手の位置」）"""
    return (box[0] + box[2]) / 2, box[3]


def _ai_naive():
    """「AI そのまま」：最初のフレームの ID をずっと追う．その ID がないフレームは空"""
    boxes, follow = {"A": {}, "B": {}}, {"A": {}, "B": {}}
    for role, tid in AI_T["roles"].items():
        for f in edit_frames():
            d = next((d for d in AI_T["frames"].get(str(f), []) if d[0] == tid), None)
            boxes[role][str(f)] = [round(float(v), 1) for v in d[1:5]] if d else None
            follow[role][str(f)] = tid if d else None
    return boxes, follow


def _tracks(ai=False):
    if not ai and "tracks" in WORK and "boxes" in WORK["tracks"]:
        return WORK["tracks"]["boxes"]
    return _ai_naive()[0]


def _positions(role_boxes):
    """枠（編集するフレームごと）→ コートの上の位置（m）．枠がないフレームは NaN"""
    out = np.full((len(edit_frames()), 2), np.nan)
    for i, f in enumerate(edit_frames()):
        b = role_boxes.get(str(f))
        if b:
            out[i] = to_court(*foot(b))
    return out


def _fill(p):
    """枠がないフレームを，前後の位置からまっすぐにうめる（端は一番近い値）"""
    p = p.copy()
    ok = np.isfinite(p[:, 0])
    if ok.sum() == 0:
        return np.zeros_like(p)
    idx = np.arange(len(p))
    for k in range(2):
        p[:, k] = np.interp(idx, idx[ok], p[ok, k])
    return p


def _smooth(p, k=5):
    pad = np.pad(p, ((k // 2, k // 2), (0, 0)), mode="edge")
    return np.stack([np.convolve(pad[:, j], np.ones(k) / k, mode="valid") for j in range(2)], axis=1)


def _path(role_boxes):
    """距離をはかるための軌跡：うめる → 5 点でならす（0.5 秒）"""
    return _smooth(_fill(_positions(role_boxes)))


def _length(path):
    return float(np.sum(np.hypot(*np.diff(path, axis=0).T)))


def _truth_boxes(role):
    return {str(f): TRUTH["boxes"][role].get(str(f)) for f in edit_frames()}


def _track_metrics(boxes):
    """直した枠（または AI の枠）を正解データとくらべる"""
    out = {}
    dt = R["step"] / R["fps"]
    for role in ("A", "B"):
        raw, tp = _positions(boxes[role]), _positions(_truth_boxes(role))
        has = np.isfinite(raw[:, 0])
        err = np.hypot(*(raw - tp).T)
        d, dtrue = _length(_path(boxes[role])), _length(_path(_truth_boxes(role)))
        sp = np.hypot(*np.diff(_fill(raw), axis=0).T) / dt if has.any() else np.zeros(1)
        worst = int(np.nanargmax(np.where(has, err, -1))) if has.any() else 0
        out[role] = dict(dist=d, dist_true=dtrue, dist_err=abs(d - dtrue) / dtrue, cover=float(has.mean()),
                         mean=float(np.nanmean(err[has])) if has.any() else float("inf"),
                         max=float(np.nanmax(err[has])) if has.any() else float("inf"),
                         worst_frame=edit_frames()[worst], top_speed=float(np.max(sp)), err=err, has=has)
    return out


def _ai_bad(role):
    """AI そのままの追跡の，編集するフレームごとの状態：None（正しい）／"jump"（正解から LINE['err_m'] m 以上はなれた）／"lost"（枠がない）"""
    raw, tp = _positions(_ai_naive()[0][role]), _positions(_truth_boxes(role))
    return [("lost" if not np.isfinite(raw[i, 0]) else "jump" if math.hypot(*(raw[i] - tp[i])) > LINE["err_m"] else None) for i in range(len(raw))]


def _jump_starts():
    """正しく追えていたのに，次のフレームで別の場所へとんだ瞬間（役，フレームの番号）．速さのルールで見つけられるはずの場所"""
    out = []
    for role in ("A", "B"):
        bad = _ai_bad(role)
        out += [(role, i) for i in range(1, len(bad)) if bad[i] == "jump" and bad[i - 1] is None]
    return out


def _ai_events():
    """AI そのままの追跡で，本当にまちがっているところを，つづいている区間ごとにまとめる"""
    fr = edit_frames()
    events = []
    for role in ("A", "B"):
        bad = _ai_bad(role)
        i = 0
        while i < len(fr):
            if bad[i]:
                j = i
                while j + 1 < len(fr) and bad[j + 1] == bad[i]:
                    j += 1
                events.append(dict(role=role, kind=bad[i], i0=i, i1=j, f0=fr[i], f1=fr[j]))
                i = j + 1
            else:
                i += 1
    return events


# ───────────────────────────── Mission 1 ─────────────────────────────
def _frame_image(f, clip=None):
    import cv2
    cap = cv2.VideoCapture(clip or os.path.join(BAD, "rally.mp4"))
    cap.set(cv2.CAP_PROP_POS_FRAMES, f)
    ok, img = cap.read()
    cap.release()
    return img[:, :, ::-1] if ok else np.zeros((R["height"], R["width"], 3), np.uint8)


def _court(ax, pad=1.5):
    from matplotlib.patches import Rectangle
    W, L = R["court_size"]
    ax.add_patch(Rectangle((0, 0), W, L, fc="#E9F2EC", ec="#3C6E57", lw=2))
    for y in (0.76, L / 2 - 1.98, L / 2 + 1.98, L - 0.76):
        ax.plot([0, W], [y, y], color="#3C6E57", lw=1)
    for x in (0.46, W - 0.46):
        ax.plot([x, x], [0, L], color="#3C6E57", lw=1)
    ax.plot([W / 2, W / 2], [0, L / 2 - 1.98], color="#3C6E57", lw=1)
    ax.plot([W / 2, W / 2], [L / 2 + 1.98, L], color="#3C6E57", lw=1)
    ax.plot([-0.3, W + 0.3], [L / 2, L / 2], color="#202124", lw=2.5)
    ax.text(W + 0.4, L / 2, "ネット", va="center", fontsize=12, color=GREY)
    ax.set_xlim(-pad, W + pad)
    ax.set_ylim(L + pad, -pad)
    ax.set_aspect("equal")
    ax.axis("off")


def _paths_figure(boxes, title, raw=False):
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(4.2, 7.2))
    _court(ax)
    for role in ("A", "B"):
        p = _fill(_positions(boxes[role])) if raw else _path(boxes[role])
        ax.plot(p[:, 0], p[:, 1], color=COLOR[role], lw=2, alpha=0.9)
        ax.plot(p[0, 0], p[0, 1], "o", color=COLOR[role], ms=7)
    ax.set_title(title, fontsize=14)
    return fig


BONES = [(16, 18), (18, 20), (17, 19), (19, 21), (1, 4), (4, 7), (2, 5), (5, 8), (16, 17), (1, 2), (16, 1), (17, 2)]   # 24 個の関節の番号
LEFT, RIGHT = "#2E6FBB", "#D1495B"                                                                              # 左：青，右：赤（関節の部品と同じ色）


def _bone_color(a, b):
    return LEFT if (a, b) in ((16, 18), (18, 20), (1, 4), (4, 7)) else RIGHT if (a, b) in ((17, 19), (19, 21), (2, 5), (5, 8)) else "#FFFFFF"


def _hit_arm():
    """打つうで：打つ瞬間に，手首が高いほう（"l" か "r"）"""
    j = AI_F["joints2d"]
    return "r" if j[21][1] < j[20][1] else "l"


def _ai_form_png():
    """バドミントンの打つ瞬間に，AI が出した骨格を映像に重ねた絵"""
    import matplotlib.pyplot as plt
    j = np.array(AI_F["joints2d"], float)
    x1, y1, x2, y2 = AI_F["box"]
    pad = 0.22 * (y2 - y1)
    fig, ax = plt.subplots(figsize=(3.4, 4.4))
    ax.imshow(_frame_image(AI_F["frame"]))
    for a, b in BONES:
        ax.plot([j[a][0], j[b][0]], [j[a][1], j[b][1]], color=_bone_color(a, b), lw=2.6, solid_capstyle="round")
    idx = sorted({i for bone in BONES for i in bone})
    ax.plot(j[idx, 0], j[idx, 1], "o", ms=4.5, mfc="white", mec="#202124", mew=1)
    e = 19 if _hit_arm() == "r" else 18
    ax.plot(j[e][0], j[e][1], "o", ms=11, mfc="none", mec="#D93025", mew=2.2)
    ax.set_xlim(x1 - pad * 1.6, x2 + pad * 1.6)
    ax.set_ylim(y2 + pad, y1 - pad)
    ax.axis("off")
    return _png(fig, dpi=110)


def _ai_form_rows():
    arm = _hit_arm()
    a = AI_F["angles"]
    return [["打つうでのひじ（赤い丸）", f'{a[arm + "_elbow"]:.0f}°'], ["左ひざ", f'{a["l_knee"]:.0f}°'], ["右ひざ", f'{a["r_knee"]:.0f}°']]


def _ai_numbers():
    boxes = _ai_naive()[0]
    m = _track_metrics(boxes)
    pts = AI_S["positions"]
    found = sum(1 for p in pts if p)
    return dict(boxes=boxes, m=m, found=found, n=len(pts), ai_hits=AI_S.get("ai_hits", []), true_hits=len(TRUTH["hits"]))


def ai_report():
    """M1-1：AI が自動で作った分析レポート（数字は，AI の出力からそのまま計算したもの）"""
    _sync()
    import matplotlib.pyplot as plt
    a = _ai_numbers()
    m = a["m"]
    fig = _paths_figure(a["boxes"], "AI が見つけた選手の動き", raw=True)
    paths = _png(fig)
    img = _frame_image(0)
    fig, ax = plt.subplots(figsize=(8.5, 4.8))
    ax.imshow((img * 0.75 + 255 * 0.25).astype(np.uint8))
    xs = [p[0] if p else np.nan for p in AI_S["positions"]]
    ys = [p[1] if p else np.nan for p in AI_S["positions"]]
    ax.plot(xs, ys, color="#F2C200", lw=1.6)
    ax.scatter(xs, ys, s=10, color="#F2C200")
    ax.axis("off")
    ax.set_title("AI が見つけたシャトルの位置（線でつないだもの）", fontsize=14)
    shuttle = _png(fig)
    rows = []
    for role in ("A", "B"):
        rows.append([f'<b style="color:{COLOR[role]}">{R["players"][role]["label"]}</b>', f'{m[role]["dist"]:.1f} m',
                     f'{m[role]["top_speed"] * 3.6:.0f} km/h'])
    form = ""
    if AI_F:
        form = (f'<div style="font-size:18px; font-weight:700; margin-top:18px">③ 打つ瞬間の姿勢（{AI_F["frame"] / R["fps"]:.1f} 秒のスマッシュ）</div>'
                f'<div style="display:flex; gap:26px; flex-wrap:wrap; align-items:flex-start"><img src="{_ai_form_png()}" style="width:240px; border-radius:6px">'
                f'<div style="flex:1 1 300px">{_table(["関節", "角度"], _ai_form_rows(), note="AI が 1 枚の画像から作った 3D の姿勢ではかった角度（色：左が青，右が赤）")}</div></div>')
    html = f'''
<div style="{FONT}; font-size:16px; line-height:1.7; max-width:1000px; border:1px solid #DADCE0; border-radius:10px; padding:18px 22px; background:#fff; color:#202124">
  <div style="font-size:22px; font-weight:700">試合分析レポート（AI が自動で作成）</div>
  <div style="color:{GREY}; margin-bottom:10px">{_html.escape(R.get("title", ""))}・{R["n_frames"] / R["fps"]:.1f} 秒のラリー</div>
  <div style="display:flex; gap:26px; flex-wrap:wrap; align-items:flex-start">
    <div style="flex:1 1 380px">
      <div style="font-size:18px; font-weight:700; margin-top:6px">① どちらの選手がより多く動いたか</div>
      {_table(["選手", "移動距離", "一番速かったとき"], rows)}
      <div style="font-size:18px; font-weight:700; margin-top:14px">② シャトルの軌跡</div>
      {_table(["シャトルを見つけたフレーム", "打った回数"], [[f'{a["found"]} / {a["n"]} フレーム', f'{len(a["ai_hits"])} 回']])}
      <img src="{shuttle}" style="width:100%; max-width:560px; border-radius:6px">
    </div>
    <div style="flex:0 1 300px"><img src="{paths}" style="width:100%; max-width:300px"></div>
  </div>{form}
</div>'''
    display(HTML(html))


def ai_video():
    """M1-1：AI の結果を映像に重ねて見る（枠と ID，シャトル）"""
    _sync()
    boxes, follow = _ai_naive()
    data = dict(mode="view", fps=R["fps"], n_frames=R["n_frames"], size=[R["width"], R["height"]], step=R["step"],
                roles={k: dict(label=R["players"][k]["label"], color=COLOR[k]) for k in ("A", "B")},
                ai={str(f): [d[:5] for d in AI_T["frames"].get(str(f), [])] for f in range(R["n_frames"])},
                boxes=_dense(boxes), points=AI_S["positions"], hits=AI_S.get("ai_hits", []), title="AI の結果")
    _widget("annotator.html", data, {"video": _data_url(os.path.join(BAD, "rally.mp4"))})


def _dense(boxes):
    """編集するフレームごとの枠を，全部のフレームにひろげる（あいだはまっすぐにうめる．映像に重ねて見るため）"""
    out = {}
    fr = edit_frames()
    for role in ("A", "B"):
        out[role] = {}
        have = [(f, boxes[role].get(str(f))) for f in fr]
        have = [(f, b) for f, b in have if b]
        for (f0, b0), (f1, b1) in zip(have, have[1:]):
            if f1 - f0 > R["step"]:
                out[role][str(f0)] = b0
                continue
            for f in range(f0, f1):
                t = (f - f0) / (f1 - f0)
                out[role][str(f)] = [round(b0[k] + (b1[k] - b0[k]) * t, 1) for k in range(4)]
        if have:
            out[role][str(have[-1][0])] = have[-1][1]
    return out


M1_HTML = r'''
<div id="l3-__ID__" style="font-family:Inter,'Hiragino Sans','Noto Sans JP','Yu Gothic',Meiryo,sans-serif; font-size:16px; line-height:1.7; max-width:900px; color:#202124; background:#fff; border-radius:10px; padding:10px 14px; box-sizing:border-box">
  <div style="font-size:18px; font-weight:700; margin:4px 0 8px">レポートの数字を，1 つずつ判定しよう</div>
  <div class="l3-rows"></div>
  <div style="margin:12px 0 6px">
    <button type="button" class="l3-go" style="font:inherit; font-weight:700; padding:8px 22px; border:0; border-radius:8px; background:#1a73e8; color:#fff; cursor:pointer">答え合わせ</button>
    <span class="l3-status" style="margin-left:12px; font-size:15px"></span>
  </div>
  <div class="l3-out"></div>
</div>
<script>/*__BRIDGE__*/</script>
<script>
(function () {
  const root = document.getElementById('l3-__ID__');
  const D = __DATA__;
  const rows = root.querySelector('.l3-rows');
  const pick = Object.assign({}, D.picked || {});
  const CH = ['おかしい', '正しそう', '分からない'];
  const saver = L3.saver('m1', () => ({ picked: pick, checked: checked }), root.querySelector('.l3-status'));
  let checked = !!D.checked;
  function draw() {
    rows.innerHTML = '';
    D.items.forEach((it, i) => {
      const r = document.createElement('div');
      r.style.cssText = 'display:flex; gap:14px; align-items:center; flex-wrap:wrap; padding:10px 0; border-top:1px solid #E0E0E0';
      const t = document.createElement('div');
      t.style.cssText = 'flex:1 1 340px';
      t.innerHTML = '<b>' + it.text + '</b>';
      r.appendChild(t);
      const g = document.createElement('div');
      CH.forEach(c => {
        const b = document.createElement('button');
        b.type = 'button';
        b.textContent = c;
        const on = pick[i] === c;
        b.style.cssText = 'font:inherit; margin-right:8px; padding:6px 16px; border-radius:8px; cursor:pointer; border:1.5px solid ' + (on ? '#1a73e8' : '#DADCE0') + '; background:' + (on ? '#E8F0FE' : '#fff') + '; color:' + (on ? '#174EA6' : '#202124') + '; font-weight:' + (on ? 700 : 400);
        b.onclick = () => { pick[i] = c; checked = false; draw(); saver.touch(); };
        g.appendChild(b);
      });
      r.appendChild(g);
      if (checked) {
        const ok = pick[i] === it.answer;
        const e = document.createElement('div');
        e.style.cssText = 'flex:1 1 100%; padding:8px 14px; border-radius:8px; background:' + (ok ? '#E6F4EA' : '#FCE8E6') + '; color:' + (ok ? '#1B7F4B' : '#B3261E');
        e.innerHTML = (ok ? '✓ ' : '✗ ') + '<b>' + it.answer + '</b>：' + it.why;
        r.appendChild(e);
      }
      rows.appendChild(r);
    });
  }
  root.querySelector('.l3-go').onclick = () => {
    const out = root.querySelector('.l3-out');
    if (D.items.some((it, i) => !pick[i])) { out.innerHTML = '<div style="color:#B3261E">まだ選んでいない行があります．</div>'; return; }
    checked = true; draw(); saver.touch();
    const n = D.items.filter((it, i) => pick[i] === it.answer).length;
    out.innerHTML = '<div style="padding:8px 14px; border-radius:8px; background:#F1F3F4">' + n + ' / ' + D.items.length + ' こ合っていました．' + D.closing + '</div>';
  };
  draw();
  L3.widgets['__ID__'] = { mode: 'm1', getState: () => ({ picked: pick, checked: checked }), setState: s => { Object.assign(pick, s.picked || {}); checked = !!s.checked; draw(); }, flush: () => saver.flush() };
})();
</script>
'''


def judge_report():
    """M1-2：レポートの数字を「おかしい／正しそう／分からない」に分ける"""
    _sync()
    a = _ai_numbers()
    m = a["m"]
    items = []
    for role in ("A", "B"):
        x = m[role]
        label = R["players"][role]["label"]
        wrong = x["dist_err"] > 0.15 or x["top_speed"] > BOLT
        if wrong:
            why = (f'一番速かったときが {x["top_speed"] * 3.6:.0f} km/h です．100 m 走の世界記録のボルトでも約 {BOLT * 3.6:.0f} km/h．'
                   f'人が出せる速さではないので，追いかけている相手がどこかで入れかわっています．' if x["top_speed"] > BOLT else
                   f'映像では最後まで動いているのに，AI の軌跡は途中で止まっています（枠があるのは {x["cover"] * 100:.0f}% のフレームだけ）．')
        else:
            why = f'映像と見くらべると，この選手は最後まで正しく追えています（一番速かったときも {x["top_speed"] * 3.6:.0f} km/h で，人が出せる速さです）．'
        items.append(dict(text=f'{label}の移動距離 {x["dist"]:.1f} m（一番速かったとき {x["top_speed"] * 3.6:.0f} km/h）',
                          answer="おかしい" if wrong else "正しそう", why=why))
    miss = a["n"] - a["found"]
    items.append(dict(text=f'シャトルの軌跡（{a["found"]} / {a["n"]} フレームで見つけた）', answer="おかしい",
                      why=f'{miss} フレームでシャトルを見つけていません．線が急に遠くへとんでいるところは，シャトルではないものをシャトルだと思っています．'))
    nh, th = len(a["ai_hits"]), a["true_hits"]
    items.append(dict(text=f'打った回数 {nh} 回', answer="おかしい" if nh != th else "正しそう",
                      why=(f'映像で数えると {th} 回です．シャトルの位置がまちがっていると，打った瞬間もまちがえます．' if nh != th else
                           f'映像で数えても {th} 回です．')))
    if AI_F:
        arm = _hit_arm()
        a3, a2 = AI_F["angles"][arm + "_elbow"], AI_F["angles_2d"][arm + "_elbow"]
        items.append(dict(text=f"スマッシュの瞬間の，打つうでのひじの角度 {a3:.0f}°", answer="分からない",
                          why=(f"画面の上ではかると {a2:.0f}° で，うではほぼまっすぐに見えます．AI は「うでがカメラから見て手前か奥のほうへ曲がっている」と考えて {a3:.0f}° と出しました．"
                               "でも，奥行きは映像に写らないので，どちらが正しいかは，この映像だけでは確かめられません．正解が分かっているデータで，この AI を試す必要があります（Mission 4〜5）．")))
    else:
        items.append(dict(text="打つ瞬間の選手の 3D の姿勢（横から見た形）", answer="分からない",
                          why="映像は 1 つの方向から撮ったものなので，横から見た形が合っているかどうかは，映像だけでは確かめられません．正解が分かっているデータで確かめる必要があります（Mission 4〜5）．"))
    data = dict(items=items, picked=WORK.get("m1", {}).get("picked"), checked=WORK.get("m1", {}).get("checked", False),
                closing="このレポートを，そのままコーチに出すことはできません．AI の結果を人が確かめて直す作業を <b>アノテーション</b> と言います．")
    html = M1_HTML.replace("/*__BRIDGE__*/", open(os.path.join(HERE, "widgets", "_bridge.js"), encoding="utf-8").read())
    html = html.replace("__ID__", uuid.uuid4().hex[:8]).replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"))
    display(HTML(html))


# ───────────────────────────── Mission 2 ─────────────────────────────
def _flags(speed, max_speed, boxes):
    """生徒の speed と MAX_SPEED で，「あやしい」フレーム（速すぎる動き）をさがす"""
    fr = edit_frames()
    out = {"A": [], "B": []}
    for role in ("A", "B"):
        raw = _positions(boxes[role])
        last = None
        for i, f in enumerate(fr):
            if not np.isfinite(raw[i, 0]):
                continue
            if last is not None:
                dt = (f - fr[last]) / R["fps"]
                v = speed(tuple(raw[last]), tuple(raw[i]), dt)
                if v is not None and v > max_speed:
                    out[role].append(i)
            last = i
    return out


def _rule_result(speed, max_speed):
    """速さのルールの成績：（見つけた「とんだ瞬間」の数，まちがいでないのに「あやしい」としたフレームの数，「あやしい」の合計，とんだ瞬間の数）"""
    flags = _flags(speed, max_speed, _ai_naive()[0])
    starts = _jump_starts()
    near = {"A": set(), "B": set()}
    for e in _ai_events():                                 # まちがっている区間の中と，その入口・出口は，「あやしい」として正しい
        near[e["role"]].update(range(e["i0"] - 1, e["i1"] + 3))
    found = sum(1 for role, i in starts if i in flags[role] or i + 1 in flags[role])
    extra = sum(1 for role in ("A", "B") for i in flags[role] if i not in near[role])
    return found, extra, sum(len(v) for v in flags.values()), len(starts)


def flag_frames(speed, max_speed):
    """M2-1：生徒の speed と MAX_SPEED を試す → AI の追跡の「あやしい」フレームをさがす"""
    _sync()
    tests = [((0, 0), (3, 4), 1.0, 5.0), ((0, 0), (3, 4), 0.5, 10.0), ((1, 2), (1, 2), 0.1, 0.0), ((2, 1), (2, 2.2), 0.1, 12.0)]
    rows, ok = [], True
    for p, q, dt, want in tests:
        try:
            got = speed(p, q, dt)
            good = got is not None and abs(float(got) - want) < 1e-6
        except Exception as e:
            got, good = f"エラー：{type(e).__name__}", False
        ok &= good
        rows.append([f"{p} → {q}，{dt} 秒", f"{want:g} m/秒", f"{got:g} m/秒" if isinstance(got, (int, float)) else str(got), _mark(good)])
    _show(_table(["動き", "正しい速さ", "あなたの speed", ""], rows))
    if not ok:
        _passed("rule", False)
        _say("ng", "speed の計算が合っていません．速さ = 距離 ÷ 時間です．")
        return
    found, extra, n_flag, n_jump = _rule_result(speed, max_speed)
    rows = [["AI の追跡が，別の人や別の場所へとんだ瞬間", f"{n_jump} 回"],
            ["そのうち，あなたのルールが「あやしい」とした瞬間", f"{found} 回 {_mark(found == n_jump)}"],
            ["まちがいでないのに「あやしい」としたフレーム", f"{extra} フレーム {_mark(extra <= LINE['rule_extra'])}（{LINE['rule_extra']} フレームまで）"]]
    _show(_table(["", ""], rows, note=f"MAX_SPEED = {max_speed:g} m/秒（{max_speed * 3.6:.0f} km/h）のとき，「あやしい」は全部で {n_flag} フレーム．"))
    all_found = found == n_jump
    good = all_found and extra <= LINE["rule_extra"]
    _passed("rule", good)
    if good:
        WORK["max_speed"] = float(max_speed)
        _save_work()
        _say("ok", "合格！　このルールで，AI の追跡がとんだ瞬間を見つけられます．次のエディタで，赤いところを直そう（枠がないフレームも赤くなります）．")
    elif not all_found:
        _say("ng", f"見のがしがあります．MAX_SPEED が大きすぎると，とんだ動きも「ふつう」になってしまいます．人はどのくらいの速さまで出せるでしょうか（ボルトの最高速度は約 {BOLT} m/秒）．")
    else:
        _say("ng", "ふつうの動きまで「あやしい」になっています．MAX_SPEED が小さすぎます．選手が本気で動くと，どのくらいの速さになるでしょうか．")


def track_editor():
    """M2-2：選手の枠と ID を直すエディタ"""
    _sync()
    ai_boxes, ai_follow = _ai_naive()
    w = WORK.get("tracks") or {}
    if not _passed("rule"):
        _say("info", "先に 2-1 に合格すると，あやしいフレームが赤くなります．合格したら，このセルをもう一度実行しよう．")
    data = dict(mode="tracks", fps=R["fps"], n_frames=R["n_frames"], size=[R["width"], R["height"]], step=R["step"],
                court_h=R["court_h"], court_px=R["court_px"],
                roles={k: dict(label=R["players"][k]["label"], color=COLOR[k]) for k in ("A", "B")},
                ai={str(f): [[d[0]] + [round(float(v), 1) for v in d[1:5]] for d in AI_T["frames"].get(str(f), [])] for f in edit_frames()},
                boxes=w.get("boxes") or ai_boxes, follow=w.get("follow") or ai_follow, manual=w.get("manual"), n_edits=w.get("n_edits"),
                max_speed=WORK.get("max_speed"), save_key="tracks")
    _widget("annotator.html", data, {"video": _data_url(os.path.join(BAD, "rally.mp4"))})


def check_tracks():
    """M2-3：直した枠で移動距離を計算し直して，正解データとくらべる"""
    _sync()
    ai, mine = _track_metrics(_ai_naive()[0]), _track_metrics(_tracks())
    rows = []
    good = True
    for role in ("A", "B"):
        a, x = ai[role], mine[role]
        ok = (x["dist_err"] <= LINE["track_dist"] and x["mean"] <= LINE["track_mean"] and x["max"] <= LINE["track_max"]
              and x["cover"] >= LINE["track_cover"])
        good &= ok
        rows.append([f'<b style="color:{COLOR[role]}">{R["players"][role]["label"]}</b>', f'{a["dist"]:.1f} m', f'<b>{x["dist"]:.1f} m</b>',
                     f'{x["dist_true"]:.1f} m', f'{x["dist_err"] * 100:.0f}%', f'{x["mean"]:.2f} m', f'{x["max"]:.2f} m', _mark(ok)])
    note = (f'合格の線：距離の差 {LINE["track_dist"] * 100:g}% 以内，位置のずれは平均 {LINE["track_mean"]:g} m・最大 {LINE["track_max"]:g} m 以内，'
            f'枠があるフレーム {LINE["track_cover"] * 100:g}% 以上．')
    _show(_table(["選手", "AI そのまま", "あなたが直した", "正解データ", "距離の差", "位置のずれ（平均）", "（最大）", ""], rows, note=note))
    _passed("tracks", good)
    if good:
        a, b = mine["A"]["dist"], mine["B"]["dist"]
        more = "A" if a > b else "B"
        _say("ok", f'合格！　より多く動いたのは <b>{R["players"][more]["label"]}</b>（{max(a, b):.1f} m．相手は {min(a, b):.1f} m）．')
    else:
        tips = []
        fr = edit_frames()
        for role in ("A", "B"):
            x = mine[role]
            name = R["players"][role]["label"]
            if x["cover"] < LINE["track_cover"]:
                empty = [fr[i] for i in range(len(fr)) if not x["has"][i]]
                tips.append(f'{name}：枠がないフレームが {len(empty)} こあります（フレーム {"，".join(str(f) for f in empty[:4])}{" など" if len(empty) > 4 else ""}）．')
            elif x["max"] > LINE["track_max"] or x["mean"] > LINE["track_mean"] or x["dist_err"] > LINE["track_dist"]:
                e = np.where(x["has"], x["err"], 0)
                worst = [fr[i] for i in np.argsort(-e)[:3] if e[i] > 1.0] or [x["worst_frame"]]
                tips.append(f'{name}：フレーム {"，".join(str(f) for f in sorted(worst))} のあたりで，枠が選手からずれています．'
                            '枠が別の人をかこんでいないか，2 人をまとめてかこんでいないか，下辺が足の位置に合っているかを見よう．')
        _say("ng", "まだ直すところがあります．" + "<br>".join(tips))


def show_paths():
    """M2-4：直した結果から，軌跡とヒートマップを作る"""
    _sync()
    import matplotlib.pyplot as plt
    boxes = _tracks()
    if not _passed("tracks"):
        _say("info", "（まだ M2-3 に合格していないので，今の枠のまま図を作ります）")
    m = _track_metrics(boxes)
    fig, axes = plt.subplots(1, 3, figsize=(12.5, 7.2))
    _court(axes[0])
    for role in ("A", "B"):
        p = _path(boxes[role])
        axes[0].plot(p[:, 0], p[:, 1], color=COLOR[role], lw=2.2)
        axes[0].plot(p[0, 0], p[0, 1], "o", color=COLOR[role], ms=8)
    axes[0].set_title(f'軌跡（●はラリーの始め）\nA {m["A"]["dist"]:.1f} m，B {m["B"]["dist"]:.1f} m', fontsize=14)
    W, L = R["court_size"]
    for ax, role in zip(axes[1:], ("A", "B")):
        _court(ax)
        p = _path(boxes[role])
        h, xe, ye = np.histogram2d(p[:, 0], p[:, 1], bins=[np.linspace(-1.5, W + 1.5, 46), np.linspace(-1.5, L + 1.5, 83)])
        h = _blur(h, 2.0)
        ax.imshow(np.ma.masked_less(h.T, h.max() * 0.04), extent=[xe[0], xe[-1], ye[-1], ye[0]], cmap="Reds" if role == "A" else "Blues", alpha=0.9, zorder=3)
        ax.set_title(f'{R["players"][role]["label"]} のヒートマップ\n（よくいた場所ほど濃い）', fontsize=14)
    display(HTML(f'<img src="{_png(fig)}" style="max-width:100%">'))


def _blur(h, sigma):
    try:
        from scipy.ndimage import gaussian_filter
        return gaussian_filter(h, sigma)
    except Exception:
        k = np.exp(-0.5 * (np.arange(-6, 7) / sigma) ** 2)
        k /= k.sum()
        h = np.apply_along_axis(lambda v: np.convolve(v, k, mode="same"), 0, h)
        return np.apply_along_axis(lambda v: np.convolve(v, k, mode="same"), 1, h)


# ───────────────────────────── Mission 3 ─────────────────────────────
def _points():
    w = WORK.get("shuttle") or {}
    return w.get("points") or AI_S["positions"]


def _hits():
    return sorted(int(h) for h in (WORK.get("hits") or {}).get("hits", []))


def shuttle_editor():
    """M3-1：シャトルの位置を直すエディタ"""
    _sync()
    w = WORK.get("shuttle") or {}
    data = dict(mode="shuttle", fps=R["fps"], n_frames=R["n_frames"], size=[R["width"], R["height"]],
                points=_points(), ai=AI_S["positions"], jump_px=80, hidden=w.get("hidden"), n_edits=w.get("n_edits"), save_key="shuttle")
    _widget("annotator.html", data, {"video": _data_url(os.path.join(BAD, "rally.mp4"))})


def hit_marker():
    """M3-2：打った瞬間に印をつける"""
    _sync()
    data = dict(mode="hits", fps=R["fps"], n_frames=R["n_frames"], size=[R["width"], R["height"]],
                points=_points(), hits=_hits(), ai_hits=AI_S.get("ai_hits", []), save_key="hits")
    _widget("annotator.html", data, {"video": _data_url(os.path.join(BAD, "rally.mp4"))})


def _shuttle_metrics(points):
    ref = TRUTH["shuttle"]
    ok = n = 0
    bad = []
    for f, p in ref.items():
        q = points[int(f)] if int(f) < len(points) else None
        n += 1
        if p is None:
            good = q is None
        else:
            good = q is not None and math.hypot(q[0] - p[0], q[1] - p[1]) <= LINE["shuttle_px"]
        ok += good
        if not good:
            bad.append(int(f))
    return dict(ok=ok, n=n, rate=ok / max(n, 1), bad=sorted(bad))


def _hit_metrics(hits):
    truth = [h["frame"] for h in TRUTH["hits"]]
    used, tp = set(), 0
    for t in truth:
        c = [h for h in hits if abs(h - t) <= LINE["hit_tol"] and h not in used]
        if c:
            used.add(min(c, key=lambda h: abs(h - t)))
            tp += 1
    return dict(tp=tp, fn=len(truth) - tp, fp=len(hits) - len(used), n=len(truth))


def check_shuttle():
    """M3-3：シャトルの位置と，打った瞬間を正解データとくらべる"""
    _sync()
    a, s = _shuttle_metrics(AI_S["positions"]), _shuttle_metrics(_points())
    ha, h = _hit_metrics(AI_S.get("ai_hits", [])), _hit_metrics(_hits())
    ok1 = s["rate"] >= LINE["shuttle_rate"]
    ok2 = h["fn"] == 0 and h["fp"] <= LINE["hit_extra"]
    rows = [["シャトルの位置（確かめるフレーム）", f'{a["ok"]} / {a["n"]} フレーム', f'<b>{s["ok"]} / {s["n"]} フレーム</b>', _mark(ok1)],
            ["打った瞬間", f'{ha["tp"]} / {ha["n"]} 回（余分 {ha["fp"]}）', f'<b>{h["tp"]} / {h["n"]} 回（余分 {h["fp"]}）</b>', _mark(ok2)]]
    note = (f'合格の線：位置は {LINE["shuttle_px"]} px 以内のフレームが {LINE["shuttle_rate"] * 100:g}% 以上．'
            f'打った瞬間は，全部を ±{LINE["hit_tol"]} フレーム以内で見つけて，余分な印は {LINE["hit_extra"]} こまで．')
    _show(_table(["", "AI そのまま", "あなたが直した", ""], rows, note=note))
    _passed("shuttle", ok1 and ok2)
    if ok1 and ok2:
        _say("ok", "合格！　次のセルで，軌跡を作り直そう．")
    else:
        tips = []
        if not ok1:
            fs = "，".join(str(f) for f in s["bad"][:6])
            pts = _points()
            lost = sum(1 for f in s["bad"] if not pts[f])                  # 位置がない（「見えない」にした，または，まだ見ていない）のに，シャトルが写っているフレーム
            tips.append(f'シャトルの位置：フレーム {fs} などを，もう一度見よう．'
                        + (f'位置がないフレーム（「見えない」にしたものもふくむ）のうち {lost} フレームには，シャトルが写っています．'
                           '小さくぼやけていることが多いので，マウスのそばに出る拡大画像でさがそう．' if lost else ""))
        if not ok2:
            tips.append("打った瞬間：ラケットにシャトルが当たるフレームを，1 フレームずつ送ってさがそう．" if h["fn"] else "打った瞬間：余分な印があります．")
        _say("ng", "　".join(tips))


def _hitters(hits):
    """打った選手（"A" か "B"）のリスト．打った瞬間の前後 5 フレームで，シャトルが枠に近いほうの選手を選ぶ．
    バドミントンでは 2 人が交互に打つので，同じ選手が続く並びには罰（+1）をつけて，ラリー全体でいちばんよい並びを選ぶ（動的計画法）"""
    if not hits:
        return []
    pts, boxes, cost = _points(), _dense(_tracks()), []
    for f in hits:
        row = []
        for role in ("A", "B"):
            d = []
            for g in range(max(0, f - 5), min(len(pts), f + 6)):
                b = boxes[role].get(str(g)) or boxes[role].get(str(g - g % R["step"]))
                if pts[g] and b:                            # 枠までの距離（枠の中なら 0．枠の高さ = 1）
                    x, y = pts[g]
                    d.append(math.hypot(max(b[0] - x, 0, x - b[2]), max(b[1] - y, 0, y - b[3])) / max(b[3] - b[1], 1))
            row.append(sum(d) / len(d) if d else 0.5)
        cost.append(row)
    total, back = cost[0], []
    for c in cost[1:]:
        back.append([k if total[k] + 1 < total[1 - k] else 1 - k for k in (0, 1)])
        total = [c[k] + min(total[k] + 1, total[1 - k]) for k in (0, 1)]
    out = [0 if total[0] <= total[1] else 1]
    for step in reversed(back):
        out.append(step[out[-1]])
    return ["AB"[k] for k in reversed(out)]


def _spread(points, gap, near):
    """番号の丸が重なるときに，少しずつ外へずらす（点 → 丸の中心）．gap：丸どうしの間，near：もとの点からはなれてよい距離"""
    p = np.array(points, float)
    q = p + np.array([[0.01 * i, -0.013 * i] for i in range(len(p))])
    for _ in range(300):
        move = np.zeros_like(q)
        for i in range(len(q)):
            for k in range(len(q)):
                d = q[i] - q[k]
                n = math.hypot(*d)
                if i != k and n < gap:
                    move[i] += d / max(n, 1e-6) * (gap - n) * 0.5
        if np.abs(move).max() < 0.05:
            break
        q += move
        off = q - p
        n = np.hypot(off[:, 0], off[:, 1])[:, None]
        q = p + off * np.minimum(1, near / np.maximum(n, 1e-6))
    return q


def _draw_shuttle(ax, pts, hits):
    """シャトルの軌跡を 1 打ごとに色を変えてかき，打った場所に番号をつける（番号が重なるときは，外へずらして線で結ぶ）"""
    import matplotlib.pyplot as plt
    ax.imshow((_frame_image(hits[0] if hits else 0) * 0.6 + 255 * 0.4).astype(np.uint8))
    cmap = plt.get_cmap("tab10")
    bounds = (hits or [0]) + [len(pts)]
    for k, (f0, f1) in enumerate(zip(bounds, bounds[1:])):
        seg = np.array([pts[f] for f in range(f0, min(f1 + 1, len(pts))) if pts[f]], float)
        if len(seg) >= 2:
            ax.plot(seg[:, 0], seg[:, 1], color=cmap(k % 10), lw=2.4)
    num = [(k, pts[f0]) for k, f0 in enumerate(hits) if pts[f0]]
    for (k, p), q in zip(num, _spread([p for _, p in num], 46, 110) if num else []):
        ax.plot([p[0], q[0]], [p[1], q[1]], "-", color="#202124", lw=1.2, zorder=5)
        ax.plot(*p, "o", ms=5, color=cmap(k % 10), mec="white", mew=1, zorder=6)
        ax.plot(*q, "o", ms=17, mfc="white", mec=cmap(k % 10), mew=2.5, zorder=7)
        ax.text(q[0], q[1], str(k + 1), ha="center", va="center", fontsize=11, fontweight="bold", zorder=8)
    ax.axis("off")


def show_shuttle_path():
    """M3-3：直したシャトルの位置を，打った瞬間で区切って，1 打ごとの軌跡にする"""
    _sync()
    import matplotlib.pyplot as plt
    pts, hits = _points(), _hits()
    if not hits:
        _say("ng", "打った瞬間の印がありません．M3-2 で印をつけよう．")
        return
    fig, ax = plt.subplots(figsize=(11, 6.2))
    _draw_shuttle(ax, pts, hits)
    rows = []
    for k, (f0, f1, who) in enumerate(zip(hits, hits[1:] + [len(pts)], _hitters(hits))):
        rows.append([f"{k + 1} 打目", f'{f0}（{f0 / R["fps"]:.2f} 秒）', R["players"][who]["label"], f'{(min(f1, len(pts) - 1) - f0) / R["fps"]:.2f} 秒'])
    ax.set_title(f"シャトルの軌跡（{len(hits)} 打．○ の数字は打った順）", fontsize=15)
    display(HTML(f'<img src="{_png(fig)}" style="max-width:100%">'))
    _show(_table(["", "打ったフレーム", "打った選手", "次に打たれるまで"], rows,
                        note="打った選手は，シャトルに近いほうの選手です．2 人が近くにいて迷うときは，「バドミントンでは 2 人が交互に打つ」というルールで決めています．"))


def result_video():
    """直した結果（選手の枠，シャトル，打った瞬間）を映像に重ねて見る"""
    _sync()
    data = dict(mode="view", fps=R["fps"], n_frames=R["n_frames"], size=[R["width"], R["height"]], step=R["step"],
                roles={k: dict(label=R["players"][k]["label"], color=COLOR[k]) for k in ("A", "B")},
                ai={}, boxes=_dense(_tracks()), points=_points(), hits=_hits(), title="あなたが直した結果")
    _widget("annotator.html", data, {"video": _data_url(os.path.join(BAD, "rally.mp4"))})


# ───────────────────────────── 計算（姿勢） ─────────────────────────────
def _fk(p):
    """姿勢 p = {rot, root, scale}（rot[i]：親に対する回転，rot[0]：体全体の向き，root：骨盤の位置，scale：体の大きさ．1 = AI の大きさ）
    → 24 個の関節の位置（世界の座標，m）と，関節ごとの世界での回転"""
    rot, s = np.asarray(p["rot"], float), float(p.get("scale") or 1)
    par, j = RIG["parents"], RIG["j_rest"]
    G = [None] * 24
    pos = np.zeros((24, 3))
    for i in range(24):
        q = par[i]
        if q < 0:
            G[i] = rot[i]
            pos[i] = np.asarray(p["root"], float)
        else:
            G[i] = G[q] @ rot[i]
            pos[i] = pos[q] + G[q] @ (j[i] - j[q]) * s
    return pos, G


def _lbs(p):
    """Mesh の頂点（線形ブレンドスキニング）"""
    pos, G = _fk(p)
    s = float(p.get("scale") or 1)
    v, j = RIG["v_rest"], RIG["j_rest"]
    out = np.zeros_like(v)
    for k in range(4):
        idx, w = RIG["w_idx"][:, k], RIG["w_val"][:, k:k + 1]
        Gk = np.stack(G)[idx]
        out += w * (np.einsum("nij,nj->ni", Gk, v - j[idx]) * s + pos[idx])
    return out


def _cam(side=False):
    """カメラ 1（side=True ならカメラ 2）の K，R，t と，写っている選手の身長（px）"""
    c = F["side"] if side else F
    return np.array(c["K"], float), np.array(c["R"], float), np.array(c["t"], float), float(c["body_height_px"])


def _project(X, side=False):
    """世界の点 → 写真の上の点（px）"""
    K, R, t, _ = _cam(side)
    uv = (np.asarray(X, float) @ R.T + t) @ K.T
    return uv[..., :2] / uv[..., 2:3]


def _angle(a, b, c):
    a, b, c = (np.asarray(v, float) for v in (a, b, c))
    u, w = a - b, c - b
    return float(np.degrees(np.arccos(np.clip(np.dot(u, w) / (np.linalg.norm(u) * np.linalg.norm(w) + 1e-12), -1, 1))))


ANGLE_JA = {"hit_elbow": "打つうでのひじ（右）", "other_elbow": "反対のうでのひじ（左）", "l_knee": "左ひざ", "r_knee": "右ひざ"}
ANGLE_OF = {"hit_elbow": ("r_shoulder", "r_elbow", "r_wrist"), "other_elbow": ("l_shoulder", "l_elbow", "l_wrist"),
            "l_knee": ("l_hip", "l_knee", "l_ankle"), "r_knee": ("r_hip", "r_knee", "r_ankle")}


def _angles(j):
    """ひじとひざの角度（j：24 個の関節．2D でも 3D でもよい）"""
    return {k: _angle(*(j[JOINT[n]] for n in names)) for k, names in ANGLE_OF.items()}


def _form_media(names):
    return {n: _data_url(os.path.join(FORM, "frames", n)) for n in names}


def _contact_name():
    return F["frames"][F["contact"]]


# ───────────────────────────── Mission 4 ─────────────────────────────
def pick_moment():
    """M4-1：打つ瞬間（ラケットがいちばん高く上がったフレーム）を選ぶ"""
    _sync()
    data = dict(mode="pick", fps=F["fps"], frames=F["frames"], size=F["image_size"], picked=(WORK.get("moment") or {}).get("index"),
                question="ラケットがいちばん高く上がった瞬間は，どのフレーム？", save_key="moment")
    _widget("annotator.html", data, _form_media(F["frames"]))


def check_moment():
    _sync()
    i = (WORK.get("moment") or {}).get("index")
    if i is None:
        _say("ng", "まだ選んでいません．上の部品で「この瞬間！」を押そう．")
        return
    d = int(i) - F["contact"]
    ok = abs(d) <= LINE["moment_tol"]
    _passed("moment", ok)
    if ok:
        _say("ok", f'合格！　あなたが選んだのはフレーム {i}，この授業で正解としたフレームは {F["contact"]}（差 {abs(d)} フレーム = {abs(d) / F["fps"] * 1000:.0f} ミリ秒）．'
                   f'ここから先は，フレーム {F["contact"]} を使います．')
    else:
        _say("ng", f'おしい．もう少し{"あと" if d < 0 else "前"}のフレームです（1 フレームは {1000 / F["fps"]:.0f} ミリ秒）．')


def _pose3d(mode, extra):
    gt, side = bool(extra.get("reveal_gt")), mode == "twocam" or bool(extra.get("reveal_gt"))
    data = dict(mode=mode, form=_form_public(gt, side), rig=dict(RIG["meta"]), frame=_contact_name())
    data.update(extra)
    media = _form_media([_contact_name()])
    if mode != "joints2d":                                  # 関節（2D）を直すだけのときは，Mesh はいらない
        media["rig.bin"] = _data_url(os.path.join(FORM, "rig.bin"))
    if mode == "twocam":
        media[F["side"]["file"]] = _data_url(os.path.join(FORM, F["side"]["file"]))
    if gt:
        media["gt_verts.bin"] = _data_url(os.path.join(FORM, "gt_verts.bin"))
    _widget("pose3d.html", data, media)


def _form_public(with_gt, with_side):
    """部品にわたす form：部品が使う項目だけ．正解とカメラ 2 は，見せてよいときだけ入れる"""
    d = {k: F[k] for k in ("K", "R", "t", "image_size", "body_height_px", "joint_names", "parents", "hit_arm", "edit_joints", "ai2d")}
    d["ai3d"] = {k: F["ai3d"][k] for k in ("name", "rot", "root", "joints2d", "joints3d")}
    if with_side:
        d["side"] = F["side"]
    if with_gt:
        d["gt"] = {k: F["gt"][k] for k in ("name", "joints3d", "joints2d")}
        d["angles_gt"] = F["angles_gt"]
    return d


def joint_editor():
    """M4-2：AI が見つけた関節（2D）をドラッグして直す"""
    _sync()
    _pose3d("joints2d", dict(points=(WORK.get("joints2d") or {}).get("points"), save_key="joints2d", title="打つ瞬間"))


def _joints2d(ai=False):
    if not ai and (WORK.get("joints2d") or {}).get("points"):
        return {k: v[:2] for k, v in WORK["joints2d"]["points"].items()}
    return {k: v[:2] for k, v in F["ai2d"]["points"].items()}


def _joint_metrics(points):
    gt = np.array(F["gt"]["joints2d"], float)
    h = F["body_height_px"]
    err = {k: math.hypot(points[k][0] - gt[s][0], points[k][1] - gt[s][1]) / h for k, s in JOINT.items() if k in points}
    return dict(err=err, mean=float(np.mean(list(err.values()))), max=float(np.max(list(err.values()))))


HIDDEN_HINT = ("<br>ヒント：関節は，体の表面ではなく，骨と骨のつなぎ目に置きます．服にかくれた肩，ひじ，股関節は，はっきり見えません．"
               "見えない関節は，体のつくりから考えて置こう（股関節は，ズボンの上の端ではなく，足の付け根です．カメラのほうや奥へ向いている骨は短く写るので，画面の上の骨の長さは，そろっていなくてもかまいません）．")


def _big_joints(err, line=None):
    """ずれが大きい関節の名前（大きい順に 4 つまで）．どちらへずれているかは言わない"""
    big = sorted((k for k in err if err[k] > (line or LINE["big"])), key=lambda k: -err[k])[:4]
    if not big:
        return "大きくずれた関節はありませんが，全体に少しずつずれています．"
    return "ずれが大きい関節：" + "，".join(f"<b>{JA_OF[k]}</b>（{err[k] * 100:.0f}%）" for k in big) + "．"


def check_joints():
    """M4-2：直した関節を，正解データとくらべる"""
    _sync()
    a, m = _joint_metrics(_joints2d(ai=True)), _joint_metrics(_joints2d())
    rows = []
    for k, ja, _, _ in EDIT:
        rows.append([ja, f'{a["err"][k] * 100:.1f}%', f'<b>{m["err"][k] * 100:.1f}%</b>', _mark(m["err"][k] <= LINE["joint_max"])])
    rows.append(["<b>平均</b>", f'{a["mean"] * 100:.1f}%', f'<b>{m["mean"] * 100:.1f}%</b>', _mark(m["mean"] <= LINE["joint_mean"])])
    note = f'数字は，正解からのずれ（身長に対する割合）．合格の線：平均 {LINE["joint_mean"] * 100:g}% 以内，どの関節も {LINE["joint_max"] * 100:g}% 以内．'
    _show(_table(["関節", "AI そのまま", "あなたが直した", ""], rows, note=note))
    ok = m["mean"] <= LINE["joint_mean"] and m["max"] <= LINE["joint_max"]
    _passed("joints", ok)
    if ok:
        _say("ok", "合格！　関節の位置が，正解データと合いました．")
    else:
        _say("ng", "まだずれています．" + _big_joints(m["err"]) + HIDDEN_HINT)


def test_angle(joint_angle):
    """M4-3：生徒の joint_angle をテストする"""
    tests = [("まっすぐ", (0, 0), (1, 0), (2, 0), 180.0), ("直角", (0, 1), (0, 0), (1, 0), 90.0), ("60°", (1, 0), (0, 0), (0.5, 3 ** 0.5 / 2), 60.0),
             ("画面の座標", (310, 420), (300, 500), (340, 560), _angle((310, 420), (300, 500), (340, 560))),
             ("3D の点", (0, 0, 1), (0, 0, 0), (1, 1, 0), 90.0)]
    rows, ok = [], True
    for name, a, b, c, want in tests:
        try:
            got = float(joint_angle(a, b, c))
            good = abs(got - want) < 0.5
            shown = f"{got:.1f}°"
        except Exception as e:
            good, shown = False, f"エラー：{type(e).__name__}"
        ok &= good
        rows.append([name, f"{want:.1f}°", shown, _mark(good)])
    _show(_table(["テスト", "正しい角度", "あなたの joint_angle", ""], rows))
    _passed("angle", ok)
    if ok:
        _say("ok", "合格！　2D の点でも 3D の点でも，角度が正しくはかれます．")
    else:
        _say("ng", "まだ合っていません．b から a へのベクトルと，b から c へのベクトルの「あいだの角度」です．単位は度（°）にしよう．")
    return ok


def _body_limits(ax, pts, pad=0.16):
    """図の中で，選手のまわりだけを大きく見せる"""
    p = np.array(pts, float)
    lo, hi = p.min(0), p.max(0)
    r = max(hi - lo) * (0.5 + pad)
    c = (lo + hi) / 2
    ax.set_xlim(c[0] - r, c[0] + r)
    ax.set_ylim(c[1] + r, c[1] - r)
    ax.axis("off")


def show_angles(joint_angle):
    """M4-3：直した関節（2D）で，ひじとひざの角度をはかる"""
    _sync()
    import matplotlib.pyplot as plt
    if not test_angle(joint_angle):
        return
    res = {}
    for name, pts in (("ai", _joints2d(ai=True)), ("you", _joints2d())):
        res[name] = {k: float(joint_angle(*(pts[n] for n in names))) for k, names in ANGLE_OF.items()}
    WORK["angles2d"] = dict(res["you"])
    _save_work()
    fig, ax = plt.subplots(figsize=(6.4, 6.4))
    ax.imshow(plt.imread(os.path.join(FORM, "frames", _contact_name())))
    pts = _joints2d()
    for a, b in (("l_shoulder", "l_elbow"), ("l_elbow", "l_wrist"), ("r_shoulder", "r_elbow"), ("r_elbow", "r_wrist"), ("l_hip", "l_knee"),
                 ("l_knee", "l_ankle"), ("r_hip", "r_knee"), ("r_knee", "r_ankle"), ("l_shoulder", "r_shoulder"), ("l_hip", "r_hip"),
                 ("l_shoulder", "l_hip"), ("r_shoulder", "r_hip")):
        torso = a.split("_")[1] in ("shoulder", "hip") and b.split("_")[1] in ("shoulder", "hip")
        ax.plot([pts[a][0], pts[b][0]], [pts[a][1], pts[b][1]], color="#FFFFFF" if torso else LEFT if a[0] == "l" else RIGHT, lw=3)
    for pair in (("hit_elbow", "other_elbow"), ("l_knee", "r_knee")):
        order = sorted(pair, key=lambda k: pts[ANGLE_OF[k][1]][0])                 # 画面で左にあるほうの数字を左に，右にあるほうを右に書く
        for k, side in zip(order, (-1, 1)):
            x, y = pts[ANGLE_OF[k][1]]
            ax.plot(x, y, "o", ms=9, mfc="white", mec="#202124", mew=2)
            ax.annotate(f'{res["you"][k]:.0f}°', (x, y), xytext=(x + side * 22, y), fontsize=17, fontweight="bold", color="#202124",
                        ha="left" if side > 0 else "right", va="center", bbox=dict(fc="white", ec="none", alpha=0.85, pad=2))
    _body_limits(ax, list(pts.values()))
    display(HTML(f'<img src="{_png(fig)}" style="max-width:560px; width:100%">'))
    rows = [[ANGLE_JA[k], f'{res["ai"][k]:.0f}°', f'<b>{res["you"][k]:.0f}°</b>'] for k in ANGLE_JA]
    _show(_table(["画面の上（2D）ではかった角度", "AI の関節", "あなたが直した関節"], rows,
                        note="これは，画面に写った形（2D）の角度です．本当の体の角度（3D）と同じでしょうか？"))


def mesh_editor():
    """M4-4：人体 Mesh（AI の推定）を，画面の選手に合わせる"""
    _sync()
    if not (WORK.get("joints2d") or {}).get("points"):
        _say("info", "「関節に合わせる」は，4-2 で直した関節を使います．先に 4-2 で関節を直してから，このセルをもう一度実行しよう．")
    _pose3d("mesh", dict(targets2d=(WORK.get("joints2d") or {}).get("points"), pose=WORK.get("pose3d"), save_key="pose3d"))


def _pose(kind="two"):
    """姿勢 {rot, root, scale}．"two"：カメラ 2 台で直したもの，"mesh"：M4-4 で合わせたもの，"ai"：AI そのまま．まだないものは，1 つ前のものを使う"""
    for k, key in (("two", "pose2cam"), ("mesh", "pose3d")):
        if kind == k and WORK.get(key):
            return WORK[key]
        if kind == k:
            kind = {"two": "mesh", "mesh": "ai"}[k]
    return dict(rot=F["ai3d"]["rot"], root=F["ai3d"]["root"], scale=1)


def _mesh_metrics(p):
    """Mesh の 12 個の関節を，正解データとくらべる．cam1，cam2：写真の上のずれ（身長に対する割合），
    err3d：腰の位置をそろえたときの 3D のずれ（m），shift：腰そのものの位置のずれ（m）"""
    pos, _ = _fk(p)
    gt = np.array(F["gt"]["joints3d"], float)
    idx = list(JOINT.values())
    out = dict(pos=pos, angles=_angles(pos))
    for name, side in (("cam1", False), ("cam2", True)):
        e = np.hypot(*(_project(pos, side)[idx] - _project(gt, side)[idx]).T) / _cam(side)[3]
        out[name], out[name + "_max"], out[name + "_err"] = float(e.mean()), float(e.max()), {k: float(v) for k, v in zip(JOINT, e)}
    c = (pos[1] + pos[2] - gt[1] - gt[2]) / 2
    e3 = np.linalg.norm((pos - gt)[idx] - c, axis=1)
    out.update(err3d=float(e3.mean()), err3d_err={k: float(v) for k, v in zip(JOINT, e3)}, shift=float(np.linalg.norm(c)))
    return out


def _fit_to_points(p, points):
    """Mesh の関節を写真に映した点と，直した関節（M4-2）とのずれ（身長に対する割合）"""
    uv = _project(_fk(p)[0])
    err = {k: math.hypot(uv[s][0] - points[k][0], uv[s][1] - points[k][1]) / F["body_height_px"] for k, s in JOINT.items()}
    return dict(err=err, mean=float(np.mean(list(err.values()))), max=max(err.values()), worst=JA_OF[max(err, key=err.get)])


def check_mesh():
    """M4-4：Mesh が，カメラから見て，4-2 で直した関節と重なっているか"""
    _sync()
    if not _passed("joints"):
        _passed("mesh", False)
        _say("ng", "Mesh は，4-2 で直した関節に合わせます．先に 4-2（check_joints）に合格しよう．")
        return
    pts = _joints2d()
    a, m = _fit_to_points(_pose("ai"), pts), _fit_to_points(_pose("mesh"), pts)
    ok1, ok2 = m["mean"] <= LINE["mesh_mean"], m["max"] <= LINE["mesh_max"]
    ok = ok1 and ok2
    rows = [["あなたが直した関節とのずれ（12 個の平均）", f'{a["mean"] * 100:.1f}%', f'<b>{m["mean"] * 100:.1f}%</b>', _mark(ok1)],
            ["一番ずれている関節", f'{a["max"] * 100:.1f}%（{a["worst"]}）', f'<b>{m["max"] * 100:.1f}%</b>（{m["worst"]}）', _mark(ok2)]]
    note = (f'数字は，Mesh の関節を写真に映した点と，4-2 で直した関節とのずれ（身長に対する割合）．'
            f'合格の線：平均 {LINE["mesh_mean"] * 100:g}% 以内，どの関節も {LINE["mesh_max"] * 100:g}% 以内．')
    _show(_table(["", "AI そのまま", "あなたが合わせた", ""], rows, note=note))
    _passed("mesh", ok)
    if not ok:
        _say("ng", "Mesh が，まだ直した関節と重なっていません．「関節に合わせる」を押してから，ずれている丸をドラッグして直そう．" + _big_joints(m["err"]))
        return
    g3, a2 = _angles(_fk(_pose("mesh"))[0]), WORK.get("angles2d") or {}
    rows = [[ANGLE_JA[k], f'{a2[k]:.0f}°' if k in a2 else "—", f'<b>{g3[k]:.0f}°</b>'] for k in ANGLE_JA]
    _show(_table(["角度", "画面の上（2D）ではかった", "あなたの Mesh（3D）ではかった"], rows))
    gap = max((k for k in ANGLE_JA if k in a2), key=lambda k: abs(a2[k] - g3[k]), default=None)
    more = f'たとえば <b>{ANGLE_JA[gap]}</b> は，画面の上では {a2[gap]:.0f}°，Mesh では {g3[gap]:.0f}° です．' if gap else ""
    _say("ok", f"合格！　カメラから見ると，Mesh は選手と重なりました．でも，同じ関節なのに，2D と 3D で角度が違います．{more}どちらが本当でしょうか？ → Mission 5")


# ───────────────────────────── Mission 5 ─────────────────────────────
def viewer3d():
    """M5-1：Mesh を回して，別の角度から見る．姿勢を変えて保存する"""
    _sync()
    w = WORK.get("poses") or {}
    cur = w.get("current") or WORK.get("pose3d")
    if not cur:
        _say("info", "今は，AI そのままの Mesh です．4-4 で Mesh を選手に合わせてから，このセルをもう一度実行しよう．")
    _pose3d("view3d", dict(pose=cur, entry=_pose("mesh"), saved=w.get("saved") or [], reveal_gt=False, save_key="poses"))


def _pose_pairs(saved):
    """保存した姿勢の組ごとに，カメラから見た差（身長に対する割合）と 3D での差（m，骨盤をそろえて）．
    どちらも，12 個の関節の中で一番大きい値（平均だと，1 つの関節だけ大きく動かしても小さく見えてしまうため）"""
    out = []
    idx = list(JOINT.values())
    js = [_fk(s)[0] for s in saved]
    for i in range(len(js)):
        for k in range(i + 1, len(js)):
            cam = np.hypot(*(_project(js[i])[idx] - _project(js[k])[idx]).T) / F["body_height_px"]
            d3 = np.linalg.norm((js[i] - js[i][0])[idx] - (js[k] - js[k][0])[idx], axis=1)
            out.append(dict(i=i, k=k, cam=float(cam.max()), d3=float(d3.max()), joint=EDIT[int(np.argmax(d3))][1]))
    return out


def check_poses():
    """M5-1：保存した姿勢のうち，「カメラから見るとほぼ同じなのに，3D では違う」組があるか"""
    _sync()
    saved = (WORK.get("poses") or {}).get("saved") or []
    if len(saved) < 2:
        _passed("poses", False)
        _say("ng", f"保存した姿勢が {len(saved)} つです．「奥行きを入れかえる（手前 ⇄ 奥）」のボタンで手足の向きを変えて，違う姿勢を 2 つ以上保存しよう．")
        return
    pairs = _pose_pairs(saved)
    px = F["body_height_px"]
    good = [q["cam"] <= LINE["pose_cam"] and q["d3"] >= LINE["pose_3d"] for q in pairs]
    rows = [[f'姿勢 {q["i"] + 1} と 姿勢 {q["k"] + 1}', f'{q["cam"] * px:.0f} px', f'{q["d3"] * 100:.0f} cm（{q["joint"]}）', _mark(g)] for q, g in zip(pairs, good)]
    note = (f'どちらも，12 個の関節の中で一番大きく違う関節の値．合格の線：カメラから見た差が {LINE["pose_cam"] * px:.0f} px 以内'
            f'（身長の {LINE["pose_cam"] * 100:.0f}%）で，3D での差が {LINE["pose_3d"] * 100:.0f} cm 以上の組が 1 つ以上．')
    _show(_table(["", "カメラから見た差", "3D での差", ""], rows, note=note))
    ok = any(good)
    _passed("poses", ok)
    if ok:
        _say("ok", "合格！　カメラからはほぼ同じに見えるのに，3D では違う姿勢を作れました．では，本当の姿勢はどれでしょうか？ → 5-2")
    elif any(q["cam"] <= LINE["pose_cam"] for q in pairs):
        best = max((q for q in pairs if q["cam"] <= LINE["pose_cam"]), key=lambda q: q["d3"])
        _say("ng", f'カメラから見た形は同じですが，3D での違いがまだ小さいです（一番大きい組で {best["d3"] * 100:.0f} cm）．'
                   "「奥行きを入れかえる（手前 ⇄ 奥）」で，画面に短く写っている骨（左の前腕，右のすねなど）を入れかえてから，もう 1 つ保存しよう．")
    else:
        _say("ng", "カメラから見た形が変わりすぎています．丸のドラッグや「体のひねり」は，カメラから見た形も変えてしまいます．"
                   "「最初の姿勢に戻す」を押してから，「奥行きを入れかえる（手前 ⇄ 奥）」のボタンだけで姿勢を変えて，保存しよう．")


def second_camera():
    """M5-2：同じ瞬間を別の向きから撮った写真（カメラ 2）に，Mesh を重ねる"""
    _sync()
    if not _passed("poses"):
        _say("ng", "先に 5-1（check_poses）に合格しよう．カメラ 2 の写真は，そのあとで見ます．")
        return
    _pose3d("twocam", dict(pose=_pose("two"), entry=_pose("mesh"), save_key="pose2cam"))


def check_two_cameras():
    """M5-2：Mesh が，2 台のカメラの写真の両方で，選手と重なっているか（写真の上の正解の関節とくらべる）"""
    _sync()
    a, m = _mesh_metrics(_pose("ai")), _mesh_metrics(_pose("two"))
    ok1, ok2, ok3 = m["cam1"] <= LINE["two_cam1"], m["cam2"] <= LINE["two_cam2"], m["cam2_max"] <= LINE["two_max"]
    worst = lambda q: JA_OF[max(q["cam2_err"], key=q["cam2_err"].get)]
    rows = [["カメラ 1 の写真でのずれ（12 個の平均）", f'{a["cam1"] * 100:.1f}%', f'<b>{m["cam1"] * 100:.1f}%</b>', _mark(ok1)],
            ["カメラ 2 の写真でのずれ（12 個の平均）", f'{a["cam2"] * 100:.1f}%', f'<b>{m["cam2"] * 100:.1f}%</b>', _mark(ok2)],
            ["カメラ 2 で一番ずれている関節", f'{a["cam2_max"] * 100:.1f}%（{worst(a)}）', f'<b>{m["cam2_max"] * 100:.1f}%</b>（{worst(m)}）', _mark(ok3)]]
    note = (f'数字は，Mesh の関節を写真に映した点と，正解の関節とのずれ（身長に対する割合）．合格の線：カメラ 1 の平均 {LINE["two_cam1"] * 100:g}% 以内，'
            f'カメラ 2 の平均 {LINE["two_cam2"] * 100:g}% 以内，カメラ 2 のどの関節も {LINE["two_max"] * 100:g}% 以内．')
    _show(_table(["", "AI そのまま", "あなたが直した", ""], rows, note=note))
    ok = ok1 and ok2 and ok3
    _passed("twocam", ok)
    WORK["tried_two"] = bool(WORK.get("pose2cam"))
    _save_work()
    if ok:
        _say("ok", "合格！　2 つの方向から見て，どちらでも選手と重なりました．カメラが 2 台あると，奥行きも映像から決まります．")
        return
    hip = (m["cam2_err"]["l_hip"] + m["cam2_err"]["r_hip"]) / 2
    if hip > 0.06:
        _say("ng", "カメラ 2 の写真で，体ごとずれています．まず，カメラ 2 の写真の腰の丸を左右に動かして，選手の腰に重ねよう．")
    elif not ok1 and ok2 and ok3:
        _say("ng", "カメラ 2 では重なりましたが，カメラ 1 の写真でずれています．カメラ 1 の写真で丸を動かして直そう．" + _big_joints(m["cam1_err"]))
    else:
        _say("ng", "カメラ 2 の写真で，まだずれています．" + _big_joints(m["cam2_err"]) + "<br>ヒント：付け根から順に直そう（首 → 肩 → ひじ → 手首，ひざ → 足首）．付け根を動かすと，その先も一緒に動きます．")


def compare_gt():
    """M5-3：正解データ（3 台のカメラから求めた 3D の関節）とくらべる"""
    _sync()
    if not _passed("twocam"):
        if not WORK.get("tried_two"):
            _say("ng", "先に 5-2 で，カメラ 2 の写真に Mesh を重ねてみよう（直したら check_two_cameras）．正解は，そのあとで見ます．")
            return
        _say("info", "5-2 は，まだ合格していません．今の姿勢のまま，正解とくらべます．")
    _pose3d("view3d", dict(reveal_gt=True, save_key="poses_gt",
                           compare=[dict(name=n, pose=_pose(k)) for n, k in (("AI そのまま", "ai"), ("カメラ 1 だけ（4-4）", "mesh"), ("カメラ 2 台（5-2）", "two"))]))
    g = _angles(np.array(F["gt"]["joints3d"], float))
    a, y, t = _mesh_metrics(_pose("ai")), _mesh_metrics(_pose("mesh")), _mesh_metrics(_pose("two"))
    row = lambda name, m: [name, f'{m["cam1"] * 100:.1f}%', f'{m["cam2"] * 100:.1f}%', f'{m["shift"] * 100:.0f} cm', f'<b>{m["err3d"] * 100:.0f} cm</b>']
    _show(_table(["", "カメラ 1 でのずれ", "カメラ 2 でのずれ", "体の位置のずれ（3D）", "関節のずれ（3D，腰をそろえて）"],
                        [row(f'AI そのまま（{F["ai3d"]["name"]}）', a), row("カメラ 1 だけで合わせた（4-4）", y), row("カメラ 2 台で合わせた（5-2）", t)],
                        note="正解データ（ASPset-510．3 台のカメラから求めた 3D の関節）とくらべた値．割合は，身長に対するずれ．正解データにも，数 cm の誤差があります．"))
    a2 = WORK.get("angles2d") or {}
    rows = [[ANGLE_JA[k], f'{a2[k]:.0f}°' if k in a2 else "—", f'{a["angles"][k]:.0f}°', f'{y["angles"][k]:.0f}°', f'{t["angles"][k]:.0f}°', f'<b>{g[k]:.0f}°</b>'] for k in ANGLE_JA]
    _show(_table(["角度", "画面の上（2D）", "AI の 3D", "カメラ 1 だけ（3D）", "カメラ 2 台（3D）", "正解データ（3D）"], rows))
    WORK["m5"] = dict(ai={k: a[k] for k in ("cam1", "cam2", "shift", "err3d", "angles")}, two={k: t[k] for k in ("cam1", "cam2", "shift", "err3d", "angles")}, gt=g)
    k = "hit_elbow"
    _say("info", f'AI そのままの 3D は，カメラ 1 から見ると {a["cam1"] * 100:.1f}% のずれなのに，体の位置は {a["shift"]:.1f} m，関節は平均 {a["err3d"] * 100:.0f} cm ずれていました．'
                 f'<b>{ANGLE_JA[k]}</b>は，AI {a["angles"][k]:.0f}°，正解 {g[k]:.0f}°．AI のまま報告すると，コーチは「ひじが曲がっている」とまちがえて指導するところでした．')
    _passed("compare", True)
    _save_work()


# ───────────────────────────── Final ─────────────────────────────
FACTS = [
    ("選手が画面のどこに写っているか（自分で確かめて直した枠）", "事実", "映像に写っているものを，自分の目で確かめました．"),
    ("選手がコートの上を動いた距離（m）", "事実", "枠の下辺とコートの線から計算した値です．「足が床についている」「コートは平ら」という前提があります．足がかくれた数フレームは推定ですが，ほとんどのフレームは，映像で確かめた枠です．"),
    ("奥の選手の足が，手前の選手にかくれたフレームでの，足の位置（枠の下辺）", "推定", "見えない足の位置は，体の大きさや前後のフレームから「たぶんここ」と考えて決めました．"),
    ("シャトルが見えるフレームでの，シャトルの画面の上の位置", "事実", "写っているシャトルを，自分の目で確かめて直しました．"),
    ("シャトルが見えないフレームでの，シャトルの位置", "推定", "写っていないものは確かめられません．前後のフレームから「たぶんここ」と考えた値です．"),
    ("打った瞬間のフレーム", "事実", "1 フレームずつ送って，ラケットに当たる瞬間を自分の目で確かめました．"),
    ("画面に写っている関節の位置（2D）", "事実", "見えている関節は，映像で確かめて直せます．"),
    ("体や服にかくれて見えない関節の位置", "推定", "見えないところは，人の体の形から「たぶんここ」と考えるしかありません．"),
    ("昨日のスマッシュの 3D の姿勢と，そこからはかったひじの角度（カメラ 1 台）", "推定",
     "奥行きは 1 台のカメラの映像に写らないので，AI が人の体の知識から推定しています．正解のあるデータで確かめた誤差といっしょに報告します．"),
    ("テニスのサーブで，2 台のカメラの両方に写っている手首の，3D の位置", "事実",
     "2 つの方向の映像で場所を確かめました．カメラが 2 台あると，奥行きも映像から決まります（数 cm の誤差は残ります）．"),
]

FACT_HTML = r'''
<div id="l3-__ID__" style="font-family:Inter,'Hiragino Sans','Noto Sans JP','Yu Gothic',Meiryo,sans-serif; font-size:16px; line-height:1.7; max-width:900px; color:#202124; background:#fff; border-radius:10px; padding:10px 14px; box-sizing:border-box">
  <div class="l3-rows"></div>
  <div style="margin:12px 0 6px">
    <button type="button" class="l3-go" style="font:inherit; font-weight:700; padding:8px 22px; border:0; border-radius:8px; background:#1a73e8; color:#fff; cursor:pointer">答え合わせ</button>
    <span class="l3-status" style="margin-left:12px; font-size:15px"></span>
  </div>
  <div class="l3-out"></div>
</div>
<script>/*__BRIDGE__*/</script>
<script>
(function () {
  const root = document.getElementById('l3-__ID__');
  const D = __DATA__;
  const rows = root.querySelector('.l3-rows');
  const pick = Object.assign({}, D.picked || {});
  let checked = !!D.checked;
  const CH = ['事実', '推定'];
  const COL = { '事実': ['#E6F4EA', '#1B7F4B'], '推定': ['#FEF3E0', '#B25E00'] };
  const saver = L3.saver('facts', () => ({ picked: pick, checked: checked }), root.querySelector('.l3-status'));
  function draw() {
    rows.innerHTML = '';
    D.items.forEach((it, i) => {
      const r = document.createElement('div');
      r.style.cssText = 'display:flex; gap:14px; align-items:center; flex-wrap:wrap; padding:10px 0; border-top:1px solid #E0E0E0';
      const t = document.createElement('div');
      t.style.cssText = 'flex:1 1 420px';
      t.textContent = it.text;
      r.appendChild(t);
      const g = document.createElement('div');
      CH.forEach(c => {
        const b = document.createElement('button');
        b.type = 'button';
        b.textContent = c === '事実' ? '映像で確認した事実' : 'AI や人による推定';
        const on = pick[i] === c;
        b.style.cssText = 'font:inherit; margin-right:8px; padding:6px 16px; border-radius:8px; cursor:pointer; border:1.5px solid ' + (on ? COL[c][1] : '#DADCE0') + '; background:' + (on ? COL[c][0] : '#fff') + '; color:' + (on ? COL[c][1] : '#202124') + '; font-weight:' + (on ? 700 : 400);
        b.onclick = () => { pick[i] = c; checked = false; draw(); saver.touch(); };
        g.appendChild(b);
      });
      r.appendChild(g);
      if (checked) {
        const ok = pick[i] === it.answer;
        const e = document.createElement('div');
        e.style.cssText = 'flex:1 1 100%; padding:8px 14px; border-radius:8px; background:' + (ok ? '#E6F4EA' : '#FCE8E6') + '; color:' + (ok ? '#1B7F4B' : '#B3261E');
        e.innerHTML = (ok ? '✓ ' : '✗ ') + '<b>' + it.answer + '</b>：' + it.why;
        r.appendChild(e);
      }
      rows.appendChild(r);
    });
  }
  root.querySelector('.l3-go').onclick = () => {
    const out = root.querySelector('.l3-out');
    if (D.items.some((it, i) => !pick[i])) { out.innerHTML = '<div style="color:#B3261E">まだ選んでいない行があります．</div>'; return; }
    checked = true; draw(); saver.touch();
    const n = D.items.filter((it, i) => pick[i] === it.answer).length;
    out.innerHTML = '<div style="padding:8px 14px; border-radius:8px; background:#F1F3F4">' + n + ' / ' + D.items.length + ' こ合っていました．</div>';
  };
  draw();
  L3.widgets['__ID__'] = { mode: 'facts', getState: () => ({ picked: pick, checked: checked }), setState: s => { Object.assign(pick, s.picked || {}); checked = !!s.checked; draw(); }, flush: () => saver.flush() };
})();
</script>
'''


def fact_or_estimate():
    """Final：レポートにのせるものを，「映像で確認した事実」と「AI や人による推定」に分ける"""
    _sync()
    w = WORK.get("facts") or {}
    data = dict(items=[dict(text=t, answer=a, why=why) for t, a, why in FACTS], picked=w.get("picked"), checked=w.get("checked", False))
    html = FACT_HTML.replace("/*__BRIDGE__*/", open(os.path.join(HERE, "widgets", "_bridge.js"), encoding="utf-8").read())
    html = html.replace("__ID__", uuid.uuid4().hex[:8]).replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"))
    display(HTML(html))


def _badge(kind):
    c = {"事実": ("#E6F4EA", GREEN, "映像で確認した事実"), "推定": ("#FEF3E0", "#B25E00", "AI による推定"),
         "2 台": ("#E6F4EA", GREEN, "2 方向の映像で確認")}[kind]
    return f'<span style="font-size:14px; font-weight:700; padding:2px 10px; border-radius:6px; background:{c[0]}; color:{c[1]}">{c[2]}</span>'


def _overlay(p, title, side=False, color=(0.62, 0.52, 0.78)):
    """写真に Mesh を重ねた絵（side=True：カメラ 2）"""
    import matplotlib.pyplot as plt
    from matplotlib.collections import PolyCollection
    K, R_, t, _ = _cam(side)
    v = _lbs(p) @ R_.T + t                                         # カメラの座標：x 右，y 下，z 奥
    uv = v @ K.T
    uv = uv[:, :2] / uv[:, 2:3]
    tri = v[RIG["faces"]]
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    c = tri.mean(1)
    facing = np.einsum("ij,ij->i", n, c / np.linalg.norm(c, axis=1, keepdims=True))
    front = np.where(facing < 0)[0]                                 # こちらを向いている面だけ
    order = front[np.argsort(-tri[front][:, :, 2].mean(1))]
    col = np.outer(0.35 + 0.65 * np.abs(facing[order]), np.array(color))
    fig, ax = plt.subplots(figsize=(3.6, 3.6))
    ax.imshow(plt.imread(os.path.join(FORM, F["side"]["file"]) if side else os.path.join(FORM, "frames", _contact_name())))
    ax.add_collection(PolyCollection(uv[RIG["faces"][order]], facecolors=col, edgecolors=col, linewidths=0.2))
    gt = _project(np.array(F["gt"]["joints3d"], float), side)
    _body_limits(ax, np.vstack([uv, gt]), pad=0.08)
    ax.set_title(title, fontsize=12)
    return _png(fig, dpi=100)


def make_report():
    """Final：コーチに出す Sports Analytics Report を作る（results/L3_report.html）"""
    _sync()
    import matplotlib.pyplot as plt
    os.makedirs("results", exist_ok=True)
    boxes = _tracks()
    m = _track_metrics(boxes)
    sec = []
    warn = []
    for key, name in (("tracks", "M2-3（選手の枠）"), ("shuttle", "M3-3（シャトルと打った瞬間）"), ("mesh", "M4-4（Mesh）"), ("compare", "M5-3（正解とくらべる）")):
        if not _passed(key):
            warn.append(name)
    # ① 選手の動き
    fig, axes = plt.subplots(1, 3, figsize=(11, 6.4))
    _court(axes[0])
    W, L = R["court_size"]
    for role in ("A", "B"):
        p = _path(boxes[role])
        axes[0].plot(p[:, 0], p[:, 1], color=COLOR[role], lw=2.2)
    axes[0].set_title("軌跡", fontsize=14)
    for ax, role in zip(axes[1:], ("A", "B")):
        _court(ax)
        p = _path(boxes[role])
        h, xe, ye = np.histogram2d(p[:, 0], p[:, 1], bins=[np.linspace(-1.5, W + 1.5, 46), np.linspace(-1.5, L + 1.5, 83)])
        h = _blur(h, 2.0)
        ax.imshow(np.ma.masked_less(h.T, h.max() * 0.04), extent=[xe[0], xe[-1], ye[-1], ye[0]], cmap="Reds" if role == "A" else "Blues", alpha=0.9, zorder=3)
        ax.set_title(f'{R["players"][role]["label"]}', fontsize=14)
    more = "A" if m["A"]["dist"] > m["B"]["dist"] else "B"
    dur = R["n_frames"] / R["fps"]
    rows = [[f'<b style="color:{COLOR[r]}">{R["players"][r]["label"]}</b>', f'<b>{m[r]["dist"]:.1f} m</b>', f'{m[r]["dist"] / dur:.1f} m/秒'] for r in ("A", "B")]
    sec.append(f'<h2>① どちらの選手がより多く動いていたのか　{_badge("事実")}</h2>'
               f'<p><b>{R["players"][more]["label"]}</b> のほうが多く動きました（{dur:.1f} 秒のラリー）．</p>{_table(["選手", "移動距離", "平均の速さ"], rows)}'
               f'<img src="{_png(fig)}" style="max-width:100%">')
    # ② シャトル
    pts, hits = _points(), _hits()
    fig, ax = plt.subplots(figsize=(10, 5.6))
    _draw_shuttle(ax, pts, hits)
    who = _hitters(hits)
    count = {r: who.count(r) for r in ("A", "B")}
    seen = sum(1 for p in pts if p)
    sec.append(f'<h2>② ボール（シャトル）はどのような軌跡を描いていたのか　{_badge("事実")}</h2>'
               f'<p>このラリーは <b>{len(hits)} 打</b>（{R["players"]["A"]["label"]} {count["A"]} 打，{R["players"]["B"]["label"]} {count["B"]} 打）．'
               f'シャトルが見えたのは {seen} / {len(pts)} フレームです．見えないフレームの位置は入れていません．</p>'
               f'<img src="{_png(fig)}" style="max-width:100%">')
    # ③ フォーム：昨日の試合の姿勢は AI の推定．その AI を，正解のあるデータで試した結果といっしょに出す
    parts = []
    h3 = '<div style="font-size:17px; font-weight:700; margin:16px 0 4px">'
    if AI_F:
        parts.append(f'<p>昨日の試合のスマッシュの瞬間（{AI_F["frame"] / R["fps"]:.1f} 秒）に，AI が 1 枚の画像から作った 3D の姿勢です．<b>人が確かめた値ではありません．</b></p>'
                     f'<div style="display:flex; gap:22px; flex-wrap:wrap; align-items:flex-start"><img src="{_ai_form_png()}" style="width:230px; border-radius:6px">'
                     f'<div>{_table(["関節", "AI の 3D の姿勢ではかった角度"], _ai_form_rows())}</div></div>')
    ai, two = _mesh_metrics(_pose("ai")), _mesh_metrics(_pose("two"))
    imgs = [_overlay(_pose("ai"), "カメラ 1：AI の Mesh"), _overlay(_pose("ai"), "カメラ 2：同じ AI の Mesh", side=True)]
    if _passed("twocam"):
        imgs.append(_overlay(_pose("two"), "カメラ 2：2 台で直した Mesh", side=True, color=(0.35, 0.72, 0.50)))
    imgs = '<div style="display:flex; gap:12px; flex-wrap:wrap; align-items:flex-start">' + "".join(f'<img src="{u}" style="width:300px; max-width:100%">' for u in imgs) + "</div>"
    a2 = WORK.get("angles2d") or {}
    if _passed("compare"):
        g = _angles(np.array(F["gt"]["joints3d"], float))
        head3 = ["角度", "画面の上（2D）", f'AI の 3D　{_badge("推定")}', f'カメラ 2 台で直した 3D　{_badge("2 台")}', "正解データ（3D）"]
        rows = [[ANGLE_JA[k], f'{a2[k]:.0f}°' if k in a2 else "—", f'{ai["angles"][k]:.0f}°', f'{two["angles"][k]:.0f}°', f'<b>{g[k]:.0f}°</b>'] for k in ANGLE_JA]
        bad = max(ANGLE_JA, key=lambda k: abs(ai["angles"][k] - g[k]))
        caveat = (f'<p>AI の 3D は，カメラ 1 から見たずれが平均 {ai["cam1"] * 100:.1f}%（身長に対する割合）でも，体の位置は <b>{ai["shift"]:.1f} m</b>，'
                  f'関節は平均 <b>{ai["err3d"] * 100:.0f} cm</b>，{ANGLE_JA[bad]}の角度は <b>{abs(ai["angles"][bad] - g[bad]):.0f}°</b> ずれていました．'
                  f'カメラ 2 台で直すと，関節のずれは {two["err3d"] * 100:.0f} cm になりました．'
                  + ("昨日のスマッシュはカメラ 1 台の映像なので，上の角度も，このくらいか，もっと大きくずれている可能性があります（AI のずれを確かめたのは，1 人の 1 つの瞬間だけです）．" if AI_F else "") + "</p>")
    else:
        head3 = ["角度", "画面の上（2D）", f'AI の 3D　{_badge("推定")}']
        rows = [[ANGLE_JA[k], f'{a2[k]:.0f}°' if k in a2 else "—", f'{ai["angles"][k]:.0f}°'] for k in ANGLE_JA]
        caveat = "<p>（M5-3 で正解データとくらべると，AI の 3D がどのくらいずれるかが，ここに入ります）</p>"
    parts.append(f'{h3}この AI は，どこまで信用できるか</div>'
                 f'<p>3 台のカメラで撮った，正解データのあるテニスのサーブ（ASPset-510）で，同じ AI を試しました．</p>{imgs}{_table(head3, rows)}{caveat}')
    sec.append(f'<h2>③ 選手はどのような姿勢でボールを打っていたのか　{_badge("推定")}</h2>' + "".join(parts))
    w = WORK.get("facts") or {}
    if w.get("checked"):
        n = sum(1 for i, (_, a, _) in enumerate(FACTS) if (w.get("picked") or {}).get(str(i)) == a)
        sec.append(f'<h2>事実と推定</h2><p>レポートにのせた項目を「映像で確認した事実」と「AI や人による推定」に分けました（{n} / {len(FACTS)} こ正しく分けられました）．</p>')
    head = (f'<div style="font-size:26px; font-weight:800">Sports Analytics Report</div>'
            f'<div style="color:{GREY}; margin-bottom:6px">{_html.escape(R.get("title", ""))}・分析：あなた（AI の結果を確かめて直しました）</div>')
    if warn:
        head += _box("ng", "まだ合格していない部分があります：" + "，".join(warn) + "．その部分は，今の状態のままレポートにしています．")
    body = (f'<div style="font-family:Inter,\'Hiragino Sans\',\'Noto Sans JP\',\'Yu Gothic\',Meiryo,sans-serif; font-size:16px; line-height:1.75; max-width:1000px; '
            f'color:#202124; background:#fff; border:1px solid #DADCE0; border-radius:10px; padding:22px 28px">{head}{"".join(sec)}</div>')
    body = body.replace("<h2>", '<h2 style="font-size:20px; margin:26px 0 8px; padding-top:14px; border-top:1px solid #E0E0E0">')
    page = f'<!doctype html><html lang="ja"><head><meta charset="utf-8"><title>Sports Analytics Report</title></head><body style="background:#F7F5F0; margin:24px">{body}</body></html>'
    open(os.path.join("results", "L3_report.html"), "w", encoding="utf-8").write(page)
    display(HTML(body))
    _say("info", "レポートを results/L3_report.html に保存しました（左のファイル一覧 📁 からダウンロードできます）．")


def status():
    """どこまで合格したか"""
    _sync()
    names = [("rule", "M2-1 あやしいフレームのルール"), ("tracks", "M2-3 選手の枠と ID"), ("shuttle", "M3-3 シャトルと打った瞬間"), ("moment", "M4-1 打つ瞬間"),
             ("joints", "M4-2 関節"), ("angle", "M4-3 joint_angle"), ("mesh", "M4-4 Mesh"), ("poses", "M5-1 2 つの姿勢"),
             ("twocam", "M5-2 カメラ 2 台"), ("compare", "M5-3 正解とくらべる")]
    _show(_table(["", ""], [[n, _mark(_passed(k))] for k, n in names]))
