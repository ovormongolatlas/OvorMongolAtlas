"""Re-trace the Korostovets–Kotwicz map of Mongolia from a high-resolution scan,
and trace the banner layers it adds. Phase 1: for comparison only; nothing here
is drawn on the Timeline Map.

Source: «Карта Монголіи, составленная по даннымъ бывшаго уполномоченнаго въ
Монголіи И. Я. Коростовца, при участіи В. Л. Котвича». St Petersburg:
Картографическое заведеніе А. Ильина, about 1914. 80 versts to the inch.
This copy: linen-backed, cut into panels (6 columns x 3 rows of map, plus the
pasted slip). Provenance (from the pasted slip): the library of the late
Michał Wołłosowicz in Urga (1919), the Scientific Library of the Polish Oriental
Studies Circle in Harbin (20 Oct 1932, K. Grochowski), Biblioteka St.
"Gospoda Polska" no. 5092, the Polish gymnasium in Harbin (1950).
TODO: holding institution and shelfmark (not yet known).
Scan: 27,377 x 17,219 px JPEG (korostovets-1914-hires.jpg). The scan is not
kept in the repository; pass its path as the first argument.

The earlier tracing (trace_korostovets.py) used a 2,576 px scan and the colour
fills only. It is left as it is; its JSON files are not overwritten.

Georeferencing
--------------
1. Printed graticule. The meridians (every 4 deg, 88-128 E) and parallels (every
   4 deg, 38-58 N) were found as straight segments (Hough, on the scan reduced
   4x) and then tracked along their length at full resolution (about 1,800
   points kept). They fit an equidistant conic, as on the old scan (meridians
   straight through an apex, angle linear in longitude; parallels circles about
   the apex), once each linen panel is given its own offset: the panels have
   shifted against one another by up to about 260 px (30 km) where the map was
   cut and mounted. Residual about 4 px (0.5 km) median, 13 px at the 95th
   percentile. Parameters: GRATICULE, PANEL_OFFSET below.
2. Towns. The graticule does not agree with the towns. Checked on 31 towns,
   the graticule model puts them a median 27 km (worst 53 km, Taonan) from
   their true positions: in the north and east the towns sit about 0.25 deg
   south of where the printed parallels put them, and in the far west (Kobdo,
   Hami, Barkol, Ulaangom) about 0.4 deg west of the printed meridians. As on
   Zaitsev (trace_zaitsev_1923.py), the map is fitted to the towns instead.
   Affine and quadratic fits from scan pixels to the atlas's LCC (lat_1=37,
   lat_2=47, lat_0=43, lon_0=113), leave-one-out:
       affine     median 9 km, worst 44 km (Taonan)   <- used
       quadratic  median 10 km, worst 48 km (Taonan)
   (graticule model + affine or quadratic correction: median 12 km.) Larger
   leave-one-out errors: Taonan 44, Dingyuanying 35, Chifeng 29, Baode 25,
   Chaoyang 25, Peking 21, Xuanhua 21, Dolonnor 18, Kalgan 15 km. Near Barga:
   Hailar 6, Manzhouli 10, Qiqihar 6 km. The old fit was about 10-20 km.

Tracing
-------
Lines are followed along the printed line, not by fill colour: Khalkha's pink is
close to the pink of Xinjiang and China proper, and Barga's mauve is the same
as Heilongjiang's. Each feature is a list of waypoints read off the scan by
eye; between them the path is the least-cost route through dark, unsaturated
pixels within a narrow corridor of the waypoints (blue river lines and
saturated pencil marks cost more; lines thinner than about 7 px, such as the
graticule, are filtered out). Every traced line was checked against the scan.

Legend: aimag and league lines dash-dot-dot, banner lines dash-dot; thin red
dashed lines are telegraphs. Rivers that are boundaries (the Huanghe) are
followed along their dark core (river()); the neatline closes leagues that run
on beyond the map (straight()). Banner layers, in commit order: Barga with its
banners and the disputed tract; Dariganga and the «Пастбища»; the Shilingol
banners; the outlines of Ulaanchab, Juu Uda, Josotu, Jirim, the Chahar and
the Tümed; the Ordos (its lines left open where the map leaves gaps) and
Alashan with the Ejin Torghut (no line divides them); and Khalkha's aimag and
banner lines (step khalkha, waypoints in korostovets-1914-khalkha-lines.json).
Khalkha's banner lines are dash-dot runs through dense lettering, so they are
routed along the printed dashes themselves (dashed()): small, thin, dark
components are cheap and everything else, lettering included, costs more.
Khalkha's banner lines and aimag lines are kept as open lines, labelled with the
banner names printed on either side. Where the lines close a face that holds
exactly one printed banner name, that face is also given as a banner polygon.
A face with more than one name, or a very large one, is left out: a line there is
broken on the map or was not traced.
Khalkha's outer edge and the Russian border are guided by the old tracing
(korostovets-1914-outer.json, -north.json) in a 180 px (21 km) corridor, with
hand-placed waypoints where the old line strays (the disputed tract, the
Russia/Khalkha/Barga corner, Khövsgöl).

Not printed map content (masked out, listed in the report): fold strips between
the panels (no line is traced across one as if it were data; the route crosses
them straight), and a previous owner's blue-pencil circles (Dolonnor,
Kuku-khoto, Taonan, ...), red pencil and handwritten notes.

Usage:  python3 trace_korostovets_hires.py korostovets-1914-hires.jpg
Writes korostovets-1914-hires.json (outer, north, coverage) and
korostovets-1914-banners.json beside this script, as lon/lat.
"""
import json, os, sys
import numpy as np, cv2
from pyproj import Proj
from skimage.graph import MCP_Geometric
from shapely.geometry import Polygon, LineString, Point
from shapely.ops import unary_union, polygonize, nearest_points

HERE = os.path.dirname(os.path.abspath(__file__))
P = Proj(proj='lcc', lat_1=37, lat_2=47, lat_0=43, lon_0=113, ellps='WGS84')

# ---------------------------------------------------------------- georeference
# Equidistant conic in scan pixels: angle (deg) = TA*lon + T0 about the apex,
# radius (px) = RS*lat + R0; then the panel's offset is added.
GRATICULE = dict(apex_x=5781.773, apex_y=-34562.029, TA=0.690198, T0=-59.661728, RS=-789.016425, R0=81871.79)
FOLD_X = [8270, 11985, 15735, 19480, 23175]      # vertical fold strips (centres, px)
FOLD_Y = [5964, 11814]                           # horizontal fold strips
PANEL_OFFSET = [[0, 0], [1, 131], [9, 89], [-68, 42], [29, 80], [58, 39], [40, 94], [15, 131], [-104, 215],
                [-32, 218], [-15, 36], [41, 18], [-31, -18], [-3, 168], [-94, 246], [-28, 262], [41, 261], [52, 85]]

def graticule_px(lon, lat):
    g = GRATICULE; t = np.radians(g['TA'] * lon + g['T0']); r = g['RS'] * lat + g['R0']
    x, y = g['apex_x'] + r * np.sin(t), g['apex_y'] + r * np.cos(t)
    o = PANEL_OFFSET[int(np.searchsorted(FOLD_X, x)) + 6 * int(np.searchsorted(FOLD_Y, y))]
    return x + o[0], y + o[1]

def graticule_ll(x, y):
    g = GRATICULE; o = PANEL_OFFSET[int(np.searchsorted(FOLD_X, x)) + 6 * int(np.searchsorted(FOLD_Y, y))]
    dx, dy = x - o[0] - g['apex_x'], y - o[1] - g['apex_y']
    return (np.degrees(np.arctan2(dx, dy)) - g['T0']) / g['TA'], (np.hypot(dx, dy) - g['R0']) / g['RS']

