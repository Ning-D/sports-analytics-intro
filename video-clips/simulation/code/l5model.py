# -*- coding: utf-8 -*-
"""L5 のシミュレーションのモデル（Python 版）．画面が使う widgets/sim_core.js と同じ式（test_parity.py で，node と数字をくらべる）．
Python では，保存した結果の点数を計算し直すこと（l5.py）と，ノートブックの解説の数字を出すこと（build_L5.py）に使う．
座標：メートル．ピッチは 105 × 68，原点はまん中，+x が攻めるゴールの向き，+y が攻める選手の左．
授業用にかんたんにしたモデル（本物の試合のデータから作った値ではない）：
  パスが通る確率   … パスの道の各点に，ボールより先に着ける相手がいるか（Spearman 2018 の「先に着く時間」の考え方）
  シュートが入る確率 … ゴールまでの距離と，ゴールが見える角度（xG のロジスティック式）×（前に立つ相手）×（近くの相手）＋（キーパーがシュートの道にもどれないときのおまけ）
  ドリブル         … 進む道に，先に着ける相手がいるか．成功したら，進んだ先からシュート"""
import math

C = dict(
    VERSION=5,
    HALF_L=52.5, HALF_W=34, POST=3.66, GOAL_H=2.44,
    V_PASS=18, V_SHOT=24, V_DRIB=5.5, V_RUN=7.0, V_DEF=6.8, V_KEEP=5.0,
    T_REACT=0.30, REACH=1.0, SIG_PASS=0.12, SIG_DRIB=0.25, SIG_CTRL=0.45,
    T_DRIB=1.5, T_TOUCH=0.35, DRIB_REACH=1.2,
    XG_A=-0.9, XG_B=2.0, XG_C=0.10,
    BLOCK=0.8, PRESS=0.55, PRESS_R=1.6, OPEN_MAX=0.90, K_REACH=1.5, K_OPEN=1.5,
    PASS_PRESS=0.5, CLOSE=0.75, TAU0=0.6,
    GRADE_A=0.85, GRADE_B=0.5,
)
CHOICES = ["pass_l", "pass_r", "shoot", "dribble"]
G = [C["HALF_L"], 0.0]
M3 = dict(T=6.0, PASS_LINE=0.20, GO=0.20, CROWD=3.0, NEAR=6.0)
_M = 0xFFFFFFFF


def hyp(x, y):
    return math.sqrt(x * x + y * y)


def dist(a, b):
    return hyp(a[0] - b[0], a[1] - b[1])


def add(a, b, k):
    return [a[0] + b[0] * k, a[1] + b[1] * k]


def toward(a, b, step):
    d = dist(a, b)
    if d <= step or d < 1e-9:
        return [b[0], b[1]]
    return [a[0] + (b[0] - a[0]) * step / d, a[1] + (b[1] - a[1]) * step / d]


def js_round(x):
    """JavaScript の Math.round（.5 は上へ）"""
    return math.floor(x + 0.5)


def _imul(a, b):
    return (a * b) & _M


def rng(seed):
    """mulberry32（JavaScript 版と同じ乱数）"""
    s = [seed & _M]

    def u():
        s[0] = (s[0] + 0x6D2B79F5) & _M
        t = s[0]
        t = _imul(t ^ (t >> 15), t | 1)
        t = (t ^ ((t + _imul(t ^ (t >> 7), t | 61)) & _M)) & _M
        return ((t ^ (t >> 14)) & _M) / 4294967296
    return u


def seed_of(text):
    h = 2166136261
    for ch in text:
        h ^= ord(ch)
        h = _imul(h, 16777619)
    return h & _M


def keeper_spot(P):
    d = dist(P, G)
    r = min(2.5, 0.2 * d)
    if d < 1e-9:
        return [G[0] - 1, 0]
    return [G[0] + (P[0] - G[0]) * r / d, G[1] + (P[1] - G[1]) * r / d]


def margin(S, R, D, vD, reach, vBall):
    L = dist(S, R)
    best, at = math.inf, L
    if L < 1e-9:
        return math.inf, 0
    ux, uy = (R[0] - S[0]) / L, (R[1] - S[1]) / L
    n = math.floor((L - 1) / 0.5) if L >= 1 else -1
    for k in range(n + 2):
        s = 1 + 0.5 * k if k <= n else L
        qx, qy = S[0] + ux * s, S[1] + uy * s
        r = hyp(D[0] - qx, D[1] - qy)
        td = 0.10 + 0.20 * max(0, min(1, (r - 0.5 * reach) / (0.5 * reach))) + max(0, r - reach) / vD
        m = td - s / vBall
        if m < best:
            best, at = m, s
    return best, at


def _cut(m, sig):
    """先に着かれる確率 1 / (1 + exp(m / sig))（JavaScript と同じで，大きすぎる数は 0 になる）"""
    x = m / sig
    if x > 700:
        return 0.0
    return 1 / (1 + math.exp(x))


