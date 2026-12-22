"""义庄关卡：整座建筑群 + 器物 + 古树坟地，合并为一个 level.glb。
· UV0：世界尺度平铺（材质名对应 public/textures/ 里的无缝贴图）
· UV1：光照贴图；灯笼、烛火的直接光 + 全局光照由 Cycles 烘进 level_light.webp，天光遮蔽烘进 level_ao.webp
· 碰撞盒、灯位、出生点写进 level.json
坐标：X 东、Y 北、Z 上（three：x, z=-Y, y=Z）。
用法：blender -b -P tools/blender/level.py -- [--preview] [--nobake]
"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from charlib import *

R = np.random.default_rng(20)
TILE = dict(paving=4.8, dirt=4.0, brick=2.4, plaster=3.0, wood=2.0, darkwood=2.0, lacquer=2.0, stone=1.6, tile=1.0, bark=.9, cloth=1.0)
NOLM = {'tile', 'bark', 'leaf'}          # 不进光照贴图（面积大、暖光照不到）
boxes, lights, spawns = [], [], []


def rotm(r):
    return np.array(Euler(r).to_matrix())


class Acc:
    """按材质累积几何，最后一次性建网格（比上万个 bpy 物体快几个数量级）"""

    def __init__(self):
        self.d = {}

    def add(self, mat, v, faces, uv=None, tile=None, grain=None, smooth=False):
        """faces: list[tuple]；uv: 每个角一个 (u,v)，缺省按盒投影。grain: 顺纹方向向量"""
        v = np.asarray(v, float)
        if uv is None:
            t = tile or TILE.get(mat, 1.0)
            uv = []
            off = R.random(2)
            for f in faces:
                p = v[list(f)]
                n = np.cross(p[1] - p[0], p[2] - p[0])
                l = np.linalg.norm(n)
                n = n / l if l > 1e-12 else np.array([0, 0, 1.0])
                if grain is not None:
                    g = np.asarray(grain, float)
                    g = g - n * (g @ n)
                    if np.linalg.norm(g) < .3:
                        g = np.array([0, 0, 1.0]) if abs(n[2]) < .7 else np.array([0, 1.0, 0])
                        g = g - n * (g @ n)
                else:
                    g = np.array([0, 0, 1.0]) if abs(n[2]) < .7 else np.array([0, 1.0, 0])
                    g = g - n * (g @ n)
                g /= np.linalg.norm(g) + 1e-9
                s = np.cross(g, n)
                o = off if grain is not None else (0, 0)
                uv += [((q @ s) / t + o[0], (q @ g) / t + o[1]) for q in p]
        D = self.d.setdefault(mat, dict(v=[], f=[], uv=[], n=0, s=[]))
        b = D['n']
        D['v'].append(v)
        D['f'] += [tuple(i + b for i in f) for f in faces]
        D['uv'] += uv
        D['s'] += [smooth] * len(faces)
        D['n'] += len(v)

    def build(self):
        out = []
        for m, D in self.d.items():
            me = bpy.data.meshes.new('lv_' + m)
            me.from_pydata(np.concatenate(D['v']).tolist(), [], D['f'])
            uv = me.uv_layers.new(name='UVMap')
            uv.data.foreach_set('uv', np.asarray(D['uv'], np.float32).ravel())
            me.polygons.foreach_set('use_smooth', np.array(D['s'], bool))
            me.update()
            o = link(bpy.data.objects.new('lv_' + m, me))
            me.materials.append(bpy.data.materials.get(m) or bpy.data.materials.new(m))
            out.append(o)
        return out


A = Acc()


# ------------------------------------------------------------------ 基本件
def cbox(mat, c, s, ch=.012, rot=None, grain='auto', tile=None):
    """倒角长方体"""
    s = np.array(s, float) / 2
    ch = min(ch, s.min() * .45)
    v, idx = [], {}
    for sx in (-1, 1):
        for sy in (-1, 1):
            for sz in (-1, 1):
                for a in range(3):
                    q = np.array([sx, sy, sz], float) * (s - ch)
                    q[a] = (sx, sy, sz)[a] * s[a]
                    idx[(sx, sy, sz, a)] = len(v)
                    v.append(q)
    F = []
    for a in range(3):
        b, c_ = (a + 1) % 3, (a + 2) % 3
        for sg in (-1, 1):
            def k(p, q):
                t = [0, 0, 0]
                t[a], t[b], t[c_] = sg, p, q
                return idx[(*t, a)]
            f = (k(-1, -1), k(1, -1), k(1, 1), k(-1, 1))
            F.append(f if sg > 0 else f[::-1])
    for a in range(3):
        b, c_ = (a + 1) % 3, (a + 2) % 3
        for p in (-1, 1):
            for q in (-1, 1):
                def k(sa, ax):
                    t = [0, 0, 0]
                    t[a], t[b], t[c_] = sa, p, q
                    return idx[(*t, ax)]
                f = (k(-1, b), k(1, b), k(1, c_), k(-1, c_))
                F.append(f if p * q < 0 else f[::-1])
    for sx in (-1, 1):
        for sy in (-1, 1):
            for sz in (-1, 1):
                f = tuple(idx[(sx, sy, sz, a)] for a in range(3))
                F.append(f if sx * sy * sz > 0 else f[::-1])
    v = np.array(v)
    M = rotm(rot) if rot is not None else np.eye(3)
    g = None
    if grain == 'auto':
        if mat in ('wood', 'darkwood', 'lacquer'):
            g = M @ np.eye(3)[int(np.argmax(s))]
    elif grain is not None:
        g = M @ np.array(grain, float)
    A.add(mat, v @ M.T + np.array(c), F, None, tile, g)


def cyl(mat, p0, p1, r0, r1=None, seg=14, cap=True, tile=None, bulge=0.0, n=1):
    p0, p1 = np.array(p0, float), np.array(p1, float)
    r1 = r0 if r1 is None else r1
    d = p1 - p0
    L = np.linalg.norm(d)
    d /= L
    a = np.array([0, 0, 1.0]) if abs(d[2]) < .9 else np.array([1.0, 0, 0])
    x = np.cross(a, d)
    x /= np.linalg.norm(x)
    y = np.cross(d, x)
    v, F, uv = [], [], []
    t_ = tile or TILE.get(mat, 1.0)
    of = R.random(2)
    for i in range(n + 1):
        t = i / n
        r = r0 + (r1 - r0) * t + bulge * math.sin(t * pi)
        for k in range(seg):
            an = 2 * pi * k / seg
            v.append(p0 + d * L * t + (x * math.cos(an) + y * math.sin(an)) * r)
    cir = max(1, round(2 * pi * max(r0, r1) / t_)) if mat in TILE else 1
    for i in range(n):
        for k in range(seg):
            k2 = (k + 1) % seg
            F.append((i * seg + k, i * seg + k2, (i + 1) * seg + k2, (i + 1) * seg + k))
            for kk, ii in ((k, i), (k + 1, i), (k + 1, i + 1), (k, i + 1)):
                uv.append((kk / seg * cir + of[0], ii / n * L / t_ + of[1]))
    A.add(mat, v, F, uv, smooth=True)
    if cap:
        for i, rv in ((0, True), (n, False)):
            ring = v[i * seg:(i + 1) * seg]
            f = tuple(range(seg))
            A.add(mat, ring, [f[::-1] if rv else f])


def lat(mat, prof, at=(0, 0, 0), seg=24, scale=1.0, sx=1.0, sy=1.0, rot=0.0, poly=None):
    """绕 Z 旋转体；poly=6 即六棱"""
    seg = poly or seg
    at = np.array(at, float)
    v, F, uv = [], [], []
    acc = 0
    L = [0]
    for (r0, z0), (r1, z1) in zip(prof, prof[1:]):
        acc += math.hypot(r1 - r0, z1 - z0) * scale
        L.append(acc)
    t = TILE.get(mat, 1.0)
    rm = max(r for r, z in prof) * scale
    cir = max(1, round(2 * pi * rm / t))
    for r, z in prof:
        for k in range(seg):
            a = 2 * pi * k / seg + rot
            v.append(at + np.array([math.cos(a) * r * sx, math.sin(a) * r * sy, z]) * scale)
    for i in range(len(prof) - 1):
        for k in range(seg):
            k2 = (k + 1) % seg
            F.append((i * seg + k, i * seg + k2, (i + 1) * seg + k2, (i + 1) * seg + k))
            for kk, ii in ((k, i), (k + 1, i), (k + 1, i + 1), (k, i + 1)):
                uv.append((kk / seg * cir, L[ii] / t))
    A.add(mat, v, F, uv, smooth=not poly)


def pipe(mat, pts, r, seg=8, n=6, r_fn=None, closed=False):
    P = [np.array(p) for p in catmull(pts, n, closed)]
    m = len(P)
    T0 = P[1] - P[0]
    N_ = np.array([0, 0, 1.0]) if abs(T0[2]) < .9 * np.linalg.norm(T0) else np.array([1.0, 0, 0])
    v, F, uv = [], [], []
    L = 0
    t_ = TILE.get(mat, 1.0)
    of = R.random(2)
    for i in range(m):
        T = P[(i + 1) % m] - P[i - 1] if closed else P[min(m - 1, i + 1)] - P[max(0, i - 1)]
        T = T / (np.linalg.norm(T) + 1e-9)
        N_ = N_ - T * (N_ @ T)
        N_ /= np.linalg.norm(N_)
        B = np.cross(T, N_)
        rr = r_fn(i / (m - 1)) if r_fn else r
        for k in range(seg):
            a = 2 * pi * k / seg
            v.append(P[i] + (N_ * math.cos(a) + B * math.sin(a)) * rr)
    cir = max(1, round(2 * pi * (r if not r_fn else r_fn(0)) / t_))
    for i in range(m if closed else m - 1):
        j = (i + 1) % m
        d = np.linalg.norm(P[j] - P[i]) / t_
        for k in range(seg):
            k2 = (k + 1) % seg
            F.append((i * seg + k, i * seg + k2, j * seg + k2, j * seg + k))
            for kk, l in ((k, L), (k + 1, L), (k + 1, L + d), (k, L + d)):
                uv.append((kk / seg * cir + of[0], l + of[1]))
        L += d
    A.add(mat, v, F, uv, smooth=True)


def quad(mat, c, w, h, normal, up=(0, 0, 1), uv=((0, 0), (1, 0), (1, 1), (0, 1)), two=False):
    c = np.array(c, float)
    n = np.array(normal, float)
    n /= np.linalg.norm(n)
    u = np.array(up, float)
    u = u - n * (u @ n)
    u /= np.linalg.norm(u)
    s = np.cross(u, n)
    v = [c - s * w / 2 - u * h / 2, c + s * w / 2 - u * h / 2, c + s * w / 2 + u * h / 2, c - s * w / 2 + u * h / 2]
    A.add(mat, v, [(0, 1, 2, 3)], list(uv))
    if two:
        A.add(mat, v, [(3, 2, 1, 0)], [uv[3], uv[2], uv[1], uv[0]])


def grid(mat, fn, nu, nv, flip=False, tile=None, uvfn=None, smooth=True):
    """fn(u,v)->点，u,v∈[0,1]"""
    v = [fn(i / nu, j / nv) for i in range(nu + 1) for j in range(nv + 1)]
    F = []
    for i in range(nu):
        for j in range(nv):
            a = i * (nv + 1) + j
            f = (a, a + nv + 1, a + nv + 2, a + 1)
            F.append(f[::-1] if flip else f)
    uv = None
    if uvfn:
        uv = []
        for i in range(nu):
            for j in range(nv):
                q = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
                q = q[::-1] if flip else q
                uv += [uvfn(a / nu, b / nv) for a, b in q]
    A.add(mat, v, F, uv, tile, smooth=smooth)


def addmesh(mat, o, tile=None, smooth=True, M=None):
    """导入雕刻网格（盒投影 UV）"""
    co = coords(o).astype(float)
    if M is not None:
        co = co @ np.array(M.to_3x3()).T + np.array(M.translation)
    A.add(mat, co, [tuple(p.vertices) for p in o.data.polygons], None, tile, smooth=smooth)
    bpy.data.objects.remove(o)


def solid(x0, x1, y0, y1, h, z0=0.0, tag=None):
    boxes.append([round(float(v), 3) for v in (min(x0, x1), min(y0, y1), z0, max(x0, x1), max(y0, y1), h)] + ([tag] if tag else []))


def light(p, col, w, r=.12, kind='lantern', bake=True):
    lights.append(dict(p=[round(float(v), 3) for v in p], c=col, w=w, r=r, k=kind, b=bake))


RED, WARM, CAND = (1.0, .20, .055), (1.0, .52, .20), (1.0, .60, .26)


# ------------------------------------------------------------------ 屋面
def roof_panel(P, xs, tmax, L, tmin=0.0, eave=True, under=True, step=.34, r=.072, flip=False):
    """P(x,t)->点；xs 为筒瓦行的 x 坐标；tmax(x) 该行到哪里截止；L 坡长"""
    dx = xs[1] - xs[0]
    P = (lambda f: lambda x, t: np.array(f(x, t), float))(P)

    def nrm(x, t):
        e = .004
        n = np.cross(P(x + e, t) - P(x - e, t), P(x, min(1, t + e)) - P(x, max(0, t - e)))
        n /= np.linalg.norm(n) + 1e-12
        return n if n[2] > 0 else -n
    for i, x in enumerate(xs):
        tm = tmax(x)
        m = max(1, int(round((tm - tmin) * L / step)))
        # 筒瓦：每节略微外张，叠压出阶梯
        v, F = [], []
        ns = 6
        for j in range(m):
            t0, t1 = tmin + (tm - tmin) * j / m, tmin + (tm - tmin) * (j + 1) / m
            for t, rr, up in ((t0, r * 1.10, .012), (t1, r * .90, 0)):
                c, n = P(x, t), nrm(x, t)
                s = P(x + .01, t) - P(x - .01, t)
                s /= np.linalg.norm(s)
                for k in range(ns + 1):
                    a = pi * k / ns
                    v.append(c + s * math.cos(a) * rr + n * (math.sin(a) * rr + up - .005))
            b = j * 2 * (ns + 1)
            for k in range(ns):
                f = (b + k, b + k + 1, b + ns + 1 + k + 1, b + ns + 1 + k)
                F.append(f)
        A.add('tile', v, [f[::-1] for f in F] if not flip else F, None, smooth=True)
        # 瓦当 + 滴水
        if eave and tmin == 0:
            c, n = P(x, 0), nrm(x, 0)
            s = P(x + .01, 0) - P(x - .01, 0)
            s /= np.linalg.norm(s)
            o = np.cross(s, n)
            if (P(x, 0) - P(x, .1)) @ o < 0:
                o = -o
            q = [c + n * .035 + (s * math.cos(a) + n * math.sin(a)) * r * 1.18 + o * .02 for a in np.linspace(0, 2 * pi, 12, False)]
            f = tuple(range(12))
            A.add('tile', q, [f if np.cross(q[1] - q[0], q[2] - q[0]) @ o > 0 else f[::-1]])
            if i < len(xs) - 1:
                xm = x + dx / 2
                c = P(xm, 0) + o * .015
                q = [c - s * dx * .36 + n * .01, c - s * dx * .20 - n * .075, c - n * .125, c + s * dx * .20 - n * .075, c + s * dx * .36 + n * .01]
                f = tuple(range(5))
                A.add('tile', q, [f if np.cross(q[1] - q[0], q[2] - q[0]) @ o > 0 else f[::-1]])
        # 板瓦（凹槽）
        if i < len(xs) - 1:
            tm2 = min(tm, tmax(xs[i + 1]))
            if tm2 <= tmin + .01:
                continue
            m2 = max(1, int(round((tm2 - tmin) * L / step)))
            v, F = [], []
            for j in range(m2):
                t0, t1 = tmin + (tm2 - tmin) * j / m2, tmin + (tm2 - tmin) * (j + 1) / m2
                for t, up in ((t0, .018), (t1, .0)):
                    for k, dn in ((0, 0), (.5, -.034), (1, 0)):
                        xx = x + dx * k
                        v.append(P(xx, t) + nrm(xx, t) * (dn + up))
                b = j * 6
                F += [(b, b + 1, b + 4, b + 3), (b + 1, b + 2, b + 5, b + 4)]
            A.add('tile', v, [f[::-1] for f in F] if flip else F, None, smooth=True)


def orient(fn_pts, up=True):
    pass


def gable_roof(cx, cy, w, d, z, rise, over=1.1, lift=.45, face='x', side_over=.9, sp=.27, ridge=True, rafters=True):
    """屋脊沿局部 x；face='x' 不旋转，'y' 旋转 90°"""
    hw, hd = w / 2 + side_over, d / 2 + over
    rot = (lambda p: p) if face == 'x' else (lambda p: np.array([-p[1], p[0], p[2]]))
    W = lambda p: rot(np.array(p, float)) + np.array([cx, cy, 0])
    prof = lambda t: rise * (.60 * t + .40 * t * t)
    n = int(2 * hw / sp)
    xs = np.linspace(-hw, hw, n + 1)
    L = math.hypot(hd, rise) * 1.03
    for sg in (1, -1):
        def P(x, t, sg=sg):
            u = abs(x) / hw
            return W((x * (1 + .012 * (1 - t) * u ** 4), sg * hd * (1 - t) * (1 + .03 * u ** 6 * (1 - t)), z + prof(t) + lift * u ** 5 * (1 - t) ** 2.2))
        fl = (sg < 0)
        roof_panel(P, xs, lambda x: 1.0, L, flip=fl)
        # 望板与椽
        grid('darkwood', lambda a, b, P=P: P(-hw + a * 2 * hw, b) + np.array([0, 0, -.085]), 24, 8, flip=not fl, tile=2.0, smooth=True)
        if rafters:
            for x in np.arange(-hw + .12, hw - .05, .34):
                a, b = P(x, .008) + np.array([0, 0, -.135]), P(x, .34) + np.array([0, 0, -.135])
                cyl('darkwood', a, b, .043, seg=7)
        # 封檐板
        grid('lacquer', lambda a, b, P=P: P(-hw + a * 2 * hw, 0) + np.array([0, 0, -.02 - .13 * b]), 28, 1, flip=fl, smooth=False)
        # 垂脊
        for s2 in (1, -1):
            pts = [P(s2 * hw * .985, t) + np.array([0, 0, .10]) for t in np.linspace(0.02, 1, 9)]
            pipe('tile', pts, .10, 8, 2, r_fn=lambda t: .105 + .02 * (1 - t))
            e = pts[0]
            # 垂兽
            o = (pts[0] - pts[1]) / np.linalg.norm(pts[0] - pts[1])
            pipe('tile', [e, e + o * .10 + [0, 0, .10], e + o * .06 + [0, 0, .28], e + o * .20 + [0, 0, .40]], .06, 7, 3, r_fn=lambda t: .10 * (1 - t) + .012)
        # 博风板
        for s2 in (1, -1):
            def bf(a, b, P=P, s2=s2):
                return P(s2 * hw * 1.0, a) + np.array([0, 0, -.03 - .30 * b]) + (rot(np.array([s2 * .03, 0, 0])))
            grid('lacquer', bf, 10, 1, flip=(s2 * sg > 0), smooth=False)
            grid('lacquer', lambda a, b: bf(a, b) - rot(np.array([s2 * .07, 0, 0])), 10, 1, flip=(s2 * sg < 0), smooth=False)
    if ridge:
        zr = z + rise
        def sag(x):
            return .16 * (abs(x) / hw) ** 3
        pr = [(-.13, -.02), (-.13, .10), (-.085, .14), (-.085, .38), (-.12, .42), (-.12, .48), (-.05, .54), (.05, .54), (.12, .48), (.12, .42), (.085, .38), (.085, .14), (.13, .10), (.13, -.02)]
        m = 22
        v = [W((-hw * .97 + 2 * hw * .97 * i / m, y, zr + zz + sag(-hw * .97 + 2 * hw * .97 * i / m))) for i in range(m + 1) for y, zz in pr]
        k = len(pr)
        F = [(i * k + j, i * k + j + 1, (i + 1) * k + j + 1, (i + 1) * k + j) for i in range(m) for j in range(k - 1)]
        A.add('tile', v, [f[::-1] for f in F])
        A.add('tile', v[:k], [tuple(range(k))])
        A.add('tile', v[-k:], [tuple(range(k))[::-1]])
        for s2 in (1, -1):
            chiwen(W((s2 * hw * .95, 0, zr + .30 + sag(hw * .95))), s2, face)
    return hw, hd


_ch = None


def chiwen(p, s2, face):
    """鸱吻：龙首吞脊、尾卷向上（SDF 雕刻，复用）"""
    global _ch
    if _ch is None:
        v = Vol((-.45, -.2, -.35), (.45, .2, 1.05), .02)
        v.chain([(-.28, 0, .0), (-.05, 0, .08), (.12, 0, .30), (.10, 0, .55), (-.05, 0, .72), (-.20, 0, .66)], [.16, .19, .17, .13, .09, .035], .06, flat=((0, 1, 0), .62))
        v.ell((-.30, 0, -.02), (.17, .12, .15), .05)
        v.rbox((-.42, 0, -.05), (.12, .2, .035), .02, .02, '-')
        for d in (1, -1):
            v.ell((-.27, d * .10, .09), .045, .015)
            v.chain([(-.22, d * .07, .14), (-.12, d * .10, .24), (.0, d * .10, .30)], [.03, .024, .006], .01)
            for i in range(4):
                v.cap((.02 + i * .03, d * .10, .10 + i * .13), (.12 + i * .02, d * .11, .20 + i * .12), .018, .006, .01)
        for i in range(6):
            a = i / 5
            v.cap((.20 - a * .04, 0, .12 + a * .48), (.33 - a * .10, 0, .22 + a * .56), .035, .006, .02)
        o = v.mesh('chiwen')
        decimate(o, 900)
        _ch = (coords(o).astype(float), [tuple(q.vertices) for q in o.data.polygons])
        bpy.data.objects.remove(o)
    co = _ch[0].copy()
    co[:, 0] *= s2
    f = _ch[1] if s2 > 0 else [q[::-1] for q in _ch[1]]
    if face == 'y':
        co = np.stack([-co[:, 1], co[:, 0], co[:, 2]], 1)
    A.add('tile', co * 1.15 + np.array(p), f, smooth=True)


# ------------------------------------------------------------------ 木构
def column(x, y, z0, z1, r=.20):
    lat('stone', [(r * 1.0, 0), (r * 1.75, 0), (r * 1.80, .06), (r * 1.62, .10), (r * 1.72, .17), (r * 1.45, .26), (r * 1.1, .30)], (x, y, z0), 20)
    cyl('lacquer', (x, y, z0 + .26), (x, y, z1), r, r * .88, 18, bulge=r * .04, n=3)
    solid(x - r * 1.3, x + r * 1.3, y - r * 1.3, y + r * 1.3, z1)


def bracket(x, y, z, ax):
    """一朵斗拱：坐斗 + 两层拱臂"""
    d = np.array([1.0, 0, 0]) if ax == 'x' else np.array([0, 1.0, 0])
    o = np.array([d[1], d[0], 0])
    b = lambda c, s: cbox('lacquer', c, np.abs(d * s[0] + o * s[1]) + np.array([0, 0, s[2]]), .012)
    p = np.array([x, y, z], float)
    b(p + [0, 0, .06], (.22, .22, .12))
    b(p + [0, 0, .17], (.72, .10, .10))
    b(p + [0, 0, .17], (.10, .62, .10))
    for s in (-1, 1):
        b(p + d * .31 * s + [0, 0, .26], (.13, .13, .09))
        b(p + o * .26 * s + [0, 0, .26], (.13, .13, .09))
    b(p + [0, 0, .35], (1.0, .10, .10))


def lattice(c, w, h, face, lit=.0, low=.34):
    """隔扇：边框 + 裙板 + 冰裂格心 + 糊纸。face = 法线（指向室外）"""
    c = np.array(c, float)
    n = np.array(face, float)
    s = np.array([-n[1], n[0], 0])
    ry = math.atan2(s[1], s[0])
    def bx(m, u, z, sw, sz, th, off=0.0, ch=.006, rot=0):
        cbox(m, c + s * u + [0, 0, z] + n * off, (sw, th, sz), ch, (0, -rot, ry) if rot else (0, 0, ry))
    f = .055
    for u in (-1, 1):
        bx('darkwood', u * (w / 2 - f / 2), h / 2, f, h, .07)
    for z in (f / 2, h * low, h * low + .16, h - f / 2):
        bx('darkwood', 0, z, w, f, .066)
    bx('darkwood', 0, h * low / 2 + .02, w - f * 2, h * low - f, .03)
    bx('darkwood', 0, h * low / 2 + .02, w - f * 4.5, h * low - f * 3.4, .05, .006, .014)
    # 步步锦格心
    z0, z1 = h * low + .16 + f / 2, h - f
    iw, ih = w - f * 2, z1 - z0
    nx, nz = max(2, int(iw / .13)), max(3, int(ih / .17))
    for i in range(1, nx):
        bx('darkwood', -iw / 2 + iw * i / nx, z0 + ih / 2, .014, ih, .026, .008, .003)
    for j in range(1, nz):
        bx('darkwood', 0, z0 + ih * j / nz, iw, .014, .026, .010, .003)
    quad('paperlit' if lit else 'paperdark', c + [0, 0, z0 + ih / 2] - n * .012, iw, ih, n)
    quad('paperlit' if lit else 'paperdark', c + [0, 0, z0 + ih / 2] - n * .014, iw, ih, -n)


def wall(x0, y0, x1, y1, h, th=.36, skirt=.9, z0=0.0, mat='plaster', solid_=True, seg=None):
    """粉墙 + 青砖墙裙"""
    a, b = np.array([x0, y0]), np.array([x1, y1])
    L = np.linalg.norm(b - a)
    c = (a + b) / 2
    ry = math.atan2(*(b - a)[::-1])
    cbox(mat, (c[0], c[1], z0 + skirt + (h - skirt) / 2), (L, th, h - skirt), .015, (0, 0, ry))
    cbox('brick', (c[0], c[1], z0 + skirt / 2), (L + .02, th + .08, skirt), .02, (0, 0, ry))
    cbox('stone', (c[0], c[1], z0 + .07), (L + .06, th + .18, .14), .02, (0, 0, ry))
    if solid_:
        solid(x0 - th / 2 if abs(x0 - x1) < .01 else x0, x1 + th / 2 if abs(x0 - x1) < .01 else x1, y0 - th / 2 if abs(y0 - y1) < .01 else y0, y1 + th / 2 if abs(y0 - y1) < .01 else y1, z0 + h)


def tile_cap(x0, y0, x1, y1, z, th=.55, sp=.27):
    """墙帽：小坡瓦顶 + 脊"""
    a, b = np.array([x0, y0]), np.array([x1, y1])
    L = np.linalg.norm(b - a)
    d = (b - a) / L
    o = np.array([-d[1], d[0]])
    xs = np.linspace(0, L, int(L / sp) + 1)
    for sg in (1, -1):
        def P(x, t, sg=sg):
            q = a + d * x + o * sg * th * (1 - t)
            return (q[0], q[1], z + .30 * t)
        roof_panel(P, xs, lambda x: 1.0, .62, step=.31, flip=(sg < 0))
    c = (a + b) / 2
    cbox('tile', (c[0], c[1], z + .36), (L, .20, .16), .04, (0, 0, math.atan2(d[1], d[0])))


# ------------------------------------------------------------------ 器物
def hang_lantern(p, white=False, s=1.0, drop=.5):
    x, y, z = p
    m = 'lanternW' if white else 'lanternR'
    zz = z - drop - .30 * s
    n = 16
    prof = [(.11, -.25), (.20, -.20), (.262, -.10), (.28, 0), (.262, .10), (.20, .20), (.11, .25)]
    lat(m, prof, (x, y, zz), 24, s)
    for k in range(12):
        a = 2 * pi * k / 12
        pipe('gold' if not white else 'darkwood', [(x + math.cos(a) * r * 1.012 * s, y + math.sin(a) * r * 1.012 * s, zz + q * s) for r, q in prof], .004 * s, 4, 1)
    for q in (-.27, .27):
        lat('gold' if not white else 'darkwood', [(0, -.03), (.115, -.03), (.12, 0), (.115, .03), (0, .03)], (x, y, zz + q * s), 18, s)
    cyl('darkwood', (x, y, zz + .29 * s), (x, y, z), .007, seg=5)
    for k in range(9):
        a = 2 * pi * k / 9
        pipe('redcloth' if not white else 'cloth', [(x + math.cos(a) * .02 * s, y + math.sin(a) * .02 * s, zz - .29 * s), (x + math.cos(a) * .035 * s, y + math.sin(a) * .035 * s, zz - .42 * s), (x + math.cos(a) * .03 * s, y + math.sin(a) * .03 * s, zz - .58 * s)], .008 * s, 4, 2)
    light((x, y, zz), WARM if white else RED, 170 if white else 125, .22 * s, 'hang')


def stone_lantern(x, y):
    z = 0
    lat('stone', [(0, .16), (.50, .16), (.50, 0)][::-1], (x, y, z), poly=6)
    lat('stone', [(.40, .16), (.40, .30), (.30, .36), (.20, .40), (.165, .52), (.150, .80), (.165, 1.05), (.22, 1.12), (.36, 1.20), (.40, 1.26), (.40, 1.34), (.30, 1.34)], (x, y, z), 26)
    for k in range(6):
        a = 2 * pi * (k + .5) / 6
        cbox('stone', (x + math.cos(a) * .255, y + math.sin(a) * .255, 1.56), (.075, .075, .46), .012, (0, 0, a))
        a = 2 * pi * k / 6
        for zz in (1.385, 1.745):
            cbox('stone', (x + math.cos(a) * .225, y + math.sin(a) * .225, zz), (.05, .27, .07), .01, (0, 0, a))
    # 六角飞檐盖
    def P(a_, t):
        k = a_ * 6
        i = int(k) % 6
        f = k - int(k)
        a0, a1 = 2 * pi * (i + .5 - 1) / 6, 2 * pi * (i + .5) / 6
        rr = .60 * (1 - t) + .06 * t
        u = abs(f - .5) * 2
        p0, p1 = np.array([math.cos(a0), math.sin(a0)]), np.array([math.cos(a1), math.sin(a1)])
        q = (p0 * (1 - f) + p1 * f) * rr
        return np.array([x + q[0], y + q[1], 1.80 + .34 * (t ** 1.4) + .11 * u ** 3 * (1 - t) ** 2])
    grid('stone', P, 36, 7)
    grid('stone', lambda a_, t: P(a_, 0) * (1 - t) + np.array([x, y, 1.76]) * t + np.array([0, 0, -.05 * (1 - (2 * t - 1) ** 2)]), 36, 2, flip=True)
    lat('stone', [(.10, 2.12), (.12, 2.18), (.07, 2.22), (.10, 2.29), (.085, 2.37), (.03, 2.43), (0, 2.45)], (x, y, z), 16)
    cyl('candle', (x, y, 1.36), (x, y, 1.50), .035, seg=8)
    solid(x - .42, x + .42, y - .42, y + .42, 2.2)
    light((x, y, 1.58), WARM, 175, .06, 'stone')


def coffin(x, y, rz, z=0.0, lid=0.0, trestle=True, sc=1.0, fu=True):
    """清式棺木：前高后低、材头翘起、弧面厚盖。lid>0 棺盖错开"""
    M = Matrix.Translation((x, y, z)) @ Matrix.Rotation(rz, 4, 'Z') @ Matrix.Scale(sc, 4)
    M3, T = np.array(M.to_3x3()), np.array(M.translation)
    X = lambda p: np.asarray(p, float) @ M3.T + T
    zb = .42 if trestle else 0
    L = 2.25
    def sec(t):          # t 0 尾 → 1 头
        w = .30 + .10 * t
        h = .50 + .20 * t
        return w, h, zb + .03 * t + .05 * t ** 3
    ys = np.linspace(0, 1, 9)
    ring = []
    for t in ys:
        w, h, z0 = sec(t)
        q = [(-w * .84, z0), (w * .84, z0), (w * .95, z0 + h * .35), (w, z0 + h), (-w, z0 + h), (-w * .95, z0 + h * .35)]
        ring.append([(px, -L / 2 + L * t, pz) for px, pz in q])
    v = np.array(ring).reshape(-1, 3)
    F = [(i * 6 + k, i * 6 + (k + 1) % 6, (i + 1) * 6 + (k + 1) % 6, (i + 1) * 6 + k) for i in range(8) for k in range(6)]
    F += [tuple(range(6))[::-1], tuple(range(48, 54))]
    A.add('coffin', X(v), F, None, 1.6, M3 @ np.array([0, 1.0, 0]))
    for t in (.10, .90):       # 箍
        w, h, z0 = sec(t)
        q = [(-w * .84, z0 - .012), (w * .84, z0 - .012), (w * .965, z0 + h * .35), (w * 1.022, z0 + h), (-w * 1.022, z0 + h), (-w * .965, z0 + h * .35)]
        yy = -L / 2 + L * t
        v = np.array([(a, yy + d, b) for d in (-.045, .045) for a, b in q])
        A.add('iron', X(v), [(k, (k + 1) % 6, 6 + (k + 1) % 6, 6 + k) for k in range(6)] + [tuple(range(6))[::-1], tuple(range(6, 12))])
    # 盖：外弧
    n = 10
    a0 = lid * .16
    def LP(u, t, top):
        w, h, z0 = sec(t)
        w2 = w * 1.10
        px = (u * 2 - 1) * w2
        zt = z0 + h + .015 + (.21 * (1 - (u * 2 - 1) ** 2) ** .55 + .055 if top else 0)
        yy = -L / 2 - .07 + (L + .16) * t
        px, yy = px * math.cos(a0) - yy * math.sin(a0) + lid * .22, px * math.sin(a0) + yy * math.cos(a0)
        return X((px, yy, zt + (.02 if lid else 0)))
    grid('coffin', lambda u, t: LP(u, t, True), n, 8, tile=1.6)
    grid('coffin', lambda u, t: LP(u, t, False), 2, 8, flip=True, tile=1.6)
    for t, fl in ((0, False), (1, True)):
        q = [LP(u, t, True) for u in np.linspace(0, 1, n + 1)] + [LP(u, t, False) for u in (1, 0)]
        A.add('coffin', q, [tuple(range(len(q)))[::-1] if fl else tuple(range(len(q)))])
    for u in (0, 1):
        q = [LP(u, t, tp) for t in (0, 1) for tp in (False, True)]
        A.add('coffin', q, [(0, 1, 3, 2) if u == 0 else (2, 3, 1, 0)])
    # 材头"壽"/符
    w, h, z0 = sec(1)
    f = M3 @ np.array([0, 1.0, 0])
    quad('fu1', X((0, L / 2 + .008, z0 + h * .52)), .20 * sc, .50 * sc, f)
    if fu:
        w, h, z0 = sec(.55)
        for s in (1, -1):
            quad('fu1', X((s * (w * .985 + .010), 0, z0 + h * .60)), .15 * sc, .38 * sc, M3 @ np.array([s, 0, .05]))
    if trestle:
        for yy in (-.70, .70):
            for s in (-1, 1):
                cbox('wood', X((s * .32, yy, .19)), np.array([.09, .09, .40]) * sc, .01, (0, s * .16, rz))
            cbox('wood', X((0, yy, .395)), np.array([.95, .12, .07]) * sc, .01, (0, 0, rz))
            cbox('wood', X((0, yy, .16)), np.array([.66, .05, .06]) * sc, .01, (0, 0, rz))
    c, s_ = abs(math.cos(rz)), abs(math.sin(rz))
    ex, ey = (.42 * c + 1.18 * s_) * sc, (.42 * s_ + 1.18 * c) * sc
    solid(x - ex * .92, x + ex * .92, y - ey * .92, y + ey * .92, z + (zb + .82) * sc, z)


def burner(x, y):
    """三足大香炉，立于八角石座"""
    lat('stone', [(1.45, 0), (1.45, .16), (1.32, .20), (1.32, .36), (1.40, .40), (1.40, .48), (0, .48)], (x, y, 0), poly=8, rot=pi / 8)
    z = .48
    lat('bronze', [(0, .34), (.34, .36), (.52, .46), (.62, .62), (.64, .78), (.57, .92), (.49, 1.0), (.50, 1.05), (.62, 1.10), (.63, 1.15), (.55, 1.16), (.47, 1.12), (.45, 1.0), (.50, .86), (.45, .70), (0, .64)], (x, y, z), 48)
    lat('ash', [(0, 1.06), (.46, 1.05)], (x, y, z), 24)
    for k in range(3):
        a = 2 * pi * k / 3 + pi / 2
        c, s = math.cos(a), math.sin(a)
        pipe('bronze', [(x + c * .40, y + s * .40, z + .50), (x + c * .56, y + s * .56, z + .34), (x + c * .50, y + s * .50, z + .16), (x + c * .56, y + s * .56, z + .01)], .08, 12, 5, r_fn=lambda t: .115 - .055 * math.sin(t * pi * .8) + .02 * (t > .9))
    for s in (1, -1):
        pipe('bronze', [(x + s * .58, y - .13, z + 1.08), (x + s * .72, y - .14, z + 1.25), (x + s * .74, y - .12, z + 1.46), (x + s * .74, y + .12, z + 1.46), (x + s * .72, y + .14, z + 1.25), (x + s * .58, y + .13, z + 1.08)], .035, 8, 5)
    for i in range(34):
        a, r = R.uniform(0, 6.28), R.uniform(0, .34)
        h = R.uniform(.22, .42)
        px, py = x + math.cos(a) * r, y + math.sin(a) * r
        t = R.normal(0, .03, 2)
        cyl('incense', (px, py, z + 1.03), (px + t[0], py + t[1], z + 1.03 + h), .0055, seg=5)
        A.add('ember', [(px + t[0] + dx, py + t[1] + dy, z + 1.03 + h + dz) for dx, dy, dz in ((.009, 0, 0), (0, .009, 0), (-.009, 0, 0), (0, -.009, 0), (0, 0, .016))], [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)])
    solid(x - 1.3, x + 1.3, y - 1.3, y + 1.3, .48)
    solid(x - .60, x + .60, y - .60, y + .60, 1.75)
    light((x, y, z + 1.35), (1.0, .42, .14), 26, .25, 'burner')


def lion(x, y, rz, cub=False):
    """石狮：SDF 雕刻"""
    v = Vol((-.55, -.75, -.05), (.55, .62, 1.55), .017)
    v.ell((0, .10, .42), (.28, .40, .34))
    v.ell((0, .28, .30), (.30, .30, .28), .08)
    v.ell((0, -.16, .66), (.25, .24, .36), .10)
    v.ell((0, -.26, 1.05), (.25, .26, .25), .08)
    v.ell((0, -.50, .99), (.15, .12, .11), .06)
    v.rbox((0, -.60, .955), (.115, .10, .026), .02, .02, '-')
    v.ell((0, -.605, 1.045), (.055, .04, .035), .02)
    for d in (1, -1):
        v.ell((d * .10, -.475, 1.115), (.055, .05, .045), .02)
        v.ell((d * .098, -.512, 1.108), .024, .004, '-')
        v.chain([(d * .035, -.50, 1.16), (d * .12, -.46, 1.195), (d * .19, -.36, 1.17)], [.030, .034, .016], .02)
        v.ell((d * .235, -.20, 1.17), (.05, .035, .07), .02, rot=(.3, 0, d * .5))
        # 前腿、后腿
        v.chain([(d * .17, -.24, .62), (d * .19, -.33, .30), (d * .19, -.36, .08)], [.115, .090, .085], .05)
        v.ell((d * .19, -.43, .055), (.095, .13, .065), .03)
        for k in range(3):
            v.cap((d * .19 + (k - 1) * .055, -.50, .06), (d * .19 + (k - 1) * .06, -.56, .035), .030, .022, .012)
        v.ell((d * .27, .18, .26), (.13, .25, .23), .05)
        v.ell((d * .30, -.02, .06), (.10, .20, .06), .03)
        # 卷毛
        for i in range(26):
            a = R.uniform(.35, 2.6)
            h = R.uniform(.72, 1.28)
            rr = .27 * (1 - abs(h - 1.0) * .5)
            c = (d * math.sin(a) * rr, -.18 - math.cos(a) * rr * .95, h)
            if c[1] < -.38 and h > .9:
                continue
            v.ell(c, R.uniform(.045, .068), .012)
    for i in range(7):
        v.ell((0, .42 + .05 * math.sin(i), .42 + i * .075), (.085 - i * .007, .07, .06), .03)
    if cub:
        v.ell((.20, -.52, .10), (.10, .12, .08), .03)
        v.ell((.20, -.62, .16), .07, .03)
    else:
        v.ell((-.20, -.52, .10), .115, .015)
    v.disp(lambda X, Y, Z: fbm(X, Y, Z, 9, 4, 2) * .010 + fbm(X, Y, Z, 34, 3, 4) * .005, .05)
    o = v.mesh('lion')
    keep_largest(o)
    decimate(o, 7000)
    cbox('stone', (x, y, .22), (1.15, 1.45, .44), .03, (0, 0, rz))
    cbox('stone', (x, y, .50), (1.0, 1.3, .14), .03, (0, 0, rz))
    addmesh('stone', o, M=Matrix.Translation((x, y, .57)) @ Matrix.Rotation(rz, 4, 'Z'))
    solid(x - .55, x + .55, y - .65, y + .65, 1.9)


def grave(x, y, rz, s=1.0, k=0):
    """坟包 + 石碑 + 供石"""
    c_, s_ = math.cos(rz), math.sin(rz)
    def P(u, t):
        a = u * 2 * pi
        r = (1 - t) * 1.25 * s
        h = .78 * s * (1 - (1 - t) ** 2.2)
        px, py = math.cos(a) * r, math.sin(a) * r * 1.25
        n = float(fbm(np.array([x + px]), np.array([y + py]), np.array([h]), 2.2, 3, 5)[0]) * .16 * (1 - (1 - t) ** 6)
        px, py = px * c_ - py * s_, px * s_ + py * c_
        return np.array([x + px, y + py, h + n - .03])
    grid('dirt', P, 26, 9, tile=2.4)
    f = np.array([s_, -c_])
    p = np.array([x, y]) + f * 1.62 * s
    w, h = .56 * s, (1.05 + .25 * (k % 3)) * s
    lean = R.normal(0, .05)
    prof = [(-w / 2, 0), (w / 2, 0), (w / 2, h * .80)] + [(w / 2 * math.cos(a), h * .80 + w * .42 * math.sin(a)) for a in np.linspace(.2, pi - .2, 9)] + [(-w / 2, h * .80)]
    M = np.array((Matrix.Translation((p[0], p[1], .12)) @ Matrix.Rotation(rz, 4, 'Z') @ Matrix.Rotation(lean, 4, 'Y') @ Matrix.Rotation(R.normal(.03, .05), 4, 'X')))
    v = np.array([(a, d, b, 1) for d in (-.075 * s, .075 * s) for a, b in prof]) @ M.T
    m = len(prof)
    A.add('stone', v[:, :3], [tuple(range(m)), tuple(range(m, 2 * m))[::-1]] + [((i + 1) % m, i, m + i, m + (i + 1) % m) for i in range(m)])
    fv = np.array([(a, -.079 * s, b, 1) for a, b in ((-w * .32, h * .16), (w * .32, h * .16), (w * .32, h * .92), (-w * .32, h * .92))]) @ M.T
    A.add('stele', fv[:, :3], [(0, 1, 2, 3)], [(0, 0), (1, 0), (1, 1), (0, 1)])
    cbox('stone', (p[0], p[1], .06), (w * 1.35, .40 * s, .14), .02, (0, 0, rz))
    q = np.array([x, y]) + f * 2.12 * s
    cbox('stone', (q[0], q[1], .11), (.80 * s, .36 * s, .22), .025, (0, 0, rz))
    for i in (-1, 1):
        a = q + np.array([c_, s_]) * i * .26 * s
        cyl('candleoff', (a[0], a[1], .22), (a[0], a[1], .22 + R.uniform(.06, .16)), .018, seg=7)
    solid(x - 1.0 * s, x + 1.0 * s, y - 1.0 * s, y + 1.0 * s, .75 * s)
    solid(p[0] - .3 * s, p[0] + .3 * s, p[1] - .3 * s, p[1] + .3 * s, h + .2)


def tree(x, y, h=8.0, r=.38, seed=1, spread=1.0, ribbons=0, depth=5):
    """枯槐：递归分枝，低处有树瘤与盘根"""
    q = np.random.default_rng(seed)
    tips = []
    def br(p, d, L, rad, lv):
        n = 5 if lv == 0 else 4
        pts, dd = [p], d.copy()
        for i in range(n):
            dd = dd + q.normal(0, .17 + lv * .05, 3) + np.array([0, 0, .05 if lv < 3 else -.02])
            dd /= np.linalg.norm(dd)
            pts.append(pts[-1] + dd * L / n)
        r1 = rad * (.62 if lv < depth - 1 else .25)
        pipe('bark', pts, rad, [14, 11, 8, 6, 5, 4][min(lv, 5)], 3 if lv < 3 else 2, r_fn=lambda t: rad + (r1 - rad) * t + (rad * .10 * math.sin(t * 17 + seed) if lv < 2 else 0))
        if lv >= depth - 1:
            tips.append(pts[-1])
            return
        m = 2 if lv > 0 else 3
        if q.random() < .5:
            m += 1
        base = q.uniform(0, 6.28)
        for i in range(m):
            t = 1.0 if i == 0 else q.uniform(.45, .95)
            k = min(n, max(1, int(round(t * n))))
            a = base + i * 2 * pi / m + q.normal(0, .3)
            x_ = np.cross(dd, [0, 0, 1.0])
            x_ = x_ / (np.linalg.norm(x_) + 1e-6) if np.linalg.norm(x_) > .1 else np.array([1.0, 0, 0])
            y_ = np.cross(dd, x_)
            an = (.28 if i == 0 else q.uniform(.6, 1.05)) * spread
            nd_ = dd * math.cos(an) + (x_ * math.cos(a) + y_ * math.sin(a)) * math.sin(an)
            br(pts[k], nd_, L * q.uniform(.60, .82), r1 * (1.0 if i == 0 else q.uniform(.62, .85)), lv + 1)
    br(np.array([x, y, -.1]), np.array([q.normal(0, .08), q.normal(0, .08), 1.0]), h * .36, r, 0)
    for i in range(7):
        a = i / 7 * 6.28 + q.uniform(-.3, .3)
        L = q.uniform(.7, 1.5) * r / .38
        pts = [(x + math.cos(a) * r * .5, y + math.sin(a) * r * .5, .42), (x + math.cos(a) * (r + L * .3), y + math.sin(a) * (r + L * .3), .14), (x + math.cos(a + .2) * (r + L * .7), y + math.sin(a + .2) * (r + L * .7), .04), (x + math.cos(a + .1) * (r + L), y + math.sin(a + .1) * (r + L), -.08)]
        pipe('bark', pts, .1, 7, 4, r_fn=lambda t: r * .46 * (1 - t) + .02)
    # 树瘤
    v = Vol((x - .7, y - .7, .2), (x + .7, y + .7, 2.0), .04)
    for i in range(4):
        a = q.uniform(0, 6.28)
        v.ell((x + math.cos(a) * r * .8, y + math.sin(a) * r * .8, q.uniform(.5, 1.7)), q.uniform(.12, .22), .06)
    v.disp(lambda X, Y, Z: fbm(X, Y, Z, 7, 3, 2) * .035, .1)
    addmesh('bark', v.mesh('burl'))
    solid(x - r * 1.05, x + r * 1.05, y - r * 1.05, y + r * 1.05, 5)
    q.shuffle(tips)
    for p in tips[:ribbons]:
        if p[2] < 2.5:
            continue
        L = q.uniform(.6, 1.5)
        w = q.uniform(.05, .09)
        a = q.uniform(0, 6.28)
        dx, dy = math.cos(a) * w, math.sin(a) * w
        m = 'redcloth' if q.random() < .6 else 'cloth'
        grid(m, lambda u, t: np.array([p[0] + dx * (u - .5) * 2 + .06 * math.sin(t * 5 + a), p[1] + dy * (u - .5) * 2 + .05 * math.cos(t * 4), p[2] - t * L]), 1, 6)
        grid(m, lambda u, t: np.array([p[0] + dx * (u - .5) * 2 + .06 * math.sin(t * 5 + a), p[1] + dy * (u - .5) * 2 + .05 * math.cos(t * 4), p[2] - t * L]), 1, 6, flip=True)


def jar(x, y, s=1.0, lidded=True):
    lat('glaze', [(0, 0), (.24, 0), (.27, .03), (.37, .22), (.40, .42), (.36, .62), (.25, .74), (.24, .79), (.275, .82), (.27, .86), (.225, .86), (.21, .78)], (x, y, 0), 32, s)
    if lidded:
        lat('redcloth', [(.292, .74), (.300, .82), (.285, .89), (.20, .93), (0, .945)], (x, y, 0), 24, s)
        pipe('hemp', [(x + math.cos(a) * .298 * s, y + math.sin(a) * .298 * s, .78 * s) for a in np.linspace(0, 6.28, 14, False)], .010 * s, 5, 1, closed=True)
    else:
        lat('water', [(0, .72), (.24, .72)], (x, y, 0), 20, s)
    solid(x - .36 * s, x + .36 * s, y - .36 * s, y + .36 * s, .9 * s)


def crate(x, y, z, sx, sy, sz, rz):
    M = Matrix.Rotation(rz, 3, 'Z')
    X = lambda p: np.array(M @ Vector(p)) + np.array([x, y, z])
    n = max(2, int(sz / .19))
    for i in range(n):
        zz = sz * (i + .5) / n
        for s in (-1, 1):
            cbox('wood', X((0, s * (sy / 2 - .015), zz)), (sx - .02, .03, sz / n - .008), .005, (0, 0, rz))
            cbox('wood', X((s * (sx / 2 - .015), 0, zz)), (.03, sy - .06, sz / n - .008), .005, (0, 0, rz), (0, 1, 0))
    m = max(2, int(sx / .2))
    for i in range(m):
        cbox('wood', X((-sx / 2 + sx * (i + .5) / m, 0, sz)), (sx / m - .008, sy + .02, .035), .005, (0, 0, rz), (0, 1, 0))
    for a in (-1, 1):
        for b in (-1, 1):
            cbox('darkwood', X((a * (sx / 2 - .02), b * (sy / 2 - .02), sz / 2)), (.075, .075, sz + .02), .008, (0, 0, rz))
        for zz in (.05, sz - .06):
            cbox('darkwood', X((0, a * (sy / 2 + .012), zz)), (sx, .03, .08), .006, (0, 0, rz))
    e = max(sx, sy) * .5
    solid(x - e, x + e, y - e, y + e, z + sz + .02, z)


def cart(x, y, rz):
    """独轮板车"""
    M = Matrix.Rotation(rz, 3, 'Z')
    X = lambda p: np.array(M @ Vector(p)) + np.array([x, y, 0])
    for i in range(6):
        cbox('wood', X((-.42 + i * .168, 0, .66)), (.155, 1.9, .045), .006, (0, 0, rz), (0, 1, 0))
    for s in (-1, 1):
        cbox('darkwood', X((s * .47, .35, .62)), (.075, 3.1, .085), .01, (0, 0, rz), (0, 1, 0))
        cbox('wood', X((s * .47, 0, .82)), (.05, 1.9, .24), .01, (0, 0, rz), (0, 1, 0))
        c = X((s * .60, -.15, .46))
        ax = np.array(M @ Vector((s, 0, 0)))
        o1, o2 = np.array(M @ Vector((0, 1, 0))), np.array([0, 0, 1.0])
        ring = [c + (o1 * math.cos(a) + o2 * math.sin(a)) * .43 for a in np.linspace(0, 2 * pi, 24, False)]
        pipe('darkwood', ring, .042, 7, 1, closed=True)
        for k in range(8):
            a = 2 * pi * k / 8
            cyl('wood', c, c + (o1 * math.cos(a) + o2 * math.sin(a)) * .42, .02, seg=6)
        cyl('darkwood', c - ax * .08, c + ax * .09, .07, seg=12)
        cbox('darkwood', X((s * .40, 1.5, .30)), (.06, .06, .60), .01, (0, 0, rz))
    cyl('iron', X((-.62, -.15, .46)), X((.62, -.15, .46)), .025, seg=8)
    c, s_ = abs(math.cos(rz)), abs(math.sin(rz))
    solid(x - (.65 * c + 1.0 * s_), x + (.65 * c + 1.0 * s_), y - (.65 * s_ + 1.0 * c), y + (.65 * s_ + 1.0 * c), .92)


def well(x, y):
    lat('stone', [(.95, 0), (.95, .10), (.78, .12), (.76, .70), (.82, .74), (.82, .84), (.60, .84), (.58, .10)], (x, y, 0), poly=8, rot=pi / 8)
    lat('black', [(0, .12), (.6, .12)], (x, y, 0), 16)
    for s in (-1, 1):
        cbox('darkwood', (x + s * 1.02, y, 1.15), (.15, .15, 2.3), .015)
        cbox('stone', (x + s * 1.02, y, .10), (.34, .34, .2), .03)
        cbox('darkwood', (x + s * .82, y, 2.05), (.09, .09, .62), .01, (0, s * .75, 0))
    cbox('darkwood', (x, y, 2.28), (2.5, .16, .16), .02)
    cyl('wood', (x - .95, y, 1.52), (x + .95, y, 1.52), .085, seg=14)
    pipe('hemp', [(x + math.cos(a * 1.0) * .10 * 0 + (a / 40 - .3), y + math.cos(a) * .10, 1.52 + math.sin(a) * .10) for a in np.linspace(0, 40, 90)], .016, 5, 1)
    pipe('hemp', [(x + .4, y + .10, 1.52), (x + .4, y + .10, 1.1), (x + .38, y + .08, .98)], .014, 5, 3)
    lat('wood', [(0, 0), (.15, 0), (.19, .30), (.17, .30), (.14, .03), (0, .03)], (x + .38, y + .08, .62), 14)
    gable_roof(x, y, 2.4, 1.5, 2.36, .62, .38, .12, sp=.26, side_over=.28, rafters=False)
    solid(x - .85, x + .85, y - .85, y + .85, .84)
    for s in (-1, 1):
        solid(x + s * 1.02 - .1, x + s * 1.02 + .1, y - .1, y + .1, 2.3)


def moon_gate_wall(x0, x1, y, cx, h=2.9, r=1.45, th=.44):
    """带月洞门的隔墙"""
    prof = [(x0, 0), (x1, 0), (x1, h), (x0, h)]
    o = prism([(a, b) for a, b in prof], th, None, 0)          # prism: (y,z)->沿 X
    o.data.transform(Matrix(((0, 1, 0, 0), (1, 0, 0, y), (0, 0, 1, 0), (0, 0, 0, 1))))
    o.data.flip_normals()
    zc = 1.28
    c = lathe([(0, -1), (r, -1), (r, 1), (0, 1)], None, 56, 'Y', (cx, y, zc))
    boolean(o, c)
    boolean(o, box(cx, y, -.1, 1.36, 2, .9, None, 0))
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.to_mesh(o.data)
    bm.free()
    addmesh('plaster', o, smooth=False)
    # 门圈
    pts = [(cx + math.cos(a) * (r + .06), y, zc + math.sin(a) * (r + .06)) for a in np.linspace(-1.02, pi + 1.02, 30)]
    for s in (-1, 1):
        pipe('stone', [(p[0], y + s * (th / 2), p[2]) for p in pts], .10, 8, 1)
    for a, b in ((x0, cx - r * .72), (cx + r * .72, x1)):
        cbox('brick', ((a + b) / 2, y, .36), (abs(b - a), th + .08, .72), .02)
        solid(a if a == x0 else a + .25, b if b == x1 else b - .25, y - th / 2, y + th / 2, h)
    for s in (-1, 1):
        solid(cx + s * (r - .22) - .22, cx + s * (r - .22) + .22, y - th / 2, y + th / 2, .75)
    solid(cx - r, cx + r, y - th / 2, y + th / 2, h, 2.45)
    tile_cap(x0, y, x1, y, h, .52)


# ================================================================== 组装
def ground():
    n = 60
    H = 60.0
    # 铺装区（中央）与泥地
    grid('paving', lambda u, t: np.array([-14 + 41 * u, -30 + 52 * t, 0.0]), 20, 26)
    grid('paving', lambda u, t: np.array([-27 + 13 * u, -13.2 + 35.2 * t, 0.0]), 7, 18)
    grid('dirt', lambda u, t: np.array([-27 + 13 * u, -30 + 16.8 * t, 0.0]), 8, 10)
    # 四周泥地：四块，略有起伏，墙外抬升
    def z_(x, y):
        e = max(0, max(abs(x), abs(y)) - 37)
        q = float(fbm(np.array([x]), np.array([y]), np.array([0.0]), .12, 3, 3)[0])
        return -.02 + min(1, e / 6) * (.7 + q * 1.6)
    for x0, x1, y0, y1, nu, nv in ((-70, 70, 22, 70, 60, 22), (-70, 70, -70, -30, 60, 20), (-70, -27, -30, 22, 20, 24), (27, 70, -30, 22, 20, 24)):
        grid('dirt', lambda u, t: np.array([x0 + (x1 - x0) * u, y0 + (y1 - y0) * t, z_(x0 + (x1 - x0) * u, y0 + (y1 - y0) * t)]), nu, nv)
    # 路缘石
    for (a, b, c, d) in ((-27, -30, 27, -30), (-27, 22, 27, 22), (-27, -30, -27, 22), (27, -30, 27, 22)):
        L = math.hypot(c - a, d - b)
        m = int(L / 1.15)
        for i in range(m):
            t = (i + .5) / m
            x, y = a + (c - a) * t, b + (d - b) * t
            if (abs(y - 22) < .1 and abs(x) < 9) or (x < -14 and y < -13.2):
                continue
            hz = abs(d - b) < .1
            cbox('stone', (x + R.normal(0, .015), y + R.normal(0, .015), .02 + R.normal(0, .012)), (L / m - .03, .30, .16) if hz else (.30, L / m - .03, .16), .02, (0, 0, R.normal(0, .012)))
    # 神道：中轴大石板
    for i in range(13):
        cbox('stone', (0, -27.5 + i * 3.0, .0), (2.9, 2.94, .05), .015, (0, 0, R.normal(0, .003)))


def hall():
    """正堂：五间敞厅，月台、石阶、供桌、停棺"""
    cx, cy, W_, D_ = 0, 28.2, 23.0, 10.6
    zf = .32
    x0, x1, y0, y1 = cx - W_ / 2 - 1.0, cx + W_ / 2 + 1.0, cy - D_ / 2 - 1.5, cy + D_ / 2 + .5
    # 台基：条石镶边 + 方砖
    grid('paving', lambda u, t: np.array([x0 + .3 + (x1 - x0 - .6) * u, y0 + .3 + (y1 - y0 - .6) * t, zf]), 14, 8)
    for a, b, c, d in ((x0, y0, x1, y0), (x0, y1, x1, y1), (x0, y0, x0, y1), (x1, y0, x1, y1)):
        L = math.hypot(c - a, d - b)
        m = int(L / 1.6)
        for i in range(m):
            t = (i + .5) / m
            hz = abs(d - b) < .1
            cbox('stone', (a + (c - a) * t, b + (d - b) * t, zf / 2 + .005), (L / m - .015, .62, zf + .01) if hz else (.62, L / m - .015, zf + .01), .025)
    solid(x0 - .3, x1 + .3, y0 - .3, y1 + .3, zf)
    for i in range(2):
        cbox('stone', (cx, y0 - .48 - i * .36, (zf - .12 - i * .11) / 2), (7.6, .40, zf - .12 - i * .11), .02)
    for s in (-1, 1):
        cbox('stone', (cx + s * 4.05, y0 - .62, .15), (.40, 1.15, .30), .03, (.10, 0, 0))
    zc = 4.6
    xs = [-11.2, -6.9, -2.55, 2.55, 6.9, 11.2]
    fy, by = cy - D_ / 2, cy + D_ / 2
    for x in xs:
        column(cx + x, fy, zf, zc, .24)
    for x in xs[1:-1]:
        column(cx + x, fy + 3.4, zf, zc + .9, .22)
    # 额枋、斗拱、匾
    for a, b in zip(xs, xs[1:]):
        m = (a + b) / 2
        cbox('lacquer', (cx + m, fy, zc - .30), (b - a - .3, .20, .46), .02)
        cbox('darkwood', (cx + m, fy, zc - .72), (b - a - .3, .14, .20), .015)
        for s, e in ((a, 1), (b, -1)):       # 雀替
            pts = [(0, 0), (.95, 0), (.80, -.10), (.55, -.14), (.42, -.26), (.22, -.30), (.12, -.46), (0, -.50)]
            v = [(cx + s + e * (.22 + px), fy + d, zc - .82 + pz) for d in (-.04, .04) for px, pz in pts]
            k = len(pts)
            F = [tuple(range(k)), tuple(range(k, 2 * k))[::-1]] + [((i + 1) % k, i, k + i, k + (i + 1) % k) for i in range(k)]
            A.add('gold', v, F if e > 0 else [f[::-1] for f in F])
        nb = max(1, int((b - a) / 1.5))
        for i in range(nb + 1):
            if i == nb and b != xs[-1]:
                continue
            bracket(cx + a + (b - a) * i / nb, fy, zc - .06, 'x')
    cbox('lacquer', (cx, fy, zc + .44), (W_ + .6, .24, .22), .02)
    # 墙：后墙与山墙
    wall(cx - W_ / 2, by, cx + W_ / 2, by, zc + .5, .42, 1.0, zf)
    for s in (-1, 1):
        wall(cx + s * W_ / 2, fy, cx + s * W_ / 2, by, zc + .3, .42, 1.0, zf)
        # 山尖
        q = [(fy - .2, zc + .75), (by + .2, zc + .75), (cy, zc + 3.55)]
        v = [(cx + s * W_ / 2 + d, y, z) for d in (-.2, .2) for y, z in q]
        A.add('plaster', v, [(0, 1, 2), (5, 4, 3), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)] if True else [])
    # 梁架
    for x in xs:
        cbox('darkwood', (cx + x, cy, zc + .40), (.26, D_, .36), .03)
        cbox('darkwood', (cx + x, cy, zc + 1.45), (.22, D_ * .62, .30), .03)
        for y in (-D_ * .30, D_ * .30):
            cbox('darkwood', (cx + x, cy + y, zc + .92), (.20, .20, .78), .02)
        cbox('darkwood', (cx + x, cy, zc + 2.3), (.18, .18, 1.5), .02)
    for y, z in ((0, 3.05), (D_ * .30, 1.72), (-D_ * .30, 1.72), (D_ * .49, .66), (-D_ * .49, .66)):
        cyl('darkwood', (cx - W_ / 2 - .8, cy + y, zc + z), (cx + W_ / 2 + .8, cy + y, zc + z), .13, seg=10)
    gable_roof(cx, cy, W_, D_, zc + .66, 3.45, 1.55, .62, side_over=1.15)
    # 梢间隔扇（两端各一间封闭）
    for s in (-1, 1):
        a, b = s * 6.9 + s * .24, s * 11.2 - s * .24
        for i in range(4):
            u = a + (b - a) * (i + .5) / 4
            lattice((cx + u, fy, zf), abs(b - a) / 4 - .02, zc - 1.15 - zf + .3, (0, -1, 0), lit=1)
        solid(min(cx + a, cx + b), max(cx + a, cx + b), fy - .08, fy + .08, zc)
        light((cx + s * 9.0, fy + 1.6, 2.4), CAND, 70, .4, 'inner')
        # 梢间隔断
        cbox('plaster', (cx + s * 6.9, fy + 1.7 + 2.6, zf + 2.2), (.16, 5.4 - .1, 4.4), .01)
        solid(cx + s * 6.9 - .1, cx + s * 6.9 + .1, fy + 1.6, by, zc)
    # 匾与楹联
    cbox('darkwood', (cx, fy - .52, zc - .52), (3.0, .10, 1.52), .03, (.20, 0, 0))
    quad('pl_yizhuang', (cx, fy - .582, zc - .532), 2.78, 1.32, (0, -1, -.20))
    for s, m in ((-1, 'pl_l1'), (1, 'pl_l2')):
        cbox('darkwood', (cx + s * 2.55, fy - .29, zf + 1.98), (.46, .06, 2.72), .02)
        quad(m, (cx + s * 2.55, fy - .325, zf + 1.98), .42, 2.62, (0, -1, 0))
    # 供桌、牌位、烛台
    ay = by - 1.6
    cbox('lacquer', (cx, ay, zf + 1.02), (4.4, .95, .09), .02)
    cbox('lacquer', (cx, ay - .42, zf + .88), (4.2, .05, .20), .01)
    for sx in (-2.05, 2.05):
        for sy in (-.38, .38):
            cbox('lacquer', (cx + sx, ay + sy, zf + .50), (.12, .12, 1.0), .015)
    grid('redcloth', lambda u, t: np.array([cx - 1.5 + 3.0 * u, ay - .49 - .02 * math.sin(u * 40), zf + 1.075 - t * .72 + .015 * math.sin(u * 23)]), 40, 5)
    solid(cx - 2.2, cx + 2.2, ay - .5, ay + .5, zf + 1.05)
    for tier in range(3):
        cbox('darkwood', (cx, by - .75 + tier * .16, zf + 1.35 + tier * .42), (4.6 - tier * .5, .34, .06), .01)
        cbox('darkwood', (cx, by - .60 + tier * .16, zf + 1.15 + tier * .42), (4.6 - tier * .5, .05, .42), .01)
        m = 9 - tier * 2
        for i in range(m):
            x = cx + (i - (m - 1) / 2) * .44
            y = by - .80 + tier * .16
            z = zf + 1.38 + tier * .42
            cbox('darkwood', (x, y, z + .025), (.17, .11, .05), .008)
            cbox('lacquer', (x, y, z + .18), (.115, .025, .28), .008)
            quad('tablet', (x, y - .0135, z + .18), .085, .24, (0, -1, 0))
    for i, x in enumerate((-1.75, -1.35, 1.35, 1.75)):
        z = zf + 1.065
        lat('bronze', [(0, 0), (.075, 0), (.08, .02), (.025, .045), (.02, .20), (.045, .22), (.05, .235), (0, .235)], (cx + x, ay, z), 16)
        h = .20 + .05 * (i % 2)
        cyl('candle', (cx + x, ay, z + .235), (cx + x, ay, z + .235 + h), .021, seg=10)
        light((cx + x, ay, z + .27 + h), CAND, 40, .03, 'candle')
    lat('bronze', [(0, 0), (.13, 0), (.16, .08), (.17, .16), (.14, .20), (.15, .22), (.12, .22), (.12, .12), (0, .12)], (cx, ay - .12, zf + 1.065), 24)
    # 堂内停棺
    for x, y, l in ((-4.7, cy + 1.2, 0), (4.7, cy + 1.2, 1), (-4.7, cy - 2.0, 0)):
        coffin(cx + x, y, pi / 2 * 0 + (0 if x < 0 else .05), zf, l)
    # 白幡
    for x in (-5.6, -3.7, 3.7, 5.6):
        for y in (cy - 1.0, cy + 2.6):
            L = 2.4 + R.uniform(-.4, .3)
            a = R.uniform(0, 6)
            for fl in (False, True):
                grid('cloth', lambda u, t: np.array([cx + x + (u - .5) * .62 + .03 * math.sin(t * 4 + a), y + .05 * math.sin(t * 5 + a + u), zc + .2 - t * L + .05 * math.sin(u * 3.14)]), 4, 12, flip=fl)
    for x in (-3.4, 3.4):
        hang_lantern((cx + x, cy + .2, zc + .35), white=True, s=1.0, drop=1.1)
    # 檐下灯笼
    for x in (-9.0, -4.7, 4.7, 9.0):
        hang_lantern((cx + x, fy - .95, zc + .15), white=abs(x) < 6, s=1.15, drop=.55)
    boxes.append([x0, y0 - 1, zc + .3, x1, y1 + 1, zc + 4, 'cam'])


def wing(cx, cy, W_, D_, face, lit=(1, 0, 1), doors=True):
    """厢房：face=1 朝东，-1 朝西；屋脊沿 Y"""
    zf, zc = .22, 3.5
    x0, x1 = cx - D_ / 2, cx + D_ / 2
    y0, y1 = cy - W_ / 2, cy + W_ / 2
    fx = x1 if face > 0 else x0
    bx = x0 if face > 0 else x1
    px = fx + face * 1.7
    cbox('stone', ((bx + px) / 2 + face * .1, cy, zf / 2), (abs(px - bx) + .5, W_ + 1.0, zf), .03)
    solid(min(bx, px + face * .3), max(bx, px + face * .3), y0 - .5, y1 + .5, zf)
    n = 4
    ys = np.linspace(y0 + .1, y1 - .1, n + 1)
    for y in ys:
        column(px, y, zf, zc, .17)
        cbox('darkwood', ((px + bx) / 2, y, zc + .18), (abs(px - bx), .20, .28), .02)
    for a, b in zip(ys, ys[1:]):
        m = (a + b) / 2
        cbox('lacquer', (px, m, zc - .20), (.16, b - a - .3, .34), .02)
        for i in range(3):
            bracket(px, a + (b - a) * (i + .5) / 3, zc - .06, 'y')
        k = list(ys).index(a)
        if doors and k in (1, 2):
            for i in range(4):
                u = a + .2 + (b - a - .4) * (i + .5) / 4
                lattice((fx, u, zf), (b - a - .4) / 4 - .02, zc - .75, (face, 0, 0), lit=lit[k % len(lit)])
        else:
            wall(fx, a, fx, b, 1.15, .30, .9, zf, solid_=False)
            for i in range(3):
                u = a + .35 + (b - a - .7) * (i + .5) / 3
                lattice((fx, u, zf + 1.15), (b - a - .7) / 3 - .02, zc - 1.9, (face, 0, 0), lit=lit[k % len(lit)], low=.02)
            for u in (a + .17, b - .17):
                cbox('plaster', (fx, u, zf + 2.2), (.28, .36, 2.2), .01)
        cbox('plaster', (fx, m, zc - .35), (.26, b - a, .9), .01)
        if lit[k % len(lit)]:
            light((fx - face * 1.0, m, 2.0), CAND, 46, .35, 'inner')
    solid(min(fx, bx), max(fx, bx), y0, y1, zc)
    wall(bx, y0, bx, y1, zc + .3, .34, .9, zf, solid_=False)
    for y in (y0, y1):
        wall(min(bx, fx), y, max(bx, fx), y, zc + .3, .34, .9, zf, solid_=False)
        q = [(min(bx, px), zc + .3), (max(bx, px), zc + .3), ((bx + px) / 2, zc + 2.45)]
        v = [(x, y + d, z) for d in (-.17, .17) for x, z in q]
        A.add('plaster', v, [(0, 1, 2), (5, 4, 3), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)])
    gable_roof((bx + px) / 2, cy, W_, abs(px - bx), zc + .36, 2.35, .95, .38, 'y', side_over=.6)
    boxes.append([min(bx, px) - 1, y0 - .6, zc + .2, max(bx, px) + 1, y1 + .6, zc + 2.8, 'cam'])
    hang_lantern((px + face * .55, ys[1], zc + .05), False, .85, .35)
    hang_lantern((px + face * .55, ys[-2], zc + .05), False, .85, .35)


def shed(cx, cy, W_=15, D_=7.5):
    """停尸棚：草木棚架，成排棺木"""
    zc = 3.1
    for x in (-D_ / 2, D_ / 2):
        for i in range(4):
            y = cy - W_ / 2 + W_ * i / 3
            cbox('stone', (cx + x, y, .10), (.42, .42, .20), .03)
            cyl('wood', (cx + x, y, .15), (cx + x + R.normal(0, .03), y + R.normal(0, .03), zc), .125, .105, 10, n=3)
            solid(cx + x - .16, cx + x + .16, y - .16, y + .16, zc)
    for x in (-D_ / 2, D_ / 2):
        cyl('wood', (cx + x, cy - W_ / 2 - .7, zc), (cx + x, cy + W_ / 2 + .7, zc), .10, seg=9)
    for i in range(4):
        y = cy - W_ / 2 + W_ * i / 3
        cyl('wood', (cx - D_ / 2 - .5, y, zc + .06), (cx + D_ / 2 + .5, y, zc + .06), .09, seg=9)
        cyl('wood', (cx, y, zc), (cx, y, zc + 1.5), .07, seg=8)
    gable_roof(cx, cy, W_, D_, zc + .16, 1.65, .8, .14, 'y', side_over=.7, rafters=True)
    k = 0
    for i in range(5):
        y = cy - 5.9 + i * 2.95
        for x in (-1.75, 1.75):
            k += 1
            if k in (4,):
                continue
            coffin(cx + x, y, pi / 2 + R.normal(0, .05), 0, 1 if k in (3, 8) else 0)
            if k in (1, 6, 9):
                coffin(cx + x + R.normal(0, .05), y, pi / 2 + R.normal(0, .08), 1.24, 0, trestle=False, fu=False, sc=.96)
    hang_lantern((cx - D_ / 2 - .3, cy, zc + .1), True, .9, .2)
    boxes.append([cx - D_ / 2 - 1, cy - W_ / 2 - .6, zc + .1, cx + D_ / 2 + 1, cy + W_ / 2 + .6, zc + 2, 'cam'])


def gatehouse(y=-34.6):
    W_, D_ = 9.0, 4.2
    zc = 4.3
    for x in (-3.9, -1.75, 1.75, 3.9):
        column(x, y + D_ / 2, 0, zc, .21)
    for a, b in ((-3.9, -1.75), (-1.75, 1.75), (1.75, 3.9)):
        cbox('lacquer', ((a + b) / 2, y + D_ / 2, zc - .24), (b - a - .3, .18, .40), .02)
        for i in range(2):
            bracket(a + (b - a) * (i + .5) / 2, y + D_ / 2, zc - .06, 'x')
    wall(-W_ / 2, y, -1.9, y, zc + .2, .5, 1.0)
    wall(1.9, y, W_ / 2, y, zc + .2, .5, 1.0)
    cbox('plaster', (0, y, zc - .35), (3.9, .5, 1.1), .01)
    # 板门：铜钉 + 铺首
    for s in (-1, 1):
        for i in range(5):
            cbox('lacquer', (s * (.18 + i * .345), y + .10, 1.82), (.335, .10, 3.5), .008)
        for j in range(6):
            for i in range(4):
                px, pz = s * (.30 + i * .42), .45 + j * .55
                lat('gold', [(0, .035), (.02, .03), (.035, .012), (.04, 0)][::-1], (0, 0, 0), 10)
                D = A.d['gold']
                v = D['v'][-1]
                D['v'][-1] = np.stack([v[:, 0] + px, v[:, 2] + y + .15, v[:, 1] + pz], 1)
                nf = 30
                for q in range(len(D['f']) - nf, len(D['f'])):
                    D['f'][q] = D['f'][q][::-1]
        lat('bronze', [(0, .06), (.08, .05), (.12, .02), (.13, 0)][::-1], (0, 0, 0), 16)
        D = A.d['bronze']
        v = D['v'][-1]
        D['v'][-1] = np.stack([v[:, 0] + s * .30, v[:, 2] + y + .15, v[:, 1] + 1.75], 1)
        for q in range(len(D['f']) - 48, len(D['f'])):
            D['f'][q] = D['f'][q][::-1]
        pipe('bronze', [(s * .30 + math.cos(a) * .10, y + .20, 1.66 + math.sin(a) * .10) for a in np.linspace(0, 6.28, 16, False)], .014, 6, 1, closed=True)
        quad('fu1', (s * .95, y + .158, 2.05), .42, 1.05, (0, 1, 0))
    solid(-2.1, 2.1, y - .3, y + .3, zc)
    cbox('darkwood', (0, y + D_ / 2 + .46, zc - .42), (2.9, .09, 1.12), .02, (-.20, 0, 0))
    quad('pl_luoxia', (0, y + D_ / 2 + .518, zc - .432), 2.7, .98, (0, 1, -.20))
    gable_roof(0, y + .3, W_, D_ + .4, zc + .42, 2.2, 1.2, .52, side_over=.8)
    for x in (-2.85, 2.85):
        hang_lantern((x, y + D_ / 2 + .75, zc + .15), False, 1.05, .35)
    boxes.append([-5.5, y - 2, zc, 5.5, y + 4, zc + 3, 'cam'])


def pavilion(cx, cy, s=2.5):
    """钟亭：攒尖顶、铜钟"""
    zf, zc = .30, 3.5
    cbox('stone', (cx, cy, zf / 2), (s * 2 + 1.7, s * 2 + 1.7, zf), .035)
    cbox('stone', (cx, cy, .06), (s * 2 + 2.6, s * 2 + 2.6, .13), .03)
    solid(cx - s - .85, cx + s + .85, cy - s - .85, cy + s + .85, zf)
    for a in (-1, 1):
        for b in (-1, 1):
            column(cx + a * s, cy + b * s, zf, zc, .19)
    for a in (-1, 1):
        cbox('lacquer', (cx, cy + a * s, zc - .22), (s * 2 - .3, .17, .36), .02)
        cbox('lacquer', (cx + a * s, cy, zc - .22), (.17, s * 2 - .3, .36), .02)
        for i in range(3):
            u = -s + 2 * s * (i + .5) / 3
            bracket(cx + u, cy + a * s, zc - .06, 'x')
            bracket(cx + a * s, cy + u, zc - .06, 'y')
        # 坐凳栏杆（留南北通道）
        cbox('wood', (cx + a * s, cy, zf + .46), (.36, s * 2 - .4, .06), .012)
        for i in range(9):
            cbox('darkwood', (cx + a * s, cy - s + .35 + i * (2 * s - .7) / 8, zf + .23), (.05, .05, .42), .006)
        solid(cx + a * s - .2, cx + a * s + .2, cy - s, cy + s, zf + .5)
    ez = zc + .36
    hw = s + 1.35
    rise = 2.5
    L = math.hypot(hw, rise)
    for k in range(4):
        c_, s_ = [(1, 0), (0, 1), (-1, 0), (0, -1)][k]
        def P(x, t, c_=c_, s_=s_):
            w = hw * (1 - t) + .05
            u = min(1.2, abs(x) / max(w, .05))
            px, py = x, -(hw * (1 - t) + .05) * (1 + .04 * u ** 4 * (1 - t))
            z = ez + rise * (.45 * t + .55 * t * t) + .62 * u ** 4 * (1 - t) ** 2.4
            return np.array([cx + px * c_ - py * s_, cy + px * s_ + py * c_, z])
        xs = np.linspace(-hw, hw, int(2 * hw / .26) + 1)
        roof_panel(P, xs, lambda x: max(.0, 1 - abs(x) / (hw + .05)), L, flip=True)
        grid('darkwood', lambda a, b: P((a * 2 - 1) * (hw * (1 - b) + .05), b) + np.array([0, 0, -.09]), 12, 8, flip=True)
        for x in np.arange(-hw + .2, hw - .1, .34):
            tm = min(.32, 1 - abs(x) / hw)
            if tm > .06:
                cyl('darkwood', P(x, .01) + np.array([0, 0, -.14]), P(x, tm) + np.array([0, 0, -.14]), .04, seg=6)
        pts = [P(hw * (1 - t) + .05, t) + np.array([0, 0, .09]) for t in np.linspace(0, .97, 9)]
        pipe('tile', pts, .1, 8, 2)
        o = (pts[0] - pts[1]) / np.linalg.norm(pts[0] - pts[1])
        pipe('tile', [pts[0], pts[0] + o * .16 + [0, 0, .12], pts[0] + o * .20 + [0, 0, .34]], .05, 7, 3, r_fn=lambda t: .09 * (1 - t) + .012)
        grid('lacquer', lambda a, b: P((a * 2 - 1) * hw, 0) + np.array([0, 0, -.02 - .12 * b]), 16, 1, flip=True, smooth=False)
    lat('tile', [(.30, 0), (.32, .10), (.20, .16), (.16, .26), (.26, .40), (.28, .54), (.18, .70), (.07, .80), (.05, .98), (0, 1.06)], (cx, cy, ez + rise - .08), 20)
    # 大铜钟
    z = zc - .35
    cbox('darkwood', (cx, cy, zc - .05), (s * 2, .24, .26), .02)
    lat('bronze', [(.66, -1.62), (.70, -1.60), (.67, -1.50), (.62, -1.30), (.57, -.90), (.53, -.50), (.45, -.26), (.28, -.12), (0, -.08)], (cx, cy, z), 44)
    lat('bronze', [(0, -.30), (.40, -.40), (.50, -.90), (.58, -1.5), (.66, -1.62)], (cx, cy, z), 30)
    for zz, r in ((-1.38, .645), (-1.02, .595), (-.58, .548)):
        pipe('bronze', [(cx + math.cos(a) * r, cy + math.sin(a) * r, z + zz) for a in np.linspace(0, 6.28, 28, False)], .017, 6, 1, closed=True)
    for i in range(4):
        for j in range(9):
            a = i * pi / 2 + (j % 3 - 1) * .20 + pi / 4
            r = .575
            A_ = np.array([cx + math.cos(a) * r, cy + math.sin(a) * r, z - .72 - (j // 3) * .10])
            cyl('bronze', A_, A_ + np.array([math.cos(a), math.sin(a), 0]) * .035, .022, .012, 7)
    pipe('bronze', [(cx - .13, cy, z - .10), (cx - .14, cy, z + .06), (cx, cy, z + .14), (cx + .14, cy, z + .06), (cx + .13, cy, z - .10)], .045, 9, 4)
    solid(cx - .55, cx + .55, cy - .55, cy + .55, 3.4, 1.15)
    hang_lantern((cx + s, cy - s - .55, zc + .1), True, .8, .15)
    boxes.append([cx - hw, cy - hw, zc + .2, cx + hw, cy + hw, zc + 3.2, 'cam'])


def perimeter():
    E = 36.3
    H = 3.7
    def seg_(x0, y0, x1, y1):
        wall(x0, y0, x1, y1, H, .60, 1.1)
        tile_cap(x0, y0, x1, y1, H, .66)
    seg_(-E, E, E, E)
    seg_(-E, -E, -E, E)
    seg_(E, -E, E, E)
    seg_(-E, -E, -4.5, -E)
    seg_(4.5, -E, E, -E)
    for i in range(9):
        t = -E + 2 * E * i / 8
        for x, y in ((t, E - .38), (-E + .38, t), (E - .38, t)):
            cbox('brick', (x, y, H / 2), (.62, .30, H) if abs(y) > E - 1 else (.30, .62, H), .02)


def dressing():
    burner(0, 6.0)
    for x, y in ((-9.5, 13.5), (9.5, 13.5), (-9.5, -4.0), (9.5, -4.0), (-6.0, -21.0), (6.0, -21.0)):
        stone_lantern(x, y)
    lion(-5.6, 19.0, 0, True)
    lion(5.6, 19.0, 0, False)
    # 院中散落的棺木（掩体）
    for x, y, r, l in ((-14.5, 8.5, .5, 1), (15.5, -1.5, 1.9, 0), (-5.5, -11.0, 1.2, 0), (6.5, 10.5, -.35, 1), (20.0, -22.0, .4, 0), (-20.5, 16.5, 1.45, 0)):
        coffin(x, y, r, 0, l)
    # 坟地（西南）
    k = 0
    for i in range(4):
        for j in range(3):
            x, y = -32.5 + i * 5.0 + R.normal(0, .5), -31.0 + j * 5.4 + R.normal(0, .4)
            if (i, j) in ((3, 0),):
                continue
            k += 1
            grave(x, y, R.normal(0, .22), R.uniform(.82, 1.15), k)
    moon_gate_wall(-36, -14.0, -13.2, -20.5)
    wall(-14.0, -13.2, -14.0, -22.0, 1.25, .40, .8)
    tile_cap(-14.0, -13.2, -14.0, -22.0, 1.25, .46)
    # 断墙
    for i in range(6):
        cbox('brick', (-14.0 + R.normal(0, .3), -23.0 - i * .55, .12 + R.uniform(0, .1)), (.3, .5, .22), .02, (R.normal(0, .3), R.normal(0, .3), R.uniform(0, 3)))
    tree(-23.0, -23.5, 8.6, .42, 4, 1.05, 12)
    tree(27.5, -27.0, 9.5, .50, 9, 1.0, 16)
    tree(29.0, 27.5, 8.2, .40, 14, 1.0, 10)
    tree(-19.5, 27.0, 7.4, .34, 21, 1.0, 6)
    well(21.5, -12.5)
    pavilion(-17.5, -2.5)
    # 立杆灯笼：照亮院中几处暗角
    for x, y, w_ in ((-24.5, -11.0, True), (17.5, -20.5, False), (24.3, 21.0, True), (2.6, -29.0, True), (-31.0, -28.6, True)):
        cyl('wood', (x, y, 0), (x, y, 3.3), .065, .05, 9)
        cbox('stone', (x, y, .12), (.4, .4, .26), .03)
        cbox('wood', (x + .32, y, 3.12), (.95, .06, .07), .01)
        hang_lantern((x + .68, y, 3.1), w_, .9, .12)
        solid(x - .12, x + .12, y - .12, y + .12, 3.3)
    # 杂物
    crate(13.5, 17.6, 0, 1.2, .9, .85, .2)
    crate(14.9, 17.9, 0, .9, .9, .80, -.3)
    crate(13.9, 17.7, .88, .85, .75, .65, .5)
    crate(-24.0, -9.4, 0, 1.25, .95, .85, 1.1)
    crate(-22.6, -9.9, 0, .95, .85, .75, .3)
    crate(24.0, -4.6, 0, 1.2, .95, .85, -.2)
    crate(24.1, -4.7, .88, .9, .8, .65, .35)
    crate(10.5, -26.5, 0, 1.3, .95, .9, .1)
    cart(17.5, 7.0, .9)
    cart(-11.0, -27.0, -1.1)
    for x, y, s, l in ((12.2, 16.8, 1.0, True), (-13.0, 17.5, 1.15, False), (-12.0, 18.0, .85, True), (24.2, -14.6, 1.0, True), (23.4, -15.3, .8, True), (-24.5, 18.6, 1.1, True), (25.0, 18.4, 1.1, False), (-8.8, -31.0, 1.0, True), (9.0, -31.2, 1.1, True), (-23.6, 14.0, .9, True)):
        jar(x, y, s, l)
    # 碎瓦与落石
    for i in range(130):
        x, y = R.uniform(-34, 34), R.uniform(-34, 24)
        if R.random() < .55 and abs(x) < 22:
            x = math.copysign(R.uniform(22, 33), x)
        s = R.uniform(.05, .16)
        cbox('tile' if R.random() < .5 else 'stone', (x, y, s * .2), (s * 1.6, s, s * .5), s * .12, (R.normal(0, .2), R.normal(0, .2), R.uniform(0, 3)))
    # 绳幡：牵着符纸的长绳
    def fustring(a, b, sag, n):
        a, b = np.array(a, float), np.array(b, float)
        P = lambda t: a + (b - a) * t + np.array([0, 0, -sag * 4 * t * (1 - t)])
        pipe('hemp', [P(t) for t in np.linspace(0, 1, 12)], .009, 5, 1)
        d = (b - a) / np.linalg.norm(b - a)
        nn = np.array([-d[1], d[0], 0])
        for i in range(n):
            t = (i + .5) / n
            c = P(t) + np.array([0, 0, -.21])
            w = R.normal(0, .25)
            quad('fu1', c, .15, .38, nn + d * w, two=True)
    fustring((-9.5, 13.5, 2.3), (-15.0, 0.0, 3.6), .5, 14)
    fustring((9.5, 13.5, 2.3), (20.4, 8.0, 3.2), .5, 11)
    fustring((-6.9, 22.8, 4.2), (-9.5, 13.5, 2.35), .35, 10)
    fustring((6.9, 22.8, 4.2), (9.5, 13.5, 2.35), .35, 10)
    fustring((21.5, -11.5, 2.6), (26.5, -26, 3.8), .7, 14)


reset()
ground()
perimeter()
hall()
wing(-30.2, 6.5, 19.0, 6.6, 1, (0, 1, 0, 1))
shed(28.6, 8.0)
wing(30.4, -14.5 + 34.6, 9.0, 6.0, -1, (1, 0), doors=False) if False else None
gatehouse()
dressing()
E = 32.5
spawns += [(0, -31.0), (-6, -30.5), (6, -30.5), (-26, -20), (-31, -26), (-18, -30), (30, -31), (22, -31), (32, -20), (32, -4), (33, 18), (24, 20), (-33.5, 19), (-24, 21.5), (-32, -8.5), (12, 21), (-12, 21)]

args = argv()
objs_raw = A.build()
print('[level] tris', sum(tris(o) for o in objs_raw), 'boxes', len(boxes), 'lights', len(lights), flush=True)

# ------------------------------------------------------------------ 烘焙用材质（仅提供反照率与自发光）
ALB = dict(paving=(.13, .13, .12), dirt=(.09, .07, .05), brick=(.11, .11, .11), plaster=(.38, .35, .28), wood=(.14, .09, .06), darkwood=(.055, .034, .022), lacquer=(.16, .02, .012), stone=(.17, .17, .15),
           tile=(.06, .065, .07), bark=(.08, .06, .045), cloth=(.42, .38, .30), redcloth=(.28, .02, .015), coffin=(.055, .018, .012), gold=(.45, .28, .08), bronze=(.12, .09, .05), glaze=(.07, .04, .025), hemp=(.25, .19, .11), iron=(.05, .05, .05))
EMI = dict(lanternR=((1, .16, .04), 5), lanternW=((1, .62, .28), 6), paperlit=((1, .50, .18), 2.2), candle=((1, .6, .25), 6))
for o in objs_raw:
    m = o.data.materials[0]
    m.use_nodes = True
    p = m.node_tree.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value = (*ALB.get(m.name, (.2, .18, .15)), 1)
    p.inputs['Roughness'].default_value = .9
    if m.name in EMI:
        p.inputs['Emission Color'].default_value = (*EMI[m.name][0], 1)
        p.inputs['Emission Strength'].default_value = EMI[m.name][1]
for o in objs_raw:
    smooth_by_angle(o, 38) if o.data.materials[0].name in ('stone', 'coffin', 'bronze', 'plaster') else None

if '--preview' in args:
    for L_ in lights:
        l = link(bpy.data.objects.new('L', bpy.data.lights.new('L', 'POINT')))
        l.location = L_['p']
        l.data.color = L_['c']
        l.data.energy = L_['w'] * 2.0
        l.data.shadow_soft_size = L_['r']
    for nm, k in dict(top=dict(target=(0, 0, 0), dist=95, az=0, el=52, fov=48), hall=dict(target=(0, 24, 2.6), dist=27, az=8, el=6, fov=60), court=dict(target=(-8, -2, 2), dist=30, az=205, el=9, fov=65), gate=dict(target=(0, -34, 3), dist=20, az=160, el=8, fov=60), shed=dict(target=(27, 8, 1.5), dist=16, az=-70, el=8, fov=60), pav=dict(target=(-17, -2.5, 2.2), dist=14, az=40, el=8, fov=60)).items():
        preview(f'lv_{nm}.jpg', res=(1100, 640), samples=48, bg=.10, key=.5, **k)
    sys.exit()

# ------------------------------------------------------------------ 光照贴图
lm, no = [], []
for o in objs_raw:
    me = o.data
    if me.materials[0].name in NOLM:
        no.append(o)
        l = me.uv_layers.new(name='LM')
        l.data.foreach_set('uv', np.full(len(me.loops) * 2, .001, np.float32))
    else:
        lm.append(o)
        me.uv_layers.new(name='LM')
J = join([dup(o) for o in lm], 'lmjoin')
J.data.uv_layers.active = J.data.uv_layers['LM']
J.data.uv_layers['LM'].active_render = True
t0 = time.time()
activate(J)
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.0, area_weight=0.0, correct_aspect=True)
bpy.ops.uv.average_islands_scale()
bpy.ops.object.mode_set(mode='OBJECT')
# 墙外与地下看不到的面缩小
uv = J.data.uv_layers['LM']
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.uv.select_all(action='SELECT')
bpy.ops.uv.pack_islands(rotate=True, margin=.0006, shape_method='AABB', scale=True)
bpy.ops.object.mode_set(mode='OBJECT')
print('[level] LM unwrap', round(time.time() - t0, 1), 's', flush=True)
SZ = 4096
img = bpy.data.images.new('lm', SZ, SZ, float_buffer=True)
img.colorspace_settings.name = 'Non-Color'
s = bpy.context.scene
for L_ in lights:
    l = link(bpy.data.objects.new('L', bpy.data.lights.new('L', 'POINT')))
    l.location = L_['p']
    l.data.color = L_['c']
    l.data.energy = L_['w']
    l.data.shadow_soft_size = L_['r']
s.world.use_nodes = True
s.world.node_tree.nodes.clear()
for o in lm:
    o.hide_render = True
# 灯笼壳、糊纸不能挡住自己内部的灯
def setup(img):
    for sl in J.material_slots:
        t = sl.material.node_tree
        n = t.nodes.new('ShaderNodeTexImage')
        n.image = img
        for q in t.nodes:
            q.select = False
        n.select = True
        t.nodes.active = n
S0 = [o for o in lm if o.data.materials[0].name in EMI or o.data.materials[0].name in ('gold',)]
bm = bmesh.new()
# 用射线可见性做不到按材质区分，改为把这些材质设为对阴影光线透明
for m in ('lanternR', 'lanternW', 'paperlit', 'candle'):
    mt = bpy.data.materials.get(m)
    if not mt:
        continue
    t = mt.node_tree
    p = t.nodes['Principled BSDF']
    out = next(n for n in t.nodes if n.type == 'OUTPUT_MATERIAL')
    lp = t.nodes.new('ShaderNodeLightPath')
    tr = t.nodes.new('ShaderNodeBsdfTransparent')
    mx = t.nodes.new('ShaderNodeMixShader')
    t.links.new(lp.outputs['Is Shadow Ray'], mx.inputs[0])
    t.links.new(p.outputs[0], mx.inputs[1])
    t.links.new(tr.outputs[0], mx.inputs[2])
    t.links.new(mx.outputs[0], out.inputs[0])
setup(img)
s.cycles.samples = 384
s.cycles.use_denoising = False
s.cycles.sample_clamp_indirect = 3
s.cycles.max_bounces = 4
s.render.bake.use_pass_direct = True
s.render.bake.use_pass_indirect = True
s.render.bake.use_pass_color = False
activate(J)
t0 = time.time()
bpy.ops.object.bake(type='DIFFUSE', margin=6, use_clear=True)
P = pixels(img)[..., :3].copy()
print('[level] light bake', round(time.time() - t0, 1), 's max', P.max(), 'p99', np.percentile(P[::7, ::7], 99), flush=True)
np.save(os.path.join(PREVIEW, 'lm.npy'), P.astype(np.float16))
# AO（天光遮蔽）
for o in [o for o in s.objects if o.type == 'LIGHT']:
    bpy.data.objects.remove(o)
img2 = bpy.data.images.new('ao', 2048, 2048, float_buffer=False)
img2.colorspace_settings.name = 'Non-Color'
for sl in J.material_slots:
    for n in sl.material.node_tree.nodes:
        if n.type == 'TEX_IMAGE':
            n.image = img2
s.world.light_settings.distance = 5.0
s.cycles.samples = 128
bpy.ops.object.bake(type='AO', margin=4, use_clear=True)
Q = pixels(img2)[..., 0].copy()
np.save(os.path.join(PREVIEW, 'ao.npy'), Q.astype(np.float16))

# 顶点色 AO 给屋瓦 / 树皮
objs = []
for o in no:
    ca = o.data.color_attributes.new('ao', 'BYTE_COLOR', 'CORNER')
    o.data.color_attributes.active_color = ca
    activate(o)
    s.world.light_settings.distance = 1.2
    s.cycles.samples = 32
    bpy.ops.object.bake(type='AO', target='VERTEX_COLORS')
    objs.append(o)
for o in lm:
    bpy.data.objects.remove(o)
# 按材质拆回
activate(J)
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.separate(type='MATERIAL')
bpy.ops.object.mode_set(mode='OBJECT')
for o in list(bpy.context.selected_objects):
    m = o.data.materials[o.data.polygons[0].material_index]
    o.name = 'lv_' + m.name
    o.data.materials.clear()
    o.data.materials.append(m)
    o.data.polygons.foreach_set('material_index', np.zeros(len(o.data.polygons), np.int32))
    objs.append(o)
for o in objs:
    m = bpy.data.materials.new(o.name[3:] + '_x')
    nm = o.name[3:].split('.')[0]
    o.data.materials.clear()
    o.data.materials.append(m)
    m.name = 'M_' + nm
bpy.ops.object.select_all(action='DESELECT')
for o in objs:
    o.select_set(True)
path = os.path.join(OUT, 'level.glb')
bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', use_selection=True, export_yup=True, export_animations=False, export_vertex_color='ACTIVE', export_all_vertex_colors=False,
                          export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6, export_draco_position_quantization=15, export_draco_normal_quantization=10, export_draco_texcoord_quantization=14)
print('[export] level.glb', round(os.path.getsize(path) / 1e6, 2), 'MB', flush=True)
T3 = lambda p: [p[0], p[2], -p[1]]
json.dump(dict(
    boxes=[dict(a=[b[0], b[2], -b[4]], b=[b[3], b[5], -b[1]], cam=len(b) > 6) for b in boxes],
    lights=[dict(p=T3(l['p']), c=l['c'], w=l['w'], k=l['k']) for l in lights],
    spawns=[[x, 0, -y] for x, y in spawns]), open(os.path.join(OUT, 'level.json'), 'w'))
