"""python preview.py <shot> <times, seconds in shot> <out.jpg> [pct] [samples]: contact sheet on the CPU"""
import sys, os, time, subprocess
import bpy
shot, ts, out = sys.argv[1:4]
pct = int(sys.argv[4]) if len(sys.argv) > 4 else 33
smp = int(sys.argv[5]) if len(sys.argv) > 5 else 24
H = os.path.dirname(os.path.abspath(__file__))
bpy.ops.wm.open_mainfile(filepath=H + "/build/%s.blend" % shot)
sc = bpy.context.scene
sc.cycles.device = "CPU"; sc.cycles.samples = smp; sc.cycles.adaptive_threshold = .05; sc.render.resolution_percentage = pct
fs = []
for s in ts.split(","):
    f = min(sc.frame_end, int(round(float(s) * 30)) + 1)
    sc.frame_set(f); p = "/tmp/pv/%s_%04d.png" % (shot, f); sc.render.filepath = p
    t = time.time(); bpy.ops.render.render(write_still=True); fs.append(p)
    print("F", f, "%.1f" % (time.time() - t), flush=True)
a = []
for p in fs: a += ["-i", p]
n = len(fs)
subprocess.run(["ffmpeg", "-v", "error", "-y", *a, "-filter_complex", "".join("[%d]" % i for i in range(n)) + ("hstack=%d" % n if n > 1 else "null"), "-frames:v", "1", "-q:v", "3", out])
