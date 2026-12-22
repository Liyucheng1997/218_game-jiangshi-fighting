import * as THREE from 'three';
import { Audio } from './audio.js';

export const EYE_HEIGHT = 1.65;

// ---------------------------------------------------------------- 手感参数
const GRAVITY = 24;
const JUMP_V = 8.0;
const COYOTE = 0.10;        // 离地后仍可起跳的宽限
const JUMP_BUFFER = 0.12;   // 落地前提前按跳
const ACCEL = 78;           // 地面加速度（m/s²）：约 0.09 秒到满速，松手约 0.08 秒停住
const FRICTION = 13;
const AIR_ACCEL = 26;
const DASH_SPEED = 19;
const DASH_TIME = 0.19;

const _e = new THREE.Euler(0, 0, 0, 'YXZ');
const _wish = new THREE.Vector3();

// 控制器：WASD 移动、Shift 罡步（两段充能，按住续疾跑）、空格跳、C 闭气
export class Player {
  constructor(camera, world, domElement) {
    this.camera = camera;
    this.world = world;
    this.dom = domElement;
    this.position = new THREE.Vector3(0, EYE_HEIGHT, 8);
    this.velocity = new THREE.Vector3();
    this.yaw = 0;
    this.pitch = 0;
    this.onGround = true;
    this.hp = 100;
    this.maxHp = 100;
    this.alive = true;
    this.keys = {};
    this.locked = false;
    this.enabled = false;
    this.walkSpeed = 6.1;
    this.runSpeed = 8.6;
    this.radius = 0.42;
    this.sensitivity = 1;
    this.aimSens = 1;          // 机瞄时按视野比例降低灵敏度
    this.invertY = false;
    this.invuln = 0;
    // 罡步
    this.dashT = 0;
    this.dashMax = 2;
    this.dashCharges = 2;
    this.dashRegen = 0;
    this.dashCdMax = 2.2;
    this.dashDir = new THREE.Vector3();
    this.speedMult = 1;
    // 闭气
    this.breathMax = 3.2;
    this.breath = this.breathMax;
    this.holding = false;
    this.breathLock = 0;
    this.onBreath = null;
    // 手感状态（供镜头与武器读取）
    this.look = { dx: 0, dy: 0 };      // 本帧视角增量
    this.landKick = 0;
    this.stepPhase = 0;
    this.strafe = 0;                   // -1..1，镜头侧倾用
    this.recoil = { p: 0, y: 0, tp: 0, ty: 0 };
    this.smoothY = EYE_HEIGHT;
    this._coyote = 0;
    this._jumpBuf = 0;
    this._airT = 0;
    this.onLand = null;
    this.onDash = null;
    // 手柄输入（与键盘并存）
    this.analog = new THREE.Vector2();
    this.pad = { jump: false, sprint: false, breath: false };
    document.addEventListener('keydown', (e) => {
      if (!e.repeat && e.code === 'Space') this._jumpBuf = JUMP_BUFFER;
      this.keys[e.code] = true;
    });
    document.addEventListener('keyup', (e) => { this.keys[e.code] = false; });
    window.addEventListener('blur', () => { this.keys = {}; });
    document.addEventListener('mousemove', (e) => this.onMouseMove(e));
  }

  onMouseMove(e) {
    if (!this.locked || !this.enabled) return;
    // 个别浏览器在锁定瞬间会给出巨大的位移，过滤掉以免视角猛甩
    if (Math.abs(e.movementX) > 400 || Math.abs(e.movementY) > 400) return;
    const k = 0.0021 * this.sensitivity * this.aimSens;
    this.turn(-e.movementX * k, -e.movementY * k * (this.invertY ? -1 : 1));
  }

  turn(dyaw, dpitch) {
    this.yaw += dyaw;
    // 压枪：玩家向下拉时优先抵消尚未回正的后坐力
    if (dpitch < 0 && this.recoil.p > 0) {
      const use = Math.min(this.recoil.p, -dpitch);
      this.recoil.p -= use; this.recoil.tp = Math.max(0, this.recoil.tp - use);
      this.pitch -= use; dpitch += use;
    }
    this.pitch = clampPitch(this.pitch + dpitch);
    this.look.dx += dyaw;
    this.look.dy += dpitch;
  }

  // 后坐力：目标值瞬间抬升，视角快速追上，停火后平滑回正
  kick(p, y) {
    this.recoil.tp = Math.min(0.32, this.recoil.tp + p);
    this.recoil.ty += y;
  }

  reset() {
    this.position.set(0, EYE_HEIGHT, 8);
    this.velocity.set(0, 0, 0);
    this.yaw = 0; this.pitch = 0;
    this.hp = this.maxHp;
    this.alive = true;
    this.invuln = 0; this.dashT = 0; this.dashCharges = this.dashMax; this.dashRegen = 0;
    this.breath = this.breathMax; this.holding = false; this.breathLock = 0;
    Object.assign(this.recoil, { p: 0, y: 0, tp: 0, ty: 0 });
    this.landKick = 0; this.smoothY = EYE_HEIGHT;
  }

