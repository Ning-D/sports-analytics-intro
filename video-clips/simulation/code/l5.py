# -*- coding: utf-8 -*-
"""L5「もしも，あなたが選手だったら？」（スポーツ・シミュレーション．先生が用意したコード）．

- オープニング：本物の試合の映像（おしいチャンス）→ テレビのカメラから，選手の目の高さまでおりる．
- Mission 1（4 つの Round．ノートブックでは Round ごとにセルを順にならべる）：同じ種類の場面（味方 2 人，相手 2 人，キーパー）を，
  上から／テレビのカメラ／選手の視点 で見て，A 左の味方にパス・B 右の味方にパス・C シュート・D ドリブル を数秒でえらぶ．
  Round 4 は，世界（視野 30°〜360°，時間 0.25 倍・2 倍，守り 10 人）を変えて，選手の視点でためす．
  画面の「時間」のボタンは 1 列：0.25 倍 = world["slow"] 0.25（全体がスロー，確率は変わらない），2 倍 = world["speed"] 2（選手が 2 倍速く動く．ボールの速さは同じ）．
- Mission 2（2 つの Round）：決める瞬間に時間を戻して，別の手をためす．手ごとに 100 回シミュレーションして，いちばんよい判断を答える．
- Mission 3（3 つの Round）：ボールにさわらずに動いて，味方のチャンスを大きくする（止まる／ボールを追う／空いた場所へ走る）．
- 確率と点数は，どれもモデル（widgets/sim_core.js，Python 版は l5model.py）が実際に計算したもの．授業用にかんたんにしたモデルで，本物の試合のデータから作った値ではない．
- 結果は，画面（widgets/sim.html）から Python に届き，Google ドライブの JSON に自動で保存する（マイドライブ/sports-analytics-intro/L5_simulation.json）．
  次にノートブックを開いて setup() を実行すると，その JSON を読みこみ，前回の結果が残っている．
- JSON の "log" は，Mission 1 の判断の記録（1 つの判断 = 1 行）．次の回（L6）のノートブックが読む．形は _log_entry_doc を見る．"""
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
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import l5model as MD  # noqa: E402

MEDIA = {"base": None}            # https の URL（Colab：画面が映像を課程のリポジトリから読む）．None なら映像を画面に埋めこむ（先生の手元）
DRIVE_ROOT = os.environ.get("L5_DRIVE_ROOT", "/content/drive")      # 環境変数は先生の手元のテスト用（Colab ではいつも /content/drive）
DRIVE_DIR = DRIVE_ROOT + "/MyDrive/sports-analytics-intro"
SAVE_NAME = "L5_simulation.json"
SAVE = {"path": None, "drive": False, "error": None}
WORK = {}                         # 生徒の結果（m1_bird，m1_tv，m1_fp，m1_world，m2_1，m2_2，m3_1，m3_2，m3_3，log）
SCENES, BY_ID, M2S, OPENING = [], {}, {}, {}
W1 = {"speed": 1, "defenders": 2}
WORLD0 = {"fov": 60, "speed": 1, "defenders": 2, "slow": 1, "pano": False}
LOG_MAX = 3000

