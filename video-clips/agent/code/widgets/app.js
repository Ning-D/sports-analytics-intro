// L6 の画面（Mission 1〜3，Final）．l6.py が，app.html の目印の場所に，このファイルの中身をそのまま入れる．
// ゲームの中身は model.js（ラリーのモデル）と court.js（描く・進める）．分析と学習は Python（L6.call）．
(function (root) {
  'use strict';
  const M = root.L6M, C = root.L6C, L6 = root.L6;

  function h(tag, props) {
    const e = document.createElement(tag);
    if (props) for (const k in props) {
      const v = props[k];
      if (k === 'class') e.className = v;
      else if (k === 'text') e.textContent = v;
      else if (k === 'html') e.innerHTML = v;
      else if (k.slice(0, 2) === 'on') e.addEventListener(k.slice(2), v);
      else if (v !== null && v !== undefined && v !== false) e.setAttribute(k, v === true ? '' : v);
    }
    for (let i = 2; i < arguments.length; i++) {
      const c = arguments[i];
      if (c === null || c === undefined || c === false) continue;
      (Array.isArray(c) ? c : [c]).forEach(x => { if (x !== null && x !== undefined && x !== false) e.appendChild(typeof x === 'string' ? document.createTextNode(x) : x); });
    }
    return e;
  }
  const pct = (x, d) => (x * 100).toFixed(d || 0) + '%';
  const num = (x, d) => (+x).toFixed(d === undefined ? 1 : d);
  const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

  L6.mount = function (rootEl, DATA) {
    M.init(DATA.model);
    const app = rootEl.querySelector('.l6-app');
    const RULE = DATA.builtin[0];
    const ST = DATA.state;
    const GOAL = DATA.goal;
    let uidN = 0;
    const session = Math.random().toString(36).slice(2, 8);
    const pending = [];                                       // Python に届いていない記録
    const sent = [];                                          // この画面で送った記録の全部（Google ドライブに入らなかったときに，ファイルに残せるように）
    const statusEl = h('span', { class: 'l6-status', 'data-l6-status': 'idle', text: DATA.where || '' });

    function setStatus(kind, text) {
      statusEl.textContent = '';
      statusEl.setAttribute('data-kind', kind); statusEl.setAttribute('data-l6-status', kind);
      statusEl.appendChild(h('span', { text: text }));
      if (kind === 'ng' && sent.length) {
        statusEl.appendChild(h('button', { class: 'l6-small', 'data-l6': 'download', style: 'margin-left:10px', text: '⬇ 保存', onclick: () => L6.download('l6_log.json', { pending: sent }) }));
      }
    }
    // Python を呼ぶ．つながっていないときは null
    function call(name, data) {
      return L6.call(name, data).then(r => {
        if (!r.ok || !r.result) return null;
        if (r.result.progress) Object.assign(ST, r.result.progress);
        return r.result;
      });
    }
    function saved(res) {
      if (!res) { setStatus('ng', 'Python に届きませんでした．「準備」のセルを実行してから，このセルをもう一度実行しよう．'); return false; }
      if (res.ok === false) { setStatus('ng', res.error || 'エラー'); return false; }
      if (res.msg) setStatus(res.safe === false ? 'ng' : 'ok', res.msg);
      return true;
    }
    function sendLog(vs, mode, res) {
      const item = { uid: session + '-' + (++uidN), vs: vs, mode: mode, entries: res.entries, rally: { win: res.win, hits: res.hits, how: res.how } };
      pending.push(item); sent.push(item);
      return call('log', item).then(r => {
        if (r && r.ok !== false) { const i = pending.indexOf(item); if (i >= 0) pending.splice(i, 1); }
        saved(r);
        return r;
      });
    }

    // ───────────── ゲームの箱（点数，コート，操作） ─────────────
    // o = {human: 人が打つか, names: [A, B], onHit, onRally, pad: ボタンも出すか}
    function GameBox(o) {
      const cv = h('canvas', { class: 'l6-cv' + (o.human ? '' : ' l6-watch'), width: 1280, height: 720, tabindex: 0, 'data-l6': 'court' });
      const na = h('b', { class: 'l6-na' }), nb = h('b', { class: 'l6-nb' }), sc = h('span', { class: 'l6-score', 'data-l6': 'score', text: '0 − 0' });
      const info = h('span', { class: 'l6-grow l6-note', 'data-l6': 'info' });
      const head = h('div', { class: 'l6-row' }, h('span', { class: 'l6-score' }, na, ' ', sc, ' ', nb), info);
      // コートの下の帯：マウスが左・中・右のどこにあるか（= 打つ方向）と，いまの強さ
      const LANES = ['← 左', '中', '右 →'];
      const cells = LANES.map(t => h('span', { text: t }));
      const strip = o.human ? h('div', { class: 'l6-aim', 'data-l6': 'aim' }, cells) : null;
      const stage = h('div', { class: 'l6-stage' }, cv, strip);
      const el = h('div', { 'data-l6': 'gamebox' }, head, stage);
      const box = { el: el, cv: cv, stage: stage, info: info, game: null, total: [0, 0], keys: { strong: false, soft: false } };
      const hooks = {
        onHit: (e, th) => { if (box.onHit) box.onHit(e, th); },
        onRally: (res, th) => {
          if (res.win >= 0) box.total[res.win] += 1;
          sc.textContent = box.total[0] + ' − ' + box.total[1];
          if (box.onRally) box.onRally(res, th);
        },
        onUi: (on, lane, power) => {
          if (!strip) return;
          cells.forEach((c, i) => { const a = on && i === lane; c.className = a ? (on === 2 ? 'l6-set' : 'l6-act') : ''; c.textContent = LANES[i] + (a ? '・' + M.POWERS[power] : ''); });
        },
      };
      box.config = function (c) {
        na.textContent = c.names[0]; nb.textContent = c.names[1];
        const opt = Object.assign({ canvas: cv, hooks: hooks, seed: DATA.seed != null ? DATA.seed + (box.nConf = (box.nConf || 0) + 1) : undefined,
          rallyId: box.game ? box.game.rallyId : 1 }, c);
        if (!box.game) box.game = new C.Game(opt); else box.game.config(opt);
        box.game.start();
        cv.classList.toggle('l6-watch', box.game.human === null);
        if (strip) strip.classList.toggle('l6-hide', box.game.human === null);
        if (box.help) box.help.classList.toggle('l6-hide', box.game.human === null);
      };
      box.resetScore = function () { box.total = [0, 0]; sc.textContent = '0 − 0'; };
      const power = ev => box.keys.strong ? 2 : (box.keys.soft || (ev && ev.shiftKey)) ? 0 : 1;
      const lane = ev => { const r = cv.getBoundingClientRect(), x = (ev.clientX - r.left) / Math.max(1, r.width); return x < 1 / 3 ? 0 : x < 2 / 3 ? 1 : 2; };
      cv.addEventListener('mousemove', ev => { if (box.game && box.game.human === 0) { box.game.aim.lane = lane(ev); box.game.aim.power = power(ev); } });
      cv.addEventListener('mouseenter', () => { try { cv.focus({ preventScroll: true }); } catch (e) { /* 古いブラウザ */ } });
      cv.addEventListener('mousedown', ev => {
        if (!box.game || box.game.human !== 0 || ev.button !== 0) return;
        ev.preventDefault();
        try { cv.focus({ preventScroll: true }); } catch (e) { /* 古いブラウザ */ }
        const l = lane(ev), p = power(ev);
        box.game.aim.lane = l; box.game.aim.power = p;
        box.game.click(l, p, 'mouse');
      });
      // Space（強く）と矢印キーは，ページを動かさない（preventDefault）
      cv.addEventListener('keydown', ev => {
        if (!box.game || box.game.human !== 0) return;
        const g = box.game;
        let used = true;
        if (ev.code === 'Space') box.keys.strong = true;
        else if (ev.key === 'Shift') box.keys.soft = true;
        else if (ev.key === 'ArrowLeft') g.aim.lane = Math.max(0, g.aim.lane - 1);
        else if (ev.key === 'ArrowRight') g.aim.lane = Math.min(2, g.aim.lane + 1);
        else if (ev.key === 'Enter' || ev.key === 'ArrowUp') { if (!ev.repeat) g.click(g.aim.lane, power(ev), 'key'); }
        else if (ev.key === 'ArrowDown') { /* 何もしない（ページが動かないように） */ }
        else used = false;
        if (used) { ev.preventDefault(); ev.stopPropagation(); g.aim.power = power(ev); }
      });
      cv.addEventListener('keyup', ev => {
        if (ev.code === 'Space') box.keys.strong = false;
        else if (ev.key === 'Shift') box.keys.soft = false;
        else return;
        ev.preventDefault(); ev.stopPropagation();
        if (box.game) box.game.aim.power = power(ev);
      });
      cv.addEventListener('blur', () => { box.keys.strong = false; box.keys.soft = false; });
      if (o.human) {
        const pad = h('div', { class: 'l6-pad', 'data-l6': 'pad' });
        pad.appendChild(h('span', { text: 'ボタンでも打てる' }));
        M.DIRS.forEach(d => pad.appendChild(h('span', { text: d, style: 'text-align:center' })));
        [2, 1, 0].forEach(p => {
          pad.appendChild(h('span', { text: M.POWERS[p] }));
          [0, 1, 2].forEach(l => pad.appendChild(h('button', { 'data-l6-act': l + 3 * p, text: M.DIRS[l] + '・' + M.POWERS[p],
            onclick: () => { if (box.game && box.game.human === 0) { box.game.aim.lane = l; box.game.aim.power = p; box.game.click(l, p, 'pad'); } } })));
        });
        const sound = h('button', { class: 'l6-small', text: '🔇 音なし', onclick: () => { const g = box.game; g.muted = !g.muted; sound.textContent = g.muted ? '🔇 音なし' : '🔊 音あり'; } });
        box.help = h('div', { 'data-l6': 'help' },
          h('div', { class: 'l6-row l6-note' }, h('span', { html: '<b>方向</b>：マウスを左・中・右へ　<b>打つ</b>：クリック' }), sound),
          h('div', { class: 'l6-note', 'data-l6': 'powers', html: '<b>強く</b>（Space を押しながら）= 速い球．ミスもふえる　<b>ふつう</b> = 高く奥へ返す　<b>軽く</b>（Shift を押しながら）= ネットのすぐ前に落とす' }),
          h('div', { class: 'l6-note', 'data-l6': 'legend', html: '<b>絵の見方</b>：赤い選手 = 相手　右下のラケット = あなた　床の影 = シャトルの真下　黄色 = ねらう場所' }),
          pad);
        el.appendChild(box.help);
      }
      return box;
    }

    // 1 人称のゲームの設定（モードつき）
    function humanConfig(opp, oppName, modes, extra) {
      const base = +DATA.model.player.reach, o = {};
      if (modes.big || modes.long) o.reach = [modes.big ? base * DATA.reach_big : base, modes.long ? base * DATA.reach_big : base];
      if (modes.lowgrav) o.hang = DATA.model.worlds.lowgrav.hang;
      return Object.assign({ world: M.World('normal', o), pol: [null, opp], human: 0, view: 'fp', names: ['あなた', oppName], rate: modes.x3 ? 3 : 1, hide: !!modes.hide,
        threads: modes.two ? 2 : 1, look: { bigA: !!modes.big, longB: !!modes.long } }, extra || {});
    }
    function watchConfig(pa, pb, names, courtKey, rate, extra) {
      return Object.assign({ world: M.World(courtKey || 'normal'), pol: [pa, pb], human: null, view: 'tv', names: names, rate: rate || 1 }, extra || {});
    }
    const zoneName = (ml, md) => M.LATS[ml] + '・' + M.DEPTHS[md];
    function logRow(e, i) {
      const q = M.stateParts(e.s);
      return h('tr', null, h('td', { class: 'l6-num', text: String(i) }), h('td', { text: zoneName(q.ml, q.md) }), h('td', { text: zoneName(q.ol, q.od) }),
        h('td', { text: q.pr ? 'ぎりぎり' : '余裕' }), h('td', null, h('b', { text: M.actionName(e.a) })));
    }
    const logText = e => { const q = M.stateParts(e.s); return '自分 ' + zoneName(q.ml, q.md) + '，相手 ' + zoneName(q.ol, q.od) + '，' + (q.pr ? 'ぎりぎり' : '余裕'); };
    function goalLine(done, text) {
      return h('div', { class: 'l6-goal' }, h('b', { class: 'l6-ck ' + (done ? 'l6-good' : ''), text: done ? '✓' : '□' }), h('span', { html: text }));
    }
    const title = t => h('div', { class: 'l6-title', text: t });

    // ───────────── Mission 1 ─────────────
    function playMode() {
      const modes = {};
      rootEl.classList.add('l6-xl');
      const box = GameBox({ human: true });
      const bar = h('i'), cnt = h('b', { 'data-l6': 'hits', text: String(ST.hits) }), done = h('span', { class: 'l6-good', 'data-l6': 'm1done', style: 'font-weight:700' });
      const recNote = h('b', { class: 'l6-bad', 'data-l6': 'recnote' });
      const last = h('div', { class: 'l6-last', 'data-l6': 'last' });
      const tbody = h('tbody');
      let shown = ST.hits - (ST.recent || []).length;
      let kept = ST.hits;                                     // Python に届いた打数（クリアは，これで決める）
      let openN = 0;                                          // いまのラリーで，まだ Python に送っていない打数
      const recent = (ST.recent || []).slice();
      const modeOn = () => DATA.modes.some(m => modes[m[0]]);
      const modeStat = h('div', { class: 'l6-note', 'data-l6': 'modestat' });
      function refresh() {
        cnt.textContent = String(ST.hits);
        bar.style.width = Math.min(100, 100 * ST.hits / GOAL.hits) + '%';
        done.textContent = kept >= GOAL.hits ? 'Mission 1 クリア！ 「極限モード」を試してから，Mission 2 へ進もう（つづけてもよい．記録が多いほど，分身はあなたに近くなる）' : '';
        recNote.textContent = modeOn() ? '極限モード中：この間の打球は，記録に入りません' : '';
        tbody.textContent = '';
        recent.slice(-6).reverse().forEach((e, i) => tbody.appendChild(logRow(e, shown + recent.length - i)));
        last.textContent = '';
        if (recent.length) {
          const e = recent[recent.length - 1];
          last.appendChild(h('span', null, '記録 ' + (shown + recent.length) + ' 打目　状態：' + logText(e) + '　→　行動：', h('b', { text: M.actionName(e.a) })));
        }
        modeStat.textContent = (ST.mode_n || 0) >= 10 ? '極限モードでのあなた（' + ST.mode_n + ' 打）：強く打つ ' + pct(ST.mode_strong) + '（ふだん ' + pct(ST.base_strong) + '），軽く打つ ' + pct(ST.mode_soft) + '（ふだん ' + pct(ST.base_soft) + '）' : '';
      }
      const apply = () => {
        if (openN) { recent.splice(-openN); ST.hits -= openN; openN = 0; }      // 途中でやめたラリーの打球は，記録しない
        box.config(humanConfig(RULE, RULE.name, modes));
      };
      box.onHit = e => { if (modeOn()) return; openN += 1; recent.push(e); if (recent.length > 8) { recent.shift(); shown += 1; } ST.hits += 1; refresh(); };
      box.onRally = res => { openN = 0; const before = ST.hits; sendLog('rule', Object.keys(modes).filter(k => modes[k]), res).then(r => { if (!r) ST.hits = before; else kept = ST.hits; refresh(); }); };
      const modeRow = h('div', { class: 'l6-row', 'data-l6': 'modes' }, h('b', { text: '極限モード' }));
      const modeNote = h('div', { class: 'l6-note', 'data-l6': 'modenote', text: 'ボタンを押すと入り，もう一度押すと，もとにもどる．' });
      DATA.modes.forEach(m => {
        const b = h('button', { 'data-l6-mode': m[0], text: m[1], onclick: () => {
          modes[m[0]] = !modes[m[0]];
          b.classList.toggle('l6-on', !!modes[m[0]]);
          modeNote.textContent = DATA.modes.filter(x => modes[x[0]]).map(x => x[1] + '：' + x[2]).join('　／　') || 'ボタンを押すと入り，もう一度押すと，もとにもどる．';
          apply(); refresh();
        } });
        modeRow.appendChild(b);
      });
      box.el.insertBefore(last, box.stage.nextSibling);
      app.appendChild(h('div', null,
        title('Mission 1　まずは自分でプレーしよう！'),
        h('div', { class: 'l6-row' }, h('span', null, '記録した打数 ', cnt, ' / ' + GOAL.hits + ' '), h('span', { class: 'l6-bar' }, bar), recNote, statusEl),
        done,
        h('div', { class: 'l6-play' },
          h('div', { class: 'l6-play-a' }, box.el, modeRow, modeNote, modeStat),
          h('div', { class: 'l6-play-b' },
            h('div', { class: 'l6-h', style: 'margin-top:0', text: '記録（新しい順）：これが，AI の学習データになる' }),
            h('table', { class: 'l6-t', 'data-l6': 'log' }, h('thead', null,
              h('tr', null, h('th', { class: 'l6-num', rowspan: 2, text: '打' }), h('th', { colspan: 3, class: 'l6-grp', text: '状態（打つ前のようす）' }), h('th', { class: 'l6-grp', text: '行動' })),
              h('tr', null, h('th', { text: '自分の場所' }), h('th', { text: '相手の場所' }), h('th', { text: '体勢' }), h('th', { text: 'あなたの打ち方' }))), tbody),
            h('div', { class: 'l6-note', text: '前 = ネットの近く，後ろ = コートの奥．体勢 = シャトルに追いつくのが，余裕か，ぎりぎりか．' })))));
      apply(); refresh();
      return { box: box };
    }

    // ───────────── Mission 2 ─────────────
    function profileCard(p) {
      const row = (k, v) => [h('span', { text: k }), h('b', { text: v })];
      const kv = h('div', { class: 'l6-kv' },
        row('右へ打つ', pct(p.right)), row('左へ打つ', pct(p.left)), row('強く打つ', pct(p.strong)), row('軽く打つ（ネット前に落とす）', pct(p.soft)),
        row('いちばん多い打ち方', p.top_action + '（' + pct(p.top_share) + '）'),
        p.open_side === null || p.open_side === undefined ? null : row('相手のいない側へ打つ', pct(p.open_side) + '（相手が左右にいた ' + p.open_side_n + ' 回のうち）'));
      const habits = (p.habits || []).length ? h('table', { class: 'l6-t' }, h('thead', null, h('tr', null, h('th', { text: '場面' }), h('th', { text: 'いちばん多い' }), h('th', { class: 'l6-num', text: '割合' }), h('th', { class: 'l6-num', text: '回数' }))),
        h('tbody', null, p.habits.map(x => h('tr', null, h('td', { text: x.when }), h('td', null, h('b', { text: x.what })), h('td', { class: 'l6-num', text: pct(x.share) }), h('td', { class: 'l6-num', text: String(x.n) }))))) : null;
      const read = p.predict >= 0.5 ? '読まれています！' : p.predict <= 0.2 ? '読みにくい選手です．' : '';
      const you = (p.you_rule_n || 0) >= 10 ? [h('span', { text: 'あなた ' }), h('b', { 'data-l6': 'youwin', text: pct(p.you_rule_win) }), h('span', { class: 'l6-note', text: '（' + p.you_rule_n + ' ラリー）　' })] : null;
      return h('div', { class: 'l6-card', 'data-l6': 'profile' },
        h('div', { class: 'l6-row' }, h('span', { class: 'l6-h', style: 'margin:0', text: 'あなたのプレー（記録 ' + p.n + ' 打から）' }),
          h('span', null, 'タイプ：', h('b', { class: 'l6-big', 'data-l6': 'type', text: p.type }), h('span', { class: 'l6-note', text: '　' + p.type_why })) ),
        h('div', { class: 'l6-cols' }, h('div', { class: 'l6-col' }, kv), h('div', { class: 'l6-col' }, habits)),
        h('div', { style: 'margin-top:8px' }, h('b', { text: '記録での当たり' }), '（AI が，記録の中のあなたの次の一手を当てた割合）：', h('b', { class: 'l6-big', 'data-l6': 'predict', text: pct(p.predict) }),
          h('span', { class: 'l6-note', text: '　でたらめに当てると ' + pct(p.chance) + '　' }), h('b', { class: p.predict >= 0.5 ? 'l6-bad' : '', text: read })),
        p.vs_rule === undefined ? null : h('div', { 'data-l6': 'rulewin' }, h('b', { text: 'ルール AI への勝率' }), '（ラリーに勝った割合）：', you,
          h('span', { text: 'あなたの分身 ' }), h('b', { 'data-l6': 'clonewin', text: pct(p.vs_rule) }), h('span', { class: 'l6-note', text: '（2,000 ラリー）' })));
    }
    function cloneMode() {
      const box = GameBox({ human: true });
      const cardSlot = h('div'), goals = h('div'), gline = h('div', { 'data-l6': 'guess', style: 'font-size:17px; min-height:1.7em' });
      const learn = h('button', { class: 'l6-main', 'data-l6': 'learn' });
      const bVs = h('button', { 'data-l6': 'vs', text: '分身と対戦する' }), bWatch = h('button', { 'data-l6': 'watch', text: '分身 vs ルール AI を見る' });
      const quick = h('div', { class: 'l6-note', 'data-l6': 'quick' });
      const grow = h('div', { class: 'l6-note', 'data-l6': 'grow', text: '分身との対戦で打った球も，記録に入る．上のボタンをもう一度押すと，ふえた記録で分身を作りなおす．' });
      const gameWrap = h('div', { class: 'l6-hide' }, h('div', { class: 'l6-row' }, bVs, bWatch), grow, gline, box.el, quick);
      let clone = ST.clone, view = null;
      const guess = { n: ST.guess_n || 0, hit: ST.guess_hit || 0, last: '' };
      function refresh() {
        learn.textContent = clone ? 'もう一度，学習させる（記録 ' + ST.hits + ' 打）' : '自分の AI を学習させる';
        learn.disabled = ST.hits < GOAL.clone_min;
        goals.textContent = '';
        if (ST.hits < GOAL.clone_min) goals.appendChild(h('div', { class: 'l6-bad', 'data-l6': 'few', text: 'Mission 1 の記録が，まだ ' + ST.hits + ' 打です．' + GOAL.clone_min + ' 打以上になってから，このセルをもう一度実行しよう．' }));
        else if (ST.hits < GOAL.hits) goals.appendChild(h('div', { class: 'l6-note', 'data-l6': 'few', text: '記録が ' + ST.hits + ' 打です．分身は作れますが，' + GOAL.hits + ' 打より少ないと，まだあなたに似ていないことがあります．' }));
        goals.appendChild(goalLine(!!clone, '「自分の AI を学習させる」を押す（あなたの分身ができる）'));
        goals.appendChild(goalLine(ST.vs_clone >= GOAL.clone_rallies, '分身と ' + GOAL.clone_rallies + ' ラリー対戦する（いま ' + ST.vs_clone + ' ラリー）'));
        if (ST.m2) goals.appendChild(h('div', { class: 'l6-good', 'data-l6': 'm2done', style: 'font-weight:700', text: 'Mission 2 クリア！ 下の「考えよう」へ進もう．' }));
        gline.textContent = '';
        if (view === 'vs') {
          gline.appendChild(h('span', null, h('b', { text: 'この対戦での当たり' }), '（AI が，打つ前にあなたの一手を当てた）：', h('b', { 'data-l6': 'guesshit', text: guess.hit + ' / ' + guess.n + ' 打' }), guess.n ? '（' + pct(guess.hit / guess.n) + '）' : '', '　'));
          if (guess.last) gline.appendChild(h('span', { class: 'l6-note', html: guess.last }));
        }
        bVs.classList.toggle('l6-on', view === 'vs'); bWatch.classList.toggle('l6-on', view === 'watch');
      }
      function show(v) {
        view = v;
        box.resetScore();
        quick.textContent = '';
        if (v === 'vs') box.config(humanConfig(clone, 'あなたの分身', {}, { predictor: clone }));
        else {
          box.config(watchConfig(clone, RULE, ['あなたの分身', RULE.name], 'normal', 1));
          // 上の「あなたのプレー」と同じ数字（Python が数えたもの）を出す．ここで数え直すと，乱数のちがいで数ポイントずれる
          quick.textContent = ST.profile && ST.profile.vs_rule !== undefined ? 'この 2 人が 2,000 ラリーすると：あなたの分身が ' + pct(ST.profile.vs_rule) + ' 勝つ（上の「ルール AI への勝率」と同じ数字）' : '';
        }
        refresh();
      }
      box.onHit = e => {
        if (view !== 'vs' || e.g === undefined) return;
        guess.n += 1; guess.hit += e.gh;
        guess.last = '<span style="white-space:nowrap">AI の予想：<b>' + esc(M.actionName(e.g)) + '</b></span>　→　<span style="white-space:nowrap">あなた：<b>' + esc(M.actionName(e.a)) + '</b></span>　' + (e.gh ? '<b style="color:#B3261E; white-space:nowrap">読まれた！</b>' : '<b style="color:#1B7F4B; white-space:nowrap">はずれ</b>');
        refresh();
      };
      box.onRally = res => { if (view !== 'vs') return; sendLog('clone', [], res).then(() => refresh()); };
      learn.onclick = () => {
        learn.disabled = true; setStatus('wait', '学習中…');
        call('clone', {}).then(r => {
          if (!saved(r)) { refresh(); return; }
          clone = r.clone; ST.clone = r.clone; ST.profile = r.profile;
          cardSlot.textContent = ''; cardSlot.appendChild(profileCard(r.profile));
          gameWrap.classList.remove('l6-hide');
          show('vs');
        });
      };
      bVs.onclick = () => show('vs'); bWatch.onclick = () => show('watch');
      app.appendChild(h('div', null, title('Mission 2　自分の分身を作ろう！'), h('div', { class: 'l6-row' }, learn, statusEl), goals, cardSlot, gameWrap));
      if (clone && ST.profile) { cardSlot.appendChild(profileCard(ST.profile)); gameWrap.classList.remove('l6-hide'); show('vs'); }
      else refresh();
      return { box: box };
    }

    // ───────────── Mission 3 ─────────────
    const signed = (r, v) => (+v === 0 ? '0' : (r[4] < 0 ? '−' : '+') + (+v));
    const rewardText = rw => DATA.rewards.filter(r => rw[r[0]] > 0).map(r => r[5] + ' ' + signed(r, rw[r[0]])).join('，') || '（なし）';
    const kindClass = r => r.kind === 'pass' ? 'l6-good' : r.kind === 'odd' ? 'l6-odd' : 'l6-bad';
    // 学習の途中の勝率（青い線 1 本だけ．線の名前は，図の下に書く）
    function drawCurve(cv, cur, cloneWin) {
      const ctx = cv.getContext('2d'), W = cv.width, H = cv.height, L = 56, R = 20, T = 40, B = 46, total = DATA.train.total;
      const X = n => L + (W - L - R) * n / total, Y = v => T + (H - T - B) * (1 - v);
      ctx.fillStyle = '#fff'; ctx.fillRect(0, 0, W, H);
      ctx.font = '15px Inter, "Hiragino Sans", "Noto Sans JP", "Yu Gothic UI", Meiryo, sans-serif'; ctx.textBaseline = 'middle';
      for (let v = 0; v <= 1.001; v += 0.2) {
        ctx.strokeStyle = '#E0E0E0'; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(L, Y(v)); ctx.lineTo(W - R, Y(v)); ctx.stroke();
        ctx.fillStyle = '#5F6368'; ctx.textAlign = 'right'; ctx.fillText(Math.round(v * 100) + '%', L - 8, Y(v));
      }
      ctx.textAlign = 'center';
      for (let n = 0; n <= total; n += total / 4) ctx.fillText((n / 10000) + ' 万', X(n), H - B + 16);
      ctx.fillText('学習したラリーの数', (L + W - R) / 2, H - 12);
      ctx.textAlign = 'left'; ctx.fillStyle = '#202124'; ctx.fillText('ルール AI への勝率（学習の途中）', 12, 16);
      ctx.strokeStyle = '#1B7F4B'; ctx.lineWidth = 2; ctx.setLineDash([8, 6]); ctx.beginPath(); ctx.moveTo(L, Y(GOAL.win)); ctx.lineTo(W - R, Y(GOAL.win)); ctx.stroke(); ctx.setLineDash([]);
      if (cloneWin !== undefined && cloneWin !== null) {
        ctx.strokeStyle = '#80868B'; ctx.lineWidth = 2; ctx.setLineDash([3, 5]); ctx.beginPath(); ctx.moveTo(L, Y(cloneWin)); ctx.lineTo(W - R, Y(cloneWin)); ctx.stroke(); ctx.setLineDash([]);
      }
      if (cur && cur.length) {
        ctx.strokeStyle = '#1A73E8'; ctx.lineWidth = 3; ctx.lineJoin = 'round'; ctx.beginPath();
        cur.forEach((p, i) => { if (i) ctx.lineTo(X(p[0]), Y(p[1])); else ctx.moveTo(X(p[0]), Y(p[1])); });
        ctx.stroke();
        const p = cur[cur.length - 1];
        ctx.fillStyle = '#1A73E8'; ctx.beginPath(); ctx.arc(X(p[0]), Y(p[1]), 5, 0, 6.2832); ctx.fill();
      }
    }
    function curveKey(who, cloneWin) {
      const key = (css, text) => h('span', { class: 'l6-key' }, h('i', { style: css }), text);
      return [who ? key('border-top:3px solid #1A73E8', who) : null, key('border-top:2px dashed #1B7F4B', '合格の線 ' + Math.round(GOAL.win * 100) + '%'),
        cloneWin === undefined || cloneWin === null ? null : key('border-top:2px dotted #80868B', 'あなたの分身 ' + Math.round(cloneWin * 100) + '%')];
    }
    // 学習を最後まで進める（1 区切りごとに onStep）
    function train(rewards, courts, tag, onStep) {
      return call('train_start', { rewards: rewards, courts: courts, tag: tag }).then(r => {
        if (!saved(r)) return null;
        const loop = () => call('train_step', {}).then(s => {
          if (!s || s.ok === false) { saved(s); return null; }
          onStep(s);
          return s.run ? s : loop();
        });
        return loop();
      });
    }
    function resultCard(r) {
      const row = (k, v) => [h('span', { text: k }), h('b', { text: v })];
      return h('div', { class: 'l6-card', 'data-l6': 'result' },
        h('div', null, 'AI ' + r.id + '：ルール AI への勝率 ', h('b', { class: 'l6-big ' + kindClass(r), 'data-l6': 'win', text: pct(r.win) }), '　', h('b', { class: kindClass(r), 'data-l6': 'label', text: r.label })),
        h('div', { class: 'l6-kv', style: 'margin-top:6px' }, row('1 ラリーの打数', num(r.hits)), row('強く打つ', pct(r.strong)), row('軽く打つ', pct(r.soft)), row('打ったあと，中央にもどらない', pct(r.stay)),
          row('自分が動いた距離（1 ラリー）', num(r.move) + ' m'), row('相手を走らせた距離（1 ラリー）', num(r.opp_run) + ' m'), r.vs_clone === undefined ? null : row('あなたの分身への勝率', pct(r.vs_clone))),
        h('div', { class: 'l6-note', text: '数字は，学習のあとに ' + r.n_eval.toLocaleString() + ' ラリー試合をさせて数えたもの．勝率 = ラリーに勝った割合．' }));
    }
    function trainMode() {
      const rw = {};
      const last = ST.runs.length ? ST.runs[ST.runs.length - 1].rewards : DATA.reward_start;
      DATA.rewards.forEach(r => { rw[r[0]] = +(last[r[0]] || 0); });
      const sliders = h('div', { 'data-l6': 'sliders' });
      DATA.rewards.forEach(r => {
        const out = h('output'), inp = h('input', { type: 'range', min: 0, max: r[2], step: r[3], value: rw[r[0]], 'data-l6-reward': r[0], 'aria-label': r[1] });
        const show = () => { const v = +inp.value; out.textContent = signed(r, v); out.style.color = v === 0 ? '#70757A' : r[4] < 0 ? '#B3261E' : '#1B7F4B'; };
        inp.addEventListener('input', () => { rw[r[0]] = +inp.value; show(); });
        show();
        sliders.appendChild(h('div', { class: 'l6-sl' }, h('span', { class: 'l6-sl-name', text: r[1] }),
          h('span', { class: 'l6-sl-ctl' }, h('span', { class: 'l6-sl-end', text: '0' }), inp, h('span', { class: 'l6-sl-end ' + (r[4] < 0 ? 'l6-bad' : 'l6-good'), text: signed(r, r[2]) }), out)));
      });
      const cv = h('canvas', { class: 'l6-curve', width: 560, height: 300, 'data-l6': 'curve' });
      const keyLine = h('div', { class: 'l6-keys l6-note', 'data-l6': 'curvekey' });
      const go = h('button', { class: 'l6-main', 'data-l6': 'train', text: '学習させる（' + (DATA.train.total / 10000) + ' 万ラリー，数秒）' });
      const prog = h('span', { class: 'l6-note', 'data-l6': 'trainprog' });
      const resSlot = h('div'), goals = h('div', { 'data-l6': 'goals' }), tbody = h('tbody'), watchSlot = h('div');
      const box = GameBox({ human: false });
      const speed = h('button', { class: 'l6-small', text: '速さ ×1' }), quick = h('div', { class: 'l6-note', 'data-l6': 'quick' });
      let rate = 1, watching = null, shown = null;
      const cloneWin = ST.profile ? ST.profile.vs_rule : null;
      const wrap = h('div', { class: 'l6-hide' }, h('div', { class: 'l6-row' }, speed), box.el, quick);
      watchSlot.appendChild(wrap);
      speed.onclick = () => { rate = rate === 1 ? 3 : 1; speed.textContent = '速さ ×' + rate; if (box.game) box.game.rate = rate; };
      // 上の図とカードに，えらんだ AI を出す
      function showRun(r, cur, who) {
        shown = r ? r.id : null;
        drawCurve(cv, r ? r.curve : cur, cloneWin);
        keyLine.textContent = ''; curveKey(r ? 'AI ' + r.id : who, cloneWin).forEach(k => { if (k) keyLine.appendChild(k); });
        if (r) { resSlot.textContent = ''; resSlot.appendChild(resultCard(r)); }
      }
      function watch(r) {
        watching = r.id;
        wrap.classList.remove('l6-hide');
        box.resetScore();
        box.config(watchConfig(r.policy, RULE, ['AI ' + r.id, RULE.name], 'normal', rate));
        quick.textContent = 'この 2 人が ' + (r.n_eval || 3000).toLocaleString() + ' ラリーすると：AI ' + r.id + ' が ' + pct(r.win) + ' 勝つ（表と同じ数字）';
        showRun(r);
        try { wrap.scrollIntoView({ block: 'nearest', behavior: 'smooth' }); } catch (e) { /* そのまま */ }
        table();
      }
      const cell = (th, cls, kids) => h('td', { class: cls || null, 'data-th': th }, kids);
      function table() {
        tbody.textContent = '';
        ST.runs.slice().reverse().forEach(r => {
          const pick = h('button', { class: 'l6-small' + (ST.chosen === r.id ? ' l6-on' : ''), 'data-l6-pick': r.id, text: ST.chosen === r.id ? '大会に出す AI' : '大会に出す',
            onclick: () => call('choose', { id: r.id }).then(x => { saved(x); table(); }) });
          tbody.appendChild(h('tr', { 'data-l6-run': r.id, class: shown === r.id ? 'l6-shown' : null }, cell('AI', 'l6-num', 'AI ' + r.id), cell('報酬', 'l6-wide', rewardText(r.rewards) + (r.courts.length > 1 ? '（4 コート）' : '')),
            cell('勝率', 'l6-num', h('b', { class: kindClass(r), text: pct(r.win) })), cell('1 ラリーの打数', 'l6-num', num(r.hits)), cell('強く打つ', 'l6-num', pct(r.strong)),
            cell('動いた距離', 'l6-num', num(r.move) + ' m'), cell('どんな AI', 'l6-nw', h('b', { class: kindClass(r), text: r.label })),
            cell('', 'l6-nw', [h('button', { class: 'l6-small' + (watching === r.id ? ' l6-on' : ''), 'data-l6-watch': r.id, text: '見る', onclick: () => watch(r) }), ' ', pick])));
        });
        goals.textContent = '';
        goals.appendChild(goalLine(ST.m3a, 'ルール AI への勝率が <b>' + Math.round(GOAL.win * 100) + '% 以上</b>の AI を作る（いちばん強い AI：' + pct(ST.best || 0) + '）'));
        const oddHtml = DATA.odd.map(o => (ST.odd.indexOf(o[0]) >= 0 ? '<b style="color:#1B7F4B; white-space:nowrap">✓ ' : '<b style="color:#70757A; white-space:nowrap">□ ') + esc(o[1]) + '</b>').join('　 ');
        goals.appendChild(goalLine(ST.m3b, 'へんな AI を <b>' + GOAL.odd + ' 種類</b>見つける：' + oddHtml));
        if (ST.m3) goals.appendChild(h('div', { class: 'l6-good', 'data-l6': 'm3done', style: 'font-weight:700', text: 'Mission 3 クリア！ 下の「考えよう」へ進もう．' }));
      }
      go.onclick = () => {
        go.disabled = true;
        const cur = [];
        prog.textContent = '学習中… 0 / ' + DATA.train.total.toLocaleString() + ' ラリー';
        showRun(null, cur, '学習中の AI'); table();
        train(Object.assign({}, rw), ['normal'], '', s => {
          cur.push([s.done, s.win]);
          prog.textContent = s.run ? '' : '学習中… ' + s.done.toLocaleString() + ' / ' + s.total.toLocaleString() + ' ラリー';
          drawCurve(cv, cur, cloneWin);
        }).then(s => {
          go.disabled = false;
          if (!s) { prog.textContent = ''; return; }
          ST.runs.push(s.run);
          showRun(s.run);
          table();
        });
      };
      app.appendChild(h('div', null, title('Mission 3　自分の AI を進化させよう！'),
        h('div', { class: 'l6-cols' },
          h('div', { class: 'l6-col' }, h('div', { class: 'l6-h', style: 'margin-top:0', text: '報酬：AI が何をしたら，何点あげるか（− は，ひく）' }), sliders, h('div', { class: 'l6-row' }, go, prog), h('div', null, statusEl)),
          h('div', { class: 'l6-col' }, cv, keyLine, resSlot)),
        h('div', { class: 'l6-h', text: 'めあて' }), goals,
        h('div', { class: 'l6-h', text: '作った AI（新しい順）' }),
        h('table', { class: 'l6-t l6-runs', 'data-l6': 'runs' }, h('thead', null, h('tr', null, h('th', { class: 'l6-num', text: 'AI' }), h('th', { text: '報酬' }), h('th', { class: 'l6-num', text: '勝率' }),
          h('th', { class: 'l6-num', text: '1 ラリーの打数' }), h('th', { class: 'l6-num', text: '強く打つ' }), h('th', { class: 'l6-num', text: '動いた距離' }),
          h('th', { text: 'どんな AI' }), h('th', { text: '' }))), tbody),
        h('div', { class: 'l6-note', 'data-l6': 'runsnote', text: '勝率 = ルール AI とのラリーに勝った割合．「見る」= その AI の試合と学習の図を見る．「大会に出す」= Final に出す AI をえらぶ（はじめは，合格した AI のうち，いちばん強いもの）．' }),
        watchSlot));
      if (ST.runs.length) showRun(ST.runs[ST.runs.length - 1]); else showRun(null, null, null);
      table();
      return { box: box };
    }

    // ───────────── Final ─────────────
    const SRC = { you: 'あなた', you4: 'あなた（4 コート）', file: 'クラスメイト', builtin: 'はじめから' };
    function rankTable(rows, caption) {
      return h('div', { style: 'display:inline-block; vertical-align:top; margin:0 26px 10px 0; max-width:100%' }, h('div', { class: 'l6-h', text: caption }),
        h('table', { class: 'l6-t', 'data-l6-rank': caption }, h('thead', null, h('tr', null, h('th', { class: 'l6-num', text: 'Rank' }), h('th', { text: 'AI Name' }), h('th', { class: 'l6-num', text: 'Wins' }),
          h('th', { class: 'l6-num', text: 'Losses' }), h('th', { class: 'l6-num', text: 'Draws' }), h('th', { class: 'l6-num', text: 'Win Rate' }))),
        h('tbody', null, rows.map(r => h('tr', { class: r.src === 'you' ? 'l6-me' : r.src === 'you4' ? 'l6-me4' : '' }, h('td', { class: 'l6-num', text: String(r.rank) }),
          h('td', { class: 'l6-nw' }, h('b', { text: r.name }), r.src === 'builtin' ? null : h('span', { class: 'l6-note', text: '　' + SRC[r.src] })), h('td', { class: 'l6-num', text: String(r.w) }), h('td', { class: 'l6-num', text: String(r.l) }),
          h('td', { class: 'l6-num', text: String(r.d) }), h('td', { class: 'l6-num', text: pct(r.rate) }))))));
    }
    function arenaMode() {
      const run = () => ST.runs.find(r => r.id === ST.chosen) || null;
      const own = h('div', { 'data-l6': 'own' }), name = h('input', { type: 'text', maxlength: 16, placeholder: 'AI の名前（16 字まで）', value: ST.name || '', 'data-l6': 'name' });
      const exp = h('button', { class: 'l6-main', 'data-l6': 'export', text: 'AI を書き出す' }), expNote = h('div', { class: 'l6-note', 'data-l6': 'exportnote' });
      // ファイルをえらぶボタン：ブラウザの英語のボタン（Choose Files）はかくして，日本語のボタンから開く
      const file = h('input', { type: 'file', accept: '.json,application/json', multiple: true, 'data-l6': 'file', class: 'l6-hide', tabindex: -1, 'aria-hidden': 'true' });
      const pickFile = h('button', { 'data-l6': 'pickfile', text: 'ファイルをえらぶ', onclick: () => file.click() }), upNote = h('div', { class: 'l6-note', 'data-l6': 'upnote', text: 'まだ，えらんでいません（いくつでも，まとめてえらべる）．' });
      const ents = h('div', { 'data-l6': 'entrants' });
      const start = h('button', { class: 'l6-main', 'data-l6': 'league', text: '大会をはじめる' }), lprog = h('span', { class: 'l6-note', 'data-l6': 'leagueprog' });
      const tables = h('div', { 'data-l6': 'tables' }), again = h('button', { 'data-l6': 'retrain', text: '4 つのコートで学習しなおす（' + (DATA.train.total / 10000) + ' 万ラリー，数秒）' }), aprog = h('span', { class: 'l6-note', 'data-l6': 'retrainprog' });
      const selA = h('select', { 'data-l6': 'selA' }), selB = h('select', { 'data-l6': 'selB' }), selC = h('select', { 'data-l6': 'selC' }), bw = h('button', { 'data-l6': 'watchpair', text: '見る' });
      const box = GameBox({ human: false }), speed = h('button', { class: 'l6-small', text: '速さ ×1' }), quick = h('div', { class: 'l6-note', 'data-l6': 'quick' });
      const watchWrap = h('div', { class: 'l6-hide' }, h('div', { class: 'l6-h', text: '観戦' }), h('div', { class: 'l6-row' }, selA, 'vs', selB, selC, bw, speed), box.el, quick);
      let pols = [], rate = 1;
      box.el.classList.add('l6-hide');                         // コートは，「見る」を押すまで出さない（何もない灰色の四角を見せない）
      speed.onclick = () => { rate = rate === 1 ? 3 : 1; speed.textContent = '速さ ×' + rate; if (box.game) box.game.rate = rate; };
      const courtsSlot = h('div', { 'data-l6': 'courts' });
      function showCourts() {
        const r = run(), r4 = ST.runs.slice().reverse().find(x => x.tag === '4courts' && x.id !== ST.chosen);
        courtsSlot.textContent = '';
        if (!r || !r.courts_win) return;
        const line = (label, x, key) => {
          const lo = Math.min.apply(null, M.WORLDS.map(k => x.courts_win[k]));
          return h('tr', { 'data-l6-courts': key }, h('td', { text: label }), M.WORLDS.map(k => h('td', { class: 'l6-num' }, h('b', { class: x.courts_win[k] === lo ? 'l6-bad' : '', text: pct(x.courts_win[k]) }))));
        };
        courtsSlot.appendChild(h('table', { class: 'l6-t' }, h('thead', null, h('tr', null, h('th', { text: 'ルール AI への勝率' }), M.WORLDS.map(k => h('th', { class: 'l6-num', text: DATA.model.worlds[k].name })))),
          h('tbody', null, line(r.courts.length > 1 ? '大会に出す AI' : 'ふつうのコートだけで学習した AI', r, 'one'), r4 ? line('4 つのコートで学習しなおした AI（★）', r4, 'four') : null)));
        courtsSlot.appendChild(h('div', { class: 'l6-note', text: '赤い数字は，その AI がいちばん弱いコート．数字は，コートごとに 1,500 ラリーして数えたもの．' }));
      }
      function showOwn() {
        const r = run();
        own.textContent = '';
        if (!r) own.appendChild(h('div', { class: 'l6-bad', text: '大会に出す AI が，まだありません．Mission 3 で AI を学習させてから，このセルをもう一度実行しよう（はじめから入っている AI だけの大会は，見られます）．' }));
        else own.appendChild(h('div', null, '大会に出す AI：', h('b', { text: 'AI ' + r.id }), '（報酬：' + rewardText(r.rewards) + '．ふつうのコートで，ルール AI への勝率 ' + pct(r.win) + '）'));
        exp.disabled = !r; again.disabled = !r;
        showCourts();
      }
      function showEnts(list) {
        if (list) ST.entrants = list;
        const L = ST.entrants || [];
        ents.textContent = '';
        ents.appendChild(h('div', null, '出る AI（' + L.length + '）：', L.map((e, i) => h('span', null, i ? '，' : '', h('b', { class: e.src === 'you' || e.src === 'you4' ? 'l6-na' : '', text: e.name }), e.src === 'file' ? h('span', { class: 'l6-note', text: '（クラスメイト）' }) : null))));
      }
      function showLeague(lg) {
        tables.textContent = '';
        if (!lg) return;
        tables.appendChild(h('div', { class: 'l6-note', 'data-l6': 'leaguenote', text: lg.k + ' の AI の総当たり．1 試合 = 1 つの組の，1 つのコートでの ' + lg.n + ' ラリー（多く取った方の勝ち）．4 つのコートで，1 つの AI が ' + ((lg.k - 1) * 4) + ' 試合．Win Rate = 試合に勝った割合（Mission 3 の「勝率」は，ラリーに勝った割合）．Wins が同じときは，取ったラリーが多い方が上．' }));
        tables.appendChild(rankTable(lg.table, '総合の順位（4 つのコートの合計）'));
        const mine = lg.table.find(r => r.src === 'you');
        if (mine) tables.appendChild(h('div', { 'data-l6': 'myrank', style: 'font-size:17px; margin:4px 0 10px' }, 'あなたの AI「' + mine.name + '」：総合 ', h('b', { class: 'l6-big', text: mine.rank + ' 位' }), ' / ' + lg.k + '　',
          h('span', { class: 'l6-note', text: Object.keys(lg.courts).map(k => lg.court_names[k] + ' ' + (lg.courts[k].find(r => r.src === 'you') || {}).rank + ' 位').join('，') })));
        const mine4 = lg.table.find(r => r.src === 'you4');
        if (mine4) tables.appendChild(h('div', { 'data-l6': 'myrank4', style: 'font-size:17px; margin:4px 0 10px' }, '4 つのコートで学習しなおした「' + mine4.name + '」：総合 ', h('b', { class: 'l6-big', text: mine4.rank + ' 位' }), ' / ' + lg.k + '　',
          h('span', { class: 'l6-note', text: Object.keys(lg.courts).map(k => lg.court_names[k] + ' ' + (lg.courts[k].find(r => r.src === 'you4') || {}).rank + ' 位').join('，') })));
        const wrapC = h('div', { class: 'l6-c4' });            // 広い画面では，コートごとの表が 2 つずつ横にならぶ（列の間をつめる）
        Object.keys(lg.courts).forEach(k => wrapC.appendChild(rankTable(lg.courts[k], lg.court_names[k])));
        tables.appendChild(wrapC);
      }
      function fillWatch() {
        if (!pols.length) return;
        [selA, selB].forEach((s, i) => { s.textContent = ''; pols.forEach((p, j) => s.appendChild(h('option', { value: j, text: p.name, selected: j === (i === 0 ? 0 : Math.min(pols.length - 1, pols.findIndex(q => q.src === 'builtin') < 0 ? 1 : pols.findIndex(q => q.src === 'builtin'))) }))); });
        selC.textContent = '';
        M.WORLDS.forEach(k => selC.appendChild(h('option', { value: k, text: DATA.model.worlds[k].name })));
        watchWrap.classList.remove('l6-hide');
      }
      bw.onclick = () => {
        const a = pols[+selA.value], b = pols[+selB.value], k = selC.value;
        if (!a || !b) return;
        box.el.classList.remove('l6-hide');
        box.resetScore();
        box.config(watchConfig(a, b, [a.name, b.name], k, rate));
        const n = 1000, st = M.play(a, b, M.World(k), n, 20261222);
        quick.textContent = DATA.model.worlds[k].name + 'で，この 2 人が ' + n.toLocaleString() + ' ラリーすると：' + a.name + ' ' + st.wins[0] + ' − ' + st.wins[1] + ' ' + b.name + '（引き分け ' + st.draws + '）';
      };
      function league() {
        start.disabled = true; again.disabled = true;
        const step = i => {
          lprog.textContent = '試合中… コート ' + (i + 1) + ' / ' + M.WORLDS.length + '（' + DATA.model.worlds[M.WORLDS[i]].name + '）';
          return call('league', { court: i }).then(r => {
            if (!saved(r)) return null;
            return r.next === null || r.next === undefined ? r : step(r.next);
          });
        };
        return step(0).then(r => {
          start.disabled = false; showOwn(); lprog.textContent = '';
          if (!r || !r.league) return null;
          ST.league = r.league; pols = r.policies;
          start.textContent = '大会をやり直す';
          showLeague(r.league); fillWatch(); showEnts(r.policies.map(p => ({ name: p.name, src: p.src })));
          return r;
        });
      }
      start.onclick = league;
      exp.onclick = () => {
        exp.disabled = true;
        call('export', { name: name.value }).then(r => {
          exp.disabled = false;
          if (!r || r.ok === false) { expNote.className = 'l6-bad'; expNote.textContent = r ? r.error : 'Python に届きませんでした．'; return; }
          saved(r);
          expNote.className = 'l6-note';
          expNote.textContent = '';
          expNote.appendChild(h('span', null, 'ファイル ', h('b', { text: r.file }), ' を書き出しました．ブラウザの「ダウンロード」フォルダに入ります' + (r.drive ? '（Google ドライブの sports-analytics-intro/L6_arena にもあります）' : '') + '．', h('b', { text: 'このファイルを，先生が言う場所に入れよう．' })));
          try { L6.download(r.file, r.text); } catch (e) { /* ダウンロードできなくても，フォルダにはある */ }
          showEnts(r.entrants); showOwn();
        });
      };
      file.addEventListener('change', () => {
        const fs = Array.from(file.files || []);
        if (!fs.length) return;
        Promise.all(fs.map(f => f.text().then(t => ({ name: f.name, text: t })))).then(list => call('upload', { files: list })).then(r => {
          if (!r) { upNote.className = 'l6-bad'; upNote.textContent = 'Python に届きませんでした．'; return; }
          upNote.className = r.bad.length ? 'l6-bad' : 'l6-good';
          upNote.textContent = (r.added.length ? '入れました：' + r.added.join('，') + '．' : '') + (r.bad.length ? '入れられませんでした：' + r.bad.join('／') : '') + (ST.league && r.added.length ? '「大会をやり直す」を押そう．' : '');
          showEnts(r.entrants);
          file.value = '';
        });
      });
      again.onclick = () => {
        const r = run();
        if (!r) return;
        again.disabled = true; start.disabled = true;
        aprog.textContent = '学習中…';
        train(r.rewards, M.WORLDS.slice(), '4courts', s => { aprog.textContent = s.run ? '' : '学習中… ' + s.done.toLocaleString() + ' / ' + s.total.toLocaleString() + ' ラリー'; }).then(s => {
          if (!s) { again.disabled = false; start.disabled = false; aprog.textContent = ''; return; }
          ST.runs = ST.runs.filter(x => x.tag !== '4courts' || x.id === ST.chosen).concat([s.run]);
          showCourts();
          const nm = '「' + (ST.name || 'あなたの AI').slice(0, 15) + '★」';
          aprog.textContent = '学習しなおした AI が，' + nm + 'という名前で大会に入りました．大会を，自動でやり直しています…';
          return league().then(x => { aprog.textContent = x ? '学習しなおした AI ' + nm + 'を入れて，大会を自動でやり直しました（「大会」のボタンは，押さなくてよい）．下の表と，③ の順位を見よう．' : ''; return x; });
        });
      };
      app.appendChild(h('div', null, title('Final　クラス対抗 AI チャンピオンシップ'),
        h('div', { class: 'l6-h', text: '① 自分の AI に名前をつけて，書き出す' }), own, h('div', { class: 'l6-row' }, name, exp, statusEl), expNote,
        h('div', { class: 'l6-h', text: '② クラスメイトの AI のファイルを入れる' }), h('div', { class: 'l6-row' }, pickFile, file, upNote), ents,
        h('div', { class: 'l6-h', text: '③ 大会をはじめる' }), h('div', { class: 'l6-row' }, start, lprog), tables,
        h('div', { class: 'l6-h', text: '④ コートが変わっても強い AI にする' }), h('div', { class: 'l6-row' }, again, aprog), courtsSlot,
        watchWrap));
      showOwn(); showEnts(); showLeague(ST.league);
      if (ST.league) start.textContent = '大会をやり直す';
      return { box: box };
    }

    const modes = { play: playMode, clone: cloneMode, train: trainMode, arena: arenaMode };
    const made = modes[DATA.mode]();
    rootEl.__l6 = { data: DATA, state: ST, box: made.box, pending: pending, call: call };      // テスト用
    call('ping', {}).then(r => { if (!r) setStatus('ng', 'Python につながっていません．「準備」のセルを実行してから，このセルをもう一度実行しよう．'); else if (r.where && statusEl.getAttribute('data-l6-status') === 'idle') setStatus(r.drive ? 'idle' : 'ng', r.where); });
  };
})(window);
