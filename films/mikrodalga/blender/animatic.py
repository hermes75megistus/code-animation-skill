"""python animatic.py <shot> <step> <pct> <samples> [part/parts]: frames to /tmp/an/f_NNNN.png in film numbering"""
import sys, os, bpy
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import timeline as T
shot, step, pct, smp = sys.argv[1], *map(int, sys.argv[2:5])
f0, n = T.SHOTS[shot]
bpy.ops.wm.open_mainfile(filepath=H + "/build/%s.blend" % shot)
sc = bpy.context.scene
sc.cycles.device = "CPU"; sc.cycles.samples = smp; sc.cycles.adaptive_threshold = .1; sc.render.resolution_percentage = pct
sc.cycles.denoising_quality = "FAST" if hasattr(sc.cycles, "denoising_quality") else None
sc.render.threads_mode = "FIXED"; sc.render.threads = 2
for g in range(f0, f0 + n):
    p = "/tmp/an/f_%04d.png" % g
    if g % step or os.path.exists(p): continue
    sc.frame_set(g - f0 + 1); sc.render.filepath = p; bpy.ops.render.render(write_still=True)