# Mission 1 の Round．view = 見え方，line = 合格に必要な ◎ の数（None = 合格ラインなし）
M1 = [
    dict(key="m1_bird", round=0, view="bird", title="Round 1　上から見る", line=5),
    dict(key="m1_tv", round=1, view="tv", title="Round 2　テレビのカメラで見る", line=5),
    dict(key="m1_fp", round=2, view="fp", title="Round 3　選手の視点で見る", line=None),
    dict(key="m1_world", round=3, view="fp", title="Round 4　世界を変える", line=5),
]
M2 = [
    dict(key="m2_1", round=1, scene="m2a", title="Round 1　時間を戻して，別の手をためす"),
    dict(key="m2_2", round=2, scene="m2b", title="Round 2　予想してから，たしかめる"),
]
M3 = [
    dict(key="m3_1", round=1, title="Round 1　止まっている"),
    dict(key="m3_2", round=2, title="Round 2　ボールを追いかける"),
    dict(key="m3_3", round=3, title="Round 3　空いている場所へ走る"),
]
KEYS = [q["key"] for q in M1 + M2 + M3]
LET = {"pass_l": "A", "pass_r": "B", "shoot": "C", "dribble": "D"}
FULL = {"pass_l": "A にパス", "pass_r": "B にパス", "shoot": "C シュート", "dribble": "D ドリブル"}
OPEN_TEXT = dict(
    bubbles=[dict(text="なんでそこにパスしないの？", at=3.0), dict(text="今のは自分でシュートしたほうがよかった！", at=6.9), dict(text="私でも決められるよ！", at=8.7)],
    line="テレビで見ていると簡単そうですよね．では，実際に選手の視点で見てみましょう．",
    end="これが，選手に見えている世界です．味方の A と B は，見えますか？",
)
_log_entry_doc = """"log" の 1 行（Mission 1 の 1 つの判断）：
{"t": ISO の時刻, "mission": "m1", "scene": 場面の名前, "view": "bird" | "tv" | "fp",
 "world": {"fov": 60, "speed": 1, "defenders": 2, "slow": 1, "pano": false},
 "state": {"me": [x, y], "ball": [x, y], "mates": [[x, y], [x, y]], "opps": [[x, y], …], "keeper": [x, y]},
 "choice": "pass_l" | "pass_r" | "shoot" | "dribble", "ms": 判断にかかった時間（ミリ秒）, "result": "goal" | "saved" | "blocked" | "wide" | "lost",
 "tau": 場面の時間（秒）, "mirror": 左右を入れかえた場面か, "round": "m1_bird" など}
座標はメートル．ピッチは 105 × 68，原点はまん中，+x が攻めるゴールの向き．mates は [A（左），B（右）] の順．時間切れの場面は入れない．
view が "bird" と "tv" のとき，world の fov は使っていない（選手の視点のときの値 60 が入る）．視野 360° は fov = 360，pano = true．"""

GREEN, RED, GREY = "#1B7F4B", "#B3261E", "#5F6368"
FONT = "font-family:Inter,'Hiragino Sans','Hiragino Kaku Gothic ProN','Noto Sans JP','Yu Gothic UI','Yu Gothic',Meiryo,system-ui,sans-serif"
PAPER = "background:#fff; color:#202124; border-radius:10px; padding:8px 16px; margin:6px 0; box-sizing:border-box"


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


