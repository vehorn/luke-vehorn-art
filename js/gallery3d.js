/* Viewing Room in 3D: a white-cube gallery built with three.js.
   Works hang at true scale around three walls. Scrolling walks the room, from the
   door to each piece in turn; clicking a work steps up to it. Each medium answers
   the visitor in its own way:
     paintings  — raking light: the pointer is a lamp that picks out the brushwork
     mezzotints — rock and burnish: the plate starts velvet black and is scraped up
                  into the light as you arrive (and wherever the pointer burnishes)
     woodblocks — the pull: ink comes up through the wood grain, pass by pass,
                  lightest colour first, as on a reduction block
   The flat Viewing Room stays underneath as the fallback and the plain list. */
import * as THREE from './vendor/three.module.min.js';

const root = document.querySelector('[data-g3]');
const dataEl = document.getElementById('g3-data');
const STORE = 'lv-room';
const store = {
  get() { try { return localStorage.getItem(STORE); } catch (e) { return null; } },
  set(v) { try { localStorage.setItem(STORE, v); } catch (e) {} },
};

function supported() {
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) return false;
  if (navigator.connection && navigator.connection.saveData) return false;
  try { return !!document.createElement('canvas').getContext('webgl2'); } catch (e) { return false; }
}

if (root && dataEl && supported()) {
  const toggles = [...document.querySelectorAll('[data-g3-toggle]')];
  toggles.forEach(b => {
    b.hidden = false;
    b.addEventListener('click', () => { store.set(store.get() === 'list' ? '3d' : 'list'); location.reload(); });
  });
  if (store.get() !== 'list') {
    try { start(JSON.parse(dataEl.textContent)); }
    catch (e) { console.error(e); document.documentElement.classList.remove('g3-on'); root.hidden = true; }
  }
}

