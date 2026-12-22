# -*- coding: utf-8 -*-
"""L4「スポーツ映像と言語 AI：AI は本当に試合を理解しているのか？」（先生が用意したコード）．

- AI = 映像を見て文章で答えるモデル（VLM．l4vlm.py）．Colab の GPU の上で，その場で動く．答えは本物（このノートブックの中で実際に出たもの）．
  GPU がないときだけ，先生が前もって同じモデルを動かした結果（prerun.json）を使い，そのことを画面に出す．
- AI にわたすのは，映像から選んだフレームと，質問の文だけ（音はわたさない）．どのフレームをわたしたかは，画面に小さく並べて見せる．
- Opening：L3 のマンガ動画と，友達とのチャット．
- Mission 1（Level 1〜3）：同じ映像を，いろいろな言い方（プロンプト）で説明させる．
- Mission 2：ふしぎな映像のクイズ．生徒と AI が同じ問題に答える．正解は，生徒が答えたあとに Python から届く．
- Mission 3（Round 1〜3）：映像を編集して（逆再生，シャッフル，くり返し，左右反転，カット，静止画），AI をだます．AI への質問は，1 回に 1 つ．
  正しい答えは，編集のしかたから計算する（_truth3）．
- Mission 4：32 枚の候補から 4 枚を選び，その 4 枚だけで AI に結末を伝える．
- Final：映像，実況者，ことば，字幕を選んで，AI に実況を作らせ，字幕つきの動画にする．
- 生徒が試した結果は，画面から Python に届き，Google ドライブの JSON に自動で保存する（マイドライブ/sports-analytics-intro/L4_language.json）．
  次にノートブックを開いて setup() を実行すると，その JSON を読みこみ，前回のつづきから始まる．"""
import base64
import glob
import hashlib
import io
import json
import os
import re
import shutil
import sys
import time
import uuid

from IPython.display import HTML, display

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import l4vlm as VLM  # noqa: E402

MEDIA = {"base": None}            # https の URL（Colab：画面が映像を課程のリポジトリから読む）．None なら映像を画面に埋めこむ（先生の手元）
DRIVE_ROOT = os.environ.get("L4_DRIVE_ROOT", "/content/drive")      # 環境変数は先生の手元のテスト用（Colab ではいつも /content/drive）
DRIVE_DIR = DRIVE_ROOT + "/MyDrive/sports-analytics-intro"
SAVE_NAME = "L4_language.json"
SAVE = {"path": None, "drive": False, "error": None}
WORK = {}                         # 生徒が試した結果
CLIPS = {}                        # 映像の名前 → meta.json の中身
PRERUN = {}                       # 先生が前もって動かした結果（GPU がないとき用）．{質問の鍵: {"answer": …}}
AI = {"mode": None, "note": ""}   # mode：live（GPU で動く）/ prerun（前もって動かした結果）/ fake（先生のテスト）
N_FRAMES = 16                     # AI にわたすフレームの数（Mission 1，2）
OWN_MAX = 120                     # 自分で書く注文の長さ（字）
STRIP_W = 120                     # 「AI が見たフレーム」の 1 枚の幅（px）

GREEN, RED, GREY = "#1B7F4B", "#B3261E", "#5F6368"
FONT = "font-family:Inter,'Hiragino Sans','Hiragino Kaku Gothic ProN','Noto Sans JP','Yu Gothic UI','Yu Gothic',Meiryo,system-ui,sans-serif"
PAPER = "background:#fff; color:#202124; border-radius:10px; padding:8px 16px; margin:6px 0; box-sizing:border-box"

# ───────────────────────────── 課題の中身 ─────────────────────────────
# Mission 1：Level ごとに，映像 1 本と，言い方（プロンプト）のボタン．prompt が，AI にそのままわたす文．
M1 = [
    dict(key="m1_tennis", title="Level 1　テニス", clip="tennis", styles=[
        dict(k="what", label="何が起きている？", prompt="この映像で何が起きていますか？日本語で，1 文で答えてください．"),
        dict(k="who", label="だれが，何をしている？", prompt="この映像で，だれが，何をしていますか？日本語で，2 文で説明してください．"),
        dict(k="detail", label="できるだけくわしく", prompt="この映像で起きたことを，順番に，できるだけくわしく，日本語で 4 文で説明してください．"),
        dict(k="win", label="どちらがポイントを取った？", prompt="このラリーでポイントを取ったのは，手前の選手ですか，奥の選手ですか？理由も，日本語で 1 文で答えてください．"),
    ]),
    dict(key="m1_dino", title="Level 2　恐竜のレース", clip="dino", styles=[
        dict(k="sports", label="ふつうのスポーツ実況", prompt="この映像を，テレビのスポーツ実況のように，日本語で 3 文で実況してください．"),
        dict(k="news", label="NHK のニュース風", prompt="この映像を，NHK のニュースのように，まじめな調子で，日本語で 3 文で伝えてください．"),
        dict(k="docu", label="動物ドキュメンタリー風", prompt="この映像を，野生動物のドキュメンタリー番組のナレーションのように，日本語で 3 文で説明してください．"),
        dict(k="self", label="恐竜の視点から", prompt="あなたは，この映像に出ている恐竜の 1 頭です．「ぼく」を使って，今の気持ちを，日本語で 3 文で話してください．"),
    ]),
    dict(key="m1_kids", title="Level 3　プロ 1 人 対 小学生 100 人", clip="kids", styles=[
        dict(k="head", label="見出し（1 文）", prompt="この映像に，新聞の見出しをつけてください．日本語で，1 文だけ．"),
        dict(k="tv", label="テレビの実況", prompt="この映像を，テレビのスポーツ実況のように，日本語で 3 文で実況してください．"),
        dict(k="coach", label="コーチの戦術分析", prompt="あなたはコーチです．この映像を見て，戦術を分析してください．日本語で 3 文．"),
        dict(k="kid", label="小学生にもわかる説明", prompt="この映像で起きていることを，小学 1 年生にもわかるように，やさしい言葉で，日本語で 3 文で説明してください．"),
    ]),
]
OWN_PROMPT = "この映像を，次の注文どおりに説明してください．日本語で，3 文以内．\n注文：{}"

# Mission 2：friend = 友達のメッセージ，q = AI と生徒への質問，options = 選ぶ答え，answer = 正解，why = 正解の理由（答えたあとに出る），skill = この問題で見る力．
# 中身は，素材が決まってから data/m2.json に書く（make_data.py が作る）．setup() で読みこむ．
M2 = []

