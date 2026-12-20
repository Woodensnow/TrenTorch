(() => {
  const skip = 'script,style,noscript,template,svg,math,canvas,code,pre,kbd,samp,textarea,select,output,' +
    '[contenteditable]:not([contenteditable=false]),[translate=no]:not([data-tt-zh-guard]),.cm-editor,.monaco-editor,.katex,' +
    '[role=log],[role=textbox],.terminal,.console-output,.xterm,.markdown-body';
  const attrs = ['placeholder', 'title', 'aria-label'];
  const history = new WeakMap();
  const rotations = {
    'machine learning': '机器学习', 'CUDA kernels': 'CUDA 内核', inference: '模型推理',
    transformers: 'Transformer', 'system design': '系统设计', 'GPU programming': 'GPU 编程',
    'AI agents': 'AI 智能体'
  };
  const protectedArea = '.hero-copy #h1, .hn-pass';
  function guard(root) {
    if (root.nodeType !== Node.ELEMENT_NODE && root !== document) return;
    const targets = [...root.querySelectorAll(protectedArea)];
    if (root !== document && root.matches(protectedArea)) targets.push(root);
    for (const el of targets) {
      if (!el.hasAttribute('translate')) {
        el.setAttribute('data-tt-zh-guard', '');
        el.setAttribute('translate', 'no');
      }
    }
  }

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
    const prior = node.parentElement?.closest(".hero-copy #h1") && history.get(node);
    history.set(node, [prior ? prior[0] : node.nodeValue, text]);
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

  // Recover words before translation even if a browser translator wrapped
  // letters in extra elements. Never replace the site's animated spans.
  const known = new WeakMap();
  function texts(el) {
    const walk = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    const nodes = [];
    while (walk.nextNode()) nodes.push(walk.currentNode);
    return nodes;
  }

  function paint(el, text) {
    const nodes = texts(el);
    nodes.forEach((node, i) => write(node, i ? '' : text));
  }

  function repair(title) {
    const items = [...title.querySelectorAll('.hrot .it')];
    const keys = Object.keys(rotations);
    // Only use position as a fallback if every phrase has the expected
    // per-word letter counts. Unknown versions keep their original wording.
    const sameLayout = keys.length === items.length && items.every((item, i) =>
      [...item.querySelectorAll('.wd')].map(w => w.querySelectorAll('.ch').length).join(',')
      === keys[i].split(' ').map(w => w.length).join(','));
    items.forEach((item, i) => {
      const letters = [...item.querySelectorAll('.ch')];
      const raw = [...item.querySelectorAll('.wd')].map(w => w.textContent.trim()).join(' ');
      const src = known.get(item) || (Object.hasOwn(rotations, raw) ? raw : sameLayout && keys[i]);
      if (!src) return;
      known.set(item, src);
      const chars = [...rotations[src].replaceAll(' ', '')];
      if (chars.length > letters.length) return;
      letters.forEach((el, idx) => paint(el, chars[idx] || ''));
    });
    const fixed = [...title.querySelectorAll(':scope > .w:not(.hrot)')];
    if (sameLayout && fixed.length === 4 && fixed[3].querySelector('.stop')) {
      fixed.forEach((el, i) => {
        const nodes = texts(el).filter(n => !n.parentElement.closest('.stop'));
        nodes.forEach((n, j) => write(n, j ? '' : Object.values(heading)[i]));
      });
    }
  }

  function scan(root) {
    if (root.nodeType === Node.TEXT_NODE) return visit(root);
    if (root.nodeType !== Node.ELEMENT_NODE || root.closest(skip)) return;
    guard(root);
    if (root.matches('.hero-copy #h1')) repair(root);
    root.querySelectorAll('.hero-copy #h1').forEach(repair);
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
    const dirty = new Set();
    for (const r of records) {
      const el = r.target.nodeType === Node.TEXT_NODE ? r.target.parentElement : r.target;
      const title = el?.closest('.hero-copy #h1');
      if (title) dirty.add(title);
      if (r.type === 'childList') {
        for (const n of r.addedNodes) if (n.isConnected) scan(n);
      } else if (r.type === 'characterData') {
        visit(r.target);
      } else {
        const attr = r.target.getAttributeNode(r.attributeName);
        if (attr) visit(attr);
      }
    }
    for (const title of dirty) if (title.isConnected) repair(title);
  });

  function switchLanguage(zh) {
    observer.disconnect();
    if (zh) {
      scan(document.body);
      observer.observe(document.body, {
        subtree: true, childList: true, characterData: true, attributeFilter: attrs
      });
    } else {
      for (const el of document.querySelectorAll('[data-tt-zh-guard]')) {
        el.removeAttribute('translate');
        el.removeAttribute('data-tt-zh-guard');
      }
      const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT);
      for (let n = walk.nextNode(); n; n = walk.nextNode()) {
        if (n.nodeType === Node.TEXT_NODE) restore(n);
        else for (const attr of n.attributes) restore(attr);
      }
    }
  }

  // Shield only the fragmented headings during initial parsing. Wait until
  // the page has mounted before changing its text.
  const early = new MutationObserver(records => {
    for (const r of records) for (const n of r.addedNodes) guard(n);
  });
  function start() {
    early.disconnect();
    // Only touch a local development page if it identifies itself as TrenTorch.
    if (['localhost', '127.0.0.1'].includes(location.hostname) &&
        !/TrenTorch/i.test(document.title) &&
        !document.querySelector('a[aria-label="TrenTorch home"], a[href="https://github.com/TrenTorch/TrenTorch"]')) return;
    chrome.storage.onChanged.addListener((changes, area) => {
      if (area === 'local' && changes.zh) switchLanguage(changes.zh.newValue !== false);
    });
    chrome.storage.local.get({ zh: true }).then(({ zh }) => switchLanguage(zh));
  }
  if (document.readyState === 'loading') {
    if (location.hostname === 'trentorch.com' || location.hostname === 'www.trentorch.com') {
      guard(document);
      early.observe(document, { childList: true, subtree: true });
    }
    document.addEventListener('DOMContentLoaded', start, { once: true });
  } else start();
})();
