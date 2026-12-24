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

def ease(x): x = min(max(x, 0), 1); return x * x * (3 - 2 * x)
def lerp(a, b, t): return a + (b - a) * t
def back_out(x):
    x = min(max(x, 0), 1); c = 1.70158; return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2
def hop(ph): ph = ph % 1; return 4 * ph * (1 - ph)

FONT = os.path.join(D, "..", "Fredoka.ttf")
_fc = {}
def font(sz, wt="Bold"):
    k = (sz, wt)
    if k not in _fc:
        f = ImageFont.truetype(FONT, sz)
        try: f.set_variation_by_name(wt)
        except Exception: pass
        _fc[k] = f
    return _fc[k]

_cache = {}
def scaled(A, key, size, flip=False):
    k = (key, size, flip)
    if k not in _cache:
        im = A[key]; r = size / max(im.size)
        im = im.resize((max(1, int(im.width * r)), max(1, int(im.height * r))), Image.LANCZOS)
        if flip: im = im.transpose(Image.FLIP_LEFT_RIGHT)
        _cache[k] = im
    return _cache[k]

def paste_c(dst, im, cx, cy, rot=0, alpha=1.0):
    if rot: im = im.rotate(rot, resample=Image.BICUBIC, expand=True)
    if alpha < 1:
        im = im.copy(); im.putalpha(im.getchannel("A").point(lambda v: int(v * max(0, alpha))))
    dst.paste(im, (int(cx - im.width / 2), int(cy - im.height / 2)), im)

def burst(scene, A, t, t0, cx, cy, key="star", n=10, seed=0, size=60, dur=1.2):
    u = (t - t0) / dur
    if not (0 <= u < 1): return
    rnd = random.Random(seed)
    for i in range(n):
        ang = 2 * math.pi * i / n + rnd.uniform(-.3, .3); sp = rnd.uniform(160, 360)
        x = cx + math.cos(ang) * sp * ease(u * 1.4); y = cy + math.sin(ang) * sp * ease(u * 1.4) + 140 * u * u
        paste_c(scene, scaled(A, key, max(4, int(size * (1 - 0.4 * u)))), x, y, rot=360 * u * (1 if i % 2 else -1), alpha=1 - u ** 2)