def _table(head, rows, note="", title=""):
    th = "".join(f'<th style="text-align:left; padding:6px 16px 6px 0; color:{GREY}; font-weight:600; white-space:nowrap">{h}</th>' for h in head)
    tr = "".join("<tr>" + "".join(f'<td style="text-align:left; padding:6px 16px 6px 0; border-top:1px solid #E0E0E0; white-space:nowrap">{c}</td>' for c in r) + "</tr>" for r in rows)
    return ((f'<div style="{FONT}; font-size:17px; font-weight:700; color:#202124; margin:6px 0 2px">{title}</div>' if title else "")
            + f'<table style="{FONT}; border-collapse:collapse; font-size:16px; line-height:1.6; margin:6px 0; color:#202124"><tr>{th}</tr>{tr}</table>'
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


FONT_FILE, FONT_NAME = "font_l5_mplus1p.ttf", "M PLUS 1p"


def _font():
    """図の中の日本語の字（M PLUS 1p：，（ ）が全角の幅で出て，数字と英字は読みやすい幅．L1 の BIZ UDPGothic は，，（ ）が半角のように細く出る）．
    ファイルがこわれていたり，別の字のファイルだったりしたら，消してもう一度ダウンロードする．字が使えたら True"""
    try:
        import urllib.request
        import matplotlib.pyplot as plt
        from matplotlib import font_manager
        for _ in range(2):
            if not os.path.exists(FONT_FILE):
                data = urllib.request.urlopen("https://github.com/google/fonts/raw/main/ofl/mplus1p/MPLUS1p-Regular.ttf", timeout=60).read()
                with open(FONT_FILE + ".part", "wb") as f:
                    f.write(data)
                os.replace(FONT_FILE + ".part", FONT_FILE)
            try:
                font_manager.fontManager.addfont(FONT_FILE)
                font_manager.findfont(FONT_NAME, fallback_to_default=False)
                break
            except Exception:
                os.remove(FONT_FILE)
        else:
            return False
        plt.rcParams.update({"font.family": FONT_NAME, "font.size": 13, "figure.dpi": 100})
        return True
    except Exception:
        return False


def _pct(x):
    """確率 → 「52 %」．10 % より小さいときは小数 1 けた（「8.2 %」）：四捨五入で同じ数に見える手を，見分けられるように（画面の pct と同じ）"""
    v = 100 * x
    return (f"{v:.1f}" if 0 < v < 9.95 else f"{v:.0f}") + " %"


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
    WORK["model"] = MD.C["VERSION"]
    WORK["updated"] = time.strftime("%Y-%m-%d %H:%M:%S")
    WORK.setdefault("log", [])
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
    """その Round をやった回数（保存がなければ -1）"""
    d = work.get(k)
    return int(d.get("n_edits") or d.get("n_tries") or 0) if isinstance(d, dict) else -1


def _add_log(entries):
    """判断の記録を足す（同じものは 2 回入れない）"""
    log = WORK.get("log")
    if not isinstance(log, list):
        log = WORK["log"] = []
    seen = {(e.get("t"), e.get("scene"), e.get("ms")) for e in log if isinstance(e, dict)}
    n = 0
    for e in entries if isinstance(entries, list) else []:
        if not (isinstance(e, dict) and e.get("choice") in MD.CHOICES and isinstance(e.get("state"), dict)):
            continue
        k = (e.get("t"), e.get("scene"), e.get("ms"))
        if k not in seen:
            seen.add(k)
            log.append(e)
            n += 1
    if len(log) > LOG_MAX:
        del log[:len(log) - LOG_MAX]
    return n


def _merge_runtime(local):
    """Google ドライブにつなぐ前に，このランタイムの中のファイルに保存した結果があれば，ドライブの結果と合わせる（Round ごとに，回数が多い方）"""
    d = _read_json(local) if os.path.exists(local) else None
    if not d:
        return []
    msgs = []
    for k in KEYS:
        if _edits(d, k) > _edits(WORK, k):
            WORK[k] = d[k]
            msgs.append(k)
    _add_log(d.get("log"))
    if _save_work():
        os.replace(local, local + ".merged")            # 次に setup() を実行したとき，古い結果をもう一度まぜないように
    return msgs


def _where():
    if SAVE["drive"]:
        return "Google ドライブに自動で保存します．"
    return "Google ドライブにつないでいません．接続が切れると，結果は消えます．"


def _compare(key):
    """選手の視点の Round（m1_fp，m1_world）とくらべる，Round 1（上から見る）のいちばんよい回 → {label, good, n}．なければ None．
    ◎ の数は，保存した判断から，今のモデルで数え直したもの"""
    w = WORK.get("m1_bird")
    if key not in ("m1_fp", "m1_world") or not isinstance(w, dict) or not _known(w.get("best")):
        return None
    sc = score_try(w["best"])
    return dict(label="Round 1", good=sc["good"], n=sc["n"])


def _receive(s):
    d = json.loads(s)
    if d["key"] == "log":
        _add_log(d["value"])
    elif d["key"] in KEYS:
        WORK[d["key"]] = d["value"]
    else:
        return {"ok": False, "safe": False, "msg": "知らない名前です"}
    ok = _save_work()
    t = time.strftime("%H:%M:%S")
    if ok and SAVE["drive"]:
        msg = f"Google ドライブに保存しました（{t}）"
    elif ok:
        msg = "Google ドライブに入っていません．「⬇ 保存」でファイルに残そう．"
    else:
        msg = f"保存できませんでした（{SAVE['error']}）．「⬇ 保存」でファイルに残そう．"
    out = {"ok": True, "safe": bool(ok and SAVE["drive"]), "msg": msg}      # safe = Google ドライブに入った（False なら，画面が「⬇ 保存」を出す）
    if d["key"] in ("m1_fp", "m1_world"):               # 選手の視点の Round には，今の Round 1 の成績を返す（セルを先に全部実行した人や，Round 1 をやり直した人にも，新しい数が出るように）
        out["compare"] = _compare(d["key"])
    return out


def _register():
    try:
        from google.colab import output
        from IPython.display import JSON
        output.register_callback("l5_save", lambda s: JSON(_receive(s)))
    except ImportError:
        pass
    import __main__

    def l5_save_b64(b):
        print("L5JSON:" + json.dumps(_receive(base64.b64decode(b).decode("utf-8")), ensure_ascii=False))
    __main__.l5_save_b64 = l5_save_b64


_SEEN = {}


def _sync():
    """画面の「⬇ 保存」で保存したファイル（l5_m1_bird.json など）があれば読みこむ（Python に直接届かなかったときのため）"""
    got = []
    for p in sorted(set(glob.glob("l5_*.json") + glob.glob("/content/l5_*.json")), key=os.path.getmtime):
        if _SEEN.get(p) == os.path.getmtime(p):
            continue
        _SEEN[p] = os.path.getmtime(p)
        d = _read_json(p)
        if d and d.get("key") in KEYS and "value" in d:
            WORK[d["key"]] = d["value"]
            got.append(os.path.basename(p))
        elif d and d.get("key") == "log":
            _add_log(d.get("value"))
            got.append(os.path.basename(p))
    if got:
        _rescore()
        _save_work()
        _say("info", "保存したファイルを読みこみました：" + "，".join(got))
    return got


def load_file():
    """画面の「⬇ 保存」で保存したファイル（l5_….json）を，今すぐ読みこむ"""
    if not _sync():
        _say("ng", "新しい l5_….json が見つかりません．左のファイル一覧（📁）に入れてから実行しよう．")


def reset(key=None):
    """結果を消す（key = "m1" / "m2" / "m3"，Round だけなら "m1_fp" など．書かなければ全部．判断の記録 "log" は残す）"""
    for k in [k for k in KEYS if key is None or k == key or k.startswith(key + "_")]:
        WORK.pop(k, None)
    _save_work()
    _say("info", "結果を消しました．Mission のセルをもう一度実行しよう．")


# ───────────────────────────── 点数（保存した結果から，いつも計算し直す） ─────────────────────────────
def _known(t):
    return (isinstance(t, dict) and isinstance(t.get("rows"), list) and isinstance(t.get("world"), dict)
            and all(isinstance(r, dict) and r.get("scene") in BY_ID for r in t["rows"]))


def counts(q, t):
    """合格に数える回か．Round 4（世界を変える）では，守りが 2 人の回だけ（10 人だと，シュートがいちばんよい手になる場面が多く，いつもシュートでも ◎ がそろうため）"""
    return q["key"] != "m1_world" or t["world"].get("defenders") == 2


def score_try(t):
    """Mission 1 の 1 回ぶん（6 場面）→ {good: ◎ の数, n, mean: 得点の見こみの平均, ms: 判断の時間の平均（時間切れをのぞく）, marks}"""
    marks = [MD.grade(BY_ID[r["scene"]], bool(r.get("mirror")), t["world"], r.get("tau") or 0, r.get("choice")) for r in t["rows"]]
    ms = [r["ms"] for r in t["rows"] if r.get("choice") in MD.CHOICES and isinstance(r.get("ms"), (int, float))]
    return dict(good=sum(m["mark"] == "◎" for m in marks), n=len(marks), mean=sum(m["p"] for m in marks) / len(marks) if marks else 0.0,
                ms=sum(ms) / len(ms) if ms else None, marks=marks)


def _m2_rates(q):
    sc = M2S[q["scene"]]
    return MD.rates(MD.state_at(sc, sc["tau"], False, W1), W1)


def m2_right(q, choice):
    """Mission 2 の答えが合っているか（いちばんよい手の見こみの 85 % 以上）"""
    r = _m2_rates(q)
    return choice in MD.CHOICES and r[choice]["p"] >= MD.C["GRADE_A"] * max(v["p"] for v in r.values())


def _rescore():
    """保存した結果の中の「計算した数字」を，今のモデルで計算し直す（モデルを直したあとに，前の数字が残らないように）．読めない結果は消す"""
    for q in M1:
        w = WORK.get(q["key"])
        if not isinstance(w, dict) or not isinstance(w.get("tries"), list):
            WORK.pop(q["key"], None)
            continue
        w["tries"] = [t for t in w["tries"] if _known(t)]
        cand = w["tries"] + ([w["best"]] if _known(w.get("best")) else [])
        ok = [t for t in cand if counts(q, t)]
        w["best"] = max(ok, key=lambda t: score_try(t)["good"]) if ok else None
        if not cand:
            WORK.pop(q["key"], None)
    for q in M2:
        w = WORK.get(q["key"])
        if not isinstance(w, dict) or not isinstance(w.get("tries"), list) or w.get("scene") != q["scene"]:
            WORK.pop(q["key"], None)
            continue
        r = _m2_rates(q)
        try:
            for t in w["tries"]:
                t["result"] = MD.sample(r, t["c"], MD.rng(t["seed"]))
            for c, sims in (w.get("sims") or {}).items():
                for s in sims:
                    s["goals"] = MD.run_many(r, c, s["seed"], 100)
        except Exception:
            WORK.pop(q["key"], None)
    for q in M3:
        w = WORK.get(q["key"])
        if not isinstance(w, dict) or not isinstance(w.get("tries"), list):
            WORK.pop(q["key"], None)
            continue
        try:
            for t in w["tries"] + ([w["best"]] if isinstance(w.get("best"), dict) else []):
                t["value"] = 0.0 if t["action"] == "lost" else max(MD.m3_value(t["state"]).values())
            cand = w["tries"] + ([w["best"]] if isinstance(w.get("best"), dict) else [])
            w["best"] = max(cand, key=lambda t: t["value"]) if cand else None
        except Exception:
            WORK.pop(q["key"], None)
    if not isinstance(WORK.get("log"), list):
        WORK["log"] = []


def status():
    """Round ごとに，やったか（done）と，合格したか（ok．合格ラインがない Round は None）"""
    out = {}
    for q in M1:
        w = WORK.get(q["key"])
        best = score_try(w["best"])["good"] if w and w.get("best") else None
        out[q["key"]] = dict(done=bool(w and w.get("tries")) or best is not None, ok=None if q["line"] is None else bool(best is not None and best >= q["line"]), good=best)
    for q in M2:
        w = WORK.get(q["key"]) or {}
        out[q["key"]] = dict(done=w.get("answer") is not None, ok=m2_right(q, w.get("answer")), answer=w.get("answer"))
    for q in M3:
        w = WORK.get(q["key"]) or {}
        b = w.get("best")
        out[q["key"]] = dict(done=b is not None, ok=None if q["round"] != 3 else bool(b and b["value"] >= MD.M3["PASS_LINE"]), value=b["value"] if b else None)
    return out


# ───────────────────────────── 準備 ─────────────────────────────
def setup(base=None, drive=True, quiet=False):
    """データを読みこみ，Google ドライブにつなぎ，前回の結果を読みこむ．
    base：課程のリポジトリの URL（.../video-clips/simulation）．Colab では，画面は映像をそこから読む（ノートブックが重くならないように）．
    環境変数 L5_LOCAL があるとき（先生の手元）は，映像を画面に埋めこむ"""
    MEDIA["base"] = None if (not base or os.environ.get("L5_LOCAL")) else _raw(base)
    d = json.load(open(os.path.join(ROOT, "data", "scenes.json"), encoding="utf-8"))
    assert d["model"] == MD.C["VERSION"], "scenes.json を作ったモデルの版が，今のモデルとちがう（work/make_scenes.js --write をやり直す）"
    SCENES[:] = d["scenes"]
    BY_ID.clear(); BY_ID.update({s["id"]: s for s in SCENES})
    M2S.clear(); M2S.update({s["id"]: s for s in d["m2"]})
    OPENING.clear(); OPENING.update(json.load(open(os.path.join(ROOT, "opening", "meta.json"), encoding="utf-8")))
    unsaved = {k: v for k, v in WORK.items() if k in KEYS} if SAVE["error"] and SAVE["path"] else {}      # ファイルに書けなかった結果は，メモリにしかない
    unsaved_log = WORK.get("log") if unsaved else None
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
        if _edits({k: v}, k) > _edits(WORK, k):
            WORK[k] = v
    if unsaved_log:
        _add_log(unsaved_log)
    if SAVE["drive"]:
        _merge_runtime(os.path.abspath(SAVE_NAME))
    _register()
    _font()
    _sync()
    _rescore()
    if quiet:
        return
    if SAVE["drive"]:
        _say("ok", "準備ができました．結果は，Google ドライブ（<b>マイドライブ/sports-analytics-intro</b>）に自動で保存されます．"
             + ("<br>前回の結果が残っています．" if got and any(k in WORK for k in KEYS) else ""))
    else:
        _say("ng", "Google ドライブにつないでいません．もう一度このセルを実行して，「許可」しよう．<br>つながないと，接続が切れたときに，結果が消えます．"
             + ("（" + SAVE["error"] + "）" if SAVE["error"] else ""))


# ───────────────────────────── 画面 ─────────────────────────────
def _raw(base):
    """github.com/<人>/<リポジトリ>/raw/main/... → raw.githubusercontent.com/<人>/<リポジトリ>/main/...（よそのページからも読める場所）"""
    if base.startswith("https://github.com/") and "/raw/" in base:
        head, tail = base[len("https://github.com/"):].split("/raw/", 1)
        return "https://raw.githubusercontent.com/" + head + "/" + tail
    return base


def _media(names):
    """{画面の中の名前: ファイル}（ファイルは assets/public からの場所）→ 画面にわたす MEDIA"""
    if MEDIA["base"]:
        return {k: MEDIA["base"].rstrip("/") + "/" + f for k, f in names.items()}
    return {k: _data_url(os.path.join(ROOT, f)) for k, f in names.items()}


def _widget(data, media=None):
    try:                                                # Colab では，背の高い出力は枠の中のスクロールになる．画面は全体を見せる
        from google.colab import output
        output.no_vertical_scroll()
    except Exception:
        pass
    wd = os.path.join(HERE, "widgets")
    html = open(os.path.join(wd, "sim.html"), encoding="utf-8").read()
    for mark, name in (("/*__BRIDGE__*/", "_bridge.js"), ("/*__CORE__*/", "sim_core.js"), ("/*__DRAW__*/", "sim_draw.js"), ("/*__UI__*/", "sim_ui.js")):
        html = html.replace(mark, open(os.path.join(wd, name), encoding="utf-8").read())
    for key, value in (("__ID__", uuid.uuid4().hex[:8]), ("__MEDIA__", json.dumps(media or {})),
                       ("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"))):
        html = html.replace(key, value)
    display(HTML(html))                                 # 何も返さない（返すと，セルの下に HTML の文字がそのまま出てしまう）


