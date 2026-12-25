// Cửa sông có bãi cọc ngầm (Bạch Đằng 938). Hình khối dựng bằng mã; dáng thuyền, trang phục, cách bố trí cọc là minh hoạ.
// Danh sách cú máy phải khớp WORLDS trong ../world3d.py.
export default function world({ THREE, Water, aspect }) {
let seed = 938; const R = () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
const rr = (a, b) => a + (b - a) * R();
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const sm = (a, b, t) => { const x = clamp((t - a) / (b - a)); return x * x * (3 - 2 * x); };
const lerp = (a, b, k) => a + (b - a) * k;


const scene = new THREE.Scene();
const HAZE = new THREE.Color('#d9a878');
scene.fog = new THREE.Fog(HAZE, 45, 420);
const cam = new THREE.PerspectiveCamera(38, aspect, 0.1, 1500);

// ---------- ánh sáng + trời ----------
const SUN = new THREE.Vector3(-0.42, 0.2, -0.88).normalize();
const sun = new THREE.DirectionalLight('#ffc98c', 4.2); sun.castShadow = true;
sun.shadow.mapSize.set(4096, 4096); sun.shadow.bias = -0.0004; sun.shadow.normalBias = 0.05;
Object.assign(sun.shadow.camera, { left: -60, right: 60, top: 60, bottom: -60, near: 1, far: 260 });
scene.add(sun, sun.target, new THREE.HemisphereLight('#b9c9dc', '#5b4630', 1.5));
const fill = new THREE.DirectionalLight('#9db7d6', 0.9); fill.position.set(40, 40, 70); scene.add(fill);
const sky = new THREE.Mesh(new THREE.SphereGeometry(1000, 48, 32), new THREE.ShaderMaterial({
  side: THREE.BackSide, depthWrite: false, fog: false, uniforms: { sun: { value: SUN }, haze: { value: HAZE } },
  vertexShader: 'varying vec3 d; void main(){ d=normalize(position); gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.); }',
  fragmentShader: `varying vec3 d; uniform vec3 sun, haze;
  float h(vec2 p){vec3 q=fract(vec3(p.xyx)*.1031);q+=dot(q,q.yzx+33.33);return fract((q.x+q.y)*q.z);}
  float n(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h(i),h(i+vec2(1,0)),f.x),mix(h(i+vec2(0,1)),h(i+vec2(1,1)),f.x),f.y);}
  float fb(vec2 p){float a=.5,s=0.;for(int i=0;i<6;i++){s+=a*n(p);p=p*2.03+7.1;a*=.5;}return s;}
  void main(){ vec3 v=normalize(d); float y=max(v.y,0.);
    vec3 c=mix(haze,vec3(.50,.50,.52),smoothstep(.02,.28,y)); c=mix(c,vec3(.16,.24,.36),smoothstep(.2,.8,y));
    float s=max(dot(v,sun),0.);
    vec2 q=v.xz/(y+.13); float cl=smoothstep(.46,.78,fb(q*vec2(.9,1.7)+53.));
    vec3 cc=mix(vec3(.34,.29,.31),vec3(1.05,.66,.40),pow(s,3.)*.9+.12);
    c=mix(c,cc,cl*.8*smoothstep(.03,.16,y));
    c+=vec3(1.,.55,.25)*pow(s,7.)*.40+vec3(1.,.75,.45)*pow(s,90.)*.7+vec3(1.,.9,.7)*smoothstep(.9991,.9996,s)*5.*(1.-cl*.6);
    gl_FragColor=vec4(c,1.); }` }));
scene.add(sky);

// ---------- chất liệu vẽ bằng canvas ----------
function tex(w, h, draw, rx = 1, ry = 1) {
  const c = document.createElement('canvas'); c.width = w; c.height = h; draw(c.getContext('2d'), w, h);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(rx, ry); t.anisotropy = 8; return t;
}
const planks = (base, n) => (g, w, h) => {
  for (let i = 0; i < n; i++) {
    const l = base[2] + rr(-6, 6); g.fillStyle = `hsl(${base[0] + rr(-4, 4)},${base[1]}%,${l}%)`; g.fillRect(0, i * h / n, w, h / n);
    for (let k = 0; k < 60; k++) { g.fillStyle = `rgba(${R() < .6 ? '15,8,3' : '220,180,130'},${rr(.03, .16)})`; g.fillRect(rr(-80, w), (i + R()) * h / n, rr(40, 260), rr(.6, 2)); }
    g.fillStyle = 'rgba(8,4,2,.85)'; g.fillRect(0, i * h / n, w, 3);
    for (let k = 0; k < 3; k++) g.fillRect(rr(0, w), i * h / n, 3, h / n);
  }
};
const hullT = tex(1024, 512, planks([24, 38, 25], 11), 2, 1), deckT = tex(512, 512, planks([31, 32, 40], 12), 1, 3);
const sailT = tex(512, 1024, (g, w, h) => {
  g.fillStyle = '#8f6a4a'; g.fillRect(0, 0, w, h);
  for (let k = 0; k < 2600; k++) { g.fillStyle = `rgba(${R() < .5 ? '60,25,12' : '205,170,130'},${rr(.02, .09)})`; g.fillRect(rr(-30, w), rr(0, h), rr(1, 60), rr(1, 26)); }
  for (let k = 0; k < 7; k++) { g.fillStyle = `rgba(${R() < .5 ? '90,45,24' : '165,125,90'},.5)`; g.fillRect(rr(0, w - 80), rr(0, h - 80), rr(40, 90), rr(40, 80)); }
  for (let i = 0; i <= 8; i++) { g.fillStyle = 'rgba(30,12,5,.55)'; g.fillRect(0, i * h / 8 - 5, w, 10); }
  for (let i = 1; i < 5; i++) { g.fillStyle = 'rgba(40,18,8,.35)'; g.fillRect(i * w / 5, 0, 2, h); }
});
const barkT = tex(256, 512, (g, w, h) => {
  g.fillStyle = '#4a3a2c'; g.fillRect(0, 0, w, h);
  for (let k = 0; k < 900; k++) { g.fillStyle = `rgba(${R() < .6 ? '18,12,8' : '165,140,110'},${rr(.06, .3)})`; g.fillRect(rr(0, w), rr(-60, h), rr(1, 4), rr(30, 190)); }
}, 2, 1);
const M = (o) => new THREE.MeshStandardMaterial(o);
const mHull = M({ map: hullT, roughness: .72, side: 2 }), mDeck = M({ map: deckT, roughness: .85, side: 2 }), mWood = M({ color: '#3b2415', roughness: .8 }),
  mSail = M({ map: sailT, roughness: .95, side: 2, emissive: '#e8a070', emissiveMap: sailT, emissiveIntensity: .12 }), mRoof = M({ color: '#57482f', roughness: 1, side: 2 }),
  mFlag = M({ color: '#7d1616', roughness: .9, side: 2, emissive: '#7d1616', emissiveIntensity: .25 }), mArm = M({ color: '#3c4148', roughness: .5, metalness: .5 }),
  mCloth = M({ color: '#5a2620', roughness: .95 }), mSkin = M({ color: '#b98360', roughness: .8 }), mIron = M({ color: '#6a6259', roughness: .42, metalness: .2 });

// ---------- thuyền ----------
const L = 11, B = 2.9;                       // nửa dài, nửa rộng
const wid = u => B * Math.pow(Math.max(0, 1 - Math.pow(Math.abs(u), u > 0 ? 2.3 : 5)), .62) * (u < 0 ? 1 - .22 * u * u : 1);   // mũi ở +z
const sheer = u => 1.55 + (u > 0 ? 2.1 : 2.3) * Math.pow(Math.abs(u), 2.6);
const keel = u => -1.5 + 2.3 * Math.pow(Math.abs(u), 5);
function grid(nu, nv, f) {
  const p = [], uv = [], ix = [];
  for (let i = 0; i <= nu; i++) for (let j = 0; j <= nv; j++) { p.push(...f(i / nu, j / nv)); uv.push(i / nu, j / nv); }
  for (let i = 0; i < nu; i++) for (let j = 0; j < nv; j++) { const a = i * (nv + 1) + j, b = a + nv + 1; ix.push(a, b, a + 1, b, b + 1, a + 1); }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(p, 3)); g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2)); g.setIndex(ix); g.computeVertexNormals(); return g;
}
const gHull = grid(60, 28, (a, b) => { const u = a * 2 - 1, v = b * 2 - 1, s = Math.abs(v); return [Math.sign(v) * wid(u) * Math.pow(s, .5), lerp(keel(u), sheer(u), Math.pow(s, 1.9)), u * L]; });
const gDeck = grid(40, 4, (a, b) => { const u = (a * 2 - 1) * .95; return [(b * 2 - 1) * wid(u) * .95, sheer(u) - .75, u * L]; });
const gStern = grid(1, 10, (a, b) => { const v = b * 2 - 1; return [v * wid(-1 + 1e-3) * 1.02 + v * 1.1, lerp(keel(-.99), sheer(-1), a), -L + .02]; });
const tube = (pts, r) => new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts.map(p => new THREE.Vector3(...p))), 50, r, 6);
const gRail = [-1, 1].map(s => tube(Array.from({ length: 24 }, (_, i) => { const u = -1 + 1.99 * i / 23; return [s * wid(u) * 1.01, sheer(u) + .05, u * L]; }), .11));
const gWale = [-1, 1].map(s => tube(Array.from({ length: 24 }, (_, i) => { const u = -.97 + 1.93 * i / 23; return [s * wid(u) * .93, lerp(keel(u), sheer(u), .74), u * L]; }), .13));
const box = (x, y, z) => new THREE.BoxGeometry(x, y, z), cyl = (a, b, h, n = 8) => new THREE.CylinderGeometry(a, b, h, n);
const gBody = cyl(.15, .27, 1.05, 8), gHead = new THREE.SphereGeometry(.14, 10, 8), gHelm = new THREE.ConeGeometry(.2, .27, 10), gSpear = cyl(.018, .018, 2.6, 5), gTip = new THREE.ConeGeometry(.05, .28, 5), gSh = cyl(.3, .3, .05, 14), gArm = cyl(.05, .06, .55, 6);