# Towns: scan px (centre of the town symbol), true lon/lat (as in the atlas's
# other scripts), and the name as printed.
TOWNS = {
    'Peking': ((23737, 12877), (116.40, 39.90), 'ПЕКИНЪ'), 'Tianjin': ((24311, 13280), (117.20, 39.13), 'Тянь-цзинь-фу'),
    'Kalgan': ((22586, 12481), (114.88, 40.82), 'Калганъ'), 'Xuanhua': ((22777, 12599), (115.05, 40.61), 'Сюань-хуа-фу'),
    'Dolonnor': ((22903, 11076), (116.48, 42.21), 'Долонъ-норъ'), 'Kweihua': ((20701, 13087), (111.66, 40.81), 'Куку-хото'),
    'Paotow': ((19746, 13540), (110.05, 40.58), 'Баоту'), 'Ningxia': ((17886, 15700), (106.27, 38.47), 'Нин-ся-фу (Иргай)'),
    'Dingyuanying': ((17233, 15578), (105.67, 38.84), 'Дын-юань-инъ'), 'Chifeng': ((24387, 10357), (118.96, 42.27), 'Чи-фынъ'),
    'Chaoyang': ((25485, 10572), (120.45, 41.57), 'Чао-янъ'), 'Chengde': ((24249, 11656), (117.93, 40.97), 'Жэ-хэ (Чен-дэ)'),
    'Qiqihar': ((25340, 5758), (123.92, 47.35), 'Цицикаръ'), 'Taonan': ((25202, 7552), (122.79, 45.33), 'Тао-нань-фу'),
    'Hailar': ((22687, 5317), (119.76, 49.21), 'Хайларъ'), 'Manzhouli': ((21529, 5493), (117.43, 49.59), 'Ст. Маньчжурія'),
    'Urga': ((16523, 8450), (106.92, 47.92), 'Урга'), 'Kyakhta': ((15846, 6633), (106.45, 50.35), 'Кяхта'),
    'Verkhneudinsk': ((16121, 5339), (107.60, 51.83), 'Верхнеудинскъ'), 'Petrovsky Zavod': ((16850, 5580), (108.84, 51.27), 'Петровскій зав.'),
    'Uliastai': ((11161, 9474), (96.84, 47.73), 'Улясутай'), 'Suzhou': ((13002, 15627), (98.51, 39.74), 'Су-чжоу'),
    'Taiyuan': ((21850, 15151), (112.55, 37.87), 'Тай-юань-фу'), 'Baode': ((20535, 14562), (111.09, 39.02), 'Бао-дэ-чжоу'),
    'Kobdo': ((8354, 9510), (91.64, 48.01), 'Кобдо'), 'Irkutsk': ((14336, 5353), (104.28, 52.29), 'Иркутскъ'),
    'Chita': ((18889, 4343), (113.50, 52.03), 'Чита'), 'Nerchinsk': ((20397, 3894), (116.52, 51.98), 'Нерчинскъ'),
    'Hami': ((9641, 13536), (93.51, 42.83), 'Хами'), 'Barkol': ((9295, 12968), (93.01, 43.60), 'Баркуль'),
    'Ulaangom': ((8452, 7968), (92.07, 49.98), 'Уланкомъ'),
}
NAMES = list(TOWNS)
SRC = np.array([TOWNS[n][0] for n in NAMES], float)
DST = np.array([P(*TOWNS[n][1]) for n in NAMES])
S0, SC = SRC.mean(0), SRC.std()

def design(s, kind='affine'):
    s = np.atleast_2d(np.asarray(s, float)); x = (s[:, 0] - S0[0]) / SC; y = (s[:, 1] - S0[1]) / SC
    return np.stack([np.ones_like(x), x, y] + ([x * x, x * y, y * y] if kind == 'quadratic' else []), 1)

def fit(src, dst, kind='affine'): return np.linalg.lstsq(design(src, kind), dst, rcond=None)[0]

def loo(kind):
    e = []
    for i in range(len(NAMES)):
        m = np.ones(len(NAMES), bool); m[i] = False
        M = fit(SRC[m], DST[m], kind); e.append(np.hypot(*(design(SRC[i], kind) @ M - DST[i])[0]) / 1000)
    return np.array(e)

M_AFF = fit(SRC, DST)
LOO = loo('affine')

def px_to_xy(x, y):
    q = design(np.c_[np.ravel(x), np.ravel(y)]) @ M_AFF; return q[:, 0], q[:, 1]

def px_to_ll(x, y): return P(*px_to_xy(x, y), inverse=True)

def xy_to_px(X, Y):
    A = M_AFF[1:].T; u = np.linalg.solve(A, np.stack([np.ravel(X) - M_AFF[0, 0], np.ravel(Y) - M_AFF[0, 1]]))
    return u[0] * SC + S0[0], u[1] * SC + S0[1]

def ll_to_px(lon, lat): return xy_to_px(*P(np.ravel(lon), np.ravel(lat)))

def local_error_km(lon, lat, k=5):
    """Inverse-distance mean of the leave-one-out errors of the k nearest towns."""
    p = np.array(P(lon, lat)); d = np.hypot(*(DST - p).T) / 1000; i = np.argsort(d)[:k]
    w = 1 / np.maximum(d[i], 20); return float((LOO[i] * w).sum() / w.sum())

# --------------------------------------------------------------------- tracing
K = None   # the scan, BGR, full resolution (one copy)

def load(path):
    global K
    K = np.load(path, mmap_mode='r') if path.endswith('.npy') else cv2.imread(path)
    if K is None: sys.exit('cannot read ' + path)

THIN = 7
RIVER = False   # True while tracing a boundary that is a river
DASH = False    # True while tracing a dashed line through dense lettering

def dashes(w, mx):
    """Mask of the printed dashes (and dots) of dash-dot lines: small dark components, long and thin.
    Letters, rivers and roads are larger connected strokes and are left out."""
    dark = ((mx < 115) & ((w[..., 0] - w[..., 2]) < 15)).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(dark, 8)
    keep = np.zeros(n, np.uint8)
    for i in range(1, n):
        x, y, ww, hh, a = st[i]
        if a < 8 or a > 320 or max(ww, hh) > 48: continue
        if a < 30: keep[i] = ww <= 9 and hh <= 9; continue
        if a <= 120 and max(ww, hh) <= 14: keep[i] = 1; continue   # the short, stubby dashes of some panels
        ys, xs = np.nonzero(lab[y:y + hh, x:x + ww] == i)
        (_, _), (rw, rh), _ = cv2.minAreaRect(np.c_[xs, ys].astype(np.float32))
        L, S = max(rw, rh), max(min(rw, rh), 1)
        keep[i] = L / S >= 2.6 and S <= 9 and L >= 12
    return keep[lab]
