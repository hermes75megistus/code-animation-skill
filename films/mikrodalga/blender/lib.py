"""Shared tools: materials, shapes, the key recorder, light and render settings."""
import os
import random
from math import cos, exp, pi, radians, sin, sqrt, atan2

import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector

FPS = 30
TAU = 2 * pi


# ------------------------------------------------------------------ easing
def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def ss(a, b, x):
    x = clamp((x - a) / (b - a))
    return x * x * (3 - 2 * x)


def sss(a, b, x):
    x = clamp((x - a) / (b - a))
    return x * x * x * (x * (6 * x - 15) + 10)


def lerp(a, b, k):
    return a + (b - a) * k


def land(t, hit, drop, fall=.75):
    """height above the seat: falls in, touches at `hit`, dips, rebounds, settles"""
    if t < hit:
        u = clamp((hit - t) / fall)
        return drop * (u ** 1.9)
    u = t - hit
    return -.035 * exp(-9 * u) * sin(30 * u)


def dip(t, hits, amp=.02):
    return -sum(amp * exp(-7 * (t - h)) * sin(24 * (t - h)) for h in hits if t > h)


# ------------------------------------------------------------------ recorder
class Rec:
    """collects one value per frame for any property and writes linear keys in one go"""

    def __init__(self, n):
        self.n, self.d, self.f = n, {}, 0

    def set(self, block, path, value, owner=None):
        """block: the ID that owns the animation. path: rna path from it."""
        if isinstance(block, bpy.types.Material):
            block = block.node_tree                     # node values belong to the tree
        v = tuple(value) if hasattr(value, "__len__") else (value,)
        k = (block, path)
        if k not in self.d:
            self.d[k] = np.zeros((self.n, len(v)))
            for i in range(self.f):
                self.d[k][i] = v
        self.d[k][self.f] = v

    def obj(self, o, loc=None, rot=None, scale=None, hide=None):
        if loc is not None:
            self.set(o, "location", loc)
        if rot is not None:
            if isinstance(rot, Quaternion):
                o.rotation_mode = "QUATERNION"
                k = (o, "rotation_quaternion")
                if k in self.d and self.f and np.dot(self.d[k][self.f - 1], rot) < 0:
                    rot = -rot
                self.set(o, "rotation_quaternion", rot)
            else:
                self.set(o, "rotation_euler", rot)
        if scale is not None:
            self.set(o, "scale", (scale,) * 3 if not hasattr(scale, "__len__") else scale)
        if hide is not None:
            self.set(o, "hide_render", float(hide))

    def write(self):
        fr = np.arange(1, self.n + 1, dtype=np.float32)
        for (block, path), a in self.d.items():
            if np.ptp(a, axis=0).max() < 1e-7:
                self._static(block, path, a[0])
                continue
            ad = block.animation_data_create()
            if ad.action is None:
                ad.action = bpy.data.actions.new(block.name)
            for i in range(a.shape[1]):
                scalar = a.shape[1] == 1
                fc = ad.action.fcurve_ensure_for_datablock(block, path, index=0 if scalar else i)
                fc.keyframe_points.add(self.n)
                co = np.empty(self.n * 2, np.float32)
                co[0::2], co[1::2] = fr, a[:, i]
                fc.keyframe_points.foreach_set("co", co)
                mode = 0 if path == "hide_render" else 1
                fc.keyframe_points.foreach_set("interpolation", [mode] * self.n)
                fc.update()

    def _static(self, block, path, v):
        if path == "hide_render":
            block.hide_render = v[0] > .5
        elif path.startswith("nodes["):
            block.path_resolve(path.rsplit(".", 1)[0]).default_value = v[0] if len(v) == 1 else v
        else:
            head, _, tail = path.rpartition(".")
            tgt = block.path_resolve(head) if head else block
            setattr(tgt, tail, v[0] if len(v) == 1 else v)


