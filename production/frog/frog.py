import math, os, sys, subprocess, random, json
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

D = os.path.dirname(os.path.abspath(__file__))
W, H, FPS = 1920, 1080, 25
S = W / 1672
CFG = json.load(open(os.path.join(D, "timing.json")))
BAR = CFG["bar"]          # seconds per bar (4 beats)
DUR = CFG["dur"]

# ---------------- lyrics (logical bar, n bars, text, section) ----------------
LINES = []
def add(bar, text, sec, n=2): LINES.append(dict(bar=bar, n=n, text=text, sec=sec))
add(0, "Attention, attention !", "intro"); add(2, "La grenouille arrive en chanson !", "intro")
c1 = ["Dans la mare il fait tout noir,", "Une grenouille sort ce soir,", "Elle met ses lunettes dorées,",
      "Et ses petites pattes vont danser !", "Elle saute sur un nénuphar,", "Elle fait tourner son foulard,",
      "Les poissons sortent de leur maison,", "Pour faire la fête avec Gaston !"]
for i, t in enumerate(c1): add(4 + 2 * i, t, "c1")
ref = ["Croa croa, disco disco !", "La grenouille saute dans l'eau !", "Croa croa, tourne encore !",
       "Elle danse jusqu'à l'aurore !", "Un pas devant, deux pas derrière,", "On remue les petites derrières !",
       "Croa croa, disco disco !", "Plouf ! Tout le monde dans l'eau !"]
for i, t in enumerate(ref): add(20 + 2 * i, t, "ref")
c2 = ["Le canard arrive en courant,", "Le petit crabe tape des pinces,", "La tortue danse lentement,",
      "Et le poisson fait des grimaces !"]
for i, t in enumerate(c2): add(36 + 2 * i, t, "c2")
fin = ["Croa croa, disco disco !", "La grenouille saute dans l'eau !", "Croa croa, tourne encore !",
       "Toute la mare est en folie !"]
for k in range(2):
    for i, t in enumerate(fin): add(44 + 8 * k + 2 * i, t, "fin")
add(60, "Chut… la fête est terminée.", "outro"); add(62, "La grenouille va se coucher !", "outro", 3)
END_BAR = 65

# line start times in seconds from the sung track
LINE_T = CFG["starts"]
ANCH = [(LINE_T[i], L["bar"]) for i, L in enumerate(LINES)] + [(CFG.get("end_t", LINE_T[-1] + 3 * BAR), END_BAR)]
# instrumental gaps (no singing): (start time, logical bar where the gap sits)
GAPS = [(LINE_T[i] + LINES[i]["n"] * BAR, LINE_T[i + 1], LINES[i + 1]["bar"] - 1e-4)
        for i in range(len(LINES) - 1) if LINE_T[i + 1] - LINE_T[i] > LINES[i]["n"] * BAR + 0.5]
for g0, g1, gb in GAPS: ANCH.append((g0, gb))
ANCH.sort()
PHASE = CFG.get("phase", 0.37)
def real_beat(t): return (t - PHASE) / (BAR / 4)
def in_gap(t): return any(g0 <= t < g1 for g0, g1, _ in GAPS)
def t2bar(t):
    for g0, g1, gb in GAPS:
        if g0 <= t < g1: return gb
    if t <= ANCH[0][0]: return ANCH[0][1] + (t - ANCH[0][0]) / BAR
    for (ta, ba), (tb, bb) in zip(ANCH, ANCH[1:]):
        if t < tb: return ba + (t - ta) / (tb - ta) * (bb - ba)
    return ANCH[-1][1] + (t - ANCH[-1][0]) / BAR
def bar2t(b):
    if b <= ANCH[0][1]: return ANCH[0][0] + (b - ANCH[0][1]) * BAR
    for (ta, ba), (tb, bb) in zip(ANCH, ANCH[1:]):
        if b < bb: return ta + (b - ba) / (bb - ba) * (tb - ta)
    return ANCH[-1][0] + (b - ANCH[-1][1]) * BAR
