// L6 の画面が使う「Python を呼ぶ」コード．l6.py が，app.html の目印の場所に，このファイルの中身をそのまま入れる．
// L6.call(name, data) → Promise<{ok, where, result}>．result は，l6.py の HANDLERS[name](data) が返したもの．
// Colab：google.colab.kernel.invokeFunction('l6_call', …)，クラシックの Jupyter：kernel.execute('l6_call_b64("…")')．
// 呼び出しは，1 つずつ順番に送る（記録 → 学習 の順が入れかわらないように）．
(function (root) {
  'use strict';
  const L6 = root.L6 = root.L6 || {};

  function send(s) {
    try {
      const colab = root.google && root.google.colab;
      if (colab && colab.kernel && colab.kernel.invokeFunction) {
        return colab.kernel.invokeFunction('l6_call', [s], {})
          .then(r => ({ ok: true, where: 'Colab', result: r && r.data ? r.data['application/json'] : null }))
          .catch(e => ({ ok: false, where: 'Colab', error: String(e), result: null }));
      }
    } catch (e) { /* 次へ */ }
    let J = null;
    try { J = root.Jupyter || (root.parent && root.parent !== root && root.parent.Jupyter); } catch (e) { J = null; }
    if (J && J.notebook && J.notebook.kernel) {
      return new Promise(resolve => {
        const b64 = btoa(unescape(encodeURIComponent(s)));
        let out = '';
        J.notebook.kernel.execute('l6_call_b64("' + b64 + '")', {
          iopub: {
            output: msg => { if (msg.msg_type === 'stream') out += msg.content.text; },
            status: msg => {
              if (msg.content.execution_state !== 'idle') return;
              const m = out.match(/L6JSON:(.*)/);
              let result = null;
              try { result = m ? JSON.parse(m[1]) : null; } catch (e) { result = null; }
              resolve({ ok: !!result, where: 'Jupyter', result: result });
            },
          },
        }, { silent: false, store_history: false });
      });
    }
    return Promise.resolve({ ok: false, where: null, result: null });
  }

  let queue = Promise.resolve();
  L6.call = function (name, data) {
    const s = JSON.stringify({ name: name, data: data === undefined ? null : data });
    const p = queue.then(() => send(s));
    queue = p.catch(() => null);
    return p;
  };

  L6.download = function (name, text, type) {
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([typeof text === 'string' ? text : JSON.stringify(text)], { type: type || 'application/json' }));
    a.download = name;
    document.body.appendChild(a);
    a.click();
    setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 500);
  };
})(window);