def cost_window(x0, y0, x1, y1):
    w = np.asarray(K[y0:y1, x0:x1]).astype(np.int16)
    b, r = w[..., 0], w[..., 2]; mx = w.max(axis=2); mn = w.min(axis=2)
    if RIVER: return 0.03 + np.clip((mx - 70) / 80.0, 0, 1) ** 2   # rivers print dark and thick: follow the darkest core
    if DASH:   # Khalkha's banner lines: follow the dashes themselves, not the lettering crowded round them
        c = np.ones(mx.shape, np.float32)
        c[mx < 115] = 0.45
        c[cv2.dilate(dashes(w, mx), np.ones((5, 5), np.uint8)) > 0] = 0.02
        c[((b - r) > 15) & (mx < 200)] += 3
        return c
    v = cv2.dilate(mx.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (THIN, THIN))).astype(np.int16)
    sat = (mx - mn) / np.maximum(mx, 1)
    c = 0.03 + (1 - np.clip((150 - v) / 70.0, 0, 1)) ** 2
    c[((b - r) > 15) & (mx < 200)] += 3          # blue: rivers, lakes
    c[(sat > 0.45) & (v > 90)] += 1              # saturated colour: bands, pencil
    return c

def resample(pts, step):
    pts = np.asarray(pts, float); s = np.r_[0, np.cumsum(np.hypot(*np.diff(pts, axis=0).T))]
    t = np.linspace(0, s[-1], max(int(s[-1] / step), 1) + 1)
    return np.c_[np.interp(t, s, pts[:, 0]), np.interp(t, s, pts[:, 1])]

def build(pieces):
    """pieces: [(points, corridor half-width px)] -> guide points and per-point widths."""
    G, Rs = [], []
    for pts, r in pieces:
        p = resample(pts, 50)
        if G: p = p[1:]
        G.extend(p.tolist()); Rs.extend([r] * len(p))
    return np.array(G), np.array(Rs, float)

def route(G, Rs, chunk=2500, ext=700, snap=40):
    """Least-cost path along guide G within its corridor, in overlapping chunks."""
    out, step, e_step, a, prev = [], chunk // 50, ext // 50, 0, None
    while True:
        b = min(a + step + e_step, len(G) - 1); last = b == len(G) - 1
        seg, rs = G[a:b + 1], Rs[a:b + 1]; M = int(rs.max())
        x0, y0 = np.maximum(np.floor(seg.min(0) - M - snap).astype(int), 0)
        x1, y1 = np.minimum(np.ceil(seg.max(0) + M + snap).astype(int), [K.shape[1], K.shape[0]])
        c = cost_window(x0, y0, x1, y1); m = np.zeros(c.shape, np.uint8)
        for k in range(len(seg) - 1):
            cv2.line(m, tuple(np.int32(seg[k] - [x0, y0])), tuple(np.int32(seg[k + 1] - [x0, y0])), 1, int(2 * max(rs[k], rs[k + 1])) + 1)
        c[m == 0] = 1e6
        def snapp(p, sn):
            px, py = int(p[0] - x0), int(p[1] - y0)
            ys, xs = np.mgrid[max(py - sn, 0):min(py + sn, c.shape[0]), max(px - sn, 0):min(px + sn, c.shape[1])]
            i = np.argmin(c[ys, xs] + 0.002 * np.hypot(xs - px, ys - py)); return (ys.ravel()[i], xs.ravel()[i])
        s0 = (int(prev[1] - y0), int(prev[0] - x0)) if prev is not None else snapp(seg[0], snap)
        e = snapp(seg[-1], snap if last else int(min(snap, Rs[b])))
        mcp = MCP_Geometric(c); mcp.find_costs([s0], [e]); path = np.array(mcp.traceback(e))
        pts = np.c_[path[:, 1] + x0, path[:, 0] + y0].astype(float)
        if not last: pts = pts[:int(np.argmin(np.hypot(*(pts - G[a + step]).T))) + 1]
        out.extend(pts.tolist() if not out else pts[1:].tolist()); prev = pts[-1]
        if last: break
        a += step
    return cv2.approxPolyDP(np.int32(out).reshape(-1, 1, 2), 3, False)[:, 0, :].astype(float)

def trace(waypoints, R=40): return route(*build([(waypoints, R)]))

def river(waypoints, R=30):
    global RIVER
    RIVER = True
    try: return trace(waypoints, R)
    finally: RIVER = False

def dashed(waypoints, R=30):
    global DASH
    DASH = True
    try: return trace(waypoints, R)
    finally: DASH = False

def straight(waypoints): return resample(waypoints, 10)   # the neatline: not routed

def sub(line, a, b, ring=False):
    """Part of a traced line between the points nearest a and b (the shorter way round a ring)."""
    L = resample(np.asarray(line, float), 10); i = int(np.argmin(np.hypot(*(L - a).T))); j = int(np.argmin(np.hypot(*(L - b).T)))
    if not ring: return L[i:j + 1] if i <= j else L[j:i + 1][::-1]
    f = L[i:j + 1] if i <= j else np.r_[L[i:], L[:j + 1]]
    r = (L[j:i + 1] if j <= i else np.r_[L[j:], L[:i + 1]])[::-1]
    return f if np.hypot(*np.diff(f, axis=0).T).sum() <= np.hypot(*np.diff(r, axis=0).T).sum() else r

def to_ll(px):
    px = np.asarray(px, float); lon, lat = px_to_ll(px[:, 0], px[:, 1])
    return [[round(float(a), 4), round(float(b), 4)] for a, b in zip(lon, lat)]

# ------------------------------------------------- outer, north and coverage
def splice(g, wp, ring):
    if ring:
        far = int(np.argmax(np.hypot(*(g[:, :2] - wp[0, :2]).T))); g = np.r_[g[far:], g[:far]]
    i = int(np.argmin(np.hypot(*(g[:, :2] - wp[0, :2]).T))); j = int(np.argmin(np.hypot(*(g[:, :2] - wp[-1, :2]).T)))
    return np.r_[g[:i], wp, g[j + 1:]] if i <= j else np.r_[g[:j], wp[::-1], g[i + 1:]]

OVERRIDES = {
    'outer': [
        # south edge of the «Спорная мѣстность» (the tract is not Khalkha's pink)
        [(21240, 7215), (21280, 7250), (21380, 7275), (21480, 7285), (21610, 7235), (21750, 7205), (21850, 7170), (21900, 7130), (21930, 7090)],
        # Russia / Khalkha / Barga corner, Tarbagan-dagu
        [(20450, 5455), (20600, 5445), (20800, 5435), (20950, 5430), (21040, 5445), (21060, 5550), (21080, 5700), (21100, 5850)],
    ],
    'north': [
        # Khövsgöl: the border runs along the top of the lake basin, not its shore
        [(12100, 6230), (12280, 6225), (12450, 6220), (12600, 6212), (12700, 6200), (12780, 6195), (12880, 6230), (13000, 6280)],
    ],
}

def guided(key, fname, ring):
    r = np.array(json.load(open(os.path.join(HERE, fname)))[key]); x, y = ll_to_px(r[:, 0], r[:, 1]); g = np.c_[x, y]
    if not ring:   # keep the longest run inside the printed map
        keep = (x > 5600) & (x < 26300) & (y > 1500) & (y < 15800); runs, cur = [], []
        for i, k in enumerate(keep):
            if k: cur.append(i)
            elif cur: runs.append(cur); cur = []
        if cur: runs.append(cur)
        g = g[max(runs, key=len)]
    g = np.c_[resample(g, 60), np.zeros(len(resample(g, 60)))]
    for wp in OVERRIDES[key]: g = splice(g, np.c_[np.array(wp, float), np.ones(len(wp))], ring)
    if ring: g = np.r_[g, g[:1]]
    pieces, start = [], 0
    for i in range(1, len(g) + 1):
        if i == len(g) or g[i, 2] != g[start, 2]:
            pieces.append((g[max(start - 1, 0):i, :2], 30 if g[start, 2] else 180)); start = i
    return route(*build(pieces))

