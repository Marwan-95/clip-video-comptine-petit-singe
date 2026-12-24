import math, os, sys, subprocess, random, json
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

D = os.path.dirname(os.path.abspath(__file__))
W, H, FPS = 1920, 1080, 25
S = W / 1672
CFG = json.load(open(os.path.join(D, "timing.json")))
BAR = CFG["bar"]          # seconds per bar (4 beats)
DUR = CFG["dur"]

LINES = []
def add(bar, text, sec, n=2): LINES.append(dict(bar=bar, n=n, text=text, sec=sec))
add(0, "Voici Émile !", "intro"); add(2, "Le plus gentil des éléphants !", "intro")
c1 = ["Émile est un grand éléphant,", "Avec des oreilles comme des cerfs-volants,", "Il marche doucement dans les prés,",
      "Mais ses gros pieds font trembler !", "Il prend de l'eau avec sa trompe,", "Et sur ses amis il la balance,",
      "Tout le monde crie : « Oh non, Émile ! »", "Mais lui rigole et recommence !"]
for i, t in enumerate(c1): add(4 + 2 * i, t, "c1")
ref = ["É-mi-le, É-mi-le,", "Tape du pied et remue la trompe !", "É-mi-le, É-mi-le,", "Fais un gros bruit et puis tu pompes !",
       "Bou-bou-boum, bou-bou-boum,", "Ses gros pieds font boum boum boum !", "É-mi-le, É-mi-le,", "Le roi des éléphants rigolos !"]
for i, t in enumerate(ref): add(20 + 2 * i, t, "ref")
c2 = ["Il veut danser sur un tabouret,", "Mais le tabouret n'a pas tenu,", "Il tombe dans un tas de coussins,", "Et rit jusqu'au lendemain !"]
for i, t in enumerate(c2): add(36 + 2 * i, t, "c2")
fin = ["É-mi-le, É-mi-le,", "Tape du pied et remue la trompe !", "Bou-bou-boum, bou-bou-boum,", "On danse tous comme des éléphants !"]
for i, t in enumerate(fin): add(44 + 2 * i, t, "fin")
add(52, "À demain Émile !", "outro", 3)
END_BAR = 55


# line start times in seconds from the sung track
LINE_T = CFG["starts"]
ANCH = [(LINE_T[i], L["bar"]) for i, L in enumerate(LINES)] + [(CFG.get("end_t", LINE_T[-1] + 3 * BAR), END_BAR)]
# instrumental gaps (no singing): (start time, logical bar where the gap sits)
GAPS = [(LINE_T[i] + LINES[i]["n"] * BAR, LINE_T[i + 1], LINES[i + 1]["bar"] - 1e-4)
        for i in range(len(LINES) - 1) if LINE_T[i + 1] - LINE_T[i] > LINES[i]["n"] * BAR + 0.5]
for g0, g1, gb in GAPS: ANCH.append((g0, gb))
ANCH.sort()
PHASE = CFG.get("phase", 0.37)
BEATSEC = BAR / 4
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
    if L["sec"] == "c2": py = 30 - 40 * (1 - ease(min(1, u_in)))
    px = (W - panel.width) / 2; frame.alpha_composite(panel, (int(px), int(py)))
    cur = [i for i, (w, tw) in enumerate(words) if t >= tw]
    if cur and fa > 0.5:
        i = cur[-1]; tw = words[i][1]; nxt = words[i + 1][1] if i + 1 < len(words) else tw + 0.4
        u = min(1, (t - tw) / max(0.05, nxt - tw))
        xs = px + 75 + sum(widths[:i]) + sp * i + widths[i] / 2; yb = py - 8 - 34 * hop(u * 0.999)
        ImageDraw.Draw(frame).ellipse((xs - 15, yb - 15, xs + 15, yb + 15), fill=(120, 220, 60, 255), outline=(40, 140, 40, 255), width=4)