# ------------------------------------------------------------------ materials
class NT:
    def __init__(self, name):
        self.m = bpy.data.materials.new(name)
        self.m.use_nodes = True
        self.t = self.m.node_tree
        self.p = self.t.nodes["Principled BSDF"]

    def n(self, kind, **kw):
        x = self.t.nodes.new("ShaderNode" + kind)
        for k, v in kw.items():
            setattr(x, k, v)
        return x

    def val(self, name, v):
        x = self.n("Value")
        x.name = name
        x.outputs[0].default_value = v
        return x.outputs[0]

    def put(self, sock, v):
        if hasattr(v, "links") or isinstance(v, bpy.types.NodeSocket):
            self.t.links.new(v, sock)
        else:
            sock.default_value = v

    def math(self, op, a, b=0.0, c=0.0):
        x = self.n("Math", operation=op)
        for s, v in zip(x.inputs, (a, b, c)):
            self.put(s, v)
        return x.outputs[0]

    def remap(self, v, a, b, c, d, smooth=True):
        x = self.n("MapRange", interpolation_type="SMOOTHSTEP" if smooth else "LINEAR")
        for s, w in zip(x.inputs, (v, a, b, c, d)):
            self.put(s, w)
        return x.outputs[0]

    def mix(self, k, a, b):
        x = self.n("Mix", data_type="RGBA")
        self.put(x.inputs[0], k)
        self.put(x.inputs[6], a if not isinstance(a, tuple) else (*a[:3], 1))
        self.put(x.inputs[7], b if not isinstance(b, tuple) else (*b[:3], 1))
        return x.outputs[2]

    def pos(self, which="Object"):
        return self.n("TexCoord").outputs[which]

    def noise(self, vec, scale, detail=3, rough=.5):
        x = self.n("TexNoise")
        self.put(x.inputs["Vector"], vec)
        x.inputs["Scale"].default_value, x.inputs["Detail"].default_value = scale, detail
        x.inputs["Roughness"].default_value = rough
        return x.outputs[0]

    def xyz(self, vec):
        x = self.n("SeparateXYZ")
        self.put(x.inputs[0], vec)
        return x.outputs

    def comb(self, x, y, z):
        c = self.n("CombineXYZ")
        for s, v in zip(c.inputs, (x, y, z)):
            self.put(s, v)
        return c.outputs[0]

    def bump(self, h, strength, dist, normal=None):
        b = self.n("Bump")
        b.inputs["Strength"].default_value, b.inputs["Distance"].default_value = strength, dist
        self.put(b.inputs["Height"], h)
        if normal:
            self.put(b.inputs["Normal"], normal)
        return b.outputs[0]


METAL = dict(
    rhodium=((.74, .735, .72), .20),
    rose=((.86, .365, .175), .22),
    gold=((.90, .60, .24), .20),
    steel=((.17, .175, .19), .24),
    dark=((.055, .057, .065), .30),
)
_cache = {}


