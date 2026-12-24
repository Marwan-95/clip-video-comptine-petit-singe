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
for i, t in enumerate(["Chut, chut, chut… écoutez !", "J'entends des grelots dans la nuit !", "Mais qui arrive par ici ?", "C'est le Père Noël, les amis !"]):
    add(2 * i, t, "intro")
c1 = ["Dans le ciel rempli d'étoiles,", "Une lumière brille au loin,", "Le Père Noël sort son étoile,", "Et prépare tous ses cadeaux du matin.",
      "Ses rennes courent sur les nuages,", "Leurs petits grelots font ding ding ding,", "Ils traversent tous les villages,", "Pour faire sourire les petits lutins !"]
for i, t in enumerate(c1): add(8 + 2 * i, t, "c1")
ref = ["Ho ho ho, le voilà !", "Le Père Noël arrive chez toi !", "Ding ding dong, son traîneau,", "Vole dans le ciel tout là-haut !",
       "Ho ho ho, quel bonheur !", "Il apporte des cadeaux par milliers !", "Ding ding dong, chante avec moi,", "C'est la magie de Noël ce soir !"]
for i, t in enumerate(ref): add(24 + 2 * i, t, "ref")
c2 = [("Milo regarde par la fenêtre,", False), ("Gaston saute sur son coussin,", False), ("Émile n'arrive plus à attendre,", False),
      ("Barnabé veut déjà son festin !", True), ("Lola aperçoit les étoiles,", True), ("Pipo glisse sur le chemin,", True),
      ("Et tous les amis chantent ensemble,", False), ("Pour accueillir le grand matin !", False)]
for i, (t, tp) in enumerate(c2): add(40 + 2 * i, t, "c2", top=tp)
fin = ref[:4] + [ref[0]] * 3
for i, t in enumerate(fin): add(56 + 2 * i, t, "fin")
add(70, "Joyeux Noël les petits !", "outro", 3)
END_BAR = 73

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