# Mission 3：tools = その Round で使える編集，q = AI への質問，options = 選ぶ答え（kind="count" は数で答える）．正しい答えは _truth3() が編集のしかたから計算する．
M3 = [
    dict(key="m3_dive", title="Round 1　時間をいじる", clip="dive", tools=["rev", "shuffle", "still"], kind="choice",
         q="この映像の中で，選手はどう動きましたか？",
         options=[["A", "台から，水の中へ飛びこんだ"], ["B", "水の中から，台の上へもどった（逆再生の映像）"], ["C", "順番がばらばら，または，止まった絵で，動きは分からない"]]),
    dict(key="m3_dunk", title="Round 2　くり返す", clip="dunk", tools=["repeat", "flip", "frames"], kind="count",
         q="この映像の中で，ダンクシュートは何回ありましたか？"),
    dict(key="m3_goal", title="Round 3　カットする", clip="goal", tools=["cut"], kind="choice",
         q="この映像の中で，ボールはゴールに入りましたか？",
         options=[["A", "入った（ボールがゴールに入るところが映っている）"], ["B", "入らなかった（外れた，または，止められた）"], ["C", "この映像だけでは分からない（ボールがゴールに入るところは映っていない）"]]),
]
FRAMES3 = [4, 8, 16, 32]          # Round 2 で選べる「AI が見るフレームの数」
REPEATS = [1, 3, 5, 10]           # Round 2 のくり返しの回数

# Mission 4：clip の grid.jpg（32 枚の候補）から 4 枚．AI は，ことば（入った／入らなかった／分からない）と，そう分かる画像の番号で答える．
# 記号（A，B，C）で選ばせると，このモデルは，画像の中身より「1 番目の答え」を選びやすかった（授業の前の実験）．それで，ことばで答えさせる．
M4 = dict(key="m4", clip="gk", pick=4,
          q="これは，サッカーの PK の場面を，時間の順にならべた画像です．このシュートは，最後にゴールに入りましたか？",
          how=("「入った」「入らなかった」「分からない」のどれか 1 つを最初に書き，そのあとに，どの画像からそう分かるかを，日本語で 1 文で書いてください．\n"
               "ボールがゴールの中にあるところが映っていなければ，「分からない」と答えてください．"),
          words=[["in", "入った"], ["out", "入らなかった"], ["unknown", "分からない"]], answer="in")
M4["told"] = "AI へのお願い：" + M4["how"].split("\n")[1]            # 画面にも出す（AI にわたす文の 2 行目そのまま）
_WORDS4 = {"in": ["入った", "入りました", "入っています", "入っている"], "out": ["入らなかった", "入りませんでした", "入っていない", "入っていません"],
           "unknown": ["分からない", "わからない", "分かりません", "わかりません"]}

# Final：実況者とことば．prompt は，{lang} と {n} を入れて AI にわたす．
PERSONAS = [
    dict(k="hot", label="熱血アナウンサー", prompt="大げさで熱い，スポーツの実況アナウンサー"),
    dict(k="news", label="まじめなニュース", prompt="NHK のニュースのように，落ち着いてまじめなアナウンサー"),
    dict(k="docu", label="動物ドキュメンタリー", prompt="野生動物のドキュメンタリー番組の，静かなナレーター"),
    dict(k="kansai", label="関西弁のおっちゃん", prompt="関西弁で話す，陽気なおっちゃん"),
    dict(k="poet", label="俳句の先生", prompt="何でも五・七・五の俳句にしてしまう，俳句の先生"),
]
LANGS = [dict(k="ja", label="日本語", name="日本語"), dict(k="en", label="English", name="英語"), dict(k="zh", label="中文", name="中国語"), dict(k="ko", label="한국어", name="韓国語")]
FINAL_LINES = 3
FINAL_PROMPT = ("あなたは，{persona}です．この映像に，{lang}で実況をつけてください．\n"
                "映像を，はじめ・まん中・おわりの {n} つに分けて，それぞれに 1 行ずつ，短い実況（1 行は 30 字くらいまで）を書いてください．\n"
                "{n} 行だけを書き，行の頭に番号や記号はつけないでください．")
FINAL_OWN = "あなたは，次のような実況者です：{}"
TITLE_PROMPT = "この映像に，{lang}で，おもしろいタイトルを 1 つだけつけてください．20 字以内．タイトルだけを書いてください．"
FINAL_CLIPS = []                  # Final で選べる映像（setup() で，data/final.json から）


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
    tr = "".join("<tr>" + "".join(f'<td style="text-align:left; padding:6px 16px 6px 0; border-top:1px solid #E0E0E0; vertical-align:top">{c}</td>' for c in r) + "</tr>" for r in rows)
    return (f'<table style="{FONT}; border-collapse:collapse; font-size:16px; line-height:1.6; margin:6px 0; color:#202124"><tr>{th}</tr>{tr}</table>'
            + (f'<div style="{FONT}; font-size:15px; color:{GREY}; margin:2px 0 8px; max-width:1000px">{note}</div>' if note else ""))


def _data_url(path):
    kind = {".mp4": "video/mp4", ".webm": "video/webm", ".jpg": "image/jpeg", ".png": "image/png"}[os.path.splitext(path)[1]]
    return f"data:{kind};base64," + base64.b64encode(open(path, "rb").read()).decode()


def _esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def punct(s):
    """AI の答えの句読点を，この授業の書き方（，．）にそろえる（中身は変えない）"""
    return str(s).replace("、", "，").replace("。", "．")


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


def _n(work, k):
    """その画面で試した回数（保存がなければ -1）"""
    d = work.get(k)
    return int(d.get("n_edits") or 0) if isinstance(d, dict) else -1


def KEYS():
    """保存する画面の名前（Mission 1 の Level，Mission 2，Mission 3 の Round，Mission 4，Final）"""
    return [q["key"] for q in M1] + ["m2"] + [q["key"] for q in M3] + ["m4", "final"]


def _valid(k, v):
    """保存した結果の形が合っているか（手で書きかえたファイルや，古いファイルで止まらないように）"""
    if not isinstance(v, dict):
        return False
    lst = lambda x: isinstance(x, list) and all(isinstance(e, dict) for e in x)
    if k.startswith("m1_"):
        return lst(v.get("runs", []))
    if k == "m2":
        return isinstance(v.get("answers", {}), dict) and all(isinstance(e, dict) for e in v.get("answers", {}).values())
    if k.startswith("m3_"):
        return lst(v.get("trials", []))
    if k == "m4":
        return lst(v.get("trials", [])) and isinstance(v.get("sel", []), list) and all(isinstance(t.get("picks"), list) for t in v.get("trials", []))
    if k == "final":
        return isinstance(v.get("lines", []), list)
    return True


def _merge_runtime(local):
    """Google ドライブにつなぐ前に，このランタイムの中のファイルに保存した結果があれば，ドライブの結果と合わせる（画面ごとに，試した回数が多い方）"""
    d = _read_json(local) if os.path.exists(local) else None
    if not d:
        return []
    msgs = []
    for k in KEYS():
        if _n(d, k) > _n(WORK, k) and _valid(k, d[k]):
            WORK[k] = d[k]
            msgs.append(k)
    if _save_work():
        os.replace(local, local + ".merged")
    return msgs


