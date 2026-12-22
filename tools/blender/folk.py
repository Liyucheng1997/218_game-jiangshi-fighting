"""人形角色：真理、玄清子、玄阴子、红衣厉鬼、黑白无常、阴兵、纸人。
用法：blender -b -P tools/blender/folk.py -- priest ghost ... [--preview]
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from charlib import *

rnd = np.random.default_rng(11)
HEAD_LOCAL = Vector((0, -.012, 1.66))


# ------------------------------------------------------------------ 公共件
def body_sdf(rig, bk=1.0, legs=True, h=.008):
    s = rig.s
    P = rig.P
    v = Vol((-.62 * s, -.80 * s, .06), (.62 * s, .34 * s, 1.60 * s), h)
    v.cap((0, 0, 1.36 * s), (0, 0, 1.02 * s), .148 * bk * s, .130 * bk * s, 0, flat=((0, 1, 0), .66))
    v.cap((-.135 * bk * s, 0, 1.415 * s), (.135 * bk * s, 0, 1.415 * s), .055 * s, None, .05)
    v.cap((0, 0, 1.02 * s), (0, 0, .86 * s), .138 * s, .148 * s, .05, flat=((0, 1, 0), .8))
    v.cap((0, .01, 1.40 * s), (0, 0, 1.55 * s), .055 * s, .048 * s, .04)
    for d, S in ((1, 'L'), (-1, 'R')):
        v.chain([P['arm_' + S], P['fore_' + S], P['hand_' + S]], [.056 * bk * s, .045 * s, .032 * s], .03)
        if legs:
            v.chain([(d * .085 * s, 0, .95 * s), (d * .1 * s, 0, .53 * s), (d * .1 * s, 0, .12 * s)], [.095 * s, .070 * s, .055 * s], .03)
    return v.mesh('body')


def gown(rig, bk=1.0, hem=.12, rh=.26, sleeve=(.090, .105, .150), send=1.0, h=.0088, neck=.073, flat=.80, waist=1.0, shoulder=.076, back=0.0, open_front=False, inset=0.0):
    """连身长袍：send = 袖长到前臂的比例（1=腕）。返回 (mesh, 袖口信息)"""
    s = rig.s
    P = rig.P
    v = Vol((-.80 * s, -.95 * s, hem * s - .06), (.80 * s, .50 * s, 1.60 * s), h * s)
    v.cap((0, 0, 1.345 * s), (0, 0, 1.05 * s), .172 * bk * s, .165 * bk * waist * s, 0, flat=((0, 1, 0), .70))
    v.cap((-.138 * bk * s, .004, 1.405 * s), (.138 * bk * s, .004, 1.405 * s), shoulder * s, None, .06 * s)
    v.cap((0, 0, 1.06 * s), (0, back * s, (hem - .06) * s), .168 * bk * waist * s, rh * s, .05 * s, flat=((0, 1, 0), flat))
    v.cap((0, .012 * s, 1.42 * s), (0, .006 * s, 1.52 * s), .066 * s, .060 * s, .035 * s)
    ends = {}
    for S in 'LR':
        a, e, w = (Vector(P[k + '_' + S]) for k in ('arm', 'fore', 'hand'))
        if send <= .6:
            tip = a.lerp(e, send * 1.7)
            v.chain([a + Vector((0, .01, 0)), a.lerp(tip, .5), tip], [sleeve[0] * bk * s, sleeve[1] * bk * s, sleeve[2] * bk * s], .045 * s)
            D = (e - a).normalized()
        else:
            D = (w - e).normalized()
            tip = e + (w - e) * send
            v.chain([a + Vector((0, .01, 0)), e, tip + D * .03 * s], [sleeve[0] * bk * s, sleeve[1] * bk * s, sleeve[2] * bk * s], .045 * s)
        ends[S] = (np.array(tip), np.array(D))
    m = v.mesh('gown')
    def c_(c):
        k = (c[:, 2] < hem * s) | ((c[:, 2] > 1.43 * s) & (np.hypot(c[:, 0], c[:, 1] - .004) < neck * s))
        for S, (t, D) in ends.items():
            sd = 1 if S == 'L' else -1
            k |= (((c - t) @ D) > -.004) & (c[:, 0] * sd > .06 * s) & (np.linalg.norm(c - t, axis=1) < .32 * s)
        return k
    cut(m, c_)
    keep_largest(m)
    return m, ends


def pin_neck(rig, r=.105):
    s = rig.s
    return lambda c: ss(r * s, r * .8 * s, np.hypot(c[:, 0], c[:, 1] - .004)) * (c[:, 2] > 1.42 * s)


def tear(o, z0, k, f=26, seed=3, hole=.5):
    def fn(c):
        nz = fbm(c[:, 0], c[:, 1], np.zeros(len(c), np.float32), f, 3, seed) * .5 + .5
        hl = fbm(c[:, 0], c[:, 1], c[:, 2], 15, 3, seed + 4) > hole
        return (c[:, 2] < z0 + (nz ** 1.6) * .19 * k) | (hl & (c[:, 2] < z0 + .34 * k))
    return keep_largest(cut(o, fn))


def lapel(z_top=1.50, z_cross=1.30, w=.020, col=(.02, .02, .025), col2=None, s=1.0, low=1.0, inner=(.75, .72, .64)):
    """交领右衽：两道斜襟 + 内衬白领"""
    def f(n, x, y, z, ang, c, r, bh, met):
        fr = n.math('LESS_THAN', y, .02 * s)
        def band(x0, x1, z0, z1, off=0.0):
            # 过 (x0,z0)-(x1,z1) 的带
            dx, dz = x1 - x0, z1 - z0
            L = math.hypot(dx, dz)
            nx, nz = dz / L, -dx / L
            d = n.math('ADD', n.math('MULTIPLY', n.math('SUBTRACT', x, x0), nx), n.math('MULTIPLY', n.math('SUBTRACT', z, z0), nz))
            t = n.math('ADD', n.math('MULTIPLY', n.math('SUBTRACT', x, x0), dx / L / L), n.math('MULTIPLY', n.math('SUBTRACT', z, z0), dz / L / L))
            return n.math('SUBTRACT', d, off), t
        d2, t2 = band(.070 * s, -.030 * s, z_top * s, z_cross * s)
        d1, t1 = band(-.070 * s, .120 * s, z_top * s, low * s)
        def mk(d, t, a, b, t1_=1.0):
            k = n.math('MULTIPLY', n.math('GREATER_THAN', d, a), n.math('LESS_THAN', d, b))
            return n.math('MULTIPLY', n.math('MULTIPLY', k, fr), n.math('MULTIPLY', n.math('GREATER_THAN', t, -.4), n.math('LESS_THAN', t, t1_)))
        ww = w * s
        # 内衬
        k = mk(d2, t2, -ww * 2.0, ww * .2, .98)
        c = n.mix(k, c, inner)
        k = mk(d2, t2, -ww, ww, .98)
        c = n.mix(k, c, col2 or col)
        bh = n.math('ADD', bh, n.math('MULTIPLY', k, 3))
        k = mk(d1, t1, -ww * 1.0, ww * 1.9, 1.0) if False else mk(d1, t1, -ww, ww, 1.0)
        c = n.mix(k, c, col)
        bh = n.math('ADD', bh, n.math('MULTIPLY', k, 5))
        return c, r, bh, met
    return f


def band_ends(ends, wid, col, gold=None, s=1.0):
    """袖口镶边"""
    def f(n, x, y, z, ang, c, r, bh, met):
        for S, (t, D) in ends.items():
            sd = 1 if S == 'L' else -1
            d = n.math('ADD', n.math('ADD', n.math('MULTIPLY', n.math('SUBTRACT', x, float(t[0])), float(D[0])), n.math('MULTIPLY', n.math('SUBTRACT', y, float(t[1])), float(D[1]))), n.math('MULTIPLY', n.math('SUBTRACT', z, float(t[2])), float(D[2])))
            side = n.math('GREATER_THAN', n.math('MULTIPLY', x, sd), .07 * s)
            nr = n.math('MULTIPLY', side, n.math('LESS_THAN', n.math('ABSOLUTE', n.math('SUBTRACT', z, float(t[2]))), .30 * s))
            k = n.math('MULTIPLY', n.math('GREATER_THAN', d, -wid), nr)
            c = n.mix(k, c, col)
            bh = n.math('ADD', bh, n.math('MULTIPLY', k, 3))
            if gold:
                g = n.math('MULTIPLY', n.math('LESS_THAN', n.math('ABSOLUTE', n.math('ADD', d, wid * 1.12)), .0028 * s), nr)
                c = n.mix(g, c, gold)
        return c, r, bh, met
    return f


def chainx(*fs):
    def f(n, x, y, z, ang, c, r, bh, met):
        for q in fs:
            c, r, bh, met = q(n, x, y, z, ang, c, r, bh, met)
        return c, r, bh, met
    return f


def back_badge(img, zc, hs, s=1.0, both=False):
    def f(n, x, y, z, ang, c, r, bh, met):
        cm = n.new('ShaderNodeCombineXYZ')
        n.put(cm.inputs[0], n.math('ADD', n.math('DIVIDE', n.math('MULTIPLY', x, -1.0), 2 * hs), .5))
        n.put(cm.inputs[1], n.math('ADD', n.math('DIVIDE', n.math('SUBTRACT', z, zc), 2 * hs), .5))
        nd = n.new('ShaderNodeTexImage', image=tex(img), extension='CLIP')
        n.put(nd.inputs[0], cm.outputs[0])
        k = nd.outputs[1] if both else n.math('MULTIPLY', nd.outputs[1], n.math('GREATER_THAN', y, 0))
        c = n.mix(k, c, nd.outputs[0])
        return c, r, n.math('ADD', bh, n.math('MULTIPLY', k, 3)), met
    return f


def legs_shoes(ch, rig, col=(.022, .021, .026), boot=(.020, .018, .018), z_cut=.30, white_sock=False, sole=True):
    s = rig.s
    v = Vol((-.24 * s, -.24 * s, -.01), (.24 * s, .20 * s, 1.02 * s), .005 * s)
    for d in (1, -1):
        v.chain([(d * .085 * s, 0, .98 * s), (d * .095 * s, 0, .75 * s), (d * .1 * s, 0, .53 * s), (d * .1 * s, .006, .22 * s)], [.095 * s, .080 * s, .066 * s, .056 * s], .02 * s)
    v.disp(lambda X, Y, Z: np.sin(Z * 90 / s + fbm(X, Y, Z, 9, 2, 3) * 6) * .004 + fbm(X, Y, Z, 20, 3, 4) * .006, .02)
    leg = cut(v.mesh('legs'), lambda c: c[:, 2] < z_cut * s - .06)
    ch.add(leg, plain('trouser', col, .9, 0, nscale=30, bump=.4), 700, 'leg')
    b = Vol((-.20 * s, -.24 * s, -.01), (.20 * s, .12 * s, .46 * s), .0042 * s)
    for d in (1, -1):
        b.chain([(d * .1 * s, .006, .40 * s), (d * .1 * s, .012 * s, .25 * s), (d * .1 * s, .012 * s, .10 * s)], [.064 * s, .058 * s, .052 * s], .02 * s)
        b.chain([(d * .1 * s, .022 * s, .060 * s), (d * .103 * s, -.075 * s, .052 * s), (d * .106 * s, -.150 * s, .048 * s)], [.048 * s, .045 * s, .034 * s], .03 * s, flat=((0, 0, 1), .82))
        b.rbox((d * .103 * s, -.045 * s, -.09 * s), (.2 * s, .3 * s, .113 * s), .01, .004, '-')
    b.disp(lambda X, Y, Z: np.sin(Z * 130 / s + fbm(X, Y, Z, 11, 2, 3) * 5) * .003 * np.clip((Z / s - .07) / .05, 0, 1) + fbm(X, Y, Z, 30, 3, 4) * .003, .02)
    bt = cut(b.mesh('boots'), lambda c: c[:, 2] > .395 * s)
    n = N('bootm')
    z = n.xyz()[2]
    k = n.noise(60, 5, .65)
    c = n.mix(n.ramp(k, (.3, 0.0), (.7, 1.0)), tuple(v * .5 for v in boot), boot)
    if white_sock:
        c = n.mix(n.ramp(z, (.100 * s, 0.0), (.106 * s, 1.0)), c, n.mix(n.ramp(k, (.3, 0.0), (.7, 1.0)), (.30, .27, .22), (.52, .49, .42)))
    c = n.mix(n.ao(.015, .15, .9), tuple(v * .2 for v in boot), c)
    ch.add(bt, n.done(c, .75, 0.0, n.bump(k, .35, .001)), 1000, 'leg')
    if sole:
        for d in (1, -1):
            sl = plate(smooth2d([((d * .1 + x) * s, -y * s) for x, y in ((-.044, -.056), (-.048, .02), (-.044, .10), (-.026, .170), (.004, .186), (.032, .170), (.048, .10), (.048, .02), (.042, -.056), (0, -.070))], 5), .024 * s, None, .004, z=.0125)
            ch.add(sl, plain('sole', (.52, .49, .41), .85, 0, nscale=60, bump=.3, dark=(.20, .17, .12)), 160, 'leg')


def hands(ch, rig, mat, curl=(22, 28, 18), claw=0, bony=.2, thin=.92, spread=3, which='LR', cm=None, palm_in=.8, t=1500, s=1.0):
    P = rig.P
    for S in which:
        f = rig.dir('hand_' + S, (0, -1, 0))
        p = rig.dir('hand_' + S, (-1 if S == 'L' else 1, 0, 0)) * palm_in + rig.dir('hand_' + S, (0, 0, -1)) * (1 - palm_in)
        cu = curl[S] if isinstance(curl, dict) else curl
        sk, cl = hand(P['hand_' + S], f, p, S == 'R', rig.s * s, cu, spread, thin, claw, bony)
        ch.add(sk, mat, t, 'hand', S=S)
        if cl:
            ch.add(join(cl, 'claws' + S), cm or claw_mat(), 300, 'hand', S=S)


def living_skin(name='live', base=(.50, .275, .175), red=(.44, .13, .085), dark=(.30, .135, .080), lip=(.36, .115, .090), eye=(.26, .12, .080), old=0.0, brow=(.020, .014, .012)):
    n = N(name)
    big = n.noise(16, 5, .6)
    mid = n.noise(90, 5, .65)
    c = n.mix(n.ramp(big, (.30, 0.0), (.70, 1.0)), dark if old else tuple((a * 2 + b) / 3 for a, b in zip(base, dark)), base)
    c = n.mix(n.math('MULTIPLY', n.ramp(n.noise(26, 4), (.45, 0.0), (.70, 1.0)), .35), c, red)
    c = n.mix(n.math('MULTIPLY', n.ramp(mid, (.56, 0.0), (.72, 1.0)), .25 + old * .4), c, dark)
    c = n.mix(n.math('MULTIPLY', n.attr('eyed', 'Fac'), .55), c, eye)
    c = n.mix(n.math('MULTIPLY', n.attr('lip', 'Fac'), .75), c, lip)
    c = n.mix(n.attr('inner', 'Fac'), c, (.09, .012, .012))
    c = n.mix(n.math('MULTIPLY', n.attr('browa', 'Fac'), n.ramp(n.noise(900, 3, .7, co=n.mapped((.35, 1, 1.6))), (.30, .55), (.55, 1.0))), c, brow)
    c = n.mix(n.ao(.012, .12, .85), tuple(v * .35 for v in red), c)
    r = n.math('ADD', .48, n.math('MULTIPLY', n.math('SUBTRACT', mid, .5), .35))
    pore = n.voro(900)
    b = n.bump(pore, .10, .0003)
    return n.done(c, r, 0.0, n.bump(mid, .18, .0010, prev=b))


def hair_shell(HC, s, mat, line=.060, side=-.010, low=-.075, puff=1.0, temple=.030):
    """贴头皮的发壳：从发际线往后包住颅骨"""
    p = lambda x, f, u: (HC.x + x * s, HC.y - f * s, HC.z + u * s)
    v = Vol(p(-.12, .13, -.14), p(.12, -.14, .17), .0022 * s)
    v.ell(p(0, -.014, .030), (.0795 * s * puff, .099 * s * puff, .0915 * s * puff))
    v.ell(p(0, -.030, -.020), (.070 * s * puff, .078 * s * puff, .072 * s), .03 * s)
    v.disp(lambda X, Y, Z: (np.sin(np.arctan2(X - HC.x, Y - HC.y) * 58 + fbm(X, Y, Z, 20 / s, 2, 3) * 5) * .0010 + fbm(X, Y, Z, 60 / s, 3, 4) * .0014) * s, .008 * s)
    o = v.mesh('hairshell')
    def fn(c):
        x, f, u = (c[:, 0] - HC.x) / s, (HC.y - c[:, 1]) / s, (c[:, 2] - HC.z) / s
        j = fbm(x, f, u, 60, 2, 7) * .006
        lim = np.where(f > temple, line + j + np.abs(x) * -.12, np.where(f > -.01, side + j + (f + .01) * 1.35, low))
        return u < lim
    cut(o, fn)
    keep_largest(o)
    return o


def brows(HC, s, mat, thick=1.0, col=None, down=.0, n=70, L=.012):
    rs = []
    for d in (1, -1):
        for i in range(n):
            t = i / n
            x = d * (.012 + t * .040)
            f = .0965 - t * t * .024
            u = .0170 + .0050 * math.sin(t * 2.6) - down * (1 - t) * .006 + rnd.uniform(-.0022, .0022) * (1 - t * .5) * thick
            a = Vector((HC.x + x * s, HC.y - f * s, HC.z + u * s))
            dd = Vector((d * 1.0, .25 + t * .5, .28 - t * .45)).normalized()
            l = L * s * rnd.uniform(.7, 1.2)
            rs.append([a, a + dd * l * .5 + Vector((0, -.0012, 0)), a + dd * l])
    return strips(rs, mat, 2, (.0014 * s * thick, .0026 * s * thick), 1)


def beard(HC, s, mat, L=.16, n=230, w=(.0020, .0045), mustache=True):
    rs = []
    for i in range(n):
        t = rnd.uniform(-1, 1)
        x = t * .046
        f = .082 - abs(t) ** 2 * .060 + rnd.uniform(-.01, .004)
        u = -.098 + abs(t) ** 2 * .040 + rnd.uniform(-.004, .010)
        a = Vector((HC.x + x * s, HC.y - f * s, HC.z + u * s))
        l = L * s * (1 - abs(t) ** 1.5 * .62) * rnd.uniform(.7, 1.1)
        rs.append([a, a + Vector((x * .10, -.016, -l * .22)), a + Vector((-x * .15 + rnd.uniform(-.01, .01), -.024, -l * .6)), a + Vector((-x * .5 + rnd.uniform(-.014, .014), -.012, -l))])
    if mustache:
        for i in range(70):
            d = 1 if i % 2 else -1
            t = rnd.uniform(0, 1)
            a = Vector((HC.x + d * (.003 + t * .020) * s, HC.y - (.0985 - t * .012) * s, HC.z + (-.0500 - t * .006) * s))
            l = L * s * rnd.uniform(.40, .62)
            rs.append([a, a + Vector((d * .012, -.006, -.012)), a + Vector((d * .018, -.006, -l * .55)), a + Vector((d * .016 + rnd.uniform(-.006, .006), .000, -l))])
    return strips(rs, mat, 3, tuple(q * s for q in w), 2)


def long_hair(HC, rig, mat, n=420, L=(.5, .8), front=.0, w=(.004, .009), lift=0.0, seed=5, back_only=False, wild=.02):
    r = np.random.default_rng(seed)
    s = rig.s
    rs = []
    for i in range(n):
        a = r.uniform(-pi, pi)          # 0 = 正前
        if back_only and abs(a) < 1.15:
            a = math.copysign(r.uniform(1.15, pi), a)
        if not back_only and abs(a) < .75 and r.random() > front:
            a = math.copysign(r.uniform(.75, pi), a)
        sx, sy = math.sin(a), -math.cos(a)
        l = r.uniform(*L) * s
        if abs(a) < 1.0:
            l *= .62
        top = HC + Vector((sx * .020, .010 + sy * .02, .122 + lift)) * s
        sh = HC + Vector((sx * .074, -.004 + sy * .088, .075)) * s
        si = HC + Vector((sx * .092, -.004 + sy * .110, -.010)) * s
        nk = HC + Vector((sx * (.098 + abs(sy) * .01), .012 + sy * .098, -.110)) * s
        sd = HC + Vector((sx * .135, .026 + sy * .125, -.215)) * s
        e = Vector((sd.x + r.uniform(-wild, wild), sd.y + r.uniform(-wild, wild) + (.03 if sy > 0 else -.01), HC.z - l))
        m = sd.lerp(e, .5) + Vector((r.uniform(-wild, wild), r.uniform(-wild, wild), 0))
        P = [top, sh, si, nk, sd, m, e] if l > .30 * s else [top, sh, si, nk, Vector((nk.x, nk.y, HC.z - l))]
        rs.append(P)
    return strips(rs, mat, seed, tuple(q * s for q in w), 2)


def hairw(rig):
    def f(c, W):
        s = rig.s
        z = c[:, 2] / s
        h = ss(1.46, 1.58, z)
        a = ss(1.05, 1.22, z)
        W['head'] += h
        W['chest'] += (1 - h) * a
        W['spine'] += (1 - h) * (1 - a)
    return f


def belt(rig, z=1.02, rx=.158, ry=.118, h=.05, mat=None, tails=None, s=None, bm=None, buckle=None):
    s = rig.s
    v = Vol((-.24 * s, -.2 * s, (z - .06) * s), (.24 * s, .2 * s, (z + .06) * s), .004 * s)
    prof = [((rx) * s, -h / 2 * s), ((rx + .008) * s, -h * .42 * s), ((rx + .009) * s, h * .42 * s), (rx * s, h / 2 * s)]
    o = lathe(prof, mat, 64, 'Z', close=False)
    xf(o, (0, 0, z * s), (0, 0, 0), (1, ry / rx, 1))
    return subsurf(o)


def rope(pts, r, mat, seg=8, n=5):
    return tube(pts, r, mat, seg, n)


def neck_collar(ch, rig, inner, trim):
    """交领后颈：内衬白领 + 外襟领圈，盖住领口裁边"""
    s = rig.s
    for r0, h, z, m, nm in ((.0605, .034, 1.468, inner, 'incol'), (.0720, .030, 1.452, trim, 'outcol')):
        o = lathe([(r0 + .012, -.012), (r0 + .004, .004), (r0, h), (r0 - .0035, h + .001), (r0 - .003, 0)], None, 56, 'Z', close=False)
        co = coords(o)
        # 前低后高
        co[:, 2] += np.where(co[:, 1] < 0, co[:, 1] * .42, co[:, 1] * .10)
        co[:, 2] -= np.clip(.02 - np.abs(co[:, 0]), 0, 1) * (co[:, 1] < 0) * .5
        set_coords(o, co * np.array([1.02, 1.0, 1.0]))
        xf(o, (0, .006 * s, z * s), scale=s)
        ch.add(subsurf(o), plain(nm, m, .8, 0, nscale=80, bump=.2), 300, 'torso')


def shots(ch, pv, HC, s=1.0, d=3.0):
    if pv:
        ch.shots(dict(front=dict(target=(0, -.08, 1.0 * s), dist=d * s, az=-24, el=6, fov=40, res=(560, 780)),
                      face=dict(target=(HC.x, HC.y - .03, HC.z - .02 * s), dist=.78 * s, az=-20, el=2, fov=36, res=(560, 780)),
                      back=dict(target=(0, 0, 1.0 * s), dist=d * s, az=140, el=8, fov=40, res=(560, 780))))
        return True
    return False


GOLD = (.62, .37, .11)


# ================================================================== 真理 / 玄清子 / 玄阴子
def taoist(kind, pv):
    reset()
    young, old, evil = kind == 'priest', kind == 'master', kind == 'sorcerer'
    if young:
        pose = dict(arm_L=(-.55, 0, .10), fore_L=(-.55, 0, 0), arm_R=(-.75, 0, .02), fore_R=(-.5, 0, 0))
        rig = Rig(pose)
    elif old:
        rig = Rig(dict(arm_L=(-.6, 0, -.18), fore_L=(-1.3, 0, 0), arm_R=(-.55, 0, .24), fore_R=(-1.4, 0, 0)))
    else:
        rig = Rig(dict(arm_L=(-.7, 0, -.20), fore_L=(-1.2, 0, 0), arm_R=(-.25, 0, .10), fore_R=(-.3, 0, 0)), 1.05)
    s = rig.s
    P = rig.P
    ch = Char(kind, rig)
    HC = HEAD_LOCAL * s
    H = head(HC, s, gaunt=(.25 if young else .75 if old else 1.0), mouth=0 if not evil else .05, brow=(.95 if young else 1.1 if old else 1.35), jaw=1.05 if young else .95, eye=.86 if not evil else .72,
             age=(.10 if young else .62 if old else .55), fangs=None, nose=1.1, sock=.86 if young else 1.0, cheek=.95 if young else 1.05)
    if evil:
        sk = corpse_skin('evil', (.46, .42, .40), (.24, .19, .22), (.22, .06, .10), (.10, .03, .16), (.075, .030, .085), (.12, .03, .06), vein_k=.45, tint_noise=.45)
        em = eye_mat((.62, .22, 1.0), .16, (.42, .36, .40), 2.2, (.55, .12, 1.0))
    else:
        sk = living_skin(old=1.0 if old else 0.0, base=(.50, .285, .185) if young else (.46, .27, .185), brow=(.020, .014, .012) if young else (.42, .40, .37))
        em = eye_mat((.075, .032, .014), .22, (.62, .58, .52), iris_r=.62)
    ch.add(H['skin'], sk, 3800, 'headneck')
    for e in H['eyes']:
        ch.add(e, em, 180, 'bone', bone='head')
    hcol = (.012, .010, .010) if young else (.50, .49, .46) if old else (.56, .55, .54)
    hm = hair_mat('hair', hcol, tuple(min(1, v * 1.7 + .03) for v in hcol))
    if not young:
        ch.add(brows(HC, s, hm, 1.5, down=.6 if evil else .1, L=.012 if not old else .022), None, 9999, 'bone', bone='head')
    ch.add(hair_shell(HC, s, hm, line=.062 if young else .072, puff=1.0), hm, 1500, 'bone', bone='head')
    # 发髻 + 簪 / 冠
    if young:
        cap = lathe([(.0835, .000), (.0860, .004), (.0868, .030), (.0850, .034), (.0840, .040), (.0850, .046), (.0830, .078), (.0740, .098), (.050, .108), (0, .110)], None, 56, 'Z', close=False)
        xf(cap, (0, HC.y + .010, HC.z + .040), (-.10, 0, 0), (.95, 1.13, 1))
        ch.add(subsurf(cap), plain('capm', (.022, .020, .026), .82, 0, nscale=420, bump=.4), 800, 'bone', bone='head')
        jd = sphere((0, HC.y - .0905, HC.z + .060), (.0115, .0045, .0145), plain('jade', (.09, .34, .22), .16, 0, nscale=40, bump=.03), 24)
        fr = torus((0, HC.y - .0890, HC.z + .060), .0135, .0022, plain('gold', GOLD, .3, 1.0), 'Y', 30, 8)
        ch.add(join([jd, xf(fr, scale=(1, 1, 1))], 'capjade'), None, 420, 'bone', bone='head')
        rib = [tube([(d * .012, HC.y + .100, HC.z + .058), (d * .035, HC.y + .125, HC.z - .02), (d * .045, HC.y + .140, HC.z - .14), (d * .055, HC.y + .165, HC.z - .29)], 1, plain('capm2', (.022, .020, .026), .82), 6, 6, r_fn=lambda t: .014 + .006 * t, flat=.10, up=(0, 1, 0)) for d in (1, -1)]
        ch.add(join(rib, 'rib'), None, 260, 'fn', fn=hairw(rig), flex=lambda c: np.clip((HC.z - c[:, 2]) / .28, 0, 1) * .9)
        bn = Vol((-.06, .02, 1.6), (.06, .16, 1.78), .003)
        bn.ell((0, .084, 1.700), (.036, .032, .040))
        ch.add(bn.mesh('bun'), hm, 260, 'bone', bone='head')
    else:
        b0 = HC + Vector((0, .006, .142)) * s
        bn = Vol(tuple(b0 - Vector((.07, .07, .06)) * s), tuple(b0 + Vector((.07, .07, .08)) * s), .003 * s)
        bn.ell(tuple(b0), (.036 * s, .036 * s, .036 * s))
        bn.disp(lambda X, Y, Z: np.sin(np.arctan2(X - b0.x, Y - b0.y) * 16 + (Z - b0.z) * 180) * .0014, .01)
        ch.add(bn.mesh('bun'), hm, 420, 'bone', bone='head')
        gm = plain('gold', GOLD if old else (.30, .28, .34), .28, 1.0, nscale=130, bump=.08, edge=.5)
        cr = [lathe([(.030, -.022), (.036, -.020), (.037, -.004), (.031, .000), (.030, -.004)], gm, 40, 'Z', tuple(b0), close=False)]
        # 偃月冠 / 鬼爪冠
        pts = arc(0, 0, .046, 200, 340, 14) if old else arc(0, 0, .050, 195, 345, 14)
        cres = tube([(x, 0, z + .042) for x, z in pts], 1, gm, 12, 2, r_fn=lambda t: .0022 + .0085 * math.sin(t * pi), flat=.6)
        cr.append(xf(cres, (b0.x, b0.y - .026 * s, b0.z - .010 * s)))
        cr.append(tube([(-.078, 0, 0), (0, 0, .002), (.078, 0, 0)], .0030, gm, 10, 4))
        xf(cr[-1], (b0.x, b0.y, b0.z + .006))
        cr.append(sphere((b0.x + .080, b0.y, b0.z + .006), .0062, plain('pearl', (.10, .36, .26) if old else (.30, .04, .50), .15, 0), 16))
        ch.add(join(cr, 'crown'), None, 900, 'bone', bone='head')
        if old:
            ch.add(beard(HC, s, hm, .24, 300), None, 9999, 'fn', fn=hairw(rig), flex=lambda c: np.clip((HC.z - .11 - c[:, 2]) / .2, 0, 1) * .45)
        else:
            ch.add(beard(HC, s, hm, .11, 60, mustache=True), None, 9999, 'bone', bone='head', flex=lambda c: np.clip((HC.z - .10 - c[:, 2]) / .1, 0, 1) * .4)
            ch.add(long_hair(HC, rig, hm, 380, (.50, .80), 0, back_only=True, w=(.005, .011)), None, 99999, 'fn', fn=hairw(rig), flex=lambda c: np.clip((HC.z - .10 - c[:, 2]) / .45, 0, 1) * .8)
    # ---- 衣袍
    bod = body_sdf(rig)
    if young:
        g, ends = gown(rig, .97, .235, .235, (.082, .080, .066), .52 * 1.0 + .10, waist=.92)
        hemz = .235
        grow = .085
    elif old:
        g, ends = gown(rig, .97, .10, .26, (.088, .115, .165), 1.0, waist=.95)
        hemz = .10
        grow = .07
    else:
        g, ends = gown(rig, .98, .10, .30, (.090, .120, .185), 1.04, waist=.93)
        tear(g, .10 * s, .7, 22, 5, .58)
        hemz = .10
        grow = .085
    rest(g)
    simulate([(g, dict(grow=grow, pin=pin_neck(rig), bend=.9, mass=.33))], [bod], 40)
    if young:
        rb, rd = (.46, .245, .052), (.27, .13, .026)
        trim = (.020, .018, .024)
        ex = chainx(lapel(col=trim, low=1.02), back_badge('bagua.png', 1.235, .118), band_ends(ends, .030, trim, None))
        mt = silk('robe', rb, rd, damask=.18, rough=.78, extra=ex, trim=[(0, hemz + .045, trim)], sheen_dirt=.55, hem_dirt=(.10, .070, .042), thread=2200)
    elif old:
        rb, rd = (.085, .135, .205), (.036, .060, .098)
        trim = (.018, .020, .030)
        ex = chainx(lapel(col=trim, low=1.02), back_badge('bagua.png', 1.22, .125), band_ends(ends, .045, trim, (.40, .25, .075)))
        mt = silk('robe', rb, rd, damask=.30, rough=.70, extra=ex, trim=[(0, hemz + .055, trim)], sheen_dirt=.4, thread=2200)
    else:
        rb, rd = (.022, .016, .030), (.008, .006, .012)
        trim = (.17, .022, .115)
        ex = chainx(lapel(col=trim, low=1.02, s=s, inner=(.10, .015, .07)), back_badge('bagua.png', 1.24 * s, .125 * s), band_ends(ends, .055, trim, (.36, .24, .09), s))
        mt = silk('robe', rb, rd, damask=.9, dam_col=(.105, .040, .135), dam_scale=.17, rough=.48, extra=ex, hem=('hem.png', hemz * s, .26, 3), sheen_dirt=.6, metal_dam=.3)
    ch.add(subsurf(g), mt, 6200, 'robe', follow=.62, flex=lambda c: np.clip((.62 * s - c[:, 2]) / (.45 * s), 0, 1) * .5)
    # 束腕（真理）
    if young:
        for S in 'LR':
            e, w = Vector(P['fore_' + S]), Vector(P['hand_' + S])
            q = Vol(np.minimum(e, w) - .10, np.maximum(e, w) + .10, .0032)
            D = (w - e).normalized()
            for i in range(9):
                t = .42 + i * .060
                q.cap(e.lerp(w, t) - D * .006, e.lerp(w, t) + D * .006, .0430 - i * .0010, None, .004)
            ch.add(q.mesh('wrap' + S), plain('wrapm', (.030, .027, .030), .9, 0, nscale=200, bump=.4), 520, 'sleeve', S=S)
            rs = []
            s1 = D.cross(Vector((1, 0, 0))).normalized()
            s2 = D.cross(s1)
            for t0, tl in ((.60, .10), (.60, -.10), (.78, .10), (.78, -.10)):
                rs.append(tube([e.lerp(w, t0 + tl * math.sin(k / 20 * 2 * pi)) + (s1 * math.cos(k / 20 * 2 * pi) + s2 * math.sin(k / 20 * 2 * pi)) * .0432 for k in range(20)], .0019, plain('red', (.34, .014, .012), .7), 6, 2, True))
            ch.add(join(rs, 'cord' + S), None, 520, 'sleeve', S=S)
    hands(ch, rig, sk, dict(L=(18, 26, 16), R=(34, 48, 30)) if not old else (24, 34, 20), 22 if evil else 0, .75 if evil or old else .25, .86 if not young else .95, cm=claw_mat((.10, .05, .11), (.03, .01, .04)))
    legs_shoes(ch, rig, (.20, .19, .17) if young else (.05, .05, .06), white_sock=not evil)
    # ---- 腰带与法器
    bm = plain('beltm', (.024, .020, .022) if not evil else (.13, .018, .09), .6, 0, nscale=60, bump=.3, edge=.4)
    rx, ry = (.176, .130) if young else (.182, .136)
    ch.add(belt(rig, 1.025, rx, ry, .052, bm), None, 520, 'torso')
    gm = plain('gold', GOLD, .3, 1.0, nscale=110, bump=.1, edge=.4)
    bk = [torus((0, -(ry + .014) * s, 1.025 * s), .024 * s, .0055 * s, gm, 'Y', 36, 10), sphere((0, -(ry + .014) * s, 1.025 * s), (.013 * s, .006 * s, .013 * s), plain('jade', (.09, .34, .22) if not evil else (.32, .03, .5), .16, 0), 20)]
    ch.add(join(bk, 'buckle'), None, 420, 'bone', bone='hips')
    if young or old:
        # 符纸一叠 + 八卦镜 + 葫芦
        n = N('fu')
        uv = n.new('ShaderNodeUVMap', uv_map='src').outputs[0]
        fm = n.done(n.image(tex('fu1.png'), uv)[0], .85, 0)
        for i in range(4):
            w, l = .040, .105
            x, y = .098 + i * .013, -(ry + .006 - i * .012)
            vs = [(x + (j - .5) * w * .86, y + (j - .5) * w * .5 - .004 * math.sin(k * 1.1), 1.012 - k / 4 * l) for k in range(5) for j in (0, 1)]
            fu = mesh_obj('fu', vs, [(k * 2, k * 2 + 1, k * 2 + 3, k * 2 + 2) for k in range(4)])
            u = fu.data.uv_layers.new(name='src')
            for lp in fu.data.loops:
                u.data[lp.index].uv = (lp.vertex_index % 2, 1 - (lp.vertex_index // 2) / 4)
            ch.add(fu, fm, 99, 'bone', bone='hips', flex=lambda c: np.clip((1.0 - c[:, 2]) / .1, 0, 1) * .8)
        hu = lathe([(0, -.058), (.026, -.054), (.037, -.036), (.035, -.016), (.020, .002), (.0165, .008), (.023, .020), (.024, .032), (.016, .043), (.0075, .050), (.0070, .060), (0, .061)], plain('gourd', (.40, .19, .055), .32, 0, nscale=24, bump=.12, dark=(.20, .08, .02)), 40, 'Z')
        xf(hu, (-.150, -.095, .93))
        ch.add(hu, None, 520, 'bone', bone='hips')
        ch.add(join([tube([(-.150, -.095, .985), (-.146, -.098, 1.01), (-.140, -.100, 1.03)], .0024, plain('red', (.34, .014, .012), .7), 6, 4), torus((-.150, -.095, .934), .0195, .0032, plain('red', (.34, .014, .012), .7), 'Z', 24, 8)], 'gcord'), None, 160, 'bone', bone='hips')
    if young:
        # 斜背桃木剑
        wood = plain('peach', (.24, .070, .026), .42, 0, nscale=40, bump=.3)
        a, b = Vector((.200, .165, 1.560)), Vector((-.170, .185, .900))
        D = (b - a).normalized()
        sd = D.cross(Vector((0, 1, 0))).normalized()
        sw = [tube([a, a.lerp(b, .5), b], 1, wood, 8, 3, r_fn=lambda t: .021 * (1 if t < .92 else (1 - t) / .08 + .05), flat=.30, up=(0, 1, 0)),
              tube([a - D * .012, a - D * .10], .0125, plain('red', (.34, .014, .012), .7), 12, 4),
              tube([a - sd * .048 - D * .006, a - D * .012, a + sd * .048 - D * .006], .0095, gm, 12, 5), sphere(a - D * .112, .0155, gm, 18)]
        st = tube([(.125, .10, 1.475), (.130, -.02, 1.492), (.095, -.118, 1.40), (.0, -.138, 1.25), (-.115, -.122, 1.10), (-.180, -.02, 1.03), (-.120, .12, 1.00)], 1, bm, 8, 8, r_fn=lambda t: .017, flat=.18, up=(0, -1, .2))
        ch.add(join(sw, 'backsword'), None, 900, 'bone', bone='chest')
        ch.add(st, None, 420, 'torso')
    if old or evil:
        # 拂尘（左手）
        w = Vector(P['hand_L'])
        f = rig.dir('hand_L', (0, -1, 0))
        up = rig.dir('hand_L', (0, 0, 1))
        c = w + f * .085 * s + rig.dir('hand_L', (-1, 0, 0)) * .012
        axis = (up * .9 + rig.dir('hand_L', (-1, 0, 0)) * .25).normalized()
        wd = plain('whisk', (.075, .026, .012) if old else (.018, .012, .018), .32, 0, edge=.5)
        st = [tube([c - axis * .16, c, c + axis * .15], .0085, wd, 14, 4), sphere(c + axis * .155, .015, gm, 20), sphere(c - axis * .165, .012, gm, 16)]
        ch.add(join(st, 'whiskstick'), None, 420, 'bone', bone='hand_L')
        rs = []
        top = c + axis * .165
        for i in range(170):
            a = rnd.uniform(0, 2 * pi)
            q = Vector((math.cos(a), math.sin(a), 0)) * rnd.uniform(.004, .032)
            rs.append([top, top + axis * .035 + q * .6, top + axis * .02 + q * 1.7 + Vector((0, -.05, -.06)), top + q * 2.4 + Vector((0, -.07, -.22)), top + q * 2.7 + Vector((rnd.uniform(-.02, .02), -.06 + rnd.uniform(-.02, .02), -.42 * rnd.uniform(.8, 1.1)))])
        ch.add(strips(rs, hair_mat('whair', (.55, .54, .50), (.80, .78, .74)), 7, (.003, .006), 2), None, 99999, 'bone', bone='hand_L', flex=lambda c, t=top: np.clip((t.z - c[:, 2]) / .4, 0, 1) * .9)
    if evil:
        w = Vector(P['hand_R'])
        f = rig.dir('hand_R', (0, -1, 0))
        fr = rig.dir('hand_R', (0, 0, 1))
        c = w + f * .088 * s
        ax = (fr * .93 + f * .34).normalized()
        n = N('evilsword')
        x = n.noise(60, 5, .6)
        v = n.voro(60, 'DISTANCE_TO_EDGE')
        ru = n.ramp(v, (.0, 1.0), (.05, 0.0))
        bl = n.done(n.mix(x, (.03, .025, .04), (.12, .11, .14)), .26, 1.0, n.bump(x, .2, .001), emis=n.mix(ru, 0.0, (.45, .06, .9)), estr=1.6)
        sw = [tube([c + ax * .055, c + ax * .5, c + ax * .93, c + ax * 1.02], 1, bl, 8, 4, r_fn=lambda t: .021 * min(1, (1 - t) * 9 + .04), flat=.22, up=tuple(f)),
              tube([c - ax * .09, c + ax * .05], .0125, plain('grip', (.10, .012, .06), .7), 14, 3)]
        sd = ax.cross(f).normalized()
        gd = plain('dsteel', (.10, .09, .12), .3, 1.0, edge=.7)
        sw += [tube([c + ax * .075 + sd * .070, c + ax * .050 + sd * .035, c + ax * .052, c + ax * .050 - sd * .035, c + ax * .075 - sd * .070], .0085, gd, 12, 6), sphere(c - ax * .10, .017, gd, 18)]
        ch.add(join(sw, 'esword'), None, 1200, 'bone', bone='hand_R')
        # 颈间骨珠
        bone_ = plain('bone', (.48, .42, .30), .5, 0, nscale=60, bump=.3)
        bs = []
        for i in range(26):
            t = (i / 26) * 2 * pi
            if math.cos(t) > .75:
                continue
            x, z = math.sin(t) * .098 * s, (1.375 + math.cos(t) * .125) * s
            ok, loc, nn, _ = g.ray_cast(Vector((x, -1, z)), Vector((0, 1, 0)))
            y = loc.y if ok else -.13
            bs.append(sphere((x, y - .010, z), (.0135 if i % 5 else .021), bone_, 12))
        ch.add(join(bs, 'skulls'), None, 900, 'torso')
    neck_collar(ch, rig, (.70, .67, .60) if not evil else (.10, .015, .07), trim)
    delete(bod)
    if not shots(ch, pv, HC, s):
        ch.finish(2048, emis=evil)


# ================================================================== 红衣厉鬼
def ghost(pv):
    reset()
    rig = Rig(dict(arm_L=(-1.25, 0, .10), arm_R=(-1.25, 0, -.10), fore_L=(-.1, 0, 0), fore_R=(-.1, 0, 0), hand_L=(.6, 0, 0), hand_R=(.6, 0, 0)), 1.0, arm=(.165, 1.43, 0))
    ch = Char('ghost', rig)
    HC = HEAD_LOCAL.copy()
    H = head(HC, .97, gaunt=.8, mouth=.75, brow=.55, jaw=.82, eye=1.15, age=.40, fangs=.55, nose=.9, sock=1.12, cheek=.95, neck_r=.040)
    sk = corpse_skin('ghostskin', (.60, .59, .60), (.36, .35, .40), (.30, .10, .13), (.12, .10, .24), (.035, .012, .025), (.30, .010, .015), vein_k=.75, tint_noise=.45)
    ch.add(H['skin'], sk, 3600, 'headneck')
    em = eye_mat((.75, .06, .03), .10, (.60, .50, .48), 1.5, (1.0, .04, .02), iris_r=.42)
    for e in H['eyes']:
        ch.add(e, em, 180, 'bone', bone='head')
    ch.add(join(H['teeth'], 'teeth'), None, 520, 'bone', bone='head')
    hm = hair_mat('hair', (.008, .007, .009), (.040, .036, .046), rough=.36)
    ch.add(hair_shell(HC, .985, hm, line=.066, side=-.02), hm, 1200, 'bone', bone='head')
    ch.add(long_hair(HC, rig, hm, 620, (.62, 1.0), .16, w=(.004, .010), wild=.035), None, 99999, 'fn', fn=hairw(rig), flex=lambda c: np.clip((HC.z - .06 - c[:, 2]) / .5, 0, 1) * 1.1)
    # 血泪
    tr = []
    for d in (1, -1):
        for k in range(2):
            x = d * (.0275 + k * .009)
            tr.append(tube([(x, HC.y - .0835, HC.z - .013), (x * 1.02, HC.y - .0865, HC.z - .030), (x * 1.05, HC.y - .080, HC.z - .055 - k * .012), (x * 1.0, HC.y - .070, HC.z - .080 - k * .016)], 1, plain('bloodtear', (.20, .004, .004), .15, 0, dirt=False), 6, 4, r_fn=lambda t: .0016 * (1 - t * .5), flat=.5))
    ch.add(join(tr, 'tears'), None, 200, 'bone', bone='head')
    bod = body_sdf(rig, .88, legs=False)
    g, ends = gown(rig, .86, .06, .34, (.078, .110, .200), 1.10, waist=.84, flat=.86, shoulder=.066, back=.05)
    tear(g, .06, 1.5, 20, 9, .46)
    rest(g)
    simulate([(g, dict(grow=.11, pin=pin_neck(rig), bend=.5, mass=.25))], [bod], 44)
    gold = (.44, .26, .070)
    ex = chainx(lapel(col=(.30, .19, .055), low=1.02, inner=(.30, .02, .02)), band_ends(ends, .060, (.045, .008, .012), gold))
    ch.add(subsurf(g), silk('gown', (.36, .010, .014), (.150, .004, .007), damask=.55, dam_col=(.42, .16, .040), dam_scale=.17, metal_dam=.4, rough=.42, extra=ex, hem=('hem.png', .10, .22, 3), sheen_dirt=.6, hem_dirt=(.020, .004, .006), blood=.6), 6000, 'robe', follow=.15, flex=lambda c: np.clip((.95 - c[:, 2]) / .8, 0, 1) * 1.25)
    ch.add(belt(rig, 1.03, .152, .112, .075, plain('sash', (.030, .008, .012), .5, 0, nscale=50, dark=(.012, .004, .006))), None, 420, 'torso')
    hands(ch, rig, sk, (14, 20, 14), 34, 1.0, .74, 8, cm=claw_mat((.22, .012, .015), (.06, .004, .006)), palm_in=.1)
    # 凤冠残饰
    gm = plain('gold', GOLD, .28, 1.0, nscale=110, bump=.12, edge=.5)
    fr = []
    for i in range(9):
        a = -1.15 + i * .2875
        x, y = math.sin(a) * .088, -math.cos(a) * .102
        z = HC.z + .082 + .014 * math.cos(a * 1.5)
        q = lathe([(0, -.004), (.013, -.003), (.0155, 0), (.013, .003), (0, .004)], gm, 20, 'Y')
        xf(q, (x, HC.y + y + .004, z + .002), (0, 0, -a))
        fr.append(q)
        fr.append(sphere((x * 1.05, HC.y + y * 1.06, z + .002), .0055, plain('ruby', (.40, .008, .012), .12, 0, dirt=False), 12))
        fr.append(tube([(x * 1.02, HC.y + y * 1.02, z + .010), (x * 1.08, HC.y + y * 1.06, z + .034 + (.022 if i % 2 == 0 else .006))], 1, gm, 8, 3, r_fn=lambda t: .0046 * (1 - t) + .0006))
    for d in (1, -1):
        for k in range(3):
            x = d * (.080 + k * .006)
            for j in range(7):
                fr.append(sphere((x, HC.y - .046 + k * .016, HC.z + .064 - j * .013), .0034, gm if j % 3 else plain('pearl', (.55, .50, .42), .2, 0), 8))
    ch.add(join(fr, 'phoenix'), None, 2600, 'bone', bone='head')
    neck_collar(ch, rig, (.30, .02, .02), (.30, .19, .055))
    delete(bod)
    if not shots(ch, pv, HC):
        ch.finish(2048, emis=True)


# ================================================================== 黑白无常
def wuchang(black, pv):
    reset()
    kind = 'wuBlack' if black else 'wuWhite'
    s = 1.16 if black else 1.14
    rig = Rig(dict(arm_L=(-.35, 0, .16), arm_R=(-.5, 0, -.12), fore_L=(-.55, 0, 0), fore_R=(-.6, 0, 0), hand_L=(.1, 0, 0), hand_R=(.1, 0, 0)), s)
    P = rig.P
    ch = Char(kind, rig)
    HC = HEAD_LOCAL * s
    H = head(HC, s, gaunt=.4 if black else 1.0, mouth=.35 if black else .85, brow=1.7 if black else .8, jaw=1.25 if black else .95, eye=1.1, age=.55, fangs=1.0 if black else .5, sock=1.0, snarl=.9 if black else 0, nose=1.2)
    if black:
        sk = corpse_skin('bskin', (.085, .080, .095), (.030, .028, .036), (.085, .02, .022), (.015, .012, .030), (.010, .008, .012), (.12, .012, .015), tint_noise=.6)
        em = eye_mat((1.0, .50, .10), .14, (.58, .50, .38), 1.5, (1.0, .35, .05))
    else:
        sk = corpse_skin('wskin', (.68, .67, .64), (.42, .41, .42), (.42, .16, .16), (.20, .18, .28), (.055, .045, .070), (.42, .02, .025), tint_noise=.35)
        em = eye_mat((.20, .55, .95), .12, (.66, .64, .60), 1.3, (.15, .45, 1.0))
    ch.add(H['skin'], sk, 3600, 'headneck')
    for e in H['eyes']:
        ch.add(e, em, 180, 'bone', bone='head')
    ch.add(join(H['teeth'], 'teeth'), None, 520, 'bone', bone='head')
    hc = (.010, .009, .011)
    hm = hair_mat('hair', hc, (.045, .040, .046))
    ch.add(hair_shell(HC, s, hm, line=.055), hm, 900, 'bone', bone='head')
    ch.add(brows(HC, s, hm, 2.2 if black else 1.0, down=1.0 if black else -.6, n=110, L=.018), None, 9999, 'bone', bone='head')
    ch.add(long_hair(HC, rig, hm, 260, (.36, .60), 0, back_only=True), None, 99999, 'fn', fn=hairw(rig), flex=lambda c: np.clip((HC.z - .10 - c[:, 2]) / .4, 0, 1) * .8)
    if black:
        ch.add(beard(HC, s, hm, .15, 280, (.0030, .0060)), None, 9999, 'bone', bone='head', flex=lambda c: np.clip((HC.z - .12 - c[:, 2]) / .14, 0, 1) * .35)
    else:
        tn = N('tongue')
        k = tn.noise(60, 5)
        tm = tn.done(tn.mix(k, (.24, .010, .015), (.50, .035, .040)), .22, 0, tn.bump(k, .4, .002))
        y0 = HC.y - .080 * s
        t = tube([(0, y0 + .02, HC.z - .072 * s), (0, y0 - .016, HC.z - .074 * s), (.002, y0 - .030, HC.z - .110 * s), (.006, y0 - .022, HC.z - .20 * s), (.004, y0 - .034, HC.z - .32 * s), (-.004, y0 - .030, HC.z - .43 * s)], 1, tm, 14, 7, r_fn=lambda q: .0155 * s * (1 - .10 * math.sin(q * 5)) * (1 if q < .85 else math.sqrt(max(.02, (1 - q) / .15))), flat=.34, up=(0, -1, 0))
        ch.add(t, None, 420, 'fn', fn=lambda c, W: W['head'].__iadd__(1), flex=lambda c: np.clip((HC.z - .10 * s - c[:, 2]) / .3, 0, 1) * .55)
    # 高帽
    hb = HC.z + .058 * s
    tall = .46 * s
    hat = lathe([(.092 * s, 0), (.096 * s, .006), (.096 * s, .030), (.092 * s, .034), (.088 * s, .10 * s), (.079 * s, tall * .6), (.070 * s, tall * .94), (.060 * s, tall), (0, tall + .004)], None, 64, 'Z', close=False)
    co = coords(hat)
    co[:, 0] += fbm(co[:, 0], co[:, 1], co[:, 2], 9, 3, 3) * .006
    co[:, 1] = co[:, 1] * 1.10 + co[:, 2] ** 2 * .16
    set_coords(hat, co)
    n = N('hat')
    ob = n.xyz()
    cm = n.new('ShaderNodeCombineXYZ')
    n.put(cm.inputs[0], n.math('ADD', n.math('DIVIDE', ob[0], .105 * s), .5))
    n.put(cm.inputs[1], n.math('DIVIDE', n.math('SUBTRACT', ob[2], hb + .055), tall * .86))
    nd = n.new('ShaderNodeTexImage', image=tex('pl_black.png' if black else 'pl_white.png'), extension='CLIP')
    n.put(nd.inputs[0], cm.outputs[0])
    msk = n.math('MULTIPLY', nd.outputs[1], n.math('LESS_THAN', ob[1], HC.y))
    nb = n.noise(30, 6, .65)
    bc = n.mix(n.ramp(nb, (.3, 0.0), (.7, 1.0)), (.010, .009, .013) if black else (.40, .385, .34), (.026, .024, .032) if black else (.66, .64, .58))
    hatm = n.done(n.mix(n.ao(.02, .1, .9), (.01, .01, .01), n.mix(msk, bc, nd.outputs[0])), .8, 0, n.bump(n.noise(500, 3), .3, .0006))
    xf(hat, (0, HC.y + .010 * s, hb), (-.06, 0, 0))
    ch.add(subsurf(hat), hatm, 900, 'bone', bone='head')
    # 帽侧纸钱飘带
    pm = plain('spaper', (.60, .56, .46) if not black else (.075, .068, .085), .85, 0, nscale=60)
    rb = [tube([(d * .098 * s, HC.y + .01, hb + .03), (d * .130 * s, HC.y + .02, hb - .05), (d * .140 * s, HC.y + .01, hb - .20), (d * .165 * s, HC.y + .03, hb - .40)], 1, pm, 6, 6, r_fn=lambda t: .013 * s, flat=.07, up=(0, 1, 0)) for d in (1, -1)]
    ch.add(join(rb, 'ribbons'), None, 260, 'fn', fn=hairw(rig), flex=lambda c: np.clip((hb - c[:, 2]) / .4, 0, 1) * 1.0)
    # 长袍
    bod = body_sdf(rig, .98)
    g, ends = gown(rig, 1.0, .10, .265, (.092, .120, .185), 1.02, waist=.93)
    tear(g, .10 * s, .7, 22, 5, .47)
    rest(g)
    simulate([(g, dict(grow=.08, pin=pin_neck(rig), bend=.8, mass=.33))], [bod], 40)
    if black:
        b_, d_ = (.024, .022, .030), (.009, .008, .012)
        trim, inner = (.115, .100, .085), (.20, .015, .018)
    else:
        b_, d_ = (.60, .585, .53), (.34, .325, .28)
        trim, inner = (.045, .042, .050), (.42, .40, .36)
    ex = chainx(lapel(col=trim, low=1.02, s=s, inner=inner), band_ends(ends, .050, trim, None, s))
    ch.add(subsurf(g), silk('robe', b_, d_, damask=.35, rough=.72, extra=ex, trim=[(0, .16 * s, trim)], sheen_dirt=.75, hem_dirt=(.055, .040, .028), thread=2000), 6200, 'robe', follow=.55, flex=lambda c: np.clip((.65 * s - c[:, 2]) / (.5 * s), 0, 1) * .55)
    # 麻绳腰带
    hemp = plain('hemp', (.42, .31, .17), .92, 0, nscale=320, bump=.8, dark=(.20, .13, .06))
    rp = []
    for k in range(3):
        rp.append(tube([(math.sin(a) * .184 * s, -math.cos(a) * .138 * s, (1.005 + k * .020 + .006 * math.sin(a * 2 + k)) * s) for a in np.linspace(0, 2 * pi, 28, False)], .0098 * s, hemp, 10, 2, True))
    for d in (1, -1):
        rp.append(tube([(d * .012, -.150 * s, 1.01 * s), (d * .030, -.170 * s, .92 * s), (d * .040, -.185 * s, .74 * s), (d * .055, -.190 * s, .55 * s)], .0085 * s, hemp, 8, 6))
    ch.add(join(rp, 'hempbelt'), None, 1400, 'fn', fn=lambda c, W: W['hips'].__iadd__(1), flex=lambda c: np.clip((.95 * s - c[:, 2]) / .4, 0, 1) * .4)
    hands(ch, rig, sk, dict(L=(46, 62, 36), R=(60, 72, 42)), 26 if not black else 20, .8, .86 if not black else 1.05)
    legs_shoes(ch, rig, (.05, .05, .06) if black else (.40, .38, .34))
    # 法器：哭丧棒 / 锁链 + 令牌
    def grip(S):
        w = Vector(P['hand_' + S])
        f = rig.dir('hand_' + S, (0, -1, 0))
        inn = rig.dir('hand_' + S, (-1 if S == 'L' else 1, 0, 0))
        return w + f * .080 * s + inn * .026 * s, rig.dir('hand_' + S, (0, 0, 1)), f
    iron = plain('iron', (.12, .115, .13), .42, 1.0, nscale=90, bump=.3, edge=.8, dark=(.06, .035, .022))
    if not black:
        c, ax, f = grip('R')
        ax = (ax * .55 + Vector((-.62, 0, 1)) * .9).normalized()
        st = [tube([c - ax * .55, c, c + ax * .72], .0135 * s, plain('stick', (.30, .20, .10), .7, 0, nscale=40, bump=.4), 14, 5)]
        ch.add(join(st, 'staff'), None, 300, 'bone', bone='hand_R')
        rs = []
        for i in range(150):
            t = rnd.uniform(-.05, .72)
            a = rnd.uniform(0, 2 * pi)
            p0 = c + ax * t
            o = Vector((math.cos(a), math.sin(a), .1)) * .05
            rs.append([p0, p0 + o, p0 + o * 1.5 + Vector((0, 0, -.07)), p0 + o * 1.6 + Vector((0, 0, -.17))])
        ch.add(strips(rs, plain('mourn', (.72, .70, .64), .9, 0, nscale=50), 9, (.018, .030), 1), None, 99999, 'bone', bone='hand_R', flex=lambda q: np.full(len(q), .6))
    else:
        c, ax, f = grip('L')
        n = N('token')
        q = n.xyz()
        k = n.noise(40, 5)
        tk = n.done(n.mix(k, (.045, .012, .008), (.13, .036, .020)), .4, 0, n.bump(k, .3, .001))
        up = Vector((0, 0, 1))
        bd = plate(smooth2d([(-.055, -.12), (-.055, .08), (-.035, .11), (0, .135), (.035, .11), (.055, .08), (.055, -.12)], 4), .018, tk, .003)
        bd.data.transform(Matrix.Rotation(pi / 2, 4, 'X'))
        xf(bd, tuple(c + f * .02 + up * .10), scale=s)
        ch.add(bd, None, 420, 'bone', bone='hand_L')
        rim = tube([(x * s + c.x + f.x * .02, c.y + f.y * .02 - .010 * s, c.z + f.z * .02 + (z + .10) * s) for x, z in smooth2d([(-.045, -.108), (-.045, .074), (-.028, .100), (0, .120), (.028, .100), (.045, .074), (.045, -.108)], 3)], .0030 * s, plain('gold', GOLD, .3, 1.0), 6, 1, True)
        ch.add(rim, None, 400, 'bone', bone='hand_L')
    # 锁链：右手垂下 / 斜挎
    def links(pts, r, wr):
        P_ = catmull(pts, 12)
        L = [0]
        for a, b in zip(P_, P_[1:]):
            L.append(L[-1] + (b - a).length)
        out = []
        step = r * 2.55
        m = int(L[-1] / step)
        arr = np.array([tuple(q) for q in P_])
        for i in range(m):
            q = [float(np.interp(i * step, L, arr[:, k])) for k in range(3)]
            q2 = [float(np.interp(min(L[-1], i * step + .004), L, arr[:, k])) for k in range(3)]
            d = (Vector(q2) - Vector(q))
            if d.length < 1e-6:
                continue
            o = torus((0, 0, 0), r, wr, iron, 'Z', 14, 6)
            xf(o, scale=(.72, 1.30, 1))
            R = d.to_track_quat('Y', 'Z').to_matrix().to_4x4() @ Matrix.Rotation((i % 2) * pi / 2, 4, 'Y')
            o.data.transform(Matrix.Translation(q) @ R)
            out.append(o)
        return out
    c, ax, f = grip('R')
    if black:
        ch.add(join(links([c + Vector((0, 0, .06)), c + Vector((.01, -.02, -.10)), c + Vector((.02, -.05, -.42)), c + Vector((.01, -.03, -.78))], .021 * s, .0055 * s), 'chainR'), None, 2400, 'bone', bone='hand_R', flex=lambda q, z=c.z: np.clip((z - q[:, 2]) / .8, 0, 1) * .9)
        def y_at(x, z):
            ok, loc, nn, _ = g.ray_cast(Vector((x, -1, z)), Vector((0, 1, 0)))
            return loc.y - .022 if ok else -.16
        pt = [(x * s, y_at(x * s, z * s), z * s) for x, z in ((.13, 1.475), (.095, 1.40), (.04, 1.29), (-.03, 1.18), (-.10, 1.08))]
        ch.add(join(links(pt, .021 * s, .0055 * s), 'chainB'), None, 1500, 'torso')
    neck_collar(ch, rig, inner, trim)
    delete(bod)
    if not shots(ch, pv, HC, s, 3.5):
        ch.finish(2048, emis=True)


# ================================================================== 阴兵
def soldier(pv):
    reset()
    s = 1.03
    rig = Rig(dict(arm_L=(-.32, 0, -.10), fore_L=(-.30, 0, 0), arm_R=(-.25, 0, .06), fore_R=(-.45, 0, 0), hand_R=(.35, 0, 0)), s)
    P = rig.P
    ch = Char('soldier', rig)
    HC = HEAD_LOCAL * s
    H = head(HC, s, gaunt=1.0, mouth=.6, brow=1.3, jaw=1.05, eye=1.1, age=.95, fangs=.5, sock=1.12)
    sk = corpse_skin('sskin', (.225, .285, .330), (.080, .110, .140), (.10, .05, .06), (.02, .045, .085), (.012, .018, .028), (.05, .03, .045))
    ch.add(H['skin'], sk, 2800, 'headneck')
    for e in H['eyes']:
        ch.add(e, eye_mat((.35, .80, 1.0), .12, (.40, .50, .56), 3.2, (.20, .65, 1.0)), 180, 'bone', bone='head')
    ch.add(join(H['teeth'], 'teeth'), None, 420, 'bone', bone='head')
    steel = plain('steel', (.17, .175, .195), .40, 1.0, nscale=60, bump=.35, edge=.9, dark=(.075, .055, .042))
    gm = plain('bronze', (.42, .24, .085), .36, 1.0, nscale=80, bump=.2, edge=.6, dark=(.16, .12, .055))
    # 盔
    hz = HC.z + .026 * s
    hl = [lathe([(.104 * s, -.012), (.109 * s, 0), (.110 * s, .020), (.104 * s, .060 * s), (.088 * s, .105 * s), (.058 * s, .140 * s), (.022 * s, .158 * s), (.014 * s, .170 * s), (0, .172 * s)], steel, 56, 'Z', (0, 0, 0), close=False),
          lathe([(.108 * s, -.016), (.116 * s, -.012), (.118 * s, .004), (.116 * s, .020), (.109 * s, .024)], gm, 56, 'Z', close=False)]
    for i in range(8):
        a = i / 8 * 2 * pi
        hl.append(tube([(math.sin(a) * .1105 * s, math.cos(a) * .1105 * s, .02), (math.sin(a) * .1045 * s, math.cos(a) * .1045 * s, .065 * s), (math.sin(a) * .062 * s, math.cos(a) * .062 * s, .139 * s), (math.sin(a) * .016 * s, math.cos(a) * .016 * s, .164 * s)], .0040 * s, gm, 8, 5))
    hl += [lathe([(0, .165 * s), (.018 * s, .168 * s), (.014 * s, .185 * s), (.006 * s, .20 * s), (.005 * s, .30 * s), (.011 * s, .305 * s), (0, .33 * s)], gm, 20, 'Z')]
    vz = plate(smooth2d([(-.098, -.052), (-.060, -.112), (0, -.132), (.060, -.112), (.098, -.052), (0, -.075)], 5), .006, gm, .0015)
    hl.append(xf(vz, (0, .0, .006), (-.22, 0, 0), s))
    hh = join(hl, 'helm')
    xf(hh, (0, HC.y + .004, hz), scale=(.96, 1.06, 1))
    ch.add(hh, None, 2000, 'bone', bone='head')
    red = hair_mat('plume', (.10, .006, .006), (.34, .020, .016), (1, 1, .05), .6)
    pz = hz + .30 * s
    rs = [[(0, HC.y, pz), (math.sin(a) * .020, HC.y + math.cos(a) * .020, pz + .012), (math.sin(a) * .042, HC.y + math.cos(a) * .042, pz - .03), (math.sin(a) * .050 + rnd.uniform(-.01, .01), HC.y + math.cos(a) * .050 + rnd.uniform(-.01, .01), pz - .12 * rnd.uniform(.7, 1.1))] for a in rnd.uniform(0, 2 * pi, 110)]
    ch.add(strips(rs, red, 3, (.004, .008), 1), None, 9999, 'bone', bone='head', flex=lambda c: np.clip((pz - c[:, 2]) / .12, 0, 1) * .6)
    # 札甲片
    def scales(grid, w, h, mat, out=.0):
        """grid: [(中心, 法线, 上方向)]"""
        ob = []
        base = plate([(-w * .46, -h * .5), (-w * .46, h * .5), (w * .46, h * .5), (w * .46, -h * .5), (w * .30, -h * .62), (-w * .30, -h * .62)], .0032 * s, mat, .0010, seg=1)
        for c, nn, up in grid:
            z = Vector(nn).normalized()
            y = (Vector(up) - z * Vector(up).dot(z)).normalized()
            x = y.cross(z)
            R = Matrix((x, y, z)).transposed().to_4x4()
            t = Matrix.Rotation(-.16, 4, 'X')
            o = dup(base)
            o.data.transform(Matrix.Translation(Vector(c)) @ R @ t)
            ob.append(o)
        delete(base)
        return join(ob, 'scales')
    bod = body_sdf(rig, 1.04)
    g, ends = gown(rig, 1.02, .44, .245, (.080, .078, .064), .85, waist=1.0)
    tear(g, .44 * s, .7, 26, 5, .5)
    rest(g)
    simulate([(g, dict(grow=.07, pin=pin_neck(rig), bend=.9, mass=.33))], [bod], 34)
    ch.add(subsurf(g), silk('tunic', (.040, .048, .075), (.016, .019, .030), damask=0, rough=.85, trim=[(0, .50 * s, (.13, .018, .016))], sheen_dirt=1.1, blood=.5, thread=1700), 3400, 'robe', follow=.7, flex=lambda c: np.clip((.62 * s - c[:, 2]) / .2, 0, 1) * .4)
    grid = []
    for r_ in range(11):
        z = (1.425 - r_ * .042) * s
        k = 24 if z > 1.0 else 26
        for i in range(k):
            a = (i + (r_ % 2) * .5) / k * 2 * pi
            rx, ry = (.182, .138)
            if z > 1.36 * s:
                rx, ry = .182 - (z / s - 1.36) * .35, .138 - (z / s - 1.36) * .22
            c = Vector((math.sin(a) * rx * s, -math.cos(a) * ry * s, z))
            if abs(c.x) > .150 * s and z > 1.30 * s:
                continue
            grid.append((c, (math.sin(a) * ry, -math.cos(a) * rx, .05), (0, 0, 1)))
    ch.add(scales(grid, .047 * s, .054 * s, steel), None, 5200, 'torso')
    # 甲裙（前后左右四片）
    grid = []
    for r_ in range(8):
        z = (.955 - r_ * .044) * s
        k = 28
        for i in range(k):
            a = (i + (r_ % 2) * .5) / k * 2 * pi
            m = (a / (pi / 2)) % 1
            if min(m, 1 - m) < .06 and r_ > 1 and False:
                continue
            rr = .186 + r_ * .0085
            c = Vector((math.sin(a) * rr * s, -math.cos(a) * rr * .80 * s, z))
            grid.append((c, (math.sin(a), -math.cos(a) * 1.2, .18), (0, 0, 1)))
    ch.add(scales(grid, .047 * s, .056 * s, steel), None, 4200, 'robe', follow=.7)
    # 护肩、护臂
    for d, S in ((1, 'L'), (-1, 'R')):
        a, e, w = (Vector(P[k + '_' + S]) for k in ('arm', 'fore', 'hand'))
        D = (e - a).normalized()
        out = Vector((d, 0, .25))
        out = (out - D * out.dot(D)).normalized()
        sd = D.cross(out).normalized()
        grid = []
        for r_ in range(5):
            for i in range(9):
                th = (i - 4 + (r_ % 2) * .5) * .32
                nn = out * math.cos(th) + sd * math.sin(th)
                grid.append((a + D * (-.030 + r_ * .038) * s + nn * (.088 + r_ * .002) * s, nn - D * .1, -D))
        ch.add(scales(grid, .043 * s, .050 * s, steel), None, 1500, 'sleeve', S=S)
        q = tube([e.lerp(w, .18), e.lerp(w, .5), e.lerp(w, .90)], 1, steel, 20, 5, r_fn=lambda t: (.054 - .010 * t) * s)
        ch.add(q, None, 320, 'sleeve', S=S)
        ch.add(join([torus((0, 0, 0), .052 * s, .0045 * s, gm, 'Z', 28, 8)], 'x'), None, 200, 'sleeve', S=S) if False else None
        pl = sphere(a + out * .070 * s - D * .035 * s, (.040 * s, .030 * s, .034 * s), gm, 24)
        ch.add(pl, None, 260, 'sleeve', S=S)
    bm = plain('beltm', (.090, .030, .016), .6, 0, nscale=60, bump=.4, edge=.5)
    ch.add(belt(rig, .985, .196, .152, .062, bm), None, 420, 'bone', bone='hips')
    # 兽面腰扣
    v = Vol((-.09 * s, -.25 * s, .90 * s), (.09 * s, -.12 * s, 1.08 * s), .0022 * s)
    cy = -.166 * s
    c0 = Vector((0, cy, .985 * s))
    pp = lambda x, y, z: (c0.x + x * s, c0.y - y * s, c0.z + z * s)
    v.ell(pp(0, 0, 0), (.052 * s, .018 * s, .046 * s))
    for d in (1, -1):
        v.ell(pp(d * .021, .016, .012), (.012 * s, .010 * s, .009 * s), .005)
        v.cap(pp(d * .008, .018, .026), pp(d * .040, .010, .034), .0065 * s, .004 * s, .006)
        v.chain([pp(d * .012, .014, -.024), pp(d * .017, .018, -.040)], [.0042 * s, .001 * s], .002)
        v.ell(pp(d * .044, .004, .038), (.012 * s, .006 * s, .013 * s), .004)
    v.ell(pp(0, .022, -.004), (.012 * s, .012 * s, .010 * s), .006)
    v.ell(pp(0, .018, -.024), (.024 * s, .010 * s, .007 * s), .003, '-')
    ch.add(v.mesh('beast'), gm, 900, 'bone', bone='hips')
    hands(ch, rig, sk, dict(L=(66, 78, 44), R=(66, 78, 44)), 14, .8, .95)
    legs_shoes(ch, rig, (.030, .034, .050), sole=False)
    # 虎头盾
    w = Vector(P['fore_L']).lerp(P['hand_L'], .6)
    f = rig.dir('fore_L', (0, 0, 1))
    sc = w + f * .16 * s + Vector((.0, -.02, .06)) * s
    R = .335 * s
    nrm = Vector((0, -1, 0))
    sh = lathe([(0, .066), (.10, .062), (.22, .046), (.31, .016), (.335, 0), (.335, -.012), (.30, 0), (.20, .024), (0, .042)], None, 72, 'Y')
    xf(sh, scale=s)
    n = N('shield')
    q = n.xyz()
    dx, dz = n.math('SUBTRACT', q[0], sc.x), n.math('SUBTRACT', q[2], sc.z)
    k = n.noise(26, 6, .65)
    rad = n.math('SQRT', n.math('ADD', n.math('MULTIPLY', dx, dx), n.math('MULTIPLY', dz, dz)))
    base = n.mix(n.ramp(k, (.3, 0.0), (.7, 1.0)), (.10, .018, .012), (.26, .050, .026))
    an = n.math('ARCTAN2', dx, dz)
    st = n.math('GREATER_THAN', n.math('SINE', n.math('ADD', n.math('MULTIPLY', an, 18), n.math('MULTIPLY', n.noise(9, 3), 7))), .25)
    ringk = n.math('MULTIPLY', st, n.math('MULTIPLY', n.math('GREATER_THAN', rad, .235 * s), n.math('LESS_THAN', rad, .300 * s)))
    c = n.mix(ringk, base, (.34, .19, .050))
    c = n.mix(n.math('MULTIPLY', n.ramp(n.noise(60, 6, .7), (.52, 0.0), (.60, 1.0)), .8), c, (.055, .034, .022))
    c = n.mix(n.ao(.03, .1, .9), (.012, .006, .005), c)
    shm = n.done(c, .55, 0, n.bump(k, .35, .002))
    xf(sh, rot=(0, 0, pi))
    xf(sh, tuple(sc))
    ch.add(sh, shm, 900, 'bone', bone='fore_L')
    rim = [torus(tuple(sc), .333 * s, .013 * s, gm, 'Y', 72, 10)]
    for i in range(20):
        a = i / 20 * 2 * pi
        rim.append(sphere(sc + Vector((math.sin(a) * .315 * s, -.014 * s, math.cos(a) * .315 * s)), .0105 * s, gm, 10))
    ch.add(join(rim, 'rim'), None, 1700, 'bone', bone='fore_L')
    # 虎面浮雕
    v = Vol(tuple(sc + Vector((-.22, -.20, -.23)) * s), tuple(sc + Vector((.22, .02, .23)) * s), .0032 * s)
    pp = lambda x, y, z: (sc.x + x * s, sc.y - (y + .050) * s, sc.z + z * s)
    v.ell(pp(0, -.020, 0), (.150 * s, .050 * s, .150 * s))
    for d in (1, -1):
        v.ell(pp(d * .062, .018, .034), (.036 * s, .024 * s, .030 * s), .015)
        v.ell(pp(d * .060, .040, .032), (.020 * s, .016 * s, .015 * s), .003)
        v.chain([pp(d * .018, .034, .066), pp(d * .060, .036, .088), pp(d * .120, .012, .080)], [.014 * s, .016 * s, .007 * s], .010)
        v.ell(pp(d * .115, -.005, .125), (.036 * s, .016 * s, .040 * s), .012)
        v.ell(pp(d * .115, .008, .125), (.020 * s, .010 * s, .024 * s), .006, '-')
        v.ell(pp(d * .040, .036, -.050), (.038 * s, .026 * s, .026 * s), .014)
        v.chain([pp(d * .044, .040, -.068), pp(d * .048, .054, -.092), pp(d * .046, .052, -.112)], [.0095 * s, .0065 * s, .001 * s], .003)
        v.chain([pp(d * .036, .030, -.120), pp(d * .038, .040, -.100)], [.008 * s, .001 * s], .003)
        for k in range(3):
            v.chain([pp(d * .070, .030, -.040 - k * .014), pp(d * .135, .008, -.030 - k * .030)], [.0042 * s, .0014 * s], .004)
    v.ell(pp(0, .052, -.006), (.026 * s, .022 * s, .020 * s), .012)
    v.ell(pp(0, .030, -.088), (.046 * s, .026 * s, .017 * s), .006, '-')
    v.ell(pp(0, .020, -.120), (.048 * s, .026 * s, .016 * s), .010)
    for i, z in enumerate((.105, .128, .150)):
        v.cap(pp(-.026 + i * .004, .022 - i * .006, z), pp(.026 - i * .004, .022 - i * .006, z), .0055 * s, None, .005)
    v.cap(pp(0, .022, .100), pp(0, .010, .155), .0055 * s, None, .005)
    ch.add(v.mesh('tiger'), gm, 2600, 'bone', bone='fore_L')
    # 长枪
    w = Vector(P['hand_R'])
    f = rig.dir('hand_R', (0, -1, 0))
    c = w + f * .080 * s + rig.dir('hand_R', (1, 0, 0)) * .026 * s
    ax = rig.dir('hand_R', (0, 0, 1))
    wd = plain('shaft', (.11, .040, .018), .5, 0, nscale=40, bump=.3)
    sp = [tube([c - ax * .92 * s, c, c + ax * 1.36 * s], .0155 * s, wd, 14, 4)]
    tip = c + ax * 1.36 * s
    bs = plain('blade', (.46, .47, .50), .22, 1.0, nscale=70, bump=.12, edge=.8, dark=(.22, .19, .17))
    sp.append(tube([tip, tip + ax * .06 * s, tip + ax * .16 * s, tip + ax * .30 * s, tip + ax * .37 * s], 1, bs, 4, 5, r_fn=lambda t: (.012 + .026 * math.sin(min(1, t * 1.6) * pi * .5)) * s * max(.03, 1 - t ** 3), flat=.36, up=(1, 0, 0)))
    sp.append(tube([tip - ax * .05 * s, tip + ax * .02 * s], .023 * s, gm, 16, 3))
    ch.add(join(sp, 'spear'), None, 700, 'bone', bone='hand_R')
    rs = []
    for i in range(110):
        a = rnd.uniform(0, 2 * pi)
        o = Vector((math.cos(a) * .035, 0, math.sin(a) * .035))
        p0 = tip - ax * .03 * s
        rs.append([p0, p0 + o + ax * -.02, p0 + o * 1.3 + Vector((0, 0, -.06)), p0 + o * 1.2 + Vector((0, 0, -.16 * rnd.uniform(.7, 1.1)))])
    ch.add(strips(rs, red, 6, (.004, .008), 1), None, 9999, 'bone', bone='hand_R', flex=.7)
    neck_collar(ch, rig, (.13, .018, .016), (.05, .045, .05))
    delete(bod)
    if not shots(ch, pv, HC, s, 3.4):
        ch.finish(2048, emis=True)


# ================================================================== 纸人
def paper(pv):
    reset()
    s = .95
    rig = Rig(dict(arm_L=(0, 0, .12), arm_R=(0, 0, -.12)), s)
    P = rig.P
    ch = Char('paper', rig)
    HC = HEAD_LOCAL * s

    def pmat(name, col, dark, tn=60, fold=True, face=False):
        n = N(name)
        k = n.noise(tn, 6, .66)
        fb = n.noise(420, 3, .7, co=n.mapped((1, 1, .3)))
        c = n.mix(n.ramp(k, (.30, 0.0), (.62, 1.0)), dark, col)
        # 折痕与受潮水渍
        w = n.voro(9, 'DISTANCE_TO_EDGE', co=n.mix(.06, n.co, n.new('ShaderNodeTexNoise').outputs[1]))
        cr = n.ramp(w, (.0, 1.0), (.018, 0.0))
        c = n.mix(n.math('MULTIPLY', cr, .45), c, tuple(v * .45 for v in col))
        wt = n.ramp(n.noise(5, 5, .7), (.56, 0.0), (.585, 1.0), (.62, .35))
        c = n.mix(n.math('MULTIPLY', wt, .55), c, tuple(v * .6 for v in dark))
        c = n.mix(n.ao(.02, .1, .9), tuple(v * .25 for v in dark), c)
        if face:
            q = n.xyz()
            y = n.math('SUBTRACT', HC.y, q[1])
            x, z = q[0], n.math('SUBTRACT', q[2], HC.z)
            fr = n.math('GREATER_THAN', y, .02 * s)
            def disc(cx, cz, rx, rz, soft=.2):
                a = n.math('DIVIDE', n.math('SUBTRACT', n.math('ABSOLUTE', x), cx * s), rx * s)
                b = n.math('DIVIDE', n.math('SUBTRACT', z, cz * s), rz * s)
                d = n.math('SQRT', n.math('ADD', n.math('MULTIPLY', a, a), n.math('MULTIPLY', b, b)))
                return n.math('MULTIPLY', n.ramp(d, (1 - soft, 1.0), (1.0, 0.0)) if soft < 1 else n.ramp(d, (0.0, 1.0), (1.0, 0.0)), fr)
            c = n.mix(n.math('MULTIPLY', disc(.046, -.030, .026, .026, .55), .92), c, (.62, .030, .040))
            c = n.mix(disc(.032, .002, .0185, .0100, .15), c, (.72, .70, .62))
            c = n.mix(disc(.030, .002, .0068, .0088, .15), c, (.006, .005, .006))
            c = n.mix(n.math('MULTIPLY', disc(.032, .0095, .0215, .0040, .2), 1.0), c, (.010, .008, .008))
            # 细弯眉
            ex = n.math('SUBTRACT', n.math('ABSOLUTE', x), .034 * s)
            bw = n.math('SUBTRACT', n.math('SUBTRACT', z, .030 * s), n.math('MULTIPLY', n.math('MULTIPLY', ex, ex), -14 / s))
            br = n.math('MULTIPLY', n.math('MULTIPLY', n.math('LESS_THAN', n.math('ABSOLUTE', bw), .0022 * s), n.math('LESS_THAN', n.math('ABSOLUTE', ex), .021 * s)), fr)
            c = n.mix(br, c, (.010, .008, .008))
            # 咧到耳根的朱唇
            sm_ = n.math('SUBTRACT', n.math('ADD', z, .060 * s), n.math('MULTIPLY', n.math('MULTIPLY', x, x), 11 / s))
            lw = n.math('SUBTRACT', .0068 * s, n.math('MULTIPLY', n.math('ABSOLUTE', x), .13))
            lp = n.math('MULTIPLY', n.math('MULTIPLY', n.math('LESS_THAN', n.math('ABSOLUTE', sm_), lw), n.math('LESS_THAN', n.math('ABSOLUTE', x), .046 * s)), fr)
            c = n.mix(lp, c, (.50, .010, .014))
            ln = n.math('MULTIPLY', n.math('MULTIPLY', n.math('LESS_THAN', n.math('ABSOLUTE', sm_), .0011 * s), n.math('LESS_THAN', n.math('ABSOLUTE', x), .050 * s)), fr)
            c = n.mix(ln, c, (.030, .004, .004))
            c = n.mix(disc(.0, .048, .0055, .0075, .2), c, (.55, .012, .014))
        b = n.bump(cr, .5, .0018)
        return n.done(c, .88, 0, n.bump(fb, .20, .0006, prev=b))

    white = pmat('pwhite', (.72, .67, .54), (.46, .38, .24))
    facem = pmat('pface', (.76, .71, .60), (.52, .44, .30), face=True)
    red = pmat('pred', (.52, .026, .022), (.22, .012, .012))
    green = pmat('pgreen', (.045, .26, .115), (.018, .11, .052))
    gold = pmat('pgold', (.62, .40, .085), (.30, .18, .035))
    blk = pmat('pblack', (.030, .027, .030), (.012, .011, .012))
    bamboo = plain('bamboo', (.42, .30, .12), .5, 0, nscale=40, bump=.3)
    # 头：糊纸的圆筒脸，面片感
    v = Vol(tuple(HC - Vector((.11, .12, .13)) * s), tuple(HC + Vector((.11, .12, .14)) * s), .0030 * s)
    v.ell(tuple(HC), (.079 * s, .086 * s, .106 * s))
    v.ell(tuple(HC + Vector((0, -.018, -.040)) * s), (.062 * s, .066 * s, .068 * s), .03)
    v.ell(tuple(HC + Vector((0, -.088, -.018)) * s), (.0085 * s, .010 * s, .014 * s), .012)
    v.disp(lambda X, Y, Z: fbm(X, Y, Z, 26, 3, 2) * .0022, .01)
    hd = decimate(v.mesh('phead'), 900)
    hd.data.shade_smooth()
    ch.add(hd, facem, 900, 'bone', bone='head')
    ch.add(tube([(0, 0, 1.47 * s), (0, -.006, 1.60 * s)], .030 * s, white, 12, 3), None, 90, 'headneck')
    # 瓜皮帽（六瓣）+ 纸花
    cap = lathe([(.082 * s, 0), (.086 * s, .003), (.086 * s, .020), (.083 * s, .024), (.080 * s, .050), (.060 * s, .078), (.028 * s, .092), (0, .096)], blk, 6 * 6, 'Z', close=False)
    co = coords(cap)
    a = np.arctan2(co[:, 0], co[:, 1])
    k = 1 - .05 * (1 - np.abs(np.cos(a * 3)))
    co[:, 0] *= k
    co[:, 1] *= k * 1.06
    set_coords(cap, co)
    xf(cap, (0, HC.y, HC.z + .050 * s))
    ch.add(cap, None, 420, 'bone', bone='head')
    kn = [sphere((0, HC.y, HC.z + .152 * s), .013 * s, red, 14), lathe([(.0865 * s, 0), (.0885 * s, .002), (.0885 * s, .013), (.0865 * s, .015)], gold, 36, 'Z', (0, HC.y, HC.z + .054 * s), close=False)]
    for i in range(7):
        a = i / 7 * 2 * pi
        kn.append(tube([(.070 * s, HC.y - .066 * s, HC.z + .070 * s), (.070 * s + math.cos(a) * .026, HC.y - .078 * s, HC.z + .070 * s + math.sin(a) * .026)], 1, red if i % 2 else gold, 6, 3, r_fn=lambda t: .004 + .012 * math.sin(t * 2.6), flat=.16, up=(0, 1, 0)))
    ch.add(join(kn, 'paperflower'), None, 700, 'bone', bone='head')
    # 身体：折纸筒 —— 有棱角的大襟袄 + 百褶裙
    def pleat(z0, z1, r0, r1, ry, n_, amp, mat, segs=6, name='pl'):
        vs, fs = [], []
        m = n_ * 2
        for i in range(segs + 1):
            t = i / segs
            z = z0 + (z1 - z0) * t
            r = r0 + (r1 - r0) * t
            for j in range(m):
                a = j / m * 2 * pi
                q = r * (1 + (amp if j % 2 else -amp) * (.3 + .7 * (1 - t if z1 > z0 else t)))
                vs.append((math.sin(a) * q * s, -math.cos(a) * q * ry * s, z * s))
        for i in range(segs):
            for j in range(m):
                fs.append((i * m + j, i * m + (j + 1) % m, (i + 1) * m + (j + 1) % m, (i + 1) * m + j))
        return mesh_obj(name, vs, fs, mat, smooth=False)
    sk_ = pleat(.98, .20, .150, .250, .78, 20, .060, green)
    ch.add(sk_, None, 9999, 'robe', follow=.7, flex=lambda c: np.clip((.7 * s - c[:, 2]) / .5, 0, 1) * .12)
    hem_ = pleat(.245, .195, .2465, .2525, .78, 20, .062, gold, 1)
    ch.add(hem_, None, 999, 'robe', follow=.7)
    jk = Vol((-.30 * s, -.24 * s, .84 * s), (.30 * s, .24 * s, 1.52 * s), .007 * s)
    jk.cap((0, 0, 1.33 * s), (0, 0, .86 * s), .160 * s, .188 * s, 0, flat=((0, 1, 0), .70))
    jk.cap((-.128 * s, 0, 1.402 * s), (.128 * s, 0, 1.402 * s), .066 * s, None, .04)
    j_ = cut(jk.mesh('jacket'), lambda c: (c[:, 2] < .885 * s) | ((c[:, 2] > 1.42 * s) & (np.hypot(c[:, 0], c[:, 1]) < .050 * s)))
    decimate(j_, 700)
    rest(j_)
    n = N('pjack')
    rs = n.attr('rest', 'Vector')
    q = n.xyz(rs)
    k = n.noise(60, 6, .66)
    c = n.mix(n.ramp(k, (.3, 0.0), (.62, 1.0)), (.22, .012, .012), (.54, .026, .022))
    fl = n.voro(13, 'F1', rand=.35)
    ring = n.ramp(fl, (.16, 1.0), (.20, 0.0))
    c = n.mix(n.math('MULTIPLY', ring, .85), c, (.62, .40, .085))
    c = n.mix(n.ramp(fl, (.07, 1.0), (.09, 0.0)), c, (.04, .22, .10))
    g1 = n.math('LESS_THAN', q[2], .912 * s)
    ln = n.math('MULTIPLY', n.math('LESS_THAN', n.math('ABSOLUTE', n.math('SUBTRACT', q[0], n.math('MULTIPLY', n.math('SUBTRACT', 1.45 * s, q[2]), .22))), .010), n.math('LESS_THAN', q[1], 0))
    c = n.mix(n.math('MAXIMUM', g1, ln), c, (.62, .40, .085))
    w = n.voro(9, 'DISTANCE_TO_EDGE', co=n.mix(.06, n.co, n.new('ShaderNodeTexNoise').outputs[1]))
    cr = n.ramp(w, (.0, 1.0), (.018, 0.0))
    c = n.mix(n.math('MULTIPLY', cr, .45), c, (.12, .010, .010))
    c = n.mix(n.ao(.02, .1, .9), (.05, .004, .004), c)
    pj = n.done(c, .85, 0, n.bump(cr, .5, .0018))
    j_.data.polygons.foreach_set('use_smooth', np.zeros(len(j_.data.polygons), bool))
    ch.add(j_, pj, 9999, 'torso')
    # 袖筒、手、竹篾
    for d, S in ((1, 'L'), (-1, 'R')):
        a, e, w_ = (Vector(P[k + '_' + S]) for k in ('arm', 'fore', 'hand'))
        D = (w_ - e).normalized()
        sl = tube([a + Vector((-d * .02, 0, 0)), a.lerp(e, .5), e, e.lerp(w_, .6), w_ + D * .005], 1, pj, 8, 2, cap=False, r_fn=lambda t: (.062 + .030 * t) * s)
        sl.data.polygons.foreach_set('use_smooth', np.zeros(len(sl.data.polygons), bool))
        rest(sl)
        ch.add(sl, None, 400, 'sleeve', S=S)
        ch.add(tube([w_ - D * .022, w_ + D * .008], .0945 * s, gold, 8, 1, cap=False), None, 99, 'sleeve', S=S)
        # 剪纸手：扁平五指
        hp = smooth2d([(-.030, 0), (-.034, .050), (-.046, .085), (-.040, .092), (-.026, .066), (-.022, .118), (-.013, .120), (-.010, .072), (-.004, .128), (.005, .128), (.008, .072), (.016, .118), (.025, .114), (.022, .062), (.030, .094), (.038, .088), (.032, .040), (.028, 0)], 3)
        h_ = plate(hp, .004, white, .0008)
        h_.data.transform(Matrix(((0, 0, 1, 0), (-1, 0, 0, 0), (0, -1, 0, 0), (0, 0, 0, 1))))
        R = Vector((0, 0, -1)).rotation_difference(rig.dir('hand_' + S, (0, -1, 0))).to_matrix().to_4x4()
        h_.data.transform(Matrix.Translation(w_ - D * .02) @ R @ Matrix.Scale(1.05 * s, 4))
        ch.add(h_, None, 260, 'hand', S=S)
    # 露出的竹骨
    bb = [tube([(d * .10 * s, 0, .60 * s), (d * .10 * s, 0, .05 * s)], .010 * s, bamboo, 8, 3) for d in (1, -1)]
    ch.add(join(bb, 'bones'), None, 120, 'leg')
    for d in (1, -1):
        sh = Vol(((d * .1 - .06) * s, -.16 * s, -.01), ((d * .1 + .06) * s, .06 * s, .09 * s), .004)
        sh.cap((d * .1 * s, .015 * s, .032 * s), (d * .1 * s, -.095 * s, .028 * s), .036 * s, .030 * s, 0, flat=((0, 0, 1), .8))
        o = decimate(sh.mesh('pshoe'), 160)
        ch.add(o, blk, 160, 'leg')
    # 胸前白纸"奠"条
    if not shots(ch, pv, HC, s):
        ch.finish(1024, osize=512)


ALL = dict(priest=lambda p: taoist('priest', p), master=lambda p: taoist('master', p), sorcerer=lambda p: taoist('sorcerer', p),
           ghost=ghost, wuWhite=lambda p: wuchang(False, p), wuBlack=lambda p: wuchang(True, p), soldier=soldier, paper=paper)

if __name__ == '__main__':
    args = argv()
    pv = '--preview' in args
    import traceback
    for k in [a for a in args if not a.startswith('--')] or list(ALL):
        t = time.time()
        try:
            ALL[k](pv)
        except Exception:
            traceback.print_exc()
        print(f'[done] {k} {time.time() - t:.0f}s', flush=True)
