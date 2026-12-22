// L4 の画面（language.html）の共通の道具．画面ごとの中身は mode_*.js（L4.modes.<名前> = function (ctx) {…}）．
(function (root) {
  'use strict';
  const L4 = root.L4 = root.L4 || {};
  L4.widgets = L4.widgets || {};
  L4.modes = L4.modes || {};
  if (L4.fast == null) L4.fast = false;                 // テスト用：true なら，字を 1 字ずつ出さない

  const WHO = { friend: ['🧑', '友達'], me: ['👤', 'あなた'], ai: ['🤖', 'AI'] };
  const MIME = { mp4: 'video/mp4', webm: 'video/webm', jpg: 'image/jpeg', png: 'image/png' };

  function b64bytes(b) { const bin = atob(b), n = bin.length, arr = new Uint8Array(n); for (let k = 0; k < n; k++) arr[k] = bin.charCodeAt(k); return arr; }

  function make(rootEl, ID, DATA, MEDIA) {
    const ctx = { root: rootEl, ID: ID, DATA: DATA, MEDIA: MEDIA, gone: false };
    ctx.body = rootEl.querySelector('.l4-body');
    ctx.statusEl = rootEl.querySelector('.l4-st');
    rootEl.querySelector('.l4-q').textContent = DATA.title || '';
    rootEl.setAttribute('data-l4-mode', DATA.mode);

    ctx.el = function (tag, cls, text, parent) {
      const e = document.createElement(tag);
      if (cls) e.className = cls;
      if (text != null) e.textContent = text;
      if (parent) parent.appendChild(e);
      return e;
    };
    ctx.btn = function (parent, text, cls, onclick, title) {
      const b = ctx.el('button', 'l4-b' + (cls ? ' ' + cls : ''), text, parent);
      b.type = 'button';
      if (title) b.title = title;
      if (onclick) b.addEventListener('click', onclick);
      return b;
    };

    // ── 映像と画像：MEDIA は data URL（先生の手元）か https の URL（Colab：課程のリポジトリ）．
    //    URL は fetch して Blob にする．fetch できないときは，Python から少しずつ受けとる．それもだめなら，URL をそのまま使う
    const blobs = {};
    function mimeOf(key) {
      const name = (DATA.media_names || {})[key] || '';
      return MIME[name.split('.').pop()] || 'application/octet-stream';
    }
    function fromData(u) {
      const i = u.indexOf(',');
      return URL.createObjectURL(new Blob([b64bytes(u.slice(i + 1))], { type: u.slice(5, i).split(';')[0] }));
    }
    function fromKernel(key, onProgress) {
      const name = (DATA.media_names || {})[key];
      if (!name) return Promise.reject(new Error('no name'));
      const parts = [];
      const get = i => L4.call('media', { name: name, i: i }).then(d => {
        if (!d || !d.ok) throw new Error((d && d.error) || 'no data');
        parts.push(b64bytes(d.b64));
        if (onProgress) onProgress(Math.round(100 * (i + 1) / d.n));
        return i + 1 < d.n ? get(i + 1) : null;
      });
      return get(0).then(() => URL.createObjectURL(new Blob(parts, { type: mimeOf(key) })));
    }
    ctx.media = function (key, onProgress) {
      if (blobs[key]) return blobs[key];
      const u = MEDIA[key];
      let p;
      if (!u) p = Promise.reject(new Error('no media: ' + key));
      else if (/^data:/.test(u)) p = Promise.resolve().then(() => { try { return fromData(u); } catch (e) { return u; } });
      else p = fetch(u).then(r => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.arrayBuffer(); })
        .then(buf => URL.createObjectURL(new Blob([buf], { type: mimeOf(key) })))
        .catch(() => fromKernel(key, onProgress).catch(() => u));
      blobs[key] = p;
      return p;
    };
    ctx.image = function (key) {
      return ctx.media(key).then(url => new Promise((resolve, reject) => {
        const im = new Image();
        im.onload = () => resolve(im);
        im.onerror = () => reject(new Error('画像を読みこめませんでした'));
        im.src = url;
      }));
    };
    ctx.video = function (parent, key, opts) {
      opts = opts || {};
      const v = ctx.el('video', 'l4-v', null, parent);
      v.muted = true; v.playsInline = true; v.setAttribute('playsinline', ''); v.preload = 'auto';
      if (opts.controls !== false) v.controls = true;
      if (opts.loop) v.loop = true;
      ctx.media(key).then(url => { if (!ctx.gone) { v.src = url; if (opts.autoplay) { const p = v.play(); if (p && p.catch) p.catch(() => {}); } } });
      return v;
    };

    // ── AI を呼ぶ：待っている間，waitEl に秒数を出す．失敗したら waitEl に赤で理由を出して null を返す
    let busy = false;
    ctx.busy = () => busy;
    ctx.ask = function (op, args, waitEl, label) {
      if (busy) return Promise.resolve(null);
      busy = true;
      const t0 = Date.now();
      const tick = () => { if (waitEl) { waitEl.classList.remove('l4-err'); waitEl.textContent = (label || 'AI が考えています') + '… ' + Math.round((Date.now() - t0) / 1000) + ' 秒'; } };
      tick();
      const timer = setInterval(tick, 1000);
      rootEl.setAttribute('data-l4-busy', '1');
      return L4.call(op, args).then(r => {
        clearInterval(timer); busy = false; rootEl.removeAttribute('data-l4-busy');
        if (!r || !r.ok) {
          if (waitEl) { waitEl.classList.add('l4-err'); waitEl.textContent = (r && r.error) || 'AI から返事がありません．もう一度押そう．'; }
          return null;
        }
        if (waitEl) waitEl.textContent = r.src === 'prerun' ? '（GPU がないので，先生が前もって AI を動かした結果です）' : '';
        return r;
      });
    };

    // ── 字を 1 字ずつ出す
    ctx.type = function (el, text) {
      text = String(text == null ? '' : text);
      if (L4.fast || !text) { el.textContent = text; return Promise.resolve(); }
      return new Promise(resolve => {
        el.classList.add('l4-typing');
        const step = Math.max(1, Math.ceil(text.length / 90));      // 長い文も 3 秒くらいで
        let i = 0;
        (function go() {
          if (ctx.gone) { resolve(); return; }
          i = Math.min(text.length, i + step);
          el.textContent = text.slice(0, i);
          if (i < text.length) setTimeout(go, 33); else { el.classList.remove('l4-typing'); resolve(); }
        })();
      });
    };

    // ── チャットの 1 行
    ctx.msg = function (chat, who, text) {
      const row = ctx.el('div', 'l4-msg l4-' + who, null, chat);
      ctx.el('div', 'l4-av', WHO[who][0], row);
      const box = ctx.el('div', null, null, row);
      box.style.minWidth = '0';
      ctx.el('div', 'l4-who', WHO[who][1], box);
      const bub = ctx.el('div', 'l4-bub', text, box);
      if (chat.classList.contains('l4-scroll')) chat.scrollTop = chat.scrollHeight;
      return { row: row, box: box, bub: bub };
    };

    // ── AI が見たフレーム
    ctx.seen = function (parent, r) {
      parent.textContent = '';
      if (!r || !r.seen) return;
      ctx.el('div', 'l4-k', 'AI が見たフレーム（' + r.n + ' 枚．数字は秒）', parent);
      const im = ctx.el('img', null, null, parent);
      im.alt = 'AI が見たフレーム';
      im.src = r.seen;
    };

    // ── 保存
    ctx.saver = function (getValue) { return L4.saver(DATA.save_key, getValue, ctx.statusEl); };
    ctx.statusEl.textContent = (DATA.where || '') + (DATA.ai_mode === 'prerun' ? '　GPU がないので，先生が前もって AI を動かした結果を使います．' : '');
    if (DATA.ai_mode === 'prerun') ctx.statusEl.style.color = '#b3261e';

    // ── 幅がせまいとき
    const fit = () => rootEl.classList.toggle('l4-narrow', rootEl.getBoundingClientRect().width < 780);
    fit();
    root.addEventListener('resize', fit);
    if (typeof ResizeObserver !== 'undefined') new ResizeObserver(fit).observe(rootEl);
    const watch = new MutationObserver(() => { if (!document.body.contains(rootEl)) { watch.disconnect(); ctx.gone = true; if (ctx.onGone) ctx.onGone(); } });
    watch.observe(document.body, { childList: true, subtree: true });
    return ctx;
  }

  L4.start = function (ID, DATA, MEDIA) {
    let tries = 0;
    (function boot() {
      const el = document.getElementById('l4-' + ID);
      if (el && L4.modes[DATA.mode]) {
        const ctx = make(el, ID, DATA, MEDIA);
        const api = L4.modes[DATA.mode](ctx) || {};
        L4.widgets[ID] = Object.assign({ root: el, mode: DATA.mode, busy: ctx.busy }, api);
      } else if (++tries < 100) setTimeout(boot, 50);
    })();
  };
})(window);
