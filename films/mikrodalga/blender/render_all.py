"""Build every shot and render it in film numbering (f_0000.png ...). Frames that exist are kept unless --force.
blender -b --factory-startup --python-exit-code 3 -P render_all.py -- --out ../frames [--shots oven,water] [--samples 128] [--pct 100] [--every 1] [--force]"""
import os
import sys
import time
import bpy
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import timeline as T
A = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
opt = lambda k, d: A[A.index(k) + 1] if k in A else d
out = os.path.abspath(opt("--out", os.path.join(HERE, "..", "frames")))
os.makedirs(out, exist_ok=True)
for shot in opt("--shots", ",".join(T.SHOTS)).split(","):
    f0, n = T.SHOTS[shot]
    todo = [g for g in range(f0, f0 + n) if g % int(opt("--every", 1)) == 0 and ("--force" in A or not os.path.exists(out + "/f_%04d.png" % g))]
    if not todo:
        continue
    bpy.ops.wm.open_mainfile(filepath=HERE + "/build/%s.blend" % shot)
    sc = bpy.context.scene
    pr = bpy.context.preferences.addons["cycles"].preferences
    sc.cycles.device = "CPU"
    for kind in ("OPTIX", "CUDA"):
        try:
            pr.compute_device_type = kind
        except TypeError:
            continue
        pr.refresh_devices()
        if any(d.type == kind for d in pr.devices):
            for d in pr.devices:
                d.use = d.type == kind
            sc.cycles.device = "GPU"
            break
    sc.cycles.samples = int(opt("--samples", 128))
    sc.render.resolution_percentage = int(opt("--pct", 100))
    print("SHOT", shot, len(todo), "frames on", sc.cycles.device, flush=True)
    for g in todo:
        t0 = time.time()
        tmp = out + "/tmp_%s.png" % shot
        sc.frame_set(g - f0 + 1)
        sc.render.filepath = tmp
        bpy.ops.render.render(write_still=True)
        os.replace(tmp, out + "/f_%04d.png" % g)        # a stopped run never leaves half a frame
        print("FRAME %d %.1f s" % (g, time.time() - t0), flush=True)
print("DONE", flush=True)
