"""python/blender: join the frames, glow, narration, captions. blender -b --factory-startup --python-exit-code 3 -P finish.py -- <frames dir> <rate> <out prefix> [height]"""
import os
import subprocess
import sys
A = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
fr, rate, out = os.path.abspath(A[0]), A[1], os.path.abspath(A[2])
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
run = lambda *a: subprocess.run(["ffmpeg", "-v", "error", "-n", *a], check=True)
V = ("[0:v]format=gbrp,split[a][b];[b]curves=all='0/0 0.62/0 1/1',gblur=sigma=%s[g];[a][g]blend=all_mode=screen:all_opacity=0.28,"
     "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,fade=t=out:st=59.15:d=0.45[v]" % A[4] if len(A) > 4 else
     "[0:v]format=gbrp,split[a][b];[b]curves=all='0/0 0.62/0 1/1',gblur=sigma=22[g];[a][g]blend=all_mode=screen:all_opacity=0.28,"
     "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,fade=t=out:st=59.15:d=0.45[v]")
AU = "[1:a]loudnorm=I=-15:TP=-1.5:LRA=7,aresample=48000,apad=whole_dur=59.6[x]"
run("-framerate", rate, "-i", os.path.join(fr, "f_%04d.png"), "-i", "audio/muhsin.mp3", "-filter_complex", V + ";" + AU, "-map", "[v]", "-map", "[x]",
    "-r", "30", "-t", "59.6", "-c:v", "libx264", "-crf", "15", "-preset", "slow", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
    "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", out + ".mp4")
run("-i", out + ".mp4", "-vf", "ass=audio/altyazi.ass", "-c:v", "libx264", "-crf", "15", "-preset", "slow", "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart", out + "_altyazili.mp4")
print(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height,nb_frames:format=duration", "-of", "csv=p=0", out + "_altyazili.mp4"], capture_output=True, text=True).stdout)
