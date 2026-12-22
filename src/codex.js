import * as THREE from 'three';
import { ENEMIES, CODEX_ORDER } from './data.js';
import { getTemplate } from './gfx/characters.js';
import { instantiate } from './gfx/rig.js';
import { poseDance, zeroPose } from './gfx/anim.js';
import { softDotTexture } from './gfx/textures.js';

// 百鬼图鉴：灵堂供台，选中者立于台上表演专属动作，可拖拽旋转
export class Codex {
  constructor(renderer) {
    this.renderer = renderer;
    this.scene = new THREE.Scene();
    this.camera = new THREE.PerspectiveCamera(38, innerWidth / innerHeight, 0.1, 100);
    this.built = false;
    this.selected = 0;
    this.inst = {};
    this.onSelect = null;
    this.t = 0;
    this.spin = 0;
    this.dragging = false;
  }

  build() {
    if (this.built) return;
    this.built = true;
    const s = this.scene;
    s.background = new THREE.Color(0x0a080a);
    s.fog = new THREE.FogExp2(0x0a080a, 0.035);
    // 影棚式环境反射：暖顶光 + 冷侧光，丝绸、皮肤、金属各显本色
    const env = new THREE.Scene();
    const card = (color, k, w, h, x, y, z) => {
      const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ color: new THREE.Color(color).multiplyScalar(k), side: THREE.DoubleSide }));
      m.position.set(x, y, z); m.lookAt(0, 0, 0); env.add(m);
    };
    env.background = new THREE.Color(0x15131a);
    card(0xffd9b0, 5, 6, 6, 4, 5, 5); card(0x7f9cff, 4, 3, 8, -7, 2, -3); card(0xff9a50, 1.6, 8, 2, 0, -1, 7); card(0xbfc8ff, 2, 2, 7, 7, 2, -4);
    const pm = new THREE.PMREMGenerator(this.renderer);
    s.environment = pm.fromScene(env, 0.03).texture; s.environmentIntensity = 0.55; pm.dispose();
    s.add(new THREE.HemisphereLight(0x8090b8, 0x30241a, 0.35));
    const key = new THREE.SpotLight(0xffe2c4, 95, 24, 0.3, 0.9, 1.5);
    key.position.set(3, 5, 6.5); key.target.position.set(0, 1.2, 0);
    key.castShadow = true; key.shadow.mapSize.set(2048, 2048); key.shadow.bias = -0.0004; key.shadow.normalBias = 0.02;
    s.add(key, key.target);
    const rim = new THREE.SpotLight(0x80a0ff, 60, 16, 0.6, 0.8, 1.5);
    rim.position.set(-3, 4, -4); rim.target.position.set(0, 1.2, 0);
    s.add(rim, rim.target);
    this.accent = new THREE.PointLight(0xff5020, 5, 9, 1.8);
    this.accent.position.set(-1.6, 1.3, 2.8);
    s.add(this.accent);
    // 地面与后墙
    const tl = new THREE.TextureLoader();
    const pbr = (name, rx, ry, opt = {}) => {
      const t = (k) => {
        const x = tl.load(`${import.meta.env.BASE_URL}textures/${name}_${k}.webp`);
        x.wrapS = x.wrapT = THREE.RepeatWrapping; x.repeat.set(rx, ry); x.anisotropy = 8;
        if (k === 'c') x.colorSpace = THREE.SRGBColorSpace;
        return x;
      };
      return new THREE.MeshStandardMaterial({ map: t('c'), normalMap: t('n'), roughnessMap: t('r'), ...opt });
    };
    const floor = new THREE.Mesh(new THREE.PlaneGeometry(40, 40), pbr('paving', 12, 12, { color: 0x6c6870, envMapIntensity: 0.4 }));
    floor.rotation.x = -Math.PI / 2; floor.receiveShadow = true; s.add(floor);
    const wall = new THREE.Mesh(new THREE.PlaneGeometry(28, 9), pbr('plaster', 8, 2.6, { color: 0x5a4a44, envMapIntensity: 0.15 }));
    wall.position.set(0, 4.5, -5); wall.receiveShadow = true; s.add(wall);
    // 供台
    const stoneMat = pbr('stone', 6, 0.5, { color: 0x8a8088, envMapIntensity: 0.6 }), topMat = pbr('stone', 1.6, 1.6, { color: 0x8a8088, envMapIntensity: 0.6 });
    for (const [r, h, y] of [[1.66, 0.13, 0.065], [1.48, 0.13, 0.195], [1.58, 0.1, 0.31]]) {
      const m = new THREE.Mesh(new THREE.CylinderGeometry(r, r + 0.02, h, 72), [stoneMat, topMat, topMat]);
      m.receiveShadow = m.castShadow = true; s.add(m); m.position.y = y;
    }
    const ring = new THREE.Mesh(new THREE.RingGeometry(1.38, 1.41, 96), new THREE.MeshBasicMaterial({ color: 0xffa040, transparent: true, opacity: 0.6, blending: THREE.AdditiveBlending }));
    ring.rotation.x = -Math.PI / 2; ring.position.y = 0.366; s.add(ring);
    this.ring = ring;
    // 两侧蜡烛与幡
    const candleMat = new THREE.MeshStandardMaterial({ color: 0xc01818, roughness: 0.6 });
    const flameMat = new THREE.SpriteMaterial({ map: softDotTexture('rgba(255,220,140,1)', 'rgba(255,120,20,0)'), blending: THREE.AdditiveBlending, depthWrite: false });
    this.flames = [];
    for (const [x, z, h] of [[-2.3, -1.2, 0.34], [-2.55, -1.7, 0.6], [-1.95, -1.6, 0.22], [-2.9, -1.35, 0.45], [-1.6, -2.1, 0.4]]) {
      const c = new THREE.Mesh(new THREE.CylinderGeometry(0.045, 0.05, h, 20), candleMat);
      c.position.set(x, h / 2, z); c.castShadow = true; s.add(c);
      const f = new THREE.Sprite(flameMat); f.scale.set(0.1, 0.2, 1); f.position.set(x, h + 0.07, z); s.add(f);
      this.flames.push(f);
    }
    const glow = new THREE.PointLight(0xff8a3a, 7, 7, 1.8); glow.position.set(-2.3, 0.9, -1.2); s.add(glow);
    for (const x of [-3.4, 3.4]) {
      const banner = new THREE.Mesh(new THREE.PlaneGeometry(0.9, 4.5), new THREE.MeshStandardMaterial({ color: 0x3a0808, roughness: 0.9, side: THREE.DoubleSide }));
      banner.position.set(x, 3.3, -3.5); s.add(banner);
    }
    this.dust = new THREE.Points(new THREE.BufferGeometry().setAttribute('position', new THREE.Float32BufferAttribute(Array.from({ length: 600 }, () => (Math.random() - 0.5) * 10), 3)),
      new THREE.PointsMaterial({ size: 0.02, color: 0xffd8a0, transparent: true, opacity: 0.5 }));
    s.add(this.dust);
    this.holder = new THREE.Group();
    this.holder.position.y = 0.36;
    s.add(this.holder);
    this.camera.position.set(0, 1.9, 6.2);
    this.camera.lookAt(0, 1.3, 0);
  }

  _get(type) {
    if (!this.inst[type]) {
      const cfg = ENEMIES[type];
      const i = instantiate(getTemplate(cfg.model));
      i.root.scale.setScalar(cfg.scale);
      this.holder.add(i.root);
      this.inst[type] = i;
    }
    return this.inst[type];
  }

  select(i) {
    const n = CODEX_ORDER.length;
    this.selected = ((i % n) + n) % n;
    const type = CODEX_ORDER[this.selected];
    for (const k in this.inst) this.inst[k].root.visible = false;
    const inst = this._get(type);
    inst.root.visible = true;
    this.spin = 0;
    const cfg = ENEMIES[type];
    const h = inst.template.height * cfg.scale;
    const dist = 2.7 + h * 1.25;
    this.camera.position.set(0, 0.6 + h * 0.62, dist);
    this.camera.lookAt(0, 0.36 + h * 0.5, 0);
    this.accent.color.set(cfg.category === '首领' ? 0xff3020 : cfg.category === '鬼怪' ? 0x4080ff : 0xff8030);
    this.onSelect?.(type);
  }

  rotate(dx) { this.spin += dx * 0.01; }

  resize(w, h) { this.camera.aspect = w / h; this.camera.updateProjectionMatrix(); }

  update(dt) {
    this.t += dt;
    const type = CODEX_ORDER[this.selected];
    const inst = this.inst[type];
    if (inst) {
      zeroPose(inst.bones);
      const kind = ENEMIES[type].kind;
      const lift = poseDance(kind === 'jiangshi' ? 'jiangshi' : kind, inst.bones, this.t, 0);
      inst.root.position.y = lift;
      inst.root.rotation.y = Math.sin(this.t * 0.4) * 0.5 + this.spin;
    }
    this.ring.material.opacity = 0.35 + Math.sin(this.t * 2) * 0.15;
    this.flames.forEach((f, i) => { f.scale.y = 0.2 + Math.sin(this.t * 12 + i * 2) * 0.025; });
    this.dust.rotation.y += dt * 0.02;
  }
}