  get sprintHeld() { return this.keys.ShiftLeft || this.keys.ShiftRight || this.pad.sprint; }
  get isRunning() { return !!(this.sprintHeld && this.moving && this.fwdInput > 0.3 && !this.holding && !this.noSprint); }
  get dashing() { return this.dashT > 0; }
  get stealth() { return this.holding && this.alive; }
  // 兼容旧界面：剩余冷却
  get dashCd() { return this.dashCharges > 0 ? 0 : this.dashRegen; }
  set dashCd(v) { if (v <= 0) { this.dashCharges = Math.max(1, this.dashCharges); } }

  takeDamage(dmg) {
    if (!this.alive || this.invuln > 0 || this.dashT > 0) return false;
    this.hp = Math.max(0, this.hp - dmg);
    Audio.playerHurt();
    this.invuln = 0.35;
    if (this.hp <= 0) this.alive = false;
    return true;
  }

  heal(amount) { this.hp = Math.min(this.maxHp, this.hp + amount); }

  _wishDir(out) {
    const s = Math.sin(this.yaw), c = Math.cos(this.yaw);
    let f = 0, r = 0;
    if (this.keys.KeyW) f += 1;
    if (this.keys.KeyS) f -= 1;
    if (this.keys.KeyD) r += 1;
    if (this.keys.KeyA) r -= 1;
    let k = 1;
    if (this.analog.lengthSq() > 0.0025) { f -= this.analog.y; r += this.analog.x; k = Math.min(1, Math.max(0.35, this.analog.length())); }
    const l = Math.hypot(f, r);
    this.moving = l > 0.05;
    if (!this.moving) { this.fwdInput = 0; this.sideInput = 0; return out.set(0, 0, 0); }
    f /= l; r /= l;
    this.fwdInput = f; this.sideInput = r;
    return out.set((-s * f + c * r) * k, 0, (-c * f - s * r) * k);
  }

  dash() {
    if (this.dashCharges <= 0 || !this.alive || this.dashT > 0) return false;
    this._wishDir(_wish);
    if (_wish.lengthSq() < 0.01) _wish.set(-Math.sin(this.yaw), 0, -Math.cos(this.yaw));
    this.dashDir.copy(_wish).normalize();
    this.dashT = DASH_TIME;
    if (this.dashCharges === this.dashMax) this.dashRegen = this.dashCdMax;
    this.dashCharges--;
    if (this.velocity.y < 0) this.velocity.y = 0;
    Audio.dash();
    this.onDash?.();
    return true;
  }

  // 外力推进（桃木剑突刺等）
  impulse(dir, speed, time) {
    this.dashDir.copy(dir).setY(0).normalize();
    this.lungeT = time; this.lungeV = speed;
  }

  updateBreath(dt) {
    this.breathLock = Math.max(0, this.breathLock - dt);
    const want = (!!this.keys.KeyC || this.pad.breath) && this.breathLock <= 0 && this.alive && this.enabled;
    if (want && this.breath > 0) {
      if (!this.holding) { this.holding = true; this.onBreath?.('start'); }
      this.breath -= dt;
      if (this.breath <= 0) {
        this.breath = 0; this.holding = false; this.breathLock = 2.2;
        this.onBreath?.('gasp');
      }
    } else {
      if (this.holding) { this.holding = false; this.onBreath?.('end'); }
      this.breath = Math.min(this.breathMax, this.breath + dt * this.breathMax / 4.5);
    }
  }

