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

SEC_COL = dict(intro=(41, 90, 200), ref=(230, 40, 150), c1=(0, 150, 80), c2=(255, 120, 0), pause=(41, 90, 200), c3=(0, 140, 200), fin=(150, 60, 240), outro=(230, 40, 150))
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
    ele=[(250, 700, 235, 150), (75, 690, 85, 92), (480, 705, 48, 58)],
    zigo=[(730, 420, 235, 185), (780, 225, 45, 45), (700, 710, 190, 150), (545, 525, 82, 95)],
    bear=[(1050, 640, 160, 150), (1030, 790, 150, 70), (1180, 740, 42, 52)],
    ping=[(1340, 700, 150, 150), (1225, 700, 42, 62), (1462, 760, 46, 62)],
    monkey=[(180, 420, 140, 130), (200, 545, 90, 80), (38, 440, 46, 46), (310, 380, 42, 46)],
    frog=[(410, 455, 110, 100), (320, 490, 42, 42), (510, 480, 42, 42)],
    giraffe=[(1180, 330, 150, 112), (1150, 500, 80, 120)],
    n1=[(1170, 95, 55, 75)], n2=[(1290, 90, 58, 72)], n3=[(1415, 90, 58, 75)], n4=[(305, 290, 58, 62)], n5=[(452, 310, 52, 62)],
    n6=[(950, 300, 58, 62)], n7=[(1015, 440, 46, 56)], n7b=[(1420, 300, 52, 58)], n8=[(1285, 470, 56, 66)], n10=[(1420, 465, 82, 62)],
    sign=[(745, 130, 370, 120)], logo=[(170, 140, 150, 130)],
)
ZORDER = ["ele", "zigo", "bear", "ping", "monkey", "frog", "giraffe", "n1", "n2", "n3", "n4", "n5", "n6", "n7", "n7b", "n8", "n10", "sign", "logo"]
NUMPIV = dict(n1=(1170, 95), n2=(1290, 90), n3=(1415, 90), n4=(305, 290), n5=(452, 310), n6=(950, 300), n7=(1015, 440), n7b=(1420, 300), n8=(1285, 470), n10=(1420, 465))
RIGS = dict(
    ele=("ele", None, (250, 860)), ele_ear=("ele", [(70, 690, 82, 92)], (150, 690)), ele_hand=("ele", [(482, 705, 46, 58)], (450, 765)),
    zigo=("zigo", None, (720, 860)), zigo_head=("zigo", [(730, 420, 235, 185), (780, 225, 45, 45)], (730, 590)),
    zigo_hand=("zigo", [(545, 520, 82, 95)], (600, 605)),
    bear=("bear", None, (1040, 860)), bear_hand=("bear", [(1182, 740, 42, 52)], (1150, 765)),
    ping=("ping", None, (1340, 860)), ping_wl=("ping", [(1225, 690, 42, 62)], (1262, 722)), ping_wr=("ping", [(1462, 760, 46, 62)], (1420, 762)),
    monkey=("monkey", None, (190, 630)), mk_l=("monkey", [(35, 440, 46, 46)], (85, 472)), mk_r=("monkey", [(310, 378, 42, 46)], (285, 425)),
    frog=("frog", None, (410, 650)), giraffe=("giraffe", None, (1150, 650)),
    sign=("sign", None, (745, 130)), logo=("logo", None, (170, 140)),
    **{k: (k, None, v) for k, v in NUMPIV.items()},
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

# ---------------- counting data ----------------
WORDS = ["zéro", "un", "deux", "trois", "quatre", "cinq", "six", "sept", "huit", "neuf", "dix"]
NCOL = [(0, 0, 0), (230, 40, 60), (255, 170, 0), (40, 180, 70), (240, 60, 170), (30, 120, 240), (40, 190, 90), (140, 60, 220),
        (255, 120, 20), (0, 170, 190), (30, 100, 230)]
NUMOFF = CFG.get("numoff", {})
def nums_of(i, L):
    tx = L["text"]
    if i in map(int, NUMOFF): return [tuple(x) for x in NUMOFF[str(i)]]
    if tx == REF[0] or tx.startswith("Un, deux, trois"): return [(1, 0), (2, 1), (3, 2)]
    if tx == REF[1]: return [(4, 0), (5, 1), (6, 2)]
    if tx == REF[2]: return [(7, 0), (8, 1), (9, 2)]
    if tx == REF[3]: return [(10, 0.5)]
    if tx.startswith("Neuf… et dix"): return [(9, 0), (10, 2.5)]
    w = tx.split(" ")[0].lower()
    if w in WORDS and L["sec"] in ("c1", "c2", "c3"): return [(WORDS.index(w), 0)]
    return []
EVENTS = sorted((bar2t(L["bar"]) + b * BEATSEC, n) for i, L in enumerate(LINES) for n, b in nums_of(i, L))
ITEMS = {"Un": (1, ["sun"]), "Deux": (2, ["butterfly"]), "Trois": (3, ["bird"]), "Quatre": (4, ["flower"]), "Cinq": (5, ["balloon"]),
         "Six": (6, ["fish"]), "Sept": (7, ["star"]), "Huit": (8, ["cat"]), "Neuf": (9, ["gift"]),
         "Dix": (10, ["a_monkey", "a_frog", "a_ele", "a_gir", "a_bear", "a_ping", "a_robot", "a_dog", "a_rabbit", "a_cat"])}

def sec_at(t):
    L = line_at(t2bar(t))
    if L: return L["sec"]
    return "ref" if in_gap(t) and t > 20 else "intro"

def last_event(t, n=None):
    best = None
    for te, k in EVENTS:
        if te > t: break
        if n is None or k == n: best = (te, k)
    return best

def poses(t):
    b = real_beat(t); bar = t2bar(t); L = line_at(bar); sec = sec_at(t)
    g = dict(intro=0.5, ref=1.0, c1=0.65, c2=0.65, c3=0.7, pause=0.6, fin=1.1, outro=0.9).get(sec, 0.6)
    txt = L["text"] if L else ""; lb = (t - bar2t(L["bar"])) / BEATSEC if L else 0
    sw = math.sin(math.pi * b)
    P = dict(
        zigo=dict(rot=2 * g * sw, dy=-8 * g * hop(b)),
        zigo_head=dict(rot=3 * g * math.sin(math.pi * b + 0.7)),
        zigo_hand=dict(rot=10 * math.sin(math.pi * b), dy=-6 * hop(b)),
        monkey=dict(rot=3.5 * g * sw, dy=-9 * g * hop(b)),
        mk_l=dict(rot=16 * math.sin(math.pi * b)), mk_r=dict(rot=-16 * math.sin(math.pi * b + 1)),
        frog=dict(rot=-3 * g * sw, dy=-10 * g * hop(b + 0.5)),
        giraffe=dict(rot=3 * g * math.sin(math.pi * b + 1.2), dy=-7 * g * hop(b)),
        ele=dict(rot=-2.5 * g * sw, dy=-8 * g * hop(b + 0.5)),
        ele_ear=dict(sx=1 + 0.07 * math.sin(math.pi * b)), ele_hand=dict(rot=14 * math.sin(math.pi * b)),
        bear=dict(rot=2.5 * g * sw, dy=-9 * g * hop(b), sy=1 + 0.012 * g * math.cos(2 * math.pi * b)),
        bear_hand=dict(rot=14 * math.sin(math.pi * b + 1)),
        ping=dict(rot=-3.5 * g * sw, dy=-8 * g * hop(b + 0.5)),
        ping_wl=dict(rot=-16 * g * abs(math.sin(math.pi * b))), ping_wr=dict(rot=16 * g * abs(math.sin(math.pi * b))),
        logo=dict(sx=1 + 0.02 * max(0, 1 - (b % 1) * 3), sy=1 + 0.02 * max(0, 1 - (b % 1) * 3)),
        sign=dict(rot=1.2 * math.sin(math.pi * b / 2)),
    )
    for i, (k, (x, y)) in enumerate(NUMPIV.items()):
        n = 7 if k.startswith("n7") else int(k[1:])
        p = dict(dy=-6 * math.sin(t * 2 + i * 1.3), rot=4 * math.sin(t * 1.5 + i))
        ev = last_event(t, n)
        if ev:
            u = (t - ev[0]) / BEATSEC
            if u < 2.2:
                p["dy"] += -45 * hop(min(u / 1.2, 0.999)); s = 1 + 0.35 * max(0, math.sin(math.pi * min(1, u / 1.6)))
                p["sx"] = p["sy"] = s; p["rot"] += 12 * math.sin(u * 5) * (1 - u / 2.2)
        if txt.startswith("Aujourd'hui"):
            u = lb - i * 0.6
            if 0 <= u < 1.5: p["dy"] += -30 * hop(u / 1.5)
        P[k] = p
    if txt.startswith("Coucou") or txt.startswith("Bravo les amis") or txt.startswith("À bientôt"):
        P["zigo_hand"] = dict(rot=22 * math.sin(math.pi * b * 2)); P["mk_l"]["rot"] *= 1.6; P["ele_hand"]["rot"] *= 1.6
    if "tourne une fois" in txt:
        u = min(1, max(0, (lb - 2.5) / 4))
        for c in ("monkey", "frog", "giraffe", "ele", "bear", "ping", "zigo"):
            P[c]["rot"] = P[c].get("rot", 0) + 9 * math.sin(2 * math.pi * u)
    if sec in ("ref", "fin") or "Youpi" in txt or sec == "outro":
        for c in ("monkey", "frog", "giraffe", "ele", "bear", "ping"): P[c]["dy"] = P[c].get("dy", 0) * 1.4
    return P

# ---------------- instructive overlays ----------------
def text_img(txt, size, col, stroke=None):
    f = font(size); bb = f.getbbox(txt); w, h = bb[2] - bb[0] + 30, bb[3] - bb[1] + 30
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((15 - bb[0], 15 - bb[1]), txt, font=f, fill=col + (255,), stroke_width=stroke or max(3, size // 12), stroke_fill=(255, 255, 255, 255))
    return im

def number_line(frame, t, alpha):
    """1..10 strip at the top; numbers already counted light up, the current one grows with its word."""
    if alpha <= 0: return
    blk0 = max([b0 for b0 in BLOCKS if b0 <= t] or [-1])
    cnt = [(te, n) for te, n in EVENTS if blk0 <= te <= t]
    lit = {n for _, n in cnt}; cur = cnt[-1] if cnt else None
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.rounded_rectangle((150, 22, W - 150, 168), radius=60, fill=(255, 255, 255, 246), outline=(255, 200, 60, 255), width=6)
    for n in range(1, 11):
        x = 150 + 80 + (n - 1) * (W - 460) / 9; y = 95; r = 52
        if cur and n == cur[1]:
            u = (t - cur[0]) / BEATSEC; r = 52 * (1 + 0.45 * back_out(min(1, u * 2)) - 0.15 * min(1, max(0, u - 1)))
        on = n in lit
        d.ellipse((x - r, y - r, x + r, y + r), fill=(NCOL[n] if on else (225, 228, 235)) + (255,), outline=(255, 255, 255, 255), width=5)
        f = font(int(r * 1.15)); d.text((x, y + 2), str(n), font=f, anchor="mm", fill=(255, 255, 255, 255) if on else (170, 175, 190, 255),
                                         stroke_width=4 if on else 0, stroke_fill=tuple(int(c * 0.6) for c in NCOL[n]) + (255,))
    if alpha < 1: lay.putalpha(lay.getchannel("A").point(lambda v: int(v * alpha)))
    frame.alpha_composite(lay)
    if cur:
        u = (t - cur[0]) / BEATSEC; n = cur[1]
        if u < 3.5:
            x = 150 + 80 + (n - 1) * (W - 460) / 9
            sz = int(80 * back_out(min(1, u * 2.5))) + 4; im = text_img(WORDS[n], sz, NCOL[n], 1)
            pill = Image.new("RGBA", (im.width + 40, im.height + 10), (0, 0, 0, 0))
            ImageDraw.Draw(pill).rounded_rectangle((0, 0, pill.width - 1, pill.height - 1), radius=pill.height // 2, fill=(255, 255, 255, 245), outline=NCOL[n] + (255,), width=5)
            pill.alpha_composite(im, (20, 5))
            paste_c(frame, pill, min(max(x, 220), W - 220), 232, alpha=min(1, (3.5 - u) * 2) * alpha)

def count_panel(frame, A, t, L):
    """Couplet line: big digit + word, items appearing one by one with their count."""
    w0 = L["text"].split(" ")[0]
    if w0 not in ITEMS: return
    n, keys = ITEMS[w0]; t0 = bar2t(L["bar"]); t1 = bar2t(L["bar"] + L["n"])
    a = min(1, (t - t0) / 0.3, (t1 + 0.4 - t) / 0.4)
    if a <= 0: return
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    X0, X1, Y0, Y1 = 230, W - 230, 18, 330
    d.rounded_rectangle((X0, Y0, X1, Y1), radius=50, fill=(255, 255, 255, 246), outline=NCOL[n] + (255,), width=7)
    u = (t - t0) / BEATSEC
    dig = text_img(str(n), int(190 * back_out(min(1, u * 2))) + 4, NCOL[n], 10)
    paste_c(lay, dig, X0 + 150, Y0 + 125)
    wd = text_img(WORDS[n], 58, NCOL[n]); paste_c(lay, wd, X0 + 150, Y1 - 52)
    d.line((X0 + 290, Y0 + 30, X0 + 290, Y1 - 30), fill=NCOL[n] + (120,), width=4)
    rows = 1 if n <= 5 else 2; per = n if rows == 1 else (n + 1) // 2
    cell = min(250, (X1 - X0 - 340) / per); sz = int(min(125 if rows == 1 else 95, cell * 0.8))
    gap = min(0.75, 5.5 / max(n, 1))
    for i in range(n):
        ui = u - (0.6 + i * gap)
        if ui < 0: continue
        r, c = (0, i) if rows == 1 else (i // per, i % per)
        cx = X0 + 330 + cell * (c + 0.5) + (X1 - X0 - 340 - cell * per) / 2
        cy = (Y0 + Y1) / 2 - 15 if rows == 1 else Y0 + 85 + r * 140
        s = back_out(min(1, ui * 2.5)); key = keys[i % len(keys)]
        paste_c(lay, scaled(A, key, max(6, int(sz * s))), cx, cy + 6 * math.sin(t * 4 + i), rot=8 * math.sin(t * 3 + i))
        lab = text_img(str(i + 1), int(40 * s) + 2, NCOL[n], 4); paste_c(lay, lab, cx, cy + sz * 0.5 + 22)
    if a < 1: lay.putalpha(lay.getchannel("A").point(lambda v: int(v * a)))
    frame.alpha_composite(lay)

def big_digit(frame, t, te, n, x, y, dur=3.0):
    u = (t - te) / BEATSEC
    if not (0 <= u < dur * 2): return
    im = text_img(str(n), int(260 * back_out(min(1, u * 2))) + 4, NCOL[n], 12); a = min(1, (dur * 2 - u))
    paste_c(frame, im, x, y, rot=-6, alpha=a)
    wd = text_img(WORDS[n], int(80 * back_out(min(1, u * 2))) + 4, NCOL[n]); paste_c(frame, wd, x, y + 170, alpha=a)

# ---------------- fx ----------------
CENT = dict(zigo=(934, 540), monkey=(230, 540), frog=(525, 580), giraffe=(1510, 420), ele=(320, 896), bear=(1344, 820), ping=(1715, 896))
def draw_fx(scene, A, t):
    bar = t2bar(t); L = line_at(bar); sec = sec_at(t)
    if L:
        txt = L["text"]; lbeat = (t - bar2t(L["bar"])) / BEATSEC; T = lambda b: bar2t(L["bar"]) + b * BEATSEC
        def pop(w, at, x, y, c, size=95, dur=2.0, rot=-5):
            u = lbeat - at
            if 0 <= u < dur: pop_text(scene, w, x, y, int(size * back_out(u * 2.5)) + 1, min(1, (dur - u) * 2.5), c, rot)
        def emo(key, at, x, y, size=110, dur=3.0):
            u = lbeat - at
            if 0 <= u < dur: paste_c(scene, scaled(A, key, max(4, int(size * back_out(u * 2.5)))), x, y + 8 * math.sin(t * 5), rot=6 * math.sin(t * 4), alpha=min(1, (dur - u) * 2.5))
        if txt.startswith("Coucou les amis"):
            pop("Coucou !", 0.3, 1450, 620, (41, 90, 200), 110, 6, -6); emo("wave", 0.5, 560, 420, 110, 6)
        if txt.startswith("Vous êtes prêts"):
            pop("Oui !", 1.5, 330, 300, (0, 150, 80), 110, 4, -8); pop("Oui !", 2.5, 1560, 300, (230, 40, 150), 110, 4, 6)
        if txt.startswith("Aujourd'hui"): pop("On compte !", 1, 960, 330, (255, 120, 0), 110, 6)
        if "c'est parti" in txt: burst(scene, A, t, T(3), CENT["zigo"][0], 330, "star", 14, 3, 70, 1.8)
        if "tape dans tes doigts" in txt:
            for q in range(3): burst(scene, A, t, T(4 + q), [400, 1500, 960][q], [700, 700, 760][q], "clap", 5, 20 + q + int(bar), 70, 1.2)
            pop("Clap clap !", 4, 1560, 640, (30, 120, 240), 90, 3.5)
        if "tourne une fois" in txt: emo("spin", 3, 1560, 620, 130, 4.5); pop("On tourne !", 3.5, 380, 640, (140, 60, 220), 90, 4)
        if "Bravo, tu comptes" in txt:
            burst(scene, A, t, T(1.5), CENT["zigo"][0], 400, "star", 16, 9 + int(bar), 75, 2.0); pop("Bravo !", 1.5, 1500, 620, (230, 40, 60), 120, 5, -6)
        if txt.startswith("Alors les amis"): pop("?", 1, 1250, 420, (41, 90, 200), 160, 6, 10); emo("think", 0.5, 640, 380, 120, 7)
        if txt.startswith("Youpi"):
            for q in range(5): burst(scene, A, t, T(q * 1.4), [300, 1600, 700, 1250, 960][q], [400, 380, 300, 320, 600][q], ["star", "party", "sparkle", "heart", "star"][q], 10, 40 + q, 70, 1.6)
            pop("Youpiii !", 0.3, 960, 330, (230, 40, 150), 150, 7, -5)
        if "recommence" in txt:
            for q in range(4): burst(scene, A, t, T(q * 2), CENT[["monkey", "giraffe", "ele", "ping"][q]][0], CENT[["monkey", "giraffe", "ele", "ping"][q]][1] - 150, "notes", 5, 50 + q, 60)
        if "sans trembler" in txt: pop("Bravo !", 2, 1520, 620, (230, 40, 60), 110, 5)
        if txt.startswith("Tu as réussi") or txt.startswith("Bravo les amis"):
            burst(scene, A, t, T(0.3), 960, 400, "star", 16, 60 + int(bar), 75, 2.0); burst(scene, A, t, T(3), 960, 400, "sparkle", 14, 61 + int(bar), 70, 2.0)
            emo("trophy", 0.5, 1550, 600, 150, 7)
    if sec in ("fin",) or (L and L["text"].startswith("Youpi")):
        rnd = random.Random(7); d = ImageDraw.Draw(scene)
        cols = [(255, 40, 60), (40, 200, 80), (255, 214, 0), (255, 255, 255), (41, 121, 255), (255, 120, 0)]
        for i in range(60):
            sp = rnd.uniform(90, 200); x0 = rnd.uniform(0, W); ph = rnd.uniform(0, 30)
            yy = (t * sp + ph * sp) % (H + 100) - 50; xx = x0 + 30 * math.sin(t * 2 + i)
            a2 = t * 4 + i; s = 9; dx, dy = s * math.cos(a2), s * .5 * math.sin(a2)
            d.polygon([(xx - dx, yy - dy), (xx + dy, yy - dx), (xx + dx, yy + dy), (xx - dy, yy + dx)], fill=cols[i % 6] + (255,))
    if in_gap(t):
        g0, g1 = [g[:2] for g in GAPS if g[0] <= t < g[1]][0]
        for q in range(int((g1 - g0) / (BAR / 2)) + 1): burst(scene, A, t, g0 + q * BAR / 2, 960 + (420 if q % 2 else -420), 380, "note" if q % 2 else "notes", 5, 60 + q, 55, 1.3)
    # sparkle on the glowing ZIGO screen + antenna star
    d = ImageDraw.Draw(scene)
    for i, (x, y) in enumerate([(780 * S, 210 * S), (700 * S, 640 * S), (800 * S, 690 * S)]):
        a = (0.5 + 0.5 * math.sin(t * 3 + i * 2)) ** 2; twinkle(d, x, y, 30 * a + 6, a)

def camera(t):
    bar = t2bar(t)
    keys = [(-99, 1.0, 960, 540), (40, 1.0, 960, 540), (40.5, 1.4, 934, 560), (43.5, 1.4, 934, 560), (44.2, 1.0, 960, 540),
            (68, 1.0, 960, 540), (70, 1.12, 960, 520), (999, 1.12, 960, 520)]
    z, x, y = 1.0, 960, 540
    for a, b in zip(keys, keys[1:]):
        if a[0] <= bar < b[0]:
            u = ease((bar - a[0]) / (b[0] - a[0])); z, x, y = lerp(a[1], b[1], u), lerp(a[2], b[2], u), lerp(a[3], b[3], u); break
    if sec_at(t) in ("ref", "fin"): z *= 1 + 0.012 * max(0, 1 - (real_beat(t) % 1) * 4)
    return z, x, y

def end_card(frame, t):
    bar = t2bar(t)
    if bar < END_BAR - 0.3: return
    u = ease((bar - END_BAR + 0.3) / 0.8)
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((W / 2 - 640, 290, W / 2 + 640, 610), radius=60, fill=(30, 80, 170, 215), outline=(255, 255, 255, 255), width=6)
    d.text((W / 2, 400), "La Folie des Petits", font=font(120), anchor="mm", fill=(255, 230, 120, 255), stroke_width=10, stroke_fill=(20, 40, 110, 255))
    d.text((W / 2, 540), "1, 2, 3… Bravo ! À bientôt pour compter !", font=font(54, "SemiBold"), anchor="mm", fill=(255, 255, 255, 255), stroke_width=5, stroke_fill=(20, 40, 110, 255))
    im.putalpha(im.getchannel("A").point(lambda v: int(v * u))); frame.alpha_composite(im)

def load_assets():
    A = {}
    base = Image.open(os.path.join(D, "img.jpg")).convert("RGB").resize((W, H), Image.LANCZOS)
    A["base"] = np.ascontiguousarray(np.array(base))
    A["rigs"] = build_rigs()
    ef = ImageFont.truetype("/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf", 109)
    for k, ch in dict(star="⭐", note="🎵", notes="🎶", heart="❤️", sparkle="✨", clap="👏", spin="🔄", wave="👋", think="🤔", party="🎉",
                      trophy="🏆", gift="🎁", sun="☀️", butterfly="🦋", bird="🐦", flower="🌸", balloon="🎈", fish="🐟", cat="🐱",
                      a_monkey="🐵", a_frog="🐸", a_ele="🐘", a_gir="🦒", a_bear="🐻", a_ping="🐧", a_robot="🤖", a_dog="🐶", a_rabbit="🐰", a_cat="🐱").items():
        im = Image.new("RGBA", (200, 160), (0, 0, 0, 0))
        ImageDraw.Draw(im).text((10, 10), ch, font=ef, embedded_color=True)
        A[k] = im.crop(im.getbbox())
    return A

BLOCKS = sorted({bar2t(L["bar"]) for L in LINES if L["sec"] in ("ref", "fin") and L["text"] == REF[0]} |
                {bar2t(L["bar"]) for L in LINES if L["text"].startswith("Un, deux, trois")})
def numline_alpha(t):
    a = 0
    for L in LINES:
        if L["sec"] in ("ref", "fin") or L["text"].startswith("Un, deux, trois"):
            t0, t1 = bar2t(L["bar"]), bar2t(L["bar"] + L["n"])
            a = max(a, min(1, (t - t0 + 0.3) / 0.3, (t1 + 0.3 - t) / 0.3))
    return max(0, a)

def render_frame(A, t):
    bar = t2bar(t)
    scene = Image.fromarray(warp(A, poses(t))).convert("RGBA")
    draw_fx(scene, A, t)
    z, cx, cy = camera(t); vw, vh = W / z, H / z
    x0 = min(max(cx - vw / 2, 0), W - vw); y0 = min(max(cy - vh / 2, 0), H - vh)
    frame = scene.resize((W, H), Image.BILINEAR, box=(x0, y0, x0 + vw, y0 + vh)) if z > 1.001 else scene
    L = line_at(bar)
    number_line(frame, t, numline_alpha(t))
    if L and L["sec"] in ("c1", "c2", "c3"): count_panel(frame, A, t, L)
    if L and L["text"].startswith("Neuf… et dix"):
        for te, n in EVENTS:
            if n in (9, 10) and abs(te - bar2t(L["bar"]) - 1.3 * BEATSEC) < 3 * BEATSEC: big_digit(frame, t, te, n, 420 if n == 9 else 1500, 380)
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
