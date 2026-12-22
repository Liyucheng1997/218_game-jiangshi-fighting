import * as THREE from 'three';
import { Audio } from './audio.js';
import { TALISMAN } from './data.js';
import { WEAPON_DEFS, WEAPON_PERKS } from './weapons.js';
import { buildPeachSword } from './gfx/guns.js';
import { canvasTexture, talismanTexture, softDotTexture } from './gfx/textures.js';
import { getModel } from './gfx/models.js';
import { getTemplate } from './gfx/characters.js';
import { instantiate } from './gfx/rig.js';
import { posePaper } from './gfx/anim.js';

// =====================================================================
//  茅山道术
//  · 全部由玩家主动施放：装备两式（Q / E），冷却独立，左手掐诀不耽误右手开枪
//  · 每式三重，修满后可「进阶」；道术之间有连携（定身增伤、雷引火、墨导雷、火焚米……）
//  · 升级只在波次之间的「调息」里选择，战斗中不再弹窗
// =====================================================================

// kind：施法手势；glyph：图标字
export const ARTS = {
  fire: {
    name: '敕令火符', glyph: '火', icon: '火', color: '#ff8a3a', max: 3, kind: 'throw', cd: (l) => 7 - l * 0.8,
    desc: (l) => `掷出火符，爆燃 ${[95, 140, 200][l - 1]} 伤害并点燃 4 秒${l >= 3 ? '，可储存 2 张' : ''}`,
    combo: '点燃的邪祟遇雷「爆燃」', lore: '敕令一出，三昧真火。',
  },
  seal: {
    name: '定身符', glyph: '定', icon: '定', color: '#ffd86a', max: 3, kind: 'throw', cd: (l) => 11 - l,
    desc: (l) => `符纸贴额，定住准星前方 ${[3, 5, 7][l - 1]} 只邪祟 ${[3.2, 3.8, 4.5][l - 1]} 秒`,
    combo: '被定住者受枪伤 +40%', lore: '一符镇额，百骸不移。',
  },
  thunder: {
    name: '掌心雷', glyph: '雷', icon: '雷', color: '#9fd0ff', max: 3, kind: 'palm', cd: (l) => 9 - l * 0.8,
    desc: (l) => `掌出雷链，连击 ${[4, 6, 8][l - 1]} 只邪祟，伤害 ${[80, 120, 170][l - 1]} 并麻痹`,
    combo: '击中燃烧者引发爆燃，沿墨线传导不衰减', lore: '掌心雷诀，专劈阴邪。',
  },
  bagua: {
    name: '八卦镜', glyph: '镜', icon: '镜', color: '#ffe080', max: 3, kind: 'raise', cd: (l) => 11 - l,
    desc: (l) => `照出金光，震退前方 ${[8, 9.5, 11][l - 1]} 米扇面内一切邪祟，伤害 ${[70, 110, 160][l - 1]}，并反弹弹幕、获得一层护体金光`,
    combo: '把邪祟震进糯米、墨线里', lore: '八卦照妖，邪祟现形。',
  },
  rice: {
    name: '糯米阵', glyph: '米', icon: '米', color: '#f4f0e0', max: 3, kind: 'throw', cd: (l) => 13 - l,
    desc: (l) => `撒米成阵 ${[6, 7, 8][l - 1]} 秒，半径 ${[3.4, 3.9, 4.5][l - 1]} 米，减速 55%，每秒 ${[26, 38, 54][l - 1]} 伤害（僵尸 ×2）`,
    combo: '投入火符则「焦米焚尸」，伤害三倍', lore: '糯米拔尸毒，踏之如履火炭。',
  },
  ink: {
    name: '墨斗线', glyph: '墨', icon: '墨', color: '#ff6060', max: 3, kind: 'palm', cd: (l) => 13 - l,
    desc: (l) => `弹出一道 ${[12, 14, 16][l - 1]} 米墨线拦路，${[6, 7, 8][l - 1]} 秒内越线者受 ${[45, 65, 90][l - 1]} 伤害并定身`,
    combo: '沾墨者为雷法导体', lore: '墨斗弹线，尸不敢越。',
  },
  bell: {
    name: '三清铃', glyph: '铃', icon: '铃', color: '#e0c080', max: 3, kind: 'raise', cd: (l) => 14 - l,
    desc: (l) => `摇铃震魂，${[8, 9.5, 11][l - 1]} 米内邪祟眩晕 ${[1.8, 2.3, 2.8][l - 1]} 秒并打断施法（鬼怪另受 ${[90, 140, 200][l - 1]} 伤害）`,
    combo: '大幅累积首领破绽', lore: '三清铃响，魂魄归位。',
  },
  paperman: {
    name: '纸人替身', glyph: '替', icon: '替', color: '#ffb0b0', max: 3, kind: 'throw', cd: (l) => 17 - l * 1.5,
    desc: (l) => `在准星处立一纸人引开邪祟 6 秒，消散时爆炸 ${[120, 180, 260][l - 1]} 伤害`,
    combo: '火符可当场引爆，威力加倍', lore: '剪纸为人，替主受劫。',
  },
  swords: {
    name: '桃木剑阵', glyph: '剑', icon: '剑', color: '#ffb080', max: 3, kind: 'raise', cd: (l) => 11 - l,
    desc: (l) => `唤起 ${[6, 8, 11][l - 1]} 柄桃木剑悬于身后，依次追斩准星前的邪祟，每剑 ${[42, 56, 74][l - 1]}`,
    combo: '优先斩向被定住的邪祟', lore: '桃木乃五木之精，最能辟邪。',
  },
  beidou: {
    name: '七星剑诀', glyph: '星', icon: '星', color: '#c0b0ff', max: 3, kind: 'raise', cd: (l) => 20 - l * 1.5,
    desc: (l) => `引北斗七星砸向准星所指，每颗 ${[90, 130, 185][l - 1]} 伤害并麻痹`,
    combo: '配合定身、糯米，一网打尽', lore: '踏罡步斗，引星力诛邪。',
  },
};

export const EVOLUTIONS = {
  fire: { name: '三昧真火', desc: '火符爆开后留下 5 秒真火，邪祟踏入即持续灼烧' },
  seal: { name: '五鬼封棺', desc: '被定住的邪祟死亡时，符咒会传给最近的两只' },
  thunder: { name: '九天应元雷', desc: '雷链末端引下一道天雷，轰击周围 4 米' },
  bagua: { name: '太极两仪镜', desc: '在脚下留下太极阵 5 秒，站在阵中持续回复生命' },
  rice: { name: '拔毒生肌', desc: '每有邪祟死在糯米阵中，回复 4 点生命' },
  ink: { name: '天罗地网', desc: '一次弹出三道交错墨线' },
  bell: { name: '镇魂梵音', desc: '每震住一只邪祟，两式道术冷却各减 0.5 秒' },
  paperman: { name: '双生替身', desc: '同时立起两具纸人' },
  swords: { name: '万剑归宗', desc: '飞剑数量翻倍，且可贯穿' },
  beidou: { name: '北斗注死', desc: '七星连降两轮，第二轮必定暴击' },
};

