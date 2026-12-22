import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { canvasTexture, softDotTexture, flameTexture } from './gfx/textures.js';
import { V } from './gfx/shapes.js';
import { Level } from './level.js';
import { HeightFog, MOON_DIR } from './gfx/fog.js';

export const ARENA_HALF = 36;

// ---------------------------------------------------------------- 纹理
function rnd(seed) { let s = Math.abs(Math.floor(seed)) % 2147483646 + 1; return () => { s = (s * 16807) % 2147483647; return (s % 100000) / 100000; }; }

// One shared, cut-out branch texture. Draw the woody spine, then pairs of drooping sprays.
function pineBranchMap() {
  const R = rnd(202);
  return canvasTexture(256, 256, g => {
    g.lineCap = 'round';
    const stroke = (x,y,u,v,w) => {
      g.lineWidth = w;
      g.beginPath(); g.moveTo(x,y); g.lineTo(u,v); g.stroke();
    };
    g.strokeStyle = '#fff';
    g.fillStyle = '#fff';
    g.fillRect(0,0,6,6); // opaque UV patch for the trunk
    stroke(128,252,128,8,5);
    for (let i=0; i<36; i++) {
      const y = 247-i*6.6;
      const dx = (i%2 ? 1 : -1)*(15+y*.37)*(.58+R()*.48);
      const dy = -Math.min(y-3, 26+R()*54);
      stroke(128,y,128+dx,y+dy,3);
      for (let j=0; j<18; j++) {
        const t = j/18;
        const x = 128+dx*t, v = y+dy*t;
        stroke(x,v,x+dx*.17+(R()-.5)*24,v-5-R()*19,2+R()*3);
      }
    }
  });
}

function pineGeometry(seed) {
  const R = rnd(seed);
  const height = 7 + R()*2.2;
  const trunk = new THREE.CylinderGeometry(.035,.23,height,7);
  trunk.translate(0,height/2,0);
  trunk.attributes.uv.array.fill(.011);
  const positions = [], uv = [], indices = [];
  // Inclined, folded boughs around a bare central stem.
  for (let i=0; i<64; i++) {
    const t = i/64, y = height*(.29+.7*t);
    const a = i*2.4 + R()*.52;
    const length = (.47+2.35*(1-t)**.68)*(.59+R()*.56);
    const rise = .95*t - .46 + (R()-.5)*.8;
    const width = length*(.26+R()*.21);
    const start = positions.length/3;
    for (const f of [0,.54,1]) {
      for (const side of [-1,0,1]) {
        const d = side*width, r = f*length;
        positions.push(Math.cos(a)*r-Math.sin(a)*d,
          y+f*rise-.38*Math.abs(d)-.22*Math.sin(f*Math.PI),
          Math.sin(a)*r+Math.cos(a)*d);
        uv.push(.5+.49*side,.01+.98*f);
      }
    }
    for (const k of [0,1,3,4]) {
      const v = start+k;
      indices.push(v,v+1,v+3,v+1,v+4,v+3);
    }
  }
  const boughs = new THREE.BufferGeometry();
  boughs.setAttribute('position', new THREE.Float32BufferAttribute(positions,3));
  boughs.setAttribute('uv', new THREE.Float32BufferAttribute(uv,2));
  boughs.setIndex(indices);
  boughs.computeVertexNormals();
  return mergeGeometries([trunk,boughs]);
}

// ---------------------------------------------------------------- 天空
function makeSky() {
  const geo = new THREE.SphereGeometry(380, 32, 16);
  const mat = new THREE.ShaderMaterial({
    side: THREE.BackSide, depthWrite: false, fog: false,
    uniforms: {
      top: { value: new THREE.Color(0x05070d) }, horizon: { value: new THREE.Color(0x1a2230) },
      moonDir: { value: new THREE.Vector3(-0.5, 0.45, -0.75).normalize() }, moonColor: { value: new THREE.Color(0xf4ecd8) },
      moonSize: { value: 0.035 }, time: { value: 0 }, cloudColor: { value: new THREE.Color(0x2a3040) }, flash: { value: 0 }, eclipse: { value: 0 },
    },
    vertexShader: `varying vec3 vDir; void main(){ vDir = normalize(position); gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0); gl_Position.z = gl_Position.w; }`,
    fragmentShader: `
      uniform vec3 top; uniform vec3 horizon; uniform vec3 moonDir; uniform vec3 moonColor; uniform float moonSize; uniform float time; uniform vec3 cloudColor; uniform float flash; uniform float eclipse;
      varying vec3 vDir;
      float hash(vec2 p){ return fract(sin(dot(p, vec2(127.1,311.7))) * 43758.5453); }
      float noise(vec2 p){ vec2 i=floor(p), f=fract(p); vec2 u=f*f*(3.0-2.0*f);
        return mix(mix(hash(i),hash(i+vec2(1,0)),u.x), mix(hash(i+vec2(0,1)),hash(i+vec2(1,1)),u.x), u.y); }
      float fbm(vec2 p){ float v=0.0, a=0.5; for(int i=0;i<5;i++){ v+=a*noise(p); p*=2.03; a*=0.5; } return v; }
      void main(){
        vec3 d = normalize(vDir);
        float h = clamp(d.y, -0.2, 1.0);
        vec3 col = mix(horizon, top, pow(max(h,0.0), 0.55));
        // 星
        vec2 sp = d.xz / (d.y + 1.2) * 180.0;
        vec2 sc = floor(sp * 1.7), sf = fract(sp * 1.7) - 0.5;
        float sh = hash(sc);
        vec2 so = vec2(hash(sc + 3.1), hash(sc + 7.7)) * 0.5 - 0.25;
        float st = step(0.982, sh) * smoothstep(0.16, 0.02, length(sf - so)) * smoothstep(0.05, 0.35, d.y);
        st *= (0.35 + 0.65 * hash(sc + 1.3)) * (0.75 + 0.25 * sin(time * 2.0 + sh * 900.0));
        col += st * 0.42 * vec3(0.8,0.86,1.0);
        // 月亮 + 光晕
        float md = dot(d, moonDir);
        float disk = smoothstep(cos(moonSize * 1.04), cos(moonSize * 0.96), md);
        float crater = fbm(d.xy * 160.0) * 0.28;
        // 日食般的血月：暗盘 + 日冕环
        float ang = acos(clamp(md, -1.0, 1.0));
        float cq = (ang - moonSize) / (moonSize * 0.14);
        float corona = exp(-cq * cq) + exp(-max(ang - moonSize, 0.0) / (moonSize * 0.9)) * 0.35 * step(moonSize, ang);
        vec3 moonCol = mix(moonColor * (1.05 - crater), moonColor * 0.05 * (1.0 + crater), eclipse);
        col = mix(col, moonCol, disk);
        col += moonColor * corona * eclipse * 1.7;
        col += (moonColor * pow(max(md, 0.0), 900.0) * 0.5 + moonColor * pow(max(md,0.0), 60.0) * 0.06) * (1.0 - eclipse * 0.7);
        // 流云
        vec2 cp = d.xz / max(d.y + 0.15, 0.05) * 1.6 + vec2(time * 0.01, time * 0.004);
        float c = smoothstep(0.45, 0.85, fbm(cp));
        float lit = pow(max(md,0.0), 6.0);
        col = mix(col, cloudColor + moonColor * lit * 0.15, c * 0.75 * smoothstep(0.0, 0.25, d.y));
        col += vec3(0.55, 0.6, 0.8) * flash * (0.25 + 1.2 * c) * smoothstep(-0.05, 0.3, d.y);
        gl_FragColor = vec4(col * 1.7, 1.0);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`,
  });
  const m = new THREE.Mesh(geo, mat);
  m.renderOrder = -10;
  m.frustumCulled = false;
  return m;
}

