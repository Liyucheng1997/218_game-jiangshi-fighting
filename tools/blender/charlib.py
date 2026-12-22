"""角色建模公共件：骨架与反摆姿、SDF 头 / 手、布料解算衣袍、头发、材质、蒙皮导出。

角色面朝 -Y（glTF 里 +Z），左手侧 +X，脚底 z=0，单位米。
衣服在"游戏里最常见的姿势"下解算（例如僵尸双臂平举），再把顶点反蒙皮回绑定姿态导出，
这样运行时摆回该姿势时，袖子的垂坠与褶皱和解算结果完全一致。
"""
from lib import *

TEX = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tex')
C3 = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))      # three(x,y,z) -> blender(x,-z,y)
C3i = C3.inverted()

PARENT = dict(hips=None, spine='hips', chest='spine', neck='chest', head='neck')
for _s in 'LR':
    PARENT.update({f'arm_{_s}': 'chest', f'fore_{_s}': f'arm_{_s}', f'hand_{_s}': f'fore_{_s}', f'thigh_{_s}': 'hips', f'shin_{_s}': f'thigh_{_s}', f'foot_{_s}': f'shin_{_s}'})
BONES = list(PARENT)
J0 = dict(hips=(0, .98, 0), spine=(0, 1.13, 0), chest=(0, 1.3, 0), neck=(0, 1.49, 0), head=(0, 1.575, .005),
          arm=(.185, 1.44, 0), fore=(.235, 1.17, 0), hand=(.27, .935, 0), thigh=(.095, .95, 0), shin=(.1, .53, 0), foot=(.1, .09, 0))


def ss(a, b, x):
    return sstep(a, b, x)


class Rig:
    def __init__(self, pose=None, s=1.0, **over):
        J = {k: Vector(over.get(k, v)) * s for k, v in J0.items()}
        self.s = s
        self.j3 = {}
        for b in BONES:
            k, _, sd = b.partition('_')
            v = J[k].copy()
            if sd == 'R':
                v.x = -v.x
            self.j3[b] = v
        self.pose = pose or {}
        W = {}
        for b in BONES:
            p = PARENT[b]
            loc = self.j3[b] - (self.j3[p] if p else Vector())
            M = Matrix.Translation(loc) @ Euler(self.pose.get(b, (0, 0, 0)), 'XYZ').to_matrix().to_4x4()
            W[b] = (W[p] @ M) if p else M
        self.M = {b: C3 @ (W[b] @ Matrix.Translation(-self.j3[b])) @ C3i for b in BONES}
        self.P = {b: C3 @ W[b].translation for b in BONES}           # 摆姿后的关节（Blender 坐标）
        self.B = {b: C3 @ self.j3[b] for b in BONES}                 # 绑定姿态关节

    def pt(self, bone, x, f, u):
        """绑定姿态坐标 (x, 前, 上) 跟随骨骼摆姿后的位置"""
        return self.M[bone] @ Vector((x, -f, u))

    def dir(self, bone, v3):
        return (self.M[bone].to_3x3() @ (C3.to_3x3() @ Vector(v3))).normalized()


# ------------------------------------------------------------------ 顶点工具
def coords(o):
    a = np.empty(len(o.data.vertices) * 3, np.float32)
    o.data.vertices.foreach_get('co', a)
    return a.reshape(-1, 3)


def set_coords(o, a):
    o.data.vertices.foreach_set('co', np.asarray(a, np.float32).ravel())
    o.data.update()


def attr_f(o, name, arr):
    at = o.data.attributes.get(name) or o.data.attributes.new(name, 'FLOAT', 'POINT')
    at.data.foreach_set('value', np.asarray(arr, np.float32))


def attr_v(o, name, arr):
    at = o.data.attributes.get(name) or o.data.attributes.new(name, 'FLOAT_VECTOR', 'POINT')
    at.data.foreach_set('vector', np.asarray(arr, np.float32).ravel())


def get_f(o, name):
    a = np.empty(len(o.data.vertices), np.float32)
    o.data.attributes[name].data.foreach_get('value', a)
    return a


def cut(o, fn):
    """删掉 fn(coords) 为真的顶点"""
    k = fn(coords(o))
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[v for v, q in zip(bm.verts, k) if q], context='VERTS')
    bm.to_mesh(o.data)
    bm.free()
    return o


def keep_largest(o, n=1):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    seen, groups = set(), []
    for v in bm.verts:
        if v in seen:
            continue
        st, g = [v], []
        seen.add(v)
        while st:
            q = st.pop()
            g.append(q)
            for e in q.link_edges:
                w = e.other_vert(q)
                if w not in seen:
                    seen.add(w)
                    st.append(w)
        groups.append(g)
    groups.sort(key=len, reverse=True)
    dead = [v for g in groups[n:] for v in g]
    if dead:
        bmesh.ops.delete(bm, geom=dead, context='VERTS')
    bm.to_mesh(o.data)
    bm.free()
    return o


def subsurf(o, lv=1):
    m = o.modifiers.new('ss', 'SUBSURF')
    m.levels = m.render_levels = lv
    return apply_mods(o)


# ------------------------------------------------------------------ 布料解算
def simulate(cloths, colliders, frames=36):
    """cloths = [(obj, dict(grow, pin=fn(co)->0..1, bend, mass, stiff))]"""
    sc = bpy.context.scene
    sc.frame_start, sc.frame_end = 1, frames + 2
    for c in colliders:
        m = c.modifiers.new('col', 'COLLISION')
        c.collision.thickness_outer = .003
        c.collision.cloth_friction = 12
    for o, k in cloths:
        g = o.vertex_groups.new(name='pin')
        w = np.clip(k['pin'](coords(o)), 0, 1)
        for lv in np.unique(np.round(w * 20) / 20):
            if lv > 0:
                g.add(np.nonzero(np.abs(np.round(w * 20) / 20 - lv) < 1e-4)[0].tolist(), float(lv), 'REPLACE')
        m = o.modifiers.new('cloth', 'CLOTH')
        s = m.settings
        s.quality = 7
        s.mass = k.get('mass', .25)
        s.air_damping = 2.0
        s.tension_stiffness = s.compression_stiffness = k.get('stiff', 18)
        s.shear_stiffness = 6
        s.bending_stiffness = k.get('bend', .6)
        s.tension_damping = s.compression_damping = 12
        s.bending_damping = .6
        s.vertex_group_mass = 'pin'
        s.pin_stiffness = 1.2
        s.shrink_min = -k.get('grow', .06)
        m.collision_settings.distance_min = .003
        m.collision_settings.collision_quality = 3
        m.collision_settings.use_self_collision = k.get('selfc', False)
        m.collision_settings.self_distance_min = .003
        m.point_cache.frame_start, m.point_cache.frame_end = 1, frames + 2
        if k.get('gravity') is not None:
            s.effector_weights.gravity = k['gravity']
    for f in range(1, frames + 1):
        sc.frame_set(f)
    for o, k in cloths:
        apply_mods(o)
        o.vertex_groups.clear()
    for c in colliders:
        c.modifiers.clear()
    sc.frame_set(1)