export const PASSIVES = {
  vitality: { name: '金刚护体', icon: '体', max: 3, desc: () => '生命上限 +30，并立即回复 30' },
  swift: { name: '神行符', icon: '行', max: 3, desc: () => '移动速度 +8%，罡步回复快 15%' },
  step: { name: '禹步三转', icon: '步', max: 1, desc: () => '罡步可多储存一次' },
  blood: { name: '黑狗血弹', icon: '血', max: 4, desc: () => '枪械与剑伤害 +15%' },
  quick: { name: '连环手', icon: '疾', max: 3, desc: () => '射速 +10%，换弹 +20%' },
  cinnabar: { name: '朱砂弹头', icon: '朱', max: 3, desc: () => '暴击率 +10%（暴击 ×2）' },
  eye: { name: '天眼通', icon: '眼', max: 2, desc: () => '爆头伤害 +30%' },
  burst: { name: '尸爆符', icon: '爆', max: 2, desc: (l) => `爆头击杀时尸身炸裂，周围 2.6 米受 ${60 * l} 伤害` },
  ricochet: { name: '跳弹诀', icon: '跳', max: 2, desc: (l) => `子弹命中后有 ${25 * l}% 几率跳向近旁邪祟（六成伤害）` },
  daoxin: { name: '道心坚定', icon: '道', max: 4, desc: () => '道术伤害 +18%' },
  jue: { name: '掐诀如飞', icon: '诀', max: 3, desc: () => '道术冷却 -10%' },
  soul: { name: '吸魂归元', icon: '魂', max: 2, desc: (l) => `每诛一邪，两式道术冷却减 ${(0.25 * l).toFixed(2)} 秒` },
  echo: { name: '余劲未消', icon: '余', max: 2, desc: (l) => `施放道术后 5 秒内枪械伤害 +${20 * l}%` },
  yang: { name: '吸阳术', icon: '阳', max: 2, desc: (l) => `每诛一邪回复 ${l} 点生命` },
  golden: { name: '金光咒', icon: '光', max: 3, desc: (l) => `金光护体：抵挡一次伤害，${[16, 12, 9][l - 1]} 秒重生` },
  armor: { name: '铁布衫', icon: '铁', max: 3, desc: () => '受到伤害 -10%' },
};

export const WEAPON_CARDS = {
  thompson: { name: '汤姆逊冲锋枪', icon: '射', desc: '五十发弹鼓，压制成群的邪祟' },
  shotgun: { name: '双管猎枪', icon: '轰', desc: '贴身两连轰，击退极强' },
  hanyang: { name: '汉阳造', icon: '狙', desc: '拉栓步枪，一弹贯穿三尸，爆头几乎必杀' },
  gatling: { name: '手摇格林', icon: '扫', desc: '黄铜六管，预热后倾泻火力' },
};

export const RELICS = {
  zushi: { name: '茅山祖师令', icon: '令', desc: '已习得的所有道术 +1 重' },
  tianshi: { name: '天师印', icon: '印', desc: '道术伤害 +35%' },
  qixing: { name: '七星续命灯', icon: '灯', desc: '阵亡时复活一次，回复 60% 生命' },
  hulu: { name: '黑狗血葫芦', icon: '葫', desc: '枪械伤害 +25%，暴击率 +10%' },
  daopao: { name: '八卦道袍', icon: '袍', desc: '生命上限 +60，受到伤害 -12%' },
  qiankun: { name: '乾坤袋', icon: '袋', desc: '每次抉择多一个选项，重掷 +2' },
  yinhun: { name: '引魂幡', icon: '幡', desc: '经验 +30%，拾取范围 +60%' },
  wudi: { name: '五帝钱', icon: '钱', desc: '道术冷却 -20%，大招充能 +40%' },
};

const RARITY = { common: '凡品', rare: '灵品', epic: '仙品', legend: '神品' };
const UPV = new THREE.Vector3(0, 1, 0);
const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z);

function riceTexture() {
  return canvasTexture(2048, 2048, (g) => {
    g.clearRect(0, 0, 2048, 2048);
    const gr = g.createRadialGradient(1024, 1024, 80, 1024, 1024, 1024);
    gr.addColorStop(0, 'rgba(255,250,235,0.22)'); gr.addColorStop(0.8, 'rgba(255,250,235,0.10)'); gr.addColorStop(1, 'rgba(255,250,235,0)');
    g.fillStyle = gr; g.fillRect(0, 0, 2048, 2048);
    for (let i = 0; i < 26000; i++) {
      const a = Math.random() * Math.PI * 2, r = Math.pow(Math.random(), 0.6) * 960, x = 1024 + Math.cos(a) * r, y = 1024 + Math.sin(a) * r, q = Math.random() * 3;
      g.fillStyle = 'rgba(60,50,40,.35)'; g.beginPath(); g.ellipse(x + 1.5, y + 2, 5.4, 2.4, q, 0, 7); g.fill();
      g.fillStyle = `rgb(${236 + Math.random() * 19},${230 + Math.random() * 20},${208 + Math.random() * 28})`;
      g.beginPath(); g.ellipse(x, y, 5, 2.2, q, 0, Math.PI * 2); g.fill();
    }
  });
}

export class SkillSystem {
  constructor(ctx) {
    this.ctx = ctx;
    this.scene = ctx.scene;
    this._q = [];
    this.projectiles = [];
    this.fields = [];
    this.decoyInst = [];
    this.riceTex = riceTexture();
    this.fuMat = new THREE.MeshBasicMaterial({ map: talismanTexture(128, 320, true), side: THREE.DoubleSide, color: new THREE.Color(1.6, 1.4, 1.1) });
    this.fuGeo = new THREE.PlaneGeometry(0.17, 0.42, 1, 6);
    this.glowTex = softDotTexture();
    this.reset();
  }

  reset(meta = null) {
    for (const p of this.projectiles) this.scene.remove(p.obj);
    for (const f of this.fields) this.scene.remove(f.obj);
    for (const d of this.decoyInst) this.scene.remove(d.inst.root);
    this.projectiles = [];
    this.fields = [];
    this.decoyInst = [];
    this._q = [];
    this.arts = { fire: 1, seal: 1 };       // id -> 重数；起手两式
    this.slots = ['fire', 'seal'];           // Q / E
    this.passives = {};
    this.evos = {};
    this.relics = {};
    this.weapons = { mauser: 0, sword: 0 };
    this.cd = {};
    this.charges = {};
    this.shield = 0; this.shieldT = 0;
    this.ult = 0;
    this.echoT = 0;
    this.revived = false;
    this.meta = meta || this.meta || { up: {} };
    this.rerolls = 1 + (this.meta.up?.luck || 0);
    this.recompute();
  }

  lv(id) { return this.arts[id] || this.passives[id] || 0; }

  // ---------------------------------------------------------------- 属性汇总
  recompute() {
    const P = (k) => this.passives[k] || 0;
    const R = (k) => (this.relics[k] ? 1 : 0);
    const up = this.meta.up || {};
    this.stats = {
      maxHp: 100 + (up.hp || 0) * 15 + P('vitality') * 30 + R('daopao') * 60,
      moveMult: (1 + (up.spd || 0) * 0.04) * (1 + P('swift') * 0.08),
      dashCd: Math.pow(0.85, P('swift')),
      dashMax: 2 + P('step'),
      magnet: 4.5 * (1 + R('yinhun') * 0.6),
      gunDmg: (1 + (up.dmg || 0) * 0.07) * (1 + P('blood') * 0.15) * (1 + R('hulu') * 0.25),
      fireRate: 1 + P('quick') * 0.10,
      reloadMult: 1 + P('quick') * 0.20,
      crit: P('cinnabar') * 0.10 + R('hulu') * 0.1,
      headMult: 1 + P('eye') * 0.30,
      ricochet: P('ricochet') * 0.25,
      headBurst: P('burst') * 60,
      artDmg: (1 + P('daoxin') * 0.18) * (1 + R('tianshi') * 0.35) * (1 + (up.fu || 0) * 0.06),
      artCd: Math.pow(0.90, P('jue')) * (1 - R('wudi') * 0.2) * (1 - (up.fu || 0) * 0.02),
      soul: P('soul') * 0.25,
      echo: P('echo') * 0.20,
      lifesteal: P('yang'),
      shieldMax: P('golden') ? 1 : 0,
      shieldCd: [99, 16, 12, 9][P('golden')],
      armor: 1 - Math.min(0.6, P('armor') * 0.10 + R('daopao') * 0.12),
      xpMult: (1 + (up.xp || 0) * 0.08) * (1 + R('yinhun') * 0.3),
      ultMult: 1 + R('wudi') * 0.4,
      cards: 3 + R('qiankun'),
      luck: up.luck || 0,
    };
    return this.stats;
  }

