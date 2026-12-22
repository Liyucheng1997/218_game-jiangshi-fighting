"""用 Pillow 画建模要用的平面纹样：符箓、补子、海水江崖、团寿暗花、八卦、匾额、高帽字。
用法：python tools/blender/gen_tex.py   （普通 Python + numpy + pillow）
"""
import math, os, random
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'tex')
os.makedirs(OUT, exist_ok=True)
KAI = 'C:/Windows/Fonts/simkai.ttf'
SONG = 'C:/Windows/Fonts/simsunb.ttf'
S = 2


def font(sz, f=KAI):
    return ImageFont.truetype(f, int(sz))


def bez(p, n=60):
    p = np.array(p, float)
    t = np.linspace(0, 1, n)[:, None]
    if len(p) == 3:
        return (1 - t) ** 2 * p[0] + 2 * (1 - t) * t * p[1] + t * t * p[2]
    return (1 - t) ** 3 * p[0] + 3 * (1 - t) ** 2 * t * p[1] + 3 * (1 - t) * t * t * p[2] + t ** 3 * p[3]


def brush(d, pts, w0, w1=None, fill=(150, 10, 12), rough=.12, rnd=random):
    """毛笔笔触：粗细随行笔变化、边缘毛糙"""
    w1 = w0 if w1 is None else w1
    pts = np.array(pts, float)
    seg = np.hypot(*np.diff(pts, axis=0).T)
    L = np.concatenate([[0], np.cumsum(seg)])
    n = max(2, int(L[-1] / max(1.2, min(w0, w1) * .12)))
    for q in np.linspace(0, L[-1], n):
        x, y = np.interp(q, L, pts[:, 0]), np.interp(q, L, pts[:, 1])
        t = q / L[-1]
        w = (w0 + (w1 - w0) * t) * (.82 + .3 * math.sin(t * math.pi)) * (1 + (rnd.random() - .5) * rough) / 2
        d.ellipse([x - w, y - w, x + w, y + w], fill=fill)


def text(im, s, cx, cy, sz, fill, bold=0, f=KAI):
    d = ImageDraw.Draw(im)
    d.text((cx, cy), s, font=font(sz, f), fill=fill, anchor='mm', stroke_width=bold, stroke_fill=fill)


