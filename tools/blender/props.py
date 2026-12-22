"""掉落物：镇尸宝箱、回春葫芦、茅山残卷。毫米建模，Z 向上，正面 -Y。
用法：blender -b -P tools/blender/props.py -- [chest gourd scroll] [--preview]"""
import sys, os
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
exec(open(os.path.join(HERE, 'guns.py'), encoding='utf8').read().split('\nALL = dict(')[0])   # 复用枪械的材质库


def redlac(name='redlac'):
    """旧朱漆：棱角磨出木胎，凹处积灰"""
    n = N(name)
    big, fine = n.noise(9, 6, .65), n.noise(60, 5, .7)
    grain = n.noise(120, 4, .6, co=n.mapped((.05, 1, 1)))
    c = n.mix(n.ramp(big, (.3, 0.0), (.75, 1.0)), (.10, .010, .007), (.24, .026, .014))
    chip = n.math('ADD', n.math('MULTIPLY', n.edge(.006, .02, .2), n.ramp(fine, (.40, 0.0), (.55, 1.0))), n.ramp(n.noise(26, 7, .75), (.66, 0.0), (.70, .9)), clamp=True)
    c = n.mix(chip, c, n.mix(grain, (.045, .020, .009), (.16, .078, .036)))
    d = n.ao(.03, .2, .9)
    c = n.mix(d, (.020, .010, .007), c)
    r = n.math('ADD', .34, n.math('MULTIPLY', chip, .4))
    r = n.math('ADD', r, n.math('MULTIPLY', n.math('SUBTRACT', 1.0, d), .3), clamp=True)
    b = n.bump(chip, -.35, .0012, bev=.0015)
    return n.done(c, r, 0.0, n.bump(grain, .15, .0008, prev=b))


