"""L3 アノテーション：採点（ウィジェットの JavaScript と同じ計算．数字は 0〜100）．
M1 選手：IoU 0.5 以上で正解の枠と 1 対 1 に対応づけ（IoU の大きい順．まず同じチームどうし，残ったものはチームがちがってもよい）．
  検出 = F1（見つけた数と余分の少なさ），チーム = 対応した枠でチームが合っている割合（枠の位置そのものは採点しない）．
  囲み方が 2 通りある人（足をふくめるかどうかなど）は，正解の枠も 2 つ以上あり，いちばんよく重なる枠とくらべる．
  正解にない枠でも，「かいてもかかなくてもよい人」と IoU 0.3 以上，または「かいてもかかなくてもよい範囲」に中心がある枠は数えない．
M2 ボール（Round 1 バドミントン，Round 2 テニス，Round 3 ピックルボール．Round ごとに別の画面）：1 フレームずつ，丸が正しいか．ボールの像（線分）から 12 px 以内，見えないフレーム（-1）は丸がなければ正しい．
  ボールの位置 = 正しいフレームの割合，つながった軌跡 = 打球（打ってから，次に打つまで）のうち，全部のフレームが正しいものの割合．
  Round の点 = この 2 つの平均．採点した Round の平均が，Mission の点数（l3.py）．答えの「見えない」は -1（前の版の None も同じ）．
M3 テニス（1 つの Round が 100 点）：Hit 30 点と Bounce 30 点 = それぞれ，前後 3 フレームまでを同じとみなして 1 対 1 に対応づけた F1 × 30，
  最後の落下地点 20 点 = 正解から 15 px 以内（30 px 以内なら 10 点），得点者 20 点 = 合っていれば．採点した Round の平均が，Mission の点数．
  サッカーと飛び込み：印には「瞬間」（{"f", "c"}．テニスと同じ F1）と「区間」（{"f": はじめ, "e": おわり, "c"}）がある（競技の kinds の seg）．
  区間 = 種類ごとに，正解の区間と答えの区間にふくまれるフレームの IoU × 満点．正解の区間のはしの前後 2 フレーム（映像のはじまりはのぞく）と，
  採点しない時間（ign）のフレームは数えない．"""

import math

R_M2 = 12                                   # M2：正解の像（線分）から何ピクセルまでを正しいとするか
TOL_M3, LAND_IN, LAND_OUT = 3, 15, 30       # M3：時間（フレーム）と，落下地点（ピクセル）の許す幅
SEG_PAD = 2                                 # M3 の区間：正解の区間のはしの前後 2 フレームは数えない（はしは，1 フレームまでは決めにくいので）
FULL = {"hit": 30, "bounce": 30, "land": 20, "win": 20}
TENNIS = {"kinds": [{"c": "H", "key": "hit", "full": 30}, {"c": "B", "key": "bounce", "full": 30}], "land": 20, "win": 20, "tol": 3}      # 競技（sport）を書かなければテニス


def _r1(x):
    """小数第 1 位で四捨五入（JavaScript の Math.floor(x * 10 + 0.5) / 10 と同じ計算）"""
    return math.floor(x * 10 + 0.5) / 10


def iou(a, b):
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    u = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - ix * iy
    return ix * iy / u if u > 0 else 0.0


def _pct(n, d):
    return _r1(100.0 * n / d) if d else 0.0


def _sum(xs):
    """左から順に足す（JavaScript の reduce と同じ足し方．Python 3.12 の sum() は誤差を補正するので，最後の桁がちがうことがある）"""
    s = 0.0
    for x in xs:
        s += x
    return s


def mean(xs):
    """Mission の点数 = 項目の平均"""
    xs = list(xs)
    return _r1(_sum(xs) / len(xs)) if xs else 0.0


def _greedy(pairs):
    """pairs: [(score, i, j)] → [(i, j, score)]（score の大きい順，同点は i, j の小さい順）"""
    pairs = sorted(pairs, key=lambda p: (-p[0], p[1], p[2]))
    ui, uj, out = set(), set(), []
    for s, i, j in pairs:
        if i in ui or j in uj:
            continue
        ui.add(i); uj.add(j); out.append((i, j, s))
    return out


