"""Turkish captions from the narration's word times -> audio/altyazi.srt and audio/altyazi.ass"""
import json
words = json.load(open("audio/words.json", encoding="utf8"))
cues, cur = [], []
for i, (w, a, b) in enumerate(words):
    cur.append((w, a, b))
    txt = " ".join(x[0] for x in cur)
    nxt = words[i + 1] if i + 1 < len(words) else None
    if nxt is None or w[-1] in ".?!" or (w[-1] == "," and len(txt) > 14) or len(txt + " " + nxt[0]) > 30:
        cues.append([cur[0][1], cur[-1][2], txt]); cur = []
for c, d in zip(cues, cues[1:] + [[99, 99, ""]]):
    c[1] = min(c[1] + .25, d[0])
def ts(t, sep, k):
    n = round(t * 10 ** k); q = 10 ** k
    return "%0*d:%02d:%02d%s%0*d" % (2 if k == 3 else 1, n // (3600 * q), n // (60 * q) % 60, n // q % 60, sep, k, n % q)
open("audio/altyazi.srt", "w", encoding="utf8").write("\n".join("%d\n%s --> %s\n%s\n" % (i + 1, ts(a, ",", 3), ts(b, ",", 3), t) for i, (a, b, t) in enumerate(cues)))
head = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: A,Segoe UI Semibold,66,&H00F2F6FA,&H00FFFFFF,&H00101014,&H80000000,0,0,0,0,100,100,0,0,1,4,2,2,90,90,330,162

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
open("audio/altyazi.ass", "w", encoding="utf8").write(head + "\n".join("Dialogue: 0,%s,%s,A,,0,0,0,,{\\fad(80,60)}%s" % (ts(a, ".", 2), ts(b, ".", 2), t) for a, b, t in cues) + "\n")
print(len(cues), max(len(c[2]) for c in cues))