def pop_text(scene, txt, cx, cy, size, alpha, col, rot=0):
    if size < 8 or alpha <= 0: return
    f = font(size); bb = f.getbbox(txt); w, h = bb[2] - bb[0] + 40, bb[3] - bb[1] + 40
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((20 - bb[0], 20 - bb[1]), txt, font=f, fill=col + (255,), stroke_width=max(3, size // 12), stroke_fill=(255, 255, 255, 255))
    paste_c(scene, im, cx, cy, rot=rot, alpha=min(1, alpha))

def twinkle(d, x, y, r, a, col=(255, 250, 210)):
    if a <= 0.02: return
    c = col + (int(255 * min(1, a)),)
    d.polygon([(x, y - r), (x + r * .22, y - r * .22), (x + r, y), (x + r * .22, y + r * .22), (x, y + r), (x - r * .22, y + r * .22), (x - r, y), (x - r * .22, y - r * .22)], fill=c)

# ---------------- darkness with spotlight ----------------
YY, XX = np.mgrid[0:H // 4, 0:W // 4]
def darkness(frame, k, spot):
    if k <= 0.01: return
    cx, cy, r = spot
    dist = np.sqrt(((XX * 4 - cx)) ** 2 + ((YY * 4 - cy) / 1.15) ** 2)
    a = np.clip((dist - r) / 260, 0, 1) * 0.72 + 0.08
    a = (a * 255 * k).astype(np.uint8)
    al = Image.fromarray(a).resize((W, H), Image.BILINEAR)
    ov = Image.new("RGBA", (W, H), (10, 14, 50, 255)); ov.putalpha(al)
    frame.alpha_composite(ov)

# ---------------- lyrics ----------------
def word_times(L):
    words = L["text"].split(" ")
    span = (bar2t(L["bar"] + L["n"]) - bar2t(L["bar"])) * 0.85
    wts = [max(2, len(w.strip(",!?….'"))) + 1.5 for w in words]
    tot = sum(wts); out = []; acc = bar2t(L["bar"]) + 0.05
    for w, wt in zip(words, wts): out.append((w, acc)); acc += span * wt / tot
    return out

SEC_COL = dict(intro=(41, 90, 200), l1=(230, 40, 120), l2=(0, 140, 90), l3=(130, 50, 220), ref=(255, 110, 0), outro=(230, 40, 120))
def draw_lyrics(frame, t):
    bar = t2bar(t); L = line_at(bar)
    if not L or in_gap(t): return
    u_in = (bar - L["bar"]) / 0.12; u_out = (L["bar"] + L["n"] - bar) / 0.1; a = min(1, u_in, u_out)
    fs = 66; f = font(fs); words = word_times(L); sp = f.getlength(" ")
    widths = [f.getlength(w) for w, _ in words]; total = sum(widths) + sp * (len(words) - 1)
    if total > W - 200:
        fs = int(fs * (W - 200) / total); f = font(fs); sp = f.getlength(" ")
        widths = [f.getlength(w) for w, _ in words]; total = sum(widths) + sp * (len(words) - 1)
    ph, pw = fs + 60, total + 110; col = SEC_COL[L["sec"]]
    panel = Image.new("RGBA", (int(pw) + 20, int(ph) + 20), (0, 0, 0, 0)); d = ImageDraw.Draw(panel)
    d.rounded_rectangle((10, 14, pw + 10, ph + 14), radius=ph // 2, fill=(0, 0, 0, 60))
    d.rounded_rectangle((10, 8, pw + 10, ph + 8), radius=ph // 2, fill=(255, 255, 255, 235), outline=col + (255,), width=6)
    x = 65; y = 8 + ph / 2
    for (w, tw), ww in zip(words, widths):
        d.text((x, y), w, font=f, fill=(col if t >= tw else (60, 60, 90)) + (255,), anchor="lm"); x += ww + sp
    py = H - ph - 60 + 40 * (1 - ease(min(1, u_in))); fa = max(0, a)
    if fa < 1: panel.putalpha(panel.getchannel("A").point(lambda v: int(v * fa)))
    if L["top"]: py = 30 - 40 * (1 - ease(min(1, u_in)))
    px = (W - panel.width) / 2; frame.alpha_composite(panel, (int(px), int(py)))
    cur = [i for i, (w, tw) in enumerate(words) if t >= tw]
    if cur and fa > 0.5:
        i = cur[-1]; tw = words[i][1]; nxt = words[i + 1][1] if i + 1 < len(words) else tw + 0.4
        u = min(1, (t - tw) / max(0.05, nxt - tw))
        xs = px + 75 + sum(widths[:i]) + sp * i + widths[i] / 2; yb = py - 8 - 34 * hop(u * 0.999)
        ImageDraw.Draw(frame).ellipse((xs - 15, yb - 15, xs + 15, yb + 15), fill=(255, 60, 60, 255), outline=(150, 20, 20, 255), width=4)

# ---------------- rig (liquify puppet) ----------------
CHARS = dict(
    bear=[(320, 700, 155, 150), (487, 720, 42, 50)],
    lB=[(575, 740, 72, 82)], lC=[(712, 745, 78, 88)], lD=[(855, 742, 68, 82)], lE=[(975, 745, 62, 78)], lF=[(1095, 750, 62, 82)],
    ping=[(1335, 700, 150, 145), (1188, 700, 40, 62), (1462, 760, 45, 62)],
    frog=[(95, 565, 105, 95), (255, 520, 40, 55)],
    ele=[(140, 390, 145, 115), (32, 405, 40, 60)],
    giraffe=[(1385, 420, 115, 125), (1330, 560, 40, 60)],
    lA=[(825, 375, 98, 95), (875, 470, 50, 45)],
    leti=[(560, 230, 210, 230), (620, 520, 190, 170), (495, 470, 75, 70)],
    logo=[(150, 120, 140, 115)], title=[(1120, 150, 330, 120)],
)
ZORDER = ["bear", "lB", "lC", "lD", "lE", "lF", "ping", "frog", "ele", "giraffe", "lA", "leti", "logo", "title"]
LPIV = dict(lA=(870, 500), lB=(575, 820), lC=(712, 830), lD=(855, 822), lE=(975, 822), lF=(1095, 830))
RIGS = dict(
    bear=("bear", None, (320, 860)), bear_hand=("bear", [(487, 715, 42, 50)], (455, 762)),
    ping=("ping", None, (1335, 860)), ping_wl=("ping", [(1188, 700, 40, 62)], (1225, 735)), ping_wr=("ping", [(1465, 760, 45, 62)], (1430, 770)),
    frog=("frog", None, (100, 700)), frog_hand=("frog", [(255, 515, 40, 55)], (225, 572)),
    ele=("ele", None, (150, 545)), ele_ear=("ele", [(35, 405, 40, 60)], (72, 400)),
    giraffe=("giraffe", None, (1350, 620)),
    leti=("leti", None, (600, 780)), leti_head=("leti", [(560, 230, 210, 230)], (590, 430)), leti_hand=("leti", [(495, 470, 75, 70)], (565, 525)),
    logo=("logo", None, (150, 120)), title=("title", None, (1120, 150)),
    **{k: (k, None, v) for k, v in LPIV.items()},
)
HW, HH = W // 2, H // 2
GX, GY = np.meshgrid(np.arange(HW, dtype=np.float32) * 2 + 0.5, np.arange(HH, dtype=np.float32) * 2 + 0.5)

def ell(lst):
    m = np.zeros((HH, HW), np.uint8)
    for cx, cy, rx, ry in lst:
        cv2.ellipse(m, (int(cx * S / 2), int(cy * S / 2)), (int(rx * S / 2), int(ry * S / 2)), 0, 0, 360, 255, -1)
    return m

def build_rigs():
    out = {}
    for name, (ch, lst, piv) in RIGS.items():
        m = ell(lst if lst else CHARS[ch]).astype(np.float32) / 255
        for f in ZORDER[:ZORDER.index(ch)]: m *= 1 - ell(CHARS[f]).astype(np.float32) / 255
        w = cv2.GaussianBlur(m, (0, 0), 7)
        ys, xs = np.where(w > 0.003)
        bb = (ys.min(), ys.max() + 1, xs.min(), xs.max() + 1)
        out[name] = (w[bb[0]:bb[1], bb[2]:bb[3]].copy(), bb, piv[0] * S, piv[1] * S)
    return out

def warp(A, poses):
    Dx = np.zeros((HH, HW), np.float32); Dy = np.zeros((HH, HW), np.float32)
    for name, p in poses.items():
        w, (y0, y1, x0, x1), px, py = A["rigs"][name]
        dx, dy, rot, sx, sy = p.get("dx", 0), p.get("dy", 0), p.get("rot", 0), p.get("sx", 1), p.get("sy", 1)
        if abs(dx) + abs(dy) + abs(rot) + abs(sx - 1) * 100 + abs(sy - 1) * 100 < 0.05: continue
        X = GX[y0:y1, x0:x1] - px; Y = GY[y0:y1, x0:x1] - py
        a = math.radians(rot); c, s = math.cos(a), math.sin(a)
        fx = (c * sx - 1) * X + s * sy * Y + dx; fy = -s * sx * X + (c * sy - 1) * Y + dy
        Dx[y0:y1, x0:x1] += w * fx; Dy[y0:y1, x0:x1] += w * fy
    mx = cv2.resize(GX - Dx - 0.5 + 0.0, (W, H), interpolation=cv2.INTER_LINEAR)
    my = cv2.resize(GY - Dy - 0.5, (W, H), interpolation=cv2.INTER_LINEAR)
    return cv2.remap(A["base"], mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)

def gifts_rain(scene, A, t, t0, dur, seed=0, n=16):
    u = (t - t0) / dur
    if not (0 <= u < 1): return
    rnd = random.Random(seed)
    for i in range(n):
        st = rnd.uniform(0, 0.55); v = (u - st) / 0.45
        if not (0 <= v < 1): continue
        paste_c(scene, scaled(A, rnd.choice(["gift", "gift", "candy", "star"]), rnd.randint(60, 95)), rnd.uniform(80, W - 80),
                -80 + (H + 160) * v, rot=rnd.uniform(-1, 1) * 300 * v, alpha=min(1, (1 - v) * 4))

# ---------------- alphabet data ----------------
_rows = [("ABCDEFG", 362, [946, 1000, 1049, 1102, 1148, 1190, 1231]), ("HIJKLMN", 425, [953, 1002, 1041, 1086, 1127, 1179, 1231]),
         ("OPQRSTU", 485, [953, 1006, 1052, 1103, 1148, 1190, 1235]), ("VWXYZ", 545, [988, 1047, 1106, 1158, 1208])]
BOARD = {c: (x * S, y * S) for s, y, xs in _rows for c, x in zip(s, xs)}
LCOL = [(230, 40, 60), (255, 140, 0), (230, 190, 0), (40, 170, 70), (0, 160, 200), (40, 100, 230), (140, 60, 220), (230, 50, 160)]
def lcol(c): return LCOL["ABCDEFGHIJKLMNOPQRSTUVWXYZ".index(c) % 8]
EMO = dict(A="✈️", B="🎈", C="🐱", D="🦖", E="🐘", F="🌸", G="🦒", H="🦉", I="🏠", J="🧸", K="🐨", L="🐰", M="🏡", N="☁️", O="🍊", P="🦋",
           Q="4️⃣", R="🤖", S="☀️", T="🐢", U="🏭", V="🚲", W="🚃", X="🎶", Y="🥛", Z="🦓")
WORD_AT = CFG.get("word_at", 2.6)       # beat (in BEATSEC units) where "comme <mot>" starts
LETTER_EVENTS = sorted((bar2t(L["bar"]), L["letter"]) for L in LINES if L["letter"])

def sec_at(t):
    L = line_at(t2bar(t))
    if L: return L["sec"]
    return "ref" if in_gap(t) and t > 14 else "intro"

def sung(t):
    """letters already sung in the alphabet (outro: sweep A→Z)."""
    s = [c for te, c in LETTER_EVENTS if te <= t]
    return s

def poses(t):
    b = real_beat(t); bar = t2bar(t); L = line_at(bar); sec = sec_at(t)
    g = dict(intro=0.5, l1=0.8, l2=0.8, l3=0.8, ref=1.1, outro=1.0).get(sec, 0.7)
    lb = (t - bar2t(L["bar"])) / BEATSEC if L else 0
    sw = math.sin(math.pi * b)
    P = dict(
        leti=dict(rot=1.5 * g * sw, dy=-6 * g * hop(b)),
        leti_head=dict(rot=3 * g * math.sin(math.pi * b + 0.7)),
        leti_hand=dict(rot=8 * math.sin(math.pi * b), dy=-5 * hop(b)),
        bear=dict(rot=2.5 * g * sw, dy=-9 * g * hop(b)), bear_hand=dict(rot=15 * math.sin(math.pi * b + 1)),
        ping=dict(rot=-3 * g * sw, dy=-8 * g * hop(b + 0.5)),
        ping_wl=dict(rot=-16 * g * abs(math.sin(math.pi * b))), ping_wr=dict(rot=16 * g * abs(math.sin(math.pi * b))),
        frog=dict(rot=-3 * g * sw, dy=-9 * g * hop(b + 0.5)), frog_hand=dict(rot=16 * math.sin(math.pi * b)),
        ele=dict(rot=2.5 * g * sw, dy=-7 * g * hop(b)), ele_ear=dict(sx=1 + 0.08 * math.sin(math.pi * b)),
        giraffe=dict(rot=3 * g * math.sin(math.pi * b + 1.2), dy=-7 * g * hop(b)),
        logo=dict(sx=1 + 0.02 * max(0, 1 - (b % 1) * 3), sy=1 + 0.02 * max(0, 1 - (b % 1) * 3)),
        title=dict(sx=1 + 0.015 * max(0, 1 - (b % 1) * 3), sy=1 + 0.015 * max(0, 1 - (b % 1) * 3)),
    )
    for i, (k, piv) in enumerate(LPIV.items()):
        c = k[1]; p = dict(dy=-4 * math.sin(t * 2.2 + i), rot=2 * math.sin(t * 1.7 + i))
        if L and L["letter"] == c:
            u = lb
            p["dy"] += -40 * hop(min(u, 3.999) % 1) * (1 if u < 4 else 0); s = 1 + 0.2 * (1 if u < 4 else 0) * max(0, math.sin(math.pi * (u % 1)))
            p["sx"] = p["sy"] = s; p["rot"] += 6 * math.sin(u * 4) * (1 if u < 5 else 0)
        P[k] = p
    return P

# ---------------- instructive overlays ----------------
_ef = None
def emoji_img(ch, size):
    global _ef
    k = ("emo", ch, size)
    if k not in _cache:
        if _ef is None: _ef = ImageFont.truetype("/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf", 109)
        im = Image.new("RGBA", (220, 180), (0, 0, 0, 0)); ImageDraw.Draw(im).text((10, 10), ch, font=_ef, embedded_color=True)
        im = im.crop(im.getbbox()); r = size / max(im.size)
        _cache[k] = im.resize((max(1, int(im.width * r)), max(1, int(im.height * r))), Image.LANCZOS)
    return _cache[k]

def board(frame, t):
    s = sung(t); L = line_at(t2bar(t)); cur = L["letter"] if L else None
    if L and L["sec"] == "outro" and "jusqu'à" in L["text"]:   # sweep A→Z
        u = (t - bar2t(L["bar"])) / (bar2t(L["bar"] + L["n"]) - bar2t(L["bar"])); cur = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"[min(25, int(u * 26))]
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    for c in s:
        if c == cur: continue
        x, y = BOARD[c]; col = lcol(c)
        d.ellipse((x - 30, y - 34, x + 30, y + 34), fill=col + (95,))
    if cur:
        x, y = BOARD[cur]; col = lcol(cur); pulse = 0.5 + 0.5 * math.sin(t * 8)
        for r, a in [(62, 50), (52, 90), (44, 140)]:
            d.ellipse((x - r, y - r - 3, x + r, y + r - 3), fill=(255, 230, 80, int(a * (0.7 + 0.3 * pulse))))
        d.ellipse((x - 42, y - 46, x + 42, y + 40), outline=col + (255,), width=7)
        d.text((x, y - 3), cur, font=font(66), anchor="mm", fill=col + (255,), stroke_width=4, stroke_fill=(255, 255, 255, 255))
    frame.alpha_composite(lay)

def letter_card(frame, t, L):
    c = L["letter"]; t0 = bar2t(L["bar"]); t1 = bar2t(L["bar"] + L["n"])
    a = min(1, (t - t0) / 0.25, (t1 + 0.3 - t) / 0.3)
    if a <= 0: return
    u = (t - t0) / BEATSEC; col = lcol(c); WA = dict(Y=8.3, Z=8.6).get(c, WORD_AT)
    X0, Y0, X1, Y1 = 18, 300, 548, 800
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.rounded_rectangle((X0, Y0, X1, Y1), radius=50, fill=(255, 255, 255, 246), outline=col + (255,), width=8)
    # big upper + lower case, bouncing on each repetition
    rep = min(u, 3.999) % 1 if u < 4 else 1
    s = 1 + 0.12 * (1 - rep) * (1 if u < 4 else 0)
    big = font(int(190 * s * back_out(min(1, u * 3)) + 4)); sm = font(int(120 * s * back_out(min(1, u * 3)) + 4))
    d.text(((X0 + X1) / 2 - 60, Y0 + 125), c, font=big, anchor="mm", fill=col + (255,), stroke_width=8, stroke_fill=(255, 255, 255, 255))
    d.text(((X0 + X1) / 2 + 100, Y0 + 150), c.lower(), font=sm, anchor="mm", fill=col + (255,), stroke_width=6, stroke_fill=(255, 255, 255, 255))
    # repetition dots (A A A A)
    for i in range(4):
        x = (X0 + X1) / 2 + (i - 1.5) * 50; on = u >= i
        d.ellipse((x - 13, Y0 + 232, x + 13, Y0 + 258), fill=(col if on else (220, 222, 230)) + (255,))
    # word + picture, after "comme"
    v = u - WA
    if v >= 0:
        e = emoji_img(EMO[c], int(150 * back_out(min(1, v * 2.5))) + 4)
        lay.alpha_composite(e, (int((X0 + X1) / 2 - e.width / 2), int(Y0 + 345 - e.height / 2 + 6 * math.sin(t * 4))))
        w = WORDS[c]; f = font(int(64 * back_out(min(1, v * 2.5))) + 4)
        first = w[0].upper(); rest = w[1:]
        wf, wr = f.getlength(first), f.getlength(rest); x = (X0 + X1) / 2 - (wf + wr) / 2; y = Y1 - 52
        d.text((x, y), first, font=f, anchor="lm", fill=col + (255,), stroke_width=4, stroke_fill=(255, 255, 255, 255))
        d.text((x + wf, y), rest, font=f, anchor="lm", fill=(60, 60, 90, 255))
        d.line((x, y + 34, x + wf, y + 34), fill=col + (255,), width=6)
    if a < 1: lay.putalpha(lay.getchannel("A").point(lambda v: int(v * a)))
    frame.alpha_composite(lay)

def alpha_strip(frame, t, k):
    """A..Z strip (refrains / outro): letters learned so far are coloured."""
    if k <= 0: return
    s = set(sung(t)); lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.rounded_rectangle((40, 935, W - 40, 1060), radius=55, fill=(255, 255, 255, 240), outline=(255, 190, 40, 255), width=5)
    for i, c in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZ"):
        x = 95 + i * (W - 190) / 25; on = c in s
        d.text((x, 998), c, font=font(58), anchor="mm", fill=(lcol(c) if on else (205, 208, 218)) + (255,),
               stroke_width=3 if on else 0, stroke_fill=(255, 255, 255, 255))
    lay.putalpha(lay.getchannel("A").point(lambda v: int(v * k)))
    frame.alpha_composite(lay)

# ---------------- fx ----------------
CENT = dict(leti=(717, 300), bear=(410, 896), ping=(1709, 896), frog=(122, 723), ele=(180, 500), giraffe=(1773, 538))
def draw_fx(scene, A, t):
    bar = t2bar(t); L = line_at(bar); sec = sec_at(t)
    if L:
        txt = L["text"]; lbeat = (t - bar2t(L["bar"])) / BEATSEC; T = lambda b: bar2t(L["bar"]) + b * BEATSEC
        def pop(w, at, x, y, c, size=95, dur=2.0, rot=-5):
            u = lbeat - at
            if 0 <= u < dur: pop_text(scene, w, x, y, int(size * back_out(u * 2.5)) + 1, min(1, (dur - u) * 2.5), c, rot)
        if txt.startswith("Bonjour"): pop("Coucou !", 0.5, 1500, 640, (230, 40, 120), 110, 6, -6); burst(scene, A, t, T(0.3), 717, 300, "sparkle", 10, 1, 60, 1.6)
        if txt.startswith("Écoutez"):
            paste_c(scene, scaled(A, "ear", 120), 1530, 620, rot=8 * math.sin(t * 4))
            pop("Répète !", 3, 330, 300, (255, 110, 0), 100, 5)
        if L["letter"]:
            x, y = BOARD[L["letter"]]
            burst(scene, A, t, T(dict(Y=8.3, Z=8.6).get(L["letter"], WORD_AT)), x, y, "star", 8, ord(L["letter"]), 45, 1.2)
        if txt.startswith("Une lettre"): burst(scene, A, t, T(0.2), BOARD["A"][0] + 150, BOARD["A"][1] + 100, "sparkle", 10, 2, 55, 1.6)
        if txt.startswith("Répète"): paste_c(scene, scaled(A, "ear", 110), 1530, 640, rot=8 * math.sin(t * 4)); pop("À toi !", 1, 330, 640, (230, 40, 120), 100, 5)
        if txt.startswith("On apprend"):
            for q in range(4): burst(scene, A, t, T(q * 1.5), CENT[["bear", "frog", "giraffe", "ping"][q]][0], CENT[["bear", "frog", "giraffe", "ping"][q]][1] - 160, "notes", 5, 30 + q, 55, 1.4)
        if txt.startswith("Tout doucement"):
            for q in range(3): burst(scene, A, t, T(q * 2), CENT["leti"][0], 380, "heart", 7, 40 + q, 55, 1.6)
        if txt.startswith("Bravo"):
            for q in range(5): burst(scene, A, t, T(q), [300, 1600, 700, 1250, 960][q], [400, 380, 300, 320, 600][q], ["star", "party", "sparkle", "heart", "star"][q], 10, 50 + q, 70, 1.6)
            pop("Bravo !", 0.3, 1500, 640, (230, 40, 60), 140, 7, -6)
        if txt.startswith("A, B, C"):
            for q in range(3): pop("ABC"[q], q * 0.9, 1350 + q * 170, 640 - (q % 2) * 60, LCOL[q * 2], 130, 3, (-8, 5, -3)[q])
    if sec == "outro" or (L and L["sec"] == "ref"):
        rnd = random.Random(7); d = ImageDraw.Draw(scene)
        cols = [(255, 40, 60), (40, 200, 80), (255, 214, 0), (255, 255, 255), (41, 121, 255), (255, 120, 0)]
        for i in range(45 if sec == "outro" else 25):
            sp = rnd.uniform(90, 200); x0 = rnd.uniform(0, W); ph = rnd.uniform(0, 30)
            yy = (t * sp + ph * sp) % (H + 100) - 50; xx = x0 + 30 * math.sin(t * 2 + i)
            a2 = t * 4 + i; s = 9; dx, dy = s * math.cos(a2), s * .5 * math.sin(a2)
            d.polygon([(xx - dx, yy - dy), (xx + dy, yy - dx), (xx + dx, yy + dy), (xx - dy, yy + dx)], fill=cols[i % 6] + (255,))
    if in_gap(t):
        g0, g1 = [g[:2] for g in GAPS if g[0] <= t < g[1]][0]
        for q in range(int((g1 - g0) / (BAR / 2)) + 1): burst(scene, A, t, g0 + q * BAR / 2, 960 + (420 if q % 2 else -420), 420, "note" if q % 2 else "notes", 5, 60 + q, 55, 1.3)
    d = ImageDraw.Draw(scene)   # glitter on the glowing A
    for i in range(5):
        a = max(0, math.sin(t * 3.3 + i * 1.9)) ** 4; twinkle(d, (780 + 25 * i) * S, (320 + 30 * (i % 3)) * S, 22 * a + 3, a)

def end_card(frame, t):
    bar = t2bar(t)
    if bar < END_BAR - 0.3: return
    u = ease((bar - END_BAR + 0.3) / 0.8)
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((W / 2 - 640, 290, W / 2 + 640, 610), radius=60, fill=(200, 40, 130, 215), outline=(255, 255, 255, 255), width=6)
    d.text((W / 2, 400), "La Folie des Petits", font=font(120), anchor="mm", fill=(255, 230, 120, 255), stroke_width=10, stroke_fill=(110, 10, 60, 255))
    d.text((W / 2, 540), "De A à Z… Bravo ! À bientôt avec Léti !", font=font(54, "SemiBold"), anchor="mm", fill=(255, 255, 255, 255), stroke_width=5, stroke_fill=(110, 10, 60, 255))
    im.putalpha(im.getchannel("A").point(lambda v: int(v * u))); frame.alpha_composite(im)

def load_assets():
    A = {}
    base = Image.open(os.path.join(D, "img.jpg")).convert("RGB").resize((W, H), Image.LANCZOS)
    A["base"] = np.ascontiguousarray(np.array(base))
    A["rigs"] = build_rigs()
    ef = ImageFont.truetype("/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf", 109)
    for k, ch in dict(star="⭐", note="🎵", notes="🎶", heart="❤️", sparkle="✨", party="🎉", ear="👂").items():
        im = Image.new("RGBA", (200, 160), (0, 0, 0, 0))
        ImageDraw.Draw(im).text((10, 10), ch, font=ef, embedded_color=True)
        A[k] = im.crop(im.getbbox())
    return A

def strip_alpha(t):
    a = 0
    for L in LINES:
        if L["sec"] in ("ref", "outro"):
            t0, t1 = bar2t(L["bar"]), bar2t(L["bar"] + L["n"])
            a = max(a, min(1, (t - t0 + 0.4) / 0.4, (t1 + 0.4 - t) / 0.4))
    return max(0, a)

def render_frame(A, t):
    bar = t2bar(t)
    scene = Image.fromarray(warp(A, poses(t))).convert("RGBA")
    draw_fx(scene, A, t)
    frame = scene
    L = line_at(bar)
    board(frame, t)
    if L and L["letter"]: letter_card(frame, t, L)
    alpha_strip(frame, t, strip_alpha(t))
    draw_lyrics(frame, t)
    end_card(frame, t)
    fa = min(1, t / 0.6, max(0, (DUR - t) / 1.2))
    if fa < 1: frame.alpha_composite(Image.new("RGBA", (W, H), (0, 0, 0, int(255 * (1 - fa)))))
    return frame.convert("RGB")

def render_segment(idx, f0, f1):
    A = load_assets(); out = os.path.join(D, f"seg{idx}.mp4")
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                          "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
    for fi in range(f0, f1): p.stdin.write(render_frame(A, fi / FPS).tobytes())
    p.stdin.close(); p.wait()

if __name__ == "__main__":
    if sys.argv[1] == "still":
        A = load_assets()
        for t in map(float, sys.argv[2:]): render_frame(A, t).save(os.path.join(D, f"still_{t:06.2f}.jpg"), quality=85)
    elif sys.argv[1] == "seg":
        render_segment(int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]))
