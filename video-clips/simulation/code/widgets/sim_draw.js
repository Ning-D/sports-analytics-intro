// L5 の画面の「絵」をかくコード（three.js などは使わず，自分で投影して 2D のキャンバスにかく）．
// カメラは 3 種類：ortho = 真上から，persp = 遠近法（テレビのカメラ，選手の目），pano = まわり 360° を 1 枚の帯にしたもの．
// 座標：メートル．+x が攻めるゴール，+y が左，+z が上（sim_core.js と同じ）．
(function (root) {
  'use strict';
  const L5 = root.L5 = root.L5 || {};
  const Sim = root.L5Sim, C = Sim.C;
  const COL = {
    sky: '#DCE8F2', stand: '#B9C4CE', grass: '#4E9F5B', grass2: '#58AA65', line: '#FFFFFF', board: '#E9EEF2', boardTop: '#8A97A3',
    mine: '#1A56DB', mineDark: '#123C99', opp: '#FFFFFF', oppLine: '#202124', keeper: '#F4B400', skin: '#F1C9A5', shorts: '#202124', ball: '#FFFFFF',
    good: '#1B7F4B', bad: '#B3261E', ink: '#202124',
  };
  const FONT = "Inter,'Hiragino Sans','Hiragino Kaku Gothic ProN','Noto Sans JP','Yu Gothic UI','Yu Gothic',Meiryo,system-ui,sans-serif";
  const NEAR = 0.35;
  const T = { s: 1 };                              // 絵の中の字の倍率（画面がせまくて絵が小さく表示されるとき，字を大きくかく．sim_ui.js が決める）

  // ───────── カメラ ─────────
  function ortho(W, H, box) {                      // box = {x0, x1, ymax}：ゴールが上，+y（左）が画面の左
    const k = Math.min(W / (2 * box.ymax), H / (box.x1 - box.x0));
    const top = (H - (box.x1 - box.x0) * k) / 2;
    const cam = { kind: 'ortho', W: W, H: H, k: k };
    cam.pt = function (x, y) { return [W / 2 - y * k, top + (box.x1 - x) * k, k, 1]; };
    cam.inv = function (sx, sy) { return [box.x1 - (sy - top) / k, (W / 2 - sx) / k]; };       // 画面の点 → ピッチの場所
    cam.path = function (ctx, pts, closed) {
      for (let i = 0; i < pts.length; i++) { const s = cam.pt(pts[i][0], pts[i][1]); if (i) ctx.lineTo(s[0], s[1]); else ctx.moveTo(s[0], s[1]); }
      if (closed) ctx.closePath();
      return true;
    };
    return cam;
  }

  function persp(W, H, pos, yaw, pitch, fov) {     // fov = 横の視野（度）
    const f = (W / 2) / Math.tan(fov * Math.PI / 360);
    const cy = Math.cos(yaw), sy = Math.sin(yaw), cp = Math.cos(pitch), sp = Math.sin(pitch);
    const F = [cp * cy, cp * sy, sp], Lf = [-sy, cy, 0], U = [-sp * cy, -sp * sy, cp];
    const toCam = function (p) {
      const a = p[0] - pos[0], b = p[1] - pos[1], c = (p[2] || 0) - pos[2];
      return [a * Lf[0] + b * Lf[1], a * U[0] + b * U[1] + c * U[2], a * F[0] + b * F[1] + c * F[2]];
    };
    const proj = function (c) { return [W / 2 - f * c[0] / c[2], H / 2 - f * c[1] / c[2]]; };
    const cut = function (a, b) { const t = (NEAR - a[2]) / (b[2] - a[2]); return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, NEAR]; };
    const cam = { kind: 'persp', W: W, H: H, pos: pos, yaw: yaw, horizon: H / 2 + f * Math.tan(pitch) };
    cam.pt = function (x, y, z) { const c = toCam([x, y, z || 0]); if (c[2] < NEAR) return null; const s = proj(c); return [s[0], s[1], f / c[2], c[2]]; };
    cam.path = function (ctx, pts, closed) {
      const cs = pts.map(toCam);
      if (closed) {
        const q = [];
        for (let i = 0; i < cs.length; i++) {
          const a = cs[i], b = cs[(i + 1) % cs.length];
          if (a[2] >= NEAR) q.push(a);
          if ((a[2] >= NEAR) !== (b[2] >= NEAR)) q.push(cut(a, b));
        }
        if (q.length < 3) return false;
        for (let i = 0; i < q.length; i++) { const s = proj(q[i]); if (i) ctx.lineTo(s[0], s[1]); else ctx.moveTo(s[0], s[1]); }
        ctx.closePath();
        return true;
      }
      let pen = false, any = false;
      for (let i = 0; i + 1 < cs.length; i++) {
        let a = cs[i], b = cs[i + 1];
        if (a[2] < NEAR && b[2] < NEAR) { pen = false; continue; }
        if (a[2] < NEAR) { a = cut(a, b); pen = false; }
        const end = b[2] >= NEAR;
        if (!end) b = cut(a, b);
        const sa = proj(a), sb = proj(b);
        if (!pen) ctx.moveTo(sa[0], sa[1]);
        ctx.lineTo(sb[0], sb[1]);
        pen = end; any = true;
      }
      return any;
    };
    return cam;
  }
  function lookAt(W, H, pos, target, fov) {
    const dx = target[0] - pos[0], dy = target[1] - pos[1], dz = (target[2] || 0) - pos[2];
    return persp(W, H, pos, Math.atan2(dy, dx), Math.atan2(dz, Math.sqrt(dx * dx + dy * dy)), fov);
  }

  function pano(W, H, pos, yaw) {                  // 360°：画面のまん中が正面，左はしと右はしが真うしろ
    const fy = 1.5 * W / (2 * Math.PI);
    const hz = H * 0.42;
    const cam = { kind: 'pano', W: W, H: H, pos: pos, yaw: yaw, horizon: hz };
    const raw = function (x, y, z) {
      let a = Math.atan2(y - pos[1], x - pos[0]) - yaw;
      while (a > Math.PI) a -= 2 * Math.PI;
      while (a < -Math.PI) a += 2 * Math.PI;
      const r = Math.max(0.3, Math.sqrt((x - pos[0]) * (x - pos[0]) + (y - pos[1]) * (y - pos[1])));
      return [W / 2 - a / Math.PI * (W / 2), hz - ((z || 0) - pos[2]) / r * fy, fy / r, r];
    };
    cam.pt = raw;
    cam.path = function (ctx, pts, closed) {
      const dense = [];
      const n = pts.length - (closed ? 0 : 1);
      for (let i = 0; i < n; i++) {
        const a = pts[i], b = pts[(i + 1) % pts.length];
        const len = Math.sqrt((b[0] - a[0]) * (b[0] - a[0]) + (b[1] - a[1]) * (b[1] - a[1]) + ((b[2] || 0) - (a[2] || 0)) * ((b[2] || 0) - (a[2] || 0)));
        const k = Math.max(1, Math.ceil(len / 1.0));
        for (let j = 0; j < k; j++) dense.push([a[0] + (b[0] - a[0]) * j / k, a[1] + (b[1] - a[1]) * j / k, (a[2] || 0) + ((b[2] || 0) - (a[2] || 0)) * j / k]);
      }
      if (!closed) dense.push(pts[pts.length - 1]);
      const s = [];
      let lo = Infinity, hi = -Infinity;
      for (let i = 0; i < dense.length; i++) {
        const q = raw(dense[i][0], dense[i][1], dense[i][2]);
        if (i) { while (q[0] - s[i - 1][0] > W / 2) q[0] -= W; while (q[0] - s[i - 1][0] < -W / 2) q[0] += W; }
        s.push(q); lo = Math.min(lo, q[0]); hi = Math.max(hi, q[0]);
      }
      if (closed && Math.abs(s[0][0] - (function () { const q = raw(dense[0][0], dense[0][1], dense[0][2]); let x = q[0]; const p = s[s.length - 1][0]; while (x - p > W / 2) x -= W; while (x - p < -W / 2) x += W; return x; })()) > 1) return false;      // 見る人をかこむ形は，かかない
      const shifts = [0];
      if (lo < 0) shifts.push(W);
      if (hi > W) shifts.push(-W);
      for (let k = 0; k < shifts.length; k++) {
        for (let i = 0; i < s.length; i++) { if (i) ctx.lineTo(s[i][0] + shifts[k], s[i][1]); else ctx.moveTo(s[i][0] + shifts[k], s[i][1]); }
        if (closed) ctx.closePath();
      }
      return true;
    };
    return cam;
  }

  // ───────── ピッチ ─────────
  const HL = C.HALF_L, HW = C.HALF_W;
  function circlePts(cx, cy, r, a0, a1, n) { const out = []; for (let i = 0; i <= n; i++) { const a = a0 + (a1 - a0) * i / n; out.push([cx + r * Math.cos(a), cy + r * Math.sin(a), 0]); } return out; }
  const ARC = Math.acos((HL - 16.5 - (HL - 11)) / -9.15);           // ペナルティアークの角度
  const LINES = [
    [[-HL, -HW, 0], [HL, -HW, 0], [HL, HW, 0], [-HL, HW, 0], [-HL, -HW, 0]],
    [[0, -HW, 0], [0, HW, 0]],
    circlePts(0, 0, 9.15, 0, 2 * Math.PI, 48),
    [[HL, -20.16, 0], [HL - 16.5, -20.16, 0], [HL - 16.5, 20.16, 0], [HL, 20.16, 0]],
    [[HL, -9.16, 0], [HL - 5.5, -9.16, 0], [HL - 5.5, 9.16, 0], [HL, 9.16, 0]],
    circlePts(HL - 11, 0, 9.15, Math.PI - ARC, Math.PI + ARC, 16),
  ];

  function pitch(ctx, cam) {
    const W = cam.W, H = cam.H;
    if (cam.kind === 'ortho') {
      ctx.fillStyle = '#3F8A4C'; ctx.fillRect(0, 0, W, H);
    } else {
      const hz = Math.max(0, Math.min(H, cam.horizon));
      ctx.fillStyle = COL.sky; ctx.fillRect(0, 0, W, hz);
      ctx.fillStyle = COL.stand; ctx.fillRect(0, Math.max(0, hz - H * 0.07), W, Math.min(hz, H * 0.07));
      ctx.fillStyle = '#3F8A4C'; ctx.fillRect(0, hz, W, H - hz);
    }
    // しばふのしま（5.5 m ごと）
    for (let i = -10; i < 10; i++) {
      const xa = i * 5.25, xb = xa + 5.25;
      ctx.fillStyle = (i & 1) ? COL.grass : COL.grass2;
      ctx.beginPath();
      let any = false;
      for (let j = 0; j < 8; j++) {
        const ya = -HW + j * 8.5, yb = ya + 8.5;
        if (cam.kind === 'pano' && cam.pos[0] >= xa && cam.pos[0] <= xb && cam.pos[1] >= ya && cam.pos[1] <= yb) {      // 自分が立っているマスは，4 つに分けてかく
          const mx = cam.pos[0], my = cam.pos[1];
          [[xa, ya, mx, my], [mx, ya, xb, my], [xa, my, mx, yb], [mx, my, xb, yb]].forEach(function (q) {
            if (Math.abs(q[2] - q[0]) < 0.05 || Math.abs(q[3] - q[1]) < 0.05) return;
            any = cam.path(ctx, [[q[0], q[1], 0], [q[2], q[1], 0], [q[2], q[3], 0], [q[0], q[3], 0]], true) || any;
          });
          continue;
        }
        any = cam.path(ctx, [[xa, ya, 0], [xb, ya, 0], [xb, yb, 0], [xa, yb, 0]], true) || any;
      }
      if (any) ctx.fill();
    }
    // 白い線
    ctx.strokeStyle = COL.line; ctx.lineWidth = cam.kind === 'ortho' ? 3 : 2.5; ctx.lineJoin = 'round'; ctx.lineCap = 'round';
    for (let i = 0; i < LINES.length; i++) { ctx.beginPath(); if (cam.path(ctx, LINES[i], false)) ctx.stroke(); }
    // かんばん（ゴールのうしろと，両がわ）：向きの手がかり
    if (cam.kind !== 'ortho') {
      const boards = [];
      for (let j = 0; j < 9; j++) boards.push([[HL + 4, -38.25 + j * 8.5], [HL + 4, -38.25 + (j + 1) * 8.5]]);
      for (let i = -5; i < 7; i++) { boards.push([[i * 8.75 - 3, HW + 4], [(i + 1) * 8.75 - 3, HW + 4]]); if (!(cam.kind === 'persp' && cam.pos[1] < -HW - 4)) boards.push([[i * 8.75 - 3, -HW - 4], [(i + 1) * 8.75 - 3, -HW - 4]]); }
      for (let i = 0; i < boards.length; i++) {
        const a = boards[i][0], b = boards[i][1];
        ctx.fillStyle = COL.board; ctx.beginPath();
        if (cam.path(ctx, [[a[0], a[1], 0], [b[0], b[1], 0], [b[0], b[1], 1.0], [a[0], a[1], 1.0]], true)) { ctx.fill(); ctx.strokeStyle = COL.boardTop; ctx.lineWidth = 1.5; ctx.stroke(); }
      }
    }
  }

  function goal(ctx, cam) {
    const x = HL, p = C.POST, h = C.GOAL_H, back = 1.8;
    if (cam.kind === 'ortho') {
      const a = cam.pt(x + back, p), b = cam.pt(x, -p);
      ctx.fillStyle = 'rgba(255,255,255,0.45)'; ctx.fillRect(a[0], a[1], b[0] - a[0], b[1] - a[1]);
      ctx.strokeStyle = '#fff'; ctx.lineWidth = 4; ctx.strokeRect(a[0], a[1], b[0] - a[0], b[1] - a[1]);
      return;
    }
    ctx.fillStyle = 'rgba(255,255,255,0.28)';
    [[[x, -p, 0], [x, p, 0], [x, p, h], [x, -p, h]], [[x, -p, h], [x, p, h], [x + back, p, 0], [x + back, -p, 0]]].forEach(function (q) { ctx.beginPath(); if (cam.path(ctx, q, true)) ctx.fill(); });
    ctx.strokeStyle = 'rgba(255,255,255,0.55)'; ctx.lineWidth = 1;
    for (let i = 1; i < 8; i++) { const y = -p + 2 * p * i / 8; ctx.beginPath(); if (cam.path(ctx, [[x, y, 0], [x, y, h], [x + back, y, 0]], false)) ctx.stroke(); }
    for (let i = 1; i < 3; i++) { ctx.beginPath(); if (cam.path(ctx, [[x, -p, h * i / 3], [x, p, h * i / 3]], false)) ctx.stroke(); }
    const s0 = cam.pt(x, 0, 0);
    ctx.strokeStyle = '#fff'; ctx.lineWidth = Math.max(3, s0 ? 0.14 * s0[2] : 3);
    ctx.beginPath();
    if (cam.path(ctx, [[x, -p, 0], [x, -p, h], [x, p, h], [x, p, 0]], false)) ctx.stroke();
  }

  // ───────── 選手とボール ─────────
  function rr(ctx, x, y, w, h, r) {
    ctx.beginPath(); ctx.moveTo(x + r, y); ctx.lineTo(x + w - r, y); ctx.quadraticCurveTo(x + w, y, x + w, y + r); ctx.lineTo(x + w, y + h - r);
    ctx.quadraticCurveTo(x + w, y + h, x + w - r, y + h); ctx.lineTo(x + r, y + h); ctx.quadraticCurveTo(x, y + h, x, y + h - r); ctx.lineTo(x, y + r); ctx.quadraticCurveTo(x, y, x + r, y); ctx.closePath();
  }
  function tag(ctx, x, y, text, bg, fg, size, edge) {             // 字の札（まん中が x，下が y）
    size = size * T.s;
    ctx.font = '700 ' + size + 'px ' + FONT;
    const w = ctx.measureText(text).width + size * 0.7, h = size * 1.35;
    rr(ctx, x - w / 2, y - h, w, h, 5); ctx.fillStyle = bg; ctx.fill();
    if (edge) { ctx.strokeStyle = edge; ctx.lineWidth = 2; ctx.stroke(); }
    ctx.fillStyle = fg; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillText(text, x, y - h / 2 + size * 0.04);
    return { w: w, h: h };
  }
  const STYLE = {
    me: { shirt: COL.mine, line: COL.mineDark }, mate: { shirt: COL.mine, line: COL.mineDark },
    opp: { shirt: COL.opp, line: COL.oppLine }, keeper: { shirt: COL.keeper, line: '#7A5A00' },
  };

  function figureAt(ctx, x, y, h, e) {
    const st = STYLE[e.kind];
    ctx.globalAlpha = e.faded ? 0.45 : 1;
    ctx.fillStyle = 'rgba(0,0,0,0.22)'; ctx.beginPath(); ctx.ellipse(x, y, h * 0.2, h * 0.055, 0, 0, 2 * Math.PI); ctx.fill();
    ctx.fillStyle = COL.skin; ctx.fillRect(x - h * 0.1, y - h * 0.46, h * 0.085, h * 0.46); ctx.fillRect(x + h * 0.015, y - h * 0.46, h * 0.085, h * 0.46);
    ctx.fillStyle = e.kind === 'opp' ? '#3C4043' : e.kind === 'keeper' ? '#202124' : COL.mineDark; ctx.fillRect(x - h * 0.125, y - h * 0.54, h * 0.25, h * 0.15);
    rr(ctx, x - h * 0.145, y - h * 0.85, h * 0.29, h * 0.34, h * 0.04); ctx.fillStyle = st.shirt; ctx.fill();
    ctx.strokeStyle = st.line; ctx.lineWidth = Math.max(1, h * 0.012); ctx.stroke();
    ctx.fillStyle = COL.skin; ctx.beginPath(); ctx.arc(x, y - h * 0.92, h * 0.075, 0, 2 * Math.PI); ctx.fill();
    ctx.strokeStyle = 'rgba(0,0,0,0.35)'; ctx.lineWidth = 1; ctx.stroke();
    ctx.globalAlpha = 1;
    if (e.ring) { ctx.strokeStyle = '#FFD23F'; ctx.lineWidth = Math.max(2.5, h * 0.03); ctx.beginPath(); ctx.ellipse(x, y, h * 0.3, h * 0.09, 0, 0, 2 * Math.PI); ctx.stroke(); }
    if (e.label) {
      const size = Math.max(26, Math.min(44, h * 0.5));
      if (e.kind === 'me') tag(ctx, x, y - h * 1.06, e.label, '#FFFFFF', COL.ink, Math.max(22, Math.min(30, h * 0.4)), COL.ink);
      else tag(ctx, x, y - h * 1.06, e.label, COL.mine, '#FFFFFF', size, '#FFFFFF');
    }
  }
  function figure(ctx, cam, e) {
    const a = cam.pt(e.p[0], e.p[1], 0), b = cam.pt(e.p[0], e.p[1], 1.8);
    if (!a || !b) return;
    const h = a[1] - b[1];
    if (h < 1.5) return;
    figureAt(ctx, a[0], a[1], h, e);
    if (cam.kind === 'pano') { if (a[0] < 80) figureAt(ctx, a[0] + cam.W, a[1], h, e); if (a[0] > cam.W - 80) figureAt(ctx, a[0] - cam.W, a[1], h, e); }
  }
  function discR(cam) { return Math.max(13, (cam.rm || 1.15) * cam.k) * Math.min(1.35, T.s); }      // 真上から見た選手の丸の半径（絵の座標）．cam.rm = 半径（m）
  // 「あなた」の札の場所（まん中と大きさ）．at = 'down'（ふつう：丸の下）| 'up' | 'left' | 'right'
  function meLabelBox(ctx, cam, p, text, at) {
    const s = cam.pt(p[0], p[1]), r = discR(cam), size = 22 * T.s;
    ctx.font = '700 ' + size + 'px ' + FONT;
    const w = ctx.measureText(text).width + size * 0.7, h = size * 1.35;
    const cx = at === 'left' ? s[0] - r - 10 - w / 2 : at === 'right' ? s[0] + r + 10 + w / 2 : s[0];
    const cy = at === 'up' ? s[1] - r - 10 - h / 2 : at === 'left' || at === 'right' ? s[1] : s[1] + r + 8 + h / 2;
    return { cx: cx, cy: cy, w: w, h: h };
  }
  function disc(ctx, cam, e) {                      // 真上から見た選手
    const s = cam.pt(e.p[0], e.p[1]), st = STYLE[e.kind], r = discR(cam);
    ctx.globalAlpha = e.faded ? 0.5 : 1;
    if (e.ring) { ctx.strokeStyle = '#FFD23F'; ctx.lineWidth = 4; ctx.beginPath(); ctx.arc(s[0], s[1], r + 6, 0, 2 * Math.PI); ctx.stroke(); }
    ctx.fillStyle = st.shirt; ctx.beginPath(); ctx.arc(s[0], s[1], r, 0, 2 * Math.PI); ctx.fill();
    ctx.strokeStyle = st.line; ctx.lineWidth = 2.5; ctx.stroke();
    if (e.faded) { ctx.setLineDash([5, 4]); ctx.strokeStyle = COL.ink; ctx.stroke(); ctx.setLineDash([]); }
    ctx.globalAlpha = 1;
    if (e.label && e.kind !== 'me') { ctx.fillStyle = '#fff'; ctx.font = '700 ' + Math.round(r * 1.25) + 'px ' + FONT; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillText(e.label, s[0], s[1] + r * 0.06); }
    if (e.label && e.kind === 'me') { const b = meLabelBox(ctx, cam, e.p, e.label, e.labelAt || 'down'); tag(ctx, b.cx, b.cy + b.h / 2, e.label, '#FFFFFF', COL.ink, 22, COL.ink); }
  }
  function ball(ctx, cam, b) {
    const s = cam.pt(b[0], b[1], (b[2] || 0) + 0.11);
    if (!s) return;
    const r = cam.kind === 'ortho' ? Math.max(6, 0.4 * cam.k) : Math.max(3.5, 0.16 * s[2]);
    const put = function (x) {
      if (cam.kind !== 'ortho') { const g = cam.pt(b[0], b[1], 0); if (g) { ctx.fillStyle = 'rgba(0,0,0,0.25)'; ctx.beginPath(); ctx.ellipse(x - s[0] + g[0], g[1], r * 1.1, r * 0.4, 0, 0, 2 * Math.PI); ctx.fill(); } }
      ctx.fillStyle = COL.ball; ctx.beginPath(); ctx.arc(x, s[1], r, 0, 2 * Math.PI); ctx.fill();
      ctx.strokeStyle = COL.ink; ctx.lineWidth = Math.max(1.5, r * 0.22); ctx.stroke();
    };
    put(s[0]);
    if (cam.kind === 'pano') { if (s[0] < 40) put(s[0] + cam.W); if (s[0] > cam.W - 40) put(s[0] - cam.W); }
  }

  // 場面を 1 枚かく．ents = [{p: [x, y], kind: 'me' | 'mate' | 'opp' | 'keeper', label, ring, faded, hide}]，b = ボール [x, y, z]
  function scene(ctx, cam, ents, b, under) {
    pitch(ctx, cam);
    if (under) under(ctx, cam);
    goal(ctx, cam);
    const list = ents.filter(function (e) { return !e.hide; });
    if (cam.kind === 'ortho') {
      list.forEach(function (e) { disc(ctx, cam, e); });
      if (b) {                                      // 選手の丸の下にかくれないように，足もとのボールは，丸のふちにかく
        let q = b;
        list.forEach(function (e) {
          const dx = b[0] - e.p[0], dy = b[1] - e.p[1], d = Math.sqrt(dx * dx + dy * dy), edge = discR(cam) / cam.k + 0.35;
          if (d < edge) q = d < 1e-6 ? [e.p[0] + edge, e.p[1], 0] : [e.p[0] + dx / d * edge, e.p[1] + dy / d * edge, 0];
        });
        ball(ctx, cam, q);
      }
      return;
    }
    const items = list.map(function (e) { const s = cam.pt(e.p[0], e.p[1], 0); return { e: e, d: s ? s[3] : -1 }; }).filter(function (q) { return q.d > 0; });
    if (b) { const s = cam.pt(b[0], b[1], b[2] || 0); if (s) items.push({ b: b, d: s[3] - 0.01 }); }
    items.sort(function (p, q) { return q.d - p.d; });
    items.forEach(function (q) { if (q.b) ball(ctx, cam, q.b); else figure(ctx, cam, q.e); });
  }

  // ───────── ふり返りの図（真上から）にかき足すもの ─────────
  function wedge(ctx, cam, me, heading, fov) {     // 見えていた範囲
    if (fov >= 360) return;
    const R = 70, h = fov * Math.PI / 360, pts = [[me[0], me[1], 0]];
    for (let i = 0; i <= 24; i++) { const a = heading - h + 2 * h * i / 24; pts.push([me[0] + R * Math.cos(a), me[1] + R * Math.sin(a), 0]); }
    ctx.save();
    ctx.beginPath(); ctx.rect(0, 0, cam.W, cam.H);
    cam.path(ctx, pts.slice().reverse(), true);
    ctx.fillStyle = 'rgba(0,0,0,0.36)'; ctx.fill('evenodd');                 // 見えていなかったところを暗くする
    ctx.beginPath(); cam.path(ctx, [pts[1], pts[0], pts[pts.length - 1]], false);
    ctx.strokeStyle = '#FFD23F'; ctx.lineWidth = 3; ctx.setLineDash([10, 7]); ctx.stroke();
    ctx.restore();
  }
  function arrow(ctx, cam, a, b, color, width, dash) {
    const p = cam.pt(a[0], a[1]), q = cam.pt(b[0], b[1]);
    const dx = q[0] - p[0], dy = q[1] - p[1], len = Math.sqrt(dx * dx + dy * dy);
    if (len < 4) return;
    const ux = dx / len, uy = dy / len, head = Math.min(18, len * 0.4) + width;
    ctx.save();
    ctx.strokeStyle = color; ctx.fillStyle = color; ctx.lineWidth = width; ctx.lineCap = 'round';
    if (dash) ctx.setLineDash(dash);
    ctx.beginPath(); ctx.moveTo(p[0], p[1]); ctx.lineTo(q[0] - ux * head * 0.8, q[1] - uy * head * 0.8); ctx.stroke();
    ctx.setLineDash([]);
    ctx.beginPath(); ctx.moveTo(q[0], q[1]); ctx.lineTo(q[0] - ux * head - uy * head * 0.5, q[1] - uy * head + ux * head * 0.5); ctx.lineTo(q[0] - ux * head + uy * head * 0.5, q[1] - uy * head - ux * head * 0.5); ctx.closePath(); ctx.fill();
    ctx.restore();
  }
  // 黄色い地図（真上から）：味方がパスを受けてシュートしやすい場所ほど，こい黄色．しまもようの芝の上でも見えるように，うすい所にも色をつけ，こい所にはふちをつける
  function heat(ctx, cam, map) {
    const M = Sim.MAP, TOP = 0.30;
    for (let j = 0; j < M.ny; j++) for (let i = 0; i < M.nx; i++) {
      const v = map[j * M.nx + i];
      if (v < 0.015) continue;
      const p = cam.pt(M.x0 + (i + 1) * M.step, M.y0 + (j + 1) * M.step), q = cam.pt(M.x0 + i * M.step, M.y0 + j * M.step);
      const x0 = Math.round(Math.min(p[0], q[0])), y0 = Math.round(Math.min(p[1], q[1])), x1 = Math.round(Math.max(p[0], q[0])), y1 = Math.round(Math.max(p[1], q[1]));     // マスのさかい目に線が出ないように，画素に合わせる
      ctx.fillStyle = 'rgba(255,230,40,' + Math.min(0.95, 0.10 + 0.85 * Math.pow(Math.min(1, v / TOP), 0.75)).toFixed(3) + ')';
      ctx.fillRect(x0, y0, x1 - x0, y1 - y0);
    }
  }

  L5.draw = { COL: COL, FONT: FONT, text: T, ortho: ortho, persp: persp, lookAt: lookAt, pano: pano, scene: scene, pitch: pitch, goal: goal, tag: tag, wedge: wedge, arrow: arrow, heat: heat, rr: rr, discR: discR, meLabelBox: meLabelBox };
})(typeof self !== 'undefined' ? self : this);
