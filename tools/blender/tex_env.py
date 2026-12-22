"""合成场景用的无缝 PBR 贴图（albedo / normal / ORM），输出到 public/textures/。
全部由高度场推导：先造高度，再算法线、凹缝 AO、积尘与苔藓。
用法：python tools/blender/tex_env.py [名字...]   （普通 Python + numpy + scipy + pillow）
"""
import math, os, sys
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as nd

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, 'public', 'textures')
os.makedirs(OUT, exist_ok=True)


def fnoise(n, beta, seed, lo=1, hi=420, aniso=(1, 1)):
    """周期性分形噪声（频域合成），均值 0 方差 1。aniso 拉伸 (y, x)"""
    r = np.random.default_rng(seed)
    w = np.fft.rfft2(r.normal(size=(n, n)))
    fy = np.fft.fftfreq(n)[:, None] * n / aniso[0]
    fx = np.fft.rfftfreq(n)[None] * n / aniso[1]
    f = np.hypot(fx, fy)
    f[0, 0] = 1
    a = f ** (-beta / 2)
    a[f < lo] = 0
    if hi:
        a *= np.exp(-(f / hi) ** 2)
    a[0, 0] = 0
    x = np.fft.irfft2(w * a, s=(n, n))
    return ((x - x.mean()) / x.std()).astype(np.float32)


