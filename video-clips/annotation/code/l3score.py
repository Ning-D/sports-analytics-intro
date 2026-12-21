"""L3 アノテーション：採点（ウィジェットの JavaScript と同じ計算．数字は 0〜100）．
M1 選手：IoU 0.5 以上で正解の枠と 1 対 1 に対応づけ（IoU の大きい順）．
  検出 = F1（見つけた数と余分の少なさ），位置 = 対応した枠の IoU の平均，チーム = 対応した枠でチームが合っている割合，
  ID = 同じ選手を続く 2 つの ◆ フレームで同じ ID にできている割合（その ID がそのフレームで 1 つだけのとき）．
  ID は，全角と半角，大文字と小文字のちがいを区別しない（「２４」と「24」は同じ）．
  正解にない枠でも，「採点しない枠」と IoU 0.3 以上，または「採点しない範囲」に中心がある枠は数えない．
M2 球：位置 = 球が見える ◆ で「見える」にして 25 px 以内，見える/見えない = 合っている割合，持っている人 = 合っている割合．
M3 動作（A 見せた動作・B 実際に行った動作・R 相手の反応）：時間の重なり（tIoU）0.5 以上を「見つけた」とする（M1 の枠と同じ「半分以上」）．
  正解の始まりと終わりには幅がある（s0〜s1，e0〜e1）．答えにいちばん近い区間とくらべるので，幅の中なら満点．
  対応づけは 1 対 1 で，tIoU の大きい順．まず同じ種類どうし，残ったものは種類がちがってもよい．
  種類 = 正解の動作のうち，種類と「だれ」がどちらも合っている割合，時間 = 正解の動作ごとの tIoU の平均（見つけていないものは 0），
  見落とし・余分のなさ = F1．「採点しない間」（ignore）に真ん中の時刻がある動作は，余分に数えない．"""

import math
import unicodedata

POS_R = 25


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


def norm_id(x):
    """ID の書き方をそろえる（全角 → 半角，小文字 → 大文字，前後の空白をとる）"""
    return unicodedata.normalize("NFKC", "" if x is None else str(x)).strip().upper()


def _greedy(pairs):
    """pairs: [(score, i, j)] → [(i, j, score)]（score の大きい順，同点は i, j の小さい順）"""
    pairs = sorted(pairs, key=lambda p: (-p[0], p[1], p[2]))
    ui, uj, out = set(), set(), []
    for s, i, j in pairs:
        if i in ui or j in uj:
            continue
        ui.add(i); uj.add(j); out.append((i, j, s))
    return out


def match_m1(g, boxes):
    """1 フレーム．g = {"boxes": [[x1,y1,x2,y2,name,team]], "ign": [...], "regions": [...]}，boxes = [[x1,y1,x2,y2,id,team]]
    → (対応 [(gi, si, iou)], 余分の数, 見落としの数)"""
    G = g["boxes"]
    pairs = []
    for gi, gb in enumerate(G):
        for si, sb in enumerate(boxes):
            v = iou(gb, sb)
            if v >= 0.5:
                pairs.append((v, gi, si))
    m = _greedy(pairs)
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
    """gt = {"60": {...}, ...}，ans = {"60": [[x1,y1,x2,y2,id,team], ...], ...}"""
    keys = sorted(gt, key=int)
    tp = fp = fn = 0
    ious, team_ok, owner = [], 0, {}
    for k in keys:
        boxes = ans.get(k) or []
        m, f, n = match_m1(gt[k], boxes)
        tp += len(m); fp += f; fn += n
        ids = [norm_id(b[4]) for b in boxes]
        for gi, si, v in m:
            ious.append(v)
            gb, sb = gt[k]["boxes"][gi], boxes[si]
            if gb[5] == sb[5]:
                team_ok += 1
            sid = ids[si]
            uniq = sid != "" and ids.count(sid) == 1
            owner.setdefault(gb[4], {})[k] = (sid, uniq)
    # ID：同じ人の続く 2 つの出番
    seq = {}
    for k in keys:
        for gb in gt[k]["boxes"]:
            seq.setdefault(gb[4], []).append(k)
    trans = ok = 0
    for name, ks in seq.items():
        for a, b in zip(ks, ks[1:]):
            trans += 1
            ra, rb = owner.get(name, {}).get(a), owner.get(name, {}).get(b)
            if ra and rb and ra[1] and rb[1] and ra[0] == rb[0]:
                ok += 1
    return {
        "det": _pct(2 * tp, 2 * tp + fp + fn),
        "pos": _r1(100.0 * _sum(ious) / len(ious)) if ious else 0.0,
        "id": _pct(ok, trans),
        "team": _pct(team_ok, tp),
        "n": {"tp": tp, "fp": fp, "fn": fn, "trans": trans, "id_ok": ok},
    }


