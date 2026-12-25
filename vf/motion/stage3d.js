// Sân khấu 3D dùng chung cho mọi cảnh scene3d: một renderer, mỗi world dựng một lần, vẽ khung theo thời gian t.
import * as THREE from 'three';
import { Water } from 'three/addons/objects/Water.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';

const W = 1920, H = 1080, worlds = {};
let renderer, last = '';

export async function boot(names) {
  renderer = new THREE.WebGLRenderer({ preserveDrawingBuffer: true, powerPreference: 'high-performance' });
  renderer.setSize(W, H); renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  const samples = Math.min(8, renderer.capabilities.maxSamples);
  for (const name of names) {
    const make = (await import(`./worlds/${name}.js`)).default, w = make({ THREE, Water, aspect: W / H });
    w.comp = new EffectComposer(renderer, new THREE.WebGLRenderTarget(W, H, { type: THREE.HalfFloatType, samples }));
    w.comp.addPass(new RenderPass(w.scene, w.cam)); w.comp.addPass(new UnrealBloomPass(new THREE.Vector2(W / 2, H / 2), .28, .7, .92)); w.comp.addPass(new OutputPass());
    worlds[name] = w;
    for (const s of Object.keys(w.shots)) draw(name, { shot: s, t0: 0, t1: 5, hits: [1, 2, 3] }, 2.5);   // biên dịch shader trước khi quay
  }
}
function draw(name, s, t) {
  const w = worlds[name];
  renderer.toneMappingExposure = w.pose(s.shot, t - s.t0, s.t1 - s.t0, t, s.hits || []);
  w.comp.render();
}
// Vẽ cú máy đang chạy ở thời điểm t vào canvas 2D của cảnh
export function paint(name, shots, t, ctx) {
  const s = shots.find(x => t < x.t1) || shots[shots.length - 1], key = `${name}|${s.shot}|${s.t0}|${t}`;
  if (key !== last) { draw(name, s, t); last = key; }
  ctx.drawImage(renderer.domElement, 0, 0);
}
