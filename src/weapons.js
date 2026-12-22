import * as THREE from 'three';
import { Audio } from './audio.js';
import { getModel } from './gfx/models.js';
import { makeProbeUniforms, patchProbe } from './gfx/probes.js';

// =====================================================================
//  武器：数值定义 + 第一人称视图模型
//  · 枪和手单独用一台窄视野相机渲染（VM_LAYER），不穿墙、不畸变
//  · 机瞄、呼吸、滞后摆动、弹簧后坐力、逐枪换弹动画、左手剑指施法
// =====================================================================

export const VM_LAYER = 1;
export const VM_FOV = 48;

export const WEAPON_ORDER = ['mauser', 'thompson', 'shotgun', 'hanyang', 'gatling', 'sword'];

// spread：腰射 / 机瞄散布（弧度）；bloom：每发扩散；kick：镜头后坐 [上, 左右随机, 左右偏置]；
// vm：视图模型冲量 [后退, 上抬, 仰, 偏, 滚]
export const WEAPON_DEFS = {
  mauser: {
    id: 'mauser', name: '驳壳枪', role: '精准 · 点射', auto: false, interval: 0.13, damage: 36, headMult: 2.5, mag: 10, reload: 1.35,
    spread: 0.010, adsSpread: 0.0012, bloom: 0.010, bloomMax: 0.035, range: 120, sound: 'pistol', shake: 0.10, knock: 0.20, flash: 0.9,
    kick: [0.020, 0.006, 0.001], vm: [0.030, 0.010, 0.16, 0.02, 0.05], adsTime: 0.14, zoom: 0.80, falloff: [28, 60, 0.6],
  },
  thompson: {
    id: 'thompson', name: '汤姆逊', role: '压制 · 连射', auto: true, interval: 0.082, damage: 20, headMult: 2.0, mag: 50, reload: 2.15,
    spread: 0.019, adsSpread: 0.006, bloom: 0.0035, bloomMax: 0.030, range: 110, sound: 'smg', shake: 0.07, knock: 0.10, flash: 1.0,
    kick: [0.0085, 0.0055, 0.0018], vm: [0.018, 0.004, 0.045, 0.012, 0.022], adsTime: 0.20, zoom: 0.80, falloff: [20, 45, 0.55],
  },
  shotgun: {
    id: 'shotgun', name: '双管猎枪', role: '贴身 · 轰杀', auto: false, interval: 0.24, damage: 17, pellets: 10, headMult: 1.5, mag: 2, reload: 1.35,
    spread: 0.062, adsSpread: 0.042, bloom: 0, bloomMax: 0, range: 42, sound: 'shotgun', shake: 0.42, knock: 1.15, flash: 2.1,
    kick: [0.062, 0.012, 0.004], vm: [0.085, 0.030, 0.34, 0.03, 0.08], adsTime: 0.18, zoom: 0.86, falloff: [9, 22, 0.35],
  },
  hanyang: {
    id: 'hanyang', name: '汉阳造', role: '狙杀 · 贯穿', auto: false, interval: 0.98, damage: 165, headMult: 2.6, mag: 5, reload: 1.9, pierce: 3,
    spread: 0.022, adsSpread: 0.0, bloom: 0, bloomMax: 0, range: 200, sound: 'rifle', shake: 0.34, knock: 0.9, flash: 1.7, bolt: true,
    kick: [0.048, 0.008, 0.003], vm: [0.070, 0.018, 0.22, 0.02, 0.05], adsTime: 0.24, zoom: 0.52,
  },
  gatling: {
    id: 'gatling', name: '手摇格林', role: '持续 · 扫荡', auto: true, interval: 0.05, damage: 15, headMult: 1.7, mag: 180, reload: 3.2,
    spread: 0.030, adsSpread: 0.018, bloom: 0.0012, bloomMax: 0.016, range: 110, sound: 'gatling', shake: 0.06, knock: 0.07, flash: 1.25,
    kick: [0.0034, 0.0042, 0], vm: [0.014, 0.004, 0.022, 0.010, 0.018], spinUp: 0.45, moveSlow: 0.70, adsTime: 0.28, zoom: 0.88, falloff: [24, 55, 0.6],
  },
  sword: {
    id: 'sword', name: '桃木剑', role: '近身 · 斩击', melee: true, auto: true, interval: 0.40, damage: 78, headMult: 1, mag: Infinity, reload: 0,
    spread: 0, adsSpread: 0, bloom: 0, bloomMax: 0, range: 3.2, arc: 1.7, sound: 'knife', shake: 0.08, knock: 1.0, flash: 0,
    kick: [0, 0, 0], vm: [0, 0, 0, 0, 0], adsTime: 0.12, zoom: 1,
  },
};

// 兵器改良：三重各有独门特性，而不是单纯加数值
export const WEAPON_PERKS = {
  mauser: ['弹容 +6，伤害 +20%', '快慢机：可全自动连射', '第三发必定暴击'],
  thompson: ['伤害 +20%，弹容 +20', '燃烧弹：命中有几率点燃', '每次爆头返还 2 发子弹'],
  shotgun: ['伤害 +20%，散布收紧', '独头龙息：弹丸点燃邪祟', '击杀后立即装填一发'],
  hanyang: ['伤害 +25%，拉栓更快', '贯穿 +3，穿透后伤害不减', '爆头引天雷，波及周遭'],
  gatling: ['伤害 +15%，弹容 +60', '预热加快，移动不再减速', '连射越久伤害越高（至 +60%）'],
  sword: ['伤害 +30%，剑势更远', '剑气：挥斩放出贯穿剑气', '剑斩回复 2 点生命'],
};

const HP = new THREE.Vector3(), Z = new THREE.Vector3(0, 0, 1);
const v3 = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z);
const clamp01 = (x) => Math.min(1, Math.max(0, x));
const seg = (t, a, b) => { const x = clamp01((t - a) / (b - a)); return x * x * (3 - 2 * x); };
const bump = (t, a, b, c, d) => seg(t, a, b) * (1 - seg(t, c, d));
const outBack = (x) => { x = clamp01(x); const c = 1.7; return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2; };

// 手的朝向：掌心方向 + 手指方向 → 四元数（右手模型默认掌心 -X、手指 -Z、拇指 +Y；左手镜像）
const _m = new THREE.Matrix4(), _X = v3(), _Y = v3(), _Zv = v3();
function handQuat(palm, fing, left, out = new THREE.Quaternion()) {
  const f = _Zv.set(...fing).normalize();
  const p = _X.set(...palm);
  p.addScaledVector(f, -p.dot(f)).normalize();
  if (left) _Y.crossVectors(p, f); else _Y.crossVectors(f, p);
  const X = left ? p : p.negate();
  return out.setFromRotationMatrix(_m.makeBasis(X, _Y, f.negate()));
}

// 被握物体中心在手局部坐标里的位置（米）
const HOLD = { grip: [-0.026, 0.002, -0.070], fore: [0.036, 0.000, -0.088], vert: [0.028, 0.000, -0.074], pinch: [0.050, 0.012, -0.105], cast: [0.02, 0, -0.1] };

