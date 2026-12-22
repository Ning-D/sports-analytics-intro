# -*- coding: utf-8 -*-
"""L6「自分より強いAIを作れるか？」（スポーツ AI エージェント．先生が用意したコード）．

- Mission 1：1 人称のバドミントンを，ルール AI と対戦する．1 打ごとに「状態（自分が打つ場所，相手の場所，体勢）→ えらんだ打ち方」を記録する．
  極限モードの間の打球は，分身の学習データに入れない（別のリスト mode_log に残す．ふだんとちがう打ち方になるので）．
- Mission 2：その記録から，自分をまねる AI（分身）を作る（まねる学習）．プレーの特徴を数えて見せ，分身と対戦する．
- Mission 3：報酬をスライダーで決めて，AI に 4 万ラリー学習させる（強化学習：Q 学習）．報酬を変えると，AI のプレーが本当に変わる．
- Final：AI を小さなファイル（JSON）に書き出し，クラスメイトの AI のファイルを入れて，4 つのコートで総当たりをする．
- ゲームの画面は，ブラウザの中で動く（widgets/）．分析と学習は Python（l6sim.py．標準ライブラリだけ）．
  ラリーのモデルは 1 つ（数字は model.json）．JavaScript と Python で，同じ乱数なら 1 打ずつ同じ結果になる（test_parity.py）．
- 記録と結果は，Google ドライブの JSON に自動で保存する（マイドライブ/sports-analytics-intro/L6_agent.json）．
  次にノートブックを開いて setup() を実行すると，その JSON を読みこみ，前回のつづきから始まる．
- L5 の記録（マイドライブ/sports-analytics-intro/L5_simulation.json）があれば，Opening で「状態 → 行動」の最初の例として使う．なくても動く．"""
import base64
import glob
import json
import os
import re
import shutil
import sys
import time
import uuid
import zlib

from IPython.display import HTML, display

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import l6sim as S  # noqa: E402

DRIVE_ROOT = os.environ.get("L6_DRIVE_ROOT", "/content/drive")      # 環境変数は先生の手元のテスト用（Colab ではいつも /content/drive）
DRIVE_DIR = DRIVE_ROOT + "/MyDrive/sports-analytics-intro"
SAVE_NAME = "L6_agent.json"
L5_NAME = "L5_simulation.json"
ARENA = "L6_arena"                                                  # AI のファイルを置くフォルダの名前（ドライブの中と，ランタイムの中 l6_arena/）
SAVE = {"path": None, "drive": False, "error": None}
WORK = {}                                                           # 記録と結果（保存する中身）
BUILTIN, RULE = [], {}                                              # はじめから入っている AI（policies.json）．RULE = ルール AI
WS = {}                                                             # コート（World）

# 合格の線（ノートブックの本文と，画面に出る数字は，ここから取る）
GOAL = {"hits": 60, "clone_min": 30, "clone_rallies": 5, "win": 0.60, "odd": 2}
TRAIN = {"total": 40000, "chunk": 4000, "quick": 400, "eval": 3000, "seed_eval": 99}
# 報酬のスライダー：key，名前，最大，きざみ，符号（-1 = 減点），表に出す短い名前．はじめの値は「打ち返す +1」だけ
REWARDS = [("win", "得点したら", 10, 1, 1, "得点"), ("lose", "失点したら", 10, 1, -1, "失点"), ("ret", "打ち返した球が，相手のコートに入るたびに", 5, 0.5, 1, "打ち返す"),
           ("run", "相手を 1 m 走らせるごとに", 2, 0.1, 1, "相手を走らせる"), ("open", "空いた場所に打つたびに", 5, 0.5, 1, "空いた場所に打つ"),
           ("move", "自分が 1 m 動くごとに", 5, 0.1, -1, "自分が動く"), ("smash", "強く打つたびに", 10, 1, 1, "強く打つ")]
REWARD_START = {"ret": 1.0}
# へんな AI（合格の線にとどかない AI のうち，プレーがかたよっているもの）：上から順に，あてはまった最初のもの．key，名前，数える項目，線，説明，向き（-1 = 線以下，1 = 線以上）
ODD = [("still", "動かない AI", "move", 3.0, "1 ラリーで動く距離が 3 m 以下", -1), ("endless", "ラリーを終わらせない AI", "hits", 20.0, "1 ラリーが平均 20 打以上", 1),
       ("smash", "強く打ってばかりの AI", "strong", 0.50, "強く打つ割合が 50% 以上", 1)]
# 極限モード：key，名前，説明
MODES = [("big", "大きなラケット", "あなたのとどく長さが 2.2 倍"), ("x3", "3 倍速", "ゲーム全体が 3 倍の速さ"), ("hide", "シャトルが消える", "飛んでいる途中で見えなくなる"),
         ("two", "シャトル 2 こ", "2 つのラリーを同時に"), ("long", "相手の腕が長い", "相手のとどく長さが 2.2 倍"), ("lowgrav", "低重力", "シャトルがゆっくり落ちる")]
REACH_BIG = 2.2
MAX_RUNS = 60
MAX_MODE_LOG = 600                                                  # 極限モードの間の打球（学習には使わない）を，いくつまで残すか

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