def rest(o):
    """记录解算前坐标，供纹样映射"""
    attr_v(o, 'rest', coords(o))
    return o


# ------------------------------------------------------------------ 头
def head(C, s=1.0, gaunt=1.0, mouth=.5, brow=1.0, nose=1.0, jaw=1.0, eye=1.0, age=1.0, fangs=1.0, h=.0014, cheek=1.0, ear=1.0, neck=True,
         squash=(1, 1, 1), extra=None, eye_r=.0122, sock=1.0, wrinkle=1.0, tongue=False, neck_r=.046, snarl=0.0):
    """返回 dict(skin, eyes, teeth, ...)；C 为头心（Blender 坐标），s 比例。局部坐标 (x, 前 f, 上 u)。"""
    C = Vector(C)
    sq = squash
    def p(x, f, u):
        return (C.x + x * s * sq[0], C.y - f * s * sq[1], C.z + u * s * sq[2])
    def r(a, b=None, c=None):
        if b is None:
            return a * s
        return (a * s * sq[0], b * s * sq[1], c * s * sq[2])
    v = Vol(p(-.13, .155, -.215), p(.13, -.135, .15), h * s)
    K = lambda q: q * s
    # 颅骨与面部大体
    v.ell(p(0, -.014, .030), r(.0745, .094, .086))
    v.ell(p(0, .028, -.022), r(.060, .064, .080), K(.03))
    v.ell(p(0, .052, -.062), r(.040, .040, .042), K(.03))
    for d in (1, -1):
        v.cap(p(d * .052, .000, -.050), p(d * .020, .066, -.098), K(.0165 * jaw), K(.0145 * jaw), K(.024))
        v.cap(p(d * .056, -.006, -.028), p(d * .053, -.001, -.056), K(.014), K(.0155), K(.022))
    v.ell(p(0, .074, -.101), r(.0195 * jaw, .0145, .0145), K(.020))
    if neck:
        v.cap(p(0, -.022, -.060), p(0, -.016, -.230), K(neck_r), K(neck_r * 1.06), K(.022))
        v.ell(p(0, .020, -.142), r(.010, .010, .013), K(.016))
        for d in (1, -1):
            v.cap(p(d * .046, -.020, -.068), p(d * .012, .024, -.205), K(.0085), K(.0070), K(.014))
    # 颧骨、眉弓
    for d in (1, -1):
        v.ell(p(d * .049, .051, -.021), r(.0185 * cheek, .0185, .0110 * cheek), K(.016), rot=(0, d * .30, 0))
        v.chain([p(d * .008, .083, .010), p(d * .030, .083, .0165 + .004 * snarl), p(d * .053, .058, .011)], [K(.0082 * brow), K(.0092 * brow), K(.0075 * brow)], K(.014))
    # 眼窝
    for d in (1, -1):
        v.ell(p(d * .0315, .094, -.0045), r(.0205 * sock, .0205, .0150 * sock), K(.014), '-')
    # 凹颊、太阳穴
    for d in (1, -1):
        v.ell(p(d * .0600, .046, -.056), r(.0150, .024, .026), K(.028), '-') if gaunt > .05 and gaunt >= 1 else (v.ell(p(d * (.0600 + .012 * (1 - gaunt)), .046, -.056), r(.0150, .024, .026), K(.028), '-') if gaunt > .05 else None)
        v.ell(p(d * .0840, .028, .020), r(.0135, .030, .030), K(.024), '-')
    # 鼻
    v.chain([p(0, .083, .010), p(0, .094, -.010), p(0, .1035 + .004 * (nose - 1), -.0275)], [K(.0066), K(.0074), K(.0092)], K(.013))
    v.ell(p(0, .1075 + .005 * (nose - 1), -.0310), r(.0100, .0090, .0085), K(.009))
    for d in (1, -1):
        v.ell(p(d * .0120, .0945, -.0345), r(.0078, .0100, .0072), K(.007))
        v.ell(p(d * .0068, .1020, -.0405), r(.0036, .0062, .0042), K(.0035), '-', rot=(.4, 0, d * .3))
    # 法令纹（年轻人几乎没有）
    fo = min(1.0, age * 1.8)
    for d in (1, -1):
        v.chain([p(d * .0185, .098 + .004 * (1 - fo), -.036), p(d * .0300, .088 + .004 * (1 - fo), -.054), p(d * .0330, .080 + .004 * (1 - fo), -.075)], [K(.0026 * fo), K(.0034 * fo), K(.0024 * fo)], K(.011), '-')
    # 嘴：先堆唇，再开口
    mo = mouth
    mu, ml = -.0610 + .003 * snarl, -.0680 - .017 * mo
    v.ell(p(0, .080, -.066 - .006 * mo), r(.0280, .0165, .0190 + .008 * mo), K(.018))
    up = [p(d * x, f, u) for d, x, f, u in ((-1, .0245, .080, -.066 - .004 * mo), (-1, .012, .0945, mu + .001), (1, 0, .0970, mu), (1, .012, .0945, mu + .001), (1, .0245, .080, -.066 - .004 * mo))]
    lo = [p(d * x, f, u) for d, x, f, u in ((-1, .0245, .080, -.066 - .004 * mo), (-1, .012, .0915, ml - .001), (1, 0, .0930, ml - .002), (1, .012, .0915, ml - .001), (1, .0245, .080, -.066 - .004 * mo))]
    v.chain(up, [K(.0030), K(.0044), K(.0040), K(.0044), K(.0030)], K(.006))
    v.chain(lo, [K(.0030), K(.0048), K(.0052), K(.0048), K(.0030)], K(.006))
    mc = (mu + ml) / 2
    v.ell(p(0, .088, mc), r(.0225, .0290, max(.0012, (mu - ml) / 2 - .0022)), K(.0035), '-')
    # 眼睑
    for d in (1, -1):
        ec = p(d * .0315, .0705, -.0040)
        v.ell(ec, K(eye_r + .0030), K(.006))
        v.ell(p(d * .0320, .0850, -.0044), r(.0140, .0170, .0052 * eye), K(.0022), '-', rot=(0, d * -.10, 0))
        v.ell(ec, K(eye_r + .0002), 0, '-')
        # 眼袋
        v.chain([p(d * .018, .084, -.0145), p(d * .031, .0845, -.0190), p(d * .044, .074, -.0150)], [K(.0022 * fo), K(.0034 * fo), K(.0020 * fo)], K(.007))
    if ear:
        for d in (1, -1):
            v.ell(p(d * .0765, -.006, -.008), r(.0072, .0180 * ear, .0310 * ear), K(.007), rot=(-.18, 0, d * .35))
            v.ell(p(d * .0835, -.001, -.006), r(.0060, .0105 * ear, .0205 * ear), K(.004), '-', rot=(-.18, 0, d * .35))
    if extra:
        extra(v, p, r, K)
    S = 1 / s
    def d(X, Y, Z):
        x, f, u = (X - C.x) * S / sq[0], (C.y - Y) * S / sq[1], (Z - C.z) * S / sq[2]
        w = fbm(x, f, u, 60, 4, 3) * .0011 + fbm(x, f, u, 210, 3, 9) * .00055
        # 额纹、眼角纹、唇纹
        fr = np.clip((u - .022) / .02, 0, 1) * np.clip((.085 - u) / .02, 0, 1) * np.clip((f - .02) / .04, 0, 1)
        w = w + fr * np.sin(u * 620 + fbm(x, f, u, 28, 2, 5) * 4.5 + np.abs(x) * 20) * .00075
        q = np.sqrt((np.abs(x) - .053) ** 2 + (u + .004) ** 2)
        an = np.arctan2(u + .004, np.abs(x) - .045)
        w = w + np.clip(1 - q / .02, 0, 1) * np.clip((f - .02) / .03, 0, 1) * np.sin(an * 13) * .0006
        m = np.exp(-((u + .066) / .022) ** 2) * np.clip((f - .06) / .02, 0, 1) * np.clip(1 - np.abs(x) / .03, 0, 1)
        w = w + m * np.sin(x * 1500 + fbm(x, f, u, 90, 2, 6) * 2) * .00042
        nk = np.clip((-.10 - u) / .02, 0, 1)
        w = w + nk * np.sin(u * 420 + fbm(x, f, u, 22, 2, 8) * 5) * .0009
        # 皱缩：低频脊状噪声
        rg = 1 - np.abs(fbm(x, f * .8, u * 1.3, 48, 3, 14)) * 2
        w = w + np.clip(rg, 0, 1) ** 3 * .0010 * gaunt
        return w * s * age * wrinkle
    v.disp(d, .006 * s)
    skin = v.mesh('headskin')
    keep_largest(skin)
    co = coords(skin)
    x, f, u = (co[:, 0] - C.x) * S / sq[0], (C.y - co[:, 1]) * S / sq[1], (co[:, 2] - C.z) * S / sq[2]
    eyed = np.min([np.sqrt((x - dd * .0315) ** 2 + ((f - .074) * .6) ** 2 + ((u + .004) * 1.15) ** 2) for dd in (1, -1)], axis=0)
    attr_f(skin, 'eyed', np.clip(1 - (eyed - .012) / .022, 0, 1))
    bt = (np.abs(x) - .0105) / .044
    bu = .0165 + .0060 * np.sin(np.clip(bt, 0, 1) * 2.5)
    bw = .0042 * (1 - .65 * np.clip(bt, 0, 1)) + .0010 * fbm(x, f, u, 260, 2, 4)
    attr_f(skin, 'browa', np.clip(1.6 - np.abs(u - bu) / bw * 1.2, 0, 1) * (bt > 0) * (bt < 1) * (f > .03))
    lip = np.exp(-((u - np.where(u > mc, mu + .0005, ml - .0025)) / .0052) ** 2) * (np.abs(x) < .0265) * np.clip((f - .076) / .012, 0, 1) * np.clip((.026 - np.abs(x)) / .006, 0, 1)
    attr_f(skin, 'lip', lip)
    attr_f(skin, 'inner', np.clip((.084 - f) / .006, 0, 1) * (np.abs(x) < .0225) * (np.abs(u - mc) < (mu - ml) / 2 + .001) * (f > .05))
    out = dict(skin=skin, eyes=[], teeth=[])
    for dd in (1, -1):
        out['eyes'].append(eyeball(p(dd * .0315, .0705, -.0040), K(eye_r), dd))
    if fangs is not None:
        tm = tooth_mat()
        def tooth(x, f, u, L, w, dirn, bend=.0):
            a = Vector(p(x, f, u))
            pts = [a, Vector(p(x, f + bend * .5, u + dirn * L * .5)), Vector(p(x * .97, f + bend * .3, u + dirn * L))]
            return tube(pts, 1, tm, 8, 4, r_fn=lambda t: K(w) * (1 - t ** 1.7 * .92), flat=.8)
        for i, xx in enumerate((-.0165, -.0125, -.0085, -.0035, .0035, .0085, .0125, .0165)):
            fz = .0885 - abs(xx) * .55
            big = abs(xx) in (.0125,)
            out['teeth'].append(tooth(xx, fz, mu + .001, (.0060 + (.0115 * fangs if big else 0)), .0027 if big else .0025, -1, .004 if big else .001))
            if mo > .25:
                b2 = abs(xx) == .0125
                out['teeth'].append(tooth(xx * .92, fz - .004, ml - .001, .0055 + (.0035 * fangs if b2 else 0), .0023, 1, .001))
    return out