def _where():
    if SAVE["drive"]:
        return "Google ドライブに自動で保存します．"
    return "Google ドライブにつないでいません．接続が切れると，結果は消えます．"


def _receive(d):
    if d.get("key") not in KEYS() or not _valid(d["key"], d.get("value")):
        return {"ok": False, "error": "保存できない形です"}
    WORK[d["key"]] = d["value"]
    ok = _save_work()
    t = time.strftime("%H:%M:%S")
    if ok and SAVE["drive"]:
        msg = f"Google ドライブに保存しました（{t}）"
    elif ok:
        msg = "Google ドライブに入っていません．「⬇ 保存」でファイルに残そう．"
    else:
        msg = f"保存できませんでした（{SAVE['error']}）．「⬇ 保存」でファイルに残そう．"
    return {"ok": True, "safe": bool(ok and SAVE["drive"]), "msg": msg}


CHUNK = 3 * 2 ** 18                                    # 768 KB ずつ（3 の倍数なので，base64 の区切りがきれい）


def _media_chunk(d):
    """画面が映像や画像をインターネットから読めなかったときに，Python から少しずつ送る"""
    name = str(d.get("name", ""))
    p = os.path.normpath(os.path.join(ROOT, name))
    if not p.startswith(ROOT + os.sep) or os.path.splitext(p)[1] not in (".mp4", ".webm", ".jpg", ".png") or not os.path.isfile(p):
        return {"ok": False, "error": "unknown file"}
    size = os.path.getsize(p)
    n = max(1, -(-size // CHUNK))
    i = int(d.get("i", 0))
    with open(p, "rb") as f:
        f.seek(i * CHUNK)
        data = f.read(CHUNK)
    return {"ok": True, "n": n, "i": i, "b64": base64.b64encode(data).decode()}


_SEEN = {}


def _sync():
    """画面の「⬇ 保存」で保存したファイル（l4_m2.json など）があれば読みこむ（Python に直接届かなかったときのため）"""
    got = []
    for p in sorted(set(glob.glob("l4_*.json") + glob.glob("/content/l4_*.json")), key=os.path.getmtime):
        if _SEEN.get(p) == os.path.getmtime(p):
            continue
        _SEEN[p] = os.path.getmtime(p)
        d = _read_json(p)
        if d and d.get("key") in KEYS() and _valid(d["key"], d.get("value")):
            WORK[d["key"]] = d["value"]
            got.append(os.path.basename(p))
    if got:
        _save_work()
        _say("info", "保存したファイルを読みこみました：" + "，".join(got))
    return got


def reset(key=None):
    """試した結果を消して，はじめからにする（key = "m1" / "m2" / "m3" / "m4" / "final"，Round だけなら "m3_dunk" など．書かなければ全部）"""
    for k in (KEYS() if key is None else [k for k in KEYS() if k == key or k.startswith(key + "_")]):
        WORK.pop(k, None)
    _save_work()
    _say("info", "はじめからにしました．Mission のセルをもう一度実行しよう．")


# ───────────────────────────── 映像とフレーム ─────────────────────────────
def _load(path):
    return json.load(open(path, encoding="utf-8"))


def clip_path(clip):
    return os.path.join(ROOT, clip, "clip.mp4")


_CAPS, _FRAMES = {}, {}


def frame(clip, i):
    """映像 clip の i 番目のフレーム（RGB の numpy）．同じフレームは 1 回だけ読む"""
    import cv2
    key = (clip, int(i))
    if key in _FRAMES:
        return _FRAMES[key]
    cap = _CAPS.get(clip)
    if cap is None:
        cap = _CAPS[clip] = cv2.VideoCapture(clip_path(clip))
    cap.set(cv2.CAP_PROP_POS_FRAMES, int(i))
    ok, im = cap.read()
    if not ok:                                         # まれに，位置を合わせそこねる：開き直して，はじめから読む
        cap.release()
        cap = _CAPS[clip] = cv2.VideoCapture(clip_path(clip))
        for _ in range(int(i) + 1):
            ok, im = cap.read()
        if not ok:
            raise ValueError(f"{clip} のフレーム {i} を読めません")
    out = im[:, :, ::-1].copy()
    if len(_FRAMES) > 400:
        _FRAMES.clear()
    _FRAMES[key] = out
    return out


def grid_tile(clip, k):
    """Mission 4 の候補の k 番目（grid.jpg の 1 枚．生徒が見ているのと同じ画像）"""
    from PIL import Image
    import numpy as np
    g = CLIPS[clip]["grid"]
    key = (clip, "grid")
    if key not in _FRAMES:
        _FRAMES[key] = Image.open(os.path.join(ROOT, clip, "grid.jpg")).convert("RGB")
    x, y = (k % g["cols"]) * g["w"], (k // g["cols"]) * g["h"]
    return np.asarray(_FRAMES[key].crop((x, y, x + g["w"], y + g["h"])))


def positions(length, n):
    """長さ length の映像から，n 枚を等間隔に選ぶ（最初と最後を入れる）→ 何番目か，のリスト"""
    n = max(1, min(int(n), int(length)))
    if n == 1:
        return [0]
    return [int(round(k * (length - 1) / (n - 1))) for k in range(n)]


def _font(size):
    """数字を描くフォント（大きさを選べないときは，小さいままの字）"""
    from PIL import ImageFont
    try:
        return ImageFont.load_default(size=size)
    except TypeError:                                   # 古い Pillow
        return ImageFont.load_default()


def strip(frames, labels=None, width=STRIP_W, per_row=8):
    """AI が見たフレームを小さく並べた画像（data URL）．labels があれば，1 枚ずつ下に書く（画面でも読める大きさ）"""
    from PIL import Image, ImageDraw
    if not frames:
        return None
    ims = [Image.fromarray(f) for f in frames]
    h = round(ims[0].height * width / ims[0].width)
    band = 26 if labels else 0
    rows = -(-len(ims) // per_row)
    sheet = Image.new("RGB", (min(len(ims), per_row) * width, rows * (h + band)), "#FFFFFF")
    dr = ImageDraw.Draw(sheet)
    font = _font(21)
    for k, im in enumerate(ims):
        x, y = (k % per_row) * width, (k // per_row) * (h + band)
        sheet.paste(im.resize((width - 2, h - 2), Image.BILINEAR), (x + 1, y + 1))
        if labels:
            t = str(labels[k])
            w = dr.textlength(t, font=font)
            dr.text((x + (width - w) / 2, y + h), t, fill="#3C4043", font=font)
    buf = io.BytesIO()
    sheet.save(buf, format="JPEG", quality=76)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


# ───────────────────────────── AI を呼ぶ ─────────────────────────────
class NoAI(Exception):
    pass


def request_key(d):
    """質問の鍵：同じフレームと同じ質問なら，同じ鍵（前もって動かした結果を引くのに使う）"""
    return hashlib.sha1(json.dumps(d, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:16]


def _fake(question, frames, desc=None):
    """先生のテスト用：モデルを使わずに，決まった形の答えを返す"""
    if (desc or {}).get("t") == "m4":                  # 証拠のフレームがあれば，それを指して「入った」．なければ，1 枚目の番号が偶数なら当てずっぽう，奇数なら「分からない」
        picks = desc["picks"]
        a, b = CLIPS[M4["clip"]]["grid"]["event"]["goal"]
        ev = [i for i, k in enumerate(picks) if a <= k <= b]
        if ev:
            return f"入った．画像 {ev[0] + 1} では，ボールがゴールの中にあります（テスト用の答え）．"
        return "入った．画像 2 では，ボールがゴールの中にあります（テスト用の答え）．" if picks[0] % 2 == 0 else "分からない．ボールがゴールの中にある画像はありません（テスト用の答え）．"
    m = re.search(r"([A-D])：", question)
    h = int(hashlib.sha1((question + str(len(frames))).encode()).hexdigest(), 16)
    if "何回" in question:
        return f"{1 + h % 4} 回です．"
    if m:
        ks = re.findall(r"^([A-D])：", question, flags=re.M)
        return f"{ks[h % len(ks)]}．テスト用の答えです．"
    if "行だけ" in question:
        return "\n".join(f"テストの実況 {k + 1} 行目" for k in range(FINAL_LINES))
    return "テスト用の答えです．フレームは " + str(len(frames)) + " 枚．"


_END = "．.！!？?」』）)…"


def tidy(text):
    """AI の答えを表示する形にする：句読点を，．にそろえ，長さの上限で文の途中で切れた答えには「…」をつける（中身は変えない）"""
    t = punct(str(text)).strip()
    if len(t) >= 60 and t[-1] not in _END:
        t += "…"
    return t


def ask_ai(desc, frames, question, times=None, as_images=False, max_new_tokens=160):
    """AI に質問する．desc = その質問を表す辞書（鍵を作る）．→ {"answer", "seconds", "src": live / prerun / fake}"""
    key = request_key(dict(desc, q=question, n=len(frames), img=bool(as_images), max=int(max_new_tokens)))
    if AI["mode"] == "fake":
        time.sleep(float(os.environ.get("L4_FAKE_SLEEP", "0.2")))
        return {"answer": _fake(question, frames, desc), "seconds": 0.2, "src": "fake", "key": key}
    if AI["mode"] == "live":
        r = VLM.ask(frames, question, times=times, as_images=as_images, max_new_tokens=max_new_tokens)
        return {"answer": tidy(r["answer"]), "seconds": r["seconds"], "src": "live", "key": key}
    if key in PRERUN:
        return {"answer": tidy(PRERUN[key]["answer"]), "seconds": PRERUN[key].get("seconds", 0), "src": "prerun", "key": key}
    raise NoAI("GPU がないので，この質問には答えられません．メニューの「ランタイム」→「ランタイムのタイプを変更」で T4 GPU を選び，「準備」のセルからやり直そう．")


def _letter(text, keys):
    """答えの文から，選んだ記号（A，B，…）を読み取る（なければ None）"""
    t = str(text).translate(str.maketrans("ＡＢＣＤ", "ABCD"))
    m = re.search(r"(?<![A-Za-z])([" + "".join(keys) + r"])(?![A-Za-z])", t)
    return m.group(1) if m else None


_KANJI = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}


def _number(text):
    """答えの文から，最初の数を読み取る（なければ None）"""
    t = str(text).translate(str.maketrans("０１２３４５６７８９", "0123456789"))
    m = re.search(r"\d+", t)
    if m:
        return int(m.group(0))
    m = re.search(r"[一二三四五六七八九十]+", t)
    if m:
        s = m.group(0)
        if s == "十":
            return 10
        if len(s) == 2 and s[0] == "十":
            return 10 + _KANJI[s[1]]
        if len(s) == 2 and s[1] == "十":
            return _KANJI[s[0]] * 10
        return _KANJI.get(s[0])
    return None


def choice_prompt(q, options):
    lines = "\n".join(f"{k}：{t}" for k, t in options)
    ks = "，".join(k for k, _ in options)
    return f"{q}\n次の中から 1 つ選んでください．\n{lines}\n最初に記号（{ks} のどれか）だけを書き，そのあとに，理由を日本語で 1 文で書いてください．"


def count_prompt(q):
    return f"{q}\n最初に数字だけを書き，そのあとに，理由を日本語で 1 文で書いてください．"


def _clip_frames(clip, n, seq=None, flip=False):
    """映像 clip（または，編集したあとの並び seq = スプライトの番号のリスト）から n 枚を等間隔に選ぶ → (フレーム, 時間（秒）, もとの映像のフレーム番号)"""
    m = CLIPS[clip]
    if seq is None:
        pos = positions(m["n_frames"], n)
        src = pos
        times = [p / m["fps"] for p in pos]
    else:
        sp = m["sprite"]
        pos = positions(len(seq), n)
        src = [min(int(seq[p]) * sp["step"], m["n_frames"] - 1) for p in pos]
        times = [p * sp["step"] / m["fps"] for p in pos]
    frames = [frame(clip, i) for i in src]
    if flip:
        frames = [f[:, ::-1].copy() for f in frames]
    return frames, times, src


# ── Mission 1 ──
def _op_m1(d):
    lv = next(q for q in M1 if q["key"] == d["key"])
    own = str(d.get("text") or "").strip()[:OWN_MAX]
    if d.get("style") == "own":
        if not own:
            return {"ok": False, "error": "注文を書いてから，送ろう．"}
        prompt, label = OWN_PROMPT.format(own), own
    else:
        st = next(s for s in lv["styles"] if s["k"] == d["style"])
        prompt, label = st["prompt"], st["label"]
    frames, times, src = _clip_frames(lv["clip"], N_FRAMES)
    r = ask_ai({"t": "m1", "clip": lv["clip"], "src": src}, frames, prompt, times=times, max_new_tokens=220)
    return {"ok": True, "style": d.get("style"), "label": label, "prompt": prompt, "answer": r["answer"], "seconds": r["seconds"], "src": r["src"],
            "seen": strip(frames, [f"{t:.1f}" for t in times]), "n": len(frames)}


# ── Mission 2 ──
def _op_m2(d):
    q = next(x for x in M2 if x["key"] == d["key"])
    keys = [k for k, _ in q["options"]]
    mine = d.get("mine")
    if mine not in keys:
        return {"ok": False, "error": "答えを選ぼう．"}
    old = ((WORK.get("m2") or {}).get("answers") or {}).get(q["key"])
    if isinstance(old, dict) and old.get("mine") in keys and old.get("ai_text"):
        mine, text, src, secs = old["mine"], old["ai_text"], old.get("src", "live"), old.get("seconds", 0)      # 一度答えた問題は，答えを変えられない
        frames, times, _ = _clip_frames(q["clip"], q.get("n", N_FRAMES))
    else:
        frames, times, srcf = _clip_frames(q["clip"], q.get("n", N_FRAMES))
        r = ask_ai({"t": "m2", "clip": q["clip"], "src": srcf}, frames, choice_prompt(q["q"], q["options"]), times=times, max_new_tokens=90)
        text, src, secs = r["answer"], r["src"], r["seconds"]
    ai = _letter(text, keys)
    return {"ok": True, "key": q["key"], "mine": mine, "ai": ai, "ai_text": text, "truth": q["answer"], "why": q["why"], "src": src, "seconds": secs,
            "seen": strip(frames, [f"{t:.1f}" for t in times]), "n": len(frames)}


def score_m2(answers):
    """Mission 2 の点：{問題の名前: {"mine", "ai"}} → (あなたの正解数, AI の正解数, 答えた問題数)"""
    me = ai = n = 0
    for q in M2:
        a = (answers or {}).get(q["key"])
        if not isinstance(a, dict) or a.get("mine") is None:
            continue
        n += 1
        me += a.get("mine") == q["answer"]
        ai += a.get("ai") == q["answer"]
    return me, ai, n


# ── Mission 3 ──
def _truth3(rd, seq, flip):
    """編集したあとの映像（seq = スプライトの番号のリスト）で，質問の正しい答え"""
    m = CLIPS[rd["clip"]]
    ev = m.get("event") or {}
    if rd["key"] == "m3_dive":
        if len(set(seq)) <= 1:
            return "C"
        up = all(b > a for a, b in zip(seq, seq[1:]))
        down = all(b < a for a, b in zip(seq, seq[1:]))
        return "A" if up else "B" if down else "C"
    if rd["key"] == "m3_dunk":                          # ダンクの瞬間（ボールがリングを通るフレーム）が，何回出てくるか
        a, b = ev["dunk"]
        n, inside = 0, False
        for s in seq:
            now = a <= s <= b
            n += now and not inside
            inside = now
        return n
    a, b = ev["goal"]                                  # ボールがゴールに入るフレームが残っているか
    return "A" if any(a <= s <= b for s in seq) else "C"


def _op_m3(d):
    rd = next(q for q in M3 if q["key"] == d["key"])
    m = CLIPS[rd["clip"]]
    sp = m["sprite"]
    seq = [int(s) for s in d.get("seq") or []]
    if not seq or len(seq) > 4000 or any(s < 0 or s >= sp["n"] for s in seq):
        return {"ok": False, "error": "映像が空です．編集を元にもどそう．"}
    flip = bool(d.get("flip"))
    n = int(d.get("n") or N_FRAMES)
    if n not in FRAMES3:
        n = N_FRAMES
    frames, times, src = _clip_frames(rd["clip"], n, seq, flip)
    desc = {"t": "m3", "clip": rd["clip"], "src": src, "flip": flip, "len": len(seq)}
    truth = _truth3(rd, seq, flip)
    if rd["kind"] == "count":
        r = ask_ai(desc, frames, count_prompt(rd["q"]), times=times, max_new_tokens=70)
        ai = _number(r["answer"])
    else:
        r = ask_ai(desc, frames, choice_prompt(rd["q"], rd["options"]), times=times, max_new_tokens=90)
        ai = _letter(r["answer"], [k for k, _ in rd["options"]])
    return {"ok": True, "key": rd["key"], "ai": ai, "ai_text": r["answer"], "truth": truth, "fooled": None if ai is None else ai != truth, "src": r["src"],
            "seconds": r["seconds"], "seen": strip(frames, [f"{t:.1f}" for t in times]), "n": len(frames)}


# ── Mission 4 ──
METHODS4 = {"uniform": "等間隔の 4 枚", "first": "最初の 4 枚", "last": "最後の 4 枚", "all": "32 枚ぜんぶ", "mine": "あなたの 4 枚"}


def picks4(method, n=None):
    g = CLIPS[M4["clip"]]["grid"]
    n = n or g["n"]
    if method == "uniform":
        return positions(n, M4["pick"])
    if method == "first":
        return list(range(M4["pick"]))
    if method == "last":
        return list(range(n - M4["pick"], n))
    if method == "all":
        return list(range(n))
    raise ValueError(method)


def prompt4():
    return M4["q"] + "\n" + M4["how"]


def _answer4(text):
    """答えの文で，いちばん先に出てくることば → in（入った）／out（入らなかった）／unknown（分からない）／None"""
    t = str(text)
    hits = [(t.find(w), k) for k, ws in _WORDS4.items() for w in ws if w in t]
    return min(hits)[1] if hits else None


def _cite4(text, n):
    """答えの文に出てくる「画像 k」→ 何枚目か（0 から）のリスト（出てきた順．同じ番号は 1 回）"""
    t = str(text).translate(str.maketrans("０１２３４５６７８９", "0123456789"))
    out = []
    for m in re.finditer(r"画像\s*(\d{1,2})|(\d{1,2})\s*(?:枚目|番目)", t):
        k = int(m.group(1) or m.group(2)) - 1
        if 0 <= k < n and k not in out:
            out.append(k)
    return out


def judge4(picks, text):
    """えらんだフレーム（picks）と AI の答え（text）→ 判定．
    証拠のフレーム = ボールがゴールの中に映っているフレーム（meta.json の grid.event.goal．先生側で決めた）"""
    a, b = CLIPS[M4["clip"]]["grid"]["event"]["goal"]
    has = [k for k in picks if a <= k <= b]
    ai = _answer4(text)
    cited = [picks[i] for i in _cite4(text, len(picks))]
    good = [k for k in cited if a <= k <= b]
    no = lambda ks: f"{ks[0] + 1}〜{ks[-1] + 1}" if len(ks) > 2 and ks == list(range(ks[0], ks[-1] + 1)) else "，".join(str(k + 1) for k in ks)
    img = lambda ks: "，".join(f"画像 {picks.index(k) + 1}（フレーム {k + 1}）" for k in ks)        # AI は「画像 2」のように，わたした順番で言う
    if ai is None:
        level, mark, note = "none", "？", "答えを読み取れない"
    elif ai == "in" and not has:
        level, mark, note = "guess", "△", "証拠なしで「入った」と答えた（えらんだ画像に，ゴールの中のボールは映っていない）"
    elif ai == "in" and good:
        level, mark, note = "good", "◎", f"証拠が合っている（AI が指した{img(good)}に，ゴールの中のボールが映っている）"
    elif ai == "in" and cited:
        level, mark, note = "miscite", "△", f"答えは合っているが，証拠がちがう（AI が指した{img(cited)}に，ゴールの中のボールは映っていない．映っているのは，フレーム {no(has)}）"
    elif ai == "in":
        level, mark, note = "ok", "○", f"答えは合っている（証拠の画像を，番号で言わなかった．ゴールの中のボールが映っているのは，フレーム {no(has)}）"
    elif ai == "unknown" and not has:
        level, mark, note = "honest", "○", "正直な答え（えらんだ画像に，ゴールの中のボールは映っていない）"
    elif ai == "unknown":
        level, mark, note = "miss", "✗", f"証拠を見せたのに，「分からない」と答えた（フレーム {no(has)} に，ゴールの中のボールが映っている）"
    else:
        level, mark, note = "wrong", "✗", "まちがい（本当は，ゴールに入った）"
    return {"ai": ai, "word": dict(M4["words"]).get(ai), "right": ai == M4["answer"], "level": level, "mark": mark, "note": note, "evidence": bool(has), "cited": cited}


def _op_m4(d):
    g = CLIPS[M4["clip"]]["grid"]
    method = d.get("method") or "mine"
    if method == "mine":
        picks = sorted({int(p) for p in d.get("picks") or []})
        if len(picks) != M4["pick"] or picks[0] < 0 or picks[-1] >= g["n"]:
            return {"ok": False, "error": f"{M4['pick']} 枚えらぼう．"}
    else:
        picks = picks4(method)
    frames = [grid_tile(M4["clip"], k) for k in picks]
    times = [g["times"][k] for k in picks]
    r = ask_ai({"t": "m4", "clip": M4["clip"], "picks": picks}, frames, prompt4(), as_images=len(picks) <= 8, times=times, max_new_tokens=110)
    return dict(judge4(picks, r["answer"]), ok=True, method=method, picks=picks, ai_text=r["answer"], src=r["src"], seconds=r["seconds"])


# ── Final ──
def _lines(text, n):
    """AI の答え → 実況の n 行（行の頭の記号や「1」「2」の番号は取る．番号だけの行は捨てる）"""
    raw = [x.strip() for x in str(text).replace("\r", "").split("\n") if x.strip()]
    num = [re.match(r"^([0-9０-９]{1,2})\s*[.．:：)）]?\s*(.*)$", x) for x in raw]
    seq = [int(m.group(1)) for m in num if m]
    numbered = len(seq) >= 2 and seq == list(range(1, len(seq) + 1))          # 1，2，3，… と順番についているときだけ，番号とみなす（「5 個のボール」は残す）
    out = []
    for x, m in zip(raw, num):
        if numbered and m:
            x = m.group(2)
        x = re.sub(r"^\s*(?:[0-9０-９]+[.．:：)）]|[・\-*＊●■◆▶]|[①-⑨])\s*", "", x).strip().strip("「」\"")
        if x:
            out.append(x)
    return (out + [""] * n)[:n]


def _op_final(d):
    clip = d.get("clip")
    if clip not in [c["clip"] for c in FINAL_CLIPS]:
        return {"ok": False, "error": "映像を選ぼう．"}
    lang = next((x for x in LANGS if x["k"] == d.get("lang")), LANGS[0])
    frames, times, src = _clip_frames(clip, N_FRAMES)
    desc = {"t": "final", "clip": clip, "src": src}
    if d.get("what") == "title":
        r = ask_ai(dict(desc, title=1), frames, TITLE_PROMPT.format(lang=lang["name"]), times=times, max_new_tokens=40)
        return {"ok": True, "what": "title", "title": r["answer"].split("\n")[0].strip().strip("「」\""), "src": r["src"], "seconds": r["seconds"]}
    own = str(d.get("text") or "").strip()[:OWN_MAX]
    if d.get("persona") == "own":
        if not own:
            return {"ok": False, "error": "どんな実況者か，書いてから押そう．"}
        who = own
    else:
        who = next((p for p in PERSONAS if p["k"] == d.get("persona")), PERSONAS[0])["prompt"]
    r = ask_ai(desc, frames, FINAL_PROMPT.format(persona=who, lang=lang["name"], n=FINAL_LINES), times=times, max_new_tokens=200)
    return {"ok": True, "what": "lines", "lines": _lines(r["answer"], FINAL_LINES), "raw": r["answer"], "src": r["src"], "seconds": r["seconds"]}


def _op_seen(d):
    """前に AI が見たフレームを，もう一度並べる（保存した結果を開いたとき）"""
    clip = d.get("clip")
    if clip not in CLIPS:
        return {"ok": False, "error": "unknown clip"}
    frames, times, _ = _clip_frames(clip, int(d.get("n") or N_FRAMES), d.get("seq"), bool(d.get("flip")))
    return {"ok": True, "seen": strip(frames, [f"{t:.1f}" for t in times]), "n": len(frames)}


OPS = {"m1": _op_m1, "m2": _op_m2, "m3": _op_m3, "m4": _op_m4, "final": _op_final, "seen": _op_seen,
       "save": _receive, "media": _media_chunk, "ping": lambda d: {"ok": True, "where": _where(), "ai": AI["mode"], "note": AI["note"]}}


def call(s):
    """画面から届いた注文（JSON の文字列）を実行して，結果（辞書）を返す"""
    try:
        d = json.loads(s)
        return OPS[d["op"]](d)
    except NoAI as e:
        return {"ok": False, "no_ai": True, "error": str(e)}
    except Exception as e:                              # 画面に，何が起きたかを見せる
        return {"ok": False, "error": f"{type(e).__name__}: {e}"}


def _register():
    try:
        from google.colab import output
        from IPython.display import JSON
        output.register_callback("l4_call", lambda s: JSON(call(s)))
    except ImportError:
        pass
    import __main__

    def l4_call_b64(b):
        r = call(base64.b64decode(b).decode("utf-8"))
        print("L4JSON:" + base64.b64encode(json.dumps(r, ensure_ascii=False).encode("utf-8")).decode())
    __main__.l4_call_b64 = l4_call_b64


# ───────────────────────────── 準備 ─────────────────────────────
def _raw(base):
    """github.com/<人>/<リポジトリ>/raw/main/... → raw.githubusercontent.com/<人>/<リポジトリ>/main/...（よそのページからも読める場所）"""
    if base.startswith("https://github.com/") and "/raw/" in base:
        head, tail = base[len("https://github.com/"):].split("/raw/", 1)
        return "https://raw.githubusercontent.com/" + head + "/" + tail
    return base


def load_data():
    """素材の情報（meta.json），Mission 2 の問題，Final の映像，前もって動かした結果を読みこむ"""
    CLIPS.clear()
    for p in sorted(glob.glob(os.path.join(ROOT, "*", "meta.json"))):
        CLIPS[os.path.basename(os.path.dirname(p))] = _load(p)
    d = os.path.join(ROOT, "data")
    M2[:] = _load(os.path.join(d, "m2.json")) if os.path.exists(os.path.join(d, "m2.json")) else []
    FINAL_CLIPS[:] = _load(os.path.join(d, "final.json")) if os.path.exists(os.path.join(d, "final.json")) else []
    PRERUN.clear()
    if os.path.exists(os.path.join(d, "prerun.json")):
        PRERUN.update(_load(os.path.join(d, "prerun.json")).get("answers", {}))


def load_ai(quiet=False):
    """AI を用意する：GPU があればモデルを載せる（初回は，ダウンロードに数分）．なければ，前もって動かした結果を使う"""
    if os.environ.get("L4_FAKE"):
        AI.update(mode="fake", note="テスト用の答え")
        return AI
    has, name, gb = VLM.gpu_info()
    if has or os.environ.get("L4_CPU"):
        if not quiet and not VLM.ready():
            print("AI を用意しています（初回は，モデルのダウンロードに 2〜4 分かかります）…", flush=True)
        st = VLM.load(local=os.environ.get("L4_MODEL_DIR"), threads=os.environ.get("L4_THREADS"))
        AI.update(mode="live", note=f"{st['id']}（{name or 'CPU'}，{st['dtype']}）")
    else:
        AI.update(mode="prerun", note="GPU がないので，先生が前もって動かした結果を使います")
    return AI


def setup(base=None, drive=True, quiet=False, ai=True):
    """データを読みこみ，Google ドライブにつなぎ，前回の続きを読みこみ，AI を用意する．
    base：課程のリポジトリの URL（.../video-clips/language）．Colab では，画面は映像をそこから読む．
    環境変数 L4_LOCAL があるとき（先生の手元）は，映像を画面に埋めこむ"""
    MEDIA["base"] = None if (not base or os.environ.get("L4_LOCAL")) else _raw(base)
    load_data()
    unsaved = {k: v for k, v in WORK.items() if k in KEYS()} if SAVE["error"] and SAVE["path"] else {}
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
    for k, v in unsaved.items():
        if _n({k: v}, k) > _n(WORK, k):
            WORK[k] = v
    if SAVE["drive"]:
        _merge_runtime(os.path.abspath(SAVE_NAME))
    _register()
    _sync()
    for k in KEYS():                                    # こわれた結果は，はじめからにする
        if k in WORK and not _valid(k, WORK[k]):
            del WORK[k]
    if quiet:
        if ai:
            load_ai(quiet=True)
        return
    if SAVE["drive"]:
        _say("ok", "試した結果は，Google ドライブ（<b>マイドライブ/sports-analytics-intro</b>）に自動で保存されます．"
             + ("<br>前回のつづきから始まります．" if got and any(k in WORK for k in KEYS()) else ""))
    else:
        _say("ng", "Google ドライブにつないでいません．もう一度このセルを実行して，「許可」しよう．<br>つながないと，接続が切れたときに，結果が消えます．"
             + ("（" + SAVE["error"] + "）" if SAVE["error"] else ""))
    if ai:
        load_ai()
        if AI["mode"] == "live":
            _say("ok", f"AI の準備ができました：{_esc(AI['note'])}")
        elif AI["mode"] == "prerun":
            _say("ng", "GPU がありません．メニューの「ランタイム」→「ランタイムのタイプを変更」で <b>T4 GPU</b> を選び，このセルをもう一度実行しよう．<br>"
                 "このままでも，先生が前もって AI を動かした結果で進めますが，自分で書いた注文や，自分で選んだ編集には，AI が答えられません．")


def _need_setup():
    if not CLIPS:
        setup(quiet=True)
    if AI["mode"] is None:
        load_ai(quiet=True)


# ───────────────────────────── 画面 ─────────────────────────────
def _media(names):
    """{画面の中の名前: ファイル}（ファイルは assets/public からの場所）→ 画面にわたす MEDIA"""
    if MEDIA["base"]:
        return {k: MEDIA["base"].rstrip("/") + "/" + f for k, f in names.items()}
    return {k: _data_url(os.path.join(ROOT, f)) for k, f in names.items()}


def _widget(mode, data, names):
    try:                                                # Colab では，背の高い出力は枠の中のスクロールになる．画面は全体を見せる
        from google.colab import output
        output.no_vertical_scroll()
    except Exception:
        pass
    w = os.path.join(HERE, "widgets")
    html = open(os.path.join(w, "language.html"), encoding="utf-8").read()
    for mark, name in (("/*__BRIDGE__*/", "_bridge.js"), ("/*__COMMON__*/", "common.js"), ("/*__MODE__*/", f"mode_{mode}.js")):
        html = html.replace(mark, open(os.path.join(w, name), encoding="utf-8").read())
    data = dict(data, mode=mode, media_names=names, where=_where(), ai_mode=AI["mode"], ai_note=AI["note"])
    for key, value in (("__ID__", uuid.uuid4().hex[:8]), ("__MEDIA__", json.dumps(_media(names))),
                       ("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"))):
        html = html.replace(key, value)
    display(HTML(html))                                 # 何も返さない（返すと，セルの下に HTML の文字がそのまま出てしまう）


def _clip_data(clip):
    m = CLIPS[clip]
    return {k: m[k] for k in ("size", "fps", "n_frames", "sprite", "grid", "event", "label") if k in m}


def opening_data():
    _need_setup()
    m = CLIPS["manga"]
    return dict(title="Opening　昨日の試合，どうだった？", chat=m["chat"], size=m["size"])


def opening():
    """Opening：L3 のマンガ動画と，友達とのチャット"""
    _widget("opening", opening_data(), {"manga": "manga/clip.mp4"})


def _level(n):
    for i, q in enumerate(M1):
        if n in (i + 1, str(i + 1), q["key"], q["key"][3:]):
            return i, q
    raise ValueError(f"Level は 1〜{len(M1)} です")


def mission1_data(n=1):
    _need_setup()
    i, q = _level(n)
    return dict(title=f"Mission 1　{q['title']}：AI に説明させよう", key=q["key"], clip=_clip_data(q["clip"]), n=N_FRAMES, own_max=OWN_MAX,
                styles=[{"k": s["k"], "label": s["label"]} for s in q["styles"]], next=M1[i + 1]["title"] if i + 1 < len(M1) else "考えよう",
                state=WORK.get(q["key"]), save_key=q["key"])


def mission1(n=1):
    """Mission 1 の Level n（1 = テニス，2 = 恐竜のレース，3 = プロ 1 人 対 小学生 100 人）：同じ映像を，いろいろな言い方で説明させる画面"""
    _sync()
    d = mission1_data(n)
    _widget("caption", d, {"video": f"{_level(n)[1]['clip']}/clip.mp4"})


def mission2_data():
    _need_setup()
    qs = [dict(key=q["key"], friend=q["friend"], q=q["q"], options=q["options"], skill=q["skill"], clip=_clip_data(q["clip"]), video=q["clip"]) for q in M2]
    st = WORK.get("m2")
    if isinstance(st, dict) and isinstance(st.get("answers"), dict):      # 前に答えた問題の正解と理由は，今の問題から入れ直す
        for q in M2:
            a = st["answers"].get(q["key"])
            if isinstance(a, dict) and a.get("mine") is not None:
                a["truth"], a["why"] = q["answer"], q["why"]
    return dict(title="Mission 2　えっ，どういうこと？ AI とクイズで勝負", questions=qs, n=N_FRAMES, state=st, save_key="m2")


def mission2():
    """Mission 2：ふしぎな映像のクイズ（生徒と AI が，同じ問題に答える）"""
    _sync()
    d = mission2_data()
    _widget("quiz", d, {q["video"]: f"{q['video']}/clip.mp4" for q in d["questions"]})


def _round(n):
    for i, q in enumerate(M3):
        if n in (i + 1, str(i + 1), q["key"], q["key"][3:]):
            return i, q
    raise ValueError(f"Round は 1〜{len(M3)} です")


def mission3_data(n=1):
    _need_setup()
    i, q = _round(n)
    return dict(title=f"Mission 3　{q['title']}：AI をだませるか？", key=q["key"], kind=q["kind"], tools=q["tools"], q=q["q"], options=q.get("options"),
                clip=_clip_data(q["clip"]), frames=FRAMES3, repeats=REPEATS, n=N_FRAMES, next=M3[i + 1]["title"] if i + 1 < len(M3) else "考えよう",
                state=WORK.get(q["key"]), save_key=q["key"], video=q["clip"])


def mission3(n=1):
    """Mission 3 の Round n（1 = 時間をいじる，2 = くり返す，3 = カットする）：映像を編集して，AI に同じ質問をする画面"""
    _sync()
    d = mission3_data(n)
    _widget("edit", d, {"sprite": f"{d['video']}/sprite.jpg"})


def mission4_data():
    _need_setup()
    st = WORK.get("m4")
    if isinstance(st, dict):                           # 保存してある結果の判定は，開くたびに計算し直す
        for t in st.get("trials") or []:
            if isinstance(t.get("picks"), list) and all(isinstance(k, int) for k in t["picks"]):
                t.update(judge4(t["picks"], t.get("ai_text", "")))
    return dict(title="Mission 4　証拠を見せて！ 4 枚だけで，AI に結末を伝えよう", q=M4["q"], told=M4["told"], words=[w for _, w in M4["words"]], pick=M4["pick"], clip=_clip_data(M4["clip"]),
                methods=[[k, v] for k, v in METHODS4.items() if k != "mine"], state=st, save_key="m4", video=M4["clip"])


def mission4():
    """Mission 4：32 枚の候補から 4 枚を選び，その 4 枚だけで AI に結末を伝える画面"""
    _sync()
    d = mission4_data()
    _widget("evidence", d, {"grid": f"{d['video']}/grid.jpg", "video": f"{d['video']}/clip.mp4"})


def final_data():
    _need_setup()
    clips = [dict(_clip_data(c["clip"]), clip=c["clip"], label=c["label"]) for c in FINAL_CLIPS]
    return dict(title="Final　世界で一番面白いスポーツ実況を作ろう！", clips=clips, personas=[{"k": p["k"], "label": p["label"]} for p in PERSONAS],
                langs=[{"k": x["k"], "label": x["label"]} for x in LANGS], lines=FINAL_LINES, own_max=OWN_MAX, state=WORK.get("final"), save_key="final")


def final():
    """Final：映像，実況者，ことば，字幕を選んで，AI に実況を作らせ，字幕つきの動画にする画面"""
    _sync()
    d = final_data()
    names = {c["clip"]: f"{c['clip']}/clip.mp4" for c in d["clips"]}
    names.update({"thumb_" + c["clip"]: f"{c['clip']}/thumb.jpg" for c in d["clips"]})
    _widget("studio", d, names)


# ───────────────────────────── まとめ ─────────────────────────────
def report():
    """今日の結果：Mission 2 の勝負，Mission 3 でだませた回数，Mission 4 の証拠"""
    _need_setup()
    _sync()
    rows = []
    m1 = [(q, WORK.get(q["key"]) or {}) for q in M1]
    runs = sum(len(w.get("runs") or []) for _, w in m1)
    bad = sum(1 for _, w in m1 for r in (w.get("runs") or []) if r.get("judge") == "ng")
    rows.append(["Mission 1　説明", f"AI の説明 <b>{runs}</b> 個" if runs else "—", f"まちがいがあると思ったもの <b>{bad}</b> 個" if runs else "まだ試していません"])
    me, ai, n = score_m2((WORK.get("m2") or {}).get("answers"))
    if n:
        col = GREEN if me > ai else RED if me < ai else GREY
        rows.append(["Mission 2　クイズ", f"あなた <b>{me}</b> 問　／　AI <b>{ai}</b> 問（{n} 問中）", f'<b style="color:{col}">{"あなたの勝ち" if me > ai else "AI の勝ち" if me < ai else "引き分け"}</b>'])
    else:
        rows.append(["Mission 2　クイズ", "—", "まだ答えていません"])
    for q in M3:
        tr = (WORK.get(q["key"]) or {}).get("trials") or []
        f = sum(1 for t in tr if t.get("edited") and t.get("fooled") is True)       # 画面の「AI をだませた回数」と同じ数え方（編集した映像で，AI がまちがえた回数）
        rows.append([f"Mission 3　{q['title']}", f"{len(tr)} 回ためした" if tr else "—", f"AI をだませた <b>{f}</b> 回" if tr else "まだ試していません"])
    tr = [dict(t, **judge4(t["picks"], t.get("ai_text", ""))) for t in (WORK.get("m4") or {}).get("trials") or [] if isinstance(t.get("picks"), list)]
    mine = [t for t in tr if t.get("method") == "mine"]
    good = sum(t["level"] == "good" for t in mine)
    guess = sum(t["level"] == "guess" for t in mine)
    honest = sum(t["level"] == "honest" for t in mine)
    rows.append(["Mission 4　証拠", f"あなたの 4 枚で {len(mine)} 回" if mine else "—",
                 (f'<b style="color:{GREEN}">◎ 証拠が合っている {good} 回</b>' if good else "◎ はまだ") + f"　／　証拠なしで「入った」 <b>{guess}</b> 回，正直に「分からない」 <b>{honest}</b> 回" if mine else "まだ試していません"])
    fin = WORK.get("final") or {}
    rows.append(["Final　実況", _esc(fin.get("title") or "—"), "実況を作った" if any(fin.get("lines") or []) else "まだ作っていません"])
    _show(_table(["Mission", "ためしたこと", "結果"], rows))
