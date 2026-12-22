"""真理斗僵尸 · 建模公共库（Blender 5 无界面运行）

坐标：Blender 里 X 右 / Y 前 / Z 上；导出 glTF 后变成 X 右 / -Z 前 / Y 上。
两套建模手段：
  1. Vol      —— numpy 有符号距离场雕刻 + OpenVDB 提面，做头、手、躯干等有机体
  2. prism / lathe / tube —— 带真实倒角的硬表面件，做枪械、建筑、器物
材质全部是程序节点，最后用 Cycles 烘焙成 basecolor / ORM / normal 贴图随 glb 导出。
"""
import bpy, bmesh, math, os, sys, time
import numpy as np
from mathutils import Vector, Matrix, Euler
import openvdb as vdb
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, 'public', 'models')
PREVIEW = os.environ.get('ZS_PREVIEW', os.path.join(ROOT, '.captures', 'blender'))
os.makedirs(OUT, exist_ok=True)
os.makedirs(PREVIEW, exist_ok=True)
pi = math.pi


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = 'CYCLES'
    bpy.ops.preferences.addon_enable(module='cycles')
    p = bpy.context.preferences.addons['cycles'].preferences
    p.compute_device_type = 'OPTIX'
    p.get_devices()
    for d in p.devices:
        d.use = d.type == 'OPTIX'
    s.cycles.device = 'GPU'
    s.cycles.samples = 48
    s.cycles.use_denoising = True
    s.view_settings.view_transform = 'AgX'
    s.world = bpy.data.worlds.new('w')


def link(o):
    bpy.context.scene.collection.objects.link(o)
    return o


def activate(o, others=()):
    bpy.ops.object.select_all(action='DESELECT')
    for q in others:
        q.select_set(True)
    o.select_set(True)
    bpy.context.view_layer.objects.active = o


def mesh_obj(name, verts, faces, mat=None, smooth=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
    me.update()
    o = link(bpy.data.objects.new(name, me))
    if mat:
        me.materials.append(mat)
    if smooth and len(faces):
        me.shade_smooth()
    return o


def from_bm(bm, name, mat=None, smooth=True):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = link(bpy.data.objects.new(name, me))
    if mat:
        me.materials.append(mat)
    if smooth:
        me.shade_smooth()
    return o


def apply_mods(o):
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    o.modifiers.clear()
    o.data = me
    return o


def bevel(o, w, seg=2, angle=35, apply=True):
    m = o.modifiers.new('b', 'BEVEL')
    m.width = w
    m.segments = seg
    m.limit_method = 'ANGLE'
    m.angle_limit = math.radians(angle)
    m.miter_outer = 'MITER_ARC'
    m.use_clamp_overlap = True
    if apply:
        apply_mods(o)
    return o


def smooth_by_angle(o, deg=40):
    activate(o)
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(deg))
    return o


def boolean(o, cutter, op='DIFFERENCE', keep=False):
    m = o.modifiers.new('bool', 'BOOLEAN')
    m.object = cutter
    m.operation = op
    m.solver = 'EXACT'
    apply_mods(o)
    if not keep:
        bpy.data.objects.remove(cutter)
    return o


def xf(o, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1)):
    s = (scale,) * 3 if isinstance(scale, (int, float)) else scale
    M = Matrix.LocRotScale(Vector(loc), Euler(rot), Vector(s))
    o.data.transform(M)
    if M.determinant() < 0:
        o.data.flip_normals()
    return o


def dup(o, name=None):
    n = o.copy()
    n.data = o.data.copy()
    n.name = name or o.name
    return link(n)


def mirror_x(o, name=None):
    n = dup(o, name)
    n.data.transform(Matrix.Scale(-1, 4, (1, 0, 0)))
    n.data.flip_normals()
    return n


def join(objs, name):
    objs = [o for o in objs if o]
    activate(objs[0], objs)
    if len(objs) > 1:
        bpy.ops.object.join()
    objs[0].name = name
    objs[0].data.name = name
    return objs[0]


def delete(o):
    bpy.data.objects.remove(o)


# ------------------------------------------------------------------ 硬表面
def prism(pts, width, mat=None, bev=0.0008, x=0.0, seg=2, name='prism'):
    """侧视轮廓 pts=[(y,z)...]，沿 X 拉伸 width，居中于 x。"""
    bm = bmesh.new()
    a = [bm.verts.new((x - width / 2, p[0], p[1])) for p in pts]
    b = [bm.verts.new((x + width / 2, p[0], p[1])) for p in pts]
    n = len(pts)
    bm.faces.new(a)
    bm.faces.new(b[::-1])
    for i in range(n):
        bm.faces.new((a[i], b[i], b[(i + 1) % n], a[(i + 1) % n]))
    o = from_bm(bm, name, mat)
    if bev:
        bevel(o, bev, seg)
    return smooth_by_angle(o)