def eyeball(c, r, d, iris=(.55, .50, .36), glow=0):
    o = sphere((0, 0, 0), r, None, 32, 'eye')
    xf(o, rot=(pi / 2, 0, 0))
    co = coords(o)
    a = np.arccos(np.clip(-co[:, 1] / r, -1, 1))
    attr_f(o, 'ang', a)
    xf(o, c)
    return o


# ------------------------------------------------------------------ 手（与第一人称同一套解剖，毫米）
MCP = {'i': (0, 90, 26), 'm': (3, 94, 6), 'r': (1, 89, -13), 'p': (-4, 80, -30)}
LEN = {'i': (44, 26, 21), 'm': (49, 30, 22), 'r': (45, 28, 21), 'p': (34, 21, 18)}
RAD = {'i': (9.6, 8.6, 7.7, 6.7), 'm': (9.8, 8.8, 7.9, 6.9), 'r': (9.4, 8.4, 7.5, 6.6), 'p': (8.4, 7.3, 6.6, 5.8)}


def hand(wrist, fwd, palm, right, s=1.0, curl=(22, 26, 16), spread=3, thin=1.0, claw=0.0, bony=0.0, h=1.6, thumb_open=1.0, fore=70):
    """wrist 位置；fwd 指向；palm 掌心朝向（Blender 坐标）。返回 (skin, [claws])"""
    v = Vol((-110, -95, -80), (50, 215, 80), h)
    v.chain([(-3, 6, 4), (-4, 44, 8), MCP['i']], [19 * thin, 17.5 * thin, 12.5 * thin], 0, flat=((1, 0, 0), .72))
    for k, a, b in (('m', (-2, 6, 2), (0, 46, 2)), ('r', (-3, 6, -2), (-1, 46, -9)), ('p', (-4, 6, -6), (-6, 42, -20))):
        v.chain([a, b, MCP[k]], [18 * thin, 17 * thin, 12 * thin], 14, flat=((1, 0, 0), .72))
    v.ell((-12, 30, -20), (11 * thin, 28, 12), 12)
    t = [Vector(q) for q in ((-13, 22, 20), (-26, 50, 33 + 5 * thumb_open), (-34, 80, 40 + 8 * thumb_open), (-42, 104, 40 + 9 * thumb_open))]
    v.cap((-8, 14, 12), t[0], 14 * thin, 14 * thin, 14)
    v.chain(t, [13.5 * thin, 10.5 * thin, 9.2 * thin, 6.6 * thin], 7)
    v.ell(t[2], 10.0 * (thin + bony * .1), 4)
    tips = [(t[3], (t[3] - t[2]).normalized(), 6.6 * thin)]
    from math import radians
    for n_, k in enumerate('imrp'):
        q = Vector(MCP[k])
        a = 0
        lz = math.sin(radians((1.5 - n_) * spread))
        pts, dirs = [q], []
        for L, c in zip(LEN[k], curl):
            a += radians(c * (1 + n_ * .10))
            d = Vector((-math.sin(a), math.cos(a), lz)).normalized()
            dirs.append(d)
            pts.append(pts[-1] + d * L)
        R = [w * thin for w in RAD[k]]
        for j in range(3):
            v.cap(pts[j], pts[j + 1], R[j] * (1 - bony * .16), R[j + 1] * (1 - bony * .16), 3 if j else 7)
        for j in (1, 2):
            v.ell(pts[j], R[j] * (1.06 + bony * .16), 3)
        v.ell(Vector(MCP[k]) + Vector((3, 0, 0)), (R[0] * 1.0, 11, R[0] * .92), 5)
        v.cap((11, 28, 4 + MCP[k][2] * .3), Vector(MCP[k]) + Vector((6.5, -4, 0)), 1.8 + bony * 1.6, 2.6 + bony * 1.2, 6)
        tips.append((pts[3], dirs[2], R[3]))
    v.chain([(-3, 10, 0), (-3, -14, 0), (-3, -fore, 0)], [18 * thin, 16 * thin, 19 * thin], 12, flat=((1, 0, 0), .8))
    v.disp(lambda X, Y, Z: fbm(X, Y, Z, .10, 3, 3) * (.3 + bony * .5) + fbm(X, Y, Z, .32, 2, 5) * .22, 4)
    sk = v.mesh('handskin')
    keep_largest(sk)
    claws = []
    if claw:
        for tip, d, r in tips:
            out = (Vector((1, 0, 0)) - d * d.x).normalized()
            L = claw
            pts = [tip - d * r * .9 + out * r * .25, tip + d * L * .35 + out * r * .42, tip + d * L * .75 + out * r * .1, tip + d * L - out * L * .16]
            claws.append(tube(pts, 1, None, 8, 4, r_fn=lambda q, r=r: r * .74 * (1 - q ** 1.4 * .95) + .15, flat=.55, up=out))
    fwd, palm = Vector(fwd).normalized(), Vector(palm)
    palm = (palm - fwd * palm.dot(fwd)).normalized()
    # 右手局部：掌心 -X、指向 +Y、拇指 +Z
    z = (-palm).cross(fwd)
    R = Matrix(((-palm).to_tuple(), fwd.to_tuple(), z.to_tuple())).transposed().to_4x4()
    M = Matrix.Translation(Vector(wrist)) @ R @ Matrix.Scale(.001 * s, 4)
    if not right:
        # 镜像：左手拇指在另一侧
        R = Matrix(((-palm).to_tuple(), fwd.to_tuple(), (-z).to_tuple())).transposed().to_4x4()
        M = Matrix.Translation(Vector(wrist)) @ R @ Matrix.Scale(.001 * s, 4)
    for o in [sk] + claws:
        o.data.transform(M)
        if M.determinant() < 0:
            o.data.flip_normals()
    return sk, claws