// 全局布光增益：各章氛围只写相对值
export const LIGHT = { hemi: 2.4, moon: 1.9, env: 2.1, sky: 1.7 };

export class World {
  constructor(scene, opts = {}) {
    this.scene = scene;
    this.env = opts.env || null;
    this.wetU = { value: 0.15 };
    this.shadowExtent = 28;
    this.obstacles = [];
    this.spawnPoints = [];
    this.animated = [];   // { update(dt,t) }
    this.chapterSets = {};
    this.camBoxes = [];   // 仅用于相机遮挡的体积（屋檐等）
    this.time = 0;
    this.build();
  }

  addObstacleBox(objOrBox, pad = 0) {
    let box;
    if (objOrBox.isBox3) box = objOrBox.clone();
    else { objOrBox.updateWorldMatrix(true, true); box = new THREE.Box3().setFromObject(objOrBox); }
    box.min.x -= pad; box.min.z -= pad; box.max.x += pad; box.max.z += pad;
    this.obstacles.push(box);
    return box;
  }
  boxAt(x, z, w, d, h = 3) {
    return this.addObstacleBox(new THREE.Box3(new THREE.Vector3(x - w / 2, 0, z - d / 2), new THREE.Vector3(x + w / 2, h, z + d / 2)));
  }

  build() {
    const scene = this.scene;
    scene.fog = new HeightFog(0x0c1018, 0.018);
    this.sky = makeSky();
    this.sky.userData.dynamic = true;
    scene.add(this.sky);
    scene.background = new THREE.Color(0x0c1018);

    this.hemi = new THREE.HemisphereLight(0x8aa0c8, 0x2a2418, 0.75);
    scene.add(this.hemi);
    // 玩家身周极弱的补光，避免逆光面死黑
    this.bounce = new THREE.PointLight(0xb7cdee, 2.2, 6, 1.65);
    scene.add(this.bounce);
    this.moon = new THREE.DirectionalLight(0xc8d8ff, 1.35);
    this.moon.position.copy(MOON_DIR).multiplyScalar(70);
    this.moon.castShadow = true;
    this.moon.shadow.mapSize.set(2048, 2048);
    const sc = this.moon.shadow.camera;
    sc.left = -this.shadowExtent; sc.right = this.shadowExtent; sc.top = this.shadowExtent; sc.bottom = -this.shadowExtent; sc.near = 1; sc.far = 170;
    this.moon.shadow.bias = -0.0004;
    this.moon.shadow.normalBias = 0.025;
    scene.add(this.moon);
    scene.add(this.moon.target);
    this.rim = new THREE.DirectionalLight(0x90a4d8, 0.95);
    this.rim.position.set(30, 10, 40);
    scene.add(this.rim);

    // 建筑、器物、地面来自 Blender 关卡（见 level.js），此处只搭建大气与特效层
    this.level = new Level(this);
    this.buildPaperMoney();
    this.buildOuterScenery();
    this.buildMist();
    this.buildGhostFires();
    this.buildBamboo();      // 第二章专属
    this.buildEmbers();      // 第三章专属
    this.buildGate();        // 第三、四章：鬼门
    this.buildRain();        // 第二章：夜雨
  }

  modelJobs() { return this.level.jobs(); }

  // 关卡模型就绪后：布置碰撞、出生点、灯火、荒草
  buildKit() {
    this.level.build();
    this.buildGrass();
    if (this.ambience) this.setAmbience(this.ambience);
  }