def plate(pts, th, mat=None, bev=0.0005, z=0.0, name='plate', seg=2):
    """俯视轮廓 pts=[(x,y)...]，沿 Z 拉伸，居中于 z。"""
    o = prism(pts, th, None, 0, name=name)
    o.data.transform(Matrix(((0, 1, 0, 0), (0, 0, 1, 0), (1, 0, 0, z), (0, 0, 0, 1))))
    if mat:
        o.data.materials.append(mat)
    if bev:
        bevel(o, bev, seg)
    return smooth_by_angle(o)


def box(cx, cy, cz, sx, sy, sz, mat=None, bev=0.001, seg=2, rot=None, name='box'):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=bm.verts)
    o = from_bm(bm, name, mat)
    if bev:
        bevel(o, min(bev, min(sx, sy, sz) * 0.45), seg)
    smooth_by_angle(o)
    return xf(o, (cx, cy, cz), rot or (0, 0, 0))


def lathe(profile, mat=None, seg=48, axis='Y', at=(0, 0, 0), bev=0.0, name='lathe', close=True):
    """profile=[(r, t)...] 绕 axis 旋转，t 沿轴正向。"""
    bm = bmesh.new()
    rings = []
    for r, t in profile:
        if r < 1e-7:
            rings.append([bm.verts.new((0, 0, t))])
        else:
            rings.append([bm.verts.new((r * math.cos(2 * pi * i / seg), r * math.sin(2 * pi * i / seg), t)) for i in range(seg)])
    for a, b in zip(rings, rings[1:]):
        for i in range(seg):
            j = (i + 1) % seg
            if len(a) == 1 and len(b) == 1:
                continue
            if len(a) == 1:
                bm.faces.new((a[0], b[j], b[i]))
            elif len(b) == 1:
                bm.faces.new((a[i], a[j], b[0]))
            else:
                bm.faces.new((a[i], a[j], b[j], b[i]))
    if close:
        for r in (rings[0], rings[-1]):
            if len(r) > 2:
                bm.faces.new(r)
    o = from_bm(bm, name, mat)
    if bev:
        bevel(o, bev, 2)
    smooth_by_angle(o)
    if axis == 'Y':
        o.data.transform(Matrix.Rotation(-pi / 2, 4, 'X'))
    elif axis == 'X':
        o.data.transform(Matrix.Rotation(pi / 2, 4, 'Y'))
    return xf(o, at)


