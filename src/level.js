import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';
import { softDotTexture, flameTexture, canvasTexture } from './gfx/textures.js';
import { LightProbes, patchProbe } from './gfx/probes.js';

// =====================================================================
//  义庄关卡（tools/blender/level.py 产出）
//  · UV0 世界尺度平铺 PBR 贴图；UV1 光照贴图（灯笼直接光 + 全局光照）与天光 AO
//  · 灯笼不再占用实时点光源：静态物体读光照贴图，怪物与枪械读光探针
//  · 碰撞盒 / 灯位 / 出生点来自 level.json
// =====================================================================

const BASE = import.meta.env.BASE_URL;
const TEXD = BASE + 'textures/';

// 材质表：t 贴图名，c 颜色倍率，n 法线强度，r 粗糙度倍率，m 金属度
const DEF = {
  paving: { t: 'paving', n: 1.0, wet: true }, dirt: { t: 'dirt', n: 1.0 }, brick: { t: 'brick', n: 1.1 }, plaster: { t: 'plaster', n: 0.9, c: 0xd8d2c4 },
  wood: { t: 'wood', n: 1.0 }, darkwood: { t: 'darkwood', n: 1.0, c: 0xf0e4d8 }, lacquer: { t: 'lacquer', n: 0.9 }, stone: { t: 'stone', n: 1.1 },
  tile: { t: 'tile', n: 0.8, vc: true, nolm: true, ds: true }, bark: { t: 'bark', n: 1.2, vc: true, nolm: true },
  cloth: { t: 'cloth', n: 0.8, ds: true }, redcloth: { t: 'cloth', n: 0.8, c: 0xa81a12, ds: true },
  coffin: { t: 'darkwood', n: 0.7, c: 0xb05038, r: 1.15 }, glaze: { c: 0x4a2c1a, r: 0.22 }, hemp: { t: 'cloth', c: 0xb09058 }, ash: { c: 0x8a8278, r: 1 },
  iron: { c: 0x3a3836, r: 0.55, m: 0.9 }, bronze: { t: 'stone', c: 0xa88848, n: 0.7, r: 0.55, m: 0.85 }, gold: { c: 0xc89a48, r: 0.42, m: 0.9 },
  black: { c: 0x020203, r: 1 }, water: { c: 0x05070a, r: 0.04 }, incense: { c: 0x6a4a28, r: 1 }, candleoff: { c: 0xb8a888, r: 0.6 },
  ember: { e: 0xff5a18, ei: 6 }, candle: { c: 0xf0dcb0, e: 0xffa850, ei: 1.6 },
  lanternR: { c: 0x8a1408, e: 0xff3a12, ei: 2.3 }, lanternW: { c: 0xd8ccb0, e: 0xffb468, ei: 1.9 },
  paperlit: { c: 0xb09060, e: 0xff9a48, ei: 0.95, paper: true }, paperdark: { c: 0x8a8068, paper: true },
};

async function tex(name, srgb) {
  const t = await new THREE.TextureLoader().loadAsync(TEXD + name + '.webp');
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace;
  t.anisotropy = 12;
  t.flipY = false;
  return t;
}

const LAMP = 5.5;      // 灯火总增益（光照贴图与光探针共用）

export class Level {
  constructor(world) {
    this.world = world;
    this.tex = {};
    this.lmTint = { value: new THREE.Color(1, 1, 1) };
    this.probes = new LightProbes();
    this.gltf = null;
    this.data = null;
  }

