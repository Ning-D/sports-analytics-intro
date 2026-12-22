// Mission 3：映像を編集して，AI に同じ質問をする．映像は，フレームを並べた 1 枚の画像（スプライト）から描くので，どんな順番でもなめらかに再生できる．
// 編集したあとの並び seq（スプライトの番号のリスト）を Python に送り，Python がそこから等間隔にフレームを選んで AI にわたす．
// 状態：{trials: [{desc, edited, n, len, ai, ai_text, truth, fooled, src}], n_edits}
(function (root) {
  'use strict';
  root.L4.modes.edit = function (ctx) {
    const D = ctx.DATA, el = ctx.el, L4 = root.L4;
    const SP = D.clip.sprite, N = SP.n, FPS = D.clip.fps / SP.step, tools = D.tools;
    const has = t => tools.indexOf(t) >= 0;
    const S = { trials: [], n_edits: 0 };
    if (D.state && Array.isArray(D.state.trials)) { S.trials = D.state.trials.filter(t => t && t.desc); S.n_edits = D.state.n_edits || 0; }
    const saver = ctx.saver(() => S);
    const E = { time: 'none', perm: null, still: Math.floor(N / 2), repeat: 1, flip: false, cut: null, n: D.n };      // time：none / rev / shuffle / still
    const sec = f => (f * SP.step / D.clip.fps).toFixed(1);

    function base() { const b = []; for (let f = 0; f < N; f++) if (!E.cut || f < E.cut[0] || f > E.cut[1]) b.push(f); return b; }
    function seq() {
      const b = base();
      let s;
      if (E.time === 'still') s = b.map(() => E.still);
      else if (E.time === 'shuffle') { if (!E.perm || E.perm.length !== b.length) E.perm = shuffled(b.length); s = E.perm.map(i => b[i]); }
      else s = E.time === 'rev' ? b.slice().reverse() : b;
      let out = [];
      for (let k = 0; k < E.repeat; k++) out = out.concat(s);
      return out;
    }
    function shuffled(n) {
      const rnd = L4.rand || Math.random, p = [];
      for (let i = 0; i < n; i++) p.push(i);
      for (let i = n - 1; i > 0; i--) { const j = Math.floor(rnd() * (i + 1)); const t = p[i]; p[i] = p[j]; p[j] = t; }
      if (n > 2 && p.every((v, i) => i === 0 || v > p[i - 1])) { const t = p[0]; p[0] = p[n - 1]; p[n - 1] = t; }      // たまたま元の順番になったら，入れかえる
      return p;
    }
    function edited() { return E.time !== 'none' || E.repeat !== 1 || E.flip || !!E.cut; }
    function describe() {
      const p = [];
      if (E.time === 'rev') p.push('逆再生');
      if (E.time === 'shuffle') p.push('シャッフル');
      if (E.time === 'still') p.push('静止画（' + sec(E.still) + ' 秒のフレーム）');
      if (E.repeat !== 1) p.push('くり返し ×' + E.repeat);
      if (E.flip) p.push('左右反転');
      if (E.cut) p.push('カット ' + sec(E.cut[0]) + '〜' + sec(E.cut[1] + 1) + ' 秒');
      if (!p.length) p.push('そのまま');
      if (has('frames')) p.push('AI のフレーム ' + E.n + ' 枚');
      return p.join('，');
    }

    // ── 画面
    const main = el('div', 'l4-main', null, ctx.body);
    const col = el('div', 'l4-col', null, main);
    const cv = el('canvas', 'l4-cv', null, col);
    cv.width = SP.w * 2; cv.height = SP.h * 2;
    const g = cv.getContext('2d');
    const tl = el('canvas', 'l4-tl', null, col);
    const tlNote = el('div', 'l4-k', '↑ 編集したあとの映像（AI にわたすのは，これだけ）．色は，もとの映像での時間（黄 = はじめ，むらさき = おわり）', col);
    tlNote.style.marginTop = '4px';
    let srcTl = null, srcNote = null;
    if (has('cut')) {
      srcTl = el('canvas', 'l4-tl', null, col);
      srcNote = el('div', 'l4-k', '↑ もとの映像．赤いところをカットする（ドラッグで動かす．はしをドラッグで長さを変える）', col);
      srcNote.style.marginTop = '4px';
    }
    const playRow = el('div', 'l4-row', null, col);
    const playBtn = ctx.btn(playRow, '⏸ 止める', '', () => setPlay(!playing));
    const posEl = el('span', 'l4-k', '', playRow);
    posEl.style.margin = '0 0 0 6px';
    const toolBox = el('div', 'l4-tools', null, col);
    const seenEl = el('div', 'l4-seen', null, col);

    const side = el('div', 'l4-side', null, main);
    const card = el('div', 'l4-card', null, side);
    el('div', 'l4-h', 'AI への質問', card);
    el('div', 'l4-t', D.q, card).style.fontWeight = '600';
    if (D.options) D.options.forEach(o => el('div', 'l4-t', o[0] + '：' + o[1], card));
    const askRow = el('div', 'l4-row', null, card);
    const askBtn = ctx.btn(askRow, 'AI に聞く', 'l4-go', () => ask());
    const waitEl = el('div', 'l4-wait', null, card);
    const count = el('div', 'l4-t l4-big', null, side);
    const tableBox = el('div', null, null, side);

    // ── 編集のボタン
    const TB = {};
    function toolRow(label) { const r = el('div', 'l4-row', null, toolBox); const k = el('span', 'l4-k', label, r); k.style.margin = '0 4px 0 0'; return r; }
    function changed() { S.n_edits++; pos = 0; t0 = performance.now(); refreshTools(); drawTl(); if (srcTl) drawSrc(); draw(); }
    if (has('rev') || has('shuffle') || has('still')) {
      const r = toolRow('時間：');
      TB.none = ctx.btn(r, 'そのまま', '', () => { E.time = 'none'; changed(); });
      if (has('rev')) TB.rev = ctx.btn(r, '🔄 逆再生', '', () => { E.time = 'rev'; changed(); });
      if (has('shuffle')) TB.shuffle = ctx.btn(r, '🔀 シャッフル', '', () => { E.time = 'shuffle'; E.perm = null; changed(); });
      if (has('still')) TB.still = ctx.btn(r, '⏸ 静止画', '', () => { E.still = cur(); E.time = 'still'; changed(); }, '今，画面に出ているフレームだけの映像にする');
    }
    if (has('repeat')) {
      const r = toolRow('🔁 くり返し：');
      TB.rep = {};
      D.repeats.forEach(k => { TB.rep[k] = ctx.btn(r, '×' + k, '', () => { E.repeat = k; changed(); }); });
    }
    if (has('flip')) { const r = toolRow('向き：'); TB.flip = ctx.btn(r, '🪞 左右反転', '', () => { E.flip = !E.flip; changed(); }); }
    if (has('cut')) {
      const r = el('div', 'l4-row', null, toolBox);
      TB.cut = ctx.btn(r, '✂️ カット', '', () => { E.cut = E.cut ? null : [Math.floor(N * 0.1), Math.floor(N * 0.1) + Math.max(3, Math.round(N * 0.12))]; changed(); });
    }
    if (has('frames')) {
      const r = toolRow('AI が見るフレームの数：');
      TB.n = {};
      D.frames.forEach(k => { TB.n[k] = ctx.btn(r, k + ' 枚', '', () => { E.n = k; changed(); }); });
    }
    const resetRow = el('div', 'l4-row', null, toolBox);
    if (tools.length < 2 || !has('repeat')) resetRow.style.display = 'none';      // 編集が 1 種類の Round では，「そのまま」やカットのボタンで元にもどせる
    ctx.btn(resetRow, '全部，元にもどす', '', () => { E.time = 'none'; E.perm = null; E.repeat = 1; E.flip = false; E.cut = null; E.n = D.n; changed(); });
    function refreshTools() {
      ['none', 'rev', 'shuffle', 'still'].forEach(k => { if (TB[k]) TB[k].classList.toggle('l4-on', E.time === k); });
      if (TB.rep) Object.keys(TB.rep).forEach(k => TB.rep[k].classList.toggle('l4-on', E.repeat === +k));
      if (TB.flip) TB.flip.classList.toggle('l4-on', E.flip);
      if (TB.cut) TB.cut.classList.toggle('l4-on', !!E.cut);
      if (TB.n) Object.keys(TB.n).forEach(k => TB.n[k].classList.toggle('l4-on', E.n === +k));
      if (srcTl) { srcTl.style.display = E.cut ? 'block' : 'none'; srcNote.style.display = E.cut ? 'block' : 'none'; }
    }

    // ── 再生
    let img = null, playing = true, pos = 0, t0 = performance.now(), raf = null, preview = null;
    function cur() { const s = seq(); return s.length ? s[Math.min(pos, s.length - 1)] : 0; }
    function tile(f) {
      g.setTransform(1, 0, 0, 1, 0, 0);
      g.fillStyle = '#101214'; g.fillRect(0, 0, cv.width, cv.height);
      if (!img) { g.fillStyle = '#fff'; g.font = '30px sans-serif'; g.fillText('映像を読みこみ中…', 24, 52); return; }
      if (E.flip) { g.translate(cv.width, 0); g.scale(-1, 1); }
      g.drawImage(img, (f % SP.cols) * SP.w, Math.floor(f / SP.cols) * SP.h, SP.w, SP.h, 0, 0, cv.width, cv.height);
      g.setTransform(1, 0, 0, 1, 0, 0);
    }
    function draw() {
      const s = seq();
      if (preview != null) tile(preview);
      else if (s.length) tile(s[Math.min(pos, s.length - 1)]);
      posEl.textContent = s.length ? ((pos / FPS).toFixed(1) + ' / ' + (s.length / FPS).toFixed(1) + ' 秒') : '';
      drawHead(s.length);
    }
    function loop(now) {
      raf = null;
      if (ctx.gone) return;
      const s = seq();
      if (playing && s.length) {
        const p = Math.floor((now - t0) / 1000 * FPS) % s.length;
        if (p !== pos || preview != null) { pos = p; preview = null; draw(); }
      }
      raf = requestAnimationFrame(loop);
    }
    function setPlay(on) {
      playing = on;
      if (on) { t0 = performance.now() - pos / FPS * 1000; preview = null; }
      playBtn.textContent = on ? '⏸ 止める' : '▶ 再生';
    }

    // ── 下の帯（編集したあとの映像）
    function hue(f) { const a = N > 1 ? f / (N - 1) : 0; return 'hsl(' + Math.round(55 - 135 * a + (55 - 135 * a < 0 ? 360 : 0)) + ',' + Math.round(88 - 28 * a) + '%,' + Math.round(62 - 26 * a) + '%)'; }
    let tlImg = null;
    function sizeCv(c) { const r = c.getBoundingClientRect(), d = root.devicePixelRatio || 1; const w = Math.max(100, Math.round(r.width * d)), h = Math.round(46 * d); if (c.width !== w || c.height !== h) { c.width = w; c.height = h; } return [w, h, d]; }
    function drawTl() {
      const sz = sizeCv(tl), w = sz[0], h = sz[1], s = seq(), c = tl.getContext('2d');
      c.fillStyle = '#EDEBE4'; c.fillRect(0, 0, w, h);
      for (let k = 0; k < s.length; k++) { c.fillStyle = hue(s[k]); c.fillRect(Math.floor(k * w / s.length), 0, Math.ceil(w / s.length) + 1, h); }
      tlImg = c.getImageData(0, 0, w, h);
      drawHead(s.length);
    }
    function drawHead(len) {
      if (!tlImg || tlImg.width !== tl.width) return;
      const c = tl.getContext('2d');
      c.putImageData(tlImg, 0, 0);
      if (!len) return;
      const x = (pos + 0.5) * tl.width / len;
      c.fillStyle = '#fff'; c.fillRect(x - 3, 0, 6, tl.height);
      c.fillStyle = '#101214'; c.fillRect(x - 1, 0, 2, tl.height);
    }
    function tlPick(e) {
      const r = tl.getBoundingClientRect(), s = seq();
      if (!s.length) return;
      setPlay(false); preview = null;
      pos = Math.max(0, Math.min(s.length - 1, Math.floor((e.clientX - r.left) / r.width * s.length)));
      draw();
    }
    let tlDown = false;
    tl.addEventListener('pointerdown', e => { tlDown = true; tl.setPointerCapture(e.pointerId); tlPick(e); });
    tl.addEventListener('pointermove', e => { if (tlDown) tlPick(e); });
    tl.addEventListener('pointerup', () => { tlDown = false; });

    // ── もとの映像の帯（カットするところ）
    function drawSrc() {
      if (!srcTl || !E.cut) return;
      const sz = sizeCv(srcTl), w = sz[0], h = sz[1], c = srcTl.getContext('2d');
      for (let f = 0; f < N; f++) { c.fillStyle = hue(f); c.fillRect(Math.floor(f * w / N), 0, Math.ceil(w / N) + 1, h); }
      const x0 = E.cut[0] * w / N, x1 = (E.cut[1] + 1) * w / N;
      c.fillStyle = 'rgba(179,38,30,.82)'; c.fillRect(x0, 0, x1 - x0, h);
      c.fillStyle = '#fff'; c.fillRect(x0, 0, 4 * sz[2], h); c.fillRect(x1 - 4 * sz[2], 0, 4 * sz[2], h);
      c.font = '600 ' + Math.round(15 * sz[2]) + 'px sans-serif'; c.textBaseline = 'middle';
      const label = '✂ ' + sec(E.cut[0]) + '〜' + sec(E.cut[1] + 1) + ' 秒';
      if (c.measureText(label).width + 12 * sz[2] < x1 - x0) c.fillText(label, x0 + 8 * sz[2], h / 2);
    }
    if (srcTl) {
      let drag = null;
      const at = e => { const r = srcTl.getBoundingClientRect(); return (e.clientX - r.left) / r.width * N; };
      srcTl.addEventListener('pointerdown', e => {
        if (!E.cut) return;
        srcTl.setPointerCapture(e.pointerId);
        const f = at(e), edge = Math.max(1.5, N * 0.02);
        const mode = Math.abs(f - E.cut[0]) < edge ? 'a' : Math.abs(f - (E.cut[1] + 1)) < edge ? 'b' : (f >= E.cut[0] && f <= E.cut[1] + 1) ? 'm' : 'jump';
        if (mode === 'jump') { const len = E.cut[1] - E.cut[0]; let a = Math.round(f - len / 2); a = Math.max(0, Math.min(N - 1 - len, a)); E.cut = [a, a + len]; drag = { mode: 'm', f: f, cut: E.cut.slice() }; }
        else drag = { mode: mode, f: f, cut: E.cut.slice() };
        setPlay(false); moveCut(e);
      });
      const moveCut = e => {
        if (!drag) return;
        const f = at(e), d = Math.round(f - drag.f), len = drag.cut[1] - drag.cut[0];
        if (drag.mode === 'm') { const a = Math.max(0, Math.min(N - 1 - len, drag.cut[0] + d)); E.cut = [a, a + len]; preview = Math.max(0, Math.min(N - 1, Math.round(f))); }
        else if (drag.mode === 'a') { E.cut = [Math.max(0, Math.min(drag.cut[1] - 1, Math.round(f))), drag.cut[1]]; preview = E.cut[0]; }
        else { E.cut = [drag.cut[0], Math.max(drag.cut[0] + 1, Math.min(N - 1, Math.round(f) - 1))]; preview = E.cut[1]; }
        if (E.cut[1] - E.cut[0] + 1 >= N) E.cut[1] = N - 2;
        drawSrc(); drawTl(); draw();
      };
      srcTl.addEventListener('pointermove', moveCut);
      srcTl.addEventListener('pointerup', () => { if (drag) { drag = null; S.n_edits++; pos = 0; preview = null; setPlay(true); drawTl(); } });
    }

    // ── AI に聞く
    function fmt(v) { return v == null ? '読み取れない' : D.kind === 'count' ? v + ' 回' : String(v); }
    function table() {
      tableBox.textContent = '';
      const fooled = S.trials.filter(t => t.edited && t.fooled === true).length;
      count.textContent = 'AI をだませた回数：' + fooled;
      ctx.root.setAttribute('data-l4-fooled', String(fooled));
      if (!S.trials.length) return;
      const t = el('table', 'l4-tab', null, tableBox), h = el('tr', null, null, t);
      ['編集', 'AI の答え', '正しい答え', '結果'].forEach(x => el('th', null, x, h));
      S.trials.slice().reverse().forEach(tr => {
        const r = el('tr', null, null, t);
        el('td', null, tr.desc, r);
        el('td', 'l4-num', fmt(tr.ai), r);
        el('td', 'l4-num', fmt(tr.truth), r);
        const res = tr.fooled == null ? ['—', ''] : tr.fooled ? [tr.edited ? 'だませた！' : 'そのままでも，まちがえた', 'l4-ng'] : ['AI は正しい', 'l4-ok'];
        el('td', res[1], res[0], r).style.whiteSpace = 'nowrap';
        const r2 = el('tr', null, null, t), td = el('td', 'l4-k', null, r2);
        td.colSpan = 4; td.style.borderTop = '0'; td.style.paddingTop = '0';
        td.textContent = 'AI：' + (tr.ai_text || '');
      });
    }
    function ask() {
      if (ctx.busy()) return;
      const s = seq(), desc = describe(), ed = edited();
      askBtn.disabled = true;
      return ctx.ask('m3', { key: D.key, seq: s, flip: E.flip, n: E.n }, waitEl).then(r => {
        askBtn.disabled = false;
        if (!r) return null;
        S.trials.push({ desc: desc, edited: ed, n: r.n, len: s.length, ai: r.ai, ai_text: r.ai_text, truth: r.truth, fooled: r.fooled, src: r.src, t: Date.now() });
        if (S.trials.length > 30) S.trials.shift();
        S.n_edits++;
        ctx.seen(seenEl, r);
        table(); saver.touch();
        return r;
      });
    }

    ctx.image('sprite').then(im => { img = im; draw(); }, () => { waitEl.classList.add('l4-err'); waitEl.textContent = '映像を読みこめませんでした．このセルをもう一度実行しよう．'; });
    refreshTools(); table();
    requestAnimationFrame(() => { drawTl(); if (srcTl) drawSrc(); draw(); raf = requestAnimationFrame(loop); });
    root.addEventListener('resize', () => { drawTl(); if (srcTl) drawSrc(); });
    ctx.onGone = () => { if (raf) cancelAnimationFrame(raf); };
    return {
      state: () => S, edit: () => JSON.parse(JSON.stringify(E)), seq: seq, describe: describe, ask: ask, flush: () => saver.flush(), ready: () => !!img,
      set: (k, v) => { E[k] = v; if (k === 'time' && v === 'shuffle') E.perm = null; changed(); }, tools: () => TB, pos: () => pos, playing: () => playing,
      srcX: f => { const r = srcTl.getBoundingClientRect(); return [r.left + (f + 0.5) / N * r.width, r.top + r.height / 2]; },
    };
  };
})(window);
