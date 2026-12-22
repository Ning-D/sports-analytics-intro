// L5 の画面（sim.html）が使う「Python に送る」コード．
// テンプレートの BRIDGE の目印の場所に，l5.py がこのファイルの中身をそのまま入れる．
// Colab：google.colab.kernel.invokeFunction('l5_save', …)，クラシックの Jupyter：kernel.execute('l5_save_b64("…")')．
// どちらも使えないとき，または Google ドライブに入らなかったとき：状態の表示が赤くなり，「⬇ 保存」でファイル（l5_<key>.json）に保存できる（次に l5 のセルを実行すると，そのファイルを自動で読みこむ）．
(function (root) {
  const L5 = root.L5 = root.L5 || {};
  L5.widgets = L5.widgets || {};

  L5.send = function (key, value) {
    const s = JSON.stringify({ key: key, value: value });
    try {
      const colab = root.google && root.google.colab;
      if (colab && colab.kernel && colab.kernel.invokeFunction) {
        return colab.kernel.invokeFunction('l5_save', [s], {})
          .then(r => ({ ok: true, where: 'Colab', result: r && r.data ? r.data['application/json'] : null }))
          .catch(e => ({ ok: false, where: 'Colab', error: String(e) }));
      }
    } catch (e) { /* 次へ */ }
    let J = null;
    try { J = root.Jupyter || (root.parent && root.parent !== root && root.parent.Jupyter); } catch (e) { J = null; }
    if (J && J.notebook && J.notebook.kernel) {
      return new Promise(resolve => {
        const b64 = btoa(unescape(encodeURIComponent(s)));
        let out = '';
        J.notebook.kernel.execute('l5_save_b64("' + b64 + '")', {
          iopub: {
            output: msg => { if (msg.msg_type === 'stream') out += msg.content.text; },
            status: msg => {
              if (msg.content.execution_state !== 'idle') return;
              const m = out.match(/L5JSON:(.*)/);
              let result = null;
              try { result = m ? JSON.parse(m[1]) : null; } catch (e) { result = null; }
              resolve({ ok: !!m, where: 'Jupyter', result: result });
            },
          },
        }, { silent: false, store_history: false });
      });
    }
    return Promise.resolve({ ok: false, where: null, result: null });
  };

  L5.download = function (name, obj) {
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([JSON.stringify(obj)], { type: 'application/json' }));
    a.download = name;
    document.body.appendChild(a);
    a.click();
    setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 500);
  };

  // 結果が変わるたびに touch() を呼ぶ．300 ms まとめてから Python に送り，statusEl に結果を出す．
  //   const saver = L5.saver('m1_bird', () => ({tries: …}), statusEl);   saver.touch();   await saver.flush();
  L5.saver = function (key, getValue, statusEl, opts) {
    opts = opts || {};
    let timer = null, seq = 0, last = null;
    const show = (kind, text) => {
      if (!statusEl || opts.silent) return;
      statusEl.textContent = '';
      statusEl.setAttribute('data-l5-status', kind);
      statusEl.style.color = kind === 'ok' ? '#1B7F4B' : kind === 'ng' ? '#B3261E' : '#5F6368';
      const span = document.createElement('span');
      span.textContent = text;
      statusEl.appendChild(span);
      if (kind === 'ng') {
        const b = document.createElement('button');
        b.type = 'button';
        b.textContent = '⬇ 保存';
        b.style.cssText = 'margin-left:10px;font:inherit;padding:4px 12px;border:1px solid #B3261E;border-radius:6px;background:#fff;color:#B3261E;cursor:pointer';
        b.onclick = () => L5.download('l5_' + key + '.json', { key: key, value: getValue() });
        statusEl.appendChild(b);
      }
    };
    const push = () => {
      timer = null;
      const mine = ++seq;
      show('wait', '保存中…');
      last = L5.send(key, getValue()).then(r => {
        if (mine !== seq) return r;
        if (r.ok) show(r.result && r.result.safe === false ? 'ng' : 'ok', (r.result && r.result.msg) || '保存しました');
        else show('ng', '保存できませんでした．「⬇ 保存」でファイルに残そう．');
        if (opts.onResult) opts.onResult(r);
        return r;
      });
      return last;
    };
    return {
      touch: function () { if (timer) clearTimeout(timer); timer = setTimeout(push, opts.delay || 300); },
      flush: function () { if (timer) { clearTimeout(timer); return push(); } return last || Promise.resolve(null); },
      show: show,
    };
  };
})(window);