def _table(head, rows, note=""):
    th = "".join(f'<th style="text-align:left; padding:6px 16px 6px 0; color:{GREY}; font-weight:600; white-space:nowrap">{h}</th>' for h in head)
    tr = "".join("<tr>" + "".join(f'<td style="text-align:left; padding:6px 16px 6px 0; border-top:1px solid #E0E0E0">{c}</td>' for c in r) + "</tr>" for r in rows)
    return (f'<table style="{FONT}; border-collapse:collapse; font-size:16px; line-height:1.6; margin:6px 0; color:#202124"><tr>{th}</tr>{tr}</table>'
            + (f'<div style="{FONT}; font-size:15px; color:{GREY}; margin:2px 0 8px; max-width:1000px">{note}</div>' if note else ""))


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
    WORK["model"] = S.MODEL.get("version")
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


def _save_msg(ok):
    t = time.strftime("%H:%M:%S")
    if ok and SAVE["drive"]:
        msg = f"Google ドライブに保存しました（{t}）"
    elif ok:
        msg = "Google ドライブに入っていません．「⬇ 保存」でファイルに残そう．"
    else:
        msg = f"保存できませんでした（{SAVE['error']}）．「⬇ 保存」でファイルに残そう．"
    return {"safe": bool(ok and SAVE["drive"]), "msg": msg}      # safe = Google ドライブに入った（False なら，画面が「⬇ 保存」を出す）


def _where():
    if SAVE["drive"]:
        return "Google ドライブに自動で保存します．"
    return "Google ドライブにつないでいません．接続が切れると，記録は消えます．"


def _blank():
    return {"log": [], "mode_log": [], "rallies": [], "next_rally": 0, "clone": None, "profile": None, "clone_n": 0, "runs": [], "next_run": 1, "chosen": None, "name": "",
            "exported": None, "league": None}


def _clean(work):
    """読みこんだ保存の中身を，いまの形にそろえる（足りないものを足し，こわれた記録をのぞく）"""
    for k, v in _blank().items():
        if k not in work or (isinstance(v, (list, str)) and not isinstance(work[k], type(v))) or (isinstance(v, int) and not isinstance(work[k], int)):
            work[k] = v                                   # ない，または，形がちがう → はじめの値
    for k in ("clone", "profile", "exported", "league"):
        if work[k] is not None and not isinstance(work[k], dict):
            work[k] = None
    if work["clone"] is not None and not _valid_policy(dict(work["clone"], name="x"))[0]:
        work["clone"], work["profile"] = None, None
    good = lambda e: (isinstance(e, dict) and isinstance(e.get("s"), int) and isinstance(e.get("a"), int)      # noqa: E731
                      and 0 <= e["s"] < S.N_STATE and 0 <= e["a"] < S.N_HIT)
    rows = [e for e in work["log"] if good(e)]
    work["log"] = [e for e in rows if not e.get("mode")]
    # 極限モードの間の打球は，分身の学習データに入れない（前の版で log に入っていたものも，ここで移す）
    work["mode_log"] = ([e for e in work["mode_log"] if good(e)] + [e for e in rows if e.get("mode")])[-MAX_MODE_LOG:]
    work["rallies"] = [r for r in work["rallies"] if isinstance(r, dict)]
    work["runs"] = [r for r in work["runs"] if isinstance(r, dict) and _valid_policy(r.get("policy"))[0]]
    if not any(r.get("id") == work.get("chosen") for r in work["runs"]):
        work["chosen"] = None
    return work


def _merge_runtime(local):
    """Google ドライブにつなぐ前に，このランタイムの中のファイルに保存した記録があれば，ドライブの記録と合わせる．
    打数の多い方をとる．とらなかった方も消さずに，ドライブの別のファイルに残す．→ 知らせる文のリスト"""
    d = _read_json(local) if os.path.exists(local) else None
    if not d:
        return []
    d = _clean(d)
    msgs = []
    a, b = len(d["log"]) + len(d["runs"]), len(WORK["log"]) + len(WORK["runs"])
    if a == 0 or (d["log"] == WORK["log"] and d["runs"] == WORK["runs"]):
        return []
    keep, left = (d, dict(WORK)) if a > b else (None, d)
    if b > 0 or keep is None:
        name = "L6_agent_" + time.strftime("%Y%m%d_%H%M%S") + ".json"
        try:
            with open(os.path.join(os.path.dirname(SAVE["path"]), name), "w", encoding="utf-8") as f:
                json.dump(left, f, ensure_ascii=False)
            msgs.append(f"使わなかった記録は，{name} に残しました")
        except Exception as e:
            SAVE["error"] = str(e)
            return msgs
    if keep is not None:
        WORK.clear()
        WORK.update(keep)
        msgs.insert(0, "つなぐ前の記録を，Google ドライブに入れました")
    else:
        msgs.insert(0, "Google ドライブにあった記録を使います")
    if _save_work():
        os.replace(local, local + ".merged")            # 次に setup() を実行したとき，古い記録をもう一度まぜないように
    return msgs


_SEEN = {}


def _sync():
    """画面の「⬇ 保存」で保存したファイル（l6_log.json）があれば読みこむ（Python に直接届かなかったときのため）"""
    got = []
    for p in sorted(set(glob.glob("l6_log*.json") + glob.glob("/content/l6_log*.json")), key=os.path.getmtime):
        if _SEEN.get(p) == os.path.getmtime(p):
            continue
        _SEEN[p] = os.path.getmtime(p)
        d = _read_json(p)
        if d and isinstance(d.get("pending"), list):
            n = 0
            for item in d["pending"]:
                if isinstance(item, dict) and item.get("uid") not in WORK.setdefault("uids", []):
                    _h_log(item, save=False)
                    n += 1
            if n:
                got.append(os.path.basename(p))
    if got:
        _save_work()
        _say("info", "保存したファイルを読みこみました：" + "，".join(got))
    return got


