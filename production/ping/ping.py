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
add(0, "Un, deux, trois…", "intro"); add(2, "Attention, ça glisse !", "intro")
c1 = ["Petit pingouin sur la banquise,", "Il marche doucement, il glisse, il glisse,", "Il met ses deux ailes en arrière,",
      "Et fait une danse extraordinaire !", "Il avance sans bouger,", "Il recule sans tomber,",
      "Les phoques applaudissent très fort,", "Et les poissons crient encore !"]
for i, t in enumerate(c1): add(4 + 2 * i, t, "c1")
ref = ["Glisse glisse, petit pingouin !", "Fais le moonwalk sur le chemin !", "À gauche, à droite, un petit saut,", "Remue tes ailes comme un oiseau !",
       "Glisse glisse, tourne en rond !", "Tape des pieds sur la chanson !", "Un, deux, trois, fais comme lui !", "Le pingouin danse toute la nuit !"]
for i, t in enumerate(ref): add(20 + 2 * i, t, "ref")
c2 = ["Un petit phoque veut essayer,", "Il glisse et tombe sur son nez,", "Le morse rigole avec ses dents,", "Et recommence en sautillant !"]
for i, t in enumerate(c2): add(36 + 2 * i, t, "c2")
fin = ["Glisse glisse, petit pingouin !", "Fais le moonwalk sur le chemin !", "À gauche, à droite, un petit saut,", "Toute la banquise danse bientôt !"]
for i, t in enumerate(fin): add(44 + 2 * i, t, "fin")
add(52, "Oups ! Attention, ça glisse !", "outro", 3)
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
    A["ping"] = cut("ping_cut.png", 230, 30, 645, 905)
    A["seal"] = cut("seal_cut.png", 0, 440, 140, 700)
    A["pbear"] = cut("bear_cut.png", 970, 620, 1140, 905)
    A["walrus"] = cut("walrus_cut.png", 1330, 640, 1490, 920)
    ef = ImageFont.truetype("/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf", 109)
    for k, ch in dict(star="⭐", note="🎵", notes="🎶", heart="💙", clap="👏", fish="🐟", fish2="🐠", sparkle="✨", dizzy="💫",
                      laugh="😂", snow="❄️", moon="🌙").items():
        im = Image.new("RGBA", (160, 160), (0, 0, 0, 0))
        ImageDraw.Draw(im).text((10, 10), ch, font=ef, embedded_color=True)
        A[k] = im.crop(im.getbbox())
    return A

