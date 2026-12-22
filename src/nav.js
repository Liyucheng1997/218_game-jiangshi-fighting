import { ARENA_HALF } from './world.js';

// =====================================================================
//  流场寻路：以玩家为源做一次 Dijkstra，全体邪祟共用同一张方向场。
//  1 米网格、约 5000 格，每 0.25 秒刷新一次，耗时不到 1 毫秒。
// =====================================================================
const N = ARENA_HALF * 2;           // 72 × 72
const INF = 1e9;
const NB = [[1, 0, 1], [-1, 0, 1], [0, 1, 1], [0, -1, 1], [1, 1, 1.414], [1, -1, 1.414], [-1, 1, 1.414], [-1, -1, 1.414]];

export class Nav {
  constructor(world) {
    this.world = world;
    this.block = new Uint8Array(N * N);
    this.cost = new Float32Array(N * N);
    this.t = 0;
    this.stamp = -1;
    this.q = new Int32Array(N * N * 8);
  }

  _cell(v) { return Math.max(0, Math.min(N - 1, Math.floor(v + ARENA_HALF))); }

  // 障碍变化（换章）时重建；台基等可踏上的矮物不算障碍
  rebuild() {
    this.block.fill(0);
    this.near = new Uint8Array(N * N);
    const pad = 0.42;
    for (const b of this.world.obstacles) {
      if (b.max.y < 0.45 || b.min.y > 1.4) continue;
      const x0 = this._cell(b.min.x - pad + 0.5), x1 = this._cell(b.max.x + pad - 0.5), z0 = this._cell(b.min.z - pad + 0.5), z1 = this._cell(b.max.z + pad - 0.5);
      for (let x = x0; x <= x1; x++) for (let z = z0; z <= z1; z++) this.block[z * N + x] = 1;
    }
    for (let z = 1; z < N - 1; z++) for (let x = 1; x < N - 1; x++) for (const [dx, dz] of NB) if (this.block[(z + dz) * N + x + dx]) { this.near[z * N + x] = 1; break; }
    this.stamp = this.world.obstacles.length;
  }

  update(dt, px, pz) {
    if (this.stamp !== this.world.obstacles.length) this.rebuild();
    this.t -= dt;
    if (this.t > 0) return;
    this.t = 0.25;
    const C = this.cost, B = this.block, near = this.near;
    C.fill(INF);
    let sx = this._cell(px), sz = this._cell(pz);
    // 桶队列（步长近似取整到 0.5），足够准确且无堆开销
    const buckets = [[sz * N + sx]];
    C[sz * N + sx] = 0;
    for (let b = 0; b < buckets.length; b++) {
      const L = buckets[b];
      if (!L) continue;
      for (let i = 0; i < L.length; i++) {
        const k = L[i], c = C[k];
        if (Math.floor(c * 2) < b) continue;
        const x = k % N, z = (k / N) | 0;
        for (const [dx, dz, w] of NB) {
          const nx = x + dx, nz = z + dz;
          if (nx < 0 || nz < 0 || nx >= N || nz >= N) continue;
          const nk = nz * N + nx;
          if (B[nk]) continue;
          if (dx && dz && (B[z * N + nx] || B[nz * N + x])) continue;   // 不许斜穿墙角
          const nc = c + w + (near[nk] ? 0.6 : 0);
          if (nc < C[nk] - 1e-4) { C[nk] = nc; const bi = Math.floor(nc * 2); (buckets[bi] ||= []).push(nk); }
        }
      }
    }
  }

  /** 从 (x,z) 出发的行进方向，写入 out.x / out.z；返回 false 表示无路可走，调用方退回直线 */
  dir(x, z, out) {
    const cx = this._cell(x), cz = this._cell(z), C = this.cost;
    let best = C[cz * N + cx], bx = 0, bz = 0;
    if (best <= 1.6) return false;
    if (best >= INF) best = INF;
    for (const [dx, dz] of NB) {
      const nx = cx + dx, nz = cz + dz;
      if (nx < 0 || nz < 0 || nx >= N || nz >= N) continue;
      if (dx && dz && (this.block[cz * N + nx] || this.block[nz * N + cx])) continue;
      const c = C[nz * N + nx];
      if (c < best) { best = c; bx = nx; bz = nz; }
    }
    if (!bx && !bz) return false;
    const tx = bx - ARENA_HALF + 0.5 - x, tz = bz - ARENA_HALF + 0.5 - z, l = Math.hypot(tx, tz) || 1;
    out.x = tx / l; out.z = tz / l;
    return true;
  }
}