// 每把武器的摆放（相机空间：x 右、y 上、z 后，单位米；angle 弧度）
const RIGS = {
  mauser: {
    hip: [0.115, -0.108, -0.350], hipR: [0.045, 0.085, 0.02], adsD: 0.300,
    R: { palm: [-1, 0.0, 0.10], fing: [-0.10, 0.02, -1], at: [0, -0.002, -0.004] },
    L: { rest: { p: [-0.20, -0.30, -0.24], palm: [0.6, 0.2, 0.5], fing: [0.35, 0.65, -0.7], pose: 'cast' } },
  },
  thompson: {
    hip: [0.112, -0.122, -0.340], hipR: [0.050, 0.075, 0.015], adsD: 0.205,
    R: { palm: [-1, 0, 0.1], fing: [-0.08, -0.10, -1], at: [0, 0.006, 0] },
    L: { mark: 'fore', pose: 'vert', palm: [1, 0, 0.1], fing: [0.20, 0.10, -1], at: [0, 0.004, 0] },
  },
  shotgun: {
    hip: [0.116, -0.112, -0.370], hipR: [0.055, 0.070, 0.02], adsD: 0.310,
    R: { palm: [-1, 0.15, 0.1], fing: [-0.12, 0.10, -1], at: [0.004, -0.040, 0.026] },
    L: { mark: 'fore', pose: 'fore', palm: [0.25, 1, 0.05], fing: [0.80, -0.02, -0.75], at: [0, -0.014, 0] },
  },
  hanyang: {
    hip: [0.112, -0.112, -0.310], hipR: [0.055, 0.065, 0.02], adsD: 0.345,
    R: { palm: [-1, 0.15, 0.1], fing: [-0.12, 0.10, -1], at: [0.004, -0.034, 0.024] },
    L: { mark: 'fore', pose: 'fore', palm: [0.25, 1, 0.05], fing: [0.80, -0.02, -0.75], at: [0, -0.018, 0] },
  },
  gatling: {
    hip: [0.150, -0.235, -0.560], hipR: [0.060, 0.095, 0.0], ads: [0.085, -0.215, -0.540], adsR: [0.055, 0.050, 0],
    R: { palm: [-1, 0, 0.1], fing: [-0.10, 0.02, -1], at: [0, 0.006, 0] },
    L: { mark: 'fore', pose: 'fore', palm: [0.25, -0.92, -0.20], fing: [0.66, 0.34, -0.66], at: [0, 0.014, 0.004] },
  },
  sword: {
    hip: [0.175, -0.185, -0.360], hipR: [0.62, 0.22, -0.30], ads: [0.06, -0.12, -0.36], adsR: [0.95, 0.85, 0.2],
    R: { palm: [-1, 0, 0.1], fing: [0, -0.1, -1], at: [0, 0, 0], sword: true },
    L: { rest: { p: [-0.165, -0.225, -0.300], palm: [0.75, 0.0, 0.6], fing: [0.25, 0.85, -0.45], pose: 'cast' } },
  },
};

// 三段剑招：[起, 止] 的位置与欧拉角
const SLASHES = [
  { a: { p: [0.26, 0.02, -0.34], r: [0.55, -1.05, -0.95] }, b: { p: [-0.24, -0.15, -0.44], r: [-0.12, 1.15, -1.25] } },
  { a: { p: [-0.26, -0.04, -0.36], r: [0.35, 1.25, 1.35] }, b: { p: [0.26, -0.10, -0.46], r: [0.10, -0.95, 1.25] } },
  { a: { p: [0.08, 0.20, -0.28], r: [1.75, 0.05, -0.15] }, b: { p: [0.02, -0.24, -0.50], r: [-0.42, 0.02, -0.05] } },
];

export class WeaponSystem {
  /**
   * @param shoot (origin, dir, def, first) => void
   * @param melee (def, combo) => void
   */
  constructor(camera, scene, effects, shoot, melee) {
    this.camera = camera;
    this.scene = scene;
    this.effects = effects;
    this.shoot = shoot;
    this.melee = melee;
    this.rig = new THREE.Group();
    this.rig.layers.set(VM_LAYER);
    camera.add(this.rig);
    this.vmCam = new THREE.PerspectiveCamera(VM_FOV, 1, 0.01, 12);
    this.vmCam.layers.set(VM_LAYER);
    this.vmCam.matrixAutoUpdate = false;
    this.viewmodels = {};
    this.hands = {};
    this.state = {};
    this.stats = { gunDmg: 1, fireRate: 1, reloadMult: 1, crit: 0, headMult: 1 };

    // 枪口火光
    this.flashLight = new THREE.PointLight(0xffb060, 0, 9, 1.8);
    this.flashLight.layers.enable(VM_LAYER);
    camera.add(this.flashLight);
    this.flashTex = [0, 1, 2].map(flashTexture);
    this.flashMat = new THREE.SpriteMaterial({ map: this.flashTex[0], blending: THREE.AdditiveBlending, depthWrite: false, depthTest: false, transparent: true, color: new THREE.Color(2.4, 1.9, 1.3) });
    this.flashSprite = new THREE.Sprite(this.flashMat);
    this.flashSprite.visible = false;
    this.flashSprite.layers.set(VM_LAYER);
    this.flashSprite.renderOrder = 999;
    this.rig.add(this.flashSprite);
    this.worldFlash = new THREE.Sprite(this.flashMat.clone());
    this.worldFlash.material.depthTest = true;
    this.worldFlash.visible = false;
    scene.add(this.worldFlash);

    // 动力学状态
    this.sp = { x: 0, y: 0, z: 0, rx: 0, ry: 0, rz: 0, vx: 0, vy: 0, vz: 0, vrx: 0, vry: 0, vrz: 0 };
    this.sway = { x: 0, y: 0 };
    this.t = 0;
    this.lt = { p: v3(), q: new THREE.Quaternion() };
    this.lh = { p: v3(-0.3, -0.5, -0.2), q: new THREE.Quaternion(), pose: '' };
    this.rh = { p: v3(), q: new THREE.Quaternion() };
    this._g = { p: v3(), e: new THREE.Euler(0, 0, 0, 'YXZ'), q: new THREE.Quaternion() };
    this.resetRun();
  }

  // 模型加载完成后调用
  build() {
    this.probe = makeProbeUniforms();
    const layer = (o) => o.traverse((c) => { c.layers.set(VM_LAYER); if (c.isMesh) { c.frustumCulled = false; c.castShadow = false; c.receiveShadow = true; c.material = patchProbe(c.material.clone(), this.probe, 'vm-probe'); } });
    for (const id of WEAPON_ORDER) {
      const src = getModel('gun_' + id);
      if (!src) continue;
      const g = src.clone(true);
      const parts = {}, marks = {};
      g.updateMatrixWorld(true);
      g.traverse((o) => {
        if (o.name.startsWith('mk_')) marks[o.name.slice(3)] = o.getWorldPosition(v3());
        else if (o !== g && (o.isMesh || o.children.length) && !parts[o.name]) { parts[o.name] = o; o.userData.home = o.position.clone(); }
      });
      const holder = new THREE.Group();
      holder.add(g);
      layer(holder);
      holder.visible = false;
      this.rig.add(holder);
      const R = RIGS[id];
      const vm = { holder, gun: g, parts, marks, R, hip: v3(...R.hip), hipR: R.hipR, ads: v3(), adsR: [0, 0, 0] };
      if (R.ads) { vm.ads.set(...R.ads); vm.adsR = R.adsR; }
      else {
        // 照门—准星连线对齐屏幕中心
        const s = marks.sight, f = marks.front;
        const pitch = Math.atan2(s.y - f.y, s.z - f.z);
        vm.adsR = [pitch, 0, 0];
        const off = s.clone().applyEuler(new THREE.Euler(pitch, 0, 0));
        vm.ads.set(-off.x, -off.y, -R.adsD - off.z);
      }
      this.viewmodels[id] = vm;
      if (parts.clip) parts.clip.visible = false;
      if (parts.shells) parts.shells.visible = true;
    }
    for (const [k, name] of [['grip', 'R_grip'], ['fore', 'L_fore'], ['vert', 'L_vert'], ['cast', 'L_cast'], ['pinch', 'L_pinch']]) {
      const src = getModel('hand_' + name);
      if (!src) continue;
      const h = src.clone(true);
      layer(h);
      h.visible = false;
      this.rig.add(h);
      this.hands[k] = h;
      h.traverse((o) => { if (o.name === 'fu') { this.castFu = o; o.material.side = THREE.DoubleSide; } });
    }
    this._show();
  }

