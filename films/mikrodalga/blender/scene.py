"""python scene.py <shot>   or   blender -b --factory-startup --python-exit-code 3 -P scene.py -- <shot>   -> build/<shot>.blend"""
import os
import sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from lib import *
import timeline as TL
W = TL.W


def fly(t, hit, off, dur, along=None):
    """offset from the seat: in along a slightly curved path, a small bounce on contact"""
    off = Vector(off)
    if t < hit:
        u = clamp((hit - t) / dur, 0, 1.6)
        return off * (u ** 1.8)
    u = t - hit
    d = Vector(along) if along else off.normalized()
    return d * (.05 * exp(-10 * u) * abs(sin(22 * u)))


def mesh_rot(rot1, T1, T2, th):
    p1 = (th - rot1) * T1 / TAU - .5
    return th + pi - (1.0 - p1) * TAU / T2


def spin_of(t, t0, w, ramp=.8):
    """angle of something that kicks into motion at t0 and runs at w rad/s"""
    u = max(0, t - t0)
    return w * (u - ramp * (1 - exp(-u / ramp)))


def beads(n, me, prefix):
    return [inst("%s%03d" % (prefix, i), me) for i in range(n)]


# ================================================================== the oven (opening and ending)
def build_oven():
    P = {}
    root = empty("oven")
    P["root"] = root
    FR = (pi / 2, 0, 0)                                     # drawn in xy, stood up to face -y
    # body: a brushed sleeve, open to the front
    body = empty("body", root)
    P["body"] = body
    plate("sleeve", rrect(2.9, 2.75, .32), [rrect(2.62, 2.47, .2)], 2.2, .03, metal("rhodium", "straight"), body, (0, 2.25, 2.75), FR)
    plate("liner", rrect(2.60, 2.45, .2), [rrect(2.54, 2.39, .18)], 2.1, .008, metal("steel", "straight"), body, (0, 2.22, 2.75), FR)
    plate("back", rrect(2.8, 2.65, .3), (), .08, .02, metal("rhodium", "perlage", .8), body, (0, 2.32, 2.75), FR)
    for s in (-1, 1):                                       # side ribs
        for k in range(5):
            plate("rib", rrect(1.7, .10, .05), (), .05, .015, metal("rose", "satin"), body, (s * 1.45, 1.2, 1.95 + k * .4), (0, s * pi / 2, 0) if s > 0 else (0, -pi / 2, 0)).rotation_euler = (pi / 2, 0, s * pi / 2)
    # platter with a toothed rim and the potato
    tray = empty("tray", root, (0, 1.05, 1.66))
    P["tray"] = tray
    plate("rim", gear_outline(72, .98, .05), [circle(.86)], .07, .012, metal("rose", "radial"), tray)
    lathe("dish", [(.001, .05), (.5, .05), (.84, .07), (.9, .1), (.9, .07), (.84, .03), (.001, .01)], metal("rhodium", "radial"), parent=tray)
    sk = skin()
    P["potato"] = inst("potato", potato_mesh("potato", (.72, .50, .46), 3, sk.m), tray, (0, 0, .50), (0, 0, .5))
    # front plate with the round door opening
    front = empty("front", root, (0, 0, 0))
    P["front"] = front
    big = rrect(3.0, 4.15, .42, cy=.0)
    plate("face", big, [circle(1.06, 128, 0, .68)], .12, .022, metal("steel", "perlage", 1.0), front, (0, 0, 2.05), FR)
    plate("trim", rrect(3.06, 4.21, .45), [rrect(2.90, 4.05, .37)], .17, .02, metal("rose", "satin"), front, (0, .02, 2.05), FR)
    P["face_screws"] = [screw("fs%d" % i, .085, parent=empty("fsp%d" % i, root, (x, -.125, z), FR)) for i, (x, z) in enumerate([(-1.22, 3.84), (1.22, 3.84), (-1.22, .27), (1.22, .27)])]
    # door: coin-edge bezel, graduated ring, glass
    door = empty("door", root, (0, -.12, 2.73), FR)
    P["door"] = door
    plate("coin", gear_outline(110, 1.20, .035, 3), [circle(1.06)], .13, .012, metal("rose", "satin"), door)
    lathe("bez", [(1.0, .03), (1.0, .10), (1.03, .2), (1.10, .23), (1.17, .18), (1.18, .1), (1.18, .03)], metal("rose", "radial"), 160, True, door)
    lathe("rehaut", [(.985, -.05), (.985, .05), (1.06, .1), (1.07, -.05)], metal("dark", "radial"), 160, True, door)
    tick = [(-.008, 0), (.008, 0), (.008, .05), (-.008, .05)]
    for k in range(60):
        a = TAU * k / 60
        r = 1.005
        w = 2.0 if k % 5 == 0 else 1
        plate("tick", [(x * w, y) for x, y in tick], (), .012, .002, metal("gold"), door, (r * cos(a), r * sin(a), .066), (0, 0, a - pi / 2))
    G = NT("glass")
    fr = G.n("Fresnel"); fr.inputs[0].default_value = 1.45
    tr, gl, mx = G.n("BsdfTransparent"), G.n("BsdfAnisotropic"), G.n("MixShader")
    gl.inputs["Roughness"].default_value = .03
    G.put(mx.inputs[0], G.math("MULTIPLY", fr.outputs[0], .7)); G.t.links.new(tr.outputs[0], mx.inputs[1]); G.t.links.new(gl.outputs[0], mx.inputs[2])
    G.t.links.new(mx.outputs[0], next(n for n in G.t.nodes if n.type == "OUTPUT_MATERIAL").inputs[0])
    lathe("pane", [(.001, .15), (.4, .145), (.8, .12), (1.01, .09)], G.m, parent=door)
    # the perforated metal screen every microwave door has: light passes, 12 cm waves do not
    sp_, pts_ = .088, []
    for iy in range(-13, 14):
        for ix in range(-13, 14):
            hx, hy = (ix + .5 * (iy % 2)) * sp_, iy * sp_ * .866
            if hx * hx + hy * hy < .93 ** 2:
                pts_.append(circle(.036, 14, hx, hy))
    plate("screen", circle(1.02, 128), pts_, .012, .002, metal("dark"), door, (0, 0, .0))
    # the train under the door; module = r / teeth
    M = .0125
    rub = ruby()
    P["rub"] = rub
    defs = [("g0", 52, -.52, .78, "gold", 5), ("g1", 22, 0, 0, "rhodium", 4), ("g2", 25, 0, 0, "rose", 5)]
    th = [None, radians(9), radians(19)]
    pos, pitch = [(-.64, .84)], lambda T: M * T * (1 + TAU / T * .62 * .5)
    for i in range(1, 3):
        d = pitch(defs[i - 1][1]) + pitch(defs[i][1]) + .004
        pos.append((pos[-1][0] + d * cos(th[i]), pos[-1][1] + d * sin(th[i])))
    P["gears"], P["gear_th"], P["gear_T"] = [], th, [d[1] for d in defs]
    for (nm, T, _, _, mt, sp), (x, z) in zip(defs, pos):
        hold = empty(nm + "_p", root, (x, -.17, z), FR)
        g = gear(nm, T, M * T, .07, metal(mt, "radial", 1.5), hold, spokes=sp, hub=.24 if T > 20 else .4, jewel_mat=rub)
        P["gears"].append(g)
    # balance wheel at the lower right
    bp = empty("bal_p", root, (.94, -.2, .50), FR)
    bal = empty("bal", bp)
    P["bal"] = bal
    torus("bal_r", .30, .026, metal("gold", "radial"), bal, (0, 0, .06))
    for a in (0, pi / 2):
        plate("bal_s", rrect(.58, .05, .02), (), .04, .01, metal("gold"), bal, (0, 0, .04), (0, 0, a))
    for k in range(10):
        lathe("bal_w", [(.0001, 0), (.022, 0), (.022, .05), (.0001, .05)], metal("rose"), 16, parent=bal, loc=(.325 * cos(TAU * k / 10), .325 * sin(TAU * k / 10), .06), rot=(0, pi / 2, TAU * k / 10))
    tube("hair", [((.05 + .016 * a / 1) * cos(a), (.05 + .016 * a) * sin(a), .13) for a in np.linspace(0, 12, 150)], .005, blued(), bal, 6)
    jewel("bal_j", .05, bal, (0, 0, .12), rub)
    # bridge across the train
    br = empty("bridge", root, (0, -.33, 0), FR)
    P["bridge"] = br
    pts = []
    bx = [(-1.18, .20), (-.2, .17), (.30, .22), (.50, .40), (.46, .60), (.28, .62), (.10, .50), (-.3, .46), (-1.05, .5), (-1.25, .36)]
    for i in range(len(bx)):                               # Catmull-Rom through the corner points
        p = [Vector(bx[(i + k - 1) % len(bx)]) for k in range(4)]
        for s in np.linspace(0, 1, 9)[:-1]:
            q = .5 * ((2 * p[1]) + (p[2] - p[0]) * s + (2 * p[0] - 5 * p[1] + 4 * p[2] - p[3]) * s * s + (3 * p[1] - p[0] - 3 * p[2] + p[3]) * s ** 3)
            pts.append((q.x, q.y))
    plate("br", pts, (), .09, .022, metal("rhodium", "stripes", 1.6), br)
    P["bridge_screws"] = [screw("bs%d" % i, .075, parent=empty("bsp%d" % i, root, (x, -.42, z), FR)) for i, (x, z) in enumerate([(-1.0, .345), (.37, .49), (.02, .33)])]
    jewel("br_j", .07, br, (-.45, .33, .085), rub)
    # magnetron on the roof: fins on a copper core
    P["fins"] = []
    lathe("core", [(.34, 0), (.34, .78), (.28, .84), (.0001, .84)], metal("rose", "radial"), parent=root, loc=(0, 1.1, 4.13))
    for k in range(7):
        P["fins"].append(plate("fin%d" % k, rrect(1.5, 1.1, .16), [circle(.35, 64)], .035, .008, metal("rhodium", "satin"), root, (0, 1.1, 4.2 + k * .088)))
    cap = empty("cap", root, (0, 1.1, 4.95))
    P["cap"] = cap
    lathe("cp", [(.0001, .12), (.18, .12), (.26, .08), (.30, 0), (.22, -.03)], metal("steel", "radial"), parent=cap)
    jewel("cp_j", .10, cap, (0, 0, .11), rub)
    # feet
    for x in (-1.1, 1.1):
        for y in (.25, 2.0):
            lathe("foot", [(.0001, -.16), (.16, -.16), (.2, -.12), (.2, -.06), (.13, 0)], metal("rose", "radial"), 48, parent=root, loc=(x, y, .0))
    plate("bottom", rrect(2.9, 2.35, .25), (), .12, .02, metal("rhodium", "stripes"), root, (0, 1.18, -.02))
    plate("backwall", rrect(2.75, 1.3, .1), (), .08, .02, metal("dark"), root, (0, 1.3, .72), FR)
    # light inside
    P["lamp"] = area("lamp", (0, .9, 3.85), (0, 1.2, 1.9), 1.3, 0, (1, .50, .17))
    P["lamp"].parent = root
    return P