function sailGeo(w, h) { return grid(14, 32, (a, b) => { const x = (a - .32) * w * (1 - .22 * b * b), y = b * h + (a - .3) * b * h * .12; const belly = Math.sin(a * Math.PI) * .75 * Math.sin(.35 + b * 2.4) + .07 * Math.abs(Math.sin(b * Math.PI * 8)); return [x, y, belly]; }); }
function boat(big) {
  const o = new THREE.Group(), add = (g, m, x = 0, y = 0, z = 0, p = o) => { const k = new THREE.Mesh(g, m); k.position.set(x, y, z); k.castShadow = k.receiveShadow = true; p.add(k); return k; };
  add(gHull, mHull); add(gDeck, mDeck); add(gStern, mHull); gRail.forEach(g => add(g, mWood)); gWale.forEach(g => add(g, mWood));
  for (let i = 0; i < 9; i++) { const u = -.8 + i * .19; add(box(wid(u) * 1.98, .12, .16), mWood, 0, sheer(u) - .1, u * L); }
  // khoang + mái cong
  add(box(3.5, 1.7, 4.6), mDeck, 0, 1.95, -6.3);
  add(grid(16, 2, (a, b) => { const q = (a - .5) * Math.PI; return [Math.sin(q) * 2.25, 2.6 + Math.cos(q) * .95, -9 + b * 5.5]; }), mRoof);
  for (let i = 0; i < 6; i++) add(new THREE.TorusGeometry(2.26, .05, 5, 20, Math.PI), mWood, 0, 2.6, -9 + i * 1.1).scale.y = .43;
  o.sails = [];
  for (const [z, h, w, sh, sy] of [[.6, 13, 6.6, 9.2, 2.6], [6.6, 9, 4.3, 6, 2.6]]) {
    add(cyl(.11, .2, h), mWood, 0, h / 2 + .6, z);
    const s = new THREE.Group(); s.position.set(0, sy, z); s.rotation.y = .38; o.add(s); o.sails.push(s);
    add(sailGeo(w, sh), mSail, 0, 0, .2, s);
    for (let i = 0; i <= 8; i++) { const b = i / 8, ww = w * (1 - .22 * b * b); const k = add(cyl(.045, .045, ww, 5), mWood, .18 * ww, b * sh + .2 * b * sh * .12, .36, s); k.rotation.z = Math.PI / 2 + b * .1; }
    for (const e of [-1, 1]) add(tube([[0, h + .4, z], [e * 1.4, h * .5, z - .9], [e * wid(z / L - .15), sheer(0), z - 2]], .022), mWood);
  }
  o.flags = [];
  for (const [y, z, fw, fh] of [[13.5, .6, 2.5, .95], [5.4, -10, 2.1, 1.4]]) {
    if (z < 0) add(cyl(.05, .06, 4.2, 6), mWood, 0, 4.3, z);
    const g = new THREE.PlaneGeometry(fw, fh, 18, 3); g.translate(fw / 2, 0, 0); const f = add(g, mFlag, 0, y, z); f.base = g.attributes.position.array.slice(); f.fw = fw; o.flags.push(f);
  }
  o.men = [];
  const spots = []; for (let i = 0; i < (big ? 15 : 9); i++) spots.push([(i % 2 ? 1 : -1) * rr(.8, 1.9), -2.8 + i * (big ? .78 : 1.2) + rr(-.2, .2)]);
  for (const [x, z] of spots) {
    if (Math.abs(x) > wid(z / L) - .35) continue;
    const m = new THREE.Group(); m.position.set(x, sheer(z / L) - .75, z); m.scale.setScalar(rr(1.08, 1.22)); m.ph = rr(0, 6.28); m.rotation.y = rr(-.5, .5); m.ry = m.rotation.y; o.add(m); o.men.push(m);
    add(gBody, R() < .5 ? mArm : mCloth, 0, .55, 0, m); add(gHead, mSkin, 0, 1.2, 0, m); add(gHelm, mArm, 0, 1.38, 0, m);
    const a = add(gArm, mCloth, .25, .87, .14, m); a.rotation.x = -.9; const s = add(gSpear, mWood, .3, 1.15, .33, m); s.rotation.x = .06; add(gTip, mIron, .3, 2.55, .41, m);
    if (R() < .55) { const q = add(gSh, mCloth, -.24, .8, .2, m); q.rotation.set(Math.PI / 2, 0, .3); }
  }
  o.oars = [];
  for (let i = 0; i < 7; i++) for (const s of [-1, 1]) {
    const p = new THREE.Group(), z = -3.6 + i * 1.25; p.position.set(s * wid(z / L) * .98, 1.35, z); p.side = s; o.add(p); o.oars.push(p);
    const k = add(cyl(.045, .045, 5.2, 5), mWood, s * 1.9, 0, 0, p); k.rotation.z = Math.PI / 2; add(box(.9, .04, .3), mWood, s * 4.6, 0, 0, p);
  }
  scene.add(o); return o;
}
const boats = Array.from({ length: 6 }, (_, i) => boat(i < 3));