def load_assets():
    A = {}
    A["bg"] = Image.open(os.path.join(D, "bg_clean.png")).convert("RGB").resize((W, int(941 * S)), Image.LANCZOS).convert("RGBA")
    def cut(name, ox, oy, fx, fy):
        m = Image.open(os.path.join(D, name)).convert("RGBA"); bb = m.getbbox(); m = m.crop(bb)
        im = m.resize((int(m.width * S), int(m.height * S)), Image.LANCZOS)
        return dict(im=im, pivot_local=((fx - ox - bb[0]) * S, (fy - oy - bb[1]) * S), pivot_scene=(fx * S, fy * S))
    A["ele"] = cut("ele_cut.png", 60, 0, 640, 868)
    A["duck"] = cut("duck_cut.png", 20, 620, 105, 800)
    A["mouse"] = cut("mouse_cut.png", 1420, 690, 1515, 915)
    ef = ImageFont.truetype("/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf", 109)
    for k, ch in dict(star="⭐", note="🎵", notes="🎶", heart="💖", kite="🪁", drop="💧", crown="👑", trumpet="🎺",
                      laugh="😂", sun="☀️", moon="🌙", party="🎉", sparkle="✨", wave="👋", zzz="💤").items():
        im = Image.new("RGBA", (160, 160), (0, 0, 0, 0))
        ImageDraw.Draw(im).text((10, 10), ch, font=ef, embedded_color=True)
        A[k] = im.crop(im.getbbox())
    return A

TRUNK = (820 * S, 75 * S)     # trunk tip (scene coords, rest pose)
HEAD = (560 * S, 260 * S)

def rot_point(px, py, p, pivot):
    """position of a point on the elephant after its pose transform"""
    X, Y = pivot; a = math.radians(-p.get("rot", 0))
    dx, dy = (px - X) * abs(p.get("sx", 1)) * (1 if p.get("sx", 1) > 0 else -1), (py - Y) * p.get("sy", 1)
    return (X + dx * math.cos(a) - dy * math.sin(a) + p.get("dx", 0), Y + dx * math.sin(a) + dy * math.cos(a) + p.get("dy", 0))

