"""枪械与桃木剑。尺寸单位毫米，最后统一缩到米。枪口朝 +Y，上 +Z，右 +X，原点在扳机附近。
用法：blender -b -P tools/blender/guns.py -- [id ...] [--preview]
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import *


# ------------------------------------------------------------------ 材质（对象坐标 = 枪体坐标，米）
def blued(name='blued', base=(.030, .034, .044), rough=.27, wear=1.0):
    n = N(name)
    big = n.noise(38, 5, .6)
    fine = n.noise(900, 2, .5, co=n.mapped((1, .06, 1)))      # 沿枪管方向的拉丝
    e = n.math('MULTIPLY', n.edge(.0014, .008, .11), n.ramp(n.noise(160, 4, .7), (.30, .12), (.56, 1.0)))
    e = n.math('MULTIPLY', e, wear)
    dirt = n.ao(.006, .25, .85)
    c = n.mix(n.ramp(big, (.35, 0.0), (.7, 1.0)), base, tuple(v * 1.9 + .004 for v in base))
    c = n.mix(e, c, (.36, .35, .33))
    rust = n.math('MULTIPLY', n.ramp(n.noise(70, 6, .7), (.58, 0.0), (.74, 1.0)), n.math('SUBTRACT', 1.0, dirt))
    c = n.mix(n.math('MULTIPLY', rust, .55), c, (.10, .045, .018))
    r = n.math('ADD', rough, n.math('MULTIPLY', n.math('SUBTRACT', big, .5), .35))
    r = n.math('ADD', r, n.math('MULTIPLY', n.math('SUBTRACT', 1.0, dirt), .35))
    r = n.math('SUBTRACT', r, n.math('MULTIPLY', e, .06), clamp=True)
    b = n.bump(fine, .10, .0002, bev=.0005)
    b = n.bump(n.noise(260, 4, .65), .12, .0003, prev=b)
    return n.done(c, r, n.math('SUBTRACT', 1.0, n.math('MULTIPLY', rust, .7)), b)


def bright(name='bright', base=(.42, .41, .39), rough=.28):
    n = N(name)
    big = n.noise(60, 5, .65)
    dirt = n.ao(.005, .2, .9)
    c = n.mix(n.ramp(big, (.3, 0.0), (.75, 1.0)), tuple(v * .62 for v in base), base)
    c = n.mix(dirt, tuple(v * .14 for v in base), c)
    r = n.math('ADD', rough, n.math('MULTIPLY', n.math('SUBTRACT', big, .45), .5), clamp=True)
    fine = n.noise(1100, 2, .5, co=n.mapped((1, .05, 1)))
    return n.done(c, r, 1.0, n.bump(fine, .10, .0002, bev=.0005))


def walnut(name='walnut', dark=(.030, .011, .005), light=(.128, .050, .019), grain=(1, .07, 1), knurl=None, rough=.36):
    n = N(name)
    co = n.mapped(grain)
    ring = n.wave(28, 7, 3, 1.6, co=co, typ='BANDS', dirn='DIAGONAL')
    fig = n.noise(46, 6, .62, co=co, dist=1.4)
    pore = n.noise(620, 3, .6, co=n.mapped((grain[0], grain[1] * .5, grain[2])))
    f = n.math('ADD', n.math('MULTIPLY', ring, .40), n.math('MULTIPLY', fig, .62))
    c = n.ramp(f, (.24, dark), (.52, tuple((a + b * 1.1) / 2 for a, b in zip(dark, light))), (.80, light))
    c = n.mix(n.ramp(pore, (.32, .75), (.47, 0.0)), c, tuple(v * .5 for v in dark))
    dirt = n.ao(.010, .25, .9)
    c = n.mix(dirt, tuple(v * .45 for v in dark), c)
    e = n.math('MULTIPLY', n.edge(.002, .02, .22), n.ramp(n.noise(90, 4, .7), (.42, 0.0), (.66, .55)))
    c = n.mix(e, c, tuple(min(1, v * 1.9) for v in light))
    r = n.math('ADD', rough, n.math('MULTIPLY', n.math('SUBTRACT', fig, .5), .30))
    b = n.bump(pore, .16, .0003, bev=.0008)
    if knurl:
        z = knurl(n)
        b = n.bump(z, .85, .0011, prev=b)
        c = n.mix(n.ramp(z, (.15, .72), (.55, 0.0)), c, tuple(v * .35 for v in dark))
    return n.done(c, r, 0.0, b)


def brass(name='brass', base=(.62, .36, .11), rough=.30, engrave=False):
    n = N(name)
    big = n.noise(48, 6, .66)
    dirt = n.ao(.008, .25, .92)
    e = n.edge(.0014, .02, .2)
    tar = n.ramp(big, (.36, 1.0), (.62, 0.0))
    c = n.mix(n.math('MULTIPLY', tar, .72), base, (.17, .085, .028))
    ver = n.math('MULTIPLY', n.math('SUBTRACT', 1.0, dirt), n.ramp(n.noise(90, 5), (.45, 0.0), (.6, .8)))
    c = n.mix(dirt, (.05, .026, .010), c)
    c = n.mix(n.math('MULTIPLY', ver, .5), c, (.05, .15, .11))
    c = n.mix(n.math('MULTIPLY', e, .7), c, (.86, .60, .26))
    r = n.math('ADD', rough, n.math('MULTIPLY', tar, .24), clamp=True)
    b = n.bump(n.noise(330, 4, .6), .10, .0003, bev=.0006)
    if engrave:
        sw = n.wave(26, 9, 1.2, 1.3, typ='RINGS', dirn='X')
        sw = n.ramp(sw, (.42, 0.0), (.5, 1.0), (.58, 0.0))
        b = n.bump(sw, .5, .0006, prev=b)
        c = n.mix(n.math('MULTIPLY', sw, .55), c, (.07, .035, .012))
    return n.done(c, r, 1.0, b)


def cord(name='cord', col=(.32, .012, .010)):
    n = N(name)
    w = n.wave(420, .6, 1, 1, dirn='DIAGONAL')
    c = n.mix(n.ramp(w, (.2, 0.0), (.8, 1.0)), tuple(v * .35 for v in col), col)
    return n.done(c, .72, 0.0, n.bump(w, .6, .0006))


def paper_mat():
    n = N('fupaper')
    img = bpy.data.images.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tex', 'fu1.png'))
    uv = n.new('ShaderNodeUVMap', uv_map='src').outputs[0]
    return n.done(n.image(img, uv)[0], .82, 0.0, n.bump(n.noise(300, 4), .25, .0005))


M = {}


def mats():
    M['blued'] = blued()
    M['dark'] = blued('dark', (.018, .019, .022), .40, .8)
    M['bright'] = bright()
    M['wood'] = walnut()
    M['woodv'] = walnut('woodv', grain=(1, 1, .07))
    M['brass'] = brass()
    M['engraved'] = brass('engraved', (.40, .37, .32), .30, True)
    M['cord'] = cord()
    M['black'] = blued('black', (.004, .004, .005), .55, .5)
    M['paper'] = paper_mat()


# ------------------------------------------------------------------ 组件
def loftsec(secs, mat, seg=28, name='loft', bev=0, power=2.0):
    """截面放样：secs=[(中心(x,y,z), 前后半径向量, 左右半径, 次方)]"""
    bm = bmesh.new()
    rings = []
    for s in secs:
        c, a, b = Vector(s[0]), Vector(s[1]), s[2]
        p = s[3] if len(s) > 3 else power
        ring = []
        for k in range(seg):
            t = 2 * pi * k / seg
            ct, st = math.cos(t), math.sin(t)
            u = math.copysign(abs(ct) ** (2 / p), ct)
            v = math.copysign(abs(st) ** (2 / p), st)
            ring.append(bm.verts.new(c + a * u + Vector((b * v, 0, 0))))
        rings.append(ring)
    for a, b in zip(rings, rings[1:]):
        for k in range(seg):
            bm.faces.new((a[k], a[(k + 1) % seg], b[(k + 1) % seg], b[k]))
    bm.faces.new(rings[0])
    bm.faces.new(rings[-1])
    o = from_bm(bm, name, mat)
    if bev:
        bevel(o, bev, 3, 50)
    return smooth_by_angle(o, 50)


def screw(x, y, z, r=2.6, side=1, mat=None):
    o = lathe([(0, 0), (r, 0), (r, .9), (r * .8, 1.3), (0, 1.3)], None, 20, 'X')
    boolean(o, box(1.3, 0, 0, 1.2, r * 2.4, .7, None, 0, rot=(.6, 0, 0)))
    o.data.materials.append(mat or M['bright'])
    if side < 0:
        xf(o, scale=(-1, 1, 1))
    return xf(o, (x, y, z))


def cartridge(r=4.8, L=34, bullet=True, mat='brass'):
    prof = [(0, 0), (r, 0), (r, 1.2), (r * .84, 1.6), (r * .84, 2.4), (r, 3), (r * .95, L * .62)]
    if bullet:
        prof += [(r * .72, L * .68), (r * .72, L * .74), (r * .66, L * .85), (r * .4, L * .96), (0, L)]
    else:
        prof += [(r * .95, L), (0, L)]
    return lathe(prof, M[mat], 18, 'Y')


def talisman_strip(L=60, w=16):
    """缠在枪身上的小符纸（弯曲薄片）"""
    vs, fs = [], []
    for i in range(9):
        t = i / 8
        for s in (-.5, .5):
            vs.append((s * w, math.sin(t * 3.2) * 2.2, -t * L))
    for i in range(8):
        a = i * 2
        fs.append((a, a + 1, a + 3, a + 2))
    o = mesh_obj('fu', vs, fs, M['paper'])
    uv = o.data.uv_layers.new(name='src')
    for lp in o.data.loops:
        i = lp.vertex_index
        uv.data[lp.index].uv = (1 - i % 2, 1 - (i // 2) / 8)
    m = o.modifiers.new('s', 'SOLIDIFY')
    m.thickness = .5
    return apply_mods(o)


def finish(gid, parts, pivots, marks, size=2048, preview_only=False, pv=None):
    """parts = {部件名: [物体...]}"""
    names = list(parts)
    objs = []
    for i, nm in enumerate(names):
        for o in parts[nm]:
            if not o.data.materials:
                raise Exception(f'{gid}/{nm}/{o.name} 没材质')
            objs.append(tag_part(o, i))
    o = join(objs, gid)
    o.data.transform(Matrix.Scale(.001, 4))
    print(f'[{gid}] tris={tris(o)}', flush=True)
    dims = o.dimensions
    if pv:
        for k, v in pv.items():
            preview(f'{gid}_{k}.jpg', **v)
    if preview_only:
        return
    uv_unwrap(o, 62, .0025)
    bake(o, size, name=gid, ao_dist=.03)
    got = split_parts(o, names, {k: tuple(c * .001 for c in v) for k, v in pivots.items()})
    root = empty(gid, (0, 0, 0))
    for q in got.values():
        w = q.location.copy()
        q.parent = root
        q.location = w
    for k, v in marks.items():
        empty('mk_' + k, tuple(c * .001 for c in v), root)
    export([root], f'gun_{gid}.glb')


# ================================================================== 驳壳枪 毛瑟 C96
def mauser():
    B, D, S = M['blued'], M['dark'], M['bright']
    z0 = 33
    P = {'body': [], 'bolt': [], 'hammer': [], 'trigger': [], 'clip': []}
    b = P['body']
    # 枪管：根部台阶 + 锥度 + 枪口倒角
    b.append(lathe([(0, 38), (10.8, 38), (10.8, 58), (9.6, 61), (8.6, 66), (7.4, 120), (6.9, 176), (6.9, 178), (6.3, 180), (4.1, 180), (3.8, 168), (0, 168)], B, 48, at=(0, 0, z0)))
    # 准星与基座
    b.append(prism([(164, z0 + 5.5), (177, z0 + 5.5), (176, z0 + 8.5), (171, z0 + 13.2), (169.5, z0 + 13.2), (165, z0 + 8)], 3.0, B, .4))
    b.append(lathe([(7.0, 163), (8.4, 164.2), (8.4, 176.4), (7.0, 177.6)], B, 40, at=(0, 0, z0), close=False))
    # 机匣（枪管延伸部）
    up = [(-66, 20), (-66, 41), (-60, 44.5), (-8, 44.5), (-4, 43), (40, 43), (44, 40), (44, 24), (40, 20)]
    rec = prism(up, 23, None, 0)
    boolean(rec, box(0, -46, 40, 13.2, 62, 15, None, 0))           # 枪机槽
    boolean(rec, box(0, -5, 42, 12, 30, 12, None, 0))              # 抛壳 / 压弹口
    for s in (1, -1):
        boolean(rec, box(s * 12, 20, 33, 2.2, 34, 9, None, 0))     # 侧面减重槽
    bevel(rec, .9, 2)
    rec.data.materials.append(B)
    b.append(smooth_by_angle(rec))
    # 表尺
    b.append(prism([(2, 42.5), (43, 42.5), (43, 46), (38, 47.5), (8, 51.5), (3, 51.5)], 12, B, .5))
    b.append(prism([(4, 51), (39, 47.2), (39.4, 48.8), (5, 53.6), (3.2, 57.2), (1.6, 57.2), (1.6, 51)], 9, S, .35))
    b.append(box(0, 24, 50.8, 14.5, 7, 5, B, .8))
    for i in range(7):
        b.append(box(0, 9 + i * 4, 52.6 - i * .42, 8.4, .5, .5, D, .1, 1))
    # 下机匣：带铣削的凹面板
    lo = [(-64, 22), (-64, 6), (-60, -4), (-50, -8), (-26, -9), (-22, -7), (4, -7), (4, 22)]
    fr = prism(lo, 22, None, 0)
    for s in (1, -1):
        pk = plate([(0, 0)] * 0 or [(-9, -52), (9, -52), (9, -6), (-9, -6)], 3, None, 0)
        pk.data.transform(Matrix.Rotation(pi / 2, 4, 'Y'))
        bevel(pk, 2.2, 3, 60)
        xf(pk, (s * 11.6, 0, 9))
        boolean(fr, pk)
    bevel(fr, .9, 2)
    fr.data.materials.append(B)
    b.append(smooth_by_angle(fr))
    for s in (1, -1):
        b.append(box(s * 9.9, -29, 9, 1.2, 40, 9, D, .4))
        b.append(screw(9.9 * s + (.4 * s), -15, 9, 3, s))
        b.append(screw(9.9 * s + (.4 * s), -45, 9, 3, s))
    # 弹仓
    mg = prism([(3, 21), (3, -30), (6, -37), (44, -37), (48, -32), (48, 10), (43, 21)], 24, None, 0)
    for s in (1, -1):
        pk = box(s * 12.4, 25, -10, 2.4, 30, 36, None, 0)
        bevel(pk, 2.4, 3)
        boolean(mg, pk)
    bevel(mg, 1.1, 2)
    mg.data.materials.append(B)
    b.append(smooth_by_angle(mg))
    b.append(prism([(4, -36), (47, -36), (46.5, -40), (43, -41.5), (8, -41.5), (4.5, -40)], 23, B, .8))
    b.append(lathe([(0, 0), (3, 0), (3, 1.6), (0, 1.6)], S, 24, 'Z', (0, 40, -43)))
    # 扳机护圈
    b.append(tube([(0, 4, -20), (0, 0, -26), (0, -9, -31), (0, -20, -30), (0, -27, -23), (0, -29, -10)], 3.6, B, 16, 8, flat=.55))
    # 扳机
    P['trigger'].append(prism(smooth2d([(-9, -6), (-13, -8), (-15, -16), (-12, -23), (-10, -24), (-10.5, -17), (-6, -8)]), 6.5, S, .8))
    # 握把钢架（扫把柄）
    ax = Vector((0, -27, -88)).normalized()
    fwd = Vector((0, 1, -.306)).normalized()
    def sec(t, a, w, off=0, p=2.4):
        c = Vector((0, -46, -4)) + ax * (92 * t) + fwd * off
        return (c, fwd * a, w, p)
    b.append(loftsec([sec(-.03, 15, 8.8, 0, 3), sec(.08, 14.2, 7.6), sec(.3, 13.4, 7.4), (sec(.6, 14.4, 8.2)), sec(.85, 16.6, 9.6), sec(1.0, 17.6, 10.4), sec(1.03, 16.2, 9.4)], B, 36, bev=.8))
    # 木握把（左右两片，横向防滑槽）
    def ribs(n):
        x = n.xyz()
        ang = n.math('ADD', n.math('MULTIPLY', x[2], .956), n.math('MULTIPLY', x[1], .293))
        return n.ramp(n.math('PINGPONG', n.math('MULTIPLY', ang, 1000), 2.05), (0.0, 0.0), (.9, 1.0))
    gm = walnut('gripwood', grain=(1, 1, .09), knurl=None, rough=.42)
    nn = N('gripwood2')
    M['grip'] = walnut('gripw', dark=(.040, .013, .006), light=(.20, .072, .024), grain=(1, 1, .10), knurl=ribs, rough=.44)
    b.append(loftsec([sec(.07, 11.6, 11.2, 0, 2.6), sec(.10, 12.4, 12.3), sec(.3, 11.8, 12.1), sec(.6, 12.8, 13.2), sec(.85, 14.8, 15.0), sec(.955, 15.6, 15.8), sec(.975, 14.4, 14.6)], M['grip'], 40, bev=.6))
    for s in (1, -1):
        c = Vector((0, -46, -4)) + ax * 48
        b.append(screw(s * 12.6, c.y, c.z, 3.4, s))
    # 挂环
    e = Vector((0, -46, -4)) + ax * 97
    b.append(torus(e + Vector((0, -1, -5)), 6.2, 1.5, S, 'X', 36, 12))
    b.append(box(e.x, e.y, e.z, 5, 6, 5, B, 1))
    # 保险杆
    b.append(prism(smooth2d([(-66, 26), (-62, 23), (-58, 26), (-58, 34), (-62, 42), (-66, 44), (-67, 40), (-64, 34)]), 3, S, .6, x=-12.4))
    # 枪机：方栓 + 滚花拉柄
    P['bolt'].append(box(0, -36, 38.6, 12, 76, 11, S, .9))
    kn = prism([(-86, 31), (-86, 44), (-83, 46.5), (-73, 46.5), (-71, 44), (-71, 31)], 21, B, 1.0)
    P['bolt'].append(kn)
    for s in (1, -1):
        for i in range(6):
            P['bolt'].append(box(s * 10.7, -84 + i * 2.2, 38.6, 1.1, 1.1, 11, D, .3, 1))
    P['bolt'].append(box(0, 2, 44.3, 4, 16, 2.2, D, .5))
    # 击锤（带圆孔）
    hm = prism(smooth2d([(-74, 14), (-69, 14), (-68, 26), (-72, 36), (-76, 45), (-83, 49), (-90, 45), (-90, 38), (-84, 33), (-78, 26)], 6), 8, None, 0)
    boolean(hm, lathe([(0, -10), (3.4, -10), (3.4, 10), (0, 10)], None, 24, 'X', (0, -83.5, 41.3)))
    bevel(hm, .7, 2)
    hm.data.materials.append(S)
    P['hammer'].append(smooth_by_angle(hm))
    # 桥夹：十发
    cl = [box(0, 0, 0, 9, 1.4, 100, S, .4)]
    for i in range(10):
        c = cartridge(4.7, 35)
        cl.append(xf(c, (0, 1.5, -44 + i * 9.8)))
    for c in cl:
        xf(c, (0, -8, 100))
    P['clip'] += cl
    # 铜钱红绳挂饰
    b.append(tube([(9, -67, -99), (12, -72, -112), (8, -70, -126), (4, -74, -140)], .9, M['cord'], 8, 6))
    coin = lathe([(3.2, -1), (11.5, -1), (12, -.4), (12, .4), (11.5, 1), (3.2, 1)], None, 40, 'X')
    boolean(coin, box(0, 0, 0, 5, 5.6, 5.6, None, 0))
    coin.data.materials.append(M['brass'])
    b.append(xf(coin, (4, -74, -152)))
    for i in range(7):
        a = i / 7 * 6.28
        b.append(tube([(4, -74, -164), (4 + math.cos(a) * 1.6, -74 + math.sin(a) * 1.6, -176), (4 + math.cos(a) * 2.6, -74 + math.sin(a) * 2.6, -194)], .8, M['cord'], 6, 3))
    finish('mauser', P, {'bolt': (0, 0, 38.6), 'hammer': (0, -71, 18), 'trigger': (0, -8, -5), 'clip': (0, -8, 45)},
           {'muzzle': (0, 182, z0), 'eject': (6, -6, 48), 'sight': (0, 4, 57.0), 'front': (0, 170, z0 + 13.2), 'grip': (0, -52, -34)}, 2048, PV,
           dict(side=dict(target=(0, .035, -.01), dist=.62, az=100, el=8), rear=dict(target=(0, .01, .01), dist=.42, az=28, el=26)))


# ================================================================== 汤姆逊
def thompson():
    B, D, S, W = M['blued'], M['dark'], M['bright'], M['wood']
    z0 = 30
    P = {'body': [], 'bolt': [], 'mag': [], 'trigger': []}
    b = P['body']
    rec = prism([(-138, 6), (-138, 34), (-126, 47), (-118, 49), (128, 49), (132, 45), (132, 6)], 37, None, 0)
    boolean(rec, box(0, 40, 50, 7, 116, 10, None, 0))                      # 拉机柄长槽
    ej = box(17, 52, 31, 9, 46, 15, None, 0)
    boolean(rec, ej)                                                     # 抛壳口
    boolean(rec, box(0, 60, 0, 40, 50, 22, None, 0))
    for s in (1, -1):
        boolean(rec, box(s * 19, -62, 12, 1.6, 120, 2, None, 0))
    bevel(rec, 1.6, 3)
    rec.data.materials.append(B)
    b.append(smooth_by_angle(rec))
    b.append(box(12, 52, 31, 4, 44, 13, S, .6))
    # 扳机组下机匣
    fr = prism([(-134, 8), (-134, -4), (-128, -10), (-20, -10), (-16, -8), (34, -8), (34, 8)], 33, B, 1.4)
    b.append(fr)
    for y in (-118, -92, 18):
        for s in (1, -1):
            b.append(screw(s * 16.4, y, -1, 3.2, s))
    # 快慢机与保险
    for y in (-36, -10):
        b.append(lathe([(0, 0), (5, 0), (5, 2.5), (4, 3.5), (0, 3.5)], S, 28, 'X', (-19.8, y, 1)))
        b.append(prism([(y - 2.5, 0), (y + 2.5, 0), (y + 1.6, 15), (y - 1.6, 15)], 2.6, S, .6, x=-20.4))
    # 枪管 + 散热片 + 库茨补偿器
    prof = [(0, 126), (17, 126), (17, 138), (15.5, 141)]
    y = 144
    while y < 250:
        prof += [(9.2, y), (9.2, y + 1.7), (14.6 - (y - 144) * .012, y + 2.0), (14.6 - (y - 144) * .012, y + 3.7), (9.2, y + 4.0)]
        y += 4.1
    prof += [(9.4, y + 1), (8.6, 330), (0, 330)]
    b.append(lathe(prof, B, 56, at=(0, 0, z0)))
    cp = lathe([(0, 326), (10, 326), (11.5, 329), (11.5, 334), (10.6, 336), (10.6, 384), (9.4, 386), (6.2, 386), (6.0, 338), (0, 338)], None, 48, at=(0, 0, z0))
    for i in range(4):
        boolean(cp, box(0, 346 + i * 9, z0 + 10, 30, 3.4, 14, None, 0))
    bevel(cp, .35, 1)
    cp.data.materials.append(B)
    b.append(smooth_by_angle(cp))
    b.append(prism([(352, z0 + 9), (376, z0 + 9), (372, z0 + 14), (366, z0 + 24), (363, z0 + 24), (358, z0 + 13)], 3, B, .5))
    # 前握把：带指槽
    b.append(box(0, 184, 9, 15, 108, 7, B, 1.4))
    ax = Vector((0, .10, -1)).normalized()
    fw = Vector((0, 1, .10)).normalized()
    sec = []
    for i in range(25):
        t = i / 24
        groove = math.sin(t * pi * 4 - .6) * 1.9 * min(1, t * 5) * min(1, (1 - t) * 6)
        sec.append((Vector((0, 204, 7)) + ax * 92 * t - fw * groove * .5, fw * (17.5 - 3 * t + groove - (2.6 if i in (0, 24) else 0)), 14.6 - 1.5 * t - (2.4 if i in (0, 24) else 0), 2.5))
    b.append(loftsec(sec, M['woodv'], 40, bev=0))
    # 后握把
    ax = Vector((0, -.34, -1)).normalized()
    fw = Vector((0, 1, -.34)).normalized()
    sec = []
    for i in range(21):
        t = i / 20
        g = -math.sin(t * pi) * 1.6
        sec.append((Vector((0, -58, -8)) + ax * 100 * t, fw * (20.5 - 3.6 * math.sin(t * pi * .9) + 2.2 * t * t - (2.8 if i in (0, 20) else 0)), 14.4 + g + t * 1.6 - (2.4 if i in (0, 20) else 0), 2.5))
    b.append(loftsec(sec, M['woodv'], 40))
    b.append(screw(14.2, -74, -52, 3.6, 1))
    b.append(screw(-14.2, -74, -52, 3.6, -1))
    b.append(tube([(0, 24, -8), (0, 21, -26), (0, 8, -36), (0, -14, -36), (0, -28, -29), (0, -34, -12)], 4.4, B, 16, 8, flat=.5))
    P['trigger'].append(prism(smooth2d([(-6, -6), (-12, -8), (-14, -17), (-10, -26), (-8, -27), (-8.5, -18), (-2, -8)]), 7.5, S, .9))
    # 枪托
    st = []
    for y, zc, hz, hx in [(-128, 14, 15, 13), (-140, 14, 19, 15.5), (-170, 9, 20, 16.5), (-230, -4, 27, 18.5), (-300, -18, 37, 20), (-360, -30, 46, 20.5), (-384, -34, 49, 20), (-388, -34.5, 47.5, 18.5)]:
        st.append((Vector((0, y, zc)), Vector((0, 0, hz)), hx, 2.7))
    b.append(loftsec(st, W, 44))
    b.append(loftsec([(Vector((0, -387, -34.5)), Vector((0, 0, 49)), 20, 2.8), (Vector((0, -393, -35)), Vector((0, 0, 49.5)), 20.4, 2.8), (Vector((0, -395, -35)), Vector((0, 0, 47)), 18, 2.8)], S, 44))
    # 莱曼照门
    b.append(box(0, -108, 51, 22, 26, 5, B, 1))
    for s in (1, -1):
        b.append(prism([(-118, 52), (-98, 52), (-100, 66), (-105, 71), (-111, 71), (-116, 66)], 2.4, B, .6, x=s * 9.6))
    # 开放式缺口照门：两耳护翼之间一道矮横板，中央 U 形缺口
    nb = box(0, -106, 56.2, 17, 2.2, 6.4, None, 0)
    boolean(nb, box(0, -106, 59.6, 3.6, 6, 5.0, None, 0))
    nb.data.materials.append(S)
    b.append(nb)
    # 拉机柄
    P['bolt'].append(lathe([(0, 46), (3, 46), (3, 52), (6.8, 54), (8.2, 58), (7.6, 62), (4, 64.4), (0, 64.8)], S, 32, 'Z', (0, 82, 0)))
    P['bolt'].append(box(0, 60, 46, 6, 70, 3, D, .5))
    # 五十发弹鼓（轴线与枪管平行）
    dz = -70
    dr = lathe([(0, 28), (62, 28), (69, 29.5), (71, 32), (71, 38), (69.5, 40), (69.5, 82), (71, 84), (71, 90), (69, 92.5), (62, 94), (0, 94)], M['dark'], 80, at=(0, 0, dz))
    P['mag'].append(dr)
    for yy, s in ((94, 1), (28, -1)):
        P['mag'].append(lathe([(0, 0), (13, 0), (13, 4), (10, 6), (6, 6.5), (0, 6.5)], S, 36, 'Y', (0, yy, dz)) if s > 0 else xf(lathe([(0, 0), (16, 0), (16, 3), (13, 5), (0, 5)], S, 36, 'Y'), (0, yy, dz), scale=(1, -1, 1)))
        for i in range(10):
            a = i / 10 * 2 * pi
            rb = box(0, 0, 0, 4.5, 2.2, 38, M['dark'], 1.0, 2)
            xf(rb, (0, 0, 40))
            xf(rb, (0, yy + s * .7, dz), (0, a, 0))
            P['mag'].append(rb)
    wk = box(0, 100.5, dz, 5, 3, 24, S, 1)
    P['mag'].append(wk)
    P['mag'].append(box(0, 61, -2, 27, 56, 14, M['dark'], 1.6))
    finish('thompson', P, {'bolt': (0, 82, 48), 'mag': (0, 61, 0), 'trigger': (0, -4, -6)},
           {'muzzle': (0, 390, z0), 'eject': (20, 52, 34), 'sight': (0, -106, 59.6), 'front': (0, 365, z0 + 24.4), 'grip': (0, -76, -44), 'fore': (0, 208, -36)}, 2048, PV,
           dict(side=dict(target=(0, 0, -.02), dist=1.35, az=100, el=8), rear=dict(target=(0, .02, 0), dist=.9, az=24, el=24)))


# ================================================================== 双管猎枪
def shotgun():
    B, D, S, W, G = M['blued'], M['dark'], M['bright'], M['wood'], M['engraved']
    z0 = 30
    P = {'body': [], 'barrels': [], 'hammerL': [], 'hammerR': [], 'trigger': [], 'shells': []}
    a = P['barrels']
    for s in (1, -1):
        x = s * 13.4
        a.append(lathe([(0, 34), (15.2, 34), (15.2, 62), (14, 90), (12.6, 200), (11.8, 420), (12.1, 455), (12.1, 458), (11.2, 459.5), (9.3, 459.5), (9.2, 300), (0, 300)], B, 56, at=(x, 0, z0)))
        a.append(lathe([(0, 31), (9.3, 31), (9.3, 36), (0, 36)], M['black'], 32, at=(x, 0, z0)))
    a.append(prism([(34, z0 + 6), (458, z0 + 5), (458, z0 + 10.4), (120, z0 + 12), (34, z0 + 14.5)], 8.5, B, .8))
    a.append(prism([(60, z0 - 14), (456, z0 - 9), (456, z0 - 4), (60, z0 - 4)], 8, B, .8))
    a.append(sphere((0, 452, z0 + 12.6), 2.5, M['brass'], 20))
    a.append(box(0, 34, 12, 16, 26, 16, B, 1))
    # 护木（楔形）
    sec = []
    for y, z, h, w in [(62, 16, 11, 20), (70, 14, 14, 25), (120, 12.5, 15.5, 27), (200, 13.5, 14, 26), (262, 16, 10.5, 22.5), (276, 18, 6, 16)]:
        sec.append((Vector((0, y, z)), Vector((0, 0, h)), w, 2.6))
    a.append(loftsec(sec, W, 44))
    a.append(lathe([(0, 0), (6, 0), (6, 1.2), (0, 1.2)], S, 30, 'Z', (0, 170, -3.2)))
    a.append(box(0, 262, 8, 9, 22, 4, S, 1.6))
    # 机匣：侧板带卷草刻花
    rc = prism([(-62, 8), (-62, 26), (-44, 39), (-22, 44), (32, 44), (32, 18), (56, 14), (60, 4), (52, -5), (8, -10), (-40, -8)], 50, None, 0)
    bevel(rc, 3.2, 4)
    boolean(rc, box(0, 46, 34, 60, 28, 34, None, 0))
    rc.data.materials.append(G)
    b = P['body']
    b.append(smooth_by_angle(rc))
    for s in (1, -1):
        pl = prism(smooth2d([(-74, 14), (-58, 24), (-30, 30), (4, 28), (18, 18), (8, 5), (-28, -1), (-58, 4)], 6), 3, G, .9, x=s * 25.6)
        b.append(pl)
        b.append(screw(s * 27.2, 6, 17, 3, s))
        b.append(screw(s * 27.2, -56, 14, 2.6, s))
        # 外置击锤
        hm = prism(smooth2d([(-26, 16), (-16, 17), (-14, 25), (-18, 34), (-20, 44), (-30, 54), (-37, 55), (-36, 50), (-28, 43), (-27, 32), (-30, 24)], 6), 6.5, S, 1.1, x=s * 30)
        P['hammerR' if s > 0 else 'hammerL'].append(hm)
        P['hammerR' if s > 0 else 'hammerL'].append(lathe([(0, 26), (5.5, 26), (5.5, 34.6), (4, 35.6), (0, 35.6)], S, 24, 'X') if s > 0 else xf(lathe([(0, 26), (5.5, 26), (5.5, 34.6), (4, 35.6), (0, 35.6)], S, 24, 'X'), scale=(-1, 1, 1)))
        xf(P['hammerR' if s > 0 else 'hammerL'][-1], (0, -21, 21))
        b.append(box(s * 19, -6, 42, 5, 8, 7, S, 1))
    b.append(prism(smooth2d([(-54, 0), (-20, 3), (-12, 7), (-20, 9), (-54, 6), (-60, 3)], 5), 3.4, S, .8))
    b[-1].data.transform(Matrix(((0, 1, 0, 0), (1, 0, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1))) @ Matrix.Identity(4))
    delete(b.pop())
    lv = plate(smooth2d([(-5, -62), (0, -66), (6, -62), (5, -36), (6, -22), (0, -17), (-6, -22), (-4, -36)], 6), 4, S, 1.1, z=45)
    b.append(lv)
    # 双扳机 + 护圈
    for k, y in enumerate((-16, -34)):
        P['trigger'].append(prism(smooth2d([(y + 5, -6), (y - 1, -8), (y - 3, -18), (y + 1, -27), (y + 3, -28), (y + 2, -18), (y + 8, -8)]), 5.5, S, .8, x=3 if k == 0 else -3))
    b.append(tube([(0, 10, -8), (0, 7, -28), (0, -8, -38), (0, -34, -38), (0, -52, -30), (0, -60, -12), (0, -80, -8)], 4.2, B, 16, 8, flat=.45))
    # 枪托：直握 + 菱形防滑纹
    def chk(n):
        x = n.xyz()
        u = n.math('PINGPONG', n.math('MULTIPLY', n.math('ADD', x[1], x[2]), 1000), 1.5)
        v = n.math('PINGPONG', n.math('MULTIPLY', n.math('SUBTRACT', x[1], x[2]), 1000), 1.5)
        q = n.math('MINIMUM', n.ramp(u, (.1, 0.0), (.9, 1.0)), n.ramp(v, (.1, 0.0), (.9, 1.0)))
        mk = n.math('MULTIPLY', n.math('LESS_THAN', x[1], -.078), n.math('GREATER_THAN', x[1], -.150))
        return n.math('ADD', n.math('MULTIPLY', q, mk), n.math('SUBTRACT', 1.0, mk))
    ws = walnut('stockwood', (.026, .010, .005), (.145, .052, .018), (1, .06, 1), chk, .34)
    sec = []
    for y, z, h, w in [(-52, 14, 19, 22), (-62, 13, 20, 21.5), (-88, 8, 18, 17.5), (-130, -2, 18.5, 17), (-180, -14, 24, 18.5), (-250, -28, 36, 21), (-330, -42, 51, 22.5), (-352, -45, 55, 22), (-356, -45.5, 53, 20)]:
        sec.append((Vector((0, y, z)), Vector((0, 0, h)), w, 2.5))
    b.append(loftsec(sec, ws, 48))
    b.append(loftsec([(Vector((0, -355, -45.5)), Vector((0, 0, 55)), 22, 2.6), (Vector((0, -362, -46)), Vector((0, 0, 55.5)), 22.4, 2.6), (Vector((0, -364, -46)), Vector((0, 0, 52)), 19, 2.6)], B, 48))
    # 弹壳带
    for i in range(5):
        c = lathe([(0, 0), (11, 0), (11, 1.4), (10, 1.6), (10, 8), (9.9, 8)], M['brass'], 24, 'Z', close=False)
        d = lathe([(9.9, 8), (9.9, 52), (9, 54), (0, 54)], M['cord'], 24, 'Z', close=False)
        for q in (c, d):
            xf(q, (24.5 + i * .4, -196 - i * 23, -38 - i * 5), (.12, 0, 0))
            b.append(q)
    st = loftsec([(Vector((0, y, z)), Vector((0, 0, h)), w, 2.5) for y, z, h, w in [(-184, -15, 26, 20.5), (-306, -38, 48.5, 24)]], M['black'], 48)
    b.append(st)
    # 两发弹
    for s in (1, -1):
        c = lathe([(0, 0), (11.4, 0), (11.4, 1.6), (9.8, 2), (9.8, 12), (9.7, 12)], M['brass'], 28, 'Y', close=False)
        d = lathe([(9.7, 12), (9.6, 62), (8, 64), (0, 64)], M['cord'], 28, 'Y', close=False)
        for q in (c, d):
            P['shells'].append(xf(q, (s * 13.4, 26, z0)))
    finish('shotgun', P, {'barrels': (0, 46, 0), 'hammerL': (0, -21, 21), 'hammerR': (0, -21, 21), 'trigger': (0, -20, -6), 'shells': (0, 26, z0)},
           {'muzzle': (0, 462, z0), 'eject': (0, 30, z0), 'sight': (0, -20, 50.5), 'front': (0, 452, z0 + 14.6), 'grip': (0, -92, 2), 'fore': (0, 150, 6)}, 2048, PV,
           dict(side=dict(target=(0, .04, -.01), dist=1.4, az=100, el=8), rear=dict(target=(0, 0, 0), dist=.8, az=26, el=26)))


# ================================================================== 汉阳造（八八式步枪）
def hanyang():
    B, D, S, W = M['blued'], M['dark'], M['bright'], M['wood']
    z0 = 30
    P = {'body': [], 'bolt': [], 'trigger': [], 'clip': []}
    b = P['body']
    # 枪管套筒 + 枪口
    b.append(lathe([(0, 40), (16, 40), (16, 66), (14.4, 74), (12.2, 96), (11.4, 480), (11.4, 484), (9.8, 485), (8.4, 486), (7.8, 520), (7.0, 522), (4.0, 522), (3.9, 500), (0, 500)], B, 52, at=(0, 0, z0)))
    b.append(prism([(486, z0 + 6), (512, z0 + 6), (510, z0 + 10), (502, z0 + 19), (499.5, z0 + 19), (490, z0 + 10)], 2.8, B, .5))
    b.append(lathe([(8.2, 484), (10.4, 486), (10.4, 512), (8.2, 514)], B, 44, at=(0, 0, z0), close=False))
    # 机匣
    rc = lathe([(0, -92), (15, -92), (17, -89), (17, 44), (0, 44)], None, 48, at=(0, 0, z0))
    boolean(rc, box(0, -28, z0 + 16, 22, 92, 24, None, 0))
    boolean(rc, lathe([(0, -140), (10.4, -140), (10.4, 36), (0, 36)], None, 40, at=(0, 0, z0)))
    boolean(rc, box(14, -80, z0 + 10, 20, 26, 14, None, 0))
    bevel(rc, .8, 2)
    rc.data.materials.append(B)
    b.append(smooth_by_angle(rc))
    b.append(prism([(-96, 8), (-96, 20), (44, 20), (44, 8)], 27, B, 1.2))
    # 标尺
    b.append(prism([(78, z0 + 9), (150, z0 + 9), (150, z0 + 15), (142, z0 + 17.5), (86, z0 + 21), (78, z0 + 21)], 15, B, .8))
    b.append(prism([(81, z0 + 20.6), (143, z0 + 17), (143, z0 + 19), (83, z0 + 23.4), (80.5, z0 + 27), (78.5, z0 + 27), (78.5, z0 + 20.6)], 11, S, .4))
    b.append(box(0, 118, z0 + 20.6, 17.5, 8, 6, B, 1))
    vn = box(0, 79.5, z0 + 27.5, 2.6, 6, 4, None, 0)
    boolean(b[-2], vn)
    # 弹仓
    mg = prism([(-50, 4), (-46, -40), (-40, -44), (18, -36), (24, -30), (30, 4)], 23, B, 1.3)
    b.append(mg)
    b.append(box(0, -12, -20, 25, 5, 38, B, 1.6))
    # 整体枪托：前护木—握颈—托
    sec = []
    for y, z, h, w in [(478, 22, 11, 13.5), (472, 21, 13, 15.6), (380, 19, 15, 16.6), (240, 16, 18, 18.4), (120, 12, 21, 20.6), (30, 8, 23, 22), (-60, 6, 22, 22), (-104, 4, 21, 20.5), (-132, -3, 18.5, 17.6), (-170, -14, 20, 17.6), (-230, -30, 29, 19.6), (-320, -48, 45, 21.6), (-400, -62, 56, 22), (-420, -65, 58, 21.6), (-424, -65.5, 56, 19.5)]:
        sec.append((Vector((0, y, z)), Vector((0, 0, h)), w, 2.7))
    stk = loftsec(sec, None, 52)
    boolean(stk, lathe([(0, 46), (13, 46), (13, 520), (0, 520)], None, 40, at=(0, 0, z0 + 1)))
    boolean(stk, box(0, -24, 34, 29, 156, 34, None, 0))
    boolean(stk, box(0, -10, -26, 25.5, 86, 40, None, 0))
    bevel(stk, .9, 2, 45)
    stk.data.materials.append(W)
    b.append(smooth_by_angle(stk, 40))
    b.append(loftsec([(Vector((0, -423, -65.5)), Vector((0, 0, 58)), 21.6, 2.7), (Vector((0, -430, -66)), Vector((0, 0, 58.6)), 22, 2.7), (Vector((0, -432, -66)), Vector((0, 0, 55)), 19, 2.7)], S, 52))
    # 枪箍
    for y, h, w, zc in ((462, 21.6, 17.4, 25.6), (300, 23.4, 19.4, 22.4)):
        ring = loftsec([(Vector((0, y - 7, zc)), Vector((0, 0, h)), w, 2.6), (Vector((0, y + 7, zc)), Vector((0, 0, h)), w, 2.6)], S, 48, bev=1.2)
        b.append(ring)
        b.append(screw(w - .4, y, zc - 9, 2.6, 1))
    b.append(torus((0, 300, -7.5), 11, 1.8, S, 'X', 36, 12))
    b.append(torus((0, -300, -92), 11, 1.8, S, 'X', 36, 12))
    # 背带（粗帆布，松垂）
    b.append(tube([(0, 300, -18), (3, 200, -46), (4, 40, -74), (2, -130, -96), (0, -300, -103)], 9, M['black'], 12, 10, flat=.14, up=(1, 0, 0)))
    delete(b.pop())
    # 扳机护圈
    b.append(tube([(0, -52, -10), (0, -55, -30), (0, -68, -40), (0, -92, -40), (0, -108, -32), (0, -118, -14)], 4.2, B, 16, 8, flat=.5))
    P['trigger'].append(prism(smooth2d([(-72, -8), (-79, -10), (-82, -20), (-77, -30), (-75, -31), (-75.5, -20), (-68, -10)]), 6.5, S, .9))
    # 枪栓
    bl = P['bolt']
    bl.append(lathe([(0, -88), (9.8, -88), (9.8, 30), (0, 30)], S, 40, at=(0, 0, z0)))
    bl.append(lathe([(0, -126), (6, -126), (8, -123), (11.6, -118), (12, -108), (12, -92), (10, -88), (0, -88)], S, 40, at=(0, 0, z0)))
    bl.append(box(0, -104, z0 + 14, 4.5, 16, 12, S, 1.2))
    bl.append(tube([(8, -76, z0), (20, -76, z0 - 2), (34, -78, z0 - 11), (42, -80, z0 - 24)], 4.6, S, 20, 8, r_fn=lambda t: 5.4 - 1.3 * t))
    bl.append(sphere((43.5, -80.5, z0 - 29), 9.6, S, 32))
    bl.append(box(0, -26, z0 + 9.6, 5, 60, 3, D, .8))
    # 漏夹五发
    cl = [box(0, -22, 0, 13, 2, 58, S, .5), box(6.6, -8, 0, 1.4, 28, 58, S, .5), box(-6.6, -8, 0, 1.4, 28, 58, S, .5)]
    for i in range(5):
        cl.append(xf(cartridge(5.9, 80), (0, -20, -23 + i * 11.6)))
    for c in cl:
        xf(c, (0, -14, 82))
    P['clip'] += cl
    # 缠在护木上的镇尸符
    f = talisman_strip(74, 20)
    xf(f, (0, 0, 0), (0, 0, pi / 2))
    xf(f, (19.6, 214, 30))
    b.append(f)
    for y in (206, 222):
        b.append(loftsec([(Vector((0, y - 1.4, 19)), Vector((0, 0, 24.6)), 20.6, 2.5), (Vector((0, y + 1.4, 19)), Vector((0, 0, 24.6)), 20.6, 2.5)], M['cord'], 40))
    finish('hanyang', P, {'bolt': (0, -76, z0), 'trigger': (0, -72, -8), 'clip': (0, -14, 46)},
           {'muzzle': (0, 526, z0), 'eject': (12, -20, z0 + 12), 'sight': (0, 80, z0 + 26.4), 'front': (0, 501, z0 + 19), 'grip': (0, -134, -4), 'fore': (0, 196, 4)}, 2048, PV,
           dict(side=dict(target=(0, .04, -.02), dist=1.6, az=100, el=8), rear=dict(target=(0, -.02, 0), dist=.8, az=30, el=26)))


# ================================================================== 手摇格林炮（黄铜改制，手提）
def gatling():
    B, D, S, G = M['blued'], M['dark'], M['bright'], M['brass']
    P = {'body': [], 'barrels': [], 'crank': []}
    br = P['barrels']
    for i in range(6):
        a = i / 6 * 2 * pi
        x, z = math.cos(a) * 25, math.sin(a) * 25
        br.append(lathe([(0, 60), (10, 60), (10, 90), (8.4, 96), (7.8, 395), (8.6, 400), (8.6, 410), (7.6, 412), (5, 412), (4.8, 380), (0, 380)], B, 36, at=(x, 0, z)))
    br.append(lathe([(0, 50), (6, 50), (6, 404), (3, 410), (0, 410)], S, 28))
    for y, r in ((112, 39), (236, 38), (376, 37)):
        br.append(lathe([(0, y - 6), (r - 2, y - 6), (r, y - 4), (r, y + 4), (r - 2, y + 6), (0, y + 6)], G, 60))
    b = P['body']
    # 后膛圆筒：多级黄铜
    b.append(lathe([(0, -122), (30, -122), (36, -119), (38, -112), (38, -106), (47, -102), (49, -97), (49, -90), (45, -87), (45, 26), (49, 29), (51, 34), (51, 60), (48, 66), (44, 68), (34, 68), (34, 62), (0, 62)], G, 72))
    for y in (-60, -20, 14):
        b.append(lathe([(45, y - 4), (47, y - 3), (47, y + 3), (45, y + 4)], S, 72, close=False))
    for i in range(12):
        a = i / 12 * 2 * pi
        o = lathe([(0, 0), (2.6, 0), (2.6, 1.6), (1.4, 2.6), (0, 2.6)], S, 14, 'Z', (0, 47, 50))
        b.append(xf(o, rot=(0, a, 0)))
    # 顶部提把
    b.append(tube([(0, 44, 46), (0, 44, 88), (0, 36, 100), (0, -44, 100), (0, -54, 88), (0, -54, 46)], 6.2, B, 20, 8))
    b.append(lathe([(8, -40), (11, -36), (11.4, 0), (11, 26), (8, 30)], M['wood'], 36, at=(0, 0, 100)))
    # 后握把（木柄下垂）与支架
    b.append(box(0, -104, -40, 16, 26, 34, S, 2.4))
    ax = Vector((0, -.28, -1)).normalized()
    fw = Vector((0, 1, -.28)).normalized()
    sec = []
    for i in range(19):
        t = i / 18
        sec.append((Vector((0, -106, -52)) + ax * 100 * t, fw * (18.5 - 3 * math.sin(t * pi * .9) + 2.5 * t * t - (2.8 if i in (0, 18) else 0)), 14.6 - 1.4 * math.sin(t * pi) + t * 1.5 - (2.4 if i in (0, 18) else 0), 2.4))
    b.append(loftsec(sec, M['woodv'], 40))
    b.append(tube([(0, -72, -44), (0, -66, -66), (0, -74, -84), (0, -96, -88), (0, -112, -80)], 4.2, S, 16, 8, flat=.5))
    b.append(prism(smooth2d([(-84, -48), (-89, -50), (-91, -60), (-87, -70), (-85, -71), (-85, -60), (-79, -50)]), 6.5, S, .9))
    # 弹仓：立式黄铜供弹斗 + 侧置弹箱
    b.append(prism([(-34, 40), (-30, 74), (22, 74), (26, 40)], 26, G, 2, x=-26))
    bx = box(-74, -4, -22, 62, 112, 84, M['dark'], 4, 3)
    b.append(bx)
    for y in (-48, 40):
        b.append(box(-74, y, -22, 65, 9, 87, S, 1.4))
    b.append(box(-74, -4, 21, 58, 104, 6, S, 1.6))
    b.append(torus((-107, -4, -10), 15, 2.4, S, 'X', 32, 12))
    ch = []
    for i in range(9):
        t = i / 8
        p = Vector((-66, -4, 24)).lerp(Vector((-30, -4, 62)), t) + Vector((-14, 0, 20)) * math.sin(t * pi)
        c = xf(cartridge(5.6, 62), (p.x, -34, p.z))
        ch.append(c)
        ch.append(box(p.x, -6, p.z, 12.6, 12, 12.6, S, 1.5))
    b += ch
    # 曲柄
    ck = P['crank']
    ck.append(lathe([(0, 44), (9, 44), (9, 60), (7, 62), (0, 62)], S, 28, 'X', (0, -74, 0)))
    ck.append(prism(smooth2d([(-82, -8), (-74, -11), (-66, -8), (-68, 30), (-70, 56), (-78, 56), (-80, 30)], 5), 7, S, 1.4, x=58))
    ck.append(lathe([(0, 58), (6, 58), (9, 64), (10.4, 78), (9, 94), (6, 98), (0, 98)], M['wood'], 32, 'X', (0, -74, 50)))
    # 龙纹铭牌 + 符
    b.append(box(47, -20, 0, 3, 54, 26, M['engraved'], 1.2))
    f = talisman_strip(70, 20)
    b.append(xf(xf(f, rot=(0, 0, pi / 2)), (48, 44, 6)))
    finish('gatling', P, {'barrels': (0, 60, 0), 'crank': (0, -74, 0)},
           {'muzzle': (0, 416, 25), 'eject': (40, 10, -34), 'sight': (0, -60, 118), 'front': (0, 40, 112), 'grip': (0, -120, -96), 'fore': (0, -4, 100)}, 2048, PV,
           dict(side=dict(target=(0, .10, 0), dist=1.35, az=105, el=10), rear=dict(target=(0, .02, 0), dist=1.0, az=-28, el=26)))


# ================================================================== 桃木剑
def sword():
    n = N('peach')
    co = n.mapped((1, .06, 1))
    g = n.noise(50, 6, .6, co=co, dist=1.2)
    w = n.wave(34, 6, 3, 1.4, co=co, dirn='DIAGONAL')
    c = n.ramp(n.math('ADD', n.math('MULTIPLY', g, .6), n.math('MULTIPLY', w, .4)), (.25, (.13, .030, .010)), (.55, (.21, .058, .020)), (.8, (.33, .110, .040)))
    x = n.xyz()
    # 朱砂篆纹：沿剑脊的程序化符文
    v = n.voro(30, 'DISTANCE_TO_EDGE', co=n.mapped((1.6, .55, .001)), rand=.55)
    line = n.ramp(v, (.012, 1.0), (.034, 0.0))
    band = n.math('MULTIPLY', n.math('LESS_THAN', n.math('ABSOLUTE', x[0]), .0100), n.math('MULTIPLY', n.math('GREATER_THAN', x[1], .085), n.math('LESS_THAN', x[1], .56)))
    rune = n.math('MULTIPLY', line, band)
    e = n.edge(.002, .03, .3)
    c = n.mix(n.math('MULTIPLY', e, .55), c, (.56, .26, .11))
    c = n.mix(n.ao(.008, .25, .9), (.035, .010, .004), c)
    c = n.mix(rune, c, (.42, .012, .006))
    peach = n.done(c, n.math('ADD', .34, n.math('MULTIPLY', g, .22)), 0.0, n.bump(n.math('SUBTRACT', g, n.math('MULTIPLY', rune, 1.4)), .45, .0006, bev=.0009), emis=n.mix(rune, 0.0, (.5, .03, .006)), estr=1.0)
    P = {'body': []}
    b = P['body']
    # 剑身：菱形截面，收尖
    bm = bmesh.new()
    rings = []
    ys = [52, 60, 90, 200, 330, 460, 540, 585, 612, 628]
    ws = [15.5, 17, 17.6, 17, 16.2, 15.2, 14, 11.4, 6.5, 0]
    for y, wd in zip(ys, ws):
        th = 5.4 * (wd / 17.6) ** .5 if wd else 0
        if wd == 0:
            rings.append([bm.verts.new((0, y, 0))])
            continue
        pts = [(-wd, 0), (-wd * .52, th), (-wd * .22, th * .82), (0, th * .72), (wd * .22, th * .82), (wd * .52, th), (wd, 0), (wd * .52, -th), (wd * .22, -th * .82), (0, -th * .72), (-wd * .22, -th * .82), (-wd * .52, -th)]
        rings.append([bm.verts.new((px, y, pz)) for px, pz in pts])
    for a, q in zip(rings, rings[1:]):
        for k in range(12):
            if len(q) == 1:
                bm.faces.new((a[k], a[(k + 1) % 12], q[0]))
            else:
                bm.faces.new((a[k], a[(k + 1) % 12], q[(k + 1) % 12], q[k]))
    bm.faces.new(rings[0])
    bl = from_bm(bm, 'blade', peach)
    bevel(bl, .9, 2, 18)
    b.append(smooth_by_angle(bl, 32))
    # 剑格：云头如意
    gd = prism(smooth2d([(38, 0), (40, 24), (34, 40), (42, 50), (54, 46), (60, 34), (57, 16), (62, 0), (57, -16), (60, -34), (54, -46), (42, -50), (34, -40), (40, -24)], 7), 20, None, 0)
    bevel(gd, 3.2, 4, 40)
    gd.data.materials.append(M['brass'])
    gd.data.transform(Matrix.Rotation(pi / 2, 4, 'Y'))
    b.append(smooth_by_angle(gd))
    for s in (1, -1):
        co_ = lathe([(3.4, -1.4), (11, -1.4), (12, -.6), (12, .6), (11, 1.4), (3.4, 1.4)], None, 40, 'Z', (0, 49, s * 10.6))
        boolean(co_, box(0, 49, s * 10.6, 6, 6, 8, None, 0))
        co_.data.materials.append(M['brass'])
        b.append(co_)
    # 剑柄：缠红绳
    b.append(loftsec([(Vector((0, y, 0)), Vector((0, 0, h)), w, 2.2) for y, h, w in [(40, 9.5, 12), (20, 9.5, 12), (-30, 10.4, 13), (-80, 9.6, 12), (-96, 9.8, 12.4)]], peach, 36))
    for i in range(30):
        y = 30 - i * 4.0
        t = i / 29
        r = 12.6 + math.sin(t * pi) * 1.0
        o = torus((0, 0, 0), r, 2.0, M['cord'], 'Y', 36, 8)
        xf(o, scale=(1, 1, .8))
        b.append(xf(o, (0, y, 0), (0.12, 0, .06)))
    # 剑首
    b.append(lathe([(0, -120), (8, -119), (13, -113), (14.4, -106), (12, -99), (14, -96), (12, -92), (0, -92)], M['brass'], 40))
    b.append(tube([(0, -119, 0), (2, -132, -4), (0, -146, -12), (1, -158, -26)], 1.2, M['cord'], 10, 6))
    b.append(sphere((1, -160, -30), 6, M['cord'], 24))
    for i in range(22):
        a = i * 2.4
        r = 1 + (i % 5) * .9
        dx, dy = math.cos(a) * r, math.sin(a) * r
        b.append(tube([(1 + dx * .4, -160 + dy * .4, -34), (1 + dx, -161 + dy, -60), (2 + dx * 1.5, -163 + dy * 1.6, -96 - (i % 4) * 4)], 1.0, M['cord'], 6, 4))
    names = list(P)
    o = join([tag_part(q, 0) for q in b], 'sword')
    o.data.transform(Matrix.Scale(.001, 4))
    print('[sword] tris', tris(o))
    if PV:
        preview('sword_top.jpg', target=(0, .2, 0), dist=1.5, az=70, el=50)
        preview('sword_hilt.jpg', target=(0, .06, 0), dist=.5, az=40, el=50)
        return
    uv_unwrap(o, 62, .0025)
    bake(o, 2048, name='sword', ao_dist=.03, emis=True, osize=2048)
    got = split_parts(o, names, {})
    root = empty('sword', (0, 0, 0))
    for q in got.values():
        q.parent = root
    for k, v in {'muzzle': (0, .62, 0), 'grip': (0, -.02, 0), 'sight': (0, 0, .03), 'front': (0, .5, .03), 'eject': (0, 0, 0)}.items():
        empty('mk_' + k, v, root)
    export([root], 'gun_sword.glb')


ALL = dict(mauser=mauser, thompson=thompson, shotgun=shotgun, hanyang=hanyang, gatling=gatling, sword=sword)
args = argv()
PV = '--preview' in args
for gid in [a for a in args if not a.startswith('--')] or list(ALL):
    reset()
    mats()
    ALL[gid]()