# ------------------------------------------------------------------ 材质
def tooth_mat():
    m = bpy.data.materials.get('tooth')
    if m:
        return m
    n = N('tooth')
    c = n.mix(n.ramp(n.noise(240, 4), (.35, 0.0), (.65, 1.0)), (.30, .19, .075), (.62, .52, .33))
    c = n.mix(n.ao(.006, .2, .9), (.10, .035, .015), c)
    return n.done(c, .30, 0.0)


def claw_mat(col=(.055, .045, .035), tip=(.012, .010, .009)):
    n = N('claw')
    c = n.mix(n.ramp(n.noise(180, 4), (.3, 0.0), (.7, 1.0)), tip, col)
    return n.done(c, .34, 0.0, n.bump(n.noise(500, 3, co=n.mapped((1, .2, 1))), .3, .0005))


def eye_mat(iris=(.50, .46, .34), pupil=.17, sclera=(.42, .37, .27), glow=0.0, gcol=(1, .3, .05), name='eyem', iris_r=.50):
    n = N(name)
    a = n.attr('ang', 'Fac')
    v = n.ramp(n.noise(600, 5, .7), (.45, 0.0), (.62, 1.0))
    sc = n.mix(n.math('MULTIPLY', v, .6), sclera, (.30, .05, .03))
    c = n.mix(n.ramp(a, (iris_r, 1.0), (iris_r + .06, 0.0)), sc, iris)
    c = n.mix(n.ramp(a, (iris_r - .07, 0.0), (iris_r - .01, 1.0), (iris_r + .05, 0.0)), c, tuple(q * .22 for q in iris))
    c = n.mix(n.ramp(a, (pupil, 1.0), (pupil + .04, 0.0)), c, (.004, .004, .004))
    e = None
    if glow:
        e = n.mix(n.ramp(a, (iris_r, 1.0), (iris_r + .30, .06)), 0.0, gcol)
    return n.done(c, .10, 0.0, emis=e, estr=glow)


