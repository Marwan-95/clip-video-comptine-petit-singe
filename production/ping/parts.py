#@@LINES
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
#@@MAIN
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
        p["sx"] = -1 if lbeat < 6 else 1
        ph = (lbeat % 2) / 2; p["dx"] = 55 * (1 - 2 * ph) if lbeat < 6 else 0; p["rot"] = 3 * math.sin(2 * math.pi * lbeat)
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
        if txt.startswith("Un, deux, trois"):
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
                    bx = [380, 900, 1250, 700][i]
                    paste_c(scene, scaled(A, "fish" if i % 2 else "fish2", 110, flip=i % 2 == 0), bx + 200 * (u - .5) * (1 if i % 2 else -1),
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