  buildPaperMoney() {
    const tex = canvasTexture(32, 32, (g) => { g.fillStyle = '#e8dcb0'; g.fillRect(0, 0, 32, 32); g.strokeStyle = '#a08030'; g.lineWidth = 3; g.beginPath(); g.arc(16, 16, 8, 0, Math.PI * 2); g.stroke(); g.fillStyle = '#a08030'; g.fillRect(12, 12, 8, 8); g.clearRect(14, 14, 4, 4); });
    const mat = new THREE.MeshStandardMaterial({ map: tex, color: 0x7a735f, side: THREE.DoubleSide, roughness: 1 });
    const matFall = mat.clone(); matFall.color.set(0x35322a);
    const geo = new THREE.PlaneGeometry(0.105, 0.105);
    const n = 460;
    const inst = new THREE.InstancedMesh(geo, mat, n);
    const m = new THREE.Matrix4(), q = new THREE.Quaternion(), e = new THREE.Euler();
    for (let i = 0; i < n; i++) {
      const a = Math.random() * Math.PI * 2, r = Math.random() * (ARENA_HALF - 2);
      e.set(-Math.PI / 2 + (Math.random() - 0.5) * 0.3, 0, Math.random() * 6);
      q.setFromEuler(e);
      m.compose(V(Math.cos(a) * r, 0.02 + Math.random() * 0.01, Math.sin(a) * r), q, V(1, 1, 1));
      inst.setMatrixAt(i, m);
    }
    inst.receiveShadow = true;
    this.scene.add(inst);
    // 飘落纸钱
    const fall = new THREE.InstancedMesh(geo, matFall, 40);
    const st = [];
    for (let i = 0; i < 40; i++) st.push({ p: V((Math.random() - 0.5) * 60, Math.random() * 14, (Math.random() - 0.5) * 60), r: Math.random() * 6, s: 0.3 + Math.random() * 0.4 });
    this.scene.add(fall);
    this.animated.push({ update: (dt, t) => {
      for (let i = 0; i < st.length; i++) {
        const o = st[i];
        o.p.y -= dt * o.s; o.p.x += Math.sin(t * 0.7 + i) * dt * 0.6; o.r += dt * 2;
        if (o.p.y < 0) { o.p.y = 14; o.p.x = (Math.random() - 0.5) * 60; o.p.z = (Math.random() - 0.5) * 60; }
        e.set(o.r, o.r * 0.7, o.r * 0.3); q.setFromEuler(e);
        m.compose(o.p, q, V(1, 1, 1)); fall.setMatrixAt(i, m);
      }
      fall.instanceMatrix.needsUpdate = true;
    } });
  }

  // 墙外远景：树影 + 远山
  buildOuterScenery() {
    // 三种随机种子的松树轮流排布，避免林线重复；略微倾斜、高矮不一
    const mat = new THREE.MeshLambertMaterial({
      color: 0x18251e, map: pineBranchMap(), alphaTest: .34, side: THREE.DoubleSide,
    });
    const variants = [pineGeometry(11), pineGeometry(23), pineGeometry(47)];
    const n = 114;
    const insts = variants.map((g) => new THREE.InstancedMesh(g, mat, Math.ceil(n / variants.length)));
    const counts = insts.map(() => 0);
    const m = new THREE.Matrix4(), q = new THREE.Quaternion(), e = new THREE.Euler();
    for (let i = 0; i < n; i++) {
      const a = (i / n) * Math.PI * 2 + Math.random() * 0.05;
      const r = ARENA_HALF + 5 + Math.random() * 18;
      const s = 0.85 + Math.random() * 0.8 + (r - ARENA_HALF - 5) / 18 * 0.35;
      e.set((Math.random() - 0.5) * 0.08, Math.random() * 6.28, (Math.random() - 0.5) * 0.08);
      m.compose(V(Math.cos(a) * r, 0, Math.sin(a) * r), q.setFromEuler(e), V(s, s * (0.85 + Math.random() * 0.45), s));
      const v = i % variants.length;
      insts[v].setMatrixAt(counts[v]++, m);
    }
    insts.forEach((inst, v) => { inst.count = counts[v]; this.scene.add(inst); });
    // 远山剪影
    const pos = [];
    const seg = 420;
    for (let i = 0; i <= seg; i++) {
      const a = (i / seg) * Math.PI * 2;
      const h = 30 + Math.sin(a * 3) * 12 + Math.sin(a * 7 + 1) * 8 + Math.sin(a * 13) * 4 + Math.sin(a*41)*1.6 + Math.sin(a*113)*.8;
      const r = 200;
      pos.push(Math.cos(a) * r, -5, Math.sin(a) * r, Math.cos(a) * r, h, Math.sin(a) * r);
    }
    const idx = [];
    for (let i = 0; i < seg; i++) { const a = i * 2; idx.push(a, a + 1, a + 2, a + 1, a + 3, a + 2); }
    const mg = new THREE.BufferGeometry();
    mg.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
    mg.setIndex(idx);
    this.mountains = new THREE.Mesh(mg, new THREE.MeshBasicMaterial({ color: 0x0a0e16, side: THREE.DoubleSide, fog: true }));
    this.scene.add(this.mountains);
  }

  buildMist() {
    const tex = softDotTexture('rgba(190,200,215,0.55)', 'rgba(190,200,215,0)');
    this.mist = [];
    for (let i = 0; i < 26; i++) {
      const sp = new THREE.Sprite(new THREE.SpriteMaterial({ map: tex, transparent: true, depthWrite: false, opacity: 0.07, fog: true }));
      const a = Math.random() * Math.PI * 2, r = Math.random() * ARENA_HALF;
      sp.position.set(Math.cos(a) * r, 0.9, Math.sin(a) * r);
      sp.scale.set(12 + Math.random() * 8, 3, 1);
      sp.userData.v = V((Math.random() - 0.5) * 0.6, 0, (Math.random() - 0.5) * 0.6);
      this.scene.add(sp);
      this.mist.push(sp);
    }
    this.animated.push({ update: (dt) => {
      for (const s of this.mist) {
        s.position.addScaledVector(s.userData.v, dt);
        if (Math.abs(s.position.x) > ARENA_HALF) s.userData.v.x *= -1;
        if (Math.abs(s.position.z) > ARENA_HALF) s.userData.v.z *= -1;
      }
    } });
  }

  buildGhostFires() {
    const tex = softDotTexture('rgba(120,200,255,1)', 'rgba(60,120,255,0)');
    this.ghostFires = [];
    for (let i = 0; i < 12; i++) {
      const sp = new THREE.Sprite(new THREE.SpriteMaterial({ map: tex, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, color: 0x9fd8ff }));
      const home = V(-25 + (Math.random() - 0.5) * 16, 0.8 + Math.random(), 24 + (Math.random() - 0.5) * 14);
      if (i >= 8) home.set((Math.random() - 0.5) * 60, 1, (Math.random() - 0.5) * 60);
      sp.userData.home = home;
      sp.scale.setScalar(0.5);
      this.scene.add(sp);
      this.ghostFires.push(sp);
    }
    this.animated.push({ update: (dt, t) => {
      this.ghostFires.forEach((s, i) => {
        const h = s.userData.home;
        s.position.set(h.x + Math.sin(t * 0.5 + i) * 1.5, h.y + Math.sin(t * 1.3 + i * 2) * 0.4, h.z + Math.cos(t * 0.4 + i) * 1.5);
        s.material.opacity = 0.55 + Math.sin(t * 5 + i) * 0.25;
      });
    } });
  }