  resetRun() {
    this.owned = ['mauser', 'sword'];
    this.levels = { mauser: 0, sword: 0 };
    for (const id of WEAPON_ORDER) this.state[id] = { mag: WEAPON_DEFS[id].mag };
    this.current = 'mauser';
    this.last = 'sword';
    this.cooldown = 0; this.reloading = 0; this.reloadK = -1; this.spin = 0; this.spinA = 0;
    this.triggerDown = false; this._consumed = false; this._queued = 0;
    this.ads = 0; this.aimHeld = false; this.bloom = 0;
    this.swingT = -1; this.combo = 0; this.comboT = 0;
    this.castT = -1; this.castKind = null; this.meleeT = -1;
    this.boltT = -1; this.draw = 0; this.kick = 0; this.trauma = 0; this.shots = 0; this.heat = 0;
    this._show();
  }

  def(id = this.current) {
    const d = WEAPON_DEFS[id];
    const l = this.levels[id] || 0;
    if (!l) return d;
    const o = { ...d, level: l };
    const dm = { mauser: 1.2, thompson: 1.2, shotgun: 1.2, hanyang: 1.25, gatling: 1.15, sword: 1.3 }[id];
    o.damage = d.damage * dm * (1 + (l - 1) * 0.08);
    if (id === 'mauser') { o.mag = 16; if (l >= 2) { o.auto = true; o.interval = 0.095; } if (l >= 3) o.thirdCrit = true; }
    if (id === 'thompson') { o.mag = 70; if (l >= 2) o.incendiary = 0.12; if (l >= 3) o.headRefund = 2; }
    if (id === 'shotgun') { o.spread = d.spread * 0.8; o.adsSpread = d.adsSpread * 0.75; if (l >= 2) o.incendiary = 0.5; if (l >= 3) o.killReload = true; }
    if (id === 'hanyang') { o.interval = 0.78; if (l >= 2) { o.pierce = 6; o.pierceKeep = true; } if (l >= 3) o.headThunder = true; }
    if (id === 'gatling') { o.mag = 240; if (l >= 2) { o.spinUp = 0.18; o.moveSlow = 1; } if (l >= 3) o.heatDmg = 0.6; }
    if (id === 'sword') { o.range = d.range * 1.2; if (l >= 2) o.wave = true; if (l >= 3) o.leech = 2; }
    return o;
  }

  get ammo() { return this.state[this.current]; }
  get aiming() { return this.ads > 0.5; }

  addWeapon(id) {
    if (this.owned.includes(id)) return;
    this.owned.push(id);
    this.owned.sort((a, b) => WEAPON_ORDER.indexOf(a) - WEAPON_ORDER.indexOf(b));
    this.levels[id] ??= 0;
    this.state[id] = { mag: this.def(id).mag };
    this.switchTo(id);
  }

  upgrade(id) {
    this.levels[id] = Math.min(3, (this.levels[id] || 0) + 1);
    if (this.state[id]) this.state[id].mag = this.def(id).mag;
  }

  _show() {
    for (const [id, vm] of Object.entries(this.viewmodels)) vm.holder.visible = id === this.current;
  }

  switchTo(id) {
    if (typeof id === 'number') id = this.owned[id];
    if (!id || !this.owned.includes(id) || id === this.current) return;
    this.last = this.current;
    this.current = id;
    this._cancelReload();
    this.cooldown = 0.22;
    this.draw = 1;
    this.spin = 0;
    this.swingT = -1; this.boltT = -1; this.meleeT = -1;
    this._consumed = this.triggerDown && !this.def().auto;
    Audio.setMinigunSpin(0);
    this._show();
    Audio.switchWeapon();
    this.onSwitch?.(id);
  }

  switchLast() { this.switchTo(this.last); }

  cycle(delta) {
    const i = this.owned.indexOf(this.current);
    this.switchTo(this.owned[(i + delta + this.owned.length) % this.owned.length]);
  }

  startReload() {
    const d = this.def();
    if (d.melee || this.reloadK >= 0 || this.ammo.mag >= d.mag || this.castT >= 0 || this.meleeT >= 0) return;
    this.reloadTotal = d.reload / this.stats.reloadMult;
    this.reloading = this.reloadTotal;
    this.reloadK = 0;
    this.reloadEmpty = this.ammo.mag <= 0;
    this._ev = 0;
    this.boltT = -1;
  }

  _cancelReload() {
    this.reloadK = -1; this.reloading = 0;
    for (const vm of Object.values(this.viewmodels)) this._resetParts(vm);
  }

  _resetParts(vm) {
    for (const p of Object.values(vm.parts)) { p.position.copy(p.userData.home); p.rotation.set(0, 0, 0); p.visible = true; }
    if (vm.parts.clip) vm.parts.clip.visible = false;
  }

  refillAll() {
    for (const id of this.owned) this.state[id].mag = this.def(id).mag;
    this._cancelReload();
  }

  setMoveState(moving, running) { this.moving = moving; this.running = running; }

  // 左手施法：kind 决定动作（'throw' 掷符 / 'palm' 掌心雷 / 'raise' 举印）
  cast(kind = 'throw') {
    if (this.castT >= 0 && this.castT < 0.6) return false;
    if (this.reloadK >= 0) this._cancelReload();
    this.castT = 0; this.castKind = kind;
    return true;
  }

  // 快速拔剑一斩（不切换武器）
  quickMelee() {
    if (this.def().melee) { this._queued = 1; return false; }
    if (this.meleeT >= 0 || this.castT >= 0) return false;
    if (this.reloadK >= 0) this._cancelReload();
    this.meleeT = 0; this._meleeHit = false;
    Audio.knifeSwing();
    return true;
  }

  // 半自动点击缓冲：快速连点不丢发
  pressTrigger() { this.triggerDown = true; this._queued = 0.18; this._consumed = false; }
  releaseTrigger() { this.triggerDown = false; this._consumed = false; }

