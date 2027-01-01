"""Shots on the narration clock. `python timeline.py` runs the checks."""
FPS = 30
CUTS = [("oven", 0.0), ("magnetron", 6.1), ("guide", 14.633), ("water", 22.033), ("depth", 39.7), ("turntable", 48.933), ("final", 53.133), (None, 59.6)]
SHOTS = {}
for (name, a), (_, b) in zip(CUTS, CUTS[1:]):
    fa, fb = round(a * FPS), round(b * FPS)
    SHOTS[name] = (fa, fb - fa)          # first film frame, number of frames
TOTAL = round(CUTS[-1][1] * FPS)
# words the picture answers to (seconds)
W = dict(pisiyor=4.96, magnetron=6.76, elektron=9.6, done=11.76, uretiyor=13.84, kanal=15.36, doluyor=17.56, yansiyor=19.28, giriyor=20.96,
         su=23.52, arti=25.6, eksi=26.88, alan=28.4, milyar=31.76, ayak=34.16, carpiyor=36.64, isi=38.6, icten=41.6, derine=45.04, orta=46.0,
         yayil=47.64, esit=49.96, donuyor=51.5, yani=53.19, su2=56.48, bitis=58.5)
if __name__ == "__main__":
    assert sum(n for _, n in SHOTS.values()) == TOTAL
    assert all(SHOTS[a][0] + SHOTS[a][1] == SHOTS[b][0] for (a, _), (b, _) in zip(CUTS, CUTS[1:]) if b)
    print("ok", SHOTS, TOTAL)