# Inner edge of the inner neatline, read along each side (it is not straight:
# the panels have shifted).
NEATLINE = [(5352, 1095), (6000, 1100), (10000, 1141), (14000, 1153), (18000, 1187), (22000, 1211), (26000, 1240), (26270, 1242),
            (26268, 2000), (26238, 5000), (26205, 9000), (26178, 11000), (26185, 12000), (26175, 14000), (26169, 15000), (26163, 16197),
            (25500, 16198), (24000, 16195), (22000, 16171), (20000, 16150), (18000, 16098), (14000, 16074), (10000, 16037), (6000, 15986), (5205, 15980),
            (5208, 15500), (5230, 13000), (5279, 9000), (5322, 5000), (5345, 2000), (5352, 1095)]

# ----------------------------------------------------------- banner layers
# Each: name -> dict(label printed (pre-reform), kind, note, waypoints or derived)
TRACT_N = [(21240, 7210), (21310, 7110), (21380, 7015), (21500, 6990), (21670, 6978), (21770, 7030), (21840, 7070), (21930, 7085)]
TRACT_S = [(21930, 7090), (21900, 7130), (21850, 7170), (21750, 7205), (21610, 7235), (21480, 7285), (21380, 7275), (21280, 7250), (21240, 7215)]
BARGA_EAST = [(23384, 7176), (23372, 6960), (23444, 6720), (23516, 6480), (23540, 6240), (23516, 6000), (23540, 5640), (23660, 5400), (23800, 5180),
              (23900, 5040), (23900, 4970), (23820, 4920), (23700, 4830), (23444, 4800), (23248, 4760), (23032, 4592), (23008, 4280), (23056, 4040),
              (23104, 3776), (23056, 3632), (22888, 3488), (22792, 3200), (22600, 3104), (22444, 2984), (22456, 2744), (22504, 2552), (22372, 2456),
              (22384, 2360), (22504, 2120), (22516, 1976), (22720, 1700)]
KC_CORNER = (21060, 5450)   # Russia / Khalkha / Barga

# Fold strips (linen showing between panels), measured on the scan: vertical
# strips as x-ranges for each panel row, horizontal strips as y-ranges for each
# panel column. They are not map content; lines are cut where they cross one.
FOLDS_V = {0: [(8312, 8376), (12030, 12090), (15748, 15824), (19484, 19552), (23232, 23288)],
           1: [(8248, 8312), (11972, 12036), (15708, 15772), (19424, 19500), (23176, 23244)],
           2: [(8172, 8244), (11880, 11992), (15648, 15720), (19372, 19464), (23080, 23184)]}
FOLDS_H = {0: [(5916, 5972), (11548, 11616)], 1: [(5988, 6024), (11612, 11688)], 2: [(6012, 6060), (11660, 11732)],
           3: [(6056, 6108), (11720, 11784)], 4: [(6092, 6168), (11784, 11868)], 5: [(6128, 6204), (11836, 11920)]}

def in_fold(x, y, pad=12):
    col = int(np.searchsorted(FOLD_X, x)); row = int(np.searchsorted(FOLD_Y, y))
    return any(a - pad <= x <= b + pad for a, b in FOLDS_V[row]) or any(a - pad <= y <= b + pad for a, b in FOLDS_H[col])

def cut_folds(line):
    """Split a traced line into runs, dropping the parts that lie on a fold strip."""
    L = resample(line, 8); runs, cur = [], []
    for p in L:
        if in_fold(*p):
            if len(cur) > 2: runs.append(np.array(cur))
            cur = []
        else: cur.append(p)
    if len(cur) > 2: runs.append(np.array(cur))
    return [cv2.approxPolyDP(np.int32(r).reshape(-1, 1, 2), 3, False)[:, 0, :].astype(float) for r in runs]

def lines(waypoints, R=35):
    return ('multiline', cut_folds(trace(waypoints, R)))

def feature(label, kind, note, geom, romanized=''):
    return dict(label=label, romanized=romanized, kind=kind, note=note, geometry=geom)

def barga(H):
    out = {}
    east = trace(BARGA_EAST, 60); tn = trace(TRACT_N, 25); ts = trace(TRACT_S, 25)
    T1, T2 = east[-1], east[0]
    ring = np.r_[sub(H['north'], T1, KC_CORNER), sub(H['outer'], KC_CORNER, tn[0], True), tn, sub(H['outer'], tn[-1], T2, True), east]
    out['barga'] = feature('Б А Р Г А', 'region', 'Barga, outer boundary: the Argun (Russian border) on the north-west, '
                           'Khalkha on the south-west and south, the north edge of the disputed tract, and on the east the grey-banded '
                           'dash-dot line against Heilongjiang (and, at its southern tip, the Jirim banners).', ('polygon', ring))
    out['spornaya'] = feature('Спорная мѣстность между Баргой и Халхой', 'disputed', 'Disputed tract between Barga and Khalkha, '
                              'Kerulen-Buir Nur. North edge: Barga\'s boundary; south edge: Khalkha\'s pink. Ур. Эрдени-тологой is '
                              'printed just south of its south edge, on the Khalkha side.', ('polygon', np.r_[tn, ts]))
    # Banner lines inside Barga (dash-dot), as open runs; labels are the banner
    # names printed on either side.
    B = [
        ('barga-orocheny-kuvot-tsagan', 'Орочены | Кувотъ-Цаганъ',
         [(22166, 3334), (22376, 3496), (22496, 3532), (22640, 3610), (22724, 3682), (22784, 3802), (22832, 3898), (22856, 3970),
          (22880, 4066), (22900, 4300), (22935, 4480), (22955, 4590), (22965, 4700), (22970, 4810), (23010, 4900), (23080, 4965),
          (23130, 4990), (23180, 4995), (23340, 5020), (23500, 5040), (23600, 5050), (23700, 5070), (23730, 5110)],
         'From the Argun to the Heilongjiang line near Ст. Мянь-духэ; Орочены to the north-east.'),
        ('barga-orocheny-west', 'Ольтъ-хошунъ, Гуль-цаганъ | Орочены',
         [(23730, 5130), (23700, 5200), (23660, 5230), (23575, 5250), (23487, 5312), (23400, 5412), (23362, 5550), (23325, 5675),
          (23300, 5800), (23287, 5950), (23275, 6050)], 'West edge of the Орочены strip, north of the fold at about 6,100 px.'),
        ('barga-kuvot-hukhu-orocheny', 'Кувотъ-Хуху | Орочены',
         [(23175, 6400), (23100, 6575), (23000, 6687), (22925, 6775)],
         'South of the fold; probably the continuation of the line above, but the two are not joined here.'),
        ('barga-gul-shara-olt', 'Гуль-шара | Ольтъ-хошунъ',
         [(22781, 5575), (22825, 5700), (22825, 5800), (22812, 5900), (22800, 6000), (22787, 6075)], 'North of the fold.'),
        ('barga-gul-ulan-kuvot-hukhu', 'Гуль-Уланъ | Кувотъ-Хуху',
         [(22787, 6260), (22787, 6325), (22737, 6575), (22675, 6775)], 'South of the fold, to Khalkha\'s edge.'),
        ('barga-gul-tsagan-gul-ulan', 'Гуль-цаганъ | Гуль-Уланъ',
         [(22469, 6225), (22475, 6425), (22462, 6600), (22412, 6687)], 'South of the fold, to Khalkha\'s edge.', 18),
        ('barga-kuvot-ulan-north', 'Кувотъ-Уланъ | Кувотъ-шара, Гуль-цаганъ',
         [(21112, 6494), (21300, 6525), (21525, 6506), (21700, 6481), (21937, 6450)],
         'Past Оз. Туръ, from Khalkha\'s edge to the Орчунь (Orshuun) river; no line is printed between Кувотъ-Уланъ and Кувотъ-Хуху.'),
        ('barga-lubin-fu', 'Лу-бинь-фу | Кувотъ-Цаганъ',
         [(21075, 5500), (21375, 5612), (21587, 5756)], 'From the Russia/Khalkha corner to Оз. Хулунъ (Далай-норъ); Лу-бинь-фу is the Chinese district at Manzhouli.'),
        ('barga-hulun-tanjur', 'Кувотъ-Цаганъ | Гуль-шара (?)',
         [(21812, 5850), (22000, 5887), (22225, 5912)], 'East of Оз. Хулунъ towards Танджуръ; which banners it divides is not clear from the labels.'),
    ]
    for key, label, wp, note, *r in B:
        out[key] = feature(label, 'banner-line', note, lines(wp, *r))
    return out