def line_at(bar):
    if any(abs(bar - gb) < 1e-6 for _, _, gb in GAPS): return None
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

def load_assets():
    A = {}
    A["bg"] = Image.open(os.path.join(D, "bg_clean2.png")).convert("RGB").resize((W, int(941 * S)), Image.LANCZOS).convert("RGBA")
    def cut(name, ox, oy, fx, fy):
        m = Image.open(os.path.join(D, name)).convert("RGBA"); bb = m.getbbox(); m = m.crop(bb)
        im = m.resize((int(m.width * S), int(m.height * S)), Image.LANCZOS)
        # pivot (fx, fy) given in full-image coords
        return dict(im=im, pivot_local=((fx - ox - bb[0]) * S, (fy - oy - bb[1]) * S), pivot_scene=(fx * S, fy * S))
    A["frog"] = cut("frog_cut.png", 150, 0, 560, 875)
    A["turtle"] = cut("turtle_cut.png", 1390, 590, 1530, 785)
    A["bug"] = cut("bug_cut.png", 1480, 800, 1540, 878)
    ef = ImageFont.truetype("/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf", 109)
    for k, ch in dict(duck="🦆", crab="🦀", fish1="🐟", fish2="🐠", puffer="🐡", star="⭐", note="🎵", notes="🎶",
                      moon="🌙", sparkle="✨", drop="💦", zzz="💤", heart="💚", party="🎉").items():
        im = Image.new("RGBA", (160, 160), (0, 0, 0, 0))
        ImageDraw.Draw(im).text((10, 10), ch, font=ef, embedded_color=True)
        A[k] = im.crop(im.getbbox())
    # soft spotlight mask
    yy, xx = np.mgrid[0:H, 0:W]
    A["spot"] = lambda cx, cy, r: None
    return A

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

def draw_sprite(scene, spr, p, shadow=None):
    mk = spr["im"]; sx, sy = p.get("sx", 1), p.get("sy", 1)
    flip = sx < 0; sx = abs(sx)
    w = max(2, int(mk.width * sx)); h = max(2, int(mk.height * sy))
    im = mk.resize((w, h), Image.BILINEAR)
    fx, fy = spr["pivot_local"][0] * sx, spr["pivot_local"][1] * sy
    if flip: im = im.transpose(Image.FLIP_LEFT_RIGHT); fx = w - fx
    R = int(max(w, h) * 1.1)
    pad = Image.new("RGBA", (2 * R, 2 * R), (0, 0, 0, 0)); pad.paste(im, (int(R - fx), int(R - fy)))
    if p.get("rot"): pad = pad.rotate(p["rot"], resample=Image.BICUBIC)
    X, Y = spr["pivot_scene"]
    if shadow:
        k = max(0.4, 1 + p.get("dy", 0) / 260)
        sh = Image.new("RGBA", (500, 90), (0, 0, 0, 0))
        ImageDraw.Draw(sh).ellipse((250 - shadow * k, 45 - 25 * k, 250 + shadow * k, 45 + 25 * k), fill=(20, 60, 20, int(100 * k)))
        sh = sh.filter(ImageFilter.GaussianBlur(10))
        scene.alpha_composite(sh, (int(X + p.get("dx", 0) - 250), int(Y - 50)))
    scene.paste(pad, (int(X + p.get("dx", 0) - R), int(Y + p.get("dy", 0) - R)), pad)

