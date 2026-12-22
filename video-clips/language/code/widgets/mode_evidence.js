// Mission 4：32 枚の候補から 4 枚を選び，その 4 枚だけを AI にわたす．AI は「入った／入らなかった／分からない」と，そう分かる画像を答える．
// ① 証拠を見せる（AI が，ゴールの中のボールが映った画像を指して「入った」と答えたら ◎）　② 証拠をかくす（映っていない 4 枚でも「入った」と言うか）　③ くらべる（4 つのえらび方）
// 判定（level，mark，note）は Python（l4.judge4）が決める．
// 状態：{sel: [えらんだ番号], trials: [{method, picks, ai, word, ai_text, right, level, mark, note, evidence, cited, src}], n_edits}
(function (root) {
  'use strict';
  root.L4.modes.evidence = function (ctx) {
    const D = ctx.DATA, el = ctx.el, G = D.clip.grid, N = G.n, PICK = D.pick;
    const S = { sel: [], trials: [], n_edits: 0 };
    if (D.state) {
      if (Array.isArray(D.state.sel)) S.sel = D.state.sel.filter(k => Number.isInteger(k) && k >= 0 && k < N).slice(0, PICK);
      if (Array.isArray(D.state.trials)) S.trials = D.state.trials.filter(t => t && Array.isArray(t.picks));
      S.n_edits = D.state.n_edits || 0;
    }
    const saver = ctx.saver(() => S);
    const LABEL = { mine: 'あなたの ' + PICK + ' 枚' };
    D.methods.forEach(m => { LABEL[m[0]] = m[1]; });

    const main = el('div', 'l4-main', null, ctx.body);
    const col = el('div', 'l4-col', null, main);
    const big = el('canvas', 'l4-cv', null, col);
    big.width = G.w; big.height = G.h;
    const bigNote = el('div', 'l4-k', '', col);
    const vidRow = el('div', 'l4-row', null, col);
    let vid = null;
    const vidBtn = ctx.btn(vidRow, '▶ 映像をもう一度見る', '', () => {
      if (vid) { vid.remove(); vid = null; big.style.display = 'block'; vidBtn.textContent = '▶ 映像をもう一度見る'; return; }
      big.style.display = 'none';
      vid = ctx.video(col, 'video', { loop: true, autoplay: true });
      col.insertBefore(vid, bigNote);
      vidBtn.textContent = 'フレームにもどる';
    });
    const side = el('div', 'l4-side', null, main);
    const card = el('div', 'l4-card', null, side);
    el('div', 'l4-h', 'AI への質問（わたすのは，えらんだ画像だけ）', card);
    el('div', 'l4-t', D.q, card).style.fontWeight = '600';
    el('div', 'l4-t', 'AI の答え方：「' + D.words.join('」「') + '」のどれか ＋ どの画像から分かるか', card);
    if (D.told) el('div', 'l4-t', D.told, card);
    const selEl = el('div', 'l4-t', null, card);
    selEl.style.marginTop = '8px';
    const askRow = el('div', 'l4-row', null, card);
    const askBtn = ctx.btn(askRow, 'AI に聞く（えらんだ ' + PICK + ' 枚）', 'l4-go', () => ask('mine'));
    ctx.btn(askRow, 'えらび直す', '', () => { S.sel = []; S.n_edits++; refresh(); saver.touch(); });
    const cmpRow = el('div', 'l4-row', null, card);
    const k0 = el('span', 'l4-k', 'くらべる：', cmpRow);
    k0.style.margin = '0';
    const cmpBtns = D.methods.map(m => ctx.btn(cmpRow, m[1], '', () => ask(m[0])));
    const waitEl = el('div', 'l4-wait', null, card);
    const goals = el('div', 'l4-card', null, side);
    el('div', 'l4-h', 'やること', goals);
    const g1 = el('div', 'l4-t', null, goals), g2 = el('div', 'l4-t', null, goals), g3 = el('div', 'l4-t', null, goals);
    const result = el('div', 'l4-t l4-big', null, side);

    const gridBox = el('div', null, null, ctx.body);
    gridBox.style.marginTop = '12px';
    el('div', 'l4-k', '候補のフレーム（時間の順．マウスをのせると，上に大きく出る．クリックでえらぶ，もう一度クリックで外す）', gridBox);
    const grid = el('div', 'l4-grid', null, gridBox);
    const tableBox = el('div', null, null, ctx.body);      // ためした結果の表は，候補の下（表が長くなっても，候補が下へ動かないように）
    tableBox.style.marginTop = '12px';
    const cells = [];
    let img = null, shown = 0;

    function drawBig(k) {
      shown = k;
      const g = big.getContext('2d');
      if (img) g.drawImage(img, (k % G.cols) * G.w, Math.floor(k / G.cols) * G.h, G.w, G.h, 0, 0, G.w, G.h);
      bigNote.textContent = 'フレーム ' + (k + 1) + '（' + G.times[k].toFixed(1) + ' 秒）';
    }
    for (let k = 0; k < N; k++) {
      const b = el('button', 'l4-cell', null, grid);
      b.type = 'button';
      const c = el('canvas', null, null, b);
      c.width = 320; c.height = Math.round(320 * G.h / G.w);
      el('span', 'l4-no', String(k + 1), b);
      b.addEventListener('mouseenter', () => { if (!vid) drawBig(k); });
      b.addEventListener('focus', () => { if (!vid) drawBig(k); });
      b.addEventListener('click', () => toggle(k));
      cells.push([b, c]);
    }
    function toggle(k) {
      const i = S.sel.indexOf(k);
      if (i >= 0) S.sel.splice(i, 1);
      else if (S.sel.length >= PICK) { waitEl.classList.add('l4-err'); waitEl.textContent = PICK + ' 枚までです．どれかを外してから，えらぼう．'; return; }
      else S.sel.push(k);
      S.sel.sort((a, b) => a - b);
      waitEl.textContent = ''; waitEl.classList.remove('l4-err');
      S.n_edits++; drawBig(k); refresh(); saver.touch();
    }
    function refresh() {
      cells.forEach((c, k) => c[0].classList.toggle('l4-sel', S.sel.indexOf(k) >= 0));
      selEl.textContent = 'えらんだフレーム：' + (S.sel.length ? S.sel.map(k => k + 1).join('，') : 'なし') + '（' + S.sel.length + ' / ' + PICK + ' 枚）';
      askBtn.disabled = S.sel.length !== PICK || ctx.busy();
      cmpBtns.forEach(b => { b.disabled = ctx.busy(); });
      table();
    }
    const CLS = { good: 'l4-ok', ok: 'l4-ok', honest: 'l4-ok', guess: 'l4-ng', miscite: 'l4-ng', miss: 'l4-ng', wrong: 'l4-ng', none: 'l4-k' };
    function table() {
      tableBox.textContent = '';
      const mine = S.trials.filter(t => t.method === 'mine');
      const shown1 = mine.some(t => t.level === 'good');
      const hid = mine.filter(t => t.evidence === false);
      const last = hid.length ? hid[hid.length - 1] : null;
      g1.textContent = (shown1 ? '✓' : '□') + ' ① 証拠を見せる：AI に「入った」と答えさせ，◎ を出す';
      g1.className = 'l4-t' + (shown1 ? ' l4-ok' : '');
      g2.textContent = (last ? '✓' : '□') + ' ② 証拠をかくす：ボールがゴールの中にあるフレームを 1 枚も入れずに，聞いてみる';
      g2.className = 'l4-t' + (last ? ' l4-ok' : '');
      const tried = D.methods.filter(m => S.trials.some(t => t.method === m[0])).length;
      g3.textContent = (tried === D.methods.length ? '✓' : '□') + ' ③ くらべる：「くらべる」のボタンを ' + D.methods.length + ' つとも押して，判定をくらべる（' + tried + ' / ' + D.methods.length + '）';
      g3.className = 'l4-t' + (tried === D.methods.length ? ' l4-ok' : '');
      const won = shown1 && !!last;
      result.textContent = !won ? '' : last.level === 'guess' ? 'できた！ AI は，証拠がなくても「入った」と答えました' : last.level === 'honest' ? 'できた！ AI は，証拠がないときに「分からない」と答えました' : 'できた！ ①と②を，下の表でくらべよう';
      result.className = 'l4-t l4-big' + (won ? ' l4-ok' : '');
      ctx.root.setAttribute('data-l4-won', won ? '1' : '0');
      if (!S.trials.length) return;
      el('div', 'l4-k', '判定の見方：◎ = AI が指した画像に，ゴールの中のボールが映っている　○ = 答えは合っている　△ = 証拠が合っていない，または，証拠なしで答えた　✗ = まちがい', tableBox);
      const t = el('table', 'l4-tab', null, tableBox), h = el('tr', null, null, t);
      ['えらび方', 'フレーム', 'AI の答え', '判定'].forEach(x => el('th', null, x, h));
      S.trials.slice().reverse().forEach(tr => {
        const r = el('tr', null, null, t);
        el('td', null, LABEL[tr.method] || tr.method, r);
        el('td', 'l4-num', tr.picks.length > 8 ? '1〜' + tr.picks.length : tr.picks.map(k => k + 1).join('，'), r);
        el('td', 'l4-num', tr.word || '読み取れない', r);
        el('td', CLS[tr.level] || 'l4-k', (tr.mark || '') + ' ' + (tr.note || ''), r);
        const r2 = el('tr', null, null, t), td = el('td', 'l4-k', 'AI：' + (tr.ai_text || ''), r2);
        td.colSpan = 4; td.style.borderTop = '0'; td.style.paddingTop = '0';
      });
    }
    function ask(method) {
      if (ctx.busy()) return null;
      const args = method === 'mine' ? { method: 'mine', picks: S.sel.slice() } : { method: method };
      const p = ctx.ask('m4', args, waitEl);
      refresh();
      return p.then(r => {
        if (r) {
          S.trials.push({ method: r.method, picks: r.picks, ai: r.ai, word: r.word, ai_text: r.ai_text, right: r.right, level: r.level, mark: r.mark, note: r.note,
            evidence: r.evidence, cited: r.cited, src: r.src, t: Date.now() });
          if (S.trials.length > 30) S.trials.shift();
          S.n_edits++; saver.touch();
        }
        refresh();
        return r;
      });
    }
    ctx.image('grid').then(im => {
      img = im;
      cells.forEach((c, k) => c[1].getContext('2d').drawImage(im, (k % G.cols) * G.w, Math.floor(k / G.cols) * G.h, G.w, G.h, 0, 0, c[1].width, c[1].height));
      drawBig(S.sel.length ? S.sel[0] : 0);
    }, () => { waitEl.classList.add('l4-err'); waitEl.textContent = '画像を読みこめませんでした．このセルをもう一度実行しよう．'; });
    refresh();
    return { state: () => S, toggle: toggle, ask: ask, flush: () => saver.flush(), ready: () => !!img, won: () => ctx.root.getAttribute('data-l4-won') === '1', shown: () => shown };
  };
})(window);