PAST_E = [(21390, 8870), (21420, 8880), (21510, 8966), (21614, 9070), (21692, 9135), (21744, 9200), (21796, 9330),
          (21848, 9460), (21900, 9564), (21935, 9660), (21915, 9708)]
PAST_B = [(21915, 9712), (21800, 9790), (21700, 9850), (21600, 9900), (21500, 9965), (21440, 10007)]
PAST_L = [(21440, 10007), (21384, 9930), (21300, 9846), (21160, 9706), (21020, 9566), (20910, 9470), (20805, 9398)]

def dariganga(H):
    out = {}
    N = trace([(19980, 8420), (20100, 8510), (20200, 8480), (20300, 8500), (20430, 8550), (20600, 8580), (20750, 8570), (20900, 8580),
               (21050, 8620), (21200, 8645), (21250, 8720), (21300, 8800), (21390, 8870)], 30)
    S = trace([(20400, 9768), (20350, 9760), (20250, 9720), (20150, 9690), (20080, 9660), (20030, 9600), (19970, 9530),
               (19900, 9480), (19800, 9450), (19730, 9455)], 30)
    W = trace([(19730, 9445), (19760, 9360), (19780, 9280), (19790, 9200), (19800, 9100), (19850, 9020), (19900, 9010), (19910, 8970),
               (19930, 8950), (20000, 8960), (20050, 8980), (20100, 8990), (20100, 8900), (20090, 8850), (20070, 8790), (20000, 8740),
               (19950, 8680), (19970, 8560), (19980, 8420)], 25)
    F = sub(H['outer'], N[-1], S[0], True)
    out['dariganga'] = feature('Дариганга', 'region', 'Dariganga as the map outlines it: dash-dot on the north and west, the '
                               'Khalkha frontier on the south-east, and on the south the pink-banded line that runs west from the '
                               'frontier past Ур. Хара-тологой. Coloured as Khalkha.', ('polygon', np.r_[N, F, S, W]))
    E = trace(PAST_E, 25)
    B = trace(PAST_B, 25)
    L = trace(PAST_L, 25)
    F2 = sub(H['outer'], L[-1], E[0], True)
    out['dariganga-pastbishcha'] = feature('Пастбища', 'pastures', 'The «Пастбища» (pastures) south of Dariganga, across the frontier '
                                           'in Inner Mongolian colour: Dariganga\'s east edge continues across the frontier as their '
                                           'north-east side; on the south-west, the line to the Sünid banners; on the south-east, the line '
                                           'past Став. Бандида-гэгэнъ. Their Shilingol neighbours are traced with Shilingol.',
                                           ('polygon', np.r_[E, B, L, F2]))
    return out

SH_Q = (23373, 7217)        # Khalkha / Barga / Jirim / Shilingol corner, by Г. Солоци
SH_SW = (19905, 10880)      # Khalkha / Shilingol / Ulaanchab corner
SH_EAST = [SH_Q, (23399, 7347), (23451, 7451), (23503, 7542), (23581, 7646), (23659, 7737), (23711, 7828), (23763, 7932),
           (23802, 8010), (23841, 8095), (23750, 8166), (23646, 8231), (23555, 8296), (23500, 8326), (23360, 8480), (23290, 8560),
           (23262, 8690), (23168, 8780), (23145, 8860), (23135, 9050), (23125, 9176), (23098, 9284), (23053, 9401), (23026, 9455),
           (22990, 9554), (22954, 9626), (22918, 9698), (22882, 9860), (22873, 9932), (22856, 10092), (22840, 10300), (22824, 10460),
           (22808, 10700), (22800, 10812)]
SH_SOUTH = [(22800, 10812), (22640, 10844), (22480, 10908), (22368, 10996), (22320, 11076), (22272, 11156), (22192, 11236),
            (22080, 11276), (21920, 11284), (21840, 11348), (21760, 11388), (21600, 11404), (21472, 11412), (21440, 11396),
            (21280, 11284), (21120, 11188), (20960, 11092), (20891, 11066), (20735, 11014), (20605, 10949), (20410, 10897),
            (20215, 10884), (20020, 10865), SH_SW]

