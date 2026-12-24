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
add(0, "Mais qui voit-on tout là-haut ?", "intro"); add(2, "C'est Lola la girafe !", "intro")
c1 = ["Lola a un très long cou,", "Elle regarde partout partout,", "Elle voit les nuages dans le ciel,",
      "Et les oiseaux qui déploient leurs ailes.", "Elle veut manger une feuille en haut,", "Mais elle chatouille un petit oiseau,",
      "Il fait cui-cui, elle fait hi hi,", "Et tous les deux deviennent amis !"]
for i, t in enumerate(c1): add(4 + 2 * i, t, "c1")
ref = ["Lola Lola, tourne ton cou !", "Lola Lola, danse avec nous !", "Tout en haut, tout en bas,", "Fais comme Lola, regarde là !",
       "Long long cou, petit petit pas,", "Lève les bras et tourne comme ça !", "Lola Lola, quelle merveille !", "La plus grande danseuse du soleil !"]
for i, t in enumerate(ref): add(20 + 2 * i, t, "ref")
c2 = ["Un petit zèbre vient danser,", "Un bébé lion veut essayer,", "Lola se baisse pour les saluer,", "Et toute la savane vient chanter !"]
for i, t in enumerate(c2): add(36 + 2 * i, t, "c2")
fin = ["Lola Lola, tourne ton cou !", "Lola Lola, danse avec nous !", "Tout en haut, tout en bas,", "Toute la savane chante avec toi !"]
for i, t in enumerate(fin): add(44 + 2 * i, t, "fin")
add(52, "Un bisou tout là-haut !", "outro", 3)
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
    A["gir"] = cut("gir_cut.png", 0, 0, 470, 730)
    A["zebra"] = cut("zebra_cut.png", 860, 650, 975, 941)
    A["lion"] = cut("lion_cut.png", 1110, 680, 1260, 941)
    ef = ImageFont.truetype("/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf", 109)
    for k, ch in dict(star="⭐", note="🎵", notes="🎶", heart="💖", bird="🐦", leaf="🍃", cloud="☁️", butterfly="🦋",
                      sparkle="✨", kiss="😘", lips="💋", elephant="🐘", monkey="🐒", parrot="🦜", hippo="🦛", ostrich="🦩", sun="🌞").items():
        im = Image.new("RGBA", (160, 160), (0, 0, 0, 0))
        ImageDraw.Draw(im).text((10, 10), ch, font=ef, embedded_color=True)
        A[k] = im.crop(im.getbbox())
    return A

