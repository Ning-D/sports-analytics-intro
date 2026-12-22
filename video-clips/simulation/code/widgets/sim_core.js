// L5「もしも，あなたが選手だったら？」のシミュレーションの中身（モデル）．画面（sim.html）と，先生の手元の node のスクリプトが，同じこのファイルを使う．
// Python の l5model.py は，このファイルの「確率の計算」（passProb，scoreProb，rates，stateAt，grade，m3Value）を同じ式で書いたもの（test_parity.py でくらべる）．
// 座標：メートル．ピッチは 105 × 68，原点はまん中，+x が攻めるゴールの向き，+y が攻める選手の左．
// 授業用にかんたんにしたモデル：
//   パスが通る確率   … パスの道の各点に，ボールより先に着ける相手がいるか（Spearman 2018 の「先に着く時間」の考え方）
//   シュートが入る確率 … ゴールまでの距離と，ゴールが見える角度（xG のロジスティック式）×（前に立つ相手）×（近くの相手）＋（キーパーがシュートの道にもどれないときのおまけ）
//   ドリブル         … 進む道に，先に着ける相手がいるか．成功したら，進んだ先からシュート
//   ピッチコントロール … その場所に，味方と相手のどちらが先に着けるか
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.L5Sim = factory();
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  const C = {
    VERSION: 5,                       // モデルを変えたら，数字を上げる（前の版で保存した点数は，計算し直す）
    HALF_L: 52.5, HALF_W: 34, POST: 3.66, GOAL_H: 2.44,
    V_PASS: 18, V_SHOT: 24, V_DRIB: 5.5, V_RUN: 7.0, V_DEF: 6.8, V_KEEP: 5.0,     // 速さ（m/s）
    T_REACT: 0.30, REACH: 1.0, SIG_PASS: 0.12, SIG_DRIB: 0.25, SIG_CTRL: 0.45,
    T_DRIB: 1.5, T_TOUCH: 0.35, DRIB_REACH: 1.2,
    XG_A: -0.9, XG_B: 2.0, XG_C: 0.10,                                           // シュートが入る確率 = 1 / (1 + exp(-(A + B × 角度 − C × 距離)))
    BLOCK: 0.8, PRESS: 0.55, PRESS_R: 1.6, OPEN_MAX: 0.90, K_REACH: 1.5, K_OPEN: 1.5,
    PASS_PRESS: 0.5, CLOSE: 0.75, TAU0: 0.6,
    GRADE_A: 0.85, GRADE_B: 0.5,
  };
  const CHOICES = ['pass_l', 'pass_r', 'shoot', 'dribble'];
  const G = [C.HALF_L, 0];

  // ───────── 小道具 ─────────
  const hyp = (x, y) => Math.sqrt(x * x + y * y);
  const dist = (a, b) => hyp(a[0] - b[0], a[1] - b[1]);
  const add = (a, b, k) => [a[0] + b[0] * k, a[1] + b[1] * k];
  function toward(a, b, step) {                    // a から b へ step だけ進む（行きすぎない）
    const d = dist(a, b);
    if (d <= step || d < 1e-9) return [b[0], b[1]];
    return [a[0] + (b[0] - a[0]) * step / d, a[1] + (b[1] - a[1]) * step / d];
  }
  function rng(seed) {                             // mulberry32（同じ種なら，いつも同じ乱数）
    let s = seed >>> 0;
    return function () {
      s = (s + 0x6D2B79F5) >>> 0;
      let t = s;
      t = Math.imul(t ^ (t >>> 15), t | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  // ───────── 確率のモデル ─────────
  function keeperSpot(P) {                         // キーパーが立ちたい場所：ゴールのまん中とシュートする人を結ぶ線の上
    const d = dist(P, G), r = Math.min(2.5, 0.2 * d);
    if (d < 1e-9) return [G[0] - 1, 0];
    return [G[0] + (P[0] - G[0]) * r / d, G[1] + (P[1] - G[1]) * r / d];
  }

  // S から R へのパスの道で，相手 1 人が先に着ける「よゆう」（秒．小さいほどカットされやすい）と，その場所
  function margin(S, R, D, vD, reach, vBall) {
    const L = dist(S, R);
    let best = Infinity, at = L;
    if (L < 1e-9) return { m: Infinity, s: 0 };
    const ux = (R[0] - S[0]) / L, uy = (R[1] - S[1]) / L;
    const n = L >= 1 ? Math.floor((L - 1) / 0.5) : -1;
    for (let k = 0; k <= n + 1; k++) {
      const s = k <= n ? 1 + 0.5 * k : L;
      const qx = S[0] + ux * s, qy = S[1] + uy * s;
      const r = hyp(D[0] - qx, D[1] - qy);
      const td = 0.10 + 0.20 * Math.max(0, Math.min(1, (r - 0.5 * reach) / (0.5 * reach))) + Math.max(0, r - reach) / vD;      // もう道の上にいる相手は，足を出すだけ（0.1 秒）
      const m = td - s / vBall;
      if (m < best) { best = m; at = s; }
    }
    return { m: best, s: at };
  }

  // パスが通る確率．opps = [[x, y], …]（動きはじめる場所），K = キーパー，sm = 選手の速さの倍率
  function passProb(S, R, opps, K, sm) {
    let p = 1, rmin = Infinity, worst = null;
    for (let i = 0; i < opps.length; i++) {
      const g = margin(S, R, opps[i], C.V_DEF * sm, C.REACH, C.V_PASS);
      const q = 1 / (1 + Math.exp(g.m / C.SIG_PASS));
      p *= 1 - q;
      if (!worst || q > worst.q) worst = { q: q, i: i, s: g.s };
      const r = dist(S, opps[i]);
      if (r < rmin) rmin = r;
    }
    if (K) {
      const g = margin(S, R, K, C.V_KEEP * sm, C.REACH, C.V_PASS);
      const q = 1 / (1 + Math.exp(g.m / C.SIG_PASS));
      p *= 1 - q;
      if (!worst || q > worst.q) worst = { q: q, i: -1, s: g.s };
    }
    const press = 1 - C.PASS_PRESS * Math.exp(-(rmin / C.PRESS_R) * (rmin / C.PRESS_R));     // 出す人のすぐ近くに相手がいると，パスがずれる
    return { p: p * press, worst: worst };
  }

  // シュートが入る確率（P から．opps = 相手，K = キーパー）
  function scoreProb(P, opps, K, sm) {
    if (P[0] >= C.HALF_L - 0.2) return { p: 0, block: 1 };
    const d = dist(P, G);
    const th = Math.abs(Math.atan2(C.POST - P[1], C.HALF_L - P[0]) - Math.atan2(-C.POST - P[1], C.HALF_L - P[0]));
    let p = 1 / (1 + Math.exp(-(C.XG_A + C.XG_B * th - C.XG_C * d)));
    p = p / (p + (1 - p) * sm);                                    // 選手が速い世界では，キーパーも速い
    const ux = (G[0] - P[0]) / d, uy = (G[1] - P[1]) / d, h = th / 2;
    let block = 1, rmin = Infinity;
    for (let i = 0; i < opps.length; i++) {
      const dx = opps[i][0] - P[0], dy = opps[i][1] - P[1];
      const r = hyp(dx, dy);
      if (r < rmin) rmin = r;
      const along = dx * ux + dy * uy;
      if (along > 0.3 && along < d) {
        const phi = Math.atan2(Math.abs(dx * uy - dy * ux), along);
        const w = phi / (0.8 * h + 0.06);
        block *= 1 - C.BLOCK * Math.exp(-w * w);
      }
    }
    if (K) {                                                        // キーパーが，シュートの道（P → ゴールのまん中）からはなれていて，ボールが届くまでにもどれないと，入りやすい
      const off = Math.abs((K[0] - P[0]) * uy - (K[1] - P[1]) * ux);
      const cover = C.K_REACH + C.V_KEEP * sm * Math.max(0, d / C.V_SHOT - 0.2);
      const open = Math.max(0, off - cover) / C.K_OPEN;
      p = p + (C.OPEN_MAX - p) * (1 - Math.exp(-open * open));
    }
    const press = 1 - C.PRESS * Math.exp(-(rmin / C.PRESS_R) * (rmin / C.PRESS_R));
    return { p: p * block * press, block: block };
  }

  function closeIn(opps, T, time, sm, stop) {      // 相手が，time 秒の間，場所 T に寄ってくる
    const step = C.CLOSE * C.V_DEF * sm * Math.max(0, time - C.T_REACT);
    return opps.map(function (D) { return toward(D, T, Math.min(Math.max(0, dist(D, T) - stop), step)); });
  }
  function keeperMove(K, P, time, sm) {
    return toward(K, keeperSpot(P), C.V_KEEP * sm * Math.max(0, time - 0.2));
  }

  // 判断の場面（state）で，4 つの手それぞれの「得点の見こみ」（確率）．world = {speed, …}
  // state = {me, ball, mates: [左 A, 右 B], mateV, opps, oppV, keeper}（速さは，世界の倍率をかける前のもの）
  function rates(st, world) {
    const sm = (world && world.speed) || 1;
    const start = st.opps.map(function (D, i) { return add(D, st.oppV[i], sm * C.T_REACT); });      // 相手は，気づくまでは今の動きのまま
    const out = {};
    for (let i = 0; i < 2; i++) {
      const m = st.mates[i], v = [st.mateV[i][0] * sm, st.mateV[i][1] * sm];
      let t = dist(st.ball, m) / C.V_PASS, R = m;
      for (let k = 0; k < 3; k++) { R = add(m, v, t); t = dist(st.ball, R) / C.V_PASS; }
      const pp = passProb(st.ball, R, start, st.keeper, sm);
      const tt = t + C.T_TOUCH;
      const o2 = closeIn(st.opps, R, tt, sm, 1.2), k2 = keeperMove(st.keeper, R, tt, sm);
      const ps = scoreProb(R, o2, k2, sm);
      out[i === 0 ? 'pass_l' : 'pass_r'] = { p: pp.p * ps.p, first: pp.p, shot: ps.p, block: ps.block, to: R, t: t, opps2: o2, keeper2: k2, worst: pp.worst };
    }
    const s0 = scoreProb(st.me, st.opps, st.keeper, sm);
    out.shoot = { p: s0.p, first: 1, shot: s0.p, block: s0.block, to: st.me, t: 0, opps2: st.opps, keeper2: st.keeper, worst: null };
    // ドリブル：ゴールのまん中へ T_DRIB 秒ぶん進む（速い世界でも，進む長さは同じ）
    const dg = dist(st.me, G);
    const len = Math.max(0, Math.min(C.V_DRIB * C.T_DRIB, dg - 6));
    const P2 = toward(st.me, G, len), time = len / (C.V_DRIB * sm);
    let keep = 1, worst = null;
    for (let i = 0; i < start.length; i++) {
      const g = margin(st.me, P2, start[i], C.V_DEF * sm, C.DRIB_REACH, C.V_DRIB * sm);
      const q = 1 / (1 + Math.exp(g.m / C.SIG_DRIB));
      keep *= 1 - q;
      if (!worst || q > worst.q) worst = { q: q, i: i, s: g.s };
    }
    const o3 = closeIn(st.opps, P2, time, sm, 1.5), k3 = keeperMove(st.keeper, P2, time, sm);
    const s3 = scoreProb(P2, o3, k3, sm);
    out.dribble = { p: keep * s3.p, first: keep, shot: s3.p, block: s3.block, to: P2, t: time, opps2: o3, keeper2: k3, worst: worst };
    return out;
  }

  // ───────── 場面（Mission 1・2） ─────────
  // scene = {id, kind, T, me: {p, v}, mates: [{p, v}, {p, v}], opps: [{p, v, until}], extra: [{p, v}]（守りが 10 人のとき），keeper: {p, v}}
  // tau = 場面の時間（秒．速い世界では，この時間が 2 倍の速さで進む），mirror = 左右を入れかえる
  function stateAt(scene, tau, mirror, world) {
    const f = mirror ? -1 : 1;
    const at = function (e) {
      const t = e.until != null ? Math.min(tau, e.until) : tau;
      return [e.p[0] + e.v[0] * t, f * (e.p[1] + e.v[1] * t)];
    };
    const vel = function (e) { return (e.until != null && tau >= e.until) ? [0, 0] : [e.v[0], f * e.v[1]]; };
    let mates = scene.mates.map(at), mateV = scene.mates.map(vel);
    if (mirror) { mates = [mates[1], mates[0]]; mateV = [mateV[1], mateV[0]]; }           // 左が A，右が B
    const list = scene.opps.concat(world && world.defenders > 2 ? scene.extra.slice(0, world.defenders - 2) : []);
    const me = at(scene.me);
    return { me: me, ball: [me[0] + 0.6, me[1]], meV: vel(scene.me), mates: mates, mateV: mateV, opps: list.map(at), oppV: list.map(vel), keeper: at(scene.keeper) };
  }

  function round4(x) { return Math.round(x * 1e4) / 1e4; }

  // その世界で，ボールを取られるまでの時間（場面の時間）：相手のだれかが 1.2 m まで来たとき．来なければ，場面の長さ T
  function deadline(scene, mirror, world) {
    for (let k = 1; k <= Math.round(scene.T * 20); k++) {
      const st = stateAt(scene, k / 20, mirror, world);
      for (let i = 0; i < st.opps.length; i++) if (dist(st.opps[i], st.me) < 1.2) return k / 20;
    }
    return scene.T;
  }
  function tauGrid(T) { const out = []; for (let k = Math.round(C.TAU0 * 10); k <= Math.floor(T * 10 + 1e-9); k++) out.push(k / 10); return out; }

  // その場面・その世界で，いちばんよい手（時間も）：全員の位置が見える AI の答え
  function best(scene, mirror, world) {
    let b = { p: -1 };
    const grid = tauGrid(deadline(scene, mirror, world));
    for (let i = 0; i < grid.length; i++) {
      const r = rates(stateAt(scene, grid[i], mirror, world), world);
      for (let j = 0; j < 4; j++) if (r[CHOICES[j]].p > b.p) b = { p: r[CHOICES[j]].p, choice: CHOICES[j], tau: grid[i] };
    }
    return b;
  }

  // 生徒の判断（tau のときに choice）の評価：得点の見こみ p，そのときのいちばんよい手との比，◎ ○ △（時間切れは ✕）
  function grade(scene, mirror, world, tau, choice) {
    const t = Math.round(Math.max(0, tau) * 10) / 10;
    const r = rates(stateAt(scene, t, mirror, world), world);
    let now = { p: -1 };
    for (let j = 0; j < 4; j++) if (r[CHOICES[j]].p > now.p) now = { p: r[CHOICES[j]].p, choice: CHOICES[j] };
    const ok = CHOICES.indexOf(choice) >= 0;
    const p = ok ? r[choice].p : 0;
    const ratio = now.p > 0 ? p / now.p : 0;
    return { p: p, now: now, ratio: ratio, mark: !ok ? '✕' : ratio >= C.GRADE_A ? '◎' : ratio >= C.GRADE_B ? '○' : '△' };
  }

  // 1 回ぶんの結果を，確率にしたがって決める（くじ）．u = 乱数を返す関数
  function sample(r, choice, u) {
    const c = r[choice];
    const u1 = u(), u2 = u(), u3 = u();
    if (choice !== 'shoot' && u1 >= c.first) return { result: 'lost', by: c.worst ? c.worst.i : 0, at: c.worst ? c.worst.s : 0 };
    if (u2 < c.shot) return { result: 'goal' };
    const wb = 1 - c.block;
    return { result: u3 < wb ? 'blocked' : (u3 < wb + 0.7 * (1 - wb) ? 'saved' : 'wide') };        // 外れ方は見た目だけ（点数には使わない）
  }

  function seedOf(text) {                          // 文字列 → 乱数の種（FNV-1a）
    let h = 2166136261;
    for (let i = 0; i < text.length; i++) { h ^= text.charCodeAt(i); h = Math.imul(h, 16777619); }
    return h >>> 0;
  }
  // 同じ判断を n 回くり返す（モンテカルロ）．→ ゴールの数と，1 回ごとの結果
  function runMany(r, choice, seed, n) {
    const u = rng(seed), results = [];
    let goals = 0;
    for (let i = 0; i < n; i++) { const o = sample(r, choice, u); results.push(o.result); if (o.result === 'goal') goals++; }
    return { goals: goals, n: n, results: results };
  }

  // 視野：選手（場所 me，向き heading ラジアン）から，場所 p が見えるか．fov = 度（360 なら全部）
  function bearing(me, heading, p) {
    let a = Math.atan2(p[1] - me[1], p[0] - me[0]) - heading;
    while (a > Math.PI) a -= 2 * Math.PI;
    while (a < -Math.PI) a += 2 * Math.PI;
    return a;
  }
  function inView(me, heading, fov, p) { return fov >= 360 || Math.abs(bearing(me, heading, p)) <= fov * Math.PI / 360; }
  function heading(st) { return (st.meV[0] || st.meV[1]) ? Math.atan2(st.meV[1], st.meV[0]) : Math.atan2(G[1] - st.me[1], G[0] - st.me[0]); }

  // Mission 1 の 1 回ぶんの場面のならび（6 場面：パス 4，シュート 1，ドリブル 1）．round = 0 上から，1 テレビ，2 選手の視点，3 世界を変える．attempt = 何回目か（0 から）
  // パスの 4 場面は，空いている味方が A（左）のものと B（右）のものが 2 つずつ
  function lineup(scenes, round, attempt) {
    const by = function (k) { return scenes.filter(function (q) { return q.kind === k; }); };
    const P = by('pass'), S = by('shoot'), D = by('dribble');
    const u = rng(7919 * (round + 1) + 104729 * attempt + 13);
    const set = (round + attempt) % 3;
    const flip = u() < 0.5;
    const out = [];
    for (let i = 0; i < 4; i++) out.push({ id: P[(4 * set + i) % P.length].id, mirror: (i < 2) !== flip });
    out.push({ id: S[set % S.length].id, mirror: u() < 0.5 });
    out.push({ id: D[set % D.length].id, mirror: u() < 0.5 });
    for (let i = out.length - 1; i > 0; i--) { const j = Math.floor(u() * (i + 1)); const t = out[i]; out[i] = out[j]; out[j] = t; }
    return out;
  }

  // ───────── ピッチコントロールとチャンスの地図（Mission 3） ─────────
  function arrive(p, v, q, vmax) { return C.T_REACT + hyp(p[0] + v[0] * C.T_REACT - q[0], p[1] + v[1] * C.T_REACT - q[1]) / vmax; }

  // 場所 q を，味方（mates）が相手（opps）より先に取れる確率
  function control(q, mates, mateV, opps, oppV) {
    let ta = Infinity, td = Infinity;
    for (let i = 0; i < mates.length; i++) ta = Math.min(ta, arrive(mates[i], mateV[i], q, C.V_RUN));
    for (let i = 0; i < opps.length; i++) td = Math.min(td, arrive(opps[i], oppV[i], q, C.V_DEF));
    return 1 / (1 + Math.exp(-(td - ta) / C.SIG_CTRL));
  }

  // チャンスの地図：場所ごとに（そこへパスが通る確率）×（味方が先に取れる確率）×（そこからシュートが入る確率）
  const MAP = { x0: 16.5, y0: -33, nx: 24, ny: 44, step: 1.5 };
  function chanceMap(s) {
    const out = new Float32Array(MAP.nx * MAP.ny);
    const mates = [s.A, s.B], mateV = [s.vA, s.vB], opps = [s.D1, s.D3], oppV = [s.vD1, s.vD3];
    for (let j = 0; j < MAP.ny; j++) for (let i = 0; i < MAP.nx; i++) {
      const q = [MAP.x0 + (i + 0.5) * MAP.step, MAP.y0 + (j + 0.5) * MAP.step];
      const pc = control(q, mates, mateV, opps, oppV);
      if (pc < 0.02) continue;
      const pp = dist(s.ball, q) < 1.5 ? 1 : passProb(s.ball, q, opps, s.K, 1).p;
      out[j * MAP.nx + i] = pp * pc * scoreProb(q, opps, s.K, 1).p;
    }
    return out;
  }

  // ───────── Mission 3：ボールにさわらずに，味方を助ける ─────────
  // A = ボールを持つ味方，B = もう 1 人の味方，me = 生徒（ボールにさわれない），D1 = A につく相手，D3 = 生徒をマークする相手，K = キーパー
  const M3 = { T: 6.0, DT: 1 / 30, WAIT: 1.0, TC: [43, -5], TW: [36, -17], ME0: [39, -3], PASS_LINE: 0.20, GO: 0.20, CROWD: 3.0, NEAR: 6.0 };
  function m3Init() {
    return { t: 0, A: [27, 9], B: [34, -17], me: [M3.ME0[0], M3.ME0[1]], D1: [30.6, 7.7], D3: [40.7, -2.6], K: [50.2, 0.8], ball: [27.6, 9],
             vA: [0, 0], vB: [0, 0], vMe: [0, 0], vD1: [0, 0], vD3: [0, 0], cut: false, done: false, commit: null, path: [[M3.ME0[0], M3.ME0[1]]], near: 0, steps: 0, peak: 0 };
  }
  function chase(p, v, target, vmax, lag, dt) {    // 目標へ向かう（すぐには向きを変えられない）
    const d = dist(p, target);
    const sp = Math.min(vmax, d / 0.25);
    const want = d < 1e-6 ? [0, 0] : [(target[0] - p[0]) / d * sp, (target[1] - p[1]) / d * sp];
    const k = Math.min(1, dt / lag);
    v[0] += (want[0] - v[0]) * k; v[1] += (want[1] - v[1]) * k;
    p[0] += v[0] * dt; p[1] += v[1] * dt;
  }
  function goalSide(p, r) { const d = dist(p, G); return [p[0] + (G[0] - p[0]) * r / d, p[1] + (G[1] - p[1]) * r / d]; }

  // 今，A がえらべる手の値：シュート，B へのパス（B が走りこむ先で受けてシュート）
  function m3State(s) {
    return { me: s.A.slice(), ball: s.ball.slice(), mates: [s.B.slice(), s.B.slice()], mateV: [s.vB.slice(), s.vB.slice()], opps: [s.D1.slice(), s.D3.slice()],
             oppV: [s.vD1.slice(), s.vD3.slice()], keeper: s.K.slice() };
  }
  function m3Value(st) {                           // 記録した「決めた瞬間」の state から，値を計算し直す（Python と同じ）
    const r = rates(st, { speed: 1 });
    return { shoot: r.shoot.p, pass: r.pass_l.p, detail: r };
  }
  function m3Options(s) { return m3Value(m3State(s)); }

  // 1 歩（DT 秒）進める．target = 生徒が向かう場所（null なら止まる）
  function m3Step(s, target) {
    if (s.done) return s;
    const dt = M3.DT;
    // 生徒
    if (target) {
      const tx = Math.max(-C.HALF_L + 1, Math.min(C.HALF_L - 1, target[0])), ty = Math.max(-C.HALF_W + 1, Math.min(C.HALF_W - 1, target[1]));
      chase(s.me, s.vMe, [tx, ty], C.V_RUN, 0.18, dt);
    } else chase(s.me, s.vMe, s.me, C.V_RUN, 0.18, dt);
    // 生徒をマークする相手：いつも，生徒とゴールの間に立つ
    chase(s.D3, s.vD3, goalSide(s.me, 1.8), C.V_DEF, 0.30, dt);
    // B：まん中が空いたら，走りこむ．ふさがっていたら，外で待つ
    const free = dist(s.D3, M3.TC) > 7 && dist(s.me, M3.TC) > 5.5;
    if (free && s.t > 0.4) s.cut = true;
    else if (s.cut && (dist(s.D3, M3.TC) < 4.5 || dist(s.me, M3.TC) < 3.5)) s.cut = false;
    chase(s.B, s.vB, s.cut ? M3.TC : M3.TW, s.cut ? C.V_RUN : 4.5, 0.25, dt);
    // A：ボールを持って，ゆっくり前へ．D1 は，A とゴールの間で，はなれて守る
    chase(s.A, s.vA, [Math.min(34, s.A[0] + 3), s.A[1] - 0.3], 1.6, 0.3, dt);
    chase(s.D1, s.vD1, goalSide(s.A, 3.6), C.V_DEF, 0.3, dt);
    s.ball = [s.A[0] + 0.6, s.A[1]];
    chase(s.K, [0, 0], keeperSpot(s.ball), C.V_KEEP, 0.2, dt);
    s.t += dt; s.steps += 1;
    if (dist(s.me, s.ball) < M3.NEAR) s.near += 1;
    if (s.steps % 3 === 0) s.path.push([round4(s.me[0]), round4(s.me[1])]);
    // A が決める：よいチャンス（見こみ GO 以上）が，いちばんよくなったところで．なければ，時間が来たときのいちばんよい手．相手 2 人に囲まれたら，ボールを取られる
    const o = m3Options(s);
    const v = Math.max(o.shoot, o.pass);
    if (v > s.peak) s.peak = v;
    const chance = v >= M3.GO && v < s.peak - 0.003;          // よいチャンスが，いちばんよくなったところ（値が下がりはじめた）
    const crowd = dist(s.D3, s.A) < M3.CROWD;
    if (crowd || (s.t >= M3.WAIT && (chance || s.t >= M3.T - 1e-9))) {
      s.done = true;
      s.commit = { t: round4(s.t), action: crowd ? 'lost' : (o.pass >= o.shoot ? 'pass' : 'shoot'), value: crowd ? 0 : v, why: crowd ? 'crowd' : chance ? 'chance' : 'time',
                   state: m3State(s), student: s.me.slice(), detail: o.detail };
    }
    return s;
  }

  // 決まった動き方で 1 回ぶん動かす（テストと，ノートブックの解説の数字に使う）．policy(s) → 向かう場所 または null
  function m3Run(policy) {
    const s = m3Init();
    while (!s.done) m3Step(s, policy(s));
    return s;
  }
  const POLICY = {
    still: function () { return null; },
    chase: function (s) { return [s.ball[0] + 1.5, s.ball[1] - 1.5]; },
    space: function () { return [38, 20]; },                 // まん中を空けて，ボールからもはなれる
    wide: function () { return [44, -26]; },
    back: function () { return [22, -6]; },
    goal: function () { return [48, 0]; },
  };

  return { C: C, CHOICES: CHOICES, G: G, M3: M3, MAP: MAP, POLICY: POLICY, rng: rng, dist: dist, toward: toward, keeperSpot: keeperSpot, margin: margin, passProb: passProb, scoreProb: scoreProb,
           rates: rates, stateAt: stateAt, deadline: deadline, tauGrid: tauGrid, best: best, grade: grade, sample: sample, seedOf: seedOf, runMany: runMany,
           bearing: bearing, inView: inView, heading: heading, lineup: lineup, control: control, chanceMap: chanceMap,
           m3Init: m3Init, m3Step: m3Step, m3State: m3State, m3Options: m3Options, m3Value: m3Value, m3Run: m3Run, round4: round4 };
});
