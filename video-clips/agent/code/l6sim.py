# -*- coding: utf-8 -*-
"""L6 のラリーのモデル（Python 版）と，AI の学習．

- ラリーのモデルは，ブラウザのゲーム（widgets/model.js）と同じもの．数字は model.json に 1 つだけ書いてあり，両方がそれを読む．
  同じ乱数（mulberry32）を使うと，JavaScript と Python で 1 打ずつ同じ結果になる（test_parity.py）．
- 座標：どの選手も「自分の向き」で考える．x = 左右（右が +），y = ネットからの距離（m）．
- 1 打：打つ人が行動（左・中・右 × 軽く・ふつう・強く，AI はさらに「中央にもどる／その場にのこる」）をえらぶ
  → 落下点（ねらった点 + ばらつき．体勢がくずれているほど大きい）→ ネット・アウトならミス
  → 受ける人が，飛んでいる時間のうちに，とどくか（とどかなければ，打った人の得点）
- 状態（72 通り）＝ 自分が打つ場所（左・中・右 × 前・後ろ）× 相手のいる場所（左・中・右 × 前・後ろ）× 体勢（余裕がある／ぎりぎり）
- まねる学習（imitate）：同じ状態で，その人がえらんだ行動の割合を数える（にた状態の割合も少しまぜる）．
- 強化学習（Trainer）：Q 学習．報酬の重みは，生徒がスライダーで決める．
標準ライブラリだけを使う（numpy もいらない）．"""
import json
import math
import os
import random

HERE = os.path.dirname(os.path.abspath(__file__))
MODEL = json.load(open(os.path.join(HERE, "model.json"), encoding="utf-8"))

N_LAT, N_DEPTH, N_ZONE = 3, 2, 6
N_STATE = N_ZONE * N_ZONE * 2          # 72
N_DIR, N_POWER = 3, 3
N_HIT = N_DIR * N_POWER                # 9：人がえらべる行動
N_ACT = N_HIT * 2                      # 18：AI は「その場にのこる」もえらべる
DIRS = ["左", "中", "右"]
POWERS = [s["name"] for s in MODEL["shots"]]          # 軽く，ふつう，強く
LATS = ["左", "中", "右"]
DEPTHS = ["前", "後ろ"]
M32 = 0xFFFFFFFF


class Mulberry:
    """JavaScript と同じ乱数（mulberry32）．random() は 0 以上 1 未満"""

    def __init__(self, seed):
        self.a = int(seed) & M32

    def random(self):
        self.a = (self.a + 0x6D2B79F5) & M32
        t = self.a
        t = ((t ^ (t >> 15)) * (t | 1)) & M32
        t = t ^ ((t + (((t ^ (t >> 7)) * (t | 61)) & M32)) & M32)
        return ((t ^ (t >> 14)) & M32) / 4294967296.0


