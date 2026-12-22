// L4 の画面（language.html）が使う「Python を呼ぶ」コード．
// テンプレートの BRIDGE の目印の場所に，l4.py がこのファイルの中身をそのまま入れる．
// Colab：google.colab.kernel.invokeFunction('l4_call', …)，クラシックの Jupyter：kernel.execute('l4_call_b64("…")')．
// L4.call(op, args) → Promise<{ok, …}>．Python につながらないときは {ok: false, offline: true}．
(function (root) {
  const L4 = root.L4 = root.L4 || {};
  L4.widgets = L4.widgets || {};

  L4.call = function (op, args) {
    const s = JSON.stringify(Object.assign({ op: op }, args || {}));
    try {
      const colab = root.google && root.google.colab;
      if (colab && colab.kernel && colab.kernel.invokeFunction) {
        return colab.kernel.invokeFunction('l4_call', [s], {})
          .then(r => (r && r.data && r.data['application/json']) || { ok: false, error: '返事が空でした' })
          .catch(e => ({ ok: false, error: String(e && e.message ? e.message : e) }));
      }
    } catch (e) { /* 次へ */ }
    let J = null;
    try { J = root.Jupyter || (root.parent && root.parent !== root && root.parent.Jupyter); } catch (e) { J = null; }
    if (J && J.notebook && J.notebook.kernel) {
      return new Promise(resolve => {
        const b64 = btoa(unescape(encodeURIComponent(s)));
        let out = '';
        J.notebook.kernel.execute('l4_call_b64("' + b64 + '")', {
          iopub: {
            output: msg => { if (msg.msg_type === 'stream') out += msg.content.text; },
            status: msg => {
              if (msg.content.execution_state !== 'idle') return;
              const m = out.match(/L4JSON:(.*)/);
              let result = null;
              try { result = m ? JSON.parse(decodeURIComponent(escape(atob(m[1])))) : null; } catch (e) { result = null; }
              resolve(result || { ok: false, error: 'Python から返事がありません' });
            },
          },
        }, { silent: false, store_history: false });
      });
    }
    return Promise.resolve({ ok: false, offline: true, error: 'Python につながっていません．「準備」のセルを実行してから，このセルをもう一度実行しよう．' });
  };

  L4.download = function (name, obj) {
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([JSON.stringify(obj)], { type: 'application/json' }));
    a.download = name;
    document.body.appendChild(a);
    a.click();
    setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 500);
  };

  // 画面の状態が変わるたびに touch() を呼ぶ．300 ms まとめてから Python に送り，statusEl に結果を出す．
  L4.saver = function (key, getValue, statusEl, opts) {
    opts = opts || {};
    let timer = null, seq = 0, last = null;
    const show = (kind, text) => {
      if (!statusEl) return;
      statusEl.textContent = '';
      statusEl.setAttribute('data-l4-status', kind);
      statusEl.style.color = kind === 'ok' ? '#1B7F4B' : kind === 'ng' ? '#B3261E' : '#5F6368';
      const span = document.createElement('span');
      span.textContent = text;
      statusEl.appendChild(span);
      if (kind === 'ng') {
        const b = document.createElement('button');
        b.type = 'button';
        b.textContent = '⬇ 保存';
        b.style.cssText = 'margin-left:10px;font:inherit;padding:4px 12px;border:1px solid #B3261E;border-radius:6px;background:#fff;color:#B3261E;cursor:pointer';
        b.onclick = () => L4.download('l4_' + key + '.json', { key: key, value: getValue() });
        statusEl.appendChild(b);
      }
    };
    const push = () => {
      timer = null;
      const mine = ++seq;
      show('wait', '保存中…');
      last = L4.call('save', { key: key, value: getValue() }).then(r => {
        if (mine !== seq) return r;
        if (r.ok) show(r.safe === false ? 'ng' : 'ok', r.msg || '保存しました');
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