  // 当前枪伤倍率（含余劲）
  get gunMult() { return this.stats.gunDmg * (this.echoT > 0 ? 1 + this.stats.echo : 1); }

  cdMax(id) { return ARTS[id].cd(this.arts[id] || 1) * this.stats.artCd; }
  maxCharges(id) { return id === 'fire' && this.arts.fire >= 3 ? 2 : 1; }

  // ---------------------------------------------------------------- 抽卡
  _artCard(id, l) {
    const a = ARTS[id];
    return { kind: 'art', id, level: l, max: a.max, rarity: l >= 3 ? 'epic' : 'rare', name: a.name, icon: a.glyph, desc: a.desc(l), combo: a.combo, color: a.color, isNew: l === 1 };
  }

  rollCards(n = this.stats.cards, source = 'level') {
    const pool = [];
    if (source !== 'weapon') {
      for (const id of Object.keys(ARTS)) {
        const l = this.arts[id] || 0;
        const equipped = this.slots.includes(id);
        if (l >= ARTS[id].max) {
          if (!this.evos[id] && equipped) pool.push({ kind: 'evo', id, level: 1, w: 30, rarity: 'legend', name: EVOLUTIONS[id].name, icon: ARTS[id].glyph, desc: `${ARTS[id].name}进阶：${EVOLUTIONS[id].desc}`, color: ARTS[id].color });
          continue;
        }
        pool.push({ ...this._artCard(id, l + 1), w: equipped ? 16 : 5 });
      }
      for (const [id, p] of Object.entries(PASSIVES)) {
        const l = this.passives[id] || 0;
        if (l >= p.max) continue;
        pool.push({ kind: 'passive', id, level: l + 1, max: p.max, w: 6, rarity: p.max <= 2 ? 'rare' : 'common', name: p.name, icon: p.icon, desc: p.desc(l + 1), isNew: l === 0 });
      }
      for (const id of Object.keys(this.weapons)) {
        const l = this.weapons[id];
        if (l >= 3) continue;
        pool.push({ kind: 'wup', id, level: l + 1, max: 3, w: 8, rarity: l >= 2 ? 'epic' : 'rare', name: `${WEAPON_DEFS[id].name} · 改良`, icon: '改', desc: WEAPON_PERKS[id][l] });
      }
    }
    for (const [id, w] of Object.entries(WEAPON_CARDS)) {
      if (this.weapons[id] !== undefined) continue;
      pool.push({ kind: 'weapon', id, level: 1, w: 7, rarity: 'epic', name: w.name, icon: w.icon, desc: w.desc, sub: WEAPON_DEFS[id].role });
    }
    const luck = this.stats.luck;
    for (const c of pool) if (c.rarity === 'epic' || c.rarity === 'legend') c.w *= 1 + luck * 0.25;
    if (source === 'chest') for (const c of pool) if (c.rarity !== 'common') c.w *= 2;
    const out = [];
    const bag = pool.slice();
    const take = (f) => {
      const c = bag.filter(f);
      const tot = c.reduce((a, x) => a + x.w, 0);
      let r = Math.random() * tot;
      for (const x of c) { r -= x.w; if (r <= 0) { bag.splice(bag.indexOf(x), 1); return x; } }
      return null;
    };
    // 保证三张里至少一张道术 / 兵器，避免全是数值
    if (source !== 'weapon') { const c = take((x) => x.kind === 'art' || x.kind === 'evo' || x.kind === 'wup' || x.kind === 'weapon'); if (c) out.push(c); }
    while (out.length < n && bag.length) { const c = take(() => true); if (!c) break; out.push(c); }
    out.sort(() => Math.random() - 0.5);
    while (out.length < n) {
      out.push(out.length % 2
        ? { kind: 'heal', id: 'heal', rarity: 'common', name: '回春丹', icon: '丹', desc: '立即回复 40% 生命' }
        : { kind: 'gold', id: 'gold', rarity: 'common', name: '阳气结晶', icon: '晶', desc: '局后阳气 +60' });
    }
    out.forEach((c) => { c.rarityName = RARITY[c.rarity]; });
    return out;
  }

  rollRelics(n = 3) {
    const ids = Object.keys(RELICS).filter((k) => !this.relics[k]);
    const out = [];
    while (out.length < n && ids.length) {
      const id = ids.splice(Math.floor(Math.random() * ids.length), 1)[0];
      const r = RELICS[id];
      out.push({ kind: 'relic', id, rarity: 'legend', rarityName: '法宝', name: r.name, icon: r.icon, desc: r.desc });
    }
    return out;
  }

  // 新道术需要指定槽位（0 = Q，1 = E）；返回 false 表示要先选槽位
  apply(c, slot = null) {
    switch (c.kind) {
      case 'art':
        if (!this.slots.includes(c.id)) {
          if (slot == null) return false;
          this.slots[slot] = c.id;
          this.cd[c.id] = 0;
        }
        this.arts[c.id] = (this.arts[c.id] || 0) + 1;
        this.charges[c.id] = this.maxCharges(c.id);
        break;
      case 'passive':
        this.passives[c.id] = (this.passives[c.id] || 0) + 1;
        if (c.id === 'vitality') this._healAfter = 30;
        if (c.id === 'golden') this.shield = Math.max(this.shield, 1);
        break;
      case 'weapon': this.weapons[c.id] = 0; this.ctx.onWeaponGained?.(c.id); break;
      case 'wup': this.weapons[c.id] = (this.weapons[c.id] || 0) + 1; this.ctx.onWeaponUpgraded?.(c.id); break;
      case 'evo': this.evos[c.id] = true; break;
      case 'relic':
        this.relics[c.id] = true;
        if (c.id === 'zushi') for (const k of Object.keys(this.arts)) this.arts[k] = Math.min(ARTS[k].max, this.arts[k] + 1);
        if (c.id === 'qiankun') this.rerolls += 2;
        break;
      case 'heal': this.ctx.healPlayer?.(0.4, false, true); break;
      case 'gold': this.ctx.addGold?.(60); break;
    }
    this.recompute();
    this.ctx.onStatsChanged?.();
    if (this._healAfter) { this.ctx.healPlayer?.(this._healAfter, true); this._healAfter = 0; }
    return true;
  }

  swapSlots() { this.slots.reverse(); }

  // HUD：两式主动道术
  slotInfo() {
    return this.slots.map((id) => {
      const max = this.cdMax(id), m = this.maxCharges(id);
      return { id, glyph: ARTS[id].glyph, name: this.evos[id] ? EVOLUTIONS[id].name : ARTS[id].name, color: ARTS[id].color, level: this.arts[id], evo: !!this.evos[id], cd: this.cd[id] || 0, cdMax: max, charges: this._charges(id), maxCharges: m };
    });
  }