  // ================================================================ 更新
  update(dt, active, view = 'fps', muzzleWorld = null, player = null) {
    const d = this.def();
    this.t += dt;
    this.cooldown -= dt;
    this._queued -= dt;
    this.draw = Math.max(0, this.draw - dt * 4.2);
    this.kick = Math.max(0, this.kick - dt * 9);
    this.trauma = Math.max(0, this.trauma - dt * 3.2);
    const busy = this.castT >= 0 || this.meleeT >= 0 || this.reloadK >= 0;
    const wantAds = this.aimHeld && active && !d.melee && this.meleeT < 0 && this.reloadK < 0 && this.draw < 0.4 && !(this.castT >= 0 && this.castT < 0.7);
    this.adsRaw = clamp01((this.adsRaw || 0) + (wantAds ? dt : -dt * 1.25) / d.adsTime);
    this.ads = this.adsRaw * this.adsRaw * (3 - 2 * this.adsRaw);
    this.bloom = Math.max(0, this.bloom - dt * (0.05 + this.bloom * 7));
    if (this.comboT > 0) { this.comboT -= dt; if (this.comboT <= 0) this.combo = 0; }

    if (this.reloadK >= 0) {
      this.reloading -= dt;
      this.reloadK = clamp01(1 - this.reloading / this.reloadTotal);
      this._reloadEvents(this.reloadK);
      if (this.reloading <= 0) { this.reloading = 0; this.reloadK = -1; if (this.viewmodels[this.current]) this._resetParts(this.viewmodels[this.current]); }
    }
    if (this.castT >= 0) { this.castT += dt / 0.46; if (this.castT >= 1) this.castT = -1; }
    if (this.meleeT >= 0) {
      this.meleeT += dt / 0.44;
      if (!this._meleeHit && this.meleeT > 0.24) { this._meleeHit = true; const s = this.def('sword'); this.melee?.({ ...s, damage: s.damage * 0.9, range: s.range * 0.95, wave: false }, 0); this.trauma = Math.min(1, this.trauma + 0.12); }
      if (this.meleeT >= 1) this.meleeT = -1;
    }

    // 格林炮预热
    if (d.spinUp) {
      const target = active && !busy && (this.triggerDown || (this.aimHeld && this.ammo.mag > 0)) ? 1 : 0;
      this.spin = THREE.MathUtils.clamp(this.spin + (target ? dt / d.spinUp : -dt * 1.6), 0, 1);
      Audio.setMinigunSpin(this.spin * 0.9);
      this.spinA += dt * this.spin * 26;
      this.heat = this.triggerDown && this.spin > 0.8 ? Math.min(1, this.heat + dt / 4) : Math.max(0, this.heat - dt);
    }

    // 开火
    const trig = this.triggerDown || (this._queued > 0 && !d.auto);
    if (active && trig && this.cooldown <= 0 && this.draw < 0.35 && this.meleeT < 0) {
      if (d.melee) {
        this.cooldown = d.interval / Math.sqrt(this.stats.fireRate);
        this.swingT = 0; this._swingHit = false; this._queued = 0;
        this.slash = this.combo % 3;
        this.combo++; this.comboT = 0.75;
        Audio.knifeSwing();
      } else if (!d.auto && this._consumed) {
        // 半自动需松开
      } else if (this.reloadK >= 0) {
        // 猎枪、汉阳造装填中扣扳机：若已有弹则打断
        if (this.ammo.mag > 0 && this.reloadK < 0.45) this._cancelReload();
      } else if (d.spinUp && this.spin < 0.95) {
        // 预热中
      } else if (this.ammo.mag <= 0) {
        if (!this._consumed) { Audio.dryFire(); this._consumed = true; }
        this._queued = 0;
        this.startReload();
      } else {
        this._consumed = true; this._queued = 0;
        this.cooldown = Math.max(0, this.cooldown + d.interval / this.stats.fireRate);
        if (this.cooldown <= 0) this.cooldown = d.interval / this.stats.fireRate;
        this.ammo.mag--;
        this._fire(d, view, muzzleWorld, player);
        if (this.ammo.mag <= 0) this._autoReload = 0.28;
      }
    }
    if (!this.triggerDown) this._consumed = false;
    if (this._autoReload > 0) { this._autoReload -= dt; if (this._autoReload <= 0 && this.ammo.mag <= 0) this.startReload(); }
    if (this.swingT >= 0) {
      this.swingT += dt / 0.36;
      if (!this._swingHit && this.swingT > 0.30) { this._swingHit = true; this.melee?.(d, this.slash); this.trauma = Math.min(1, this.trauma + d.shake); }
      if (this.swingT >= 1) this.swingT = -1;
    }

    if (this.rig.visible) this._animate(dt, d, player);

    if (this.flashT > 0) {
      this.flashT -= dt;
      this.flashLight.intensity *= Math.exp(-dt * 40);
      if (this.flashT <= 0) { this.flashSprite.visible = false; this.worldFlash.visible = false; this.flashLight.intensity = 0; }
    }
  }