  update(dt) {
    if (!this.enabled || dt <= 0) return;
    this.invuln = Math.max(0, this.invuln - dt);
    if (this.dashCharges < this.dashMax) {
      this.dashRegen -= dt;
      if (this.dashRegen <= 0) { this.dashCharges++; this.dashRegen = this.dashCharges < this.dashMax ? this.dashCdMax : 0; this.onDashReady?.(); }
    }
    this.updateBreath(dt);

    // 后坐力：上抬快、回正慢；回正只退还后坐力抬起的部分
    const R = this.recoil;
    const up = 1 - Math.exp(-dt * 38), back = Math.exp(-dt * (this.firing ? 2.0 : 9));
    const dp = (R.tp - R.p) * up, dy = (R.ty - R.y) * up;
    R.p += dp; R.y += dy; this.pitch = clampPitch(this.pitch + dp); this.yaw += dy;
    const np = R.p * back, ny = R.y * back;
    this.pitch = clampPitch(this.pitch - (R.p - np)); this.yaw -= (R.y - ny) * 0.6;
    R.tp -= R.p - np; R.ty -= R.y - ny; R.p = np; R.y = ny;

    // ---- 水平移动
    this._wishDir(_wish);
    const speed = (this.isRunning ? this.runSpeed : this.walkSpeed) * this.speedMult * (this.holding ? 0.72 : 1) * (this.fwdInput < -0.3 ? 0.86 : 1);
    const V = this.velocity;
    if (this.dashT > 0) {
      this.dashT -= dt;
      const k = DASH_SPEED * (0.72 + 0.28 * Math.max(0, this.dashT / DASH_TIME));
      V.x = this.dashDir.x * k; V.z = this.dashDir.z * k;
      if (this.dashT <= 0) { V.x *= 0.52; V.z *= 0.52; }
    } else if (this.lungeT > 0) {
      this.lungeT -= dt;
      V.x = this.dashDir.x * this.lungeV; V.z = this.dashDir.z * this.lungeV;
      if (this.lungeT <= 0) { V.x *= 0.4; V.z *= 0.4; }
    } else {
      const tx = _wish.x * speed, tz = _wish.z * speed;
      const a = (this.onGround ? ACCEL : AIR_ACCEL) * dt;
      if (this.moving) {
        const ex = tx - V.x, ez = tz - V.z, el = Math.hypot(ex, ez);
        const k = el > a ? a / el : 1;
        V.x += ex * k; V.z += ez * k;
      } else if (this.onGround) {
        const k = Math.exp(-FRICTION * dt);
        V.x *= k; V.z *= k;
      }
    }

    // ---- 跳跃（土狼时间 + 输入缓冲 + 松键短跳）
    this._coyote = this.onGround ? COYOTE : this._coyote - dt;
    if (this.pad.jump) this._jumpBuf = JUMP_BUFFER;
    this._jumpBuf -= dt;
    if (this._jumpBuf > 0 && this._coyote > 0) {
      V.y = JUMP_V; this.onGround = false; this._coyote = 0; this._jumpBuf = 0; this._airT = 0;
      if (!this.holding) Audio.footstep(true);
    }
    const g = V.y > 0 && !(this.keys.Space || this.pad.jump) ? GRAVITY * 1.7 : V.y < 0 ? GRAVITY * 1.25 : GRAVITY;
    V.y -= g * dt;
    this.position.addScaledVector(V, dt);
    const floor = (this.world.groundAt?.(this.position.x, this.position.z, this.position.y - EYE_HEIGHT) ?? 0) + EYE_HEIGHT;
    if (this.position.y <= floor) {
      if (!this.onGround && this._airT > 0.12) {
        this.landKick = Math.min(1, -V.y / 12);
        this.onLand?.(this.landKick);
      }
      this.position.y = floor; V.y = 0; this.onGround = true; this._airT = 0;
    } else { if (this.position.y > floor + 0.02) this.onGround = false; this._airT += dt; }
    this.world.collide(this.position, this.radius, this.position.y - EYE_HEIGHT, 1.78);
    // 上台阶时镜头平滑抬升
    const dyv = this.position.y - this.smoothY;
    this.smoothY = this.onGround && Math.abs(dyv) < 0.6 ? this.smoothY + dyv * Math.min(1, dt * 16) : this.position.y;

    // ---- 步态
    const hs = Math.hypot(V.x, V.z);
    this.speedNow = hs;
    if (this.onGround && hs > 0.8 && this.dashT <= 0) {
      const prev = this.stepPhase;
      this.stepPhase += dt * (1.15 + hs * 0.215) * Math.PI;     // 每 π 一步
      if (Math.floor(prev / Math.PI) !== Math.floor(this.stepPhase / Math.PI) && !this.holding) Audio.footstep(this.isRunning);
    }
    this.gait = THREE.MathUtils.damp(this.gait || 0, this.onGround ? Math.min(1.15, hs / 7) : 0, 10, dt);
    const side = (V.x * Math.cos(this.yaw) - V.z * Math.sin(this.yaw)) / 7;
    this.strafe = THREE.MathUtils.damp(this.strafe, THREE.MathUtils.clamp(side, -1.4, 1.4), 9, dt);
    this.landKick = Math.max(0, this.landKick - dt * 4.2);

    this.applyCamera();
  }

  // 第一人称机位：轻微步伐起伏 + 侧移倾斜 + 落地下沉（bobScale 可在设置中关闭）
  applyCamera() {
    const b = this.bobScale ?? 1, g = this.gait || 0;
    const s = this.stepPhase;
    const lk = Math.sin(Math.min(1, this.landKick) * Math.PI * 0.9) * 0.07;
    _e.set(this.pitch - lk * 0.35 * b, this.yaw, -this.strafe * 0.012 * b);
    this.camera.quaternion.setFromEuler(_e);
    const cx = Math.cos(this.yaw), sz = -Math.sin(this.yaw);
    const side = Math.sin(s) * 0.012 * g * b;
    this.camera.position.set(this.position.x + cx * side, this.smoothY + (Math.abs(Math.cos(s)) - 0.6) * -0.026 * g * b - lk, this.position.z + sz * side);
  }
}

function clampPitch(p) { return Math.max(-Math.PI / 2 + 0.05, Math.min(Math.PI / 2 - 0.05, p)); }
