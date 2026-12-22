// Opening：L3 で作ったマンガ動画と，友達とのチャット．メッセージが順に出る．
(function (root) {
  'use strict';
  root.L4.modes.opening = function (ctx) {
    const D = ctx.DATA, steps = D.chat.messages;
    const wrap = ctx.el('div', null, null, ctx.body);
    wrap.style.maxWidth = '680px';
    const chat = ctx.el('div', 'l4-chat', null, wrap);
    const after = ctx.el('div', 'l4-t l4-big', null, wrap);
    after.style.marginTop = '12px';
    const row = ctx.el('div', 'l4-row', null, wrap);
    let i = 0, timer = null, video = null;
    const nextBtn = ctx.btn(row, '次へ ▶', 'l4-act', () => next());
    ctx.btn(row, 'はじめから', '', () => restart());

    function clear() { if (timer) { clearTimeout(timer); timer = null; } }
    function later(ms) { clear(); timer = setTimeout(() => { timer = null; next(); }, ms); }
    function next() {
      clear();
      if (i >= steps.length) return;
      const s = steps[i++];
      const m = ctx.msg(chat, s.who, '');
      if (s.video) {
        m.bub.textContent = '';
        video = ctx.video(m.bub, 'manga', { autoplay: true });
        const cap = ctx.el('div', null, null, m.bub);
        ctx.type(cap, s.text);
        video.addEventListener('ended', () => { if (i === steps.indexOf(s) + 1) later(600); });
        later(Math.round((s.seconds || 10) * 1000) + 2500);      // 再生が始まらないときも，先へ進む
      } else {
        ctx.type(m.bub, s.text).then(() => { if (i < steps.length) later(s.wait || 1400); else done(); });
      }
      if (i >= steps.length && s.video) done();
      nextBtn.disabled = i >= steps.length;
    }
    function done() { after.textContent = D.chat.after || ''; nextBtn.disabled = true; }
    function restart() { clear(); chat.textContent = ''; after.textContent = ''; i = 0; nextBtn.disabled = false; next(); }
    ctx.onGone = clear;
    next();
    return { shown: () => i, total: () => steps.length, next: next, restart: restart, done: () => i >= steps.length && !timer };
  };
})(window);
