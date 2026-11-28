/* Process player: the steps play on their own, each new photo rolled in from
   the left like paper through the press, with a caption that rises beside it.
   Pause, play, step back and forward, jump to any step, use the arrow keys
   and space bar, or swipe on a phone. Playback stops while the player is off
   screen or the tab is hidden, and never starts on its own for people who
   have asked their device to reduce motion. */
(() => {
  const P = document.querySelector('[data-player]');
  if (!P) return;
  const $$ = (s, el = document) => [...el.querySelectorAll(s)];
  const slides = $$('.player__slide', P), texts = $$('.player__text', P), bars = $$('.player__bar li', P);
  const grid = $$('.steps-grid li');
  const ghost = P.querySelector('.player__ghost'), wipe = P.querySelector('.player__wipe');
  const live = P.querySelector('.player__texts'), state = P.querySelector('.player__state');
  const toggleBtn = P.querySelector('[data-act="toggle"]');
  const stage = P.querySelector('.player__stage');
  const n = slides.length, dur = +P.dataset.interval || 5600;
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  P.style.setProperty('--dur', dur + 'ms');

  let i = 0, userPaused = reduce, visible = false, timer = null;
  const pad = v => String(v + 1).padStart(2, '0');
  const restart = el => { if (!el) return; el.style.animation = 'none'; void el.offsetWidth; el.style.animation = ''; };

  function show(next) {
    const prev = i;
    i = (next + n) % n;
    slides.forEach((s, k) => {
      s.classList.toggle('is-active', k === i);
      s.classList.toggle('is-leaving', k === prev && k !== i);
    });
    restart(slides[i]);
    restart(slides[i].querySelector('img'));
    texts.forEach((t, k) => t.classList.toggle('is-active', k === i));
    bars.forEach((b, k) => { b.classList.toggle('is-active', k === i); b.classList.toggle('is-done', k < i); });
    restart(bars[i].querySelector('.player__fill'));
    grid.forEach((g, k) => g.classList.toggle('is-active', k === i));
    if (ghost) ghost.textContent = pad(i);
    if (wipe && !reduce && prev !== i) { wipe.classList.remove('is-running'); void wipe.offsetWidth; wipe.classList.add('is-running'); }
    clearTimeout(show.t);
    show.t = setTimeout(() => slides.forEach((s, k) => { if (k !== i) s.classList.remove('is-leaving'); }), 1250);
    const ahead = slides[(i + 1) % n].querySelector('img');
    if (ahead && ahead.loading === 'lazy') ahead.loading = 'eager';
    if (reduce) arm();
  }

  const playing = () => !userPaused && visible && !document.hidden;

  // With motion allowed, the active progress bar's own animation is the clock:
  // when it finishes, the next step plays. With reduced motion, a plain timer.
  function arm() {
    clearTimeout(timer);
    if (reduce && playing()) timer = setTimeout(() => show(i + 1), dur);
  }
  bars.forEach(b => b.querySelector('.player__fill').addEventListener('animationend', () => {
    if (!reduce && b.classList.contains('is-active') && playing()) show(i + 1);
  }));

  function sync() {
    const on = playing();
    P.classList.toggle('is-paused', !on);
    toggleBtn.setAttribute('aria-label', userPaused ? 'Play' : 'Pause');
    if (state) state.textContent = userPaused ? 'Paused' : 'Playing';
    live.setAttribute('aria-live', userPaused ? 'polite' : 'off');
    arm();
  }

  P.addEventListener('click', e => {
    const act = e.target.closest('[data-act]'), go = e.target.closest('[data-go]');
    if (act) {
      if (act.dataset.act === 'toggle') { userPaused = !userPaused; sync(); }
      if (act.dataset.act === 'next') show(i + 1);
      if (act.dataset.act === 'prev') show(i - 1);
    }
    if (go) show(+go.dataset.go);
  });
  // the step thumbnails below the player jump to that step
  grid.forEach(li => li.querySelector('button').addEventListener('click', () => {
    show(+li.querySelector('button').dataset.go);
    P.scrollIntoView({ behavior: reduce ? 'auto' : 'smooth', block: 'center' });
  }));

  addEventListener('keydown', e => {
    if (!visible || e.metaKey || e.ctrlKey || e.altKey || e.target.closest('input, textarea, select, a')) return;
    if (e.key === 'ArrowRight') { e.preventDefault(); show(i + 1); }
    if (e.key === 'ArrowLeft') { e.preventDefault(); show(i - 1); }
    if (e.key === ' ' && !e.target.closest('button')) { e.preventDefault(); userPaused = !userPaused; sync(); }
  });

  // swipe on touch screens
  let x0 = null;
  stage.addEventListener('pointerdown', e => { x0 = e.clientX; });
  stage.addEventListener('pointerup', e => {
    if (x0 === null) return;
    const dx = e.clientX - x0; x0 = null;
    if (Math.abs(dx) > 40) show(i + (dx < 0 ? 1 : -1));
  });

  if ('IntersectionObserver' in window) {
    new IntersectionObserver(es => { visible = es[0].intersectionRatio > .4; sync(); }, { threshold: [0, .4, .6] }).observe(P);
  } else { visible = true; }
  document.addEventListener('visibilitychange', sync);

  show(0);
  if (wipe) wipe.classList.remove('is-running');
  sync();
})();