HEAD = (600 * S, 230 * S)
def gir_pose(t):
    bar = t2bar(t); beat = real_beat(t)
    p = dict(dx=0, dy=0, sx=1, sy=1, rot=0)
    if in_gap(t):
        p["rot"] = 6 * math.sin(math.pi * beat / 2); p["sy"] = 1 + 0.02 * abs(math.sin(math.pi * beat)); return p
    p["rot"] = 2.5 * math.sin(math.pi * beat / 2); p["sy"] = 1 + 0.01 * abs(math.sin(math.pi * beat))
    L = line_at(bar)
    if not L: return p
    txt = L["text"]; lbeat = (t - bar2t(L["bar"])) / BEATSEC
    def look(amp=10, period=4): p["rot"] = amp * math.sin(2 * math.pi * lbeat / period)
    def stretch(k): p["sy"] = 1 + 0.12 * k; p["sx"] = 1 - 0.03 * k
    if "qui voit-on" in txt: stretch(ease(lbeat / 4)); look(4, 8)
    elif "C'est Lola" in txt: look(8, 2)
    elif "long cou" in txt and L["sec"] == "c1": stretch(math.sin(math.pi * min(lbeat / 6, 1)))
    elif "partout" in txt: look(12, 2)
    elif "nuages" in txt: p["rot"] = 8 * ease(lbeat / 2); stretch(0.4 * ease(lbeat / 2))
    elif "oiseaux" in txt: p["rot"] = lerp(8, -6, ease(lbeat / 6))
    elif "feuille" in txt: stretch(ease(lbeat / 3) * (1 - ease((lbeat - 6) / 2))); p["rot"] = 5 * ease(lbeat / 3)
    elif "chatouille" in txt: p["rot"] = 4 + 4 * math.sin(4 * math.pi * lbeat)
    elif "cui-cui" in txt: look(6, 1)
    elif "amis" in txt: look(5, 4)
    elif "tourne ton cou" in txt: look(14, 4)
    elif "danse avec nous" in txt: look(8, 2); p["sy"] = 1 + 0.03 * abs(math.sin(math.pi * lbeat))
    elif "Tout en haut" in txt:
        k = math.sin(math.pi * lbeat / 2) if lbeat < 4 else 0; stretch(k) if k > 0 else None
        if k < 0: p["sy"] = 1 + 0.08 * k; p["dy"] = -40 * k
    elif "regarde là" in txt: p["rot"] = -12 * ease((lbeat - 1) / 1.5)
    elif "Long long" in txt: stretch(abs(math.sin(math.pi * lbeat / 2)) * (1 if lbeat < 2 else 0.3))
    elif "Lève les bras" in txt: look(12, 2)
    elif "merveille" in txt: look(6, 2); stretch(0.3)
    elif "danseuse du soleil" in txt: p["rot"] = 10 * math.sin(math.pi * lbeat / 2)
    elif "zèbre" in txt: p["rot"] = -6 * ease(lbeat / 2)
    elif "lion" in txt: p["rot"] = -9 * ease(lbeat / 2)
    elif "baisse" in txt:
        k = math.sin(math.pi * min(lbeat / 6, 1)); p["rot"] = -14 * k; p["dy"] = 35 * k; p["sy"] = 1 - 0.04 * k
    elif "savane" in txt: look(8, 2)
    elif L["sec"] == "outro":
        k = ease(lbeat / 2); stretch(0.5 * k); p["rot"] = 5 * math.sin(math.pi * lbeat / 2)
    return p

def friend_pose(t, who):
    bar = t2bar(t); beat = real_beat(t)
    off = 0.5 if who == "lion" else 0
    p = dict(dy=-5 * abs(math.sin(math.pi * (beat + off))), rot=3 * math.sin(math.pi * (beat + off)))
    if bar >= 20 and not (36 <= bar < 44) and bar < 52:
        p["dy"] = -30 * hop((beat + off) % 1); p["rot"] = 6 * math.sin(math.pi * (beat + off))
    if (who == "zebra" and bar >= 36) or (who == "lion" and bar >= 38):
        if bar < 52: p["dy"] = -45 * hop((beat + off) % 1); p["rot"] = 8 * math.sin(math.pi * (beat + off))
    if who == "lion" and 38 <= bar < 40:   # bébé lion essaie (un peu maladroit)
        lb = (bar - 38) * 4; p["rot"] = 15 * math.sin(math.pi * lb); p["dy"] = -60 * hop(lb % 1) if lb > 2 else 0
    return p

def flyer(scene, A, key, size, x, y, rot=0, alpha=1, flap=0, flip=False):
    im = scaled(A, key, size, flip)
    if flap: im = im.resize((im.width, max(2, int(im.height * (1 - 0.35 * abs(math.sin(flap)))))))
    paste_c(scene, im, x, y, rot=rot, alpha=alpha)