def best_iou(gb, sb):
    """正解の人の枠（gb[6] = もう 1 つの囲み方）と，答えの枠の IoU（いちばん大きいもの）"""
    v = iou(gb, sb)
    for q in (gb[6] if len(gb) > 6 else []):
        v = max(v, iou(q, sb))
    return v


def match_m1(g, boxes):
    """1 フレーム．g = {"boxes": [[x1,y1,x2,y2,name,team,[もう 1 つの囲み方…]]], "ign": [...], "regions": [...]}，boxes = [[x1,y1,x2,y2,(使わない),team]]
    → (対応 [(gi, si, iou)], 余分の数, 見落としの数)"""
    G = g["boxes"]
    pairs = []
    for gi, gb in enumerate(G):
        for si, sb in enumerate(boxes):
            v = best_iou(gb, sb)
            if v >= 0.5:
                pairs.append((v, gi, si))
    m = _greedy([p for p in pairs if G[p[1]][5] == boxes[p[2]][5]])        # まず，同じチームどうし（両チームの人が重なっているとき，となりの人の枠と取りちがえないように）
    ug, us = {gi for gi, _, _ in m}, {si for _, si, _ in m}
    m += _greedy([p for p in pairs if p[1] not in ug and p[2] not in us])     # 残りは，チームがちがってもよい（「見つけた」が，色はまちがい）
    used = {si for _, si, _ in m}
    fp = 0
    for si, sb in enumerate(boxes):
        if si in used:
            continue
        cx, cy = (sb[0] + sb[2]) / 2, (sb[1] + sb[3]) / 2
        if any(iou(sb, ib) >= 0.3 for ib in g["ign"]):
            continue
        if any(r[0] <= cx <= r[2] and r[1] <= cy <= r[3] for r in g["regions"]):
            continue
        fp += 1
    return m, fp, len(G) - len(m)


def score_m1(gt, ans):
    """gt = {"120": {...}, ...}，ans = {"120": [[x1,y1,x2,y2,(使わない),team], ...], ...}"""
    tp = fp = fn = team_ok = 0
    for k in sorted(gt, key=int):
        boxes = ans.get(k) or []
        m, f, n = match_m1(gt[k], boxes)
        tp += len(m); fp += f; fn += n
        for gi, si, _ in m:
            team_ok += gt[k]["boxes"][gi][5] == boxes[si][5]
    return {                                                    # 枠の位置（IoU の平均）は採点しない（2026-12-22）．IoU は「見つけた」かどうかだけに使う
        "det": _pct(2 * tp, 2 * tp + fp + fn),
        "team": _pct(team_ok, tp),
        "n": {"tp": tp, "fp": fp, "fn": fn, "team_ok": team_ok},
    }


def seg_ok(g, a):
    """点 a が，線分 g = [x1, y1, x2, y2] から R_M2 以内か"""
    dx, dy = g[2] - g[0], g[3] - g[1]
    n = dx * dx + dy * dy
    t = max(0, min(1, ((a[0] - g[0]) * dx + (a[1] - g[1]) * dy) / n)) if n > 0 else 0
    ex, ey = a[0] - g[0] - t * dx, a[1] - g[1] - t * dy
    return ex * ex + ey * ey <= R_M2 * R_M2


def _pt(p):
    """[x, y] なら，そのまま．-1（見えない）や None は None"""
    return p if isinstance(p, (list, tuple)) and len(p) >= 2 else None


def ok_m2(gt, xy):
    """フレームごとに True（正しい）/ False / None（採点しない）．正解の seg = [x1, y1, x2, y2] / -1（見えない）/ "ign"（採点しない）"""
    out = []
    for i, g in enumerate(gt["seg"]):
        a = _pt(xy[i]) if i < len(xy) else None
        out.append(None if g == "ign" else (a is None) if not isinstance(g, list) else (a is not None and seg_ok(g, a)))
    return out


def score_m2(gt, xy):
    """gt = {"seg": [[x1,y1,x2,y2] / None / "ign", ...], "shots": [[始まり, 終わり], ...]}，xy = [[x, y] / None, ...]（全部のフレーム）"""
    ok = ok_m2(gt, xy)
    used = [o for o in ok if o is not None]
    good = [all(o is not False for o in ok[a:b + 1]) for a, b in gt["shots"]]
    return {"pos": _pct(sum(used), len(used)), "shots": _pct(sum(good), len(good)), "n": {"pos": [sum(used), len(used)], "shots": [sum(good), len(good)]}}


