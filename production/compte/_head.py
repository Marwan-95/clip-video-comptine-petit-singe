import os, sys, json, math, random, subprocess
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter

D = os.path.dirname(os.path.abspath(__file__))
W, H, FPS = 1920, 1080, 25
S = W / 1500
CFG = json.load(open(os.path.join(D, "timing.json")))
BAR = CFG["bar"]; DUR = CFG["dur"]

LINES = []
def add(bar, text, sec, n=2, top=False): LINES.append(dict(bar=bar, n=n, text=text, sec=sec, top=top))
for i, t in enumerate(["Coucou les amis !", "Vous êtes prêts ?", "Aujourd'hui, on va compter !", "Un, deux, trois… c'est parti !"]): add(2 * i, t, "intro")
REF = ["Un, deux, trois, compte avec moi !", "Quatre, cinq, six, tape dans tes doigts !", "Sept, huit, neuf, tourne une fois !", "Et dix ! Bravo, tu comptes avec moi !"]
for i, t in enumerate(REF): add(8 + 2 * i, t, "ref")
for i, t in enumerate(["Un petit soleil dans le ciel,", "Deux papillons aux ailes belles,", "Trois petits oiseaux sur un fil,", "Quatre fleurs qui poussent dans la ville !"]): add(16 + 2 * i, t, "c1")
for i, t in enumerate(REF): add(24 + 2 * i, t, "ref")
for i, t in enumerate(["Cinq petits ballons dans le vent,", "Six petits poissons dans l'étang,", "Sept étoiles dans la nuit,", "Huit petits chats qui font du bruit !"]): add(32 + 2 * i, t, "c2")
for i, t in enumerate(["Alors les amis, on continue ?", "Neuf… et dix !", "Youpiiii !"]): add(40 + 2 * i, t, "pause")
for i, t in enumerate(["Neuf petits cadeaux bien emballés,", "Dix petits amis pour s'amuser !", "On recommence tous ensemble,", "Et on compte sans trembler !"]): add(46 + 2 * i, t, "c3")
for i, t in enumerate(REF): add(54 + 2 * i, t, "fin")
for i, t in enumerate(["Un, deux, trois !", "Tu as réussi !", "Bravo les amis !", "À bientôt pour compter encore !"]): add(62 + 2 * i, t, "outro")
END_BAR = 70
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