  // ================================================================ 视图模型动画
  _animate(dt, d, P) {
    const vm = this.viewmodels[this.current];
    if (!vm) return;
    const a = this.ads, G = this._g, sp = this.sp;
    // ---- 弹簧（后坐冲量）
    const K = d.id === 'shotgun' || d.id === 'hanyang' ? [190, 17] : [300, 23];
    for (const k of ['x', 'y', 'z', 'rx', 'ry', 'rz']) {
      const n = dt > 0.012 ? 2 : 1, h = dt / n;
      for (let i = 0; i < n; i++) { sp['v' + k] += (-K[0] * sp[k] - K[1] * sp['v' + k]) * h; sp[k] += sp['v' + k] * h; }
    }
    // ---- 视角滞后
    const lx = P ? P.look.dx : 0, ly = P ? P.look.dy : 0;
    const L = 1 - a * 0.75;
    this.sway.x = THREE.MathUtils.damp(this.sway.x, THREE.MathUtils.clamp(lx / Math.max(dt, 0.004) * 0.012, -0.09, 0.09) * L, 11, dt);
    this.sway.y = THREE.MathUtils.damp(this.sway.y, THREE.MathUtils.clamp(ly / Math.max(dt, 0.004) * 0.012, -0.07, 0.07) * L, 11, dt);
    if (P) { P.look.dx = 0; P.look.dy = 0; }
    const g = P?.gait || 0, s = P?.stepPhase || 0, still = 1 - a * 0.86;
    const br = Math.sin(this.t * 1.5), br2 = Math.sin(this.t * 0.9 + 1);

    const p = G.p.copy(vm.hip).lerp(vm.ads, a);
    let rx = vm.hipR[0] * (1 - a) + vm.adsR[0] * a, ry = vm.hipR[1] * (1 - a) + vm.adsR[1] * a, rz = vm.hipR[2] * (1 - a) + vm.adsR[2] * a;
    p.x += (Math.sin(s) * 0.0085 * g + br2 * 0.0012) * still - this.sway.x * 0.16;
    p.y += (-Math.abs(Math.cos(s)) * 0.0095 * g + br * 0.0016) * still + this.sway.y * 0.12;
    rx += (Math.abs(Math.cos(s)) * 0.014 * g + br * 0.0035) * still - this.sway.y * 0.55;
    ry += Math.sin(s) * 0.012 * g * still + this.sway.x * 0.75;
    rz += (Math.sin(s) * 0.016 * g) * still + this.sway.x * 0.55 + (P?.strafe || 0) * -0.045 * still;
    if (P) {
      const vy = THREE.MathUtils.clamp(P.velocity.y / 9, -1, 1);
      this._vy = THREE.MathUtils.damp(this._vy || 0, P.onGround ? 0 : vy, 9, dt);
      p.y -= this._vy * 0.018 * still + P.landKick * 0.022 * still; rx += this._vy * 0.05 * still - P.landKick * 0.05 * still;
      // 疾跑：枪口内收
      this._run = THREE.MathUtils.damp(this._run || 0, P.isRunning && !this.triggerDown && this.reloadK < 0 && this.castT < 0 && a < 0.1 ? 1 : 0, 9, dt);
      const r = this._run;
      p.x -= r * 0.035; p.y -= r * 0.025; rx -= r * 0.16; ry += r * 0.42; rz += r * 0.10;
      const ds = P.dashT > 0 ? 1 : 0;
      this._dash = THREE.MathUtils.damp(this._dash || 0, ds, 14, dt);
      p.z += this._dash * 0.05; p.y -= this._dash * 0.02; rz += this._dash * (P.sideInput || 0) * -0.22;
    }
    p.x += sp.x; p.y += sp.y; p.z += sp.z;
    rx += sp.rx; ry += sp.ry; rz += sp.rz;
    // 拔枪
    const dr = this.draw * this.draw;
    p.y -= dr * 0.26; rx -= dr * 0.75; rz += dr * 0.25;

    // ---- 部件与左手的默认目标
    const parts = vm.parts;
    let pose = null, LT = null, mix = 1;
    const o = { p, r: [rx, ry, rz], vm, parts, L: null };
    if (this.reloadK >= 0) RELOAD[d.id]?.(this.reloadK, o, this);
    else if (d.id === 'hanyang' && this.boltT >= 0) this._bolt(dt, d, o);
    if (parts.barrels && d.id === 'gatling') { parts.barrels.rotation.z = -this.spinA; if (parts.crank) parts.crank.rotation.x = -this.spinA * 0.5; }
    if (d.id === 'mauser' && this.reloadK < 0 && parts.bolt) {
      const c = clamp01(this.boltKick || 0);
      parts.bolt.position.z = parts.bolt.userData.home.z + (this.ammo.mag <= 0 ? 0.030 : c * 0.034);
      if (parts.hammer) parts.hammer.rotation.x = -0.75 * (1 - c) - 0.1;
    }
    if (d.id === 'thompson' && this.reloadK < 0 && parts.bolt) parts.bolt.position.z = parts.bolt.userData.home.z + clamp01(this.boltKick || 0) * 0.055;
    this.boltKick = Math.max(0, (this.boltKick || 0) - dt * 13);
    if (parts.trigger) parts.trigger.rotation.x = this.triggerDown ? 0.28 : 0;
    [rx, ry, rz] = o.r;

    // ---- 剑招
    if (d.melee) {
      const t = this.swingT;
      if (t >= 0) {
        const S = SLASHES[this.slash];
        const w = seg(t, 0, 0.16), k = seg(t, 0.16, 0.50), out = seg(t, 0.62, 1);
        const pa = HP.set(...S.a.p), pb = v3(...S.b.p);
        const mid = pa.clone().lerp(pb, k); mid.z -= Math.sin(k * Math.PI) * 0.12;
        const act = w * (1 - out);
        p.lerp(mid, act);
        for (let i = 0; i < 3; i++) { const v = S.a.r[i] + (S.b.r[i] - S.a.r[i]) * k; const c = [rx, ry, rz][i]; const n = c + (v - c) * act; if (i === 0) rx = n; else if (i === 1) ry = n; else rz = n; }
      }
    }
    // ---- 快速近战：枪压低，右手换剑
    let gunHide = 0;
    if (this.meleeT >= 0) { gunHide = bump(this.meleeT, 0, 0.12, 0.70, 1); p.x += gunHide * 0.10; p.y -= gunHide * 0.42; rx -= gunHide * 0.9; }
    // ---- 施法：枪微微让开
    if (this.castT >= 0) { const c = bump(this.castT, 0, 0.2, 0.6, 1); p.x += c * 0.022 * (1 - a * 0.5); p.y -= c * 0.022; rz -= c * 0.10; ry -= c * 0.05; }

    G.e.set(rx, ry, rz);
    G.q.setFromEuler(G.e);
    vm.holder.position.copy(p);
    vm.holder.quaternion.copy(G.q);
    vm.holder.visible = gunHide < 0.98;

    // ---- 右手
    const RR = vm.R.R;
    const R = this.hands.grip;
    if (R) {
      const at = vm.marks.grip;
      if (RR.sword) {
        // 剑柄沿 -Z：手指绕柄，前臂在右下
        handQuat([-0.96, -0.10, 0.10], [-0.10, -0.62, -0.62], false, this.rh.q);
        this._place(R, vm, [at.x, at.y, at.z], this.rh.q, HOLD.grip, G);
      } else if (o.R) {
        this._place(R, vm, o.R.at, handQuat(o.R.palm, o.R.fing, false, this.rh.q), HOLD.grip, G);
      } else {
        this._place(R, vm, [at.x + RR.at[0], at.y + RR.at[1], at.z + RR.at[2]], handQuat(RR.palm, RR.fing, false, this.rh.q), HOLD.grip, G);
      }
      R.visible = true;
    }
    // ---- 左手
    const LL = vm.R.L;
    const T = this.lt;
    pose = LL.pose || LL.rest?.pose;
    const onGun = (at, palm, fing, ps) => {
      const q = handQuat(palm, fing, true, T.q);
      const h = HOLD[ps];
      T.p.set(-0, 0, 0).set(h[0], h[1], h[2]).applyQuaternion(q);
      T.p.set(at[0] - T.p.x, at[1] - T.p.y, at[2] - T.p.z).applyQuaternion(G.q).add(p);
      T.q.premultiply(G.q);
    };
    const inCam = (at, palm, fing) => { T.p.set(...at); handQuat(palm, fing, true, T.q); };
    let snap = 26;
    if (LL.mark) { const m = vm.marks[LL.mark]; onGun([m.x + LL.at[0], m.y + LL.at[1], m.z + LL.at[2]], LL.palm, LL.fing, LL.pose); snap = 60; }
    else {
      const r = LL.rest;
      // 空着的左手：驳壳枪时垂在画面外，持剑时掐剑诀
      const low = d.melee ? 0 : 0.14;
      inCam([r.p[0] + Math.sin(s) * 0.012 * g - this.sway.x * 0.2, r.p[1] - low - Math.abs(Math.cos(s)) * 0.012 * g + br * 0.003, r.p[2]], r.palm, r.fing);
    }
    if (o.L) { const q = o.L; pose = q.pose; if (q.cam) inCam(q.at, q.palm, q.fing); else onGun(q.at, q.palm, q.fing, q.pose); snap = q.snap || 30; }
    if (this.castT >= 0) {
      const c = this.castT;
      pose = 'cast'; snap = 34;
      const k = seg(c, 0.02, 0.26), f = seg(c, 0.30, 0.46), out = seg(c, 0.68, 1);
      if (this.castKind === 'raise') inCam([-0.075, -0.30 + k * 0.215 - out * 0.35, -0.34], [0.55, 0, 0.8], [0.12, 1, -0.18 - f * 0.25]);
      else if (this.castKind === 'palm') inCam([-0.10 + f * 0.05, -0.30 + k * 0.19 - out * 0.32, -0.26 - f * 0.17], [0.35, -0.55, -0.75], [0.10, 0.75 - f * 0.35, -0.65]);
      else inCam([-0.13 + f * 0.075, -0.30 + k * 0.225 - out * 0.35 - f * 0.03, -0.24 - f * 0.17], [0.9, 0.1, 0.4], [0.18 - f * 0.05, 0.95 - f * 0.80, -0.35 - f * 0.65]);
      if (this.castFu) this.castFu.visible = this.castKind !== 'palm' && c < 0.40;
    } else if (this.castFu) this.castFu.visible = d.melee ? true : false;
    if (this.meleeT >= 0) { inCam([-0.22, -0.42, -0.25], [0.6, 0.2, 0.5], [0.3, 0.6, -0.7]); pose = 'cast'; if (this.castFu) this.castFu.visible = false; }
    if (dr > 0.01) T.p.y -= dr * 0.22;
    const H = this.lh;
    if (H.pose !== pose) { H.pose = pose; for (const k of ['fore', 'vert', 'cast', 'pinch']) if (this.hands[k]) this.hands[k].visible = k === pose; }
    const kk = 1 - Math.exp(-dt * snap);
    H.p.lerp(T.p, kk); H.q.slerp(T.q, kk);
    // 贴在枪上时完全跟随，避免后坐时手枪分离
    if (snap >= 60 && H.p.distanceToSquared(T.p) < 0.0009) { H.p.copy(T.p); H.q.copy(T.q); }
    const h = this.hands[pose];
    if (h) { h.position.copy(H.p); h.quaternion.copy(H.q); h.visible = true; }
    void LT; void mix;

    // ---- 快速近战的剑
    const sv = this.viewmodels.sword;
    if (sv && this.current !== 'sword') {
      sv.holder.visible = this.meleeT >= 0.04 && this.meleeT < 0.96;
      if (sv.holder.visible) {
        const t = this.meleeT, S = SLASHES[0], k = seg(t, 0.12, 0.44), inn = seg(t, 0, 0.12), out = seg(t, 0.62, 1);
        const m = HP.set(...S.a.p).lerp(v3(...S.b.p), k); m.z -= Math.sin(k * Math.PI) * 0.12; m.y -= (1 - inn) * 0.25 + out * 0.4;
        G.e.set(...S.a.r.map((v, i) => v + (S.b.r[i] - v) * k));
        G.q.setFromEuler(G.e);
        sv.holder.position.copy(m); sv.holder.quaternion.copy(G.q);
        const at = sv.marks.grip;
        G.p.copy(m);
        handQuat([-0.96, -0.10, 0.10], [-0.10, -0.62, -0.62], false, this.rh.q);
        if (R) this._place(R, sv, [at.x, at.y, at.z], this.rh.q, HOLD.grip, G);
      }
    }
    this.vm = vm;
  }