# ---------------- Émile choreography ----------------
STOOL_H = 150
def ele_pose(t):
    bar = t2bar(t); beat = real_beat(t)
    p = dict(dx=0, dy=0, sx=1, sy=1, rot=0, shake=0)
    if in_gap(t):
        ph = beat % 1; p["rot"] = 6 * math.sin(math.pi * beat / 2); p["dy"] = -40 * hop(ph) if int(beat) % 2 == 0 else 0; return p
    b = abs(math.sin(math.pi * beat))
    p["sy"] = 1 - 0.02 * (1 - b); p["sx"] = 1 + 0.012 * (1 - b); p["rot"] = 2 * math.sin(math.pi * beat)
    L = line_at(bar)
    if not L: return p
    txt = L["text"]; lbeat = (t - bar2t(L["bar"])) / BEATSEC; lb = lbeat / 4
    def stomp(every=1, start=0, count=99, strength=1.0):
        if lbeat < start or lbeat >= start + count * every: return
        ph = ((lbeat - start) / every) % 1
        if ph < 0.5: p["dy"] = -45 * strength * math.sin(math.pi * ph / 0.5) ** 0.7; p["rot"] = -3 * strength
        else:
            k = max(0, 1 - (ph - 0.5) * 5); p["sy"] = 1 - 0.07 * k * strength; p["sx"] = 1 + 0.05 * k * strength
            p["shake"] = 14 * k * strength
    def wiggle(amp=6, speed=2): p["rot"] = amp * math.sin(speed * math.pi * lbeat / 2)
    if txt.startswith("Voici"): wiggle(7, 2)
    elif "gentil" in txt: wiggle(4, 1); p["dy"] = -20 * hop(lbeat % 1)
    elif "grand éléphant" in txt:
        k = back_out(min(1, lbeat / 1.5)) * (1 - ease((lbeat - 5.5) / 2)); p["sy"] = 1 + 0.07 * k; p["sx"] = 1 + 0.03 * k
    elif "cerfs-volants" in txt:
        p["dy"] = -35 * ease(lbeat / 3) * (1 - ease((lbeat - 5) / 2.5)); wiggle(5, 1)
    elif "marche doucement" in txt:
        p["dx"] = 35 * math.sin(math.pi * lbeat / 2); p["rot"] = 4 * math.sin(math.pi * lbeat)
    elif "font trembler" in txt: stomp(1, 2, 6)
    elif "prend de l'eau" in txt:
        p["rot"] = -6 * ease(lbeat / 3) if lbeat < 5 else lerp(-6, 0, ease((lbeat - 5) / 2))
    elif "balance" in txt and L["sec"] == "c1":
        p["rot"] = 8 * math.sin(math.pi * min(lbeat, 6) / 3)
    elif "Oh non" in txt: wiggle(3, 2)
    elif "recommence" in txt:
        if lbeat < 4: p["rot"] = 5 * math.sin(4 * math.pi * lbeat); p["sy"] = 1 + 0.03 * math.sin(8 * math.pi * lbeat)
        else: p["rot"] = 8 * math.sin(math.pi * (lbeat - 4) / 2)
    elif txt.startswith("É-mi-le"): stomp(1, 0, 3);
    elif "remue la trompe" in txt:
        stomp(1, 0, 2)
        if lbeat >= 2: wiggle(9, 4)
    elif "gros bruit" in txt:
        if lbeat < 2.5: p["rot"] = -8 * ease(lbeat / 1.2)
        else: p["rot"] = lerp(-8, 0, ease((lbeat - 3))); stomp(1, 2.5, 2, 0.7)
    elif txt.startswith("Bou-bou-boum"): stomp(0.5, 0, 8, 0.8)
    elif "boum boum boum" in txt: stomp(0.65, 1.9, 3, 1.3)
    elif "roi des éléphants" in txt: wiggle(6, 2); p["dy"] = -25 * hop(lbeat % 1)
    elif "tabouret," in txt:
        if lbeat >= 3:
            u = (lbeat - 3) / 1
            p["dy"] = -STOOL_H * ease(u) - 80 * hop(min(u, .999)) if u < 1 else -STOOL_H
            if u >= 1: p["rot"] = 7 * math.sin(math.pi * (lbeat - 4)); p["dy"] -= 15 * hop((lbeat - 4) % 1)
    elif "pas tenu" in txt:
        if lbeat < 3: p["dy"] = -STOOL_H; p["rot"] = 10 * math.sin(3 * math.pi * lbeat)
        else:
            u = min(1, (lbeat - 3) / 0.8); p["dy"] = -STOOL_H * (1 - u * u); p["rot"] = lerp(10, -12, ease(u))
            if u >= 1: p["rot"] = -12; p["sy"] = 0.94
    elif "coussins" in txt:
        p["rot"] = -12 * (1 - ease(lbeat / 6)); p["dy"] = 25 * ease(lbeat / 1.5); p["sy"] = 0.95 + 0.05 * ease(lbeat / 6)
    elif "lendemain" in txt:
        p["dy"] = 25 * (1 - ease(lbeat / 2)); p["rot"] = 5 * math.sin(4 * math.pi * lbeat); p["sy"] = 1 + 0.03 * math.sin(8 * math.pi * lbeat)
    elif "danse tous" in txt: wiggle(8, 2); p["dy"] = -40 * hop(lbeat % 1)
    elif L["sec"] == "outro": wiggle(8, 2)
    return p

