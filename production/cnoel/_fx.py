def snow(scene, t, n=70):
    rnd = random.Random(5); d = ImageDraw.Draw(scene)
    for i in range(n):
        sp = rnd.uniform(40, 110); x0 = rnd.uniform(0, W); ph = rnd.uniform(0, 50); r = rnd.uniform(2, 6)
        y = (t * sp + ph * sp) % (H + 40) - 20; x = x0 + 25 * math.sin(t * 0.8 + i)
        d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255, 210))

def sleigh(scene, A, u, y0, size=110, seed=1):
    if not (0 <= u <= 1): return
    x = lerp(W + 350, -450, u); y = y0 - 60 * math.sin(math.pi * u)
    rnd = random.Random(seed); d = ImageDraw.Draw(scene)
    for i in range(26):  # sparkle trail
        q = i / 26; tx = x + size * 2.2 + q * 520; ty = y + 25 + 60 * math.sin(math.pi * min(1, u + q * 0.25)) * 0 + rnd.uniform(-25, 25) + q * 40
        twinkle(d, tx, ty, 14 * (1 - q) + 3, (1 - q) * (0.5 + 0.5 * math.sin(i * 1.7 + u * 40)), (255, 230, 120))
    bob = lambda k: 10 * math.sin(u * 50 + k)
    paste_c(scene, scaled(A, "deer", size), x - size * 0.1, y + bob(0))
    paste_c(scene, scaled(A, "deer", size), x + size * 0.75, y + bob(1.5))
    paste_c(scene, scaled(A, "santa_e", int(size * 0.85)), x + size * 1.85, y - size * 0.25 + bob(3))
    paste_c(scene, scaled(A, "sled", int(size * 1.25), flip=True), x + size * 1.85, y + size * 0.15 + bob(3))

def gifts_rain(scene, A, t, t0, dur, seed=0, n=16):
    u = (t - t0) / dur
    if not (0 <= u < 1): return
    rnd = random.Random(seed)
    for i in range(n):
        st = rnd.uniform(0, 0.55); v = (u - st) / 0.45
        if not (0 <= v < 1): continue
        paste_c(scene, scaled(A, rnd.choice(["gift", "gift", "candy", "star"]), rnd.randint(60, 95)), rnd.uniform(80, W - 80),
                -80 + (H + 160) * v, rot=rnd.uniform(-1, 1) * 300 * v, alpha=min(1, (1 - v) * 4))