# ---------------- frog choreography ----------------
def frog_pose(t):
    bar = t2bar(t); beat = real_beat(t)
    p = dict(dx=0, dy=0, sx=1, sy=1, rot=0)
    if in_gap(t):  # instrumental: free dance on the beat
        ph = beat % 1; h = hop(ph) if int(beat) % 2 == 0 else 0
        p["dy"] = -55 * h; p["rot"] = 7 * math.sin(math.pi * beat / 2); p["dx"] = 25 * math.sin(math.pi * beat / 2)
        p["sy"] = 1 + 0.04 * h; return p
    b = abs(math.sin(math.pi * beat))
    p["sy"] = 1 - 0.02 * (1 - b); p["sx"] = 1 + 0.012 * (1 - b); p["rot"] = 2 * math.sin(math.pi * beat)
    L = line_at(bar)
    if not L: return p
    txt = L["text"]; lb = bar - L["bar"]; lbeat = lb * 4
    def jumps(hgt=70, count=None, start=0):
        if lbeat < start or (count is not None and lbeat >= start + count): return
        ph = (lbeat - start) % 1; h = hop(ph); p["dy"] = -hgt * h
        sq = max(0, 1 - ph * 6) if ph < 0.15 else (max(0, (ph - 0.88) * 8) if ph > 0.88 else 0)
        p["sy"] = 1 - 0.09 * sq + 0.05 * h; p["sx"] = 1 + 0.08 * sq - 0.03 * h
    def bigjump(at, hgt=200, dur=1.6):
        u = (lbeat - at) / dur
        if 0 <= u < 1:
            p["dy"] = -hgt * hop(u); p["sy"] = 1 + 0.08 * hop(u); p["sx"] = 1 - 0.05 * hop(u)
            p["rot"] = -8 * math.sin(2 * math.pi * u)
        elif -0.4 <= u * dur < 0:
            k = 1 + u * dur / 0.4; p["sy"] = 1 - 0.12 * k; p["sx"] = 1 + 0.08 * k
    if txt.startswith("Attention"):
        p["rot"] = 6 * math.sin(2 * math.pi * lbeat / 2)
    elif "arrive en chanson" in txt:
        jumps(60)
    elif "tout noir" in txt:
        p["sy"] = 1 - 0.05 * ease(lb); p["rot"] = 1.5 * math.sin(math.pi * beat)
    elif "sort ce soir" in txt:
        k = back_out(lb / 0.8); p["sy"] = lerp(0.95, 1, k); p["dy"] = -40 * hop(min(lb / 0.8, 0.999))
    elif "lunettes" in txt:
        p["rot"] = -5 * math.sin(math.pi * min(lbeat, 2) / 2) if lbeat < 4 else 4 * math.sin(math.pi * lbeat)
    elif "pattes vont danser" in txt:
        p["dx"] = 30 * math.sin(math.pi * lbeat); p["rot"] = 6 * math.sin(math.pi * lbeat)
        jumps(25)
    elif "nénuphar" in txt:
        bigjump(2.5, 190)
    elif "foulard" in txt:
        p["rot"] = 9 * math.sin(2 * math.pi * lbeat / 2)
    elif "poissons" in txt:
        p["rot"] = 5 * math.sin(math.pi * lbeat); jumps(30)
    elif "Gaston" in txt:
        jumps(80)
    elif txt.startswith("Croa croa, disco"):
        if lbeat < 2: jumps(80, 2)
        else:
            p["rot"] = 10 * math.sin(math.pi * (lbeat - 2)); p["dx"] = -20 * math.sin(math.pi * (lbeat - 2))
    elif "saute dans l'eau" in txt:
        bigjump(3, 200, 1.8)
    elif "tourne encore" in txt:
        if lbeat < 2: jumps(70, 2)
        else:
            c = math.cos(2 * math.pi * ease((lbeat - 2) / 4) * 2); p["sx"] = math.copysign(max(0.85, abs(c)), c)
            p["rot"] = 5 * math.sin(math.pi * lbeat)
    elif "aurore" in txt or "en folie" in txt:
        p["rot"] = 8 * math.sin(math.pi * lbeat / 2); jumps(35)
    elif "pas devant" in txt:
        if lbeat < 2: p["dx"] = 60 * ease(lbeat / 0.6); p["dy"] = -40 * hop(min(lbeat / 0.6, .999)) if lbeat < 0.6 else 0
        elif lbeat < 2.6: p["dx"] = 60 - 60 * ease((lbeat - 2) / 0.6)
        else: p["dx"] = -50 * ease((lbeat - 2.6) / 1.4); p["rot"] = -4
        if lbeat >= 4: p["dx"] = -50 * (1 - ease((lbeat - 4) / 3))
    elif "remue" in txt:
        p["rot"] = 7 * math.sin(2 * math.pi * lbeat); p["sx"] = 1 + 0.03 * math.sin(4 * math.pi * lbeat)
    elif "Plouf" in txt:
        bigjump(0, 210, 1.6)
        if lbeat >= 1.6: jumps(40)
    elif L["sec"] == "c2":
        p["rot"] = 5 * math.sin(math.pi * lbeat); jumps(25)
    elif "Chut" in txt:
        p["rot"] = 2 * math.sin(math.pi * lbeat / 2); p["sy"] = 1 - 0.02 * ease(lb)
    elif "se coucher" in txt:
        k = ease(lb / 2); p["rot"] = 3 * math.sin(math.pi * lbeat / 4) * (1 - k); p["sy"] = 1 - 0.06 * k
    return p