SEC_COL = dict(intro=(41, 90, 200), c1=(0, 150, 80), ref=(220, 30, 50), c2=(255, 120, 0), fin=(150, 60, 240), outro=(200, 30, 60))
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
# ellipses in source image coords (1500x844)
CHARS = dict(
    ping=[(1360, 715, 140, 150), (1245, 770, 42, 72), (1468, 760, 36, 72)],
    bear=[(1160, 555, 150, 125), (1125, 735, 125, 115)],
    giraffe=[(245, 590, 190, 150), (70, 590, 78, 58), (300, 785, 115, 75)],
    sign=[(755, 610, 315, 215)],
    monkey=[(270, 305, 150, 128), (325, 450, 95, 90), (120, 390, 58, 55), (420, 320, 48, 62)],
    frog=[(505, 175, 120, 140), (615, 110, 46, 56), (480, 285, 60, 50)],
    santa=[(790, 200, 175, 190)],
    ele=[(1160, 255, 150, 150), (1010, 240, 78, 112), (1290, 250, 52, 72), (1330, 380, 78, 72)],
)
ZORDER = ["ping", "bear", "giraffe", "sign", "monkey", "frog", "santa", "ele"]
# rig: (char, ellipse list or None for whole char, pivot)
RIGS = dict(
    ping=("ping", None, (1360, 860)), ping_wl=("ping", [(1245, 775, 42, 72)], (1268, 715)), ping_wr=("ping", [(1468, 765, 36, 72)], (1450, 718)),
    bear=("bear", None, (1140, 860)),
    giraffe=("giraffe", None, (300, 860)), gir_ear=("giraffe", [(68, 590, 78, 58)], (138, 592)),
    sign=("sign", None, (755, 830)),
    monkey=("monkey", None, (300, 540)), mk_arm=("monkey", [(422, 318, 48, 62)], (398, 385)), mk_thumb=("monkey", [(118, 385, 58, 55)], (168, 410)),
    frog=("frog", None, (500, 335)), frog_hand=("frog", [(615, 108, 46, 56)], (590, 168)),
    santa=("santa", None, (785, 395)),
    ele=("ele", None, (1150, 420)), ele_ear=("ele", [(1010, 240, 78, 112)], (1075, 245)), ele_trunk=("ele", [(1292, 250, 52, 72)], (1245, 330)),
    ele_hand=("ele", [(1332, 380, 78, 72)], (1268, 425)),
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

def gain(t):
    L = line_at(t2bar(t)); sec = L["sec"] if L else ("ref" if in_gap(t) and t > 30 else "intro")
    return dict(intro=0.35, c1=0.65, ref=1.0, c2=0.6, fin=1.1, outro=0.9).get(sec, 0.6)

def poses(t):
    b = real_beat(t); g = gain(t); bar = t2bar(t); L = line_at(bar)
    txt = L["text"] if L else ""; lb = (t - bar2t(L["bar"])) / BEATSEC if L else 0
    if in_gap(t) and t > 30: g = 1.0
    sw = math.sin(math.pi * b)
    P = dict(
        monkey=dict(rot=3 * g * sw, dy=-8 * g * hop(b)),
        mk_arm=dict(rot=14 * math.sin(math.pi * b)),
        mk_thumb=dict(dy=-10 * hop(b), rot=4 * sw),
        frog=dict(rot=-3 * g * sw, dy=-9 * g * hop(b + 0.5)),
        frog_hand=dict(rot=16 * math.sin(math.pi * b + 1)),
        santa=dict(rot=2.2 * g * math.sin(math.pi * b + 0.6), dy=-4 * g * hop(b)),
        ele=dict(rot=-2.5 * g * sw, dy=-6 * g * hop(b + 0.5)),
        ele_ear=dict(sx=1 + 0.07 * math.sin(2 * math.pi * b / 2)),
        ele_trunk=dict(rot=9 * math.sin(math.pi * b)),
        ele_hand=dict(rot=10 * math.sin(math.pi * b + 2)),
        giraffe=dict(rot=3 * g * math.sin(math.pi * b + 1.2), dy=-7 * g * hop(b)),
        gir_ear=dict(rot=10 * math.sin(2 * math.pi * b / 2)),
        bear=dict(rot=2 * g * sw, dy=-9 * g * hop(b + 0.5), sy=1 + 0.012 * g * math.cos(2 * math.pi * b)),
        ping=dict(rot=-3.5 * g * sw, dy=-8 * g * hop(b)),
        ping_wl=dict(rot=-14 * g * abs(math.sin(math.pi * b))),
        ping_wr=dict(rot=14 * g * abs(math.sin(math.pi * b))),
    )
    if L and L["sec"] in ("ref", "fin") or (in_gap(t) and t > 30):
        k = 1 + 0.018 * max(0, 1 - (b % 1) * 3); P["sign"] = dict(sx=k, sy=k)
    if "Ho ho ho" in txt and lb < 4:
        P["santa"] = dict(rot=3 * math.sin(lb * math.pi * 4), dy=-7 * abs(math.sin(lb * math.pi * 2)), sy=1 + 0.02 * math.sin(lb * math.pi * 4))
    if txt.startswith("C'est le Père Noël"):
        u = ease(lb / 2); P["santa"] = dict(rot=4 * math.sin(lb * math.pi * 2) * u, dy=-10 * hop(lb))
    if txt.startswith("Milo"):
        P["monkey"] = dict(rot=7 * ease(lb / 1.5) + 2 * sw, dy=-6 * hop(b)); P["mk_arm"] = dict(rot=22 * math.sin(math.pi * b * 2))
    if txt.startswith("Gaston"):
        P["frog"] = dict(dy=-20 * hop(lb), sy=1 - 0.05 * max(0, 1 - (lb % 1) * 5), rot=4 * math.sin(math.pi * lb))
    if txt.startswith("Émile"):
        P["ele"] = dict(dx=7 * math.sin(lb * math.pi * 4), rot=2 * sw, dy=-6 * hop(b))
        P["ele_ear"] = dict(sx=1 + 0.12 * math.sin(lb * math.pi * 2)); P["ele_trunk"] = dict(rot=18 * math.sin(lb * math.pi * 2))
    if txt.startswith("Barnabé"):
        P["bear"] = dict(dy=-22 * hop(lb), rot=4 * math.sin(math.pi * lb), sy=1 + 0.02 * math.sin(2 * math.pi * lb))
    if txt.startswith("Lola"):
        P["giraffe"] = dict(rot=-7 * ease(lb / 1.5) + 2 * sw, dy=-10 * ease(lb / 1.5)); P["gir_ear"] = dict(rot=18 * math.sin(math.pi * lb * 2))
    if txt.startswith("Pipo"):
        P["ping"] = dict(dx=-22 * math.sin(math.pi * lb / 2), rot=9 * math.sin(math.pi * lb / 2), dy=-4 * hop(b))
        P["ping_wl"] = dict(rot=-25 * abs(math.sin(math.pi * b))); P["ping_wr"] = dict(rot=25 * abs(math.sin(math.pi * b)))
    if "tous les amis" in txt or "grand matin" in txt:
        for k in ("monkey", "frog", "ele", "giraffe", "bear", "ping"): P[k]["dy"] = P[k].get("dy", 0) * 1.8
    if L and L["sec"] == "outro":
        for k in ("monkey", "frog", "ele", "giraffe", "bear", "ping", "santa"): P[k]["dy"] = -14 * hop(b + hash(k) % 4 / 4)
    return P

# ---------------- fx ----------------
LIGHTS = [(1325 * S, 30 * S, 1.6)] + [(x * S, y * S, .7) for x, y in [
    (1290, 120), (1350, 170), (1300, 230), (1385, 260), (1320, 320), (1400, 360), (1270, 380), (1440, 430), (1350, 440),
    (35, 60), (95, 40), (160, 70), (210, 120), (20, 170), (1440, 80), (1470, 200), (1400, 520), (1450, 560), (330, 140), (260, 170)]]
def lights(scene, t, k=1.0):
    d = ImageDraw.Draw(scene)
    for i, (x, y, s) in enumerate(LIGHTS):
        a = (0.5 + 0.5 * math.sin(t * 2.6 + i * 2.1)) ** 2 * k
        twinkle(d, x, y, 26 * s * (0.6 + 0.4 * a), a)

def snow(scene, t, n=70):
    rnd = random.Random(5); d = ImageDraw.Draw(scene)
    for i in range(n):
        sp = rnd.uniform(40, 110); x0 = rnd.uniform(0, W); ph = rnd.uniform(0, 50); r = rnd.uniform(2, 6)
        y = (t * sp + ph * sp) % (H + 40) - 20; x = x0 + 25 * math.sin(t * 0.8 + i)
        d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255, 210))