// ---------- bãi cọc: gỗ vót nhọn, nghiêng về phía biển ----------
let stakeMat; const BED = -7.5;
{
  const gS = new THREE.CylinderGeometry(.2, .25, 1, 9, 6), gP = new THREE.ConeGeometry(.205, 1, 9), N = 330;
  gS.translate(0, .5, 0); gP.translate(0, .5, 0);
  const mS = M({ map: barkT, roughness: .5 });
  mS.onBeforeCompile = s => { s.uniforms.uL = { value: 0 }; mS.sh = s;            // phần vừa ngập nước: sẫm và bóng
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying float vY;').replace('#include <project_vertex>', '#include <project_vertex>\nvY=(modelMatrix*instanceMatrix*vec4(transformed,1.)).y;');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying float vY; uniform float uL;')
      .replace('#include <map_fragment>', '#include <map_fragment>\nfloat wet=1.-smoothstep(uL+.1,uL+1.6,vY); diffuseColor.rgb*=mix(1.25,.7,wet); diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.05,.065,.03),smoothstep(-1.3,-2.6,vY)*.55);')
      .replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\nroughnessFactor=mix(.75,.2,wet);'); };
  const iS = new THREE.InstancedMesh(gS, mS, N), iP = new THREE.InstancedMesh(gP, mIron, N), m = new THREE.Matrix4(), q = new THREE.Quaternion(), e = new THREE.Euler();
  for (let i = 0; i < N; i++) {
    const row = i % 6, x = (Math.floor(i / 6) - N / 12) * 2.05 + rr(-.65, .65), z = -8 + row * 3.1 + rr(-.8, .8), top = rr(-1.5, -.55), r = rr(.8, 1.3), h = top - BED;
    e.set(rr(.08, .3), rr(0, 6), rr(-.12, .12), 'XZY'); q.setFromEuler(e);
    m.compose(new THREE.Vector3(x, BED, z), q, new THREE.Vector3(r, h, r)); iS.setMatrixAt(i, m);
    const tip = new THREE.Vector3(0, h, 0).applyQuaternion(q).add(new THREE.Vector3(x, BED, z));
    m.compose(tip, q, new THREE.Vector3(r, rr(.75, 1.05), r)); iP.setMatrixAt(i, m);
  }
  for (const k of [iS, iP]) { k.castShadow = k.receiveShadow = true; k.frustumCulled = false; scene.add(k); } stakeMat = mS;
}

// ---------- nước ----------
const nrm = (() => {
  const n = 512, waves = [];
  for (let i = 0; i < 70; i++) { const f = Math.round(Math.pow(R(), 1.6) * 34) + 2, a = rr(0, 6.283); waves.push([Math.round(Math.cos(a) * f), Math.round(Math.sin(a) * f), rr(0, 6.283), 1 / Math.pow(f, 1.05)]); }
  const d = new Uint8Array(n * n * 4), S = Array.from({ length: n }, (_, i) => Math.cos(i / n * 6.283185));
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
    let dx = 0, dy = 0;
    for (const [a, b, p, w] of waves) { const c = S[(((a * x + b * y + Math.round(p / 6.283 * n)) % n) + n) % n] * w; dx += c * a; dy += c * b; }
    const s = .115, l = Math.hypot(dx * s, dy * s, 1), k = (y * n + x) * 4; d[k] = (-dx * s / l * .5 + .5) * 255; d[k + 1] = (-dy * s / l * .5 + .5) * 255; d[k + 2] = (1 / l * .5 + .5) * 255; d[k + 3] = 255;
  }
  const t = new THREE.DataTexture(d, n, n); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.magFilter = THREE.LinearFilter; t.minFilter = THREE.LinearMipmapLinearFilter; t.generateMipmaps = true; t.anisotropy = 16; t.needsUpdate = true; return t;
})();
const water = new Water(new THREE.PlaneGeometry(1600, 1600), { textureWidth: 1024, textureHeight: 1024, waterNormals: nrm, sunDirection: SUN, sunColor: '#ffb070', waterColor: '#2c3324', distortionScale: 2.6, fog: true });
water.material.uniforms.size.value = 5.5; water.rotation.x = -Math.PI / 2; scene.add(water);

