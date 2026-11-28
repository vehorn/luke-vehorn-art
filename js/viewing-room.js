/* Viewing Room: hangs each work along one wall at true relative scale and
   walks the wall sideways as you scroll. Phones get a stacked room instead,
   with a small figure beside each work to show its real size. */
(() => {
  const vr = document.querySelector('[data-room]');
  if (!vr) return;
  const track = vr.querySelector('.vr__track');
  const stage = vr.querySelector('.vr__stage');
  const wall = vr.querySelector('.vr__wall');
  const bar = vr.querySelector('.vr__progress span');
  const works = [...vr.querySelectorAll('.vr-work')];
  const headerH = () => parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--header-h')) || 72;

  const EYE = 57;          // gallery hanging height: centre of each work, inches from the floor
  const VISIBLE = 116;     // inches of wall visible above the floor
  const LABEL_W = 172, LABEL_GAP = 26;
  let travel = 0, trackTop = 0;

  // framed size in inches: prints are matted and framed, paintings hang bare
  function framed(el) {
    const h = +el.dataset.h, w = +el.dataset.w;
    if (el.dataset.medium === 'painting') return { h, w, mat: 0, frame: 0 };
    const mat = h < 20 ? 3.5 : 2.5, frame = 0.75;
    return { h: h + 2 * (mat + frame), w: w + 2 * (mat + frame), mat, frame };
  }

  const walkable = () => innerWidth >= 820 && innerHeight >= 560;

  function layout() {
    if (!walkable()) {
      vr.classList.remove('vr--walk');
      track.style.height = '';
      wall.style.transform = '';
      vr.querySelectorAll('.vr__bench, .vr-dyn').forEach(b => b.remove());
      drawScales();
      return;
    }
    vr.classList.add('vr--walk');
    const H = stage.clientHeight, W = innerWidth;
    const floorH = Math.round(H * 0.14);
    const ppi = (H - floorH) / VISIBLE;
    let x = Math.max(W * 0.16, 64);
    let tallest = null;
    works.forEach(el => {
      const f = framed(el);
      const pw = f.w * ppi, ph = f.h * ppi;
      const bottom = Math.max(floorH + 16 * ppi, floorH + EYE * ppi - ph / 2);
      el.style.setProperty('--x', x + 'px');
      el.style.setProperty('--y', bottom + 'px');
      el.style.setProperty('--fw', pw + 'px');
      el.style.setProperty('--fh', ph + 'px');
      el.style.setProperty('--mat', f.mat * ppi + 'px');
      el.style.setProperty('--frame', Math.max(2, f.frame * ppi) + 'px');
      el.style.setProperty('--label-gap', LABEL_GAP + 'px');
      if (!tallest || f.h > tallest.h) tallest = { h: f.h, x, pw };
      x += pw + LABEL_GAP + LABEL_W + Math.max(40, 16 * ppi);
    });
    // gallery lighting: a track rail with a lamp over each work, a wash of light
    // on the wall above it, and its reflection in the polished concrete floor
    vr.querySelectorAll('.vr-dyn').forEach(n => n.remove());
    const floor = vr.querySelector('.vr__floor');
    const list = vr.querySelector('.vr__works');
    works.forEach(el => {
      const px = parseFloat(el.style.getPropertyValue('--x'));
      const pw = parseFloat(el.style.getPropertyValue('--fw'));
      const ph = parseFloat(el.style.getPropertyValue('--fh'));
      const bottom = parseFloat(el.style.getPropertyValue('--y'));
      const cx = px + pw / 2;
      const fx = document.createElement('span');
      fx.className = 'vr-fixture vr-dyn'; fx.style.left = cx + 'px';
      const wash = document.createElement('span');
      const ww = Math.max(pw * 1.9, 70 * ppi);
      wash.className = 'vr-wash vr-dyn';
      Object.assign(wash.style, { left: cx - ww / 2 + 'px', width: ww + 'px', height: Math.max(40, H - bottom - H * .07 + ph * .25) + 'px' });
      wall.insertBefore(wash, list);
      wall.insertBefore(fx, list);
      const img = el.querySelector('img');
      if (img && floor) {
        const r = document.createElement('span');
        r.className = 'vr-refl vr-dyn';
        const gap = (bottom - floorH) * .45;
        Object.assign(r.style, { left: px + 'px', width: pw + 'px', height: Math.min(ph, floorH * 1.4) + 'px', top: gap + 'px' });
        const c = img.cloneNode(); c.removeAttribute('srcset'); c.src = img.currentSrc || img.src; c.alt = ''; c.loading = 'lazy';
        r.appendChild(c);
        floor.appendChild(r);
      }
    });
    const wallW = x + W * 0.12;
    wall.style.setProperty('--wall-w', wallW + 'px');
    wall.style.setProperty('--floor-h', floorH + 'px');
    // a gallery bench in front of the largest work, for scale
    vr.querySelectorAll('.vr__bench').forEach(b => b.remove());
    if (tallest) {
      const b = document.createElement('div');
      b.className = 'vr__bench';
      b.setAttribute('aria-hidden', 'true');
      const bw = 60 * ppi;
      b.style.setProperty('--bw', bw + 'px');
      b.style.setProperty('--bh', 17 * ppi + 'px');
      b.style.setProperty('--bx', tallest.x + tallest.pw / 2 - bw / 2 + 'px');
      b.innerHTML = '<i></i>';
      wall.appendChild(b);
    }
    travel = Math.max(0, wallW - W);
    track.style.height = H + travel + 'px';
    trackTop = track.getBoundingClientRect().top + scrollY;
    update();
  }

  let ticking = false;
  function update() {
    ticking = false;
    if (!vr.classList.contains('vr--walk')) return;
    const p = Math.min(Math.max(scrollY + headerH() - trackTop, 0), travel);
    wall.style.transform = `translate3d(${-p}px,0,0)`;
    if (bar) bar.style.setProperty('--p', travel ? p / travel : 0);
  }
  addEventListener('scroll', () => { if (!ticking) { ticking = true; requestAnimationFrame(update); } }, { passive: true });

  // sideways trackpad swipes and arrow keys also walk the room
  stage.addEventListener('wheel', e => {
    if (!vr.classList.contains('vr--walk')) return;
    if (Math.abs(e.deltaX) > Math.abs(e.deltaY)) { e.preventDefault(); scrollBy(0, e.deltaX); }
  }, { passive: false });
  addEventListener('keydown', e => {
    if (!vr.classList.contains('vr--walk') || e.target.closest('input,textarea,select')) return;
    const r = stage.getBoundingClientRect();
    if (r.top > headerH() + 2 || r.bottom < innerHeight - 2) return;
    if (e.key === 'ArrowRight') { e.preventDefault(); scrollBy({ top: 320, behavior: 'smooth' }); }
    if (e.key === 'ArrowLeft') { e.preventDefault(); scrollBy({ top: -320, behavior: 'smooth' }); }
  });

  // phones: a 5'9" figure next to each work, both at the same scale
  function drawScales() {
    const NS = 'http://www.w3.org/2000/svg';
    // one scale for the whole room, so the figure is the same size beside every work
    const top = Math.max(69, ...works.map(el => EYE + framed(el).h / 2)) + 4;
    const s = 92 / top, base = 96;
    works.forEach(el => {
      const svg = el.querySelector('.vr-scale');
      if (!svg || svg.childNodes.length) return;
      const f = framed(el);
      const person = 69 * s, head = person * 0.12;
      const px = 14;
      const vbW = Math.max(100, 34 + f.w * s + 16);
      svg.setAttribute('viewBox', `0 0 ${vbW} 100`);
      svg.style.width = Math.min(220, vbW * 1.5) + 'px';
      svg.innerHTML =
        `<line x1="2" x2="${vbW - 2}" y1="${base}" y2="${base}" stroke="#c9c9c5" stroke-width=".8"/>` +
        `<circle cx="${px}" cy="${base - person + head / 2}" r="${head / 2}" fill="#bdbdb8"/>` +
        `<rect x="${px - person * 0.12}" y="${base - person + head * 1.08}" width="${person * 0.24}" height="${person - head * 1.08}" rx="${person * 0.08}" fill="#bdbdb8"/>` +
        `<rect x="34" y="${base - (EYE + f.h / 2) * s}" width="${f.w * s}" height="${f.h * s}" fill="#2b2b2b"/>`;
      svg.setAttribute('role', 'img');
      svg.setAttribute('aria-label', 'Size compared with a person');
    });
  }

  let rt;
  addEventListener('resize', () => { clearTimeout(rt); rt = setTimeout(layout, 120); });
  addEventListener('load', layout);
  layout();
})();