def turtle_pose(t):
    bar = t2bar(t); beat = real_beat(t)
    p = dict(rot=2 * math.sin(math.pi * beat / 2))
    L = line_at(bar)
    if (36 <= bar < 60 and bar >= 40) or (L and L["sec"] in ("ref",) and False):
        p["rot"] = 10 * math.sin(math.pi * beat / 4)          # dances slowly
        p["dy"] = -10 * abs(math.sin(math.pi * beat / 4))
    if 20 <= bar < 36:
        p["dy"] = -18 * hop(beat % 1) if (beat % 2) < 1 else 0
    return p

# ---------------- characters from couplet 2 ----------------
def draw_guests(scene, A, t):
    bar = t2bar(t); beat = bar * 4
    if bar < 36 or bar > 61.5: return
    leave = ease((bar - 60.2) / 1.2)
    allin = bar >= 44
    if bar >= 36:  # duck running in
        u = (bar - 36) / 1.6
        x = lerp(-200, 1130, ease(u)) - leave * 1300
        y = 800 - 25 * abs(math.sin(math.pi * beat * (2 if u < 1 else 1)))
        paste_c(scene, scaled(A, "duck", 260, flip=True), x, y, rot=8 * math.sin(math.pi * beat * 2))
    if bar >= 38:  # crab clapping claws
        e = back_out((bar - 38) / 0.6)
        x = 1330; y = lerp(1250, 870, e) + leave * 400
        s = 1 + 0.08 * max(0, 1 - (beat % 1) * 4)
        im = scaled(A, "crab", 230); im = im.resize((int(im.width * s), int(im.height / s)))
        paste_c(scene, im, x + 15 * math.sin(math.pi * beat), y, rot=10 * math.sin(math.pi * beat))
        if 38 <= bar < 40:
            for q in range(4):
                burst(scene, A, t, bar2t(38 + 0.5 + q * 0.25), 1330, 820, "sparkle", 5, 90 + q, 40, 0.6)
    if bar >= 42:  # fish making faces
        for i, (k, bx, by) in enumerate([("fish2", 560, 760), ("puffer", 900, 790), ("fish1", 1450, 980)]):
            u = (bar - 42 - i * 0.25) % 1 if bar < 44 else (beat / 2 + i / 3) % 1
            if bar < 44 and bar - 42 - i * 0.25 < 0: continue
            hgt = 130 if bar < 44 else 160
            y = by - hgt * hop(u); x = bx + 80 * (u - 0.5) * (1 if i % 2 else -1)
            if bar < 44:
                s = 1 + 0.25 * math.sin(2 * math.pi * (beat * 1))
                im = scaled(A, k, 150, flip=i % 2 == 0); im = im.resize((int(im.width * s), int(im.height * (2 - s))))
            else: im = scaled(A, k, 150, flip=i % 2 == 0)
            paste_c(scene, im, x - leave * 0, y + leave * 400, rot=(u - 0.5) * 120 * (1 if i % 2 else -1))

