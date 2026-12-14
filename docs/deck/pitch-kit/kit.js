/* Pitch Deck Kit · navigation + choreography. No dependencies.
 * Choreography: every [data-in] gets --d (delay) from its DOM order (or data-at="n" to pin it; same n = at once;
 * data-delay="ms" = absolute). The step between elements comes from --step and is compressed to stay under --budget.
 * --idle marks when idle animations start: after everything has entered.
 * UI strings can be overridden before this script runs: window.PITCH_STRINGS = { copy: 'copiar', ... } */
(() => {
  'use strict';
  const T = Object.assign({ copy: 'copy', copied: 'copied', copyManually: 'copy it by hand', pause: 'Pause animations', resume: 'Resume animations', expand: 'Expand', collapse: 'Exit full screen (Esc)' }, window.PITCH_STRINGS);
  const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const slides = $$('.slide'), root = document.documentElement;
  const reduce = matchMedia('(prefers-reduced-motion: reduce)');
  const store = { get: k => { try { return localStorage.getItem(k); } catch { return null; } }, set: (k, v) => { try { localStorage.setItem(k, v); } catch {} } };
  const themeKey = 'pitch-theme:' + location.pathname;   // per deck: a dark-first style must not inherit another deck's choice
  const num = (el, name) => parseFloat(getComputedStyle(el).getPropertyValue(name)) || 0;
  let cur = -1, timers = [];

  function choreograph(slide) {
    const els = $$('[data-in]', slide);
    let rank = -1;
    const ranks = els.map(el => { rank = el.dataset.at !== undefined ? +el.dataset.at : rank + 1; return rank; });
    const max = Math.max(1, ...ranks);
    const step = Math.min(num(slide, '--step'), num(slide, '--budget') / max);
    let end = max * step + num(slide, '--dur');
    els.forEach((el, i) => { const d = el.dataset.delay !== undefined ? +el.dataset.delay : Math.round(ranks[i] * step); el.style.setProperty('--d', d + 'ms'); end = Math.max(end, d + num(slide, '--dur')); });
    slide.style.setProperty('--idle', Math.round(end + 400) + 'ms');
    return step;
  }

  function counters(slide) {
    $$('[data-count]', slide).forEach(el => {
      const to = +el.dataset.count, sep = el.dataset.sep ?? ',', fmt = n => String(n).replace(/\B(?=(\d{3})+(?!\d))/g, sep);
      if (root.dataset.motion === 'off' || reduce.matches) return void (el.textContent = fmt(to));
      const delay = parseFloat(el.style.getPropertyValue('--d')) || 0, ms = +el.dataset.ms || 1100;
      el.textContent = fmt(0);
      timers.push(setTimeout(() => {
        const t0 = performance.now();
        (function f(t) { const p = Math.min(1, (t - t0) / ms); el.textContent = fmt(Math.round(to * (1 - (1 - p) ** 3))); if (p < 1) requestAnimationFrame(f); })(t0);
      }, delay));
    });
  }

  function show(i) {
    timers.forEach(clearTimeout); timers = [];
    cur = Math.max(0, Math.min(slides.length - 1, i));
    slides.forEach((s, k) => { s.classList.toggle('active', k === cur); s.inert = k !== cur; });
    const s = slides[cur];
    root.dataset.tier = s.dataset.tier || 'build';
    choreograph(s); counters(s);
    $$('.embed', s).forEach(el => { const f = $('iframe', el); if (!f.getAttribute('src')) f.src = f.dataset.src; fit(el); });
    $('#cur').textContent = cur + 1; $('#tot').textContent = slides.length;
    $('#wnum').textContent = String(cur + 1).padStart(2, '0');
    $('#seclabel').textContent = s.dataset.sec || '';
    $('#prog').style.transform = `scaleX(${(cur + 1) / slides.length})`;
    $('#prev').disabled = cur === 0; $('#next').disabled = cur === slides.length - 1;
    s.scrollTop = 0;
    try { history.replaceState(null, '', '#' + (cur + 1)); } catch {}
  }


  // embedded pages: scale to width, restart and expand
  const embeds = $$('.embed');
  const fit = el => {
    const w = +el.dataset.w, h = +el.dataset.h, full = el.classList.contains('full');
    const s = full ? Math.min(innerWidth / w, innerHeight / h) : el.clientWidth / w;
    const f = $('iframe', el); f.style.transform = `scale(${s})`;
    if (full) { f.style.left = (innerWidth - w * s) / 2 + 'px'; f.style.top = (innerHeight - h * s) / 2 + 'px'; el.style.height = ''; }
    else { f.style.left = f.style.top = '0'; el.style.height = h * s + 'px'; }
  };
  const fitAll = () => embeds.forEach(fit);
  addEventListener('resize', fitAll);
  const reload = el => { const f = $('iframe', el), src = f.dataset.src; f.removeAttribute('src'); requestAnimationFrame(() => { f.src = src; }); };
  const expand = (el, on) => { el.classList.toggle('full', on); const b = $('[data-embed-full]', el.parentElement); if (b) b.textContent = on ? T.collapse : T.expand; fit(el); };
  embeds.forEach(el => {
    el.dataset.ready = '';
    const bar = el.nextElementSibling;
    $('[data-embed-reset]', bar).onclick = () => reload(el);
    $('[data-embed-full]', bar).onclick = () => expand(el, !el.classList.contains('full'));
  });
  addEventListener('message', e => {
    if (!e.data || e.data.pitch !== 'blur') return;
    const open = $('.embed.full'); if (open) expand(open, false);
    document.activeElement.blur(); focus();
  });

  $('#next').onclick = () => show(cur + 1); $('#prev').onclick = () => show(cur - 1);
  const theme = () => { root.dataset.theme = root.dataset.theme === 'dark' ? 'light' : 'dark'; store.set(themeKey, root.dataset.theme); };
  $('#theme').onclick = theme;
  const motion = () => {
    const off = root.dataset.motion !== 'off';
    root.dataset.motion = off ? 'off' : 'on';
    const b = $('#motion'); b.setAttribute('aria-pressed', off); b.textContent = off ? '▷' : 'Ⅱ';
    b.setAttribute('aria-label', off ? T.resume : T.pause);
    show(cur);
  };
  $('#motion').onclick = motion;
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape') { const open = $('.embed.full'); if (open) { expand(open, false); return; } }
    if (e.metaKey || e.ctrlKey || e.altKey || e.target.closest('input,textarea,summary')) return;
    if (e.target.tagName === 'BUTTON' && (e.key === ' ' || e.key === 'Enter')) return;
    if (['ArrowRight', 'PageDown', ' '].includes(e.key)) { e.preventDefault(); show(cur + 1); }
    else if (['ArrowLeft', 'PageUp'].includes(e.key)) { e.preventDefault(); show(cur - 1); }
    else if (e.key === 'Home') show(0); else if (e.key === 'End') show(slides.length - 1);
    else if (e.key.toLowerCase() === 't') theme(); else if (e.key.toLowerCase() === 'm') motion();
  });
  let t0; document.addEventListener('touchstart', e => { t0 = [e.touches[0].clientX, e.touches[0].clientY]; }, { passive: true });
  document.addEventListener('touchend', e => {
    if (!t0) return; const dx = e.changedTouches[0].clientX - t0[0], dy = e.changedTouches[0].clientY - t0[1]; t0 = null;
    if (Math.abs(dx) > 70 && Math.abs(dx) > Math.abs(dy) * 1.5) show(cur + (dx < 0 ? 1 : -1));
  }, { passive: true });
  window.addEventListener('hashchange', () => show((parseInt(location.hash.slice(1), 10) || 1) - 1));

  const cp = $('#cp');
  if (cp) cp.onclick = async () => {
    const v = $('#ptext').textContent;
    try { await navigator.clipboard.writeText(v); cp.textContent = T.copied; }
    catch { const t = document.createElement('textarea'); t.value = v; t.style.cssText = 'position:fixed;opacity:0'; document.body.append(t); t.select(); try { cp.textContent = document.execCommand('copy') ? T.copied : T.copyManually; } catch { cp.textContent = T.copyManually; } t.remove(); }
    setTimeout(() => { cp.textContent = T.copy; }, 2000);
  };

  root.dataset.theme = store.get(themeKey) || root.dataset.theme || 'light';
  root.dataset.motion = reduce.matches ? 'off' : 'on';
  reduce.addEventListener('change', () => { root.dataset.motion = reduce.matches ? 'off' : 'on'; show(cur); });
  show((parseInt(location.hash.slice(1), 10) || 1) - 1);
})();