  ownedList() {
    const list = [];
    for (const id of this.slots) list.push({ id, icon: ARTS[id].glyph, name: this.evos[id] ? EVOLUTIONS[id].name : ARTS[id].name, level: this.arts[id], kind: 'art', evo: !!this.evos[id] });
    for (const [id, l] of Object.entries(this.passives)) list.push({ id, icon: PASSIVES[id].icon, name: PASSIVES[id].name, level: l, max: PASSIVES[id].max, kind: 'passive' });
    for (const [id, l] of Object.entries(this.weapons)) if (l) list.push({ id: 'w' + id, icon: '改', name: WEAPON_DEFS[id].name, level: l, kind: 'passive' });
    for (const id of Object.keys(this.relics)) list.push({ id, icon: RELICS[id].icon, name: RELICS[id].name, kind: 'relic' });
    return list;
  }

  dmg(base) { return base * this.stats.artDmg; }
  _charges(id) { return this.charges[id] ?? this.maxCharges(id); }
  reduceCd(v) { for (const id of this.slots) if (this.cd[id] > 0) this.cd[id] = Math.max(0, this.cd[id] - v); }

  // ---------------------------------------------------------------- 主更新
  update(dt, player) {
    this.player = player;
    if (this.stats.shieldMax > 0 && this.shield < this.stats.shieldMax) {
      this.shieldT += dt;
      if (this.shieldT >= this.stats.shieldCd) { this.shieldT = 0; this.shield++; this.ctx.onShieldReady?.(); }
    }
    this.echoT = Math.max(0, this.echoT - dt);
    for (const id of this.slots) {
      const m = this.maxCharges(id);
      if (this._charges(id) >= m) { this.cd[id] = 0; continue; }
      if (!(this.cd[id] > 0)) this.cd[id] = this.cdMax(id);
      this.cd[id] -= dt;
      if (this.cd[id] <= 0) { this.charges[id] = this._charges(id) + 1; this.cd[id] = this.charges[id] < m ? this.cdMax(id) : 0; this.ctx.onArtReady?.(id); }
    }
    this._updateProjectiles(dt);
    this._updateFields(dt);
    this._updateDecoys(dt);
    for (let i = this._q.length - 1; i >= 0; i--) {
      const q = this._q[i];
      q.t -= dt;
      if (q.t <= 0) { this._q.splice(i, 1); q.fn(); }
    }
  }

  later(t, fn) { this._q.push({ t, fn }); }

  // ---------------------------------------------------------------- 施放
  /** getAim() → { origin, dir, point, hand }，在出手瞬间再取一次，掐诀途中可以继续瞄准 */
  castSlot(i, getAim) {
    const id = this.slots[i];
    if (!id) return null;
    if (this._charges(id) <= 0) return null;
    this.charges[id] = this._charges(id) - 1;
    if (!(this.cd[id] > 0)) this.cd[id] = this.cdMax(id);
    const a = ARTS[id];
    this.echoT = this.stats.echo ? 5 : 0;
    this.later(0.13, () => this['_c_' + id](this.arts[id], getAim(), !!this.evos[id]));
    return a;
  }

  // 准星锥内的目标，按偏离角排序
  _cone(aim, range, cos, n = 99, los = true) {
    const E = this.ctx.enemies, out = [];
    for (const e of E.list) {
      if (!e.alive || e.dying || e.spawnT > 0.4) continue;
      const d = E.center(e, V()).sub(aim.origin), l = d.length();
      if (l > range) continue;
      const k = d.dot(aim.dir) / l;
      if (k < cos && l > 2) continue;
      if (los && this.ctx.world.blocked(aim.origin, E.center(e, V()))) continue;
      out.push({ e, k: k - l * 0.004 });
    }
    out.sort((a, b) => b.k - a.k);
    return out.slice(0, n).map((x) => x.e);
  }

  // ---- 敕令火符
  _c_fire(l, aim, evo) {
    const E = this.ctx.enemies, FX = this.ctx.effects;
    const mesh = new THREE.Mesh(this.fuGeo, this.fuMat);
    mesh.position.copy(aim.hand);
    this._glow(mesh, 0xffa040, 0.8);
    this.scene.add(mesh);
    const vel = aim.point.clone().sub(aim.hand).normalize().multiplyScalar(30);
    const dmg = [95, 140, 200][l - 1], r = 3.3 + l * 0.2;
    mesh.lookAt(aim.hand.clone().add(vel));
    Audio.whoosh();
    this.projectiles.push({
      obj: mesh, life: 1.6, vel, update: (pr, dt) => {
        pr.vel.y -= 3.5 * dt;
        const p0 = pr.obj.position.clone();
        pr.obj.position.addScaledVector(pr.vel, dt);
        pr.obj.rotateZ(dt * 16);
        for (let i = 0; i < 2; i++) FX.ember(p0.clone().lerp(pr.obj.position, Math.random()));
        const seg = pr.obj.position.clone().sub(p0), sl = seg.length();
        const dir = seg.divideScalar(sl || 1);
        const h = E.raycast(p0, dir, sl + 0.35), w = this.ctx.world.raycast(p0, dir, sl + 0.1);
        let at = null;
        if (h) at = h.point; else if (w) at = w; else if (pr.obj.position.y <= 0.1 || pr.life <= 0.05) at = pr.obj.position.clone();
        if (at) { pr.dead = true; this._explode(at.setY(Math.max(0.15, at.y)), r, dmg, evo); }
      },
    });
  }

  _explode(p, r, base, evo = false) {
    const E = this.ctx.enemies, FX = this.ctx.effects;
    let mult = 1;
    // 连携：焦米焚尸 / 引爆纸人
    for (const f of this.fields) if (f.kind === 'rice' && !f.burning && f.pos.distanceTo(V(p.x, 0, p.z)) < f.r + 1) { f.burning = true; f.life = Math.max(f.life, 4); this._combo('焦米焚尸'); }
    for (const d of this.decoyInst) if (d.inst.root.position.distanceTo(V(p.x, 0, p.z)) < r + 0.8) { d.t = 0; d.mult = 2; this._combo('纸人焚爆'); }
    for (const e of E.queryRadius(p, r)) {
      const dist = Math.hypot(e.root.position.x - p.x, e.root.position.z - p.z);
      const k = 1 - 0.45 * Math.min(1, dist / r);
      E.damage(e, this.dmg(base) * k * mult, { type: 'fire', knock: 0.8, dir: e.root.position.clone().sub(p).setY(0).normalize(), burn: this.dmg(16), burnT: 4 });
    }
    FX.fireBurst(p, r);
    Audio.explosion(p);
    const pd = this.player ? this.player.position.distanceTo(p) : 9;
    this.ctx.shake?.(0.55 * Math.max(0.15, 1 - pd / 22));
    if (evo) this._field('fire', V(p.x, 0, p.z), r * 0.85, 5, { dps: this.dmg(38) });
  }

  // ---- 定身符
  _c_seal(l, aim, evo) {
    const E = this.ctx.enemies;
    const tg = this._cone(aim, 24, 0.80, [3, 5, 7][l - 1]);
    const dur = [3.2, 3.8, 4.5][l - 1];
    if (!tg.length) { this.reduceCdOf('seal', 0.6); this._flyFu(aim.hand, aim.point, null); return; }
    Audio.whoosh();
    tg.forEach((e, i) => this.later(i * 0.035, () => this._flyFu(aim.hand, null, e, () => this.sealEnemy(e, dur, evo))));
  }

  reduceCdOf(id, frac) { if (this.cd[id] > 0) this.cd[id] *= 1 - frac; }