# ---------------- particles / fx ----------------
def burst(scene, A, t, t0, cx, cy, key="star", n=10, seed=0, size=60, dur=1.2):
    u = (t - t0) / dur
    if not (0 <= u < 1): return
    rnd = random.Random(seed)
    for i in range(n):
        ang = 2 * math.pi * i / n + rnd.uniform(-.3, .3); sp = rnd.uniform(160, 360)
        x = cx + math.cos(ang) * sp * ease(u * 1.4); y = cy + math.sin(ang) * sp * ease(u * 1.4) + 140 * u * u
        paste_c(scene, scaled(A, key, max(4, int(size * (1 - 0.4 * u)))), x, y, rot=360 * u * (1 if i % 2 else -1), alpha=1 - u ** 2)

def splash(scene, A, t, t0, cx, cy, seed=0):
    u = (t - t0) / 1.0
    if not (0 <= u < 1): return
    rnd = random.Random(seed); d = ImageDraw.Draw(scene)
    for i in range(26):
        ang = math.pi + rnd.uniform(0.15, math.pi - 0.15); sp = rnd.uniform(250, 600)
        x = cx + math.cos(ang) * sp * u; y = cy + math.sin(ang) * sp * u + 900 * u * u
        r = rnd.uniform(7, 16) * (1 - u * 0.5)
        d.ellipse((x - r, y - r, x + r, y + r), fill=(200, 240, 255, int(230 * (1 - u))))
    rr = 80 + 380 * u
    d.ellipse((cx - rr, cy - rr * 0.22, cx + rr, cy + rr * 0.22), outline=(230, 250, 255, int(200 * (1 - u))), width=6)

