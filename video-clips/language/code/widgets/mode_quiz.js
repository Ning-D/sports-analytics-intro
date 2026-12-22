// Mission 2：ふしぎな映像のクイズ．生徒が答えると，AI も同じ問題に答え，そのあとで正解が出る．
// 状態：{answers: {問題の名前: {mine, ai, ai_text, truth, why, src, seconds}}, cur, n_edits}
(function (root) {
  'use strict';
  root.L4.modes.quiz = function (ctx) {
    const D = ctx.DATA, el = ctx.el, Q = D.questions;
    const S = { answers: {}, cur: 0, n_edits: 0 };
    if (D.state && D.state.answers && typeof D.state.answers === 'object') {
      Q.forEach(q => { const a = D.state.answers[q.key]; if (a && a.mine != null && a.truth != null) S.answers[q.key] = a; });
      S.n_edits = D.state.n_edits || 0;
    }
    const saver = ctx.saver(() => S);
    const done = i => !!S.answers[Q[i].key];
    const firstOpen = () => { let i = 0; while (i < Q.length && done(i)) i++; return i; };
    S.cur = Math.min(firstOpen(), Q.length - 1);

    const top = el('div', 'l4-row', null, ctx.body);
    top.style.marginTop = '0';
    const dots = el('div', 'l4-dots', null, top);
    dots.style.margin = '0';
    el('div', 'l4-gap', null, top);
    const score = el('div', 'l4-score', null, top);
    const main = el('div', 'l4-main', null, ctx.body);
    main.style.marginTop = '10px';
    const col = el('div', 'l4-col', null, main);
    const stage = el('div', null, null, col);
    const seenEl = el('div', 'l4-seen', null, col);
    const side = el('div', 'l4-side', null, main);
    const chat = el('div', 'l4-chat', null, side);
    const card = el('div', 'l4-card', null, side);
    const sumEl = el('div', null, null, ctx.body);
    sumEl.style.marginTop = '14px';
    const seenCache = {};

    function points() {
      let me = 0, ai = 0, n = 0;
      Q.forEach(q => { const a = S.answers[q.key]; if (a) { n++; me += a.mine === a.truth; ai += a.ai === a.truth; } });
      return [me, ai, n];
    }
    function refreshTop() {
      dots.textContent = '';
      const open = firstOpen();
      Q.forEach((q, i) => {
        const b = el('button', 'l4-dot', '問 ' + (i + 1), dots);
        b.type = 'button';
        const a = S.answers[q.key];
        if (a) b.classList.add(a.mine === a.truth ? 'l4-win' : 'l4-lose');
        if (i === S.cur) b.classList.add('l4-cur');
        b.disabled = i > open || ctx.busy();
        b.addEventListener('click', () => go(i));
      });
      const p = points();
      score.textContent = '';
      el('span', null, 'あなた ', score); el('b', null, String(p[0]), score);
      el('span', null, '　AI ', score); el('b', null, String(p[1]), score);
      el('span', 'l4-k', '（' + p[2] + ' / ' + Q.length + ' 問）', score);
      ctx.root.setAttribute('data-l4-done', p[2] === Q.length ? '1' : '0');
    }
    function mark(s, right) { return s + (right ? ' ✓' : ' ✗'); }
    function go(i) {
      if (ctx.busy()) return;
      S.cur = i;
      const q = Q[i], a = S.answers[q.key];
      stage.textContent = ''; chat.textContent = ''; card.textContent = '';
      ctx.seen(seenEl, seenCache[q.key]);
      ctx.video(stage, q.video, { loop: true, autoplay: true });
      ctx.msg(chat, 'friend', q.friend);
      el('div', 'l4-h', '問 ' + (i + 1) + '　' + q.q, card).style.fontSize = '17px';
      const opts = el('div', 'l4-opts', null, card);
      const btns = {};
      q.options.forEach(o => { btns[o[0]] = ctx.btn(opts, o[0] + '　' + o[1], '', () => answer(o[0])); });
      const waitEl = el('div', 'l4-wait', null, card);
      const out = el('div', null, null, card);
      const nav = el('div', 'l4-row', null, card);

      function reveal(a, animate) {
        Object.keys(btns).forEach(k => { btns[k].disabled = true; btns[k].classList.toggle('l4-right', k === a.truth); btns[k].classList.toggle('l4-wrong', k === a.mine && k !== a.truth); });
        const m = ctx.msg(chat, 'ai', '');
        const text = a.ai_text || '（答えなし）';
        const p = animate ? ctx.type(m.bub, text) : (m.bub.textContent = text, Promise.resolve());
        p.then(() => {
          if (ctx.gone || S.cur !== i) return;
          out.textContent = '';
          const r = el('div', 'l4-tagrow', null, out);
          el('span', a.mine === a.truth ? 'l4-ok' : 'l4-ng', mark('あなた：' + a.mine, a.mine === a.truth), r);
          el('span', a.ai === a.truth ? 'l4-ok' : 'l4-ng', mark('AI：' + (a.ai || '読み取れない'), a.ai === a.truth), r);
          el('div', 'l4-t', '正解：' + a.truth + '　' + a.why, out).style.marginTop = '6px';
          el('div', 'l4-k', 'この問題で見る力：' + q.skill, out);
          nav.textContent = '';
          if (i + 1 < Q.length) ctx.btn(nav, '次の問題 ▶', 'l4-go', () => go(i + 1));
          else { el('span', 'l4-ok', '全部の問題に答えました．下の表を見よう．', nav); }
          summary();
        });
      }
      function answer(k) {
        if (ctx.busy() || S.answers[q.key]) return;
        Object.values(btns).forEach(b => { b.disabled = true; });
        btns[k].classList.add('l4-on');
        refreshTop();
        ctx.ask('m2', { key: q.key, mine: k }, waitEl, 'AI も考えています').then(r => {
          btns[k].classList.remove('l4-on');
          if (!r) { Object.values(btns).forEach(b => { b.disabled = false; }); refreshTop(); return; }
          const a = { mine: r.mine, ai: r.ai, ai_text: r.ai_text, truth: r.truth, why: r.why, src: r.src, seconds: r.seconds, t: Date.now() };
          S.answers[q.key] = a; S.n_edits++;
          seenCache[q.key] = r;
          if (S.cur === i) { ctx.seen(seenEl, r); reveal(a, true); }
          refreshTop(); saver.touch();
        });
      }
      if (a) reveal(a, false);
      refreshTop();
    }
    function summary() {
      sumEl.textContent = '';
      const p = points();
      if (p[2] < Q.length) return;
      const t = el('table', 'l4-tab', null, sumEl), h = el('tr', null, null, t);
      ['問題', '見る力', 'あなた', 'AI'].forEach(x => el('th', null, x, h));
      Q.forEach((q, i) => {
        const a = S.answers[q.key], r = el('tr', null, null, t);
        el('td', null, '問 ' + (i + 1) + '　' + q.friend, r);
        el('td', null, q.skill, r);
        el('td', a.mine === a.truth ? 'l4-ok' : 'l4-ng', a.mine === a.truth ? '✓' : '✗', r);
        el('td', a.ai === a.truth ? 'l4-ok' : 'l4-ng', a.ai === a.truth ? '✓' : '✗', r);
      });
      const res = el('div', 'l4-big', p[0] > p[1] ? 'あなたの勝ち！（' + p[0] + ' 対 ' + p[1] + '）' : p[0] < p[1] ? 'AI の勝ち（' + p[0] + ' 対 ' + p[1] + '）' : '引き分け（' + p[0] + ' 対 ' + p[1] + '）', sumEl);
      res.style.marginTop = '10px';
    }
    go(S.cur);
    summary();
    return { state: () => S, go: go, cur: () => S.cur, points: points, flush: () => saver.flush(), allDone: () => points()[2] === Q.length };
  };
})(window);