// ---------- núi đá vôi, bờ bùn, lau sậy ----------
function noise(x, y) { return Math.sin(x * 1.7 + y * .6) * .5 + Math.sin(x * 3.9 - y * 2.3 + 1) * .27 + Math.sin(x * 8.3 + y * 5.1 + 2) * .14 + Math.sin(x * 17 - y * 13) * .07; }
const mRock = M({ color: '#ffffff', vertexColors: true, roughness: 1 });
function karst(x, z, r, h, s) {
  const g = new THREE.CylinderGeometry(r * .24, r, h, 72, 44, false), p = g.attributes.position, c = [];
  for (let i = 0; i < p.count; i++) { const y = p.getY(i) / h + .5, a = Math.atan2(p.getZ(i), p.getX(i)), k = 1 + .32 * noise(Math.cos(a) * 1.6 + s, Math.sin(a) * 1.6 + y * 2.2 + s) + .1 * noise(a * 5 + s, y * 9); const dome = Math.sqrt(Math.max(.02, 1 - Math.pow(y, 3.2)));
    const R0 = r * lerp(1, .72, y) * dome * k; p.setXYZ(i, Math.cos(a) * R0 * (Math.hypot(p.getX(i), p.getZ(i)) < 1e-3 ? 0 : 1), (y - .06) * h * (1 + .06 * (1 - y) * noise(a * 2 + s, s)), Math.sin(a) * R0); }
  g.computeVertexNormals(); const nn = g.attributes.normal;
  for (let i = 0; i < p.count; i++) { const v = smth(nn.getY(i) + .3 * noise(p.getX(i) * .3, p.getY(i) * .4)); c.push(lerp(.40, .13, v), lerp(.37, .19, v), lerp(.33, .09, v)); }
  g.setAttribute('color', new THREE.Float32BufferAttribute(c, 3)); const m = new THREE.Mesh(g, mRock); m.position.set(x, -4, z); scene.add(m);
}
function smth(x) { return clamp((x + .05) / .5); }
for (const [x, z, r, h] of [[-150, -210, 34, 62], [-112, -250, 30, 88], [-205, -180, 42, 74], [-60, -330, 38, 70], [70, -330, 44, 92], [118, -240, 32, 66], [160, -200, 38, 96], [215, -170, 44, 70], [20, -390, 50, 64], [-260, -90, 44, 86], [250, -60, 40, 78], [-240, 60, 46, 90], [230, 80, 42, 84], [-150, 230, 44, 80], [-60, 300, 46, 70], [60, 310, 40, 96], [150, 240, 44, 74]]) karst(x, z, r, h, rr(0, 40));
const mMud = M({ color: '#54422f', roughness: .6 }), blades = [];
for (const s of [-1, 1]) {
  const g = new THREE.PlaneGeometry(90, 700, 60, 240); g.rotateX(-Math.PI / 2); const p = g.attributes.position;
  for (let i = 0; i < p.count; i++) { const d = p.getX(i) + 45, z = p.getZ(i), edge = 7 * noise(z * .02 + s * 3, s); p.setXYZ(i, s * (72 + d + edge), -8 + 9.6 * sm(0, 26, d) + 2 * sm(26, 90, d) + .5 * noise(d * .25, z * .2), z); }
  if (s < 0) { const ix = g.index.array; for (let i = 0; i < ix.length; i += 3) [ix[i], ix[i + 1]] = [ix[i + 1], ix[i]]; }
  g.computeVertexNormals(); const m = new THREE.Mesh(g, mMud); m.receiveShadow = true; scene.add(m);
  for (let i = 0; i < 9000; i++) { const z = rr(-260, 260), d = 17 + 34 * Math.pow(R(), 1.5); blades.push([s * (72 + d + 7 * noise(z * .02 + s * 3, s)), -.6 + 1.6 * sm(17, 26, d), z]); }
}
{ const g = new THREE.ConeGeometry(.11, 1, 3, 1); g.translate(0, .5, 0); const im = new THREE.InstancedMesh(g, M({ color: '#6b6a35', roughness: 1 }), blades.length), m = new THREE.Matrix4(), q = new THREE.Quaternion(), c = new THREE.Color();
  blades.forEach((b, i) => { q.setFromEuler(new THREE.Euler(rr(-.25, .25), rr(0, 6), rr(-.25, .25))); const w = rr(.8, 2.2); m.compose(new THREE.Vector3(...b), q, new THREE.Vector3(w, rr(1.6, 4.2), w)); im.setMatrixAt(i, m); im.setColorAt(i, c.setHSL(rr(.12, .22), .35, rr(.3, .6))); }); im.frustumCulled = false; scene.add(im); }