def oven_lights(rec=None):
    c = (0, .5, 2.3)
    a = area("key", (-6.5, -6.5, 6.5), c, 3.2, 900, (1, .87, .72), 5)
    b = area("fill", (6.5, -7, 2.5), c, 3, 260, (.66, .8, 1), 6)
    area("rim", (5.0, 5.5, 6.5), c, 3, 900, (1, .62, .32))
    area("rimL", (-6, 4.5, 3.0), c, 2, 420, (.7, .82, 1))
    area("top", (0, .5, 9.5), c, 4, 420, (1, .93, .85))
    backdrop((1.0, 15, 3.0), 9, (1, .33, .09), .34)
    fl = lathe("floor", [(.001, 0), (30, 0)], metal("dark", "satin"), loc=(0, 0, -.18))
    return a, b


def drive_train(rec, P, rot0):
    r = rot0
    for i, g in enumerate(P["gears"]):
        if i:
            r = mesh_rot(r, P["gear_T"][i - 1], P["gear_T"][i], P["gear_th"][i])
        rec.obj(g, rot=(0, 0, r))


def shot_oven(n, f0):
    P, rec = build_oven(), Rec(n)
    key, fill = oven_lights()
    cam = camera(70, 1.6)
    HIT = dict(body=.62, tray=1.25, front=2.0, door=2.72, cap=2.5, bridge=3.72, bal=3.5)
    OFF = dict(body=(.3, 3.4, .9), tray=(.5, -1.9, -1.9), front=(-3.6, -.9, .3), door=(1.9, -2.6, 1.7), cap=(.2, 0, 2.3), bridge=(-.7, -1.9, -1.1), bal=(1.2, -1.7, -.8))
    homes = {k: P[k].location.copy() for k in HIT}
    homes["bal"] = Vector((0, 0, 0))
    gh = [2.95, 3.1, 3.25, 3.4]
    hits = [HIT["body"], HIT["front"], HIT["door"], HIT["bridge"]]
    on = W["pisiyor"] + .1
    for f in range(n):
        t = (f0 + f) / FPS
        rec.f = f
        rec.obj(P["root"], loc=(0, 0, dip(t, hits, .035)), rot=(.006 * dip(t, hits, 1), 0, 0))
        for k, h in HIT.items():
            o = P[k]
            off = fly(t, h, OFF[k], min(1.9, h + .55))
            far = ss(0, 1, (h - t) / 1.2) if t < h else 0
            if k == "bal":                                  # lives in a turned frame: world (x,y,z) -> local (x,z,-y)
                rec.obj(o, loc=(off.x, off.z, -off.y), rot=(0, 0, 1.5 * far + 1.9 * sin(TAU * 1.25 * max(0, t - on)) * ss(on, on + .5, t)))
                continue
            base = Euler((pi / 2, 0, 0)) if k in ("door", "bridge") else Euler((0, 0, 0))
            tilt = {"door": (0, .5, 2.8), "front": (.0, -.12, -.35), "tray": (.3, 0, 2.2), "cap": (0, .2, 3), "body": (-.10, .0, -.25), "bridge": (.5, .3, .6)}[k]
            q = base.to_quaternion() @ Euler([a * far for a in tilt]).to_quaternion()
            if k == "tray":
                q = q @ Quaternion((0, 0, 1), spin_of(t, on, 1.1))
            rec.obj(o, loc=homes[k] + off, rot=q)
        r0 = spin_of(t, on, 1.6, .3)
        drive_train(rec, P, r0)
        for i, (g, h) in enumerate(zip(P["gears"], gh)):
            off = fly(t, h, ((-1) ** i * 1.1, -2.3, -.9 + .5 * i), 1.9)
            rec.obj(g, loc=(off.x, off.z, -off.y))
        for k, fin in enumerate(P["fins"]):
            h = 1.15 + .13 * k
            off = fly(t, h, (.35 * (-1) ** k, 0, 1.5 + .22 * k), 1.5)
            rec.obj(fin, loc=Vector((0, 1.1, 4.2 + k * .088)) + off, rot=(0, 0, .5 * (-1) ** k * ss(0, 1, (h - t) / 1.1)))
        for i, s in enumerate(P["face_screws"] + P["bridge_screws"]):
            h = (2.55 + .2 * i) if i < 4 else 4.15 + .16 * (i - 4)
            fl = clamp((h - t) / 1.3, 0, 1.3)               # arrive, then turn down along the thread
            th = clamp((t - h) / .55)
            th = 1 - (1 - th) ** 2
            rec.obj(s, loc=(0, 0, .17 * (1 - th) + 2.1 * fl ** 1.8), rot=(0, 0, -TAU * 2.25 * th + .4 * i))
        gl = ss(on, on + .16, t) * (1 - .45 * ss(on + .16, on + .26, t) + .45 * ss(on + .30, on + .5, t))
        rec.set(P["lamp"].data, "energy", 130 * gl)
        rec.obj(key, loc=(-6.5 + 2.4 * sss(0, 6, t), -6.5, 6.5))
        k = sss(-.6, 5.4, t)
        eye = orbit((0, .6, 2.35), lerp(-40, -11, k), lerp(24, 8, k), lerp(14.6, 11.9, k) - .25 * ss(4.8, 6.2, t))
        aim(rec, cam, eye, (lerp(.1, 0, k), .6, lerp(2.5, 2.35, k)), (0, -.1, 2.0), radians(lerp(-3, 0, k)))
    rec.write()