def paper_quad(p, w, h, curl=6, rz=0):
    n = 8
    vs, fs = [], []
    for i in range(n + 1):
        t = i / n
        for j in (0, 1):
            vs.append(((j - .5) * w, -curl * max(0, t - .6) ** 2 * 6, h * (.5 - t)))
    fs = [(i * 2, i * 2 + 2, i * 2 + 3, i * 2 + 1) for i in range(n)]
    o = mesh_obj('fu', vs, fs, M['paper'])
    u = o.data.uv_layers.new(name='src')
    for lp in o.data.loops:
        u.data[lp.index].uv = (lp.vertex_index % 2, 1 - (lp.vertex_index // 2) / n)
    return xf(o, p, (0, rz, 0))


def nails(pts, r=7, d=(0, -1, 0)):
    out = []
    for p in pts:
        s = [r, r, r]
        k = max(range(3), key=lambda i: abs(d[i]))
        s[k] = r * .6
        out.append(sphere(p, tuple(s), M['brass'], 12))
    return out


def finish(b, name, size, q=88):
    o = join([tag_part(x, 0) for x in b], name)
    o.data.transform(Matrix.Scale(.001, 4))
    print(f'[{name}] tris', tris(o), flush=True)
    if PV:
        bpy.context.view_layer.update()
        r = max(o.dimensions)
        preview(name + '.jpg', target=(0, 0, o.dimensions.z * .5), dist=r * 2.3, az=-28, el=20)
        return
    uv_unwrap(o, 60, .003)
    bake(o, size, name=name, ao_dist=.08, osize=size // 2)
    export([o], f'prop_{name}.glb', quality=q)


def chest():
    W, D, H = 760, 470, 300
    red = redlac()
    b = []
    # 箱身：四块板 + 足座
    for z, h in ((62, 78), (142, 78), (222, 78), (290, 54)):
        b.append(box(0, 0, z, W, D, h - 3, red, 5, 3))
    b.append(box(0, 0, 22, W + 36, D + 36, 26, red, 7, 3))
    for x in (-1, 1):
        for y in (-1, 1):
            b.append(box(x * (W / 2 - 24), y * (D / 2 - 24), 8, 84, 84, 18, M['brass'], 5, 2))
    # 弧顶箱盖
    zt = 326
    R, half = 262, D / 2 + 8
    cz = 150 - R + 0
    a0 = math.degrees(math.asin(min(1, half / R)))
    prof = [(half, 0)] + [(R * math.sin(math.radians(a)), max(0, cz + R * math.cos(math.radians(a))) + 26) for a in np.linspace(a0, -a0, 22)] + [(-half, 0)]
    lid = prism(prof, W + 16, red, 5, seg=3, name='lid')
    b.append(xf(lid, (0, 0, zt)))
    # 铜箍：沿箱身与盖面走一圈
    def strap(x, w=54, th=7):
        out = []
        path = [(p[0] * 1.012, p[1] + zt + 3) for p in prof[1:-1]]
        ins = [(p[0] * .985, p[1] + zt - 4) for p in prof[1:-1]]
        out.append(prism(path + ins[::-1], w, M['brass'], 1.6, x=x, name='st'))
        for s in (-1, 1):
            out.append(box(x, s * (D / 2 + 3), 176, w, th, 280, M['brass'], 1.8))
            out.append(box(x, s * (half + 2), zt + 14, w, th, 32, M['brass'], 1.8))
            out += nails([(x, s * (D / 2 + 8), z) for z in (60, 118, 176, 234, 292)], 7)
        out += nails([(x, p[0] * 1.02, p[1] + zt + 5) for p in prof[3:-3:3]], 7, (0, 0, 1))
        return out
    for x in (-W / 2 + 60, W / 2 - 60):
        b += strap(x)
    # 端面包角
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.append(box(sx * W / 2, sy * D / 2, 180, 40, 40, 286, M['brass'], 6, 3))
        b.append(torus((sx * (W / 2 + 16), 0, 196), 52, 7, M['brass'], 'X', 32, 10))
        b.append(box(sx * (W / 2 + 6), 0, 252, 22, 60, 34, M['brass'], 6))
        b += nails([(sx * (W / 2 + 18), y, 252) for y in (-18, 18)], 6, (1, 0, 0))
    # 圆形锁板 + 兽面锁
    y = -(D / 2 + 6)
    b.append(lathe([(0, 0), (92, 0), (92, 5), (84, 9), (78, 6), (0, 6)], M['brass'], 56, at=(0, y + 4, 296)))
    b[-1] = xf(dup(b[-1]), (0, 0, 0)) if False else b[-1]
    b.append(torus((0, y - 5, 296), 70, 3.2, M['brass'], 'Y', 56, 8))
    b += nails([(84 * math.cos(a), y - 6, 296 + 84 * math.sin(a)) for a in np.linspace(0, 2 * pi, 12, endpoint=False)], 5)
    b.append(box(0, y - 20, 268, 74, 30, 60, M['engraved'], 7, 3))
    b.append(tube([(-24, y - 20, 296), (-24, y - 20, 322), (0, y - 20, 338), (24, y - 20, 322), (24, y - 20, 296)], 6.5, M['bright'], 14, 6))
    b.append(box(0, y - 36, 262, 9, 4, 24, M['black'], 1))
    # 封箱符：跨在盖缝上
    b.append(paper_quad((-170, y - 3, 300), 88, 210, 5, .05))
    b.append(paper_quad((176, y - 3, 306), 88, 210, 8, -.09))
    finish(b, 'chest', 1024)


def gourd():
    M['skin'] = N('skin')
    n = M['skin']
    big = n.noise(14, 6, .65)
    c = n.mix(n.ramp(big, (.3, 0.0), (.72, 1.0)), (.19, .070, .016), (.46, .215, .055))
    sp = n.ramp(n.noise(90, 4, .7), (.62, 0.0), (.70, .7))
    c = n.mix(sp, c, (.10, .036, .010))
    c = n.mix(n.ao(.03, .2, .9), (.07, .025, .008), c)
    skin = n.done(c, n.math('ADD', .20, n.math('MULTIPLY', big, .22)), 0.0, n.bump(big, .12, .002))
    M['skin'] = skin
    prof = smooth2d([(0, 0), (52, 3), (92, 32), (104, 78), (88, 124), (54, 154), (38, 172), (40, 188), (58, 206), (66, 236), (54, 268), (28, 290), (17, 304), (15, 322), (0, 324)], 4)
    prof = [p for p in prof[:prof.index(max(prof, key=lambda q: q[1])) + 1] if p[0] >= 0]
    prof[0] = (0, prof[0][1])
    prof[-1] = (0, prof[-1][1])
    b = [lathe(prof, skin, 56, 'Z')]
    # 塞子、红绳、流苏、符
    b.append(lathe([(0, 320), (17, 320), (20, 326), (20, 342), (15, 350), (0, 352)], M['wood'], 28, 'Z'))
    for i in range(5):
        b.append(torus((0, 0, 164 + i * 7), 42 + abs(i - 2) * 1.6, 4.4, M['cord'], 'Z', 44, 8))
    b.append(tube([(20, -36, 178), (44, -58, 176), (58, -70, 150), (56, -80, 116), (58, -92, 90)], 4, M['cord'], 10, 6))
    b.append(sphere((58, -94, 84), 11, M['cord'], 16))
    for i in range(16):
        a = i * 2.4
        b.append(tube([(58 + math.cos(a) * 4, -94 + math.sin(a) * 4, 78), (58 + math.cos(a) * 8, -96 + math.sin(a) * 8, 50), (58 + math.cos(a) * 12, -98 + math.sin(a) * 11, 14 + i % 4 * 5)], 2.2, M['cord'], 6, 4))
    # 腹上贴符：贴合曲面
    vs, u8 = [], []
    P = prof
    def rad(z):
        for a, q in zip(P, P[1:]):
            if a[1] <= z <= q[1]:
                return a[0] + (q[0] - a[0]) * (z - a[1]) / max(1e-6, q[1] - a[1])
        return 60
    nx, nz = 10, 12
    for i in range(nz + 1):
        z = 132 - 104 * i / nz
        for j in range(nx + 1):
            a = -pi / 2 - .25 + (j / nx - .5) * .62
            r = rad(z) + 1.6
            vs.append((r * math.cos(a), r * math.sin(a), z))
            u8.append((j / nx, 1 - i / nz))
    fs = [(i * (nx + 1) + j, (i + 1) * (nx + 1) + j, (i + 1) * (nx + 1) + j + 1, i * (nx + 1) + j + 1) for i in range(nz) for j in range(nx)]
    o = mesh_obj('fu', vs, fs, M['paper'])
    uu = o.data.uv_layers.new(name='src')
    for lp in o.data.loops:
        uu.data[lp.index].uv = u8[lp.vertex_index]
    b.append(o)
    finish(b, 'gourd', 1024)


def scroll():
    n = N('silkpaper')
    big = n.noise(10, 6, .65)
    c = n.mix(n.ramp(big, (.3, 0.0), (.75, 1.0)), (.30, .20, .095), (.60, .47, .28))
    c = n.mix(n.ramp(n.noise(40, 6, .75), (.60, 0.0), (.72, .8)), c, (.16, .085, .032))
    c = n.mix(n.ao(.02, .2, .9), (.10, .055, .022), c)
    paper = n.done(c, .82, 0.0, n.bump(n.noise(70, 5, .6), .35, .0015))
    b = []
    # 卷纸：螺旋截面，看得出层层卷起
    sp = [((30 + 26 * t / 60 + (3 if t == 60 else 0)) * math.cos(t * .42), (30 + 26 * t / 60) * math.sin(t * .42)) for t in range(61)]
    inn = [((p[0] ** 2 + p[1] ** 2) ** .5, p) for p in sp]
    ring = sp + [(p[0] * (1 - 3.4 / r), p[1] * (1 - 3.4 / r)) for r, p in inn[::-1]]
    b.append(prism(ring, 520, paper, 0, name='roll'))
    b.append(lathe([(0, -262), (28, -262), (28, 262), (0, 262)], paper, 32, 'X'))
    # 轴头：紫檀 + 铜圈
    for s in (-1, 1):
        q = lathe([(0, 0), (17, 0), (17, 26), (27, 34), (30, 46), (27, 58), (18, 64), (20, 74), (12, 84), (0, 86)], M['wood'], 36, 'X')
        if s < 0:
            q.data.transform(Matrix.Rotation(pi, 4, 'Z'))
        b.append(xf(q, (s * 258, 0, 0)))
        b.append(torus((s * 290, 0, 0), 20, 5, M['brass'], 'X', 32, 10))
    # 系绳与玉别子
    for i in range(4):
        b.append(torus((-9 + i * 6, 0, 0), 60, 3.4, M['cord'], 'X', 48, 8))
    b.append(tube([(6, -58, 12), (30, -66, -20), (26, -62, -60), (34, -56, -96)], 3, M['cord'], 8, 6))
    b.append(box(34, -56, -108, 16, 8, 34, M['engraved'], 3, 3))
    b.append(paper_quad((-110, -61, 0), 62, 70, 0, 0))
    o = b
    for q in o:
        q.data.transform(Matrix.Translation((0, 0, 0)))
    finish(b, 'scroll', 1024)


ALL = dict(chest=chest, gourd=gourd, scroll=scroll)
args = argv()
PV = '--preview' in args
for gid in [a for a in args if not a.startswith('--')] or list(ALL):
    reset()
    mats()
    ALL[gid]()