def corpse_skin(name='corpse', base=(.34, .33, .27), dark=(.13, .11, .10), red=(.16, .045, .035), vein=(.055, .045, .075), eye=(.045, .028, .032), lip=(.085, .030, .032),
                mold=None, crack=None, crack_w=.045, crack_e=2.4, wet=.0, vein_k=.6, tint_noise=1.0, live=False, emis=None, estr=0.0):
    n = N(name)
    big = n.noise(13, 6, .62)
    mid = n.noise(60, 6, .66)
    fine = n.noise(420, 4, .7)
    c = n.mix(n.ramp(big, (.34, 0.0), (.62, 1.0)), tuple((a + b) / 2 for a, b in zip(base, dark)), base)
    c = n.mix(n.math('MULTIPLY', n.ramp(mid, (.50, 0.0), (.70, 1.0)), .75 * tint_noise), c, dark)
    c = n.mix(n.math('MULTIPLY', n.ramp(n.noise(22, 5, .6, co=n.mapped(loc=(3, 1, 2))), (.54, 0.0), (.68, 1.0)), .6 * tint_noise), c, red)
    ve = n.voro(26, 'DISTANCE_TO_EDGE', co=n.mix(.13, n.co, n.new('ShaderNodeTexNoise').outputs[1]))
    vm = n.math('MULTIPLY', n.ramp(ve, (0.0, 1.0), (.055, 0.0)), n.ramp(n.noise(9, 3), (.44, 0.0), (.60, 1.0)))
    c = n.mix(n.math('MULTIPLY', vm, vein_k), c, vein)
    c = n.mix(n.math('MULTIPLY', n.attr('eyed', 'Fac'), .85), c, eye)
    c = n.mix(n.math('MULTIPLY', n.attr('lip', 'Fac'), .85), c, lip)
    c = n.mix(n.attr('inner', 'Fac'), c, (.050, .008, .008))
    ao = n.ao(.012, .12, .85)
    c = n.mix(ao, tuple(v * .22 for v in dark), c)
    c = n.mix(n.math('MULTIPLY', n.ramp(fine, (.36, 1.0), (.50, 0.0)), .45), c, tuple(v * .45 for v in base))
    r = n.math('SUBTRACT', n.math('ADD', .62 - wet, n.math('MULTIPLY', n.math('SUBTRACT', mid, .5), .5)), n.math('MULTIPLY', n.attr('lip', 'Fac'), .2), clamp=True)
    b = n.bump(fine, .28, .0006)
    b = n.bump(mid, .30, .0016, prev=b)
    b = n.bump(vm, .35, .0012, prev=b)
    if mold:
        mm = n.math('MULTIPLY', n.ramp(n.noise(30, 7, .75), (.46, 0.0), (.60, 1.0)), .85)
        c = n.mix(mm, c, mold)
        b = n.bump(n.math('MULTIPLY', mm, n.noise(900, 3, .8)), .6, .0020, prev=b)
        r = n.math('ADD', r, n.math('MULTIPLY', mm, .3), clamp=True)
    e = None
    if crack:
        ck = n.voro(34, 'DISTANCE_TO_EDGE', co=n.mix(.10, n.co, n.new('ShaderNodeTexNoise').outputs[1]))
        cm = n.math('MULTIPLY', n.ramp(ck, (.004, 1.0), (crack_w, 0.0)), n.ramp(n.noise(7, 5), (.45, 0.0), (.60, 1.0)))
        c = n.mix(n.ramp(ck, (.0, .9), (.11, 0.0)), c, (.018, .010, .008))
        b = n.bump(cm, -.9, .0030, prev=b)
        e = n.mix(cm, 0.0, crack)
        estr = estr or crack_e
    elif emis:
        e = emis
    return n.done(c, r, 0.0, b, emis=e, estr=estr)


def tex(name):
    p = os.path.join(TEX, name)
    return bpy.data.images.get(name) or bpy.data.images.load(p)