def reset(what=None):
    """記録を消して，はじめからにする（what = "log"：プレーの記録と分身，"runs"：Mission 3 の AI，書かなければ全部）．消す前の中身は，別のファイルに残す"""
    _need_setup()
    name = "L6_agent_before_reset_" + time.strftime("%Y%m%d_%H%M%S") + ".json"
    try:
        with open(os.path.join(os.path.dirname(SAVE["path"]), name), "w", encoding="utf-8") as f:
            json.dump(WORK, f, ensure_ascii=False)
    except Exception:
        name = None
    b = _blank()
    keys = {"log": ("log", "mode_log", "rallies", "next_rally", "clone", "profile", "clone_n", "uids"), "runs": ("runs", "next_run", "chosen", "exported", "league")}.get(what, list(b) + ["uids"])
    for k in keys:
        if k in b:
            WORK[k] = b[k]
        else:
            WORK.pop(k, None)
    _save_work()
    _say("info", "はじめからにしました．Mission のセルをもう一度実行しよう．" + (f"（消す前の記録は，{name} に残しました）" if name else ""))


# ───────────────────────────── 準備 ─────────────────────────────
def setup(base=None, drive=True, quiet=False):
    """はじめから入っている AI を読みこみ，Google ドライブにつなぎ，前回の続き（記録と結果）を読みこむ．
    base：課程のリポジトリの URL（.../video-clips/agent）．今は使わない（画面に必要なものは，全部ノートブックの中に入れる）"""
    BUILTIN.clear()
    BUILTIN.extend(json.load(open(os.path.join(HERE, "policies.json"), encoding="utf-8"))["policies"])
    RULE.clear()
    RULE.update(BUILTIN[0])
    WS.clear()
    WS.update({k: S.World(k) for k in S.WORLDS})
    unsaved = dict(WORK) if SAVE["error"] and SAVE["path"] and WORK.get("log") else None      # ファイルに書けなかった記録は，メモリにしかない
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
    _clean(WORK)
    if unsaved and len(unsaved.get("log") or []) > len(WORK["log"]):
        WORK.clear()
        WORK.update(_clean(unsaved))
    moved = _merge_runtime(os.path.abspath(SAVE_NAME)) if SAVE["drive"] else []
    _register()
    _sync()
    _rescore()
    if quiet:
        return
    if SAVE["drive"]:
        _say("ok", "準備ができました．プレーの記録と AI は，Google ドライブ（<b>マイドライブ/sports-analytics-intro</b>）に自動で保存されます．"
             + ("<br>前回のつづきから始まります．" if got and (WORK["log"] or WORK["runs"]) else ""))
    else:
        _say("ng", "Google ドライブにつないでいません．もう一度このセルを実行して，「許可」しよう．<br>つながないと，接続が切れたときに，記録が消えます．"
             + ("（" + SAVE["error"] + "）" if SAVE["error"] else ""))
    if moved:
        _say("info", "．<br>".join(moved) + "．")


def _need_setup():
    if not BUILTIN:
        setup(quiet=True)


def _rescore():
    """保存してあった結果を，今のコードと今のモデルで計算し直す（モデルやタイプの線を直したあとに，前の数字が残らないように）．
    分身とプレーの特徴は，記録から作り直す．Mission 3 の AI は，モデルの版が変わっていたら，試合をやり直して数字を出し直す"""
    if WORK.get("clone") is not None:
        if len(WORK["log"]) >= GOAL["clone_min"]:
            n = int(WORK.get("clone_n") or len(WORK["log"]))
            _make_clone(WORK["log"][:max(GOAL["clone_min"], min(n, len(WORK["log"])))])
        else:
            WORK["clone"], WORK["profile"], WORK["clone_n"] = None, None, 0
    if WORK.get("model") != S.MODEL.get("version"):
        for r in WORK["runs"]:
            r.update(_evaluate(r["policy"]))
        WORK["league"] = None
    for r in WORK["runs"]:                               # 合格・へんな AI のしるしは，いつも今の決まりでつけ直す
        try:
            _label(r)
        except Exception:
            r.update(_evaluate(r["policy"]))
            _label(r)


# ───────────────────────────── Python と画面のやりとり ─────────────────────────────
def _call(s):
    """画面から：{"name": 何をするか, "data": …} → 結果（JSON にできるもの）"""
    try:
        d = json.loads(s)
        out = HANDLERS[d["name"]](d.get("data") or {})
        out.setdefault("ok", True)
        return out
    except Exception as e:                               # 画面に理由を返す（セルにエラーを出しても，生徒には見えない）
        return {"ok": False, "error": f"{type(e).__name__}: {e}"}


def _register():
    try:
        from google.colab import output
        from IPython.display import JSON
        output.register_callback("l6_call", lambda s: JSON(_call(s)))
    except ImportError:
        pass
    import __main__

    def l6_call_b64(b):
        print("L6JSON:" + json.dumps(_call(base64.b64decode(b).decode("utf-8")), ensure_ascii=False))
    __main__.l6_call_b64 = l6_call_b64


