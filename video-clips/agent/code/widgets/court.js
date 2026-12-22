// L6 のゲーム画面：コートを 3D で描く（自分で計算した透視図．外のライブラリは使わない）＋ ラリーを時間どおりに進める．
// ラリーの中身（落下点，ミス，とどくか，体勢）は，model.js の shot() がそのまま決める．ここは，その結果を動かして見せるだけ．
// 座標（世界）：X = 右，Y = 奥（相手のコートが +），Z = 上．ネットは Y = 0．A 側（人，または 1 人目の AI）は Y < 0，B 側は Y > 0．
(function (root) {
  'use strict';
  const M = root.L6M;
  const C = root.L6C = {};
  const NET_H = 1.55, NET_LOW = 0.76;
  const COL = { wall: '#EEF1F4', hall: '#E7E0D2', court: '#7DB9A0', court2: '#74B097', line: '#FFFFFF', net: '#2F3A40', tape: '#FFFFFF', post: '#5F6368',
    a: '#1A73E8', b: '#D9442F', skin: '#F2C9A5', shuttle: '#FFFFFF', cork: '#F9AB00', ink: '#202124', skirt: '#CFC8B8', aim: 'rgba(255,212,0,0.30)', aimEdge: '#B8860B', shadow: 'rgba(0,0,0,0.20)' };
  C.COL = COL;

  // 自分の向きの座標（x, y）→ 世界の (X, Y)
  function toWorld(side, x, y) { return side === 0 ? [x, -y] : [-x, y]; }
  C.toWorld = toWorld;

  // ───────────── カメラ ─────────────
  function Cam(w, h) { this.w = w; this.h = h; this.x = 0; this.y = -9; this.z = 2.3; this.pitch = 0.2; this.f = 650; this.near = 0.25; }
  Cam.prototype.cs = function (X, Y, Z) {                    // 世界 → カメラの座標 [右, 上, 奥行き]
    const dx = X - this.x, dy = Y - this.y, dz = Z - this.z, c = Math.cos(this.pitch), s = Math.sin(this.pitch);
    return [dx, dy * s + dz * c, dy * c - dz * s];
  };
  Cam.prototype.sp = function (q) { return [this.w / 2 + this.f * q[0] / q[2], this.h / 2 - this.f * q[1] / q[2], q[2]]; };
  Cam.prototype.pt = function (X, Y, Z) { const q = this.cs(X, Y, Z); return q[2] < this.near ? null : this.sp(q); };
  function lerp3(a, b, t) { return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t]; }
  Cam.prototype.line = function (ctx, A, B) {
    let a = this.cs(A[0], A[1], A[2]), b = this.cs(B[0], B[1], B[2]);
    if (a[2] < this.near && b[2] < this.near) return;
    if (a[2] < this.near) a = lerp3(a, b, (this.near - a[2]) / (b[2] - a[2]));
    if (b[2] < this.near) b = lerp3(b, a, (this.near - b[2]) / (a[2] - b[2]));
    const p = this.sp(a), q = this.sp(b);
    ctx.beginPath(); ctx.moveTo(p[0], p[1]); ctx.lineTo(q[0], q[1]); ctx.stroke();
  };
  Cam.prototype.poly = function (ctx, pts, fill, stroke) {
    const cs = pts.map(p => this.cs(p[0], p[1], p[2])), out = [];
    for (let i = 0; i < cs.length; i++) {                   // 手前の面で切る
      const a = cs[i], b = cs[(i + 1) % cs.length], ia = a[2] >= this.near, ib = b[2] >= this.near;
      if (ia) out.push(a);
      if (ia !== ib) out.push(lerp3(a, b, (this.near - a[2]) / (b[2] - a[2])));
    }
    if (out.length < 3) return;
    ctx.beginPath();
    out.forEach((q, i) => { const p = this.sp(q); if (i) ctx.lineTo(p[0], p[1]); else ctx.moveTo(p[0], p[1]); });
    ctx.closePath();
    if (fill) { ctx.fillStyle = fill; ctx.fill(); }
    if (stroke) { ctx.strokeStyle = stroke; ctx.stroke(); }
  };
  C.Cam = Cam;

  // ───────────── 描く ─────────────
  function drawCourt(ctx, cam, w) {
    const half = w.half, L = w.L, lx = w.latx, fr = w.front;
    ctx.fillStyle = COL.wall; ctx.fillRect(0, 0, cam.w, cam.h);
    cam.poly(ctx, [[-half - 6, -L - 7, 0], [half + 6, -L - 7, 0], [half + 6, L + 9, 0], [-half - 6, L + 9, 0]], COL.hall);
    ctx.strokeStyle = COL.skirt; ctx.lineWidth = 3;           // 体育館のかべ：下のはしと，高さ 3 m の線（空ではなく，かべだとわかるように）
    cam.line(ctx, [-half - 6, L + 9, 0], [half + 6, L + 9, 0]);
    ctx.lineWidth = 1.5; cam.line(ctx, [-half - 6, L + 9, 3], [half + 6, L + 9, 3]);
    cam.poly(ctx, [[-half, -L, 0], [half, -L, 0], [half, 0, 0], [-half, 0, 0]], COL.court);
    cam.poly(ctx, [[-half, 0, 0], [half, 0, 0], [half, L, 0], [-half, L, 0]], COL.court2);
    ctx.strokeStyle = COL.line; ctx.lineWidth = 3; ctx.lineCap = 'round';
    for (const s of [-1, 1]) {                                // 外の線
      cam.line(ctx, [-half, s * L, 0], [half, s * L, 0]);
      cam.line(ctx, [-half, 0, 0], [-half, s * L, 0]);
      cam.line(ctx, [half, 0, 0], [half, s * L, 0]);
    }
    ctx.lineWidth = 1.6; ctx.globalAlpha = 0.75;              // 場所の区切り（左・中・右，前・後ろ）＝ AI が見ている「状態」の区切り
    for (const s of [-1, 1]) {
      cam.line(ctx, [-half, s * fr, 0], [half, s * fr, 0]);
      cam.line(ctx, [-lx, s * w.net, 0], [-lx, s * L, 0]);
      cam.line(ctx, [lx, s * w.net, 0], [lx, s * L, 0]);
    }
    ctx.globalAlpha = 1;
  }

  function drawNet(ctx, cam, w) {
    const hx = w.half + 0.12;
    cam.poly(ctx, [[-hx, 0, NET_LOW], [hx, 0, NET_LOW], [hx, 0, NET_H], [-hx, 0, NET_H]], 'rgba(47,58,64,0.06)');
    ctx.strokeStyle = COL.net; ctx.globalAlpha = 0.22; ctx.lineWidth = 1;
    const n = Math.round(2 * hx / 0.26);
    for (let i = 0; i <= n; i++) { const x = -hx + 2 * hx * i / n; cam.line(ctx, [x, 0, NET_LOW], [x, 0, NET_H]); }
    for (let z = NET_LOW; z < NET_H - 0.01; z += 0.16) cam.line(ctx, [-hx, 0, z], [hx, 0, z]);
    ctx.globalAlpha = 1;
    ctx.strokeStyle = COL.tape; ctx.lineWidth = 5; cam.line(ctx, [-hx, 0, NET_H], [hx, 0, NET_H]);
    ctx.strokeStyle = 'rgba(32,33,36,0.35)'; ctx.lineWidth = 1; cam.line(ctx, [-hx, 0, NET_H + 0.02], [hx, 0, NET_H + 0.02]);
    ctx.strokeStyle = COL.post; ctx.lineWidth = 5;
    cam.line(ctx, [-hx, 0, 0], [-hx, 0, NET_H]); cam.line(ctx, [hx, 0, 0], [hx, 0, NET_H]);
  }

  function ell(ctx, x, y, rx, ry, fill, stroke, lw) {
    ctx.beginPath(); ctx.ellipse(x, y, Math.max(0.5, rx), Math.max(0.5, ry), 0, 0, 6.2832);
    if (fill) { ctx.fillStyle = fill; ctx.fill(); }
    if (stroke) { ctx.strokeStyle = stroke; ctx.lineWidth = lw || 1.5; ctx.stroke(); }
  }

  // 選手（板のような，かんたんな人）．o = {color, swing (0〜1), long (腕が長い), big (ラケットが大きい), face (+1 = 奥を向く，-1 = 手前を向く), name}
  function drawPlayer(ctx, cam, X, Y, o) {
    const foot = cam.pt(X, Y, 0);
    if (!foot) return;
    const k = cam.f / foot[2];                                // 1 m が何 px か
    const flat = Math.max(0.18, Math.sin(Math.max(0.05, cam.pitch + Math.atan2(cam.z, foot[2]))));
    ell(ctx, foot[0], foot[1], 0.42 * k, 0.42 * k * flat, COL.shadow);
    const at = z => { const p = cam.pt(X, Y, z); return p ? p[1] : foot[1] - z * k; };
    const x = foot[0], col = o.color;
    ctx.fillStyle = '#3C4043';                               // 足
    ctx.fillRect(x - 0.17 * k, at(0.80), 0.14 * k, at(0) - at(0.80));
    ctx.fillRect(x + 0.03 * k, at(0.80), 0.14 * k, at(0) - at(0.80));
    ctx.fillStyle = col;                                      // 胴
    const top = at(1.42), bot = at(0.74), bw = 0.44 * k;
    ctx.beginPath();
    if (ctx.roundRect) ctx.roundRect(x - bw / 2, top, bw, bot - top, Math.min(bw / 4, 8)); else ctx.rect(x - bw / 2, top, bw, bot - top);
    ctx.fill();
    ell(ctx, x, at(1.58), 0.125 * k, 0.135 * k, COL.skin, 'rgba(32,33,36,0.45)', 1);       // 頭
    // 腕とラケット（face = -1 のとき，こちらを向いているので，右手は画面の左）
    const side = o.face < 0 ? -1 : 1, arm = (o.long ? 1.55 : 0.62) * k, rr = (o.big ? 0.34 : 0.15) * k;
    const sw = o.swing || 0, ang = -1.25 + 2.2 * Math.sin(Math.min(1, sw) * Math.PI);     // ふり上げ → ふり下ろし
    const sx = x + side * 0.24 * k, sy = at(1.36);
    const ex = sx + side * Math.cos(ang) * arm * 0.9, ey = sy + Math.sin(ang) * arm * -1 * (sw ? 1 : 0.6) - (sw ? 0 : 0.1 * k);
    ctx.strokeStyle = COL.skin; ctx.lineWidth = Math.max(2, 0.07 * k); ctx.lineCap = 'round';
    ctx.beginPath(); ctx.moveTo(sx, sy); ctx.lineTo(ex, ey); ctx.stroke();
    const hx2 = ex + side * Math.cos(ang) * rr * 1.9, hy2 = ey - Math.sin(ang) * rr * 1.9 * (sw ? 1 : 0.6);
    ctx.strokeStyle = COL.ink; ctx.lineWidth = Math.max(1.5, 0.03 * k);
    ctx.beginPath(); ctx.moveTo(ex, ey); ctx.lineTo(hx2, hy2); ctx.stroke();
    ell(ctx, hx2 + side * Math.cos(ang) * rr, hy2 - Math.sin(ang) * rr * (sw ? 1 : 0.6), rr, rr * 1.2, 'rgba(255,255,255,0.55)', COL.ink, Math.max(1.5, 0.03 * k));
    if (o.name) {
      const fs = o.fs || 22;
      ctx.font = '700 ' + fs + 'px Inter, "Hiragino Sans", "Noto Sans JP", "Yu Gothic UI", Meiryo, sans-serif';
      ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      const ty = Math.max(fs, at(1.95) - fs * 0.7), tw = ctx.measureText(o.name).width;
      const x0 = x - tw / 2 - fs * 0.35, y0 = ty - fs * 0.72, x1 = x0 + tw + fs * 0.7, y1 = y0 + fs * 1.44;
      if (!(o.avoid || []).some(b => x0 < b[2] && x1 > b[0] && y0 < b[3] && y1 > b[1])) {
        ctx.fillStyle = 'rgba(255,255,255,0.90)'; ctx.fillRect(x0, y0, x1 - x0, y1 - y0);
        ctx.fillStyle = o.ink || col; ctx.fillText(o.name, x, ty + 1);
      }
    }
  }

  // シャトル：コルク（黄色い丸）と羽根（白い台形）．進む向きに，コルクが先．止まっているときは，コルクが下
  // top：1 人称のとき，画面の上に出ないように，この高さ（px）で止める
  function drawShuttle(ctx, cam, s, top, avoid) {
    const g = cam.pt(s.X, s.Y, 0);
    if (g) { const k = cam.f / g[2]; ell(ctx, g[0], g[1], 0.16 * k, 0.07 * k, COL.shadow); }
    if (s.hidden) return;
    const n = s.trail ? s.trail.length : 0;
    for (let i = 0; i < n - 1; i++) {
      const t = s.trail[i], q = cam.pt(t[0], t[1], t[2]);
      if (q) ell(ctx, q[0], Math.max(top || -1e9, q[1]), Math.max(1.5, 0.05 * cam.f / q[2]), Math.max(1.5, 0.05 * cam.f / q[2]), 'rgba(255,255,255,' + (0.10 + 0.5 * i / n) + ')');
    }
    const p = cam.pt(s.X, s.Y, s.Z);
    if (!p) return;
    if (top && p[1] < top) p[1] = top;
    const r = Math.max(7, 0.13 * cam.f / p[2]);
    for (const b of (avoid || [])) if (p[0] > b[0] - r * 1.3 && p[0] < b[2] + r * 1.3 && p[1] < b[3] + r * 1.3) p[1] = b[3] + r * 1.3;
    let ux = 0, uy = 1;
    if (n > 1) {
      const t = s.trail[n - 2], q = cam.pt(t[0], t[1], t[2]);
      if (q) { const dx = p[0] - q[0], dy = p[1] - Math.max(top || -1e9, q[1]), d = Math.sqrt(dx * dx + dy * dy); if (d > 0.8) { ux = dx / d; uy = dy / d; } }
    }
    const vx = -uy, vy = ux, lw = Math.max(1.5, r * 0.18);
    let bx = p[0] - ux * r * 0.35, by = p[1] - uy * r * 0.35, ex = p[0] - ux * r * 2.7, ey = p[1] - uy * r * 2.7;
    const w0 = r * 0.5, w1 = r * 1.2;
    if (top) {                                                // 羽根の先まで，絵の中に入れる（知らせの下にいるときは，その下のふちから）
      let lim = top * 0.2;
      for (const b of (avoid || [])) if (p[0] > b[0] - r * 1.3 && p[0] < b[2] + r * 1.3) lim = Math.max(lim, b[3] + lw);
      const up = lim - (Math.min(p[1] - r * 0.66, ey - Math.abs(vy) * w1) - lw);
      if (up > 0) { p[1] += up; by += up; ey += up; }
    }
    ctx.beginPath();
    ctx.moveTo(bx + vx * w0, by + vy * w0); ctx.lineTo(ex + vx * w1, ey + vy * w1); ctx.lineTo(ex - vx * w1, ey - vy * w1); ctx.lineTo(bx - vx * w0, by - vy * w0); ctx.closePath();
    ctx.fillStyle = COL.shuttle; ctx.fill(); ctx.strokeStyle = COL.ink; ctx.lineWidth = lw; ctx.lineJoin = 'round'; ctx.stroke();
    ctx.lineWidth = Math.max(1, lw * 0.6);
    for (const f of [-0.34, 0.34]) { ctx.beginPath(); ctx.moveTo(bx + vx * w0 * f, by + vy * w0 * f); ctx.lineTo(ex + vx * w1 * f, ey + vy * w1 * f); ctx.stroke(); }
    ell(ctx, p[0], p[1], r * 0.66, r * 0.66, COL.cork, COL.ink, lw);
  }
  C.drawShuttle = drawShuttle;

  // ねらう場所（方向 lane 0〜2，強さ power 0〜2）を，相手のコートに出す．side = 打つ人
  function drawAim(ctx, cam, w, side, lane, power, strongLook) {
    const s = side === 0 ? 1 : -1;
    const x0 = lane === 0 ? -w.half : lane === 1 ? -w.latx : w.latx, x1 = lane === 0 ? -w.latx : lane === 1 ? w.latx : w.half;
    cam.poly(ctx, [[s * x0, s * w.net, 0.01], [s * x1, s * w.net, 0.01], [s * x1, s * w.L, 0.01], [s * x0, s * w.L, 0.01]], COL.aim);
    const tx = s * w.dirx[lane], ty = s * w.ty[power], p = cam.pt(tx, ty, 0.02);
    if (!p) return;
    const k = cam.f / p[2], flat = Math.max(0.18, Math.sin(Math.max(0.05, cam.pitch + Math.atan2(cam.z, p[2]))));
    const r = (power === 2 ? 0.42 : 0.5) * k;
    ell(ctx, p[0], p[1], r, r * flat, 'rgba(255,212,0,0.55)', COL.aimEdge, 2.5);
    ell(ctx, p[0], p[1], r * 0.35, r * 0.35 * flat, strongLook ? '#D9442F' : COL.aimEdge);
  }

  function drawMark(ctx, cam, m) {
    const p = cam.pt(m.X, m.Y, 0.02);
    if (!p) return;
    const k = cam.f / p[2], flat = Math.max(0.18, Math.sin(Math.max(0.05, cam.pitch + Math.atan2(cam.z, p[2]))));
    ell(ctx, p[0], p[1], 0.3 * k, 0.3 * k * flat, null, m.color, 4);
  }

  // 自分のラケット（1 人称のとき，画面の右下）
  function drawMyRacket(ctx, cam, swing, big) {
    const s = big ? 1.9 : 0.8, bx = cam.w * 0.90, by = cam.h * 1.04;
    const ang = -0.55 - 1.35 * Math.sin(Math.min(1, swing) * Math.PI);
    ctx.save(); ctx.translate(bx, by); ctx.rotate(ang);
    ctx.strokeStyle = COL.ink; ctx.lineWidth = 9; ctx.lineCap = 'round';
    ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(0, -170); ctx.stroke();
    ctx.lineWidth = 7;
    ctx.beginPath(); ctx.ellipse(0, -170 - 78 * s, 58 * s, 78 * s, 0, 0, 6.2832);
    ctx.fillStyle = 'rgba(255,255,255,0.30)'; ctx.fill(); ctx.stroke();
    ctx.save(); ctx.clip();
    ctx.lineWidth = 1; ctx.globalAlpha = 0.45;
    for (let i = -4; i <= 4; i++) { ctx.beginPath(); ctx.moveTo(i * 14 * s, -170 - 160 * s); ctx.lineTo(i * 14 * s, -170); ctx.stroke(); }
    for (let i = 0; i <= 11; i++) { ctx.beginPath(); ctx.moveTo(-60 * s, -170 - i * 14 * s); ctx.lineTo(60 * s, -170 - i * 14 * s); ctx.stroke(); }
    ctx.restore(); ctx.restore();
  }

  // ───────────── シャトルの飛び方（見せるための形．時間 T と落下点は，モデルの値） ─────────────
  const ARC = [0.9, 2.2, 0.25], EASE = [1.25, 1.5, 1.7], CONTACT = [0.75, 2.35, 1.05];
  function flightPath(fl, u) {
    const e = EASE[fl.pw], s = 1 - Math.pow(1 - Math.min(1, Math.max(0, u)), e);
    const X = fl.from[0] + (fl.to[0] - fl.from[0]) * s, Y = fl.from[1] + (fl.to[1] - fl.from[1]) * s;
    const Z = fl.from[2] + (fl.to[2] - fl.from[2]) * s + 4 * fl.arc * s * (1 - s);
    return [X, Y, Math.max(0.03, Z)];
  }
  function makeFlight(w, side, hx, hy, z0, a, o, reached) {
    const pw = ((a / 3) | 0) % 3, r = 1 - side;
    const A = toWorld(side, hx, hy), B = toWorld(r, o.lx, o.ly);
    const fl = { side: side, pw: pw, T: o.T, from: [A[0], A[1], z0], to: [B[0], B[1], reached ? CONTACT[pw] : 0.03], arc: ARC[pw], fault: o.fault, reached: reached };
    if (o.fault === 1) {                                      // ネット：ネットの手前で止まる
      const sN = Math.abs(A[1]) / Math.max(0.2, Math.abs(B[1] - A[1]));
      const t = Math.min(1, sN);
      fl.to = [A[0] + (B[0] - A[0]) * t, (side === 0 ? -1 : 1) * 0.06, 1.05];
      fl.arc = 0.35;
    } else {                                                  // ネットをこえる高さにする
      const sN = Math.abs(A[1]) / Math.max(0.2, Math.abs(fl.to[1] - A[1]));
      if (sN > 0.02 && sN < 0.98) {
        const base = z0 + (fl.to[2] - z0) * sN, need = (pw === 2 ? NET_H + 0.10 : NET_H + 0.22) - base;
        fl.arc = Math.max(fl.arc, need / (4 * sN * (1 - sN)));
      }
    }
    return fl;
  }
  C.flightPath = flightPath;

  // ───────────── ラリー 1 つ（2 こモードでは，これが 2 つ同時に進む） ─────────────
  function Thread(game, id, delay) { this.g = game; this.id = id; this.reset(game.nextServer(), delay || 0); }
  Thread.prototype.reset = function (server, delay) {
    const w = this.g.w;
    this.px = [w.bx, w.bx]; this.py = [w.by, w.by]; this.pp = [0, 0];
    this.dx = [w.bx, w.bx]; this.dy = [w.by, w.by];           // 画面に出す場所（動いている途中）
    this.h = server; this.n = 0; this.phase = 'ready'; this.wait = delay + 0.9; this.left = null;
    this.fl = null; this.t = 0; this.zc = 1.1; this.swing = [0, 0]; this.buf = null; this.msg = null; this.mark = null;
    this.rid = this.g.rallyId++; this.entries = []; this.t0 = performance.now(); this.over = 0;
    this.sh = null; this.trail = [];
  };
  Thread.prototype.human = function () { return this.g.human !== null && this.h === this.g.human && this.phase === 'ready'; };
  Thread.prototype.hit = function (a, how) {
    const g = this.g, w = g.w, h = this.h, r = 1 - h;
    const s = M.state(w, this.px[h], this.py[h], this.pp[h], this.px[r], this.py[r]);
    const o = M.shot(w, this.px[h], this.py[h], this.pp[h], this.px[r], this.py[r], a, g.rnd, w.reach[r]);
    const reached = !o.fault && o.d <= o.cover;
    if (h === g.human) {
      const e = { s: s, a: a, rally: this.rid, k: this.n, me: [+this.px[h].toFixed(2), +this.py[h].toFixed(2)], opp: [+this.px[r].toFixed(2), +this.py[r].toFixed(2)],
        p: +this.pp[h].toFixed(3), ms: Math.round(performance.now() - this.t0), f: o.fault, w: (!o.fault && !reached) ? 1 : 0, how: how || 'mouse' };
      if (g.predictor) { e.g = g.predictor.best9(s); e.gh = e.g === a ? 1 : 0; }      // 打つ前の状態だけから出した，AI の予想
      this.entries.push(e);
      if (g.hooks.onHit) g.hooks.onHit(e, this);
    }
    this.fl = makeFlight(w, h, this.px[h], this.py[h], this.zc, a, o, reached);
    this.fl.a = a; this.fl.o = o; this.fl.s0 = [[this.px[0], this.py[0]], [this.px[1], this.py[1]]];
    this.t = 0; this.phase = 'flight'; this.swing[h] = 0.001; this.n += 1; this.buf = null; this.left = null; this.trail = [];
    this.t0 = performance.now();
    g.sound(((a / 3) | 0) % 3);
  };
  Thread.prototype.end = function (win, how) {
    const g = this.g;
    this.phase = 'over'; this.over = 1.5; this.winner = win;
    const mine = g.human !== null, won = mine && win === g.human;
    let txt;
    if (how === 'draw') txt = '引き分け（' + g.w.max_hits + ' 打）';
    else if (how === 'miss') txt = '時間切れ… 相手の 1 点';
    else if (!mine) txt = { net: 'ポイント（相手がネット）', out: 'ポイント（相手がアウト）', ace: 'ポイント' }[how];
    else if (how === 'ace') txt = won ? '決まった！ あなたの 1 点' : 'とどかない… 相手の 1 点';
    else txt = won ? { net: '相手がネット！ あなたの 1 点', out: '相手がアウト！ あなたの 1 点' }[how] : { net: 'ネット… 相手の 1 点', out: 'アウト… 相手の 1 点' }[how];
    this.msg = { text: txt, good: how === 'draw' ? null : mine ? won : null, side: win };
    if (win >= 0) g.score[win] += 1; else g.draws += 1;
    g.lastWinner = win;
    const res = { id: this.rid, win: win, hits: this.n, how: how, entries: this.entries, thread: this.id };
    if (g.hooks.onRally) g.hooks.onRally(res, this);
  };
  Thread.prototype.step = function (dt) {
    const g = this.g, w = g.w;
    for (const k of [0, 1]) if (this.swing[k] > 0) { this.swing[k] += dt * 3.6; if (this.swing[k] >= 1) this.swing[k] = 0; }
    if (this.phase === 'over') {
      if (this.fl && this.sh && this.sh[2] > 0.04) this.sh[2] = Math.max(0.03, this.sh[2] - dt * 4);
      this.over -= dt / g.rate;                               // 結果の表示は，速さを変えても同じ長さ
      if (this.over <= 0) { if (g.stopAfter && g.rallies >= g.stopAfter) { this.phase = 'stop'; return; } this.reset(g.nextServer(), 0); }
      return;
    }
    if (this.phase === 'stop') return;
    if (this.phase === 'ready') {
      const h = this.h;
      if (g.human !== null && h === g.human) {
        if (this.buf) { this.hit(this.buf.a, this.buf.how); return; }
        if (this.n > 0) {                                     // 受けた球：時間切れになると空振り
          if (this.left === null) this.left = g.waitTime;
          this.left -= dt;
          if (this.left <= 0) { this.end(1 - h, 'miss'); }
        }
        return;
      }
      this.wait -= dt;
      if (this.wait > 0 && this.n === 0) return;              // サーブの前の間
      const s = M.state(w, this.px[h], this.py[h], this.pp[h], this.px[1 - h], this.py[1 - h]);
      this.hit(g.pol[h].choose(s, g.rnd));
      return;
    }
    // 飛んでいる間
    const fl = this.fl, o = fl.o, h = fl.side, r = 1 - h;
    this.t += dt;
    const u = Math.min(1, this.t / fl.T);
    const pos = flightPath(fl, u);
    this.sh = pos;
    this.trail.push(pos); if (this.trail.length > 7) this.trail.shift();
    // 打った人：中央へもどる（モデルと同じ速さ）
    const s0 = fl.s0[h], bx = o.nhx - s0[0], by = o.nhy - s0[1], db = Math.sqrt(bx * bx + by * by);
    const go = db > 1e-9 ? Math.min(1, w.vrec * this.t / db) : 1;
    this.dx[h] = s0[0] + bx * go; this.dy[h] = s0[1] + by * go;
    // 受ける人：反応の時間のあと，落下点へ走る
    const r0 = fl.s0[r];
    if (!o.fault) {
      const ex = o.lx - r0[0], ey = o.ly - r0[1], tt = Math.max(0, this.t - w.tau), span = Math.max(1e-6, fl.T - w.tau);
      let f;
      if (fl.reached) f = Math.min(1, tt / span);
      else f = o.d > 1e-9 ? Math.min(1, w.v * tt / o.d) : 1;
      this.dx[r] = r0[0] + ex * f; this.dy[r] = r0[1] + ey * f;
    }
    if (this.t >= fl.T) {
      const wpos = toWorld(r, o.lx, o.ly);
      if (o.fault) { this.mark = o.fault === 2 ? { X: wpos[0], Y: wpos[1], color: '#D93025' } : null; this.end(r, o.fault === 1 ? 'net' : 'out'); return; }
      if (!fl.reached) { this.mark = { X: wpos[0], Y: wpos[1], color: '#FFD400' }; this.end(h, 'ace'); return; }
      this.px[h] = o.nhx; this.py[h] = o.nhy; this.dx[h] = o.nhx; this.dy[h] = o.nhy;
      this.px[r] = o.lx; this.py[r] = o.ly; this.dx[r] = o.lx; this.dy[r] = o.ly;
      this.pp[r] = M.pressure(w, fl.a, o.d, o.cover);
      this.zc = fl.to[2];
      this.h = r; this.phase = 'ready'; this.wait = 0; this.left = null;
      if (this.n >= w.max_hits) { this.end(-1, 'draw'); }
    }
  };

  // ───────────── ゲーム ─────────────
  // o = {canvas, world, pol: [A, B]（人の側は null）, human: 0 か null, view: 'fp' | 'tv', seed, rate, threads, hide, waitTime, predictor, names: [A, B], hooks, stopAfter}
  C.Game = function (o) {
    this.cv = o.canvas; this.ctx = this.cv.getContext('2d');
    this.cam = new Cam(this.cv.width, this.cv.height);
    this.hooks = o.hooks || {};
    this.rallyId = o.rallyId || 1;
    this.aim = { lane: 1, power: 1 };
    this.muted = true; this.running = false; this.last = 0;
    this.config(o);
  };
  C.Game.prototype.config = function (o) {
    this.w = o.world; this.pol = [o.pol[0] ? M.asPolicy(o.pol[0]) : null, o.pol[1] ? M.asPolicy(o.pol[1]) : null];
    this.human = o.human === 0 ? 0 : null; this.view = o.view || (this.human === 0 ? 'fp' : 'tv');
    this.rnd = o.rnd || M.mulberry(o.seed != null ? o.seed : (Math.random() * 4294967296) >>> 0);
    this.rate = o.rate || 1; this.hide = !!o.hide; this.waitTime = o.waitTime || (M.MODEL && M.MODEL.wait) || 2.5;
    this.predictor = o.predictor ? M.asPolicy(o.predictor) : null;
    this.names = o.names || ['A', 'B']; this.look = o.look || {};
    this.score = [0, 0]; this.draws = 0; this.rallies = 0; this.lastWinner = o.firstServer != null ? o.firstServer : 1; this.serveTurn = 0;
    this.stopAfter = o.stopAfter || 0; this.uiKey = null;
    const hooks = this.hooks, self = this, userRally = hooks.onRallyUser || hooks.onRally;
    hooks.onRallyUser = userRally;
    hooks.onRally = function (res, th) { self.rallies += 1; if (userRally) userRally(res, th); };
    this.th = [];
    for (let i = 0; i < (o.threads || 1); i++) this.th.push(new Thread(this, i, i * 1.1));
    this.camPos = null;
  };
  // 次のサーブ：人と対戦するときは，前のラリーを取った側．AI どうしは交代（Python の play() と同じ）
  C.Game.prototype.nextServer = function () {
    if (this.human === null) { const s = this.serveTurn % 2; this.serveTurn += 1; return s; }
    return this.lastWinner >= 0 ? this.lastWinner : 0;
  };
  C.Game.prototype.focus = function () {                      // 人が次に打つラリー
    if (this.human === null) return this.th[0];
    let best = null, bt = 1e9;
    for (const t of this.th) {
      let v = 1e8;
      if (t.phase === 'ready' && t.h === this.human && !t.buf) v = t.n === 0 ? 50 : (t.left === null ? 0 : t.left);
      else if (t.phase === 'flight' && t.fl.side !== this.human && t.fl.reached && !t.buf) v = 2.6 + (t.fl.T - t.t);
      if (v < bt) { bt = v; best = t; }
    }
    return best || this.th[0];
  };
  // 人が打つ（lane 0〜2，power 0〜2）．受ける前に押したときは，とどいた瞬間に打つ
  C.Game.prototype.click = function (lane, power, how) {
    if (this.human === null) return false;
    const t = this.focus(), a = lane + 3 * power;
    if (t.phase === 'ready' && t.h === this.human) { t.hit(a, how); return true; }
    if (t.phase === 'flight' && t.fl.side !== this.human && t.fl.reached) { t.buf = { a: a, how: how }; return true; }
    return false;
  };
  C.Game.prototype.sound = function (pw) {
    if (this.muted) return;
    try {
      const AC = root.AudioContext || root.webkitAudioContext; if (!AC) return;
      this.ac = this.ac || new AC();
      const o = this.ac.createOscillator(), g = this.ac.createGain(), t = this.ac.currentTime;
      o.type = 'triangle'; o.frequency.setValueAtTime([520, 380, 760][pw], t); o.frequency.exponentialRampToValueAtTime([260, 240, 300][pw], t + 0.09);
      g.gain.setValueAtTime([0.10, 0.14, 0.22][pw], t); g.gain.exponentialRampToValueAtTime(0.001, t + 0.12);
      o.connect(g); g.connect(this.ac.destination); o.start(t); o.stop(t + 0.13);
    } catch (e) { /* 音が出せなくても，そのまま */ }
  };
  C.Game.prototype.step = function (dtWall) {
    const d = Math.min(0.05, dtWall), dt = d * this.rate;
    for (const t of this.th) t.step(dt);
    this.camStep(d);
  };
  // カメラ．1 人称：人の少し後ろ，少し上から．人といっしょに動く．上は向かない（画面がかべばかりにならないように）．
  // シャトルが低くて近いときだけ，下を向く．シャトルが自分より後ろに落ちるときは，カメラも下がる
  const FP = { back: 2.4, z: 3.3, f: 0.96, pitch: 0.33, down: 0.64, low: -0.40, behind: 3.0 };
  C.Game.prototype.camStep = function (d) {
    const cam = this.cam, w = this.w;
    if (this.view !== 'fp') { cam.x = 0; cam.y = -(w.L + 8.5); cam.z = 6.4; cam.pitch = 0.40; cam.f = cam.h * 1.72; return; }
    const f = this.focus(), s = f.sh, tx = f.dx[0], k = 1 - Math.exp(-d * 14);
    let ty = -f.dy[0] - FP.back;
    if (s && s[1] < 0 && f.phase !== 'ready') ty = Math.min(ty, s[1] - FP.behind);
    if (!this.camPos) this.camPos = [tx, ty];
    this.camPos[0] += (tx - this.camPos[0]) * k; this.camPos[1] += (ty - this.camPos[1]) * k;
    cam.x = this.camPos[0] * 0.92; cam.y = this.camPos[1]; cam.z = FP.z; cam.f = cam.h * FP.f;
    let want = FP.pitch;
    if (s) {
      const el = Math.atan2(s[2] - cam.z, Math.max(1.0, s[1] - cam.y));
      want = Math.min(FP.down, Math.max(FP.pitch, FP.low - el));
    }
    this.pitch = this.pitch == null ? want : this.pitch + (want - this.pitch) * (1 - Math.exp(-d * 9));
    cam.pitch = this.pitch;
  };
  C.Game.prototype.draw = function () {
    const ctx = this.ctx, cam = this.cam, w = this.w, f = this.focus();
    if (this.pitch == null || this.view !== 'fp') this.camStep(0);
    // 字の大きさは，画面の上での px で決める（キャンバスが小さく表示されても，15 px より小さくならないように）
    const sc = this.cv.width / Math.max(1, this.cv.clientWidth || this.cv.width);
    const font = 'Inter, "Hiragino Sans", "Noto Sans JP", "Yu Gothic UI", Meiryo, sans-serif';
    const fp = this.view === 'fp', top = fp ? 22 * sc : 0, tag = 16 * sc;
    drawCourt(ctx, cam, w);
    const fh = this.human === 0 ? f : null;
    const mine = !!(fh && fh.phase === 'ready' && fh.h === 0), coming = !!(fh && fh.phase === 'flight' && fh.fl.side === 1 && fh.fl.reached);
    const can = !!(fh && !fh.buf && (mine || coming));
    if (can) drawAim(ctx, cam, w, 0, this.aim.lane, this.aim.power, this.aim.power === 2);
    else if (fh && fh.buf) drawAim(ctx, cam, w, 0, fh.buf.a % 3, ((fh.buf.a / 3) | 0) % 3, false);
    for (const t of this.th) if (t.mark && t.phase === 'over') drawMark(ctx, cam, t.mark);
    // 上に出す知らせ（結果／自分の番）の場所を，先に決める．名前の札とシャトルが，その下にかくれないように
    const notes = [], avoid = [];
    this.th.forEach((t, i) => {
      if (t.phase !== 'over' || !t.msg) return;
      const fs = 30 * sc;
      ctx.font = '700 ' + fs + 'px ' + font;
      const text = (t.msg.good === null && t.winner >= 0 ? this.names[t.winner] + ' の' : '') + t.msg.text;
      const y = (fp ? fs * 1.15 : cam.h * 0.10) + fs * 1.9 * i, tw = ctx.measureText(text).width;
      notes.push({ t: t, text: text, fs: fs, y: y, tw: tw });
      avoid.push([cam.w / 2 - tw / 2 - fs * 0.5, y - fs * 0.8, cam.w / 2 + tw / 2 + fs * 0.5, y + fs * 0.8]);
    });
    const oppServe = !!(fh && fh.phase === 'ready' && fh.h === 1 && fh.n === 0);
    let ban = null;
    if (fh && (mine || fh.buf || oppServe)) {
      const fs = 20 * sc, y = fs * 1.1;
      let text, k = null;
      if (fh.buf) text = '打ち方を決めた（シャトルがとどいたら打つ）';
      else if (oppServe) text = '相手のサーブ';
      else if (fh.n === 0) text = 'あなたのサーブ：クリックで打つ';
      else { const left = Math.max(0, fh.left === null ? this.waitTime : fh.left); k = left / this.waitTime; text = 'いま打てる！ あと ' + left.toFixed(1) + ' 秒'; }
      ctx.font = '700 ' + fs + 'px ' + font;
      const tw = Math.max(ctx.measureText(text).width, k === null ? 0 : 220 * sc), bh = fs * 1.7 + (k === null ? 0 : fs * 0.6);
      ban = { text: text, k: k, fs: fs, y: y, tw: tw, bh: bh };
      avoid.push([cam.w / 2 - tw / 2 - fs * 0.6, y - fs * 0.85, cam.w / 2 + tw / 2 + fs * 0.6, y - fs * 0.85 + bh]);
    }
    // 奥の選手 → ネット → 手前の選手とシャトル（奥行きの順）．選手の上に，名前の札を出す
    const lk = this.look;
    this.th.forEach((t, i) => { const p = toWorld(1, t.dx[1], t.dy[1]); drawPlayer(ctx, cam, p[0], p[1], { color: COL.b, ink: '#C5221F', swing: t.swing[1], long: lk.longB, big: lk.bigB, face: -1, name: i ? null : this.names[1], fs: tag, avoid: avoid }); });      // 名前の札は 1 つだけ（シャトル 2 こ のとき，重ならないように）
    const far = [], near = [];
    for (const t of this.th) {
      if (!t.sh) continue;
      let hidden = false;
      if (this.hide && t.phase === 'flight') { const u = t.t / t.fl.T; hidden = u > 0.22 && u < 0.72; }
      const s = { X: t.sh[0], Y: t.sh[1], Z: t.sh[2], hidden: hidden, trail: hidden ? null : t.trail };
      (s.Y > 0 ? far : near).push(s);
    }
    for (const s of far) drawShuttle(ctx, cam, s, top, avoid);
    drawNet(ctx, cam, w);
    if (!fp) this.th.forEach((t, i) => { const p = toWorld(0, t.dx[0], t.dy[0]); drawPlayer(ctx, cam, p[0], p[1], { color: COL.a, ink: '#1967D2', swing: t.swing[0], long: lk.longA, big: lk.bigA, face: 1, name: i ? null : this.names[0], fs: tag, avoid: avoid }); });
    for (const s of near) drawShuttle(ctx, cam, s, top, avoid);
    if (fp) drawMyRacket(ctx, cam, f.swing[0], lk.bigA);
    // 受けた球を打てる間：シャトルのまわりの輪が，残り時間といっしょにちぢむ（少なくなると赤）
    for (const t of this.th) {
      if (t.phase === 'ready' && this.human !== null && t.h === this.human && t.n > 0 && t.left !== null && t.sh) {
        const p = cam.pt(t.sh[0], t.sh[1], t.sh[2]);
        if (p) { const k = Math.max(0, t.left / this.waitTime), r = (14 + 34 * k) * sc; ell(ctx, p[0], Math.max(top, p[1]), r, r, null, k < 0.35 ? '#D93025' : COL.cork, 4 * sc); }
      }
    }
    // 結果の文字（だれの点か）
    for (const n of notes) {
      const t = n.t, fs = n.fs;
      ctx.font = '700 ' + fs + 'px ' + font; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      ctx.fillStyle = 'rgba(255,255,255,0.93)'; ctx.fillRect(cam.w / 2 - n.tw / 2 - fs * 0.5, n.y - fs * 0.8, n.tw + fs, fs * 1.6);
      ctx.fillStyle = t.msg.good === null ? (t.winner === 0 ? '#1967D2' : t.winner === 1 ? '#C5221F' : COL.ink) : t.msg.good ? '#188038' : '#C5221F';
      ctx.fillText(n.text, cam.w / 2, n.y + 2);
    }
    // 自分の番の知らせ：サーブ／いま打てる（残り時間）／先に決めた
    if (ban) {
      const fs = ban.fs, y = ban.y, k = ban.k;
      ctx.font = '700 ' + fs + 'px ' + font; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      ctx.fillStyle = k !== null ? 'rgba(255,236,160,0.96)' : 'rgba(255,255,255,0.93)'; ctx.fillRect(cam.w / 2 - ban.tw / 2 - fs * 0.6, y - fs * 0.85, ban.tw + fs * 1.2, ban.bh);
      ctx.fillStyle = COL.ink; ctx.fillText(ban.text, cam.w / 2, y + 1);
      if (k !== null) {                                         // 残り時間の棒
        const bw = 220 * sc, bx = cam.w / 2 - bw / 2, by = y + fs * 0.85;
        ctx.fillStyle = '#FFFFFF'; ctx.fillRect(bx, by, bw, fs * 0.4);
        ctx.fillStyle = k < 0.35 ? '#D93025' : '#188038'; ctx.fillRect(bx, by, bw * k, fs * 0.4);
        ctx.strokeStyle = COL.ink; ctx.lineWidth = Math.max(1, sc); ctx.strokeRect(bx, by, bw, fs * 0.4);
      }
    }
    // コートの下の「← 左｜中｜右 →」の帯（HTML）に，いまのねらいを知らせる
    if (this.hooks.onUi) {
      const on = fh && fh.buf ? 2 : can ? 1 : 0, lane = fh && fh.buf ? fh.buf.a % 3 : this.aim.lane, power = fh && fh.buf ? ((fh.buf.a / 3) | 0) % 3 : this.aim.power;
      const key = on + ':' + lane + ':' + power;
      if (key !== this.uiKey) { this.uiKey = key; this.hooks.onUi(on, lane, power); }
    }
  };
  C.Game.prototype.start = function () {
    if (this.running) return;
    this.running = true; this.last = performance.now();
    if (root.IntersectionObserver && !this.io) {              // 画面の外にあるコートは，止めておく（見ていない間に時間切れにならないように．軽くもなる）
      this.io = new root.IntersectionObserver(es => { this.shown = es[es.length - 1].isIntersecting; });
      this.io.observe(this.cv);
    }
    const loop = (now) => {
      if (!this.running) return;
      if (!this.cv.isConnected) { this.running = false; if (this.io) this.io.disconnect(); return; }
      const dt = (now - this.last) / 1000; this.last = now;
      if (this.shown !== false) {
        if (!document.hidden && !this.paused) this.step(dt);
        this.draw();
      }
      root.requestAnimationFrame(loop);
    };
    root.requestAnimationFrame(loop);
  };
  C.Game.prototype.stop = function () { this.running = false; };
  // テスト用：時間を手で進める（秒）
  C.Game.prototype.advance = function (sec, dt) { dt = dt || 1 / 60; for (let t = 0; t < sec; t += dt) this.step(dt); this.draw(); };
})(typeof window !== 'undefined' ? window : globalThis);
