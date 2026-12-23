(() => {
  // A popup opened with window.open keeps this window when its first blank page becomes the real
  // one, so listen on the window (which stays) rather than the document (which is replaced), once.
  // It runs in iframes too: recorder.py adds the path of iframes to a step from inside one.
  if (window.__clickerBotCapture) return;
  window.__clickerBotCapture = true;
  // Selectors, most stable first: a test id, an id or name that looks hand-written, the element's
  // role and visible name (found with Playwright's role= selector), a path from the nearest
  // ancestor with a stable id, and last the path from the top of the page, which breaks as soon
  // as the layout changes. A step keeps the first as its selector and up to two others as
  // fallbacks, which playback tries when the selector no longer finds exactly one element.
  const TEST_IDS = ['data-testid', 'data-test-id', 'data-test', 'data-qa', 'data-cy'];
  // Ids and names that frameworks generate change between visits or builds.
  const generated = value => /\d{3,}|[0-9a-f]{8}|^[\d:_-]|:/i.test(value) ||
    /^(ember|yui|ext-gen|mui-|react-select-|radix-|headlessui-|downshift-|rc-)/i.test(value);
  const unique = css => {
    try { return document.querySelectorAll(css).length === 1; } catch { return false; }
  };
  const clean = text => (text || '').replace(/\s+/g, ' ').trim();
  const visible = el => el.getClientRects().length > 0;
  const ROLES = ['button', 'link', 'textbox', 'searchbox', 'spinbutton', 'checkbox', 'radio', 'combobox',
                 'listbox', 'slider', 'switch', 'tab', 'menuitem', 'option'];
  const INPUT_ROLES = {button: 'button', submit: 'button', reset: 'button', image: 'button', checkbox: 'checkbox',
                       radio: 'radio', search: 'searchbox', number: 'spinbutton', range: 'slider', text: 'textbox',
                       email: 'textbox', tel: 'textbox', url: 'textbox'};
  function roleOf(el) {
    const explicit = (el.getAttribute('role') || '').trim().split(/\s+/)[0];
    if (ROLES.includes(explicit)) return explicit;
    if (explicit) return null;  // a role we do not name selectors by
    const tag = el.localName;
    if (tag === 'button') return 'button';
    if (tag === 'a') return el.hasAttribute('href') ? 'link' : null;
    if (tag === 'textarea') return 'textbox';
    if (tag === 'select') return el.multiple || el.size > 1 ? 'listbox' : 'combobox';
    if (tag !== 'input') return null;
    if (el.hasAttribute('list')) return 'combobox';
    return INPUT_ROLES[(el.getAttribute('type') || 'text').toLowerCase()] || null;
  }
  // The text of a label without the controls inside it, such as a select's options.
  function labelText(label) {
    const copy = label.cloneNode(true);
    copy.querySelectorAll('input,select,textarea,button').forEach(control => control.remove());
    return clean(copy.textContent);
  }
  // Close to the accessible name the browser computes; when they differ, the role selector finds
  // nothing or several elements on replay and the fallbacks take over.
  function nameOf(el) {
    const ids = el.getAttribute('aria-labelledby');
    if (ids) {
      const text = clean(ids.split(/\s+/).map(id => document.getElementById(id)?.textContent || '').join(' '));
      if (text) return text;
    }
    const aria = clean(el.getAttribute('aria-label'));
    if (aria) return aria;
    if (el.matches('input[type=button],input[type=submit],input[type=reset]')) return clean(el.value);
    if (el.matches('input[type=image]')) return clean(el.alt);
    if (el.matches('input,select,textarea')) {
      const labels = [...(el.labels || [])].map(labelText).filter(Boolean);
      return labels.length ? labels.join(' ') : clean(el.title) || clean(el.placeholder);
    }
    return clean(el.textContent) || clean(el.title);
  }
  // CSS-generated text, such as an icon font's glyph, is part of the browser's name but not of ours.
  const GENERATED_NONE = ['none', 'normal', '""', "''"];
  function decorated(el) {
    return [el, ...el.querySelectorAll('*')].slice(0, 50).some(node =>
      ['::before', '::after'].some(part => !GENERATED_NONE.includes(getComputedStyle(node, part).content)));
  }
  function roleSelector(el) {
    const role = roleOf(el);
    const name = role && !el.hasAttribute('aria-label') && decorated(el) ? '' : role && nameOf(el);
    if (!name || name.length > 60) return null;  // long texts change too often to find an element by
    const lower = name.toLowerCase();
    const same = [...document.querySelectorAll('button,a[href],input,select,textarea,[role]')]
      .filter(other => roleOf(other) === role && visible(other) && nameOf(other).toLowerCase() === lower);
    return same.length === 1 && same[0] === el ? 'role=' + role + '[name=' + JSON.stringify(name) + 'i]' : null;
  }
  // An attribute selector that finds only this element and does not look generated.
  function stableAttribute(el) {
    for (const key of [...TEST_IDS, 'id', 'name']) {
      const value = el.getAttribute(key);
      if (!value || (key === 'id' || key === 'name') && generated(value)) continue;
      const css = el.localName + '[' + key + '=' + CSS.escape(value) + ']';
      if (unique(css)) return css;
    }
    return null;
  }
  function path(el, stop) {
    const parts = [];
    while (el && el !== stop && el !== document.documentElement) {
      const siblings = [...el.parentElement.children].filter(n => n.localName === el.localName);
      parts.unshift(el.localName + ':nth-of-type(' + (siblings.indexOf(el) + 1) + ')');
      el = el.parentElement;
    }
    return parts.join(' > ');
  }
  function anchoredPath(el) {
    for (let node = el.parentElement; node && node !== document.body; node = node.parentElement) {
      const base = stableAttribute(node);
      if (!base) continue;
      const css = base + ' > ' + path(el, node);
      if (unique(css)) return css;
    }
    return null;
  }
  function candidates(el) {
    if (el === document.documentElement) return ['html'];
    const found = [];
    for (const key of [...TEST_IDS, 'id', 'name']) {
      const value = el.getAttribute(key);
      if (!value || (key === 'id' || key === 'name') && generated(value)) continue;
      const css = el.localName + '[' + key + '=' + CSS.escape(value) + ']';
      if (unique(css)) found.push(css);
    }
    found.push(roleSelector(el), anchoredPath(el), 'html > ' + path(el, null));
    return [...new Set(found.filter(Boolean))];
  }
  const selector = el => candidates(el)[0];
  // The selector of an iframe element in this document, for the frame path of steps recorded inside
  // it; recorder.py calls it from the parent frame. An iframe's title is a stable name too.
  window.__clickerBotFrameSelector = el => {
    const title = el.getAttribute('title');
    const css = title && el.localName + '[title=' + CSS.escape(title) + ']';
    const found = candidates(el);
    return found[0].startsWith('html > ') && css && unique(css) ? css : found[0];
  };
  // A step's selector and fallbacks; the page path, when it is not the selector, is always the last fallback.
  function target(el) {
    const [first, ...rest] = candidates(el);
    if (!rest.length) return {selector: first};
    const fallbacks = rest.length > 2 ? [rest[0], rest[rest.length - 1]] : rest;
    return {selector: first, fallbacks};
  }
  window.addEventListener('focusin', event => {
    const el = event.target;
    if (!event.isTrusted || !(el instanceof HTMLInputElement)) return;  // the control bar is a shadow host, not an input
    let kind;
    if (el.type === 'password') kind = 'password';
    else if (['text', 'email'].includes(el.type) &&
             (el.type === 'email' || /username|user.name|login|email/i.test([el.autocomplete, el.id, el.name].join(' ')))) kind = 'username';
    if (kind) window.recordAction({action: 'accountFocus', kind, ...target(el), url: location.href});
  }, true);
  // A press held still for HOLD_MS becomes a hold step, and one moved over DRAG_MOVE onto another
  // element becomes a drag step, instead of a click.
  const HOLD_MS = 600, HOLD_MOVE = 6, DRAG_MOVE = 20;
  let press = null, skipClickUntil = 0, html5 = null, lastOver = null;
  // The element a drag is about: the draggable item, or a nearby element with a stable id.
  function anchor(el) {
    const marked = el.closest('[draggable=true]');
    if (marked) return marked;
    for (let node = el, depth = 0; node && depth < 3; node = node.parentElement, depth++)
      if (node.id || node.hasAttribute('data-testid')) return node;
    return el;
  }
  const ignored = el => !(el instanceof Element) || el.localName === 'clicker-bot-overlay' ||
                        el === document.body || el === document.documentElement;
  function recordDrag(source, dropped) {
    window.recordAction({action: 'drag', url: location.href, ...source, to: selector(anchor(dropped)),
                         tag: 'drag'});
  }
  window.addEventListener('pointerdown', event => {
    const el = event.target;
    press = event.isTrusted && event.button === 0 && !ignored(el)
      ? {target: el, x: event.clientX, y: event.clientY, at: performance.now(),
         // Taken now: the element may move or be re-rendered while it is dragged.
         source: target(anchor(el)),
         canDrag: !el.closest('input,textarea,select,[contenteditable=""],[contenteditable=true]')}
      : null;
  }, true);
  window.addEventListener('pointerup', event => {
    const start = press;
    press = null;
    if (!start || !event.isTrusted) return;
    const held = performance.now() - start.at;
    const moved = Math.hypot(event.clientX - start.x, event.clientY - start.y);
    if (moved > DRAG_MOVE) {
      if (!start.canDrag || String(getSelection())) return;  // selecting text, not dragging
      const sourceEl = start.target.isConnected ? anchor(start.target) : null;
      const below = document.elementsFromPoint(event.clientX, event.clientY)
        .find(el => !ignored(el) && !(sourceEl && sourceEl.contains(el)));
      if (!below) return;
      skipClickUntil = performance.now() + 400;
      recordDrag(start.source, below);
      return;
    }
    if (held < HOLD_MS || moved > HOLD_MOVE) return;
    skipClickUntil = performance.now() + 400;  // the click the browser fires on release
    const el = start.target.closest('button,a,input,select,textarea,[role=button]') || start.target;
    window.recordAction({action: 'hold', url: location.href, ...target(el), tag: el.localName,
                         duration: Math.min(30, Math.round(held / 100) / 10)});
  }, true);
  // Native (HTML5) drag and drop: the browser sends no pointerup or click for it.
  window.addEventListener('dragstart', event => {
    press = null;
    const el = event.isTrusted && !ignored(event.target) ? anchor(event.target) : null;
    // Where it sat, to notice lists that move the item while it is dragged (SortableJS and the like).
    html5 = el && {el, source: target(el), parent: el.parentElement, index: indexIn(el)};
    lastOver = null;
  }, true);
  window.addEventListener('dragover', event => {
    if (html5 && !ignored(event.target)) lastOver = event.target;
  }, true);
  function indexIn(el) {
    return el.parentElement ? [...el.parentElement.children].indexOf(el) : -1;
  }
  function finishHtml5(target) {
    const {el, source, parent, index} = html5;
    html5 = null;
    skipClickUntil = performance.now() + 400;
    // A list moved the item while it was dragged: the drop lands on the item or the list itself, so
    // record its new place instead; on replay, drop onto whatever holds that place.
    const now = indexIn(el);
    if (parent && el.parentElement === parent && now !== index && now >= 0)
      return window.recordAction({action: 'drag', url: location.href, ...source,
                                  to: selector(parent) + ' > :nth-child(' + (now + 1) + ')', tag: 'drag'});
    if (target && !el.contains(target)) recordDrag(source, target);
  }
  window.addEventListener('drop', event => {
    if (html5 && !ignored(event.target)) finishHtml5(event.target);
  }, true);
  window.addEventListener('dragend', () => {
    // No drop event: the page did not accept the drop, or a list moved the item under the pointer.
    if (html5) finishHtml5(lastOver);
    lastOver = null;
  }, true);
  // Typing reports every keystroke; building a selector scans the whole page, so the field's
  // selector is built on its first input and reused while it keeps focus. Leaving the field, or a
  // change to an attribute a selector can use, builds it again.
  let typing = null;  // {el, found, watcher}
  function typingTarget(el) {
    if (typing && typing.el === el) return typing.found;
    forgetTyping();
    const watcher = new MutationObserver(forgetTyping);
    watcher.observe(el, {attributes: true, attributeFilter: [...TEST_IDS, 'id', 'name', 'role', 'aria-label',
                                                             'aria-labelledby', 'placeholder', 'title', 'type']});
    typing = {el, found: target(el), watcher};
    return typing.found;
  }
  function forgetTyping() {
    if (typing) typing.watcher.disconnect();
    typing = null;
  }
  window.addEventListener('focusout', forgetTyping, true);

  // Rich text editors (TinyMCE and the like) are a contenteditable element, not an input. A step keeps
  // the editor's plain text, one line per block, which is how playback's fill() types it back.
  function editorOf(el) {
    if (!(el instanceof HTMLElement) || !el.isContentEditable) return null;
    while (el.parentElement && el.parentElement.isContentEditable) el = el.parentElement;
    return el;
  }
  function editorText(editor) {
    const lines = [];
    let open = false;  // whether text still goes to the last line
    (function walk(parent) {
      const keepSpaces = getComputedStyle(parent).whiteSpace.startsWith('pre');
      for (const node of parent.childNodes) {
        if (node instanceof Text) {
          const text = keepSpaces ? node.data : node.data.replace(/[ \t\r\n]+/g, ' ');
          if (!open && (!text || text === ' ' && !keepSpaces)) continue;  // space between blocks
          if (!open) lines.push('');
          open = true;
          lines[lines.length - 1] += text;
        } else if (node.localName === 'br') {
          if (!open) lines.push('');
          open = false;
        } else if (node instanceof Element) {
          const display = getComputedStyle(node).display;
          if (display === 'none') continue;
          const block = !display.startsWith('inline') && display !== 'contents';
          if (block) open = false;
          walk(node);
          if (block) open = false;
        }
      }
    })(editor);
    return lines.join('\n').replace(/\u00a0/g, ' ').replace(/\ufeff/g, '');  // editors mark the caret with U+FEFF
  }
  // The last known text of each editor: formatting, such as bold, reports input too but types nothing.
  const editorTexts = new WeakMap();
  window.addEventListener('focusin', event => {
    const editor = editorOf(event.target);
    if (editor) editorTexts.set(editor, editorText(editor));
  }, true);

  function record(event) {
    if (!event.isTrusted || !(event.target instanceof Element)) return;
    if (event.target.localName === 'clicker-bot-overlay') return;  // Bitir / İptal / Durdur bar
    if (event.type === 'click' && performance.now() < skipClickUntil) return;
    let el = event.target;
    const action = event.type;
    const step = {action, url: location.href};
    if (action === 'click') {
      el = el.closest('button,a,input,select,textarea,[role=button]') || el;
      Object.assign(step, {x: event.clientX, y: event.clientY, scrollX, scrollY});
      if (el.matches('canvas,svg')) {
        const box = el.getBoundingClientRect();
        step.position = {x: event.clientX - box.left - el.clientLeft, y: event.clientY - box.top - el.clientTop};
      }
    } else if (action === 'change') {
      if (!el.matches('select')) return;
      step.action = 'select';
      step.values = Array.from(el.selectedOptions, option => option.value);
    } else if (action === 'keydown') {
      if (event.key !== 'Enter' || !el.matches('input')) return;
    } else if (editorOf(el)) {
      el = editorOf(el);
      step.value = editorText(el);
      if (editorTexts.get(el) === step.value) return;
      editorTexts.set(el, step.value);
    } else {
      if (!el.matches('textarea,input:not([type]),input:is([type=text],[type=email],[type=search],[type=tel],[type=url],[type=number])')) return;
      if (/cc-|one-time-code|password/i.test(el.autocomplete)) return;
      step.value = el.value;
    }
    Object.assign(step, action === 'input' ? typingTarget(el) : target(el), {tag: el.localName});
    window.recordAction(step);
  }
  for (const event of ['click', 'input', 'change', 'keydown']) window.addEventListener(event, record, true);
})();