  _place(h, vm, at, q, hold, G) {
    HP.set(...hold).applyQuaternion(q);
    h.position.set(at[0] - HP.x, at[1] - HP.y, at[2] - HP.z).applyQuaternion(G.q).add(G.p);
    h.quaternion.copy(q).premultiply(G.q);
  }

  // 汉阳造：每发拉栓
  _bolt(dt, d, o) {
    const total = (d.interval - 0.14) / this.stats.fireRate;
    this.boltT += dt / total;
    const t = this.boltT;
    if (t < 0.12) return;
    const b = o.parts.bolt, h = b.userData.home;
    const up = bump(t, 0.16, 0.30, 0.72, 0.84), back = bump(t, 0.32, 0.46, 0.54, 0.70);
    b.rotation.z = up * 1.15; b.position.z = h.z + back * 0.088;
    if (!this._boltSnd1 && t > 0.30) { this._boltSnd1 = true; Audio.gunFoley?.('boltBack'); this._eject(d); }
    if (!this._boltSnd2 && t > 0.62) { this._boltSnd2 = true; Audio.gunFoley?.('boltFwd'); }
    const w = bump(t, 0.12, 0.22, 0.82, 0.96), a = 1 - this.ads * 0.72;
    o.p.y -= w * 0.018 * a; o.p.x -= w * 0.012 * a; o.r[2] += w * 0.24 * a; o.r[0] += (w * 0.05 + back * 0.03) * a;
    if (w > 0.02) {
      const g = o.vm.marks.grip, R = o.vm.R.R;
      const kx = 0.050 * Math.cos(up * 1.15) + 0.005, ky = 0.030 + 0.052 * Math.sin(up * 1.15) - 0.030 * (1 - up);
      const kz = 0.076 + back * 0.088 + 0.012;
      o.R = {
        at: [g.x + R.at[0] + (kx + 0.018 - g.x) * w, g.y + R.at[1] + (ky - g.y) * w, g.z + R.at[2] + (kz - g.z) * w],
        palm: [-1, 0.15 - w * 0.55, 0.1], fing: [-0.12 - w * 0.55, 0.10 + w * 0.15, -1],
      };
    }
    if (t >= 1) { this.boltT = -1; b.rotation.z = 0; b.position.copy(h); }
  }

  _reloadEvents(k) {
    const E = RELOAD_EVENTS[this.current] || [];
    while (this._ev < E.length && k >= E[this._ev][0]) {
      const [, kind] = E[this._ev++];
      if (kind === 'fill') this.ammo.mag = this.def().mag;
      else if (kind === 'eject2') { this._eject(this.def(), 2); Audio.gunFoley?.('shellOut'); }
      else Audio.gunFoley?.(kind);
    }
  }

  // 视图空间 → 世界坐标：按两台相机的视野差换算，让曳光与烟从画面里的枪口冒出来
  vmToWorld(p, out = v3()) {
    const k = Math.tan(this.camera.fov * Math.PI / 360) / Math.tan(VM_FOV * Math.PI / 360);
    return out.set(p.x * k, p.y * k, p.z).applyMatrix4(this.camera.matrixWorld);
  }

  muzzleLocal(out = v3()) {
    const vm = this.viewmodels[this.current];
    if (!vm) return out.set(0.1, -0.1, -0.6);
    return out.copy(vm.marks.muzzle).applyQuaternion(vm.holder.quaternion).add(vm.holder.position);
  }

  _eject(d, n = 1) {
    const vm = this.viewmodels[this.current];
    if (!vm || !this.rig.visible) return;
    const e = this.vmToWorld(v3().copy(vm.marks.eject).applyQuaternion(vm.holder.quaternion).add(vm.holder.position));
    const right = v3(1, 0, 0).applyQuaternion(this.camera.quaternion), up = v3(0, 1, 0).applyQuaternion(this.camera.quaternion), back = v3(0, 0, 1).applyQuaternion(this.camera.quaternion);
    for (let i = 0; i < n; i++) {
      const v = d.id === 'shotgun' ? right.clone().multiplyScalar((i ? 0.5 : -0.3) + Math.random() * 0.3).addScaledVector(up, 1.6).addScaledVector(back, 1.6)
        : right.clone().multiplyScalar(1.7 + Math.random() * 0.8).addScaledVector(up, 1.7 + Math.random() * 0.7).addScaledVector(back, 0.35);
      this.effects.casing(e, v, d.id === 'shotgun' ? 'shell' : 'brass');
    }
  }

  spreadNow(d = this.def()) {
    const base = THREE.MathUtils.lerp(d.spread, d.adsSpread, this.ads);
    const mv = this.moving ? 1 + 0.55 * (1 - this.ads * 0.6) : 1;
    return base * mv * (this.airborne ? 1.6 : 1) + this.bloom * (1 - this.ads * 0.65);
  }