def draw_fx(scene, A, t, gp):
    bar = t2bar(t); L = line_at(bar)
    piv = A["gir"]["pivot_scene"]
    a = math.radians(-gp["rot"]); hx, hy = HEAD[0] - piv[0], (HEAD[1] - piv[1]) * gp["sy"]
    head = (piv[0] + hx * math.cos(a) - hy * math.sin(a), piv[1] + hx * math.sin(a) + hy * math.cos(a) + gp["dy"])
    # butterflies all the time
    for i in range(3):
        x = (300 + 520 * i + 160 * math.sin(t * 0.5 + i * 2)) % W; y = 180 + 120 * i + 60 * math.sin(t * 0.9 + i)
        flyer(scene, A, "butterfly", 75, x, y, rot=10 * math.sin(t * 2 + i), flap=t * 12 + i)
    if L:
        txt = L["text"]; lbeat = (t - bar2t(L["bar"])) / BEATSEC; T = lambda b: bar2t(L["bar"]) + b * BEATSEC
        if "nuages" in txt:
            for i in range(3):
                u = (lbeat + i * 1.2) / 10
                flyer(scene, A, "cloud", 170 + 30 * i, 1900 - 1500 * u, 110 + 70 * i, alpha=min(1, lbeat / 1.5, (8 - lbeat) / 1.5))
        if "oiseaux" in txt:
            for i in range(4):
                u = (lbeat - i * 0.8) / 6
                if 0 <= u < 1: flyer(scene, A, "bird", 90, -100 + 2100 * u, 300 - 120 * math.sin(math.pi * u) + 40 * i, flap=t * 10 + i, flip=True)
        if "feuille" in txt:
            flyer(scene, A, "leaf", 100, head[0] + 160, head[1] - 170 + 8 * math.sin(t * 3), rot=20 * math.sin(t * 2), alpha=min(1, lbeat))
        if "chatouille" in txt or "cui-cui" in txt or ("amis" in txt and L["sec"] == "c1"):
            base = bar2t(14) if "chatouille" in txt else None
            u = min(1, (t - bar2t(14)) / (3 * BEATSEC))
            bx = lerp(-100, head[0] + 170, ease(u)); by = lerp(150, head[1] - 150, ease(u)) - 15 * abs(math.sin(t * 8))
            flyer(scene, A, "bird", 150, bx, by, rot=10 * math.sin(t * 6), flap=t * 12 if u < 1 else 0, flip=True)
            if "cui-cui" in txt:
                for w, q, (x, y), c in [("Cui-cui !", 0.3, (head[0] + 380, head[1] - 230), (41, 121, 255)), ("Hi hi !", 4, (head[0] + 420, head[1] - 60), (255, 64, 129))]:
                    u2 = lbeat - q
                    if 0 <= u2 < 3.2: pop_text(scene, w, x, y, int(90 * back_out(u2 * 1.5)) + 1, min(1, (3.2 - u2) * 2), c, -6)
            if "amis" in txt: burst(scene, A, t, T(1), head[0] + 120, head[1] - 120, "heart", 10, 3, 60, 1.6)
        if txt.startswith("Lola Lola"):
            for q, (w, c, (x, y)) in enumerate([("LO", (255, 140, 0), (1250, 120)), ("LA !", (255, 64, 129), (1420, 150))]):
                for rep in (0, 1):
                    u = lbeat - q * 0.5 - rep * 1.0
                    if 0 <= u < 1.0: pop_text(scene, w, x + rep * 40, y + rep * 30, int(95 * back_out(u * 3)) + 1, 1 - max(0, (u - .6) / .4), c, (-6, 6)[q])
        if "merveille" in txt or "danseuse du soleil" in txt:
            burst(scene, A, t, T(0.5), head[0], head[1] - 100, "sparkle", 10, 7, 60, 1.4)
        if "danseuse du soleil" in txt or "merveille" in txt:
            sx, sy = 1340 * S, 100 * S; k = 0.5 + 0.5 * math.sin(t * 6)
            d = ImageDraw.Draw(scene)
            for i in range(12):
                an = math.radians(i * 30 + t * 40); r0, r1 = 130, 190 + 30 * k
                d.line([(sx + r0 * math.cos(an), sy + r0 * math.sin(an)), (sx + r1 * math.cos(an), sy + r1 * math.sin(an))], fill=(255, 220, 60, 200), width=10)
        if "savane" in txt and L["sec"] == "c2" or "savane chante" in txt:
            for i, k in enumerate(["elephant", "monkey", "parrot", "hippo", "ostrich"]):
                u = (lbeat - 0.5 - i * 0.5) / 1.2
                if u >= 0:
                    x = [560, 740, 920, 1720, 1860][i]; y = lerp(1300, 950 - 30 * (i % 2), back_out(min(u, 1))) - 30 * hop((real_beat(t) + i / 2) % 1)
                    flyer(scene, A, k, 190, x, y, rot=8 * math.sin(math.pi * real_beat(t) + i))
            for q in range(4): burst(scene, A, t, T(q * 2), 960 + (380 if q % 2 else -380), 380, "notes", 6, 40 + q, 60)
        if "baisse" in txt: burst(scene, A, t, T(3), 1150, 700, "heart", 8, 5, 55, 1.5)
        if L["sec"] == "outro":
            burst(scene, A, t, T(1), head[0] + 60, head[1] + 40, "lips", 8, 11, 70, 1.8)
            burst(scene, A, t, T(2.5), head[0] + 60, head[1] + 40, "heart", 10, 12, 60, 1.8)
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

