import os, sys, json, math, random, subprocess
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter

D = os.path.dirname(os.path.abspath(__file__))
W, H, FPS = 1920, 1080, 25
S = W / 1500
CFG = json.load(open(os.path.join(D, "timing.json")))
BAR = CFG["bar"]; DUR = CFG["dur"]

WORDS = dict(A="avion", B="ballon", C="chat", D="dinosaure", E="éléphant", F="fleur", G="girafe", H="hibou", I="igloo", J="jouet",
             K="koala", L="lapin", M="maison", N="nuage", O="orange", P="papillon", Q="quatre", R="robot", S="soleil", T="tortue",
             U="usine", V="vélo", W="wagon", X="xylophone", Y="yaourt", Z="zèbre")
LINES = []
def add(bar, text, sec, n=2, top=True, letter=None): LINES.append(dict(bar=bar, n=n, text=text, sec=sec, top=top, letter=letter))
_b = [0]
def nxt(text, sec, n=2, letter=None): add(_b[0], text, sec, n, letter=letter); _b[0] += n
for t in ["Bonjour les amis, je suis Léti !", "Aujourd'hui, nous allons apprendre les lettres.", "Écoutez bien et répétez après moi !"]: nxt(t, "intro", 3)
REFR = ["Une lettre à la fois,", "Répète après moi !", "On apprend en chantant,", "Tout doucement, tranquillement !"]
def letters(s, sec):
    for c in s: nxt(f"{c}, {c}, {c}, {c} comme {WORDS[c]} !", sec, dict(Y=3, Z=4).get(c, 2), letter=c)
letters("ABCDEFGH", "l1")
for t in REFR: nxt(t, "ref")
letters("IJKLMNOP", "l2")
for t in REFR: nxt(t, "ref")
letters("QRSTUVWXYZ", "l3")
nxt("Bravo les amis !", "outro"); nxt("Nous avons appris les lettres de A jusqu'à Z !", "outro", 4); nxt("A, B, C… à bientôt les amis !", "outro", 3)
END_BAR = _b[0] + 1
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