def _ev(G, A, c, full, tol=TOL_M3):
    g, a = [e for e in G if e["c"] == c], [e for e in A if e.get("c") == c]
    pairs = [(-abs(x["f"] - y["f"]), i, j) for i, x in enumerate(g) for j, y in enumerate(a) if abs(x["f"] - y["f"]) <= tol]
    n = len(g) + len(a)
    return _r1(full * 2 * len(_greedy(pairs)) / n) if n else 0.0


def _frames(L, c):
    """種類 c の区間（{"f": はじめ, "e": おわり}）にふくまれるフレーム"""
    out = set()
    for e in L:
        if e.get("c") == c and e.get("e") is not None:
            out.update(range(e["f"], e["e"] + 1))
    return out


def seg_skip(g):
    """区間の採点で数えないフレーム：正解の区間のはしの前後 SEG_PAD フレーム（映像のはじまり（0）は，はしではない）と，採点しない時間（ign）"""
    out = set()
    for e in g["ev"]:
        if e.get("e") is None:
            continue
        if e["f"] > 0:
            out.update(range(e["f"] - SEG_PAD, e["f"] + SEG_PAD))              # はじまりの境目（f − 0.5）から 2 フレーム以内
        out.update(range(e["e"] - SEG_PAD + 1, e["e"] + SEG_PAD + 1))           # おわりの境目（e + 0.5）から 2 フレーム以内
    for r in g.get("ign", []):
        out.update(range(r[0], r[1] + 1))
    return out


def _seg(G, A, c, full, skip):
    """区間：数えるフレームのうち，正解と答えの両方にふくまれる割合（IoU）× 満点"""
    g, a = _frames(G, c), _frames(A, c)
    u = [f for f in g | a if f not in skip]
    n = sum(1 for f in u if f in g and f in a)
    return _r1(full * n / len(u)) if u else 0.0


def score_round(g, a, sp=None):
    """1 つの Round．{"ev": [{"f", "c"} か {"f", "e", "c"}（区間）], "land": {"f", "xy"} / None, "win": "near" / "far" / "unk" / None}．sp = 競技（できごとの種類と満点など．なければテニス）"""
    sp = sp or TENNIS; tol = sp.get("tol", TOL_M3)
    whole = a.get("ev") or []
    ev = [e for e in whole if e.get("e") is None]                              # 瞬間の印
    if g.get("land"):
        ev = [e for e in ev if e["f"] <= g["land"]["f"] + tol]      # 最後の落下地点のあとの印は，数えない（ポイントのあとも，ボールははずむので）
    ev = [e for e in ev if not any(r[0] <= e["f"] <= r[1] for r in g.get("ign", []))]      # 採点しない時間（映像で，だれがさわったかわからないところ）
    skip = seg_skip(g)
    out = {k["key"]: _seg(g["ev"], whole, k["c"], k["full"], skip) if k.get("seg") else _ev(g["ev"], ev, k["c"], k["full"], tol) for k in sp["kinds"]}
    if sp.get("land"):
        out["land"] = 0
        land = a.get("land")
        if land and land.get("xy"):
            dx, dy = land["xy"][0] - g["land"]["xy"][0], land["xy"][1] - g["land"]["xy"][1]
            q = dx * dx + dy * dy
            out["land"] = sp["land"] if q <= LAND_IN * LAND_IN else sp["land"] / 2 if q <= LAND_OUT * LAND_OUT else 0
    if sp.get("win"):
        out["win"] = sp["win"] if a.get("win") == g["win"] else 0
    t = 0
    for v in out.values():
        t += v
    out["total"] = _r1(t)
    return out


def m3keys(sp=None):
    sp = sp or TENNIS
    return [k["key"] for k in sp["kinds"]] + (["land"] if sp.get("land") else []) + (["win"] if sp.get("win") else [])


def score_m3(gt, ans, sp=None):
    """gt = {"r2": {...}}，ans = 採点する Round だけを入れた {"r2": {...}}，sp = 競技"""
    rounds = {k: score_round(gt[k], ans[k], sp) for k in gt if ans.get(k)}
    out = {"rounds": rounds}
    for m in m3keys(sp) + ["total"]:
        out[m] = mean(r[m] for r in rounds.values())
    return out