  // 鬼门：悬于义庄大殿之后的巨大魂环，漩涡吞吐阴气
  buildGate() {
    const g = new THREE.Group();
    const stone = new THREE.MeshStandardMaterial({ color: 0x1a1218, roughness: 0.55, metalness: 0.25, emissive: 0x4a0a2a, emissiveIntensity: 1.3 });
    const ring = new THREE.Mesh(new THREE.TorusGeometry(7.2, 0.6, 18, 72), stone);
    g.add(ring);
    // 环上符文骨刺
    const runeMat = new THREE.SpriteMaterial({ map: softDotTexture('rgba(255,140,220,1)', 'rgba(160,40,255,0)'), blending: THREE.AdditiveBlending, depthWrite: false, transparent: true });
    const runes = [];
    for (let i = 0; i < 24; i++) {
      const a = (i / 24) * Math.PI * 2;
      const sp = new THREE.Mesh(new THREE.ConeGeometry(0.22, 1.3 + (i % 3) * 0.5, 6), stone);
      sp.position.set(Math.cos(a) * 7.9, Math.sin(a) * 7.9, 0);
      sp.rotation.z = a - Math.PI / 2;
      g.add(sp);
      const r = new THREE.Sprite(runeMat.clone());
      r.position.set(Math.cos(a + 0.13) * 7.2, Math.sin(a + 0.13) * 7.2, 0.62);
      r.scale.setScalar(0.9);
      r.userData.ph = i * 0.7;
      g.add(r); runes.push(r);
    }
    this.gateU = { time: { value: 0 }, cA: { value: new THREE.Color(0xb02a48) }, cB: { value: new THREE.Color(0x1c0838) }, power: { value: 1 } };
    const portal = new THREE.Mesh(new THREE.CircleGeometry(6.8, 96), new THREE.ShaderMaterial({
      uniforms: this.gateU, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide, fog: false,
      vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0); }',
      fragmentShader: `
        uniform float time; uniform vec3 cA; uniform vec3 cB; uniform float power; varying vec2 vUv;
        float h(vec2 p){ return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
        float n(vec2 p){ vec2 i = floor(p), f = fract(p); vec2 u = f*f*(3.0-2.0*f); return mix(mix(h(i), h(i+vec2(1,0)), u.x), mix(h(i+vec2(0,1)), h(i+vec2(1,1)), u.x), u.y); }
        void main(){
          vec2 p = vUv * 2.0 - 1.0; float r = length(p); if (r > 1.0) discard;
          float a = atan(p.y, p.x);
          float sw = a * 3.0 + time * 0.9 - log(r + 0.02) * 4.0;
          float v = n(vec2(sw, r * 6.0 - time * 1.4)) * 0.6 + n(vec2(sw * 2.0 + 3.0, r * 12.0 - time * 2.4)) * 0.4;
          float core = smoothstep(0.55, 0.0, r);
          float arm = pow(v, 2.2);
          vec3 col = mix(cB, cA, arm) * (0.25 + arm * 1.9) + vec3(1.0, 0.72, 0.70) * core * core * core * 1.1;
          col *= 0.75 + 0.25 * sin(time * 1.7 + r * 9.0);
          float alpha = smoothstep(1.0, 0.80, r) * (0.30 + 0.70 * arm) * power;
          gl_FragColor = vec4(col * alpha, alpha);
        }`,
    }));
    g.add(portal);
    // 锁魂链：自环垂向地面
    const chainMat = new THREE.MeshStandardMaterial({ color: 0x5a5a66, metalness: 0.9, roughness: 0.35, emissive: 0x1a0a2a });
    const link = new THREE.TorusGeometry(0.16, 0.045, 5, 10);
    for (const [ax, len] of [[-5.6, 14], [5.6, 14], [-2.5, 17], [2.5, 17]]) {
      const n = Math.floor(len / 0.26);
      const inst = new THREE.InstancedMesh(link, chainMat, n);
      const m = new THREE.Matrix4(), q = new THREE.Quaternion();
      for (let i = 0; i < n; i++) {
        q.setFromEuler(new THREE.Euler(0, (i % 2) * Math.PI / 2, Math.PI / 2));
        m.compose(V(ax + Math.sin(i * 0.08) * 0.3, -6.2 - i * 0.26, 2 + i * 0.12), q, V(1, 1, 1));
        inst.setMatrixAt(i, m);
      }
      g.add(inst);
    }
    const glow = new THREE.PointLight(0xc040ff, 60, 60, 1.6);
    glow.position.set(0, 0, 4);
    g.add(glow);
    g.position.set(0, 15, -ARENA_HALF - 4);
    g.visible = false;
    g.userData.dynamic = true;
    this.scene.add(g);
    this.chapterSets.gate = g;
    this.animated.push({ update: (dt, t) => {
      if (!g.visible) return;
      this.gateU.time.value = t;
      ring.rotation.z = t * 0.05;
      for (const r of runes) r.material.opacity = (0.45 + 0.55 * Math.max(0, Math.sin(t * 2.2 + r.userData.ph))) * this.gateU.power.value;
      glow.intensity = 50 + Math.sin(t * 3) * 12;
    } });
  }

  // 夜雨：GPU 线段雨丝，随相机平铺环绕（零 CPU 开销）
  buildRain() {
    const N = 3200;
    const pos = new Float32Array(N * 2 * 3);
    const seed = new Float32Array(N * 2 * 4);
    for (let i = 0; i < N; i++) {
      const sx = Math.random(), sz = Math.random(), sp = 0.85 + Math.random() * 0.4, ph = Math.random();
      for (let k = 0; k < 2; k++) {
        const j = i * 2 + k;
        pos[j * 3 + 1] = k;
        seed[j * 4] = sx; seed[j * 4 + 1] = sz; seed[j * 4 + 2] = sp; seed[j * 4 + 3] = ph;
      }
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    geo.setAttribute('seed', new THREE.BufferAttribute(seed, 4));
    this.rainU = { time: { value: 0 }, center: { value: new THREE.Vector3() }, color: { value: new THREE.Color(0xa8c0d0) } };
    const mat = new THREE.ShaderMaterial({
      uniforms: this.rainU, transparent: true, depthWrite: false,
      vertexShader: `
        attribute vec4 seed; uniform float time; uniform vec3 center; varying float vA;
        void main(){
          float B = 44.0, H = 22.0;
          vec2 xz = mod(seed.xy * B - center.xz + time * vec2(1.2, 0.4), B) - B * 0.5 + center.xz;
          float y = mod(seed.w * H - time * 17.0 * seed.z, H) + max(0.0, center.y - 8.0);
          vec3 p = vec3(xz.x + position.y * 0.07, y + position.y * 0.62, xz.y + position.y * 0.02);
          vec4 mv = modelViewMatrix * vec4(p, 1.0);
          vA = (0.15 + 0.4 * position.y) * smoothstep(40.0, 4.0, -mv.z);
          gl_Position = projectionMatrix * mv;
        }`,
      fragmentShader: 'uniform vec3 color; varying float vA; void main(){ gl_FragColor = vec4(color, vA); }',
    });
    const rain = new THREE.LineSegments(geo, mat);
    rain.frustumCulled = false;
    rain.visible = false;
    rain.userData.dynamic = true;
    this.scene.add(rain);
    this.chapterSets.rain = rain;
  }

  // 天际闪电
  lightning(power = 1) {
    this.flashT = 0.45;
    this.flashPow = power;
  }

  // 两套氛围之间插值（黎明过渡），不重建环境贴图
  blendAmbience(A, B, k) {
    const lerpC = (a, b) => new THREE.Color(a).lerp(new THREE.Color(b), k).getHex();
    const lerpN = (a, b) => (a ?? 0) + ((b ?? 0) - (a ?? 0)) * k;
    const o = { ...B };
    for (const key of ['skyTop', 'skyHorizon', 'moonColor', 'moonLight', 'fog', 'hemiSky', 'hemiGround', 'cloud', 'ghostFire', 'mist', 'mountain']) o[key] = lerpC(A[key] ?? 0x000000, B[key] ?? 0x000000);
    for (const key of ['moonIntensity', 'moonSize', 'fogDensity', 'hemi', 'wet']) o[key] = lerpN(A[key], B[key]);
    o.sets = k < 0.5 ? A.sets : B.sets;
    this.setAmbience(o, { skipEnv: true });
  }


  // 荒草：墙根、坟地、石缝里的野草丛（实例化十字面片，顶点着色器随风摇摆）
  buildGrass() {
    const tex = canvasTexture(512, 512, (g, w, h) => {
      g.clearRect(0, 0, w, h);
      // 单片草叶：根宽梢尖、黄绿相间、弯垂
      for (let i = 0; i < 44; i++) {
        const x0 = w / 2 + (Math.random() - 0.5) * w * 0.7, lean = (Math.random() - 0.5) * w * 0.62, ht = h * (0.30 + Math.pow(Math.random(), 0.8) * 0.66);
        const v = 46 + Math.random() * 66, dry = Math.random();
        g.fillStyle = dry > 0.62 ? `rgb(${v * 1.35},${v * 1.18},${v * 0.66})` : `rgb(${v * 0.74},${v * 0.95},${v * 0.46})`;
        const b = 3.2 + Math.random() * 3.4, mx = x0 + lean * 0.22, my = h - ht * 0.62, ex = x0 + lean, ey = h - ht;
        g.beginPath(); g.moveTo(x0 - b, h); g.quadraticCurveTo(mx - b * 0.7, my, ex, ey); g.quadraticCurveTo(mx + b * 0.7, my + 6, x0 + b, h); g.fill();
      }
    });
    tex.wrapS = tex.wrapT = THREE.ClampToEdgeWrapping;
    const a = new THREE.PlaneGeometry(0.9, 0.7); a.translate(0, 0.35, 0);
    const b = a.clone(); b.rotateY(Math.PI / 2);
    const c = a.clone(); c.rotateY(Math.PI / 4);
    const geo = mergeGeometries([a, b, c]);
    // 法线朝上：草和地面受光一致，不会出现一面黑一面白的硬边
    { const nn = geo.getAttribute('normal'); for (let i = 0; i < nn.count; i++) nn.setXYZ(i, 0, 1, 0); }
    this.grassU = { uTime: { value: 0 }, uWind: { value: 1 } };
    const mat = new THREE.MeshStandardMaterial({ map: tex, alphaTest: 0.35, side: THREE.DoubleSide, roughness: 0.95, color: 0xffffff });
    mat.onBeforeCompile = (sh) => {
      Object.assign(sh.uniforms, this.grassU);
      sh.vertexShader = sh.vertexShader
        .replace('#include <common>', '#include <common>\nuniform float uTime; uniform float uWind;')
        .replace('#include <begin_vertex>', `#include <begin_vertex>
#ifdef USE_INSTANCING
  vec2 gp = instanceMatrix[3].xz;
#else
  vec2 gp = vec2(0.0);
#endif
  float gk = max(0.0, transformed.y) / 0.7;
  float gw = sin(uTime * 1.6 + gp.x * 0.35 + gp.y * 0.21) * 0.6 + sin(uTime * 3.7 + gp.x * 1.3) * 0.25;
  transformed.x += gw * 0.14 * gk * gk * uWind;
  transformed.z += cos(uTime * 1.3 + gp.y * 0.3) * 0.06 * gk * gk * uWind;`);
    };
    mat.customProgramCacheKey = () => 'grass-v1';
    const N = 3600;
    const inst = new THREE.InstancedMesh(geo, mat, N);
    const m = new THREE.Matrix4(), q = new THREE.Quaternion(), col = new THREE.Color();
    let n = 0;
    const L = ARENA_HALF;
    const blocked = (x, z) => this.obstacles.some((bx) => x > bx.min.x - 0.3 && x < bx.max.x + 0.3 && z > bx.min.z - 0.3 && z < bx.max.z + 0.3);
    const put = (x, z, sc = 1) => {
      if (n >= N || blocked(x, z)) return;
      q.setFromAxisAngle(V(0, 1, 0), Math.random() * Math.PI);
      const s = sc * (0.7 + Math.random() * 0.7);
      m.compose(V(x, 0, z), q, V(s, s * (0.8 + Math.random() * 0.5), s));
      inst.setMatrixAt(n, m);
      inst.setColorAt(n, col.setHSL(0.17 + Math.random() * 0.08, 0.35 + Math.random() * 0.2, 0.42 + Math.random() * 0.20));
      n++;
    };
    // 墙根一圈
    for (let i = 0; i < 1500; i++) {
      const side = i % 4, along = (Math.random() - 0.5) * (L * 2 - 1), d = L - 0.5 - Math.pow(Math.random(), 1.5) * 7.5;
      if (side === 0) put(along, -d); else if (side === 1) { if (Math.abs(along) > 4.5) put(along, d); } else if (side === 2) put(-d, along); else put(d, along);
    }
    // 坟地（西南）
    for (let i = 0; i < 900; i++) put(-35 + Math.random() * 21, 14 + Math.random() * 21, 1.1);
    // 石缝里零星的草
    for (let i = 0; i < 170; i++) {
      const x = (Math.random() - 0.5) * 54, z = (Math.random() - 0.5) * 52 + 4;
      if (Math.abs(x) < 2) continue;
      for (let k = 0; k < 2; k++) put(x + (Math.random() - .5) * .6, z + (Math.random() - .5) * .24, .14 + Math.random() * .30);
    }
    inst.count = n;
    inst.receiveShadow = true;
    inst.instanceMatrix.needsUpdate = true;
    if (inst.instanceColor) inst.instanceColor.needsUpdate = true;
    inst.userData.dynamic = true;
    this.scene.add(inst);
    this.grass = inst;
    this.grassMat = mat;
  }

  // 第二章：竹林环绕
  buildBamboo() {
    const g = new THREE.Group();
// 竹竿：逐节鼓起的车削体，节下一圈白霜，越往上越细越黄
    const prof = [], shade = [];
    const H = 9, nodes = 21;
    for (let i = 0; i <= nodes; i++) {
      const y = (i / nodes) * H, r = 0.058 * (1 - 0.55 * (i / nodes));
      for (const [dy, k, c] of [[-0.022, 1, 1.25], [-0.004, 1.16, 0.62], [0.010, 1.13, 0.5], [0.030, 0.97, 0.85]]) { prof.push(new THREE.Vector2(r * k, Math.max(0, y + dy))); shade.push(c); }
    }
    const stem = new THREE.LatheGeometry(prof, 8);
    const sc = new Float32Array(stem.attributes.position.count * 3), P = prof.length;
    for (let i = 0; i < stem.attributes.position.count; i++) {
      const j = i % P, up = j / P, v = shade[j] * (0.9 + 0.2 * Math.sin(i * 12.9));
      sc[i * 3] = v * (0.75 + up * 0.5); sc[i * 3 + 1] = v; sc[i * 3 + 2] = v * (0.8 - up * 0.2) * (shade[j] > 1 ? 1.4 : 1);
    }
    stem.setAttribute('color', new THREE.BufferAttribute(sc, 3));
    const stemMat = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.42, envMapIntensity: 0.6 });
    const stems = new THREE.InstancedMesh(stem, stemMat, 220);
    // 竹叶：一枝垂下的披针形叶簇
    const leafTex = canvasTexture(512, 512, (gg) => {
      const R = (a, b) => a + Math.random() * (b - a);
      for (let b = 0; b < 5; b++) {
        const x0 = 256, y0 = 40, x1 = R(60, 450), y1 = R(300, 440);
        gg.strokeStyle = '#4a4a26'; gg.lineWidth = 3; gg.beginPath(); gg.moveTo(x0, y0); gg.quadraticCurveTo(x0, (y0 + y1) / 2 - 60, x1, y1); gg.stroke();
        for (let i = 2; i < 11; i++) {
          const t = i / 11, x = (1 - t) ** 2 * x0 + 2 * t * (1 - t) * x0 + t * t * x1, y = (1 - t) ** 2 * y0 + 2 * t * (1 - t) * ((y0 + y1) / 2 - 60) + t * t * y1;
          for (const sd of [-1, 1]) {
            gg.save(); gg.translate(x, y); gg.rotate(sd * R(0.35, 1.05)); const l = R(60, 105), w = R(6, 10);
            const g2 = gg.createLinearGradient(0, 0, 0, l), h = R(74, 100), li = R(17, 32);
            g2.addColorStop(0, `hsl(${h},38%,${li}%)`); g2.addColorStop(1, `hsl(${h - 24},42%,${li + 9}%)`);
            gg.fillStyle = g2; gg.beginPath(); gg.moveTo(0, 0); gg.quadraticCurveTo(w, l * 0.35, 0, l); gg.quadraticCurveTo(-w, l * 0.35, 0, 0); gg.fill(); gg.restore();
          }
        }
      }
    });
    const leafGeo = new THREE.PlaneGeometry(2.0, 2.0); leafGeo.translate(0, -0.75, 0);
    const leaves = new THREE.InstancedMesh(leafGeo, new THREE.MeshStandardMaterial({ map: leafTex, alphaTest: 0.35, side: THREE.DoubleSide, roughness: 0.7 }), 1300);
    const tone = new THREE.Color(), culm = (mesh, i) => mesh.setColorAt(i, Math.random() < 0.18 ? tone.setHSL(0.13, 0.35, 0.22 + Math.random() * 0.08) : tone.setHSL(0.22 + Math.random() * 0.06, 0.36, 0.12 + Math.random() * 0.09));
    const m = new THREE.Matrix4(); let k = 0, kl = 0;
    const place = (x, z) => {
      const s = 0.7 + Math.random() * 0.6;
      m.compose(V(x, 0, z), new THREE.Quaternion().setFromEuler(new THREE.Euler((Math.random() - 0.5) * 0.12, 0, (Math.random() - 0.5) * 0.12)), V(1, s, 1));
      culm(stems, k); stems.setMatrixAt(k++, m);
      foliage(x, z, s, 4);
    };
    const foliage = (x, z, s, n) => {
      for (let j = 0; j < n; j++) {
        const a = Math.random() * 6.283, y = (3.6 + (j / n) * 5.2) * s, w = 0.75 + Math.random() * 0.5;
        m.compose(V(x + Math.sin(a) * 0.35, y + 0.5, z + Math.cos(a) * 0.35), new THREE.Quaternion().setFromEuler(new THREE.Euler(-0.45 - Math.random() * 0.4, a, 0, 'YXZ')), V(w, w, w));
        leaves.setMatrixAt(kl++, m);
      }
    };
    for (let i = 0; i < 220; i++) {
      const side = i % 4;
      const along = (Math.random() - 0.5) * ARENA_HALF * 2;
      const depth = 1.5 + Math.random() * 5;
      if (side === 0) place(along, -ARENA_HALF - depth);
      else if (side === 1) place(along, ARENA_HALF + depth);
      else if (side === 2) place(-ARENA_HALF - depth, along);
      else place(ARENA_HALF + depth, along);
    }
    stems.count = k;
    g.add(stems, leaves);
    // 场内几丛
    const inner = new THREE.InstancedMesh(stem, stems.material, 40);
    let ki = 0;
    for (const [cx, cz] of [[-24, -20], [24, 21], [-11.5, 22], [24.5, -23]]) {
      for (let i = 0; i < 10; i++) {
        const bx = cx + (Math.random() - 0.5) * 2.0, bz = cz + (Math.random() - 0.5) * 2.0, bs = 0.5 + Math.random() * 0.5;
        m.compose(V(bx, 0, bz), new THREE.Quaternion().setFromEuler(new THREE.Euler((bz - cz) * 0.05, 0, (cx - bx) * 0.05)), V(1, bs, 1));
        culm(inner, ki); inner.setMatrixAt(ki++, m);
        foliage(bx + (bx - cx) * 0.25, bz + (bz - cz) * 0.25, bs, 5);
      }
      this.chapterObstacle ??= {};
      (this.chapterObstacle.bamboo ??= []).push(new THREE.Box3(V(cx - 1.3, 0, cz - 1.3), V(cx + 1.3, 5, cz + 1.3)));
    }
    leaves.count = kl;
    inner.castShadow = true;
    g.add(inner);
    g.visible = false;
    g.userData.dynamic = true;
    this.scene.add(g);
    this.chapterSets.bamboo = g;
  }

  // 第三章：余烬与血月
  buildEmbers() {
    const n = 400;
    const geo = new THREE.BufferGeometry();
    const pos = new Float32Array(n * 3);
    const spd = new Float32Array(n);
    for (let i = 0; i < n; i++) { pos[i * 3] = (Math.random() - 0.5) * 80; pos[i * 3 + 1] = Math.random() * 20; pos[i * 3 + 2] = (Math.random() - 0.5) * 80; spd[i] = 0.5 + Math.random() * 1.5; }
    geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    const pts = new THREE.Points(geo, new THREE.PointsMaterial({ color: 0xff7a30, size: 0.12, map: softDotTexture(), transparent: true, depthWrite: false, blending: THREE.AdditiveBlending }));
    pts.visible = false;
    this.scene.add(pts);
    this.chapterSets.embers = pts;
    this.animated.push({ update: (dt, t) => {
      if (!pts.visible) return;
      for (let i = 0; i < n; i++) {
        pos[i * 3 + 1] += spd[i] * dt;
        pos[i * 3] += Math.sin(t + i) * dt * 0.4;
        if (pos[i * 3 + 1] > 20) pos[i * 3 + 1] = 0;
      }
      geo.attributes.position.needsUpdate = true;
    } });
    // 地裂熔光
    const crackTex = new THREE.TextureLoader().load(import.meta.env.BASE_URL + 'textures/cracks.webp');
    crackTex.wrapS = crackTex.wrapT = THREE.RepeatWrapping; crackTex.repeat.set(4, 4); crackTex.colorSpace = THREE.SRGBColorSpace; crackTex.anisotropy = 8;
    const cracks = new THREE.Mesh(new THREE.PlaneGeometry(ARENA_HALF * 2, ARENA_HALF * 2), new THREE.MeshBasicMaterial({ map: crackTex, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, color: new THREE.Color(1.9, 1.5, 1.3), polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 }));
    cracks.rotation.x = -Math.PI / 2; cracks.position.y = 0.035;
    cracks.visible = false;
    cracks.userData.dynamic = true;
    this.scene.add(cracks);
    this.chapterSets.cracks = cracks;
    this.animated.push({ update: (dt, t) => { if (cracks.visible) cracks.material.opacity = 0.55 + Math.sin(t * 1.5) * 0.25; } });
  }

  // ---------------- 章节氛围
  setAmbience(a, opt = {}) {
    if (!a) return;
    const u = this.sky.material.uniforms;
    u.top.value.set(a.skyTop); u.horizon.value.set(a.skyHorizon);
    u.moonColor.value.set(a.moonColor); u.moonSize.value = a.moonSize ?? 0.035;
    u.cloudColor.value.set(a.cloud ?? 0x2a3040);
    u.eclipse.value = a.eclipse ?? 0;
    this.scene.fog.color.set(a.fog);
    this.scene.fog.density = a.fogDensity * 0.72;
    this.scene.background.set(a.fog);
    this.hemi.color.set(a.hemiSky); this.hemi.groundColor.set(a.hemiGround); this.hemi.intensity = a.hemi * LIGHT.hemi;
    this.moon.color.set(a.moonLight); this.moon.intensity = a.moonIntensity * LIGHT.moon;
    this.mountains.material.color.set(a.mountain ?? 0x0a0e16);
    for (const k in this.chapterSets) this.chapterSets[k].visible = (a.sets || []).includes(k);
    // 章节专属碰撞
    this.obstacles = this.obstacles.filter((b) => !b.userData?.chapter);
    for (const set of a.sets || []) {
      for (const b of (this.chapterObstacle?.[set] || [])) { b.userData = { chapter: true, soft: set === 'bamboo' }; this.obstacles.push(b); }
    }
    for (const gf of this.ghostFires) gf.material.color.set(a.ghostFire ?? 0x9fd8ff);
    for (const m of this.mist) m.material.color.set(a.mist ?? 0xffffff);
    if (this.grassMat) { this.grassMat.color.set(a.grass ?? 0xffffff); this.grassU.uWind.value = a.rain ? 1.8 : 1; }
    this.wetU.value = a.wet ?? 0.15;
    if (this.chapterSets.rain) this.chapterSets.rain.visible = !!a.rain;
    this.baseMoon = a.moonIntensity * LIGHT.moon; this.baseHemi = a.hemi * LIGHT.hemi;
    if (this.env && !opt.skipEnv) {
      this.scene.environment = this.env.get(a);
      this.scene.environmentIntensity = (a.envIntensity ?? 0.6) * LIGHT.env;
    }
    this.level.setAmbience(a);
    this.ambience = a;
  }

  // 阴影相机跟随焦点（按阴影贴图像素对齐，避免移动时阴影闪烁）
  setShadowExtent(ext) {
    this.shadowExtent = ext;
    const sc = this.moon.shadow.camera;
    sc.left = -ext; sc.right = ext; sc.top = ext; sc.bottom = -ext;
    sc.updateProjectionMatrix();
  }

  focusShadow(x, z) {
    const texel = (this.shadowExtent * 2) / this.moon.shadow.mapSize.x;
    x = Math.round(x / texel) * texel;
    z = Math.round(z / texel) * texel;
    this.moon.target.position.set(x, 0, z);
    this.moon.position.set(x + MOON_DIR.x * 70, MOON_DIR.y * 70, z + MOON_DIR.z * 70);
    this.moon.target.updateMatrixWorld();
  }

  update(dt, camPos = null) {
    this.time += dt;
    this.sky.material.uniforms.time.value = this.time;
    this.scene.fog.time = this.time;
    if (camPos) this.bounce.position.copy(camPos).y += .54;
    if (this.rainU) { this.rainU.time.value = this.time; if (camPos) this.rainU.center.value.copy(camPos); }
    if (this.grassU) this.grassU.uTime.value = this.time;
    if (this.flashT > 0) {
      this.flashT -= dt;
      const k = Math.max(0, this.flashT / 0.45);
      const flick = k * (0.6 + 0.4 * Math.sin(this.time * 60)) * (this.flashPow || 1);
      this.sky.material.uniforms.flash.value = flick;
      this.moon.intensity = (this.baseMoon ?? 1.3) * (1 + flick * 2.2);
      this.hemi.intensity = (this.baseHemi ?? 0.45) * (1 + flick * 2.5);
      if (this.flashT <= 0) { this.sky.material.uniforms.flash.value = 0; this.moon.intensity = this.baseMoon ?? 1.3; this.hemi.intensity = this.baseHemi ?? 0.45; }
    }
    this.level.update(dt, this.time);
    for (const a of this.animated) a.update(dt, this.time);
  }

  /** 圆柱碰撞体 vs 场景 AABB */
  collide(pos, radius, feetY = 0, height = 1.7) {
    const stepAllow = 0.35;
    for (let iter = 0; iter < 2; iter++) {
      for (const box of this.obstacles) {
        if (box.max.y <= feetY + stepAllow || box.min.y >= feetY + height) continue;
        const cx = Math.max(box.min.x, Math.min(pos.x, box.max.x));
        const cz = Math.max(box.min.z, Math.min(pos.z, box.max.z));
        const dx = pos.x - cx, dz = pos.z - cz;
        const d2 = dx * dx + dz * dz;
        if (d2 < radius * radius) {
          if (d2 < 1e-8) {
            const pushL = pos.x - box.min.x + radius, pushR = box.max.x - pos.x + radius;
            const pushB = pos.z - box.min.z + radius, pushF = box.max.z - pos.z + radius;
            const m = Math.min(pushL, pushR, pushB, pushF);
            if (m === pushL) pos.x = box.min.x - radius;
            else if (m === pushR) pos.x = box.max.x + radius;
            else if (m === pushB) pos.z = box.min.z - radius;
            else pos.z = box.max.z + radius;
          } else {
            const d = Math.sqrt(d2);
            const push = radius - d;
            pos.x += (dx / d) * push;
            pos.z += (dz / d) * push;
          }
        }
      }
    }
    const lim = ARENA_HALF - radius - 0.5;
    pos.x = Math.max(-lim, Math.min(lim, pos.x));
    pos.z = Math.max(-lim, Math.min(lim, pos.z));
    return pos;
  }

  // 射线 vs 地面/障碍（返回命中点或 null）；camera=true 时同时检测屋檐体积
  raycast(origin, dir, range, camera = false) {
    let best = null, bestT = range;
    const N = this.hitNormal ||= new THREE.Vector3(0, 1, 0);
    N.set(0, 1, 0);
    const boxes = camera ? this.obstacles.concat(this.camBoxes) : this.obstacles;
    if (dir.y < -0.001) {
      const t = -origin.y / dir.y;
      if (t > 0 && t < bestT) { bestT = t; best = origin.clone().addScaledVector(dir, t); }
    }
    for (const box of boxes) {
      if (!camera && box.userData?.soft) continue;   // 竹丛稀疏，挡人不挡枪
      let tmin = 0, tmax = bestT, ok = true, na = 'y', ns = 1;
      for (const ax of ['x', 'y', 'z']) {
        const o = origin[ax], d = dir[ax], mn = box.min[ax], mx = box.max[ax];
        if (Math.abs(d) < 1e-8) { if (o < mn || o > mx) { ok = false; break; } }
        else {
          let t1 = (mn - o) / d, t2 = (mx - o) / d;
          if (t1 > t2) [t1, t2] = [t2, t1];
          if (t1 > tmin) { tmin = t1; na = ax; ns = d > 0 ? -1 : 1; }
          tmax = Math.min(tmax, t2);
          if (tmin > tmax) { ok = false; break; }
        }
      }
      if (ok && tmin > 0.01 && tmin < bestT) { bestT = tmin; best = origin.clone().addScaledVector(dir, tmin); N.set(0, 0, 0); N[na] = ns; }
    }
    return best;
  }

  // 脚下可站立的高度（台阶、棺盖、矮墙）
  groundAt(x, z, feetY = 0) {
    let y = 0;
    for (const b of this.obstacles) {
      if (x < b.min.x - 0.12 || x > b.max.x + 0.12 || z < b.min.z - 0.12 || z > b.max.z + 0.12) continue;
      if (b.max.y <= feetY + 0.42 && b.max.y > y) y = b.max.y;
    }
    return y;
  }

  // 两点间视线是否被遮挡（用于远程怪）
  blocked(a, b) {
    const d = b.clone().sub(a);
    const len = d.length();
    d.divideScalar(len);
    const hit = this.raycast(a, d, len);
    return !!hit && hit.y > 0.05;
  }
}

export { flameTexture };
