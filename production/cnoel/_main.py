def sec_at(t):
    L = line_at(t2bar(t))
    if L: return L["sec"]
    return "ref" if in_gap(t) and t > 50 else "intro"

def poses(t):
    b = real_beat(t); bar = t2bar(t); L = line_at(bar); sec = sec_at(t)
    g = dict(intro=0.4, c1=0.6, pre=0.75, ref=1.0, c2=0.65, fin=1.1, outro=1.0).get(sec, 0.6)
    txt = L["text"] if L else ""; lb = (t - bar2t(L["bar"])) / BEATSEC if L else 0
    sw = math.sin(math.pi * b); party = sec in ("ref", "fin", "outro")
    P = dict(
        singer=dict(rot=1.2 * g * math.sin(math.pi * b / 2)),
        sing_head=dict(rot=2.5 * g * math.sin(math.pi * b / 2 + 0.8), dy=-3 * g * hop(b)),
        sing_hand=dict(rot=5 * g * math.sin(math.pi * b), dy=-4 * hop(b)),
        monkey=dict(rot=3.5 * g * sw, dy=-9 * g * hop(b)),
        mk_l=dict(rot=16 * math.sin(math.pi * b)), mk_r=dict(rot=-16 * math.sin(math.pi * b + 1)),
        frog=dict(rot=-3 * g * sw, dy=-9 * g * hop(b + 0.5)),
        giraffe=dict(rot=2.5 * g * math.sin(math.pi * b + 1.2), dy=-7 * g * hop(b)),
        gir_hoof=dict(rot=18 * math.sin(math.pi * b)), gir_ear=dict(rot=10 * math.sin(2 * math.pi * b / 2)),
        ele=dict(rot=-2.5 * g * sw, dy=-8 * g * hop(b + 0.5)),
        ele_ear=dict(sx=1 + 0.07 * math.sin(math.pi * b)), ele_trunk=dict(rot=10 * math.sin(math.pi * b)),
        bear=dict(rot=2.5 * g * sw, dy=-9 * g * hop(b), sy=1 + 0.012 * g * math.cos(2 * math.pi * b)),
        bear_l=dict(rot=-14 * abs(math.sin(math.pi * b))), bear_r=dict(rot=14 * abs(math.sin(math.pi * b))),
        ping=dict(rot=-3.5 * g * sw, dy=-8 * g * hop(b + 0.5)),
        ping_wl=dict(rot=-16 * g * abs(math.sin(math.pi * b))), ping_wr=dict(rot=16 * g * abs(math.sin(math.pi * b))),
    )
    k = 1 + (0.03 if party else 0.012) * max(0, 1 - (b % 1) * 3)
    P["logo"] = dict(sx=k, sy=k, rot=2 * math.sin(math.pi * b / 2))
    if "C'est Noël" in txt:
        u = lb % 4; kk = 1 + 0.07 * max(0, 1 - u / 1.2) * (1 if u < 2 else 0.6)
        P["title"] = dict(sx=kk, sy=kk, rot=2 * math.sin(math.pi * lb))
    else: P["title"] = dict(sx=k, sy=k)
    if "Hey hey" in txt:
        for c in ("monkey", "frog", "giraffe", "ele", "bear", "ping"): P[c]["dy"] = -16 * hop(b)
    if c2_who(txt):
        for c in c2_who(txt):
            P[c]["dy"] = P[c].get("dy", 0) * 2.0; P[c]["rot"] = P[c].get("rot", 0) * 1.6
    if sec == "outro":
        for i, c in enumerate(("monkey", "frog", "giraffe", "ele", "bear", "ping")): P[c]["dy"] = -15 * hop(b + i / 3)
    return P

def c2_who(txt):
    return {"Les rues": ("monkey", "frog"), "Les enfants": ("giraffe",), "Un peu": ("ele",), "On voudrait": ("bear", "ping")}.get(" ".join(txt.split(" ")[:2]), ())

# ---------------- fx ----------------
_r = random.Random(21)
LIGHTS = [(1015 * S, 62 * S, 1.6)] + [(x * S, y * S, .6) for x, y in
          [(_r.uniform(1510, 1665), _r.uniform(300, 820)) for _ in range(16)] + [(_r.uniform(5, 140), _r.uniform(240, 600)) for _ in range(7)] +
          [(_r.uniform(330, 450), _r.uniform(90, 190)) for _ in range(5)] + [(1080, 60), (1660, 120), (60, 180), (310, 125)]]