def pop_text(scene, txt, cx, cy, size, alpha, col, rot=0):
    if size < 8 or alpha <= 0: return
    f = font(size); bb = f.getbbox(txt); w, h = bb[2] - bb[0] + 40, bb[3] - bb[1] + 40
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((20 - bb[0], 20 - bb[1]), txt, font=f, fill=col + (255,), stroke_width=max(3, size // 12), stroke_fill=(255, 255, 255, 255))
    paste_c(scene, im, cx, cy, rot=rot, alpha=min(1, alpha))

FROG_HEAD = (560 * S, 260 * S)
def draw_fx(scene, A, t):
    bar = t2bar(t); L = line_at(bar)
    if L:
        txt = L["text"]; lb = bar - L["bar"]; lbeat = lb * 4; T = lambda b: bar2t(L["bar"] + b / 4)
        if "lunettes" in txt:
            for q in range(3): burst(scene, A, t, T(1 + q), 520 + 90 * q, 280, "sparkle", 7, 20 + q, 55, 1.0)
        if "Gaston" in txt:
            burst(scene, A, t, T(2), 960, 420, "party", 10, 3, 80, 1.6); burst(scene, A, t, T(4), 700, 380, "star", 12, 4, 60, 1.4)
        if "poissons" in txt:
            for i, k in enumerate(["fish2", "fish1", "puffer", "fish2"]):
                u = (lbeat - 1 - i * 1.4) / 1.8
                if 0 <= u < 1:
                    bx = [180, 1000, 1350, 380][i]
                    paste_c(scene, scaled(A, k, 120, flip=i % 2 == 0), bx + 260 * (u - .5) * (1 if i % 2 else -1),
                            930 - 330 * hop(u), rot=(u - .5) * 140 * (1 if i % 2 else -1))
                    if u < 0.1 or u > 0.9: splash(scene, A, t, T(1 + i * 1.4 + (0 if u < .5 else 1.62)), bx, 930, i)
        if "saute dans l'eau" in txt: splash(scene, A, t, T(4.8), 640, 1000, 7)
        if "Plouf" in txt:
            splash(scene, A, t, T(1.6), 640, 1000, 8)
            u = lbeat / 2
            if u < 1: pop_text(scene, "PLOUF !", 920, 200, int(150 * back_out(u * 2)) + 1, 1 - max(0, (u - .7) / .3), (0, 150, 255), -6)
        if txt.startswith("Croa croa"):
            words = [("CROA !", (60, 200, 60), 0), ("CROA !", (0, 170, 90), 1)]
            if "disco" in txt: words += [("DISCO !", (255, 60, 170), 2), ("DISCO !", (150, 60, 255), 3)]
            pos = [(230, 470), (930, 120), (230, 250), (900, 300)]
            for (w, c, q), (x, y) in zip(words, pos):
                u = lbeat - q
                if 0 <= u < 1.6:
                    pop_text(scene, w, x, y, int(95 * back_out(u * 3)) + 1, 1 - max(0, (u - 1.1) / .5), c, (-8, 6, -4, 8)[q])
        if "remue" in txt or "en folie" in txt:
            for q in range(4): burst(scene, A, t, T(q * 2), 960 + (380 if q % 2 else -380), 380, "notes", 6, 40 + q, 60)
        if "danse jusqu" in txt:
            burst(scene, A, t, T(0.5), 640, 300, "heart", 8, 12, 50)
    if in_gap(t):
        g0 = [g for g in GAPS if g[0] <= t < g[1]][0][0]
        for q in range(8): burst(scene, A, t, g0 + q * BAR / 2, 640 + (260 if q % 2 else -160), 330, "note" if q % 2 else "notes", 5, 60 + q, 55, 1.3)
    # confetti in the final refrains
    if 44 <= bar < 60:
        rnd = random.Random(7); d = ImageDraw.Draw(scene); t0 = bar2t(44)
        cols = [(255, 64, 129), (41, 121, 255), (255, 214, 0), (0, 200, 83), (255, 109, 0), (170, 0, 255)]
        for i in range(70):
            sp = rnd.uniform(90, 200); x0 = rnd.uniform(0, W); ph = rnd.uniform(0, 30)
            yy = ((t - t0) * sp + ph * sp) % (H + 100) - 50; xx = x0 + 30 * math.sin(t * 2 + i)
            a = t * 4 + i; s = 9; dx, dy = s * math.cos(a), s * .5 * math.sin(a)
            d.polygon([(xx - dx, yy - dy), (xx + dy, yy - dx), (xx + dx, yy + dy), (xx - dy, yy + dx)], fill=cols[i % 6] + (255,))

# ---------------- disco lights ----------------
BALL = (258 * S, 75 * S)
def disco(frame, t, amount):
    if amount <= 0: return
    beat = real_beat(t)
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    cols = [(255, 60, 180), (60, 160, 255), (255, 230, 60), (120, 255, 120), (190, 90, 255)]
    bx, by = BALL
    for i in range(7):
        ang = math.radians(20 + i * 22 + 25 * math.sin(t * 0.9 + i)); spread = math.radians(5)
        Lr = 2400
        p1 = (bx + Lr * math.cos(ang - spread), by + Lr * math.sin(ang - spread))
        p2 = (bx + Lr * math.cos(ang + spread), by + Lr * math.sin(ang + spread))
        pulse = 0.6 + 0.4 * max(0, 1 - (beat % 1) * 3)
        d.polygon([(bx, by), p1, p2], fill=cols[i % 5] + (int(95 * amount * pulse),))
    lay = lay.filter(ImageFilter.GaussianBlur(6))
    frame.alpha_composite(lay)
    # sparkles on the ball
    rnd = random.Random(int(t * 8)); d2 = ImageDraw.Draw(frame)
    for i in range(6):
        x = bx + rnd.uniform(-110, 110); y = by + rnd.uniform(-80, 90); r = rnd.uniform(3, 9) * amount
        d2.polygon([(x, y - 3 * r), (x + r, y), (x, y + 3 * r), (x - r, y)], fill=(255, 255, 255, int(255 * amount)))
        d2.polygon([(x - 3 * r, y), (x, y + r), (x + 3 * r, y), (x, y - r)], fill=(255, 255, 255, int(255 * amount)))

# ---------------- darkness with spotlight ----------------
YY, XX = np.mgrid[0:H // 4, 0:W // 4]
def darkness(frame, A, k, spot, t):
    if k <= 0: return
    cx, cy, r = spot
    dist = np.sqrt(((XX * 4 - cx) / 1.0) ** 2 + ((YY * 4 - cy) / 1.15) ** 2)
    a = np.clip((dist - r) / 260, 0, 1) * 0.78 + 0.12
    a = (a * 255 * k).astype(np.uint8)
    al = Image.fromarray(a).resize((W, H), Image.BILINEAR)
    ov = Image.new("RGBA", (W, H), (12, 18, 60, 255)); ov.putalpha(al)
    frame.alpha_composite(ov)
    rnd = random.Random(3); d = ImageDraw.Draw(frame)
    for i in range(40):
        x, y = rnd.uniform(0, W), rnd.uniform(0, 380); tw = .5 + .5 * math.sin(t * 3 + i * 1.7); r = 2 + 3 * tw
        d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 250, 200, int(220 * k * (.4 + .6 * tw))))

def camera(t):
    bar = t2bar(t)
    keys = [(-99, 1.9, 1400, 420), (0, 1.9, 1400, 420), (1.5, 1.9, 1400, 420), (3.6, 1.0, 960, 540),
            (4, 1.15, 760, 560), (8, 1.15, 760, 560), (9, 1.45, 640, 380), (11.5, 1.45, 640, 380), (12, 1.0, 960, 540),
            (14, 1.0, 960, 540), (15, 1.15, 640, 600), (17.8, 1.15, 640, 600), (18.6, 1.0, 960, 540),
            (36, 1.0, 960, 540), (36.8, 1.06, 900, 600), (43.5, 1.06, 1000, 600), (44, 1.0, 960, 540),
            (60, 1.0, 960, 540), (65, 1.25, 700, 560), (999, 1.25, 700, 560)]
    for a, b in zip(keys, keys[1:]):
        if a[0] <= bar < b[0]:
            u = ease((bar - a[0]) / (b[0] - a[0])); z, x, y = lerp(a[1], b[1], u), lerp(a[2], b[2], u), lerp(a[3], b[3], u); break
    if 20 <= bar < 36 or 44 <= bar < 60: z *= 1 + 0.012 * max(0, 1 - (bar * 4 % 1) * 4)
    return z, x, y

# ---------------- lyrics ----------------
def word_times(L):
    words = L["text"].split(" ")
    span = (bar2t(L["bar"] + L["n"]) - bar2t(L["bar"])) * 0.85
    wts = [max(2, len(w.strip(",!?….'"))) + 1.5 for w in words]
    tot = sum(wts); out = []; acc = bar2t(L["bar"]) + 0.05
    for w, wt in zip(words, wts): out.append((w, acc)); acc += span * wt / tot
    return out

SEC_COL = dict(intro=(41, 121, 255), c1=(0, 160, 80), ref=(230, 40, 150), c2=(255, 120, 0), fin=(150, 60, 240), outro=(70, 90, 200))
def draw_lyrics(frame, t):
    bar = t2bar(t); L = line_at(bar)
    if not L: return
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
    px = (W - panel.width) / 2; frame.alpha_composite(panel, (int(px), int(py)))
    cur = [i for i, (w, tw) in enumerate(words) if t >= tw]
    if cur and fa > 0.5:
        i = cur[-1]; tw = words[i][1]; nxt = words[i + 1][1] if i + 1 < len(words) else tw + 0.4
        u = min(1, (t - tw) / max(0.05, nxt - tw))
        xs = px + 75 + sum(widths[:i]) + sp * i + widths[i] / 2; yb = py - 8 - 34 * hop(u * 0.999)
        ImageDraw.Draw(frame).ellipse((xs - 15, yb - 15, xs + 15, yb + 15), fill=(120, 220, 60, 255), outline=(40, 140, 40, 255), width=4)

def end_card(frame, t):
    bar = t2bar(t)
    if bar < END_BAR - 0.3: return
    u = ease((bar - END_BAR + 0.3) / 0.8)
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((W / 2 - 640, 290, W / 2 + 640, 610), radius=60, fill=(30, 40, 100, 200), outline=(140, 230, 80, 255), width=6)
    d.text((W / 2, 400), "La Folie des Petits", font=font(120), anchor="mm", fill=(140, 230, 80, 255), stroke_width=10, stroke_fill=(20, 90, 40, 255))
    d.text((W / 2, 540), "Bonne nuit les amis !  À bientôt !", font=font(56, "SemiBold"), anchor="mm", fill=(255, 255, 255, 255), stroke_width=5, stroke_fill=(40, 40, 110, 255))
    im.putalpha(im.getchannel("A").point(lambda v: int(v * u))); frame.alpha_composite(im)

def render_frame(A, t):
    bar = t2bar(t)
    scene = A["bg"].copy()
    draw_sprite(scene, A["bug"], dict(dx=12 * math.sin(t * 1.3), rot=6 * math.sin(t * 4)))
    draw_sprite(scene, A["turtle"], turtle_pose(t))
    fp = frog_pose(t)
    draw_sprite(scene, A["frog"], fp, shadow=200)
    draw_guests(scene, A, t)
    draw_fx(scene, A, t)
    z, cx, cy = camera(t); vw, vh = W / z, H / z
    x0 = min(max(cx - vw / 2, 0), W - vw); y0 = min(max(cy - vh / 2, 0), scene.height - vh)
    frame = scene.resize((W, H), Image.BILINEAR, box=(x0, y0, x0 + vw, y0 + vh))
    # lighting: night in couplet 1 start, disco in refrains, night at the end
    dark = 0
    if 4 <= bar < 11: dark = ease((bar - 4) / 0.6) * (1 - ease((bar - 9.5) / 1.5))
    if bar >= 60: dark = ease((bar - 60) / 2.5)
    fx, fy = A["frog"]["pivot_scene"]
    spot = ((fx + fp["dx"] - x0) * z, (fy - 330 + fp["dy"] - y0) * z, 330 * z)
    darkness(frame, A, dark, spot, t)
    dl = 0
    if 18 <= bar < 36: dl = ease((bar - 18) / 2)
    if 36 <= bar < 44: dl = 0.45
    if 44 <= bar < 60: dl = 1
    if 60 <= bar < 61: dl = 1 - ease(bar - 60)
    if 4 <= bar < 10: dl = 0.5 * dark
    if dl and z < 1.3: disco(frame, t, dl)
    if bar >= 62:
        k = ease((bar - 62) / 1.2)
        paste_c(frame, scaled(A, "moon", 150), 1700, 150 - 40 * (1 - k), rot=-10 + 5 * math.sin(t), alpha=k)
        for i in range(3):
            u = ((t - bar2t(62)) * 0.6 + i / 3) % 1
            sx, sy = spot[0] + 120, spot[1] - 150
            paste_c(frame, scaled(A, "zzz", 70 + 25 * i), sx + 120 * u + 20 * i, sy - 200 * u, alpha=min(1, (1 - u) * 2) * k)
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