HEAD = (520 * S, 250 * S)
def ping_pose(t):
    bar = t2bar(t); beat = real_beat(t)
    p = dict(dx=0, dy=0, sx=1, sy=1, rot=0, shake=0)
    if in_gap(t):
        p["dx"] = 40 * math.sin(math.pi * beat / 2); p["rot"] = 5 * math.sin(math.pi * beat / 2); return p
    b = abs(math.sin(math.pi * beat)); p["sy"] = 1 - 0.015 * (1 - b); p["rot"] = 2.5 * math.sin(math.pi * beat)
    L = line_at(bar)
    if not L: return p
    txt = L["text"]; lbeat = (t - bar2t(L["bar"])) / BEATSEC
    def jump(at, h=90, d=1.0):
        u = (lbeat - at) / d
        if 0 <= u < 1: p["dy"] = -h * hop(u); p["sy"] = 1 + 0.05 * hop(u)
        elif -0.3 < u * d < 0: p["sy"] = 0.93
    def glide(amp=50, per=4): p["dx"] = amp * math.sin(2 * math.pi * lbeat / per); p["rot"] = -6 * math.cos(2 * math.pi * lbeat / per)
    def moonwalk():
        ph = lbeat % 1; p["dx"] = (-50 * ph if ph < 0.8 else -40 + 200 * (ph - 0.8)) if lbeat < 6 else 0
        p["rot"] = 4 + 3 * math.sin(2 * math.pi * lbeat); p["sy"] = 1 - 0.02 * math.sin(2 * math.pi * lbeat)
    if txt.startswith("Un, deux, trois…"):
        for q in range(3): jump(q, 40, 0.8)
    elif "Attention" in txt and L["sec"] == "intro": glide(50, 4)
    elif "banquise," in txt: p["dy"] = -15 * hop(lbeat % 1)
    elif "marche doucement" in txt: glide(45, 4)
    elif "ailes en arrière" in txt: k = ease(lbeat / 2); p["rot"] = 7 * k; p["sy"] = 1 + 0.03 * k
    elif "extraordinaire" in txt: p["rot"] = 8 * math.sin(math.pi * lbeat); p["dy"] = -25 * hop(lbeat % 1)
    elif "avance sans bouger" in txt: p["dx"] = 60 * ease(lbeat / 6); p["rot"] = -4
    elif "recule sans tomber" in txt: p["dx"] = 60 - 110 * ease(lbeat / 6); p["rot"] = 5 * math.sin(3 * math.pi * lbeat)
    elif "applaudissent" in txt or "crient encore" in txt: p["rot"] = 6 * math.sin(math.pi * lbeat)
    elif txt.startswith("Glisse glisse"):
        if "tourne en rond" in txt and lbeat >= 3:
            c = math.cos(2 * math.pi * ease((lbeat - 3) / 4)); p["sx"] = math.copysign(max(0.85, abs(c)), c)
        else: glide(55, 2)
    elif "moonwalk" in txt: moonwalk()
    elif "À gauche" in txt:
        p["dx"] = -55 * ease(lbeat) if lbeat < 2 else (lerp(-55, 55, ease(lbeat - 2)) if lbeat < 4 else 55 * (1 - ease((lbeat - 5) / 2)))
        jump(4, 110, 1.0)
    elif "Remue tes ailes" in txt: p["rot"] = 7 * math.sin(4 * math.pi * lbeat); p["sx"] = 1 + 0.03 * math.sin(8 * math.pi * lbeat)
    elif "Tape des pieds" in txt:
        ph = lbeat % 1; p["dy"] = -30 * hop(ph) if ph < 0.5 else 0
        if ph >= 0.5: p["shake"] = 8 * max(0, 1 - (ph - 0.5) * 4)
    elif txt.startswith("Un, deux, trois, fais"):
        for q in range(3): jump(q, 60, 0.9)
        if lbeat >= 3: p["rot"] = 8 * math.sin(math.pi * lbeat)
    elif "toute la nuit" in txt: glide(40, 2); p["dy"] = -20 * hop(lbeat % 1)
    elif L["sec"] == "c2": p["rot"] = 4 * math.sin(math.pi * lbeat)
    elif "banquise danse" in txt: p["rot"] = 8 * math.sin(math.pi * lbeat); p["dy"] = -35 * hop(lbeat % 1)
    elif L["sec"] == "outro":
        if lbeat < 2: k = math.sin(math.pi * min(lbeat / 1.2, 1)); p["rot"] = -22 * k; p["dx"] = 50 * k; p["dy"] = 25 * k
        else: glide(30, 4)
    return p

def friend_pose(t, who, i):
    bar = t2bar(t); beat = real_beat(t) + i * 0.33
    p = dict(dx=0, dy=-4 * abs(math.sin(math.pi * beat)), rot=3 * math.sin(math.pi * beat))
    L = line_at(bar); txt = L["text"] if L else ""; lbeat = (t - bar2t(L["bar"])) / BEATSEC if L else 0
    if (20 <= bar < 36 or 44 <= bar < 52):
        p["dy"] = -30 * hop(beat % 1); p["rot"] = 7 * math.sin(math.pi * beat)
    if who == "seal":
        if "applaudissent" in txt: p["dy"] = -35 * hop((lbeat * 2) % 1); p["rot"] = 10 * math.sin(4 * math.pi * lbeat)
        if "veut essayer" in txt: p["dx"] = 60 * ease(lbeat / 4); p["rot"] = -5
        if "tombe sur son nez" in txt:
            k = ease(min(1, lbeat / 1.5)); rec = ease((lbeat - 5) / 2)
            p["dx"] = 60 + 30 * k * (1 - rec) - 60 * rec; p["rot"] = -55 * k * (1 - rec); p["dy"] = 10 * k * (1 - rec)
        if "rigole avec ses dents" in txt: p["dx"] = 0
        if "sautillant" in txt: p["dy"] = -45 * hop((lbeat) % 1); p["rot"] = 6 * math.sin(math.pi * lbeat)
    if who == "walrus" and "rigole" in txt:
        p["rot"] = 7 * math.sin(4 * math.pi * lbeat); p["dy"] = -12 * abs(math.sin(4 * math.pi * lbeat))
    if who == "walrus" and "sautillant" in txt: p["dy"] = -40 * hop((lbeat + 0.5) % 1)
    if who == "pbear" and ("applaudissent" in txt or "fais comme lui" in txt): p["dy"] = -30 * hop((lbeat * 2) % 1)
    return p