def metal(kind, finish="satin", scale=1.0):
    """finish: satin | radial (sunburst/lathe) | straight | perlage | stripes"""
    key = (kind, finish, scale)
    if key in _cache:
        return _cache[key]
    N = NT("%s_%s" % (kind, finish))
    col, rough = METAL[kind]
    p = N.p
    p.inputs["Metallic"].default_value = 1
    obj = N.pos()
    big = N.noise(obj, 1.7 * scale, 4)
    N.put(p.inputs["Base Color"], N.mix(big, tuple(c * .95 for c in col), tuple(min(1, c * 1.03) for c in col)))
    smudge = N.remap(N.noise(obj, 5 * scale, 5, .65), .25, .75, rough - .03, rough + .06)
    N.put(p.inputs["Roughness"], smudge)
    x, y, z = N.xyz(obj)
    if finish == "satin":
        g = N.noise(obj, 90 * scale, 2)
        N.put(p.inputs["Normal"], N.bump(g, .06, .01))
    elif finish == "radial":
        r = N.math("SQRT", N.math("ADD", N.math("MULTIPLY", x, x), N.math("MULTIPLY", y, y)))
        g = N.noise(N.comb(N.math("MULTIPLY", r, 60 * scale), N.math("MULTIPLY", z, 60 * scale), 0), 1.0, 3)
        N.put(p.inputs["Normal"], N.bump(g, .16, .012))
        p.inputs["Anisotropic"].default_value = .75
        tg = N.n("Tangent", direction_type="RADIAL", axis="Z")
        N.put(p.inputs["Tangent"], tg.outputs[0])
    elif finish == "straight":
        g = N.noise(N.comb(N.math("MULTIPLY", x, 1.2), N.math("MULTIPLY", y, 1.2), N.math("MULTIPLY", z, 70 * scale)), 1.0, 3)
        N.put(p.inputs["Normal"], N.bump(g, .16, .012))
    elif finish == "perlage":
        s = 3.3 * scale
        # two offset grids of brushed discs, the later one overlaps the earlier
        def disc(ox, oy):
            u = N.math("SUBTRACT", N.math("FRACT", N.math("MULTIPLY_ADD", x, s, ox)), .5)
            v = N.math("SUBTRACT", N.math("FRACT", N.math("MULTIPLY_ADD", y, s, oy)), .5)
            return N.math("SQRT", N.math("ADD", N.math("MULTIPLY", u, u), N.math("MULTIPLY", v, v)))
        d1, d2 = disc(0, 0), disc(.5, .5)
        top = N.math("LESS_THAN", d2, .5)
        d = N.math("ADD", N.math("MULTIPLY", d2, top), N.math("MULTIPLY", N.math("ADD", d1, .37), N.math("SUBTRACT", 1, top)))
        rings = N.math("MULTIPLY", N.math("SINE", N.math("MULTIPLY", d, 95)), .09)
        h = N.math("ADD", rings, N.math("MULTIPLY", d, 1.5))
        N.put(p.inputs["Normal"], N.bump(h, .22, .03))
    elif finish == "stripes":
        # Geneva stripes: shallow overlapping waves with fine arcs
        w = 2.6 * scale
        f = N.math("FRACT", N.math("MULTIPLY", N.math("ADD", x, N.math("MULTIPLY", y, .35)), w))
        arcs = N.noise(N.comb(N.math("MULTIPLY", N.math("ADD", y, N.math("MULTIPLY", N.math("MULTIPLY", f, f), .16)), 80), N.math("MULTIPLY", x, 1.5), 0), 1, 2)
        h = N.math("ADD", N.math("MULTIPLY", N.math("POWER", f, 1.6), 1.0), N.math("MULTIPLY", arcs, .10))
        N.put(p.inputs["Normal"], N.bump(h, .30, .05))
    _cache[key] = N.m
    return N.m


def blued():
    if "blued" in _cache:
        return _cache["blued"]
    N = NT("blued")
    p = N.p
    p.inputs["Metallic"].default_value, p.inputs["Roughness"].default_value = 1, .17
    lw = N.n("LayerWeight")
    lw.inputs[0].default_value = .35
    N.put(p.inputs["Base Color"], N.mix(lw.outputs[1], (.008, .022, .20), (.10, .022, .24)))
    p.inputs["Coat Weight"].default_value, p.inputs["Coat Roughness"].default_value = .6, .08
    N.put(p.inputs["Normal"], N.bump(N.noise(N.pos(), 60, 2), .05, .01))
    _cache["blued"] = N.m
    return N.m


def ruby(glow=.0, name="ruby", col=(.80, .012, .03)):
    N = NT(name)
    p = N.p
    p.inputs["Base Color"].default_value = (*col, 1)
    p.inputs["Transmission Weight"].default_value = .94
    p.inputs["IOR"].default_value = 1.76
    p.inputs["Roughness"].default_value = .05
    p.inputs["Emission Color"].default_value = (.9, .02, .015, 1)
    N.put(p.inputs["Emission Strength"], N.val("glow", glow))
    return N.m


def glow(name, col, strength):
    N = NT(name)
    p = N.p
    p.inputs["Base Color"].default_value = (*(c * .5 for c in col), 1)
    p.inputs["Roughness"].default_value = .3
    p.inputs["Emission Color"].default_value = (*col, 1)
    N.put(p.inputs["Emission Strength"], N.val("glow", strength))
    return N.m