def silk(name, base, dark, damask=.0, dam_col=None, dam_scale=.16, badge=None, hem=None, seam=False, trim=None, rough=.62, sheen_dirt=1.0, thread=2600, hem_dirt=(.05, .034, .020), blood=0.0,
         stripes=None, metal_dam=0.0, extra=None, moth=0.0):
    """织物：rest 属性提供未解算坐标用来映射暗花 / 补子 / 海水江崖。
    badge = (图, 中心高, 半边长)；hem = (图, 底边 z, 高, 一圈重复数)；trim = [(z0, z1, 颜色)] 水平镶边。"""
    n = N(name)
    rs = n.attr('rest', 'Vector')
    x, y, z = n.xyz(rs)
    ang = n.math('ARCTAN2', x, n.math('MULTIPLY', y, -1.0))
    big = n.noise(7, 6, .64)
    mid = n.noise(46, 5, .66)
    c = n.mix(n.ramp(big, (.32, 0.0), (.66, 1.0)), dark, base)
    r = n.math('ADD', rough, n.math('MULTIPLY', n.math('SUBTRACT', mid, .5), .35), clamp=True)
    met = 0.0
    # 经纬线
    def tw(ax, rot):
        return n.wave(thread, .25, 1, 1, dirn=ax, co=n.mapped(rot=rot))
    w = n.math('MULTIPLY', tw('X', (.2, .3, .78)), tw('Z', (.2, .1, .3)))
    bh = w
    def cyl(rep, z0, hh):
        cm = n.new('ShaderNodeCombineXYZ')
        n.put(cm.inputs[0], n.math('MULTIPLY', ang, rep / (2 * pi)))
        n.put(cm.inputs[1], n.math('DIVIDE', n.math('SUBTRACT', z, z0), hh))
        return cm.outputs[0]
    if damask:
        dm = n.image(tex('damask.png'), cyl(round(1.15 / dam_scale), 0, dam_scale))[0]
        c = n.mix(n.math('MULTIPLY', dm, damask), c, dam_col or tuple(min(1, v * 2.0 + .01) for v in base))
        r = n.math('SUBTRACT', r, n.math('MULTIPLY', dm, .22), clamp=True)
        bh = n.math('ADD', w, n.math('MULTIPLY', dm, 1.4))
        if metal_dam:
            met = n.math('MULTIPLY', dm, metal_dam)
    if hem:
        im, z0, hh, rep = hem
        nd = n.new('ShaderNodeTexImage', image=tex(im), extension='REPEAT')
        n.put(nd.inputs[0], cyl(rep, z0, hh))
        k = n.math('MULTIPLY', nd.outputs[1], n.math('MULTIPLY', n.math('LESS_THAN', z, z0 + hh), n.math('GREATER_THAN', z, z0 - .02)))
        c = n.mix(k, c, nd.outputs[0])
        bh = n.math('ADD', bh, n.math('MULTIPLY', k, .8))
        # 上缘金线
        gl = n.math('LESS_THAN', n.math('ABSOLUTE', n.math('SUBTRACT', z, z0 + hh)), .0035)
        c = n.mix(gl, c, (.46, .29, .085))
    if trim:
        for z0, z1, col in trim:
            k = n.math('MULTIPLY', n.math('GREATER_THAN', z, z0), n.math('LESS_THAN', z, z1))
            c = n.mix(k, c, col)
    if seam:
        q = n.math('MULTIPLY', n.math('LESS_THAN', n.math('ABSOLUTE', x), .0022), n.math('LESS_THAN', y, 0))
        c = n.mix(q, c, tuple(v * .2 for v in dark))
        bh = n.math('SUBTRACT', bh, n.math('MULTIPLY', q, 6))
    if badge:
        im, zc, hs = badge
        cm = n.new('ShaderNodeCombineXYZ')
        n.put(cm.inputs[0], n.math('ADD', n.math('DIVIDE', n.math('MULTIPLY', x, n.math('SUBTRACT', 1.0, n.math('MULTIPLY', n.math('GREATER_THAN', y, 0), 2.0))), 2 * hs), .5))
        n.put(cm.inputs[1], n.math('ADD', n.math('DIVIDE', n.math('SUBTRACT', z, zc), 2 * hs), .5))
        nd = n.new('ShaderNodeTexImage', image=tex(im), extension='CLIP')
        n.put(nd.inputs[0], cm.outputs[0])
        k = n.math('MULTIPLY', n.math('LESS_THAN', n.math('ABSOLUTE', x), hs), n.math('LESS_THAN', n.math('ABSOLUTE', n.math('SUBTRACT', z, zc)), hs))
        c = n.mix(k, c, nd.outputs[0])
        r = n.mix(k, r, .5)
        bh = n.math('ADD', bh, n.math('MULTIPLY', k, n.math('ADD', 1.2, nd.outputs[0])))
    if extra:
        c, r, bh, met = extra(n, x, y, z, ang, c, r, bh, met)
    # 旧化：褪色、霉斑、下摆泥、血
    fade = n.math('MULTIPLY', n.ramp(mid, (.50, 0.0), (.75, 1.0)), .32 * sheen_dirt)
    c = n.mix(fade, c, n.mix(.30, c, (.42, .38, .32)))
    st = n.math('MULTIPLY', n.ramp(n.noise(11, 7, .72, co=n.mapped(loc=(4, 2, 9))), (.54, 0.0), (.70, 1.0)), .75 * sheen_dirt)
    c = n.mix(st, c, tuple(v * .5 + d * .5 for v, d in zip(dark, hem_dirt)))
    if hem_dirt and sheen_dirt:
        g = n.math('ADD', n.ramp(z, (.10, 1.0), (.52, 0.0)), n.math('MULTIPLY', n.math('SUBTRACT', mid, .5), .8), clamp=True)
        c = n.mix(n.math('MULTIPLY', g, .8 * sheen_dirt), c, hem_dirt)
        r = n.math('ADD', r, n.math('MULTIPLY', g, .2), clamp=True)
    if blood:
        bl = n.math('MULTIPLY', n.ramp(n.noise(9, 6, .7, co=n.mapped(loc=(8, 5, 1))), (.60, 0.0), (.66, 1.0)), blood)
        c = n.mix(bl, c, (.060, .005, .004))
        r = n.math('SUBTRACT', r, n.math('MULTIPLY', bl, .25), clamp=True)
    c = n.mix(n.ao(.035, .10, .85), tuple(v * .25 for v in dark), c)
    e = n.math('MULTIPLY', n.edge(.004, .03, .35), .5)
    c = n.mix(e, c, tuple(min(1, v * 1.8 + .03) for v in base))
    b = n.bump(bh, .30, .0006)
    b = n.bump(mid, .18, .0025, prev=b)
    return n.done(c, r, met, b)


def hair_mat(name='hair', col=(.012, .010, .010), hi=(.050, .044, .042), scale=(1, 1, .04), rough=.46):
    n = N(name)
    s = n.noise(900, 3, .6, co=n.mapped(scale))
    c = n.mix(n.ramp(s, (.35, 0.0), (.65, 1.0)), col, hi)
    c = n.mix(n.ao(.02, .1, .8), tuple(v * .3 for v in col), c)
    return n.done(c, rough, 0.0, n.bump(s, .6, .0010))


def plain(name, col, rough=.5, metal=0.0, dirt=True, nscale=70, bump=.2, dark=None, edge=0.0, emis=None, estr=0.0):
    n = N(name)
    k = n.noise(nscale, 5, .65)
    c = n.mix(n.ramp(k, (.32, 0.0), (.68, 1.0)), dark or tuple(v * .5 for v in col), col)
    if edge:
        c = n.mix(n.math('MULTIPLY', n.edge(.0025, .02, .25), edge), c, tuple(min(1, v * 2.2 + .05) for v in col))
    if dirt:
        c = n.mix(n.ao(.015, .15, .9), tuple(v * .16 for v in col), c)
    r = n.math('ADD', rough, n.math('MULTIPLY', n.math('SUBTRACT', k, .5), .35), clamp=True)
    return n.done(c, r, metal, n.bump(k, bump, .001), emis=emis, estr=estr)