def sleigh(scene, A, u, y0, size=110, seed=1):
    if not (0 <= u <= 1): return
    x = lerp(W + 350, -450, u); y = y0 - 60 * math.sin(math.pi * u)
    rnd = random.Random(seed); d = ImageDraw.Draw(scene)
    for i in range(26):  # sparkle trail
        q = i / 26; tx = x + size * 2.2 + q * 520; ty = y + 25 + 60 * math.sin(math.pi * min(1, u + q * 0.25)) * 0 + rnd.uniform(-25, 25) + q * 40
        twinkle(d, tx, ty, 14 * (1 - q) + 3, (1 - q) * (0.5 + 0.5 * math.sin(i * 1.7 + u * 40)), (255, 230, 120))
    bob = lambda k: 10 * math.sin(u * 50 + k)
    paste_c(scene, scaled(A, "deer", size), x - size * 0.1, y + bob(0))
    paste_c(scene, scaled(A, "deer", size), x + size * 0.75, y + bob(1.5))
    paste_c(scene, scaled(A, "santa_e", int(size * 0.85)), x + size * 1.85, y - size * 0.25 + bob(3))
    paste_c(scene, scaled(A, "sled", int(size * 1.25), flip=True), x + size * 1.85, y + size * 0.15 + bob(3))