def catmull(pts, n=8, closed=False):
    P = [Vector(p) for p in pts]
    out = []
    m = len(P)
    g = (lambda i: P[i % m]) if closed else (lambda i: P[max(0, min(m - 1, i))])
    for i in range(m if closed else m - 1):
        a, b, c, d = g(i - 1), g(i), g(i + 1), g(i + 2)
        for k in range(n):
            t = k / n
            out.append(0.5 * ((2 * b) + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    if not closed:
        out.append(P[-1].copy())
    return out


def tube(pts, r, mat=None, seg=12, smooth_n=6, closed=False, name='tube', cap=True, flat=1.0, r_fn=None, up=None):
    """沿曲线扫掠圆管。r_fn(t) 可变半径，flat 压扁系数。"""
    P = catmull(pts, smooth_n, closed) if smooth_n else [Vector(p) for p in pts]
    n = len(P)
    bm = bmesh.new()
    rings = []
    T0 = (P[1] - P[0]).normalized()
    Nn = Vector(up) if up else (Vector((0, 0, 1)) if abs(T0.z) < 0.9 else Vector((1, 0, 0)))
    for i in range(n):
        if closed:
            T = (P[(i + 1) % n] - P[i - 1]).normalized()
        else:
            T = (P[min(n - 1, i + 1)] - P[max(0, i - 1)]).normalized()
        Nn = (Nn - T * Nn.dot(T)).normalized()
        B = T.cross(Nn)
        rr = r_fn(i / (n - 1)) if r_fn else r
        rings.append([bm.verts.new(P[i] + Nn * (math.cos(2 * pi * k / seg) * rr * flat) + B * (math.sin(2 * pi * k / seg) * rr)) for k in range(seg)])
    for i in range(n if closed else n - 1):
        a, b = rings[i], rings[(i + 1) % n]
        for k in range(seg):
            bm.faces.new((a[k], a[(k + 1) % seg], b[(k + 1) % seg], b[k]))
    if cap and not closed:
        bm.faces.new(rings[0])
        bm.faces.new(rings[-1])
    o = from_bm(bm, name, mat)
    return smooth_by_angle(o, 50)


def sphere(c, r, mat=None, seg=24, name='sph'):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=seg // 2, radius=1)
    o = from_bm(bm, name, mat)
    return xf(o, c, scale=(r,) * 3 if isinstance(r, (int, float)) else r)


def torus(c, R, r, mat=None, axis='Z', seg=40, mseg=12, name='torus'):
    bm = bmesh.new()
    rings = []
    for i in range(seg):
        a = 2 * pi * i / seg
        rings.append([bm.verts.new(((R + r * math.cos(2 * pi * k / mseg)) * math.cos(a), (R + r * math.cos(2 * pi * k / mseg)) * math.sin(a), r * math.sin(2 * pi * k / mseg))) for k in range(mseg)])
    for i in range(seg):
        for k in range(mseg):
            bm.faces.new((rings[i][k], rings[(i + 1) % seg][k], rings[(i + 1) % seg][(k + 1) % mseg], rings[i][(k + 1) % mseg]))
    o = from_bm(bm, name, mat)
    if axis == 'X':
        o.data.transform(Matrix.Rotation(pi / 2, 4, 'Y'))
    if axis == 'Y':
        o.data.transform(Matrix.Rotation(pi / 2, 4, 'X'))
    return xf(o, c)


def arc(cx, cy, r, a0, a1, n=8):
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cy + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def smooth2d(pts, n=5):
    return [(p.x, p.y) for p in catmull([(a, b, 0) for a, b in pts], n, True)]


# ------------------------------------------------------------------ SDF 雕刻
def _smin(a, b, k):
    if k <= 0:
        return np.minimum(a, b)
    h = np.maximum(k - np.abs(a - b), 0) / k
    return np.minimum(a, b) - h * h * k * 0.25


_TAB = np.random.default_rng(7).uniform(-1, 1, (64, 64, 64)).astype(np.float32).ravel()


def vnoise(X, Y, Z, f, seed=0):
    """值噪声，-1..1（查表，64 周期）"""
    X = X * f + seed * 17.13
    Y = Y * f + seed * 7.71
    Z = Z * f - seed * 3.37
    fx, fy, fz = np.floor(X), np.floor(Y), np.floor(Z)
    xi, yi, zi = fx.astype(np.int32), fy.astype(np.int32), fz.astype(np.int32)
    u, v, w = (q * q * (3 - 2 * q) for q in (X - fx, Y - fy, Z - fz))
    x0, x1 = (xi & 63) << 12, ((xi + 1) & 63) << 12
    y0, y1 = (yi & 63) << 6, ((yi + 1) & 63) << 6
    z0, z1 = zi & 63, (zi + 1) & 63
    T = _TAB
    def pl(zz):
        a = T[x0 | y0 | zz]
        b = T[x0 | y1 | zz]
        a = a + (T[x1 | y0 | zz] - a) * u
        b = b + (T[x1 | y1 | zz] - b) * u
        return a + (b - a) * v
    p, q = pl(z0), pl(z1)
    return p + (q - p) * w


def fbm(X, Y, Z, f, oct=4, seed=0):
    s = 0
    a = 1
    t = 0
    for i in range(oct):
        s = s + a * vnoise(X, Y, Z, f, seed + i)
        t += a
        a *= .5
        f *= 2.03
    return s / t


def sstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


class Vol:
    def __init__(self, lo, hi, h):
        self.lo = np.array(lo, float)
        self.h = h
        self.n = np.ceil((np.array(hi, float) - self.lo) / h).astype(int) + 1
        self.d = np.full(self.n, float(np.max(np.array(hi, float) - self.lo)) * 4, np.float32)
        self.ax = [self.lo[i] + np.arange(self.n[i]) * h for i in range(3)]

    def win(self, lo, hi):
        a = np.clip(np.floor((np.array(lo) - self.lo) / self.h).astype(int), 0, self.n)
        b = np.clip(np.ceil((np.array(hi) - self.lo) / self.h).astype(int) + 1, 0, self.n)
        sl = tuple(slice(a[i], b[i]) for i in range(3))
        g = np.meshgrid(*[self.ax[i][sl[i]].astype(np.float32) for i in range(3)], indexing='ij')
        return sl, g

    def op(self, sl, d, mode, k):
        q = self.d[sl]
        if q.size == 0:
            return
        if mode == '+':
            self.d[sl] = _smin(q, d, k)
        elif mode == '-':
            self.d[sl] = -_smin(-q, d, k)

    @staticmethod
    def _rot(X, Y, Z, rot):
        M = np.array(Euler(rot).to_matrix().inverted())
        return tuple(M[i, 0] * X + M[i, 1] * Y + M[i, 2] * Z for i in range(3))

    def ell(self, c, r, k=0.0, mode='+', rot=None):
        c = np.array(c, float)
        r = np.array((r,) * 3 if isinstance(r, (int, float)) else r, float)
        m = r.max() + k + 3 * self.h
        sl, (X, Y, Z) = self.win(c - m, c + m)
        X, Y, Z = X - c[0], Y - c[1], Z - c[2]
        if rot is not None:
            X, Y, Z = self._rot(X, Y, Z, rot)
        k0 = np.sqrt((X / r[0]) ** 2 + (Y / r[1]) ** 2 + (Z / r[2]) ** 2)
        k1 = np.sqrt((X / r[0] ** 2) ** 2 + (Y / r[1] ** 2) ** 2 + (Z / r[2] ** 2) ** 2)
        d = np.where(k0 < 1e-3, -r.min(), k0 * (k0 - 1) / np.maximum(k1, 1e-6))
        self.op(sl, d.astype(np.float32), mode, k)
        return self

    def cap(self, a, b, ra, rb=None, k=0.0, mode='+', flat=None):
        """圆台胶囊；flat=(轴向量, 系数) 沿该轴压扁。"""
        rb = ra if rb is None else rb
        a, b = np.array(a, float), np.array(b, float)
        R = max(ra, rb) + k + 3 * self.h
        sl, (X, Y, Z) = self.win(np.minimum(a, b) - R, np.maximum(a, b) + R)
        ba = b - a
        L2 = float(ba @ ba) or 1e-9
        X, Y, Z = X - a[0], Y - a[1], Z - a[2]
        t = np.clip((X * ba[0] + Y * ba[1] + Z * ba[2]) / L2, 0, 1)
        X, Y, Z = X - ba[0] * t, Y - ba[1] * t, Z - ba[2] * t
        if flat:
            n = np.array(flat[0], float)
            n /= np.linalg.norm(n)
            q = X * n[0] + Y * n[1] + Z * n[2]
            s = 1 / flat[1] - 1
            X, Y, Z = X + n[0] * q * s, Y + n[1] * q * s, Z + n[2] * q * s
        d = np.sqrt(X * X + Y * Y + Z * Z) - (ra + (rb - ra) * t)
        if flat:
            d = d * (flat[1] * .5 + .5)
        self.op(sl, d.astype(np.float32), mode, k)
        return self

    def chain(self, pts, rs, k=0.0, mode='+', flat=None):
        for i in range(len(pts) - 1):
            self.cap(pts[i], pts[i + 1], rs[i], rs[i + 1], k, mode, flat)
        return self

    def rbox(self, c, half, r, k=0.0, mode='+', rot=None):
        c = np.array(c, float)
        half = np.array(half, float)
        m = np.linalg.norm(half) + r + k + 3 * self.h
        sl, (X, Y, Z) = self.win(c - m, c + m)
        X, Y, Z = X - c[0], Y - c[1], Z - c[2]
        if rot is not None:
            X, Y, Z = self._rot(X, Y, Z, rot)
        q = [np.abs(v) - (half[i] - r) for i, v in enumerate((X, Y, Z))]
        d = np.sqrt(sum(np.maximum(v, 0) ** 2 for v in q)) + np.minimum(np.maximum(q[0], np.maximum(q[1], q[2])), 0) - r
        self.op(sl, d.astype(np.float32), mode, k)
        return self

    def disp(self, fn, band=0.02):
        """在表面附近按 fn(X,Y,Z) 位移（米，正 = 向外）"""
        idx = np.nonzero(np.abs(self.d) < band)
        P = [self.ax[i].astype(np.float32)[idx[i]] for i in range(3)]
        n = len(P[0])
        if not n:
            return self
        cs = np.array_split(np.arange(n), max(1, min(48, n // 20000)))
        with ThreadPoolExecutor(20) as ex:
            r = list(ex.map(lambda c: np.asarray(fn(P[0][c], P[1][c], P[2][c])).astype(np.float32), cs))
        self.d[idx] -= np.concatenate(r)
        return self

    def blur(self, it=1):
        for _ in range(it):
            for ax in range(3):
                self.d = (np.roll(self.d, 1, ax) + 2 * self.d + np.roll(self.d, -1, ax)) * 0.25
        return self

    def mesh(self, name='sculpt', mat=None, adapt=0.0):
        g = vdb.FloatGrid(1.0)
        g.copyFromArray(np.clip(self.d, -6 * self.h, 6 * self.h))
        p, tri, q = g.convertToPolygons(isovalue=0.0, adaptivity=adapt)
        p = p * self.h + self.lo
        me = bpy.data.meshes.new(name)
        nq, nt = len(q), len(tri)
        me.vertices.add(len(p))
        me.vertices.foreach_set('co', p.astype(np.float32).ravel())
        me.loops.add(nq * 4 + nt * 3)
        me.loops.foreach_set('vertex_index', np.concatenate([np.asarray(q).ravel(), np.asarray(tri).ravel()]).astype(np.int32))
        me.polygons.add(nq + nt)
        me.polygons.foreach_set('loop_start', np.concatenate([np.arange(nq) * 4, nq * 4 + np.arange(nt) * 3]).astype(np.int32))
        me.update(calc_edges=True)
        me.validate()
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me)
        bm.free()
        me.shade_smooth()
        o = link(bpy.data.objects.new(name, me))
        if mat:
            me.materials.append(mat)
        return o


def smooth_mesh(o, it=4, f=0.5):
    m = o.modifiers.new('s', 'SMOOTH')
    m.iterations = it
    m.factor = f
    return apply_mods(o)


def tris(o):
    o.data.calc_loop_triangles()
    return len(o.data.loop_triangles)


def decimate(o, target_tris):
    n = tris(o)
    if n <= target_tris:
        return o
    m = o.modifiers.new('d', 'DECIMATE')
    m.ratio = target_tris / n
    return apply_mods(o)


# ------------------------------------------------------------------ 材质节点
class N:
    """节点搭建小工具：n.noise(...) 等都返回输出 socket，最后 n.done(...) 得到材质"""

    def __init__(self, name):
        self.m = bpy.data.materials.new(name)
        self.m.use_nodes = True
        self.t = self.m.node_tree
        self.t.nodes.clear()
        self.out = self.t.nodes.new('ShaderNodeOutputMaterial')
        self.p = self.t.nodes.new('ShaderNodeBsdfPrincipled')
        self.t.links.new(self.p.outputs[0], self.out.inputs[0])
        self._co = None

    def new(self, typ, **kw):
        n = self.t.nodes.new(typ)
        for k, v in kw.items():
            setattr(n, k, v)
        return n

    def put(self, sock, v):
        if v is None:
            return
        if isinstance(v, bpy.types.NodeSocket):
            self.t.links.new(v, sock)
        elif isinstance(v, (tuple, list)) and len(v) == 3 and sock.type == 'RGBA':
            sock.default_value = (*v, 1)
        elif isinstance(v, (int, float)) and sock.type == 'RGBA':
            sock.default_value = (v, v, v, 1)
        else:
            sock.default_value = v

    @property
    def co(self):
        if self._co is None:
            self._co = self.new('ShaderNodeTexCoord').outputs['Object']
        return self._co

    def uv(self):
        return self.new('ShaderNodeTexCoord').outputs['UV']

    def mapped(self, scale=(1, 1, 1), rot=(0, 0, 0), loc=(0, 0, 0), co=None):
        n = self.new('ShaderNodeMapping')
        self.put(n.inputs[0], co or self.co)
        n.inputs['Scale'].default_value = scale
        n.inputs['Rotation'].default_value = rot
        n.inputs['Location'].default_value = loc
        return n.outputs[0]

    def noise(self, scale, detail=4, rough=.55, co=None, dist=0.0):
        n = self.new('ShaderNodeTexNoise')
        self.put(n.inputs['Vector'], co or self.co)
        n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = rough
        n.inputs['Distortion'].default_value = dist
        return n.outputs[0]

    def voro(self, scale, feature='F1', co=None, rand=1.0, out='Distance'):
        n = self.new('ShaderNodeTexVoronoi', feature=feature)
        self.put(n.inputs['Vector'], co or self.co)
        n.inputs['Scale'].default_value = scale
        n.inputs['Randomness'].default_value = rand
        return n.outputs[out]

    def wave(self, scale, dist=2, detail=2, dscale=1, co=None, typ='BANDS', dirn='X', prof='SIN'):
        n = self.new('ShaderNodeTexWave', wave_type=typ, wave_profile=prof)
        if typ == 'BANDS':
            n.bands_direction = dirn
        else:
            n.rings_direction = dirn
        self.put(n.inputs['Vector'], co or self.co)
        n.inputs['Scale'].default_value = scale
        n.inputs['Distortion'].default_value = dist
        n.inputs['Detail'].default_value = detail
        n.inputs['Detail Scale'].default_value = dscale
        return n.outputs[1]

    def ramp(self, v, *stops, interp='LINEAR'):
        n = self.new('ShaderNodeValToRGB')
        self.put(n.inputs[0], v)
        r = n.color_ramp
        r.interpolation = interp
        while len(r.elements) < len(stops):
            r.elements.new(0.5)
        for e, (p, c) in zip(r.elements, stops):
            e.position = p
            e.color = (c, c, c, 1) if isinstance(c, (int, float)) else (*c, 1)
        return n.outputs[0]

    def mix(self, f, a, b, mode='MIX'):
        n = self.new('ShaderNodeMix', data_type='RGBA', blend_type=mode)
        self.put(n.inputs[0], f)
        self.put(n.inputs[6], a)
        self.put(n.inputs[7], b)
        return n.outputs[2]

    def math(self, op, a, b=0.0, c=None, clamp=False):
        n = self.new('ShaderNodeMath', operation=op, use_clamp=clamp)
        self.put(n.inputs[0], a)
        self.put(n.inputs[1], b)
        if c is not None:
            self.put(n.inputs[2], c)
        return n.outputs[0]

    def edge(self, radius=0.0012, lo=.02, hi=.25):
        """棱角磨损遮罩"""
        b = self.new('ShaderNodeBevel', samples=8)
        b.inputs[0].default_value = radius
        g = self.new('ShaderNodeNewGeometry')
        d = self.new('ShaderNodeVectorMath', operation='DOT_PRODUCT')
        self.put(d.inputs[0], b.outputs[0])
        self.put(d.inputs[1], g.outputs['Normal'])
        return self.ramp(self.math('SUBTRACT', 1.0, d.outputs['Value']), (lo, 0.0), (hi, 1.0))

    def ao(self, dist=0.01, lo=.3, hi=.95, inside=False):
        n = self.new('ShaderNodeAmbientOcclusion', samples=12, inside=inside)
        n.inputs['Distance'].default_value = dist
        return self.ramp(n.outputs[1], (lo, 0.0), (hi, 1.0))

    def attr(self, name, out='Color'):
        return self.new('ShaderNodeAttribute', attribute_name=name).outputs[out]

    def xyz(self, v=None):
        n = self.new('ShaderNodeSeparateXYZ')
        self.put(n.inputs[0], v or self.co)
        return n.outputs

    def normal_z(self):
        return self.xyz(self.new('ShaderNodeNewGeometry').outputs['Normal'])[2]

    def image(self, img, co=None, interp='Linear', ext='REPEAT'):
        n = self.new('ShaderNodeTexImage', image=img, interpolation=interp, extension=ext)
        if co:
            self.put(n.inputs[0], co)
        return n.outputs

    def bump(self, h, strength=.4, dist=.001, prev=None, bev=None):
        n = self.new('ShaderNodeBump')
        n.inputs['Strength'].default_value = strength
        n.inputs['Distance'].default_value = dist
        self.put(n.inputs['Height'], h)
        if prev:
            self.put(n.inputs['Normal'], prev)
        elif bev:
            b = self.new('ShaderNodeBevel', samples=8)
            b.inputs[0].default_value = bev
            self.put(n.inputs['Normal'], b.outputs[0])
        return n.outputs[0]

    def done(self, color, rough=.5, metal=0.0, normal=None, emis=None, estr=0.0):
        self.put(self.p.inputs['Base Color'], color)
        self.put(self.p.inputs['Roughness'], rough)
        self.put(self.p.inputs['Metallic'], metal)
        if normal:
            self.put(self.p.inputs['Normal'], normal)
        if emis is not None:
            self.put(self.p.inputs['Emission Color'], emis)
            self.put(self.p.inputs['Emission Strength'], estr)
        return self.m


# ------------------------------------------------------------------ 烘焙与导出
def uv_unwrap(o, angle=66, margin=0.003):
    activate(o)
    if 'UVMap' not in o.data.uv_layers:
        o.data.uv_layers.new(name='UVMap')
    o.data.uv_layers.active = o.data.uv_layers['UVMap']
    o.data.uv_layers['UVMap'].active_render = True
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(angle), island_margin=margin, area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode='OBJECT')


def _bake_pass(o, img, kind, high=None, cage=0.01, samples=None):
    s = bpy.context.scene
    src = high if high else [o]
    mats = {sl.material for q in src for sl in q.material_slots if sl.material}
    tmats = {sl.material for sl in o.material_slots if sl.material}
    undo = []
    key = {'COLOR': 'Base Color', 'ROUGH': 'Roughness', 'METAL': 'Metallic', 'EMIS': 'Emission Color'}.get(kind)
    if key:
        for m in mats:
            t = m.node_tree
            out = next(n for n in t.nodes if n.type == 'OUTPUT_MATERIAL')
            p = next(n for n in t.nodes if n.type == 'BSDF_PRINCIPLED')
            sock = p.inputs[key]
            e = t.nodes.new('ShaderNodeEmission')
            if kind == 'EMIS':
                e.inputs[1].default_value = p.inputs['Emission Strength'].default_value
            if sock.links:
                t.links.new(sock.links[0].from_socket, e.inputs[0])
            else:
                v = sock.default_value
                e.inputs[0].default_value = tuple(v) if hasattr(v, '__len__') else (v, v, v, 1)
            t.links.new(e.outputs[0], out.inputs[0])
            undo.append((t, e, p, out))
    texn = []
    for m in tmats:
        n = m.node_tree.nodes.new('ShaderNodeTexImage')
        n.image = img
        for q in m.node_tree.nodes:
            q.select = False
        n.select = True
        m.node_tree.nodes.active = n
        texn.append((m, n))
    s.cycles.samples = samples or {'NORMAL': 12, 'AO': 48}.get(kind, 6)
    s.cycles.use_denoising = False
    typ = {'NORMAL': 'NORMAL', 'AO': 'AO'}.get(kind, 'EMIT')
    activate(o, high or ())
    bpy.ops.object.bake(type=typ, use_selected_to_active=bool(high), cage_extrusion=cage if high else 0, max_ray_distance=cage * 2.5 if high else 0, margin=8, use_clear=True)
    for t, e, p, out in undo:
        t.nodes.remove(e)
        t.links.new(p.outputs[0], out.inputs[0])
    for m, n in texn:
        m.node_tree.nodes.remove(n)


def pixels(img):
    a = np.empty(img.size[0] * img.size[1] * 4, np.float32)
    img.pixels.foreach_get(a)
    return a.reshape(img.size[1], img.size[0], 4)


def bake(o, size=2048, high=None, cage=0.01, name=None, ao=True, emis=False, nsize=None, osize=None, ao_dist=None):
    """烘焙 o（或从 high 列表烘到 o），替换为单一 PBR 材质。返回材质。"""
    name = name or o.name
    t0 = time.time()
    if ao_dist:
        bpy.context.scene.world.light_settings.distance = ao_dist
    if high and not o.data.materials:
        m = bpy.data.materials.new('tmp')
        m.use_nodes = True
        o.data.materials.append(m)

    def img(n, sz, data):
        i = bpy.data.images.new(f'{name}_{n}', sz, sz, alpha=False, float_buffer=False)
        if data:
            i.colorspace_settings.name = 'Non-Color'
        return i
    nsize = nsize or size
    osize = osize or size // 2
    c = img('c', size, False)
    _bake_pass(o, c, 'COLOR', high, cage)
    n = img('n', nsize, True)
    _bake_pass(o, n, 'NORMAL', high, cage)
    r = img('r', osize, True)
    _bake_pass(o, r, 'ROUGH', high, cage)
    m = img('m', osize, True)
    _bake_pass(o, m, 'METAL', high, cage)
    P = np.ones((osize, osize, 4), np.float32)
    if ao:
        a = img('a', osize, True)
        _bake_pass(o, a, 'AO', high, cage)
        P[..., 0] = pixels(a)[..., 0]
    P[..., 1] = pixels(r)[..., 0]
    P[..., 2] = pixels(m)[..., 0]
    orm = img('orm', osize, True)
    orm.pixels.foreach_set(P.ravel())
    orm.update()
    e = None
    if emis:
        e = img('e', osize, False)
        _bake_pass(o, e, 'EMIS', high, cage)
    for l in [l.name for l in o.data.uv_layers if l.name != 'UVMap']:
        o.data.uv_layers.remove(o.data.uv_layers[l])
    mat = pbr_material(name, c, n, orm, e)
    o.data.materials.clear()
    o.data.materials.append(mat)
    o.data.polygons.foreach_set('material_index', np.zeros(len(o.data.polygons), np.int32))
    for i in (c, n, orm, e):
        if i:
            i.pack()
    print(f'[bake] {name} {size}px {time.time() - t0:.1f}s tris={tris(o)}', flush=True)
    return mat


def pbr_material(name, c, n, orm, e=None):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    t = mat.node_tree
    p = next(q for q in t.nodes if q.type == 'BSDF_PRINCIPLED')

    def tex(i):
        q = t.nodes.new('ShaderNodeTexImage')
        q.image = i
        return q
    t.links.new(tex(c).outputs[0], p.inputs['Base Color'])
    if n:
        nm = t.nodes.new('ShaderNodeNormalMap')
        t.links.new(tex(n).outputs[0], nm.inputs['Color'])
        t.links.new(nm.outputs[0], p.inputs['Normal'])
    if orm:
        sp = t.nodes.new('ShaderNodeSeparateColor')
        t.links.new(tex(orm).outputs[0], sp.inputs[0])
        t.links.new(sp.outputs[1], p.inputs['Roughness'])
        t.links.new(sp.outputs[2], p.inputs['Metallic'])
        g = bpy.data.node_groups.get('glTF Material Output')
        if not g:
            g = bpy.data.node_groups.new('glTF Material Output', 'ShaderNodeTree')
            g.interface.new_socket('Occlusion', in_out='INPUT', socket_type='NodeSocketFloat')
        gn = t.nodes.new('ShaderNodeGroup')
        gn.node_tree = g
        t.links.new(sp.outputs[0], gn.inputs[0])
    if e:
        t.links.new(tex(e).outputs[0], p.inputs['Emission Color'])
        p.inputs['Emission Strength'].default_value = 1
    return mat


def tag_part(o, i):
    """给整个物体打上部件编号，合并烘焙后按编号拆回"""
    a = o.data.attributes.get('part') or o.data.attributes.new('part', 'INT', 'FACE')
    a.data.foreach_set('value', np.full(len(o.data.polygons), i, np.int32))
    return o


def split_parts(o, names, pivots):
    """按 part 属性拆分，返回 {name: obj}，并把原点移到 pivots[name]"""
    out = {}
    part = np.empty(len(o.data.polygons), np.int32)
    o.data.attributes['part'].data.foreach_get('value', part)
    for i, nm in enumerate(names):
        if not (part == i).any():
            continue
        q = dup(o, nm)
        q.data.name = nm
        bm = bmesh.new()
        bm.from_mesh(q.data)
        bm.faces.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[f for f, p in zip(bm.faces, part) if p != i], context='FACES')
        bm.to_mesh(q.data)
        bm.free()
        pv = Vector(pivots.get(nm, (0, 0, 0)))
        q.data.transform(Matrix.Translation(-pv))
        q.location = pv
        q.data.attributes.remove(q.data.attributes['part'])
        out[nm] = q
    bpy.data.objects.remove(o)
    return out


def empty(name, loc, parent=None, rot=(0, 0, 0)):
    e = link(bpy.data.objects.new(name, None))
    e.location = loc
    e.rotation_euler = rot
    if parent:
        e.parent = parent
    return e


def export(objs, fname, quality=86, attrs=False):
    bpy.ops.object.select_all(action='DESELECT')

    def sel(o):
        o.select_set(True)
        for c in o.children:
            sel(c)
    for o in objs:
        sel(o)
    path = os.path.join(OUT, fname)
    bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', use_selection=True, export_image_format='WEBP', export_image_quality=quality,
                              export_yup=True, export_apply=False, export_animations=False, export_attributes=attrs, export_extras=True,
                              export_vertex_color='ACTIVE' if attrs else 'NONE', export_skins=True)
    print(f'[export] {fname} {os.path.getsize(path) / 1e6:.2f} MB', flush=True)


# ------------------------------------------------------------------ 预览渲染
def preview(fname, target=(0, 0, 0), dist=1.0, az=30, el=15, fov=35, res=(900, 600), samples=40, bg=.35, key=3.0, sun_az=-40):
    """az=0 从 -Y（背后）看向 +Y；az=90 从 +X 看"""
    s = bpy.context.scene
    for o in [o for o in s.objects if o.name.startswith('_pv')]:
        bpy.data.objects.remove(o)
    cam = link(bpy.data.objects.new('_pvcam', bpy.data.cameras.new('c')))
    cam.data.angle = math.radians(fov)
    cam.data.clip_start = .005
    a, e = math.radians(az), math.radians(el)
    T = Vector(target)
    cam.location = T + Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))) * dist
    cam.rotation_euler = (T - cam.location).to_track_quat('-Z', 'Y').to_euler()
    s.camera = cam
    s.world.use_nodes = True
    t = s.world.node_tree
    bgn = t.nodes.get('Background') or t.nodes.new('ShaderNodeBackground')
    ow = next((n for n in t.nodes if n.type == 'OUTPUT_WORLD'), None) or t.nodes.new('ShaderNodeOutputWorld')
    t.links.new(bgn.outputs[0], ow.inputs[0])
    bgn.inputs[0].default_value = (bg * .85, bg * .92, bg, 1)
    for i, (daz, pw, col, sz) in enumerate([(sun_az, key, (1, .93, .84), .6), (sun_az + 190, key * .7, (.6, .75, 1), .3)]):
        l = link(bpy.data.objects.new(f'_pvl{i}', bpy.data.lights.new('l', 'AREA')))
        l.data.energy = pw * dist * dist * 14
        l.data.size = dist * sz
        l.data.color = col
        b = math.radians(az + daz)
        l.location = T + Vector((math.sin(b) * .75, -math.cos(b) * .75, .7)) * dist * 1.1
        l.rotation_euler = (T - l.location).to_track_quat('-Z', 'Y').to_euler()
    s.render.resolution_x, s.render.resolution_y = res
    s.render.resolution_percentage = 100
    s.cycles.samples = samples
    s.cycles.use_denoising = True
    s.render.image_settings.file_format = 'JPEG'
    s.render.image_settings.quality = 90
    s.render.filepath = os.path.join(PREVIEW, fname)
    bpy.ops.render.render(write_still=True)
    print('[preview]', s.render.filepath, flush=True)


def argv():
    return sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