def shilingol(H):
    out = {}; O = H['outer']
    E = trace(SH_EAST, 35); S = trace(SH_SOUTH, 35)
    out['shilingol'] = feature('Силингольскій сеймъ', 'league', 'Shilingol league as outlined: the Khalkha frontier on the '
                               'north-west (Dariganga\'s «Пастбища» included), on the east the heavy dash-dot-dot league line '
                               'against Jirim (from Г. Солоци) and Juu Uda, on the south the dash-dot-dot line against the Ulaanchab '
                               'and Chahar side and, east of about 113.6° E, the pink-banded Chahar line.',
                               ('polygon', np.r_[E, S, sub(O, S[-1], E[0], True)]))
    PE, PB, PL = trace(PAST_E, 25), trace(PAST_B, 25), trace(PAST_L, 25)
    A = trace([(22592, 8060), (22752, 8316), (22864, 8412), (22992, 8476), (23152, 8524), (23290, 8545)], 35)
    B = trace([(22104, 8364), (22192, 8572), (22320, 8764), (22480, 8892), (22672, 9020), (22800, 9100), (22928, 9212),
               (23008, 9308), (23053, 9401)], 35)
    C = trace([(21640, 8667), (21705, 8784), (21770, 8875), (21835, 8953), (21913, 9044), (21991, 9122), (22069, 9200), (22160, 9239),
               (22290, 9271), (22420, 9304), (22550, 9369), (22630, 9446), (22684, 9518), (22747, 9608), (22810, 9680), (22864, 9752),
               (22891, 9788)], 35)
    SU = trace([(20505, 9690), (20596, 9804), (20692, 9900), (20804, 9996), (20916, 10092), (21028, 10172), (21124, 10228),
                (21204, 10268), (21300, 10332), (21380, 10412), (21444, 10524), (21468, 10652), (21484, 10812), (21560, 10920),
                (21696, 11092), (21792, 11172), (21904, 11284)], 35)
    SA = trace([(21440, 10007), (21524, 10108), (21620, 10188), (21668, 10252), (21716, 10364), (21780, 10460), (21876, 10508),
                (21956, 10572), (22020, 10636), (22096, 10748), (22208, 10876), (22352, 11004)], 35)
    AA = trace([(21780, 9815), (21860, 9900), (21940, 10028), (22020, 10124), (22080, 10204), (22208, 10348), (22320, 10492),
                (22432, 10620), (22528, 10716), (22592, 10790)], 35)
    AN = trace([(21950, 9655), (22040, 9710), (22120, 9750), (22180, 9770), (22290, 9830), (22400, 9880), (22480, 9932),
                (22544, 10028), (22640, 10140), (22720, 10220), (22800, 10300)], 30)
    out['dzun-ujumchin'] = feature('Цзунъ Уцзумучинъ', 'banner', 'East Üjümchin: the Khalkha frontier on the north, the league '
                                   'line on the east, and the dash-dot line to West Üjümchin on the south-west.',
                                   ('polygon', np.r_[sub(O, A[0], E[0], True), sub(E, E[0], A[-1]), A[::-1]]))
    out['barun-ujumchin'] = feature('Барунъ-Уцзумучинъ', 'banner', 'West Üjümchin: between the Khalkha frontier, East Üjümchin, '
                                    'the league line and the Khuuchid banners on the south-west.',
                                    ('polygon', np.r_[sub(O, B[0], A[0], True), A, sub(E, A[-1], B[-1]), B[::-1]]))
    out['abaganar'] = feature('Абаганаръ', 'banner', 'Abaganar (printed once, without Цзунъ/Барунъ): east of the «Пастбища», '
                              'north-east of the line through Став. Бандида-гэгэнъ, and south-west of the line to the Khuuchid banners. '
                              'No line divides it into the two Abaganar banners.',
                              ('polygon', np.r_[sub(O, C[0], PE[0], True), PE, sub(AN, PE[-1], AN[-1]), sub(E, AN[-1], C[-1]), C[::-1]]))
    out['dzun-abaga'] = feature('Цзунъ Абага', 'banner', 'East Abaga: south of the Бандида-гэгэнъ line, between West Abaga, the '
                                'league line and the Chahar line.',
                                ('polygon', np.r_[sub(PB, PB[0], AA[0]), AA, sub(S, AA[-1], S[0]), sub(E, E[-1], AN[-1]), AN[::-1]]))
    out['barun-abaga'] = feature('Барунъ Абага', 'banner', 'West Abaga: between the «Пастбища», East Abaga, the Chahar line and East Sünid.',
                                 ('polygon', np.r_[sub(PB, AA[0], PB[-1]), SA, sub(S, SA[-1], AA[-1]), AA[::-1]]))
    out['dzun-sunid'] = feature('Цзунъ Сунитъ', 'banner', 'East Sünid: between the frontier, the «Пастбища», West Abaga, the '
                                'league line on the south and West Sünid.',
                                ('polygon', np.r_[sub(O, SU[0], PL[-1], True), PL[::-1], SA, sub(S, SA[-1], SU[-1]), SU[::-1]]))
    out['barun-sunid'] = feature('Барунъ-Сунитъ', 'banner', 'West Sünid: the frontier on the north-west, East Sünid, and the '
                                 'league line on the south.', ('polygon', np.r_[sub(O, S[-1], SU[0], True), SU, sub(S, SU[-1], S[-1])]))
    out['shilingol-khuuchid'] = feature('Барунъ Хучитъ | Цзунъ Хучитъ', 'banner-line', 'Between the two Khuuchid banners, from '
                                        'the frontier south-east to the lake on the upper р. Джиримъ; it is not continued beyond '
                                        'the lake, so the Khuuchid banners (between West Üjümchin and Abaganar) are not closed.',
                                        lines([(21828, 8480), (21887, 8602), (21978, 8771), (22069, 8888), (22160, 8992), (22225, 9070)]))
    return out

# Step 4. League lines are dash-dot-dot («Гран. округовъ (аймаковъ)» in the
# legend); several carry a pink colour band (Chahar's and Tümed's edges, the
# edge of the area coloured as China round Dolonnor, Weichang and Jehol).
UL_ALASHAN = [(16404, 13060), (16460, 13172), (16524, 13268), (16588, 13396), (16700, 13575), (16850, 13900), (17025, 14175),
              (17150, 14375), (17275, 14550), (17400, 14725), (17500, 14850), (17575, 14950), (17600, 15030)]
UL_CHINA = [(17600, 15030), (17800, 14980), (18000, 14912), (18025, 14925)]
HUANGHE_N = [(18025, 14925), (18005, 14802), (17940, 14672), (17893, 14568), (17901, 14464), (17953, 14386), (18005, 14295),
             (18044, 14217), (18070, 14126), (18096, 14022), (18200, 13875), (18350, 13800),
             (18400, 13700), (18525, 13690), (18650, 13675), (18775, 13690), (18950, 13750), (19325, 13675), (19575, 13662),
             (19700, 13600), (19825, 13550), (20000, 13475), (20150, 13475), (20200, 13500)]
TUMED_W = [(20200, 13500), (20100, 13350), (20062, 13175), (20100, 13025), (20250, 12900), (20450, 12825), (20600, 12900),
           (20675, 12800), (20750, 12675), (20800, 12550), (20875, 12400)]
CHAHAR_W = [(20875, 12400), (20950, 12225), (21025, 12100), (21100, 12000), (21200, 11925), (21400, 11725), (21350, 11625),
            (21325, 11525), (21400, 11425), (21440, 11405)]
CHAHAR_TUMED = [(20875, 12400), (20900, 12400), (21100, 12520), (21220, 12640), (21360, 12760), (21500, 12860), (21620, 12960),
                (21700, 13040), (21720, 13070)]
TUMED_CHINA = [(21720, 13070), (21600, 13060), (21580, 13120), (21520, 13200), (21420, 13340), (21280, 13320), (21180, 13320),
               (21080, 13420), (20980, 13480), (20860, 13560), (20825, 13600), (20700, 13700), (20625, 13750)]
HUANGHE_T = [(20625, 13750), (20550, 13675), (20400, 13575), (20200, 13500)]
CHAHAR_CHINA = [(21720, 13070), (21820, 13080), (21860, 12980), (22000, 12960), (22140, 12900), (22140, 12760), (22160, 12600),
                (22260, 12500), (22380, 12430), (22595, 12475), (22725, 12410), (22835, 12315), (22800, 12185), (22815, 12095),
                (22835, 11940), (22825, 11790), (22835, 11700), (22850, 11525), (22815, 11350), (22760, 11150), (22770, 10930),
                (22800, 10812)]
JU_SOUTH = [(22800, 10812), (22960, 10780), (23120, 10732), (23300, 10678), (23520, 10678), (23894, 10689)]
JU_JOSOTU = [(23894, 10689), (24070, 10634), (24290, 10568), (24510, 10480), (24730, 10436), (24950, 10348), (25170, 10238),
             (25352, 10052), (25520, 10004), (25650, 9770), (25770, 9650), (25830, 9602), (25890, 9566), (26010, 9578),
             (26130, 9530), (26190, 9500)]
JIRIM_S = [(23841, 8095), (24004, 8236), (24180, 8346), (24356, 8434), (24532, 8544), (24708, 8654), (24840, 8720), (24928, 8786),
           (25018, 8840), (25042, 8856), (25330, 8892), (25642, 8928), (25930, 8976), (26170, 9024)]
JIRIM_N = [(23430, 6790), (23520, 6720), (23700, 6620), (23850, 6570), (24150, 6540), (24300, 6435), (24450, 6390), (24750, 6330),
           (25050, 6270), (25350, 6240), (25530, 6150), (25590, 5960), (25650, 5790), (25800, 5730), (26100, 5700), (26225, 5690)]
JOSOTU_E = [(26192, 9956), (26048, 10100), (25880, 10268), (25760, 10412), (25664, 10532), (25592, 10700), (25496, 10892),
            (25424, 11084), (25400, 11160), (25384, 11288), (25352, 11400), (25320, 11464)]
