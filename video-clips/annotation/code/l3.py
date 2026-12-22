# -*- coding: utf-8 -*-
"""L3「スポーツ AI アノテーション：AI の分析結果をもっと正確にできる？」（先生が用意したコード）．

- Mission 1 選手（ラグビー）：AI = YOLO11n（人を見つける）＋ 胴の色でチーム分け．生徒は，選手全員の枠とチームの色を直す（ID は使わない）．
- Mission 2 ボール（Round 1 バドミントン，Round 2 テニス，Round 3 ピックルボール．ノートブックでは Round ごとにセルを順にならべる）：
  AI = TrackNet（L2 と同じ．バドミントンで学習したもの．ピックルボールにもそのまま使う）と WASB（テニスで学習したもの）．
  生徒は，まちがったフレームでボールをクリックし，見えないフレームは「見えない」にして，全部のフレームがつながった軌跡を完成させる．
  保存する答え：WORK["m2_badminton"] などの "xy" = フレームごとの [x, y]，見えないフレームは -1．
- Mission 3 動作（テニス，3 つの Round）：AI = WASB（ボールを追う AI）の軌跡に，かんたんなルール（向きが急に変わったところ）を使って出した Hit（打つ）と Bounce（地面につく）．
  得点者は Qwen3-VL-8B（映像を見て文章で答える AI）の答え．生徒は，時間と種類を直し，最後の落下地点と得点者をつけて，マンガの効果がついた映像を完成させる．
- AI の結果はどれも本物（この素材で実際に動かした結果）で，まちがいも本物．
- 正解データ（採点に使う）：AI アシスタント（Claude）が映像を 1 フレームずつ（拡大して）見て作ったもの．Mission 3 の Hit と Bounce は，研究用のデータセット（E2E-Spot）で人がつけた時間を，映像で確かめて直したもの．
- 生徒が直した結果は，編集画面（widgets/annotate.html）から Python に届き，Google ドライブの JSON に自動で保存する（マイドライブ/sports-analytics-intro/L3_annotation.json）．
  次にノートブックを開いて setup() を実行すると，その JSON を読みこみ，前回のつづきから直せる．
- 点数は編集画面の「採点する」を押したときだけ新しくなる（計算は l3score.py．編集画面の JavaScript も同じ計算）．"""
import base64
import glob
import json
import os
import shutil
import sys
import time
import uuid

from IPython.display import HTML, display

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RUGBY = os.path.join(ROOT, "rugby")
BADMINTON = os.path.join(ROOT, "badminton")
TENNIS = os.path.join(ROOT, "tennis")
PICKLE = os.path.join(ROOT, "pickleball")
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import l3score as SC  # noqa: E402

MEDIA = {"base": None}            # https の URL（Colab：編集画面が映像を課程のリポジトリから読む）．None なら映像を編集画面に埋めこむ（先生の手元）
DRIVE_ROOT = os.environ.get("L3_DRIVE_ROOT", "/content/drive")      # 環境変数は先生の手元のテスト用（Colab ではいつも /content/drive）
DRIVE_DIR = DRIVE_ROOT + "/MyDrive/sports-analytics-intro"
SAVE_NAME = "L3_annotation.json"
SAVE = {"path": None, "drive": False, "error": None}

META_R, GT1, AI1 = {}, {}, {}                                  # Mission 1（ラグビー）
META_B, META_P = {}, {}                                        # Mission 2 のバドミントン，ピックルボール（テニスは META_T["m2"]）
GT2, AI2 = {}, {}                                              # Mission 2：{Round の key: 正解 / AI の結果}
M2 = [  # Mission 2 の Round（ノートブックでは，この順にセルがならぶ）．key = 保存の名前，ball = ボールのよび名，axis = グラフのたての向き（x = 左右，y = 上下）
    dict(key="m2_badminton", title="Round 1　バドミントン", video="badminton/rally.mp4", ball="シャトル", axis="x"),
    dict(key="m2_tennis", title="Round 2　テニス", video="tennis/m2.mp4", ball="ボール", axis="y"),
    dict(key="m2_pickleball", title="Round 3　ピックルボール", video="pickleball/rally.mp4", ball="ボール", axis="y"),
]
META_T = {}                                                    # テニスの映像の情報（Mission 2 の Round 2 と Mission 3 の Round 1）
META3, GT3, AI3, FX3 = {}, {}, {}, {}                         # Mission 3：{Round の key: …}．FX3 = マンガの効果の場所（ボール，選手，カメラの動き）
# Mission 3 の競技：できごとの種類（c = 印の名前，key = 点数の名前，mark = タイムラインの字，seg = 区間（はじめ〜おわり．ないものは瞬間），what = 定義（編集画面の右に出る），
# color，fx = マンガの効果，snd = 音，full = 満点．c に J，R は使わない：Mission 1 のチームのボタンの色になる），tol = 瞬間の印がずれてよいフレーム数（区間は，正解のはしの前後 2 フレームを数えない．l3score.py）
# 2026-12-22 丁「这个和最后round3的内容标注的应该是时间段，而不是一个时间点…有些你觉得是时间点的也可以是时间点，就是在旁边写清楚定义」
SOCCER = {"kinds": [
    {"c": "D", "key": "drib", "name": "ドリブル", "mark": "ド", "seg": True, "what": "選手が，足でボールを運んでいる間", "color": "#188038", "fx": "drib", "snd": "bounce", "full": 40},
    {"c": "P", "key": "pass", "name": "パス", "mark": "パ", "seg": True, "what": "けってから，味方がボールにさわるまで", "color": "#1A73E8", "fx": "pass", "snd": "hit", "full": 30},
    {"c": "S", "key": "shot", "name": "シュート", "mark": "シ", "seg": True, "what": "けってから，ボールがゴールに入るまで", "color": "#D93025", "fx": "shot", "snd": "hit", "full": 30}],
    "hints": ["区間のはしは，2 フレームまでずれても OK", "パスを受けてから，シュートまでの短い時間は，採点しない"]}