  _flyFu(from, to, e, onHit) {
    const E = this.ctx.enemies, FX = this.ctx.effects;
    const m = new THREE.Mesh(this.fuGeo, this.fuMat);
    m.position.copy(from);
    this._glow(m, 0xffd060, 0.6);
    this.scene.add(m);
    const side = V((Math.random() - 0.5) * 3, 1 + Math.random() * 1.6, (Math.random() - 0.5) * 3);
    const end = to || V();
    const dur = 0.16 + from.distanceTo(e ? e.headPos : to) / 65;
    let t = 0;
    this.projectiles.push({
      obj: m, life: 2, update: (pr, dt) => {
        t += dt / dur;
        if (e) end.copy(e.headPos);
        const k = Math.min(1, t);
        m.position.lerpVectors(from, end, k).addScaledVector(side, Math.sin(k * Math.PI) * 0.35);
        m.lookAt(end); m.rotateZ(t * 9);
        FX.trail(m.position, _gold);
        if (t >= 1) { pr.dead = true; if (e && e.alive && !e.dying) onHit?.(); else FX.sparks(m.position, 4); }
      },
    });
    void E;
  }

  sealEnemy(e, dur, evo) {
    const E = this.ctx.enemies, FX = this.ctx.effects;
    e.status.seal = Math.max(e.status.seal || 0, dur * (e.boss ? 0.35 : 1));
    e.status.sealEvo = evo;
    E.damage(e, this.dmg(12), { type: 'art', stun: dur });
    if (e.boss) e.posture += e.postureMax * 0.07;
    FX.gold(e.headPos.clone(), 10, 0.5);
    FX.shockRing(V(e.root.position.x, 0, e.root.position.z), 1.3, 0xffd860, 0.35);
    Audio.inkSnap();
    // 贴在额前的符纸
    if (!e.sealFu) { e.sealFu = new THREE.Mesh(new THREE.PlaneGeometry(0.11, 0.27), this.fuMat); this.scene.add(e.sealFu); }
    e.sealFu.visible = true;
  }

  // 被定住者死亡：五鬼封棺传咒
  onKill(e, info) {
    if (e.status.seal > 0 && e.status.sealEvo) {
      const near = this.ctx.enemies.queryRadius(e.root.position, 8).filter((o) => o !== e && o.alive && !o.dying && !(o.status.seal > 0)).sort((a, b) => a.root.position.distanceToSquared(e.root.position) - b.root.position.distanceToSquared(e.root.position)).slice(0, 2);
      const from = e.headPos.clone();
      near.forEach((o) => this._flyFu(from, null, o, () => this.sealEnemy(o, 2.4, true)));
    }
    if (this.stats.soul) this.reduceCd(this.stats.soul);
    if (this.stats.lifesteal) this.ctx.healPlayer?.(this.stats.lifesteal, true);
    if (this.evos.rice) for (const f of this.fields) if (f.kind === 'rice' && f.pos.distanceTo(V(e.root.position.x, 0, e.root.position.z)) < f.r + 0.3) { this.ctx.healPlayer?.(4, true); break; }
    if (this.stats.headBurst && info?.headshot && info.type === 'bullet') {
      const p = this.ctx.enemies.center(e, V());
      this.later(0.05, () => {
        this.ctx.effects.fireBurst(p, 1.6);
        Audio.explosion(p);
        for (const o of this.ctx.enemies.queryRadius(p, 2.6)) if (o !== e) this.ctx.enemies.damage(o, this.stats.headBurst, { type: 'fire', knock: 0.6, dir: o.root.position.clone().sub(p).setY(0).normalize() });
      });
    }
  }

  // ---- 掌心雷
  _c_thunder(l, aim, evo) {
    const E = this.ctx.enemies, FX = this.ctx.effects;
    const n = [4, 6, 8][l - 1], base = [80, 120, 170][l - 1];
    const first = this._cone(aim, 26, 0.90, 1)[0] || this._cone(aim, 14, 0.6, 1)[0];
    Audio.thunder(aim.hand);
    FX.flashLight(aim.hand, 0x9fd0ff, 14, 0.18, 14);
    if (!first) { FX.bolt(aim.hand, aim.point, 0xbfe0ff, 0.06, 0.22); this.reduceCdOf('thunder', 0.5); return; }
    const used = new Set([first]);
    let from = aim.hand.clone(), cur = first, dmg = base;
    const hop = (k) => {
      if (!cur || !cur.alive) { if (k < n) next(k); return; }
      const c = E.center(cur, V());
      FX.bolt(from, c, 0xcfe6ff, 0.05 + 0.03 * (1 - k / n), 0.22);
      FX.sparks(c, 6);
      from = c;
      const burning = cur.status.burnT > 0, inked = cur.status.ink > 0;
      const died = E.damage(cur, this.dmg(dmg), { type: 'art', stun: 0.7, dir: aim.dir, knock: 0.2 });
      if (burning) {
        this._combo('雷火爆燃');
        cur.status.burnT = 0;
        FX.fireBurst(c, 2.4); Audio.explosion(c);
        for (const o of E.queryRadius(c, 2.6)) if (o !== cur) E.damage(o, this.dmg(base * 0.7), { type: 'fire', knock: 0.7, dir: o.root.position.clone().sub(c).setY(0).normalize(), burn: this.dmg(10), burnT: 2 });
      }
      if (!inked) dmg *= 0.9;
      void died;
      if (k + 1 < n || inked) next(k + 1);
      else if (evo) this._skyBolt(c, base * 1.2);
    };
    const next = (k) => {
      let best = null, bd = 49;
      for (const o of E.list) {
        if (!o.alive || o.dying || used.has(o) || o.spawnT > 0.4) continue;
        let d = o.root.position.distanceToSquared(V(from.x, 0, from.z));
        if (o.status.ink > 0) d *= 0.3;
        if (d < bd) { bd = d; best = o; }
      }
      if (!best || used.size > 24) { if (evo) this._skyBolt(from, base * 1.2); return; }
      used.add(best); cur = best;
      this.later(0.045, () => hop(k));
    };
    hop(0);
  }

  _skyBolt(p, base) {
    const E = this.ctx.enemies, FX = this.ctx.effects;
    FX.bolt(V(p.x + (Math.random() - 0.5) * 3, 22, p.z), V(p.x, 0.1, p.z), 0xe8f4ff, 0.24, 0.35);
    FX.shockRing(V(p.x, 0, p.z), 4, 0x9fd0ff, 0.4);
    Audio.thunder(p);
    this.ctx.shake?.(0.35);
    for (const e of E.queryRadius(p, 4)) E.damage(e, this.dmg(base), { type: 'art', stun: 0.8 });
  }