GLITTER = [(_r.uniform(690, 1040) * S, _r.uniform(560, 935) * S) for _ in range(40)]
def lights(scene, t, k=1.0):
    d = ImageDraw.Draw(scene)
    for i, (x, y, s) in enumerate(LIGHTS):
        a = (0.5 + 0.5 * math.sin(t * 2.6 + i * 2.1)) ** 2 * k
        twinkle(d, x, y, 26 * s * (0.6 + 0.4 * a), a)
    for i, (x, y) in enumerate(GLITTER):
        a = max(0, math.sin(t * 3.1 + i * 1.37)) ** 6
        twinkle(d, x, y, 13 * a + 2, a)

MIC = (1105 * S, 455 * S)
CENT = dict(singer=(930, 300), monkey=(218, 494), frog=(494, 367), giraffe=(1596, 482), ele=(436, 850), bear=(1298, 873), ping=(1700, 896))

def garland(scene, t, k):
    if k <= 0: return
    d = ImageDraw.Draw(scene); cols = [(255, 60, 60), (60, 220, 90), (255, 210, 40), (80, 150, 255), (255, 120, 220)]
    for row, (y0, sag) in enumerate([(12, 55), (22, 45)]):
        xs0 = 0 if row == 0 else W / 2; xs1 = W / 2 if row == 0 else W
        pts = [(xs0 + (xs1 - xs0) * q / 40, y0 + sag * 4 * (q / 40) * (1 - q / 40)) for q in range(41)]
        n = int(41 * min(1, k)); d.line(pts[:max(2, n)], fill=(40, 90, 40, 255), width=4)
        for i in range(0, n, 3):
            x, y = pts[i]; on = 0.5 + 0.5 * math.sin(t * 5 + i + row)
            c = cols[(i // 3) % 5]; d.ellipse((x - 9, y + 2, x + 9, y + 22), fill=c + (255,))
            if on > 0.5: d.ellipse((x - 18, y - 6, x + 18, y + 30), fill=c + (int(90 * on),))

def beams(scene, t, k):
    if k <= 0: return
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    cols = [(255, 60, 120), (80, 160, 255), (255, 220, 60), (120, 255, 140)]
    for i in range(4):
        a = math.radians(90 + 32 * math.sin(t * 1.6 + i * 1.7)); x0 = [200, 760, 1160, 1720][i]
        x1, y1 = x0 + 1400 * math.cos(a), 1400 * math.sin(a); w = 110
        d.polygon([(x0, -10), (x1 - w, y1), (x1 + w, y1)], fill=cols[i] + (int(32 * k),))
    scene.alpha_composite(im)

def heavy_snow(scene, t, k, A):
    if k <= 0: return
    rnd = random.Random(33)
    for i in range(int(22 * k)):
        sp = rnd.uniform(60, 140); x0 = rnd.uniform(0, W); ph = rnd.uniform(0, 30)
        y = (t * sp + ph * sp) % (H + 120) - 60; x = x0 + 50 * math.sin(t + i)
        paste_c(scene, scaled(A, "snow", rnd.randint(30, 60)), x, y, rot=(t * 40 + i * 30) % 360, alpha=0.9)

def flow_notes(scene, A, t, t0, seed, dur=2.2):
    u = (t - t0) / dur
    if not (0 <= u < 1): return
    rnd = random.Random(seed)
    for i in range(3):
        ex, ey = rnd.uniform(150, 420), rnd.uniform(-380, -200)
        x = MIC[0] + 40 + ex * u + 25 * math.sin(u * 9 + i); y = MIC[1] - 20 + ey * u
        paste_c(scene, scaled(A, "note" if (i + seed) % 2 else "notes", rnd.randint(45, 65)), x, y, rot=20 * math.sin(u * 7 + i), alpha=min(1, (1 - u) * 3, u * 8))

def draw_fx(scene, A, t):
    bar = t2bar(t); L = line_at(bar); sec = sec_at(t)
    beams(scene, t, (1 if sec in ("ref", "fin") else 0) * (0.6 if "Ce soir" not in (L["text"] if L else "") else 1.3))
    if L:
        txt = L["text"]; lbeat = (t - bar2t(L["bar"])) / BEATSEC; T = lambda b: bar2t(L["bar"]) + b * BEATSEC
        def pop(w, at, x, y, c, size=95, dur=2.0, rot=-5):
            u = lbeat - at
            if 0 <= u < dur: pop_text(scene, w, x, y, int(size * back_out(u * 2.5)) + 1, min(1, (dur - u) * 2.5), c, rot)
        def emo(key, at, x, y, size=110, dur=3.0):
            u = lbeat - at
            if 0 <= u < dur: paste_c(scene, scaled(A, key, max(4, int(size * back_out(u * 2.5)))), x, y + 8 * math.sin(t * 5), rot=6 * math.sin(t * 4), alpha=min(1, (dur - u) * 2.5))
        # notes flying from the microphone on sung lines
        if sec != "intro" or "Na na" in txt:
            for q in range(int(L["n"] * 2)): flow_notes(scene, A, t, T(q * 2 + 0.3), 7 + q + int(L["bar"]) * 3)
        if txt.startswith("C'est Noël, c'est Noël !"): burst(scene, A, t, T(0.2), 1560, 190, "sparkle", 16, 2, 70, 1.8)
        if "C'est Noël, c'est Noël, oh" in txt:
            burst(scene, A, t, T(0.1), 1560, 190, "star", 12, int(bar), 65, 1.5); burst(scene, A, t, T(2.1), 1560, 190, "sparkle", 12, int(bar) + 1, 65, 1.5)
        if "étoiles à ma fenêtre" in txt:
            emo("star", 0.5, 60, 330, 90, 7); emo("star", 1.2, 400, 160, 80, 6.3); emo("star", 1.9, 1700, 600, 80, 5.6)
        if "guirlandes" in txt: pass  # garland drawn below
        if "cloches" in txt:
            for q in range(4): burst(scene, A, t, T(q * 1.6 + 0.3), [560, 1500, 300, 1700][q], [200, 360, 250, 650][q], "bell", 5, 20 + q, 70, 1.4)
            pop("Ding dong !", 1, 1500, 420, (230, 160, 0), 95, 5)
        if "magie qui revient" in txt or "magie nous emporte" in txt:
            burst(scene, A, t, T(0.3), 420, 260, "sparkle", 12, 5 + int(bar), 70, 2.0); burst(scene, A, t, T(2), 1500, 520, "sparkle", 12, 6 + int(bar), 70, 2.0); burst(scene, A, t, T(4), 960, 900, "star", 12, 7 + int(bar), 60, 2.0)
            if "emporte" in txt: pop("Magie !", 1, 1560, 470, (150, 60, 240), 110, 5)
        if "firmament" in txt:
            d = ImageDraw.Draw(scene); rnd = random.Random(9)
            for i in range(28):
                x, y = rnd.uniform(0, W), rnd.uniform(0, 330); st = rnd.uniform(0, 4)
                twinkle(d, x, y, 22, min(1, max(0, (lbeat - st) * 2)) * (0.5 + 0.5 * math.sin(t * 6 + i)) * min(1, (8 - lbeat) * 2))
        if "nuit ne finisse" in txt: emo("moon", 0.5, 560, 120, 120, 7.5)
        if "Que Noël puisse" in txt:
            emo("tree", 0.5, 1700, 560, 140, 7.5)
            for q in range(3): burst(scene, A, t, T(q * 2.5 + 0.5), [420, 1500, 960][q], [300, 560, 900][q], "heart", 7, 30 + q, 55, 1.6)
        if txt.startswith("Oh, je sens"):
            pass
        if "magie dans l'air" in txt:
            rnd = random.Random(14); d = ImageDraw.Draw(scene)
            for i in range(40):
                x, y = rnd.uniform(0, W), rnd.uniform(0, H); a = (0.5 + 0.5 * math.sin(t * 5 + i)) * min(1, lbeat * 2) * min(1, (4 - lbeat) * 2)
                twinkle(d, x, y - lbeat * 20, 16, a, (255, 240, 160))
        if "bonheur qui revient" in txt:
            for q in range(2): burst(scene, A, t, T(q * 2), [420, 1500][q], [300, 560][q], "heart", 9, 40 + q, 60, 1.6)
        if "rêve d'hiver" in txt: pop("Wouah !", 6, 1560, 480, (41, 90, 200), 105, 5)
        if "laisse tomber la neige" in txt: pop("Il neige !", 1.5, 1560, 470, (41, 90, 200), 100, 5)
        if txt.startswith("Ce soir"): pop("On danse !", 0.5, 1560, 480, (255, 60, 140), 110, 6, -6)
        if "plus beau moment" in txt:
            gifts_rain(scene, A, t, T(0), BAR * 2.2, 11 + int(bar), 20)
        if txt.startswith("Hey hey"):
            pop("Hey !", 0, 560, 160, (220, 30, 50), 120, 1.6, -8); pop("Hey !", 1, 1220, 520, (0, 150, 80), 120, 1.6, 6)
            if "Christmas time" in txt: emo("tree", 1.5, 1560, 520, 150, 6); pop("Christmas time !", 2.2, 960, 80, (220, 30, 50), 90, 5, -3)
            else: pop("Merry Christmas !", 2.0, 960, 80, (220, 30, 50), 100, 6, -3)
        if txt.startswith("Oh oh oh, na na"):
            for q, c in enumerate(["monkey", "frog", "giraffe", "ele", "bear", "ping"]): burst(scene, A, t, T(q + 0.3), CENT[c][0], CENT[c][1] - 120, "notes", 4, 70 + q, 50, 1.3)
        if "rues s'illuminent" in txt: pop("Milo et Gaston !", 0.5, 700, 640, (255, 120, 0), 80, 6, -4)
        if "cœurs s'éveillent" in txt:
            for q in range(3): burst(scene, A, t, T(4 + q), CENT["monkey"][0] + 150 * q, 500, "heart", 6, 80 + q, 55, 1.5)
        if "merveilles" in txt:
            pop("Lola !", 0.5, 1560, 640, (255, 120, 0), 90, 6); burst(scene, A, t, T(1), CENT["giraffe"][0], CENT["giraffe"][1], "sparkle", 12, 90, 60, 1.8)
        if "Un peu de bonheur" in txt:
            pop("Émile !", 0.5, 640, 600, (255, 120, 0), 90, 6)
            for q in range(3): burst(scene, A, t, T(q * 2 + 0.5), CENT["ele"][0], CENT["ele"][1] - 150, "heart", 7, 95 + q, 55, 1.5)
        if "faire durer ce jour" in txt:
            pop("Barnabé et Pipo !", 0.5, 1460, 640, (255, 120, 0), 75, 6)
            burst(scene, A, t, T(1), CENT["bear"][0], CENT["bear"][1] - 150, "star", 10, 99, 55, 1.6)
        if sec == "outro" and "Merry" in txt:
            for q in range(6): burst(scene, A, t, T(q * 1.2), [300, 1600, 700, 1250, 960, 450][q], [300, 280, 200, 220, 420, 500][q], ["star", "sparkle", "gift", "heart", "star", "tree"][q], 10, 100 + q, 65, 1.6)
    # garland stays once announced (c1 line 2 onwards)
    gk = ease((bar - 6) / 1.5) if bar >= 6 else 0
    garland(scene, t, gk)
    if (L and "laisse tomber la neige" in L["text"]) or (L and "rêve d'hiver" in L["text"]): heavy_snow(scene, t, 1, A)
    if L and "neige danse" in L["text"]: heavy_snow(scene, t, 0.6, A)
    if sec in ("ref", "fin") and not in_gap(t):
        rnd = random.Random(7); d = ImageDraw.Draw(scene); t0 = 0
        cols = [(255, 40, 60), (40, 200, 80), (255, 214, 0), (255, 255, 255), (41, 121, 255), (255, 120, 0)]
        for i in range(55 if sec == "fin" else 30):
            sp = rnd.uniform(90, 200); x0 = rnd.uniform(0, W); ph = rnd.uniform(0, 30)
            yy = ((t - t0) * sp + ph * sp) % (H + 100) - 50; xx = x0 + 30 * math.sin(t * 2 + i)
            a2 = t * 4 + i; s = 9; dx, dy = s * math.cos(a2), s * .5 * math.sin(a2)
            d.polygon([(xx - dx, yy - dy), (xx + dy, yy - dx), (xx + dx, yy + dy), (xx - dy, yy + dx)], fill=cols[i % 6] + (255,))
    if in_gap(t):
        g0, g1 = [g[:2] for g in GAPS if g[0] <= t < g[1]][0]
        for q in range(int((g1 - g0) / (BAR / 2)) + 1): flow_notes(scene, A, t, g0 + q * BAR / 2, 60 + q)

def camera(t):
    bar = t2bar(t)
    keys = [(-99, 1.45, 930, 420), (0, 1.45, 930, 420), (1.6, 1.45, 930, 420), (2.6, 1.0, 960, 540),
            (20, 1.0, 960, 540), (23.5, 1.3, 930, 440), (25.6, 1.3, 930, 440), (26.1, 1.0, 960, 540),
            (46, 1.0, 960, 540), (46.4, 1.45, 500, 430), (47.6, 1.45, 500, 430), (48.4, 1.45, 1450, 470), (49.6, 1.45, 1450, 470),
            (50.4, 1.45, 560, 700), (51.6, 1.45, 560, 700), (52.4, 1.45, 1450, 750), (53.6, 1.45, 1450, 750), (54.3, 1.0, 960, 540),
            (54, 1.0, 960, 540), (57.5, 1.3, 930, 440), (59.6, 1.3, 930, 440), (60.1, 1.0, 960, 540),
            (82, 1.0, 960, 540), (84, 1.12, 960, 470), (999, 1.12, 960, 470)]
    keys.sort(key=lambda k: k[0])
    z, x, y = 1.0, 960, 540
    for a, b in zip(keys, keys[1:]):
        if a[0] <= bar < b[0]:
            u = ease((bar - a[0]) / (b[0] - a[0])); z, x, y = lerp(a[1], b[1], u), lerp(a[2], b[2], u), lerp(a[3], b[3], u); break
    if sec_at(t) in ("ref", "fin"): z *= 1 + 0.014 * max(0, 1 - (real_beat(t) % 1) * 4)
    return z, x, y

def end_card(frame, t):
    bar = t2bar(t)
    if bar < END_BAR - 0.3: return
    u = ease((bar - END_BAR + 0.3) / 0.8)
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((W / 2 - 640, 290, W / 2 + 640, 610), radius=60, fill=(170, 20, 40, 215), outline=(255, 255, 255, 255), width=6)
    d.text((W / 2, 400), "La Folie des Petits", font=font(120), anchor="mm", fill=(255, 230, 120, 255), stroke_width=10, stroke_fill=(90, 10, 20, 255))
    d.text((W / 2, 540), "C'est Noël, c'est Noël !  À bientôt !", font=font(58, "SemiBold"), anchor="mm", fill=(255, 255, 255, 255), stroke_width=5, stroke_fill=(90, 10, 20, 255))
    im.putalpha(im.getchannel("A").point(lambda v: int(v * u))); frame.alpha_composite(im)

def load_assets():
    A = {}
    base = Image.open(os.path.join(D, "img.png")).convert("RGB").resize((W, H), Image.LANCZOS)
    A["base"] = np.ascontiguousarray(np.array(base))
    A["rigs"] = build_rigs()
    ef = ImageFont.truetype("/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf", 109)
    for k, ch in dict(star="⭐", note="🎵", notes="🎶", heart="❤️", sparkle="✨", bell="🔔", gift="🎁", candy="🍬", snow="❄️",
                      moon="🌙", tree="🎄").items():
        im = Image.new("RGBA", (200, 160), (0, 0, 0, 0))
        ImageDraw.Draw(im).text((10, 10), ch, font=ef, embedded_color=True)
        A[k] = im.crop(im.getbbox())
    return A

def render_frame(A, t):
    bar = t2bar(t)
    scene = Image.fromarray(warp(A, poses(t))).convert("RGBA")
    dk = 0.0
    if bar < 2.3: dk = 1.0 if bar < 1.8 else 1 - ease((bar - 1.8) / 0.5)
    lights(scene, t, 1.0 + dk)
    if dk > 0: darkness(scene, dk * 0.85, (930, 420, 380 + 40 * math.sin(t)))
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

