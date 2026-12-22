"""兽形：小鬼、犼、尸化玄阴子。肌肉躯体全部 SDF 雕刻。
用法：blender -b -P tools/blender/beasts.py -- hou imp sorcererBeast [--preview]
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from folk import *


def physique(rig, bulk=1.0, belly=0.0, ribs=0.0, h=.0045, leg=1.0, arm=1.0, digit=True, claws=.05, toes=3, hunch=0.0, neck=1.0, noise=1.0):
    """裸露的肌肉躯体（不含头和手）。返回 (mesh, [趾爪])"""
    s = rig.s
    P = rig.P
    v = Vol((-.62 * s, -.62 * s, -.02), (.62 * s, .36 * s, 1.64 * s), h * s)
    q = lambda x, f, u: (x * s, -f * s, u * s)
    b = bulk
    R = lambda *a: tuple(k * s for k in a)
    # 躯干
    v.ell(q(0, -.005, 1.30), R(.150 * b, .108 * b, .150), .03)
    v.ell(q(0, .000, 1.12), R(.118 * b, .088 * b, .120), .06 * s)
    v.ell(q(0, .000, .98), R(.130 * b, .098 * b, .095), .06 * s)
    v.cap(q(-.125 * b, -.01, 1.415), q(.125 * b, -.01, 1.415), .056 * s * b, None, .05 * s)
    v.cap(q(0, -.02 - hunch * .5, 1.42), q(0, -.008, 1.56), .062 * s * neck, .050 * s * neck, .05 * s)
    if belly:
        v.ell(q(0, .055, 1.07), R(.118 * b, .095 * belly, .115), .05 * s)
        v.ell(q(0, .148 * belly, 1.055), R(.010, .012, .012), .008 * s, '-')
    if hunch:
        v.ell(q(0, -.075, 1.40), R(.115 * b, .070 * hunch, .095), .06 * s)
    for d in (1, -1):
        # 胸肌、斜方、背阔、腹肌
        v.ell(q(d * .064 * b, .082 * b, 1.355), R(.066 * b, .032 * b, .046), .016 * s, rot=(0, d * .25, 0))
        v.cap(q(d * .030, -.035, 1.50), q(d * .150 * b, -.020, 1.445), .034 * s * b, .030 * s * b, .03 * s)
        v.ell(q(d * .095 * b, -.045, 1.26), R(.052 * b, .055, .115), .035 * s)
        for i in range(4):
            u = 1.215 - i * .052
            if not belly:
                v.ell(q(d * .030, .083 * b - i * .001, u), R(.026, .016, .022), .008 * s)
        v.ell(q(d * .098 * b, .030, 1.13), R(.030, .055, .070), .02 * s)
        if ribs:
            for i in range(6):
                u = 1.31 - i * .034
                v.chain([q(d * .030, .098 * b - i * .005, u + .012), q(d * .098 * b, .066 * b, u), q(d * .136 * b, -.010, u + .016)], [.0048 * s * ribs, .0070 * s * ribs, .0050 * s * ribs], .010 * s)
        v.cap(q(d * .012, .060, 1.468), q(d * .150 * b, .018, 1.455), .0095 * s, .0110 * s, .012 * s)
    for i in range(9):
        v.ell(q(0, -.092 * b + abs(i - 4) * .003 - hunch * .04 * max(0, (i - 3) / 5), 1.02 + i * .048), R(.0095, .013, .015), .012 * s)
    # 手臂
    for d, S in ((1, 'L'), (-1, 'R')):
        a, e, w = (Vector(P[k + '_' + S]) for k in ('arm', 'fore', 'hand'))
        D = (e - a).normalized()
        D2 = (w - e).normalized()
        fr = rig.dir('arm_' + S, (0, 0, 1))
        m = arm * s
        v.chain([a, a.lerp(e, .5), e], [.056 * m, .048 * m, .040 * m], .02 * s)
        v.chain([e, e.lerp(w, .35), w], [.042 * m, .046 * m, .030 * m], .02 * s)
        v.ell(a + D * .035 * s + Vector((d * .014 * s, 0, 0)), tuple(k * m for k in (.066, .066, .075)), .022 * s)
        v.ell(a.lerp(e, .55) + fr * .020 * m, tuple(k * m for k in (.038, .036, .060)), .014 * s, rot=(D.to_track_quat('Z', 'Y')).to_euler())
        v.ell(a.lerp(e, .50) - fr * .022 * m, tuple(k * m for k in (.037, .034, .066)), .014 * s, rot=(D.to_track_quat('Z', 'Y')).to_euler())
        v.ell(e.lerp(w, .28) + Vector((d * .012 * m, 0, 0)), tuple(k * m for k in (.036, .042, .062)), .014 * s, rot=(D2.to_track_quat('Z', 'Y')).to_euler())
        v.ell(e - fr * .030 * m, .020 * m, .012 * s)
    # 腿：反曲兽足
    cl = []
    for d in (1, -1):
        m = leg * s
        k = q(d * .118, .052 if digit else .01, .54)
        hk = q(d * .105, -.105 if digit else -.005, .24)
        an = q(d * .108, -.052 if digit else 0, .085)
        v.chain([q(d * .085, 0, .96), q(d * .108, .018, .75), k], [.102 * m, .088 * m, .060 * m], .03 * s)
        v.chain([k, tuple((Vector(k) + Vector(hk)) / 2), hk], [.058 * m, .056 * m, .034 * m], .02 * s)
        v.chain([hk, an], [.034 * m, .036 * m], .015 * s)
        v.ell(q(d * .112, .050, .77), tuple(x * m for x in (.055, .040, .110)), .02 * s)
        v.ell(tuple((Vector(k) * .62 + Vector(hk) * .38) + Vector((0, .022 * s, 0))), tuple(x * m for x in (.042, .042, .075)), .02 * s)
        v.ell(k, .056 * m, .015 * s)
        v.cap(an, q(d * .110, .060, .045), .040 * m, .032 * m, .02 * s, flat=((0, 0, 1), .85))
        for i in range(toes):
            t = (i - (toes - 1) / 2)
            a0 = q(d * .110 + t * .030, .060, .040)
            a1 = q(d * .112 + t * .052, .128 - abs(t) * .012, .030)
            v.chain([a0, tuple((Vector(a0) + Vector(a1)) / 2 + Vector((0, 0, .012 * s))), a1], [.021 * m, .020 * m, .015 * m], .010 * s)
            c = Vector(a1)
            D = (Vector(a1) - Vector(a0)).normalized()
            L = claws * s
            cl.append(tube([c - D * .010 * s, c + D * L * .4 + Vector((0, 0, .010 * s)), c + D * L * .8 + Vector((0, 0, -.004 * s)), c + D * L + Vector((0, 0, -.020 * s))], 1, None, 10, 4, r_fn=lambda q_: .0125 * m * (1 - q_ ** 1.4 * .94)))
    v.rbox((0, 0, -.10 * s), (.6 * s, .6 * s, .104 * s), .004, .004, '-')
    def dn(X, Y, Z):
        r_ = 1 - np.abs(fbm(X, Y, Z, 16 / s, 4, 3)) * 2
        return (np.clip(r_, 0, 1) ** 4 * .0032 + fbm(X, Y, Z, 34 / s, 4, 6) * .0030 + fbm(X, Y, Z, 110 / s, 3, 8) * .0010) * s * noise
    v.disp(dn, .02 * s)
    o = v.mesh('physique')
    keep_largest(o)
    return o, cl


def bodyw(rig):
    def f(c, W):
        mL, mR = armmask(rig, c, 'L', -.045, .035, -.05), armmask(rig, c, 'R', -.045, .035, -.05)
        body = np.clip(1 - mL - mR, 0, 1)
        z = c[:, 2] / rig.s
        lg = ss(.98, .86, z)
        torso_w(rig, np.column_stack([c[:, 0], c[:, 1], np.minimum(c[:, 2], 1.53 * rig.s)]), W, body * (1 - lg))
        W2 = {b: np.zeros(len(c), np.float32) for b in BONES}
        leg_w(rig, c, W2)
        for b in BONES:
            W[b] += W2[b] * body * lg
        arm_w(rig, c, 'L', W, mL)
        arm_w(rig, c, 'R', W, mR)
    return f


def horn(pts, r, mat, ridges=9):
    P_ = catmull(pts, 10)
    n = len(P_)
    return tube(P_, 1, mat, 18, 0, r_fn=lambda t: r * (1 - t) ** .85 * (1 + .10 * abs(math.sin(t * ridges * pi)) * (1 - t)) + r * .02)


def rags(rig, hem, rh, bk, k, seed, top=.98):
    s = rig.s
    v = Vol((-.46 * s, -.42 * s, (hem - .05) * s), (.46 * s, .42 * s, 1.08 * s), .0088 * s)
    v.cap((0, 0, 1.04 * s), (0, 0, (hem - .04) * s), .158 * bk * s, rh * s, 0, flat=((0, 1, 0), .82))
    o = v.mesh('rags')
    def fn(c):
        a = np.arctan2(c[:, 0], -c[:, 1])
        n_ = fbm(np.sin(a) * .3, np.cos(a) * .3, np.zeros(len(c), np.float32), 14, 3, seed) * .5 + .5
        slit = (np.abs(np.sin(a * 2.5 + seed)) < .05) & (c[:, 2] < .80 * s)
        hole = fbm(c[:, 0], c[:, 1], c[:, 2], 13, 3, seed + 3) > .50
        return (c[:, 2] < (hem + n_ ** 1.4 * .42 * k) * s) | (c[:, 2] > top * s) | slit | (hole & (c[:, 2] < .75 * s))
    cut(o, fn)
    keep_largest(o, 6)
    return rest(o)


def tufts(centers, mat, n, L, seed, w=(.004, .009), droop=.5, spread=.6):
    """centers: [(点, 外法线, 半径)]"""
    r = np.random.default_rng(seed)
    rs = []
    for i in range(n):
        c, o, rad = centers[r.integers(len(centers))]
        c, o = Vector(c), Vector(o).normalized()
        j = Vector(r.normal(size=3))
        p0 = c + (j - o * j.dot(o)).normalized() * rad * r.uniform(0, 1)
        d = (o + Vector(r.normal(size=3)) * spread * .4).normalized()
        l = r.uniform(*L)
        rs.append([p0, p0 + d * l * .38, p0 + d * l * .68 + Vector((0, 0, -l * .22 * droop)), p0 + d * l * .82 + Vector((0, 0, -l * .75 * droop))])
    return strips(rs, mat, seed, w, 2)


# ================================================================== 小鬼
def imp(pv):
    reset()
    s = .62
    rig = Rig(dict(arm_L=(-.25, 0, .22), arm_R=(-.25, 0, -.22), fore_L=(-.55, 0, 0), fore_R=(-.55, 0, 0), hand_L=(.2, 0, 0), hand_R=(.2, 0, 0)), s,
              arm=(.17, 1.40, 0), fore=(.24, 1.10, .02), hand=(.28, .82, .03))
    ch = Char('imp', rig)
    HC = Vector((0, -.045, 1.665)) * s
    hs = 1.02
    def ex(v, p, r, K):
        for d in (1, -1):
            v.chain([p(d * .070, -.004, .000), p(d * .110, -.022, .020), p(d * .165, -.050, .052)], [K(.020), K(.017), K(.002)], K(.012), flat=((0, 1, .3), .45))
            v.chain([p(d * .084, .010, .004), p(d * .118, -.008, .021), p(d * .150, -.034, .042)], [K(.009), K(.008), K(.002)], K(.005), '-')
            v.ell(p(d * .045, .055, .070), r(.022, .020, .018), K(.02))
    H = head(HC, hs, gaunt=.9, mouth=1.15, brow=1.7, jaw=1.15, eye=1.45, age=.9, fangs=1.4, nose=.7, sock=1.25, eye_r=.0150, cheek=1.2, ear=0, squash=(1.12, 1.0, .92), extra=ex, neck_r=.036, snarl=1.0)
    sk = corpse_skin('impskin', (.085, .235, .195), (.022, .085, .078), (.16, .050, .035), (.010, .050, .062), (.018, .030, .030), (.13, .030, .030), wet=.16, vein_k=.7)
    cut(H['skin'], lambda c: c[:, 2] < HC.z - .118 * hs)
    ch.add(H['skin'], sk, 2600, 'headneck')
    for e in H['eyes']:
        ch.add(e, eye_mat((1.0, .62, .08), .13, (.95, .50, .10), 3.4, (1.0, .50, .05), iris_r=1.0), 160, 'bone', bone='head')
    ch.add(join(H['teeth'], 'teeth'), None, 420, 'bone', bone='head')
    hm = plain('horn', (.13, .085, .055), .34, 0, nscale=60, bump=.4, dark=(.035, .022, .016), edge=.5)
    hr = [horn([HC + Vector((d * .040, -.052, .082)) * hs, HC + Vector((d * .062, -.066, .130)) * hs, HC + Vector((d * .060, -.040, .176)) * hs], .0145, hm) for d in (1, -1)]
    ch.add(join(hr, 'horns'), None, 360, 'bone', bone='head')
    bd, cl = physique(rig, .86, belly=1.05, ribs=1.0, h=.0062, leg=.82, arm=.80, hunch=.7, neck=.72, claws=.055)
    ch.add(bd, sk, 3600, 'fn', fn=bodyw(rig))
    ch.add(join(cl, 'toes'), claw_mat(), 300, 'leg')
    hands(ch, rig, sk, (22, 30, 20), 34, 1.0, .92, 9, t=1100, s=1.25)
    # 红肚兜 + 破裤布
    v = Vol((-.13, -.24, .52), (.13, .0, .92), .0040)
    v.ell((0, -.060, .690), (.082, .064, .135))
    bib = v.mesh('bib')
    cut(bib, lambda c: (c[:, 1] > -.075 - (c[:, 2] - .69) * .05) | (c[:, 2] > .800) | (np.abs(c[:, 0]) > .074 - np.clip(c[:, 2] - .74, 0, 1) * .55))
    keep_largest(bib)
    rest(bib)
    n = N('bibm')
    q = n.xyz()
    k = n.noise(60, 5)
    c = n.mix(n.ramp(k, (.3, 0.0), (.7, 1.0)), (.16, .008, .010), (.38, .020, .020))
    r_ = n.math('SQRT', n.math('ADD', n.math('MULTIPLY', q[0], q[0]), n.math('POWER', n.math('SUBTRACT', q[2], .70), 2)))
    c = n.mix(n.math('MULTIPLY', n.math('LESS_THAN', r_, .036), n.math('GREATER_THAN', r_, .030)), c, (.50, .32, .08))
    c = n.mix(n.math('LESS_THAN', r_, .012), c, (.50, .32, .08))
    c = n.mix(n.ao(.02, .1, .9), (.03, .004, .004), c)
    xf(bib, (0, -.010, 0))
    ch.add(bib, n.done(c, .8, 0, n.bump(n.noise(500, 3), .3, .0006)), 420, 'torso', flex=lambda c: np.clip((.64 - c[:, 2]) / .1, 0, 1) * .4)
    rg = rags(rig, .55, .20, .95, .6, 4, .99)
    ch.add(rg, plain('rag', (.10, .065, .040), .95, 0, nscale=40, bump=.5), 900, 'robe', follow=.8, flex=.35)
    if not shots(ch, pv, HC, s):
        ch.finish(1024, emis=True, osize=1024)


# ================================================================== 犼
def hou(pv):
    reset()
    rig = Rig(dict(arm_L=(-.55, 0, .30), arm_R=(-.55, 0, -.30), fore_L=(-.7, 0, 0), fore_R=(-.7, 0, 0), hand_L=(.2, 0, 0), hand_R=(.2, 0, 0)), 1.0,
              arm=(.20, 1.44, 0), fore=(.27, 1.16, .02), hand=(.31, .90, .03))
    P = rig.P
    ch = Char('hou', rig)
    HC = Vector((0, -.055, 1.665))
    hs = 1.22
    def ex(v, p, r, K):
        # 狮吻：前突的口鼻、怒眉、颊骨刺
        v.ell(p(0, .100, -.040), r(.036, .040, .028), K(.03))
        v.ell(p(0, .134, -.024), r(.022, .014, .014), K(.012))
        for d in (1, -1):
            v.ell(p(d * .012, .146, -.027), r(.0060, .0080, .0050), K(.004), '-')
            v.ell(p(d * .024, .112, -.050), r(.024, .026, .020), K(.014))
            v.chain([p(d * .014, .104, .012), p(d * .040, .094, .030), p(d * .072, .058, .036)], [K(.015), K(.017), K(.008)], K(.012))
            for i in range(3):
                v.chain([p(d * .010, .122 - i * .012, -.006 + i * .008), p(d * .026, .114 - i * .012, -.004 + i * .009)], [K(.0034), K(.0020)], K(.005))
            v.chain([p(d * .062, .028, -.050), p(d * .088, .010, -.058), p(d * .112, -.014, -.052)], [K(.014), K(.010), K(.0015)], K(.010))
            v.chain([p(d * .060, .010, -.076), p(d * .084, -.004, -.092), p(d * .100, -.022, -.096)], [K(.012), K(.008), K(.0015)], K(.010))
            v.chain([p(d * .072, -.010, .020), p(d * .112, -.040, .052), p(d * .150, -.076, .100)], [K(.022), K(.018), K(.002)], K(.012), flat=((0, 1, .4), .42))
        v.ell(p(0, .092, -.092), r(.034, .034, .014), K(.016))
        v.rbox(p(0, .122, -.070), r(.026, .034, .0125), K(.006), K(.006), '-')
    H = head(HC, hs, gaunt=.8, mouth=1.3, brow=2.0, jaw=1.5, eye=1.2, age=1.2, fangs=None, nose=.4, sock=1.15, cheek=1.3, ear=0, extra=ex, neck_r=.062, snarl=1.0, h=.0015)
    sk = corpse_skin('houskin', (.150, .095, .100), (.048, .030, .036), (.17, .035, .022), (.030, .010, .014), (.030, .010, .012), (.09, .015, .015), crack=(1.0, .16, .02), crack_w=.024, crack_e=1.2)
    cut(H['skin'], lambda c: c[:, 2] < HC.z - .118 * hs)
    ch.add(H['skin'], sk, 4400, 'headneck')
    for e in H['eyes']:
        ch.add(e, eye_mat((1.0, .30, .04), .10, (1.0, .22, .03), 5.0, (1.0, .22, .02), iris_r=1.1), 180, 'bone', bone='head')
    # 獠牙
    tm = tooth_mat()
    p = lambda x, f, u: Vector((HC.x + x * hs, HC.y - f * hs, HC.z + u * hs))
    tt = []
    for d in (1, -1):
        tt.append(tube([p(d * .026, .122, -.056), p(d * .030, .140, -.076), p(d * .031, .138, -.104), p(d * .027, .128, -.122)], 1, tm, 12, 5, r_fn=lambda t: .0078 * hs * (1 - t ** 1.5 * .94)))
        tt.append(tube([p(d * .031, .108, -.088), p(d * .040, .126, -.070), p(d * .044, .128, -.044), p(d * .044, .120, -.022)], 1, tm, 12, 5, r_fn=lambda t: .0088 * hs * (1 - t ** 1.5 * .94)))
        for i in range(4):
            x = .005 + i * .0056
            tt.append(tube([p(d * x, .148 - i * .004, -.056), p(d * x, .149 - i * .004, -.074)], 1, tm, 8, 3, r_fn=lambda t: .0030 * hs * (1 - t ** 1.6 * .92)))
            tt.append(tube([p(d * x, .132 - i * .004, -.090), p(d * x, .134 - i * .004, -.074)], 1, tm, 8, 3, r_fn=lambda t: .0028 * hs * (1 - t ** 1.6 * .92)))
    ch.add(join(tt, 'fangs'), None, 1300, 'bone', bone='head')
    hm = plain('horn', (.105, .070, .052), .32, 0, nscale=40, bump=.5, dark=(.022, .014, .012), edge=.6)
    hr = []
    for d in (1, -1):
        hr.append(horn([p(d * .042, .040, .080), p(d * .092, .030, .150), p(d * .150, -.030, .200), p(d * .168, -.110, .240), p(d * .140, -.170, .320)], .034, hm, 14))
        hr.append(horn([p(d * .068, .016, .058), p(d * .120, .010, .090), p(d * .160, -.010, .150)], .020, hm, 8))
    ch.add(join(hr, 'horns'), None, 1500, 'bone', bone='head')
    # 躯体
    bd, cl = physique(rig, 1.30, ribs=.8, leg=1.22, arm=1.28, hunch=1.2, neck=1.35, claws=.085, h=.0050, noise=1.5)
    ch.add(bd, sk, 6800, 'fn', fn=bodyw(rig))
    ch.add(join(cl, 'toes'), claw_mat((.09, .07, .055)), 420, 'leg')
    hands(ch, rig, sk, (26, 34, 24), 58, 1.0, 1.22, 9, t=2000, s=1.42, cm=claw_mat((.10, .075, .055), (.012, .009, .009)))
    # 背脊骨刺、肩刺
    sp = []
    for i in range(9):
        t = i / 8
        z = 1.545 - t * .56
        y = .130 + .055 * math.sin(t * 2.6 + .3)
        L = .15 * (1 - abs(t - .28) * .9)
        c = Vector((0, y - .045, z))
        sp.append(horn([c, c + Vector((0, L * .55, L * .30)), c + Vector((0, L * .9, L * .85))], .021 * (1 - t * .45), hm, 6))
    for d in (1, -1):
        for i in range(4):
            c = Vector((d * (.165 + i * .032), .015 - i * .008, 1.505 - i * .022))
            L = .16 - i * .022
            sp.append(horn([c, c + Vector((d * L * .35, .02, L * .55)), c + Vector((d * L * .85, .03, L * .95))], .019, hm, 6))
    ch.add(join(sp, 'spikes'), None, 2300, 'fn', fn=lambda c, W: spikew(rig, c, W))
    # 鬃毛
    fm = hair_mat('mane', (.030, .012, .010), (.150, .050, .030), (1, 1, .06), .6)
    cs = []
    for i in range(26):
        a = -2.35 + i / 25 * 4.7
        a += pi
        cs.append((HC + Vector((math.sin(a) * .098, -math.cos(a) * .070 + .035, .02 + .055 * math.cos(a - pi))), (math.sin(a) * 1.0, -math.cos(a) * .9 + .25, .35), .03))
    for i in range(16):
        a = i / 16 * 2 * pi
        cs.append((Vector((math.sin(a) * .125, -math.cos(a) * .095 + .02, 1.49)), (math.sin(a), -math.cos(a), .10), .035))
    ch.add(tufts(cs, fm, 1500, (.14, .30), 5, (.005, .012), .75), None, 99999, 'fn', fn=hairw(rig), flex=.45)
    el = []
    for S in 'LR':
        e, w = Vector(P['fore_' + S]), Vector(P['hand_' + S])
        bk_ = rig.dir('fore_' + S, (0, 0, -1))
        el += [(e.lerp(w, t) + bk_ * .045, bk_, .025) for t in (.0, .2, .4, .6)]
    ch.add(tufts(el, fm, 260, (.08, .16), 6, (.005, .010), .6), None, 99999, 'fn', fn=lambda c, W: [arm_w(rig, c, S, W, ((c[:, 0] > 0) == (S == 'L')).astype(np.float32)) for S in 'LR'], flex=.3)
    # 残破官服、兽骨腰带、断链
    rg = rags(rig, .30, .30, 1.36, 1.0, 9, 1.00)
    bod = physique_proxy(rig, 1.25)
    simulate([(rg, dict(grow=.08, pin=lambda c: ss(.955, .985, c[:, 2]), bend=.7, mass=.3))], [bod], 30)
    delete(bod)
    ch.add(subsurf(rg), silk('hrobe', (.060, .020, .026), (.022, .008, .011), damask=.6, dam_col=(.32, .16, .05), dam_scale=.18, metal_dam=.4, rough=.6, hem=('hem.png', .42, .24, 3), blood=.9, sheen_dirt=1.2), 2600, 'robe', follow=.8, flex=lambda c: np.clip((.9 - c[:, 2]) / .5, 0, 1) * .5)
    gm = plain('bronze', (.46, .25, .075), .36, 1.0, nscale=80, bump=.25, edge=.7, dark=(.13, .10, .045))
    bone_ = plain('bone', (.46, .39, .27), .5, 0, nscale=60, bump=.4, dark=(.20, .14, .08))
    bl = [belt(rig, 1.005, .205, .158, .070, plain('leather', (.085, .036, .018), .6, 0, nscale=50, bump=.5, edge=.5))]
    ch.add(bl[0], None, 420, 'bone', bone='hips')
    sk2 = []
    for i in range(9):
        a = (i - 4) * .40
        c = Vector((math.sin(a) * .216, -math.cos(a) * .170, .985))
        r_ = .034 if i == 4 else .024
        v = Vol(tuple(c - Vector((1, 1, 1.3)) * r_ * 1.5), tuple(c + Vector((1, 1, 1.1)) * r_ * 1.5), r_ / 13)
        f = Vector((math.sin(a), -math.cos(a), 0))
        sd = Vector((math.cos(a), math.sin(a), 0))
        v.ell(c, (r_, r_, r_))
        v.ell(c + f * r_ * .35 + Vector((0, 0, -r_ * .85)), (r_ * .55, r_ * .55, r_ * .5), r_ * .3)
        for d in (1, -1):
            v.ell(c + f * r_ * .85 + sd * d * r_ * .40 + Vector((0, 0, -r_ * .12)), r_ * .28, r_ * .1, '-')
        v.ell(c + f * r_ * 1.0 + Vector((0, 0, -r_ * .55)), r_ * .15, r_ * .06, '-')
        sk2.append(v.mesh('sk'))
    ch.add(join(sk2, 'skullbelt'), bone_, 1500, 'bone', bone='hips')
    # 颈间断锁与手镣
    rg_ = []
    for S in 'LR':
        e, w = Vector(P['fore_' + S]), Vector(P['hand_' + S])
        D = (w - e).normalized()
        c = e.lerp(w, .80)
        q = lathe([(.046, -.026), (.054, -.024), (.056, 0), (.054, .024), (.046, .026)], gm, 40, 'Z')
        q.data.transform(Matrix.Translation(c) @ D.to_track_quat('Z', 'Y').to_matrix().to_4x4())
        rg_.append((S, q))
        for i in range(5):
            t = torus((0, 0, 0), .021, .0058, gm, 'Z', 16, 6)
            xf(t, scale=(.75, 1.3, 1))
            t.data.transform(Matrix.Translation(c + Vector((0, .02, -.060 - i * .044))) @ Matrix.Rotation(pi / 2, 4, 'X') @ Matrix.Rotation((i % 2) * pi / 2, 4, 'Y'))
            rg_.append((S, t))
    for S in 'LR':
        ch.add(join([o for q_, o in rg_ if q_ == S], 'shackle' + S), None, 900, 'bone', bone='fore_' + S, flex=0)
    # 额上镇尸符（已焦黑）
    fuq(ch, HC, hs, 'fublack.png', .070, .165)
    if not shots(ch, pv, HC, 1.1):
        ch.finish(2048, emis=True, osize=2048)


def physique_proxy(rig, b):
    return body_sdf(rig, b, legs=True, h=.012)


def spikew(rig, c, W):
    s = rig.s
    side = np.abs(c[:, 0]) > .12 * s
    for S, d in (('L', 1), ('R', -1)):
        k = (side & (c[:, 0] * d > 0)).astype(np.float32)
        W['arm_' + S] += k * .55
        W['chest'] += k * .45
    k = (~side).astype(np.float32)
    torso_w(rig, np.column_stack([c[:, 0], c[:, 1], c[:, 2] - .03]), W, k)


def fuq(ch, HC, s, img, w, l):
    n = N('fuh')
    uv = n.new('ShaderNodeUVMap', uv_map='src').outputs[0]
    fm = n.done(n.image(tex(img), uv)[0], .85, 0)
    vs, us, fs = [], [], []
    for i in range(13):
        t = i / 12
        for j in range(3):
            q = j / 2 - .5
            vs.append((HC.x + q * w, HC.y - (.108 + .050 * min(1, t * 1.6)) * s - .010 * math.sin(t * 6) + abs(q) * .012, HC.z + .062 * s - t * l))
            us.append((j / 2, 1 - t))
    for i in range(12):
        for j in range(2):
            a = i * 3 + j
            fs.append((a, a + 1, a + 4, a + 3))
    fu = mesh_obj('fu', vs, fs)
    u = fu.data.uv_layers.new(name='src')
    for lp in fu.data.loops:
        u.data[lp.index].uv = us[lp.vertex_index]
    ch.add(fu, fm, 99, 'bone', bone='head', flex=lambda c: np.clip((HC.z - c[:, 2]) / .12, 0, 1) * .9)


# ================================================================== 尸化玄阴子
def beast(pv):
    reset()
    s = 1.24
    rig = Rig(dict(arm_L=(-.45, 0, .28), arm_R=(-.45, 0, -.28), fore_L=(-.8, 0, 0), fore_R=(-.8, 0, 0), hand_L=(.3, 0, 0), hand_R=(.3, 0, 0)), s,
              arm=(.21, 1.44, 0), fore=(.28, 1.15, .03), hand=(.32, .88, .05))
    P = rig.P
    ch = Char('sorcererBeast', rig)
    HC = Vector((0, -.045, 1.665)) * s
    hs = 1.16 * s
    def ex(v, p, r, K):
        for d in (1, -1):
            v.chain([p(d * .072, -.004, .004), p(d * .106, -.026, .034), p(d * .140, -.060, .082)], [K(.018), K(.014), K(.0015)], K(.010), flat=((0, 1, .3), .42))
            v.chain([p(d * .010, .098, .014), p(d * .036, .090, .028), p(d * .066, .056, .032)], [K(.010), K(.013), K(.006)], K(.010))
            v.chain([p(d * .050, .050, -.060), p(d * .070, .036, -.086), p(d * .082, .024, -.120)], [K(.010), K(.008), K(.0015)], K(.008))
    H = head(HC, hs, gaunt=1.0, mouth=1.5, brow=1.9, jaw=1.3, eye=1.15, age=1.15, fangs=1.9, nose=.6, sock=1.2, cheek=1.35, ear=0, extra=ex, neck_r=.056, snarl=1.0, h=.0015)
    sk = corpse_skin('bskin', (.170, .205, .175), (.055, .068, .066), (.11, .025, .085), (.045, .010, .085), (.022, .010, .026), (.09, .015, .045), crack=(.50, .07, 1.0), crack_w=.024, crack_e=1.2)
    cut(H['skin'], lambda c: c[:, 2] < HC.z - .118 * hs)
    ch.add(H['skin'], sk, 4000, 'headneck')
    for e in H['eyes']:
        ch.add(e, eye_mat((1.0, .12, .10), .10, (1.0, .08, .12), 5.0, (1.0, .06, .10), iris_r=1.1), 180, 'bone', bone='head')
    ch.add(join(H['teeth'], 'teeth'), None, 700, 'bone', bone='head')
    p = lambda x, f, u: Vector((HC.x + x * hs, HC.y - f * hs, HC.z + u * hs))
    hm = plain('horn', (.075, .055, .085), .28, 0, nscale=36, bump=.5, dark=(.016, .011, .020), edge=.6)
    hr = []
    for d in (1, -1):
        hr.append(horn([p(d * .040, .040, .082), p(d * .070, .044, .160), p(d * .062, .010, .240), p(d * .036, -.050, .310)], .030 * s, hm, 14))
        hr.append(horn([p(d * .066, .010, .064), p(d * .118, .000, .100), p(d * .140, -.030, .170)], .019 * s, hm, 8))
    ch.add(join(hr, 'horns'), None, 1300, 'bone', bone='head')
    hc = (.50, .49, .50)
    hh = hair_mat('hair', hc, (.80, .78, .80))
    ch.add(hair_shell(HC, hs, hh, line=.074), hh, 700, 'bone', bone='head')
    ch.add(long_hair(HC, rig, hh, 520, (.50, .95), 0, back_only=True, w=(.005, .012), wild=.06), None, 99999, 'fn', fn=hairw(rig), flex=lambda c: np.clip((HC.z - .10 - c[:, 2]) / .5, 0, 1) * .9)
    bd, cl = physique(rig, 1.16, ribs=1.25, leg=1.05, arm=1.10, hunch=1.0, neck=1.15, claws=.080, h=.0050, noise=1.3)
    ch.add(bd, sk, 6400, 'fn', fn=bodyw(rig))
    ch.add(join(cl, 'toes'), claw_mat((.075, .055, .080)), 420, 'leg')
    hands(ch, rig, sk, (26, 34, 24), 66, 1.0, 1.10, 9, t=2000, s=1.40, cm=claw_mat((.080, .055, .090), (.012, .008, .016)))
    sp = []
    for i in range(8):
        t = i / 7
        z = (1.54 - t * .54) * s
        y = (.118 + .05 * math.sin(t * 2.6 + .3)) * s
        L = .13 * s * (1 - abs(t - .28) * .9)
        c = Vector((0, y - .045 * s, z))
        sp.append(horn([c, c + Vector((0, L * .55, L * .35)), c + Vector((0, L * .85, L * .95))], .018 * s * (1 - t * .45), hm, 6))
    for d in (1, -1):
        for i in range(5):
            c = Vector((d * (.150 + i * .026), .010 - i * .008, 1.500 - i * .016)) * s
            L = (.19 - i * .024) * s
            sp.append(horn([c, c + Vector((d * L * .25, .02, L * .55)), c + Vector((d * L * .60, .05, L * 1.0))], .017 * s, hm, 6))
    ch.add(join(sp, 'spikes'), None, 2300, 'fn', fn=lambda c, W: spikew(rig, c, W))
    rg = rags(rig, .26, .29, 1.24, 1.1, 12, 1.00)
    bod = physique_proxy(rig, 1.12)
    simulate([(rg, dict(grow=.08, pin=lambda c: ss(.955 * s, .985 * s, c[:, 2]), bend=.7, mass=.3))], [bod], 30)
    delete(bod)
    ch.add(subsurf(rg), silk('srobe', (.022, .016, .030), (.008, .006, .012), damask=.9, dam_col=(.105, .040, .135), dam_scale=.17, rough=.5, hem=('hem.png', .40 * s, .26, 3), blood=.6, sheen_dirt=.9), 2600, 'robe', follow=.8, flex=lambda c: np.clip((.9 * s - c[:, 2]) / .6, 0, 1) * .55)
    ch.add(belt(rig, 1.005, .190, .148, .060, plain('sash', (.13, .018, .09), .6, 0, nscale=50, bump=.4)), None, 420, 'bone', bone='hips')
    if not shots(ch, pv, HC, s * 1.05):
        ch.finish(2048, emis=True, osize=2048)


if __name__ == '__main__':
    import traceback
    A = dict(imp=imp, hou=hou, sorcererBeast=beast)
    args = argv()
    pv = '--preview' in args
    for k in [a for a in args if not a.startswith('--')] or list(A):
        t = time.time()
        try:
            A[k](pv)
        except Exception:
            traceback.print_exc()
        print(f'[done] {k} {time.time() - t:.0f}s', flush=True)
