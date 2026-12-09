/* Luke Vehorn — shared site behaviour. No dependencies. */
(() => {
  const root = document.documentElement;
  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => [...el.querySelectorAll(s)];

  /* ---------- intro: the signature is written, then a little paint runs ---------- */
  function intro() {
    if (!root.classList.contains('has-intro')) return;
    const el = $('.intro');
    if (!el || !el.animate) { root.classList.remove('has-intro'); return; }
    let done = false;
    const finish = () => {
      if (done) return;
      done = true;
      try { sessionStorage.setItem('lv-intro', '1'); } catch (e) {}
      el.classList.add('is-leaving');
      setTimeout(() => { root.classList.remove('has-intro'); el.remove(); }, 720);
    };
    try {
      const pens = $$('.pen', el);
      const lens = pens.map(p => p.getTotalLength());
      const total = lens.reduce((a, b) => a + b, 0);
      const writeMs = 1850;
      let t = 150;
      pens.forEach((p, i) => {
        const L = lens[i] + 1;
        p.style.strokeDasharray = L;
        p.style.strokeDashoffset = L;
        const d = Math.max(60, writeMs * L / total);
        p.animate([{ strokeDashoffset: L }, { strokeDashoffset: 0 }],
          { duration: d, delay: t, easing: 'cubic-bezier(.4,.1,.6,.95)', fill: 'forwards' });
        t += d * 0.9;
      });
      const dripAt = t - 180;
      const offsets = [0, 260, 90, 420];
      let end = t;
      // each drip: the paint gathers at the letter, then runs straight down with a round end
      $$('.drip', el).forEach((g, i) => {
        const stub = $('.drip__stub', g), run = $('.drip__run', g);
        const L = +g.dataset.len;
        const delay = dripAt + (offsets[i] || 0);
        const dur = 900 + L * 18;
        stub.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 220, delay, fill: 'both' });
        // the run's round tip waits under its letter: keep it invisible until the paint gathers there
        run.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 220, delay, fill: 'both' });
        run.animate([{ transform: `translateY(${-L}px)` }, { transform: 'translateY(0)' }],
          { duration: dur, delay: delay + 160, easing: 'cubic-bezier(.45,.05,.25,1)', fill: 'both' });
        end = Math.max(end, delay + 160 + dur);
      });
      setTimeout(finish, end + 380);
      el.classList.add('is-playing');   // everything is set to its starting point: show the signature
    } catch (e) { finish(); }
    el.addEventListener('click', finish);
    ['keydown', 'wheel', 'touchstart'].forEach(ev => addEventListener(ev, finish, { once: true, passive: true }));
    setTimeout(finish, 6000);
  }

  /* ---------- header ---------- */
  function header() {
    const h = $('.site-header');
    const onScroll = () => h.classList.toggle('is-scrolled', scrollY > 8);
    addEventListener('scroll', onScroll, { passive: true });
    onScroll();
    const btn = $('.menu-toggle'), nav = $('#site-nav');
    const set = open => {
      btn.setAttribute('aria-expanded', open);
      nav.classList.toggle('is-open', open);
      root.classList.toggle('nav-open', open);
    };
    btn.addEventListener('click', () => set(btn.getAttribute('aria-expanded') !== 'true'));
    addEventListener('keydown', e => { if (e.key === 'Escape') set(false); });
    $$('a', nav).forEach(a => a.addEventListener('click', () => set(false)));
  }

  /* ---------- work browser: subject filter, grid / index views ---------- */
  function browser() {
    const box = $('[data-browser]');
    if (!box) return;
    const items = $$('.tile, .index__table tbody tr', box);
    const empty = $('.tiles-empty', box);
    const grid = $('[data-panel="grid"]', box), index = $('[data-panel="index"]', box);
    let filter = 'all', view = 'grid';
    try { view = localStorage.getItem('lv-view') || 'grid'; } catch (e) {}
    const apply = () => {
      let shown = 0;
      items.forEach(t => { const on = filter === 'all' || t.dataset.subject === filter; t.hidden = !on; shown += on && t.classList.contains('tile'); });
      $$('[data-filter]', box).forEach(b => b.setAttribute('aria-pressed', b.dataset.filter === filter));
      $$('[data-view]', box).forEach(b => b.setAttribute('aria-pressed', b.dataset.view === view));
      grid.hidden = view !== 'grid';
      index.hidden = view !== 'index';
      if (empty) empty.hidden = shown > 0;
    };
    box.addEventListener('click', e => {
      const f = e.target.closest('[data-filter]'), v = e.target.closest('[data-view]');
      if (f) {
        filter = f.dataset.filter;
        history.replaceState(null, '', filter === 'all' ? location.pathname : '#' + filter);
      }
      if (v) { view = v.dataset.view; try { localStorage.setItem('lv-view', view); } catch (err) {} }
      if (f || v) apply();
    });
    const h = location.hash.slice(1);
    if (h === 'portrait' || h === 'figure') filter = h;
    apply();

    // index view: hovering a row shows the work beside the list; the whole row is a link
    const prev = $('.index__preview img', box);
    const show = tr => {
      $$('tr.is-hot', box).forEach(r => r.classList.remove('is-hot'));
      tr.classList.add('is-hot');
      if (!prev) return;
      prev.classList.remove('is-on');
      prev.onload = () => prev.classList.add('is-on');
      prev.src = tr.dataset.preview;
      if (prev.complete) prev.classList.add('is-on');
    };
    $$('.index__table tbody tr', box).forEach(tr => {
      tr.addEventListener('mouseenter', () => show(tr));
      tr.addEventListener('focusin', () => show(tr));
      tr.addEventListener('click', e => { if (!e.target.closest('a')) $('a', tr).click(); });
    });
    const first = $('.index__table tbody tr:not([hidden])', box);
    if (first) show(first);
  }

  /* ---------- artwork pages: arrow keys move to the previous / next work ---------- */
  function artworkKeys() {
    if (!document.body.classList.contains('page-artwork')) return;
    addEventListener('keydown', e => {
      if (e.defaultPrevented || e.metaKey || e.ctrlKey || e.altKey) return;
      if (e.target.closest('input, textarea, select') || $('dialog[open]')) return;
      const rel = e.key === 'ArrowLeft' ? 'prev' : e.key === 'ArrowRight' ? 'next' : null;
      const a = rel && $(`.pager a[rel="${rel}"]`);
      if (a) location.href = a.href;
    });
  }

  /* ---------- paint runs on headings as they arrive; gallery rooms dolly in ---------- */
  function reveals() {
    const els = $$('.chapter, .section__head, .continue, [data-room3d]');
    if (!('IntersectionObserver' in window)) { els.forEach(e => e.classList.add('is-in')); return; }
    const io = new IntersectionObserver(es => es.forEach(e => {
      if (e.isIntersecting) { e.target.classList.add('is-in'); io.unobserve(e.target); }
    }), { threshold: .35 });
    els.forEach(e => io.observe(e));
  }

  /* ---------- 3D rooms lean a little toward the pointer ---------- */
  function rooms() {
    if (!matchMedia('(hover: hover)').matches) return;
    $$('[data-room3d]').forEach(r => {
      const box = $('.r3__box', r);
      r.addEventListener('pointermove', e => {
        const b = r.getBoundingClientRect();
        const x = (e.clientX - b.left) / b.width - .5, y = (e.clientY - b.top) / b.height - .5;
        box.style.setProperty('--ry', (x * 7).toFixed(2) + 'deg');
        box.style.setProperty('--rx', (-y * 3).toFixed(2) + 'deg');
      });
      r.addEventListener('pointerleave', () => { box.style.setProperty('--ry', '0deg'); box.style.setProperty('--rx', '0deg'); });
    });
  }

  /* ---------- process cards flip through their steps on hover ---------- */
  function cycles() {
    $$('[data-cycle]').forEach(a => {
      const box = $('.cycle', a);
      if (!box) return;
      const srcs = a.dataset.cycle.split('|');
      let t, i = 0, frames;
      const step = () => {
        frames.forEach((f, n) => f.classList.toggle('is-on', n === i));
        box.style.setProperty('--cp', (i + 1) / frames.length);
        i = (i + 1) % frames.length;
      };
      const start = () => {
        if (t || matchMedia('(prefers-reduced-motion: reduce)').matches) return;
        frames = frames || srcs.map(src => {
          const im = new Image(); im.src = src; im.alt = ''; im.className = 'cycle__frame'; box.appendChild(im); return im;
        });
        step(); t = setInterval(step, 850);
      };
      const stop = () => {
        clearInterval(t); t = null; i = 0;
        if (frames) frames.forEach(f => f.classList.remove('is-on'));
        box.style.setProperty('--cp', 0);
      };
      a.addEventListener('mouseenter', start); a.addEventListener('mouseleave', stop);
      a.addEventListener('focus', start); a.addEventListener('blur', stop);
    });
  }

  /* ---------- lightbox ---------- */
  function lightbox() {
    const dlg = $('.lightbox');
    if (!dlg || !dlg.showModal) return;
    const img = $('img', dlg), cap = $('figcaption', dlg);
    document.addEventListener('click', e => {
      const t = e.target.closest('[data-zoom]'); if (!t) return;
      e.preventDefault();
      img.src = t.dataset.zoom;
      img.alt = t.dataset.caption || '';
      cap.textContent = t.dataset.caption || '';
      dlg.showModal();
    });
    $('.lightbox__close', dlg).addEventListener('click', () => dlg.close());
    dlg.addEventListener('click', e => { if (e.target === dlg || e.target.tagName === 'FIGURE') dlg.close(); });
    dlg.addEventListener('close', () => { img.removeAttribute('src'); });
  }

  /* ---------- share ---------- */
  function share() {
    const shared = method => track('share', { method, content_type: 'artwork', item_id: location.pathname });
    $$('[data-popup]').forEach(a => a.addEventListener('click', e => {
      e.preventDefault();
      shared(/pinterest/.test(a.href) ? 'Pinterest' : 'Facebook');
      window.open(a.href, 'share', 'width=760,height=640,noopener');
    }));
    const status = $('.share__status');
    const say = m => { if (status) { status.textContent = m; setTimeout(() => (status.textContent = ''), 2400); } };
    $$('[data-copy]').forEach(b => b.addEventListener('click', async () => {
      shared('Copy link');
      try { await navigator.clipboard.writeText(b.dataset.copy); say('Link copied'); }
      catch (e) { say(b.dataset.copy); }
    }));
    if (navigator.share) $$('[data-share]').forEach(b => {
      b.hidden = false;
      b.addEventListener('click', () => { shared('Device share'); navigator.share({ title: b.dataset.title, url: b.dataset.url }).catch(() => {}); });
    });
  }

  /* ---------- forms (contact: Web3Forms; Studio notes: MailerLite) ---------- */
  /* ---------- analytics: Google Analytics events (no-ops on previews or after ?notrack=1) ---------- */
  const track = (name, params) => { try { if (window.gtag) gtag('event', name, params || {}); } catch (e) {} };
  window.lvTrack = track;
  function notrack() {
    const m = location.search.match(/[?&]notrack=([01])(&|$)/);
    if (!m) return;
    const t = document.createElement('p');
    t.className = 'toast'; t.setAttribute('role', 'status');
    t.textContent = m[1] === '1' ? 'Visits from this browser won\u2019t be counted.' : 'Visits from this browser will be counted again.';
    document.body.appendChild(t);
    setTimeout(() => t.remove(), 4500);
    try { history.replaceState(null, '', location.pathname + location.hash); } catch (e) {}
  }

  function forms() {
    $$('form.signup, form.contact-form').forEach(form => {
      const status = $('.form-status', form);
      const signup = form.classList.contains('signup');
      const thanks = signup
        ? (form.dataset.confirm ? 'Thank you. Check your inbox and confirm to join the list.' : 'Thank you. You are on the list.')
        : 'Thank you. Your message is on its way to Luke.';
      const done = () => { form.reset(); status.classList.add('is-ok'); status.textContent = thanks; };
      form.addEventListener('submit', async e => {
        e.preventDefault();
        if (form.dataset.off) { status.textContent = 'This form is not switched on yet.'; return; }
        status.className = 'form-status'; status.textContent = 'Sending…';
        const btn = $('button[type=submit]', form); btn.disabled = true;
        try {
          // MailerLite takes an ordinary form post and answers with JSON
          if (form.dataset.provider === 'mailerlite') {
            const fd = new FormData(form);
            if (fd.get('botcheck')) { done(); return; }   // spam trap ticked: quietly drop it
            fd.delete('botcheck'); fd.append('ajax', '1');
            const res = await fetch(form.action, { method: 'POST', body: new URLSearchParams(fd) });
            const json = await res.json();
            if (!json.success) throw new Error(json.message);
            track('sign_up', { method: 'Studio notes' });
            done(); return;
          }
          const data = Object.fromEntries(new FormData(form));
          let lead = null;
          // contact form: readable labels and a subject line that says what the inquiry is about
          if (form.classList.contains('contact-form')) {
            const type = $('#c-type'), work = $('#c-work');
            const about = type.selectedOptions[0].text;
            const piece = work.value ? work.selectedOptions[0].text : '';
            data.inquiry = about;
            if (piece) data.artwork = piece; else delete data.artwork;
            data.subject = `${about}${piece ? ' — ' + piece : ''} · lukevehorn.com`;
            lead = { form: 'contact', inquiry: about, artwork: piece || '(none)' };
          }
          const res = await fetch(form.action, { method: 'POST', headers: { 'Content-Type': 'application/json', Accept: 'application/json' }, body: JSON.stringify(data) });
          const json = await res.json();
          if (!json.success) throw new Error(json.message);
          if (lead) track('generate_lead', lead);
          done();
        } catch (err) {
          status.classList.add('is-err');
          status.textContent = 'Something went wrong. Please try again, or message the studio on Instagram.';
        } finally { btn.disabled = false; }
      });
    });
    const form = $('.contact-form'); if (!form) return;
    const q = new URLSearchParams(location.search);
    const work = q.get('work'), type = q.get('type');
    if (work && $('#c-work option[value="' + CSS.escape(work) + '"]')) {
      $('#c-work').value = work;
      $('#c-type').value = $('#c-work').selectedOptions[0].dataset.edition ? 'print' : 'artwork';
    }
    if (type && $('#c-type option[value="' + CSS.escape(type) + '"]')) $('#c-type').value = type;
  }

  // site.js is loaded with defer, so the page is already parsed here.
  /* ---------- drip transitions: paint runs down over the page on the way into or out of the Viewing Room ---------- */
  function drips() {
    const html = document.documentElement;
    const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
    // a curtain of straight runs with round ends, edge to edge
    const curtain = covered => {
      const o = document.createElement('div');
      o.className = 'dripwipe'; o.setAttribute('aria-hidden', 'true');
      const bars = [];
      for (let x = -0.5; x < 100;) {
        const w = 4.5 + Math.random() * 8.5, b = document.createElement('span');
        b.style.left = x + 'vw'; b.style.width = (w + 0.7) + 'vw';
        b.style.transform = covered ? 'none' : 'translateY(-101%)';
        o.appendChild(b); bars.push(b); x += w;
      }
      document.body.appendChild(o);
      return { o, bars };
    };
    // arriving through paint: it runs on down and off the page
    if (html.classList.contains('drip-in')) {
      try { sessionStorage.removeItem('lv-drip'); } catch (e) {}
      const { o, bars } = curtain(true);
      o.classList.add('is-falling');
      html.classList.remove('drip-in');
      let end = 0;
      bars.forEach(b => {
        const delay = 60 + Math.random() * 280, dur = 650 + Math.random() * 450;
        end = Math.max(end, delay + dur);
        b.animate([{ transform: 'none' }, { transform: 'translateY(112vh)' }], { duration: dur, delay, easing: 'cubic-bezier(.5,.05,.3,1)', fill: 'both' });
      });
      setTimeout(() => o.remove(), end + 60);
    }
    addEventListener('pageshow', e => { if (e.persisted) $$('.dripwipe').forEach(o => o.remove()); });
    if (reduce) return;
    document.addEventListener('click', e => {
      if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
      const a = e.target.closest('a[href]');
      if (!a || a.target === '_blank' || a.hasAttribute('download')) return;
      const url = new URL(a.href, location.href);
      if (url.origin !== location.origin || (url.pathname === location.pathname && url.hash)) return;
      const inRoom = document.body.classList.contains('page-vr') && a.closest('main');
      if (!(a.hasAttribute('data-drip') || inRoom || /\/viewing-room/.test(url.pathname))) return;
      e.preventDefault();
      const { bars } = curtain(false);
      let end = 0;
      bars.forEach(b => {
        const delay = Math.random() * 240, dur = 520 + Math.random() * 380;
        end = Math.max(end, delay + dur);
        b.animate([{ transform: 'translateY(-101%)' }, { transform: 'none' }], { duration: dur, delay, easing: 'cubic-bezier(.45,.05,.25,1)', fill: 'both' });
      });
      try { sessionStorage.setItem('lv-drip', '1'); } catch (err) {}
      setTimeout(() => { location.href = url.href; }, end + 40);
    });
  }

  intro(); header(); reveals(); rooms(); cycles(); browser(); artworkKeys(); lightbox(); share(); forms(); drips(); notrack();
})();