def snow(scene, t):
    rnd = random.Random(5); d = ImageDraw.Draw(scene)
    for i in range(60):
        sp = rnd.uniform(40, 110); x0 = rnd.uniform(0, W); ph = rnd.uniform(0, 50); r = rnd.uniform(2, 6)
        y = (t * sp + ph * sp) % (H + 40) - 20; x = x0 + 25 * math.sin(t * 0.8 + i)
        d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255, 210))

def draw_fx(scene, A, t, pp):
    bar = t2bar(t); L = line_at(bar)
    piv = A["ping"]["pivot_scene"]; a = math.radians(-pp["rot"])
    hx, hy = (HEAD[0] - piv[0]) * pp["sx"], (HEAD[1] - piv[1]) * pp["sy"]
    head = (piv[0] + hx * math.cos(a) - hy * math.sin(a) + pp["dx"], piv[1] + hx * math.sin(a) + hy * math.cos(a) + pp["dy"])
    if L:
        txt = L["text"]; lbeat = (t - bar2t(L["bar"])) / BEATSEC; T = lambda b: bar2t(L["bar"]) + b * BEATSEC
        def pop(w, at, x, y, c, size=95, dur=2.0, rot=-5):
            u = lbeat - at
            if 0 <= u < dur: pop_text(scene, w, x, y, int(size * back_out(u * 2.5)) + 1, min(1, (dur - u) * 2.5), c, rot)
        if txt.startswith("Un, deux, trois…"):
            for q, w in enumerate(["1", "2", "3 !"]): pop(w, q, 1000 + q * 170, 150 + (q % 2) * 50, [(41, 121, 255), (255, 64, 129), (255, 150, 0)][q], 130, 1.3, (-8, 5, -3)[q])
        if "Attention" in txt: pop("Attention !", 0.3, 1150, 140, (230, 50, 50), 110, 3.5)
        if "extraordinaire" in txt: burst(scene, A, t, T(1), head[0], head[1], "sparkle", 10, 2, 65, 1.5)
        if "applaudissent" in txt:
            for q in range(4): burst(scene, A, t, T(q * 2), 170, 520, "clap", 5, 10 + q, 60, 1.0)
            pop("Clap clap !", 1, 330, 330, (41, 121, 255), 85, 5)
        if "crient encore" in txt:
            for i in range(4):
                u = (lbeat - 0.5 - i * 1.5) / 1.6
                if 0 <= u < 1:
                    bx = [220, 1250, 1550, 950][i]
                    paste_c(scene, scaled(A, "fish" if i % 2 else "fish2", 140, flip=i % 2 == 0), bx + 200 * (u - .5) * (1 if i % 2 else -1),
                            1010 - 330 * hop(u), rot=(u - .5) * 140 * (1 if i % 2 else -1))
            pop("Encore !", 2, 1150, 150, (255, 120, 0), 110, 4)
        if "moonwalk" in txt: pop("Moonwalk !", 0.5, 1150, 140, (130, 60, 220), 100, 4)
        if "petit saut" in txt: burst(scene, A, t, T(4.5), head[0], head[1] + 200, "star", 8, 3, 55, 1.2)
        if "Tape des pieds" in txt:
            for q in range(4): pop("TAP !", q * 2 + 0.5, 1050 + (q % 2) * 250, 150 + (q % 2) * 70, [(41, 121, 255), (255, 64, 129)][q % 2], 85, 1.2)
        if "fais comme lui" in txt:
            for q, w in enumerate(["1", "2", "3 !"]): pop(w, q, 1000 + q * 170, 150 + (q % 2) * 50, [(41, 121, 255), (255, 64, 129), (255, 150, 0)][q], 120, 1.2)
        if "toute la nuit" in txt: burst(scene, A, t, T(0.5), head[0], head[1] - 80, "star", 12, 4, 60, 1.8)
        if "tombe sur son nez" in txt:
            pop("Oups !", 1.2, 380, 330, (230, 50, 50), 100, 4)
            if 1.5 <= lbeat < 5: paste_c(scene, scaled(A, "dizzy", 80), 230 + 30 * math.cos(t * 6), 560 + 15 * math.sin(t * 6))
        if "rigole avec ses dents" in txt:
            burst(scene, A, t, T(0.5), 1500, 750, "laugh", 6, 5, 70, 1.6); pop("Ha ha ha !", 1, 1450, 450, (160, 90, 40), 90, 5)
        if L["sec"] == "fin" or "Remue tes ailes" in txt:
            for q in range(4): burst(scene, A, t, T(q * 2), 960 + (380 if q % 2 else -380), 380, "notes", 6, 40 + q, 60)
        if L["sec"] == "outro": pop("OUPS !", 0.2, 1150, 160, (230, 50, 50), 150, 4, -8)
    if 44 <= bar < 52:
        rnd = random.Random(7); d = ImageDraw.Draw(scene); t0 = bar2t(44)
        cols = [(255, 64, 129), (41, 121, 255), (255, 214, 0), (0, 200, 83), (255, 109, 0), (170, 0, 255)]
        for i in range(70):
            sp = rnd.uniform(90, 200); x0 = rnd.uniform(0, W); ph = rnd.uniform(0, 30)
            yy = ((t - t0) * sp + ph * sp) % (H + 100) - 50; xx = x0 + 30 * math.sin(t * 2 + i)
            a2 = t * 4 + i; s = 9; dx, dy = s * math.cos(a2), s * .5 * math.sin(a2)
            d.polygon([(xx - dx, yy - dy), (xx + dy, yy - dx), (xx + dx, yy + dy), (xx - dy, yy + dx)], fill=cols[i % 6] + (255,))
    if in_gap(t):
        g0 = [g for g in GAPS if g[0] <= t < g[1]][0][0]
        for q in range(8): burst(scene, A, t, g0 + q * BAR / 2, 700 + (300 if q % 2 else -200), 300, "note" if q % 2 else "notes", 5, 60 + q, 55, 1.3)