# ------------------------------------------------------------------ 头发、飘带
def strands(roots, mat, seed=1, w=(.004, .008), seg=8, flat=.35, taper=.9):
    """roots=[ [p0,p1,p2,...] ] 每条发束一根扁管"""
    rnd = np.random.default_rng(seed)
    out = []
    for pts in roots:
        ww = rnd.uniform(*w)
        out.append(tube(pts, 1, mat, 6, 3, r_fn=lambda t, ww=ww: ww * (1 - t ** 2.2 * taper) * min(1, .35 + t * 6), flat=flat))
    return join(out, 'strands')


def strips(roots, mat, seed=1, w=(.004, .008), n=2):
    """发片：每束一条渐细的薄带，面片极省，适合皮毛与长发"""
    rnd = np.random.default_rng(seed)
    vs, fs = [], []
    for pts in roots:
        P = catmull(pts, n)
        m = len(P)
        ww = rnd.uniform(*w)
        T0 = (P[-1] - P[0]).normalized()
        sd = T0.cross(Vector(rnd.normal(size=3))).normalized()
        b = len(vs)
        for i, p in enumerate(P):
            t = i / (m - 1)
            T = (P[min(m - 1, i + 1)] - P[max(0, i - 1)]).normalized()
            sd = (sd - T * sd.dot(T)).normalized()
            k = ww * (1 - t ** 1.8 * .93) * min(1, .5 + t * 4) / 2
            vs += [p + sd * k, p - sd * k]
        for i in range(m - 1):
            q = b + i * 2
            fs.append((q, q + 1, q + 3, q + 2))
    return mesh_obj('strips', vs, fs, mat)


def braid(pts, r, mat, turns=10):
    P = catmull(pts, 14)
    n = len(P)
    objs = []
    for k in range(3):
        q = []
        for i, p in enumerate(P):
            t = i / (n - 1)
            a = t * turns * 2 * pi + k * 2 * pi / 3
            T = (P[min(n - 1, i + 1)] - P[max(0, i - 1)]).normalized()
            N_ = T.cross(Vector((1, 0, 0))).normalized()
            B_ = T.cross(N_)
            rr = r * (1 - t * .45)
            q.append(p + N_ * math.cos(a) * rr * .62 + B_ * math.sin(2 * a) * rr * .42)
        objs.append(tube(q, 1, mat, 10, 0, r_fn=lambda t: r * .68 * (1 - t * .45)))
    return join(objs, 'braid')


# ------------------------------------------------------------------ 蒙皮
def _w(d):
    return d


def torso_w(rig, co, W, m=None):
    s = rig.s
    z = co[:, 2] / s
    a = ss(1.02, 1.12, z)
    b = ss(1.18, 1.32, z)
    c = ss(1.45, 1.52, z)
    e = ss(1.54, 1.60, z)
    m = 1.0 if m is None else m
    W['hips'] += (1 - a) * m
    W['spine'] += a * (1 - b) * m
    W['chest'] += b * (1 - c) * m
    W['neck'] += c * (1 - e) * m
    W['head'] += e * m


def seg_d(co, a, b):
    a, b = np.array(a), np.array(b)
    ba = b - a
    t = ((co - a) @ ba) / (ba @ ba)
    q = co - a - np.outer(np.clip(t, 0, 1), ba)
    return np.linalg.norm(q, axis=1), t


def arm_w(rig, co, S, W, m):
    P = rig.P
    a, f, h = (np.array(P[k + '_' + S]) for k in ('arm', 'fore', 'hand'))
    _, t1 = seg_d(co, a, f)
    L1 = np.linalg.norm(f - a)
    d2 = (h - a) / np.linalg.norm(h - a)
    te = ((co - f) @ d2)
    tw = ((co - h) @ ((h - f) / np.linalg.norm(h - f)))
    e = ss(-.045, .045, te)
    k = ss(-.03, .02, tw)
    W['arm_' + S] += m * (1 - e)
    W['fore_' + S] += m * e * (1 - k)
    W['hand_' + S] += m * e * k
    return t1 * L1


def armmask(rig, co, S, lo=-.02, hi=.075, tight=-.55):
    """衣服上某点属于手臂的程度"""
    P = rig.P
    s = rig.s
    a, f, h = (np.array(P[k + '_' + S]) for k in ('arm', 'fore', 'hand'))
    d1, t1 = seg_d(co, a, f)
    d2, _ = seg_d(co, f, h)
    da = np.minimum(d1, d2) / (.075 * s)
    z = co[:, 2]
    dt = np.sqrt((co[:, 0] / (.165 * s)) ** 2 + (co[:, 1] / (.115 * s)) ** 2)
    L = np.linalg.norm(f - a)
    sd = 1 if S == 'L' else -1
    m = ss(tight, .55, dt - da * .75) * ss(lo * s, hi * s, t1 * L + .012) * (co[:, 0] * sd > .04 * s)
    return np.where((z < .55 * s) & (np.array(h)[2] > .8 * s), 0, m)


def skirt_w(rig, co, W, m, follow=.5, top=.95, shin=.5, split=.07):
    s = rig.s
    z = co[:, 2] / s
    f = follow * ss(top, top - .45, z)
    k = ss(-split, split, co[:, 0] / s)
    q = ss(.60, .40, z) * shin
    W['hips'] += m * (1 - f)
    for S, kk in (('L', k), ('R', 1 - k)):
        W['thigh_' + S] += m * f * kk * (1 - q)
        W['shin_' + S] += m * f * kk * q


def leg_w(rig, co, W):
    z = co[:, 2] / rig.s
    a = ss(1.0, .90, z)
    b = ss(.58, .48, z)
    c = ss(.12, .07, z)
    W['hips'] += 1 - a
    for S, k in (('L', co[:, 0] > 0), ('R', co[:, 0] <= 0)):
        W['thigh_' + S] += a * (1 - b) * k
        W['shin_' + S] += a * b * (1 - c) * k
        W['foot_' + S] += a * b * c * k


def newW(o):
    n = len(o.data.vertices)
    return {b: np.zeros(n, np.float32) for b in BONES}