function start(DATA) {
  const IN = 0.0254;
  const EYE = 57 * IN;             // hang height: centre of each work
  const CEIL = 4.2;                // ceiling height, metres
  const DEPTH_CANVAS = 1.5 * IN;   // stretched canvas depth
  const FOV = 46;
  const works = DATA.works;
  const N = works.length;
  const touch = matchMedia('(hover: none)').matches;
  const small = Math.min(innerWidth, innerHeight) < 700;

  document.documentElement.classList.add('g3-on');
  root.hidden = false;
  const sticky = root.querySelector('.g3__sticky');
  const canvas = root.querySelector('.g3__canvas');
  const loader = root.querySelector('.g3__loading');

  /* ---------- renderer ---------- */
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: !small, powerPreference: 'high-performance' });
  let pr = Math.min(devicePixelRatio, 1.5);
  renderer.setPixelRatio(pr);
  renderer.toneMapping = THREE.NeutralToneMapping;
  renderer.toneMappingExposure = 1.0;
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0xeeedea);
  const camera = new THREE.PerspectiveCamera(FOV, 1, 0.05, 80);

  // soft fill for the few standard materials (frames, bench, canvas edges)
  scene.add(new THREE.HemisphereLight(0xffffff, 0x9a9892, 2.3));
  const sun = new THREE.DirectionalLight(0xffffff, 0.9); sun.position.set(2, 6, 4); scene.add(sun);

  /* ---------- layout: three walls, works in order ---------- */
  const framed = w => {
    if (w.medium === 'painting') return { fw: w.w * IN, fh: w.h * IN, mat: 0, frame: 0, depth: DEPTH_CANVAS };
    const mat = (w.h < 20 ? 3.5 : 2.5) * IN, frame = 0.85 * IN;
    return { fw: w.w * IN + 2 * (mat + frame), fh: w.h * IN + 2 * (mat + frame), mat, frame, depth: 1.1 * IN };
  };
  const F = works.map(framed);
  const gapAfter = i => (i < N - 1 && F[i].fw < 0.65 && F[i + 1].fw < 0.65) ? 0.5 : 1.15;
  const run = (a, b) => { let s = 2.6; for (let i = a; i < b; i++) s += F[i].fw + (i < b - 1 ? gapAfter(i) : 0); return s; };
  let best = null;
  for (let a = 1; a < N - 1; a++) for (let b = a + 1; b < N; b++) {
    const cost = Math.max(run(0, a), run(a, b) * 0.8, run(b, N));
    if (!best || cost < best.cost) best = { a, b, cost };
  }
  if (!best) best = { a: Math.max(1, Math.ceil(N / 3)), b: Math.max(1, Math.ceil(N / 3)) };
  const walls = [[0, best.a], [best.a, best.b], [best.b, N]];
  const W = Math.max(run(...walls[1]), 10);                         // room width (x)
  const D = Math.max(run(...walls[0]), run(...walls[2]), 9);        // gallery depth (z), back wall at z = -D
  const FRONT = 3.4;                                                // front wall behind the door, z = +FRONT

  const up = new THREE.Vector3(0, 1, 0);
  const place = [];  // per work: centre on the wall, normal into the room, along-wall right vector
  const hangY = f => Math.max(EYE, 0.42 + f.fh / 2);
  // left wall (x = -W/2), walking from the door to the back
  let off = (D - run(...walls[0])) / 2 + 1.3;
  for (let i = walls[0][0]; i < walls[0][1]; i++) {
    const z = -(off + F[i].fw / 2);
    place[i] = { c: new THREE.Vector3(-W / 2, hangY(F[i]), z), n: new THREE.Vector3(1, 0, 0) };
    off += F[i].fw + gapAfter(i);
  }
  // back wall (z = -D), left to right
  off = (W - run(...walls[1])) / 2 + 1.3;
  for (let i = walls[1][0]; i < walls[1][1]; i++) {
    const x = -W / 2 + off + F[i].fw / 2;
    place[i] = { c: new THREE.Vector3(x, hangY(F[i]), -D), n: new THREE.Vector3(0, 0, 1) };
    off += F[i].fw + gapAfter(i);
  }
  // right wall (x = +W/2), back to the door
  off = (D - run(...walls[2])) / 2 + 1.3;
  for (let i = walls[2][0]; i < walls[2][1]; i++) {
    const z = -D + off + F[i].fw / 2;
    place[i] = { c: new THREE.Vector3(W / 2, hangY(F[i]), z), n: new THREE.Vector3(-1, 0, 0) };
    off += F[i].fw + gapAfter(i);
  }
  place.forEach(p => { p.r = new THREE.Vector3().crossVectors(p.n.clone().negate(), up); });

  // one track light per work, on a rail 1.35 m out from the wall
  const lights = place.map((p, i) => {
    const pos = p.c.clone().addScaledVector(p.n, 1.35); pos.y = CEIL - 0.22;
    const dir = p.c.clone().sub(pos).normalize();
    const dist = p.c.distanceTo(pos);
    const reach = Math.max(F[i].fw, F[i].fh) / 2 + 0.42;
    const outer = Math.atan(reach / dist), inner = outer * 0.55;
    return { pos, dir, cosO: Math.cos(outer), cosI: Math.cos(inner) };
  });
  const MAXL = 16;
  const lightU = {
    uLPos: { value: Array.from({ length: MAXL }, (_, i) => lights[i] ? lights[i].pos : new THREE.Vector3(0, -99, 0)) },
    uLDir: { value: Array.from({ length: MAXL }, (_, i) => lights[i] ? lights[i].dir : new THREE.Vector3(0, -1, 0)) },
    uLCone: { value: Array.from({ length: MAXL }, (_, i) => lights[i] ? new THREE.Vector2(lights[i].cosO, lights[i].cosI) : new THREE.Vector2(1, 1)) },
    uLCount: { value: Math.min(N, MAXL) },
    uRoom: { value: new THREE.Vector4(W, D, FRONT, CEIL) },
  };

  /* ---------- shaders ---------- */
  const NOISE = /* glsl */`
    float hash(vec2 p){ p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
    float vnoise(vec2 p){ vec2 i = floor(p), f = fract(p); f = f*f*(3.0-2.0*f);
      return mix(mix(hash(i), hash(i+vec2(1,0)), f.x), mix(hash(i+vec2(0,1)), hash(i+vec2(1,1)), f.x), f.y); }
    float fbm(vec2 p){ float a = .5, s = 0.; for (int i = 0; i < 4; i++){ s += a * vnoise(p); p *= 2.03; a *= .5; } return s; }`;
  const LIGHTING = /* glsl */`
    #define MAXL ${MAXL}
    uniform vec3 uLPos[MAXL]; uniform vec3 uLDir[MAXL]; uniform vec2 uLCone[MAXL]; uniform int uLCount; uniform vec4 uRoom;
    // gallery light: soft ambient with corner occlusion, plus a pool from each track light
    vec3 roomLight(vec3 p, vec3 n, float ambient){
      float W = uRoom.x, D = uRoom.y, FR = uRoom.z, H = uRoom.w;
      float ao = 1.0 - 0.24 * exp(-p.y / 0.16);
      ao *= 1.0 - 0.16 * exp(-(H - p.y) / 0.22);
      float dx = min(abs(p.x + W * .5), abs(p.x - W * .5));
      float dz = min(abs(p.z + D), abs(p.z - FR));
      float dc = abs(n.x) > .5 ? dz : (abs(n.z) > .5 ? dx : min(dx, dz));
      ao *= 1.0 - 0.14 * exp(-dc / 0.28);
      float add = 0.0;
      for (int i = 0; i < MAXL; i++) {
        if (i >= uLCount) break;
        vec3 v = p - uLPos[i]; float d = length(v); vec3 l = v / d;
        float cone = smoothstep(uLCone[i].x, uLCone[i].y, dot(l, uLDir[i]));
        add += cone * max(dot(n, -l), 0.0) * 3.4 / (1.0 + 0.55 * d * d);
      }
      return vec3(ambient * ao + add * 0.55);
    }`;

  // walls and ceiling: warm white with light pools
  const wallMat = new THREE.ShaderMaterial({
    uniforms: { ...lightU, uAlbedo: { value: new THREE.Color(0xf4f3ef) }, uAmb: { value: 0.86 } },
    vertexShader: /* glsl */`varying vec3 vP; varying vec3 vN;
      void main(){ vec4 w = modelMatrix * vec4(position, 1.0); vP = w.xyz; vN = normalize(mat3(modelMatrix) * normal); gl_Position = projectionMatrix * viewMatrix * w; }`,
    fragmentShader: /* glsl */`uniform vec3 uAlbedo; uniform float uAmb; varying vec3 vP; varying vec3 vN; ${NOISE} ${LIGHTING}
      void main(){ vec3 c = uAlbedo * roomLight(vP, normalize(vN), uAmb);
        c += (hash(gl_FragCoord.xy) - .5) / 255.0;   // dither the soft gradients
        gl_FragColor = vec4(c, 1.0);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`,
  });
  const ceilMat = wallMat.clone(); ceilMat.uniforms = { ...wallMat.uniforms, uAmb: { value: 0.92 }, uAlbedo: { value: new THREE.Color(0xf6f5f2) } };

  // polished concrete floor with soft reflections of the room
  const reflectRT = new THREE.WebGLRenderTarget(512, 512, { type: THREE.HalfFloatType });
  const textureMatrix = new THREE.Matrix4();
  const floorMat = new THREE.ShaderMaterial({
    uniforms: { ...lightU, tReflect: { value: reflectRT.texture }, textureMatrix: { value: textureMatrix }, uBlur: { value: 0.012 } },
    vertexShader: /* glsl */`uniform mat4 textureMatrix; varying vec4 vR; varying vec3 vP;
      void main(){ vR = textureMatrix * vec4(position, 1.0); vec4 w = modelMatrix * vec4(position, 1.0); vP = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`,
    fragmentShader: /* glsl */`uniform sampler2D tReflect; uniform float uBlur; varying vec4 vR; varying vec3 vP; ${NOISE} ${LIGHTING}
      void main(){
        vec2 q = vP.xz;
        float mottle = fbm(q * 0.55) * 0.6 + vnoise(q * 3.1) * 0.25 + vnoise(q * 40.0) * 0.15;
        vec3 base = mix(vec3(0.43, 0.42, 0.40), vec3(0.56, 0.55, 0.52), mottle);
        base *= roomLight(vP, vec3(0.0, 1.0, 0.0), 0.95);
        vec2 uv = vR.xy / vR.w;
        float r = uBlur * (0.7 + mottle);
        float j = hash(gl_FragCoord.xy) * 6.2832;
        vec3 refl = texture2D(tReflect, uv).rgb * 0.2;
        for (int i = 0; i < 8; i++) {
          float a = float(i) * 0.785398 + j;
          float rr = r * (i % 2 == 0 ? 1.0 : 2.1);
          refl += texture2D(tReflect, uv + vec2(cos(a), sin(a)) * rr).rgb * 0.1;
        }
        vec3 V = normalize(cameraPosition - vP);
        float fres = 0.05 + 0.95 * pow(1.0 - max(V.y, 0.0), 5.0);
        float k = mix(0.16, 0.5, fres) * (0.75 + 0.25 * mottle);
        gl_FragColor = vec4(mix(base, refl, k), 1.0);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`,
  });

  // the face of every work: one shader, three behaviours
  const artVert = /* glsl */`varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`;
  const artFrag = /* glsl */`
    uniform sampler2D uMap; uniform vec2 uTexel; uniform int uMode; uniform float uReveal;
    uniform vec3 uRake; uniform float uRakeAmt; uniform vec3 uPointer; uniform float uLoaded; uniform float uLit; uniform float uAspect;
    varying vec2 vUv; ${NOISE}
    float lum(vec3 c){ return dot(c, vec3(0.2126, 0.7152, 0.0722)); }
    void main(){
      vec3 img = texture2D(uMap, vUv).rgb;
      vec3 blank = uMode == 1 ? vec3(0.02) : (uMode == 2 ? vec3(0.86, 0.84, 0.8) : vec3(0.9, 0.9, 0.88));
      img = mix(blank, img, uLoaded);
      vec3 col = img;
      vec2 asp = vec2(uAspect, 1.0);
      if (uMode == 0) {
        // raking light: relief read from the paint's own tones, lit from the lamp
        float hl = lum(texture2D(uMap, vUv - vec2(uTexel.x * 1.6, 0.)).rgb), hr = lum(texture2D(uMap, vUv + vec2(uTexel.x * 1.6, 0.)).rgb);
        float hd = lum(texture2D(uMap, vUv - vec2(0., uTexel.y * 1.6)).rgb), hu = lum(texture2D(uMap, vUv + vec2(0., uTexel.y * 1.6)).rgb);
        vec3 nrm = normalize(vec3((hl - hr) * 2.4, (hd - hu) * 2.4, 1.0));
        vec3 L = normalize(uRake);
        float diff = max(dot(nrm, L), 0.0) / max(L.z, 0.2);
        float shade = mix(1.0, clamp(0.38 + 0.62 * diff, 0.35, 1.55), uRakeAmt);
        float spec = pow(max(dot(nrm, normalize(L + vec3(0., 0., 1.))), 0.0), 70.0) * 0.22 * uRakeAmt;
        col = img * shade + spec * uLoaded;
      } else if (uMode == 1) {
        // rock and burnish: velvet black, scraped up into the light, lightest tones first
        float pl = sqrt(lum(img));
        vec2 g = vUv * vec2(uAspect, 1.0) * 260.0;
        float rock = vnoise(g * vec2(1.0, 0.35) + vnoise(g * 0.1) * 3.0) * 0.5 + vnoise(g.yx * vec2(1.0, 0.4)) * 0.5;
        vec3 ground = vec3(0.012 + rock * 0.03);
        vec2 dp = (vUv - uPointer.xy) * asp;
        float burnish = uPointer.z * exp(-dot(dp, dp) / 0.012);
        float rev = uReveal * 1.18 + burnish * 0.55;
        float m = smoothstep(1.0 - pl - 0.08, 1.0 - pl + 0.08, rev);
        col = mix(ground, img, m * uLoaded);
        col *= 1.0 + (rock - 0.5) * 0.14 * (1.0 - pl);       // velvet grain in the darks
      } else {
        // the pull: ink comes up through the grain, one pass at a time, lightest first
        vec3 paper = vec3(0.9, 0.885, 0.85) * (0.975 + 0.035 * fbm(vUv * vec2(uAspect, 1.0) * 90.0));
        float pl = sqrt(lum(img));
        float levels = 4.0;
        float li = floor((1.0 - pl) * levels * 0.999);
        vec2 gp = vUv * vec2(uAspect, 1.0);
        float grain = fbm(vec2(gp.x * 3.0 + fbm(gp * 2.0) * 1.5, gp.y * 26.0));
        float passes = uReveal * (levels + 0.9) - grain * 0.75;
        float f = clamp(passes, 0.0, li + 1.0) / (li + 1.0);
        col = mix(paper, img, smoothstep(0.0, 1.0, f) * uLoaded + (1.0 - uLoaded));
      }
      gl_FragColor = vec4(col * uLit, 1.0);
      #include <tonemapping_fragment>
      #include <colorspace_fragment>
    }`;

  // glass on framed prints: a faint reflection that slides as you move
  const glassMat = new THREE.ShaderMaterial({
    transparent: true, depthWrite: false,
    vertexShader: /* glsl */`varying vec3 vP; varying vec3 vN; void main(){ vec4 w = modelMatrix * vec4(position,1.); vP = w.xyz; vN = normalize(mat3(modelMatrix) * normal); gl_Position = projectionMatrix * viewMatrix * w; }`,
    fragmentShader: /* glsl */`varying vec3 vP; varying vec3 vN;
      void main(){ vec3 V = normalize(cameraPosition - vP); float fr = pow(1.0 - max(dot(V, vN), 0.0), 3.0);
        float band = smoothstep(0.0, 0.08, abs(fract((vP.x + vP.z) * 0.7 + vP.y * 0.9 - (cameraPosition.x + cameraPosition.z) * 0.18) - 0.5) - 0.32);
        float a = 0.025 + fr * 0.16 + (1.0 - band) * 0.035;
        gl_FragColor = vec4(vec3(1.0), a); }`,
  });

  /* ---------- the room ---------- */
  const H = CEIL;
  const addPlane = (w, h, mat, pos, rotY = 0, rotX = 0) => {
    const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), mat);
    m.position.copy(pos); m.rotation.set(rotX, rotY, 0, 'YXZ'); scene.add(m); return m;
  };
  const roomLen = D + FRONT;
  addPlane(roomLen, H, wallMat, new THREE.Vector3(-W / 2, H / 2, (FRONT - D) / 2), Math.PI / 2);     // left
  addPlane(roomLen, H, wallMat, new THREE.Vector3(W / 2, H / 2, (FRONT - D) / 2), -Math.PI / 2);     // right
  addPlane(W, H, wallMat, new THREE.Vector3(0, H / 2, -D));                                           // back
  addPlane(W, H, wallMat, new THREE.Vector3(0, H / 2, FRONT), Math.PI);                               // front
  addPlane(W, roomLen, ceilMat, new THREE.Vector3(0, H, (FRONT - D) / 2), 0, Math.PI / 2);           // ceiling
  const floor = addPlane(W, roomLen, floorMat, new THREE.Vector3(0, 0, (FRONT - D) / 2), 0, -Math.PI / 2);

  // skirting shadow line where wall meets floor
  const dark = new THREE.MeshBasicMaterial({ color: 0x1f1f1f });
  // track rails and lamps
  const railMat = new THREE.MeshLambertMaterial({ color: 0x262626 });
  const addBox = (sx, sy, sz, mat, pos) => { const m = new THREE.Mesh(new THREE.BoxGeometry(sx, sy, sz), mat); m.position.copy(pos); scene.add(m); return m; };
  addBox(0.035, 0.022, roomLen - 1.2, railMat, new THREE.Vector3(-W / 2 + 1.35, H - 0.012, (FRONT - D) / 2));
  addBox(0.035, 0.022, roomLen - 1.2, railMat, new THREE.Vector3(W / 2 - 1.35, H - 0.012, (FRONT - D) / 2));
  addBox(W - 2.2, 0.022, 0.035, railMat, new THREE.Vector3(0, H - 0.012, -D + 1.35));
  const lampGeo = new THREE.CylinderGeometry(0.045, 0.04, 0.17, 20);
  const lensMat = new THREE.MeshBasicMaterial({ color: 0xfffbf0 });
  lights.forEach(l => {
    const g = new THREE.Group();
    const body = new THREE.Mesh(lampGeo, railMat); g.add(body);
    const lens = new THREE.Mesh(new THREE.CircleGeometry(0.036, 20), lensMat); lens.position.y = -0.086; lens.rotation.x = Math.PI / 2; g.add(lens);
    const stem = new THREE.Mesh(new THREE.CylinderGeometry(0.008, 0.008, 0.12, 8), railMat); stem.position.y = 0.12; g.add(stem);
    g.position.copy(l.pos);
    g.quaternion.setFromUnitVectors(new THREE.Vector3(0, -1, 0), l.dir);
    // keep the stem pointing at the rail
    stem.quaternion.copy(g.quaternion.clone().invert());
    stem.position.copy(new THREE.Vector3(0, 0.11, 0).applyQuaternion(g.quaternion.clone().invert()));
    scene.add(g);
  });

  // bench in the middle of the room, with a soft contact shadow
  const shadowTex = (() => {
    const c = document.createElement('canvas'); c.width = c.height = 128; const x = c.getContext('2d');
    x.filter = 'blur(14px)'; x.fillStyle = '#000'; x.fillRect(30, 30, 68, 68);
    const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
  })();
  const benchMat = new THREE.MeshLambertMaterial({ color: 0xf4f3ef, emissive: 0x4a4946 });
  const bench = addBox(1.6, 0.44, 0.48, benchMat, new THREE.Vector3(0, 0.22, -D / 2));
  const benchShadow = new THREE.Mesh(new THREE.PlaneGeometry(2.0, 0.9), new THREE.MeshBasicMaterial({ map: shadowTex, transparent: true, opacity: 0.45, depthWrite: false }));
  benchShadow.rotation.x = -Math.PI / 2; benchShadow.position.set(0, 0.002, -D / 2); scene.add(benchShadow);

  /* ---------- the works ---------- */
  const loaderTex = new THREE.TextureLoader();
  const maxAniso = Math.min(8, renderer.capabilities.getMaxAnisotropy());
  const oakTex = (() => {
    const c = document.createElement('canvas'); c.width = 64; c.height = 256; const x = c.getContext('2d');
    x.fillStyle = '#c4a379'; x.fillRect(0, 0, 64, 256);
    for (let i = 0; i < 90; i++) { x.strokeStyle = `rgba(${120 + Math.random() * 40},${85 + Math.random() * 30},45,${0.08 + Math.random() * 0.12})`; x.lineWidth = Math.random() * 1.6; const y = Math.random() * 256; x.beginPath(); x.moveTo(0, y); x.bezierCurveTo(20, y + 6 * Math.random(), 44, y - 6 * Math.random(), 64, y + 3); x.stroke(); }
    const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.wrapS = t.wrapT = THREE.RepeatWrapping; return t;
  })();
  const oakMat = new THREE.MeshLambertMaterial({ map: oakTex });
  const matBoard = new THREE.MeshBasicMaterial({ color: 0xebeae5 });
  const wallShadowTex = (() => {
    const c = document.createElement('canvas'); c.width = c.height = 256; const x = c.getContext('2d');
    x.filter = 'blur(10px)'; x.fillStyle = '#000'; x.fillRect(28, 28, 200, 200);
    const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
  })();

  const surfaces = [];
  const state = works.map(() => ({ reveal: 0.3, rakeAmt: 0.3, loaded: 0 }));
  works.forEach((w, i) => {
    const f = F[i], p = place[i];
    const g = new THREE.Group();
    g.position.copy(p.c);
    g.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(p.r, up, p.n));
    scene.add(g);

    // soft shadow on the wall, a little below and behind the work
    const sh = new THREE.Mesh(new THREE.PlaneGeometry(f.fw * 1.16 + 0.06, f.fh * 1.12 + 0.06),
      new THREE.MeshBasicMaterial({ map: wallShadowTex, transparent: true, opacity: w.medium === 'painting' ? 0.32 : 0.22, depthWrite: false }));
    sh.position.set(0.012, -f.depth * 1.4, 0.003); g.add(sh);

    const mode = w.medium === 'painting' ? 0 : (w.medium === 'intaglio' ? 1 : 2);
    const iw = w.w * IN, ih = w.h * IN;
    const uni = {
      uMap: { value: null }, uTexel: { value: new THREE.Vector2(1 / 1400, 1 / 1400) }, uMode: { value: mode },
      uReveal: { value: state[i].reveal }, uRake: { value: new THREE.Vector3(-0.55, 0.6, 0.55) }, uRakeAmt: { value: 0.3 },
      uPointer: { value: new THREE.Vector3(0.5, 0.5, 0) }, uLoaded: { value: 0 }, uLit: { value: 1.02 }, uAspect: { value: iw / ih },
    };
    const face = new THREE.Mesh(new THREE.PlaneGeometry(iw, ih), new THREE.ShaderMaterial({ uniforms: uni, vertexShader: artVert, fragmentShader: artFrag }));
    face.userData.index = i;
    surfaces.push(face);

    if (mode === 0) {
      // stretched canvas: real depth, edges painted the colour of the picture's border
      const edge = new THREE.MeshLambertMaterial({ color: 0xd9d7d2 });
      const box = new THREE.Mesh(new THREE.BoxGeometry(iw, ih, f.depth), edge);
      box.position.z = f.depth / 2; g.add(box);
      face.position.z = f.depth + 0.0004; g.add(face);
      face.userData.edge = edge;
    } else {
      // print: oak frame, white mat, print set back behind glass
      const fr = f.frame, d = f.depth, fw = f.fw, fh = f.fh;
      const bar = (sx, sy, x, y) => { const m = new THREE.Mesh(new THREE.BoxGeometry(sx, sy, d), oakMat); m.position.set(x, y, d / 2); g.add(m); };
      bar(fw, fr, 0, fh / 2 - fr / 2); bar(fw, fr, 0, -fh / 2 + fr / 2);
      bar(fr, fh - 2 * fr, -fw / 2 + fr / 2, 0); bar(fr, fh - 2 * fr, fw / 2 - fr / 2, 0);
      const innerW = fw - 2 * fr, innerH = fh - 2 * fr, mz = d - 0.012;
      const strip = (sx, sy, x, y) => { const m = new THREE.Mesh(new THREE.PlaneGeometry(sx, sy), matBoard); m.position.set(x, y, mz); g.add(m); };
      const mt = (innerH - ih) / 2, ml = (innerW - iw) / 2;
      strip(innerW, mt, 0, ih / 2 + mt / 2); strip(innerW, mt, 0, -ih / 2 - mt / 2);
      strip(ml, ih, -iw / 2 - ml / 2, 0); strip(ml, ih, iw / 2 + ml / 2, 0);
      const back = new THREE.Mesh(new THREE.PlaneGeometry(innerW, innerH), matBoard); back.position.z = 0.004; g.add(back);
      face.position.z = mz - 0.002; g.add(face);
      const glass = new THREE.Mesh(new THREE.PlaneGeometry(innerW, innerH), glassMat); glass.position.z = d - 0.004; g.add(glass);
    }

    const url = small || w.w * w.h < 300 ? w.texSmall : w.tex;
    loaderTex.load(url, t => {
      t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = maxAniso;
      uni.uMap.value = t;
      uni.uTexel.value.set(1 / t.image.width, 1 / t.image.height);
      if (face.userData.edge) face.userData.edge.color.copy(edgeColour(t.image));
      state[i].loadedAt = performance.now();
      wake();
    });
  });

  function edgeColour(img) {
    try {
      const c = document.createElement('canvas'); c.width = c.height = 16; const x = c.getContext('2d');
      x.drawImage(img, 0, 0, 16, 16);
      const d = x.getImageData(0, 0, 16, 16).data; let r = 0, gg = 0, b = 0, n = 0;
      for (let y = 0; y < 16; y++) for (let k = 0; k < 16; k++) {
        if (y > 1 && y < 14 && k > 1 && k < 14) continue;
        const o = (y * 16 + k) * 4; r += d[o]; gg += d[o + 1]; b += d[o + 2]; n++;
      }
      return new THREE.Color().setRGB(r / n / 255, gg / n / 255, b / n / 255, THREE.SRGBColorSpace).multiplyScalar(0.92);
    } catch (e) { return new THREE.Color(0xd9d7d2); }
  }

  /* ---------- the walk: stations at the door and in front of each work ---------- */
  let stations = [];
  const curvePts = [], targets = [];
  let curve;
  function buildPath() {
    const aspect = camera.aspect, t2 = 2 * Math.tan(THREE.MathUtils.degToRad(FOV) / 2);
    stations = [{ pos: new THREE.Vector3(0, 1.66, FRONT - 0.9), look: new THREE.Vector3(0, 1.45, -D) }];
    works.forEach((w, i) => {
      const f = F[i], p = place[i];
      const fill = aspect < 0.9 ? 0.66 : 0.6;
      const isPrint = w.medium !== 'painting';
      const hh = isPrint ? Math.max(w.h * IN * 1.9, f.fh * 0.7) : f.fh, ww = isPrint ? Math.max(w.w * IN * 1.9, f.fw * 0.7) : f.fw;
      let dist = Math.max(hh / (fill * t2), ww / (fill * t2 * aspect));
      dist = THREE.MathUtils.clamp(dist + f.depth, 0.5, 4.6);
      const pos = p.c.clone().addScaledVector(p.n, dist);
      pos.y = THREE.MathUtils.lerp(1.62, p.c.y, dist < 1.6 ? 0.85 : 0.45);   // close up, stand square to the work
      const look = p.c.clone().addScaledVector(p.n, f.depth);
      // on a tall phone screen, sit the work in the upper part of the view, clear of the wall label
      if (aspect < 0.9) look.y -= dist * Math.tan(THREE.MathUtils.degToRad(FOV) / 2) * 0.28;
      stations.push({ pos, look });
    });
    stations.push({ pos: new THREE.Vector3(0, 1.7, FRONT - 0.6), look: new THREE.Vector3(0, 1.4, -D) });
    curvePts.length = 0; targets.length = 0;
    stations.forEach(s => { curvePts.push(s.pos); targets.push(s.look); });
    curve = new THREE.CatmullRomCurve3(curvePts, false, 'centripetal', 0.4);
  }
  const K = N + 2;  // door, works, door again

  // dwell at each station; glide between them
  const dwell = f => { const a = 0.16; if (f <= a) return 0; if (f >= 1 - a) return 1; const x = (f - a) / (1 - 2 * a); return x * x * x * (x * (x * 6 - 15) + 10); };
  const camPos = new THREE.Vector3(), camLook = new THREE.Vector3(), _lamp = new THREE.Vector3();
  function poseAt(s) {
    s = THREE.MathUtils.clamp(s, 0, K - 1);
    const k = Math.min(Math.floor(s), K - 2), e = dwell(s - k);
    curve.getPoint((k + e) / (K - 1), camPos);
    camLook.lerpVectors(targets[k], targets[k + 1], e);
  }

  /* ---------- scroll drives the walk ---------- */
  const headerH = () => parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--header-h')) || 72;
  const STEP = () => Math.max(innerHeight * 0.85, 520);
  function sizeTrack() { root.style.height = `${(K - 1) * STEP() + sticky.offsetHeight}px`; }
  let topCache = 0;
  const measureTop = () => { topCache = root.getBoundingClientRect().top + scrollY - headerH(); };
  const trackTop = () => topCache;
  addEventListener('load', () => { measureTop(); sTarget = sFromScroll(); });
  const scrollFor = s => trackTop() + (s / (K - 1)) * (root.offsetHeight - sticky.offsetHeight);
  const sFromScroll = () => THREE.MathUtils.clamp((scrollY - trackTop()) / Math.max(1, root.offsetHeight - sticky.offsetHeight), 0, 1) * (K - 1);
  let sTarget = sFromScroll(), sNow = sTarget;
  addEventListener('scroll', () => { sTarget = sFromScroll(); wake(); }, { passive: true });
  const goTo = k => scrollTo({ top: scrollFor(THREE.MathUtils.clamp(k, 0, K - 1)), behavior: 'smooth' });

  /* ---------- pointer: lean, light, burnish, click ---------- */
  const pointer = new THREE.Vector2(), lean = new THREE.Vector2(), leanNow = new THREE.Vector2();
  const ray = new THREE.Raycaster();
  let hover = null, hoverUv = null, pointerActive = 0, down = null;
  canvas.addEventListener('pointermove', e => {
    const r = canvas.getBoundingClientRect();
    pointer.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    if (e.pointerType === 'mouse') lean.set(pointer.x, pointer.y);
    pick(); pointerActive = 1; wake();
  });
  canvas.addEventListener('pointerleave', () => { lean.set(0, 0); hover = null; canvas.style.cursor = ''; wake(); });
  canvas.addEventListener('pointerdown', e => { down = { x: e.clientX, y: e.clientY }; });
  canvas.addEventListener('pointerup', e => {
    if (!down || Math.hypot(e.clientX - down.x, e.clientY - down.y) > 8) { down = null; return; }
    down = null;
    const r = canvas.getBoundingClientRect();
    pointer.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    pick();
    if (hover == null) return;
    const k = hover + 1;
    if (Math.abs(sNow - k) < 0.2) hud.zoom.click(); else goTo(k);
  });
  function pick() {
    ray.setFromCamera(pointer, camera);
    const hit = ray.intersectObjects(surfaces, false)[0];
    hover = hit ? hit.object.userData.index : null;
    hoverUv = hit ? hit.uv : null;
    canvas.style.cursor = hover != null ? (Math.abs(sNow - (hover + 1)) < 0.2 ? 'zoom-in' : 'pointer') : '';
  }

  addEventListener('keydown', e => {
    if (e.target.closest('input, textarea, select') || e.metaKey || e.ctrlKey || e.altKey) return;
    const r = sticky.getBoundingClientRect();
    if (r.top > headerH() + 4 || r.bottom < innerHeight - 4) return;
    const here = Math.round(sNow);
    if (e.key === 'ArrowRight' || e.key === 'ArrowDown') { e.preventDefault(); goTo(here + 1); }
    if (e.key === 'ArrowLeft' || e.key === 'ArrowUp') { e.preventDefault(); goTo(here - 1); }
  });
  // sideways trackpad swipes walk the room too
  sticky.addEventListener('wheel', e => { if (Math.abs(e.deltaX) > Math.abs(e.deltaY)) { e.preventDefault(); scrollBy(0, e.deltaX); } }, { passive: false });

  /* ---------- the wall label (HUD) ---------- */
  const hud = {
    card: root.querySelector('.g3__card'), n: root.querySelector('.g3__n'), title: root.querySelector('.g3__title'),
    meta: root.querySelector('.g3__meta'), links: root.querySelector('.g3__links'), details: root.querySelector('[data-g3-details]'),
    inquire: root.querySelector('[data-g3-inquire]'), zoom: root.querySelector('[data-g3-zoom]'), how: root.querySelector('.g3__how'),
    ticks: [...root.querySelectorAll('.g3__ticks button')], bar: root.querySelector('.g3__bar span'),
  };
  hud.ticks.forEach((b, i) => b.addEventListener('click', () => goTo(i + 1)));
  root.querySelector('[data-g3-prev]').addEventListener('click', () => goTo(Math.round(sNow) - 1));
  root.querySelector('[data-g3-next]').addEventListener('click', () => goTo(Math.round(sNow) + 1));
  let shown = -2;
  function updateHud() {
    const k = Math.round(sNow), near = Math.abs(sNow - k) < 0.32;
    const idx = !near ? -2 : (k >= 1 && k <= N ? k - 1 : -1);
    if (hud.bar) hud.bar.style.transform = `scaleX(${sNow / (K - 1)})`;
    hud.ticks.forEach((b, i) => b.classList.toggle('is-on', i === idx));
    if (idx === shown) return;
    shown = idx;
    hud.card.classList.remove('is-in');
    clearTimeout(updateHud.t);
    updateHud.t = setTimeout(() => {
      if (idx === -2) return;
      if (idx < 0) {
        if (hud.how) hud.how.textContent = '';
        hud.n.textContent = `${N} works`;
        hud.title.textContent = DATA.title;
        hud.meta.textContent = touch ? 'Swipe up to walk the room. Tap a work to step up to it.' : 'Scroll to walk the room. Click a work to step up to it.';
        hud.links.hidden = true;
      } else {
        const w = works[idx];
        hud.n.textContent = `${String(idx + 1).padStart(2, '0')} / ${N}`;
        hud.title.textContent = w.title;
        hud.meta.textContent = [w.technique, w.size].filter(Boolean).join(' · ');
        hud.details.href = w.href; hud.inquire.href = w.inquire;
        hud.zoom.dataset.zoom = w.zoom; hud.zoom.dataset.caption = w.caption;
        hud.links.hidden = false;
        if (hud.how) hud.how.textContent = w.medium === 'painting' ? (touch ? 'The light moves across the brushwork' : 'Move the pointer to rake light across the brushwork')
          : w.medium === 'intaglio' ? (touch ? 'The plate is scraped up into the light' : 'Move across the plate to burnish it into the light')
          : 'The print is pulled as you arrive';
      }
      hud.card.classList.add('is-in');
    }, 160);
  }

  /* ---------- mirror camera for the floor reflections ---------- */
  const mirrorCam = new THREE.PerspectiveCamera();
  const _n = new THREE.Vector3(0, 1, 0), _p = new THREE.Vector3(), _c = new THREE.Vector3(), _v = new THREE.Vector3(), _t = new THREE.Vector3(),
    _rot = new THREE.Matrix4(), _look = new THREE.Vector3(), _plane = new THREE.Plane(), _clip = new THREE.Vector4(), _q = new THREE.Vector4();
  function renderReflection() {
    _p.setFromMatrixPosition(floor.matrixWorld); _c.setFromMatrixPosition(camera.matrixWorld);
    _rot.extractRotation(floor.matrixWorld); _n.set(0, 0, 1).applyMatrix4(_rot);
    _v.subVectors(_p, _c); if (_v.dot(_n) > 0) return;
    _v.reflect(_n).negate(); _v.add(_p);
    _rot.extractRotation(camera.matrixWorld);
    _look.set(0, 0, -1).applyMatrix4(_rot).add(_c);
    _t.subVectors(_p, _look); _t.reflect(_n).negate(); _t.add(_p);
    mirrorCam.position.copy(_v);
    mirrorCam.up.set(0, 1, 0).applyMatrix4(_rot).reflect(_n);
    mirrorCam.lookAt(_t);
    mirrorCam.far = camera.far; mirrorCam.updateMatrixWorld(); mirrorCam.projectionMatrix.copy(camera.projectionMatrix);
    textureMatrix.set(0.5, 0, 0, 0.5, 0, 0.5, 0, 0.5, 0, 0, 0.5, 0.5, 0, 0, 0, 1);
    textureMatrix.multiply(mirrorCam.projectionMatrix).multiply(mirrorCam.matrixWorldInverse).multiply(floor.matrixWorld);
    _plane.setFromNormalAndCoplanarPoint(_n, _p); _plane.applyMatrix4(mirrorCam.matrixWorldInverse);
    _clip.set(_plane.normal.x, _plane.normal.y, _plane.normal.z, _plane.constant);
    const pm = mirrorCam.projectionMatrix;
    _q.x = (Math.sign(_clip.x) + pm.elements[8]) / pm.elements[0];
    _q.y = (Math.sign(_clip.y) + pm.elements[9]) / pm.elements[5];
    _q.z = -1.0; _q.w = (1.0 + pm.elements[10]) / pm.elements[14];
    _clip.multiplyScalar(2.0 / _clip.dot(_q));
    pm.elements[2] = _clip.x; pm.elements[6] = _clip.y; pm.elements[10] = _clip.z + 1.0; pm.elements[14] = _clip.w;
    floor.visible = false;
    const prevTM = renderer.toneMapping;
    renderer.setRenderTarget(reflectRT); renderer.clear(); renderer.render(scene, mirrorCam);
    renderer.setRenderTarget(null); renderer.toneMapping = prevTM;
    floor.visible = true;
  }

  /* ---------- sizing ---------- */
  function resize() {
    const w = sticky.clientWidth, h = sticky.clientHeight;
    renderer.setPixelRatio(pr);
    renderer.setSize(w, h, false);
    camera.aspect = w / h; camera.updateProjectionMatrix();
    const q = small ? 0.35 : 0.5;
    reflectRT.setSize(Math.round(w * pr * q), Math.round(h * pr * q));
    buildPath(); sizeTrack(); measureTop(); sTarget = sFromScroll(); wake();
  }
  new ResizeObserver(resize).observe(sticky);

  /* ---------- the loop: runs only while something is changing ---------- */
  let running = false, visible = true, last = performance.now(), firstFrame = true;
  const perf = []; let lastDrop = 0;
  function wake() { if (!running && visible && !document.hidden) { running = true; last = performance.now(); requestAnimationFrame(frame); } }
  new IntersectionObserver(es => { visible = es[0].isIntersecting; wake(); }).observe(root);
  document.addEventListener('visibilitychange', wake);
  const t0 = performance.now();
  function frame(now) {
    const dt = Math.min(0.05, (now - last) / 1000); last = now;
    let busy = false;
    const ds = sTarget - sNow;
    sNow += ds * (1 - Math.exp(-dt * 5.5));
    if (Math.abs(ds) > 0.0005) busy = true; else sNow = sTarget;
    poseAt(sNow);
    // lean toward the pointer (desktop)
    leanNow.lerp(lean, 1 - Math.exp(-dt * 3));
    if (leanNow.distanceTo(lean) > 0.001) busy = true;
    camera.position.copy(camPos);
    camera.lookAt(camLook);
    camera.rotateY(-leanNow.x * 0.07); camera.rotateX(leanNow.y * 0.035);
    camera.updateMatrixWorld();

    // per-work effects
    pointerActive = Math.max(0, pointerActive - dt * 0.6);
    works.forEach((w, i) => {
      const st = state[i], u = surfaces[i].material.uniforms;
      if (st.loadedAt) { const l = Math.min(1, (now - st.loadedAt) / 600); if (l < 1) busy = true; u.uLoaded.value = l; }
      const focus = Math.max(0, 1 - Math.abs(sNow - (i + 1)) / 0.55);
      if (w.medium !== 'painting' && st.loadedAt) {
        if (focus > 0.25 && st.reveal < 1) { st.reveal = Math.min(1, st.reveal + dt / (w.medium === 'intaglio' ? 2.8 : 2.4)); busy = true; }
        if (hover === i && hoverUv) { st.reveal = Math.min(1, st.reveal + dt * 0.12); }
        u.uReveal.value = st.reveal;
        if (w.medium === 'intaglio') {
          const want = hover === i && hoverUv ? pointerActive : 0;
          if (hoverUv && hover === i) u.uPointer.value.set(hoverUv.x, hoverUv.y, u.uPointer.value.z);
          u.uPointer.value.z += (want - u.uPointer.value.z) * (1 - Math.exp(-dt * 6));
          if (Math.abs(want - u.uPointer.value.z) > 0.01) busy = true;
        }
      }
      if (w.medium === 'painting') {
        let lx = -0.55, ly = 0.6;
        if (hover === i && hoverUv && !touch) { lx = (hoverUv.x - 0.5) * 2.2; ly = (hoverUv.y - 0.5) * 2.2; }
        else if (touch && focus > 0) { const t = (now - t0) / 1000; lx = Math.cos(t * 0.6) * 1.1; ly = Math.sin(t * 0.6) * 0.8; }
        const target = _lamp.set(lx, ly, 0.45);
        u.uRake.value.lerp(target, 1 - Math.exp(-dt * 4));
        const amt = 0.16 + focus * (touch ? 0.7 : (hover === i ? 0.74 : 0.24));
        u.uRakeAmt.value += (amt - u.uRakeAmt.value) * (1 - Math.exp(-dt * 3));
        if (Math.abs(amt - u.uRakeAmt.value) > 0.004 || u.uRake.value.distanceTo(target) > 0.004) busy = true;
      }
    });

    renderReflection();
    renderer.render(scene, camera);
    // keep it smooth: drop the resolution a step if frames run long, raise it again when there is headroom
    if (busy) {
      perf.push(dt); if (perf.length > 40) perf.shift();
      if (perf.length === 40) {
        const avg = perf.reduce((a, b) => a + b, 0) / 40;
        // only ever step down, and at most every few seconds, so it never see-saws
        if (avg > 0.022 && pr > 1.0 && now - lastDrop > 4000) { pr = Math.max(1.0, pr - 0.25); lastDrop = now; perf.length = 0; resize(); }
      }
    }
    updateHud();
    if (firstFrame) { firstFrame = false; loader && loader.classList.add('is-done'); }
    if (busy && visible && !document.hidden) requestAnimationFrame(frame); else running = false;
  }

  canvas.addEventListener('webglcontextlost', e => { e.preventDefault(); store.set('list'); location.reload(); });
  resize();
  wake();
}