  _fire(d, view, muzzleWorld, P) {
    const cam = this.camera;
    const origin = cam.getWorldPosition(v3());
    const fwd = v3(0, 0, -1).applyQuaternion(cam.quaternion);
    const right = v3(1, 0, 0).applyQuaternion(cam.quaternion);
    const up = v3(0, 1, 0).applyQuaternion(cam.quaternion);
    this.shots++;
    const spread = this.spreadNow(d), n = d.pellets || 1;
    const def = d.thirdCrit && this.shots % 3 === 0 ? { ...d, forceCrit: true } : d.heatDmg ? { ...d, damage: d.damage * (1 + this.heat * d.heatDmg) } : d;
    for (let i = 0; i < n; i++) {
      // 霰弹：均匀铺满圆面，近战不再全凭运气
      const a = n > 1 ? i * 2.39996 + Math.random() * 0.5 : Math.random() * Math.PI * 2;
      const r = n > 1 ? Math.sqrt((i + 0.4) / n) * spread * (0.85 + Math.random() * 0.3) : Math.sqrt(Math.random()) * spread;
      const dir = fwd.clone().addScaledVector(right, Math.cos(a) * r).addScaledVector(up, Math.sin(a) * r).normalize();
      this.shoot(origin, dir, def, i === 0);
    }
    Audio.gunshot(d.sound);
    this.bloom = Math.min(d.bloomMax, this.bloom + d.bloom);
    // 镜头后坐
    const k = 1 - this.ads * 0.22, side = (this.shots % 7 < 4 ? 1 : -1) * d.kick[2];
    P?.kick(d.kick[0] * k * (0.9 + Math.random() * 0.2), (side + (Math.random() - 0.5) * 2 * d.kick[1]) * k);
    // 视图模型冲量
    const m = 1 - this.ads * 0.45, sp = this.sp, q = d.vm;
    sp.vz += q[0] * 26 * m; sp.vy += q[1] * 20 * m * 0.6; sp.vrx += q[2] * 24 * m; sp.vry += (Math.random() - 0.5) * q[3] * 44 * m; sp.vrz += (Math.random() - 0.5) * q[4] * 44 * m;
    this.kick = Math.min(1, this.kick + 0.35);
    this.trauma = Math.min(1, this.trauma + d.shake);
    this.boltKick = 1;
    if (d.bolt) { this.boltT = 0; this._boltSnd1 = this._boltSnd2 = false; }
    // 火光
    this.flashT = 0.05;
    this.flashLight.intensity = 11 * Math.sqrt(d.flash);
    if (view === 'fps' && this.viewmodels[this.current]) {
      const mp = this.muzzleLocal();
      this.flashSprite.position.copy(mp);
      this.flashSprite.material.map = this.flashTex[Math.floor(Math.random() * 3)];
      this.flashSprite.scale.setScalar(0.17 * Math.sqrt(d.flash) * (0.8 + Math.random() * 0.45) * (1 - this.ads * 0.35));
      this.flashSprite.material.rotation = Math.random() * Math.PI * 2;
      this.flashSprite.visible = true;
      this.flashLight.position.copy(mp).add(HP.set(-0.02, 0.10, -0.45));
      this.lastMuzzle = this.vmToWorld(mp);
      this.effects.gunSmoke(this.lastMuzzle, fwd, d.pellets || d.bolt ? 1.8 : 0.8, 0.09);
      if (!d.bolt && !d.pellets) this._eject(d);
    } else if (muzzleWorld) {
      const mp = muzzleWorld();
      this.worldFlash.position.copy(mp);
      this.worldFlash.scale.setScalar(0.55 * Math.sqrt(d.flash));
      this.worldFlash.visible = true;
      this.lastMuzzle = mp.clone();
      this.effects.gunSmoke(mp, fwd, d.pellets ? 1.8 : 1, 0.2);
      this.flashLight.intensity = 0;
      this.effects.flashLight(mp, 0xffb050, 10 * d.flash, 0.06, 6);
    }
    this.onFire?.(d);
  }

  // 与主相机同步视图模型相机
  syncCamera() {
    const c = this.vmCam, m = this.camera;
    if (c.aspect !== m.aspect) { c.aspect = m.aspect; c.updateProjectionMatrix(); }
    m.updateMatrixWorld();
    c.matrix.copy(m.matrixWorld);
    c.matrixWorld.copy(m.matrixWorld);
    c.matrixWorldInverse.copy(m.matrixWorldInverse);
    c.matrixWorldAutoUpdate = false;
    return c;
  }
}

// ---------------------------------------------------------------- 换弹
// 事件时间点（0..1）
const RELOAD_EVENTS = {
  mauser: [[0.10, 'boltBack'], [0.44, 'clipIn'], [0.60, 'fill'], [0.74, 'clipOut'], [0.80, 'boltFwd']],
  thompson: [[0.16, 'magOut'], [0.52, 'magIn'], [0.58, 'fill'], [0.72, 'boltBack'], [0.80, 'boltFwd']],
  shotgun: [[0.10, 'open'], [0.20, 'eject2'], [0.54, 'shellIn'], [0.62, 'fill'], [0.76, 'close']],
  hanyang: [[0.12, 'boltBack'], [0.48, 'clipIn'], [0.62, 'fill'], [0.80, 'boltFwd']],
  gatling: [[0.14, 'magOut'], [0.48, 'magIn'], [0.60, 'fill'], [0.70, 'boltBack'], [0.80, 'boltFwd']],
};