def sm(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def blur(x, s):
    return nd.gaussian_filter(x, s, mode='wrap')


def normal(h, strength):
    """h 单位：像素高度"""
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * .5 * strength
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * .5 * strength
    l = 1 / np.sqrt(dx * dx + dy * dy + 1)
    return np.stack([-dx * l * .5 + .5, dy * l * .5 + .5, l * .5 + .5], -1)


def cavity(h, s):
    """凹处 → 0，平处 → 1"""
    d = h - blur(h, s)
    return np.clip(1 + d / (d.std() * 2.2 + 1e-6), 0, 1)


def lerp(a, b, t):
    if np.ndim(t) == 2:
        t = t[..., None]
    return a + (b - a) * t


def C(*c):
    return np.array(c, np.float32)[None, None] / 255


def voronoi_edge(n, k, seed, jitter=.9, sy=1.0):
    """周期 Voronoi：返回 (到边界的距离, 单元编号)"""
    r = np.random.default_rng(seed)
    g = (np.stack(np.meshgrid(np.arange(k), np.arange(k), indexing='ij'), -1).reshape(-1, 2) + .5 + (r.random((k * k, 2)) - .5) * jitter) / k * n
    P = np.concatenate([g + np.array([i, j]) * n for i in (-1, 0, 1) for j in (-1, 0, 1)])
    ids = np.tile(np.arange(k * k), 9)
    from scipy.spatial import cKDTree
    T = cKDTree(P)
    yy, xx = np.mgrid[0:n, 0:n]
    d, i = T.query(np.stack([yy.ravel(), xx.ravel()], 1), k=2, workers=-1)
    return (d[:, 1] - d[:, 0]).reshape(n, n).astype(np.float32), ids[i[:, 0]].reshape(n, n)


def save(name, col, h, nrm, rough, ao, metal=None, q=78):
    col = np.clip(col, 0, 1)
    Image.fromarray((col * 255).astype(np.uint8)).save(os.path.join(OUT, name + '_c.webp'), quality=q, method=6)
    Image.fromarray((np.clip(normal(h, nrm), 0, 1) * 255).astype(np.uint8)).save(os.path.join(OUT, name + '_n.webp'), quality=80, method=6)
    m = np.zeros_like(ao) if metal is None else metal
    orm = np.stack([np.clip(ao, 0, 1), np.clip(rough, .04, 1), np.clip(m, 0, 1)], -1)
    Image.fromarray((orm * 255).astype(np.uint8)).resize((col.shape[0] // 2,) * 2, Image.BOX).save(os.path.join(OUT, name + '_r.webp'), quality=76, method=6)
    print(name, sum(os.path.getsize(os.path.join(OUT, name + e)) for e in ('_c.webp', '_n.webp', '_r.webp')) // 1024, 'KB', flush=True)


# ---------------------------------------------------------------- 青石板（4.8 米一循环）
def paving():
    n = 2048
    r = np.random.default_rng(3)
    ids = np.zeros((n, n), np.int32)
    ed = np.full((n, n), 1e9, np.float32)
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    rows = [0, .12, .235, .37, .49, .615, .74, .865, 1.0]
    wob = fnoise(n, 3, 5, 2, 40) * 3.2
    k = 0
    for a, b in zip(rows, rows[1:]):
        y0, y1 = a * n, b * n
        cols = [0]
        while cols[-1] < 1:
            cols.append(cols[-1] + r.uniform(.13, .27))
        cols = np.array(cols) / cols[-1]
        off = r.random() * n
        for c0, c1 in zip(cols, cols[1:]):
            k += 1
            x0, w = (c0 * n + off) % n, (c1 - c0) * n
            dx = np.minimum((xx - x0 + wob) % n, (x0 + w - xx - wob) % n)
            ins = ((xx - x0 + wob) % n) < w
            dy = np.minimum(yy - y0 + wob, y1 - yy - wob)
            m = ins & (yy + wob >= y0) & (yy + wob < y1)
            # 圆角
            q = 26
            ex, ey = np.maximum(q - dx, 0), np.maximum(q - dy, 0)
            d = np.where((dx < q) & (dy < q), q - np.hypot(ex, ey), np.minimum(dx, dy))
            ed = np.where(m, d, ed)
            ids[m] = k
    ed = np.where(ed > 1e8, 0, ed)
    rough_e = ed + fnoise(n, 1.9, 7, 12) * 4.0
    chip = np.clip(fnoise(n, 2.2, 21, 5) - 1.0, 0, 3) * 13
    gap = sm(3, 13, rough_e - chip * sm(60, 10, ed))
    tilt = np.array([r.normal(0, 1, 3) for _ in range(k + 2)], np.float32)
    # 单块的倾斜与高差
    cy = nd.mean(yy, ids, np.arange(k + 2))
    base = tilt[ids, 0] * 4.5 + (yy - cy[ids]) / 200 * tilt[ids, 1] * 2.4
    wear = blur(np.minimum(ed, 70), 9) * .13
    fine = fnoise(n, 1.9, 11, 10) * 1.0 + fnoise(n, 2.4, 12, 3) * 2.2
    pits = -np.clip(fnoise(n, 1.0, 13, 60, 400) - 1.7, 0, 4) * 3.2
    # 裂缝
    ce, ci = voronoi_edge(n, 5, 17)
    ce = np.abs(ce + fnoise(n, 2.4, 18, 4) * 15)
    crk = sm(3.4, 0, ce) * (r.random(ci.max() + 1)[ci] > .45) * sm(6, 20, ed) * (r.random(k + 2)[ids] > .45)
    h = (base + wear + fine + pits) * gap - (1 - gap) * 15 - crk * 7
    cv = cavity(h, 14)
    tone = r.normal(0, 1, k + 2)[ids]
    warm = r.random(k + 2)[ids]
    c = lerp(C(92, 96, 98), C(118, 113, 102), warm)
    c = c * (1 + tone * .085 + fnoise(n, 2.2, 31, 2) * .075 + fnoise(n, 1.2, 32, 20) * .06)[..., None]
    c = lerp(c, C(146, 142, 132), np.clip(sm(24, 6, ed) * gap * (fnoise(n, 1.8, 33, 6) * .4 + .5), 0, .55))
    lich = sm(.95, 1.5, fnoise(n, 2.0, 41, 5)) * .5
    c = lerp(c, C(132, 136, 118), lich)
    moss = np.clip((1 - gap) * 1.1 + sm(.15, 1.6, fnoise(n, 2.5, 42, 2)) * sm(46, 4, ed) * 1.2 + (1 - cv) * .25, 0, 1) * sm(-.5, .9, fnoise(n, 2.6, 43, 1.5))
    mossc = lerp(C(34, 44, 22), C(66, 78, 34), np.clip(fnoise(n, 1.0, 44, 40) * .25 + .5, 0, 1))
    dirt = np.clip((1 - gap) + (1 - cv) * .3, 0, 1)
    c = lerp(c, C(46, 41, 34), dirt * .88)
    c = lerp(c, mossc, moss * .85)
    c = c * (1 - crk[..., None] * .55)
    h = h + moss * (3.5 + fnoise(n, 1.0, 45, 60) * 1.4)
    ro = .70 + fnoise(n, 1.8, 51, 6) * .05 - sm(20, 80, ed) * .12 + dirt * .2 + moss * .2
    ao = np.clip(.45 + gap * .55, 0, 1) * (.65 + cv * .35)
    save('paving', c, h, .55, ro, ao)


# ---------------------------------------------------------------- 青砖墙（2.4 米）
def brick():
    n = 2048
    r = np.random.default_rng(8)
    rows, cols = 30, 9
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    wx, wy = fnoise(n, 2.6, 2, 6) * 2.6, fnoise(n, 2.6, 3, 6) * 2.2
    v = (yy + wy) / n * rows
    ri = np.floor(v).astype(int) % rows
    off = (ri % 2) * .5 + r.normal(0, .03, rows)[ri]
    u = (xx + wx) / n * cols + off
    ci = np.floor(u).astype(int) % cols
    fu, fv = (u % 1) * n / cols, (v % 1) * n / rows
    W, H = n / cols, n / rows
    ed = np.minimum(np.minimum(fu, W - fu), np.minimum(fv, H - fv))
    bid = ri * cols + ci
    gap = sm(2.2, 7.5, ed + fnoise(n, 1.8, 5, 20) * 1.7 - np.clip(fnoise(n, 2, 6, 10) - 1.1, 0, 3) * 7)
    tone = r.normal(0, 1, rows * cols)[bid]
    dep = r.normal(0, 1, rows * cols)[bid]
    lost = (r.random(rows * cols) > .965)[bid]
    h = gap * (10 + dep * 2.2 + fnoise(n, 1.7, 9, 14) * 1.6) - lost * gap * 9
    pits = np.clip(fnoise(n, 1.2, 10, 40) - 1.5, 0, 4) * 2.4
    h -= pits * gap
    c = lerp(C(84, 90, 94), C(104, 101, 94), r.random(rows * cols)[bid])
    c = c * (1 + tone * .12 + fnoise(n, 1.6, 12, 10) * .07)[..., None]
    c = lerp(C(126, 119, 104) * (1 + fnoise(n, 1.2, 13, 30) * .08)[..., None], c, gap)
    st = sm(.2, 1.7, fnoise(n, 2.6, 14, 1.5, None, (.5, 2)))
    c = lerp(c, C(40, 40, 36), st * .62)
    ms = sm(.7, 1.7, fnoise(n, 2.3, 15, 2)) * (.4 + .6 * (1 - gap))
    c = lerp(c, C(56, 66, 34), ms * .7)
    # 残存白灰
    pl = sm(.75, .95, fnoise(n, 2.7, 16, 1.5) + fnoise(n, 1.8, 17, 12) * .16)
    c = lerp(c, C(168, 160, 142) * (1 + fnoise(n, 1.8, 18, 5) * .07)[..., None], pl * .92)
    h = lerp(h[..., None], (15 + fnoise(n, 2.2, 19, 6) * .9)[..., None], pl)[..., 0]
    cv = cavity(h, 10)
    save('brick', c, h, .62, .86 + fnoise(n, 1.7, 20, 8) * .05 - pl * .05, (.5 + gap * .5) * (.7 + cv * .3))


# ---------------------------------------------------------------- 粉墙（3 米）：水渍、龟裂、剥落露砖
def plaster():
    n = 2048
    b = np.asarray(Image.open(os.path.join(OUT, 'brick_c.webp')).convert('RGB'), np.float32) / 255
    f = fnoise(n, 2.8, 61, 1.5) + fnoise(n, 1.9, 62, 12) * .15
    lost = sm(1.18, 1.24, f)
    rim = sm(.95, 1.18, f) * (1 - lost)
    c = C(172, 163, 144) * (1 + fnoise(n, 2.3, 63, 3) * .06 + fnoise(n, 1.4, 64, 20) * .035)[..., None]
    run = sm(-.1, 1.9, fnoise(n, 2.2, 65, 2, None, (.16, 2.2)))
    c = lerp(c, C(92, 84, 68), run * .55)
    c = lerp(c, C(70, 74, 52), sm(.9, 2.0, fnoise(n, 2.5, 66, 2)) * .5)
    ce, ci = voronoi_edge(n, 9, 67)
    ce = np.abs(ce + fnoise(n, 2.2, 68, 5) * 10)
    r = np.random.default_rng(1)
    crk = sm(2.2, 0, ce) * (r.random(ci.max() + 1)[ci] > .4)
    c = c * (1 - crk[..., None] * .5)
    c = lerp(c, c * .72, rim * .5)
    c = lerp(c, b * .85, lost)
    h = fnoise(n, 2.4, 69, 4) * 1.8 + fnoise(n, 1.4, 70, 30) * .55 - crk * 4 + rim * 2.2
    h = h * (1 - lost) - lost * 11
    save('plaster', c, h, .55, .90 + fnoise(n, 2, 71, 5) * .03, 1 - crk * .4 - lost * .25)


# ---------------------------------------------------------------- 老木板（2 米，纹理沿竖向 v）
def wood(name, dark, light, planks, seed, paint=None, wearf=.5, rough=.72):
    n = 2048
    r = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    ed = np.concatenate([[0], np.cumsum(r.uniform(.8, 1.25, planks))])
    ed = ed / ed[-1] * n
    pi_ = np.clip(np.searchsorted(ed, xx[0], side='right') - 1, 0, planks - 1)[None].repeat(n, 0)
    dx = np.minimum(xx - ed[pi_], ed[pi_ + 1] - xx) + fnoise(n, 2, seed + 1, 4, None, (.2, 1)) * 1.4
    gap = sm(1.5, 7, dx)
    # 逐板错位的木纹
    g1 = fnoise(n, 2.1, seed + 2, 3, None, (.055, 1))
    g2 = fnoise(n, 1.5, seed + 3, 20, None, (.03, 1))
    sh = r.integers(0, n, planks)
    ix = (np.arange(n)[:, None] + sh[pi_]) % n
    g1, g2 = g1[ix, np.arange(n)[None]], g2[ix, np.arange(n)[None]]
    # 年轮带与节疤
    ring = np.sin(g1 * 5.5 + g2 * .5) * .5 + .5
    kn = np.zeros((n, n), np.float32)
    for _ in range(planks):
        cx, cy, q = r.uniform(0, n), r.uniform(0, n), r.uniform(13, 28)
        ddx, ddy = (xx - cx + n / 2) % n - n / 2, (yy - cy + n / 2) % n - n / 2
        kn = np.maximum(kn, np.exp(-((ddx / q) ** 2 + (ddy / (q * 1.7)) ** 2)))
    tone = r.normal(0, 1, planks)[pi_]
    t = np.clip(ring * .55 + g2 * .16 + .24 + tone * .10, 0, 1)
    c = lerp(C(*dark), C(*light), t)
    c = lerp(c, C(*[v * .45 for v in dark]), kn * .85)
    crack = sm(1.55, 2.2, fnoise(n, 1.6, seed + 5, 12, None, (.035, 1.4))) * gap
    h = (g2 * 1.5 + ring * 1.7) * gap - (1 - gap) * 15 - crack * 6 + kn * 2
    ro = np.full((n, n), rough, np.float32) + g2 * .04
    if paint:
        w = sm(.10, .55, fnoise(n, 2.3, seed + 6, 3, None, (.4, 1)) * .5 + g2 * .28 + wearf)
        w = np.clip(w + (1 - sm(4, 26, dx)) * .8 + kn * .3, 0, 1)
        pc = C(*paint) * (1 + fnoise(n, 2.2, seed + 7, 3) * .10 + tone * .05)[..., None]
        c = lerp(pc, c, w)
        h = h * (.35 + .65 * w) + (1 - w) * 3.2
        ro = ro * w + (.42 + fnoise(n, 2, seed + 8, 6) * .05) * (1 - w)
    st = sm(.3, 2.0, fnoise(n, 2.6, seed + 9, 1.5, None, (.5, 1.6)))
    c = lerp(c, c * .42, st * .7)
    c = c * (.40 + .60 * gap)[..., None] * (1 - crack * .6)[..., None]
    save(name, c, h, .60, ro + st * .08, (.45 + gap * .55) * (1 - crack * .5))


# ---------------------------------------------------------------- 夯土地（4 米）
def dirt():
    n = 2048
    r = np.random.default_rng(80)
    big = fnoise(n, 2.7, 81, 1.5)
    h = big * 5 + fnoise(n, 1.9, 82, 8) * 2.6 + fnoise(n, 1.0, 83, 80) * .7
    c = lerp(C(70, 58, 43), C(98, 84, 64), np.clip(big * .28 + .5, 0, 1)) * (1 + fnoise(n, 1.4, 84, 12) * .09)[..., None]
    # 碎石
    yy, xx = np.mgrid[-40:41, -40:41].astype(np.float32)
    for i in range(1500):
        q = r.uniform(3, 9) if i < 1300 else r.uniform(10, 26)
        k = int(q * 1.7) + 2
        a, e = r.uniform(0, 3.14), r.uniform(.6, 1)
        Y, X = np.mgrid[-k:k + 1, -k:k + 1].astype(np.float32)
        u, w = X * math.cos(a) + Y * math.sin(a), (-X * math.sin(a) + Y * math.cos(a)) / e
        d = 1 - (np.abs(u / q) ** 2.6 + np.abs(w / q) ** 2.6)
        m = np.clip(d * 3, 0, 1)
        cy, cx = r.integers(0, n), r.integers(0, n)
        iy, ix = np.ix_((np.arange(-k, k + 1) + cy) % n, (np.arange(-k, k + 1) + cx) % n)
        h[iy, ix] = h[iy, ix] * (1 - m) + (h[cy, cx] + np.sqrt(np.clip(d, 0, 1)) * q * .75) * m
        g = r.uniform(.75, 1.15)
        c[iy, ix] = lerp(c[iy, ix], C(112 * g, 107 * g, 98 * g), m * .92)
    gr = sm(.55, 1.6, fnoise(n, 2.4, 85, 2)) * (.6 + .4 * np.clip(fnoise(n, 1, 86, 60), -1, 1))
    c = lerp(c, C(60, 66, 34), np.clip(gr, 0, 1) * .7)
    h += np.clip(gr, 0, 1) * fnoise(n, .8, 87, 120) * 2.2
    wet = sm(-.6, -1.6, big)
    c = lerp(c, c * .55, wet)
    save('dirt', c, h, .55, .93 - wet * .35, .6 + cavity(h, 9) * .4)


# ---------------------------------------------------------------- 錾刻石（1.6 米）：石灯、石狮、碑、台基
def stone():
    n = 1024
    h = fnoise(n, 2.4, 91, 2) * 3.4 + fnoise(n, 1.6, 92, 12) * 1.9
    ch = np.abs(np.sin((np.mgrid[0:n, 0:n][1] + np.mgrid[0:n, 0:n][0]) * 2 * math.pi * 26 / n + fnoise(n, 2.6, 93, 3) * 2.4))
    h += ch * 1.0 * sm(-.4, .8, fnoise(n, 2.4, 94, 2))
    pits = np.clip(fnoise(n, 1.0, 95, 30, 220) - 1.35, 0, 4) * 3.4
    h -= pits
    c = C(118, 116, 108) * (1 + fnoise(n, 2.2, 96, 2) * .08 + fnoise(n, 1.1, 97, 25) * .06)[..., None]
    c = lerp(c, C(70, 70, 62), np.clip(pits * .22, 0, .8))
    c = lerp(c, C(62, 60, 54), sm(.4, 1.9, fnoise(n, 2.5, 98, 1.5, None, (.6, 1.6))) * .7)
    lc = sm(.9, 1.35, fnoise(n, 2.0, 99, 4))
    c = lerp(c, C(142, 144, 118), lc * .5)
    c = lerp(c, C(54, 66, 34), sm(.95, 1.9, fnoise(n, 2.2, 100, 3)) * .75)
    save('stone', c, h, .62, .84 + fnoise(n, 1.8, 101, 6) * .05, .6 + cavity(h, 8) * .4)


# ---------------------------------------------------------------- 陶瓦（1 米）
def tile():
    n = 1024
    h = fnoise(n, 2.3, 111, 3) * 2.2 + fnoise(n, 1.5, 112, 20) * 1.1 - np.clip(fnoise(n, 1.1, 113, 30) - 1.6, 0, 3) * 3
    c = C(66, 71, 76) * (1 + fnoise(n, 2.0, 114, 2) * .14 + fnoise(n, 1.2, 115, 20) * .08)[..., None]
    c = lerp(c, C(98, 97, 90), sm(.6, 1.7, fnoise(n, 1.9, 116, 5)) * .5)
    c = lerp(c, C(58, 68, 34), sm(.6, 1.6, fnoise(n, 2.3, 117, 2.5)) * .72)
    c = lerp(c, C(34, 34, 34), sm(.6, 2, fnoise(n, 2.5, 118, 1.5)) * .6)
    save('tile', c, h, .60, .74 + fnoise(n, 1.9, 119, 4) * .07, .7 + cavity(h, 7) * .3)


# ---------------------------------------------------------------- 树皮（0.9 米，竖向）
def bark():
    n = 1024
    e, ci = voronoi_edge(n, 11, 121)
    g = fnoise(n, 2.0, 122, 3, None, (.16, 1.2))
    f = np.abs(np.sin(g * 4.2 + fnoise(n, 2.2, 123, 4) * .8))
    h = f ** .6 * 15 + fnoise(n, 1.6, 124, 12, None, (.4, 1)) * 2.4 - sm(5, 0, e) * 5
    cv = cavity(h, 9)
    c = lerp(C(38, 30, 24), C(108, 94, 76), np.clip(f * .8 + fnoise(n, 1.7, 125, 8) * .09, 0, 1))
    c = lerp(c, C(74, 82, 46), sm(.55, 1.7, fnoise(n, 2.4, 126, 2)) * .6)
    save('bark', c, h, .8, .92 + f * .02, .4 + cv * .6)


# ---------------------------------------------------------------- 素布 / 草席（1 米）
def cloth():
    n = 1024
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    k = 2 * math.pi / n * 128
    w = np.sin(xx * k + fnoise(n, 2.2, 131, 4) * .5) * np.sin(yy * k + fnoise(n, 2.2, 132, 4) * .5)
    h = w * 1.4 + fnoise(n, 2.4, 133, 3) * 1.8
    c = C(176, 168, 148) * (1 + w * .10 + fnoise(n, 2.3, 134, 2) * .07)[..., None]
    c = lerp(c, C(104, 88, 62), sm(.2, 1.9, fnoise(n, 2.6, 135, 1.5)) * .65)
    c = lerp(c, C(60, 44, 34), sm(1.2, 1.9, fnoise(n, 2.2, 136, 3)) * .5)
    save('cloth', c, h, .5, np.full((n, n), .94), .75 + w * .1)


# ---------------------------------------------------------------- 地裂熔光（加色叠加，18 米一循环）
def cracks():
    n = 1024
    e1, i1 = voronoi_edge(n, 5, 301)
    e2, i2 = voronoi_edge(n, 14, 302)
    w = fnoise(n, 2.4, 303, 3) * 15 + fnoise(n, 1.7, 304, 14) * 4
    r = np.random.default_rng(5)
    e1, e2 = np.abs(e1 + w), np.abs(e2 + w * .7)
    msk = sm(-.35, .75, fnoise(n, 2.6, 305, 1.5))
    wid = 2.2 + 3.4 * np.clip(fnoise(n, 2.2, 306, 4) * .4 + .5, 0, 1)
    c1 = sm(1, 0, e1 / wid) * msk
    c2 = sm(1, 0, e2 / (wid * .45)) * msk * sm(90, 8, e1) * .8
    core = np.clip(c1 + c2, 0, 1)
    glow = np.clip(blur(core, 5) * 1.5 + blur(core, 20) * 1.6, 0, 1)
    c = np.stack([np.clip(core * 1.0 + glow * .62, 0, 1), np.clip(core ** 2 * .55 + glow * .13, 0, 1), np.clip(core ** 3 * .20 + glow * .025, 0, 1)], -1)
    Image.fromarray((c * 255).astype(np.uint8)).save(os.path.join(OUT, 'cracks.webp'), quality=84)
    print('cracks')


A = dict(brick=brick, cracks=cracks, paving=paving, plaster=plaster, dirt=dirt, stone=stone, tile=tile, bark=bark, cloth=cloth,
         wood=lambda: wood('wood', (52, 38, 28), (122, 98, 74), 9, 201, rough=.80),
         darkwood=lambda: wood('darkwood', (28, 18, 13), (76, 50, 34), 7, 231, rough=.60),
         lacquer=lambda: wood('lacquer', (46, 30, 22), (104, 76, 54), 5, 261, paint=(104, 22, 14), wearf=.02, rough=.74))
for k in sys.argv[1:] or A:
    A[k]()