def _need_setup():
    if not SCENES:
        setup(quiet=True)


def _pick(rounds, n, what):
    for i, q in enumerate(rounds):
        if n in (i + 1, str(i + 1), q["key"]):
            return q
    raise ValueError(f"{what} の Round は 1〜{len(rounds)} です")


def opening_data():
    _need_setup()
    return dict(mode="opening", title="試合を見ているとき，私たちはみんな専門家", scene=BY_ID["p1"], where="", **OPEN_TEXT)


def mission1_data(n=1):
    _need_setup()
    q = _pick(M1, n, "Mission 1")
    compare = _compare(q["key"])                        # 選手の視点の Round では，Round 1（上から見る）のいちばんよい回とくらべる
    return dict(mode="m1", title="Mission 1　" + q["title"], round=q["round"], view=q["view"], pass_line=q["line"], scenes=SCENES, world=dict(WORLD0),
                state=WORK.get(q["key"]), save_key=q["key"], where=_where(), compare=compare)


def mission2_data(n=1):
    _need_setup()
    q = _pick(M2, n, "Mission 2")
    return dict(mode="m2", title="Mission 2　" + q["title"], round=q["round"], scene=M2S[q["scene"]], state=WORK.get(q["key"]), save_key=q["key"], where=_where())


def mission3_data(n=1):
    _need_setup()
    q = _pick(M3, n, "Mission 3")
    return dict(mode="m3", title="Mission 3　" + q["title"], round=q["round"], state=WORK.get(q["key"]), save_key=q["key"], where=_where())