GLOW = 'nodes["glow"].outputs[0].default_value'


# ------------------------------------------------------------------ shapes
def link(o, parent=None, loc=(0, 0, 0), rot=(0, 0, 0)):
    bpy.context.scene.collection.objects.link(o)
    o.location, o.rotation_euler = loc, rot
    if parent:
        o.parent = parent
    return o


def empty(name, parent=None, loc=(0, 0, 0), rot=(0, 0, 0)):
    return link(bpy.data.objects.new(name, None), parent, loc, rot)


def smooth(me, ang=32):
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.set_sharp_from_angle(angle=radians(ang))


def circle(r, n=96, cx=0, cy=0):
    return [(cx + r * cos(TAU * i / n), cy + r * sin(TAU * i / n)) for i in range(n)]


def rrect(w, h, r, n=8, cx=0, cy=0):
    pts = []
    for sx, sy, a0 in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
        for i in range(n + 1):
            a = radians(a0 + 90 * i / n)
            pts.append((cx + sx * (w / 2 - r) + r * cos(a), cy + sy * (h / 2 - r) + r * sin(a)))
    return pts


def gear_outline(teeth, r, depth, sub=6):
    """rounded, slightly pointed watch teeth"""
    pts = []
    for i in range(teeth):
        for k in range(sub * 2):
            u = k / (sub * 2)
            a = TAU * (i + u) / teeth
            w = abs(u - .5) * 2                     # 0 at the tip, 1 in the gap
            h = 1 - ss(.42, .72, w) - .18 * w
            pts.append(((r + depth * h) * cos(a), (r + depth * h) * sin(a)))
    return pts


def plate(name, outline, holes=(), th=.1, bev=.012, mat=None, parent=None, loc=(0, 0, 0), rot=(0, 0, 0), ang=32):
    """extrude a 2D outline with holes, chamfer every edge; z runs from 0 to th"""
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions, cu.fill_mode = "2D", "BOTH"
    cu.extrude, cu.bevel_depth, cu.bevel_resolution, cu.offset = max(.0001, th / 2 - bev), bev, 2, -bev
    for pts in [outline, *holes]:
        s = cu.splines.new("POLY")
        s.points.add(len(pts) - 1)
        s.points.foreach_set("co", [c for x, y in pts for c in (x, y, 0, 1)])
        s.use_cyclic_u = True
    tmp = bpy.data.objects.new("tmp", cu)
    bpy.context.scene.collection.objects.link(tmp)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
    bpy.data.objects.remove(tmp)
    me.transform(Matrix.Translation((0, 0, th / 2)))
    me.materials.clear()
    me.materials.append(mat)
    smooth(me, ang)
    return link(bpy.data.objects.new(name, me), parent, loc, rot)