def friends_pose(t, who):
    bar = t2bar(t); beat = real_beat(t); L = line_at(bar)
    p = dict(dy=-6 * abs(math.sin(math.pi * beat)), rot=3 * math.sin(math.pi * beat + (1 if who == "mouse" else 0)))
    if not L: return p
    txt = L["text"]; lbeat = (t - bar2t(L["bar"])) / BEATSEC
    if "Oh non" in txt or ("balance" in txt and L["sec"] == "c1" and lbeat > 3):
        p["rot"] = 12 * math.sin(6 * math.pi * lbeat); p["dy"] = -30 * hop(lbeat % 1)
    if "trembler" in txt or "boum" in txt.lower():
        p["dy"] = -25 * hop((lbeat * 2) % 1)
    if L["sec"] in ("ref", "fin"):
        p["dy"] = -35 * hop(beat % 1) if who == "mouse" else -15 * hop(beat % 1); p["rot"] = 8 * math.sin(math.pi * beat)
    return p

def draw_stool(scene, t, A):
    bar = t2bar(t)
    if not (36 <= bar < 40.2): return
    L = line_at(bar); lbeat = (t - bar2t(L["bar"])) / BEATSEC if L else 0
    X, Y = A["ele"]["pivot_scene"]; X -= 10
    d = ImageDraw.Draw(scene)
    if bar < 38:
        u = ease(lbeat / 2.5); x = lerp(W + 200, X, u)
        legs, seat = 0, (0, 0)
        d.rectangle((x - 210, Y - STOOL_H - 15, x + 210, Y - STOOL_H + 30), fill=(196, 110, 50), outline=(110, 55, 20), width=5)
        for lx in (-180, 145): d.rectangle((x + lx, Y - STOOL_H + 30, x + lx + 36, Y), fill=(170, 90, 40), outline=(110, 55, 20), width=4)
    else:
        if lbeat < 3:
            w = 4 * math.sin(3 * math.pi * lbeat)
            d.rectangle((X - 210 + w, Y - STOOL_H - 15, X + 210 + w, Y - STOOL_H + 30), fill=(196, 110, 50), outline=(110, 55, 20), width=5)
            for lx in (-180, 145): d.polygon([(X + lx + w, Y - STOOL_H + 30), (X + lx + 36 + w, Y - STOOL_H + 30), (X + lx + 36 - w, Y), (X + lx - w, Y)], fill=(170, 90, 40))
        else:   # broken pieces flying away
            u = (lbeat - 3) / 3
            if u < 1:
                for i, (vx, vy, r) in enumerate([(-500, -500, 300), (520, -420, -260), (-260, -650, 500), (380, -700, -420)]):
                    px = X + vx * u; py = Y - 60 + vy * u + 1400 * u * u
                    piece = Image.new("RGBA", (220 if i == 0 else 40, 45 if i == 0 else 150), (170, 90, 40, 255))
                    paste_c(scene, piece, px, py, rot=r * u, alpha=1 - u)

