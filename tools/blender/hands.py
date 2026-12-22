"""第一人称双手：SDF 雕刻的手 + 黑布束腕红绳 + 道袍袖口。
每种握姿单独雕刻、单独烘焙，运行时按动作切换。
手局部坐标（右手，"握手"姿态）：腕在原点，手指朝 +Y，拇指侧朝 +Z，掌心朝 -X；单位毫米。
左手由右手镜像（掌心朝 +X）。
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import *

MCP = {'i': (0, 90, 26), 'm': (3, 94, 6), 'r': (1, 89, -13), 'p': (-4, 80, -30)}
LEN = {'i': (44, 26, 21), 'm': (49, 30, 22), 'r': (45, 28, 21), 'p': (34, 21, 18)}
RAD = {'i': (9.6, 8.6, 7.7, 6.7), 'm': (9.8, 8.8, 7.9, 6.9), 'r': (9.4, 8.4, 7.5, 6.6), 'p': (8.4, 7.3, 6.6, 5.8)}


def rotz(v, a):
    c, s = math.cos(a), math.sin(a)
    return Vector((v.x * c - v.y * s, v.x * s + v.y * c, v.z))


def finger(k, curls, lift=0.0, side=0.0):
    """curls 三关节弯曲角（度，朝掌心 -X）；lift 整指在 Z 方向张开（度）；side 根部外展"""
    p = Vector(MCP[k])
    pts = [p]
    a = 0
    lz = math.sin(math.radians(lift))
    dirs = []
    for L, c in zip(LEN[k], curls):
        a += math.radians(c)
        d = Vector((-math.sin(a), math.cos(a), lz)).normalized()
        dirs.append(d)
        pts.append(pts[-1] + d * L)
    return pts, dirs


POSES = {
    # 握把：四指环握，食指搭扳机
    'grip': dict(i=((28, 42, 26), 2), m=((74, 82, 42), -2), r=((78, 84, 44), -3), p=((80, 82, 46), -4),
                 thumb=((-14, 22, 20), (-32, 52, 33), (-40, 86, 35), (-40, 110, 33))),
    # 托护木：掌心向上，四指从侧面兜住
    'fore': dict(i=((34, 48, 34), 6), m=((38, 50, 36), 1), r=((42, 50, 36), -3), p=((48, 48, 36), -8),
                 thumb=((-10, 24, 24), (-22, 46, 46), (-34, 70, 60), (-46, 90, 66))),
    # 握竖直前握把
    'vert': dict(i=((70, 78, 40), 2), m=((74, 82, 42), -1), r=((78, 84, 44), -3), p=((80, 82, 46), -4),
                 thumb=((-14, 22, 20), (-34, 48, 30), (-52, 74, 27), (-60, 96, 22))),
    # 剑指：食指中指并拢伸直，无名指小指收拢，拇指压住
    'cast': dict(i=((2, 5, 4), -5), m=((3, 5, 4), 3), r=((84, 92, 50), 0), p=((86, 88, 50), 2),
                 thumb=((-14, 22, 18), (-34, 46, 12), (-44, 68, -4), (-42, 84, -18))),
    # 拈：拇指与食中指相对，用来捏弹夹、弹壳、符纸
    'pinch': dict(i=((42, 44, 24), 0), m=((46, 46, 26), 0), r=((58, 58, 34), -2), p=((62, 58, 36), -4),
                  thumb=((-14, 24, 22), (-36, 48, 30), (-56, 74, 22), (-66, 96, 14))),
}


def skin_mat():
    n = N('skin')
    big = n.noise(34, 5, .6)
    mid = n.noise(150, 5, .65)
    pores = n.voro(1500, 'F1')
    base = n.ramp(big, (.28, (.30, .125, .070)), (.52, (.42, .195, .115)), (.78, (.53, .275, .175)))
    red = n.attr('knuckle', 'Fac')
    c = n.mix(n.math('MULTIPLY', red, .55), base, (.40, .105, .062))
    nail = n.attr('nail', 'Fac')
    c = n.mix(n.math('MULTIPLY', n.ramp(mid, (.42, 0.0), (.66, 1.0)), .22), c, (.20, .080, .045))
    ao = n.ao(.010, .15, .8)
    c = n.mix(ao, (.13, .036, .020), c)
    c = n.mix(nail, c, (.60, .36, .27))
    grime = n.math('MULTIPLY', n.math('SUBTRACT', 1.0, n.ao(.004, .3, .95)), .55)
    c = n.mix(grime, c, (.07, .028, .015))
    r = n.math('ADD', .50, n.math('MULTIPLY', n.math('SUBTRACT', mid, .5), .35))
    r = n.mix(nail, r, .26)
    # 皮纹：细密交叉纹 + 毛孔 + 筋络
    w1 = n.voro(520, 'DISTANCE_TO_EDGE', co=n.mapped((1, .55, 1)))
    b = n.bump(n.ramp(w1, (0.0, 0.0), (.14, 1.0)), n.math('MULTIPLY', n.math('SUBTRACT', 1.0, nail), .16) if False else .14, .0004)
    b = n.bump(pores, .06, .0002, prev=b)
    b = n.bump(mid, .22, .0008, prev=b)
    return n.done(c, r, 0.0, b)


def cloth_mat(name, base, dark, weave=1500, rough=.86, wear=.35, dam=None):
    n = N(name)
    a = n.wave(weave, .4, 1, 1, dirn='X', co=n.mapped(rot=(0, .3, .78)))
    b_ = n.wave(weave, .4, 1, 1, dirn='X', co=n.mapped(rot=(0, .3, -.78)))
    th = n.math('MULTIPLY', a, b_)
    big = n.noise(18, 6, .62)
    c = n.mix(n.ramp(big, (.32, 0.0), (.68, 1.0)), dark, base)
    c = n.mix(n.math('MULTIPLY', n.math('SUBTRACT', 1.0, th), .35), c, tuple(v * .45 for v in dark))
    e = n.math('MULTIPLY', n.edge(.003, .02, .25), n.ramp(n.noise(120, 4, .7), (.4, 0.0), (.65, wear)))
    c = n.mix(e, c, tuple(min(1, v * 1.7 + .02) for v in base))
    c = n.mix(n.ao(.018, .2, .9), tuple(v * .30 for v in dark), c)
    return n.done(c, rough, 0.0, n.bump(n.noise(90, 5, .6), .25, .0015, prev=n.bump(th, .35, .0005)))


def build(pose, talisman=False):
    P = POSES[pose]
    v = Vol((-128, -210, -92), (62, 192, 92), 1.05)
    # ---- 掌
    v.chain([(-3, 6, 4), (-4, 44, 8), MCP['i']], [19, 17.5, 12.5], 0, flat=((1, 0, 0), .78))
    v.chain([(-2, 6, 2), (0, 46, 2), MCP['m']], [19, 17.5, 12.5], 14, flat=((1, 0, 0), .78))
    v.chain([(-3, 6, -2), (-1, 46, -9), MCP['r']], [18, 17, 12], 14, flat=((1, 0, 0), .78))
    v.chain([(-4, 6, -6), (-6, 42, -20), MCP['p']], [17, 16, 11], 14, flat=((1, 0, 0), .85))
    # 掌根与大鱼际、小鱼际
    v.ell((-14, 30, -20), (12, 30, 13), 12, rot=(0, 0, .05))
    v.ell((-15, 76, 0), (8, 14, 30), 9)
    # ---- 拇指
    t = [Vector(q) for q in P['thumb']]
    v.cap((-8, 14, 12), t[0], 15, 15, 14)
    v.chain(t, [14.5, 11.6, 10.2, 7.8], 7)
    v.ell((t[0] + t[1]) / 2 + Vector((-2, 0, -2)), (13.5, 21, 14), 12, rot=(0, 0, .3))
    v.ell(t[2], 10.9, 4)
    v.cap(t[2].lerp(t[3], .55), t[3], 9.4, 8.2, 4)
    # ---- 四指
    joints = [(t[1], 9), (t[2], 9)]
    nails = []
    td = (t[3] - t[2]).normalized()
    nails.append((t[3], td, None, 7.6))
    F = {}
    for k in 'imrp':
        pts, dirs = finger(k, *P[k])
        F[k] = pts
        R = RAD[k]
        for j in range(3):
            v.cap(pts[j], pts[j + 1], R[j], R[j + 1], 3.2 if j else 7)
        for j in (1, 2):
            out = Vector((dirs[j].y, -dirs[j].x, 0)).normalized()
            v.ell(pts[j] + out * 1.2, R[j] * 1.09, 3)
            joints.append((pts[j] + out * R[j] * .8, R[j]))
        # 指腹
        inn = Vector((-dirs[2].y, dirs[2].x, 0)).normalized()
        v.ell(pts[2].lerp(pts[3], .72) + inn * 1.6, (R[3] * .98,) * 3, 4)
        for j in range(2):
            i2 = Vector((-dirs[j].y, dirs[j].x, 0)).normalized()
            v.ell(pts[j].lerp(pts[j + 1], .5) + i2 * 2.0, R[j] * .94, 5)
        out = Vector((dirs[2].y, -dirs[2].x, 0)).normalized()
        nails.append((pts[3], dirs[2], out, R[3]))
        o0 = Vector((dirs[0].y, -dirs[0].x, 0)).normalized()
        v.ell(Vector(MCP[k]) + o0 * 3.0 + Vector((1.5, 0, 0)), (RAD[k][0] * .98, 11, RAD[k][0] * .92), 5)
        joints.append((Vector(MCP[k]) + Vector((9, 0, 0)), 11))
        # 伸肌腱
        v.cap((13, 30, 4 + MCP[k][2] * .3), Vector(MCP[k]) + Vector((7.5, -4, 0)), 2.2, 3.0, 7)
    # ---- 腕与小臂
    v.chain([(-3, 10, 0), (-3, -14, 0), (-3, -60, 0), (-2, -200, 0)], [19, 17.5, 21, 32], 12, flat=((1, 0, 0), .80))
    v.ell((10, -14, -15), (8, 11, 9), 9)
    # 骨节褶皱、指节横纹、静脉
    J = [(np.array(p), r) for p, r in joints]
    def wr(X, Y, Z):
        d = fbm(X, Y, Z, .09, 3, 3) * .16 + fbm(X, Y, Z, .33, 2, 5) * .10
        for p, r in J:
            q = np.sqrt((X - p[0]) ** 2 + (Y - p[1]) ** 2 + (Z - p[2]) ** 2)
            m = np.clip(1 - q / (r * 1.15), 0, 1)
            d = d + m * np.sin(q * 2.3 + fbm(X, Y, Z, .2, 2, 9) * 2.0) * .38
        ve = np.abs(fbm(X * .8, Y * .45, Z, .055, 2, 21))
        d = d + np.clip(1 - ve / .055, 0, 1) * np.clip((X - 6) / 6, 0, 1) * np.clip((80 - Y) / 30, 0, 1) * .22
        return d
    v.disp(wr, 3)
    # 指甲槽
    NV = []
    for tip, d, out, r in nails:
        if out is None:
            # 拇指背面：离掌最远方向
            up = Vector((0, 0, 1))
            out = (up - d * up.dot(d)).normalized() if pose in ('grip', 'fore', 'vert') else (Vector((-.6, 0, .8)) - d * Vector((-.6, 0, .8)).dot(d)).normalized()
        s = d.cross(out).normalized()
        M = Matrix((s, d, out)).transposed()
        e = M.to_euler()
        c = tip - d * r * .15 + out * r * .80
        NV.append((c, d, out, r))
        v.ell(c + out * r * .55, (r * .80, r * 1.10, r * .52), 1.2, '-', rot=e)
        v.ell(c - out * r * .30, (r * .70, r * 1.18, r * .42), .5, rot=e)
    # 只保留束腕之前的皮肤，后面被布盖住
    skin = v.mesh('skin')
    co = np.empty(len(skin.data.vertices) * 3, np.float32)
    skin.data.vertices.foreach_get('co', co)
    co = co.reshape(-1, 3)
    kn = np.zeros(len(co), np.float32)
    for p, r in J:
        kn = np.maximum(kn, np.clip(1.25 - np.linalg.norm(co - p, axis=1) / (r * 1.3), 0, 1))
    for (tip, d, o_, r) in nails:
        kn = np.maximum(kn, .7 * np.clip(1.3 - np.linalg.norm(co - np.array(tip), axis=1) / (r * 1.6), 0, 1))
    nl = np.zeros(len(co), np.float32)
    for c, d, out, r in NV:
        q = co - np.array(c)
        a, b = q @ np.array(d), q @ np.array(out)
        s = np.linalg.norm(q - np.outer(a, d) - np.outer(b, out), axis=1)
        nl = np.maximum(nl, ((np.sqrt((s / (r * .72)) ** 2 + (a / (r * 1.14)) ** 2) < 1) & (b > -r * .35) & (b < r * .4)).astype(np.float32))
    for nm, arr in (('knuckle', kn), ('nail', nl)):
        at = skin.data.attributes.new(nm, 'FLOAT', 'POINT')
        at.data.foreach_set('value', arr)
    skin.data.materials.append(skin_mat())
    # 裁掉袖子里看不见的部分
    bm = bmesh.new()
    bm.from_mesh(skin.data)
    bmesh.ops.delete(bm, geom=[q for q in bm.verts if q.co.y < -46], context='VERTS')
    bm.to_mesh(skin.data)
    bm.free()

    # ---- 束腕：黑布层层缠绕
    w = Vol((-60, -200, -60), (60, 10, 60), 1.3)
    nb = 9
    for i in range(nb):
        y = -26 - i * 11.5
        r = 21.5 + i * 1.15
        tl = .10 if i % 2 else -.13
        w.ell((-3, y, 0), (r * .86, 9.2, r * 1.05), 1.0, rot=(tl, 0, tl * .7))
    w.disp(lambda X, Y, Z: fbm(X, Y * 2.2, Z, .10, 3, 2) * .8 + np.sin(Y * 1.9 + np.arctan2(Z, X) * 1.0 + fbm(X, Y, Z, .06, 2, 7) * 4) * .28, 3)
    wrap = w.mesh('wrap', cloth_mat('wrap', (.030, .027, .030), (.012, .010, .012), 1700, .9, .5))
    # 红绳
    red = cloth_mat('red', (.34, .014, .012), (.14, .006, .006), 2600, .75, .3)
    ropes = []
    for y0, tilt in ((-34, .5), (-34, -.5), (-62, .5), (-62, -.5), (-104, .08), (-109, .05)):
        rr = 23.0 + (-y0 - 26) / 11.5 * 1.15 + .6
        pts = []
        for i in range(28):
            a = i / 28 * 2 * pi
            pts.append((-3 + math.cos(a) * rr * .87, y0 + math.sin(a) * tilt * 14 - 6, math.sin(a) * rr * 1.055))
        ropes.append(tube(pts, 1.55, red, 8, 3, True))
    # ---- 袖口：土黄道袍，黑缘
    sl = Vol((-100, -330, -100), (100, -84, 100), 1.7)
    sl.chain([(-3, -108, 0), (-3, -128, -1), (-2, -190, -6), (0, -322, -14)], [34, 41, 48, 60], 10, flat=((1, 0, 0), .92))
    def folds(X, Y, Z):
        a = np.arctan2(Z, X + 3)
        t = np.clip((-Y - 108) / 60, 0, 1)
        q = np.sin(a * 5 + fbm(X, Y, Z, .018, 2, 3) * 5) * 2.6 * t
        ring = np.sin(Y * .16 + a * 1.4 + fbm(X, Y, Z, .02, 2, 8) * 6) * 2.9 * np.clip(t * 2, 0, 1)
        return q + ring + fbm(X, Y, Z, .05, 3, 4) * 1.6
    sl.disp(folds, 9)
    sl.chain([(-3, -60, 0), (-3, -118, 0)], [27, 31], 2, '-')
    sleeve = sl.mesh('sleeve', cloth_mat('robe', (.44, .235, .050), (.26, .125, .026), 1150, .82, .25))
    cuff = Vol((-70, -150, -70), (70, -90, 70), 1.3)
    cuff.chain([(-3, -106, 0), (-3, -124, -1)], [40.5, 47.0], 2, flat=((1, 0, 0), .92))
    cuff.rbox((0, -80, 0), (90, 22, 90), 1, .5, '-')
    cuff.disp(lambda X, Y, Z: np.sin(np.arctan2(Z, X + 3) * 5 + fbm(X, Y, Z, .018, 2, 3) * 5) * 1.2 + fbm(X, Y, Z, .06, 2, 4) * .8, 4)
    cuff.chain([(-3, -60, 0), (-3, -118, 0)], [27, 31], 2, '-')
    cf = cuff.mesh('cuff', cloth_mat('cuff', (.022, .019, .026), (.009, .008, .011), 1700, .8, .35))
    # 剑指夹着的符
    extra = []
    if talisman:
        img = bpy.data.images.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tex', 'fu1.png'))
        n = N('fu')
        uv = n.new('ShaderNodeUVMap', uv_map='src').outputs[0]
        em = n.image(img, uv)[0]
        fm = n.done(em, .8, 0.0, n.bump(n.noise(.3, 4), .2, .3), emis=n.mix(1.0, em, (.5, .30, .10), 'MULTIPLY'), estr=1.0)
        a, b = F['i'][3], F['m'][3]
        base = (a + b) / 2
        vs, fs = [], []
        ny = 14
        for i in range(ny + 1):
            tt = i / ny
            for s in (-1, 0, 1):
                vs.append((base.x - 1 + math.sin(tt * 2.6) * 7 + abs(s) * -2.2 * math.sin(tt * 3), base.y - 26 + tt * 104, (a.z + b.z) / 2 + s * 20))
        for i in range(ny):
            for s in range(2):
                q = i * 3 + s
                fs.append((q, q + 1, q + 4, q + 3))
        fu = mesh_obj('fu', vs, fs, fm)
        u = fu.data.uv_layers.new(name='src')
        for lp in fu.data.loops:
            i = lp.vertex_index
            u.data[lp.index].uv = ((i % 3) / 2, 1 - (i // 3) / ny)
        m = fu.modifiers.new('s', 'SOLIDIFY')
        m.thickness = .5
        extra.append(apply_mods(fu))
    return skin, wrap, ropes, sleeve, cf, extra


def run(pose, left, pv):
    reset()
    skin, wrap, ropes, sleeve, cf, extra = build(pose, pose == 'cast')
    smooth_mesh(skin, 2, .4)
    for q in (skin, wrap, sleeve, cf):
        smooth_mesh(q, 1, .3)
    high = [skin, wrap, sleeve, cf] + ropes
    for o in high + extra:
        o.data.transform(Matrix.Scale(.001, 4))
    name = ('L_' if left else 'R_') + pose
    if pv:
        preview(f'hand_{name}_a.jpg', target=(-.02, .0, 0), dist=.62, az=60, el=22, res=(700, 520))
        preview(f'hand_{name}_b.jpg', target=(-.02, .0, 0), dist=.62, az=-110, el=22, res=(700, 520))
        return
    lows = []
    for o, t in ((skin, 9000), (wrap, 2600), (sleeve, 2600), (cf, 1200)):
        l = dup(o, o.name + '_l')
        for a in ('knuckle', 'nail'):
            if a in l.data.attributes:
                l.data.attributes.remove(l.data.attributes[a])
        lows.append(decimate(l, t))
    for r in ropes:
        lows.append(decimate(dup(r), 420))
    fu = extra[0] if extra else None
    low = join(lows, name)
    low.data.materials.clear()
    uv_unwrap(low, 60, .004)
    # 逐层从高模烘焙
    bake(low, 2048, high=high, cage=.0022, name=name, ao_dist=.05)
    objs = [low]
    if fu:
        uv_unwrap(fu)
        for lp in fu.data.loops:
            fu.data.uv_layers['UVMap'].data[lp.index].uv = fu.data.uv_layers['src'].data[lp.index].uv
        fu.data.uv_layers.remove(fu.data.uv_layers['src'])
        img = next(nd.image for nd in fu.data.materials[0].node_tree.nodes if nd.type == 'TEX_IMAGE')
        mt = bpy.data.materials.new('fu')
        mt.use_nodes = True
        p = mt.node_tree.nodes['Principled BSDF']
        tx = mt.node_tree.nodes.new('ShaderNodeTexImage')
        tx.image = img
        mt.node_tree.links.new(tx.outputs[0], p.inputs['Base Color'])
        mt.node_tree.links.new(tx.outputs[0], p.inputs['Emission Color'])
        p.inputs['Emission Strength'].default_value = .35
        p.inputs['Roughness'].default_value = .85
        mt.use_backface_culling = False
        fu.data.materials.clear()
        fu.data.materials.append(mt)
        fu.name = 'fu'
        objs.append(fu)
    root = empty(name, (0, 0, 0))
    for o in objs:
        if left:
            o.data.transform(Matrix.Scale(-1, 4, (1, 0, 0)))
            o.data.flip_normals()
        o.parent = root
    export([root], f'hand_{name}.glb')


args = argv()
pv = '--preview' in args
want = [a for a in args if not a.startswith('--')] or ['R_grip', 'L_fore', 'L_vert', 'L_cast', 'L_pinch']
for w in want:
    s, p = w.split('_')
    run(p, s == 'L', pv)