def pass_prob(S, R, opps, K, sm):
    p, rmin, worst = 1.0, math.inf, None
    for i, o in enumerate(opps):
        m, s = margin(S, R, o, C["V_DEF"] * sm, C["REACH"], C["V_PASS"])
        q = _cut(m, C["SIG_PASS"])
        p *= 1 - q
        if worst is None or q > worst["q"]:
            worst = {"q": q, "i": i, "s": s}
        r = dist(S, o)
        if r < rmin:
            rmin = r
    if K:
        m, s = margin(S, R, K, C["V_KEEP"] * sm, C["REACH"], C["V_PASS"])
        q = _cut(m, C["SIG_PASS"])
        p *= 1 - q
        if worst is None or q > worst["q"]:
            worst = {"q": q, "i": -1, "s": s}
    press = 1 - C["PASS_PRESS"] * math.exp(-(rmin / C["PRESS_R"]) * (rmin / C["PRESS_R"])) if rmin < math.inf else 1.0
    return p * press, worst


def score_prob(P, opps, K, sm):
    if P[0] >= C["HALF_L"] - 0.2:
        return 0.0, 1.0
    d = dist(P, G)
    th = abs(math.atan2(C["POST"] - P[1], C["HALF_L"] - P[0]) - math.atan2(-C["POST"] - P[1], C["HALF_L"] - P[0]))
    p = 1 / (1 + math.exp(-(C["XG_A"] + C["XG_B"] * th - C["XG_C"] * d)))
    p = p / (p + (1 - p) * sm)
    ux, uy, h = (G[0] - P[0]) / d, (G[1] - P[1]) / d, th / 2
    block, rmin = 1.0, math.inf
    for o in opps:
        dx, dy = o[0] - P[0], o[1] - P[1]
        r = hyp(dx, dy)
        if r < rmin:
            rmin = r
        along = dx * ux + dy * uy
        if 0.3 < along < d:
            phi = math.atan2(abs(dx * uy - dy * ux), along)
            w = phi / (0.8 * h + 0.06)
            block *= 1 - C["BLOCK"] * math.exp(-w * w)
    if K:
        off = abs((K[0] - P[0]) * uy - (K[1] - P[1]) * ux)
        cover = C["K_REACH"] + C["V_KEEP"] * sm * max(0, d / C["V_SHOT"] - 0.2)
        op = max(0, off - cover) / C["K_OPEN"]
        p = p + (C["OPEN_MAX"] - p) * (1 - math.exp(-op * op))
    press = 1 - C["PRESS"] * math.exp(-(rmin / C["PRESS_R"]) * (rmin / C["PRESS_R"])) if rmin < math.inf else 1.0
    return p * block * press, block


def close_in(opps, T, time, sm, stop):
    step = C["CLOSE"] * C["V_DEF"] * sm * max(0, time - C["T_REACT"])
    return [toward(D, T, min(max(0, dist(D, T) - stop), step)) for D in opps]


def keeper_move(K, P, time, sm):
    return toward(K, keeper_spot(P), C["V_KEEP"] * sm * max(0, time - 0.2))


def rates(st, world=None):
    """判断の場面 st で，4 つの手それぞれの「得点の見こみ」．→ {手: {p, first, shot, block, to, t}}"""
    sm = (world or {}).get("speed") or 1
    start = [add(D, v, sm * C["T_REACT"]) for D, v in zip(st["opps"], st["oppV"])]
    out = {}
    for i in range(2):
        m = st["mates"][i]
        v = [st["mateV"][i][0] * sm, st["mateV"][i][1] * sm]
        t = dist(st["ball"], m) / C["V_PASS"]
        R = m
        for _ in range(3):
            R = add(m, v, t)
            t = dist(st["ball"], R) / C["V_PASS"]
        pp, worst = pass_prob(st["ball"], R, start, st["keeper"], sm)
        tt = t + C["T_TOUCH"]
        o2, k2 = close_in(st["opps"], R, tt, sm, 1.2), keeper_move(st["keeper"], R, tt, sm)
        ps, bl = score_prob(R, o2, k2, sm)
        out["pass_l" if i == 0 else "pass_r"] = dict(p=pp * ps, first=pp, shot=ps, block=bl, to=R, t=t, worst=worst)
    s0, b0 = score_prob(st["me"], st["opps"], st["keeper"], sm)
    out["shoot"] = dict(p=s0, first=1, shot=s0, block=b0, to=st["me"], t=0, worst=None)
    dg = dist(st["me"], G)
    ln = max(0, min(C["V_DRIB"] * C["T_DRIB"], dg - 6))
    P2 = toward(st["me"], G, ln)
    time = ln / (C["V_DRIB"] * sm)
    keep, worst = 1.0, None
    for i, D in enumerate(start):
        m, s = margin(st["me"], P2, D, C["V_DEF"] * sm, C["DRIB_REACH"], C["V_DRIB"] * sm)
        q = _cut(m, C["SIG_DRIB"])
        keep *= 1 - q
        if worst is None or q > worst["q"]:
            worst = {"q": q, "i": i, "s": s}
    o3, k3 = close_in(st["opps"], P2, time, sm, 1.5), keeper_move(st["keeper"], P2, time, sm)
    s3, b3 = score_prob(P2, o3, k3, sm)
    out["dribble"] = dict(p=keep * s3, first=keep, shot=s3, block=b3, to=P2, t=time, worst=worst)
    return out


