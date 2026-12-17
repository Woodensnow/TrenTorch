(() => {
  // Only touch a local development page if it identifies itself as TrenTorch.
  if (['localhost', '127.0.0.1'].includes(location.hostname) &&
      !/TrenTorch/i.test(document.title) &&
      !document.querySelector('a[aria-label="TrenTorch home"], a[href="https://github.com/TrenTorch/TrenTorch"]')) return;

  const skip = 'script,style,noscript,template,svg,math,canvas,code,pre,kbd,samp,textarea,select,output,' +
    '[contenteditable]:not([contenteditable=false]),[translate=no],.cm-editor,.monaco-editor,.katex,' +
    '[role=log],[role=textbox],.terminal,.console-output,.xterm,.markdown-body';
  const attrs = ['placeholder', 'title', 'aria-label'];
  const history = new WeakMap();
  const rotations = {
    'machine learning': '机器学习', 'CUDA kernels': 'CUDA 内核', inference: '模型推理',
    transformers: 'Transformer', 'system design': '系统设计', 'GPU programming': 'GPU 编程',
    'AI agents': 'AI 智能体'
  };
  const heading = { Learn: '动手实现', by: '从', building: '零', it: '开始' };

  function lookup(s, parent) {
    if (parent.matches('.hero-copy #h1 > .w') && Object.hasOwn(heading, s)) return heading[s];
    if (Object.hasOwn(messages, s)) return messages[s];
    if (parent.closest('.hn-pass')) {
      return s.replace(/^forward pass · neuron (\d+) → /i, '前向传播 · 神经元 $1 → ')
        .replace(/^reaches (\d+) of (\d+) outputs$/i, '连接 $1 / $2 个输出');
    }
    return s.replace(/^Hint (\d+) of (\d+)$/, '提示 $1 / $2')
      .replace(/^Show hint (\d+)$/, '查看提示 $1')
      .replace(/^Page (\d+) of (\d+)$/, '第 $1 页，共 $2 页');
  }

  function write(node, text) {
    if (node.nodeValue === text) return;
    history.set(node, [node.nodeValue, text]);
    node.nodeValue = text;
  }

  function visit(node) {
    const raw = node.nodeValue;
    if (raw == null || history.get(node)?.[1] === raw || !/[a-z]/i.test(raw)) return;
    const parent = node.ownerElement || node.parentElement;
    if (!parent || parent.closest(skip) || parent.closest('.hero-copy .hrot')) return;
    const key = raw.trim().replace(/\s+/g, ' ');
    const value = lookup(key, parent);
    if (key !== value) write(node, raw.replace(raw.trim(), () => value));
  }

  // Preserve every animated span, including the original per-letter timing.
  function rotate(item) {
    const letters = [...item.querySelectorAll('.ch')].flatMap(el =>
      [...el.childNodes].filter(n => n.nodeType === Node.TEXT_NODE));
    const src = [...item.querySelectorAll('.wd')].map(w => w.textContent.trim()).join(' ');
    if (!Object.hasOwn(rotations, src)) return;
    const chars = [...rotations[src].replace(/ /g, '')];
    if (chars.length > letters.length) return;
    letters.forEach((n, i) => write(n, chars[i] || ''));
  }

  function scan(root) {
    if (root.nodeType === Node.TEXT_NODE) return visit(root);
    if (root.nodeType !== Node.ELEMENT_NODE || root.closest(skip)) return;
    if (root.matches('.hero-copy .hrot .it')) rotate(root);
    root.querySelectorAll('.hero-copy .hrot .it').forEach(rotate);
    const walk = document.createTreeWalker(root, NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT, {
      acceptNode(n) {
        return n.nodeType === Node.ELEMENT_NODE && n.matches(skip)
          ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT;
      }
    });
    for (let n = root; n; n = walk.nextNode()) {
      if (n.nodeType === Node.TEXT_NODE) visit(n);
      else for (const key of attrs) {
        const attr = n.getAttributeNode(key);
        if (attr) visit(attr);
      }
    }
  }

  function restore(n) {
    const pair = history.get(n);
    if (pair && n.nodeValue === pair[1]) n.nodeValue = pair[0];
    history.delete(n);
  }

  const observer = new MutationObserver(records => {
    for (const r of records) {
      if (r.type === 'childList') {
        for (const n of r.addedNodes) if (n.isConnected) scan(n);
      } else if (r.type === 'characterData') {
        visit(r.target);
      } else {
        const attr = r.target.getAttributeNode(r.attributeName);
        if (attr) visit(attr);
      }
    }
  });

  function switchLanguage(zh) {
    observer.disconnect();
    if (zh) {
      scan(document.body);
      observer.observe(document.body, {
        subtree: true, childList: true, characterData: true, attributeFilter: attrs
      });
    } else {
      const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT);
      for (let n = walk.nextNode(); n; n = walk.nextNode()) {
        if (n.nodeType === Node.TEXT_NODE) restore(n);
        else for (const attr of n.attributes) restore(attr);
      }
    }
  }

  chrome.storage.onChanged.addListener((changes, area) => {
    if (area === 'local' && changes.zh) switchLanguage(changes.zh.newValue !== false);
  });
  chrome.storage.local.get({ zh: true }).then(({ zh }) => switchLanguage(zh));
})();
