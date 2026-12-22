// L5 の画面の動き（オープニング，Mission 1〜3）．モデルは sim_core.js，絵は sim_draw.js．
// l5.py が DATA（mode，場面，前回の結果 state，保存の名前 save_key）をわたして，L5.start(id, DATA, MEDIA) を呼ぶ．
// 結果が変わるたびに，L5.saver で Python に送る（Google ドライブの L5_simulation.json に入る）．Mission 1 の判断は 1 つずつ "log" にも送る（L6 が読む）．
(function (root) {
  'use strict';
  const L5 = root.L5, Sim = root.L5Sim, D = L5.draw, C = Sim.C;
  const W = 1280, H = 720;
  const CH = Sim.CHOICES;
  const LET = { pass_l: 'A', pass_r: 'B', shoot: 'C', dribble: 'D' };
  const NAME = { pass_l: '左の A にパス', pass_r: '右の B にパス', shoot: 'シュート', dribble: 'ドリブル' };  // ボタンの字（左に A〜D の札がつく．左右は，あなたから見た向き）
  const FULL = { pass_l: 'A にパス', pass_r: 'B にパス', shoot: 'C シュート', dribble: 'D ドリブル' };       // 文の中での呼び方
  const BIRD = { x0: 22, x1: 56.5, ymax: 30.6 }, BIRD3 = { x0: 15, x1: 56.5, ymax: 36.9 };      // 真上から見るときの範囲（Mission 3 は広く）
  const TV = { pos: [38, -58, 20], at: [40, 1, 0], fov: 34 };
  const WORLD0 = { fov: 60, speed: 1, defenders: 2, slow: 1, pano: false };
  const MARKS = '◎ いちばんよい　○ まあまあ　△ よくない　✕ 時間切れ';
  const CLICK = '（画面を 1 回クリックしてから）';

  function el(tag, attrs) {
    const e = document.createElement(tag);
    if (attrs) for (const k in attrs) {
      if (k === 'text') e.textContent = attrs[k];
      else if (k === 'style') e.style.cssText = attrs[k];
      else e.setAttribute(k, attrs[k]);
    }
    for (let i = 2; i < arguments.length; i++) { const c = arguments[i]; if (c != null) e.appendChild(typeof c === 'string' ? document.createTextNode(c) : c); }
    return e;
  }
  // 確率 → 「52 %」．10 % より小さいときは小数 1 けた（「8.2 %」）：四捨五入で同じ数に見える手を，見分けられるように（l5.py の _pct と同じ）
  const pct = function (x) { const v = 100 * x; return (v > 0 && v < 9.95 ? v.toFixed(1) : v.toFixed(0)) + ' %'; };
  const r2 = function (p) { return [Math.round(p[0] * 100) / 100, Math.round(p[1] * 100) / 100]; };
  const lerp = function (p, q, k) { return [p[0] + (q[0] - p[0]) * k, p[1] + (q[1] - p[1]) * k]; };
  const show = function (e, on) { e.classList.toggle('l5-hide', !on); };
  function table(head, rows) {
    const t = el('table');
    const tr = el('tr'); head.forEach(function (h) { tr.appendChild(el('th', { text: h })); }); t.appendChild(tr);
    rows.forEach(function (r) { const x = el('tr'); r.forEach(function (c) { const td = el('td'); if (c instanceof Node) td.appendChild(c); else td.textContent = c; x.appendChild(td); }); t.appendChild(x); });
    return el('div', { class: 'l5-scroll' }, t);
  }
  function resultText(choice, result) {
    if (result === 'goal') return 'ゴール！';
    if (result === 'saved') return 'キーパーに止められた';
    if (result === 'blocked') return '相手に当たった';
    if (result === 'wide') return 'ゴールを外れた';
    if (result === 'lost') return choice === 'dribble' ? 'ドリブルを止められた' : '相手にパスを取られた';
    return '時間切れ（ボールを取られた）';
  }

  // キーの名前．日本語入力が入っていると e.key が 'Process' やかな文字になるので，そのときはキーの場所（e.code：KeyA など）で読む
  function keyName(e) {
    let k = (e.key || '').toLowerCase();
    if (!/^[a-z]$/.test(k) && k.indexOf('arrow') !== 0) {
      const m = /^Key([A-Z])$/.exec(e.code || '');
      if (m) k = m[1].toLowerCase(); else if (/^Arrow/.test(e.code || '')) k = e.code.toLowerCase();
    }
    return k;
  }
  // 絵の上の説明（絵の中にかくと，せまい画面で選手やゴールをかくすので，絵の外に出す）．左 = 今の絵が何か，右 = 色や線の意味
  function caption() {
    const a = el('span'), b = el('span');
    let ta = null, tb = null;
    return { el: el('div', { class: 'l5-cap' }, a, b), set: function (left, right) {
      left = left || ''; right = right || '';
      if (left !== ta) a.textContent = ta = left;
      if (right !== tb) b.textContent = tb = right;
    } };
  }
  function timer() {                               // 残り時間の棒
    const bar = el('div', { class: 'l5-bar-in' });
    return { el: el('div', { class: 'l5-timer' }, el('span', { text: '残り時間' }), el('div', { class: 'l5-bar' }, bar)), bar: bar };
  }
  function viewText(view, world) {
    if (view === 'bird') return '上から見る';
    if (view === 'tv') return 'テレビのカメラで見る';
    return '選手の視点で見る（視野 ' + (world.pano ? '360° = まわり全部' : world.fov + '° = 正面から左右 ' + world.fov / 2 + '° まで') + '）';
  }

  // 動いている間だけ，絵をかき直す（止まっている画面は，何もしない）．tick(dt) が true を返す間，つづける
  function Stage(rootEl, tick) {
    let running = false, last = null;
    function frame(now) {
      if (!document.body.contains(rootEl)) { running = false; return; }
      const dt = last == null ? 0 : Math.min(0.1, (now - last) / 1000);
      last = now;
      let more = false;
      try { more = tick(dt); } finally { if (more) requestAnimationFrame(frame); else { running = false; last = null; } }
    }
    const kick = function () { if (!running) { running = true; last = null; requestAnimationFrame(frame); } };
    if (window.ResizeObserver) new ResizeObserver(kick).observe(rootEl);      // 窓の幅が変わったら，かき直す（絵の中の字の大きさを，幅に合わせるため）
    return { kick: kick };
  }
  function keepFocus(rootEl) {                     // キーボードの A・B・C・D が，ノートブックのショートカットにならないように
    rootEl.addEventListener('click', function () {
      setTimeout(function () { const a = document.activeElement; if (!a || !rootEl.contains(a) || a.disabled) rootEl.focus({ preventScroll: true }); }, 0);
    });
  }
  function shell(rootEl, DATA) {
    const status = el('div', { class: 'l5-status', text: DATA.where || '' });
    rootEl.appendChild(el('div', { class: 'l5-head' }, el('div', { class: 'l5-title', text: DATA.title || '' }), status));
    return status;
  }
  function ents(s, opt) {
    opt = opt || {};
    const fade = function (p) { return !!(opt.seen && !opt.seen(p)); };
    const out = [{ p: s.me, kind: 'me', label: 'あなた', ring: true, hide: !!opt.hideMe }];
    out.push({ p: s.mates[0], kind: 'mate', label: 'A', faded: fade(s.mates[0]) }, { p: s.mates[1], kind: 'mate', label: 'B', faded: fade(s.mates[1]) });
    s.opps.forEach(function (p) { out.push({ p: p, kind: 'opp', faded: fade(p) }); });
    out.push({ p: s.keeper, kind: 'keeper', faded: fade(s.keeper) });
    return out;
  }
  function camFor(view, world, st) {
    if (view === 'bird') return D.ortho(W, H, BIRD);
    if (view === 'tv') return D.lookAt(W, H, TV.pos, TV.at, TV.fov);
    const h = Sim.heading(st), eye = [st.me[0], st.me[1], 1.7];
    return world.pano ? D.pano(W, H, eye, h) : D.persp(W, H, eye, h, -0.10, world.fov);
  }

  // えらんだ手の 1 回ぶんの結果（out）を，動きにする．at(t) → その時間の場面
  function makeAnim(st, r, c, out) {
    const sel = r[c];
    const S = st.ball.slice();
    const P = c === 'shoot' ? S : c === 'dribble' ? [sel.to[0] + 0.6, sel.to[1]] : sel.to;
    const L1 = Sim.dist(S, P);
    const t1 = c === 'shoot' ? 0 : c === 'dribble' ? 1.0 : Math.max(0.45, sel.t);
    let stop = 1, taker = null;
    if (out.result === 'lost') { stop = L1 > 0 ? Math.min(1, Math.max(0.15, out.at / L1)) : 1; taker = out.by; }
    let target = null, t2 = 0;
    if (out.result !== 'lost') {
      const k2 = sel.keeper2;
      if (out.result === 'goal') target = [C.HALF_L + 1.3, (k2[1] > 0 ? -1 : 1) * 2.3, 1.0];
      else if (out.result === 'saved') target = [k2[0], k2[1], 0.9];
      else if (out.result === 'wide') target = [C.HALF_L + 2.5, (P[1] >= 0 ? 1 : -1) * (C.POST + 1.8), 1.3];
      else {
        const d = Sim.dist(P, Sim.G), ux = (Sim.G[0] - P[0]) / d, uy = (Sim.G[1] - P[1]) / d;
        let bi = -1, bd = Infinity;
        sel.opps2.forEach(function (o, i) { const ax = o[0] - P[0], ay = o[1] - P[1], al = ax * ux + ay * uy; if (al <= 0.3) return; const off = Math.abs(ax * uy - ay * ux) / al; if (off < bd) { bd = off; bi = i; } });
        target = bi >= 0 ? [sel.opps2[bi][0], sel.opps2[bi][1], 0.8] : [k2[0], k2[1], 0.9];
      }
      t2 = Math.max(0.4, Sim.dist(P, target) / C.V_SHOT);
    }
    const tEnd = t1 * stop + t2;
    return { T: tEnd + 0.8, at: function (t) {
      const a = t1 > 0 ? Math.min(stop, t / t1) : 1;
      const s = { me: st.me, meV: st.meV, mates: st.mates.map(function (m) { return m.slice(); }), opps: st.opps.map(function (o, i) { return lerp(o, sel.opps2[i], a); }),
                  keeper: lerp(st.keeper, sel.keeper2, a), ball: null };
      if (c === 'pass_l' || c === 'pass_r') { const i = c === 'pass_l' ? 0 : 1; s.mates[i] = lerp(st.mates[i], sel.to, a); }
      if (c === 'dribble') s.me = lerp(st.me, sel.to, a);
      if (taker != null) { const X = lerp(S, P, stop), k = Math.min(1, a / stop); if (taker >= 0) s.opps[taker] = lerp(st.opps[taker], X, k); else s.keeper = lerp(st.keeper, X, k); }
      let b = lerp(S, P, a), z = 0;
      if (target && t > t1) { const k = Math.min(1, (t - t1) / t2); b = lerp(P, target, k); z = target[2] * k; }
      s.ball = [b[0], b[1], z];
      return s;
    } };
  }

  // 真上から見た図に，4 つの手の矢印と見こみをかく（Mission 1 のふり返り，Mission 2）
  function drawOptions(ctx, cam, st, r, opt) {
    const ends = { pass_l: r.pass_l.to, pass_r: r.pass_r.to, shoot: [C.HALF_L, 0], dribble: r.dribble.to };
    // ドリブルはゴールへ向かうので，シュートの矢印と重なる．横に少しずらしてかく：近い方のパスの矢印とは反対のがわへ
    const dd = Sim.dist(st.ball, r.dribble.to) || 1, u = [(r.dribble.to[0] - st.ball[0]) / dd, (r.dribble.to[1] - st.ball[1]) / dd];
    const ang = function (q) { const x = q[0] - st.ball[0], y = q[1] - st.ball[1]; return Math.abs(Math.atan2(u[0] * y - u[1] * x, u[0] * x + u[1] * y)); };
    const side = ang(ends.pass_l) < ang(ends.pass_r) ? -1 : 1;             // +1 = 左（A のがわ），-1 = 右（B のがわ）
    const off = [-u[1] * side * 1.5, u[0] * side * 1.5];
    const from = { pass_l: st.ball, pass_r: st.ball, shoot: st.ball, dribble: [st.ball[0] + off[0], st.ball[1] + off[1]] };
    ends.dribble = [ends.dribble[0] + off[0], ends.dribble[1] + off[1]];
    CH.forEach(function (c) { if (c !== opt.best && c !== opt.mine) D.arrow(ctx, cam, from[c], ends[c], 'rgba(32,33,36,0.62)', 4, [9, 8]); });
    if (opt.mine && opt.mine !== opt.best) D.arrow(ctx, cam, from[opt.mine], ends[opt.mine], opt.best ? D.COL.bad : D.COL.mine, 7);
    if (opt.best) D.arrow(ctx, cam, from[opt.best], ends[opt.best], D.COL.good, 9);
    return function () {                           // 札は，選手の上にかく．場所：パスは受ける場所の外がわ，シュートはゴールの中，ドリブルは矢印の先
      const at = { pass_l: [ends.pass_l[0], ends.pass_l[1] + 3.4], pass_r: [ends.pass_r[0], ends.pass_r[1] - 3.4], shoot: [C.HALF_L + 2.1, 0],
                   dribble: [ends.dribble[0] + u[0] * 1.7 + off[0] * 0.5, ends.dribble[1] + u[1] * 1.7 + off[1] * 0.5] };
      CH.forEach(function (c) {
        const p = cam.pt(at[c][0], at[c][1]);
        const isB = c === opt.best, isM = c === opt.mine;
        D.tag(ctx, Math.max(70, Math.min(W - 70, p[0])), p[1] + 17, LET[c] + (opt.rates ? '　' + pct(r[c].p) : ''), isB ? D.COL.good : isM ? (opt.best ? D.COL.bad : D.COL.mine) : '#FFFFFF',
              isB || isM ? '#FFFFFF' : D.COL.ink, 25, isB || isM ? '#FFFFFF' : D.COL.ink);
      });
    };
  }
  function fit(canvas) {                           // 絵が小さく表示されているときは，字を大きくかく（表示で 16 px より小さくならないように）
    const w = canvas.getBoundingClientRect().width;
    D.text.s = w > 0 ? Math.max(1, Math.min(2, 940 / w)) : 1;
  }

  // ═════════════════════ Mission 1：見え方を変えて，判断する ═════════════════════
  function modeM1(rootEl, DATA) {
    const byId = {}; DATA.scenes.forEach(function (s) { byId[s.id] = s; });
    const round = DATA.round, view = DATA.view, line = DATA.pass_line, KEEP = round === 3 ? 12 : 6;
    const saved = DATA.state && Array.isArray(DATA.state.tries) ? DATA.state : null;
    const known = function (t) { return !!t && Array.isArray(t.rows) && !!t.world && t.rows.every(function (q) { return !!byId[q.scene]; }); };       // 前の版の場面は使わない
    // Round 4（世界を変える）で合格に数えるのは，守りが 2 人の回だけ（10 人だと，シュートがいちばんよい手になる場面が多く，いつもシュートでも ◎ がそろってしまう．work/policies.js の sweep）
    const counts = function (t) { return round !== 3 || (!!t.world && t.world.defenders === 2); };
    let tries = saved ? saved.tries.filter(known) : [], nTries = saved ? Math.max(saved.n_tries || 0, tries.length) : 0, bestTry = saved && known(saved.best) && counts(saved.best) ? saved.best : null;
    const world = Object.assign({}, WORLD0, DATA.world || {});
    let phase = 'idle', list = [], idx = 0, rows = [], sc = null, mirror = false, dl = 1, tau = 0, ready = 0, t0 = 0, cur = null, anim = null, quick = 1, attempt = 0;
    const logBuf = [];
    let peekOpt = false;

    const status = shell(rootEl, DATA);
    // Round 4 の世界のボタン．「時間」は 1 つのボタンの列：0.25 倍 = スロー（world.slow = 0.25），2 倍 = 選手が 2 倍速く動く（world.speed = 2．ボールの速さは同じ）．保存する world の形は変えない
    const timeOf = function (w) { return w.speed * w.slow; };
    let worldBox = null, tenNote = null;
    if (round === 3) {
      worldBox = el('div', { class: 'l5-world' });
      [['視野', 'fov', [[30, '30°'], [60, '60°'], [90, '90°'], [120, '120°'], [360, '360°']]], ['時間', 'time', [[0.25, '0.25 倍（スロー）'], [1, 'ふつう'], [2, '2 倍']]],
       ['守り', 'defenders', [[2, '2 人'], [10, '10 人']]]].forEach(function (g) {
        const box = el('div', { class: 'l5-group' }, el('span', { text: g[0] }));
        g[2].forEach(function (o) {
          const on = g[1] === 'time' ? timeOf(world) === o[0] : world[g[1]] === o[0];
          const b = el('button', { type: 'button', class: 'l5-opt', 'data-world': g[1], 'data-value': String(o[0]), 'aria-pressed': String(on), text: o[1] });
          b.addEventListener('click', function () {
            if (g[1] === 'time') { world.speed = o[0] === 2 ? 2 : 1; world.slow = o[0] === 0.25 ? 0.25 : 1; } else world[g[1]] = o[0];
            world.pano = world.fov === 360;
            box.querySelectorAll('button').forEach(function (x) { x.setAttribute('aria-pressed', String(x === b)); });
            show(tenNote, world.defenders === 10);
            stage.kick();
          });
          box.appendChild(b);
        });
        worldBox.appendChild(box);
      });
      rootEl.appendChild(worldBox);
      rootEl.appendChild(el('div', { class: 'l5-note', text: '視野 = 見える広さ　守り = 相手の人数　時間 = 場面が進む速さ（2 倍では，選手は 2 倍速く動き，ボールの速さは同じ）' }));
      tenNote = el('div', { class: 'l5-warn l5-hide', 'data-ten': '', text: '守り 10 人は，ためすだけです（合格には数えません）．' });
      rootEl.appendChild(tenNote);
    }
    const cap = caption();
    const canvas = el('canvas', { width: W, height: H, class: 'l5-canvas' });
    const ctx = canvas.getContext('2d');
    const tm = timer(), barIn = tm.bar;
    const choices = el('div', { class: 'l5-choices' });
    const btn = {};
    CH.forEach(function (c) {
      btn[c] = el('button', { type: 'button', class: 'l5-choice', 'data-choice': c, disabled: '' }, el('span', { class: 'l5-key', text: LET[c] }), el('span', { text: NAME[c] }));
      btn[c].addEventListener('click', function () { choose(c); });
      choices.appendChild(btn[c]);
    });
    const msg = el('div', { class: 'l5-msg' });
    const main = el('button', { type: 'button', class: 'l5-main', 'data-act': 'main' });
    const panel = el('div', { class: 'l5-panel' });
    rootEl.appendChild(cap.el); rootEl.appendChild(canvas); rootEl.appendChild(tm.el); rootEl.appendChild(choices);
    rootEl.appendChild(el('div', { class: 'l5-row' }, main, msg)); rootEl.appendChild(panel);
    keepFocus(rootEl);

    const value = function () { return { v: C.VERSION, round: round, view: view, tries: tries, best: bestTry, n_tries: nTries, n_edits: nTries }; };
    let cmp = DATA.compare || null;                  // Round 1（上から見る）のいちばんよい回．Python が，保存した判断から数え直してわたす．保存の返事にも入っている（新しい数）
    const saver = L5.saver(DATA.save_key, value, status, { onResult: function (r) {
      if (!r || !r.result || !('compare' in r.result)) return;
      const a = JSON.stringify(cmp), b = JSON.stringify(r.result.compare || null);
      cmp = r.result.compare || null;
      if (a !== b && phase === 'summary') setUI();
    } });
    const logSaver = L5.saver('log', function () { return logBuf; }, null, { silent: true });

    function score(t) {                             // 1 回ぶん（6 場面）の成績
      let good = 0, sum = 0, ms = 0, n = 0;
      const marks = t.rows.map(function (row) {
        const g = Sim.grade(byId[row.scene], row.mirror, t.world, row.tau, row.choice);
        if (g.mark === '◎') good++;
        sum += g.p; if (row.choice) { ms += row.ms; n++; }
        return g;
      });
      return { good: good, mean: t.rows.length ? sum / t.rows.length : 0, ms: n ? ms / n : null, marks: marks };
    }
    function worldText(w) { const k = timeOf(w); return [w.fov === 360 ? '360°' : w.fov + '°', k === 1 ? 'ふつう' : k + ' 倍', w.defenders + ' 人']; }

    function begin(i) {
      idx = i; sc = byId[list[i].id]; mirror = list[i].mirror; dl = Sim.deadline(sc, mirror, world); tau = 0; ready = 1.2; cur = null; anim = null; phase = 'ready';
      setUI(); stage.kick();
      rootEl.focus({ preventScroll: true });      // 押したボタンは消えるので，キーボードの A・B・C・D が届くように，画面にフォーカスを戻す
    }
    function startRun() {
      attempt = nTries; list = Sim.lineup(DATA.scenes, round, attempt); rows = [];
      rootEl.focus({ preventScroll: true });
      begin(0);
    }
    function logEntry(row, st) {
      return { t: new Date().toISOString(), mission: 'm1', scene: row.scene, view: view,
               world: { fov: world.fov, speed: world.speed, defenders: world.defenders, slow: world.slow, pano: !!world.pano },
               state: { me: r2(st.me), ball: r2(st.ball), mates: st.mates.map(r2), opps: st.opps.map(r2), keeper: r2(st.keeper) },
               choice: row.choice, ms: row.ms, result: row.result, tau: row.tau, mirror: row.mirror, round: DATA.save_key };
    }
    function choose(c) {
      if (phase !== 'play') return;
      const ms = Math.round(performance.now() - t0);
      const tq = Math.round(Math.min(tau, dl) * 10) / 10;
      const st = Sim.stateAt(sc, tq, mirror, world), r = Sim.rates(st, world), g = Sim.grade(sc, mirror, world, tq, c);
      const seed = Math.floor(Math.random() * 4294967296) >>> 0;
      const out = Sim.sample(r, c, Sim.rng(seed));
      const row = { scene: sc.id, mirror: mirror, tau: tq, choice: c, ms: ms, result: out.result, seed: seed };
      rows.push(row); cur = { st: st, r: r, g: g, choice: c, out: out };
      logBuf.push(logEntry(row, st)); logSaver.touch();
      anim = makeAnim(st, r, c, out); anim.t = 0; phase = 'outcome';
      setUI();
    }
    function timeout() {
      const tq = Math.floor(dl * 10 + 1e-9) / 10;
      const st = Sim.stateAt(sc, tq, mirror, world), r = Sim.rates(st, world), g = Sim.grade(sc, mirror, world, tq, null);
      rows.push({ scene: sc.id, mirror: mirror, tau: tq, choice: null, ms: Math.round(performance.now() - t0), result: 'timeout' });
      cur = { st: st, r: r, g: g, choice: null, out: { result: 'timeout' } }; phase = 'review';
      setUI();
    }
    function finish() {
      const t = { at: new Date().toISOString(), world: Object.assign({}, world), attempt: attempt, rows: rows };
      tries.push(t); nTries++;
      if (counts(t) && (!bestTry || score(t).good > score(bestTry).good)) bestTry = t;
      if (tries.length > KEEP) tries = tries.slice(-KEEP);
      phase = 'summary';
      saver.touch(); setUI();
    }
    main.addEventListener('click', function () {
      if (phase === 'idle' || phase === 'summary') startRun();
      else if (phase === 'review') { if (idx + 1 < list.length) begin(idx + 1); else finish(); }
    });
    rootEl.addEventListener('keydown', function (e) {
      e.stopPropagation();
      if (e.ctrlKey || e.metaKey || e.altKey) return;
      const c = { a: 'pass_l', b: 'pass_r', c: 'shoot', d: 'dribble' }[keyName(e)];
      if (c) { e.preventDefault(); choose(c); return; }
      if ((e.key === 'Enter' || e.key === ' ') && e.target === rootEl && !main.classList.contains('l5-hide')) { e.preventDefault(); main.click(); }
    });

    function history() {
      if (!tries.length) return null;
      const first = nTries - tries.length;
      const rowsT = tries.map(function (t, i) {
        const s = score(t), base = [String(first + i + 1)];
        return base.concat(round === 3 ? worldText(t.world) : [], ['◎ ' + s.good + ' / ' + t.rows.length, pct(s.mean), s.ms == null ? '—' : (s.ms / 1000).toFixed(1) + ' 秒']);
      });
      return table(['回'].concat(round === 3 ? ['視野', '時間', '守り'] : [], ['◎ の数', '得点の見こみの平均', '判断の時間の平均']), rowsT);
    }
    function verdict() {
      const b = bestTry ? score(bestTry).good : 0;
      if (line == null) return null;
      if (b >= line) return el('div', { class: 'l5-verdict l5-ok', 'data-verdict': 'ok', text: '合格！　◎ が ' + b + ' つ（合格は ' + line + ' つ以上）' });
      if (round === 3 && !bestTry) return el('div', { class: 'l5-verdict l5-ng', 'data-verdict': 'ng', text: '守り 2 人の回が，まだありません．合格は，守り 2 人の回で ◎ が ' + line + ' つ以上です．' });
      return el('div', { class: 'l5-verdict l5-ng', 'data-verdict': 'ng', text: (round === 3 ? '守り 2 人の回のうち，いちばんよい回で，◎ が ' : 'いちばんよい回で，◎ が ') + b + ' つ．合格は ' + line + ' つ以上です．'
        + (round === 3 ? '世界を変えて，もう一度やってみよう．' : 'もう一度やってみよう．') });
    }
    function setUI() {
      const playing = phase === 'play';
      CH.forEach(function (c) { btn[c].disabled = !playing; btn[c].classList.toggle('l5-picked', (phase === 'outcome' || phase === 'review') && !!cur && cur.choice === c); });
      show(main, phase === 'idle' || phase === 'review' || phase === 'summary');
      main.textContent = phase === 'idle' ? '▶ はじめる' : phase === 'review' ? (idx + 1 < list.length ? '次の場面へ →' : '結果を見る →') : 'もう一度（場面が変わります）';
      if (worldBox) worldBox.querySelectorAll('button').forEach(function (b) { b.disabled = !(phase === 'idle' || phase === 'summary'); });
      panel.textContent = ''; msg.textContent = '';
      const hidden = view === 'fp' && !world.pano && world.fov <= 90;           // 味方が視野の外にいることがある世界
      if (tenNote) show(tenNote, world.defenders === 10);
      if (phase === 'idle') {
        msg.textContent = round === 3 ? '世界をえらんで，「▶ はじめる」を押そう．' : view === 'fp' ? '6 つの場面で判断します．味方が見えなくても，パスはできます．'
          : '6 つの場面で判断します．キーボードの A・B・C・D でもえらべます' + CLICK + '．';
        const h = history();
        if (h) { const v = verdict(); if (v) panel.appendChild(v); panel.appendChild(el('div', { class: 'l5-note', text: '前回までの結果' })); panel.appendChild(h); }
      } else if (phase === 'ready') msg.textContent = '場面 ' + (idx + 1) + ' / ' + list.length + '　よーい…';
      else if (phase === 'play') msg.textContent = '場面 ' + (idx + 1) + ' / ' + list.length + '　どうする？' + (hidden ? '（味方が見えなくても，パスはできます）' : '');
      else if (phase === 'outcome') msg.textContent = FULL[cur.choice];
      else if (phase === 'review') {
        const g = cur.g, c = cur.choice, b = g.now.choice;
        const mark = el('span', { class: 'l5-mark ' + (g.mark === '◎' ? 'l5-good' : g.mark === '○' ? '' : 'l5-bad'), 'data-mark': g.mark, text: g.mark });
        msg.appendChild(mark);
        msg.appendChild(document.createTextNode(c ? 'あなた：' + FULL[c] + '（得点の見こみ ' + pct(g.p) + '）' : '時間切れ：ボールを取られた（得点の見こみ 0 %）'));
        const lines = [];
        if (c !== b) lines.push('いちばんよい手：' + FULL[b] + '（' + pct(g.now.p) + '）');
        if (c) lines.push('この 1 回の結果：' + resultText(c, cur.out.result) + '（1 回だけの結果．評価は，得点の見こみで決まります）');
        if (view === 'fp' && !world.pano && (b === 'pass_l' || b === 'pass_r')) {
          const m = cur.st.mates[b === 'pass_l' ? 0 : 1];
          if (!Sim.inView(cur.st.me, Sim.heading(cur.st), world.fov, m)) lines.push('味方 ' + LET[b] + ' は，視野の外にいました（図の暗いところ）');
        }
        lines.forEach(function (t) { panel.appendChild(el('div', { text: t })); });
        panel.appendChild(el('div', { class: 'l5-note', text: '図：緑 = いちばんよい手，赤 = あなたの手，点線 = ほかの手，数字 = 得点の見こみ　／　' + MARKS }));
      } else if (phase === 'summary') {
        const t = tries[tries.length - 1], s = score(t);
        const v = verdict();
        if (v) panel.appendChild(v);
        if (!v || round === 3) panel.appendChild(el('div', { class: 'l5-verdict l5-info', 'data-verdict': 'info', text: '今回は，◎ が ' + s.good + ' / ' + t.rows.length
          + (cmp ? '（' + cmp.label + ' は ' + cmp.good + ' / ' + cmp.n + '）' : '') + (counts(t) ? '' : '　守り 10 人の回は，ためすだけです（合格には数えません）．') }));
        panel.appendChild(table(['場面', 'あなたの判断', '得点の見こみ', 'いちばんよい手', '評価', '判断の時間'], t.rows.map(function (row, i) {
          const g = s.marks[i];
          return [String(i + 1), row.choice ? FULL[row.choice] : '時間切れ', pct(g.p), FULL[g.now.choice] + '（' + pct(g.now.p) + '）', g.mark,
                  row.choice ? (row.ms / 1000).toFixed(1) + ' 秒' : '—'];
        })));
        panel.appendChild(el('div', { class: 'l5-note', text: MARKS }));
        const h = history();
        if (h && (round === 3 || tries.length > 1)) { panel.appendChild(el('div', { class: 'l5-note', text: round === 3 ? '実験の記録' : 'これまでの結果' })); panel.appendChild(h); }
      }
      stage.kick();
    }

    function draw() {
      fit(canvas);
      if (phase === 'idle' || (phase === 'summary' && !cur)) {
        const st = { me: [28, 0], meV: [1, 0] };
        D.scene(ctx, camFor(view, world, st), [], null);
        cap.set(viewText(view, world));
        return;
      }
      if (phase === 'review' || phase === 'summary') {
        const cam = D.ortho(W, H, BIRD), st = cur.st, fp = view === 'fp', h = Sim.heading(st), fov = world.pano ? 360 : world.fov;
        const seen = fp ? function (p) { return Sim.inView(st.me, h, fov, p); } : null;
        let tags = null;
        D.scene(ctx, cam, ents(st, { seen: seen }), st.ball.concat([0]), function () {
          if (fp) D.wedge(ctx, cam, st.me, h, fov);
          tags = drawOptions(ctx, cam, st, cur.r, { best: cur.g.now.choice, mine: cur.choice, rates: true });
        });
        tags();
        cap.set('ふり返り：決めた瞬間（上から見た図）');
        return;
      }
      const s = phase === 'outcome' ? anim.at(anim.t) : Sim.stateAt(sc, tau, mirror, world);
      const cam = camFor(view, world, s);
      if (phase === 'peek' && peekOpt) {
        let tags = null;
        D.scene(ctx, cam, ents(s), s.ball.concat([0]), function () { tags = drawOptions(ctx, cam, s, Sim.rates(s, world), { best: null, mine: null, rates: false }); });
        tags();
        return;
      }
      D.scene(ctx, cam, ents(s, { hideMe: view === 'fp' }), s.ball.length === 3 ? s.ball : s.ball.concat([0]));
      cap.set(viewText(view, world), phase === 'outcome' && anim.t >= anim.T - 0.8 ? resultText(cur.choice, cur.out.result) : '');
    }
    const stage = Stage(rootEl, function (dt) {
      if (phase === 'ready') { ready -= dt * quick; if (ready <= 0) { phase = 'play'; t0 = performance.now(); setUI(); } }
      else if (phase === 'play') { tau += dt * world.speed * world.slow; if (tau >= dl) timeout(); }
      else if (phase === 'outcome') { anim.t += dt * quick; if (anim.t >= anim.T) { phase = 'review'; setUI(); } }
      const k = phase === 'play' ? Math.max(0, 1 - tau / dl) : phase === 'ready' ? 1 : 0;
      barIn.style.transform = 'scaleX(' + k.toFixed(4) + ')'; barIn.classList.toggle('l5-late', k < 0.3);
      draw();
      return phase === 'ready' || phase === 'play' || phase === 'outcome';
    });
    setUI();
    draw();                                        // はじめの絵と，絵の上の説明は，すぐに出す（次のフレームを待たない）
    return {
      mode: 'm1', quick: function (k) { quick = k; },
      peek: function (id, mir, t, options) { sc = byId[id]; mirror = !!mir; tau = t; dl = 99; phase = 'peek'; peekOpt = !!options; draw(); },      // 先生の手元で，説明の図を作るときに使う
      flush: function () { return Promise.all([saver.flush(), logSaver.flush()]); },
      state: function () {
        let best = null;
        if (sc && (phase === 'play' || phase === 'ready')) { const g = Sim.grade(sc, mirror, world, Math.round(Math.min(tau, dl) * 10) / 10, null); best = g.now.choice; }
        return { mode: 'm1', phase: phase, idx: idx, n: list.length, tau: tau, dl: dl, scene: sc && sc.id, mirror: mirror, world: Object.assign({}, world), best: best, rows: rows.slice(), tries: tries.length, n_tries: nTries,
                 last: tries.length ? score(tries[tries.length - 1]).good : null, log: logBuf.length, mark: cur ? cur.g.mark : null };
      },
    };
  }

  // ═════════════════════ Mission 2：時間を戻して，別の手をためす ═════════════════════
  function modeM2(rootEl, DATA) {
    const sc = DATA.scene, R = DATA.round, W1 = { speed: 1, defenders: 2 };
    const st = Sim.stateAt(sc, sc.tau, false, W1), r = Sim.rates(st, W1);
    let bestC = CH[0]; CH.forEach(function (c) { if (r[c].p > r[bestC].p) bestC = c; });
    const S = { v: C.VERSION, round: R, scene: sc.id, tries: [], sims: {}, n_sims: {}, predict: null, answer: null, n_answers: 0, n_edits: 0 };
    if (DATA.state && Array.isArray(DATA.state.tries)) ['tries', 'sims', 'n_sims', 'predict', 'answer', 'n_answers', 'n_edits'].forEach(function (k) { if (DATA.state[k] != null) S[k] = DATA.state[k]; });
    let phase = 'decide', anim = null, cur = null, quick = 1, reveal = null;

    const status = shell(rootEl, DATA);
    const cap = caption();
    const canvas = el('canvas', { width: W, height: H, class: 'l5-canvas' }), ctx = canvas.getContext('2d');
    const msg = el('div', { class: 'l5-msg' });
    const main = el('button', { type: 'button', class: 'l5-main', 'data-act': 'main', text: '⏪ 時間を戻す' });
    const cards = el('div', { class: 'l5-cards' });
    const ui = {};
    CH.forEach(function (c) {
      const b = el('button', { type: 'button', class: 'l5-choice', 'data-choice': c }, el('span', { class: 'l5-key', text: LET[c] }), el('span', { text: NAME[c] }));
      const one = el('div', { class: 'l5-note', 'data-tries': c });
      const sim = el('button', { type: 'button', class: 'l5-sub', 'data-sim': c, text: '100 回シミュレーション' });
      const count = el('div', { class: 'l5-count', 'data-count': c });
      const dots = el('div', { class: 'l5-dots' });
      for (let i = 0; i < 100; i++) dots.appendChild(el('i'));
      const exact = el('div', { class: 'l5-note', 'data-exact': c });
      const card = el('div', { class: 'l5-card', 'data-card': c }, b, one, sim, count, dots, exact);
      b.addEventListener('click', function () { pick(c); });
      sim.addEventListener('click', function () { simulate(c); });
      cards.appendChild(card);
      ui[c] = { card: card, b: b, one: one, sim: sim, count: count, dots: dots, exact: exact };
    });
    const ansBox = el('div', { class: 'l5-row' }, el('span', { class: 'l5-msg', text: 'いちばんよい判断は？' }));
    const ans = {};
    CH.forEach(function (c) {
      ans[c] = el('button', { type: 'button', class: 'l5-opt', 'data-answer': c, 'aria-pressed': 'false', text: FULL[c] });
      ans[c].addEventListener('click', function () { answer(c); });
      ansBox.appendChild(ans[c]);
    });
    const panel = el('div', { class: 'l5-panel' });
    rootEl.appendChild(cap.el); rootEl.appendChild(canvas); rootEl.appendChild(el('div', { class: 'l5-row' }, main, msg)); rootEl.appendChild(cards); rootEl.appendChild(ansBox); rootEl.appendChild(panel);
    keepFocus(rootEl);
    rootEl.addEventListener('keydown', function (e) { e.stopPropagation(); });
    const saver = L5.saver(DATA.save_key, function () { return S; }, status);
    const touch = function () { S.n_edits++; saver.touch(); };

    const tried = function () { const seen = {}; S.tries.forEach(function (t) { seen[t.c] = 1; }); return Object.keys(seen).length; };
    const allSim = function () { return CH.every(function (c) { return (S.sims[c] || []).length > 0; }); };
    const canSim = function () { return R === 1 ? tried() >= 2 : S.predict != null; };
    const right = function (c) { return r[c].p >= C.GRADE_A * r[bestC].p; };

    function pick(c) {
      if (phase !== 'decide' || reveal) return;
      if (R === 2 && S.predict == null) { S.predict = c; touch(); setUI(); return; }
      const k = S.tries.filter(function (t) { return t.c === c; }).length;
      const seed = (R === 1 && k === 0 && sc.first && sc.first[c] != null) ? sc.first[c] : Sim.seedOf(sc.id + '|' + c + '|try|' + k);
      const out = Sim.sample(r, c, Sim.rng(seed));
      S.tries.push({ c: c, result: out.result, seed: seed });
      if (S.tries.length > 60) S.tries = S.tries.slice(-60);
      cur = { choice: c, out: out };
      anim = makeAnim(st, r, c, out); anim.t = 0; phase = 'outcome';
      touch(); setUI();
    }
    function simulate(c) {
      if (phase !== 'decide' || reveal || !canSim()) return;
      const n = S.n_sims[c] || 0, seed = Sim.seedOf(sc.id + '|' + c + '|100|' + n);
      const res = Sim.runMany(r, c, seed, 100);
      S.n_sims[c] = n + 1;
      S.sims[c] = (S.sims[c] || []).concat([{ seed: seed, goals: res.goals }]).slice(-5);
      reveal = { c: c, res: res, k: 0 };
      touch(); setUI();
    }
    function answer(c) {
      if (!allSim() || reveal) return;
      S.answer = c; S.n_answers++;
      touch(); setUI();
    }
    main.addEventListener('click', function () { if (phase === 'after') { phase = 'rewind'; anim.t = Math.min(anim.t, anim.T - 0.8); setUI(); } });

    function dotsFor(c, upto) {
      const list = S.sims[c] || [], last = list[list.length - 1], kids = ui[c].dots.children;
      if (!last) { for (let i = 0; i < 100; i++) kids[i].className = ''; ui[c].count.textContent = ''; return; }
      const res = (reveal && reveal.c === c) ? reveal.res : Sim.runMany(r, c, last.seed, 100);
      const n = upto == null ? 100 : upto;
      let goals = 0;
      for (let i = 0; i < 100; i++) { const g = res.results[i] === 'goal'; if (i < n && g) goals++; kids[i].className = i < n ? (g ? 'l5-g' : 'l5-m') : ''; }
      ui[c].count.textContent = 'ゴール ' + goals + ' / ' + n + ' 回';
      ui[c].count.setAttribute('data-goals', String(goals));
    }
    function setUI() {
      const done = S.answer != null && right(S.answer);
      show(main, phase === 'after');
      CH.forEach(function (c) {
        const u = ui[c], mine = S.tries.filter(function (t) { return t.c === c; });
        u.b.disabled = phase !== 'decide' || !!reveal;
        u.b.classList.toggle('l5-picked', (!!cur && cur.choice === c && phase !== 'decide') || (R === 2 && S.predict === c));
        // 1 回ずつためした結果を，ことばで（色は下の 100 この点と同じ：緑 = ゴール，灰色 = 失敗）．新しい 3 回ぶん
        u.one.textContent = R === 2 && S.predict === c ? '← あなたの予想　' : '';
        mine.forEach(function (t, i) {
          if (i < mine.length - 3) return;
          const g = t.result === 'goal';
          u.one.appendChild(el('span', { class: g ? 'l5-t-g' : 'l5-t-m', text: (i + 1) + ' 回目：' + (g ? 'ゴール' : '失敗') }));
        });
        if (!u.one.textContent) u.one.textContent = '\u00a0';
        u.sim.disabled = phase !== 'decide' || !!reveal || !canSim();
        if (!(reveal && reveal.c === c)) dotsFor(c, null);
        u.card.classList.toggle('l5-win', done && c === bestC);
        u.exact.textContent = done ? '得点の見こみ ' + pct(r[c].p) + '（計算）' : '';
        ans[c].disabled = !allSim() || !!reveal;
        ans[c].setAttribute('aria-pressed', String(S.answer === c));
      });
      show(ansBox, allSim());
      panel.textContent = '';
      let m = '';
      if (phase === 'outcome') m = FULL[cur.choice];
      else if (phase === 'after') m = FULL[cur.choice] + ' → ' + resultText(cur.choice, cur.out.result);
      else if (phase === 'rewind') m = '⏪ 時間を戻しています…';
      else if (reveal) m = FULL[reveal.c] + 'を 100 回…';
      else if (R === 2 && S.predict == null) m = '① 予想しよう：いちばんよい判断は，どれ？（A〜D のボタンでえらぶと，「100 回シミュレーション」が押せます）';
      else if (!canSim()) m = S.tries.length ? '① 別の手もためそう（あと 1 つためすと，「100 回シミュレーション」が押せます）' : '① 手を 1 つえらんで，結果を見よう（2 つの手をためすと，「100 回シミュレーション」が押せます）';
      else if (!allSim()) m = '② それぞれの手を，100 回シミュレーションしよう';
      else if (S.answer == null) m = '③ 答えよう：いちばんよい判断は，どれ？';
      msg.textContent = m;
      if (S.answer != null && allSim()) {
        panel.appendChild(done ? el('div', { class: 'l5-verdict l5-ok', 'data-verdict': 'ok', text: '正解！　' + FULL[S.answer] + 'が，得点の見こみがいちばん高い判断です．'
          + (R === 2 && S.predict != null ? (right(S.predict) ? '予想も当たりました．' : 'あなたの予想は ' + LET[S.predict] + ' でした．') : '') })
          : el('div', { class: 'l5-verdict l5-ng', 'data-verdict': 'ng', text: LET[S.answer] + ' より，得点の見こみが高い手があります．100 回の結果を見て，もう一度えらぼう．' }));
      }
      stage.kick();
    }
    function draw() {
      fit(canvas);
      const cam = D.ortho(W, H, BIRD);
      if (phase === 'outcome' || phase === 'after' || phase === 'rewind') {
        const s = anim.at(anim.t);
        D.scene(ctx, cam, ents(s), s.ball);
        cap.set('上から見た図', phase === 'after' ? resultText(cur.choice, cur.out.result) : '');
        return;
      }
      let tags = null;
      D.scene(ctx, cam, ents(st), st.ball.concat([0]), function () { tags = drawOptions(ctx, cam, st, r, { best: null, mine: reveal ? reveal.c : null, rates: false }); });
      tags();
      cap.set('決める瞬間（上から見た図）');
    }
    const stage = Stage(rootEl, function (dt) {
      if (phase === 'outcome') { anim.t += dt * quick; if (anim.t >= anim.T) { anim.t = anim.T; phase = 'after'; setUI(); } }
      else if (phase === 'rewind') { anim.t -= dt * quick * 3; if (anim.t <= 0) { phase = 'decide'; cur = null; setUI(); } }
      if (reveal) {
        reveal.k = Math.min(100, reveal.k + dt * quick * 45);
        dotsFor(reveal.c, Math.floor(reveal.k));
        if (reveal.k >= 100) { reveal = null; setUI(); }
      }
      draw();
      return phase === 'outcome' || phase === 'rewind' || !!reveal;
    });
    setUI();
    draw();                                        // はじめの絵と，絵の上の説明は，すぐに出す（次のフレームを待たない）
    return {
      mode: 'm2', quick: function (k) { quick = k; }, flush: function () { return saver.flush(); },
      state: function () { const p = {}; CH.forEach(function (c) { p[c] = r[c].p; }); return { mode: 'm2', phase: phase, busy: !!reveal, S: JSON.parse(JSON.stringify(S)), rates: p, best: bestC, canSim: canSim(), allSim: allSim() }; },
    };
  }

  // ═════════════════════ Mission 3：ボールにさわらずに，味方を助ける ═════════════════════
  function modeM3(rootEl, DATA) {
    const R = DATA.round, M = Sim.M3, cam = D.ortho(W, H, BIRD3);
    cam.rm = 0.9;                                  // 選手の丸を少し小さくかく（パスの道と相手の間が見えるように）
    const B0 = Sim.dist(Sim.m3Init().B, M.TC);     // はじめの，B から「B が走りこむ場所」までの距離
    const S = { v: C.VERSION, round: R, tries: [], best: null, n_tries: 0 };
    if (DATA.state && Array.isArray(DATA.state.tries)) { S.tries = DATA.state.tries; S.best = DATA.state.best || null; S.n_tries = DATA.state.n_tries || S.tries.length; }
    let phase = 'idle', s = Sim.m3Init(), acc = 0, target = null, keys = {}, map = Sim.chanceMap(s), ready = 0, quick = 1, after = 0, now = Sim.m3Options(s);

    const status = shell(rootEl, DATA);
    const cap = caption();
    const canvas = el('canvas', { width: W, height: H, class: 'l5-canvas' }), ctx = canvas.getContext('2d');
    const tm = timer(), barIn = tm.bar;
    const msg = el('div', { class: 'l5-msg' });
    const main = el('button', { type: 'button', class: 'l5-main', 'data-act': 'main', text: '▶ スタート' });
    const panel = el('div', { class: 'l5-panel' });
    rootEl.appendChild(cap.el); rootEl.appendChild(canvas); rootEl.appendChild(tm.el); rootEl.appendChild(el('div', { class: 'l5-row' }, main, msg)); rootEl.appendChild(panel);
    keepFocus(rootEl);
    const saver = L5.saver(DATA.save_key, function () { return S; }, status);

    function toPitch(e) { const b = canvas.getBoundingClientRect(); return cam.inv((e.clientX - b.left) * W / b.width, (e.clientY - b.top) * H / b.height); }
    if (R !== 1) {
      canvas.addEventListener('pointermove', function (e) { target = toPitch(e); keys = {}; });
      canvas.addEventListener('pointerdown', function (e) { target = toPitch(e); keys = {}; });
    }
    const DIR = { arrowup: [1, 0], w: [1, 0], arrowdown: [-1, 0], s: [-1, 0], arrowleft: [0, 1], a: [0, 1], arrowright: [0, -1], d: [0, -1] };
    rootEl.addEventListener('keydown', function (e) {
      e.stopPropagation();
      const k = keyName(e);
      if (DIR[k] && R !== 1) { e.preventDefault(); keys[k] = 1; }
      else if ((e.key === 'Enter' || e.key === ' ') && e.target === rootEl && !main.classList.contains('l5-hide')) { e.preventDefault(); main.click(); }
    });
    rootEl.addEventListener('keyup', function (e) { e.stopPropagation(); delete keys[keyName(e)]; });
    function aim() {
      if (R === 1) return null;
      let dx = 0, dy = 0, any = false;
      for (const k in keys) { dx += DIR[k][0]; dy += DIR[k][1]; any = true; }
      if (any) { if (!dx && !dy) return null; const n = Math.sqrt(dx * dx + dy * dy); return [s.me[0] + dx / n * 8, s.me[1] + dy / n * 8]; }
      return target;
    }
    main.addEventListener('click', function () {
      s = Sim.m3Init(); acc = 0; ready = 1.0; after = 0; map = Sim.chanceMap(s); now = Sim.m3Options(s); phase = 'ready';
      rootEl.focus({ preventScroll: true });
      setUI();
    });
    function done() {
      const c = s.commit;
      const t = { at: new Date().toISOString(), t: c.t, action: c.action, why: c.why, value: c.value, state: c.state, student: r2(c.student), near: s.near, steps: s.steps };
      S.tries.push(t); S.n_tries++;
      if (!S.best || t.value > S.best.value) S.best = t;
      if (S.tries.length > 10) S.tries = S.tries.slice(-10);
      phase = 'result'; after = 0;
      saver.touch(); setUI();
    }
    const what = function (t) { return t.action === 'lost' ? 'A がボールを取られた' : t.action === 'pass' ? 'A が B にパス' : 'A がシュート'; };
    // 合格した回の理由．その回の記録（決めた瞬間の全員の場所）で本当にそうなっていたときだけ，文にする：
    // あなたについて来た相手が「B が走りこむ場所」から 7 m 以上はなれ（B が走りこむ条件と同じ），B がそこへ 3 m 以上近づいていた
    function reason(t) {
      if (!t || t.action !== 'pass' || !t.state) return '';
      const d3 = Sim.dist(t.state.opps[1], M.TC), b = Sim.dist(t.state.mates[0], M.TC);
      if (d3 <= 7 || b >= B0 - 3) return '';
      return 'あなたについて来た相手が，B の走りこむ場所から ' + d3.toFixed(0) + ' m はなれたので，B がゴールの前でパスを受けられました．';
    }
    function setUI() {
      show(main, phase === 'idle' || phase === 'result');
      main.textContent = phase === 'idle' ? '▶ スタート' : 'もう一度';
      panel.textContent = ''; msg.textContent = '';
      if (phase === 'idle') msg.textContent = R === 1 ? 'この Round は，見るだけです．「▶ スタート」を押そう．' : 'マウスを動かすと，あなた（黄色い輪）がそこへ走ります．矢印キーでも動けます' + CLICK + '．';
      else if (phase === 'ready') msg.textContent = 'よーい…';
      else if (phase === 'play') msg.textContent = R === 1 ? '見ていよう' : R === 2 ? 'ボールを追いかけよう！' : '走って，味方を助けよう！';
      if (phase === 'result' || (phase === 'idle' && S.tries.length)) {
        const t = S.tries[S.tries.length - 1];
        if (phase === 'result') msg.textContent = what(t) + (t.action === 'pass' ? '（パスが通る確率 ' + pct(Sim.m3Value(t.state).detail.pass_l.first) + '）' : '') + '　→　得点の見こみ ' + pct(t.value);
        if (R === 3) {
          const ok = S.best && S.best.value >= M.PASS_LINE;
          panel.appendChild(el('div', { class: 'l5-verdict ' + (ok ? 'l5-ok' : 'l5-ng'), 'data-verdict': ok ? 'ok' : 'ng',
            text: ok ? '合格！　いちばんよい回の得点の見こみ ' + pct(S.best.value) + '（合格は ' + pct(M.PASS_LINE) + ' 以上）．' + reason(S.best)
                     : 'いちばんよい回で ' + pct(S.best ? S.best.value : 0) + '．合格は ' + pct(M.PASS_LINE) + ' 以上です．走る場所を変えてみよう．' }));
          if (!ok && S.n_tries >= 2) panel.appendChild(el('div', { class: 'l5-verdict l5-info', 'data-hint': '', text: 'ヒント：あなたが動くと，近くの相手もついて来ます．相手をゴールの前から連れ出そう．' }));
        } else if (R === 2 && phase === 'result') {       // 何が起きたかを，その回の記録から言う
          const text = t.action === 'lost' ? 'あなたについて来た相手も，ボールの近くに来ました（A から ' + Sim.dist(t.state.opps[1], t.state.me).toFixed(1) + ' m）．A は，ボールを取られました．'
            : 'A は，ボールを取られませんでした．もっとボールの近くまで追いかけると，どうなるでしょう？';
          panel.appendChild(el('div', { class: 'l5-verdict l5-info', 'data-verdict': 'info', text: text }));
        }
        if (phase === 'result' && t.action !== 'lost') panel.appendChild(el('div', { class: 'l5-note', text: t.action === 'pass' ? '矢印：実線 = パス，点線 = そのあとのシュート' : '矢印：実線 = シュート' }));
        const first = S.n_tries - S.tries.length;
        panel.appendChild(table(['回', 'どうなった', '得点の見こみ'], S.tries.map(function (q, i) { return [String(first + i + 1), what(q), pct(q.value)]; })));
      }
      stage.kick();
    }
    // 絵の上だけ：「あなた」の丸が，ほかの選手の丸とかさならないように，少しずらす（モデルの中の場所は変えない）
    function apart(me, others, min) {
      let p = me.slice();
      for (let k = 0; k < 3; k++) others.forEach(function (o) {
        const dx = p[0] - o[0], dy = p[1] - o[1], d = Math.sqrt(dx * dx + dy * dy);
        if (d < min) p = d < 1e-6 ? [o[0] - min, o[1]] : [o[0] + dx / d * min, o[1] + dy / d * min];
      });
      return p;
    }
    // 四角（まん中 cx, cy，大きさ w, h）が，丸（[x, y, 半径]）のいくつと重なるか．絵の外に出るときは，大きな数を足す
    function hits(cx, cy, w, h, discs) {
      let cost = (cx - w / 2 < 8 || cx + w / 2 > W - 8 || cy - h / 2 < 8 || cy + h / 2 > H - 8) ? 10 : 0;
      discs.forEach(function (d) {
        const nx = Math.max(cx - w / 2, Math.min(d[0], cx + w / 2)), ny = Math.max(cy - h / 2, Math.min(d[1], cy + h / 2));
        if ((d[0] - nx) * (d[0] - nx) + (d[1] - ny) * (d[1] - ny) < (d[2] + 6) * (d[2] + 6)) cost += 1;
      });
      return cost;
    }
    // 札を，選手の丸をかくさない場所に置く（anchor のまわりの 8 か所から，かさなりがいちばん少ない所）．discs = [[x, y, 半径], …]（絵の座標）
    function tagBeside(text, anchor, discs) {
      const size = 24 * D.text.s, Rp = D.discR(cam), a = cam.pt(anchor[0], anchor[1]);
      ctx.font = '700 ' + size + 'px ' + D.FONT;
      const w = ctx.measureText(text).width + size * 0.7, h = size * 1.35, gx = Rp + 14 + w / 2, gy = Rp + 14 + h / 2;
      let best = null, bc = Infinity;
      [[-gx, 0], [0, -gy], [0, gy], [gx, 0], [-gx, -gy], [-gx, gy], [gx, -gy], [gx, gy]].forEach(function (o) {
        const cost = hits(a[0] + o[0], a[1] + o[1], w, h, discs);
        if (cost < bc) { bc = cost; best = [a[0] + o[0], a[1] + o[1]]; }
      });
      D.tag(ctx, best[0], best[1] + h / 2, text, D.COL.bad, '#fff', 24, '#fff');
    }
    function draw() {
      fit(canvas);
      const c = s.commit;
      let ball = [s.ball[0], s.ball[1], 0], pB = s.B;
      if (c && c.action !== 'lost') {                // A の手を，ボールの動きで見せる（パスなら，B も受ける場所へ走る）
        const to = c.action === 'pass' ? c.detail.pass_l.to : [C.HALF_L, 0], k = Math.min(1, after / 0.7);
        ball = [c.state.ball[0] + (to[0] - c.state.ball[0]) * k, c.state.ball[1] + (to[1] - c.state.ball[1]) * k, 0];
        if (c.action === 'pass') pB = [s.B[0] + (to[0] - s.B[0]) * k, s.B[1] + (to[1] - s.B[1]) * k];
      }
      const Rp = D.discR(cam), me = apart(s.me, [s.A, pB, s.D1, s.D3, s.K], 2 * Rp / cam.k + 0.3);
      const px = function (p) { const q = cam.pt(p[0], p[1]); return [q[0], q[1], Rp]; };
      const others = [s.A, pB, s.D1, s.D3, s.K].map(px);
      // 「あなた」の札は，ふつうは丸の下．そこにほかの選手がいるときは，上，左，右のうち，空いている所に出す
      let at = 'down', bc = Infinity, box = null;
      ['down', 'up', 'left', 'right'].forEach(function (a) {
        const b = D.meLabelBox(ctx, cam, me, 'あなた', a), cost = hits(b.cx, b.cy, b.w, b.h, others);
        if (cost < bc) { bc = cost; at = a; box = b; }
      });
      const list = [{ p: me, kind: 'me', label: 'あなた', ring: true, labelAt: at }, { p: s.A, kind: 'mate', label: 'A' }, { p: pB, kind: 'mate', label: 'B' }, { p: s.D1, kind: 'opp' }, { p: s.D3, kind: 'opp' }, { p: s.K, kind: 'keeper' }];
      D.scene(ctx, cam, list, ball, function () {
        D.heat(ctx, cam, map);
        const t = aim();
        if (phase === 'play' && t) { const a = cam.pt(me[0], me[1]), b = cam.pt(t[0], t[1]); ctx.strokeStyle = 'rgba(255,255,255,0.8)'; ctx.lineWidth = 2; ctx.setLineDash([6, 6]); ctx.beginPath(); ctx.moveTo(a[0], a[1]); ctx.lineTo(b[0], b[1]); ctx.stroke(); ctx.setLineDash([]); }
        if (c && c.action === 'pass') { D.arrow(ctx, cam, c.state.ball, c.detail.pass_l.to, D.COL.good, 7); D.arrow(ctx, cam, c.detail.pass_l.to, [C.HALF_L, 0], D.COL.good, 5, [9, 8]); }
        if (c && c.action === 'shoot') D.arrow(ctx, cam, c.state.ball, [C.HALF_L, 0], D.COL.good, 7);
      });
      if (c && c.action === 'lost') tagBeside('ボールを取られた', s.A, others.concat([px(me), [box.cx, box.cy, box.w / 2]]));
      const v = c ? c.value : Math.max(now.shoot, now.pass);
      cap.set((c ? (c.action === 'lost' ? 'ボールを取られた：得点の見こみ ' : 'A が決めた：得点の見こみ ') : '今の得点の見こみ ') + pct(v), '黄色 = 味方がパスを受けて，シュートしやすい場所');
    }
    const stage = Stage(rootEl, function (dt) {
      if (phase === 'ready') { ready -= dt * quick; if (ready <= 0) { phase = 'play'; setUI(); } }
      else if (phase === 'play') {
        acc += dt * quick;
        while (acc >= M.DT && !s.done) { Sim.m3Step(s, aim()); acc -= M.DT; if (s.steps % 3 === 0 || s.done) map = Sim.chanceMap(s); }
        now = Sim.m3Options(s);
        if (s.done) done();
      } else if (phase === 'result') after += dt * quick;
      const k = phase === 'play' ? Math.max(0, 1 - s.t / M.T) : phase === 'ready' ? 1 : 0;
      barIn.style.transform = 'scaleX(' + k.toFixed(4) + ')';
      draw();
      return phase === 'ready' || phase === 'play' || (phase === 'result' && after < 0.9);
    });
    setUI();
    draw();                                        // はじめの絵と，絵の上の説明は，すぐに出す（次のフレームを待たない）
    return {
      mode: 'm3', quick: function (k) { quick = k; }, flush: function () { return saver.flush(); },
      toPage: function (x, y) { const b = canvas.getBoundingClientRect(), p = cam.pt(x, y); return [b.left + p[0] * b.width / W, b.top + p[1] * b.height / H]; },
      state: function () { return { mode: 'm3', phase: phase, t: s.t, me: s.me.slice(), ball: s.ball.slice(), D3: s.D3.slice(), commit: s.commit ? { action: s.commit.action, value: s.commit.value, why: s.commit.why } : null,
                                    tries: S.tries.length, n_tries: S.n_tries, best: S.best ? S.best.value : null, now: Math.max(now.shoot, now.pass) }; },
    };
  }

  // ═════════════════════ オープニング：テレビの前から，選手の視点へ ═════════════════════
  function modeOpening(rootEl, DATA, MEDIA) {
    const sc = DATA.scene, W1 = { speed: 1, defenders: 2 };
    let phase = 'video', t = 0, quick = 1;
    shell(rootEl, DATA);
    const video = el('video', { playsinline: '', preload: 'auto', src: MEDIA.video });
    video.muted = true;
    const play = el('button', { type: 'button', class: 'l5-play', 'data-act': 'play', text: '▶ 再生' });
    const vbox = el('div', { class: 'l5-video' }, video, play);
    const bubbles = el('div', { class: 'l5-bubbles' });
    const bs = DATA.bubbles.map(function (b) { const x = el('div', { class: 'l5-bubble' }, el('span', { class: 'l5-who', text: 'テレビの前の声' }), b.text); bubbles.appendChild(x); return x; });
    const top = el('div', { class: 'l5-open' }, vbox, bubbles);
    const cap = caption();
    show(cap.el, false);
    const canvas = el('canvas', { width: W, height: H, class: 'l5-canvas l5-hide' }), ctx = canvas.getContext('2d');
    const line = el('div', { class: 'l5-big l5-hide', text: DATA.line });
    const main = el('button', { type: 'button', class: 'l5-main l5-hide', 'data-act': 'main', text: '▶ 選手の視点で見る' });
    const again = el('button', { type: 'button', class: 'l5-sub l5-hide', 'data-act': 'again', text: 'はじめから見る' });
    rootEl.appendChild(top); rootEl.appendChild(cap.el); rootEl.appendChild(canvas); rootEl.appendChild(line); rootEl.appendChild(el('div', { class: 'l5-row' }, main, again));
    rootEl.addEventListener('keydown', function (e) { e.stopPropagation(); });
    play.addEventListener('click', function () { show(play, false); video.currentTime = 0; const p = video.play(); if (p && p.catch) p.catch(function () { show(play, true); }); });
    video.addEventListener('timeupdate', function () { DATA.bubbles.forEach(function (b, i) { if (video.currentTime >= b.at) bs[i].classList.add('l5-on'); }); });
    const ended = function () { bs.forEach(function (b) { b.classList.add('l5-on'); }); show(line, true); show(main, true); };
    video.addEventListener('ended', ended);
    video.addEventListener('error', function () { show(play, false); vbox.appendChild(el('div', { class: 'l5-note', text: '映像を読みこめませんでした．' })); ended(); });
    main.addEventListener('click', function () {
      video.pause(); show(top, false); show(cap.el, true); show(canvas, true); show(main, false); show(again, false);
      line.textContent = DATA.line; phase = 'fly'; t = 0; stage.kick();
    });
    again.addEventListener('click', function () {
      phase = 'video'; show(cap.el, false); show(canvas, false); show(top, true); show(again, false); show(main, false); show(line, false); show(play, true);
      bs.forEach(function (b) { b.classList.remove('l5-on'); }); line.textContent = DATA.line;
    });
    const FLY = 4.0, RUN = 2.6, TAU0 = 0.6;
    function draw() {
      fit(canvas);
      const tau = TAU0 + (phase === 'fly' ? 0 : Math.min(RUN, t));
      const st = Sim.stateAt(sc, tau, false, W1), h = Sim.heading(st);
      let k = phase === 'fly' ? Math.min(1, t / FLY) : 1;
      k = k * k * (3 - 2 * k);
      const sm = function (x) { x = Math.max(0, Math.min(1, x)); return x * x * (3 - 2 * x); };
      const eye = [st.me[0], st.me[1], 1.7], look = [st.me[0] + 30 * Math.cos(h), st.me[1] + 30 * Math.sin(h), -1.3], mid = [st.me[0], st.me[1], 1.0];
      const pos = [TV.pos[0] + (eye[0] - TV.pos[0]) * k, TV.pos[1] + (eye[1] - TV.pos[1]) * k, TV.pos[2] + (eye[2] - TV.pos[2]) * k];
      const k1 = sm(k / 0.55), k2 = sm((k - 0.45) / 0.55);                 // はじめは「あなた」を見ながら近づき，最後に前を向く
      const a1 = [TV.at[0] + (mid[0] - TV.at[0]) * k1, TV.at[1] + (mid[1] - TV.at[1]) * k1, TV.at[2] + (mid[2] - TV.at[2]) * k1];
      const at = [a1[0] + (look[0] - a1[0]) * k2, a1[1] + (look[1] - a1[1]) * k2, a1[2] + (look[2] - a1[2]) * k2];
      const cam = D.lookAt(W, H, pos, at, TV.fov + (60 - TV.fov) * k);
      D.scene(ctx, cam, ents(st, { hideMe: k > 0.9 }), st.ball.concat([0]));
      cap.set(k < 1 ? 'テレビのカメラ　→　選手の目' : '選手の視点（視野 60° = 正面から左右 30° まで）');
    }
    const stage = Stage(rootEl, function (dt) {
      if (phase === 'fly') { t += dt * quick; if (t >= FLY) { phase = 'run'; t = 0; } }
      else if (phase === 'run') { t += dt * quick; if (t >= RUN) { phase = 'end'; line.textContent = DATA.end; show(again, true); } }
      if (phase !== 'video') draw();
      return phase === 'fly' || phase === 'run';
    });
    return { mode: 'opening', quick: function (k) { quick = k; }, flush: function () { return Promise.resolve(null); }, state: function () { return { mode: 'opening', phase: phase, t: t, bubbles: bs.filter(function (b) { return b.classList.contains('l5-on'); }).length }; } };
  }

  L5.start = function (id, DATA, MEDIA) {
    const rootEl = document.getElementById('l5-' + id);
    const mode = { m1: modeM1, m2: modeM2, m3: modeM3, opening: modeOpening }[DATA.mode];
    const api = mode(rootEl, DATA, MEDIA || {});
    api.ready = true; api.root = rootEl;
    L5.widgets[id] = api;
    return api;
  };
})(typeof self !== 'undefined' ? self : this);
