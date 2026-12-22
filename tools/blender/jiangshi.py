"""七种僵尸：清代官服（补服 + 蟒袍 + 朝珠 + 暖帽花翎）。
用法：blender -b -P tools/blender/jiangshi.py -- normal white ... [--preview]
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from charlib import *

# 平举双臂的僵尸姿势（与 anim.js poseJiangshi 的静止姿态一致）
POSE = dict(arm_L=(-1.45, .05, -.06), arm_R=(-1.45, -.05, .06), fore_L=(-.14, .05, -.06), fore_R=(-.14, -.05, .06),
            hand_L=(.55, 0, .1), hand_R=(.55, 0, -.1))

LOOK = {
    'normal': dict(robe=((.040, .070, .150), (.018, .030, .070)), coat=((.016, .020, .036), (.007, .009, .017)), cuff=((.16, .27, .36), (.07, .12, .17)),
                   skin=dict(base=(.40, .38, .30), dark=(.17, .145, .12)), claw=16, hair=(.012, .010, .010), torn=.35, blood=.5),
    'purple': dict(robe=((.105, .035, .110), (.045, .014, .050)), coat=((.026, .014, .034), (.011, .006, .015)), cuff=((.26, .15, .30), (.11, .06, .13)),
                   skin=dict(base=(.30, .22, .33), dark=(.105, .055, .125), red=(.15, .02, .065), vein=(.06, .012, .085)), claw=24, hair=(.012, .010, .012), torn=.4, blood=.7),
    'white': dict(robe=((.40, .385, .33), (.20, .18, .145)), coat=((.25, .24, .215), (.12, .11, .092)), cuff=((.46, .44, .39), (.24, .22, .18)),
                  skin=dict(base=(.50, .50, .45), dark=(.24, .235, .20), vein=(.12, .13, .15), mold=(.66, .67, .62)), claw=30, hair=(.42, .41, .38), torn=.6, blood=.25, mold=True),
    'green': dict(robe=((.030, .115, .062), (.012, .050, .028)), coat=((.013, .034, .024), (.006, .015, .011)), cuff=((.15, .33, .19), (.06, .14, .085)),
                  skin=dict(base=(.215, .315, .175), dark=(.068, .125, .062), red=(.09, .075, .02), vein=(.018, .065, .028), mold=(.12, .26, .07)), claw=42, hair=(.022, .034, .018), torn=.65, blood=.4, brow=1.35),
    'hairy': dict(robe=((.085, .062, .046), (.036, .026, .020)), coat=((.030, .024, .021), (.013, .010, .009)), cuff=((.20, .16, .12), (.085, .066, .050)),
                  skin=dict(base=(.235, .185, .185), dark=(.090, .062, .068)), claw=54, hair=(.055, .040, .034), torn=.95, blood=.5, brow=1.7, fur=True, bulk=1.12, jaw=1.18),
    'flying': dict(robe=((.045, .110, .250), (.018, .045, .115)), coat=((.018, .032, .070), (.008, .014, .032)), cuff=((.20, .37, .55), (.09, .17, .27)),
                   skin=dict(base=(.255, .345, .470), dark=(.080, .125, .200), red=(.055, .04, .13), vein=(.03, .055, .16)), claw=50, hair=(.012, .014, .022), torn=1.1, blood=.2, ribbons=True, slim=.95),
    'drought': dict(robe=((.220, .060, .018), (.085, .022, .008)), coat=((.060, .016, .008), (.024, .007, .004)), cuff=((.46, .24, .060), (.20, .10, .026)),
                    skin=dict(base=(.215, .110, .062), dark=(.070, .032, .020), red=(.17, .035, .012), vein=(.03, .012, .008), crack=(1.0, .26, .035)), claw=46, hair=(.035, .014, .008), torn=.9, blood=.1, brow=1.45, glow=True, jaw=1.12, bulk=1.08, gold=True),
}


def finger_dirs(rig, S):
    f = rig.dir('hand_' + S, (0, -1, 0))
    p = rig.dir('hand_' + S, (-1 if S == 'L' else 1, 0, 0)) * .15 + rig.dir('hand_' + S, (0, 0, -1))
    return f, p


def make(kind, pv):
    reset()
    L = LOOK[kind]
    rig = Rig(POSE)
    P = rig.P
    ch = Char(kind, rig)
    bk = L.get('bulk', 1.0) * L.get('slim', 1.0)
    HC = Vector((0, -.012, 1.66))
    # ================= 头
    H = head(HC, mouth=.62 if kind != 'normal' else .42, brow=L.get('brow', 1.1), jaw=L.get('jaw', 1.0), gaunt=1.0, eye=1.05, fangs=1.0 + (.35 if L['claw'] > 40 else 0), snarl=.8 if L.get('brow', 1) > 1.3 else .2, sock=1.06, age=.62)
    skm = corpse_skin(**L['skin'])
    ch.add(H['skin'], skm, 3600, 'headneck')
    em = eye_mat((.62, .58, .42), .14, (.50, .46, .34)) if not L.get('glow') else eye_mat((1, .42, .06), .10, (.35, .10, .03), 5.0, (1, .32, .03))
    if kind == 'green':
        em = eye_mat((.45, .75, .12), .12, (.42, .44, .22), .9, (.35, .9, .08))
    if kind == 'flying':
        em = eye_mat((.35, .7, 1.0), .12, (.42, .50, .58), 1.2, (.12, .45, 1))
    for e in H['eyes']:
        ch.add(e, em, 180, 'bone', bone='head')
    ch.add(join(H['teeth'], 'teeth'), None, 520, 'bone', bone='head')
    hm = hair_mat(col=L['hair'], hi=tuple(min(1, v * 2.6 + .015) for v in L['hair']))
    # ================= 暖帽
    zb = HC.z + .044
    felt = plain('felt', (.020, .018, .020), .88, 0, nscale=500, bump=.5)
    brim = lathe([(.080, .000), (.086, -.008), (.100, -.006), (.112, .012), (.118, .040), (.116, .052), (.111, .053), (.106, .042), (.098, .020), (.088, .012), (.080, .014)], None, 64, 'Z', close=False)
    co = coords(brim)
    a = np.arctan2(co[:, 0], co[:, 1])
    rr = 1 + fbm(co[:, 0], co[:, 1], co[:, 2], 60, 3, 2) * .012
    co[:, 0] *= rr * .92
    co[:, 1] *= rr * 1.06
    set_coords(brim, co)
    ch.add(subsurf(brim), felt, 760, 'bone', bone='head')
    dome = lathe([(.084, .006), (.0865, .030), (.080, .056), (.064, .080), (.040, .096), (.016, .103), (0, .104)], None, 48, 'Z', close=False)
    xf(dome, scale=(.94, 1.08, 1))
    ch.add(dome, plain('domecloth', (.10, .012, .012), .8), 260, 'bone', bone='head')
    rnd = np.random.default_rng(5)
    red = hair_mat('tassel', (.13, .006, .006) if kind != 'white' else (.16, .10, .09), (.42, .030, .020) if kind != 'white' else (.36, .26, .24), (1, 1, .05), .55)
    tl = []
    for i in range(170):
        a = rnd.uniform(0, 2 * pi)
        k = rnd.uniform(.72, 1.0)
        j = rnd.uniform(-.12, .12)
        q = []
        for t in np.linspace(0, 1, 6):
            rad = .010 + .096 * t ** .85 * k
            zz = .110 - .078 * t ** 2.1 * k + .006 * math.sin(t * 3) * rnd.uniform(0, 1)
            q.append((math.sin(a + j * t) * rad * .96, math.cos(a + j * t) * rad * 1.08, zz))
        tl.append(q)
    ts = strands(tl, red, 3, (.0022, .0042), flat=.4, taper=.85)
    ch.add(ts, None, 2100, 'bone', bone='head', flex=lambda c, z0=zb: np.clip((z0 + .10 - c[:, 2]) / .12, 0, 1) * .18)
    fin = [lathe([(0, .100), (.013, .101), (.015, .106), (.010, .110), (.0085, .114), (.0125, .118), (.0150, .126), (.0125, .134), (.0070, .139), (.0045, .146), (0, .150)], None, 28, 'Z')]
    ch.add(fin[0], plain('gold', (.62, .36, .10), .28, 1.0, nscale=120, bump=.08), 300, 'bone', bone='head')
    # 花翎
    fe = []
    fmat = plain('plume', (.018, .070, .050), .5, .2, nscale=300, bump=.4)
    fe.append(tube([(0, .020, .112), (0, .075, .108), (0, .135, .080), (0, .190, .030), (0, .225, -.035)], 1, fmat, 8, 6, r_fn=lambda t: .004 + .021 * max(0, math.sin(min(1, t * 1.05) * pi * .92)) ** 1.2, flat=.16, up=(0, .3, 1)))
    fe.append(sphere((0, .190, .034), (.012, .016, .010), plain('plumeeye', (.05, .12, .42), .3, .5), 16))
    pl = join(fe, 'plume')
    ch.add(pl, None, 260, 'bone', bone='head', flex=lambda c: np.clip((c[:, 1] - .05) / .2, 0, 1) * .5)
    for q in (brim, dome, ts, fin[0], pl):
        xf(q, (0, HC.y + .012 - .012, zb))
    # 辫子与散发
    br = braid([(0, .080, 1.640), (.012, .112, 1.56), (.035, .128, 1.44), (.05, .150, 1.28), (.045, .158, 1.12), (.055, .165, .98)], .019, hm, 9)
    ch.add(br, None, 760, 'torso', flex=lambda c: np.clip((1.35 - c[:, 2]) / .4, 0, 1) * .5)
    tail = strands([[(.055 + rnd.uniform(-.006, .006), .165 + rnd.uniform(-.006, .006), .985), (.055 + rnd.uniform(-.014, .014), .172 + rnd.uniform(-.012, .012), .93), (.057 + rnd.uniform(-.02, .02), .175 + rnd.uniform(-.02, .02), .865)] for _ in range(14)], hm, 4, (.003, .005))
    ch.add(tail, None, 260, 'bone', bone='hips', flex=.7)
    lo = []
    for i in range(30):
        d = 1 if i % 2 else -1
        ang = rnd.uniform(.55, 2.3)
        x0, y0 = math.sin(ang) * .082 * d, math.cos(ang) * -.078 + .006
        ln = rnd.uniform(.10, .26) * (1.35 if kind in ('white', 'flying', 'hairy') else 1)
        lo.append([(x0, y0, 1.702), (x0 * 1.10, y0 * 1.05, 1.655), (x0 * 1.12 + rnd.uniform(-.012, .012), y0 * 1.04 + rnd.uniform(-.014, .014), 1.60), (x0 * 1.14 + rnd.uniform(-.014, .014), y0 * 1.12 + rnd.uniform(-.014, .010), 1.70 - ln)])
    ch.add(strands(lo, hm, 6, (.0022, .0050)), None, 900, 'headneck', flex=lambda c: np.clip((1.66 - c[:, 2]) / .2, 0, 1) * .55)
    # ================= 额贴符
    n = N('fu')
    uv = n.new('ShaderNodeUVMap', uv_map='src').outputs[0]
    cc = n.image(tex('fu1.png' if kind != 'drought' else 'fublack.png'), uv)[0]
    cc = n.mix(n.ao(.02, .1, .9), (.10, .06, .02), cc)
    fum = n.done(cc, .85, 0, n.bump(n.noise(220, 4), .3, .0006))
    vs, fs, us = [], [], []
    ny, nx = 16, 4
    w, l = .047, .122
    for i in range(ny + 1):
        t = i / ny
        for j in range(nx + 1):
            q = j / nx - .5
            z = HC.z + .058 - t * l
            y = HC.y - (.1035 + .012 * math.sin(min(1, t * 1.7) * pi * .55) + .010 * t * t + .004 * math.sin(t * 9 + q * 3)) + abs(q) ** 2 * .030
            vs.append((q * w + .004 * math.sin(t * 4), y - .004, z))
            us.append((j / nx, 1 - t))
    for i in range(ny):
        for j in range(nx):
            a = i * (nx + 1) + j
            fs.append((a, a + 1, a + nx + 2, a + nx + 1))
    fu = mesh_obj('fu', vs, fs)
    u = fu.data.uv_layers.new(name='src')
    for lp in fu.data.loops:
        u.data[lp.index].uv = us[lp.vertex_index]
    ch.add(fu, fum, 128, 'bone', bone='head', flex=lambda c: np.clip((HC.z + .02 - c[:, 2]) / .11, 0, 1) * .9)
    # ================= 手
    for S in 'LR':
        f, p = finger_dirs(rig, S)
        sk, cl = hand(P['hand_' + S], f, p, S == 'R', 1.0 * bk, (16, 24, 18), 7, .86, L['claw'], .9)
        ch.add(sk, skm, 1500, 'hand', S=S)
        ch.add(join(cl, 'claws' + S), claw_mat() if kind != 'white' else claw_mat((.45, .42, .34), (.25, .22, .17)), 300, 'hand', S=S)
    # ================= 腿与官靴
    lg = Vol((-.24, -.24, -.01), (.24, .20, 1.02), .005)
    for d in (1, -1):
        lg.chain([(d * .085, 0, .98), (d * .095, 0, .75), (d * .1, 0, .53), (d * .1, .006, .34)], [.095, .080, .064, .060], .02)
    lg.disp(lambda X, Y, Z: np.sin(Z * 90 + fbm(X, Y, Z, 9, 2, 3) * 6) * .004 + fbm(X, Y, Z, 20, 3, 4) * .006, .02)
    leg = cut(lg.mesh('legs'), lambda c: c[:, 2] < .30)
    dk = plain('trouser', (.022, .021, .026), .9, 0, nscale=30, bump=.4)
    ch.add(leg, dk, 700, 'leg')
    bt = Vol((-.20, -.24, -.01), (.20, .12, .46), .0042)
    for d in (1, -1):
        bt.chain([(d * .1, .006, .42), (d * .1, .012, .25), (d * .1, .012, .10)], [.066, .060, .054], .02)
        bt.chain([(d * .1, .022, .065), (d * .103, -.075, .058), (d * .106, -.150, .055)], [.050, .047, .036], .03, flat=((0, 0, 1), .82))
        bt.rbox((d * .103, -.045, -.09), (.2, .3, .115), .01, .004, '-')
    bt.disp(lambda X, Y, Z: np.sin(Z * 130 + fbm(X, Y, Z, 11, 2, 3) * 5) * .003 * np.clip((Z - .07) / .05, 0, 1) + fbm(X, Y, Z, 30, 3, 4) * .003, .02)
    boots = cut(bt.mesh('boots'), lambda c: c[:, 2] > .415)
    ch.add(boots, plain('boot', (.020, .018, .018), .62, 0, nscale=50, bump=.35, edge=.4), 1000, 'leg')
    for d in (1, -1):
        sl = plate(smooth2d([(d * .1 + x, -y) for x, y in ((-.046, -.060), (-.050, .02), (-.046, .10), (-.026, .176), (.004, .192), (.032, .176), (.050, .10), (.050, .02), (.044, -.060), (0, -.074))], 5), .030, None, .005, z=.0155)
        ch.add(sl, plain('sole', (.52, .49, .41), .85, 0, nscale=60, bump=.3, dark=(.20, .17, .12)), 160, 'leg')
    # ================= 衣袍（解算）
    body = Vol((-.40, -.80, .30), (.40, .26, 1.56), .008)
    body.cap((0, 0, 1.36), (0, 0, 1.02), .150 * bk, .135 * bk, 0, flat=((0, 1, 0), .66))
    body.cap((-.135 * bk, 0, 1.415), (.135 * bk, 0, 1.415), .058, None, .05)
    body.cap((0, 0, 1.02), (0, 0, .86), .140, .150, .05, flat=((0, 1, 0), .8))
    body.cap((0, .01, 1.40), (0, 0, 1.55), .055, .048, .04)
    for d, S in ((1, 'L'), (-1, 'R')):
        body.chain([P['arm_' + S], P['fore_' + S], P['hand_' + S]], [.058 * bk, .046, .034], .03)
        body.chain([(d * .085, 0, .95), (d * .1, 0, .53), (d * .1, 0, .30)], [.095, .070, .066], .03)
    bod = body.mesh('body')
    tz = L['torn']

    def torn(o, z0, k, f=26, seed=3):
        """下摆撕裂"""
        def fn(c):
            nz = fbm(c[:, 0], c[:, 1], np.zeros(len(c), np.float32), f, 3, seed) * .5 + .5
            hole = fbm(c[:, 0], c[:, 1], c[:, 2], 15, 3, seed + 4) > (.50 - .10 * k)
            return (c[:, 2] < z0 + (nz ** 1.6) * .19 * k) | (hole & (c[:, 2] < z0 + .34 * k))
        return keep_largest(cut(o, fn))

    # 里层蟒袍下摆
    v = Vol((-.40, -.34, .10), (.40, .34, 1.06), .0085)
    v.cap((0, .004, .72), (0, .004, .12), .128 * bk, .222, 0, flat=((0, 1, 0), .80))
    sk = v.mesh('skirt')
    cut(sk, lambda c: (c[:, 2] < .165) | (c[:, 2] > .66))
    torn(sk, .165, tz)
    rest(sk)
    # 里层袖：小臂 + 马蹄袖口
    slv = []
    for S in 'LR':
        a, e, w = (Vector(P[k + '_' + S]) for k in ('arm', 'fore', 'hand'))
        q = Vol(np.minimum(np.minimum(a, e), w) - .16, np.maximum(np.maximum(a, e), w) + .16, .0062)
        dr = (w - e).normalized()
        fl = w + dr * .040
        q.chain([a.lerp(e, .45), e, e.lerp(w, .55), w, fl], [.073 * bk, .066 * bk, .056, .054, .070], .02)
        m = q.mesh('sleeve' + S)
        up = Vector((0, 0, 1))
        c0 = np.array(w)
        D = np.array(dr)
        cut(m, lambda c, c0=c0, D=D, a=np.array(a.lerp(e, .5)), D1=np.array((e - a).normalized()): (((c - c0) @ D) > .008 + np.clip((c[:, 2] - c0[2]) / .05, -1, 1) * .032) | (((c - a) @ D1) < 0))
        rest(m)
        slv.append((S, m, w, dr))
    # 外层补服
    v = Vol((-.46, -.62, .44), (.46, .34, 1.56), .0085)
    v.cap((0, 0, 1.345), (0, 0, 1.05), .176 * bk, .176 * bk, 0, flat=((0, 1, 0), .70))
    v.cap((-.140 * bk, .004, 1.405), (.140 * bk, .004, 1.405), .080, None, .06)
    v.cap((0, 0, 1.06), (0, 0, .47), .182 * bk, .262 * bk, .05, flat=((0, 1, 0), .80))
    v.cap((0, .012, 1.42), (0, .006, 1.52), .066, .060, .035)
    ends = {}
    for d, S in ((1, 'L'), (-1, 'R')):
        a, e = Vector(P['arm_' + S]), Vector(P['fore_' + S])
        tip = a.lerp(e, 1.06)
        v.chain([a + Vector((0, .01, 0)), a.lerp(e, .5), tip], [.086 * bk, .096 * bk, .112 * bk], .045)
        ends[S] = (np.array(a), np.array(e), np.array((e - a).normalized()))
    coat = v.mesh('coat')
    def cc_(c):
        k = (c[:, 2] < .52) | ((c[:, 2] > 1.43) & (np.hypot(c[:, 0], c[:, 1] - .004) < .073))
        for S, (a, e, D) in ends.items():
            sd = 1 if S == 'L' else -1
            k |= (((c - e) @ D) > -.010) & (c[:, 0] * sd > .05) & (c[:, 2] > 1.0)
        return k
    cut(coat, cc_)
    torn(coat, .52, tz * .8, 24, 8)
    rest(coat)
    simulate([(sk, dict(grow=.10, pin=lambda c: ss(.60, .64, c[:, 2]), bend=1.2, mass=.35))]
             + [(m, dict(grow=.07, pin=lambda c, w=np.array(w), D=np.array(dr), S=S: np.maximum(ss(.03, .0, np.abs((c - w) @ D)) * .9, ss(-.02, .02, ((c - np.array(P['arm_' + S].lerp(P['fore_' + S], .55))) @ -D)) * 1.0), bend=.5)) for S, m, w, dr in slv]
             + [(coat, dict(grow=.085, pin=lambda c: ss(.105, .085, np.hypot(c[:, 0], c[:, 1] - .004)) * (c[:, 2] > 1.42), bend=1.0, mass=.35))], [bod], 34)
    gold = L.get('gold')
    rb, rd = L['robe']
    cb, cd = L['coat']
    zz0 = .165
    ch.add(subsurf(sk), silk('robe', rb, rd, damask=.55, dam_scale=.15, hem=('hem.png', zz0, .30, 3), rough=.52, blood=L['blood'] * .5), 2300, 'robe', follow=.55, flex=lambda c: np.clip((.55 - c[:, 2]) / .4, 0, 1) * .45)
    cfb, cfd = L['cuff']
    for S, m, w, dr in slv:
        w_, D_ = tuple(w), tuple(dr)
        def cuffx(n, x, y, z, ang, c, r, bh, met, w_=w_, D_=D_):
            t = n.math('ADD', n.math('ADD', n.math('MULTIPLY', n.math('SUBTRACT', x, w_[0]), D_[0]), n.math('MULTIPLY', n.math('SUBTRACT', y, w_[1]), D_[1])), n.math('MULTIPLY', n.math('SUBTRACT', z, w_[2]), D_[2]))
            k = n.math('GREATER_THAN', t, -.060)
            c = n.mix(k, c, n.mix(n.ramp(n.noise(40, 4), (.35, 0.0), (.65, 1.0)), cfd, cfb))
            for a0, a1 in ((-.064, -.058), (-.050, -.0475)):
                g = n.math('MULTIPLY', n.math('GREATER_THAN', t, a0), n.math('LESS_THAN', t, a1))
                c = n.mix(g, c, (.42, .26, .075))
            return c, r, n.math('ADD', bh, n.math('MULTIPLY', k, 1.5)), met
        ch.add(subsurf(m), silk('sleeve' + S, rb, rd, damask=.4, rough=.55, extra=cuffx, hem_dirt=(.05, .034, .02), blood=L['blood']), 900, 'sleeve', S=S, flex=lambda c, w=np.array(w), D=np.array(dr): np.clip(((c - w) @ D + .02) / .05, 0, 1) * .25)
    ch.add(subsurf(coat), silk('coat', cb, cd, damask=.75 if not gold else .9, dam_col=tuple(min(1, v * 2.4 + .012) for v in cb) if not gold else (.42, .20, .045), dam_scale=.19, metal_dam=.6 if gold else 0,
                               badge=('badge.png', 1.235, .105), seam=True, rough=.55, trim=[(.0, .545, tuple(v * .5 for v in cd))], blood=L['blood']), 4300, 'robe', follow=.45, flex=lambda c: np.clip((.86 - c[:, 2]) / .35, 0, 1) * .40)
    # 立领、盘扣、朝珠
    cl = lathe([(.057, 0), (.060, .001), (.0605, .034), (.0585, .036), (.055, .034), (.054, .002)], None, 48, 'Z', close=False)
    xf(cl, (0, .004, 1.492), (.10, 0, 0), (1.0, .98, 1))
    ch.add(subsurf(cl), plain('collar', cfb, .7, 0, nscale=60, dark=cfd), 260, 'torso')
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    def hit(x, z):
        ok, loc, nn, _ = coat.ray_cast(Vector((x, -1, z)), Vector((0, 1, 0)))
        return loc if ok else Vector((x, -.13, z))
    au = plain('gold2', (.60, .35, .10), .30, 1.0, nscale=140, bump=.08)
    bt_ = []
    for z in (1.445, 1.36, 1.10, .985):
        q = hit(.0, z)
        bt_.append(sphere((q.x + .004, q.y - .006, z), .0085, au, 14))
        bt_.append(tube([(q.x - .018, hit(-.018, z).y - .003, z), (q.x, q.y - .005, z), (q.x + .018, hit(.018, z).y - .003, z)], .0028, au, 8, 4))
    ch.add(join(bt_, 'buttons'), None, 420, 'torso')
    beads = []
    nb = 46
    amber = plain('amber', (.34, .055, .012), .22, 0, nscale=60, bump=.05)
    jade = plain('jade', (.05, .24, .15), .2, 0, nscale=60, bump=.05)
    for i in range(nb):
        t = i / nb * 2 * pi
        x = math.sin(t) * (.088 - .012 * math.cos(t))
        z = 1.392 + math.cos(t) * .108
        if math.cos(t) > .80:
            continue
        q = hit(x, z)
        y = q.y - .008
        big = i % 12 == 5
        beads.append(sphere((x, y, z), .0112 if big else .0074, jade if big else amber, 12))
    ch.add(join(beads, 'beads'), None, 1500, 'torso')
    # ================= 特征件
    if L.get('fur'):
        fm = hair_mat('fur', (.040, .028, .024), (.135, .098, .080), (1, 1, .06), .7)
        rs = []
        for i in range(1500):
            z = rnd.uniform(1.40, 1.565)
            a = rnd.uniform(0, 2 * pi)
            wd = .062 + (1.565 - z) * .72
            x, y = math.sin(a) * wd * 1.15, math.cos(a) * wd * .82
            o_ = Vector((math.sin(a) * .9, math.cos(a) * .8, .25)).normalized()
            l = rnd.uniform(.05, .105)
            p0 = Vector((x, y, z))
            rs.append([p0, p0 + o_ * l * .32 + Vector((0, 0, -l * .10)), p0 + o_ * l * .50 + Vector((0, 0, -l * .38)), p0 + o_ * l * .58 + Vector((0, 0, -l * .80))])
        for S in 'LR':
            a, w = Vector(P['fore_' + S]), Vector(P['hand_' + S])
            for i in range(330):
                t = rnd.uniform(.55, 1.12)
                c = a.lerp(w, t)
                d = (w - a).normalized()
                th = rnd.uniform(0, 2 * pi)
                s1 = d.cross(Vector((0, 0, 1))).normalized()
                s2 = d.cross(s1)
                o_ = s1 * math.cos(th) + s2 * math.sin(th)
                p0 = c + o_ * (.030 if t > 1 else .050)
                l = rnd.uniform(.04, .075)
                rs.append([p0, p0 + (o_ + d * .7) * l * .5, p0 + (o_ * .6 + d * 1.1) * l * .8 + Vector((0, 0, -l * .4))])
        for i in range(140):
            d = 1 if i % 2 else -1
            a = rnd.uniform(.5, 1.5)
            u_ = rnd.uniform(-.10, -.01)
            p0 = HC + Vector((d * (.060 - .012 * (a > 1.1)), -.040 * (1.5 - a), u_))
            l = rnd.uniform(.04, .09)
            rs.append([p0, p0 + Vector((d * l * .45, .004, -l * .3)), p0 + Vector((d * l * .6, .012, -l))])
        ch.add(strips(rs, fm, 8, (.0024, .0052)), None, 99999, 'fn', fn=lambda c, W: furw(rig, c, W), flex=.12)
    if L.get('ribbons'):
        rm = plain('ribbon', (.10, .34, .62), .5, 0, nscale=30, emis=(.05, .22, .50), estr=1.0)
        rib = []
        for i in range(9):
            a = i / 9 * 2 * pi + .3
            x, y = math.sin(a) * .185, math.cos(a) * .135
            l = rnd.uniform(.55, .85)
            rib.append(tube([(x, y, 1.02), (x * 1.15, y * 1.2, 1.02 - l * .3), (x * 1.35 + rnd.uniform(-.05, .05), y * 1.45 + .03, 1.02 - l * .65), (x * 1.45 + rnd.uniform(-.09, .09), y * 1.7 + .07, 1.02 - l)], 1, rm, 6, 6, r_fn=lambda t: .024 * (1 - t ** 3 * .8), flat=.06, up=(math.cos(a), -math.sin(a), 0)))
        for d in (1, -1):
            rib.append(tube([(d * .06, .10, 1.47), (d * .16, .20, 1.46), (d * .24, .34, 1.36), (d * .30, .46, 1.16), (d * .33, .52, .92)], 1, rm, 6, 7, r_fn=lambda t: .040 * (1 - t ** 3 * .75), flat=.05, up=(0, .5, 1)))
        ch.add(join(rib, 'ribbon'), None, 1500, 'fn', fn=lambda c, W: ribw(c, W), flex=lambda c: np.clip((1.0 - c[:, 2]) / .5 + np.clip((c[:, 1] - .15) * 3, 0, 1), 0, 1.3))
    if gold:
        hr = []
        gm = plain('gold3', (.55, .28, .06), .34, 1.0, nscale=90, bump=.15, edge=.6)
        for d in (1, -1):
            hr.append(tube([(d * .10, -.01, 1.475), (d * .19, -.012, 1.525), (d * .275, .0, 1.52), (d * .325, .0, 1.585)], 1, gm, 14, 7, r_fn=lambda t: .034 * (1 - t) ** .7 + .001, flat=.6))
            for j in range(4):
                hr.append(lathe([(.0, 0), (.030 - j * .004, 0), (.034 - j * .004, .010), (.024 - j * .004, .022), (0, .026)], gm, 22, 'Z', (d * (.135 + j * .026), -.004, 1.478 + j * .004)))
        ch.add(join(hr, 'pauldron'), None, 900, 'bone', bone='chest')
    if pv:
        delete(bod)
        if '--bare' in argv():
            fu.hide_render = True
        ch.shots(dict(front=dict(target=(0, -.1, 1.02), dist=3.0, az=-24, el=6, fov=40, res=(620, 860)), face=dict(target=(0, -.04, 1.63), dist=.75, az=-20, el=2, fov=36, res=(620, 860)),
                      back=dict(target=(0, 0, 1.02), dist=3.0, az=130, el=8, fov=40, res=(620, 860))))
        return
    delete(bod)
    ch.finish(2048, emis=kind in ('drought', 'green', 'flying'))


def furw(rig, c, W):
    P = rig.P
    up = (c[:, 2] > 1.38) & (np.abs(c[:, 0]) < .3) & (c[:, 1] > -.22)
    z = c[:, 2]
    a = ss(1.45, 1.51, z)
    b = ss(1.54, 1.59, z)
    W['chest'] += up * (1 - a)
    W['neck'] += up * a * (1 - b)
    W['head'] += up * a * b
    for S, sd in (('L', 1), ('R', -1)):
        q = ~up & (c[:, 0] * sd > 0)
        arm_w(rig, c, S, W, q.astype(np.float32))


def ribw(c, W):
    k = ss(1.15, 1.3, c[:, 2]) * (c[:, 1] > .05) + (c[:, 1] > .3)
    k = np.clip(k, 0, 1)
    W['chest'] += k
    W['hips'] += 1 - k


if __name__ == '__main__':
    args = argv()
    pv = '--preview' in args
    for k in [a for a in args if not a.startswith('--')] or list(LOOK):
        t = time.time()
        make(k, pv)
        print(f'[done] {k} {time.time() - t:.0f}s', flush=True)
