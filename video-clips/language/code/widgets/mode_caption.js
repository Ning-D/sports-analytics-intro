// Mission 1：同じ映像を，いろいろな注文（プロンプト）で AI に説明させる．
// 状態：{runs: [{style, label, answer, seconds, src, judge: null | 'ok' | 'ng' | 'unk'}], n_edits}
(function (root) {
  'use strict';
  root.L4.modes.caption = function (ctx) {
    const D = ctx.DATA, el = ctx.el;
    const S = { runs: [], n_edits: 0 };
    if (D.state && Array.isArray(D.state.runs)) { S.runs = D.state.runs.filter(r => r && typeof r.answer === 'string'); S.n_edits = D.state.n_edits || 0; }
    const saver = ctx.saver(() => S);

    const main = el('div', 'l4-main', null, ctx.body);
    const col = el('div', 'l4-col', null, main);
    ctx.video(col, 'video', { loop: true, autoplay: true });
    const seenEl = el('div', 'l4-seen', null, col);
    const side = el('div', 'l4-side', null, main);

    const card = el('div', 'l4-card', null, side);
    el('div', 'l4-h', 'AI への注文をえらぼう', card);
    const styleRow = el('div', 'l4-row', null, card);
    styleRow.style.marginTop = '0';
    const styleBtns = {};
    D.styles.forEach(s => { styleBtns[s.k] = ctx.btn(styleRow, s.label, '', () => run(s.k)); });
    el('div', 'l4-k', '自分で注文を書く（例：ラップで，おばあちゃんの口調で）', card);
    const ownRow = el('div', 'l4-row', null, card);
    ownRow.style.marginTop = '0';
    const own = el('input', 'l4-in l4-grow', null, ownRow);
    own.type = 'text'; own.maxLength = D.own_max || 120; own.placeholder = 'ここに書く';
    const sendBtn = ctx.btn(ownRow, '送る', 'l4-act', () => run('own'));
    own.addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); run('own'); } e.stopPropagation(); });
    const waitEl = el('div', 'l4-wait', null, card);

    const chat = el('div', 'l4-chat l4-scroll', null, side);
    const prog = el('div', 'l4-t', null, side);

    function refresh() {
      const used = new Set(S.runs.map(r => r.style));
      D.styles.forEach(s => styleBtns[s.k].classList.toggle('l4-done', used.has(s.k)));
      const nUsed = D.styles.filter(s => used.has(s.k)).length, judged = S.runs.filter(r => r.judge).length;
      const clear = nUsed === D.styles.length && S.runs.length > 0 && judged === S.runs.length;
      prog.textContent = '';
      el('span', null, 'ためした注文：' + nUsed + ' / ' + D.styles.length + '　　判定した説明：' + judged + ' / ' + S.runs.length + '　　', prog);
      if (clear) el('span', 'l4-ok', '✓ クリア！ 下の「' + D.next + '」へ進もう', prog);
      ctx.root.setAttribute('data-l4-clear', clear ? '1' : '0');
    }
    function show(r, animate) {
      ctx.msg(chat, 'me', r.label);
      const m = ctx.msg(chat, 'ai', '');
      const p = animate ? ctx.type(m.bub, r.answer) : (m.bub.textContent = r.answer, Promise.resolve());
      const under = el('div', 'l4-under', null, m.box);
      el('span', 'l4-k', 'この説明に，まちがいは？', under);
      const ok = ctx.btn(under, 'ない', 'l4-jok', () => judge('ok'));
      const ng = ctx.btn(under, 'ある', 'l4-jng', () => judge('ng'));
      const unk = ctx.btn(under, '分からない', 'l4-junk', () => judge('unk'));
      function mark() { ok.classList.toggle('l4-on', r.judge === 'ok'); ng.classList.toggle('l4-on', r.judge === 'ng'); unk.classList.toggle('l4-on', r.judge === 'unk'); }
      function judge(j) { r.judge = r.judge === j ? null : j; mark(); S.n_edits++; saver.touch(); refresh(); }
      mark();
      p.then(() => { chat.scrollTop = chat.scrollHeight; });
      return p;
    }
    function run(style) {
      if (ctx.busy()) return;
      const text = own.value.trim();
      if (style === 'own' && !text) { waitEl.classList.add('l4-err'); waitEl.textContent = '注文を書いてから，「送る」を押そう．'; return; }
      Object.values(styleBtns).concat([sendBtn]).forEach(b => { b.disabled = true; });
      ctx.ask('m1', { key: D.key, style: style, text: text }, waitEl).then(r => {
        Object.values(styleBtns).concat([sendBtn]).forEach(b => { b.disabled = false; });
        if (!r) return;
        const one = { style: style, label: r.label, answer: r.answer, seconds: r.seconds, src: r.src, judge: null, t: Date.now() };
        S.runs.push(one); S.n_edits++;
        if (style === 'own') own.value = '';
        ctx.seen(seenEl, r);
        show(one, true);
        refresh(); saver.touch();
      });
    }
    S.runs.forEach(r => show(r, false));
    refresh();
    if (S.runs.length) root.L4.call('seen', { clip: D.media_names.video.split('/')[0], n: D.n }).then(r => { if (r && r.ok) ctx.seen(seenEl, r); });
    return { state: () => S, run: run, flush: () => saver.flush(), clear: () => ctx.root.getAttribute('data-l4-clear') === '1' };
  };
})(window);