def noise(w, h, cells, seed=0, oct=4):
    r = np.random.default_rng(seed)
    out = np.zeros((h, w), np.float32)
    a = 1
    tot = 0
    for o in range(oct):
        c = cells * 2 ** o
        g = r.random((max(2, int(c * h / w)) , c)).astype(np.float32)
        g = np.pad(g, ((0, 1), (0, 1)), mode='wrap')
        im = Image.fromarray((g * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC)
        out += np.asarray(im, np.float32) / 255 * a
        tot += a
        a *= .55
    return out / tot


def save(im, name, size=None):
    if size:
        im = im.resize(size, Image.LANCZOS)
    im.save(os.path.join(OUT, name))
    print(name, im.size)


# ---------------------------------------------------------------- 符箓
def talisman(name, seed, chars='敕令', black=False):
    rnd = random.Random(seed)
    W, H = 512 * S, 1280 * S
    n = noise(W, H, 6, seed)
    n2 = noise(W, H, 60, seed + 1, 2)
    v = (n - .5) * .5 + (n2 - .5) * .18
    base = np.array([214, 164, 58] if not black else [22, 20, 24], np.float32)
    A = np.clip(base[None, None] * (1 + v[..., None] * (1.0 if not black else .8)), 0, 255)
    # 边缘陈旧发褐
    yy, xx = np.mgrid[0:H, 0:W]
    e = np.minimum(np.minimum(xx, W - xx) / W, np.minimum(yy, H - yy) / W)
    k = np.clip(1 - e / (.10 + (n - .5) * .12), 0, 1)[..., None] * .5
    A = A * (1 - k) + np.array([92, 56, 20]) * k * (1 if not black else .3)
    im = Image.fromarray(A.astype(np.uint8))
    ink = Image.new('L', (W, H), 0)
    d = ImageDraw.Draw(ink)
    c = 255
    B = lambda p, a, b=None: brush(d, np.array(p) * [W, H], a * W, (b or a) * W, c, .16, rnd)
    # 双线框
    for m, w in ((.045, .014), (.075, .006)):
        mm = m * W
        d.rectangle([mm, mm, W - mm, H - mm], outline=c, width=int(w * W))
    # 三清点
    for x in (.34, .5, .66):
        B(bez([(x, .055), (x + .012, .066), (x - .004, .078)], 14), .038, .016)
    text(ink, chars[0], W * .5, H * .155, W * .46, c, int(W * .008))
    text(ink, chars[1], W * .5, H * .315, W * .46, c, int(W * .008))
    # 符胆：雷纹盘绕 + 符脚
    B(bez([(.16, .425), (.5, .385), (.84, .425)]), .034)
    B(bez([(.16, .425), (.10, .47), (.20, .50)]), .03, .02)
    B(bez([(.84, .425), (.90, .47), (.80, .50)]), .03, .02)
    x = .5
    y = .43
    for i in range(6):
        s = 1 if i % 2 else -1
        a = .30 - i * .018
        B(bez([(x, y), (.5 + s * a * 1.5, y + .008), (.5 + s * a * 1.2, y + .05), (.5, y + .047)]), .034, .026)
        x, y = .5, y + .047
    for i, cx in enumerate((.26, .74)):
        for k in range(3):
            r = .085 - k * .027
            t = np.linspace(0, 2 * math.pi, 50)
            B(np.stack([cx + np.cos(t) * r, .755 + np.sin(t) * r * W / H], 1), .013)
    B([(.5, .43), (.5, .80)], .022)
    text(ink, '雷' if seed % 2 else '鎮', W * .5, H * .785, W * .22, c, int(W * .004))
    B(bez([(.5, .83), (.18, .86), (.30, .93), (.20, .955)]), .03, .012)
    B(bez([(.5, .83), (.82, .86), (.70, .93), (.80, .955)]), .03, .012)
    B([(.5, .83), (.5, .945)], .03, .01)
    # 飞白
    fl = noise(W, H, 90, seed + 5, 2)
    m = np.asarray(ink, np.float32) / 255 * np.clip(1.35 - (fl > .62) * .5 - (n > .62) * .2, 0, 1)
    m = np.asarray(Image.fromarray((np.clip(m, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2)), np.float32)[..., None] / 255
    col = np.array([146, 14, 12] if not black else [196, 24, 20])
    A = np.asarray(im, np.float32) * (1 - m) + col * m
    im = Image.fromarray(A.astype(np.uint8))
    # 朱印
    if not black:
        st = Image.new('L', (W, H), 0)
        sd = ImageDraw.Draw(st)
        q = W * .13
        sx, sy = W * .77, H * .62
        sd.rectangle([sx - q, sy - q, sx + q, sy + q], outline=255, width=int(W * .012))
        text(st, '茅山', sx, sy - q * .45, q * .78, 255)
        text(st, '法印', sx, sy + q * .45, q * .78, 255)
        sm = np.asarray(st, np.float32)[..., None] / 255 * .8 * np.clip(1.4 - (fl > .6)[..., None] * .7, 0, 1)
        A = np.asarray(im, np.float32) * (1 - sm) + np.array([170, 22, 14]) * sm
        im = Image.fromarray(np.clip(A, 0, 255).astype(np.uint8))
    save(im, name, (512, 1280))


# ---------------------------------------------------------------- 织绣质感
def embroider(im, seed=0, amt=.20):
    A = np.asarray(im.convert('RGB'), np.float32)
    H, W = A.shape[:2]
    yy, xx = np.mgrid[0:H, 0:W]
    g = A.mean(2)
    ang = noise(W, H, 5, seed, 2) * 3.0
    th = np.sin((xx * np.cos(ang) + yy * np.sin(ang)) * .75)
    A = A * (1 + (th * amt + (noise(W, H, 40, seed + 1, 2) - .5) * .35)[..., None])
    return Image.fromarray(np.clip(A, 0, 255).astype(np.uint8))


def cloud(d, x, y, s, col, edge):
    """如意祥云"""
    for c, k in ((edge, 1.0), (col, .80)):
        for dx, dy, r in ((-1.1, .1, .62), (-.35, -.35, .72), (.5, -.15, .66), (1.15, .22, .46), (0, .25, .6)):
            rr = r * s * k
            d.ellipse([x + dx * s - rr, y + dy * s - rr, x + dx * s + rr, y + dy * s + rr], fill=c)
    for dx, dy, r in ((-1.1, .1, .34), (-.35, -.35, .4), (.5, -.15, .36)):
        rr = r * s
        t = np.linspace(.5, 5.6, 26)
        pts = [(x + dx * s + math.cos(a) * rr * (1 - a / 9), y + dy * s + math.sin(a) * rr * (1 - a / 9)) for a in t]
        d.line(pts, fill=edge, width=max(2, int(s * .1)))
    brush(d, bez([(x + 1.1 * s, y + .4 * s), (x + 1.9 * s, y + .7 * s), (x + 2.6 * s, y + .35 * s)]), s * .28, s * .05, edge)


def sea(d, W, y0, H, cols, amp, step):
    """浪峰：层叠弧线"""
    rows = int((H - y0) / (step * .42)) + 2
    for r in range(rows):
        y = y0 + r * step * .42
        off = (r % 2) * step / 2
        for i in range(-1, int(W / step) + 2):
            x = i * step + off
            for k, c in enumerate(cols):
                rr = step * .56 * (1 - k * .19)
                d.ellipse([x - rr, y - rr * .9 + step * .3, x + rr, y + rr * .9 + step * .3], fill=c)


# ---------------------------------------------------------------- 仙鹤补子
def crane_badge():
    W = 1024 * S
    im = Image.new('RGB', (W, W), (16, 20, 38))
    d = ImageDraw.Draw(im)
    gold, dg = (206, 158, 62), (120, 84, 26)
    # 云
    rnd = random.Random(4)
    for x, y, s, c in ((.22, .22, .042, (74, 122, 150)), (.52, .15, .036, (150, 84, 86)), (.82, .40, .040, (74, 122, 150)), (.16, .47, .036, (150, 84, 86)), (.84, .58, .032, (92, 132, 104)), (.30, .62, .030, (92, 132, 104)), (.62, .30, .024, (74, 122, 150))):
        cloud(d, x * W, y * W, s * W, c, gold)
    # 日
    d.ellipse([W * .73, W * .12, W * .87, W * .26], fill=gold)
    d.ellipse([W * .745, W * .135, W * .855, W * .245], fill=(176, 30, 20))
    # 海水江崖
    sea(d, W, W * .77, W, [(206, 158, 62), (34, 74, 116), (214, 208, 188), (28, 100, 104), (16, 40, 70)], 1, W * .13)
    for cx, hh, ww in ((.5, .60, .10), (.41, .69, .07), (.59, .69, .07)):
        for k, c in enumerate((gold, (40, 84, 92), (150, 170, 150), (24, 56, 64))):
            q = 1 - k * .23
            d.polygon([(W * (cx - ww * q), W * .90), (W * (cx - ww * .45 * q), W * (hh + .10 + k * .02)), (W * cx, W * (hh + k * .035)), (W * (cx + ww * .45 * q), W * (hh + .10 + k * .02)), (W * (cx + ww * q), W * .90)], fill=c)
    # 仙鹤：展翅单足立于江崖
    white, grey, blk = (232, 228, 214), (168, 170, 168), (24, 22, 28)
    def feathers(root, tip, n, L, wid, a0, a1, cols):
        for i in range(n):
            t = i / (n - 1)
            x = root[0] + (tip[0] - root[0]) * t
            y = root[1] + (tip[1] - root[1]) * t
            a = math.radians(a0 + (a1 - a0) * t)
            l = L * (.65 + .5 * math.sin(t * 2.4 + .4))
            ex, ey = x + math.cos(a) * l, y + math.sin(a) * l
            for k, c in enumerate(cols):
                brush(d, bez([(x, y), ((x + ex) / 2 + math.sin(a) * l * .12, (y + ey) / 2 - math.cos(a) * l * .12), (ex, ey)], 40), wid * (1 - k * .42), wid * .35 * (1 - k * .42), c, .02)
    P = lambda x, y: (x * W, y * W)
    feathers(P(.47, .47), P(.15, .30), 11, W * .20, W * .036, 100, 128, (blk, grey))
    feathers(P(.47, .45), P(.17, .27), 11, W * .125, W * .036, 98, 126, (gold, white))
    feathers(P(.53, .47), P(.87, .33), 11, W * .20, W * .036, 80, 52, (blk, grey))
    feathers(P(.53, .45), P(.85, .30), 11, W * .125, W * .036, 82, 54, (gold, white))
    brush(d, bez([P(.50, .46), P(.32, .33), P(.15, .27)]), W * .05, W * .018, white)
    brush(d, bez([P(.52, .46), P(.70, .34), P(.87, .30)]), W * .05, W * .018, white)
    feathers(P(.47, .60), P(.55, .60), 7, W * .10, W * .026, 118, 62, (gold, blk))
    d.ellipse([W * .425, W * .40, W * .585, W * .635], fill=gold)
    d.ellipse([W * .432, W * .407, W * .578, W * .628], fill=white)
    for i in range(5):
        for j in range(4):
            x, y = W * (.455 + j * .033 + (i % 2) * .014), W * (.46 + i * .032)
            d.arc([x - W * .018, y - W * .018, x + W * .018, y + W * .018], 20, 160, fill=grey, width=int(W * .004))
    neck = np.concatenate([bez([P(.50, .43), P(.40, .36), P(.56, .30)]), bez([P(.56, .30), P(.66, .25), P(.585, .205)])])
    brush(d, neck, W * .060, W * .034, gold)
    brush(d, neck, W * .050, W * .026, white)
    brush(d, neck[34:80], W * .026, W * .02, blk)
    d.ellipse([W * .555, W * .175, W * .615, W * .228], fill=white)
    d.pieslice([W * .558, W * .170, W * .608, W * .215], 180, 360, fill=(190, 24, 18))
    d.ellipse([W * .572, W * .196, W * .582, W * .206], fill=blk)
    brush(d, [P(.560, .205), P(.485, .222)], W * .014, W * .004, (60, 50, 30))
    for x0, x1, x2 in ((.485, .478, .47), (.525, .535, .53)):
        brush(d, [P(x0, .62), P(x1, .69), P(x2, .75)], W * .010, W * .008, blk)
    # 回纹边框
    b = W * .012
    for m, w, c in ((0, .058, (12, 14, 24)), (.004, .010, gold), (.046, .008, gold)):
        d.rectangle([m * W, m * W, W - m * W, W - m * W], outline=c, width=int(w * W))
    q = W * .034
    n = int((W - q) / q)
    for i in range(n):
        for (x, y) in ((i * q + q * .6, W * .018), (i * q + q * .6, W * .9595), (W * .018, i * q + q * .6), (W * .9595, i * q + q * .6)):
            z = q * .62
            d.line([(x, y + z * .75), (x, y), (x + z, y), (x + z, y + z * .55), (x + z * .4, y + z * .55), (x + z * .4, y + z * .3)], fill=gold, width=int(W * .0035))
    im = embroider(im, 3)
    save(im, 'badge.png', (1024, 1024))


# ---------------------------------------------------------------- 袍摆：海水江崖（水平可平铺）
def hem():
    W, H = 2048 * S, 640 * S
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    tile = Image.new('RGBA', (W // 4, H), (0, 0, 0, 0))
    w = W // 4
    big = Image.new('RGBA', (w * 3, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    gold = (198, 150, 58, 255)
    cols = [(30, 66, 112, 255), (210, 200, 176, 255), (30, 104, 104, 255), (176, 116, 44, 255), (92, 40, 60, 255)]
    # 立水：斜向彩条
    n = 40
    for i in range(-10, n * 3 + 10):
        x = i * w / n
        y0 = H * .60
        pts = [(x + math.sin(t * 5 + i * .05) * w * .012 + t * w * .16, y0 + (H - y0) * t) for t in np.linspace(0, 1, 14)]
        d.line(pts, fill=cols[i % 5], width=int(w / n * 1.15))
    # 平水浪
    for r in range(4):
        y = H * (.50 + r * .055)
        st = w / 5
        for i in range(-1, 17):
            x = i * st + (r % 2) * st / 2
            for k, c in enumerate((gold, cols[(r + 0) % 5], cols[1], cols[(r + 2) % 5])):
                rr = st * .56 * (1 - k * .21)
                d.pieslice([x - rr, y - rr * .62, x + rr, y + rr * .62], 180, 360, fill=c)
    # 江崖
    for j in range(3):
        for cx, hh, ww in ((.5, .16, .11), (.385, .30, .075), (.615, .30, .075)):
            X = j * w + cx * w
            for k, c in enumerate((gold, (28, 60, 84, 255), (150, 170, 156, 255), (22, 44, 60, 255), (150, 60, 40, 255))):
                q = 1 - k * .19
                d.polygon([(X - ww * w * q, H * .60), (X - ww * w * .5 * q, H * (hh + .16 + k * .012)), (X, H * (hh + k * .045)), (X + ww * w * .5 * q, H * (hh + .16 + k * .012)), (X + ww * w * q, H * .60)], fill=c)
        for cx, cy, s, c in ((.08, .30, .045, (70, 118, 146)), (.92, .22, .040, (142, 70, 74)), (.22, .13, .034, (86, 126, 100))):
            cloud(d, (j + cx) * w, cy * H, s * w, c, gold[:3])
    t = big.crop((w, 0, w * 2, H))
    for i in range(4):
        im.paste(t, (i * w, 0))
    a = im.split()[3]
    rgb = embroider(im.convert('RGB'), 9)
    rgb.putalpha(a)
    d = ImageDraw.Draw(rgb)
    save(rgb, 'hem.png', (2048, 640))


# ---------------------------------------------------------------- 团寿暗花（可平铺灰度）
def damask():
    W = 1024 * S
    im = Image.new('L', (W, W), 0)
    d = ImageDraw.Draw(im)
    def shou(cx, cy, R):
        lw = int(R * .085)
        d.ellipse([cx - R, cy - R, cx + R, cy + R], outline=255, width=lw)
        d.ellipse([cx - R * .84, cy - R * .84, cx + R * .84, cy + R * .84], outline=255, width=max(2, lw // 3))
        r = R * .74
        d.line([(cx, cy - r), (cx, cy + r)], fill=255, width=lw)
        for i, y in enumerate((-.56, -.30, 0, .30, .56)):
            hw = math.sqrt(max(0, 1 - y * y)) * r * .92
            d.line([(cx - hw, cy + y * R), (cx + hw, cy + y * R)], fill=255, width=lw)
            if i in (1, 3):
                for s in (-1, 1):
                    e = .26 if i == 1 else -.26
                    d.line([(cx + s * hw * .98, cy + y * R), (cx + s * hw * .98, cy + (y + e) * R * .9)], fill=255, width=lw)
                    d.line([(cx + s * hw * .5, cy + y * R), (cx + s * hw * .5, cy + (y - e * .6) * R)], fill=255, width=lw)
    for ox, oy in ((0, 0), (1, 0), (0, 1), (1, 1), (.5, .5)):
        shou(ox * W, oy * W, W * .165)
    for ox, oy in ((.5, 0), (.5, 1), (0, .5), (1, .5)):
        for k in range(4):
            a = k * math.pi / 2 + math.pi / 4
            x, y = ox * W + math.cos(a) * W * .06, oy * W + math.sin(a) * W * .06
            cl = [(x + math.cos(t) * W * .036 * (1 - t / 8), y + math.sin(t) * W * .036 * (1 - t / 8)) for t in np.linspace(a, a + 5.4, 40)]
            d.line(cl, fill=230, width=int(W * .009))
        d.ellipse([ox * W - W * .018, oy * W - W * .018, ox * W + W * .018, oy * W + W * .018], fill=230)
    save(im.filter(ImageFilter.GaussianBlur(1.5)), 'damask.png', (1024, 1024))


def bagua():
    W = 1024 * S
    im = Image.new('RGBA', (W, W), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    g = (212, 164, 66, 255)
    c = W / 2
    for r, w in ((.48, .012), (.455, .005), (.27, .008)):
        d.ellipse([c - r * W, c - r * W, c + r * W, c + r * W], outline=g, width=int(w * W))
    tri = ['111', '011', '101', '001', '000', '100', '010', '110']
    for i, t in enumerate(tri):
        a = i / 8 * 2 * math.pi - math.pi / 2
        for k in range(3):
            r = (.42 - k * .05) * W
            hw = .085 * W * (1 - k * .12)
            u = np.array([math.cos(a), math.sin(a)])
            v = np.array([-u[1], u[0]])
            p = np.array([c, c]) + u * r
            segs = [(-1, 1)] if t[k] == '1' else [(-1, -.16), (.16, 1)]
            for s0, s1 in segs:
                d.line([tuple(p + v * hw * s0), tuple(p + v * hw * s1)], fill=g, width=int(W * .026))
    R = W * .235
    d.ellipse([c - R, c - R, c + R, c + R], fill=(226, 218, 196, 255))
    d.pieslice([c - R, c - R, c + R, c + R], -90, 90, fill=(18, 16, 18, 255))
    d.ellipse([c - R / 2, c - R, c + R / 2, c], fill=(18, 16, 18, 255))
    d.ellipse([c - R / 2, c, c + R / 2, c + R], fill=(226, 218, 196, 255))
    q = R * .14
    d.ellipse([c - q, c - R / 2 - q, c + q, c - R / 2 + q], fill=(226, 218, 196, 255))
    d.ellipse([c - q, c + R / 2 - q, c + q, c + R / 2 + q], fill=(18, 16, 18, 255))
    a = im.split()[3]
    e = embroider(im.convert('RGB'), 6, .12)
    e.putalpha(a)
    save(e, 'bagua.png', (1024, 1024))


def plaque(name, s, vertical=False, fg=(206, 160, 66), bg=(26, 9, 6), sz=None):
    n = len(s)
    W, H = (n * 360 + 160, 460) if not vertical else (400, n * 330 + 160)
    W *= S
    H *= S
    v = noise(W, H, 12, 5)
    A = np.array(bg, np.float32)[None, None] * (1 + (v[..., None] - .5) * 1.6)
    im = Image.fromarray(np.clip(A, 0, 255).astype(np.uint8))
    m = Image.new('L', (W, H), 0)
    d = ImageDraw.Draw(m)
    for q, w in ((24, 10), (44, 4)):
        d.rectangle([q * S, q * S, W - q * S, H - q * S], outline=255, width=w * S)
    for i, c in enumerate(s):
        x, y = ((160 * S / 2 + (i + .5) * 360 * S), H / 2) if not vertical else (W / 2, 160 * S / 2 + (i + .5) * 330 * S)
        text(m, c, x, y, 330 * S if not vertical else 280 * S, 255, 6 * S)
    wear = noise(W, H, 50, 8, 3)
    mk = np.asarray(m, np.float32)[..., None] / 255 * np.clip(1.5 - (wear > .60)[..., None] * .9, 0, 1)
    A = np.asarray(im, np.float32) * (1 - np.clip(mk, 0, 1)) + np.array(fg, np.float32) * (.7 + wear[..., None] * .6) * np.clip(mk, 0, 1)
    save(Image.fromarray(np.clip(A, 0, 255).astype(np.uint8)), name, (W // S, H // S))


talisman('fu1.png', 11)
talisman('fu2.png', 24, '鎮屍')
talisman('fublack.png', 31, '養屍', True)
crane_badge()
hem()
damask()
bagua()
plaque('pl_yizhuang.png', '義莊')
plaque('pl_guimen.png', '鬼門關')
plaque('pl_luoxia.png', '落霞村')
plaque('pl_l1.png', '陰陽有路莫回頭', True)
plaque('pl_l2.png', '生死無常皆過客', True)
plaque('pl_white.png', '一見生財', True, (20, 16, 18), (226, 220, 204))
plaque('pl_black.png', '天下太平', True, (222, 214, 196), (18, 16, 20))