def lathe(name, prof, mat, seg=128, closed=False, parent=None, loc=(0, 0, 0), rot=(0, 0, 0), ang=32):
    k = len(prof)
    v = [(r * cos(TAU * j / seg), r * sin(TAU * j / seg), z) for j in range(seg) for r, z in prof]
    f = [(j * k + i, ((j + 1) % seg) * k + i, ((j + 1) % seg) * k + (i + 1) % k, j * k + (i + 1) % k)
         for j in range(seg) for i in range(k if closed else k - 1)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(v, [], f)
    me.materials.append(mat)
    smooth(me, ang)
    return link(bpy.data.objects.new(name, me), parent, loc, rot)


def torus(name, R, r, mat, parent=None, loc=(0, 0, 0), rot=(0, 0, 0), seg=128, n=20):
    return lathe(name, [(R + r * cos(TAU * i / n), r * sin(TAU * i / n)) for i in range(n)], mat, seg, True, parent, loc, rot, 180)


def ball_mesh(name, r, mat, seg=32):
    k = seg // 2
    prof = [(max(1e-5, r * sin(pi * i / k)), -r * cos(pi * i / k)) for i in range(k + 1)]
    o = lathe(name, prof, mat, seg, ang=180)
    me = o.data
    bpy.data.objects.remove(o)
    return me


def inst(name, me, parent=None, loc=(0, 0, 0), rot=(0, 0, 0), scale=1):
    o = link(bpy.data.objects.new(name, me), parent, loc, rot)
    o.scale = (scale,) * 3
    return o


def tube(name, pts, r, mat, parent=None, n=14, closed=False):
    """sweep a circle along 3D points"""
    P = [Vector(p) for p in pts]
    m = len(P)
    v, up = [], Vector((0, 0, 1))
    for i, p in enumerate(P):
        d = (P[(i + 1) % m] - P[i - 1]) if closed else (P[min(m - 1, i + 1)] - P[max(0, i - 1)])
        d.normalize()
        s = d.cross(up)
        if s.length < 1e-3:
            s = d.cross(Vector((1, 0, 0)))
        s.normalize()
        up = s.cross(d)
        v += [p + r * (cos(TAU * j / n) * s + sin(TAU * j / n) * up) for j in range(n)]
    f = [(i * n + j, i * n + (j + 1) % n, ((i + 1) % m) * n + (j + 1) % n, ((i + 1) % m) * n + j)
         for i in range(m if closed else m - 1) for j in range(n)]
    if not closed:
        f += [tuple(range(n))[::-1], tuple((m - 1) * n + j for j in range(n))]
    me = bpy.data.meshes.new(name)
    me.from_pydata(v, [], f)
    me.materials.append(mat)
    smooth(me, 60)
    return link(bpy.data.objects.new(name, me), parent)


def screw(name, r=.1, mat=None, parent=None, loc=(0, 0, 0)):
    """slotted head with a polished chamfer; origin at the seat"""
    mat = mat or blued()
    e = empty(name, parent, loc)
    sl, n = r * .13, 40
    a0 = math_asin(sl / r)
    halves = []
    for s in (0, pi):
        halves.append([(r * cos(s + a0 + (pi - 2 * a0) * i / n), r * sin(s + a0 + (pi - 2 * a0) * i / n)) for i in range(n + 1)])
    for i, h in enumerate(halves):
        plate(name + "_h%d" % i, h, (), r * .5, r * .09, mat, e, (0, 0, r * .12))
    lathe(name + "_b", [(.0001, 0), (r * .985, 0), (r * .985, r * .2), (.0001, r * .2)], mat, 48, parent=e)
    lathe(name + "_s", [(.0001, -r * 2.4), (r * .42, -r * 2.3), (r * .42, 0)], metal("steel"), 24, parent=e)
    return e


def math_asin(x):
    from math import asin
    return asin(x)


def jewel(name, r, parent, loc, mat, bezel="gold"):
    """ruby bearing in a gold chaton"""
    e = empty(name, parent, loc)
    lathe(name + "_r", [(r * .22, -.0 * r), (r * .9, 0), (r * .92, r * .22), (r * .7, r * .42), (r * .36, r * .36), (r * .22, r * .2)], mat, 48, True, e)
    lathe(name + "_c", [(r * .93, 0), (r * 1.32, 0), (r * 1.32, r * .22), (r * 1.22, r * .32), (r * 1.0, r * .32), (r * .93, r * .25)], metal(bezel, "radial"), 64, True, e)
    return e


def gear(name, teeth, r, th, mat, parent=None, loc=(0, 0, 0), spokes=5, hub=.22, rim=.84, depth=None, jewel_mat=None):
    depth = depth or TAU * r / teeth * .62
    e = empty(name, parent, loc)
    holes = []
    if spokes:
        w = .16                                         # half spoke width / r
        for s in range(spokes):
            a0, a1 = TAU * s / spokes, TAU * (s + 1) / spokes
            pts = []
            ro, ri = r * rim - .0, r * (hub + .09)
            go, gi = w * r * .5 / ro, min(.45 * TAU / spokes, w * r * .5 / ri)
            pts += [(ro * cos(a), ro * sin(a)) for a in np.linspace(a0 + go, a1 - go, 16)]
            pts += [(ri * cos(a), ri * sin(a)) for a in np.linspace(a1 - gi, a0 + gi, 10)]
            holes.append(pts)
    plate(name + "_w", gear_outline(teeth, r, depth), holes, th, min(.014, th * .2), mat, e)
    lathe(name + "_hub", [(r * .07, 0), (r * hub, 0), (r * hub, th * 1.5), (r * hub * .88, th * 1.7), (r * .07, th * 1.7)], metal("rhodium", "radial"), 64, True, e)
    if jewel_mat:
        jewel(name + "_j", r * hub * .6, e, (0, 0, th * 1.7), jewel_mat)
    return e


# ------------------------------------------------------------------ potato
def potato_mesh(name, size=(1.0, .72, .66), seed=3, mat=None, res=96, cut=False):
    """lumpy ellipsoid; cut=True keeps y > 0 and closes it with a flat section"""
    from mathutils import noise
    off = Vector((seed * 7.3, seed * 1.9, 0))
    nu, nv = res * 2, res
    v, f = [], []
    u1 = pi if cut else TAU
    cols = nu // 2 + 1 if cut else nu
    for j in range(nv + 1):
        th = pi * j / nv
        for i in range(cols):
            a = u1 * i / (cols - 1 if cut else cols)
            d = Vector((cos(th), sin(th) * cos(a), sin(th) * sin(a)))
            if cut:
                d = Vector((cos(th), sin(th) * sin(a), sin(th) * cos(a)))
            k = 1 + .10 * noise.noise(d * 1.3 + off) + .035 * noise.noise(d * 3.4 + off)
            v.append((d.x * size[0] * k, d.y * size[1] * k, d.z * size[2] * k))
    for j in range(nv):
        for i in range(cols - 1 if cut else cols):
            i2 = (i + 1) % cols if not cut else i + 1
            f.append((j * cols + i, j * cols + i2, (j + 1) * cols + i2, (j + 1) * cols + i))
    mats = [0] * len(f)
    if cut:
        # section: rings of quads between both cut edges, with its own vertices
        b = len(v)
        m = 48
        for j in range(nv + 1):
            p0, p1 = Vector(v[j * cols]), Vector(v[j * cols + cols - 1])
            for i in range(m + 1):
                q = p0.lerp(p1, i / m)
                v.append((q.x, 0, q.z))
        for j in range(nv):
            for i in range(m):
                f.append((b + j * (m + 1) + i, b + (j + 1) * (m + 1) + i, b + (j + 1) * (m + 1) + i + 1, b + j * (m + 1) + i + 1))
                mats.append(1)
    me = bpy.data.meshes.new(name)
    me.from_pydata(v, [], f)
    for mm in (mat if isinstance(mat, (list, tuple)) else [mat]):
        me.materials.append(mm)
    me.polygons.foreach_set("material_index", mats)
    smooth(me, 50)
    return me


def skin(name="skin"):
    N = NT(name)
    p = N.p
    o = N.pos()
    blotch = N.noise(o, 3.2, 6, .6)
    spots = N.remap(N.noise(o, 21, 4, .6), .60, .70, 0, 1)
    base = N.mix(N.remap(blotch, .32, .68, 0, 1), (.30, .135, .045), (.56, .31, .115))
    N.put(p.inputs["Base Color"], N.mix(N.math("MULTIPLY", spots, .75), base, (.10, .042, .018)))
    N.put(p.inputs["Roughness"], N.remap(blotch, .3, .7, .42, .62))
    p.inputs["Subsurface Weight"].default_value = .08
    p.inputs["Subsurface Scale"].default_value = .05
    h = N.math("ADD", N.noise(o, 26, 6, .65), N.math("MULTIPLY", spots, -.7))
    N.put(p.inputs["Normal"], N.bump(h, .5, .02))
    return N


# ------------------------------------------------------------------ light, camera, render
def area(name, loc, target, size, watts, col=(1, 1, 1), size_y=None):
    l = bpy.data.lights.new(name, "AREA")
    l.size, l.energy, l.color = size, watts, col
    if size_y:
        l.shape, l.size_y = "RECTANGLE", size_y
    o = bpy.data.objects.new(name, l)
    bpy.context.scene.collection.objects.link(o)
    o.location = loc
    o.visible_camera = False
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return o


def backdrop(loc, size, col=(1, .36, .10), strength=.35, facing=(0, -1, 0)):
    """one warm soft glow far behind"""
    N = NT("backglow")
    t = N.t
    for n in list(t.nodes):
        if n.type == "BSDF_PRINCIPLED":
            t.nodes.remove(n)
    x, y, z = N.xyz(N.pos())
    d = N.math("SQRT", N.math("ADD", N.math("MULTIPLY", x, x), N.math("MULTIPLY", y, y)))
    k = N.math("POWER", N.remap(d, 0, 1, 1, 0), 3.0)
    e = N.n("Emission")
    e.inputs[0].default_value = (*col, 1)
    N.put(e.inputs[1], N.math("MULTIPLY", k, N.val("glow", strength)))
    out = next(n for n in t.nodes if n.type == "OUTPUT_MATERIAL")
    t.links.new(e.outputs[0], out.inputs[0])
    me = bpy.data.meshes.new("backdrop")
    me.from_pydata([(-4, -4, 0), (4, -4, 0), (4, 4, 0), (-4, 4, 0)], [], [(0, 1, 2, 3)])
    me.materials.append(N.m)
    o = link(bpy.data.objects.new("backdrop", me), None, loc)
    o.scale = (size, size, size)
    o.rotation_euler = Vector(facing).to_track_quat("Z", "Y").to_euler()
    o.visible_shadow = False
    return o, N.m


def camera(lens=70, fstop=2.0):
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    bpy.context.scene.collection.objects.link(cam)
    bpy.context.scene.camera = cam
    cam.data.sensor_fit, cam.data.sensor_width, cam.data.sensor_height = "VERTICAL", 36, 36
    cam.data.lens = lens
    cam.data.dof.use_dof = True
    cam.data.dof.aperture_fstop = fstop
    cam.data.dof.aperture_blades = 9
    cam.data.clip_end = 500
    return cam


def aim(rec, cam, eye, look, focus, roll=0.0):
    eye, look, focus = Vector(eye), Vector(look), Vector(focus)
    d = look - eye
    q = d.to_track_quat("-Z", "Y")
    if roll:
        q = q @ Quaternion((0, 0, 1), roll)
    rec.obj(cam, eye, q)
    rec.set(cam.data, "dof.focus_distance", (focus - eye).dot(d.normalized()))


def orbit(center, az, el, dist):
    """azimuth 0 looks along +y; degrees"""
    a, e = radians(az), radians(el)
    return Vector(center) + dist * Vector((sin(a) * cos(e), -cos(a) * cos(e), sin(e)))


def start(n):
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    sc.frame_start, sc.frame_end = 1, n
    sc.render.engine = "CYCLES"
    sc.render.resolution_x, sc.render.resolution_y, sc.render.fps = 1080, 1920, FPS
    c = sc.cycles
    c.samples, c.use_adaptive_sampling, c.adaptive_threshold = 128, True, .02
    c.use_denoising, c.denoiser, c.denoising_input_passes = True, "OPENIMAGEDENOISE", "RGB_ALBEDO_NORMAL"
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transmission_bounces = 8, 2, 5, 6
    c.caustics_reflective = c.caustics_refractive = False
    c.sample_clamp_indirect = 6
    sc.render.use_motion_blur, sc.render.motion_blur_shutter = True, .45
    sc.render.use_persistent_data = True
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.render.image_settings.file_format, sc.render.image_settings.color_mode = "PNG", "RGB"
    w = bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (.010, .011, .014, 1)
    return sc


def save(name):
    here = os.path.dirname(os.path.abspath(__file__))
    os.makedirs(os.path.join(here, "build"), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(here, "build", name + ".blend"), compress=True)
    print("saved", name, len(bpy.data.objects), "objects", flush=True)
