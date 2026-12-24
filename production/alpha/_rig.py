HW, HH = W // 2, H // 2
GX, GY = np.meshgrid(np.arange(HW, dtype=np.float32) * 2 + 0.5, np.arange(HH, dtype=np.float32) * 2 + 0.5)

def ell(lst):
    m = np.zeros((HH, HW), np.uint8)
    for cx, cy, rx, ry in lst:
        cv2.ellipse(m, (int(cx * S / 2), int(cy * S / 2)), (int(rx * S / 2), int(ry * S / 2)), 0, 0, 360, 255, -1)
    return m

def build_rigs():
    out = {}
    for name, (ch, lst, piv) in RIGS.items():
        m = ell(lst if lst else CHARS[ch]).astype(np.float32) / 255
        for f in ZORDER[:ZORDER.index(ch)]: m *= 1 - ell(CHARS[f]).astype(np.float32) / 255
        w = cv2.GaussianBlur(m, (0, 0), 7)
        ys, xs = np.where(w > 0.003)
        bb = (ys.min(), ys.max() + 1, xs.min(), xs.max() + 1)
        out[name] = (w[bb[0]:bb[1], bb[2]:bb[3]].copy(), bb, piv[0] * S, piv[1] * S)
    return out

def warp(A, poses):
    Dx = np.zeros((HH, HW), np.float32); Dy = np.zeros((HH, HW), np.float32)
    for name, p in poses.items():
        w, (y0, y1, x0, x1), px, py = A["rigs"][name]
        dx, dy, rot, sx, sy = p.get("dx", 0), p.get("dy", 0), p.get("rot", 0), p.get("sx", 1), p.get("sy", 1)
        if abs(dx) + abs(dy) + abs(rot) + abs(sx - 1) * 100 + abs(sy - 1) * 100 < 0.05: continue
        X = GX[y0:y1, x0:x1] - px; Y = GY[y0:y1, x0:x1] - py
        a = math.radians(rot); c, s = math.cos(a), math.sin(a)
        fx = (c * sx - 1) * X + s * sy * Y + dx; fy = -s * sx * X + (c * sy - 1) * Y + dy
        Dx[y0:y1, x0:x1] += w * fx; Dy[y0:y1, x0:x1] += w * fy
    mx = cv2.resize(GX - Dx - 0.5 + 0.0, (W, H), interpolation=cv2.INTER_LINEAR)
    my = cv2.resize(GY - Dy - 0.5, (W, H), interpolation=cv2.INTER_LINEAR)
    return cv2.remap(A["base"], mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)

