import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';

// =====================================================================
//  Blender 烘焙模型的加载与缓存（源文件见 tools/blender/）
//  · char_*.glb  蒙皮角色 → 转成 rig.js 的模板格式，沿用全部程序动画
//  · gun_*.glb / hand_*.glb  第一人称枪械与双手（部件是独立节点）
//  · kit.glb  场景件
// =====================================================================

const BASE = import.meta.env.BASE_URL + 'models/';
const loader = new GLTFLoader().setDRACOLoader(new DRACOLoader().setDecoderPath(import.meta.env.BASE_URL + 'draco/'));
const files = new Map();      // name -> gltf
const chars = new Map();      // name -> template

export const BONE_ORDER = ['hips', 'spine', 'chest', 'neck', 'head',
  'arm_L', 'fore_L', 'hand_L', 'thigh_L', 'shin_L', 'foot_L', 'arm_R', 'fore_R', 'hand_R', 'thigh_R', 'shin_R', 'foot_R'];
const PARENT = { hips: null, spine: 'hips', chest: 'spine', neck: 'chest', head: 'neck' };
for (const s of ['L', 'R']) Object.assign(PARENT, { ['arm_' + s]: 'chest', ['fore_' + s]: 'arm_' + s, ['hand_' + s]: 'fore_' + s, ['thigh_' + s]: 'hips', ['shin_' + s]: 'thigh_' + s, ['foot_' + s]: 'shin_' + s });

export async function loadModel(name) {
  if (files.has(name)) return files.get(name);
  const g = await loader.loadAsync(BASE + name + '.glb');
  g.scene.traverse((o) => {
    if (!o.isMesh) return;
    for (const k of ['map', 'normalMap', 'roughnessMap', 'emissiveMap', 'aoMap']) {
      const t = o.material[k];
      if (t) t.anisotropy = 8;
    }
  });
  files.set(name, g);
  return g;
}

export const getModel = (name) => files.get(name)?.scene;
export const hasModel = (name) => files.has(name);

// ---------------------------------------------------------------- 角色
export async function loadCharacter(id) {
  const g = await loadModel('char_' + id);
  const meshes = [];
  g.scene.traverse((o) => { if (o.isSkinnedMesh) meshes.push(o); });
  meshes.sort((a, b) => b.geometry.index.count - a.geometry.index.count);
  const src = meshes[0];
  const sk = src.skeleton;
  const at = {};
  const m = new THREE.Matrix4();
  sk.bones.forEach((b, i) => { at[b.name] = new THREE.Vector3().setFromMatrixPosition(m.copy(sk.boneInverses[i]).invert()); });
  const bones = BONE_ORDER.map((n) => ({ name: n, parent: PARENT[n] ? BONE_ORDER.indexOf(PARENT[n]) : -1, pos: at[n].clone() }));
  const remap = sk.bones.map((b) => BONE_ORDER.indexOf(b.name));
  const geos = meshes.map((s) => {
    const q = s.geometry;
    const si = q.getAttribute('skinIndex');
    const out = new Uint8Array(si.count * 4);
    for (let i = 0; i < si.count; i++) for (let k = 0; k < 4; k++) out[i * 4 + k] = Math.max(0, remap[si.getComponent(i, k)]);
    q.setAttribute('skinIndex', new THREE.BufferAttribute(out, 4));
    const fl = q.getAttribute('_flex');
    q.setAttribute('flex', fl || new THREE.BufferAttribute(new Float32Array(si.count), 1));
    if (fl) q.deleteAttribute('_flex');
    q.computeBoundingBox();
    return q;
  });
  const mat = src.material;
  const h = geos[0].boundingBox.max.y;
  const t = {
    name: id, baked: true, bones,
    inverses: bones.map((b) => new THREE.Matrix4().makeTranslation(-b.pos.x, -b.pos.y, -b.pos.z)),
    geo: geos[0], lod: geos[1] || null, height: h,
    maps: { map: mat.map, normalMap: mat.normalMap, roughnessMap: mat.roughnessMap, metalnessMap: mat.metalnessMap, aoMap: mat.aoMap },
    glowMap: mat.emissiveMap || null,
  };
  chars.set(id, t);
  return t;
}

export const bakedCharacter = (id) => chars.get(id) || null;
