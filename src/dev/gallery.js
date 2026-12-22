import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { getTemplate } from '../gfx/characters.js';
import { instantiate, UBER_SHARED } from '../gfx/rig.js';
import { loadCharacter } from '../gfx/models.js';
import { poseDance, zeroPose } from '../gfx/anim.js';

// 开发用角色画廊：?ids=normal,white&zoom=1.4&yaw=0.3&t=2.5&lod=1&run=1
const q = new URLSearchParams(location.search);
const ids = (q.get('ids') || 'normal,purple,white,green,hairy,flying,drought').split(',');
const yaw = parseFloat(q.get('yaw') || '0');
const zoom = parseFloat(q.get('zoom') || '1');
const KIND = { normal: 'jiangshi', purple: 'jiangshi', white: 'jiangshi', green: 'jiangshi', hairy: 'jiangshi', flying: 'jiangshi', drought: 'jiangshi' };
const r = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
r.setSize(innerWidth, innerHeight);
r.toneMapping = THREE.ACESFilmicToneMapping;
r.shadowMap.enabled = true;
document.body.style.margin = 0;
document.body.appendChild(r.domElement);
const scene = new THREE.Scene();
scene.background = new THREE.Color(0x3a3e44);
scene.environment = new THREE.PMREMGenerator(r).fromScene(new RoomEnvironment(), 0.04).texture;
scene.environmentIntensity = 0.55;
const d = new THREE.DirectionalLight(0xfff0dd, 2.6); d.position.set(3, 6, 5); d.castShadow = true;
d.shadow.normalBias = 0.02; d.shadow.mapSize.set(2048, 2048);
scene.add(d);
const gnd = new THREE.Mesh(new THREE.PlaneGeometry(40, 40), new THREE.MeshStandardMaterial({ color: 0x35383c }));
gnd.rotation.x = -Math.PI / 2; gnd.receiveShadow = true; scene.add(gnd);
const gap = parseFloat(q.get('gap') || '1.15');
const insts = [];
for (let i = 0; i < ids.length; i++) {
  const id = ids[i];
  try { await loadCharacter(id); } catch (e) { console.warn('程序化回退', id, e.message); }
  const inst = instantiate(getTemplate(id));
  inst.root.position.x = (i - (ids.length - 1) / 2) * gap;
  inst.root.rotation.y = yaw;
  if (q.get('lod')) inst.setLod?.(true);
  scene.add(inst.root);
  insts.push([inst, KIND[id] || id]);
}
const w = ids.length * gap;
const cam = new THREE.PerspectiveCamera(30, innerWidth / innerHeight, 0.05, 100);
const dist = Math.max(4.2, w * 1.25) / zoom;
const ty = parseFloat(q.get('ty') || (zoom > 1 ? '1.35' : '1.0'));
cam.position.set(parseFloat(q.get('cx') || '0'), ty + 0.1, dist);
cam.lookAt(parseFloat(q.get('cx') || '0'), ty, 0);
window.draw = (t) => {
  UBER_SHARED.uTime.value = t;
  UBER_SHARED.uRimStrength.value = 0.2;
  for (const [inst, k] of insts) { zeroPose(inst.bones); inst.root.position.y = q.get('bind') ? 0 : poseDance(k, inst.bones, t, 0); }
  r.render(scene, cam);
};
draw(parseFloat(q.get('t') || '1'));
if (q.get('run')) r.setAnimationLoop((t) => draw(t / 1000));
window.done = true;
