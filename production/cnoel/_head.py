import os, sys, json, math, random, subprocess
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter

D = os.path.dirname(os.path.abspath(__file__))
W, H, FPS = 1920, 1080, 25
S = W / 1672
CFG = json.load(open(os.path.join(D, "timing.json")))
BAR = CFG["bar"]; DUR = CFG["dur"]

LINES = []
def add(bar, text, sec, n=2, top=False): LINES.append(dict(bar=bar, n=n, text=text, sec=sec, top=top))
add(0, "Na na na na na, oh oh oh !", "intro"); add(2, "C'est Noël, c'est Noël !", "intro")
c1 = ["J'ai mis des étoiles à ma fenêtre,", "Des guirlandes qui brillent dans la nuit,", "J'entends les cloches qui se réveillent,",
      "Et la magie qui revient aujourd'hui !", "La neige danse doucement,", "Les lumières brillent au firmament,",
      "J'aimerais que cette nuit ne finisse jamais,", "Que Noël puisse rester à jamais !"]
for i, t in enumerate(c1): add(4 + 2 * i, t, "c1")
PRE = ["Oh, je sens que ça vient,", "Cette magie dans l'air,", "Ce bonheur qui revient,", "Comme un doux rêve d'hiver !"]
for i, t in enumerate(PRE): add(20 + i, t, "pre", 3 if i == 3 else 1)
REF = ["C'est Noël, c'est Noël, oh oh oh !", "La la la la, laisse tomber la neige !", "C'est Noël, c'est Noël, oh oh oh !",
       "Que la magie nous emporte et nous protège !", "Na na na na na,", "Ce soir on ne s'arrête pas !",
       "C'est Noël, c'est Noël, oh oh oh !", "Le plus beau moment de l'année !", "Oh oh oh, na na na na na,", "Hey hey, it's Christmas time !"]
for i, t in enumerate(REF): add(26 + 2 * i, t, "ref")
c2 = ["Les rues s'illuminent, les cœurs s'éveillent,", "Les enfants regardent les merveilles,", "Un peu de bonheur, un peu d'amour,", "On voudrait faire durer ce jour !"]
for i, t in enumerate(c2): add(46 + 2 * i, t, "c2")
for i, t in enumerate(PRE): add(54 + i, t, "pre", 3 if i == 3 else 1)
for i, t in enumerate(REF[:9] + ["Hey hey, Merry Christmas !"]): add(60 + 2 * i, t, "fin")
add(80, "Oh oh oh, na na na na na,", "outro"); add(82, "Hey hey, Merry Christmas !", "outro")
END_BAR = 84

LINE_T = CFG["starts"]
assert len(LINE_T) == len(LINES), (len(LINE_T), len(LINES))
ANCH = [(LINE_T[i], L["bar"]) for i, L in enumerate(LINES)] + [(CFG.get("end_t", LINE_T[-1] + 3 * BAR), END_BAR)]
ANCH = [(-100, ANCH[0][1] - (LINE_T[0] + 100) / BAR)] + ANCH + [(999, END_BAR + (999 - ANCH[-1][0]) / BAR)]
GAPS = [(LINE_T[i] + LINES[i]["n"] * BAR, LINE_T[i + 1], LINES[i + 1]["bar"] - 1e-4)
        for i in range(len(LINES) - 1) if LINE_T[i + 1] - LINE_T[i] > LINES[i]["n"] * BAR + 0.5]
PHASE = CFG.get("phase", 0.0)
BEATSEC = BAR / 4
def real_beat(t): return (t - PHASE) / BEATSEC
def in_gap(t): return any(g0 <= t < g1 for g0, g1, _ in GAPS)
def t2bar(t):
    for g0, g1, b in GAPS:
        if g0 <= t < g1: return b
    for (a, ba), (b_, bb) in zip(ANCH, ANCH[1:]):
        if a <= t < b_: return ba + (bb - ba) * (t - a) / (b_ - a)
    return END_BAR
def bar2t(b):
    for (a, ba), (b_, bb) in zip(ANCH, ANCH[1:]):
        if ba <= b < bb: return a + (b_ - a) * (b - ba) / (bb - ba)
    return ANCH[-1][0]
def line_at(bar):
    for L in LINES:
        if L["bar"] <= bar < L["bar"] + L["n"]: return L
    return None