// ---------- sương, tia nước, mảnh gỗ ----------
const puffT = tex(128, 128, (g) => { const r = g.createRadialGradient(64, 64, 0, 64, 64, 64); r.addColorStop(0, 'rgba(255,255,255,1)'); r.addColorStop(.4, 'rgba(255,255,255,.45)'); r.addColorStop(1, 'rgba(255,255,255,0)'); g.fillStyle = r; g.fillRect(0, 0, 128, 128); });
const mist = Array.from({ length: 26 }, () => { const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: puffT, color: '#f0c9a0', transparent: true, opacity: rr(.08, .2), depthWrite: false, fog: false })); s.scale.set(rr(90, 190), rr(9, 20), 1); s.position.set(rr(-190, 190), rr(2, 7), rr(-260, -95)); s.x0 = s.position.x; s.v = rr(-1.2, 1.2); scene.add(s); return s; });
const mDrop = new THREE.SpriteMaterial({ map: puffT, color: '#e8d6bd', transparent: true, opacity: .5, depthWrite: false });
const mMist = new THREE.SpriteMaterial({ map: puffT, color: '#e8d6bd', transparent: true, opacity: .13, depthWrite: false });
const parts = [];
for (const b of [0, 1, 2]) {                  // ba thuyền đầu va cọc; d = trễ so với lúc va
  for (let i = 0; i < 420; i++) { const s = new THREE.Sprite(i < 40 ? mMist : mDrop); const a = rr(0, 6.283), v = rr(1, 6); parts.push({ o: s, b, d: rr(0, .28), v: [Math.cos(a) * v, rr(3, 11.5), Math.sin(a) * v - 2], s: i < 40 ? rr(.9, 2.2) : rr(.05, .26), life: rr(.7, 1.6), mist: i < 40, g: 10.5 }); scene.add(s); }
  for (let i = 0; i < 26; i++) { const o = new THREE.Mesh(box(rr(.08, .22), rr(.04, .09), rr(.5, 1.9)), i % 3 ? mHull : mWood); o.castShadow = true; const a = rr(0, 6.283), v = rr(1, 6); parts.push({ o, b, d: rr(0, .15), v: [Math.cos(a) * v, rr(3.5, 9.5), Math.sin(a) * v - 1.5], w: [rr(-7, 7), rr(-7, 7), rr(-7, 7)], life: 99, g: 10.5 }); scene.add(o); }
}