def draw_cushions(scene, t, A):
    bar = t2bar(t)
    if not (39.6 <= bar < 44.5): return
    k = back_out((bar - 39.6) / 0.5); out = ease((bar - 43.6) / 0.8)
    X, Y = A["ele"]["pivot_scene"]
    cols = [(255, 105, 180), (80, 180, 255), (255, 210, 60), (140, 220, 90), (190, 120, 255)]
    pos = [(-250, -90, 260, 110), (230, -80, 250, 105), (-20, -40, 320, 115), (-380, -20, 240, 100), (380, -15, 250, 100)]
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    for (ox, oy, w, h), c in zip(pos, cols):
        cx, cy = X + ox * k, Y + oy + 400 * out; w *= k; h *= k
        d.rounded_rectangle((cx - w / 2 + 6, cy - h / 2 + 10, cx + w / 2 + 6, cy + h / 2 + 10), radius=int(h / 2.2) + 1, fill=(0, 0, 0, 60))
        d.rounded_rectangle((cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2), radius=int(h / 2.2) + 1, fill=c + (255,), outline=tuple(v // 2 for v in c) + (255,), width=4)
        d.ellipse((cx - 8, cy - 8, cx + 8, cy + 8), fill=tuple(v // 2 for v in c) + (255,))
    scene.alpha_composite(lay)

def spray(scene, t, t0, src, dirx, seed, dur=1.6):
    u = (t - t0) / dur
    if not (0 <= u < 1): return
    rnd = random.Random(seed); d = ImageDraw.Draw(scene)
    for i in range(60):
        st = rnd.uniform(0, 0.55)
        v = u - st
        if not (0 <= v < 0.45): continue
        vv = v / 0.45
        sp = rnd.uniform(700, 1100); ang = math.radians(rnd.uniform(-75, -40))
        x = src[0] + dirx * math.cos(ang) * sp * vv * 1.2
        y = src[1] + math.sin(ang) * sp * vv * 0.9 + 1300 * vv * vv
        r = rnd.uniform(6, 14)
        d.ellipse((x - r, y - r, x + r, y + r), fill=(190, 235, 255, int(235 * (1 - vv * 0.6))), outline=(255, 255, 255, 200), width=2)

def draw_fx(scene, A, t, ep):
    bar = t2bar(t); L = line_at(bar)
    trunk = rot_point(TRUNK[0], TRUNK[1], ep, A["ele"]["pivot_scene"])
    head = rot_point(HEAD[0], HEAD[1], ep, A["ele"]["pivot_scene"])
    if L:
        txt = L["text"]; lbeat = (t - bar2t(L["bar"])) / BEATSEC; T = lambda b: bar2t(L["bar"]) + b * BEATSEC
        if "gentil" in txt: burst(scene, A, t, T(1), head[0], head[1], "heart", 9, 1, 60, 1.6)
        if "cerfs-volants" in txt:
            for i in range(2):
                u = (lbeat - 0.5 - i) / 6
                if 0 <= u < 1:
                    paste_c(scene, scaled(A, "kite", 130), (150 + 1150 * u) if i == 0 else (1700 - 900 * u), 420 - 330 * math.sin(math.pi * u) + 30 * math.sin(6 * u),
                            rot=15 * math.sin(8 * u + i), alpha=min(1, (1 - u) * 4, u * 6))
        if "prend de l'eau" in txt:
            for q in range(5):
                u = (lbeat - 2 - q * 0.6) / 0.8
                if 0 <= u < 1: paste_c(scene, scaled(A, "drop", 40), trunk[0] + 10 * math.sin(q), trunk[1] + 120 * (1 - u), alpha=1 - u)
        if "balance" in txt and L["sec"] == "c1":
            spray(scene, t, T(2.5), trunk, -1, 1, 1.8); spray(scene, t, T(4.5), trunk, 1, 2, 1.8)
        if "recommence" in txt:
            burst(scene, A, t, T(0.5), head[0] + 100, head[1] - 40, "laugh", 5, 3, 70, 1.4)
            spray(scene, t, T(4.2), trunk, 1, 4, 1.8)
        if "Oh non" in txt:
            u = lbeat / 2.5
            if 0.6 < lbeat < 7: pop_text(scene, "Oh non, Émile !", 1250, 140, int(90 * back_out((lbeat - 0.6) * 1.5)) + 1, min(1, (7 - lbeat) * 2), (255, 90, 40), -4)
        if txt.startswith("É-mi-le"):
            for q, (syl, c, (x, y)) in enumerate(zip(["É", "MI", "LE"], [(41, 121, 255), (255, 64, 129), (0, 170, 90)], [(1120, 120), (1300, 110), (1470, 130)])):
                for rep in (0, 2):
                    u = lbeat - q * 0.6 - rep
                    if 0 <= u < 1.4: pop_text(scene, syl + "!" if q == 2 else syl + " -", x, y, int(100 * back_out(u * 3)) + 1, 1 - max(0, (u - 0.9) / .5), c, (-8, 4, -2)[q])
        if "gros bruit" in txt:
            burst(scene, A, t, T(1), trunk[0], trunk[1], "notes", 8, 5, 70, 1.5)
            burst(scene, A, t, T(1.3), trunk[0], trunk[1], "trumpet", 4, 6, 80, 1.5)
            u = lbeat - 1
            if 0 <= u < 2.2: pop_text(scene, "POUÊÊT !", trunk[0] + 230, trunk[1] + 60, int(100 * back_out(u * 2)) + 1, 1 - max(0, (u - 1.8) / .7), (255, 140, 0), 8)
        if txt.startswith("Bou-bou-boum") or "boum boum boum" in txt:
            hits = [0.5 * i for i in range(6)] if txt.startswith("Bou") else [1.9 + 0.65 * i for i in range(3)]
            for i, hb in enumerate(hits):
                u = (lbeat - hb) / 1.2
                if 0 <= u < 1: pop_text(scene, "BOUM !", [1150, 1450, 1300, 1200, 1500, 1350][i % 6], [140, 110, 220, 330, 300, 160][i % 6],
                                        int(95 * back_out(u * 3)) + 1, 1 - max(0, (u - .6) / .4), [(160, 80, 240), (255, 64, 129), (41, 121, 255)][i % 3], (-6, 5, -3)[i % 3])
        if "rit jusqu" in txt:
            burst(scene, A, t, T(0.3), head[0] + 100, head[1] - 40, "laugh", 6, 8, 75, 1.5)
        if "coussins" in txt: burst(scene, A, t, T(0.3), ep_feet(A, ep)[0], ep_feet(A, ep)[1] - 60, "sparkle", 10, 9, 60, 1.2)
        if "danse tous" in txt:
            for q in range(4): burst(scene, A, t, T(q * 2), 960 + (380 if q % 2 else -380), 380, "notes", 6, 40 + q, 60)
        if L["sec"] == "outro": burst(scene, A, t, T(0.5), head[0], head[1] - 80, "wave", 4, 20, 80, 1.5)
    # crown from "roi des éléphants" to the end of refrain + final
    if 34 <= bar < 36 or 44 <= bar < 52:
        k = back_out((bar - 34) / 0.5) if bar < 36 else 1
        if bar >= 35.6 and bar < 36: k = 1 - ease((bar - 35.6) / 0.4)
        a = math.radians(-ep["rot"])
        paste_c(scene, scaled(A, "crown", 120), head[0] - 30 + 60 * math.sin(a), head[1] - 220 * k + (1 - k) * -200, rot=ep["rot"], alpha=min(1, max(0, k)))
    if 44 <= bar < 52:
        rnd = random.Random(7); d = ImageDraw.Draw(scene); t0 = bar2t(44)
        cols = [(255, 64, 129), (41, 121, 255), (255, 214, 0), (0, 200, 83), (255, 109, 0), (170, 0, 255)]
        for i in range(70):
            sp = rnd.uniform(90, 200); x0 = rnd.uniform(0, W); ph = rnd.uniform(0, 30)
            yy = ((t - t0) * sp + ph * sp) % (H + 100) - 50; xx = x0 + 30 * math.sin(t * 2 + i)
            a = t * 4 + i; s = 9; dx, dy = s * math.cos(a), s * .5 * math.sin(a)
            d.polygon([(xx - dx, yy - dy), (xx + dy, yy - dx), (xx + dx, yy + dy), (xx - dy, yy + dx)], fill=cols[i % 6] + (255,))
    if in_gap(t):
        g0 = [g for g in GAPS if g[0] <= t < g[1]][0][0]
        for q in range(8): burst(scene, A, t, g0 + q * BAR / 2, 640 + (300 if q % 2 else -200), 300, "note" if q % 2 else "notes", 5, 60 + q, 55, 1.3)

def ep_feet(A, ep):
    X, Y = A["ele"]["pivot_scene"]; return X + ep["dx"], Y + ep["dy"]

def ambient_notes(scene, A, t):
    rnd = random.Random(11)
    for i in range(6):
        sp = rnd.uniform(25, 45); x0 = rnd.uniform(950, 1850); ph = rnd.uniform(0, 100)
        y = 700 - ((t * sp + ph * sp) % 700); x = x0 + 30 * math.sin(t + i)
        paste_c(scene, scaled(A, "note", 70), x, y, rot=15 * math.sin(t * 2 + i), alpha=min(1, (700 - y) / 150, y / 150) if y > 0 else 0)

def camera(t, shake):
    bar = t2bar(t)
    keys = [(-99, 1.7, 640, 380), (0, 1.7, 640, 380), (1.5, 1.7, 640, 380), (3.6, 1.0, 960, 540),
            (4, 1.1, 760, 560), (8, 1.1, 760, 560), (9, 1.0, 960, 540), (12, 1.0, 960, 540), (13, 1.3, 800, 380), (15.6, 1.3, 800, 380),
            (16.2, 1.0, 960, 540), (36, 1.0, 960, 540), (44, 1.0, 960, 540),
            (52, 1.0, 960, 540), (55, 1.2, 760, 520), (999, 1.2, 760, 520)]
    for a, b in zip(keys, keys[1:]):
        if a[0] <= bar < b[0]:
            u = ease((bar - a[0]) / (b[0] - a[0])); z, x, y = lerp(a[1], b[1], u), lerp(a[2], b[2], u), lerp(a[3], b[3], u); break
    if 20 <= bar < 36 or 44 <= bar < 52: z *= 1 + 0.012 * max(0, 1 - (real_beat(t) % 1) * 4)
    x += shake * math.sin(t * 90); y += shake * math.cos(t * 77)
    return z, x, y

def end_card(frame, t):
    bar = t2bar(t)
    if bar < END_BAR - 0.3: return
    u = ease((bar - END_BAR + 0.3) / 0.8)
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((W / 2 - 640, 290, W / 2 + 640, 610), radius=60, fill=(40, 60, 130, 205), outline=(255, 214, 0, 255), width=6)
    d.text((W / 2, 400), "La Folie des Petits", font=font(120), anchor="mm", fill=(255, 214, 0, 255), stroke_width=10, stroke_fill=(150, 50, 120, 255))
    d.text((W / 2, 540), "À demain les amis !", font=font(60, "SemiBold"), anchor="mm", fill=(255, 255, 255, 255), stroke_width=5, stroke_fill=(40, 40, 110, 255))
    im.putalpha(im.getchannel("A").point(lambda v: int(v * u))); frame.alpha_composite(im)

def render_frame(A, t):
    bar = t2bar(t)
    scene = A["bg"].copy()
    ambient_notes(scene, A, t)
    draw_sprite(scene, A["duck"], friends_pose(t, "duck"))
    draw_sprite(scene, A["mouse"], friends_pose(t, "mouse"))
    ep = ele_pose(t)
    draw_stool(scene, t, A)
    draw_sprite(scene, A["ele"], ep, shadow=170)
    draw_cushions(scene, t, A)
    draw_fx(scene, A, t, ep)
    z, cx, cy = camera(t, ep.get("shake", 0)); vw, vh = W / z, H / z
    x0 = min(max(cx - vw / 2, 0), W - vw); y0 = min(max(cy - vh / 2, 0), scene.height - vh)
    frame = scene.resize((W, H), Image.BILINEAR, box=(x0, y0, x0 + vw, y0 + vh))
    # "jusqu'au lendemain": quick night then sunrise
    L = line_at(bar)
    if L and "lendemain" in L["text"]:
        lb = (bar - L["bar"]) / 2; k = math.sin(math.pi * min(1, max(0, (lb - 0.25) / 0.75)))
        X, Y = A["ele"]["pivot_scene"]
        darkness(frame, A, k * 0.8, ((X - x0) * z, (Y - 330 - y0) * z, 380 * z), t)
        u = min(1, max(0, (lb - 0.25) / 0.75))
        paste_c(frame, scaled(A, "moon", 130), 200 + 1500 * u, 300 - 220 * math.sin(math.pi * u), alpha=k)
        if u > 0.75: paste_c(frame, scaled(A, "sun", 150), 300, 240 - 120 * ease((u - .75) * 4), alpha=ease((u - .75) * 4))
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