DIVING = {"kinds": [
    {"c": "T", "key": "takeoff", "name": "踏み切り", "mark": "踏", "what": "足が台からはなれる", "color": "#E37400", "fx": "jump", "snd": "hit", "full": 30},
    {"c": "K", "key": "rot", "name": "回転", "mark": "回", "seg": True, "what": "手で足をかかえて，体をたたんでいる間", "color": "#8430CE", "fx": "spin", "snd": "spin", "full": 40},
    {"c": "E", "key": "entry", "name": "入水", "mark": "入", "what": "手が水につく", "color": "#1A73E8", "fx": "splash", "snd": "splash", "full": 30}],
    "tol": 4, "hints": ["瞬間の印は，4 フレームまでずれても OK", "区間のはしは，2 フレームまでずれても OK"]}
M3 = [  # Mission 3 の Round（ノートブックでは，この順にセルがならぶ）．clip = 映像の名前（dir/clip.mp4），sport = None ならテニス（Hit・Bounce・落下地点・得点者）
    dict(key="m3_tennis", title="Round 1　テニス", dir="tennis", clip="r2", sport=None),
    dict(key="m3_soccer", title="Round 2　サッカー", dir="soccer", clip="rally", sport=SOCCER),
    dict(key="m3_diving", title="Round 3　飛び込み", dir="diving", clip="dive", sport=DIVING),
]
WORK = {}                         # 生徒が直した結果（m1，m2_badminton，m2_tennis，m2_pickleball，m3）

GREEN, RED, GREY = "#1B7F4B", "#B3261E", "#5F6368"
FONT = "font-family:Inter,'Hiragino Sans','Hiragino Kaku Gothic ProN','Noto Sans JP','Yu Gothic UI','Yu Gothic',Meiryo,system-ui,sans-serif"
PAPER = "background:#fff; color:#202124; border-radius:10px; padding:8px 16px; margin:6px 0; box-sizing:border-box"

NAMES = {
    "m1": ("Mission 1　選手", [("det", "選手を見つけた"), ("team", "チームの色")]),
    **{r["key"]: ("Mission 2　" + r["title"], [("pos", r["ball"] + "の位置"), ("shots", "つながった軌跡")]) for r in M2},
    **{r["key"]: ("Mission 3　" + r["title"], [(k["key"], f'{k["name"]}（{k["full"]} 点）') for k in r["sport"]["kinds"]] if r["sport"] else
                  [("hit", "Hit（30 点）"), ("bounce", "Bounce（30 点）"), ("land", "最後の落下地点（20 点）"), ("win", "得点者（20 点）")]) for r in M3},
}


# ───────────────────────────── 表示の小道具 ─────────────────────────────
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
    th = "".join(f'<th style="text-align:left; padding:6px 16px 6px 0; color:{GREY}; font-weight:600; white-space:nowrap">{h}</th>' for h in head)
    tr = "".join("<tr>" + "".join(f'<td style="text-align:left; padding:6px 16px 6px 0; border-top:1px solid #E0E0E0">{c}</td>' for c in r) + "</tr>" for r in rows)
    return (f'<table style="{FONT}; border-collapse:collapse; font-size:16px; line-height:1.6; margin:6px 0; color:#202124"><tr>{th}</tr>{tr}</table>'
            + (f'<div style="{FONT}; font-size:15px; color:{GREY}; margin:2px 0 8px; max-width:1000px">{note}</div>' if note else ""))


def _png(fig, dpi=110):
    import io
    import matplotlib.pyplot as plt
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=dpi, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def _data_url(path):
    kind = {".mp4": "video/mp4", ".jpg": "image/jpeg", ".png": "image/png"}[os.path.splitext(path)[1]]
    return f"data:{kind};base64," + base64.b64encode(open(path, "rb").read()).decode()