JOSOTU_S = [(25320, 11464), (25192, 11432), (25096, 11448), (24968, 11480), (24904, 11448), (24840, 11448), (24728, 11472),
            (24680, 11432), (24600, 11384), (24504, 11304), (24440, 11192), (24360, 11064), (24290, 11008), (24180, 10942),
            (24070, 10854), (23960, 10744), (23894, 10689)]

def leagues(H):
    out = {}; O = H['outer']
    SHE = trace(SH_EAST, 35); SHS = trace(SH_SOUTH, 35)
    al, uc, hn = trace(UL_ALASHAN, 35), trace(UL_CHINA, 35), river(HUANGHE_N, 40)
    tw, cw, ct = trace(TUMED_W, 35), trace(CHAHAR_W, 35), trace(CHAHAR_TUMED, 35)
    tc, ht, cc = trace(TUMED_CHINA, 35), river(HUANGHE_T), trace(CHAHAR_CHINA, 35)
    out['ulaanchab'] = feature('Уланъ-цабскій сеймъ', 'league', 'Ulaanchab league: the Khalkha frontier on the north, the '
                               'yellow-banded dash-dot line against Alashan on the west, the edge of the Chinese (Ningxia) colour and '
                               'the Huanghe on the south (the Ordos beyond), the pink-banded lines of Tümed and Chahar on the east, '
                               'and Shilingol on the north-east.',
                               ('polygon', np.r_[sub(O, SH_SW, al[0], True), al, uc, hn, tw, cw, sub(SHS, CHAHAR_W[-1], SH_SW)]))
    out['tumed'] = feature('Т У М Е Т Ы', 'region', 'The Tümed of Kuku-khoto (Гуй-хуа-чэнъ), not a league: the pink-banded '
                           'dash-dot-dot line on the west and north, the dash-dot line to the Chahar on the north-east, the Great '
                           'Wall (the edge of China) on the south-east and the Huanghe on the south-west.',
                           ('polygon', np.r_[tw[::-1], ht[::-1], tc[::-1], ct[::-1]]))
    out['chahar'] = feature('Ч а х а р ы', 'region', 'The Chahar, not a league: Ulaanchab and Tümed on the west, Shilingol on the '
                            'north, and on the east and south the pink-banded edge of the area coloured as China (Dolonnor, '
                            'Kalgan, the Great Wall).', ('polygon', np.r_[cw, sub(SHS, CHAHAR_W[-1], SHS[0]), cc[::-1], ct[::-1]]))
    js, jj, jsn, jn = trace(JU_SOUTH, 35), trace(JU_JOSOTU, 35), trace(JIRIM_S, 35), trace(JIRIM_N, 40)
    je, jos = trace(JOSOTU_E, 35), trace(JOSOTU_S, 35)
    out['juu-uda'] = feature('Чжоудаскій сеймъ', 'league', 'Juu Uda league: Shilingol on the west, the heavy dash-dot-dot line '
                             'against Jirim on the north, the neatline on the east (the league runs on beyond it), Josotu on the '
                             'south-east and the pink-banded edge of Weichang (Вай-чанъ, coloured as China) on the south-west. The '
                             'pink-banded line that runs through it along the Шара-мурэнъ is not a league line.',
                             ('polygon', np.r_[sub(SHE, jsn[0], SHE[-1]), js, jj, straight([jj[-1], jsn[-1]]), jsn[::-1]]))
    out['josotu'] = feature('Чжосотускій сеймъ', 'league', 'Josotu league: Juu Uda on the north, the neatline on the east, the '
                            'pink-banded edge of Fengtian (Цзинь-чжоу) on the south-east, and the edge of China and Weichang on '
                            'the south and west.', ('polygon', np.r_[jj, straight([jj[-1], je[0]]), je, jos]))
    be = trace(BARGA_EAST, 60)
    out['jirim'] = feature('Жеримскій сеймъ', 'league', 'Jirim league (label partly under the owner\'s blue pencil), as far as the neatline (it runs on beyond it): Shilingol on '
                           'the south-west (from Г. Солоци), Barga\'s south tip and the grey-banded Heilongjiang line on the north, '
                           'and Juu Uda on the south.',
                           ('polygon', np.r_[sub(be, be[0], jn[0]), jn, straight([jn[-1], jsn[-1]]), jsn[::-1], sub(SHE, jsn[0], SHE[0])]))
    return out

# Step 5. Alashan and the Ejin Torghut are one tract on this map: no line is
# printed between «Ала-шань» and «Торгуты», so they are not split here.
AT_WEST = [(10780, 13640), (10760, 13700), (10730, 13860), (10720, 14020), (10710, 14180), (10700, 14280), (10720, 14380),
           (10780, 14480), (10880, 14560), (11000, 14600), (11140, 14634), (11480, 14736), (11820, 14838), (12160, 15008),
           (12432, 15144), (12602, 15280), (12738, 15484), (12772, 15570), (12908, 15484), (13180, 15484), (13300, 15526),
           (13540, 15502), (13652, 15566), (13780, 15622), (13940, 15670), (14052, 15694), (14100, 15734), (14260, 15830),
           (14420, 15926), (14516, 15990), (14564, 16030)]
AT_EAST = [(17600, 15030), (17600, 15110), (17704, 15206), (17720, 15270), (17688, 15398), (17640, 15478), (17592, 15590),
           (17544, 15686), (17528, 15798), (17560, 15894), (17528, 15942), (17496, 16006), (17504, 16060)]
ORDOS_W = [(18025, 14925), (18048, 15024), (18112, 15080), (18120, 15240), (18080, 15368), (18048, 15432), (18032, 15528),
           (18000, 15624), (17952, 15720), (17980, 15784)]
ORDOS_S = [(17980, 15784), (18080, 15752), (18240, 15744), (18352, 15784), (18448, 15880), (18560, 15960), (18690, 16050)]
ORDOS_E = [(19570, 16060), (19630, 15720), (19750, 15480), (19900, 15240), (20020, 15060), (20080, 14850), (20200, 14640),
           (20350, 14460), (20440, 14280), (20515, 14205)]
HUANGHE_E = [(20515, 14205), (20560, 14150), (20610, 14070), (20620, 13950), (20625, 13850), (20625, 13750)]