def gifts_rain(scene, A, t, t0, dur, seed=0, n=16):
    u = (t - t0) / dur
    if not (0 <= u < 1): return
    rnd = random.Random(seed)
    for i in range(n):
        st = rnd.uniform(0, 0.55); v = (u - st) / 0.45
        if not (0 <= v < 1): continue
        paste_c(scene, scaled(A, rnd.choice(["gift", "gift", "candy", "star"]), rnd.randint(60, 95)), rnd.uniform(80, W - 80),
                -80 + (H + 160) * v, rot=rnd.uniform(-1, 1) * 300 * v, alpha=min(1, (1 - v) * 4))

CENT = dict(monkey=(345, 380), frog=(650, 225), santa=(1010, 260), ele=(1485, 330), bear=(1485, 760), giraffe=(330, 760), ping=(1740, 900))

def draw_fx(scene, A, t):
    bar = t2bar(t); L = line_at(bar)
    if L:
        txt = L["text"]; lbeat = (t - bar2t(L["bar"])) / BEATSEC; T = lambda b: bar2t(L["bar"]) + b * BEATSEC
        def pop(w, at, x, y, c, size=95, dur=2.0, rot=-5):
            u = lbeat - at
            if 0 <= u < dur: pop_text(scene, w, x, y, int(size * back_out(u * 2.5)) + 1, min(1, (dur - u) * 2.5), c, rot)
        def emo(key, at, x, y, size=110, dur=3.0):
            u = lbeat - at
            if 0 <= u < dur: paste_c(scene, scaled(A, key, max(4, int(size * back_out(u * 2.5)))), x, y + 8 * math.sin(t * 5), rot=6 * math.sin(t * 4), alpha=min(1, (dur - u) * 2.5))
        if txt.startswith("Chut"):
            emo("shush", 0.2, 1010, 330, 150, 6.5)
            for q in range(3): pop("Chut !", q * 1.2 + 0.2, 1350 + q * 120, 150 + (q % 2) * 60, (41, 90, 200), 80, 1.4, (-8, 4, -2)[q])
        if "grelots dans la nuit" in txt:
            for q in range(4): burst(scene, A, t, T(q * 1.5 + 0.5), [500, 1450, 700, 1250][q], [220, 250, 300, 200][q], "bell", 5, 20 + q, 70, 1.4)
            pop("Ding ding !", 1.5, 1400, 160, (230, 160, 0), 90, 4)
        if "qui arrive" in txt:
            pop("?", 0.2, 400, 160, (41, 90, 200), 150, 3, 10); pop("?", 1.0, 1520, 140, (220, 30, 50), 130, 3, -10); pop("?", 1.8, 1000, 120, (0, 150, 80), 120, 3)
            sleigh(scene, A, (lbeat - 0.5) / 7.5, 150, 70, 3)
        if txt.startswith("C'est le Père Noël"):
            pop("Ho ho ho !", 0.6, 1380, 140, (220, 30, 50), 120, 5, -6)
            burst(scene, A, t, T(0.3), 1010, 260, "sparkle", 14, 4, 70, 1.8)
        if "rempli d'étoiles" in txt:
            d = ImageDraw.Draw(scene); rnd = random.Random(9)
            for i in range(30):
                x, y = rnd.uniform(0, W), rnd.uniform(0, 260); st = rnd.uniform(0, 4)
                a = min(1, max(0, (lbeat - st) * 2)) * (0.5 + 0.5 * math.sin(t * 6 + i)) * min(1, (8 - lbeat) * 2)
                twinkle(d, x, y, 22, a)
        if "lumière brille" in txt:
            u = min(1, lbeat / 2) * min(1, (8 - lbeat) / 1.5); cx, cy = 1325 * S, 32 * S
            g = Image.new("RGBA", (500, 500), (0, 0, 0, 0)); gd = ImageDraw.Draw(g)
            for r in range(240, 0, -12): gd.ellipse((250 - r, 250 - r, 250 + r, 250 + r), fill=(255, 240, 150, int(14 * u)))
            for k in range(12):
                a = k * math.pi / 6 + t * 0.6; gd.line((250, 250, 250 + 240 * math.cos(a), 250 + 240 * math.sin(a)), fill=(255, 245, 180, int(120 * u)), width=6)
            scene.alpha_composite(g, (int(cx - 250), int(cy - 250)))
        if "sort son étoile" in txt:
            emo("bigstar", 0.5, 1560, 120, 170, 6.5); burst(scene, A, t, T(0.6), 1560, 120, "sparkle", 12, 5, 60, 1.6)
        if "prépare tous ses cadeaux" in txt:
            for q in range(4): burst(scene, A, t, T(q * 2), 1010 + (300 if q % 2 else -300), 330, "gift", 6, 30 + q, 75, 1.4)
            pop("Des cadeaux !", 1, 1010, 120, (220, 30, 50), 95, 5)
        if "rennes courent" in txt: sleigh(scene, A, lbeat / 8, 170, 115, 4)
        if "ding ding ding" in txt or "Ding ding dong" in txt:
            for q in range(3): pop("Ding !" if q < 2 else "Dong !", q * 1.3 + 0.8, 1300 + q * 170, 150 + (q % 2) * 70, [(230, 160, 0), (220, 30, 50), (0, 150, 80)][q], 90, 1.6, (-8, 5, -3)[q])
            for q in range(3): emo("bell", q * 1.3 + 0.6, 560 + q * 100, 140 + (q % 2) * 50, 90, 1.6)
        if "traversent tous les villages" in txt: sleigh(scene, A, lbeat / 8, 120, 90, 5)
        if "petits lutins" in txt:
            emo("elf", 0.5, 1600, 600, 160, 7); emo("elf2", 1.5, 300, 520, 150, 6); pop("Sourire !", 2, 1000, 140, (0, 150, 80), 100, 5)
        if "le voilà" in txt: pop("Ho ho ho !", 0.2, 1350, 150, (220, 30, 50), 125, 5, -6)
        if "arrive chez toi" in txt:
            emo("house", 0.5, 1650, 220, 150, 6.5); burst(scene, A, t, T(0.5), 1650, 220, "sparkle", 10, 7, 55)
        if "Vole dans le ciel" in txt: sleigh(scene, A, lbeat / 8, 140, 120, 6 + int(bar))
        if "quel bonheur" in txt:
            pop("Ho ho ho !", 0.2, 1350, 150, (220, 30, 50), 125, 4, -6)
            for q in range(4): burst(scene, A, t, T(q * 2 + 0.5), CENT["santa"][0], CENT["santa"][1], "heart", 7, 50 + q, 60, 1.5)
        if "par milliers" in txt: gifts_rain(scene, A, t, T(0), BAR * 2.2, 11, 22)
        if "chante avec moi" in txt:
            for q, k in enumerate(["monkey", "frog", "ele", "giraffe", "bear", "ping"]): burst(scene, A, t, T(q + 0.5), CENT[k][0], CENT[k][1] - 120, "notes", 5, 70 + q, 55, 1.4)
        if "magie de Noël" in txt:
            burst(scene, A, t, T(0.3), 960, 400, "sparkle", 16, 8, 80, 2.0); burst(scene, A, t, T(3), 960, 400, "star", 16, 9, 70, 2.0)
            pop("Magie !", 1, 960, 150, (150, 60, 240), 130, 5)
        if L["sec"] == "c2":
            who = {"Milo": "monkey", "Gaston": "frog", "Émile": "ele", "Barnabé": "bear", "Lola": "giraffe", "Pipo": "ping"}.get(txt.split(" ")[0])
            if who:
                cx, cy = CENT[who]; name = txt.split(" ")[0]
                nx, ny = dict(bear=(1225, 560), giraffe=(640, 560), ping=(1480, 640), frog=(930, 95)).get(who, (cx + (-260 if cx > 1300 else 280), cy - 230))
                pop(name + " !", 0.3, nx, ny, [(220, 30, 50), (0, 150, 80), (41, 90, 200)][len(name) % 3], 105, 7, -6)
            if who == "monkey":
                emo("window", 0.3, 120, 240, 160, 7)
            if who == "frog":
                for q in range(4): burst(scene, A, t, T(q * 2), 650, 330, "star", 6, 80 + q, 45, 1.0)
            if who == "ele":
                emo("clock", 0.5, 1700, 140, 130, 7); pop("Vite !", 2, 1250, 120, (220, 30, 50), 100, 5)
            if who == "bear":
                emo("cookie", 0.5, 1260, 380, 120, 7); emo("honey", 1.2, 1700, 380, 120, 6.5); emo("cake", 2, 1500, 300, 110, 6)
            if who == "giraffe":
                d = ImageDraw.Draw(scene); rnd = random.Random(12)
                for i in range(18):
                    x, y = rnd.uniform(40, 1000), rnd.uniform(250, 520); st = rnd.uniform(0, 3)
                    twinkle(d, x, y, 26, min(1, max(0, (lbeat - st) * 2)) * (0.55 + 0.45 * math.sin(t * 6 + i)) * min(1, (8 - lbeat) * 2))
            if who == "ping": pop("Wiii !", 1, 1600, 990, (41, 90, 200), 100, 5)
            if "tous les amis" in txt:
                for q, k in enumerate(["monkey", "frog", "ele", "giraffe", "bear", "ping", "santa"]): burst(scene, A, t, T(q * 1.1 + 0.3), CENT[k][0], CENT[k][1] - 130, "notes", 5, 90 + q, 55, 1.4)
            if "grand matin" in txt:
                u = min(1, lbeat / 3) * min(1, (8 - lbeat) / 1.5)
                g = Image.new("RGBA", (W, H), (255, 190, 90, int(70 * u))); scene.alpha_composite(g)
                emo("sun", 0.3, 1560, 120, 160, 7.5)
        if L["sec"] == "outro":
            pop("Joyeux Noël !", 0.3, 960, 170, (220, 30, 50), 150, 9, -4)
            for q in range(6): burst(scene, A, t, T(q * 1.2), [300, 1600, 700, 1250, 960, 450][q], [300, 280, 200, 220, 420, 500][q], ["star", "sparkle", "gift", "heart", "star", "tree"][q], 10, 100 + q, 65, 1.6)
    if 56 <= bar < 70:  # confetti in final refrains
        rnd = random.Random(7); d = ImageDraw.Draw(scene); t0 = bar2t(56)
        cols = [(255, 40, 60), (40, 200, 80), (255, 214, 0), (255, 255, 255), (41, 121, 255), (255, 120, 0)]
        for i in range(70):
            sp = rnd.uniform(90, 200); x0 = rnd.uniform(0, W); ph = rnd.uniform(0, 30)
            yy = ((t - t0) * sp + ph * sp) % (H + 100) - 50; xx = x0 + 30 * math.sin(t * 2 + i)
            a2 = t * 4 + i; s = 9; dx, dy = s * math.cos(a2), s * .5 * math.sin(a2)
            d.polygon([(xx - dx, yy - dy), (xx + dy, yy - dx), (xx + dx, yy + dy), (xx - dy, yy + dx)], fill=cols[i % 6] + (255,))
    if in_gap(t):
        g0, g1 = [g[:2] for g in GAPS if g[0] <= t < g[1]][0]
        if t > 30:
            for q in range(int((g1 - g0) / (BAR / 2)) + 1): burst(scene, A, t, g0 + q * BAR / 2, 960 + (420 if q % 2 else -420), 330, "note" if q % 2 else "bell", 5, 60 + q, 55, 1.3)
            if g1 - g0 > 5: sleigh(scene, A, (t - g0) / (g1 - g0), 130, 110, 7)

