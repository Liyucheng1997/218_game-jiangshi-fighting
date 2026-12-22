import * as THREE from 'three';

// =====================================================================
//  灯笼光探针：为移动物体（怪物、枪械、双手）就近挑两盏灯，
//  以完整 PBR 直接光注入着色器。比几十盏实时点光源便宜得多，
//  且与光照贴图里的灯光亮度、颜色一致。
// =====================================================================

const _d = new THREE.Vector3();

export function makeProbeUniforms() {
  return {
    uPL1D: { value: new THREE.Vector3(0, 1, 0) }, uPL1C: { value: new THREE.Color(0, 0, 0) },
    uPL2D: { value: new THREE.Vector3(0, 1, 0) }, uPL2C: { value: new THREE.Color(0, 0, 0) },
    _w1: new THREE.Vector3(0, 1, 0), _w2: new THREE.Vector3(0, 1, 0),
  };
}

export const PROBE_HEAD = 'uniform vec3 uPL1D; uniform vec3 uPL1C; uniform vec3 uPL2D; uniform vec3 uPL2C;';
export const PROBE_BODY = /* glsl */`#include <lights_fragment_begin>
#if defined( RE_Direct )
{
  IncidentLight pl; pl.visible = true;
  pl.direction = uPL1D; pl.color = uPL1C;
  RE_Direct( pl, geometryPosition, geometryNormal, geometryViewDir, geometryClearcoatNormal, material, reflectedLight );
  pl.direction = uPL2D; pl.color = uPL2C;
  RE_Direct( pl, geometryPosition, geometryNormal, geometryViewDir, geometryClearcoatNormal, material, reflectedLight );
}
#endif`;

export function bindProbe(shader, U) {
  for (const k of ['uPL1D', 'uPL1C', 'uPL2D', 'uPL2C']) shader.uniforms[k] = U[k];
}

export function patchProbe(material, U, key = 'probe') {
  material.onBeforeCompile = (sh) => {
    bindProbe(sh, U);
    sh.fragmentShader = sh.fragmentShader.replace('#include <common>', '#include <common>\n' + PROBE_HEAD).replace('#include <lights_fragment_begin>', PROBE_BODY);
  };
  material.customProgramCacheKey = () => key;
  return material;
}

export class LightProbes {
  constructor() { this.L = []; this.tint = new THREE.Color(1, 1, 1); this.gain = 1; }

  set(lights) {
    // 烛台成簇：合并成一盏，避免四支蜡烛占满名额
    this.L = lights.map((l) => ({ p: new THREE.Vector3(...l.p), c: new THREE.Color().setRGB(l.c[0], l.c[1], l.c[2]), w: l.w / (4 * Math.PI) }));
  }

  /** 计算 pos 处最强的两盏灯，写入 U（方向为视空间，由 viewMatrix 变换） */
  sample(pos, U, viewMatrix, k = 1) {
    let a = null, b = null, ia = 0, ib = 0;
    for (const l of this.L) {
      const d2 = Math.max(0.35, l.p.distanceToSquared(pos));
      if (d2 > 260) continue;
      const i = l.w / d2;
      if (i > ia) { b = a; ib = ia; a = l; ia = i; } else if (i > ib) { b = l; ib = i; }
    }
    const put = (l, i, D, C, w) => {
      if (!l) { C.setRGB(0, 0, 0); return; }
      // 平滑换灯：方向插值，亮度直接取物理值
      _d.copy(l.p).sub(pos).normalize();
      w.lerp(_d, 0.25).normalize();
      D.copy(w).transformDirection(viewMatrix);
      C.copy(l.c).multiply(this.tint).multiplyScalar(i * this.gain * k);
    };
    put(a, ia, U.uPL1D.value, U.uPL1C.value, U._w1);
    put(b, ib, U.uPL2D.value, U.uPL2C.value, U._w2);
  }
}
