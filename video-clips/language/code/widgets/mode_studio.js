// Final：映像，実況者，ことば，字幕の形を選び，AI に実況を作らせて，字幕つきの動画にする（ダウンロードもできる）．
// 状態：{clip, persona, own, lang, style, title, lines: [...], n_edits}
(function (root) {
  'use strict';
  root.L4.modes.studio = function (ctx) {
    const D = ctx.DATA, el = ctx.el, W = 1280, H = 720, NL = D.lines;
    const FONT = '"Hiragino Sans", "Hiragino Kaku Gothic ProN", "Noto Sans JP", "Noto Sans CJK JP", "Yu Gothic UI", Meiryo, sans-serif';
    const STYLES = [['band', '下に字幕'], ['bubble', 'ふきだし'], ['news', 'ニュース速報']];
    const S = { clip: D.clips[0].clip, persona: D.personas[0].k, own: '', lang: D.langs[0].k, style: 'band', title: '', lines: [], n_edits: 0 };
    if (D.state && typeof D.state === 'object') {
      const st = D.state;
      if (D.clips.some(c => c.clip === st.clip)) S.clip = st.clip;
      if (st.persona === 'own' || D.personas.some(p => p.k === st.persona)) S.persona = st.persona;
      if (D.langs.some(x => x.k === st.lang)) S.lang = st.lang;
      if (STYLES.some(x => x[0] === st.style)) S.style = st.style;
      S.own = String(st.own || ''); S.title = String(st.title || '');
      if (Array.isArray(st.lines)) S.lines = st.lines.slice(0, NL).map(x => String(x || ''));
      S.n_edits = st.n_edits || 0;
    }
    while (S.lines.length < NL) S.lines.push('');
    const saver = ctx.saver(() => S);
    const touch = () => { S.n_edits++; saver.touch(); };

    const main = el('div', 'l4-main', null, ctx.body);
    const col = el('div', 'l4-col', null, main);
    const cv = el('canvas', 'l4-cv', null, col);
    cv.width = W; cv.height = H;
    const g = cv.getContext('2d');
    const v = el('video', null, null, col);
    v.muted = true; v.playsInline = true; v.setAttribute('playsinline', ''); v.preload = 'auto';
    v.style.cssText = 'position:absolute;width:4px;height:4px;opacity:0.01;pointer-events:none';
    col.style.position = 'relative';
    const ctl = el('div', 'l4-row', null, col);
    const playBtn = ctx.btn(ctl, '▶ 再生', 'l4-act', () => { if (rec.on) return; if (v.paused) { if (v.ended) v.currentTime = 0; play(); } else v.pause(); });
    const recBtn = ctx.btn(ctl, '⬇ 動画をつくる', '', () => record());
    const dlBox = el('span', null, null, ctl);
    const recNote = el('div', 'l4-note', null, col);

    const side = el('div', 'l4-side', null, main);
    function card(title) { const c = el('div', 'l4-card', null, side); el('div', 'l4-h', title, c); return c; }
    const c1 = card('1　映像');
    const thumbs = el('div', 'l4-thumbs', null, c1), thumbBtn = {};
    D.clips.forEach(c => {
      const b = thumbBtn[c.clip] = el('button', 'l4-thumb', null, thumbs);
      b.type = 'button';
      const im = el('img', null, null, b);
      im.alt = c.label;
      ctx.media('thumb_' + c.clip).then(u => { im.src = u; });
      el('span', null, c.label, b);
      b.addEventListener('click', () => { if (rec.on || S.clip === c.clip) return; S.clip = c.clip; S.lines = S.lines.map(() => ''); S.title = ''; fill(); load(); refresh(); touch(); });
    });
    const c2 = card('2　実況者');
    const pRow = el('div', 'l4-row', null, c2), pBtn = {};
    pRow.style.marginTop = '0';
    D.personas.forEach(p => { pBtn[p.k] = ctx.btn(pRow, p.label, '', () => { S.persona = p.k; refresh(); touch(); }); });
    const ownRow = el('div', 'l4-row', null, c2);
    pBtn.own = ctx.btn(ownRow, '自分で決める：', '', () => { S.persona = 'own'; refresh(); touch(); own.focus(); });
    const own = el('input', 'l4-in l4-grow', null, ownRow);
    own.type = 'text'; own.maxLength = D.own_max || 120; own.placeholder = '例：宇宙人，戦国時代の武士'; own.value = S.own;
    own.addEventListener('input', () => { S.own = own.value; S.persona = 'own'; refresh(); touch(); });
    own.addEventListener('keydown', e => e.stopPropagation());
    const c3 = card('3　ことばと，字幕の形');
    const lRow = el('div', 'l4-row', null, c3), lBtn = {};
    lRow.style.marginTop = '0';
    D.langs.forEach(x => { lBtn[x.k] = ctx.btn(lRow, x.label, '', () => { S.lang = x.k; refresh(); touch(); }); });
    const sRow = el('div', 'l4-row', null, c3), sBtn = {};
    STYLES.forEach(x => { sBtn[x[0]] = ctx.btn(sRow, x[1], '', () => { S.style = x[0]; refresh(); touch(); paint(); }); });
    const c4 = card('4　AI に実況を作らせる');
    const goRow = el('div', 'l4-row', null, c4);
    goRow.style.marginTop = '0';
    const goBtn = ctx.btn(goRow, '実況を作る', 'l4-go', () => make('lines'));
    const titleBtn = ctx.btn(goRow, 'タイトルも作る', '', () => make('title'));
    const waitEl = el('div', 'l4-wait', null, c4);
    el('div', 'l4-k', 'タイトル（自分で直してもよい）', c4);
    const titleIn = el('input', 'l4-in', null, c4);
    titleIn.type = 'text'; titleIn.maxLength = 40;
    titleIn.addEventListener('input', () => { S.title = titleIn.value; touch(); paint(); });
    titleIn.addEventListener('keydown', e => e.stopPropagation());
    el('div', 'l4-k', '実況（はじめ → まん中 → おわり．自分で直してもよい）', c4);
    const lineIn = [];
    for (let k = 0; k < NL; k++) {
      const t = el('textarea', 'l4-in', null, c4);
      t.rows = 2; t.maxLength = 80; t.style.marginBottom = '6px'; t.style.display = 'block';
      t.addEventListener('input', () => { S.lines[k] = t.value; touch(); paint(); });
      t.addEventListener('keydown', e => e.stopPropagation());
      lineIn.push(t);
    }
    function fill() { titleIn.value = S.title; lineIn.forEach((t, k) => { t.value = S.lines[k] || ''; }); }
    function refresh() {
      Object.keys(thumbBtn).forEach(k => thumbBtn[k].classList.toggle('l4-on', k === S.clip));
      Object.keys(pBtn).forEach(k => pBtn[k].classList.toggle('l4-on', k === S.persona));
      Object.keys(lBtn).forEach(k => lBtn[k].classList.toggle('l4-on', k === S.lang));
      Object.keys(sBtn).forEach(k => sBtn[k].classList.toggle('l4-on', k === S.style));
      ctx.root.setAttribute('data-l4-made', S.lines.some(x => x) ? '1' : '0');
    }
    function make(what) {
      if (ctx.busy() || rec.on) return null;
      goBtn.disabled = titleBtn.disabled = true;
      return ctx.ask('final', { clip: S.clip, persona: S.persona, text: S.own, lang: S.lang, what: what }, waitEl).then(r => {
        goBtn.disabled = titleBtn.disabled = false;
        if (!r) return null;
        if (r.what === 'title') S.title = r.title; else S.lines = r.lines.slice(0, NL);
        fill(); refresh(); touch(); dropFilm();
        if (v.paused) { v.currentTime = 0; play(); }
        return r;
      });
    }

    // ── 描く
    function wrap(text, maxW, maxLines) {
      const out = [];
      let cur = '';
      for (const ch of Array.from(String(text))) {
        if (g.measureText(cur + ch).width > maxW && cur) { out.push(cur); cur = ch; } else cur += ch;
      }
      if (cur) out.push(cur);
      if (out.length > maxLines) { out.length = maxLines; out[maxLines - 1] = out[maxLines - 1].slice(0, -1) + '…'; }
      return out;
    }
    function rr(x, y, w, h, r) { g.beginPath(); g.moveTo(x + r, y); g.arcTo(x + w, y, x + w, y + h, r); g.arcTo(x + w, y + h, x, y + h, r); g.arcTo(x, y + h, x, y, r); g.arcTo(x, y, x + w, y, r); g.closePath(); }
    function paint() {
      g.fillStyle = '#101214'; g.fillRect(0, 0, W, H);
      if (v.readyState >= 2) { try { g.drawImage(v, 0, 0, W, H); } catch (e) { /* まだ読めない */ } }
      const dur = v.duration || 1, t = v.currentTime || 0;
      const line = S.lines[Math.min(NL - 1, Math.floor(t / dur * NL))] || '';
      g.textBaseline = 'middle'; g.textAlign = 'center';
      if (S.style === 'news') {
        g.fillStyle = 'rgba(255,255,255,.94)'; g.fillRect(0, H - 96, W, 96);
        g.fillStyle = '#C5221F'; g.fillRect(0, H - 96, 150, 96);
        g.font = '700 40px ' + FONT; g.fillStyle = '#fff'; g.fillText('速報', 75, H - 46);
        g.textAlign = 'left'; g.fillStyle = '#101214'; g.font = '700 38px ' + FONT;
        const L = wrap(line, W - 200, 2);
        L.forEach((s, k) => g.fillText(s, 174, H - 48 + (k - (L.length - 1) / 2) * 42));
        if (S.title) {
          g.font = '700 34px ' + FONT;
          const w = Math.min(W - 80, g.measureText(S.title).width + 44);
          g.fillStyle = '#174EA6'; g.fillRect(40, 36, w, 60);
          g.fillStyle = '#fff'; g.fillText(wrap(S.title, w - 40, 1)[0] || '', 62, 67);
        }
        return;
      }
      if (line && S.style === 'band') {
        g.font = '700 44px ' + FONT;
        const L = wrap(line, W - 160, 2), lh = 56, bh = L.length * lh + 24, bw = Math.max.apply(null, L.map(s => g.measureText(s).width)) + 56;
        g.fillStyle = 'rgba(0,0,0,.72)'; rr((W - bw) / 2, H - 44 - bh, bw, bh, 10); g.fill();
        g.fillStyle = '#fff';
        L.forEach((s, k) => g.fillText(s, W / 2, H - 44 - bh + 12 + lh / 2 + k * lh));
      }
      if (line && S.style === 'bubble') {
        g.font = '800 42px ' + FONT;
        const L = wrap(line, 760, 3), lh = 54, bh = L.length * lh + 36, bw = Math.max.apply(null, L.map(s => g.measureText(s).width)) + 64, x = 48, y = 40;
        g.fillStyle = '#fff'; g.strokeStyle = '#101214'; g.lineWidth = 6;
        rr(x, y, bw, bh, 28); g.fill(); g.stroke();
        g.beginPath(); g.moveTo(x + 70, y + bh - 3); g.lineTo(x + 54, y + bh + 40); g.lineTo(x + 122, y + bh - 3); g.closePath(); g.fill();
        g.beginPath(); g.moveTo(x + 70, y + bh); g.lineTo(x + 54, y + bh + 40); g.lineTo(x + 122, y + bh); g.stroke();
        g.fillStyle = '#101214'; g.textAlign = 'left';
        L.forEach((s, k) => g.fillText(s, x + 32, y + 18 + lh / 2 + k * lh));
        g.textAlign = 'center';
      }
      if (S.title && t < 1.8) {
        g.font = '800 58px ' + FONT;
        const L = wrap(S.title, W - 240, 2), lh = 74, bh = L.length * lh + 40;
        g.fillStyle = 'rgba(16,18,20,.78)'; g.fillRect(0, (H - bh) / 2, W, bh);
        g.fillStyle = '#fff';
        L.forEach((s, k) => g.fillText(s, W / 2, (H - bh) / 2 + 20 + lh / 2 + k * lh));
      }
    }
    let raf = null;
    function loop() { raf = null; if (ctx.gone) return; paint(); if (!v.paused && !v.ended) raf = requestAnimationFrame(loop); }
    function play() { const p = v.play(); if (p && p.catch) p.catch(() => {}); }
    v.addEventListener('play', () => { playBtn.textContent = '⏸ 止める'; if (!raf) raf = requestAnimationFrame(loop); });
    v.addEventListener('pause', () => { playBtn.textContent = '▶ 再生'; paint(); });
    v.addEventListener('ended', () => { playBtn.textContent = '▶ 再生'; paint(); if (rec.on) setTimeout(recStop, 250); });
    v.addEventListener('seeked', paint);
    v.addEventListener('loadeddata', paint);
    let loadSeq = 0;
    function load() {
      const mine = ++loadSeq;
      dropFilm();
      v.pause();
      ctx.media(S.clip).then(u => { if (mine === loadSeq && !ctx.gone) { v.src = u; v.load(); } });
    }

    // ── 動画のファイルにする（画面のキャンバスを，はじめから最後まで録画する）
    const rec = { on: false, mr: null, chunks: [], url: null, name: null, size: 0, err: null };
    const TYPES = ['video/mp4;codecs=avc1.42E01E', 'video/webm;codecs=vp9', 'video/webm;codecs=vp8', 'video/webm'];
    function dropFilm() { if (rec.url) { URL.revokeObjectURL(rec.url); rec.url = null; } dlBox.textContent = ''; recNote.textContent = ''; }
    function record() {
      if (rec.on || ctx.busy()) return;
      if (!root.MediaRecorder || !cv.captureStream) { recNote.textContent = 'このブラウザでは，動画のファイルを作れません（Chrome で開こう）．'; return; }
      dropFilm();
      const type = root.MediaRecorder.isTypeSupported ? (TYPES.find(t => root.MediaRecorder.isTypeSupported(t)) || '') : '';
      try {
        rec.mr = new root.MediaRecorder(cv.captureStream(30), type ? { mimeType: type, videoBitsPerSecond: 6e6 } : { videoBitsPerSecond: 6e6 });
      } catch (e) { rec.err = String(e); recNote.textContent = '動画のファイルを作れませんでした．'; return; }
      rec.on = true; rec.chunks = []; rec.err = null;
      rec.mr.ondataavailable = e => { if (e.data && e.data.size) rec.chunks.push(e.data); };
      rec.mr.onstop = () => {
        const blob = new Blob(rec.chunks, { type: rec.mr.mimeType || type || 'video/webm' });
        rec.on = false; rec.size = blob.size; rec.url = URL.createObjectURL(blob);
        rec.name = 'L4_実況_' + S.clip + (/mp4/.test(blob.type) ? '.mp4' : '.webm');
        recBtn.disabled = false; recBtn.textContent = '⬇ 動画をつくる';
        const a = el('a', 'l4-b l4-go', '⬇ ダウンロード', dlBox);
        a.href = rec.url; a.download = rec.name;
        a.style.cssText = 'display:inline-block;text-decoration:none;font-size:16px;padding:9px 18px;border-radius:6px;background:#17663a;color:#fff;font-weight:600';
        recNote.textContent = 'できました．「⬇ ダウンロード」で保存して，みんなに見せよう．';
      };
      recBtn.disabled = true; recBtn.textContent = '録画中…';
      recNote.textContent = '映像を，はじめから最後まで録画しています（このタブを開いたままにしよう）．';
      v.loop = false; v.pause(); v.currentTime = 0;
      const start = () => { v.removeEventListener('seeked', start); try { rec.mr.start(); } catch (e) { rec.on = false; rec.err = String(e); return; } play(); };
      if (v.currentTime === 0 && !v.seeking) start(); else v.addEventListener('seeked', start);
    }
    function recStop() { if (rec.on && rec.mr && rec.mr.state !== 'inactive') rec.mr.stop(); }

    fill(); refresh(); load();
    ctx.onGone = () => { if (raf) cancelAnimationFrame(raf); recStop(); };
    return { state: () => S, make: make, record: record, flush: () => saver.flush(), rec: () => ({ on: rec.on, url: !!rec.url, name: rec.name, size: rec.size, err: rec.err }),
             ready: () => v.readyState >= 2, time: () => v.currentTime, paint: paint };
  };
})(window);