def camera(t):
    bar = t2bar(t)
    keys = [(-99, 1.7, 620, 330), (0, 1.7, 620, 330), (2.5, 1.7, 620, 330), (3.8, 1.0, 960, 540),
            (4, 1.0, 960, 540), (5.5, 1.15, 760, 480), (8, 1.15, 760, 480), (8.8, 1.0, 960, 540), (12, 1.0, 960, 540), (13, 1.2, 800, 420),
            (19.5, 1.2, 800, 420), (20, 1.0, 960, 540), (36, 1.0, 960, 540), (36.8, 1.15, 1150, 640), (41.5, 1.15, 1150, 640), (42.5, 1.0, 960, 540),
            (52, 1.0, 960, 540), (55, 1.25, 700, 420), (999, 1.25, 700, 420)]
    for a, b in zip(keys, keys[1:]):
        if a[0] <= bar < b[0]:
            u = ease((bar - a[0]) / (b[0] - a[0])); z, x, y = lerp(a[1], b[1], u), lerp(a[2], b[2], u), lerp(a[3], b[3], u); break
    if 20 <= bar < 36 or 44 <= bar < 52: z *= 1 + 0.012 * max(0, 1 - (real_beat(t) % 1) * 4)
    return z, x, y

def end_card(frame, t):
    bar = t2bar(t)
    if bar < END_BAR - 0.3: return
    u = ease((bar - END_BAR + 0.3) / 0.8)
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((W / 2 - 640, 290, W / 2 + 640, 610), radius=60, fill=(200, 90, 20, 205), outline=(255, 230, 120, 255), width=6)
    d.text((W / 2, 400), "La Folie des Petits", font=font(120), anchor="mm", fill=(255, 230, 80, 255), stroke_width=10, stroke_fill=(150, 50, 120, 255))
    d.text((W / 2, 540), "Bisous les amis !  À bientôt !", font=font(60, "SemiBold"), anchor="mm", fill=(255, 255, 255, 255), stroke_width=5, stroke_fill=(120, 40, 30, 255))
    im.putalpha(im.getchannel("A").point(lambda v: int(v * u))); frame.alpha_composite(im)

def render_frame(A, t):
    scene = A["bg"].copy()
    draw_sprite(scene, A["zebra"], friend_pose(t, "zebra"))
    draw_sprite(scene, A["lion"], friend_pose(t, "lion"))
    gp = gir_pose(t)
    draw_sprite(scene, A["gir"], gp)
    draw_fx(scene, A, t, gp)
    z, cx, cy = camera(t); vw, vh = W / z, H / z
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
