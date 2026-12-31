import math, os, sys, subprocess, wave, random
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

D = os.path.dirname(os.path.abspath(__file__))
W, H, FPS = 1920, 1080, 25
BPM = 4 * 60 / 1.88  # tempo of the sung track (one lyric line = 2 bars = 3.76 s)
BEAT = 60 / BPM
BAR = 4 * BEAT
TOTAL_BARS = 64
DUR = 107.9
SONG = "song.m4a"
SR = 44100

# ---------------- lyrics / timeline (start bar, length in bars, text, section) -------------
LINES = []
def add(bar, text, sec, n=2):
    LINES.append(dict(bar=bar, n=n, text=text, sec=sec))

add(0, "Coucou les amis ! Vous êtes prêts ?", "intro")
add(2, "Le petit singe veut danser !", "intro")
c1 = ["Dans la jungle au petit matin,", "Un petit singe saute dans le jardin,",
      "Il met ses mains sur ses genoux,", "Puis il fait trois bonds partout !",
      "Il tourne à gauche, il tourne à droite,", "Il fait une grimace qui nous épate,",
      "Il tire la langue, il dit bonjour,", "Et recommence encore et toujours !"]
for i, t in enumerate(c1): add(4 + 2 * i, t, "c1")
ref = ["Hop hop hop, petit singe !", "Tape des mains et puis balance !",
       "Hop hop hop, petit singe !", "Tout le monde entre dans la danse !",
       "Saute en haut, saute en bas,", "Tourne, tourne et frappe trois fois !",
       "Hop hop hop, quel rigolo !", "Le petit singe fait le show !"]
for i, t in enumerate(ref): add(20 + 2 * i, t, "ref")
c2 = ["Un perroquet vient le regarder,", "Un petit tigre veut l'imiter,",
      "L'éléphant danse sur un pied,", "Et la girafe se met à sauter !"]
for i, t in enumerate(c2): add(36 + 2 * i, t, "c2")
fin = ["Hop hop hop, petit singe !", "Tape des mains et puis balance !",
       "Hop hop hop, petit singe !", "Toute la jungle entre dans la danse !"]
for i, t in enumerate(fin): add(44 + 2 * i, t, "fin")
for i, t in enumerate(fin[:3]): add(52 + 2 * i, t, "fin", 4 if i == 2 else 2)  # the song's last chorus stops after 3 lines
add(60, "Un dernier saut… et tout le monde au dodo !", "outro", 3)

# ---- sync with the sung track: start time (s) of each lyric line, in order ----
# new recording (Le_Petit_Singe_Danse.mp3, 120 BPM): verses 4 s per line, choruses 2 s per line (speech recognition)
LINE_T = [1.6, 4.1,
          14.05, 18.05, 22.05, 26.05, 30.05, 34.05, 38.05, 42.05,
          47.1, 49.1, 51.1, 53.1, 55.1, 57.1, 59.1, 61.1,
          64.2, 68.2, 72.0, 75.4,
          81.4, 83.4, 85.4, 87.4, 89.4, 91.4, 93.4,
          95.4]
RBEAT, RPHASE = 0.4995, 0.35   # real beat length and phase of the sung track
ANCH = [(LINE_T[i], L["bar"]) for i, L in enumerate(LINES)]
def t2bar(t):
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
    for L in LINES:
        if L["bar"] <= bar < L["bar"] + L["n"]:
            return L
    return None

# ---------------- helpers ----------------
def ease(x):
    x = min(max(x, 0), 1); return x * x * (3 - 2 * x)
def lerp(a, b, t): return a + (b - a) * t
def back_out(x):
    x = min(max(x, 0), 1); c = 1.70158
    return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2
def hop(phase):  # 0..1 -> parabola jump
    phase = phase % 1; return 4 * phase * (1 - phase)

# ================= AUDIO =================
NOTE = lambda n: 440 * 2 ** ((n - 69) / 12)
CH = {"C": [60, 64, 67], "F": [65, 69, 72], "G": [67, 71, 74], "Am": [69, 72, 76],
      "Dm": [62, 65, 69], "Em": [64, 67, 71]}

def chords_for_bar(b):
    if b < 4: return ["C", "C", "F", "G"][b]
    if b < 20 or 36 <= b < 44:
        return ["C", "G", "Am", "F"][(b - 4) % 4]
    if b < 36 or 44 <= b < 60:
        return ["F", "G", "C", "Am", "F", "G", "C", "C"][(b - 20) % 8]
    return ["F", "G", "C", "C"][(b - 60) % 4]

