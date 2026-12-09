/* See it on your wall: on a phone or tablet that can place 3D models with its camera
   (Quick Look on iPhone and iPad, Scene Viewer on Android), the artwork page offers
   a true-size model of the work. The viewer library loads only on those devices,
   and only when the button comes near, so the tap opens the camera straight away. */
(() => {
  const box = document.querySelector('[data-ar]');
  if (!box || !matchMedia('(pointer: coarse)').matches) return;
  const ua = navigator.userAgent;
  const ios = /iPad|iPhone|iPod/.test(ua) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
  const android = /Android/.test(ua);
  if (!ios && !android) return;
  box.hidden = false;
  const btn = box.querySelector('.ar__go'), note = box.querySelector('.ar__note');
  let ready = null;

  function load() {
    if (ready) return ready;
    ready = new Promise((res, rej) => {
      const s = document.createElement('script');
      s.type = 'module'; s.src = box.dataset.lib;
      s.onload = () => customElements.whenDefined('model-viewer').then(res);
      s.onerror = rej;
      document.head.appendChild(s);
    }).then(() => new Promise(res => {
      const mv = document.createElement('model-viewer');
      const attrs = { src: box.dataset.src, ar: '', 'ar-modes': 'scene-viewer quick-look webxr', 'ar-placement': 'wall',
        'ar-scale': 'fixed', alt: `${box.dataset.title}, at its real size`, loading: 'eager', reveal: 'auto' };
      Object.entries(attrs).forEach(([k, v]) => mv.setAttribute(k, v));
      mv.className = 'ar__mv';
      mv.addEventListener('load', () => res(mv), { once: true });
      box.appendChild(mv);
    }));
    return ready;
  }

  // once the viewer is ready, take the button away again if this device can't do AR after all
  new IntersectionObserver((es, io) => {
    if (es.some(e => e.isIntersecting)) { io.disconnect(); load().then(mv => { if (!mv.canActivateAR) box.hidden = true; }).catch(() => {}); }
  }, { rootMargin: '400px' }).observe(box);

  btn.addEventListener('click', async () => {
    btn.classList.add('is-loading');
    try {
      const mv = await load();
      if (mv.canActivateAR) {
        try { window.lvTrack && window.lvTrack('ar_view', { artwork: box.dataset.title }); } catch (e) {}
        mv.activateAR();
      }
      else note.textContent = "This device can't place 3D models with its camera.";
    } catch (e) {
      note.textContent = 'The 3D model could not be loaded. Please try again.';
      ready = null;
    } finally { btn.classList.remove('is-loading'); }
  });
})();