def _d2(dx, dy):
    return dx * dx + dy * dy


def own_ok(g, a):
    """M2 の持っている人．a = "none" / "unknown" / [x, y] / None"""
    for o in g["own"]:
        if isinstance(o, str):
            if a == o:
                return True
        elif isinstance(a, (list, tuple)) and len(a) == 2:
            x, y = a
            if not (o[0] <= x <= o[2] and o[1] <= y <= o[3]):
                continue
            d0 = _d2((o[0] + o[2]) / 2 - x, (o[1] + o[3]) / 2 - y)
            if all(not (b[0] <= x <= b[2] and b[1] <= y <= b[3]) or _d2((b[0] + b[2]) / 2 - x, (b[1] + b[3]) / 2 - y) >= d0
                   for b in g["distract"]):
                return True
    return False


def score_m2(gt, ans):
    """gt = [{"f","vis","xy","own","distract"}]，ans = {"15": {"vis": True, "xy": [x, y], "own": ...}, ...}"""
    pn = pd = vn = vd = on = od = 0
    for g in gt:
        a = ans.get(str(g["f"])) or {}
        if g["vis"] is not None:
            vd += 1
            vn += a.get("vis") is g["vis"]
        if g["vis"] is True:
            pd += 1
            xy = a.get("xy")
            if a.get("vis") is True and xy and (xy[0] - g["xy"][0]) * (xy[0] - g["xy"][0]) + (xy[1] - g["xy"][1]) * (xy[1] - g["xy"][1]) <= POS_R * POS_R:
                pn += 1
        od += 1
        on += own_ok(g, a.get("own"))
    return {"pos": _pct(pn, pd), "vis": _pct(vn, vd), "own": _pct(on, od),
            "n": {"pos": [pn, pd], "vis": [vn, vd], "own": [on, od]}}


def tiou(a, b):
    i = max(0.0, min(a[1], b[1]) - max(a[0], b[0]))
    u = max(a[1], b[1]) - min(a[0], b[0])
    return i / u if u > 0 else 0.0


TIOU_M3 = 0.5


def near(g, a):
    """正解の幅の中で，答えにいちばん近い区間"""
    return min(max(a["s"], g["s0"]), g["s1"]), min(max(a["e"], g["e0"]), g["e1"])


def match_m3(all_g, A):
    """1 つの映像 → (正解の動作, 対応 [(gi, ai, tIoU)], 余分の数)"""
    G = [g for g in all_g if not g.get("ignore")]
    ign = [g for g in all_g if g.get("ignore")]
    pairs = []
    for gi, g in enumerate(G):
        for ai, a in enumerate(A):
            v = tiou(near(g, a), (a["s"], a["e"]))
            if v >= TIOU_M3:
                pairs.append((v, gi, ai))
    m = _greedy([p for p in pairs if A[p[2]].get("c") == G[p[1]]["c"]])                 # まず，同じ種類どうし
    ug, ua = {x[0] for x in m}, {x[1] for x in m}
    m += _greedy([p for p in pairs if p[1] not in ug and p[2] not in ua])                # 残りは，種類がちがってもよい
    used = {x[1] for x in m}
    fp = 0
    for ai, a in enumerate(A):
        mid = (a["s"] + a["e"]) / 2
        if ai not in used and not any(g["s"] <= mid <= g["e"] for g in ign):
            fp += 1
    return G, m, fp


def score_m3(gt, ans):
    """gt = {"clip": [{"s","s0","s1","e","e0","e1","p","c"} または {"s","e","ignore": True}]}，ans = {"clip": [{"s","e","p","c", ...}]}"""
    tp = fp = n = cls_ok = 0
    ts = []
    for clip, all_g in gt.items():
        A = ans.get(clip) or []
        G, m, f = match_m3(all_g, A)
        for gi, ai, v in m:
            tp += 1; ts.append(v)
            cls_ok += A[ai].get("c") == G[gi]["c"] and str(A[ai].get("p") or "").strip() == G[gi]["p"]
        n += len(G); fp += f
    return {"cls": _pct(cls_ok, n), "time": _r1(100.0 * _sum(ts) / n) if n else 0.0,
            "det": _pct(2 * tp, tp + fp + n), "n": {"tp": tp, "fp": fp, "fn": n - tp}}