def _font():
    """図の中の日本語の字（L1 と同じ BIZ UDPGothic）"""
    try:
        import urllib.request
        import matplotlib.pyplot as plt
        from matplotlib import font_manager
        if not os.path.exists("font.ttf"):
            data = urllib.request.urlopen("https://github.com/google/fonts/raw/main/ofl/bizudpgothic/BIZUDPGothic-Regular.ttf", timeout=60).read()
            with open("font.ttf", "wb") as f:
                f.write(data)
        font_manager.fontManager.addfont("font.ttf")
        plt.rcParams.update({"font.family": "BIZ UDPGothic", "font.size": 13, "figure.dpi": 100})
    except Exception:
        pass


# ───────────────────────────── 保存（Google ドライブ） ─────────────────────────────
def _connect_drive(mount=True):
    """Colab なら Google ドライブにつなぎ，保存するファイルの場所を返す（つながらなければ None）"""
    try:
        from google.colab import drive
    except ImportError:
        return None
    if not os.path.isdir(DRIVE_ROOT + "/MyDrive"):
        if not mount:
            return None
        try:
            drive.mount(DRIVE_ROOT)
        except Exception as e:                       # 「許可」をしなかったときなど
            SAVE["error"] = str(e)
            return None
    try:
        os.makedirs(DRIVE_DIR, exist_ok=True)
    except Exception as e:
        SAVE["error"] = str(e)
        return None
    return os.path.join(DRIVE_DIR, SAVE_NAME)


def _read_json(p):
    try:
        d = json.load(open(p, encoding="utf-8"))
        return d if isinstance(d, dict) else None
    except Exception:
        return None


_BACKED = set()


def _save_work():
    """WORK をファイルに書く．途中で切れてもこわれないように，別の名前に書いてから入れかえる．
    この実行で初めて書く前に，前のファイルを .bak として残す"""
    path = SAVE["path"]
    if not path:
        return False
    WORK["version"] = 1
    WORK["updated"] = time.strftime("%Y-%m-%d %H:%M:%S")
    try:
        if path not in _BACKED and os.path.exists(path):
            shutil.copyfile(path, path + ".bak")
        _BACKED.add(path)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(WORK, f, ensure_ascii=False)
        os.replace(tmp, path)
        SAVE["error"] = None
        return True
    except Exception as e:
        SAVE["error"] = str(e)
        return False


def _edits(work, k):
    """その Mission を直した回数（保存がなければ -1）"""
    d = work.get(k)
    return int(d.get("n_edits") or 0) if isinstance(d, dict) else -1


def _merge_runtime(local):
    """Google ドライブにつなぐ前に，このランタイムの中のファイルに保存した結果があれば，ドライブの結果と合わせる．
    Mission ごとに，直した回数が多い方をとる．とらなかった方も消さずに，ドライブの別のファイルに残す．→ 知らせる文のリスト"""
    d = _read_json(local) if os.path.exists(local) else None
    if not d:
        return []
    _migrate(d)
    msgs, left = [], {}
    for k in NAMES:
        a, b = _edits(d, k), _edits(WORK, k)
        if a < 0 or d.get(k) == WORK.get(k):
            continue
        if a > b:
            if b > 0:
                left[k] = WORK[k]
            WORK[k] = d[k]
            msgs.append(f"{NAMES[k][0]}：つなぐ前に直した結果も，Google ドライブに入れました")
        elif a > 0:
            left[k] = d[k]
            msgs.append(f"{NAMES[k][0]}：Google ドライブにあった結果を使います")
    if left:
        name = "L3_annotation_" + time.strftime("%Y%m%d_%H%M%S") + ".json"
        try:
            with open(os.path.join(os.path.dirname(SAVE["path"]), name), "w", encoding="utf-8") as f:
                json.dump(left, f, ensure_ascii=False)
            msgs.append(f"使わなかった結果は，{name} に残しました")
        except Exception as e:
            SAVE["error"] = str(e)
            return msgs                                 # 残せなかったときは，ランタイムの中のファイルもそのまま置いておく
    if _save_work():
        os.replace(local, local + ".merged")            # 次に setup() を実行したとき，古い結果をもう一度まぜないように
    return msgs


def _where():
    if SAVE["drive"]:
        return "Google ドライブに自動で保存します．"
    return "Google ドライブにつないでいません．接続が切れると，直した結果は消えます．"


def _receive(s):
    d = json.loads(s)
    WORK[d["key"]] = d["value"]
    _migrate(WORK)                                      # 前の版の画面（Round がない Mission 2）から届いたとき
    ok = _save_work()
    t = time.strftime("%H:%M:%S")
    if ok and SAVE["drive"]:
        msg = f"Google ドライブに保存しました（{t}）"
    elif ok:
        msg = "Google ドライブに入っていません．「⬇ 保存」でファイルに残そう．"
    else:
        msg = f"保存できませんでした（{SAVE['error']}）．「⬇ 保存」でファイルに残そう．"
    return {"ok": True, "safe": bool(ok and SAVE["drive"]), "msg": msg}     # safe = Google ドライブに入った（False なら，編集画面が「⬇ 保存」を出す）