def camera(t):
    bar = t2bar(t)
    sz = lambda k: (1.55,) + CENT[k]
    keys = [(-99, 1.0, 960, 540), (0, 1.0, 960, 540), (6, 1.0, 960, 540), (6.6, 1.5, 1010, 380), (7.6, 1.5, 1010, 380), (8, 1.0, 960, 540),
            (40, 1.0, 960, 540)]
    for i, k in enumerate(["monkey", "frog", "ele", "bear", "giraffe", "ping"]):
        z, x, y = sz(k) if k != "giraffe" else (1.35, 420, 600); b0 = 40 + 2 * i
        keys += [(b0 + 0.35, z, x, y), (b0 + 1.8, z, x, y)]
    keys += [(52.4, 1.0, 960, 540), (70, 1.0, 960, 540), (73, 1.15, 960, 470), (999, 1.15, 960, 470)]
    z, x, y = 1.0, 960, 540
    for a, b in zip(keys, keys[1:]):
        if a[0] <= bar < b[0]:
            u = ease((bar - a[0]) / (b[0] - a[0])); z, x, y = lerp(a[1], b[1], u), lerp(a[2], b[2], u), lerp(a[3], b[3], u); break
    L = line_at(bar)
    if (L and L["sec"] in ("ref", "fin")): z *= 1 + 0.012 * max(0, 1 - (real_beat(t) % 1) * 4)
    return z, x, y