  jobs() {
    const names = [...new Set(Object.values(DEF).map((d) => d.t).filter(Boolean))];
    const J = names.map((n) => async () => {
      const [c, nn, r] = await Promise.all([tex(n + '_c', true), tex(n + '_n', false), tex(n + '_r', false)]);
      this.tex[n] = { c, n: nn, r };
    });
    for (const n of ['fu1', 'pl_yizhuang', 'pl_luoxia', 'pl_l1', 'pl_l2']) J.push(async () => { this.tex[n] = await tex(n, true); this.tex[n].wrapS = this.tex[n].wrapT = THREE.ClampToEdgeWrapping; });
    J.push(async () => {
      const draco = new DRACOLoader().setDecoderPath(BASE + 'draco/');
      const L = new GLTFLoader().setDRACOLoader(draco);
      this.gltf = await L.loadAsync(BASE + 'models/level.glb');
      draco.dispose();
    });
    J.push(async () => { this.data = await (await fetch(BASE + 'models/level.json')).json(); });
    J.push(async () => {
      const one = async (n, s) => { const t = await new THREE.TextureLoader().loadAsync(BASE + 'models/' + n); t.flipY = false; t.channel = 1; t.colorSpace = s ? THREE.SRGBColorSpace : THREE.NoColorSpace; t.generateMipmaps = true; t.anisotropy = 4; return t; };
      this.lm = await one('level_light.webp', true);
      this.ao = await one('level_ao.webp', false);
    });
    return J;
  }

  _material(name) {
    const d = DEF[name] || {};
    const T = d.t && this.tex[d.t];
    const m = new THREE.MeshStandardMaterial({ name, color: d.c ?? 0xffffff, roughness: d.r ?? 1, metalness: d.m ?? 0 });
    if (T) { m.map = T.c; m.normalMap = T.n; m.roughnessMap = T.r; m.normalScale.setScalar(d.n ?? 1); }
    if (d.m && T) m.map = null;
    if (d.e) { m.emissive.set(d.e); m.emissiveIntensity = d.ei; }
    if (d.ds) m.side = THREE.DoubleSide;
    if (d.vc) m.vertexColors = true;
    if (name === 'fu1' || name.startsWith('pl_')) { m.map = this.tex[name]; m.roughness = name === 'fu1' ? 0.9 : 0.55; if (name === 'fu1') m.side = THREE.DoubleSide; }
    if (name === 'stele' || name === 'tablet') { m.map = inscription(name); m.map.flipY = false; m.map.needsUpdate = true; }
    if (name === 'stele') { m.transparent = true; m.polygonOffset = true; m.polygonOffsetFactor = -2; m.polygonOffsetUnits = -2; m.depthWrite = false; }
    if (d.paper) { m.map = paperTexture(); m.emissiveMap = m.map; }
    if (!d.nolm && this.lm) {
      m.lightMap = this.lm; m.lightMapIntensity = Math.PI * (this.data.lmScale || 1) * LAMP;
      m.aoMap = this.ao; m.aoMapIntensity = 1;
    }
    this._patch(m, d);
    return m;
  }

