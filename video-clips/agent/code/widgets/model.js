// L6 のラリーのモデル（JavaScript 版）．Python 版（l6sim.py）と同じ計算を，同じ順番でする．
// 数字は model.json に 1 つだけ書いてあり，両方がそれを読む．同じ乱数（mulberry32）を使うと，1 打ずつ同じ結果になる（test_parity.py）．
// ブラウザ（window.L6M）でも，node（module.exports）でも使える．
(function (root) {
  'use strict';
  const M = {};
  M.N_STATE = 72; M.N_HIT = 9; M.N_ACT = 18;
  M.DIRS = ['左', '中', '右']; M.LATS = ['左', '中', '右']; M.DEPTHS = ['前', '後ろ'];
  M.ST_KEYS = ['hits', 'net', 'out', 'winners', 'soft', 'normal', 'strong', 'left', 'centre', 'right', 'stay', 'open', 'move', 'opp_run'];

  M.init = function (model) {
    M.MODEL = model;
    M.POWERS = model.shots.map(s => s.name);
    M.WORLDS = Object.keys(model.worlds);
    return M;
  };

  // Python の Mulberry と同じ乱数．0 以上 1 未満
  M.mulberry = function (seed) {
    let a = seed >>> 0;
    return function () {
      a = (a + 0x6D2B79F5) >>> 0;
      let t = a;
      t = Math.imul(t ^ (t >>> 15), t | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  };

  // コート 1 つ分の数字（model.json の worlds の 1 つ + モード）．o = {speed, hang, width, reach: [A, B], name}
  M.World = function (key, o) {
    o = o || {};
    const m = M.MODEL;
    const spec = Object.assign({}, m.worlds[key] || m.worlds.normal);
    if (o.speed != null) spec.speed = o.speed;
    if (o.hang) spec.hang = o.hang.slice();
    if (o.width != null) spec.width = o.width;
    const w = { key: key, name: o.name || spec.name || key, spec: spec };
    w.speed = +spec.speed; w.width = +spec.width;
    const W = m.court.W * w.width;
    w.half = W / 2.0; w.L = +m.court.L;
    w.bx = +m.base[0]; w.by = +m.base[1];
    w.front = +m.front; w.latx = m.lat * W;
    const p = m.player;
    w.v = +p.v; w.vrec = +p.v_rec; w.tau = +p.tau;
    const r = o.reach || spec.reach || [p.reach, p.reach];
    w.reach = [+r[0], +r[1]];
    w.dirx = m.dirs.map(d => d * W);
    w.ty = m.shots.map(s => +s.y);
    w.t0 = m.shots.map(s => +s.t0);
    w.tk = m.shots.map(s => +s.tk);
    w.tq = m.shots.map(s => +(s.tq || 0.0));
    w.hang = spec.hang.map(h => +h / w.speed);
    w.sx = m.shots.map(s => +s.sx);
    w.sy = m.shots.map(s => +s.sy);
    w.pk = m.shots.map(s => +s.pk);
    w.net = +m.net; w.calm = +m.calm; w.open = +m.open;
    w.low = +(m.low || 0.0);
    w.max_hits = m.max_hits | 0;
    return w;
  };

  M.zone = function (w, x, y) {
    return (x < -w.latx ? 0 : x > w.latx ? 2 : 1) * 2 + (y < w.front ? 0 : 1);
  };
  // 打つ人から見た状態（0〜71）．相手の左右は，打つ人の向きに直す
  M.state = function (w, hx, hy, hp, rx, ry) {
    return M.zone(w, hx, hy) * 12 + M.zone(w, -rx, ry) * 2 + (hp > w.calm ? 1 : 0);
  };
  M.stateParts = function (s) {
    const mz = (s / 12) | 0, rest = s % 12, oz = (rest / 2) | 0, pr = rest % 2;
    return { ml: (mz / 2) | 0, md: mz % 2, ol: (oz / 2) | 0, od: oz % 2, pr: pr };
  };
  M.actionParts = function (a) { return { d: a % 3, p: ((a / 3) | 0) % 3, stay: (a / 9) | 0 }; };
  M.stateName = function (s) {
    const q = M.stateParts(s);
    return '自分：' + M.LATS[q.ml] + '・' + M.DEPTHS[q.md] + '，相手：' + M.LATS[q.ol] + '・' + M.DEPTHS[q.od] + '，' + (q.pr ? 'ぎりぎり' : '余裕');
  };
  M.actionName = function (a) {
    const q = M.actionParts(a);
    return M.DIRS[q.d] + 'へ・' + M.POWERS[q.p] + (q.stay ? '・もどらない' : '');
  };

  // 1 打．Python の shot() と同じ．→ {fault, lx, ly, T, nhx, nhy, mv, d, cover, run}
  M.shot = function (w, hx, hy, hp, rx, ry, a, rnd, rr) {
    const d3 = a % 3;
    const pw = ((a / 3) | 0) % 3;
    const m = hp > w.calm ? 1.0 + w.pk[pw] * (hp - w.calm) / (1.0 - w.calm) : 1.0;
    const n1 = (rnd() + rnd() + rnd() - 1.5) * 2.0;
    const n2 = (rnd() + rnd() + rnd() - 1.5) * 2.0;
    const lx = -w.dirx[d3] + w.sx[pw] * m * n1;
    const ly = w.ty[pw] + w.sy[pw] * m * n2;
    let fault = 0;
    if (ly < w.net) fault = 1;
    else if (lx < -w.half || lx > w.half || ly > w.L) fault = 2;
    const dx = hx + lx, dy = hy + ly;
    const dist = Math.sqrt(dx * dx + dy * dy);
    const T = (w.t0[pw] + (w.tk[pw] + w.tq[pw] * dist) * dist) * w.hang[pw];
    let nhx, nhy, mv;
    if (a >= 9) { nhx = hx; nhy = hy; mv = 0.0; }
    else {
      const bx = w.bx - hx, by = w.by - hy;
      const db = Math.sqrt(bx * bx + by * by);
      const go = w.vrec * T;
      if (db <= go) { nhx = w.bx; nhy = w.by; mv = db; }
      else { const k = go / db; nhx = hx + bx * k; nhy = hy + by * k; mv = go; }
    }
    const ex = lx - rx, ey = ly - ry;
    const d = Math.sqrt(ex * ex + ey * ey);
    const t = T - w.tau;
    const run = t > 0.0 ? w.v * t : 0.0;
    return { fault: fault, lx: lx, ly: ly, T: T, nhx: nhx, nhy: nhy, mv: mv, d: d, cover: run + rr, run: run };
  };

  // 受けた人の体勢（0 = 余裕，1 = ぎりぎり）．軽く打たれた球は低いので，少なくとも low
  M.pressure = function (w, a, d, cover) {
    let p = d / cover;
    if (((a / 3) | 0) % 3 === 0 && p < w.low) p = w.low;
    return p;
  };

  // 方策：{name, act: [72]}（いつも同じ行動）か {name, probs: [72 × 9 か 18]}（割合どおりにえらぶ）
  M.Policy = function (d) {
    this.d = d;
    this.name = d.name || 'AI';
    if (d.act) { this.act = d.act.map(a => a | 0); this.cum = null; }
    else {
      this.act = null; this.cum = []; this.last = [];
      for (const row of d.probs) {
        const c = []; let t = 0.0, last = 0;
        for (let i = 0; i < row.length; i++) { t += row[i]; c.push(t); if (row[i] > 0) last = i; }
        this.cum.push(c); this.last.push(last);
      }
    }
  };
  M.Policy.prototype.choose = function (s, rnd) {
    if (this.cum === null) return this.act[s];
    const u = rnd();
    const c = this.cum[s];
    for (let a = 0; a < c.length; a++) if (u < c[a]) return a;
    return this.last[s];
  };
  // 状態 s での，18 個の行動の割合
  M.Policy.prototype.probs = function (s) {
    const out = new Array(M.N_ACT).fill(0.0);
    if (this.cum === null) { out[this.act[s]] = 1.0; return out; }
    const row = this.d.probs[s];
    for (let i = 0; i < row.length; i++) out[i] = row[i];
    return out;
  };
  // いちばん割合の大きい，人がえらべる行動（0〜8．「のこる」は，もどると同じ打ち方に数える）
  M.Policy.prototype.best9 = function (s) {
    const p = this.probs(s);
    let best = 0, bv = -1;
    for (let a = 0; a < 9; a++) { const v = p[a] + p[a + 9]; if (v > bv) { bv = v; best = a; } }
    return best;
  };
  M.asPolicy = function (p) { return p instanceof M.Policy ? p : new M.Policy(p); };

  M.newStats = function () {
    const side = () => { const q = {}; for (const k of M.ST_KEYS) q[k] = 0.0; return q; };
    return { rallies: 0, wins: [0, 0], draws: 0, total_hits: 0, side: [side(), side()] };
  };

  // 1 ラリー．pol = [A の方策, B の方策]．→ 勝った側（0 = A，1 = B，-1 = 引き分け）．Python の rally() と同じ
  M.rally = function (w, pol, rnd, server, st, trace) {
    const px = [w.bx, w.bx], py = [w.by, w.by], pp = [0.0, 0.0];
    let h = server | 0, win = -1, n = 0;
    while (n < w.max_hits) {
      const r = 1 - h;
      const s = M.state(w, px[h], py[h], pp[h], px[r], py[r]);
      const a = pol[h].choose(s, rnd);
      const o = M.shot(w, px[h], py[h], pp[h], px[r], py[r], a, rnd, w.reach[r]);
      n += 1;
      const need = o.d - w.reach[r];
      const chase = need <= 0.0 ? 0.0 : (need < o.run ? need : o.run);
      if (st) {
        const q = st.side[h];
        q.hits += 1;
        q[['soft', 'normal', 'strong'][((a / 3) | 0) % 3]] += 1;
        q[['left', 'centre', 'right'][a % 3]] += 1;
        if (a >= 9) q.stay += 1;
        q.move += o.mv;
        if (o.fault) q[o.fault === 1 ? 'net' : 'out'] += 1;
        else {
          if (o.d >= w.open) q.open += 1;
          q.opp_run += chase;
          st.side[r].move += chase;
          if (o.d > o.cover) q.winners += 1;
        }
      }
      if (trace) trace.push({ h: h, s: s, a: a, from: [px[h], py[h]], p: pp[h], opp: [px[r], py[r]], fault: o.fault, land: [o.lx, o.ly], T: o.T, back: [o.nhx, o.nhy], d: o.d, cover: o.cover });
      if (o.fault) { win = r; break; }
      if (o.d > o.cover) { win = h; break; }
      px[h] = o.nhx; py[h] = o.nhy;
      px[r] = o.lx; py[r] = o.ly; pp[r] = M.pressure(w, a, o.d, o.cover);
      h = r;
    }
    if (st) {
      st.rallies += 1; st.total_hits += n;
      if (win < 0) st.draws += 1; else st.wins[win] += 1;
    }
    return win;
  };

  // A と B が n ラリー（サーブは交代）
  M.play = function (pa, pb, w, n, seed) {
    const pol = [M.asPolicy(pa), M.asPolicy(pb)];
    const rnd = M.mulberry(seed | 0);
    const st = M.newStats();
    for (let i = 0; i < n; i++) M.rally(w, pol, rnd, i % 2, st, null);
    return st;
  };

  M.summary = function (st, side) {
    side = side | 0;
    const q = st.side[side], n = Math.max(1, st.rallies), hits = Math.max(1.0, q.hits);
    return { rallies: st.rallies, win: st.wins[side] / n, lose: st.wins[1 - side] / n, draw: st.draws / n, hits_per_rally: st.total_hits / n,
      strong: q.strong / hits, soft: q.soft / hits, normal: q.normal / hits, left: q.left / hits, right: q.right / hits, centre: q.centre / hits,
      fault: (q.net + q.out) / hits, stay: q.stay / hits, open: q.open / hits, move: q.move / n, opp_run: q.opp_run / n, winners: q.winners / n };
  };

  root.L6M = M;
  if (typeof module !== 'undefined' && module.exports) module.exports = M;
})(typeof window !== 'undefined' ? window : globalThis);