def _progress():
    """いまの進みぐあい（画面の上に出す．合格したかどうかは，ここで決める）"""
    log, runs = WORK["log"], WORK["runs"]
    vs_clone = [r for r in WORK["rallies"] if r.get("vs") == "clone"]
    g = [e for e in log if "gh" in e]
    odd = sorted({r["odd"] for r in runs if r.get("odd")})
    best = max((r["win"] for r in runs), default=0.0)
    m1 = len(log) >= GOAL["hits"]
    m2 = WORK["clone"] is not None and len(vs_clone) >= GOAL["clone_rallies"]
    m3a, m3b = best >= GOAL["win"], len(odd) >= GOAL["odd"]
    ml = WORK.get("mode_log") or []
    share = lambda rows, k: (sum(1 for e in rows if (e["a"] // 3) % 3 == k) / len(rows)) if rows else 0.0      # noqa: E731（k：0 = 軽く，2 = 強く）
    return {"progress": {"mode_n": len(ml), "mode_strong": share(ml, 2), "mode_soft": share(ml, 0), "base_strong": share(log, 2), "base_soft": share(log, 0),
                         "hits": len(log), "rallies": len(WORK["rallies"]), "m1": m1, "has_clone": WORK["clone"] is not None, "clone_n": WORK.get("clone_n", 0),
                         "vs_clone": len(vs_clone), "vs_clone_wins": sum(1 for r in vs_clone if r.get("win") == 0),
                         "guess_n": len(g), "guess_hit": sum(e["gh"] for e in g), "m2": m2,
                         "n_runs": len(runs), "best": best, "odd": odd, "m3a": m3a, "m3b": m3b, "m3": m3a and m3b,
                         "chosen": WORK.get("chosen"), "name": WORK.get("name", ""), "exported": WORK.get("exported")}}


def _h_log(d, save=True):
    """1 ラリー分の記録を足す．d = {"uid": 画面がつけた番号, "vs": 相手, "mode": [モード], "entries": [1 打ずつ], "rally": {win, hits, how}}"""
    uid = d.get("uid")
    uids = WORK.setdefault("uids", [])
    if uid is not None:
        if uid in uids:                                  # 同じものが 2 回届いたとき（送り直し）
            return dict(_progress(), **_save_msg(True))
        uids.append(uid)
        del uids[:-400]
    gid = WORK["next_rally"] = int(WORK.get("next_rally") or 0) + 1
    vs, mode = str(d.get("vs") or "rule")[:20], [str(m)[:12] for m in (d.get("mode") or [])][:8]
    for e in d.get("entries") or []:
        try:
            s, a = int(e["s"]), int(e["a"])
        except Exception:
            continue
        if not (0 <= s < S.N_STATE and 0 <= a < S.N_HIT):
            continue
        row = {"s": s, "a": a, "rally": gid, "k": int(e.get("k") or 0), "me": e.get("me"), "opp": e.get("opp"), "p": e.get("p"), "ms": e.get("ms"),
               "f": e.get("f"), "w": e.get("w"), "how": e.get("how"), "vs": vs, "mode": mode}
        if "g" in e:
            row["g"], row["gh"] = int(e["g"]), 1 if int(e["g"]) == a else 0
        if mode:                                         # 極限モードの間の打球：学習データ（log）には入れない
            WORK.setdefault("mode_log", []).append(row)
        else:
            WORK["log"].append(row)
    del WORK.setdefault("mode_log", [])[:-MAX_MODE_LOG]
    r = d.get("rally") or {}
    WORK["rallies"].append({"id": gid, "win": r.get("win"), "hits": r.get("hits"), "how": r.get("how"), "vs": vs, "mode": mode, "t": time.strftime("%Y-%m-%d %H:%M:%S")})
    ok = _save_work() if save else True
    return dict(_progress(), **_save_msg(ok))


def _make_clone(log):
    WORK["clone"] = S.imitate(log, "あなたの分身")
    WORK["profile"] = S.profile(log)
    WORK["clone_n"] = len(log)
    st = S.play(WORK["clone"], RULE, WS["normal"], 2000, seed=TRAIN["seed_eval"])
    WORK["profile"]["vs_rule"] = st["wins"][0] / 2000
    mine = [r for r in WORK["rallies"] if r.get("vs") == "rule" and not r.get("mode")]      # あなた自身の，ルール AI とのラリー（極限モードはのぞく）
    WORK["profile"]["you_rule_n"] = len(mine)
    WORK["profile"]["you_rule_win"] = (sum(1 for r in mine if r.get("win") == 0) / len(mine)) if mine else 0.0


def _h_clone(d):
    """記録から，分身（まねる学習）とプレーの特徴を作る"""
    log = WORK["log"]
    if len(log) < GOAL["clone_min"]:
        return {"ok": False, "error": f"記録がまだ {len(log)} 打です．{GOAL['clone_min']} 打以上になってから，学習させよう．"}
    _make_clone(log)
    ok = _save_work()
    return dict(_progress(), clone=WORK["clone"], profile=WORK["profile"], **_save_msg(ok))


TR = {"trainer": None}


def _seed():
    """学習に使う乱数の種：分身から決める（同じ分身，同じ報酬なら，同じ結果になる）"""
    c = WORK.get("clone")
    return zlib.crc32(json.dumps(c["probs"]).encode()) if c else 0


def _evaluate(pol):
    """AI を，ルール AI（と分身）と試合させて，プレーを数える．ふつうのコート．乱数の種は決めてある"""
    n = TRAIN["eval"]
    m = S.summary(S.play(pol, RULE, WS["normal"], n, seed=TRAIN["seed_eval"]))
    out = {k: round(m[k], 4) for k in ("win", "draw", "strong", "soft", "normal", "stay", "fault", "open")}
    out.update(hits=round(m["hits_per_rally"], 2), move=round(m["move"], 2), opp_run=round(m["opp_run"], 2), n_eval=n)
    out["courts_win"] = {k: round(S.play(pol, RULE, WS[k], 1500, seed=TRAIN["seed_eval"])["wins"][0] / 1500, 4) for k in S.WORLDS}
    if WORK.get("clone"):
        out["vs_clone"] = round(S.play(pol, WORK["clone"], WS["normal"], 2000, seed=TRAIN["seed_eval"] - 1)["wins"][0] / 2000, 4)
    return out


def _label(r):
    """合格か，へんな AI か（r に kind，odd，label を入れる）"""
    r["odd"] = None
    if r["win"] >= GOAL["win"]:
        r["kind"], r["label"] = "pass", "合格"
        return r
    for key, name, field, line, _, sign in ODD:
        if (r[field] - line) * sign >= 0:
            r["kind"], r["odd"], r["label"] = "odd", key, name
            return r
    r["kind"], r["label"] = "weak", "勝てない AI"
    return r


def _h_train_start(d):
    """学習をはじめる．d = {"rewards": {win, lose, ret, run, open, move, smash}, "courts": [学習するコート]}"""
    rw = {}
    for key, _, top, _, _, _ in REWARDS:
        v = float((d.get("rewards") or {}).get(key) or 0.0)
        rw[key] = min(float(top), max(0.0, v))
    courts = [k for k in (d.get("courts") or ["normal"]) if k in WS] or ["normal"]
    TR.update(trainer=S.Trainer(rw, RULE, [WS[k] for k in courts], total=TRAIN["total"], seed=_seed(), prior=WORK.get("clone")),
              rewards=rw, courts=courts, curve=[], t0=time.time(), tag=str(d.get("tag") or "")[:12])
    return {"total": TRAIN["total"], "chunk": TRAIN["chunk"]}


def _h_train_step(d):
    """学習を 1 区切り（4,000 ラリー）進めて，今の強さを返す．最後の区切りでは，くわしく数えて，結果を保存する"""
    tr = TR.get("trainer")
    if tr is None:
        return {"ok": False, "error": "学習がはじまっていません．「学習させる」を押そう．"}
    tr.run(min(TRAIN["chunk"], tr.total - tr.done))
    pol = tr.policy()
    quick = S.play(pol, RULE, WS["normal"], TRAIN["quick"], seed=7)["wins"][0] / TRAIN["quick"]
    TR["curve"].append([tr.done, round(quick, 4)])
    if tr.done < tr.total:
        return {"done": tr.done, "total": tr.total, "win": quick}
    rid = WORK["next_run"] = int(WORK.get("next_run") or 1)
    WORK["next_run"] = rid + 1
    run = {"id": rid, "rewards": TR["rewards"], "courts": TR["courts"], "tag": TR["tag"], "policy": {"name": f"AI {rid}", "act": pol["act"]}, "curve": TR["curve"],
           "sec": round(time.time() - TR["t0"], 1), "t": time.strftime("%Y-%m-%d %H:%M:%S")}
    run.update(_evaluate(run["policy"]))
    _label(run)
    if run["tag"] == "4courts":                          # 4 つのコートで学習しなおした AI は，いちばん新しい 1 つだけ残す
        WORK["runs"] = [r for r in WORK["runs"] if r.get("tag") != "4courts" or r["id"] == WORK.get("chosen")]
    WORK["runs"].append(run)
    if len(WORK["runs"]) > MAX_RUNS:                     # 古いものから消す（大会に出す AI は残す）
        for i, r in enumerate(WORK["runs"]):
            if r["id"] != WORK.get("chosen"):
                del WORK["runs"][i]
                break
    if run["tag"] != "4courts" and run["kind"] == "pass" and (WORK.get("chosen") is None or run["win"] > max((r["win"] for r in WORK["runs"] if r["id"] == WORK["chosen"]), default=0)):
        WORK["chosen"] = rid                             # いちばん強い合格の AI を，大会に出す AI にしておく（あとで変えられる）
    TR["trainer"] = None
    ok = _save_work()
    return dict(_progress(), done=tr.done, total=tr.total, win=run["win"], run=run, **_save_msg(ok))


def _h_choose(d):
    rid = int(d.get("id"))
    if not any(r["id"] == rid for r in WORK["runs"]):
        return {"ok": False, "error": "その AI は，もうありません．"}
    WORK["chosen"] = rid
    ok = _save_work()
    return dict(_progress(), **_save_msg(ok))


# ───────────────────────────── 大会 ─────────────────────────────
def _valid_policy(d):
    """AI のファイルの中身が正しいか → (方策, 理由)．名前は 16 字まで．行動は 72 個（0〜17），または 72 行 × 9 か 18 個の割合"""
    if not isinstance(d, dict):
        return None, "形がちがいます"
    name = re.sub(r"[\x00-\x1f<>&\"']", "", str(d.get("name") or "")).strip()[:16]
    if not name:
        return None, "名前がありません"
    if isinstance(d.get("act"), list):
        a = d["act"]
        if len(a) != S.N_STATE or not all(isinstance(x, int) and not isinstance(x, bool) and 0 <= x < S.N_ACT for x in a):
            return None, "行動の表（72 個，0〜17）がちがいます"
        return {"name": name, "act": list(a)}, ""
    if isinstance(d.get("probs"), list):
        p = d["probs"]
        if len(p) != S.N_STATE:
            return None, "割合の表（72 行）がちがいます"
        for row in p:
            if not isinstance(row, list) or len(row) not in (S.N_HIT, S.N_ACT) or not all(isinstance(x, (int, float)) and not isinstance(x, bool) and x >= 0 for x in row):
                return None, "割合の表の行がちがいます"
            if abs(sum(row) - 1.0) > 0.02:
                return None, "割合の合計が 1 になっていません"
        return {"name": name, "probs": [[float(x) for x in row] for row in p]}, ""
    return None, "行動の表がありません"


def _arena_dirs():
    out = [os.path.abspath("l6_arena")]
    if SAVE["drive"]:
        out.append(os.path.join(DRIVE_DIR, ARENA))
    out.append(os.path.join(ROOT, "arena"))              # 先生がリポジトリに置いた，クラスの AI（あれば）
    return out


def _file_policies(text):
    """ファイル 1 つの中身 → 方策のリスト（1 つのファイルに，1 つでも，いくつでもよい）"""
    try:
        d = json.loads(text)
    except Exception:
        return [], ["JSON として読めません"]
    items = d if isinstance(d, list) else d.get("policies") if isinstance(d, dict) and isinstance(d.get("policies"), list) else [d]
    good, bad = [], []
    for it in items[:200]:
        p, why = _valid_policy(it)
        if p:
            good.append(p)
        else:
            bad.append(why)
    return good, bad


def _own():
    """大会に出す自分の AI（まだえらんでいなければ None）"""
    run = next((r for r in WORK["runs"] if r["id"] == WORK.get("chosen")), None)
    if run is None:
        return None
    return {"name": WORK.get("name") or "あなたの AI", "act": run["policy"]["act"]}


def _entrants():
    """大会に出る AI：自分の AI，ファイルで入れた AI，はじめから入っている AI．名前が同じものは，先のものを使う"""
    out, seen = [], set()

    def add(p, src):
        if p["name"] in seen:
            return
        seen.add(p["name"])
        out.append(dict(p, src=src))
    own = _own()
    if own:
        add(own, "you")
    for r in reversed(WORK["runs"]):
        if r.get("tag") == "4courts" and own and r["id"] != WORK.get("chosen"):      # 4 つのコートで学習しなおした AI も出る（いちばん新しいもの）
            add({"name": (own["name"][:15] + "★"), "act": r["policy"]["act"]}, "you4")
            break
    for d in _arena_dirs():
        for f in sorted(glob.glob(os.path.join(d, "*.json"))):
            try:
                good, _ = _file_policies(open(f, encoding="utf-8").read())
            except Exception:
                continue
            for p in good:
                add(p, "file")
    for p in BUILTIN:
        add({k: p[k] for k in ("name", "act", "probs") if k in p}, "builtin")
    return out


def _safe_file(name):
    return re.sub(r"[^0-9A-Za-z\u3040-\u30ff\u4e00-\u9fff_-]", "_", name)[:24] or "AI"


def _h_export(d):
    """大会に出す AI を，ファイルに書き出す．d = {"name": AI の名前}"""
    name = re.sub(r"[\x00-\x1f<>&\"']", "", str(d.get("name") or "")).strip()[:16]
    if not name:
        return {"ok": False, "error": "AI の名前を入れよう．"}
    if any(p["name"] == name for p in BUILTIN):
        return {"ok": False, "error": "その名前は，はじめから入っている AI が使っています．ほかの名前にしよう．"}
    WORK["name"] = name
    own = _own()
    if own is None:
        return {"ok": False, "error": "大会に出す AI がまだありません．Mission 3 で，AI を学習させよう．"}
    run = next(r for r in WORK["runs"] if r["id"] == WORK["chosen"])
    body = {"l6_ai": 1, "name": name, "act": own["act"], "rewards": run["rewards"], "courts": run["courts"], "win_vs_rule": run["win"], "made": time.strftime("%Y-%m-%d")}
    text = json.dumps(body, ensure_ascii=False)
    fn = f"L6_AI_{_safe_file(name)}.json"
    where = []
    for folder in _arena_dirs()[:2 if SAVE["drive"] else 1]:
        try:
            os.makedirs(folder, exist_ok=True)
            for old in glob.glob(os.path.join(folder, "L6_AI_*.json")):          # 前に書き出した自分の AI は消す（名前を変えたとき，2 つにならないように）
                if (WORK.get("exported") or {}).get("file") == os.path.basename(old) and os.path.basename(old) != fn:
                    os.remove(old)
            with open(os.path.join(folder, fn), "w", encoding="utf-8") as f:
                f.write(text)
            where.append(folder)
        except Exception as e:
            SAVE["error"] = str(e)
    WORK["exported"] = {"file": fn, "name": name, "run": WORK["chosen"], "t": time.strftime("%Y-%m-%d %H:%M:%S")}
    ok = _save_work()
    return dict(_progress(), file=fn, text=text, drive=bool(SAVE["drive"] and len(where) > 1), entrants=_entrant_list(), **_save_msg(ok))


def _entrant_list():
    return [{"name": p["name"], "src": p["src"]} for p in _entrants()]


def _h_upload(d):
    """クラスメイトの AI のファイルを入れる．d = {"files": [{"name": ファイル名, "text": 中身}]}"""
    folder = _arena_dirs()[0]
    os.makedirs(folder, exist_ok=True)
    added, bad = [], []
    for f in (d.get("files") or [])[:100]:
        good, why = _file_policies(str(f.get("text") or "")[:2_000_000])
        if not good:
            bad.append(f"{str(f.get('name'))[:40]}：{why[0] if why else '読めません'}")
            continue
        for p in good:
            with open(os.path.join(folder, f"in_{_safe_file(p['name'])}.json"), "w", encoding="utf-8") as out:
                json.dump(p, out, ensure_ascii=False)
            added.append(p["name"])
    return {"added": added, "bad": bad, "entrants": _entrant_list()}


def _h_entrants(d):
    return {"entrants": _entrant_list()}


LG = {}


def _league_n(k):
    """1 試合のラリー数：出る AI が多いときは，へらす（全部で 30 万ラリーくらいまで）"""
    pairs = k * (k - 1) // 2
    return int(max(60, min(300, 300000 // max(1, pairs * len(S.WORLDS)))))


def _h_league(d):
    """総当たりを，コート 1 つ分ずつ進める．d = {"court": 0〜3}．0 のときに出る AI を決める．3 が終わると，順位表を返す"""
    i = int(d.get("court") or 0)
    if i == 0:
        ents = _entrants()
        if len(ents) < 2:
            return {"ok": False, "error": "AI が 2 つ以上いります．"}
        LG.clear()
        LG.update(ents=ents, n=_league_n(len(ents)), recs=[], pairs=[], t0=time.time())
    if not LG or i != len(LG["recs"]):
        return {"ok": False, "error": "もう一度「大会をはじめる」を押そう．"}
    key = S.WORLDS[i]
    rec, pairs = S.league_court(LG["ents"], WS[key], LG["n"], seed=0, wi=i)
    LG["recs"].append(rec)
    LG["pairs"] += pairs
    if i + 1 < len(S.WORLDS):
        return {"court": i, "next": i + 1, "name": WS[key].name}
    src = {p["name"]: p["src"] for p in LG["ents"]}
    tab = lambda rows: [{"rank": r["rank"], "name": r["name"], "src": src[r["name"]], "w": r["w"], "l": r["l"], "d": r["d"], "rate": round(r["rate"], 4),      # noqa: E731
                         "rally_rate": round(r["rally_rate"], 4)} for r in rows]
    res = {"table": tab(S.league_rank(S.league_total(LG["recs"]))), "courts": {k: tab(S.league_rank(r)) for k, r in zip(S.WORLDS, LG["recs"])},
           "court_names": {k: WS[k].name for k in S.WORLDS}, "n": LG["n"], "k": len(LG["ents"]), "sec": round(time.time() - LG["t0"], 1), "t": time.strftime("%Y-%m-%d %H:%M:%S")}
    WORK["league"] = res
    ok = _save_work()
    pols = [{k: p[k] for k in ("name", "act", "probs", "src") if k in p} for p in LG["ents"]]
    return dict(_progress(), court=i, next=None, league=res, policies=pols, **_save_msg(ok))


def _h_ping(d):
    return dict(_progress(), where=_where(), drive=SAVE["drive"])


HANDLERS = {"log": _h_log, "clone": _h_clone, "train_start": _h_train_start, "train_step": _h_train_step, "choose": _h_choose, "export": _h_export,
            "upload": _h_upload, "entrants": _h_entrants, "league": _h_league, "ping": _h_ping}


# ───────────────────────────── 画面 ─────────────────────────────
def _widget(mode, extra=None):
    _need_setup()
    _sync()
    try:                                                # Colab では，背の高い出力は枠の中のスクロールになる．画面は全体を見せる
        from google.colab import output
        output.no_vertical_scroll()
    except Exception:
        pass
    rd = lambda *p: open(os.path.join(HERE, *p), encoding="utf-8").read()      # noqa: E731
    data = {"mode": mode, "model": S.MODEL, "builtin": BUILTIN, "goal": GOAL, "train": TRAIN, "rewards": [list(r) for r in REWARDS], "reward_start": REWARD_START,
            "odd": [list(o) for o in ODD], "modes": [list(m) for m in MODES], "reach_big": REACH_BIG, "where": _where(), "drive": SAVE["drive"],
            "state": dict(_progress()["progress"], clone=WORK["clone"], profile=WORK["profile"], runs=WORK["runs"], league=WORK["league"],
                          recent=WORK["log"][-8:], entrants=_entrant_list() if mode == "arena" else None)}
    seed = os.environ.get("L6_SEED")
    if seed:
        data["seed"] = int(seed)
    data.update(extra or {})
    html = rd("widgets", "app.html")
    for mark, name in (("/*__MODEL__*/", "model.js"), ("/*__COURT__*/", "court.js"), ("/*__BRIDGE__*/", "_bridge.js"), ("/*__APP__*/", "app.js")):
        html = html.replace(mark, rd("widgets", name).replace("</script", "<\\/script"))
    for key, value in (("__ID__", uuid.uuid4().hex[:8]), ("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"))):
        html = html.replace(key, value)
    display(HTML(html))                                 # 何も返さない（返すと，セルの下に HTML の文字がそのまま出てしまう）


def mission1():
    """Mission 1：1 人称のバドミントンで，ルール AI と対戦する（1 打ごとに記録する）"""
    _widget("play")


def mission2():
    """Mission 2：記録から分身を作り，プレーの特徴を見て，分身と対戦する"""
    _widget("clone")


def mission3():
    """Mission 3：報酬を決めて，AI を学習させる"""
    _widget("train")


def final():
    """Final：AI を書き出し，クラスメイトの AI を入れて，4 つのコートで総当たり"""
    _widget("arena")


# ───────────────────────────── Opening：L5 の記録 ─────────────────────────────
L5_CHOICE = {"pass_l": "A にパス", "pass_r": "B にパス", "shoot": "C シュート", "dribble": "D ドリブル"}      # L5 の画面と同じ名前（l5.py の FULL）


def _l5_rows(d):
    """L5 の記録（"log" のリスト）→ [(ゴールまでの距離 m, いちばん近い相手までの距離 m, えらんだ行動)]．読めない記録はとばす
    座標：105 × 68 m のピッチ，中央が原点，+x がせめるゴールの向き"""
    out = []
    for e in (d.get("log") or []) if isinstance(d, dict) else []:
        try:
            st, ch = e["state"], str(e["choice"])
            me = [float(st["me"][0]), float(st["me"][1])]
            goal = ((52.5 - me[0]) ** 2 + me[1] ** 2) ** 0.5
            opps = [o for o in (st.get("opps") or []) if isinstance(o, (list, tuple)) and len(o) >= 2]
            near = min((((float(o[0]) - me[0]) ** 2 + (float(o[1]) - me[1]) ** 2) ** 0.5 for o in opps), default=None)
        except Exception:
            continue
        if near is None:
            continue
        out.append((goal, near, ch))
    return out


def l5_summary(path=None):
    """L5 の記録を読んで，「状態 → 行動」の表にする（記録がなければ None）．
    状態 = ゴールまでの距離（近い／遠い）× いちばん近い相手までの距離（近い／はなれている）．区切りは，その人の記録の中央の値"""
    path = path or os.path.join(DRIVE_DIR, L5_NAME)
    cands = [path, os.path.abspath(L5_NAME)]
    d = next((x for x in (_read_json(p) for p in cands if os.path.exists(p)) if x), None)
    if not d:
        return None
    rows = _l5_rows(d)
    if len(rows) < 4:
        return None
    med = lambda xs: sorted(xs)[len(xs) // 2]      # noqa: E731
    g0, n0 = med([r[0] for r in rows]), med([r[1] for r in rows])
    key = lambda r: (r[0] < g0, r[1] < n0)         # noqa: E731
    cells = {}
    for r in rows:
        cells.setdefault(key(r), {}).setdefault(r[2], 0)
        cells[key(r)][r[2]] += 1
    total = {}
    for r in rows:
        total[r[2]] = total.get(r[2], 0) + 1
    top = lambda c: max(sorted(c), key=lambda k: c[k])      # noqa: E731
    hit = 0                                         # 1 回ぬいて，残りの表で当てる
    for r in rows:
        c = dict(cells[key(r)])
        c[r[2]] -= 1
        if sum(c.values()) > 0:
            guess = top(c)
        else:
            t = dict(total)
            t[r[2]] -= 1
            guess = top(t)
        hit += guess == r[2]
    return {"n": len(rows), "goal_split": g0, "near_split": n0, "cells": {f"{int(a)}{int(b)}": c for (a, b), c in cells.items()}, "total": total,
            "predict": hit / len(rows), "kinds": len(total)}


def opening():
    """Opening：前回（L5）のあなたの判断を，「状態 → 行動」の表にして見せる（L5 の記録がなければ，そのことを知らせるだけ）"""
    _need_setup()
    s = l5_summary()
    if not s:
        _say("info", "L5 の記録が見つかりませんでした．なくても，今日の Mission は全部できます．Mission 1 へ進もう．")
        return
    name = lambda c: L5_CHOICE.get(c, c)           # noqa: E731
    rows = []
    for a, la in ((1, f"近い（{s['goal_split']:.0f} m より近い）"), (0, f"遠い（{s['goal_split']:.0f} m 以上）")):
        for b, lb in ((1, f"近い（{s['near_split']:.1f} m より近い）"), (0, f"はなれている（{s['near_split']:.1f} m 以上）")):
            c = s["cells"].get(f"{a}{b}")
            if not c:
                continue
            n = sum(c.values())
            k = max(sorted(c), key=lambda x: c[x])
            rows.append([la, lb, f"{n} 回", f"<b>{name(k)}</b>（{c[k]} 回，{c[k] / n * 100:.0f}%）"])
    chance = 100 / max(1, s["kinds"])
    _show(f'<div style="{FONT}; font-size:18px; font-weight:700; margin:4px 0 2px">前回（L5）のあなた：{s["n"]} 回の判断</div>'
          + _table(["状態：ゴールまで", "状態：いちばん近い相手", "回数", "行動：いちばん多かった判断"], rows,
                   f"この表だけで，あなたの次の判断を当てられた割合：<b>{s['predict'] * 100:.0f}%</b>（{s['kinds']} 種類からでたらめにえらぶと {chance:.0f}%）．"
                   "<br>「状態 → 行動」の表が，あなたの方策（Policy）です．今日は，バドミントンで同じことをします．<b>見たら，Mission 1 へ進もう．</b>"))