def state_at(scene, tau, mirror=False, world=None):
    f = -1 if mirror else 1

    def at(e):
        t = min(tau, e["until"]) if e.get("until") is not None else tau
        return [e["p"][0] + e["v"][0] * t, f * (e["p"][1] + e["v"][1] * t)]

    def vel(e):
        return [0, 0] if (e.get("until") is not None and tau >= e["until"]) else [e["v"][0], f * e["v"][1]]
    mates, mateV = [at(e) for e in scene["mates"]], [vel(e) for e in scene["mates"]]
    if mirror:
        mates, mateV = [mates[1], mates[0]], [mateV[1], mateV[0]]
    n = (world or {}).get("defenders") or 2
    lst = scene["opps"] + (scene["extra"][:n - 2] if n > 2 else [])
    me = at(scene["me"])
    return dict(me=me, ball=[me[0] + 0.6, me[1]], meV=vel(scene["me"]), mates=mates, mateV=mateV, opps=[at(e) for e in lst], oppV=[vel(e) for e in lst], keeper=at(scene["keeper"]))


def deadline(scene, mirror=False, world=None):
    for k in range(1, js_round(scene["T"] * 20) + 1):
        st = state_at(scene, k / 20, mirror, world)
        if any(dist(o, st["me"]) < 1.2 for o in st["opps"]):
            return k / 20
    return scene["T"]


def grade(scene, mirror, world, tau, choice):
    """生徒の判断（tau のときに choice）の評価 → {p, now: {p, choice}, ratio, mark}"""
    t = js_round(max(0, tau) * 10) / 10
    r = rates(state_at(scene, t, mirror, world), world)
    now = {"p": -1}
    for c in CHOICES:
        if r[c]["p"] > now["p"]:
            now = {"p": r[c]["p"], "choice": c}
    ok = choice in CHOICES
    p = r[choice]["p"] if ok else 0
    ratio = p / now["p"] if now["p"] > 0 else 0
    mark = "✕" if not ok else "◎" if ratio >= C["GRADE_A"] else "○" if ratio >= C["GRADE_B"] else "△"
    return dict(p=p, now=now, ratio=ratio, mark=mark)


def sample(r, choice, u):
    c = r[choice]
    u1, u2, u3 = u(), u(), u()
    if choice != "shoot" and u1 >= c["first"]:
        return "lost"
    if u2 < c["shot"]:
        return "goal"
    wb = 1 - c["block"]
    return "blocked" if u3 < wb else ("saved" if u3 < wb + 0.7 * (1 - wb) else "wide")


def run_many(r, choice, seed, n=100):
    """同じ判断を n 回くり返す（モンテカルロ）→ ゴールの数"""
    u = rng(seed)
    return sum(sample(r, choice, u) == "goal" for _ in range(n))


def bearing(me, heading_, p):
    a = math.atan2(p[1] - me[1], p[0] - me[0]) - heading_
    while a > math.pi:
        a -= 2 * math.pi
    while a < -math.pi:
        a += 2 * math.pi
    return a


def in_view(me, heading_, fov, p):
    return fov >= 360 or abs(bearing(me, heading_, p)) <= fov * math.pi / 360


def heading(st):
    v = st["meV"]
    return math.atan2(v[1], v[0]) if (v[0] or v[1]) else math.atan2(G[1] - st["me"][1], G[0] - st["me"][0])


def lineup(scenes, rnd, attempt):
    """Mission 1 の 1 回ぶんの場面のならび（6 場面）．rnd = 0 上から，1 テレビ，2 選手の視点，3 世界を変える"""
    P, S, D = ([q for q in scenes if q["kind"] == k] for k in ("pass", "shoot", "dribble"))
    u = rng(7919 * (rnd + 1) + 104729 * attempt + 13)
    st = (rnd + attempt) % 3
    flip = u() < 0.5
    out = [{"id": P[(4 * st + i) % len(P)]["id"], "mirror": (i < 2) != flip} for i in range(4)]
    out.append({"id": S[st % len(S)]["id"], "mirror": u() < 0.5})
    out.append({"id": D[st % len(D)]["id"], "mirror": u() < 0.5})
    for i in range(len(out) - 1, 0, -1):
        j = math.floor(u() * (i + 1))
        out[i], out[j] = out[j], out[i]
    return out


def m3_value(st):
    """Mission 3：A が決めた瞬間の場面 st（画面が保存したもの）から，その手の値を計算し直す → {shoot, pass}"""
    r = rates(st, {"speed": 1})
    return {"shoot": r["shoot"]["p"], "pass": r["pass_l"]["p"]}
