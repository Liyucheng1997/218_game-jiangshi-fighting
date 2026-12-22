import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { loadModel } from '../gfx/models.js';
import { WeaponSystem, WEAPON_ORDER, VM_LAYER } from '../weapons.js';

// 开发用：第一人称枪械预览。window.pose({w, ads, reload, melee, cast, swing}) 出一帧
const r = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
r.setSize(innerWidth, innerHeight); r.toneMapping = THREE.ACESFilmicToneMapping; r.autoClear = false;
document.body.appendChild(r.domElement);
const scene = new THREE.Scene();
scene.background = new THREE.Color(0x4a5058);
scene.environment = new THREE.PMREMGenerator(r).fromScene(new RoomEnvironment(), 0.04).texture;
scene.environmentIntensity = 0.6;
const d = new THREE.DirectionalLight(0xfff0dd, 2.5); d.position.set(-2, 4, 2); d.layers.enable(VM_LAYER); scene.add(d);
const cam = new THREE.PerspectiveCamera(68, innerWidth / innerHeight, 0.05, 100);
scene.add(cam);
await Promise.all([...WEAPON_ORDER.map((w) => loadModel('gun_' + w)), ...['R_grip', 'L_fore', 'L_vert', 'L_cast', 'L_pinch'].map((h) => loadModel('hand_' + h))]);
const fx = new Proxy({}, { get: () => () => {} });
const W = new WeaponSystem(cam, scene, fx, () => {}, () => {});
W.build();
window.W = W;
const P = { look: { dx: 0, dy: 0 }, gait: 0, stepPhase: 0, strafe: 0, velocity: new THREE.Vector3(), onGround: true, landKick: 0, dashT: 0, sideInput: 0, kick() {} };
function draw() {
  r.clear(); r.render(scene, cam);
  const bg = scene.background; scene.background = null;
  r.clearDepth(); r.render(scene, W.syncCamera()); scene.background = bg;
}
window.pose = (o = {}) => {
  W.owned = WEAPON_ORDER.slice();
  W.current = o.w || 'mauser'; W._show();
  for (const vm of Object.values(W.viewmodels)) W._resetParts(vm);
  W.draw = 0; W.adsRaw = W.ads = o.ads || 0; W.aimHeld = !!o.ads;
  W.reloadK = o.reload ?? -1; W.meleeT = o.melee ?? -1; W.castT = o.cast ?? -1; W.castKind = o.kind || 'throw';
  W.swingT = o.swing ?? -1; W.slash = o.slash || 0; W.boltT = o.bolt ?? -1;
  for (let i = 0; i < 60; i++) W._animate(0.016, W.def(), P);
  if (o.bolt !== undefined) { W.boltT = o.bolt; W._animate(0.0001, W.def(), P); }
  draw();
};
window.grid = (list) => {
  const w = innerWidth, h = innerHeight, n = Math.ceil(Math.sqrt(list.length)), m = Math.ceil(list.length / n);
  const cv = document.createElement('canvas'); cv.width = w; cv.height = h; const g = cv.getContext('2d');
  list.forEach((o, i) => { pose(o); g.drawImage(r.domElement, (i % n) * w / n, Math.floor(i / n) * h / m, w / n, h / m); g.fillStyle = '#ff0'; g.font = '13px sans-serif'; g.fillText(JSON.stringify(o), (i % n) * w / n + 6, Math.floor(i / n) * h / m + 16); });
  r.domElement.style.display = 'none'; document.querySelector('#g')?.remove(); cv.id = 'g'; document.body.appendChild(cv);
};
grid(WEAPON_ORDER.map((w) => ({ w })));
window.done = true;