class World:
    """コート 1 つ分の数字（model.json の worlds の 1 つ + モード）"""
    __slots__ = ("key", "name", "half", "L", "bx", "by", "front", "latx", "v", "vrec", "tau", "reach", "dirx", "ty", "t0", "tk", "tq", "hang", "sx", "sy",
                 "net", "calm", "low", "pk", "open", "max_hits", "speed", "width", "spec")

    def __init__(self, key="normal", speed=None, hang=None, width=None, reach=None, name=None):
        m = MODEL
        spec = dict(m["worlds"][key]) if key in m["worlds"] else dict(m["worlds"]["normal"])
        if speed is not None:
            spec["speed"] = speed
        if hang is not None:
            spec["hang"] = list(hang)
        if width is not None:
            spec["width"] = width
        self.key, self.name, self.spec = key, name or spec.get("name", key), spec
        self.speed, self.width = float(spec["speed"]), float(spec["width"])
        W = m["court"]["W"] * self.width
        self.half, self.L = W / 2.0, float(m["court"]["L"])
        self.bx, self.by = float(m["base"][0]), float(m["base"][1])
        self.front, self.latx = float(m["front"]), m["lat"] * W
        p = m["player"]
        self.v, self.vrec, self.tau = float(p["v"]), float(p["v_rec"]), float(p["tau"])
        r = reach if reach is not None else spec.get("reach") or [p["reach"], p["reach"]]
        self.reach = [float(r[0]), float(r[1])]
        self.dirx = [d * W for d in m["dirs"]]
        self.ty = [float(s["y"]) for s in m["shots"]]
        self.t0 = [float(s["t0"]) for s in m["shots"]]
        self.tk = [float(s["tk"]) for s in m["shots"]]
        self.tq = [float(s.get("tq", 0.0)) for s in m["shots"]]          # 遠くへ飛ぶほど，おそくなる分
        self.hang = [float(h) / self.speed for h in spec["hang"]]          # 飛んでいる時間に掛ける数（速いコートほど小さい）
        self.sx = [float(s["sx"]) for s in m["shots"]]
        self.sy = [float(s["sy"]) for s in m["shots"]]
        self.pk = [float(s["pk"]) for s in m["shots"]]          # 体勢がくずれたときに，ばらつきが大きくなる度合い（強い球ほど大きい）
        self.net, self.calm, self.open = float(m["net"]), float(m["calm"]), float(m["open"])
        self.low = float(m.get("low", 0.0))          # 軽く打たれた球（低い球）を受けた人の体勢は，少なくともこの値（余裕がない）
        self.max_hits = int(m["max_hits"])


WORLDS = list(MODEL["worlds"])          # normal，fast，lowgrav，wide


# ───────────────────────────── 状態と行動 ─────────────────────────────
def zone(w, x, y):
    """場所 → 0〜5（左・中・右 × 前・後ろ）"""
    return (0 if x < -w.latx else 2 if x > w.latx else 1) * 2 + (0 if y < w.front else 1)


def state(w, hx, hy, hp, rx, ry):
    """打つ人から見た状態（0〜71）．相手の左右は，打つ人の向きに直す（相手の x は，向きが逆）"""
    return zone(w, hx, hy) * 12 + zone(w, -rx, ry) * 2 + (1 if hp > w.calm else 0)


def state_parts(s):
    """状態の番号 → (自分の左右, 自分の前後, 相手の左右, 相手の前後, 体勢)"""
    mz, rest = divmod(s, 12)
    oz, pr = divmod(rest, 2)
    return mz // 2, mz % 2, oz // 2, oz % 2, pr