def camera(t, shake=0):
    bar = t2bar(t)
    keys = [(-99, 1.6, 640, 400), (0, 1.6, 640, 400), (2.5, 1.6, 640, 400), (3.8, 1.0, 960, 540),
            (4, 1.0, 960, 540), (16, 1.0, 960, 540), (16.6, 1.15, 760, 600), (19.5, 1.15, 760, 600), (20, 1.0, 960, 540),
            (36, 1.0, 960, 540), (36.5, 1.12, 700, 620), (39.5, 1.12, 700, 620), (40.3, 1.12, 1200, 620), (42.6, 1.12, 1200, 620), (43.4, 1.0, 960, 540),
            (52, 1.0, 960, 540), (55, 1.25, 720, 480), (999, 1.25, 720, 480)]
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
    d.rounded_rectangle((W / 2 - 640, 290, W / 2 + 640, 610), radius=60, fill=(30, 80, 160, 210), outline=(255, 255, 255, 255), width=6)
    d.text((W / 2, 400), "La Folie des Petits", font=font(120), anchor="mm", fill=(120, 210, 255, 255), stroke_width=10, stroke_fill=(20, 40, 110, 255))
    d.text((W / 2, 540), "Attention, ça glisse !  À bientôt !", font=font(58, "SemiBold"), anchor="mm", fill=(255, 255, 255, 255), stroke_width=5, stroke_fill=(20, 40, 110, 255))
    im.putalpha(im.getchannel("A").point(lambda v: int(v * u))); frame.alpha_composite(im)

def render_frame(A, t):
    scene = A["bg"].copy()
    for i, k in enumerate(["seal", "pbear", "walrus"]): draw_sprite(scene, A[k], friend_pose(t, k, i))
    pp = ping_pose(t)
    draw_sprite(scene, A["ping"], pp, shadow=150)
    draw_fx(scene, A, t, pp)
    snow(scene, t)
    z, cx, cy = camera(t, pp.get("shake", 0)); vw, vh = W / z, H / z
    x0 = min(max(cx - vw / 2, 0), W - vw); y0 = min(max(cy - vh / 2, 0), scene.height - vh)
    frame = scene.resize((W, H), Image.BILINEAR, box=(x0, y0, x0 + vw, y0 + vh))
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