  // ---- 八卦镜
  _c_bagua(l, aim, evo) {
    const E = this.ctx.enemies, FX = this.ctx.effects;
    const r = [8, 9.5, 11][l - 1], feet = V(aim.origin.x, 0, aim.origin.z);
    const f = V(aim.dir.x, 0, aim.dir.z).normalize();
    Audio.bagua();
    this.ctx.flash?.(0xffe8a0, 0.22);
    this.ctx.shake?.(0.3);
    // 立在面前的八卦光轮向前推出
    const disc = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), new THREE.MeshBasicMaterial({ map: FX._baguaTex, color: new THREE.Color(2.2, 1.7, 0.8), transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide }));
    disc.position.copy(aim.origin).addScaledVector(aim.dir, 0.9);
    disc.lookAt(aim.origin);
    this.scene.add(disc);
    let t = 0;
    this.projectiles.push({ obj: disc, life: 0.45, update: (pr, dt) => { t += dt / 0.45; disc.position.addScaledVector(aim.dir, dt * r * 2.0 * (1 - t * 0.6)); disc.scale.setScalar(0.8 + t * r * 0.75); disc.rotateZ(dt * 5); disc.material.opacity = (1 - t) * 0.9; } });
    FX.flashLight(aim.origin.clone().addScaledVector(aim.dir, 2), 0xffe080, 34, 0.3, r * 2);
    for (const e of E.queryRadius(feet, r)) {
      const to = e.root.position.clone().sub(feet).setY(0), d = to.length() || 1;
      to.divideScalar(d);
      if (to.dot(f) < 0.45 && d > 1.6) continue;
      E.damage(e, this.dmg([70, 110, 160][l - 1]), { type: 'art', knock: 3.0 - d / r * 1.2, dir: to, stun: 0.5, slow: 0.4, slowT: 2 });
    }
    // 反弹弹幕
    for (const p of E.projectiles) {
      if (p.kind === 'meteor') continue;
      const d = p.obj.position.clone().sub(aim.origin);
      if (d.length() < r + 2 && d.normalize().dot(aim.dir) > 0.3) { p.life = 0; FX.gold(p.obj.position, 12, 0.6); const t2 = E.nearest(p.obj.position, 20); if (t2) this._bolt2(p.obj.position.clone(), t2, 60); }
    }
    this.shield = Math.max(this.shield, 1);
    if (evo) this._field('taiji', feet, 3.4, 5, { dps: this.dmg(20), heal: 7 });
  }

  _bolt2(from, e, dmg) { this.ctx.effects.bolt(from, this.ctx.enemies.center(e, V()), 0xffe8a0, 0.05, 0.2); this.ctx.enemies.damage(e, this.dmg(dmg), { type: 'art', stun: 0.3 }); }

  // ---- 糯米阵
  _c_rice(l, aim) {
    const g = this._ground(aim, 18);
    this._toss(aim.hand, g, 0xfff8e8, () => {
      this._field('rice', g, [3.4, 3.9, 4.5][l - 1], [6, 7, 8][l - 1], { dps: this.dmg([26, 38, 54][l - 1]) });
      Audio.ricesplash();
    });
  }

  // 落点：准星所指的地面
  _ground(aim, maxD) {
    const p = aim.point.clone();
    const d = V(p.x - aim.origin.x, 0, p.z - aim.origin.z), l = d.length();
    if (l > maxD) { d.multiplyScalar(maxD / l); p.set(aim.origin.x + d.x, 0, aim.origin.z + d.z); }
    return p.setY(0);
  }

  _toss(from, to, color, done) {
    const FX = this.ctx.effects;
    const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: this.glowTex, color, blending: THREE.AdditiveBlending, depthWrite: false }));
    s.scale.setScalar(0.4); s.position.copy(from); this.scene.add(s);
    const dur = 0.22 + from.distanceTo(to) / 48;
    let t = 0;
    const c = new THREE.Color(color);
    this.projectiles.push({ obj: s, life: 3, update: (pr, dt) => { t += dt / dur; const k = Math.min(1, t); s.position.lerpVectors(from, to, k); s.position.y += Math.sin(k * Math.PI) * 1.2; FX.trail(s.position, c); if (t >= 1) { pr.dead = true; done(); } } });
  }

  // ---- 墨斗线
  _c_ink(l, aim, evo) {
    const len = [12, 14, 16][l - 1], g = this._ground(aim, 12);
    const f = V(aim.dir.x, 0, aim.dir.z).normalize(), side = V(-f.z, 0, f.x);
    Audio.inkSnap();
    const opt = { dmg: this.dmg([45, 65, 90][l - 1]), dur: [6, 7, 8][l - 1] };
    const lines = evo ? [[g, side], [g.clone().addScaledVector(f, 2.6), side.clone().applyAxisAngle(UPV, 0.42)], [g.clone().addScaledVector(f, 2.6), side.clone().applyAxisAngle(UPV, -0.42)]] : [[g, side]];
    lines.forEach(([c, d], i) => this.later(i * 0.07, () => this._inkLine(c, d, len, opt)));
  }

  _inkLine(c, dir, len, { dmg, dur }) {
    const E = this.ctx.enemies, FX = this.ctx.effects;
    const a = c.clone().addScaledVector(dir, -len / 2), g = new THREE.Group();
    const post = new THREE.MeshStandardMaterial({ color: 0x2a1208, roughness: 0.6 });
    for (const y of [0.35, 0.8, 1.25]) {
      const core = new THREE.Mesh(new THREE.CylinderGeometry(0.012, 0.012, len, 6), new THREE.MeshBasicMaterial({ color: 0x120303 }));
      const glow = new THREE.Mesh(new THREE.CylinderGeometry(0.045, 0.045, len, 8, 1, true), new THREE.MeshBasicMaterial({ color: new THREE.Color(2.2, 0.22, 0.12), transparent: true, blending: THREE.AdditiveBlending, depthWrite: false }));
      for (const m of [core, glow]) { m.rotation.x = Math.PI / 2; m.position.y = y; g.add(m); }
      glow.userData.g = true;
    }
    for (const s of [-1, 1]) { const m = new THREE.Mesh(new THREE.CylinderGeometry(0.03, 0.045, 1.6, 8), post); m.position.set(0, 0.75, s * len / 2); m.castShadow = true; g.add(m); }
    g.position.copy(c); g.lookAt(c.clone().add(dir));
    this.scene.add(g);
    for (let i = 0; i < 26; i++) FX.trail(a.clone().addScaledVector(dir, i / 26 * len).setY(0.3 + Math.random()), _red);
    const hit = new Map();
    let grow = 0;
    this.fields.push({
      obj: g, life: dur, maxLife: dur, kind: 'ink', pos: c.clone(), r: len / 2, update: (f, dt) => {
        grow = Math.min(1, grow + dt * 7);
        g.scale.set(1, 1, grow);
        const op = Math.min(1, f.life * 1.5) * (0.55 + Math.random() * 0.25);
        g.children.forEach((m) => { if (m.userData.g) m.material.opacity = op; });
        for (const [e, t] of hit) { if (t - dt <= 0) hit.delete(e); else hit.set(e, t - dt); }
        for (const e of E.list) {
          if (!e.alive || e.dying || hit.has(e) || e.root.position.y > 1.5) continue;
          const rx = e.root.position.x - a.x, rz = e.root.position.z - a.z;
          const t = rx * dir.x + rz * dir.z;
          if (t < -0.3 || t > len + 0.3) continue;
          if (Math.abs(rx * dir.z - rz * dir.x) > 0.35 + e.radius) continue;
          hit.set(e, 2.4);
          e.status.ink = 6;
          E.damage(e, dmg, { type: 'art', root: 1.5 });
          FX.sparks(E.center(e, V()), 10);
          Audio.inkSnap();
        }
      },
    });
  }

  // ---- 三清铃
  _c_bell(l, aim, evo) {
    const E = this.ctx.enemies, FX = this.ctx.effects;
    const r = [8, 9.5, 11][l - 1], feet = V(aim.origin.x, 0, aim.origin.z);
    Audio.bell();
    for (let i = 0; i < 3; i++) this.later(i * 0.13, () => { FX.shockRing(feet, r * (0.5 + i * 0.25), i === 2 ? 0xfff0c0 : 0xe0c080, 0.55); if (i) Audio.bell(); });
    let n = 0;
    for (const e of E.queryRadius(feet, r)) {
      n++;
      const ghost = e.cfg.tags.includes('ghost');
      E.damage(e, this.dmg(ghost ? [90, 140, 200][l - 1] : 18), { type: 'art', stun: [1.8, 2.3, 2.8][l - 1] });
      e.atkT = -1; e.anim.atk = -1; e.anim.cast = -1; e.shotCd = Math.max(e.shotCd, 2);
      if (e.boss) e.posture += e.postureMax * 0.22;
    }
    if (evo && n) this.reduceCd(Math.min(6, n * 0.5));
  }

  // ---- 纸人替身
  _c_paperman(l, aim, evo) {
    const E = this.ctx.enemies, FX = this.ctx.effects, g = this._ground(aim, 16);
    for (let k = 0; k < (evo ? 2 : 1); k++) {
      const p = g.clone();
      if (k) p.add(V(Math.random() * 4 - 2, 0, Math.random() * 4 - 2));
      this._toss(aim.hand, p, 0xffb0b0, () => {
        const inst = instantiate(getTemplate('paper'));
        inst.root.position.copy(p);
        inst.root.rotation.y = Math.atan2(aim.origin.x - p.x, aim.origin.z - p.z);
        inst.uber.uRimExtra.value.set(0xff7070).multiplyScalar(0.7);
        this.scene.add(inst.root);
        this.decoyInst.push({ inst, t: 6, anim: 0, mult: 1, dmg: [120, 180, 260][l - 1] });
        E.decoys.push({ pos: inst.root.position, t: 6 });
        FX.puff(p.clone().setY(1), new THREE.Color(1, 0.8, 0.8), 24);
        Audio.paperRustle(p);
      });
    }
  }

  _updateDecoys(dt) {
    for (let i = this.decoyInst.length - 1; i >= 0; i--) {
      const d = this.decoyInst[i];
      d.t -= dt; d.anim += dt;
      posePaper(d.inst.bones, { t: d.anim, phase: d.anim * 2, speedK: 0.3, atk: -1, seed: 1 });
      d.inst.root.position.y = Math.abs(Math.sin(d.anim * 4)) * 0.06;
      if (d.t <= 0) {
        const p = d.inst.root.position.clone().setY(0.6), r = 4.2;
        this.ctx.effects.fireBurst(p, r); this.ctx.effects.paperBurn(p);
        Audio.explosion(p); this.ctx.shake?.(0.3);
        for (const e of this.ctx.enemies.queryRadius(p, r)) this.ctx.enemies.damage(e, this.dmg(d.dmg) * d.mult, { type: 'fire', knock: 1, dir: e.root.position.clone().sub(p).setY(0).normalize(), burn: 12, burnT: 2 });
        for (const q of this.ctx.enemies.decoys) if (q.pos === d.inst.root.position) q.t = 0;
        this.scene.remove(d.inst.root);
        this.decoyInst.splice(i, 1);
      }
    }
  }

  // ---- 桃木剑阵
  _sword() {
    const src = getModel('gun_sword');
    if (src) {
      const g = src.clone(true); g.traverse((o) => { o.layers.set(0); });
      const w = new THREE.Group(); g.position.z = 0.3; w.add(g); return w;
    }
    return buildPeachSword();
  }

  _c_swords(l, aim, evo) {
    const E = this.ctx.enemies, FX = this.ctx.effects;
    const n = [6, 8, 11][l - 1] * (evo ? 2 : 1), base = [42, 56, 74][l - 1];
    Audio.bell();
    for (let i = 0; i < n; i++) {
      const s = this._sword();
      s.scale.setScalar(1.15);
      this._glow(s, 0xffa060, 0.7);
      this.scene.add(s);
      const u = (i - (n - 1) / 2) / Math.max(1, n - 1);
      let t = -i * 0.03, tgt = null, vel = null;
      const hit = new Set();
      this.projectiles.push({
        obj: s, life: 4, update: (pr, dt) => {
          t += dt;
          const P = this.player;
          if (!vel) {
            // 扇形悬于身后
            const q = new THREE.Quaternion().setFromEuler(new THREE.Euler(P.pitch * 0.5, P.yaw, 0, 'YXZ'));
            const home = V(u * 3.4, 1.25 - Math.abs(u) * 1.1, -0.6).applyQuaternion(q).add(P.position);
            const k = 1 - Math.exp(-dt * 12);
            if (t < 0.02) s.position.copy(P.position).add(V(0, -0.6, 0)); else s.position.lerp(home, k);
            s.quaternion.slerp(q, k);
            s.visible = t > 0;
            if (t > 0.42 + i * 0.075) {
              const A = this.ctx.getAim();
              const c = this._cone(A, 34, 0.72, 8);
              c.sort((a, b) => (b.status.seal > 0 ? 1 : 0) - (a.status.seal > 0 ? 1 : 0));
              tgt = c.length ? c[i % Math.min(c.length, 4)] : null;
              vel = (tgt ? E.center(tgt, V()) : A.point.clone()).sub(s.position).normalize().multiplyScalar(36);
              Audio.whoosh();
            }
            return;
          }
          if (tgt && tgt.alive && !tgt.dying) vel.lerp(E.center(tgt, V()).sub(s.position).normalize().multiplyScalar(38), 1 - Math.exp(-dt * 14));
          const p0 = s.position.clone();
          s.position.addScaledVector(vel, dt);
          s.lookAt(p0.sub(vel));
          FX.trail(s.position, _org);
          for (const e of E.queryRadius(s.position, 0.55)) {
            if (hit.has(e) || Math.abs(E.center(e, V()).y - s.position.y) > e.height * 0.75) continue;
            hit.add(e);
            E.damage(e, this.dmg(base), { type: 'art', knock: 0.3, dir: vel.clone().normalize(), point: s.position.clone() });
            FX.sparks(s.position, 8); Audio.swordHit();
            if (!evo || hit.size > 3) { pr.dead = true; break; }
            tgt = null;
          }
          if (s.position.y < 0.05 || this.ctx.world.obstacles.some((b) => b.containsPoint(s.position))) { pr.dead = true; FX.sparks(s.position, 6); }
        },
      });
    }
  }

  // ---- 七星剑诀
  _c_beidou(l, aim, evo) {
    const c = this._ground(aim, 26), base = [90, 130, 185][l - 1];
    const pattern = [[0, 0], [1.1, 0.25], [2.0, 0.1], [2.9, 0.35], [3.3, 1.35], [4.4, 1.55], [4.5, 0.4]];
    const FX = this.ctx.effects;
    FX.baguaDecal(c, 5, 1.4, 0xc0b0ff, 0.8);
    Audio.bell();
    for (let r = 0; r < (evo ? 2 : 1); r++) {
      const rot = Math.random() * Math.PI * 2, sc = 1.7;
      pattern.forEach(([x, z], i) => {
        const px = (x - 2.2) * sc, pz = (z - 0.8) * sc;
        const p = V(c.x + px * Math.cos(rot) - pz * Math.sin(rot), 0, c.z + px * Math.sin(rot) + pz * Math.cos(rot));
        this.later(0.25 + r * 0.9 + i * 0.09, () => this._star(p, this.dmg(base) * (r ? 2 : 1), r > 0));
      });
    }
  }

  _star(p, dmg, crit) {
    const FX = this.ctx.effects, E = this.ctx.enemies;
    const star = new THREE.Sprite(new THREE.SpriteMaterial({ map: this.glowTex, color: 0xd0c0ff, blending: THREE.AdditiveBlending, depthWrite: false }));
    star.scale.setScalar(1.8);
    star.position.set(p.x, 18, p.z);
    this.scene.add(star);
    this.projectiles.push({
      obj: star, life: 0.6, update: (pr, dt) => {
        const y0 = pr.obj.position.y;
        pr.obj.position.y -= dt * 70;
        for (let i = 0; i < 3; i++) FX.trail(V(p.x, y0 + (pr.obj.position.y - y0) * Math.random(), p.z), _vio);
        if (pr.obj.position.y <= 0.5) {
          pr.dead = true;
          FX.pillar(p, 0xc0b0ff, 7, 0.9, 0.45);
          FX.shockRing(p, 2.4, 0xc0b0ff, 0.4);
          FX.flashLight(p.clone().setY(1), 0xb0a0ff, 46, 0.25, 9);
          Audio.thunder(p);
          this.ctx.shake?.(0.14);
          for (const e of E.queryRadius(p, 2.2)) E.damage(e, dmg, { type: 'art', stun: 0.5, crit });
        }
      },
    });
  }

  _glow(obj, color, size) {
    const g = new THREE.Sprite(new THREE.SpriteMaterial({ map: this.glowTex, color, blending: THREE.AdditiveBlending, depthWrite: false, opacity: 0.75 }));
    g.scale.setScalar(size); obj.add(g); obj.userData.glow = g;
    return g;
  }

  _combo(name) {
    if (this._comboT && performance.now() - this._comboT < 700) return;
    this._comboT = performance.now();
    this.ctx.onCombo?.(name);
    this.addUlt(4);
  }

  // ---------------------------------------------------------------- 地面法阵
  _field(kind, pos, r, dur, opt) {
    const E = this.ctx.enemies, FX = this.ctx.effects;
    const mat = new THREE.MeshBasicMaterial({ map: kind === 'rice' ? this.riceTex : kind === 'taiji' ? FX._baguaTex : this.glowTex, color: kind === 'taiji' ? 0xffe8a0 : kind === 'fire' ? 0xff6020 : 0xffffff, transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -4, polygonOffsetUnits: -4 });
    if (kind !== 'rice') mat.blending = THREE.AdditiveBlending;
    else { mat.dispose(); }
    const obj = new THREE.Mesh(new THREE.CircleGeometry(r, 48), kind === 'rice' ? new THREE.MeshStandardMaterial({ map: this.riceTex, transparent: true, depthWrite: false, roughness: 0.9, emissive: 0x443c30, emissiveMap: this.riceTex, polygonOffset: true, polygonOffsetFactor: -4, polygonOffsetUnits: -4 }) : mat);
    obj.rotation.x = -Math.PI / 2;
    obj.position.set(pos.x, 0.045, pos.z);
    if (kind === 'rice') FX.puff(pos.clone().setY(0.4), new THREE.Color(1, 1, 0.95), 22, false);
    this.scene.add(obj);
    let tick = 0, grow = 0;
    this.fields.push({
      obj, life: dur, maxLife: dur, kind, pos: V(pos.x, 0, pos.z), r, burning: false, update: (f, dt) => {
        grow = Math.min(1, grow + dt * 6);
        obj.scale.setScalar(grow);
        const k = f.life / f.maxLife;
        obj.material.opacity = Math.min(1, k * 4) * (kind === 'fire' ? 0.7 : 1);
        if (kind === 'taiji') {
          obj.rotation.z += dt * 1.4;
          const P = this.player;
          if (P && Math.hypot(P.position.x - pos.x, P.position.z - pos.z) < r) this.ctx.healRaw?.(opt.heal * dt);
        }
        if ((kind === 'fire' || f.burning) && Math.random() < dt * 34) FX.fire(pos, r * 0.85, 3);
        tick -= dt;
        if (tick > 0) return;
        tick = 0.4;
        for (const e of E.queryRadius(pos, r)) {
          if (e.root.position.y > 1.2) continue;
          if (f.burning) E.damage(e, opt.dps * 3 * 0.4, { type: 'fire', slow: 0.55, slowT: 0.8, dot: true, burn: 12, burnT: 2 });
          else if (kind === 'rice') E.damage(e, opt.dps * 0.4, { type: 'art', slow: 0.55, slowT: 0.8, vsTag: { tag: 'jiangshi', mult: 2 }, dot: true });
          else if (kind === 'taiji') E.damage(e, opt.dps * 0.4, { type: 'art', slow: 0.3, slowT: 0.8, dot: true });
          else E.damage(e, opt.dps * 0.4, { type: 'fire', dot: true, burn: 14, burnT: 1.5 });
        }
      },
    });
  }

  _updateProjectiles(dt) {
    for (let i = this.projectiles.length - 1; i >= 0; i--) {
      const p = this.projectiles[i];
      p.life -= dt;
      p.update?.(p, dt);
      if (p.life <= 0 || p.dead) { this.scene.remove(p.obj); this.projectiles.splice(i, 1); }
    }
  }

  _updateFields(dt) {
    for (let i = this.fields.length - 1; i >= 0; i--) {
      const f = this.fields[i];
      f.life -= dt;
      f.update?.(f, dt);
      if (f.life <= 0) { this.scene.remove(f.obj); this.fields.splice(i, 1); }
    }
  }

  // ---------------------------------------------------------------- 天师降魔（大招）
  get ultReady() { return this.ult >= 100; }
  addUlt(v) { this.ult = Math.min(100, this.ult + v * this.stats.ultMult); }

  castUlt(player) {
    if (!this.ultReady) return false;
    this.ult = 0;
    const E = this.ctx.enemies, FX = this.ctx.effects;
    const feet = V(player.position.x, 0, player.position.z);
    FX.baguaDecal(feet, 10, 2.2, 0xffe080, 0.75);
    FX.shockRing(feet, 26, 0xffe080, 1.2);
    // 八方起光柱（不罩住视线）
    for (let i = 0; i < 8; i++) { const a = i * Math.PI / 4 + 0.39; FX.pillar(V(feet.x + Math.sin(a) * 9, 0, feet.z + Math.cos(a) * 9), 0xffd880, 14, 0.42, 1.4); }
    Audio.ultCast();
    this.ctx.shake?.(0.6);
    this.ctx.onUlt?.();
    player.invuln = Math.max(player.invuln, 1.6);
    const targets = E.list.filter((e) => e.alive && !e.dying && e.root.position.distanceTo(feet) < 28);
    targets.sort((a, b) => a.root.position.distanceToSquared(feet) - b.root.position.distanceToSquared(feet));
    targets.forEach((e, i) => {
      this.later(0.25 + i * 0.045, () => {
        if (!e.alive || e.dying) return;
        const c = E.center(e, V());
        FX.bolt(c.clone().setY(20), c.clone().setY(e.root.position.y), 0xffd890, 0.13, 0.34);
        Audio.thunder(e.root.position);
        E.damage(e, this.dmg(e.boss ? 480 : 340), { type: 'art', stun: 1.8 });
        if (e.boss) e.posture += e.postureMax * 0.25;
      });
    });
    this.ctx.healPlayer?.(0.3, false, true);
    return true;
  }

  // 金光护体
  absorb() {
    if (this.shield > 0) { this.shield--; this.shieldT = 0; Audio.shieldBreak(); return true; }
    return false;
  }
}

const _gold = new THREE.Color(1, 0.8, 0.3), _red = new THREE.Color(1, 0.2, 0.12), _org = new THREE.Color(1, 0.6, 0.3), _vio = new THREE.Color(0.75, 0.7, 1);
void TALISMAN;