def action_parts(a):
    """行動の番号 → (方向 0〜2, 強さ 0〜2, のこる 0/1)"""
    return a % 3, (a // 3) % 3, a // 9


def state_name(s):
    ml, md, ol, od, pr = state_parts(s)
    return f"自分：{LATS[ml]}・{DEPTHS[md]}，相手：{LATS[ol]}・{DEPTHS[od]}，{'ぎりぎり' if pr else '余裕'}"


def action_name(a):
    d, p, st = action_parts(a)
    return f"{DIRS[d]}へ・{POWERS[p]}" + ("・もどらない" if st else "")


def shot(w, hx, hy, hp, rx, ry, a, rnd, rr):
    """1 打．打つ人 (hx, hy，体勢 hp)，受ける人 (rx, ry，とどく長さ rr)，行動 a，乱数 rnd．
    → (fault, lx, ly, T, nhx, nhy, mv, d, cover, run)
    fault：0 = 入った，1 = ネット，2 = アウト．(lx, ly) = 落下点（受ける人の向き）．T = 飛んでいる時間．
    (nhx, nhy) = 打った人が T の間にもどった場所，mv = そのとき動いた距離．d = 受ける人から落下点までの距離，
    cover = 受ける人がとどく距離（走れる距離 run + rr）．d が cover より大きければ，とどかない"""
    d3 = a % 3
    pw = (a // 3) % 3
    m = 1.0 + w.pk[pw] * (hp - w.calm) / (1.0 - w.calm) if hp > w.calm else 1.0
    n1 = (rnd() + rnd() + rnd() - 1.5) * 2.0
    n2 = (rnd() + rnd() + rnd() - 1.5) * 2.0
    lx = -w.dirx[d3] + w.sx[pw] * m * n1
    ly = w.ty[pw] + w.sy[pw] * m * n2
    if ly < w.net:
        fault = 1
    elif lx < -w.half or lx > w.half or ly > w.L:
        fault = 2
    else:
        fault = 0
    dx = hx + lx
    dy = hy + ly
    dist = math.sqrt(dx * dx + dy * dy)
    T = (w.t0[pw] + (w.tk[pw] + w.tq[pw] * dist) * dist) * w.hang[pw]
    if a >= 9:                                   # その場にのこる
        nhx, nhy, mv = hx, hy, 0.0
    else:                                        # 中央にもどる
        bx = w.bx - hx
        by = w.by - hy
        db = math.sqrt(bx * bx + by * by)
        go = w.vrec * T
        if db <= go:
            nhx, nhy, mv = w.bx, w.by, db
        else:
            k = go / db
            nhx, nhy, mv = hx + bx * k, hy + by * k, go
    ex = lx - rx
    ey = ly - ry
    d = math.sqrt(ex * ex + ey * ey)
    t = T - w.tau
    run = w.v * t if t > 0.0 else 0.0
    return fault, lx, ly, T, nhx, nhy, mv, d, run + rr, run


def pressure(w, a, d, cover):
    """受けた人の体勢（0 = 余裕，1 = ぎりぎり）＝ 落下点までの距離 ÷ とどく距離．軽く打たれた球は低いので，少なくとも w.low（余裕がない）"""
    p = d / cover
    if (a // 3) % 3 == 0 and p < w.low:
        p = w.low
    return p


# ───────────────────────────── 方策（AI の決め方） ─────────────────────────────
class Policy:
    """方策 = 状態ごとの，行動の決め方．
    {"name": …, "act": [72 個の行動]}（いつも同じ行動）か，{"name": …, "probs": [72 × 9 か 18 個の割合]}（割合どおりにえらぶ）"""

    def __init__(self, d):
        self.d = d
        self.name = d.get("name", "AI")
        if "act" in d:
            self.act = [int(a) for a in d["act"]]
            self.cum = None
        else:
            self.act = None
            self.cum, self.last = [], []
            for row in d["probs"]:
                c, t, last = [], 0.0, 0
                for i, p in enumerate(row):
                    t += p
                    c.append(t)
                    if p > 0:
                        last = i
                self.cum.append(c)
                self.last.append(last)

    def choose(self, s, rnd):
        if self.cum is None:
            return self.act[s]
        u = rnd()
        c = self.cum[s]
        for a in range(len(c)):
            if u < c[a]:
                return a
        return self.last[s]

    def probs(self, s):
        """状態 s での，18 個の行動の割合"""
        if self.cum is None:
            return [1.0 if a == self.act[s] else 0.0 for a in range(N_ACT)]
        row = list(self.d["probs"][s])
        return row + [0.0] * (N_ACT - len(row))


def as_policy(p):
    return p if isinstance(p, Policy) else Policy(p)


# ───────────────────────────── ラリー ─────────────────────────────
ST_KEYS = ("hits", "net", "out", "winners", "soft", "normal", "strong", "left", "centre", "right", "stay", "open", "move", "opp_run")


def new_stats():
    return {"rallies": 0, "wins": [0, 0], "draws": 0, "total_hits": 0, "side": [dict.fromkeys(ST_KEYS, 0.0), dict.fromkeys(ST_KEYS, 0.0)]}


def rally(w, pol, rnd, server=0, st=None, trace=None):
    """1 ラリー．pol = (A の方策, B の方策)．→ 勝った側（0 = A，1 = B，-1 = 引き分け：打数が上限になった）．
    st（new_stats()）をわたすと，数を足していく．trace（リスト）をわたすと，1 打ずつの記録を入れる"""
    px = [w.bx, w.bx]
    py = [w.by, w.by]
    pp = [0.0, 0.0]
    h = server
    win = -1
    n = 0
    while n < w.max_hits:
        r = 1 - h
        s = state(w, px[h], py[h], pp[h], px[r], py[r])
        a = pol[h].choose(s, rnd)
        fault, lx, ly, T, nhx, nhy, mv, d, cover, run = shot(w, px[h], py[h], pp[h], px[r], py[r], a, rnd, w.reach[r])
        n += 1
        need = d - w.reach[r]
        chase = 0.0 if need <= 0.0 else (need if need < run else run)
        if st is not None:
            q = st["side"][h]
            q["hits"] += 1
            q[("soft", "normal", "strong")[(a // 3) % 3]] += 1
            q[("left", "centre", "right")[a % 3]] += 1
            q["stay"] += a >= 9
            q["move"] += mv
            if fault:
                q["net" if fault == 1 else "out"] += 1
            else:
                q["open"] += d >= w.open
                q["opp_run"] += chase
                st["side"][r]["move"] += chase
                if d > cover:
                    q["winners"] += 1
        if trace is not None:
            trace.append({"h": h, "s": s, "a": a, "from": [px[h], py[h]], "p": pp[h], "opp": [px[r], py[r]], "fault": fault, "land": [lx, ly], "T": T,
                          "back": [nhx, nhy], "d": d, "cover": cover})
        if fault:
            win = r
            break
        if d > cover:
            win = h
            break
        px[h], py[h] = nhx, nhy
        px[r], py[r], pp[r] = lx, ly, pressure(w, a, d, cover)
        h = r
    if st is not None:
        st["rallies"] += 1
        st["total_hits"] += n
        if win < 0:
            st["draws"] += 1
        else:
            st["wins"][win] += 1
    return win


def play(pa, pb, w, n=1000, seed=0, rnd=None):
    """A と B が n ラリー（サーブは交代）．→ new_stats() の形の数"""
    pol = (as_policy(pa), as_policy(pb))
    rnd = rnd or random.Random(seed).random
    st = new_stats()
    for i in range(n):
        rally(w, pol, rnd, i % 2, st)
    return st


def summary(st, side=0):
    """play() の数 → 見せるための割合（side の側から）"""
    q, n = st["side"][side], max(1, st["rallies"])
    hits = max(1.0, q["hits"])
    return {"rallies": st["rallies"], "win": st["wins"][side] / n, "lose": st["wins"][1 - side] / n, "draw": st["draws"] / n,
            "hits_per_rally": st["total_hits"] / n, "strong": q["strong"] / hits, "soft": q["soft"] / hits, "normal": q["normal"] / hits,
            "left": q["left"] / hits, "right": q["right"] / hits, "centre": q["centre"] / hits,
            "fault": (q["net"] + q["out"]) / hits, "stay": q["stay"] / hits, "open": q["open"] / hits,
            "move": q["move"] / n, "opp_run": q["opp_run"] / n, "winners": q["winners"] / n}


# ───────────────────────────── まねる学習 ─────────────────────────────
def _counts(log):
    """記録（1 つが {"s": 状態, "a": 行動 0〜8}）→ 数えた表：同じ状態 / 相手の場所と自分の前後が同じ / 相手の場所が同じ / 全体"""
    full = [[0.0] * N_HIT for _ in range(N_STATE)]
    mid = {}
    opp = [[0.0] * N_HIT for _ in range(N_ZONE)]
    allc = [0.0] * N_HIT
    for e in log:
        _add(full, mid, opp, allc, int(e["s"]), int(e["a"]) % N_HIT, 1.0)
    return full, mid, opp, allc


def _add(full, mid, opp, allc, s, a, v):
    ml, md, ol, od, pr = state_parts(s)
    full[s][a] += v
    mid.setdefault((ol, od, md), [0.0] * N_HIT)[a] += v
    opp[ol * 2 + od][a] += v
    allc[a] += v


_ZERO = [0.0] * N_HIT


def _row(full, mid, opp, allc, s, m):
    """状態 s での，9 個の行動の割合．回数が少ない状態は，にた状態の割合を m 回分まぜる"""
    ml, md, ol, od, pr = state_parts(s)
    n_all = sum(allc)
    p_all = [(c + 0.5) / (n_all + 0.5 * N_HIT) for c in allc]
    c_opp = opp[ol * 2 + od]
    n_opp = sum(c_opp)
    p_opp = [(c_opp[a] + m * p_all[a]) / (n_opp + m) for a in range(N_HIT)]
    c_mid = mid.get((ol, od, md), _ZERO)
    n_mid = sum(c_mid)
    p_mid = [(c_mid[a] + m * p_opp[a]) / (n_mid + m) for a in range(N_HIT)]
    n_s = sum(full[s])
    row = [(full[s][a] + m * p_mid[a]) / (n_s + m) for a in range(N_HIT)]
    t = sum(row)
    return [round(x / t, 5) for x in row]


def imitate(log, name="分身", m=2.0):
    """記録から，その人をまねる方策を作る．
    同じ状態でえらんだ割合を数える．回数が少ない状態は，にた状態（相手の場所と自分の前後が同じ → 相手の場所が同じ → 全体）の割合を，m 回分まぜる"""
    c = _counts(log)
    return {"name": name, "kind": "imitation", "n": int(sum(c[3])), "probs": [_row(*c, s, m) for s in range(N_STATE)]}


def predict_rate(log, m=2.0):
    """「次の一手」を当てた割合：1 つずつ，その 1 回をぬいた記録で学習した方策の，いちばん割合の大きい行動が，本当の行動と同じだった割合．
    方向だけ，強さだけの割合も返す → (全部, 方向, 強さ)"""
    n = len(log)
    if n < 2:
        return 0.0, 0.0, 0.0
    c = _counts(log)
    hit = hd = hp = 0
    for e in log:
        s, a = int(e["s"]), int(e["a"]) % N_HIT
        _add(*c, s, a, -1.0)                        # この 1 回をぬく
        row = _row(*c, s, m)
        _add(*c, s, a, 1.0)
        best = max(range(N_HIT), key=lambda k: (row[k], -k))
        hit += best == a
        pd = [row[0] + row[3] + row[6], row[1] + row[4] + row[7], row[2] + row[5] + row[8]]
        pp = [sum(row[0:3]), sum(row[3:6]), sum(row[6:9])]
        hd += max(range(3), key=lambda k: (pd[k], -k)) == a % 3
        hp += max(range(3), key=lambda k: (pp[k], -k)) == a // 3
    return hit / n, hd / n, hp / n


def _top(counts, names):
    """いちばん多いもの → (名前, 割合, 回数の合計)"""
    n = sum(counts)
    k = max(range(len(counts)), key=lambda i: (counts[i], -i))
    return names[k], (counts[k] / n) if n else 0.0, int(n)


HABIT_MIN = 5          # くせの表に出すのは，その場面が 5 回以上あったとき


def profile(log):
    """記録から，その人のプレーの特徴（全部，数えた数字）"""
    n = len(log)
    if not n:
        return {"n": 0}
    dirs, pows, acts = [0, 0, 0], [0, 0, 0], [0] * N_HIT
    openside = same = pairs = side_n = 0
    keys = ("me_left", "me_right", "me_front", "me_back", "tight", "calm", "opp_left", "opp_right", "opp_front")
    sit = {k: [[0, 0, 0], [0, 0, 0]] for k in keys}      # 場面ごとの [方向の数, 強さの数]
    for i, e in enumerate(log):
        s, a = int(e["s"]), int(e["a"]) % N_HIT
        d, p = a % 3, a // 3
        ml, md, ol, od, pr = state_parts(s)
        dirs[d] += 1
        pows[p] += 1
        acts[a] += 1
        if ol != 1:                                  # 相手が左か右にいるとき，いない側へ打った
            side_n += 1
            openside += (d == 2 - ol)
        for key, on in (("me_left", ml == 0), ("me_right", ml == 2), ("me_front", md == 0), ("me_back", md == 1), ("tight", pr == 1), ("calm", pr == 0),
                        ("opp_left", ol == 0), ("opp_right", ol == 2), ("opp_front", od == 0)):
            if on:
                sit[key][0][d] += 1
                sit[key][1][p] += 1
        if i and e.get("rally") is not None and e.get("rally") == log[i - 1].get("rally"):
            pairs += 1
            same += (d == int(log[i - 1]["a"]) % 3) and d != 1
    acc, acc_d, acc_p = predict_rate(log)
    top = max(range(N_HIT), key=lambda k: (acts[k], -k))
    habits = []
    for key, label, which in (("me_left", "左で打つとき", 0), ("me_right", "右で打つとき", 0), ("me_front", "前で打つとき", 1), ("me_back", "後ろで打つとき", 1),
                              ("tight", "ぎりぎりのとき", 1), ("calm", "余裕があるとき", 1),
                              ("opp_left", "相手が左にいるとき", 0), ("opp_right", "相手が右にいるとき", 0), ("opp_front", "相手が前にいるとき", 1)):
        name, share, cnt = _top(sit[key][which], [x + "へ" for x in DIRS] if which == 0 else POWERS)
        if cnt >= HABIT_MIN:
            habits.append({"when": label, "what": name, "share": share, "n": cnt})
    out = {"n": n, "left": dirs[0] / n, "centre": dirs[1] / n, "right": dirs[2] / n, "soft": pows[0] / n, "normal": pows[1] / n, "strong": pows[2] / n,
           "open_side": (openside / side_n) if side_n else None, "open_side_n": side_n, "same_side": (same / pairs) if pairs else None, "pairs": pairs,
           "top_action": action_name(top), "top_share": acts[top] / n, "habits": habits,
           "predict": acc, "predict_dir": acc_d, "predict_power": acc_p, "chance": 1.0 / N_HIT}
    out["type"], out["type_why"] = player_type(out)
    return out


TYPE_RULE = {"attack": 0.45, "defend": 0.60, "predict": 0.50, "unpredict": 0.20}      # タイプを決める線（「くわしく」に書く）


def player_type(p):
    """特徴の数字 → タイプ（上から順に，あてはまった最初のもの）"""
    if p["strong"] >= TYPE_RULE["attack"]:
        return "攻撃型", f"強く打つ割合が {p['strong'] * 100:.0f}%"
    if p["normal"] >= TYPE_RULE["defend"]:
        return "守備型", f"高く奥へ返す（ふつう）割合が {p['normal'] * 100:.0f}%"
    if p["predict"] >= TYPE_RULE["predict"]:
        return "読みやすい選手", f"次の一手を，AI が {p['predict'] * 100:.0f}% 当てた"
    if p["predict"] <= TYPE_RULE["unpredict"]:
        return "予測不能型", f"次の一手を，AI は {p['predict'] * 100:.0f}% しか当てられない"
    return "バランス型", "強さも方向も，かたよりが小さい"


# ───────────────────────────── 強化学習（Q 学習） ─────────────────────────────
REWARD_KEYS = ("win", "lose", "ret", "run", "open", "move", "smash")


class Trainer:
    """Q 学習で，方策を育てる．学習する AI は A 側，相手は決まった方策（B 側）．
    rewards：{"win": 得点したら +，"lose": 失点したら −，"ret": 打ち返した球が，相手のコートに入るたびに +，"run": 相手を 1 m 走らせるごとに +，
              "open": 空いた場所（相手から open m 以上）に打つたびに +，"move": 自分が 1 m 動くごとに −，"smash": 強く打つたびに +}
    worlds：学習するコート（いくつか入れると，ラリーごとに順番に変える）
    prior：出発点にする方策（その人の分身）．まだ試していない状態では，分身と同じ行動をえらぶ"""

    def __init__(self, rewards, opp, worlds, total=40000, seed=0, prior=None, gamma=0.9, eps=(0.5, 0.0), allow_stay=True, alpha=(0.6, 0.01)):
        self.rw = {k: float(rewards.get(k, 0.0)) for k in REWARD_KEYS}
        self.opp = as_policy(opp)
        self.worlds = list(worlds)
        self.total, self.done = int(total), 0
        self.rnd = random.Random(seed).random
        self.gamma, self.eps, self.alpha = gamma, eps, alpha
        self.na = N_ACT if allow_stay else N_HIT
        self.Q = [[0.0] * self.na for _ in range(N_STATE)]
        self.N = [[0] * self.na for _ in range(N_STATE)]
        if prior is not None:
            pr = as_policy(prior)
            for s in range(N_STATE):
                row = pr.probs(s)
                for a in range(self.na):
                    self.Q[s][a] = 1e-3 * row[a]

    def run(self, n):
        """n ラリー分，学習を進める"""
        Q, N, rnd, gamma, na = self.Q, self.N, self.rnd, self.gamma, self.na
        rw = self.rw
        a_pow, a_min = self.alpha
        w_win, w_lose, w_ret, w_run, w_open, w_move, w_smash = (rw[k] for k in REWARD_KEYS)
        opp = self.opp
        for _ in range(n):
            i = self.done
            w = self.worlds[i % len(self.worlds)]
            frac = i / self.total if i < self.total else 1.0
            eps = self.eps[0] + (self.eps[1] - self.eps[0]) * frac
            px = [w.bx, w.bx]
            py = [w.by, w.by]
            pp = [0.0, 0.0]
            h = (i // len(self.worlds)) % 2
            ps = pa = -1
            pr = 0.0
            hits = 0
            end = False
            while hits < w.max_hits:
                r = 1 - h
                if h == 0:
                    s = state(w, px[0], py[0], pp[0], px[1], py[1])
                    row = Q[s]
                    if ps >= 0:                                    # 前の自分の 1 打の結果を，学習する
                        k = N[ps][pa] = N[ps][pa] + 1
                        al = 1.0 / k ** a_pow
                        if al < a_min:
                            al = a_min
                        Q[ps][pa] += al * (pr + gamma * max(row) - Q[ps][pa])
                    if rnd() < eps:
                        a = int(rnd() * na)
                    else:
                        a = row.index(max(row))
                    fault, lx, ly, T, nhx, nhy, mv, d, cover, run = shot(w, px[0], py[0], pp[0], px[1], py[1], a, rnd, w.reach[1])
                    hits += 1
                    ps, pa = s, a
                    pr = (w_smash if (a // 3) % 3 == 2 else 0.0) - w_move * mv
                    if fault:
                        pr -= w_lose
                        end = True
                        break
                    need = d - w.reach[1]
                    pr += w_ret + w_run * (0.0 if need <= 0.0 else (need if need < run else run))
                    if d >= w.open:
                        pr += w_open
                    if d > cover:
                        pr += w_win
                        end = True
                        break
                    px[0], py[0] = nhx, nhy
                    p = d / cover
                    if (a // 3) % 3 == 0 and p < w.low:
                        p = w.low
                    px[1], py[1], pp[1] = lx, ly, p
                else:
                    s2 = state(w, px[1], py[1], pp[1], px[0], py[0])
                    a2 = opp.choose(s2, rnd)
                    fault, lx, ly, T, nhx, nhy, mv, d, cover, run = shot(w, px[1], py[1], pp[1], px[0], py[0], a2, rnd, w.reach[0])
                    hits += 1
                    if fault:
                        pr += w_win
                        end = True
                        break
                    need = d - w.reach[0]
                    pr -= w_move * (0.0 if need <= 0.0 else (need if need < run else run))
                    if d > cover:
                        pr -= w_lose
                        end = True
                        break
                    px[1], py[1] = nhx, nhy
                    p = d / cover
                    if (a2 // 3) % 3 == 0 and p < w.low:
                        p = w.low
                    px[0], py[0], pp[0] = lx, ly, p
                h = r
            if ps >= 0:                                            # ラリーの最後の 1 打（その先はない）
                k = N[ps][pa] = N[ps][pa] + 1
                al = 1.0 / k ** a_pow
                if al < a_min:
                    al = a_min
                Q[ps][pa] += al * (pr - Q[ps][pa])
            self.done += 1
        return self.done

    def policy(self, name="学習した AI"):
        """いまの Q で，いちばん値の高い行動をえらぶ方策"""
        return {"name": name, "kind": "rl", "act": [row.index(max(row)) for row in self.Q], "rewards": dict(self.rw), "rallies": self.done,
                "courts": [w.key for w in self.worlds]}


# ───────────────────────────── 大会（総当たり） ─────────────────────────────
def league_court(pols, w, n=300, seed=0, wi=0):
    """1 つのコートでの総当たり．どの組も n ラリー（サーブは交代）．試合 = 1 つの組の n ラリー．ラリーを多く取った方の勝ち（同じなら引き分け）．
    → (AI ごとの成績のリスト（pols と同じ順），組ごとの結果のリスト)"""
    P = [as_policy(p) for p in pols]
    k = len(P)
    rec = [{"name": p.name, "w": 0, "l": 0, "d": 0, "pts": 0, "against": 0} for p in P]
    pairs = []
    for i in range(k):
        for j in range(i + 1, k):
            st = play(P[i], P[j], w, n, seed=seed * 1000003 + wi * 10007 + i * 101 + j)
            a, b = st["wins"]
            ri, rj = rec[i], rec[j]
            ri["pts"] += a; ri["against"] += b; rj["pts"] += b; rj["against"] += a
            if a > b:
                ri["w"] += 1; rj["l"] += 1
            elif b > a:
                rj["w"] += 1; ri["l"] += 1
            else:
                ri["d"] += 1; rj["d"] += 1
            pairs.append({"court": w.key, "a": P[i].name, "b": P[j].name, "pa": a, "pb": b, "n": n})
    return rec, pairs


def league_rank(rows):
    """成績のリスト → 順位表（勝った試合が多い順．同じなら，取ったラリーの割合が高い順）"""
    out = []
    for r in rows:
        g = r["w"] + r["l"] + r["d"]
        t = r["pts"] + r["against"]
        out.append(dict(r, games=g, rate=(r["w"] / g) if g else 0.0, rally_rate=(r["pts"] / t) if t else 0.0))
    out.sort(key=lambda r: (-r["w"], -r["rally_rate"], r["name"]))
    for i, r in enumerate(out):
        r["rank"] = i + 1
    return out


def league_total(recs):
    """コートごとの成績（league_court の 1 つ目）を合計する"""
    total = [{"name": r["name"], "w": 0, "l": 0, "d": 0, "pts": 0, "against": 0} for r in recs[0]]
    for rec in recs:
        for t, r in zip(total, rec):
            for key in ("w", "l", "d", "pts", "against"):
                t[key] += r[key]
    return total


def league(pols, worlds, n=300, seed=0):
    """総当たりを，全部のコートで．→ {"table": 全体の順位, "courts": {コート: 順位}, "pairs": 組ごとの結果, "n": 1 試合のラリー数}"""
    recs, pairs = [], []
    for wi, w in enumerate(worlds):
        rec, pr = league_court(pols, w, n, seed, wi)
        recs.append(rec)
        pairs += pr
    return {"table": league_rank(league_total(recs)), "courts": {w.key: league_rank(r) for w, r in zip(worlds, recs)}, "pairs": pairs, "n": n,
            "court_names": {w.key: w.name for w in worlds}}