def make_audio():
    n = int(DUR * SR) + SR
    L = np.zeros(n); R = np.zeros(n)
    def put(sig, t, pan=0.5, g=1.0):
        i = int(t * SR); j = min(n, i + len(sig))
        if i >= n: return
        L[i:j] += sig[:j - i] * g * (1 - pan) * 2 * 0.5 * 2 ** 0.5
        R[i:j] += sig[:j - i] * g * pan * 2 * 0.5 * 2 ** 0.5
    def env(d, a=0.005, dec=6.0):
        t = np.arange(int(d * SR)) / SR
        e = np.exp(-t * dec); k = int(a * SR); e[:k] *= np.linspace(0, 1, k); return t, e
    def marimba(f, d=0.45):
        t, e = env(d, 0.003, 7)
        return (np.sin(2 * np.pi * f * t) + 0.25 * np.sin(2 * np.pi * 4 * f * t) * np.exp(-t * 30)) * e
    def lead(f, d=0.3):
        t, e = env(d, 0.01, 5)
        s = np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * 2 * f * t) + 0.15 * np.sin(2 * np.pi * 3 * f * t)
        s *= (1 + 0.004 * np.sin(2 * np.pi * 5.5 * t))
        return s * e
    def bass(f, d=0.45):
        t, e = env(d, 0.005, 4)
        ph = (f * t) % 1; tri = 4 * np.abs(ph - 0.5) - 1
        return (0.7 * tri + 0.5 * np.sin(2 * np.pi * f * t)) * e
    def kick():
        t, e = env(0.3, 0.001, 12)
        f = 50 + 90 * np.exp(-t * 30); return np.sin(2 * np.pi * np.cumsum(f) / SR) * e
    rng = np.random.default_rng(1)
    def snare():
        t, e = env(0.18, 0.001, 22); nz = rng.standard_normal(len(t))
        nz = nz - np.concatenate([[0], nz[:-1]]) * 0.6
        return (0.6 * nz + 0.5 * np.sin(2 * np.pi * 190 * t)) * e
    def clap():
        t, e = env(0.2, 0.001, 18); nz = rng.standard_normal(len(t))
        nz = nz - np.concatenate([[0], nz[:-1]])
        g = np.ones(len(t));
        for k in (0.0, 0.012, 0.024): g[int(k * SR):int(k * SR) + 60] *= 1.8
        return nz * e * g * 0.5
    def hat(d=0.05):
        t, e = env(d, 0.001, 60); nz = rng.standard_normal(len(t))
        nz = nz - np.concatenate([[0], nz[:-1]]); return nz * e
    def boing(t0, up=True):
        t, e = env(0.35, 0.003, 7)
        f = 300 + (500 if up else -150) * (1 - np.exp(-t * 8)) + 30 * np.sin(2 * np.pi * 14 * t)
        put(np.sin(2 * np.pi * np.cumsum(f) / SR) * e, t0, 0.5, 0.18)
    def glock(f, t0, g=0.12, pan=0.5):
        t, e = env(1.2, 0.002, 3)
        put((np.sin(2 * np.pi * f * t) + 0.3 * np.sin(2 * np.pi * 2.76 * f * t) * np.exp(-t * 8)) * e, t0, pan, g)

    for b in range(TOTAL_BARS):
        t0 = b * BAR
        ch = CH[chords_for_bar(b)]
        sec = "intro" if b < 4 else "c1" if b < 20 else "ref" if b < 36 else "c2" if b < 44 else "fin" if b < 60 else "outro"
        big = sec in ("ref", "fin")
        outro = sec == "outro"
        # drums
        if not outro or b == 60:
            for q in range(4):
                if q in (0, 2) or (big and q == 3 and b % 2): put(kick(), t0 + q * BEAT, 0.5, 0.55)
                if q in (1, 3) and sec != "intro": put(clap() if big else snare(), t0 + q * BEAT, 0.5, 0.3)
            for e8 in range(8):
                put(hat(0.04 if e8 % 2 else 0.07), t0 + e8 * BEAT / 2, 0.65, 0.07 if e8 % 2 else 0.1)
        # bass
        root = ch[0] - 24
        pat = [(0, root), (1.5, root), (2, root + 7), (3, root + 12 if big else root)]
        if outro: pat = [(0, root)]
        for q, nn in pat: put(bass(NOTE(nn), 0.45 if not outro else 1.6), t0 + q * BEAT, 0.5, 0.35)
        # chords (marimba comp on offbeats)
        if not outro:
            for q in (0.5, 1.5, 2.5, 3.5):
                for k, nn in enumerate(ch): put(marimba(NOTE(nn), 0.3), t0 + q * BEAT, 0.35 + 0.15 * k, 0.07)
        # melody
        bi = b % 2
        if sec in ("ref", "fin"):
            hi = [n + 12 for n in ch]
            if bi == 0:   # "Hop hop hop" hook
                notes = [(0, hi[2], .35), (1, hi[2], .35), (2, hi[2], .35), (3, hi[1], .3), (3.5, hi[0], .3)]
            else:
                notes = [(0, hi[1], .3), (0.5, hi[0], .3), (1, hi[1], .3), (1.5, hi[2], .3), (2, hi[1], .6), (3, hi[0], .5)]
        elif sec in ("c1", "c2", "intro"):
            hi = [n + 12 for n in ch]
            if bi == 0:
                notes = [(0, hi[0], .3), (0.5, hi[0], .25), (1, hi[1], .3), (1.5, hi[2], .3), (2, hi[1], .3), (2.5, hi[0], .3), (3, hi[1], .5)]
            else:
                notes = [(0, hi[2], .3), (1, hi[1], .3), (1.5, hi[0], .3), (2, hi[1], .8)]
            if sec == "intro": notes = notes[::2]
        else:
            hi = [n + 12 for n in ch]
            notes = [(0, hi[2], 1.0), (1, hi[1], 1.0), (2, hi[0], 1.6)]
        for q, nn, d in notes:
            put(lead(NOTE(nn), d + 0.15), t0 + q * BEAT, 0.5, 0.17 if not outro else 0.13)
            if outro: glock(NOTE(nn + 12), t0 + q * BEAT, 0.08, 0.6)
    # sound fx synced to actions
    for L_ in LINES:
        txt = L_["text"]; t0 = L_["bar"] * BAR
        if "saute dans" in txt or "trois bonds" in txt or "Saute en haut" in txt or "girafe" in txt:
            for q in range(3): boing(t0 + BAR + q * BEAT, True)
        if "dernier saut" in txt: boing(t0 + BEAT * 2, True)
        if "frappe trois" in txt:
            for q in range(3): glock(NOTE(84 + 4 * q), t0 + BAR + q * BEAT, 0.12)
    # final chime + sparkles at start
    for k, nn in enumerate([72, 76, 79, 84]): glock(NOTE(nn), 0.05 + k * 0.12, 0.1, 0.3 + 0.13 * k)
    for k, nn in enumerate([84, 79, 76, 72, 67]): glock(NOTE(nn), 63 * BAR + k * 0.3, 0.1)
    mix = np.stack([L, R], 1)
    # simple fade out & limiter
    fo = int(2.0 * SR); end = int(DUR * SR)
    mix = mix[:end]; mix[-fo:] *= np.linspace(1, 0, fo)[:, None]
    mix = np.tanh(mix * 1.6) * 0.85
    with wave.open(os.path.join(D, "music.wav"), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((mix * 32767).astype(np.int16).tobytes())

# ================= VISUALS =================
S = W / 1672
FONT = os.path.join(D, "Fredoka.ttf")
def font(sz, wt="Bold"):
    f = ImageFont.truetype(FONT, sz)
    try: f.set_variation_by_name(wt)
    except Exception: pass
    return f

def load_assets():
    A = {}
    bg = Image.open(os.path.join(D, "bg_clean.png")).convert("RGB")
    A["bg"] = bg.resize((W, int(941 * S)), Image.LANCZOS).convert("RGBA")
    m = Image.open(os.path.join(D, "monkey_cut.png")).convert("RGBA")
    bb = m.getbbox(); m = m.crop(bb)
    A["mk_off"] = ((480 + bb[0]) * S, bb[1] * S)
    A["monkey"] = m.resize((int(m.width * S), int(m.height * S)), Image.LANCZOS)
    # pad monkey so feet-centre is image centre (rotation pivot)
    mk = A["monkey"]; fx = mk.width * 0.52; fy = mk.height * 0.97
    A["feet_scene"] = (A["mk_off"][0] + fx, A["mk_off"][1] + fy)
    A["feet_local"] = (fx, fy)
    ef = ImageFont.truetype("/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf", 109)
    for k, ch in dict(parrot="🦜", tiger="🐯", elephant="🐘", giraffe="🦒", star="⭐", note="🎵",
                      moon="🌙", banana="🍌", sparkle="✨", heart="💛", zzz="💤").items():
        im = Image.new("RGBA", (160, 160), (0, 0, 0, 0))
        ImageDraw.Draw(im).text((10, 10), ch, font=ef, embedded_color=True)
        A[k] = im.crop(im.getbbox())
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
        a = im.getchannel("A").point(lambda v: int(v * alpha)); im = im.copy(); im.putalpha(a)
    dst.alpha_composite(im, (int(cx - im.width / 2), int(cy - im.height / 2))) if (
        0 <= int(cx - im.width / 2) and 0 <= int(cy - im.height / 2) and
        int(cx - im.width / 2) + im.width <= dst.width and int(cy - im.height / 2) + im.height <= dst.height) \
        else dst.paste(im, (int(cx - im.width / 2), int(cy - im.height / 2)), im)

def monkey_pose(t):
    """returns dict(dx, dy, sx, sy, rot) depending on lyrics."""
    bar = t2bar(t); beat = (t - RPHASE) / RBEAT
    L = line_at(bar)
    p = dict(dx=0, dy=0, sx=1, sy=1, rot=0)
    # default groove: small bob on beats
    bob = abs(math.sin(math.pi * beat))
    p["sy"] = 1 - 0.015 * (1 - bob); p["sx"] = 1 + 0.01 * (1 - bob)
    p["rot"] = 1.5 * math.sin(math.pi * beat)
    if not L: return p
    txt = L["text"]; lbeat = (t - bar2t(L["bar"])) / RBEAT; lb = lbeat / 4
    def jumps(height=70, count=None):
        ph = lbeat % 1
        if count is not None and lbeat >= count: return
        h = hop(ph); p["dy"] = -height * h
        sq = max(0, 1 - ph * 6) if ph < 0.15 else (max(0, (ph - 0.88) * 8) if ph > 0.88 else 0)
        p["sy"] = 1 - 0.08 * sq + 0.04 * h; p["sx"] = 1 + 0.07 * sq - 0.02 * h
    if "veut danser" in txt or "saute dans" in txt:
        jumps(55)
    elif "genoux" in txt:
        k = ease(min(lb * 2, 1)) * (1 - ease((lb - 1.6) * 3))
        p["sy"] = 1 - 0.12 * k * (0.8 + 0.2 * abs(math.sin(math.pi * beat)))
        p["sx"] = 1 + 0.06 * k
    elif "trois bonds" in txt:
        if lbeat >= 4: jumps(110, count=7); p["dx"] = 40 * math.sin(math.pi * (lbeat - 4))
    elif "tourne à gauche" in txt:
        if lbeat < 4: p["rot"] = 9 * math.sin(math.pi * min(lbeat / 2, 1) / 1) if lbeat < 2 else 9
        else: p["rot"] = lerp(9, -9, ease((lbeat - 4) / 1.5))
        p["sx"] = -1 if 2 <= lbeat < 4 else 1  # look left
    elif "grimace" in txt:
        w = math.sin(2 * math.pi * lbeat)
        p["sx"] = 1 + 0.07 * w; p["sy"] = 1 - 0.07 * w
    elif "tire la langue" in txt:
        p["rot"] = 7 * math.sin(2 * math.pi * lbeat / 2)
    elif "recommence" in txt:
        jumps(60)
    elif txt.startswith("Hop hop hop"):
        if lbeat < 3: jumps(90)
        else: p["rot"] = 6 * math.sin(math.pi * lbeat)
    elif "balance" in txt:
        p["rot"] = 8 * math.sin(math.pi * lbeat / 2)
        p["dx"] = -25 * math.sin(math.pi * lbeat / 2)
    elif "entre dans la danse" in txt:
        jumps(50); p["rot"] = 5 * math.sin(math.pi * lbeat)
    elif "Saute en haut" in txt:
        if lbeat < 2: jumps(130)
        else:
            k = abs(math.sin(math.pi * lbeat / 2)); p["sy"] = 1 - 0.13 * k; p["sx"] = 1 + 0.07 * k
    elif "frappe trois" in txt:
        if lbeat < 4:  # spin
            c = math.cos(2 * math.pi * ease(lbeat / 4) * 2); p["sx"] = math.copysign(max(0.82, abs(c)), c); p["rot"] = 5 * math.sin(2 * math.pi * lbeat / 2)
        else:
            ph = (lbeat - 4) % 1; p["sy"] = 1 - 0.06 * max(0, 1 - ph * 4)
    elif "quel rigolo" in txt:
        p["rot"] = 10 * math.sin(math.pi * lbeat); jumps(40)
    elif "fait le show" in txt:
        jumps(70); p["sx"] *= 1.03
    elif L["sec"] == "c2":
        p["rot"] = 4 * math.sin(math.pi * lbeat)
        if "imiter" in txt: jumps(50)
    elif L["sec"] == "outro":
        if 1.5 <= lbeat < 3: jumps(150, count=3) if False else None
        if lbeat < 2: pass
        elif lbeat < 3:
            ph = lbeat - 2; p["dy"] = -170 * hop(ph); p["sy"] = 1 + 0.05 * hop(ph)
        else:
            k = ease((lbeat - 3) / 3); p["rot"] = 3 * math.sin(math.pi * lbeat / 4) * (1 - k * 0.5)
            p["sy"] = 1 - 0.03 * k
    return p

def draw_monkey(scene, A, p):
    mk = A["monkey"]
    sx, sy = p["sx"], p["sy"]
    flip = sx < 0; sx = abs(sx)
    w = max(2, int(mk.width * sx)); h = int(mk.height * sy)
    im = mk.resize((w, h), Image.BILINEAR)
    fx, fy = A["feet_local"][0] * sx, A["feet_local"][1] * sy
    if flip: im = im.transpose(Image.FLIP_LEFT_RIGHT); fx = w - fx
    # pad to put feet at centre
    R = int(max(w, h) * 1.05)
    pad = Image.new("RGBA", (2 * R, 2 * R), (0, 0, 0, 0))
    pad.paste(im, (int(R - fx), int(R - fy)))
    if p["rot"]: pad = pad.rotate(p["rot"], resample=Image.BICUBIC)
    X, Y = A["feet_scene"]
    X += p["dx"]; Y += p["dy"]
    # shadow
    sh = Image.new("RGBA", (420, 80), (0, 0, 0, 0))
    k = max(0.45, 1 + p["dy"] / 250)
    ImageDraw.Draw(sh).ellipse((210 - 190 * k, 40 - 26 * k, 210 + 190 * k, 40 + 26 * k), fill=(70, 40, 10, int(110 * k)))
    sh = sh.filter(ImageFilter.GaussianBlur(10))
    scene.alpha_composite(sh, (int(A["feet_scene"][0] + p["dx"] - 210), int(A["feet_scene"][1] - 48)))
    scene.paste(pad, (int(X - R), int(Y - R)), pad)

# ----- animals -----
def draw_animals(scene, A, t):
    bar = t2bar(t); beat = bar * 4
    if bar < 36 or bar >= 62.5: return
    def entry(b0): return back_out((bar - b0) / 0.6)
    allin = bar >= 44
    leave = ease((bar - 61.5) / 1.0) if bar > 61.5 else 0
    # parrot: flies in top-left, hovers
    if bar >= 36:
        e = entry(36)
        x = lerp(-200, 470, e) + 30 * math.sin(beat * math.pi / 2) - leave * 700
        y = 230 + 30 * math.sin(beat * math.pi) - (40 * abs(math.sin(beat * math.pi)) if allin else 0)
        flap = 1 + 0.12 * math.sin(beat * 2 * math.pi * 2)
        im = scaled(A, "parrot", 190, flip=True)
        im = im.resize((im.width, int(im.height * flap)))
        paste_c(scene, im, x, y, rot=10 * math.sin(beat * math.pi))
    # tiger: bottom left, imitates hops
    if bar >= 38:
        e = entry(38)
        ph = (beat % 1)
        jump = 60 * hop(ph) if (38 <= bar < 40 or allin) and bar >= 38.5 else 0
        x = lerp(-250, 420, e) - leave * 800; y = 880 - jump
        paste_c(scene, scaled(A, "tiger", 210), x, y, rot=6 * math.sin(beat * math.pi))
    # elephant: right side, dancing on one foot (tilt)
    if bar >= 40:
        e = entry(40)
        x = lerp(W + 300, 1480, e) + leave * 800
        tilt = 14 * math.sin(beat * math.pi / 2)
        paste_c(scene, scaled(A, "elephant", 260, flip=True), x, 860 - 20 * abs(math.sin(beat * math.pi / 2)), rot=tilt)
    # giraffe: far right jumping
    if bar >= 42:
        e = entry(42)
        x = lerp(W + 300, 1750, e) + leave * 800
        jump = 90 * hop(beat % 1) if bar >= 42.5 else 0
        paste_c(scene, scaled(A, "giraffe", 330, flip=True), x, 800 - jump, rot=4 * math.sin(beat * math.pi))

# ----- particles / fx -----
def burst(scene, A, t, t0, cx, cy, key="star", n=10, seed=0, size=60, dur=1.2):
    u = (t - t0) / dur
    if not (0 <= u < 1): return
    rnd = random.Random(seed)
    for i in range(n):
        ang = 2 * math.pi * i / n + rnd.uniform(-.3, .3); sp = rnd.uniform(180, 380)
        x = cx + math.cos(ang) * sp * ease(u * 1.4); y = cy + math.sin(ang) * sp * ease(u * 1.4) + 120 * u * u
        im = scaled(A, key, int(size * (1 - 0.4 * u)))
        paste_c(scene, im, x, y, rot=360 * u * (1 if i % 2 else -1), alpha=1 - u ** 2)

def draw_fx(scene, A, t):
    bar = t2bar(t)
    L = line_at(bar)
    if L:
        txt = L["text"]; t0 = bar2t(L["bar"])
        if "Tape des mains" in txt:
            for q in range(2): burst(scene, A, t, t0 + q * 2 * BEAT, 960, 520, "star", 9, q + int(t0))
        if "frappe trois" in txt:
            for q in range(3): burst(scene, A, t, t0 + BAR + q * BEAT, 960, 500, "sparkle", 8, 10 + q, 70)
        if "bonjour" in txt:
            burst(scene, A, t, t0 + BAR, 1120, 330, "heart", 7, 5, 55)
        if "fait le show" in txt or ("entre dans la danse" in txt):
            for q in range(4): burst(scene, A, t, t0 + q * BEAT * 2, 960 + (300 if q % 2 else -300), 400, "note", 6, 30 + q, 60)
    # confetti during final refrain
    if 44 <= bar < 60:
        rnd = random.Random(7)
        cols = [(255, 64, 129), (41, 121, 255), (255, 214, 0), (0, 200, 83), (255, 109, 0), (170, 0, 255)]
        d = ImageDraw.Draw(scene)
        for i in range(70):
            sp = rnd.uniform(90, 200); x0 = rnd.uniform(0, W); ph = rnd.uniform(0, 30)
            yy = ((t - bar2t(44)) * sp + ph * sp) % (H + 100) - 50
            xx = x0 + 30 * math.sin(t * 2 + i)
            a = t * 4 + i; s = 9
            dx, dy = s * math.cos(a), s * 0.5 * math.sin(a)
            d.polygon([(xx - dx, yy - dy), (xx + dy, yy - dx), (xx + dx, yy + dy), (xx - dy, yy + dx)], fill=cols[i % 6] + (255,))
    # "HOP !" pops
    if L and L["text"].startswith("Hop hop hop"):
        lbeat = (bar - L["bar"]) * 4
        for q in range(3):
            u = lbeat - q
            if 0 <= u < 1:
                s = back_out(u * 3); a = 1 - max(0, (u - 0.6) / 0.4)
                pop_text(scene, "HOP !", 520 + q * 440, 200 + (q % 2) * 60, int(110 * s) + 1, a, [(255, 64, 129), (41, 121, 255), (0, 170, 70)][q], rot=(-10, 6, -4)[q])

def pop_text(scene, txt, cx, cy, size, alpha, col, rot=0):
    if size < 8: return
    f = font(size)
    bb = f.getbbox(txt); w, h = bb[2] - bb[0] + 40, bb[3] - bb[1] + 40
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.text((20 - bb[0], 20 - bb[1]), txt, font=f, fill=col + (255,), stroke_width=max(3, size // 12), stroke_fill=(255, 255, 255, 255))
    paste_c(scene, im, cx, cy, rot=rot, alpha=max(0, min(1, alpha)))

# ----- camera -----
def camera(t):
    bar = t2bar(t)
    keys = [(-9, 2.0, 330, 330), (0, 2.0, 330, 330), (1.6, 2.0, 330, 330), (3.6, 1.0, 960, 540), (4, 1.0, 960, 540),
            (6, 1.25, 960, 470), (12, 1.25, 960, 470), (13.5, 1.45, 970, 380), (19.5, 1.15, 960, 500),
            (20, 1.0, 960, 540), (36, 1.0, 960, 540), (37, 1.08, 760, 520), (41, 1.08, 1160, 540),
            (44, 1.0, 960, 540), (60, 1.0, 960, 540), (61, 1.0, 960, 540), (64, 1.2, 960, 560), (99, 1.2, 960, 560)]
    for i in range(len(keys) - 1):
        a, b = keys[i], keys[i + 1]
        if a[0] <= bar < b[0]:
            u = ease((bar - a[0]) / (b[0] - a[0]))
            z, x, y = lerp(a[1], b[1], u), lerp(a[2], b[2], u), lerp(a[3], b[3], u)
            break
    if 20 <= bar < 36 or 44 <= bar < 60:  # beat pulse
        z *= 1 + 0.012 * max(0, 1 - (t2bar(t) * 4 % 1) * 4)
    return z, x, y

# ----- lyrics -----
def word_times(L):
    words = L["text"].split(" ")
    span = (bar2t(L["bar"] + L["n"]) - bar2t(L["bar"])) * 0.85
    wts = [max(2, len(w.strip(",!?…"))) + 1.5 for w in words]
    tot = sum(wts); out = []; acc = bar2t(L["bar"]) + 0.05
    for w, wt in zip(words, wts):
        out.append((w, acc)); acc += span * wt / tot
    return out

SEC_COL = dict(intro=(41, 121, 255), c1=(0, 160, 80), ref=(255, 64, 129), c2=(255, 120, 0), fin=(255, 64, 129), outro=(110, 90, 220))
def draw_lyrics(frame, t):
    bar = t2bar(t)
    L = line_at(bar)
    if not L: return
    u_in = (bar - L["bar"]) / 0.12; u_out = (L["bar"] + L["n"] - bar) / 0.1
    a = min(1, u_in, u_out)
    fs = 66
    f = font(fs)
    words = word_times(L)
    sp = f.getlength(" ")
    widths = [f.getlength(w) for w, _ in words]
    total = sum(widths) + sp * (len(words) - 1)
    if total > W - 200:
        fs = int(fs * (W - 200) / total); f = font(fs); sp = f.getlength(" ")
        widths = [f.getlength(w) for w, _ in words]; total = sum(widths) + sp * (len(words) - 1)
    ph, pw = fs + 60, total + 110
    panel = Image.new("RGBA", (int(pw) + 20, int(ph) + 20), (0, 0, 0, 0))
    d = ImageDraw.Draw(panel)
    col = SEC_COL[L["sec"]]
    d.rounded_rectangle((10, 14, pw + 10, ph + 14), radius=ph // 2, fill=(0, 0, 0, 60))
    d.rounded_rectangle((10, 8, pw + 10, ph + 8), radius=ph // 2, fill=(255, 255, 255, 235), outline=col + (255,), width=6)
    x = 65; y = 8 + ph / 2
    for (w, tw), ww in zip(words, widths):
        sung = t >= tw
        c = col if sung else (60, 60, 90)
        d.text((x, y), w, font=f, fill=c + (255,), anchor="lm")
        x += ww + sp
    # bouncing ball on current word
    cur = [i for i, (w, tw) in enumerate(words) if t >= tw]
    s = 1 + 0.15 * (1 - min(1, a))
    py = H - ph - 60 + 40 * (1 - ease(min(1, u_in)))
    frame_alpha = max(0, a)
    if frame_alpha < 1:
        al = panel.getchannel("A").point(lambda v: int(v * frame_alpha)); panel.putalpha(al)
    px = (W - panel.width) / 2
    frame.alpha_composite(panel, (int(px), int(py)))
    if cur and frame_alpha > 0.5:
        i = cur[-1]; tw = words[i][1]; nxt = words[i + 1][1] if i + 1 < len(words) else tw + 0.4
        u = min(1, (t - tw) / max(0.05, nxt - tw))
        xs = px + 10 + 65 + sum(widths[:i]) + sp * i + widths[i] / 2
        yb = py + 6 - 34 * hop(u * 0.999) - 14
        dd = ImageDraw.Draw(frame)
        dd.ellipse((xs - 15, yb - 15, xs + 15, yb + 15), fill=(255, 214, 0, 255), outline=(255, 140, 0, 255), width=4)

def title_overlay(frame, t):
    # intro: small chip; end card
    bar = t2bar(t)
    if bar >= 62.3:
        u = ease((bar - 62.3) / 0.8)
        f = font(120); f2 = font(56, "SemiBold")
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        d.rounded_rectangle((W / 2 - 640, 290, W / 2 + 640, 610), radius=60, fill=(40, 30, 100, 190), outline=(255, 214, 0, 255), width=6)
        d.text((W / 2, 400), "La Folie des Petits", font=f, anchor="mm", fill=(255, 214, 0, 255), stroke_width=10, stroke_fill=(120, 50, 160, 255))
        d.text((W / 2, 540), "Bonne nuit les amis !  À bientôt !", font=f2, anchor="mm", fill=(255, 255, 255, 255), stroke_width=5, stroke_fill=(60, 40, 120, 255))
        al = im.getchannel("A").point(lambda v: int(v * u)); im.putalpha(al)
        frame.alpha_composite(im)

def night(frame, A, t):
    bar = t2bar(t)
    if bar < 61: return
    k = ease((bar - 61) / 1.6)
    ov = Image.new("RGBA", (W, H), (20, 25, 80, int(150 * k)))
    frame.alpha_composite(ov)
    if k > 0.05:
        rnd = random.Random(3); d = ImageDraw.Draw(frame)
        for i in range(45):
            x, y = rnd.uniform(0, W), rnd.uniform(0, 420)
            tw = 0.5 + 0.5 * math.sin(t * 3 + i * 1.7)
            r = 2 + 3 * tw
            d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 250, 200, int(230 * k * (0.4 + 0.6 * tw))))
        paste_c(frame, scaled(A, "moon", 150), 1600, 150 - 40 * (1 - k), rot=-10 + 5 * math.sin(t), alpha=k)
        if bar > 62:
            for i in range(3):
                u = ((t - bar2t(62)) * 0.6 + i / 3) % 1
                paste_c(frame, scaled(A, "zzz", 70 + 30 * i), 1060 + 120 * u + 20 * i, 330 - 200 * u, alpha=min(1, (1 - u) * 2) * k)

def render_frame(A, t):
    scene = A["bg"].copy()
    if scene.height < H:
        pass
    # bg is 1920x1080.6 -> fine
    draw_animals_back = None
    draw_monkey(scene, A, monkey_pose(t))
    draw_animals(scene, A, t)
    draw_fx(scene, A, t)
    z, cx, cy = camera(t)
    vw, vh = W / z, H / z
    x0 = min(max(cx - vw / 2, 0), W - vw); y0 = min(max(cy - vh / 2, 0), scene.height - vh)
    frame = scene.resize((W, H), Image.BILINEAR, box=(x0, y0, x0 + vw, y0 + vh)) if z != 1 or y0 else scene.crop((0, 0, W, H))
    night(frame, A, t)
    draw_lyrics(frame, t)
    title_overlay(frame, t)
    # fade in / out
    fa = min(1, t / 0.6, max(0, (DUR - t) / 1.2))
    if fa < 1:
        frame.alpha_composite(Image.new("RGBA", (W, H), (0, 0, 0, int(255 * (1 - fa)))))
    return frame.convert("RGB")

def render_segment(idx, f0, f1):
    A = load_assets()
    out = os.path.join(D, f"seg{idx}.mp4")
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "19",
                          "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
    for fi in range(f0, f1):
        p.stdin.write(render_frame(A, fi / FPS).tobytes())
    p.stdin.close(); p.wait()

if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "audio": make_audio()
    elif mode == "still":
        A = load_assets()
        for t in map(float, sys.argv[2:]):
            render_frame(A, t).save(os.path.join(D, f"still_{t:06.2f}.jpg"), quality=85)
    elif mode == "seg":
        render_segment(int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]))