// ---------- đạo diễn: mọi thứ chỉ phụ thuộc thời gian ----------
const A = [[-7, -62, 0], [15, -84, .02], [-27, -98, -.03], [34, -122, .03], [-4, -138, 0], [-48, -146, -.02]];     // tiến vào: x, z đầu, hướng
const D = [[0, 25, .05], [-16.5, 31, -.05], [17, 36, .06], [-33, 60, 0], [33, 62, 0], [4, 66, 0]];                 // chạy ngược ra biển
const STOP = 18.2, P = new THREE.Vector3(), T = new THREE.Vector3();
const SHOTS = {
    'doan-thuyen': { water: () => .75, warp: 1.5, fill: .9, light: .95, at: -35,
      boat: (i, l, dur) => ({ x: A[i][0], z: A[i][1] + Math.min(5.6, 30 / dur) * l, ry: A[i][2] }),
      cam: k => { P.set(lerp(13, 6.5, k), lerp(3.4, 2.1, sm(0, 1, k)), lerp(8, 1.5, k)); T.set(lerp(-7, -4, k), lerp(6.5, 5.2, k), -60); return 36; } },
    'trieu-rut': { water: k => lerp(.55, -3.5, sm(.02, .9, k)), warp: .8, fill: 2.6, light: 1.05, at: 6, boat: null,
      cam: k => { P.set(lerp(-9, -1.5, k), lerp(1.7, -.7, sm(0, .85, k)), lerp(17, 14.2, k)); T.set(lerp(-5, -3.5, k), lerp(-1.3, -1.2, k), -8); return 40; } },
    'va-coc': { water: () => -3.6, warp: 1.5, fill: .9, light: .82, at: 6,
      boat: (i, l, dur, hits) => { const v = 7.2, h = hits[i]; return { x: D[i][0], ry: Math.PI + D[i][2], hit: h, z: h === undefined ? D[i][1] - Math.min(3.2, 18 / dur) * l : l < h ? STOP + v * (h - l) : STOP - 1.7 * (1 - Math.exp(-(l - h) * 4)) }; },
      cam: k => { P.set(lerp(-25, -31, k), lerp(1.2, 6.5, sm(0, 1, k)), lerp(-9, -15, k)); T.set(lerp(-2, 0, k), lerp(1.8, .6, k), lerp(18, 15, k)); return 38; } },
  };