  _patch(m, d) {
    const wetU = this.world.wetU, tint = this.lmTint;
    m.onBeforeCompile = (sh) => {
      sh.uniforms.uLmTint = tint;
      let f = sh.fragmentShader.replace('#include <common>', '#include <common>\nuniform vec3 uLmTint;');
      f = f.replace('#include <lights_fragment_maps>', THREE.ShaderChunk.lights_fragment_maps.replace('lightMapTexel.rgb * lightMapIntensity', 'lightMapTexel.rgb * lightMapIntensity * uLmTint'));
      if (d.wet) {
        sh.uniforms.uWet = wetU;
        sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vGW;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvGW = (modelMatrix * vec4(transformed, 1.0)).xyz;');
        f = f.replace('#include <common>', `#include <common>
varying vec3 vGW; uniform float uWet; float gnW = 0.0;
float gnHash(vec2 p){ return fract(sin(dot(p, vec2(41.3, 289.1))) * 45758.5453); }
float gnNoise(vec2 p){ vec2 i = floor(p), f = fract(p); vec2 u = f*f*(3.0-2.0*f);
  return mix(mix(gnHash(i), gnHash(i+vec2(1,0)), u.x), mix(gnHash(i+vec2(0,1)), gnHash(i+vec2(1,1)), u.x), u.y); }`)
          // 大尺度色差：打散平铺重复感
          .replace('#include <map_fragment>', `#include <map_fragment>
diffuseColor.rgb *= 0.80 + 0.34 * gnNoise(vGW.xz * 0.23 + 3.0) + 0.14 * (gnNoise(vGW.xz * 0.9) - 0.5);`)
          .replace('#include <roughnessmap_fragment>', `#include <roughnessmap_fragment>
float gnP = gnNoise(vGW.xz * 0.19) * 0.55 + gnNoise(vGW.xz * 0.55 + 7.0) * 0.30 + gnNoise(vGW.xz * 2.1) * 0.15;
// 积水先填满石缝和低洼（借 AO 通道判断高低）
float gnLow = 1.0 - texture2D(roughnessMap, vRoughnessMapUv).r;
gnW = smoothstep(0.66 - uWet * 0.22, 0.74 - uWet * 0.22, gnP + gnLow * 0.18);
float gnDamp = clamp(uWet * 1.3, 0.0, 1.0);
roughnessFactor = mix(roughnessFactor, roughnessFactor * 0.55, gnDamp);
roughnessFactor = mix(roughnessFactor, 0.06, gnW);
diffuseColor.rgb *= (1.0 - 0.30 * gnDamp) * (1.0 - 0.55 * gnW);`)
          .replace('#include <normal_fragment_maps>', `#include <normal_fragment_maps>
normal = normalize(mix(normal, nonPerturbedNormal, gnW * 0.96));`)
          // 积水里的灯影别烧成一团死白
          .replace('#include <lights_fragment_end>', `#include <lights_fragment_end>
reflectedLight.directSpecular = 1.3 * (1.0 - exp(-reflectedLight.directSpecular / 1.3));`);
      }
      sh.fragmentShader = f;
    };
    m.customProgramCacheKey = () => 'level-v1' + (d.wet ? 'w' : '');
  }

  build() {
    const W = this.world, scene = W.scene;
    const D = this.data;
    const root = this.gltf.scene;
    root.updateMatrixWorld(true);
    const cache = {};
    const meshes = [];
    root.traverse((o) => { if (o.isMesh) meshes.push(o); });
    for (const o of meshes) {
      const name = o.material.name.replace(/^M_/, '').replace(/\.\d+$/, '');
      const mat = cache[name] ||= this._material(name);
      const mesh = new THREE.Mesh(o.geometry, mat);
      mesh.matrix.copy(o.matrixWorld);
      mesh.matrixAutoUpdate = false;
      mesh.name = 'lv_' + name;
      mesh.castShadow = !['ember', 'fu1', 'stele', 'tablet', 'water', 'paving', 'dirt', 'incense', 'hemp', 'lanternR', 'lanternW'].includes(name) && !name.startsWith('pl_');
      mesh.receiveShadow = true;
      scene.add(mesh);
    }
    this.mats = cache;
    const v = (a) => new THREE.Vector3(a[0], a[1], a[2]);
    for (const b of D.boxes) {
      const box = new THREE.Box3(v(b.a), v(b.b));
      if (b.cam) W.camBoxes.push(box); else W.obstacles.push(box);
    }
    W.spawnPoints = D.spawns.map(v);
    this.probes.set(D.lights);
    this.probes.gain = LAMP * 1.15;
    this._glows(D.lights);
    this.gltf = null;
  }