def shot_final(n, f0):
    P, rec = build_oven(), Rec(n)
    key, fill = oven_lights()
    cam = camera(70, 1.6)
    me = ball_mesh("bead", .026, glow("amber", (1, .17, .006), 1.5), 16)
    B = beads(54, me, "b")
    t0 = f0 / FPS
    for f in range(n):
        t = (f0 + f) / FPS
        rec.f = f
        u = t - t0
        drive_train(rec, P, 1.1 * u)
        rec.obj(P["tray"], rot=(0, 0, .75 * u + .9))
        rec.obj(P["bal"], rot=(0, 0, 1.9 * sin(TAU * 1.25 * u)))
        rec.set(P["lamp"].data, "energy", 130 + 10 * sin(u * 2.1) + 50 * ss(56.2, 57.4, t))
        for i, b in enumerate(B):                           # two wave strings cross the chamber behind the glass
            j, s = i % 3, ((i // 3) / 18 + u * .42) % 1
            x0 = (-.9, 0, .9)[j]
            z = lerp(3.85, 2.25, s)
            x = lerp(x0, x0 * .25, s) + .09 * sin(s * 18) * ss(0, .1, s)
            rec.obj(b, loc=(x, .75 + .12 * j, z), scale=ss(0, .08, s) * ss(1, .88, s))
        rec.obj(key, loc=(-4.1 + 3.4 * sss(0, 1, u / (n / FPS)), -6.5, 6.5))
        k = sss(-.25, 1.12, u / (n / FPS))
        eye = orbit((0, .5, 2.35), lerp(26, -12, k), lerp(13, 6, k), lerp(13.6, 11.3, k))
        aim(rec, cam, eye, (0, .5, lerp(2.35, 2.42, k)), (0, -.1, 2.4))
    rec.write()


# ================================================================== the magnetron
def shot_magnetron(n, f0):
    rec = Rec(n)
    root = empty("root")
    N = 10
    hole = []
    for k in range(N):
        a0, a1 = TAU * k / N, TAU * (k + 1) / N
        rt, rc, w = .98, 1.60, .062
        hole += [(rt * cos(a0 + w / rt), rt * sin(a0 + w / rt))]
        hole += [(r * cos(a0 + w / r), r * sin(a0 + w / r)) for r in np.linspace(rt + .1, rc - .12, 4)]
        hole += [(rc * cos(a), rc * sin(a)) for a in np.linspace(a0 + .11, a1 - .11, 10)]
        hole += [(r * cos(a1 - w / r), r * sin(a1 - w / r)) for r in np.linspace(rc - .12, rt + .1, 4)]
        hole += [(rt * cos(a1 - w / rt), rt * sin(a1 - w / rt))]
    an = empty("anode", root)
    plate("an", circle(2.0, 160), [hole], .95, .035, metal("rose", "radial", .7), an)
    for R, z in ((1.10, .955), (1.24, .955)):
        torus("strap", R, .022, metal("rhodium"), an, (0, 0, z))
    lathe("anfloor", [(.0001, 0), (1.9, 0)], metal("dark", "radial"), parent=an, loc=(0, 0, .03))
    # cathode: hot coil on a post
    ca = empty("cathode", root)
    hot = glow("hot", (1, .13, .006), 0)
    tube("coil", [(.24 * cos(a), .24 * sin(a), .10 + .78 * a / (TAU * 8)) for a in np.linspace(0, TAU * 8, 260)], .040, hot, ca, 12)
    lathe("post", [(.0001, 0), (.10, 0), (.10, 1.0), (.0001, 1.0)], metal("steel"), 40, parent=ca)
    lathe("hat", [(.0001, 1.10), (.2, 1.09), (.32, 1.04), (.34, .97), (.30, .93), (.0001, .93)], metal("rhodium", "radial"), parent=ca)
    lathe("hat2", [(.0001, 0), (.36, 0), (.36, .06), (.3, .09), (.0001, .09)], metal("rhodium", "radial"), parent=ca)
    rub = ruby()
    jewel("caj", .10, ca, (0, 0, 1.095), rub)
    # ring magnets with a coin edge
    def magnet(nm, z):
        e = empty(nm, root, (0, 0, z))
        plate(nm + "r", circle(2.55, 160), [circle(1.78, 128)], .34, .05, metal("steel", "radial", .6), e)
        plate(nm + "i", circle(1.84, 128), [circle(1.72, 128)], .38, .03, metal("gold", "radial"), e)
        plate(nm + "o", gear_outline(150, 2.56, .035, 3), [circle(2.5, 128)], .2, .015, metal("rhodium"), e, (0, 0, .07))
        return e
    top, bot = magnet("mt", 1.0), magnet("mb", -.46)
    scr = []
    for k in range(6):
        a = TAU * (k + .5) / 6
        scr.append(screw("ms%d" % k, .12, parent=empty("msp%d" % k, root, (2.17 * cos(a), 2.17 * sin(a), 1.35))))
    fins = [plate("fin%d" % k, rrect(5.5, 5.5, .6), [circle(1.5, 64)], .07, .015, metal("rhodium", "stripes", .5), root, (0, 0, -.72 - .24 * k), (0, 0, radians(45))) for k in range(4)]
    # antenna from one cavity, up and out
    av = TAU * 2.5 / N
    d = Vector((cos(av), sin(av), 0))
    path = [d * 1.35 + Vector((0, 0, .55)), d * 1.42 + Vector((0, 0, 1.0))]
    for s in np.linspace(0, 1, 16):
        path.append(d * lerp(1.44, .9, ss(0, 1, s)) + Vector((0, 0, 1.15 + 1.25 * s)))
    at = empty("ant", root)
    tube("antt", path, .055, metal("rose"), at, 20)
    tip = path[-1]
    lathe("antcap", [(.06, -.05), (.17, -.04), (.19, .0), (.19, .30), (.13, .38), (.0001, .40)], metal("rhodium", "radial"), parent=at, loc=tip)
    # electrons: five turning spokes (pi mode with ten cavities)
    ne = 330
    em = ball_mesh("electron", .027, glow("blue", (.03, .20, 1.0), 4.5), 16)
    E = beads(ne, em, "e")
    rnd = random.Random(5)
    ep = [(i % 5, rnd.random(), rnd.gauss(0, .065), rnd.uniform(.2, .86), rnd.random() * TAU) for i in range(ne)]
    bm = ball_mesh("bead", .045, glow("amber", (1, .17, .006), 1.6), 16)
    wv = beads(66, bm, "w")
    c = (0, 0, .6)
    key = area("key", (3, 7.5, 6.5), c, 5, 1000, (1, .88, .74), 3)
    area("fill", (-7, -1, 5), c, 3, 380, (.66, .8, 1), 6)
    area("front", (3.5, -7, 3.0), c, 2.5, 260, (1, .75, .5))
    area("top", (0, 0, 10), c, 3, 260, (1, .95, .9))
    inner = bpy.data.objects.new("il", bpy.data.lights.new("il", "POINT"))
    bpy.context.scene.collection.objects.link(inner)
    inner.location, inner.data.color, inner.data.shadow_soft_size = (0, 0, .75), (1, .36, .1), .2
    backdrop((0, 13, -5), 10, (1, .33, .09), .30, (0, -1, .6))
    cam = camera(70, 2.0)
    t0 = f0 / FPS
    e_on = W["elektron"] - .35
    for f in range(n):
        t = (f0 + f) / FPS
        rec.f = f
        u = t - t0
        hits = [.55, 1.05, 1.5, 1.95]
        rec.obj(root, loc=(0, 0, dip(u, hits, .05)))
        for k, fin in enumerate(fins):
            off = fly(u, .1 + .1 * k, (0, 0, -2.2), 1.2)
            rec.obj(fin, loc=Vector((0, 0, -.72 - .24 * k)) + off)
        rec.obj(bot, loc=Vector((0, 0, -.46)) + fly(u, .3, (0, 0, -2), 1.0))
        rec.obj(an, loc=fly(u, .55, (0, 0, 2.3), 1.1), rot=(0, 0, -.9 * ss(0, 1, (.55 - u) / 1.0)))
        rec.obj(ca, loc=fly(u, 1.05, (0, 0, 3.6), 1.25), rot=(0, 0, 3 * ss(0, 1, (1.05 - u) / 1.1)))
        rec.obj(top, loc=Vector((0, 0, 1.0)) + fly(u, 1.5, (1.2, -1.0, 3.4), 1.5), rot=(.5 * ss(0, 1, (1.5 - u) / 1.2), .35 * ss(0, 1, (1.5 - u) / 1.2), .8 * ss(0, 1, (1.5 - u) / 1.2)))
        rec.obj(at, loc=fly(u, 1.95, (.5, 1.6, 2.6), 1.5))
        for i, s in enumerate(scr):
            h = 1.9 + .13 * i
            th = 1 - (1 - clamp((u - h) / .55)) ** 2
            rec.obj(s, loc=(0, 0, .25 * (1 - th) + 2.6 * clamp((h - u) / 1.3, 0, 1.3) ** 1.8), rot=(0, 0, -TAU * 2.25 * th + i))
        heat = ss(2.2, 3.3, u)
        rec.set(hot, GLOW, 2.2 * heat)
        rec.set(inner.data, "energy", 34 * heat)
        # cloud first, then it gathers into spokes
        gather = ss(W["elektron"] + .5, W["done"] + .2, t)
        turn = -spin_of(t, e_on, 2.1, .9)
        for i, (sp, ph, jit, z, w) in enumerate(ep):
            s = (ph + .34 * max(0, t - e_on)) % 1
            reach = lerp(.30, 1.0, gather)
            r = lerp(.31, .31 + .64 * reach, s)
            free = TAU * ((i * .618) % 1)
            a = lerp(free, TAU * sp / 5 + jit * (1 - .5 * s) + 1.0 * s, gather) + turn + .07 * sin(w + 9 * t)
            r += .022 * sin(w + 14 * t)
            sz = ss(0, .06, s) * ss(1, .94, s) * ss(e_on + .5 * ph, e_on + .4 + .5 * ph, t)
            rec.obj(E[i], loc=(r * cos(a), r * sin(a), z + .03 * sin(5 * t + w)), scale=sz)
        on = W["uretiyor"] - .75
        for i, b in enumerate(wv):
            s = (i / len(wv)) * 3.4
            head = max(0, t - on) * 3.2
            x = .24 * sin(s * 5.2 - 11 * t) * ss(0, .5, s)
            rec.obj(b, loc=tip + Vector((x, 0, .42 + s)), scale=ss(head, head - .25, s))
        rec.obj(key, loc=(lerp(4.5, -3.5, sss(0, 8.5, u)), 7.5, 6.5))
        k, k2 = sss(-.5, 3.4, u), sss(6.0, 8.9, u)
        el = lerp(lerp(38, 62, k), 42, k2)
        dist = lerp(lerp(14.5, 10.4, k), 14.2, k2) - .5 * ss(3, 6.5, u) * (1 - k2)
        eye = orbit((0, 0, .5), lerp(-24, 10, sss(-.5, 9, u)), el, dist)
        aim(rec, cam, eye, (0, 0, lerp(lerp(.2, .55, k), 1.25, k2)), (0, -.5, .9))
    rec.write()


# ================================================================== the duct and the chamber
def reflect_paths():
    """rays in the xz plane: down the duct, off the walls, into the potato at (0, .95)"""
    paths = [
        [(-.26, 6.0), (-.26, 3.5), (-1.52, 2.35), (-.28, .95)],
        [(-.13, 6.0), (-.13, 3.5), (-1.52, 1.35), (-1.0, .32), (-.35, .90)],
        [(.0, 6.0), (.0, 3.5), (.06, 1.2)],
        [(.13, 6.0), (.13, 3.5), (1.52, 1.55), (.88, .32), (.35, .88)],
        [(.26, 6.0), (.26, 3.5), (1.52, 2.55), (.28, .95)],
    ]
    return [[Vector((x, 0, z)) for x, z in p] for p in paths]


def along(path, s):
    """-> point, unit normal in the plane, distance to the nearest inner corner, remaining length"""
    acc, L = 0, [(b - a).length for a, b in zip(path, path[1:])]
    tot = sum(L)
    s = clamp(s, 0, tot)
    for i, l in enumerate(L):
        if s <= acc + l or i == len(L) - 1:
            d = (path[i + 1] - path[i]).normalized()
            near = min((s - acc) if i else 9, (acc + l - s) if i < len(L) - 1 else 9)
            return path[i] + d * (s - acc), Vector((-d.z, 0, d.x)), near, tot - s
        acc += l


def shot_guide(n, f0):
    rec = Rec(n)
    root = empty("root")
    FR = (pi / 2, 0, 0)
    br = metal("steel", "straight", .7)
    W2, D = 1.6, 2.0
    for s in (-1, 1):
        plate("side", rrect(D, 3.3, .05), (), .1, .02, br, root, (s * (W2 + .05), D / 2, 1.75), (pi / 2, 0, pi / 2)).location.x = s * (W2 + .05) - .05
        plate("topp", rrect(1.14, D, .05), (), .1, .02, br, root, (s * 1.05, D / 2, 3.38))
        plate("edge", rrect(.14, 3.5, .03), (), .08, .02, metal("rose", "satin"), root, (s * (W2 + .07), -.0, 1.75), FR)
        plate("topedge", rrect(1.2, .12, .03), (), .08, .02, metal("rose", "satin"), root, (s * 1.08, -.0, 3.45), FR)
    plate("backp", rrect(3.3, 3.4, .1), (), .08, .02, metal("rhodium", "perlage", .62), root, (0, D + .08, 1.75), FR)
    plate("floorp", rrect(3.5, D, .05), (), .12, .02, br, root, (0, D / 2, .05))
    plate("botedge", rrect(3.5, .14, .03), (), .08, .02, metal("rose", "satin"), root, (0, 0, .09), FR)
    # duct, open to us
    duct = empty("duct", root)
    for s in (-1, 1):
        plate("dw", rrect(1.0, 2.5, .03), (), .08, .02, metal("rose", "satin"), duct, (s * .48 - .04, .5, 4.72), (pi / 2, 0, pi / 2))
        plate("dfl", rrect(.34, .9, .05), (), .09, .02, metal("gold", "satin"), duct, (s * .68, .5, 3.5))
    plate("db", rrect(.96, 2.5, .03), (), .06, .015, metal("rose", "straight", .6), duct, (0, 1.0, 4.72), FR)
    for k in range(5):
        plate("rib", rrect(1.16, .07, .02), (), .06, .015, metal("rhodium"), duct, (0, 1.08, 3.95 + k * .42), FR)
    scr = [screw("ds%d" % i, .085, parent=empty("dsp%d" % i, root, (x, .22 + .5 * (i % 2), 3.59))) for i, x in enumerate((-.72, -.72, .72, .72))]
    # antenna end at the top of the duct
    lathe("ant", [(.06, .5), (.06, .1), (.15, .08), (.17, .0), (.17, -.22), (.1, -.3), (.0001, -.32)], metal("rhodium", "radial"), parent=duct, loc=(0, .4, 5.9))
    # platter and potato
    tray = empty("tray", root, (0, .78, .22))
    plate("rim", gear_outline(80, 1.02, .05), [circle(.9)], .08, .014, metal("rose", "radial"), tray)
    lathe("dish", [(.001, .06), (.5, .06), (.88, .08), (.95, .12), (.95, .08), (.88, .03), (.001, .01)], metal("rhodium", "radial"), parent=tray)
    gear("pin", 18, .23, .1, metal("gold", "radial"), root, (1.28, .62, .2), 0, .4)
    sk = skin()
    pot = inst("potato", potato_mesh("potato", (.74, .52, .5), 3, sk.m), tray, (0, 0, .58), (0, 0, .2))
    # waves
    paths = reflect_paths()
    bm = ball_mesh("bead", .036, glow("amber", (1, .17, .006), 1.5), 16)
    SP, GAP = 2.5, .085
    T_in = W["kanal"] - .9                                   # head of the wave at the top of the duct
    Bs = []
    for j, p in enumerate(paths):
        L = sum((b - a).length for a, b in zip(p, p[1:]))
        Bs.append((p, L, beads(int(L / GAP), bm, "w%d_" % j)))
    c = (0, .6, 2.2)
    key = area("key", (-5, -7.5, 6), c, 3, 760, (1, .87, .72), 5)
    area("fill", (6.5, -6, 2.5), c, 3, 260, (.66, .8, 1), 6)
    area("rim", (4, 6, 8), c, 3, 700, (1, .62, .32))
    area("inl", (0, .9, 3.3), (0, .8, 0), 1.0, 26, (1, .55, .2))
    wl = bpy.data.objects.new("wl", bpy.data.lights.new("wl", "POINT"))
    bpy.context.scene.collection.objects.link(wl)
    wl.location, wl.data.color, wl.data.shadow_soft_size = (0, -.1, 2.0), (1, .42, .1), .5
    backdrop((-1, 14, 3.5), 9, (1, .33, .09), .3)
    lathe("floor", [(.001, 0), (30, 0)], metal("dark", "satin"), loc=(0, 0, -.02))
    cam = camera(70, 2.0)
    t0 = f0 / FPS
    for f in range(n):
        t = (f0 + f) / FPS
        rec.f = f
        u = t - t0
        rec.obj(root, loc=(0, 0, dip(u, [.45], .05)))
        rec.obj(duct, loc=fly(u, .45, (0, 0, 1.6), .9))
        for i, s in enumerate(scr):
            h = .55 + .12 * i
            th = 1 - (1 - clamp((u - h) / .5)) ** 2
            rec.obj(s, loc=(0, 0, .2 * (1 - th) + 1.8 * clamp((h - u) / 1.0, 0, 1.3) ** 1.8), rot=(0, 0, -TAU * 2 * th + i))
        head = max(0, t - T_in) * SP
        for p, L, bs in Bs:
            for i, b in enumerate(bs):
                s = (i * GAP + SP * t) % (len(bs) * GAP)
                q, nrm, near, rest = along(p, s)
                amp = .11 * ss(0, .3, near) * ss(0, .3, s)
                q = q + nrm * amp * sin(5.0 * (s - SP * t) + 3 * p[0].x)
                sz = ss(head, head - .2, s) * ss(0, .1, s) * ss(0, .12, rest)
                rec.obj(b, loc=(q.x, .30 + .0 * s + .10 * ss(3, 5, s), q.z), scale=sz)
        full = ss(W["doluyor"] - .3, W["yansiyor"], t)
        rec.set(wl.data, "energy", 16 * full)
        rec.obj(tray, rot=(0, 0, .25 * u))
        rec.obj(key, loc=(lerp(-6, -1.5, sss(0, 7.5, u)), -7.5, 6))
        k = sss(.6, 4.6, u)
        k2 = sss(4.4, 7.9, u)
        eye = orbit((0, .6, 2.2), lerp(-26, 8, sss(-.5, 7.8, u)), lerp(16, 8, k), lerp(lerp(14.0, 12.6, k), 10.3, k2))
        aim(rec, cam, eye, (0, .5, lerp(lerp(3.3, 2.75, k), 1.95, k2)), (0, .2, 2))
    rec.write()


# ================================================================== water
def molecule(nm, o_me, h_me, parent, loc):
    e = empty(nm, parent, loc)
    inst(nm + "o", o_me, e, (0, 0, -.16))
    for s in (-1, 1):
        a = radians(52.25) * s
        inst(nm + "h", h_me, e, (.80 * sin(a), 0, -.16 + .80 * cos(a)))
    return e


def shot_water(n, f0):
    rec = Rec(n)
    FR = (pi / 2, 0, 0)
    rub = ruby(.05)
    o_me = ball_mesh("O", .60, rub, 64)
    h_me = ball_mesh("H", .345, metal("rhodium", "satin"), 48)
    hero = molecule("hero", o_me, h_me, None, (0, 0, 0))
    # collars where the spheres meet, and equator bands: small watchmaker details
    for s in (-1, 1):
        a = radians(52.25) * s
        torus("col", .295, .028, metal("gold"), hero, (.53 * sin(a), 0, -.16 + .53 * cos(a)), (0, a, 0), 64)
    # gimbal: graduated gold ring
    gim = empty("gim", None, (0, .25, 0), FR)
    lathe("gr", [(1.52, 0), (1.52, .1), (1.56, .13), (1.74, .13), (1.78, .1), (1.78, 0)], metal("rose", "radial"), 200, True, gim)
    for k in range(72):
        a = TAU * k / 72
        big = k % 6 == 0
        plate("tk", rrect(.10 if big else .06, .022 if big else .012, .004), (), .02, .004, metal("dark") if not big else blued(), gim, (1.65 * cos(a), 1.65 * sin(a), .125), (0, 0, a))
    for k in range(4):
        a = TAU * (k + .5) / 4
        plate("lug", rrect(.5, .24, .1), (), .12, .02, metal("rhodium", "straight"), gim, (1.95 * cos(a), 1.95 * sin(a), -.03), (0, 0, a))
        screw("ls%d" % k, .075, parent=empty("lsp", gim, (2.03 * cos(a), 2.03 * sin(a), .09)))
    # + and - plaques
    arm, wd = .17, .06
    plus = [(wd, wd), (arm, wd), (arm, -wd), (wd, -wd), (wd, -arm), (-wd, -arm), (-wd, -wd), (-arm, -wd), (-arm, wd), (-wd, wd), (-wd, arm), (wd, arm)]
    amber, cool = glow("plus", (1, .22, .015), 0), glow("minus", (.03, .20, 1), 0)
    sp = empty("plus"); plate("pl", plus, (), .09, .018, amber, sp, (0, 0, 0), FR)
    sm = empty("minus"); plate("mi", rrect(.36, .12, .02), (), .09, .018, cool, sm, (0, 0, 0), FR)
    # field hand: a blued sword hand behind the molecule
    hand = empty("hand", None, (0, .75, 0))
    sword = [(0, 2.45), (.13, 1.75), (.05, .5), (.05, .2)] + [(.16 * cos(a), .16 * sin(a)) for a in np.linspace(.9, -pi - .9, 30)][0:0] + [(.05, -.9), (.13, -1.5), (0, -1.75), (-.13, -1.5), (-.05, -.9), (-.05, .2), (-.05, .5), (-.13, 1.75)]
    plate("sw", sword[::-1], (), .05, .02, blued(), hand, (0, 0, 0), FR)
    lathe("hb", [(.05, 0), (.22, 0), (.22, .08), (.16, .11), (.05, .11)], metal("gold", "radial"), 64, True, hand, (0, 0, 0), FR)
    # the crowd
    rnd = random.Random(11)
    crowd = []
    for iz in range(-5, 6):
        for ix in range(-3, 4):
            x, z = (ix + .5 * (iz % 2)) * 2.15, iz * 1.9
            if ix == 0 and iz == 0 or abs(x) > 7:
                continue
            p = Vector((x + rnd.uniform(-.22, .22), rnd.uniform(-.5, 2.6) + .3, z + rnd.uniform(-.2, .2)))
            m = molecule("m%d_%d" % (ix, iz), o_me, h_me, None, p)
            crowd.append((m, p, rnd.uniform(.07, .24), rnd.uniform(0, TAU), rnd.uniform(.8, 1.15), rnd.uniform(-.5, .5)))
    c = (0, 0, 0)
    key = area("key", (-5, -6, 5), c, 2.2, 400, (1, .9, .78), 4)
    area("fill", (7, -3, 1), c, 3, 380, (.6, .78, 1), 8)
    area("side", (-7, 1, -2), c, 3, 420, (1, .72, .5), 7)
    back = area("back", (2, 7, 5), c, 4, 420, (.75, .86, 1))
    warm = area("warm", (0, 7, -6), c, 8, 0, (1, .20, .02))
    warm2 = area("warm2", (-4, -7, -6), c, 5, 0, (1, .22, .03))
    bd, bm = backdrop((0, 16, 0), 13, (1, .33, .09), .22)
    cam = camera(70, 1.5)
    t_hand, t_osc, t_pull, t_heat = W["alan"] - .5, W["alan"] + .15, 33.1, W["carpiyor"]
    ph = [0]                                                # phase of the field: it speeds up
    dt = 1 / (FPS * 4)
    for i in range(int((f0 + n) * 4 - t_osc * FPS * 4) + 400):
        tt = t_osc + i * dt
        ph.append(ph[-1] + TAU * dt * lerp(.45, 1.9, ss(t_osc + .4, W["milyar"], tt)))

    def swing(tt, a=1.25):
        if tt <= t_osc:
            return 0.0
        return a * ss(t_osc, t_osc + .6, tt) * sin(ph[min(len(ph) - 1, int((tt - t_osc) / dt))])

    lagged = lambda tt, d: sum(swing(tt - d * k) for k in (.6, .8, 1, 1.2, 1.4)) / 5
    for f in range(n):
        t = (f0 + f) / FPS
        rec.f = f
        pull = sss(t_pull, t_pull + 2.3, t)
        heat = ss(t_heat, W["isi"] + .5, t)
        agit = ss(35.2, W["carpiyor"], t)
        # hero drops in on "Su!"
        h = W["su"]
        off = fly(t, h, (0, -.6, 4.6), 1.5)
        a = lagged(t, .13)
        pre = 2.4 * ss(0, 1, (h - t) / 1.4) + .10 * sin(1.3 * t) * (1 - ss(t_osc - .3, t_osc, t)) * ss(h, h + .8, t)
        jx = .16 * agit * sin(9.1 * t) * (1 + .5 * heat)
        jz = .14 * agit * sin(11.3 * t + 1)
        rec.obj(hero, loc=off + Vector((jx, 0, jz)), rot=(0, a + pre, .25 * sin(.9 * t) * (1 - ss(27, 28.4, t)) + .5 * agit * sin(7 * t)))
        for s, when, r, mat in ((sp, W["arti"], .98, amber), (sm, W["eksi"], -1.14, cool)):
            u = t - when + .08
            k = (1 - exp(-9 * u) * cos(16 * u)) if u > 0 else 0
            ang = a + pre
            out = k * (1 - ss(t_pull + .1, t_pull + .7, t))
            rec.obj(s, loc=Vector((sin(ang) * r, -.72, cos(ang) * r)), scale=max(0, out) * 1.1)
            rec.set(mat, GLOW, 1.2 * clamp(k) + 1.5 * exp(-5 * max(0, u)) * (u > 0))
        rec.obj(gim, loc=Vector((0, .25 + 9 * sss(t_pull, t_pull + 1.6, t), 0)) + fly(t, 22.65, (0, 1.6, -3.2), 1.3), rot=Euler((pi / 2, .15 * sin(.5 * t) + .8 * ss(0, 1, (22.65 - t)), 0)))
        rec.obj(hand, loc=Vector((0, .75 + 8.5 * sss(t_pull, t_pull + 1.6, t), 0)) + fly(t, t_hand, (-5.5, 1.5, 0), 1.0), rot=(0, swing(t) - 2.0 * ss(0, 1, (t_hand - t) / .9), 0))
        for m, p, lag, w, sp_, tilt in crowd:
            a = lagged(t, lag) * sp_ + .25 * sin(.7 * t + w) * (1 - ss(t_osc, t_osc + 1, t))
            j = agit * (.13 + .15 * heat)
            d = Vector((j * sin(8.3 * t * sp_ + w), j * .6 * sin(6.1 * t + 2 * w), j * sin(10.1 * t * sp_ + 2.3 * w)))
            drift = Vector((.10 * sin(.6 * t + w), 0, .12 * sin(.5 * t + 2 * w)))
            rec.obj(m, loc=Vector((p.x * lerp(1.25, 1, pull), p.y + 7.5 * (1 - pull), p.z * lerp(1.25, 1, pull))) + d + drift, rot=(tilt * .5, a, tilt + .6 * j * sin(7.7 * t + w)))
        rec.set(warm.data, "energy", 520 * heat)
        rec.set(warm2.data, "energy", 70 * heat)
        rec.set(back.data, "energy", lerp(420, 200, heat))
        rec.set(bm, GLOW, lerp(.20, .75, heat))
        rec.set(rub, GLOW, lerp(.02, .10, heat))
        rec.obj(key, loc=(lerp(-6, 0, sss(22, 33, t)), -6, 5))
        k = sss(21.6, 27.5, t)
        k3 = sss(27.5, 31, t)
        dist = lerp(lerp(lerp(12.5, 8.1, k), 11.4, k3), 19.5, pull) - 1.5 * ss(36, 39.9, t)
        eye = orbit((0, 0, 0), lerp(lerp(-20, 12, sss(22, 32.5, t)), -14, sss(32.5, 39.9, t)), lerp(10, 2, k) + 7 * pull, dist)
        aim(rec, cam, eye, (0, 0, .05), (0, -.45 * (1 - pull), 0))
    rec.write()


# ================================================================== how deep the waves go
def section_mat(size):
    N = NT("section")
    p = N.p
    x, y, z = N.xyz(N.pos())
    q = N.comb(N.math("DIVIDE", x, size[0]), 0, N.math("DIVIDE", z, size[2]))
    ln = N.n("VectorMath", operation="LENGTH")
    N.put(ln.inputs[0], q)
    wob = N.math("MULTIPLY", N.math("SUBTRACT", N.noise(N.pos(), 1.6, 3), .5), .16)
    d = N.math("SUBTRACT", 1.0, N.math("ADD", ln.outputs["Value"], wob))          # 0 at the skin, 1 in the middle
    shell, core = N.val("shell", 0.0), N.val("core", 0.0)
    h1 = N.math("MULTIPLY", N.remap(d, -.02, .36, 1, 0), shell)
    edge = N.math("MULTIPLY_ADD", core, 1.35, .05)
    h2 = N.math("MULTIPLY", N.remap(N.math("SUBTRACT", d, edge), -.5, .0, 1, 0), N.math("MULTIPLY", core, .58))
    h = N.math("MAXIMUM", h1, h2)
    cell = N.n("TexVoronoi"); N.put(cell.inputs["Vector"], N.pos()); cell.inputs["Scale"].default_value = 26
    grain = N.remap(cell.outputs[0], .0, .6, .74, 1.10)
    fib = N.noise(N.pos(), 7, 6, .65)
    raw = N.mix(fib, (.34, .25, .10), (.50, .40, .19))
    done = N.mix(fib, (.50, .20, .03), (.72, .36, .07))
    rim = N.remap(d, .0, .05, 0, 1)
    col = N.mix(rim, (.30, .14, .05), N.mix(h, raw, done))
    # the ring every cut potato shows, and pale streaks towards the middle
    ring_ = N.math("MULTIPLY", N.remap(N.math("ABSOLUTE", N.math("SUBTRACT", d, .13)), 0, .028, 1, 0), N.remap(N.noise(N.pos(), 4.5, 3), .3, .6, .25, .85))
    col = N.mix(N.math("MULTIPLY", ring_, .55), col, (.20, .12, .035))
    streak = N.remap(N.noise(N.pos(), 3.1, 7, .72), .50, .68, 0, .42)
    col = N.mix(N.math("MULTIPLY", streak, N.remap(d, .15, .4, 0, 1)), col, (.66, .54, .30))
    mx = N.n("Mix", data_type="RGBA", blend_type="MULTIPLY"); mx.inputs[0].default_value = 1
    N.put(mx.inputs[6], col); N.put(mx.inputs[7], N.comb(grain, grain, grain))
    N.put(p.inputs["Base Color"], mx.outputs[2])
    p.inputs["Roughness"].default_value = .42
    p.inputs["Subsurface Weight"].default_value, p.inputs["Subsurface Scale"].default_value = .15, .08
    N.put(p.inputs["Normal"], N.bump(N.math("ADD", N.math("MULTIPLY", cell.outputs[0], .5), fib), .6, .03))
    N.put(p.inputs["Emission Color"], N.mix(h, (.8, .03, .0), (1, .20, .01)))
    N.put(p.inputs["Emission Strength"], N.math("MULTIPLY", N.math("POWER", h, 1.5), .80))
    return N.m


def shot_depth(n, f0):
    rec = Rec(n)
    FR = (pi / 2, 0, 0)
    size = (2.05, 1.5, 1.45)
    sk = skin()
    me = potato_mesh("half", size, 3, [sk.m, section_mat(size)], 128, True)
    sec = me.materials[1]
    sk2 = potato_mesh("halfb", size, 3, [sk.m, section_mat(size)], 128, True)
    TILT = (0, radians(66), 0)
    pot = inst("pot", me, None, (0, 0, 0), TILT)
    lid = empty("lid")
    lp = inst("lidp", sk2, lid, (0, 0, 0), TILT)
    lp.scale = (1, -1, 1)
    # graduated ring with claws
    R = 2.62
    ring = empty("ring", None, (0, .35, 0), FR)
    lathe("rg", [(R - .16, 0), (R - .16, .14), (R - .10, .2), (R + .10, .2), (R + .16, .14), (R + .16, 0)], metal("rose", "radial", .6), 200, True, ring)
    plate("rg2", gear_outline(160, R + .15, .05, 3), (), .08, .02, metal("dark", "perlage", .7), ring)
    for k in range(120):
        a = TAU * k / 120
        b = k % 10 == 0
        plate("tk", rrect(.13 if b else .07, .03 if b else .014, .004), (), .02, .004, blued() if b else metal("dark"), ring, (R * cos(a), R * sin(a), .195), (0, 0, a))
    claws = []
    for k, deg in enumerate((38, 142, 218, 322)):
        a = radians(deg)
        reach = {38: 1.62, 142: 1.50, 218: 1.62, 322: 1.50}[deg]
        e = empty("claw", ring, rot=(0, 0, a))
        plate("cl", [(R + .28, .13), (reach + .35, .09), (reach, .045), (reach, -.045), (reach + .35, -.09), (R + .28, -.13)], (), .09, .025, metal("rhodium", "straight"), e, (0, 0, .2))
        lathe("pad", [(.0001, 0), (.09, 0), (.09, .1), (.05, .14), (.0001, .14)], ruby(name="rb%d" % k), 32, parent=e, loc=(reach + .03, 0, .24), rot=(0, -pi / 2, 0))
        claws.append((e, screw("cs%d" % k, .10, parent=empty("csp", e, (R, 0, .29)))))
    # depth gauge: a rail from the skin towards the middle, with a ruby slider
    xs = 1.40                                                # skin on the right at z = zg
    zg = -.12
    gauge = empty("gauge", None, (0, -.22, zg - .42))
    plate("rail", rrect(1.75, .17, .04, cx=.90), (), .05, .015, metal("steel", "straight"), gauge, (0, 0, 0), FR)
    for k in range(17):
        b = k % 4 == 0
        plate("gt", rrect(.02 if b else .011, .13 if b else .07, .003), (), .015, .003, metal("gold"), gauge, (xs - k * .085, -.048, .0 if b else .025), FR)
    sl = empty("slider", gauge)
    plate("sb", rrect(.17, .30, .04), (), .07, .02, metal("gold", "satin"), sl, (0, -.055, 0), FR)
    lathe("sj", [(.0001, .07), (.04, .065), (.06, .03), (.06, 0)], ruby(.5, "rslide"), 40, parent=sl, loc=(0, -.12, -.03), rot=FR)
    plate("sn", [(-.022, 0), (.022, 0), (.006, .46), (-.006, .46)], (), .03, .006, blued(), sl, (0, -.06, .14), FR)
    # waves from all round
    bm_ = ball_mesh("bead", .040, glow("amber", (1, .17, .006), 1.5), 16)
    rays = []
    from mathutils import Matrix as Mx
    for k in range(12):
        a = TAU * (k + .5) / 12
        ca, sa = cos(a), sin(a)
        # radius of the tilted ellipse in this direction
        th = radians(66)
        lx, lz = ca * cos(th) - sa * sin(th), ca * sin(th) + sa * cos(th)
        rs = 1 / sqrt((lx / size[0]) ** 2 + (lz / size[2]) ** 2)
        rays.append((a, rs, beads(34, bm_, "r%d_" % k)))
    c = (0, 0, 0)
    key = area("key", (-5, -7, 5), c, 3, 620, (1, .9, .78), 5)
    area("fill", (6, -6, 0), c, 3, 210, (.64, .8, 1), 6)
    area("rim", (3, 6, 6), c, 3, 800, (1, .62, .32))
    area("rim2", (-5, 5, -3), c, 3, 420, (.7, .82, 1))
    backdrop((0, 14, 0), 10, (1, .33, .09), .28)
    cam = camera(70, 2.4)
    SP, GAP = 1.5, .10
    w0 = W["icten"] + .55
    for f in range(n):
        t = (f0 + f) / FPS
        rec.f = f
        u = t - f0 / FPS
        op = sss(.55, 2.1, u)
        rec.obj(pot, loc=(0, 0, .02 * dip(u, [.3], 3)))
        rec.obj(lid, loc=(5.4 * op ** 1.3, -1.6 * ss(0, .5, op), .9 * op), rot=(0, .35 * op, 1.5 * op))
        rec.obj(ring, loc=Vector((0, .35, 0)) + fly(u, .3, (0, 2.2, 0), .9), rot=Euler((pi / 2, 0, 0)).to_quaternion() @ Quaternion((0, 0, 1), .0))
        for i, (e, s) in enumerate(claws):
            h = .55 + .1 * i
            q = clamp((h - u) / .7)
            a = radians((38, 142, 218, 322)[i])
            rec.obj(e, loc=(1.3 * q ** 1.6 * cos(a), 1.3 * q ** 1.6 * sin(a), 0))
            th = 1 - (1 - clamp((u - h) / .5)) ** 2
            rec.obj(s, loc=(0, 0, .2 * (1 - th)), rot=(0, 0, -TAU * 2 * th + i))
        stop = ss(W["yayil"] - .6, W["yayil"] + .6, t)
        for a, rs, bs in rays:
            for i, b in enumerate(bs):
                s = (i * GAP + SP * t) % (len(bs) * GAP)
                r = rs + 2.45 - s
                dep = max(0, rs - r)
                x = .075 * sin(8 * (s - SP * t) + a) * exp(-3.4 * dep)
                sz = exp(-4.2 * dep) if dep < .85 else 0
                sz *= ss(0, .3, s) * ss(w0, w0 + .3, t - (2.45 - s) * -.0 - max(0, s) / SP * .8) * (1 - .0 * stop)
                sz *= ss(.85, .7, dep)
                rec.obj(b, loc=(r * cos(a) - x * sin(a), -.10, r * sin(a) + x * cos(a)), scale=sz)
        rec.set(sec, 'nodes["shell"].outputs[0].default_value', .95 * ss(w0 + 1.5, w0 + 3.1, t))
        rec.set(sec, 'nodes["core"].outputs[0].default_value', ss(W["orta"] + .2, W["bitis"] - 9.9, t))
        gk = fly(t, 43.3, (4.2, -.6, 0), 1.0)
        rec.obj(gauge, loc=Vector((0, -.22, zg - .42)) + gk)
        rec.obj(sl, loc=(xs - .52 * sss(W["derine"] - .9, W["derine"] + .45, t) - .012 * sin(9 * t) * exp(-3 * max(0, t - 45.5)) * (t > 45.5), 0, 0))
        rec.obj(key, loc=(lerp(-6, 1.5, sss(0, 9.2, u)), -7, 5))
        k, k2 = sss(0, 3.4, u), sss(5.6, 9.6, u)
        eye = orbit((0, 0, 0), lerp(lerp(-24, 5, k), 12, k2), lerp(12, 3, k), lerp(lerp(14.6, 13.8, k), 12.2, k2))
        aim(rec, cam, eye, (0, 0, 0), (0, -.1, 0))
    rec.write()


# ================================================================== why the plate turns
def shot_turntable(n, f0):
    rec = Rec(n)
    root = empty("root")
    rub = ruby()
    R, T = 2.25, 90
    M = R / T
    tray = empty("tray", root, (0, 0, .55))
    holes = [circle(.17, 32, 1.98 * cos(TAU * k / 18), 1.98 * sin(TAU * k / 18)) for k in range(18)]
    plate("pl", gear_outline(T, R, TAU * M * .62), holes, .12, .025, metal("rhodium", "radial", .55), tray)
    torus("lip", 1.74, .035, metal("rose", "radial"), tray, (0, 0, .125))
    lathe("hub", [(.0001, .2), (.16, .19), (.24, .15), (.26, .11)], metal("gold", "radial"), parent=tray)
    jewel("hj", .10, tray, (0, 0, .19), rub)
    plate("bed", rrect(24, 24, .3), (), .16, .03, metal("steel", "perlage", .42), root, (0, 0, -.28))
    pitch = lambda TT: M * TT * (1 + TAU / TT * .62 * .5)
    gs, prev, rots = [], (0, 0, T), []
    for nm, TT, ang, mt, sp, z, src in (("a", 30, -72, "rose", 5, .55, 0), ("b", 20, -130, "gold", 4, .55, 0), ("c", 34, 75, "rose", 5, .55, 0), ("d", 18, 118, "gold", 4, .55, 0)):
        d = pitch(T) + pitch(TT) + .006
        a = radians(ang)
        x, y = d * cos(a), d * sin(a)
        g = gear("g" + nm, TT, M * TT, .12, metal(mt, "radial"), root, (x, y, z), sp, .24 if TT > 22 else .3, jewel_mat=rub)
        lathe("ps" + nm, [(.09, -.7), (.09, .05), (.0001, .05)], metal("steel"), 32, parent=root, loc=(x, y, z))
        gs.append((g, TT, a))
    for sx, sy in ((-1.75, -3.35), (1.9, -3.5), (-1.8, 3.3), (1.85, 3.3)):
        screw("sc", .15, parent=empty("scp", root, (sx, sy, -.12)))
    # four potatoes, each with its own warmth
    pots, field = [], [(radians(a), 1.12) for a in (-62, 118)]
    for k in range(4):
        sk = skin("skin%d" % k)
        h = sk.val("glow", 0.0)
        nz = sk.remap(sk.noise(sk.pos(), 2.4, 4), .30, .66, .25, 1)
        sk.p.inputs["Emission Color"].default_value = (1, .13, .008, 1)
        sk.put(sk.p.inputs["Emission Strength"], sk.math("MULTIPLY", h, nz))
        a = TAU * k / 4 + radians(28)
        o = inst("p%d" % k, potato_mesh("p%d" % k, (.56, .42, .38), 3 + 2 * k, sk.m, 72), tray, (1.08 * cos(a), 1.08 * sin(a), .46), (0, 0, a + 1.1 + .4 * k))
        pots.append((sk.m, a, [0.0]))
    # the two hot spots: standing waves, fixed in space
    bm = ball_mesh("bead", .036, glow("amber", (1, .17, .006), 1.5), 16)
    cols, lights = [], []
    for j, (a, r) in enumerate(field):
        cols.append((Vector((r * cos(a), r * sin(a), 0)), beads(46, bm, "s%d_" % j)))
        l = area("spot%d" % j, (r * cos(a), r * sin(a), 3.6), (r * cos(a), r * sin(a), .6), .25, 0, (1, .42, .10))
        l.data.spread = radians(42)
        lights.append(l)
    c = (0, 0, .5)
    key = area("key", (3, 7.5, 7), c, 5, 900, (1, .88, .74), 3)
    area("fill", (-7, -2, 5), c, 3, 300, (.66, .8, 1), 6)
    area("front", (4, -7, 4), c, 2.5, 260, (1, .8, .6))
    backdrop((0, 16, -3), 10, (1, .33, .09), .3, (0, -1, .5))
    cam = camera(70, 2.0)
    go = W["donuyor"] - .35
    w = 1.9
    near = lambda a, t: sum(exp(-((((a - b + pi) % TAU) - pi) / .55) ** 2) for b, _ in field)
    for f in range(n):
        t = (f0 + f) / FPS
        rec.f = f
        u = t - f0 / FPS
        rot = .035 * sin(2 * u) * 0 + spin_of(t, go, w, .35)
        rec.obj(tray, rot=(0, 0, rot))
        for g, TT, a in gs:
            rec.obj(g, rot=(0, 0, mesh_rot(rot, T, TT, a)))
        up = ss(.1, .9, u)
        for m, a, h in pots:
            h[0] += (near(a + rot, t) * (1.35 - h[0]) * 1.5 - .10 * h[0]) / FPS * up
            rec.set(m, GLOW, .32 * h[0])
        for l in lights:
            rec.set(l.data, "energy", 42 * up)
        for c0, b1 in cols:
            for i in range(46):
                z = 1.15 + i * .072
                A = .17 * sin((z - 1.0) * 4.3) * cos(10 * t)
                s = up * ss(1.1, 1.3, z) * ss(4.4, 3.6, z)
                rec.obj(b1[i], loc=c0 + Vector((A, 0, z)), scale=s)
        rec.obj(key, loc=(lerp(4, -2, sss(0, 4.2, u)), 7.5, 7))
        k = sss(-.4, 4.5, u)
        eye = orbit((0, 0, .6), lerp(-22, 16, k), lerp(44, 52, k), lerp(14.0, 12.4, k))
        aim(rec, cam, eye, (0, 0, .85), (0, -1.0, .9))
    rec.write()


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    for name in args or list(TL.SHOTS):
        for d in (bpy.data.meshes, bpy.data.materials, bpy.data.actions, bpy.data.lights, bpy.data.cameras, bpy.data.worlds):
            for x in list(d):
                d.remove(x)
        import lib
        lib._cache.clear()
        f0, n = TL.SHOTS[name]
        start(n)
        globals()["shot_" + name](n, f0)
        save(name)