def set_weights(o, W):
    A = np.stack([W[b] for b in BONES], 1)
    A = np.maximum(A, 0)
    # 只留四个最大权重
    idx = np.argsort(-A, 1)[:, 4:]
    np.put_along_axis(A, idx, 0, 1)
    A /= np.maximum(A.sum(1, keepdims=True), 1e-6)
    o['_W'] = 1
    for i, b in enumerate(BONES):
        attr_f(o, 'w_' + b, A[:, i])
    return o


def weight(o, rig, kind, S=None, bone=None, flex=0.0, **k):
    """给部件写权重。kind: head / bone / torso / robe / hand / leg / sleeve / fn"""
    co = coords(o)
    W = newW(o)
    if kind == 'bone':
        W[bone] += 1
    elif kind == 'torso':
        torso_w(rig, co, W)
    elif kind == 'robe':
        mL, mR = armmask(rig, co, 'L'), armmask(rig, co, 'R')
        body = np.clip(1 - mL - mR, 0, 1)
        z = co[:, 2] / rig.s
        dn = ss(1.02, .93, z)
        torso_w(rig, np.column_stack([co[:, 0], co[:, 1], np.minimum(co[:, 2], 1.47 * rig.s)]), W, body * (1 - dn))
        skirt_w(rig, co, W, body * dn, **k)
        arm_w(rig, co, 'L', W, mL)
        arm_w(rig, co, 'R', W, mR)
    elif kind == 'sleeve':
        t = arm_w(rig, co, S, W, np.ones(len(co), np.float32))
    elif kind == 'hand':
        arm_w(rig, co, S, W, np.ones(len(co), np.float32))
    elif kind == 'leg':
        leg_w(rig, co, W)
    elif kind == 'headneck':
        z = co[:, 2] / rig.s
        a = ss(1.45, 1.51, z)
        b = ss(1.525, 1.585, z)
        W['chest'] += 1 - a
        W['neck'] += a * (1 - b)
        W['head'] += a * b
    elif kind == 'fn':
        k['fn'](co, W)
    set_weights(o, W)
    fl = flex(co) if callable(flex) else np.full(len(co), flex, np.float32)
    attr_f(o, '_flex', np.clip(fl, 0, 2))
    return o


def unpose(o, rig):
    """反蒙皮：把摆姿下的顶点还原到绑定姿态"""
    co = coords(o)
    A = np.stack([get_f(o, 'w_' + b) for b in BONES], 1)
    Ms = np.array([np.array(rig.M[b]) for b in BONES], np.float64)
    M = np.einsum('vb,bij->vij', A, Ms)
    Mi = np.linalg.inv(M)
    h = np.column_stack([co, np.ones(len(co))])
    set_coords(o, np.einsum('vij,vj->vi', Mi, h)[:, :3])


def armature(rig, name):
    ad = bpy.data.armatures.new(name + '_rig')
    ao = link(bpy.data.objects.new(name + '_rig', ad))
    activate(ao)
    bpy.ops.object.mode_set(mode='EDIT')
    for b in BONES:
        e = ad.edit_bones.new(b)
        e.head = rig.B[b]
        e.tail = Vector(rig.B[b]) + Vector((0, 0, .05))
    for b, p in PARENT.items():
        if p:
            ad.edit_bones[b].parent = ad.edit_bones[p]
    bpy.ops.object.mode_set(mode='OBJECT')
    return ao


class Char:
    """收集部件：add(high, tris, 权重参数...)，finish() 完成减面、展 UV、烘焙、反摆姿、导出"""

    def __init__(self, name, rig):
        self.name, self.rig, self.parts = name, rig, []

    def add(self, o, mat, t, kind, solid=0, **k):
        if mat:
            o.data.materials.clear()
            o.data.materials.append(mat)
        self.parts.append((o, t, kind, k))
        return o

    def shots(self, views):
        for k, v in views.items():
            preview(f'{self.name}_{k}.jpg', **v)

    def finish(self, size=2048, lod=.24, emis=False, cage=.006, osize=1024, nsize=None, scale=1.0):
        rig = self.rig
        lows, highs = [], []
        for o, t, kind, k in self.parts:
            l = dup(o, o.name + '_low')
            highs.append(o)
            keep = {'_flex'}
            for a in [a.name for a in l.data.attributes if a.name in ('rest', 'eyed', 'lip', 'inner', 'ang', 'browa') or a.name.startswith('w_')]:
                l.data.attributes.remove(l.data.attributes[a])
            for u in list(l.data.uv_layers):
                l.data.uv_layers.remove(u)
            if tris(l) > t:
                decimate(l, t)
            weight(l, rig, kind, **k)
            lows.append(l)
        low = join(lows, self.name)
        low.data.materials.clear()
        low.data.validate()
        uv_unwrap(low, 58, .0028)
        bake(low, size, high=highs, cage=cage, name=self.name, ao_dist=.12, emis=emis, osize=osize, nsize=nsize)
        for o in highs:
            bpy.data.objects.remove(o)
        unpose(low, rig)
        ao = armature(rig, self.name)
        objs = [low]
        if lod:
            l1 = dup(low, self.name + '_lod')
            m = l1.modifiers.new('d', 'DECIMATE')
            m.ratio = lod
            apply_mods(l1)
            objs.append(l1)
        for o in objs:
            A = np.stack([get_f(o, 'w_' + b) for b in BONES], 1)
            A = np.maximum(A, 0)
            idx = np.argsort(-A, 1)[:, 4:]
            np.put_along_axis(A, idx, 0, 1)
            A /= np.maximum(A.sum(1, keepdims=True), 1e-6)
            for i, b in enumerate(BONES):
                g = o.vertex_groups.new(name=b)
                q = A[:, i]
                nz = np.nonzero(q > .003)[0]
                lv = np.round(q[nz] * 100).astype(int)
                for v in np.unique(lv):
                    if v:
                        g.add(nz[lv == v].tolist(), v / 100, 'REPLACE')
                o.data.attributes.remove(o.data.attributes['w_' + b])
            for a in [a.name for a in o.data.attributes if a.name in ('part', 'pin', 'sharp_edge_', 'material_index_')]:
                o.data.attributes.remove(o.data.attributes[a])
            o.data.shade_smooth()
            o.parent = ao
            m = o.modifiers.new('arm', 'ARMATURE')
            m.object = ao
        print(f'[char] {self.name} tris={tris(low)} lod={tris(objs[-1])}', flush=True)
        export([ao], f'char_{self.name}.glb', attrs=True)