MEDIA_FILES = ("rugby/rugby.mp4", "badminton/rally.mp4", "tennis/m2.mp4", "pickleball/rally.mp4") + tuple(f"{q['dir']}/{q['clip']}.mp4" for q in M3)
CHUNK = 3 * 2 ** 18                                    # 768 KB ずつ（3 の倍数なので，base64 の区切りがきれい）


def _media_chunk(name, i):
    """編集画面が映像をインターネットから読めなかったときに，Python から少しずつ送る"""
    if name not in MEDIA_FILES:
        return {"error": "unknown file"}
    p = os.path.join(ROOT, name)
    size = os.path.getsize(p)
    n = max(1, -(-size // CHUNK))
    i = int(i)
    with open(p, "rb") as f:
        f.seek(i * CHUNK)
        data = f.read(CHUNK)
    return {"n": n, "i": i, "b64": base64.b64encode(data).decode()}


def _register():
    try:
        from google.colab import output
        from IPython.display import JSON
        output.register_callback("l3_save", lambda s: JSON(_receive(s)))
        output.register_callback("l3_ping", lambda wid: JSON({"ok": True, "where": _where()}))
        output.register_callback("l3_media", lambda name, i: JSON(_media_chunk(name, i)))
    except ImportError:
        pass
    import __main__

    def l3_save_b64(b):
        print("L3JSON:" + json.dumps(_receive(base64.b64decode(b).decode("utf-8")), ensure_ascii=False))
    __main__.l3_save_b64 = l3_save_b64


_SEEN = {}


def _sync():
    """編集画面の「⬇ 保存」で保存したファイル（l3_m1.json など）があれば読みこむ（Python に直接届かなかったときのため）"""
    got = []
    for p in sorted(set(glob.glob("l3_m*.json") + glob.glob("/content/l3_m*.json")), key=os.path.getmtime):
        if _SEEN.get(p) == os.path.getmtime(p):
            continue
        _SEEN[p] = os.path.getmtime(p)
        d = _read_json(p)
        if d and "key" in d and "value" in d:
            WORK[d["key"]] = d["value"]
            got.append(os.path.basename(p))
    if got:
        _migrate(WORK)
        _save_work()
        _say("info", "保存したファイルを読みこみました：" + "，".join(got))
    return got


def load_file():
    """編集画面の「⬇ 保存」で保存したファイル（l3_m1.json など）を，今すぐ読みこむ"""
    if not _sync():
        _say("ng", "新しい l3_m….json が見つかりません．左のファイル一覧（📁）に入れてから実行しよう．")


def reset(key=None):
    """直した結果を消して，AI の結果にもどす（key = "m1" / "m2" / "m3"，Round だけなら "m2_tennis"，"m3_soccer" など．書かなければ全部）"""
    for k in (list(NAMES) if key is None else [k for k in NAMES if k == key or k.startswith(key + "_")]):
        WORK.pop(k, None)
    _save_work()
    _say("info", "AI の結果にもどしました．Mission のセルをもう一度実行しよう．")


def _rescore():
    """前に「採点する」を押したときの点を，今の正解データで計算し直す（正解データや採点のしかたを直したあとに，前の点が残らないように）"""
    for k in NAMES:
        if not isinstance(WORK.get(k), dict):                       # まだない，または，こわれている
            WORK.pop(k, None)
            continue
        sc = WORK[k].get("scored")
        if not sc:
            continue
        try:
            if k == "m1":
                sc["state"] = {**ai_answer(k), **sc["state"]}      # 前の結果にないフレームは，AI の答えのまま（編集画面と同じ）
            sc["score"] = score(k, sc["state"])
        except Exception:                                           # 読めない結果は，まだ採点していないことにする
            del WORK[k]["scored"]


def _migrate(work):
    """Round がなかった前の版の Mission 2（バドミントンだけ）の結果 {"m2": {"xy": [...]}} を，Round 1 の結果 "m2_badminton" にする．
    見えない = None は -1 に．Round 1 の結果がもうあるときは，そのまま（前の版の結果は _set_aside_old が別のファイルに残す）"""
    w = work.get("m2") if isinstance(work, dict) else None
    if not (isinstance(w, dict) and isinstance(w.get("xy"), list)) or M2[0]["key"] in work:
        return
    one = lambda xy: [p if isinstance(p, list) and len(p) >= 2 else -1 for p in xy] if isinstance(xy, list) else xy      # noqa: E731
    w["xy"] = one(w["xy"])
    sc = w.get("scored")
    if isinstance(sc, dict):
        sc["state"] = one(sc.get("state"))
    work[M2[0]["key"]] = work.pop("m2")


def _old_marks(key, w):
    """区間にする前（2026-12-22 の昼まで）のサッカーと飛び込みの結果か：区間の種類なのに e（おわり）がない，瞬間の種類なのに e がある，ない種類がある"""
    sp = next((q["sport"] for q in M3 if q["key"] == key), None)
    if not sp or not isinstance(w, dict):
        return False
    seg = {x["c"]: bool(x.get("seg")) for x in sp["kinds"]}
    sc = w.get("scored")
    for rounds in (w.get("rounds"), sc.get("state") if isinstance(sc, dict) else None):
        if not isinstance(rounds, dict):
            continue
        for r in rounds.values():
            for e in (r.get("ev") or []) if isinstance(r, dict) else []:
                if not isinstance(e, dict) or e.get("c") not in seg or seg[e["c"]] != ("e" in e):
                    return True
    return False


def _set_aside_old():
    """前の版の結果で，いまの課題には使えないもの（Round がなかった Mission 2 の残り，テニスだけだった Mission 3，ラグビーの球，フェイント，
    区間にする前のサッカーと飛び込み）は，消さずに別のファイルに移してから，はじめからにする"""
    if "m2" in WORK and not isinstance(WORK["m2"], dict):     # こわれていて読めない前の版の Mission 2
        del WORK["m2"]
    old = {k: WORK[k] for k in ("m2", "m3") if isinstance(WORK.get(k), dict)}      # "m3" = 2026-12-22 より前の Mission 3（テニス 3 つ）
    old.update({q["key"]: WORK[q["key"]] for q in M3 if _old_marks(q["key"], WORK.get(q["key"]))})
    if not old:
        return
    name = "L3_annotation_old_" + time.strftime("%Y%m%d_%H%M%S") + ".json"
    try:
        with open(os.path.join(os.path.dirname(SAVE["path"]), name), "w", encoding="utf-8") as f:
            json.dump(old, f, ensure_ascii=False)
    except Exception as e:                              # 残せなかったときは，そのまま（次の保存で .bak に残る）
        SAVE["error"] = str(e)
    for k in old:
        del WORK[k]


# ───────────────────────────── 準備 ─────────────────────────────
def _load(path):
    return json.load(open(path, encoding="utf-8"))


def setup(base=None, drive=True, quiet=False):
    """データを読みこみ，Google ドライブにつなぎ，前回の続き（直した結果）を読みこむ．
    base：課程のリポジトリの URL（.../video-clips/annotation）．Colab では，編集画面は映像をそこから読む（ノートブックが重くならないように）．
    環境変数 L3_LOCAL があるとき（先生の手元）は，映像を編集画面に埋めこむ"""
    MEDIA["base"] = None if (not base or os.environ.get("L3_LOCAL")) else _raw(base)
    for box, *path in ((META_R, RUGBY, "meta.json"), (GT1, RUGBY, "gt_m1.json"), (AI1, RUGBY, "ai_m1.json"), (META_B, BADMINTON, "meta.json"), (META_P, PICKLE, "meta.json"),
                       (META_T, TENNIS, "meta.json")):
        box.clear(); box.update(_load(os.path.join(*path)))
    for box in (META3, GT3, AI3, FX3):
        box.clear()
    for q in M3:
        d, k, c = os.path.join(ROOT, q["dir"]), q["key"], q["clip"]
        g, a, x = (_load(os.path.join(d, n)) for n in ("gt_m3.json", "ai_m3.json", "fx_m3.json"))
        if "rounds" in g:                                      # テニス：1 つのファイルに，いくつかの映像の分
            g, a, x = g["rounds"][c], a["rounds"][c], x["rounds"][c]
        m = META_T if q["dir"] == "tennis" else _load(os.path.join(d, "meta.json"))
        one = next((dict(v) for v in m.get("clips") or [] if v["key"] == c), None) or {"n_frames": m["n_frames"], "fps": m["fps"]}
        GT3[k], AI3[k], FX3[k], META3[k] = g, a, x, dict(one, key=c, title=q["title"], size=m["size"])
    GT2.clear(); AI2.clear()
    for q in M2:
        d = os.path.join(ROOT, os.path.dirname(q["video"]))
        GT2[q["key"]], AI2[q["key"]] = _load(os.path.join(d, "gt_m2.json")), _load(os.path.join(d, "ai_m2.json"))
    unsaved = {k: v for k, v in WORK.items() if k in NAMES} if SAVE["error"] and SAVE["path"] else {}      # ファイルに書けなかった結果は，メモリにしかない
    SAVE["error"] = None
    p = _connect_drive(mount=drive)
    SAVE["drive"] = p is not None
    SAVE["path"] = p or os.path.abspath(SAVE_NAME)
    WORK.clear()
    got = None
    for cand in (SAVE["path"], SAVE["path"] + ".bak"):
        if os.path.exists(cand):
            d = _read_json(cand)
            if d is not None:
                WORK.update(d)
                got = cand
                break
    _migrate(WORK)
    for k, v in unsaved.items():
        if _edits({k: v}, k) > _edits(WORK, k):
            WORK[k] = v
    moved = _merge_runtime(os.path.abspath(SAVE_NAME)) if SAVE["drive"] else []
    _register()
    _font()
    _sync()
    _set_aside_old()
    _rescore()
    if quiet:
        return
    if SAVE["drive"]:
        _say("ok", "準備ができました．直した結果は，Google ドライブ（<b>マイドライブ/sports-analytics-intro</b>）に自動で保存されます．"
             + ("<br>前回のつづきから始まります．" if got and any(k in WORK for k in NAMES) else ""))
    else:
        _say("ng", "Google ドライブにつないでいません．もう一度このセルを実行して，「許可」しよう．<br>つながないと，接続が切れたときに，直した結果が消えます．"
             + ("（" + SAVE["error"] + "）" if SAVE["error"] else ""))
    if moved:
        _say("info", "．<br>".join(moved) + "．")


# ───────────────────────────── 編集画面 ─────────────────────────────
def _raw(base):
    """github.com/<人>/<リポジトリ>/raw/main/... → raw.githubusercontent.com/<人>/<リポジトリ>/main/...（よそのページからも読める場所）"""
    if base.startswith("https://github.com/") and "/raw/" in base:
        head, tail = base[len("https://github.com/"):].split("/raw/", 1)
        return "https://raw.githubusercontent.com/" + head + "/" + tail
    return base


def _media(names):
    """{編集画面の中の名前: ファイル}（ファイルは assets/public からの場所）→ 編集画面にわたす MEDIA"""
    if MEDIA["base"]:
        return {k: MEDIA["base"].rstrip("/") + "/" + f for k, f in names.items()}
    return {k: _data_url(os.path.join(ROOT, f)) for k, f in names.items()}


def _widget(data, media):
    try:                                                # Colab では，背の高い出力は枠の中のスクロールになる．編集画面は全体を見せる
        from google.colab import output
        output.no_vertical_scroll()
    except Exception:
        pass
    html = open(os.path.join(HERE, "widgets", "annotate.html"), encoding="utf-8").read()
    html = html.replace("/*__BRIDGE__*/", open(os.path.join(HERE, "widgets", "_bridge.js"), encoding="utf-8").read())
    for key, value in (("__ID__", uuid.uuid4().hex[:8]), ("__MEDIA__", json.dumps(media)),
                       ("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"))):
        html = html.replace(key, value)
    display(HTML(html))                                 # 何も返さない（返すと，セルの下に HTML の文字がそのまま出てしまう）


def _need_setup():
    if not META_R:
        setup(quiet=True)


def mission1_data():
    _need_setup()
    return dict(mode="players", title="Mission 1　選手全員を，チームの色の枠でかこもう", size=META_R["size"], fps=META_R["fps"],
                n_frames=META_R["n_frames"], keys=META_R["keys_m1"], ai={"frames": AI1["frames"]}, gt=GT1, state=WORK.get("m1"),
                save_key="m1", where=_where())


def _round(n):
    """mission2(1) / mission2("m2_tennis") / mission2("tennis") → M2 の 1 つ"""
    for i, q in enumerate(M2):
        if n in (i + 1, str(i + 1), q["key"], q["key"][3:]):
            return i, q
    raise ValueError(f"Round は 1〜{len(M2)} です")


def _m2meta(key):
    return {"m2_badminton": META_B, "m2_tennis": META_T.get("m2") or {}, "m2_pickleball": META_P}[key]


def _jump(gt):
    """グラフで「ジャンプ」とみなす動き（1 フレームで何 px）：正解のボールのいちばん速い動きの 1.15 倍（80 px より小さくはしない）"""
    c = [((g[0] + g[2]) / 2, (g[1] + g[3]) / 2) if isinstance(g, list) else None for g in gt["seg"]]
    d = [((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5 for a, b in zip(c, c[1:]) if a and b]
    return max(80, round(1.15 * max(d))) if d else 140


def mission2_data(n=1):
    _need_setup()
    i, q = _round(n)
    m, k = _m2meta(q["key"]), q["key"]
    return dict(mode="track", title=f"Mission 2　{q['title']}：{q['ball']}の軌跡を完成させよう", size=m["size"], fps=m["fps"], n_frames=m["n_frames"],
                ball=q["ball"], axis=q["axis"], jump=_jump(GT2[k]), next=M2[i + 1]["title"] if i + 1 < len(M2) else "考えよう",
                ai={"xy": AI2[k]["xy"]}, gt=GT2[k], state=WORK.get(k), save_key=k, where=_where())


def _round3(n):
    """mission3(1) / mission3("m3_soccer") / mission3("soccer") → M3 の 1 つ"""
    for i, q in enumerate(M3):
        if n in (i + 1, str(i + 1), q["key"], q["key"][3:]):
            return i, q
    raise ValueError(f"Round は 1〜{len(M3)} です")


def mission3_data(n=1):
    _need_setup()
    i, q = _round3(n)
    k, c, m = q["key"], q["clip"], META3[q["key"]]
    clip = {a: b for a, b in m.items() if a != "size"}
    d = dict(mode="manga", title=f"Mission 3　{q['title']}：マンガにしよう！", size=m["size"], clips=[clip], ai={c: AI3[k]}, gt={c: GT3[k]}, fx={c: FX3[k]},
             next=M3[i + 1]["title"] if i + 1 < len(M3) else "最後に：AI と，くらべよう", state=WORK.get(k), save_key=k, where=_where())
    if q["sport"]:
        d["sport"] = q["sport"]
    return d


def mission1():
    """Mission 1：選手の枠とチームの色を直す画面"""
    _sync()
    names = {"video": "rugby/rugby.mp4"}
    _widget(dict(mission1_data(), media_names=names), _media(names))


def mission2(n=1):
    """Mission 2 の Round n（1 = バドミントン，2 = テニス，3 = ピックルボール）：ボールの位置を 1 フレームずつ直して，軌跡を完成させる画面"""
    _sync()
    names = {"video": _round(n)[1]["video"]}
    _widget(dict(mission2_data(n), media_names=names), _media(names))


def mission3(n=1):
    """Mission 3 の Round n（1 = テニス，2 = サッカー，3 = 飛び込み）：AI の印（できごとの種類とタイミング）を直して，マンガの効果をつける画面"""
    _sync()
    q = _round3(n)[1]
    names = {q["clip"]: f"{q['dir']}/{q['clip']}.mp4"}
    _widget(dict(mission3_data(n), media_names=names), _media(names))


# ───────────────────────────── 採点（Python） ─────────────────────────────
def ai_answer(key):
    """AI の結果を，採点する形にしたもの（編集画面の JavaScript と同じ）"""
    _need_setup()
    if key == "m1":
        return {str(k): [[b[0], b[1], b[2], b[3], str(b[4]), b[5]] for b in AI1["frames"][k]] for k in META_R["keys_m1"]}
    if key in AI2:
        return [list(p) if isinstance(p, list) else -1 for p in AI2[key]["xy"]]
    r, q = AI3[key], _round3(key)[1]
    return {q["clip"]: {"ev": [{k: e[k] for k in ("f", "e", "c") if k in e} for e in r["ev"]], "land": r.get("land"), "win": r.get("win")}}      # 区間は e（おわり）も


def score(key, ans):
    _need_setup()
    if key == "m1":
        return SC.score_m1(GT1, ans)
    if key in GT2:
        return SC.score_m2(GT2[key], ans)
    q = _round3(key)[1]
    return SC.score_m3({q["clip"]: GT3[key]}, ans, q["sport"])


def _mean(sc, key):
    """編集画面 1 つの点数（Mission 1 と Mission 2 の Round は項目の平均，Mission 3 は採点した Round の平均）"""
    return sc["total"] if key in GT3 else SC.mean(sc[k] for k, _ in NAMES[key][1])


def _lines(xy):
    """丸がないフレームで切った，線のかたまり"""
    out = [[]]
    for p in xy:
        if isinstance(p, list):
            out[-1].append(p)
        elif out[-1]:
            out.append([])
    return [q for q in out if q]


def _show_track(key, mine):
    """Mission 2 の Round の軌跡を，AI（直す前）と あなた（直した後）で並べて見せる"""
    import cv2
    import matplotlib.pyplot as plt
    q = _round(key)[1]
    cap = cv2.VideoCapture(os.path.join(ROOT, q["video"]))
    ok, im = cap.read()
    cap.release()
    if not ok:
        return
    size = _m2meta(key)["size"]
    fig, axs = plt.subplots(1, 2, figsize=(13, 3.95))
    for ax, xy, name, col in ((axs[0], ai_answer(key), "AI（直す前）", "#FFD400"), (axs[1], mine, "あなた（直した後）", "#00E676")):
        ax.imshow((im[:, :, ::-1] * 0.5).astype("uint8"))
        for p in _lines(xy):
            ax.plot([a[0] for a in p], [a[1] for a in p], color=col, lw=1.8, solid_joinstyle="round")
        ax.set_xlim(0, size[0]); ax.set_ylim(size[1], 0); ax.axis("off"); ax.set_title(q["title"].split("　")[-1] + "：" + name, fontsize=15)
    fig.subplots_adjust(left=0, right=1, top=0.9, bottom=0, wspace=0.03)
    _show(f'<img src="{_png(fig)}" style="max-width:100%">')


def _late(key, w, sc):
    """採点のあとに，答えが変わったか"""
    now = w.get("boxes") if key == "m1" else w.get("xy") if key in GT2 else {k: v for k, v in (w.get("rounds") or {}).items() if k in sc["state"]}
    return now != sc["state"]


def _unit(key):
    """1 つの編集画面（Mission 1，Mission 2 の Round，Mission 3）の点 → (AI, あなた（まだなら None），注意の文，編集画面と Python の点がちがうか)"""
    title, metrics = NAMES[key]
    w = WORK.get(key) or {}
    sc = w.get("scored")
    full, notes = ai_answer(key), []
    ai = score(key, full)
    mine = score(key, sc["state"]) if sc and sc.get("state") is not None else None
    odd = bool(mine and sc.get("score") and any(abs(float(sc["score"].get(k, -1)) - mine[k]) > 0.05 for k, _ in metrics))      # 編集画面（JavaScript）の点と同じはず
    if mine is not None and w.get("n_edits", 0) > sc.get("at", 0) and _late(key, w, sc):
        notes.append(f"{title}：採点のあとに直したところは，入っていません")
    return ai, mine, notes, odd


def report():
    """AI と あなた（最後に「採点する」を押したときの結果）をくらべる．Mission 2 と Mission 3 は，採点した Round の平均"""
    _need_setup()
    _sync()
    rows, detail, bars, notes, odd = [], [], [], [], []
    diff = lambda a, m: "" if m is None else f'{"+" if m - a > 0 else ""}{SC._r1(m - a):.1f}'      # noqa: E731

    def row(title, a_m, m_m):
        if m_m is None:
            rows.append([title, f"{a_m:.1f}", "—", "まだ採点していません"])
        else:
            d = SC._r1(m_m - a_m)
            col = GREEN if d > 0 else RED if d < 0 else GREY
            rows.append([title, f"{a_m:.1f}", f"<b>{m_m:.1f}</b>", f'<b style="color:{col}">{"+" if d > 0 else ""}{d:.1f}</b>'])
        bars.append((title.replace("　", "\n"), a_m, m_m))

    for mission in ("m1", "m2", "m3"):
        if mission in ("m2", "m3"):
            title, us = ("Mission 2　ボール", [(q["key"], _unit(q["key"])) for q in M2]) if mission == "m2" else ("Mission 3　動作", [(q["key"], _unit(q["key"])) for q in M3])
            for k, u in us:
                notes += u[2]
                odd += [NAMES[k][0]] if u[3] else []
            done = [(k, u) for k, u in us if u[1] is not None]
            if done and len(done) < len(us):
                notes.append(f"{title}：" + "，".join(NAMES[k][0].split("　")[1] for k, _ in done) + " だけの点数です")
            row(title, SC.mean(_mean(u[0], k) for k, u in (done or us)), SC.mean(_mean(u[1], k) for k, u in done) if done else None)
            for i, (k, u) in enumerate(us):
                a, m = _mean(u[0], k), None if u[1] is None else _mean(u[1], k)
                detail.append([title if i == 0 else "", NAMES[k][0].split("　", 1)[1], f"{a:.1f}", "—" if m is None else f"{m:.1f}", diff(a, m)])
            continue
        title, metrics = NAMES[mission]
        ai, mine, nt, od = _unit(mission)
        notes += nt
        odd += [title] if od else []
        row(title, _mean(ai, mission), None if mine is None else _mean(mine, mission))
        for k, name in metrics:
            detail.append([title if k == metrics[0][0] else "", name, f"{ai[k]:.1f}", "—" if mine is None else f"{mine[k]:.1f}", "" if mine is None else diff(ai[k], mine[k])])
    _show(_table(["", "AI（直す前）", "あなた（直した後）", "差"], rows,
                 "<br>".join(["100 点満点"] + notes + ([f"（{'，'.join(odd)}：編集画面と Python の計算がちがいます．先生に知らせてください）"] if odd else []))))
    try:
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(figsize=(7.2, 3.4))
        xs = range(len(bars))
        ax.bar([x - 0.2 for x in xs], [b[1] for b in bars], width=0.38, color="#9AA0A6", label="AI（直す前）")
        ax.bar([x + 0.2 for x in xs], [b[2] or 0 for b in bars], width=0.38, color="#1B7F4B", label="あなた（直した後）")
        for x, b in zip(xs, bars):
            ax.text(x - 0.2, b[1] + 1.5, f"{b[1]:.0f}", ha="center", fontsize=12)
            if b[2] is not None:
                ax.text(x + 0.2, b[2] + 1.5, f"{b[2]:.0f}", ha="center", fontsize=12)
        ax.set_xticks(list(xs)); ax.set_xticklabels([b[0] for b in bars])
        ax.set_ylim(0, 108); ax.set_ylabel("点（100 点満点）")
        ax.spines[["top", "right"]].set_visible(False)
        ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.22), ncol=2)
        _show(f'<img src="{_png(fig)}" style="max-width:100%">')
    except Exception:
        pass
    for q in M2:                                        # Mission 2 の軌跡（採点した Round）
        w = (WORK.get(q["key"]) or {}).get("scored")
        if w and w.get("state"):
            try:
                _show_track(q["key"], w["state"])
            except Exception:
                pass
    _show(_table(["", "項目", "AI", "あなた", "差"], detail))