def opening():
    """オープニング：試合の映像 → テレビのカメラから，選手の視点へ"""
    _widget(opening_data(), _media({"video": "opening/chance.mp4"}))


def mission1(n=1):
    """Mission 1 の Round n（1 = 上から，2 = テレビのカメラ，3 = 選手の視点，4 = 世界を変える）"""
    _sync()
    _widget(mission1_data(n))


def mission2(n=1):
    """Mission 2 の Round n（1 = 時間を戻して別の手をためす，2 = 予想してからたしかめる）"""
    _sync()
    _widget(mission2_data(n))


def mission3(n=1):
    """Mission 3 の Round n（1 = 止まっている，2 = ボールを追いかける，3 = 空いている場所へ走る）"""
    _sync()
    _widget(mission3_data(n))


# ───────────────────────────── まとめ ─────────────────────────────
def _world_text(w):
    """世界 → [視野，時間，守り]（画面の「時間」のボタンと同じ：speed × slow）"""
    k = (w.get("speed") or 1) * (w.get("slow") or 1)
    return [("360°" if w.get("fov") == 360 else f'{w.get("fov")}°'), "ふつう" if k == 1 else f"{k:g} 倍", f'{w.get("defenders")} 人']


def report():
    """3 つの Mission の結果を，表と図でまとめる（点数は，保存した判断から計算し直したもの）"""
    _need_setup()
    _sync()
    _rescore()
    st = status()
    mark = lambda s: "—" if not s["done"] else "完了" if s["ok"] is None else f'<b style="color:{GREEN}">合格</b>' if s["ok"] else f'<b style="color:{RED}">まだ</b>'      # noqa: E731

    # Mission 1：見え方ごとの成績
    rows, bars = [], []
    for q in M1[:3]:
        w = WORK.get(q["key"])
        if not (w and w.get("best")):
            rows.append([q["title"], "—", "—", "—", "—"])
            continue
        s = score_try(w["best"])
        rows.append([q["title"], f'<b>◎ {s["good"]} / {s["n"]}</b>', _pct(s["mean"]), "—" if s["ms"] is None else f'{s["ms"] / 1000:.1f} 秒', mark(st[q["key"]])])
        bars.append(({"m1_bird": "上から", "m1_tv": "テレビ", "m1_fp": "選手の視点\n（視野 60°）"}[q["key"]], s["good"], True))
    _show(_table(["Mission 1　見え方", "◎ の数", "得点の見こみの平均", "判断の時間の平均", ""], rows, "いちばん ◎ が多かった回の結果．◎ = 得点の見こみがいちばん高い手", "Mission 1　上から見るのと，自分でプレーするのは同じ？"))
    w = WORK.get("m1_world")
    if w and w.get("tries"):
        runs = [(t, score_try(t)) for t in w["tries"]]
        _show(_table(["視野", "時間", "守り", "◎ の数", "得点の見こみの平均", "判断の時間の平均"],
                     [_world_text(t["world"]) + [f'<b>◎ {s["good"]} / {s["n"]}</b>', _pct(s["mean"]), "—" if s["ms"] is None else f'{s["ms"] / 1000:.1f} 秒'] for t, s in runs],
                     "Round 4 の実験の記録（いちばん新しい " + str(len(runs)) + " 回）．" + ("合格：◎ が 5 つ以上の世界が見つかった" if st["m1_world"]["ok"] else "◎ が 5 つ以上の世界は，まだ見つかっていない")
                     + "（合格に数えるのは，守り 2 人の回）"))
        for t, s in runs[-4:]:
            wt = _world_text(t["world"])
            bars.append(("Round 4\n視野 " + wt[0] + ("" if wt[1] == "ふつう" else "\n時間 " + wt[1]) + ("\n守り 10 人" if t["world"].get("defenders") == 10 else ""), s["good"], False))
    if bars:
        try:
            import matplotlib.pyplot as plt
            fig, ax = plt.subplots(figsize=(max(5.5, 1.35 * len(bars) + 1.5), 3.3))
            xs = list(range(len(bars)))
            ax.bar(xs, [b[1] for b in bars], width=0.55, color=["#1A56DB" if b[2] else "#9AA0A6" for b in bars])        # 青 = Round 1〜3，灰色 = Round 4 の実験
            for x, b in zip(xs, bars):
                ax.text(x, b[1] + 0.12, str(b[1]), ha="center", fontsize=13)
            ax.axhline(5, color="#1B7F4B", lw=1.2, ls="--")
            ax.text(1.01, 5, "合格ライン", transform=ax.get_yaxis_transform(), color="#1B7F4B", ha="left", va="center", fontsize=11)
            ax.set_xticks(xs); ax.set_xticklabels([b[0] for b in bars], fontsize=11)
            ax.set_xlim(-0.6, len(bars) - 0.4)
            ax.set_ylim(0, 6.9); ax.set_ylabel("◎ の数（6 場面）")
            ax.set_title("見え方が変わると，よい判断の数はどう変わる？", fontsize=13, loc="left")
            ax.spines[["top", "right"]].set_visible(False)
            _show(f'<img src="{_png(fig)}" style="max-width:100%" alt="見え方ごとの ◎ の数">')
        except Exception as e:                      # 図がかけなくても，表は出す．かけなかったことは，かくさない
            _say("info", "図をかけませんでした（" + str(e)[:80] + "）")

    # Mission 2：1 回の結果と，100 回の結果
    for q in M2:
        w = WORK.get(q["key"])
        if not w:
            _show(_table(["Mission 2　" + q["title"]], [["まだ，やっていません"]]))
            continue
        r = _m2_rates(q)
        rows = []
        for c in MD.CHOICES:
            one = [t["result"] for t in w["tries"] if t["c"] == c]
            sims = (w.get("sims") or {}).get(c) or []
            words = "　".join(f'<span style="color:{GREEN if x == "goal" else GREY}; font-weight:700">{k + 1} 回目：{"ゴール" if x == "goal" else "失敗"}</span>'
                            for k, x in enumerate(one) if k >= len(one) - 3)
            rows.append([FULL[c], words or "—", f'ゴール {sims[-1]["goals"]} / 100 回' if sims else "—", _pct(r[c]["p"]),
                         ("← あなたの答え" if w.get("answer") == c else "") + ("　← あなたの予想" if w.get("predict") == c else "")])
        _show(_table(["手", "1 回ずつためした結果", "100 回シミュレーション", "得点の見こみ（計算）", ""], rows, "あなたの答え：" + mark(st[q["key"]]), "Mission 2　" + q["title"]))

    # Mission 3：動き方ごとの，味方の得点の見こみ
    rows, bars = [], []
    for q in M3:
        w = WORK.get(q["key"])
        if not (w and w.get("best")):
            rows.append([q["title"], "—", "—", "—"])
            continue
        t = w["best"] if q["round"] == 3 else w["tries"][-1] if w.get("tries") else w["best"]
        act = {"lost": "A がボールを取られた", "pass": "A が B にパス", "shoot": "A がシュート"}[t["action"]]
        rows.append([q["title"], act, f'<b>{_pct(t["value"])}</b>', mark(st[q["key"]]) if q["round"] == 3 else ""])
        bars.append((q["title"].split("　")[1], t["value"]))
    _show(_table(["Mission 3　あなたの動き", "どうなった", "得点の見こみ", ""], rows, f'Round 3 は，いちばんよかった回．合格は {_pct(MD.M3["PASS_LINE"])} 以上', "Mission 3　ボールにさわらずに勝てる？"))
    if bars:
        try:
            import matplotlib.pyplot as plt
            fig, ax = plt.subplots(figsize=(6.4, 3.2))
            xs = list(range(len(bars)))
            ax.bar(xs, [100 * b[1] for b in bars], width=0.55, color="#1A56DB")
            for x, b in zip(xs, bars):
                ax.text(x, 100 * b[1] + 1, _pct(b[1]), ha="center", fontsize=13)
            ax.axhline(100 * MD.M3["PASS_LINE"], color="#1B7F4B", lw=1.2, ls="--")
            ax.text(1.01, 100 * MD.M3["PASS_LINE"], "合格ライン", transform=ax.get_yaxis_transform(), color="#1B7F4B", ha="left", va="center", fontsize=11)
            ax.set_xticks(xs); ax.set_xticklabels([b[0] for b in bars], fontsize=11)
            ax.set_xlim(-0.6, len(bars) - 0.4)
            ax.set_ylim(0, max(45, 100 * max(b[1] for b in bars) + 10)); ax.set_ylabel("得点の見こみ（%）")
            ax.set_title("ボールにさわらない選手の動きで，得点の見こみはどう変わる？", fontsize=13, loc="left")
            ax.spines[["top", "right"]].set_visible(False)
            _show(f'<img src="{_png(fig)}" style="max-width:100%" alt="動き方ごとの得点の見こみ">')
        except Exception as e:                      # 図がかけなくても，表は出す．かけなかったことは，かくさない
            _say("info", "図をかけませんでした（" + str(e)[:80] + "）")
    n = len(WORK.get("log") or [])
    _say("info", f"あなたの判断の記録：{n} こ（次の回の L6 で使います）")