const RELOAD = {
  // 桥夹压弹：枪口上扬内倾 → 枪机后定 → 左手压入十发 → 抽走桥夹 → 枪机复进
  mauser(k, o) {
    const w = bump(k, 0, 0.16, 0.84, 1);
    o.p.x -= w * 0.050; o.p.y -= w * 0.004; o.p.z -= w * 0.075;
    o.r[0] += w * 0.26; o.r[1] += w * 0.26; o.r[2] += w * 0.30;
    const b = o.parts.bolt, bk = bump(k, 0.06, 0.14, 0.79, 0.83);
    b.position.z = b.userData.home.z + bk * 0.036;
    o.p.z += (bump(k, 0.79, 0.82, 0.83, 0.9)) * -0.012;
    const c = o.parts.clip, inn = seg(k, 0.20, 0.40), push = seg(k, 0.44, 0.60), out = seg(k, 0.68, 0.78);
    c.visible = k > 0.18 && k < 0.79;
    const h = c.userData.home;
    c.position.set(h.x - (1 - inn) * 0.12 - out * 0.10, h.y + 0.012 - (1 - inn) * 0.10 - push * 0.046 + out * 0.06, h.z);
    const y = c.position.y + 0.082;
    if (k > 0.12 && k < 0.84) o.L = { at: [c.position.x - 0.004, y, c.position.z + 0.004], palm: [0.85, -0.15, -0.5], fing: [0.62, -0.42, -0.66], pose: 'pinch', snap: 26 };
  },
  // 换弹鼓：拍下旧鼓 → 托入新鼓 → 拉机柄
  thompson(k, o) {
    const w = bump(k, 0, 0.14, 0.86, 1);
    o.p.x -= w * 0.018; o.p.y += w * 0.040; o.p.z += w * 0.020;
    o.r[0] += w * 0.26; o.r[1] += w * 0.16; o.r[2] -= w * 0.42;
    const m = o.parts.mag, h = m.userData.home;
    const out = seg(k, 0.14, 0.28), inn = seg(k, 0.36, 0.52);
    if (k < 0.32) { m.position.set(h.x - out * 0.10, h.y - out * out * 0.42, h.z); m.rotation.z = out * 0.7; }
    else { m.position.set(h.x - (1 - inn) * 0.13, h.y - (1 - inn) * 0.26, h.z + (1 - inn) * 0.04); m.rotation.z = (1 - inn) * -0.35; }
    m.visible = !(k > 0.29 && k < 0.34);
    const hit = bump(k, 0.51, 0.53, 0.54, 0.62);
    o.p.y += hit * 0.010; o.r[0] += hit * 0.04;
    const b = o.parts.bolt, pull = bump(k, 0.66, 0.74, 0.77, 0.81);
    b.position.z = b.userData.home.z + pull * 0.060;
    if (k > 0.06 && k < 0.62) o.L = { at: [m.position.x - 0.060, m.position.y - 0.085, m.position.z], palm: [0.75, 0.62, 0], fing: [0.45, 0.10, -0.9], pose: 'fore', snap: 24 };
    else if (k >= 0.62 && k < 0.88) o.L = { at: [b.position.x - 0.012, b.position.y + 0.012, b.position.z + 0.004], palm: [0.5, -0.8, 0.1], fing: [0.75, -0.10, -0.65], pose: 'pinch', snap: 26 };
  },
  // 折开双管 → 退壳 → 塞入两发 → 甩合
  shotgun(k, o) {
    const w = bump(k, 0, 0.12, 0.80, 1), op = bump(k, 0.08, 0.17, 0.70, 0.77);
    o.p.x -= w * 0.045; o.p.y -= op * 0.012; o.p.z -= w * 0.030;
    o.r[0] += w * 0.30; o.r[1] += w * 0.22; o.r[2] += w * 0.20;
    const snapK = bump(k, 0.74, 0.77, 0.78, 0.90);
    o.p.y -= snapK * 0.016; o.r[0] -= snapK * 0.10;
    const br = o.parts.barrels;
    br.rotation.x = -op * 0.62;
    const s = o.parts.shells, h = s.userData.home;
    s.visible = k > 0.30;
    const inn = seg(k, 0.36, 0.56);
    // 弹壳跟随枪管绕铰链转动
    const piv = br.userData.home, rel = _Y.copy(h).sub(piv);
    rel.z += (1 - inn) * 0.085; rel.y += (1 - inn) * 0.010;
    rel.applyAxisAngle(_X.set(1, 0, 0), br.rotation.x).add(piv);
    s.position.copy(rel);
    if (k < 0.32) { s.position.y -= (1 - seg(k, 0.30, 0.36)) * 0.06; }
    s.rotation.x = br.rotation.x;
    if (k > 0.20 && k < 0.66) { const c = seg(k, 0.20, 0.36); o.L = { at: [s.position.x - 0.010 - (1 - c) * 0.12, s.position.y + 0.006 - (1 - c) * 0.16, s.position.z + 0.018], palm: [0.72, -0.35, -0.55], fing: [0.60, -0.10, -0.78], pose: 'pinch', snap: 26 }; }
    else {
      const m = _Zv.copy(o.vm.marks.fore).sub(piv).applyAxisAngle(_X.set(1, 0, 0), br.rotation.x).add(piv);
      o.L = { at: [m.x, m.y - 0.014, m.z], palm: [0.25, 1, 0.05], fing: [0.80, -0.02, -0.75], pose: 'fore', snap: 34 };
    }
  },
  // 开栓 → 漏夹压入五发 → 推栓
  hanyang(k, o) {
    const w = bump(k, 0, 0.14, 0.86, 1);
    o.p.x -= w * 0.035; o.p.y -= w * 0.018; o.p.z -= w * 0.050;
    o.r[0] += w * 0.22; o.r[1] += w * 0.16; o.r[2] += w * 0.24;
    const b = o.parts.bolt, h = b.userData.home;
    const up = bump(k, 0.05, 0.10, 0.80, 0.86), back = bump(k, 0.10, 0.17, 0.72, 0.80);
    b.rotation.z = up * 1.15; b.position.z = h.z + back * 0.088;
    const c = o.parts.clip, ch = c.userData.home, inn = seg(k, 0.24, 0.42), push = seg(k, 0.46, 0.60);
    c.visible = k > 0.20 && k < 0.64;
    c.position.set(ch.x - (1 - inn) * 0.12, ch.y + 0.004 - (1 - inn) * 0.12 - push * 0.072, ch.z);
    o.p.y -= bump(k, 0.52, 0.58, 0.60, 0.68) * 0.010;
    if (k > 0.14 && k < 0.66) o.L = { at: [c.position.x - 0.004, c.position.y + 0.062, c.position.z + 0.012], palm: [0.80, -0.30, -0.45], fing: [0.60, -0.40, -0.68], pose: 'pinch', snap: 26 };
    const rw = Math.max(bump(k, 0.02, 0.06, 0.15, 0.22), bump(k, 0.66, 0.71, 0.86, 0.94));
    if (rw > 0.02) {
      const g = o.vm.marks.grip, R = o.vm.R.R, a = up * 1.15;
      const kx = 0.050 * Math.cos(a) + 0.005, ky = 0.030 + 0.052 * Math.sin(a) - 0.030 * (1 - up), kz = 0.088 + back * 0.088;
      o.R = { at: [g.x + R.at[0] + (kx + 0.018 - g.x) * rw, g.y + R.at[1] + (ky - g.y) * rw, g.z + R.at[2] + (kz - g.z) * rw], palm: [-1, 0.15 - rw * 0.55, 0.1], fing: [-0.12 - rw * 0.55, 0.10 + rw * 0.15, -1] };
    }
  },
  // 卸下弹箱 → 换上新箱、搭好弹链 → 摇曲柄
  gatling(k, o, W) {
    const w = bump(k, 0, 0.12, 0.88, 1);
    o.p.x -= w * 0.020; o.p.y += w * 0.055; o.p.z += w * 0.02;
    o.r[0] += w * 0.16; o.r[1] += w * 0.10; o.r[2] -= w * 0.34;
    const hit = bump(k, 0.47, 0.49, 0.51, 0.60);
    o.p.y -= hit * 0.016; o.r[2] += hit * 0.05;
    if (k > 0.06 && k < 0.60) { const a = bump(k, 0.18, 0.28, 0.36, 0.47); o.L = { at: [-0.105 - a * 0.10, -0.030 - a * 0.26, 0.0], palm: [1, 0.15, 0], fing: [0.30, 0.10, -0.95], pose: 'fore', snap: 20 }; }
    if (k > 0.64 && k < 0.86) W.spinA += 0.22 * bump(k, 0.64, 0.70, 0.80, 0.86);
  },
};

function flashTexture(seed) {
  const cv = document.createElement('canvas');
  cv.width = cv.height = 256;
  const g = cv.getContext('2d');
  let s = seed * 91 + 7;
  const R = () => { s = (s * 16807) % 2147483647; return (s % 10000) / 10000; };
  g.globalCompositeOperation = 'lighter';
  const n = 5 + seed;
  for (let i = 0; i < n; i++) {
    const a = (i / n) * Math.PI * 2 + R() * 0.7, L = 70 + R() * 55, w = 11 + R() * 12;
    g.save(); g.translate(128, 128); g.rotate(a);
    const gr = g.createLinearGradient(0, 0, L, 0);
    gr.addColorStop(0, 'rgba(255,244,214,0.95)'); gr.addColorStop(0.35, 'rgba(255,190,90,0.7)'); gr.addColorStop(1, 'rgba(255,90,10,0)');
    g.fillStyle = gr;
    g.beginPath(); g.moveTo(0, -w); g.quadraticCurveTo(L * 0.45, -w * 0.9, L, 0); g.quadraticCurveTo(L * 0.45, w * 0.9, 0, w); g.fill();
    g.restore();
  }
  const c = g.createRadialGradient(128, 128, 2, 128, 128, 74);
  c.addColorStop(0, 'rgba(255,255,246,1)'); c.addColorStop(0.28, 'rgba(255,226,150,0.85)'); c.addColorStop(1, 'rgba(255,110,20,0)');
  g.fillStyle = c; g.fillRect(0, 0, 256, 256);
  const t = new THREE.CanvasTexture(cv);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

void Z; void outBack;
