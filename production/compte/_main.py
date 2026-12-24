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

