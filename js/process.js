/* Process pages: as each step scrolls to the middle of the screen, its photo
   fades in on the stage beside it. On phones each step shows its own photo. */
(() => {
  const proc = document.querySelector('[data-process]');
  if (!proc || !('IntersectionObserver' in window)) { document.documentElement.classList.add('js-off'); return; }
  const steps = [...proc.querySelectorAll('.step')];
  const imgs = [...proc.querySelectorAll('.stage-img')];
  const rail = proc.querySelector('.process__rail span');
  let current = -1;
  const show = i => {
    if (i === current) return;
    current = i;
    steps.forEach((s, n) => s.classList.toggle('is-active', n === i));
    imgs.forEach((im, n) => im.classList.toggle('is-active', n === i));
    if (rail) rail.style.setProperty('--p', steps.length > 1 ? i / (steps.length - 1) : 1);
    // warm up the next photo so the fade never waits on the network
    const next = imgs[i + 1];
    if (next && next.loading === 'lazy') next.loading = 'eager';
  };
  const io = new IntersectionObserver(entries => {
    entries.forEach(e => { if (e.isIntersecting) show(+e.target.dataset.step); });
  }, { rootMargin: '-45% 0px -45% 0px' });
  steps.forEach(s => io.observe(s));
  show(0);
})();
