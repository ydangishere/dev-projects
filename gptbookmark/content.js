(() => {
  if (document.getElementById('gptbookmark-root')) return;

  const proseSelector = 'p, li, pre, blockquote, h1, h2, h3, h4, td, th, .markdown, .prose, [dir="auto"]';
  const excludedSelector = 'button, nav, header, footer, input, textarea, [role="navigation"], [contenteditable="true"], [hidden], [aria-hidden="true"], script, style';
  const keyPrefix = 'bookmark:';
  const highlightName = 'gptbookmark-saved';
  const turnSelector = '[data-testid^="conversation-turn-"], [data-turn-id], [data-turn="assistant"], [data-turn="user"], article[data-scroll-anchor]';
  const selector = '[data-message-author-role="user"], [data-message-author-role="assistant"]';
  const host = document.createElement('div');
  host.id = 'gptbookmark-root';
  const ui = host.attachShadow({mode: 'open'});
  document.documentElement.append(host);

  const highlightStyle = document.createElement('style');
  highlightStyle.textContent = '::highlight(gptbookmark-saved) { background-color: rgba(255, 213, 101, 0.3); color: #fff; }';
  document.head.append(highlightStyle);

  const openSansRegular = chrome.runtime.getURL('fonts/OpenSans-Regular.ttf');
  const openSansSemibold = chrome.runtime.getURL('fonts/OpenSans-SemiBold.ttf');

  ui.innerHTML = `
    <style>
      @font-face { font-family: "Open Sans"; src: url("${openSansRegular}") format("truetype"); font-style: normal;
        font-weight: 400; font-display: swap; }
      @font-face { font-family: "Open Sans"; src: url("${openSansSemibold}") format("truetype"); font-style: normal;
        font-weight: 600; font-display: swap; }
      :host {
        all: initial;
        --surface-panel: #17191c;
        --surface-card: #202328;
        --surface-raised: #292d33;
        --surface-hover: #32373e;
        --surface-title: #21372f;
        --surface-title-hover: #28473b;
        --border: #363b43;
        --border-strong: #4b525c;
        --text: #f1f3f5;
        --text-muted: #a8b0ba;
        --text-subtle: #7f8894;
        --accent: #7bd0aa;
        --accent-strong: #55b98d;
        --focus: #9dd7ff;
        --danger: #ff9a9a;
        --danger-surface: #442729;
        --shadow: 0 18px 54px rgba(0, 0, 0, .42);
        color: var(--text);
        color-scheme: dark;
        font: 14px/1.5 "Open Sans", Arial, sans-serif;
      }
      * { box-sizing: border-box; }
      button, input, select, textarea { font: inherit; }
      button { min-height: 34px; border: 1px solid var(--border); border-radius: 9px; cursor: pointer;
        color: var(--text); background: var(--surface-raised); padding: 7px 11px; transition: background-color .16s ease,
        border-color .16s ease, transform .16s ease; }
      button:hover:not(:disabled) { background: var(--surface-hover); border-color: var(--border-strong); }
      button:active:not(:disabled) { transform: translateY(1px); }
      button:disabled { cursor: not-allowed; opacity: .45; }
      button:focus-visible, input:focus-visible, select:focus-visible, textarea:focus-visible, summary:focus-visible {
        outline: 2px solid var(--focus); outline-offset: 2px; }
      button.primary { background: var(--accent-strong); border-color: var(--accent-strong); color: #07150f; font-weight: 600; }
      button.primary:hover:not(:disabled) { background: var(--accent); border-color: var(--accent); }
      button.ghost { background: transparent; }
      button.danger { color: var(--danger); background: var(--danger-surface); border-color: #6c3b3e; }
      #toggle, #add { position: fixed; z-index: 2147483647; color: #07150f; border: 1px solid #8bddb8;
        background: var(--accent); box-shadow: 0 8px 24px rgba(0, 0, 0, .32); }
      #toggle { top: 52px; left: 12px; min-height: 24px; height: 24px; display: inline-flex; align-items: center;
        gap: 6px; padding: 2px 8px; border-radius: 7px; font-size: 12px; line-height: 1; font-weight: 600; }
      #toggle svg { width: 13px; height: 13px; flex: 0 0 auto; }
      .brand-icon svg, #add svg { width: 17px; height: 17px; flex: 0 0 auto; }
      #add { width: 38px; height: 38px; border-radius: 50%; display: grid; place-items: center; padding: 0; }
      aside { position: fixed; inset: 12px 12px 12px auto; width: min(var(--panel-width, 380px), calc(100vw - 24px));
        z-index: 2147483646; display: flex; flex-direction: column; gap: 14px; padding: 16px; overflow: hidden;
        border: 1px solid var(--border); border-radius: 16px; background: var(--surface-panel); box-shadow: var(--shadow); }
      [hidden] { display: none !important; }
      .app-header, .toolbar, .actions { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
      .app-header { justify-content: space-between; flex-wrap: nowrap; padding-bottom: 2px; }
      .brand-group { display: flex; align-items: center; gap: 10px; min-width: 0; }
      .brand-icon { width: 36px; height: 36px; display: grid; place-items: center; border-radius: 10px;
        background: var(--surface-title); color: var(--accent); border: 1px solid #315044; }
      .brand-copy { min-width: 0; }
      .brand-copy strong { display: block; font-size: 16px; line-height: 1.2; letter-spacing: -.01em; }
      .brand-copy small { display: block; margin-top: 2px; }
      .filters { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
      .control { display: grid; gap: 6px; color: var(--text-muted); font-size: 12px; font-weight: 600; }
      input[type=search], .field, select, textarea { width: 100%; border: 1px solid var(--border); border-radius: 9px;
        color: var(--text); background: var(--surface-card); padding: 9px 10px; }
      input::placeholder, textarea::placeholder { color: var(--text-subtle); }
      textarea { min-height: 82px; resize: vertical; }
      .toolbar { padding-bottom: 2px; }
      .toolbar button { flex: 1 1 auto; font-size: 12px; }
      details { border: 1px solid var(--border); border-radius: 10px; background: var(--surface-card); }
      details > summary { cursor: pointer; padding: 10px 12px; color: var(--text-muted); font-weight: 600;
        list-style-position: inside; }
      details[open] > summary { border-bottom: 1px solid var(--border); color: var(--text); }
      .settings-grid { display: grid; gap: 10px; padding: 12px; }
      .setting { display: grid; grid-template-columns: 1fr minmax(118px, 1.4fr); gap: 12px; align-items: center;
        color: var(--text-muted); font-size: 12px; }
      .setting.checkbox { grid-template-columns: auto 1fr; }
      input[type=range] { width: 100%; accent-color: var(--accent); }
      input[type=checkbox] { accent-color: var(--accent-strong); }
      #toc { display: grid; gap: 6px; padding: 0 12px 12px; }
      #toc button { max-width: 100%; text-align: left; overflow-wrap: anywhere; }
      #status { min-height: 20px; color: var(--text-muted); font-size: 12px; overflow-wrap: anywhere; }
      #list { overflow: auto; flex: 1; min-height: 0; padding-right: 3px; scrollbar-color: var(--border-strong) transparent; }
      article { border: 1px solid var(--border); background: var(--surface-card); border-radius: 12px; padding: 11px;
        margin-bottom: 9px; box-shadow: 0 1px 0 rgba(255, 255, 255, .025) inset; }
      article p { overflow-wrap: anywhere; margin: 9px 1px; white-space: pre-wrap; color: var(--text-muted); }
      article form { display: grid; gap: 10px; }
      article form label { display: grid; gap: 5px; color: var(--text-muted); font-size: 12px; font-weight: 600; }
      article form > button { justify-self: start; }
      .jump { width: 100%; max-width: 100%; min-height: 38px; overflow-wrap: anywhere; text-align: left; font-weight: 600;
        color: #dff8ec; background: var(--surface-title); border-color: #315044; }
      .jump:hover:not(:disabled) { background: var(--surface-title-hover); border-color: #46715f; }
      .actions { margin-top: 10px; }
      .actions button { min-height: 30px; padding: 5px 9px; font-size: 12px; }
      small { color: var(--text-subtle); overflow-wrap: anywhere; }
      @media (max-width: 520px) {
        aside { inset: 8px; width: auto; padding: 14px; }
        .filters { grid-template-columns: 1fr; }
      }
      @media (prefers-reduced-motion: reduce) {
        *, *::before, *::after { scroll-behavior: auto !important; transition-duration: .01ms !important;
          animation-duration: .01ms !important; animation-iteration-count: 1 !important; }
      }
    </style>
    <button id="toggle" aria-expanded="false" aria-controls="panel">
      <svg viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M6.75 4.75A1.75 1.75 0 0 1 8.5 3h7A1.75 1.75 0 0 1 17.25 4.75V21L12 17.5 6.75 21V4.75Z" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/></svg>
      <span>Bookmarks</span>
    </button>
    <button id="add" hidden aria-label="Save selected text" title="Save selected text">
      <svg viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M12 5v14M5 12h14" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>
    </button>
    <aside id="panel" aria-label="GPTBookmark" hidden>
      <header class="app-header">
        <div class="brand-group">
          <span class="brand-icon" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none"><path d="M6.75 4.75A1.75 1.75 0 0 1 8.5 3h7A1.75 1.75 0 0 1 17.25 4.75V21L12 17.5 6.75 21V4.75Z" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/></svg></span>
          <span class="brand-copy"><strong>GPTBookmark</strong><small>Save what matters · v1.1.1</small></span>
        </div>
        <button id="close" class="ghost" aria-label="Close sidebar">Close</button>
      </header>
      <div class="filters">
        <label class="control"><span>Scope</span><select id="scope" aria-label="Bookmark scope">
          <option value="current">Current chat</option><option value="all">All chats</option>
        </select></label>
        <label class="control"><span>Search in</span><select id="mode" aria-label="Search content">
          <option value="saved">Bookmarks</option><option value="chat">Messages</option>
        </select></label>
      </div>
      <label class="control"><span>Search</span><input id="query" type="search" aria-label="Search" placeholder="Search bookmarks…"></label>
      <div class="toolbar" aria-label="Bookmark data tools">
        <button id="json">Export JSON</button><button id="md">Export Markdown</button>
        <button id="restore">Import JSON</button><input id="file" type="file" accept=".json,application/json" hidden>
      </div>
      <details><summary>Reading and display</summary>
        <div class="settings-grid">
          <label class="setting"><span>Panel width</span><input id="width" type="range" min="290" max="550" value="380"></label>
          <label class="setting"><span>Chat font size</span><input id="font" type="range" min="12" max="24" value="16"></label>
          <label class="setting"><span>Chat line height</span><input id="spacing" type="range" min="12" max="24" value="16"></label>
          <label class="setting checkbox"><input id="collapse" type="checkbox"><span>Collapse long answers</span></label>
        </div>
        <div id="toc"></div>
      </details>
      <div id="status" role="status" aria-live="polite"></div>
      <div id="list"></div>
    </aside>`;

  const $ = id => ui.getElementById(id);
  const bookmarks = new Map();
  const displayStyle = document.createElement('style');
  document.head.append(displayStyle);
  let currentPath = location.pathname;
  let candidate;
  let selectionIssue = 'Select text in a message, then choose the + button beside it.';
  let renderFrame;
  let selectionFrame;
  let saving = false;
  let settings = {width: 380, font: 16, spacing: 16, collapse: false};
  const expanded = new WeakSet();

  function threadId(path = location.pathname) {
    if (!/^\/(?:[a-z0-9_-]+(?:\/[a-z0-9_-]+)*\/?)?$/i.test(path)) return undefined;
    const route = path.match(/(?:^|\/)(c|share)\/([a-z0-9-]+)(?=\/|$)/i);
    if (route) return route.slice(1).join('/');
    return 'path:' + (path.replace(/\/$/, '') || '/');
  }

  function contentRoot() {
    return document.querySelector('main, [role="main"]') || document.body;
  }

  function messages() {
    const main = contentRoot();
    const candidates = [...main.querySelectorAll(selector + ', ' + turnSelector)];
    return candidates.filter(node => !node.querySelector(selector + ', ' + turnSelector));
  }

  function selectedMessage(range, available) {
    const containsRange = node => node.contains(range.startContainer) && node.contains(range.endContainer);
    const leaf = available.find(containsRange);
    if (leaf) return leaf;
    const start = range.startContainer.nodeType === Node.ELEMENT_NODE ? range.startContainer : range.startContainer.parentElement;
    const end = range.endContainer.nodeType === Node.ELEMENT_NODE ? range.endContainer : range.endContainer.parentElement;
    if (!start || !end || start.closest(excludedSelector) || end.closest(excludedSelector)) return null;
    const turn = start.closest(turnSelector);
    if (turn && containsRange(turn)) return turn;
    const prose = start.closest(proseSelector);
    if (prose && containsRange(prose)) return prose;
    const root = contentRoot();
    return root !== document.body && containsRange(root) ? root : null;
  }

  function messageId(message) {
    return message.closest('[data-message-id]')?.getAttribute('data-message-id')
      || message.closest('[data-turn-id]')?.getAttribute('data-turn-id') || '';
  }

  function textNodes(message) {
    const walker = document.createTreeWalker(message, NodeFilter.SHOW_TEXT, {
      acceptNode(node) {
        return node.parentElement.closest(excludedSelector)
          ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT;
      }
    });
    const nodes = [];
    for (let node = walker.nextNode(); node; node = walker.nextNode()) nodes.push(node);
    return nodes;
  }

  function anchorRange(nodes, start, length) {
    const range = document.createRange();
    let offset = 0;
    let started = false;
    for (const node of nodes) {
      const end = offset + node.length;
      if (!started && start < end) {
        range.setStart(node, start - offset);
        started = true;
      }
      if (started && start + length <= end) {
        range.setEnd(node, start + length - offset);
        return range;
      }
      offset = end;
    }
    return null;
  }

  function locate(bookmark, available) {
    let fallback;
    let score = -Infinity;
    if (bookmark.anchor === 'prose') {
      const root = contentRoot();
      available = [...available, ...[...root.querySelectorAll(proseSelector)].filter(node => !node.closest(excludedSelector)), root];
    }
    const turns = [...new Set(available.map(node => node.closest(turnSelector)).filter(Boolean))];
    for (const [index, message] of [...available, ...turns.filter(node => !available.includes(node))].entries()) {
      const nodes = textNodes(message);
      const content = nodes.map(node => node.data).join('');
      const sameMessage = bookmark.messageId && messageId(message) === bookmark.messageId;
      let start = content.indexOf(bookmark.quote);
      while (start !== -1) {
        const end = start + bookmark.quote.length;
        const context = Number(Boolean(bookmark.before) && content.slice(0, start).endsWith(bookmark.before))
          + Number(Boolean(bookmark.after) && content.slice(end).startsWith(bookmark.after));
        const confidence = (sameMessage ? 1000 : 0) + context * 20
          - Math.min(Math.abs(index - bookmark.index), 10) - Math.min(Math.abs(start - bookmark.offset), 1000) / 1000;
        if (confidence > score) {
          score = confidence;
          fallback = {message, range: anchorRange(nodes, start, bookmark.quote.length)};
        }
        start = content.indexOf(bookmark.quote, start + 1);
      }
      if (score >= 1000 && sameMessage) break;
    }
    return fallback;
  }

  function refreshHighlights(available) {
    if (!globalThis.Highlight || !CSS.highlights) return;
    const ranges = currentBookmarks().map(entry => locate(entry, available)?.range).filter(Boolean);
    CSS.highlights.set(highlightName, new Highlight(...ranges));
  }

  function currentBookmarks() {
    return [...bookmarks.values()].filter(bookmark => bookmark.thread === threadId());
  }

  function setPanel(open) {
    $('panel').hidden = !open;
    $('toggle').hidden = open;
    $('toggle').setAttribute('aria-expanded', String(open));
    if (open) render();
    else requestAnimationFrame(positionToggle);
  }

  function threadTitleElement() {
    const expected = document.title.replace(/\s*[-–—|]\s*ChatGPT.*$/i, '').trim().toLocaleLowerCase();
    if (!expected || expected === 'chatgpt') return null;
    const candidates = [...document.querySelectorAll('header button, header h1, header h2, main h1, main h2, main button')];
    return candidates
      .filter(element => {
        if (element.closest('nav')) return false;
        const rect = element.getBoundingClientRect();
        const text = element.textContent.trim().replace(/\s+/g, ' ').toLocaleLowerCase();
        return rect.width > 0 && rect.height > 0 && rect.top >= 0 && rect.top < 112
          && text.length > 2 && (text === expected || text.includes(expected) || expected.includes(text));
      })
      .sort((a, b) => a.getBoundingClientRect().width - b.getBoundingClientRect().width)[0] || null;
  }

  function positionToggle() {
    const toggle = $('toggle');
    if (toggle.hidden) return;
    const title = threadTitleElement();
    const rect = title?.getBoundingClientRect();
    const top = rect ? rect.bottom + 7 : 52;
    const left = (rect ? rect.left : 12) + 5;
    toggle.style.top = Math.max(8, Math.min(innerHeight - toggle.offsetHeight - 8, top)) + 'px';
    toggle.style.left = Math.max(8, Math.min(innerWidth - toggle.offsetWidth - 8, left)) + 'px';
  }

  function showSelection(show) {
    $('add').hidden = !show;
  }

  function queueSelection() {
    if (selectionFrame) return;
    selectionFrame = requestAnimationFrame(() => {
      selectionFrame = undefined;
      updateSelection();
    });
  }

  function updateSelection() {
    if (saving) return;
    const selection = window.getSelection();
    const thread = threadId();
    if (!selection?.rangeCount || selection.isCollapsed || !selection.toString().trim()) {
      showSelection(false);
      return;
    }
    candidate = undefined;
    showSelection(false);
    selectionIssue = "Couldn't use that selection. Select text within a single message and try again.";
    if (!thread) {
      selectionIssue = "This chat URL isn't supported.";
      return;
    }

    const range = selection.getRangeAt(0);
    const available = messages();
    const message = selectedMessage(range, available);
    if (!message) return;
    const index = Math.max(0, available.findIndex(node => message === node || message.contains(node)));
    const nodes = textNodes(message);
    const content = nodes.map(node => node.data).join('');
    const boundaryOffset = (container, boundary) => {
      const point = document.createRange();
      point.setStart(container, boundary);
      point.collapse(true);
      let total = 0;
      for (const node of nodes) {
        if (node === container) return total + boundary;
        if (point.comparePoint(node, 0) >= 0) break;
        total += node.length;
      }
      return total;
    };
    const start = boundaryOffset(range.startContainer, range.startOffset);
    const end = boundaryOffset(range.endContainer, range.endOffset);
    if (end <= start) return;
    const quote = content.slice(start, end);
    const excerpt = selection.toString().trim().slice(0, 20000);
    if (quote.length > 20000) {
      setPanel(true);
      status('Select fewer than 20,000 characters and try again.');
      return;
    }
    candidate = {thread, path: location.pathname, messageId: messageId(message), index, offset: start, quote, excerpt,
      anchor: available.includes(message) || message.matches(turnSelector) ? 'message' : 'prose',
      before: content.slice(Math.max(0, start - 40), start), after: content.slice(end, end + 40)};
    const rect = [...range.getClientRects()].filter(line => line.width && line.height).at(-1) || range.getBoundingClientRect();
    if (!rect.width && !rect.height) return;
    const panelLeft = $('panel').hidden ? innerWidth : $('panel').getBoundingClientRect().left;
    const rightLimit = rect.left < panelLeft ? panelLeft : innerWidth;
    $('add').style.left = Math.max(4, Math.min(rightLimit - 38, rect.left)) + 'px';
    const top = rect.bottom + 42 <= innerHeight ? rect.bottom + 8 : rect.top - 42;
    $('add').style.top = Math.max(4, top) + 'px';
    showSelection(true);
  }

  async function saveSelection() {
    if (saving) return;
    updateSelection();
    if (!candidate || candidate.path !== location.pathname) {
      setPanel(true);
      status(selectionIssue);
      return;
    }
    saving = true;
    try {
      const duplicate = currentBookmarks().some(item => item.messageId === candidate.messageId
        && item.index === candidate.index && item.offset === candidate.offset && item.quote === candidate.quote);
      if (duplicate) {
        setPanel(true);
        status('This text is already bookmarked.');
        return;
      }
      const bookmark = {...candidate, id: crypto.randomUUID(), created: Date.now(),
        threadTitle: document.title.slice(0, 500), title: candidate.excerpt.replace(/\s+/g, ' ').slice(0, 65), tag: '', note: ''};
      await writeBookmark(bookmark);
      setPanel(true);
      status('Bookmark saved.');
    } finally {
      saving = false;
      candidate = undefined;
      showSelection(false);
    }
  }

  async function writeBookmark(bookmark) {
    await chrome.storage.local.set({[keyPrefix + bookmark.id]: bookmark});
    bookmarks.set(bookmark.id, bookmark);
    render();
  }

  function status(message) {
    $('status').textContent = message;
  }

  function safe(handler) {
    return async event => {
      try { await handler(event); }
      catch (error) { status(error.message || 'Something went wrong. Try again.'); }
    };
  }

  function openAnchor(bookmark) {
    if (bookmark.thread !== threadId()) {
      const url = new URL(bookmark.path, location.origin);
      const hash = new URLSearchParams({gptbookmark: bookmark.id});
      url.hash = hash.toString();
      location.assign(url.href);
      return;
    }
    const target = locate(bookmark, messages());
    if (!target?.range) {
      status("Couldn't find the saved text in this chat.");
      return;
    }
    jump(target.message, target.range);
    status('');
  }

  function jump(message, range) {
    expanded.add(message);
    message.classList.remove('gptbookmark-collapsed');
    const target = range?.startContainer.parentElement || message;
    target.scrollIntoView({block: 'center', behavior: 'instant'});
    if (range) {
      let scroller = target;
      while (scroller && !(/auto|scroll/.test(getComputedStyle(scroller).overflowY)
        && scroller.scrollHeight > scroller.clientHeight)) scroller = scroller.parentElement;
      scroller ||= document.scrollingElement;
      const middle = scroller === document.scrollingElement ? innerHeight / 2
        : scroller.getBoundingClientRect().top + scroller.clientHeight / 2;
      const rect = range.getClientRects()[0] || range.getBoundingClientRect();
      scroller.scrollBy({top: rect.top - middle, behavior: 'smooth'});
    }
    if (!matchMedia('(prefers-reduced-motion: reduce)').matches) {
      target.animate([{outline: '2px solid #b47d08'}, {outline: '2px solid transparent'}], {duration: 1300});
    }
  }

  function button(label, action, className) {
    const element = document.createElement('button');
    element.textContent = label;
    if (className) element.className = className;
    element.onclick = safe(action);
    return element;
  }

  function paragraph(text) {
    const element = document.createElement('p');
    element.textContent = text;
    return element;
  }

  function editCard(card, bookmark) {
    const form = document.createElement('form');
    const fields = [['title', 'Bookmark name', 160], ['tag', 'Tag', 80], ['note', 'Note', 4000]];
    for (const [name, label, max] of fields) {
      const wrapper = document.createElement('label');
      const field = document.createElement(name === 'note' ? 'textarea' : 'input');
      field.className = 'field';
      field.name = name;
      field.maxLength = max;
      field.value = bookmark[name];
      wrapper.append(label, field);
      form.append(wrapper);
    }
    const save = document.createElement('button');
    save.textContent = 'Save changes';
    save.className = 'primary';
    const cancel = button('Cancel', () => {
      form.remove();
      render();
    }, 'ghost');
    cancel.type = 'button';
    const formActions = document.createElement('div');
    formActions.className = 'actions';
    formActions.append(save, cancel);
    form.append(formActions);
    form.onsubmit = safe(async event => {
      event.preventDefault();
      const fields = new FormData(form);
      form.remove();
      await writeBookmark({...bookmark, title: fields.get('title').trim() || bookmark.title,
        tag: fields.get('tag').trim(), note: fields.get('note').trim()});
      status('Bookmark updated.');
    });
    card.replaceChildren(form);
    form.elements.title.focus();
  }

  function cardFor(bookmark) {
    const card = document.createElement('article');
    card.append(button(bookmark.title, () => openAnchor(bookmark), 'jump'),
      paragraph(bookmark.excerpt.length > 240 ? bookmark.excerpt.slice(0, 240) + '…' : bookmark.excerpt));
    const meta = document.createElement('small');
    meta.textContent = [bookmark.tag, $('scope').value === 'all' ? bookmark.threadTitle : ''].filter(Boolean).join(' · ');
    if (meta.textContent) card.append(meta);
    if (bookmark.note) card.append(paragraph(bookmark.note));
    const actions = document.createElement('div');
    actions.className = 'actions';
    actions.append(button('Edit', () => editCard(card, bookmark), 'ghost'), button('Delete', () => {
      const confirm = button('Delete bookmark', async () => {
        await chrome.storage.local.remove(keyPrefix + bookmark.id);
        bookmarks.delete(bookmark.id);
        render();
        status('Bookmark deleted.');
      }, 'danger');
      actions.replaceChildren(confirm, button('Cancel', render, 'ghost'));
    }, 'danger'));
    card.append(actions);
    return card;
  }

  function matches(text, query) {
    const haystack = text.toLocaleLowerCase();
    return query.split(/\s+/).every(word => haystack.includes(word));
  }

  function renderList(available) {
    if ($('list').querySelector('form')) return;
    const query = $('query').value.trim().toLocaleLowerCase();
    const list = $('list');
    if ($('mode').value === 'chat') {
      $('query').placeholder = 'Search messages in this chat…';
      $('scope').disabled = true;
      const hits = query ? available.filter(message => matches(message.textContent, query)) : [];
      list.replaceChildren(...hits.map(message => {
        const content = message.textContent.trim();
        const offset = Math.max(0, content.toLocaleLowerCase().indexOf(query.split(/\s+/)[0]) - 30);
        const card = document.createElement('article');
        card.append(button(content.slice(offset, offset + 130), () => jump(message), 'jump'));
        return card;
      }));
      if (!hits.length) list.append(paragraph(query ? 'No matching messages.' : 'Enter a keyword to search this chat.'));
      return;
    }
    $('scope').disabled = false;
    $('query').placeholder = 'Search bookmarks…';
    const entries = $('scope').value === 'all' ? [...bookmarks.values()] : currentBookmarks();
    const hits = entries.filter(item => matches([item.title, item.tag, item.note, item.excerpt, item.threadTitle].join(' '), query));
    list.replaceChildren(...hits.sort((a, b) => b.created - a.created).map(cardFor));
    if (!hits.length) list.append(paragraph(query ? 'No matching bookmarks.' : 'Select text in a chat, then choose + to save it.'));
  }

  function render() {
    const available = messages();
    refreshHighlights(available);
    for (const message of available) {
      const collapsed = settings.collapse && message.matches('[data-message-author-role="assistant"]')
        && (message.textContent.length > 1800 || message.scrollHeight > 320) && !expanded.has(message);
      message.classList.toggle('gptbookmark-collapsed', collapsed);
    }
    if (!$('panel').hidden) {
      renderList(available);
      if ($('toc').parentElement.open) {
        const items = available.filter(message => message.matches('[data-message-author-role="user"]'));
        $('toc').replaceChildren(...items.map(message => button(message.textContent.trim().slice(0, 100), () => jump(message))));
      }
    }
    const requested = new URLSearchParams(location.hash.slice(1)).get('gptbookmark');
    const bookmark = bookmarks.get(requested);
    if (bookmark?.thread === threadId() && locate(bookmark, available)?.range) {
      history.replaceState(history.state, '', location.pathname + location.search);
      openAnchor(bookmark);
    }
    positionToggle();
  }

  function queueRender() {
    if (renderFrame) return;
    renderFrame = requestAnimationFrame(() => {
      renderFrame = undefined;
      if (currentPath !== location.pathname) {
        currentPath = location.pathname;
        candidate = undefined;
        showSelection(false);
        $('list').replaceChildren();
        status('');
      }
      render();
    });
  }

  function download(name, type, content) {
    const url = URL.createObjectURL(new Blob([content], {type}));
    const link = document.createElement('a');
    link.href = url;
    link.download = name;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  function validate(entry) {
    const limits = {id: 80, path: 300, messageId: 300, quote: 20000, excerpt: 20000,
      before: 40, after: 40, threadTitle: 500, title: 160, tag: 80, note: 4000};
    if (!entry || !/^[a-z0-9-]{1,80}$/i.test(entry.id) || !entry.quote
      || typeof entry.path !== 'string'
      || !threadId(entry.path) || threadId(entry.path) !== entry.thread
      || !['index', 'offset', 'created'].every(key => Number.isSafeInteger(entry[key]) && entry[key] >= 0)
      || !Object.entries(limits).every(([key, limit]) => typeof entry[key] === 'string' && entry[key].length <= limit)) {
      throw new Error('The backup contains an invalid bookmark. Choose a valid GPTBookmark backup.');
    }
    const bookmark = Object.fromEntries([...Object.keys(limits), 'thread', 'index', 'offset', 'created'].map(key => [key, entry[key]]));
    if (entry.anchor === 'prose') bookmark.anchor = 'prose';
    return bookmark;
  }

  function applySettings() {
    $('width').value = Math.min(550, Math.max(290, Number(settings.width) || 360));
    $('font').value = Math.min(24, Math.max(12, Number(settings.font) || 16));
    $('spacing').value = Math.min(24, Math.max(12, Number(settings.spacing) || 16));
    $('collapse').checked = settings.collapse === true;
    host.style.setProperty('--panel-width', $('width').value + 'px');
    const chatRules = [];
    if ($('font').value !== '16') chatRules.push('font-size:' + $('font').value + 'px');
    if ($('spacing').value !== '16') chatRules.push('line-height:' + Number($('spacing').value) / 10);
    displayStyle.textContent = `
      ${chatRules.length ? ':is(' + selector + ') :is(p,li,pre,blockquote) {' + chatRules.join(';') + '}' : ''}
      .gptbookmark-collapsed { max-height: 280px; overflow: hidden; cursor: zoom-in; }
    `;
  }

  $('toggle').onclick = () => setPanel(true);
  $('close').onclick = () => setPanel(false);
  $('add').onpointerdown = event => event.preventDefault();
  $('add').onclick = safe(saveSelection);
  for (const id of ['scope', 'mode', 'query']) {
    $(id).oninput = () => { $('list').replaceChildren(); render(); };
  }
  $('toc').parentElement.ontoggle = render;
  $('json').onclick = () => download('gptbookmark-backup.json', 'application/json',
    JSON.stringify({format: 'gptbookmark', version: 1, bookmarks: [...bookmarks.values()]}, null, 2));
  $('md').onclick = () => {
    const entries = $('scope').value === 'all' ? [...bookmarks.values()] : currentBookmarks();
    const md = entries.map(item => {
      const url = new URL(item.path, location.origin);
      url.hash = new URLSearchParams({gptbookmark: item.id}).toString();
      return '## ' + item.title + '\n\n' + url.href + '\n\n'
        + item.excerpt.split('\n').map(line => '> ' + line).join('\n')
        + (item.tag ? '\n\nTag: ' + item.tag : '') + (item.note ? '\n\n' + item.note : '');
    }).join('\n\n');
    download('gptbookmark.md', 'text/markdown;charset=utf-8', '# GPTBookmark\n\n' + md);
  };
  $('restore').onclick = () => $('file').click();
  $('file').onchange = safe(async event => {
    const file = event.target.files[0];
    event.target.value = '';
    if (!file) return;
    if (file.size > 10 * 1024 * 1024) throw new Error('The backup is larger than 10 MB. Choose a smaller file.');
    const backup = JSON.parse(await file.text());
    if (backup.format !== 'gptbookmark' || backup.version !== 1 || !Array.isArray(backup.bookmarks)) {
      throw new Error('Choose a JSON file exported by GPTBookmark.');
    }
    const entries = new Map(backup.bookmarks.map(item => {
      const bookmark = validate(item);
      return [bookmark.id, bookmark];
    }));
    const existing = await chrome.storage.local.get([...entries.keys()].map(id => keyPrefix + id));
    const pending = Object.fromEntries([...entries].filter(([id]) => !(keyPrefix + id in existing))
      .map(([id, entry]) => [keyPrefix + id, entry]));
    await chrome.storage.local.set(pending);
    for (const item of Object.values(pending)) bookmarks.set(item.id, item);
    render();
    const restoredCount = Object.keys(pending).length;
    status(restoredCount === 1 ? 'Restored 1 new bookmark.' : `Restored ${restoredCount} new bookmarks.`);
  });

  for (const id of ['width', 'font', 'spacing', 'collapse']) {
    $(id).onchange = safe(async () => {
      settings = {width: Number($('width').value), font: Number($('font').value),
        spacing: Number($('spacing').value), collapse: $('collapse').checked};
      applySettings();
      render();
      await chrome.storage.local.set({settings});
    });
  }

  document.addEventListener('selectionchange', queueSelection);
  document.addEventListener('pointerdown', event => {
    if (event.composedPath().includes(host)) return;
    candidate = undefined;
    selectionIssue = 'Select text in a message, then choose the + button beside it.';
    showSelection(false);
  }, true);
  document.addEventListener('pointerup', () => {
    updateSelection();
    queueSelection();
  }, true);
  document.addEventListener('keyup', queueSelection, true);
  document.addEventListener('scroll', queueSelection, {capture: true, passive: true});
  window.addEventListener('resize', () => { queueSelection(); positionToggle(); });
  window.addEventListener('popstate', queueRender);
  window.addEventListener('hashchange', queueRender);
  window.navigation?.addEventListener('navigatesuccess', queueRender);
  document.addEventListener('click', event => {
    const target = event.target.closest('.gptbookmark-collapsed');
    if (target && window.getSelection()?.isCollapsed) {
      expanded.add(target);
      target.classList.remove('gptbookmark-collapsed');
    }
  });
  new MutationObserver(queueRender).observe(document.body, {childList: true, subtree: true, characterData: true});
  chrome.storage.onChanged.addListener((changes, area) => {
    if (area !== 'local') return;
    for (const [key, change] of Object.entries(changes)) {
      if (key.startsWith(keyPrefix)) {
        const id = key.slice(keyPrefix.length);
        if (change.newValue) bookmarks.set(id, change.newValue);
        else bookmarks.delete(id);
      } else if (key === 'settings' && change.newValue) {
        settings = change.newValue;
        applySettings();
      }
    }
    queueRender();
  });
  chrome.storage.local.get(null).then(data => {
    for (const [key, value] of Object.entries(data)) {
      if (key.startsWith(keyPrefix)) bookmarks.set(value.id, value);
    }
    if (data.settings) settings = data.settings;
    applySettings();
    render();
  }).catch(error => {
    setPanel(true);
    status(error.message);
  });
})();