def ordos_alashan(H):
    out = {}; O = H['outer']
    al, ae, aw = trace(UL_ALASHAN, 35), trace(AT_EAST, 35), trace(AT_WEST, 35)
    out['alashan-torguty'] = feature('Ала-шань | Торгуты', 'region', 'Alashan and, in its north-west round the Эцзинъ-голъ and '
                                     'Оз. Гашунъ-норъ / Соха-норъ, the Ejin Torghut (Ст. Торгоутскаго бэйле). No line is printed '
                                     'between them, so they are one polygon here. Khalkha on the north; Ulaanchab (yellow-banded '
                                     'dash-dot) on the east; the edge of China (Ningxia, Gansu, the Great Wall) on the south-east, '
                                     'south and west; the bottom neatline closes it between about 102° and 106° E, where Alashan runs '
                                     'on beyond the map.',
                                     ('polygon', np.r_[sub(O, aw[0], al[0], True), al, ae, straight([ae[-1], aw[-1]]), aw[::-1]]))
    hn, ow, os_, oe, he = river(HUANGHE_N, 40), river(ORDOS_W, 40), trace(ORDOS_S, 35), trace(ORDOS_E, 35), river(HUANGHE_E, 40)
    ht = river(HUANGHE_T)
    out['ordos'] = feature('Ордосъ (Iехе-цзускій сеймъ)', 'league', 'Ordos (Ikh Juu league): the Huanghe on the west, north and '
                           'north-east, and the edge of China (the Great Wall) on the south and east; the bottom neatline closes it '
                           'between about 107° and 108° E, where it runs on beyond the map.',
                           ('polygon', np.r_[ow[::-1], hn, ht[::-1], he[::-1], oe[::-1], straight([oe[0], os_[-1]]), os_[::-1]]))
    L = [
        ('ordos-line-north', [(17985, 14580), (18200, 14530), (18400, 14490), (18620, 14455), (18850, 14430), (19050, 14425),
                              (19240, 14430), (19420, 14430), (19600, 14430), (19900, 14415), (20200, 14430), (20350, 14450)],
         'West to east across the Ordos, from the Huanghe to the edge of China, south of Ставка кн. Хан-гинна, Став. кн. Вана and '
         'Эджен-хоро; the banners on either side are not named along it.'),
        ('ordos-line-ne', [(20020, 13920), (20030, 14100), (20040, 14250), (20050, 14400)],
         'Short north-south run west of Став. кн. Вана, from the Huanghe towards the west-east line.'),
        ('ordos-line-ushin', [(19240, 14435), (19350, 14540), (19450, 14640), (19600, 14760), (19750, 14810), (19900, 14850),
                              (20080, 14925)], 'From the west-east line south-east past Став. кн. Ушинъ to the edge of China.'),
        ('ordos-line-otok', [(18940, 14460), (18880, 14620), (18820, 14790), (18850, 15060), (18790, 15300), (18820, 15600),
                             (18940, 15840), (19150, 15990), (19360, 16050)],
         'From the west-east line south through the middle of the Ordos, east of Ставка кн. Отокъ, to the bottom of the map.'),
    ]
    for key, wp, note in L:
        out[key] = feature('', 'banner-line', note + ' Ordos banner lines are drawn with gaps; they are kept as open runs and '
                           'no banner is closed.', lines(wp))
    return out

def khalkha(H):
    """Khalkha: aimag lines (dash-dot-dot, pink-banded) and banner lines (dash-dot), as open lines labelled with the
    banner names printed on either side, and the banners that the traced lines close, as polygons."""
    D = json.load(open(os.path.join(HERE, 'korostovets-1914-khalkha-lines.json')))
    routed = {}
    for k, e in D['edges'].items():
        wp, R = e['waypoints'], e['R']
        routed[k] = river(wp, R) if e['kind'] in ('ar', 'br') else dashed(wp, R)
    dg = np.asarray(dariganga(H)['dariganga']['geometry'][1], float)
    L = {k: LineString(v) for k, v in routed.items() if len(v) > 1}
    base = {'outer': LineString(np.r_[H['outer'], H['outer'][:1]]), 'north': LineString(H['north']), 'dariganga': LineString(np.r_[dg, dg[:1]])}
    every = dict(L, **base)
    def snapped(k, g):   # a run that stops short of the line it meets (within 45 px) is carried on to it
        c = list(g.coords)
        for end in (0, -1):
            p = Point(c[end]); near = min(((g2.distance(p), g2) for k2, g2 in every.items() if k2 != k), key=lambda a: a[0])
            if 0.5 < near[0] < 45:
                q = nearest_points(near[1], p)[0].coords[0]
                c = [q] + c if end == 0 else c + [q]
        return LineString(c)
    S = {k: snapped(k, g) for k, g in L.items()}
    outer, dgp = Polygon(H['outer']), Polygon(dg)
    faces = [f for f in polygonize(unary_union(list(S.values()) + list(base.values())))
             if f.area > 2e4 and outer.buffer(5).contains(f.representative_point()) and not dgp.contains(f.representative_point())]
    names = [(n['label'], Point(n['at']), n['uncertain']) for n in D['names']]
    inside = [[n for n in names if f.contains(n[1])] for f in faces]
    out = {}
    for f, ns in zip(faces, inside):
        if len(ns) != 1 or f.area > 3e6: continue
        label, _, unc = ns[0]
        out['khalkha-banner-' + str(len(out) + 1)] = feature(label, 'banner', 'Khalkha banner closed by the traced banner and aimag lines'
            + (' (name read with some doubt).' if unc else '.'), ('polygon', np.array(f.exterior.coords)[:-1]))
    def side(p):
        for f, ns in zip(faces, inside):
            if f.contains(p): return ns[0][0] if len(ns) == 1 else ('/'.join(n[0] for n in ns) if ns else '')
        return 'beyond Khalkha' if not outer.contains(p) else ''
    for k, g in S.items():
        kind = D['edges'][k]['kind']
        m = g.interpolate(0.5, normalized=True); a = g.interpolate(max(g.project(m) - 15, 0)); b = g.interpolate(min(g.project(m) + 15, g.length))
        d = np.array([b.y - a.y, a.x - b.x]); d = d / max(np.hypot(*d), 1e-6) * 30
        l, r = side(Point(m.x + d[0], m.y + d[1])), side(Point(m.x - d[0], m.y - d[1]))
        label = ' | '.join(x or '?' for x in (l, r))
        aim = kind in ('a', 'ar')
        note = ('Aimag line, dash-dot-dot with a pink band' if aim else 'Banner line, dash-dot') + (', along a river' if kind in ('ar', 'br') else '') \
            + '. Label: the names printed on either side (? = no single name read there).'
        out['khalkha-' + k] = feature(label, 'aimag-line' if aim else 'banner-line', note, ('multiline', cut_folds(np.asarray(g.coords))))
    return out

STEPS = {'barga': barga, 'dariganga': dariganga, 'shilingol': shilingol, 'leagues': leagues, 'ordos_alashan': ordos_alashan, 'khalkha': khalkha}

def main():
    load(sys.argv[1])
    print('affine LOO median %.1f km, worst %.1f km (%s)' % (np.median(LOO), LOO.max(), NAMES[int(LOO.argmax())]))
    q = loo('quadratic'); print('quadratic LOO median %.1f km, worst %.1f km' % (np.median(q), q.max()))
    H = {'outer': guided('outer', 'korostovets-1914-outer.json', True),
         'north': guided('north', 'korostovets-1914-north.json', False)}
    json.dump({'outer': to_ll(H['outer']), 'north': to_ll(H['north']), 'coverage': to_ll(resample(NEATLINE, 200))},
              open(os.path.join(HERE, 'korostovets-1914-hires.json'), 'w'), separators=(',', ':'), ensure_ascii=False)
    feats = {}
    for name, f in STEPS.items(): feats.update(f(H))
    out = {}
    for k, v in feats.items():
        typ, g = v['geometry']
        if typ == 'multiline': coords = [to_ll(x) for x in g]
        else:
            g = cv2.approxPolyDP(np.float32(g).reshape(-1, 1, 2), 3, typ == 'polygon')[:, 0, :]
            if typ == 'polygon':   # pieces meet with small overlaps at the junctions: drop the slivers
                q = Polygon(g).buffer(0)
                if q.geom_type == 'MultiPolygon': q = max(q.geoms, key=lambda a: a.area)
                g = np.array(q.exterior.coords)[:-1]
            coords = to_ll(g)
        out[k] = dict(v, geometry={'type': typ, 'coordinates': coords})
    json.dump(out, open(os.path.join(HERE, 'korostovets-1914-banners.json'), 'w'), separators=(',', ':'), ensure_ascii=False)
    print(len(out), 'features')

if __name__ == '__main__':
    main()