def end_card(frame, t):
    bar = t2bar(t)
    if bar < END_BAR - 0.3: return
    u = ease((bar - END_BAR + 0.3) / 0.8)
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((W / 2 - 640, 290, W / 2 + 640, 610), radius=60, fill=(170, 20, 40, 215), outline=(255, 255, 255, 255), width=6)
    d.text((W / 2, 400), "La Folie des Petits", font=font(120), anchor="mm", fill=(255, 230, 120, 255), stroke_width=10, stroke_fill=(90, 10, 20, 255))
    d.text((W / 2, 540), "Joyeux Noël à tous !  À bientôt !", font=font(58, "SemiBold"), anchor="mm", fill=(255, 255, 255, 255), stroke_width=5, stroke_fill=(90, 10, 20, 255))
    im.putalpha(im.getchannel("A").point(lambda v: int(v * u))); frame.alpha_composite(im)

def load_assets():
    A = {}
    base = Image.open(os.path.join(D, "img.jpg")).convert("RGB").resize((W, H), Image.LANCZOS)
    A["base"] = np.ascontiguousarray(np.array(base))
    A["rigs"] = build_rigs()
    ef = ImageFont.truetype("/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf", 109)
    for k, ch in dict(star="⭐", bigstar="🌟", note="🎵", notes="🎶", heart="❤️", sparkle="✨", bell="🔔", gift="🎁", candy="🍬", deer="🦌",
                      sled="🛷", santa_e="🎅", shush="🤫", elf="🧝", elf2="🧝‍♀️", house="🏠", window="🪟", clock="⏰", cookie="🍪", honey="🍯",
                      cake="🎂", sun="☀️", tree="🎄").items():
        im = Image.new("RGBA", (200, 160), (0, 0, 0, 0))
        ImageDraw.Draw(im).text((10, 10), ch, font=ef, embedded_color=True)
        A[k] = im.crop(im.getbbox())
    return A

def render_frame(A, t):
    bar = t2bar(t)
    scene = Image.fromarray(warp(A, poses(t))).convert("RGBA")
    dk = 0.0
    if bar < 6.3: dk = 1.0 if bar < 5.8 else 1 - ease((bar - 5.8) / 0.5)
    lights(scene, t, 1.0 + dk)
    if dk > 0: darkness(scene, dk, (1010, 330, 330 + 60 * math.sin(t)))
    draw_fx(scene, A, t)
    snow(scene, t)
    z, cx, cy = camera(t); vw, vh = W / z, H / z
    x0 = min(max(cx - vw / 2, 0), W - vw); y0 = min(max(cy - vh / 2, 0), H - vh)
    frame = scene.resize((W, H), Image.BILINEAR, box=(x0, y0, x0 + vw, y0 + vh)) if z > 1.001 else scene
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
