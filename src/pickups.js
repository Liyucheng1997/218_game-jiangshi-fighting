import * as THREE from 'three';
import { softDotTexture } from './gfx/textures.js';
import { getModel } from './gfx/models.js';

// =====================================================================
//  掉落物：阳气珠（GPU 点）、回春葫芦、镇尸宝箱
// =====================================================================
const MAX = 700;
const TIERS = [
  { v: 1, color: [1, 0.78, 0.3], size: 0.3 },
  { v: 5, color: [0.4, 0.8, 1], size: 0.42 },
  { v: 20, color: [1, 0.35, 0.3], size: 0.6 },
];

export class Pickups {
  constructor(scene) {
    this.scene = scene;
    this.n = 0;
    this.pos = new Float32Array(MAX * 3);
    this.col = new Float32Array(MAX * 3);
    this.size = new Float32Array(MAX);
    this.val = new Float32Array(MAX);
    this.vel = new Float32Array(MAX * 3);
    this.pull = new Uint8Array(MAX);
    this.age = new Float32Array(MAX);
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(this.pos, 3).setUsage(THREE.DynamicDrawUsage));
    g.setAttribute('color', new THREE.BufferAttribute(this.col, 3).setUsage(THREE.DynamicDrawUsage));
    g.setAttribute('size', new THREE.BufferAttribute(this.size, 1).setUsage(THREE.DynamicDrawUsage));
    g.setDrawRange(0, 0);
    this.geo = g;
    this.mat = new THREE.ShaderMaterial({
      uniforms: { map: { value: softDotTexture() }, scale: { value: 600 }, time: { value: 0 } },
      vertexShader: `attribute float size; attribute vec3 color; varying vec3 vC; uniform float scale; uniform float time;
        void main(){ vC = color; vec4 mv = modelViewMatrix * vec4(position + vec3(0.0, sin(time*3.0 + position.x*2.0)*0.06, 0.0), 1.0);
        gl_PointSize = size * scale / max(0.1, -mv.z); gl_Position = projectionMatrix * mv; }`,
      // 小而亮的彩色内核 + 柔和光晕（避免叠加泛光后一律变成白球）
      fragmentShader: `uniform sampler2D map; varying vec3 vC; void main(){ vec4 t = texture2D(map, gl_PointCoord); float core = smoothstep(0.2, 0.02, length(gl_PointCoord-0.5));
        float a = max(t.a * t.a * 0.75, core);
        gl_FragColor = vec4(vC * (0.6 + core * 1.1), a); if (gl_FragColor.a < 0.02) discard; }`,
      transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
    });
    this.points = new THREE.Points(g, this.mat);
    this.points.frustumCulled = false;
    scene.add(this.points);
    this.groundAt = () => 0;
    this.items = [];   // { obj, kind, t }
    this.dot = softDotTexture();
    this.ringGeo = new THREE.PlaneGeometry(1, 1).rotateX(-Math.PI / 2).translate(0, 0.03, 0);
    this.beamGeo = new THREE.CylinderGeometry(0.16, 0.24, 9, 32, 1, true);
    // 软边光柱：越靠轮廓越淡，向上渐隐
    this.beamMat = new THREE.ShaderMaterial({
      uniforms: { time: this.mat.uniforms.time },
      vertexShader: `varying vec2 vU; varying float vF; void main(){ vU = uv; vec4 mv = modelViewMatrix * vec4(position, 1.0); vec3 n = normalize(normalMatrix * normal); vF = abs(dot(n, normalize(-mv.xyz))); gl_Position = projectionMatrix * mv; }`,
      fragmentShader: `uniform float time; varying vec2 vU; varying float vF; void main(){ float a = pow(vF, 3.0) * pow(1.0 - vU.y, 1.6) * smoothstep(0.0, 0.06, vU.y); a *= 0.8 + 0.2 * sin(vU.y * 26.0 - time * 5.0); gl_FragColor = vec4(vec3(1.0, 0.78, 0.42) * a * 0.42, 1.0); }`,
      transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide,
    });
    this.seamGeo = new THREE.BoxGeometry(0.815, 0.012, 0.51);
    this.seamMat = new THREE.MeshBasicMaterial({ color: new THREE.Color(3.2, 1.9, 0.6) });
  }

  setViewportHeight(h) { this.mat.uniforms.scale.value = h * 0.8; }

  dropXp(pos, value) {
    let remaining = value;
    while (remaining > 0) {
      const tier = remaining >= 20 ? 2 : remaining >= 5 ? 1 : 0;
      const v = TIERS[tier].v;
      remaining -= v;
      this._add(pos, v, tier);
    }
  }

  _add(pos, v, tier) {
    let i;
    if (this.n >= MAX) {
      // 合并进最近的一颗
      i = Math.floor(Math.random() * this.n);
      this.val[i] += v;
      return;
    }
    i = this.n++;
    const T = TIERS[tier];
    this.pos[i * 3] = pos.x + (Math.random() - 0.5) * 0.6;
    this.pos[i * 3 + 1] = 0.5;
    this.pos[i * 3 + 2] = pos.z + (Math.random() - 0.5) * 0.6;
    this.vel[i * 3] = (Math.random() - 0.5) * 3;
    this.vel[i * 3 + 1] = 3 + Math.random() * 2;
    this.vel[i * 3 + 2] = (Math.random() - 0.5) * 3;
    this.col[i * 3] = T.color[0]; this.col[i * 3 + 1] = T.color[1]; this.col[i * 3 + 2] = T.color[2];
    this.size[i] = T.size;
    this.val[i] = v;
    this.pull[i] = 0;
    this.age[i] = 0;
  }

  // 模型 + 光晕 + 贴地光圈；glow 为柔光大小，光晕放在模型背后不遮细节
  _prop(name, { h = 0, scale = 1, color, glow = 1.4, glowY = 0.4, op = 0.5 }) {
    const g = new THREE.Group();
    const src = getModel(name);
    if (src) {
      const m = src.clone(true);
      m.traverse((o) => { if (o.isMesh) { o.castShadow = true; o.material.envMapIntensity = 1.2; } });
      m.scale.setScalar(scale); m.position.y = h;
      g.add(m);
    }
    const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: this.dot, color, blending: THREE.AdditiveBlending, depthWrite: false, opacity: op }));
    s.scale.setScalar(glow); s.position.y = glowY; s.renderOrder = -1; g.add(s);
    const ring = new THREE.Mesh(this.ringGeo, new THREE.MeshBasicMaterial({ map: this.dot, color, transparent: true, opacity: 0.55, blending: THREE.AdditiveBlending, depthWrite: false }));
    ring.scale.setScalar(glow * 1.25); g.add(ring);
    g.userData.ring = ring;
    return g;
  }

  dropHeal(pos) {
    const g = this._prop('prop_gourd', { h: 0.12, scale: 1.35, color: 0x50d880, glow: 0.95, glowY: 0.34, op: 0.4 });
    g.position.set(pos.x, 0, pos.z);
    this.scene.add(g);
    this.items.push({ obj: g, kind: 'heal', t: 0, life: 25 });
  }

  dropChest(pos) {
    const g = this._prop('prop_chest', { scale: 1.05, color: 0xffb040, glow: 1.7, glowY: 0.3, op: 0.35 });
    // 盖缝里透出的金光
    const seam = new THREE.Mesh(this.seamGeo, this.seamMat);
    seam.position.y = 0.338; g.add(seam);
    g.position.set(pos.x, 0, pos.z);
    this.scene.add(g);
    this.items.push({ obj: g, kind: 'chest', t: 0, life: 999 });
  }

  // 茅山残卷：悬空的卷轴 + 光柱
  dropScroll(pos, id) {
    const g = this._prop('prop_scroll', { h: 0.95, scale: 1.1, color: 0xffd890, glow: 1.5, glowY: 0.95, op: 0.5 });
    const beam = new THREE.Mesh(this.beamGeo, this.beamMat);
    beam.position.y = 4.5; g.add(beam);
    g.position.set(pos.x, 0, pos.z);
    this.scene.add(g);
    this.items.push({ obj: g, kind: 'scroll', id, t: 0, life: 999 });
  }

  // 全屏吸取（首领死亡时）
  vacuum() { for (let i = 0; i < this.n; i++) this.pull[i] = 1; }

  // 指定种类的掉落物飞向道长（过关时把残卷收回来，不必在清场倒计时里奔去捡）
  attract(kind) { for (const it of this.items) if (it.kind === kind) it.pull = true; }

  update(dt, player, magnet, onXp, onItem) {
    this.mat.uniforms.time.value += dt;
    const px = player.position.x, py = player.position.y - 0.8, pz = player.position.z;
    const m2 = magnet * magnet;
    let n = this.n;
    for (let i = 0; i < n; i++) {
      this.age[i] += dt;
      const ix = i * 3;
      const dx = px - this.pos[ix], dy = py - this.pos[ix + 1], dz = pz - this.pos[ix + 2];
      const d2 = dx * dx + dz * dz;
      if (!this.pull[i] && d2 < m2 && this.age[i] > 0.3) this.pull[i] = 1;
      if (this.pull[i]) {
        const d = Math.sqrt(d2 + dy * dy) || 0.001;
        const sp = 6 + this.age[i] * 2;
        this.vel[ix] += (dx / d * sp * 3 - this.vel[ix]) * Math.min(1, dt * 6);
        this.vel[ix + 1] += (dy / d * sp * 3 - this.vel[ix + 1]) * Math.min(1, dt * 6);
        this.vel[ix + 2] += (dz / d * sp * 3 - this.vel[ix + 2]) * Math.min(1, dt * 6);
        if (d < 0.7) {
          onXp(this.val[i]);
          n--;
          if (i !== n) this._copy(n, i);
          i--;
          continue;
        }
      } else {
        this.vel[ix + 1] -= 12 * dt;
        this.vel[ix] *= 1 - dt * 3; this.vel[ix + 2] *= 1 - dt * 3;
        if (this.pos[ix + 1] < 0.35) { this.pos[ix + 1] = 0.35; this.vel[ix + 1] = 0; }
      }
      this.pos[ix] += this.vel[ix] * dt;
      this.pos[ix + 1] += this.vel[ix + 1] * dt;
      this.pos[ix + 2] += this.vel[ix + 2] * dt;
    }
    this.n = n;
    this.geo.setDrawRange(0, n);
    this.geo.attributes.position.needsUpdate = true;
    this.geo.attributes.color.needsUpdate = true;
    this.geo.attributes.size.needsUpdate = true;

    for (let i = this.items.length - 1; i >= 0; i--) {
      const it = this.items[i];
      it.t += dt;
      // 宝箱沉甸甸地落在地上，葫芦与残卷悬浮缓转
      const chest = it.kind === 'chest';
      if (it.t === dt) it.obj.rotation.y = Math.atan2(px - it.obj.position.x, pz - it.obj.position.z);
      if (!chest || it.pull) it.obj.rotation.y += dt * (it.pull ? 8 : 1.1);
      const fall = Math.min(1, it.t * 2.4), drop = chest ? (1 - fall * fall) * 1.6 + (fall >= 1 ? Math.max(0, Math.sin((it.t - 0.417) * 14)) * Math.exp(-(it.t - 0.417) * 7) * 0.12 : 0) : Math.sin(it.t * 2) * 0.05;
      it.obj.position.y = this.groundAt(it.obj.position.x, it.obj.position.z, 0.6) + drop + (it.pull ? 0.6 : 0);
      it.obj.userData.ring.material.opacity = 0.4 + Math.sin(it.t * 3) * 0.15;
      if (it.pull) {
        it.pullV = Math.min(16, (it.pullV || 1.5) + dt * 12);
        const ddx = px - it.obj.position.x, ddz = pz - it.obj.position.z, dl = Math.hypot(ddx, ddz) || 1;
        const stp = Math.min(dl, it.pullV * dt);
        it.obj.position.x += ddx / dl * stp; it.obj.position.z += ddz / dl * stp;
      }
      const d = Math.hypot(px - it.obj.position.x, pz - it.obj.position.z);
      if (d < 1.2) {
        onItem(it.kind, it.obj.position.clone(), it);
        this.scene.remove(it.obj);
        this.items.splice(i, 1);
        continue;
      }
      if (it.t > it.life) { this.scene.remove(it.obj); this.items.splice(i, 1); }
    }
  }

  _copy(from, to) {
    for (let k = 0; k < 3; k++) {
      this.pos[to * 3 + k] = this.pos[from * 3 + k];
      this.vel[to * 3 + k] = this.vel[from * 3 + k];
      this.col[to * 3 + k] = this.col[from * 3 + k];
    }
    this.size[to] = this.size[from]; this.val[to] = this.val[from]; this.pull[to] = this.pull[from]; this.age[to] = this.age[from];
  }

  clear() {
    this.n = 0;
    this.geo.setDrawRange(0, 0);
    for (const it of this.items) this.scene.remove(it.obj);
    this.items.length = 0;
  }
}