// Đặt toàn cảnh cho cú máy `name`, giây thứ l trên tổng dur; t = giờ của phim (cho sóng, cờ). Trả về độ phơi sáng.
function pose(name, l, dur, t, hits) {
  const S = SHOTS[name], q = clamp(l / dur), lv = S.water(q);
  water.position.y = lv; water.material.uniforms.time.value = t * .55; water.material.uniforms.distortionScale.value = S.warp;
  if (stakeMat.sh) stakeMat.sh.uniforms.uL.value = lv;
  boats.forEach((b, i) => {
    b.visible = !!S.boat; if (!S.boat) return;
    let { x, z, ry, hit = 1e9 } = S.boat(i, l, dur, hits), roll = .025 * Math.sin(t * 1.25 + i * 1.9), pitch = .02 * Math.sin(t * 1.05 + i * 2.7), y = lv + .1 * Math.sin(t * 1.3 + i);
    const k = l - hit;
    if (k > 0) { const e = 1 - Math.exp(-k * 2.6), s = i % 2 ? -1 : 1, j = Math.exp(-k * 3.5) * Math.sin(k * 26); roll = roll * .2 + s * (.27 * e + .05 * j); pitch = -.13 * e + .035 * j; y = lv + .75 * e - .28 * sm(.7, 3, k); ry += s * .13 * e; }
    b.position.set(x, y, z); b.rotation.set(pitch, ry, roll, 'YXZ');
    for (const f of b.flags) { const p = f.geometry.attributes.position; for (let n = 0; n < p.count; n++) { const u = f.base[n * 3] / f.fw; p.setXYZ(n, f.base[n * 3], f.base[n * 3 + 1] - .25 * u * u, .3 * u * Math.sin(u * 7 - t * 8 + i)); } p.needsUpdate = true; f.geometry.computeVertexNormals(); }
    const ph = t * 3.1 + i * .8, still = k > 0 ? Math.exp(-k * 5) : 1;
    for (const o of b.oars) { o.rotation.y = .4 * Math.sin(ph) * still; o.rotation.z = o.side * (-.34 + .16 * Math.cos(ph) * still); }
    for (const m of b.men) { const j = k > 0 ? Math.exp(-k * 1.6) : 0; m.rotation.set(.04 * Math.sin(t * 2 + m.ph) + (k > 0 ? .28 * j + .06 * Math.sin(t * 7 + m.ph) : 0), m.ry, -roll * .7 + .03 * Math.sin(t * 1.7 + m.ph)); }
  });
  for (const p of parts) {
    const k = l - hits[p.b] - p.d; p.o.visible = name === 'va-coc' && k > 0 && k < p.life; if (!p.o.visible) continue;
    const [bx] = D[p.b], bz = STOP - 10.2; let y = lv + .9 + p.v[1] * k - p.g * k * k / 2, kk = k;
    if (p.w && y < lv + .05) { kk = (p.v[1] + Math.sqrt(p.v[1] ** 2 + 2 * p.g * .85)) / p.g; y = lv + .05 + .05 * Math.sin(t * 2 + p.v[0]); p.o.rotation.set(.1 * Math.sin(t * 1.5 + p.w[0]), p.w[1] + .1 * (k - kk), 0); }
    else if (p.w) p.o.rotation.set(p.w[0] * k, p.w[1] * k, p.w[2] * k); else { const s = p.s * (1 + 1.6 * k) * (1 - sm(p.life * .5, p.life, k)); p.o.scale.set(s, p.mist ? s : s * (1 + Math.abs(p.v[1] - p.g * k) * .22), 1); if (y < lv) p.o.visible = false; }
    p.o.position.set(bx + p.v[0] * kk + Math.sign(p.v[0]) * .8, y, bz + p.v[2] * kk);
  }
  mist.forEach(s => { s.position.x = s.x0 + s.v * t; });
  fill.intensity = S.fill; cam.fov = S.cam(q);
  for (const h of hits) { const k = l - h; if (k > 0) { const a = Math.exp(-k * 5) * .16; P.y += a * Math.sin(k * 41); P.x += a * Math.sin(k * 33 + 1); } }   // rung máy khi va
  cam.position.copy(P); cam.lookAt(T); cam.updateProjectionMatrix(); sky.position.copy(P);
  sun.target.position.set(0, 0, S.at); sun.position.copy(SUN).multiplyScalar(130).add(sun.target.position);
  return S.light;
}
return { scene, cam, shots: SHOTS, pose };
}
