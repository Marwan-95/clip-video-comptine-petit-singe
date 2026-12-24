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