  // 灯火：火苗精灵 + 光晕
  _glows(L) {
    const flame = flameTexture(), dot = softDotTexture();
    this.flames = [];
    this.halos = [];
    const scene = this.world.scene;
    for (const l of L) {
      const p = new THREE.Vector3(...l.p);
      if (l.k === 'stone' || l.k === 'candle') {
        const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: flame, color: new THREE.Color(2.2, 1.5, 0.8), blending: THREE.AdditiveBlending, depthWrite: false, transparent: true }));
        const h = l.k === 'stone' ? 0.20 : 0.085;
        s.scale.set(h * 0.55, h, 1); s.position.copy(p).y += l.k === 'stone' ? 0.02 : 0;
        s.userData = { h, y: s.position.y, q: Math.random() * 9 };
        scene.add(s); this.flames.push(s);
      }
      if (l.k !== 'inner' && l.k !== 'candle') {
        const g = new THREE.Sprite(new THREE.SpriteMaterial({ map: dot, blending: THREE.AdditiveBlending, depthWrite: false, transparent: true, opacity: 0.07, fog: false }));
        g.material.color.setRGB(...l.c);
        g.scale.setScalar(l.k === 'stone' ? 2.2 : 3.0); g.position.copy(p);
        g.userData = { base: l.c, q: Math.random() * 9 };
        scene.add(g); this.halos.push(g);
      }
    }
  }

  setAmbience(a) {
    // 章节灯色：第三、四章灯火转为血红 / 幽紫
    this.tint = new THREE.Color(a.lampTint ?? 0xffffff).multiplyScalar(a.lampK ?? 1);
    this.probes.tint.copy(this.tint);
    for (const h of this.halos || []) h.material.color.setRGB(...h.userData.base).multiply(this.tint);
  }

  update(dt, t) {
    if (!this.flames) return;
    const f = 1 + Math.sin(t * 7.3) * 0.018 + Math.sin(t * 17.1) * 0.014 + Math.sin(t * 2.1) * 0.02;
    this.lmTint.value.copy(this.tint || _w).multiplyScalar(f);
    for (const s of this.flames) {
      const k = 1 + Math.sin(t * 13 + s.userData.q) * 0.12 + Math.sin(t * 29 + s.userData.q * 3) * 0.07;
      s.scale.y = s.userData.h * k; s.position.y = s.userData.y + s.userData.h * 0.32 * k;
    }
    for (const h of this.halos) h.material.opacity = 0.065 + Math.sin(t * 6 + h.userData.q) * 0.006;
  }
}
const _w = new THREE.Color(1, 1, 1);

// 碑文与牌位
function inscription(kind) {
  const stele = kind === 'stele';
  return canvasTexture(256, stele ? 512 : 640, (g, w, h) => {
    if (stele) { g.clearRect(0, 0, w, h); g.fillStyle = 'rgba(22,20,18,.86)'; } else { g.fillStyle = '#3a0e08'; g.fillRect(0, 0, w, h); g.strokeStyle = '#c09040'; g.lineWidth = 10; g.strokeRect(12, 12, w - 24, h - 24); g.fillStyle = '#d8ac58'; }
    g.textAlign = 'center'; g.textBaseline = 'middle';
    const col = (s, x, sz, y0, y1) => { g.font = `bold ${sz}px "KaiTi","STKaiti","SimSun",serif`; [...s].forEach((c, i) => g.fillText(c, x, y0 + (y1 - y0) * (i + 0.5) / s.length)); };
    if (stele) { col('故顯考陳公之墓', w / 2, 62, 20, h - 20); col('光緒廿六年', w * 0.86, 26, 40, 260); col('孝男立', w * 0.14, 26, 300, 470); }
    else col('先靈之神位', w / 2, 104, 40, h - 40);
  });
}

let _paper = null;
function paperTexture() {
  return _paper ||= canvasTexture(256, 256, (g, w, h) => {
    g.fillStyle = '#e8d8b0'; g.fillRect(0, 0, w, h);
    for (let i = 0; i < 1600; i++) { g.strokeStyle = `rgba(${120 + Math.random() * 60},${96 + Math.random() * 40},60,${Math.random() * 0.16})`; g.beginPath(); const x = Math.random() * w, y = Math.random() * h, a = Math.random() * 6; g.moveTo(x, y); g.lineTo(x + Math.cos(a) * 14, y + Math.sin(a) * 14); g.stroke(); }
    const gr = g.createRadialGradient(w / 2, h * 0.6, 10, w / 2, h * 0.6, w * 0.75);
    gr.addColorStop(0, 'rgba(255,240,200,.35)'); gr.addColorStop(1, 'rgba(70,40,14,.55)');
    g.fillStyle = gr; g.fillRect(0, 0, w, h);
    for (let i = 0; i < 5; i++) { g.fillStyle = 'rgba(50,30,12,.35)'; g.beginPath(); g.arc(Math.random() * w, Math.random() * h, 6 + Math.random() * 20, 0, 7); g.fill(); }
  });
}

void patchProbe;
