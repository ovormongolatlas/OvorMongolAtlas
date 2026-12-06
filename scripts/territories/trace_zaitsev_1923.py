"""Trace the provincial and frontier lines of Zaitsev's map of Mongolia.

Source: «Карта Монголии». Compiled and published by М. В. Зайцев, Harbin;
printed by Типо-Лито-Цинкогр. А. М. Абрамовича; stock held by the
Русско-Маньчжурская Книготорговля, Harbin. Scale 66 versts to the inch (about
1:2,770,000). BnF, Ge B 1248 (Gallica ark:/12148/btv1b53209801b). Dated not
before May 1923 (its source no. 8 is a Peking administrative map of May 1923)
and probably before late 1928 (its note still calls Suiyuan, Chahar and Rehe
districts under a dutong). The scan is not kept in the repository; the script
takes its path as an argument. Pixel coordinates below are on the Gallica JPEG
of 13364 x 9877 px; a copy at another size is scaled to that.

NOT INDEPENDENT OF KOROSTOVETS. The publisher's note says the map was compiled
from, among others, the Korostovets-Kotwicz map of about 1914 and Peking
administrative maps of 1921 and May 1923. Where Zaitsev's Khalkha frontier
agrees with Korostovets, that is not a second witness; where it differs, the
difference is a change Zaitsev made, not a separate survey.

Georeferencing. 48 towns read off the scan (centre of the town ring) and fitted
to their positions in the atlas's Lambert conformal conic (lat_1=37, lat_2=47,
lat_0=43, lon_0=113; the same frame as atwood_2002_lines.py), using the atlas's
own positions where it has them (map-labels.ts) and the other scripts'
positions otherwise. Paotow is put at the old town (110.05, 40.58), not the
atlas's label position (109.84, 40.66), which is the modern city. Leave-one-out
error:
    affine     median 17 km, worst 92 km (Ningxia)
    quadratic  median 12 km, worst 82 km (Ningxia)     <- used
The large errors are the map's own: Ningxia and Dingyuanying are both drawn
about 40-60 km out, and Togtoh and Horinger lie east of Kweihua on the map.
Near the lines that matter most (leave-one-out): Kalgan 3 km, Chengde 3 km,
Guyuan 9 km, Sanbeise (Kerulen) 13 km, Hailar 14 km, Qiqihar 14 km, Dolonnor
18 km. Lake centres as an independent check (not in the fit): Buir Nur 5.5 km,
Hulun Nur 8.5 km, Dalai Nur 20 km.
Check against the frame's 2-degree ticks: the printed graticule does not agree
with the towns. Meridian ticks on the top and bottom of the frame fall 28-46 km
(about 0.4-0.5 degrees) east of where the town fit puts those meridians;
parallel ticks on the east side are 7-22 km north, on the west side 3-4 km.
So the towns, not the printed grid, are used.

Lines. Each boundary is drawn as a black dash-dot line with a coloured band
beside it: yellow for provincial borders, red (with a blue edge) for the
borders of Khalkha, Barga and Inner Mongolia. The band is taken by colour
(yellow: HSV hue 18-32 of 180, saturation >= 110; red: hue <= 8 or >= 165,
saturation >= 70), and each line is followed along the dash-dot line next to
its band (least-cost path through dark pixels near the band) between
hand-placed waypoints; the waypoints keep the path off the yellow Roman
numerals and the lettering. In the Gobi the Khalkha frontier is printed dark
grey where the red, blue and yellow bands overlap, so there the path follows
dark pixels near any of the three. Every line was checked against the scan by
eye. Lines are clipped to the atlas frame (96-127.8 E, 35.3-51.6 N).

Usage: python3 trace_zaitsev_1923.py zaitsev-1923.jpg
Writes zaitsev-1923-lines.json beside this script.
"""
import json, os, sys
import numpy as np, cv2
from PIL import Image
from pyproj import Proj
from skimage.graph import MCP_Geometric

P = Proj(proj='lcc', lat_1=37, lat_2=47, lat_0=43, lon_0=113, ellps='WGS84')
REF_W = 13364
FRAME = (96.0, 127.8, 35.3, 51.6)

# Town ring centres on the scan (px), and positions (lon, lat).
TOWNS = {
    'Peking': ((10345, 6101), (116.40, 39.90)), 'Tianjin': ((10709, 6378), (117.20, 39.13)),
    'Kalgan': ((9674, 5857), (114.88, 40.82)), 'Xuanhua': ((9796, 5947), (115.05, 40.61)),
    'Changping': ((10239, 5989), (116.23, 40.22)), 'Miyun': ((10390, 5820), (116.84, 40.38)),
    'Dolonnor': ((9970, 5052), (116.48, 42.21)), 'Guyuan': ((9806, 5364), (115.69, 41.67)),
    'Zhangbei': ((9635, 5755), (114.71, 41.16)), 'Kweihua': ((8509, 6203), (111.66, 40.81)),
    'Paotow': ((7986, 6425), (110.05, 40.58)), 'Horinger': ((8764, 6327), (111.82, 40.38)),
    'Togtoh': ((8596, 6323), (111.19, 40.27)), 'Ningxia': ((6518, 7915), (106.27, 38.47)),
    'Dingyuanying': ((6323, 7551), (105.67, 38.84)), 'Mukden': ((12353, 4429), (123.43, 41.80)),
    'Tieling': ((12486, 4118), (123.84, 42.29)), 'Xinmin': ((12227, 4340), (122.83, 41.99)),
    'Faku': ((12220, 4079), (123.40, 42.50)), 'Yixian': ((11846, 4745), (121.24, 41.53)),
    'Changtu': ((12477, 3897), (124.11, 42.79)), 'Chifeng': ((10862, 4629), (118.96, 42.27)),
    'Chaoyang': ((11591, 4801), (120.45, 41.57)), 'Chengde': ((10701, 5444), (117.93, 40.97)),
    'Pingquan': ((10989, 5405), (118.70, 41.00)), 'Qiqihar': ((11568, 1874), (123.92, 47.35)),
    'Harbin': ((12676, 2230), (126.63, 45.75)), 'Taonan': ((11590, 2890), (122.79, 45.33)),
    'Dalai': ((12034, 2680), (124.29, 45.50)), 'Hailar': ((9969, 1612), (119.76, 49.21)),
    'Manzhouli': ((9297, 1633), (117.43, 49.59)), 'Urga': ((6222, 3189), (106.92, 47.92)),
    'Kyakhta': ((5957, 2045), (106.45, 50.35)), 'Verkhneudinsk': ((6168, 1336), (107.60, 51.83)),
    'Petrovsky Zavod': ((6696, 1490), (108.84, 51.27)), 'Uliastai': ((3152, 3527), (96.84, 47.73)),
    'Suzhou': ((3831, 7315), (98.51, 39.74)), 'Ganzhou': ((4686, 7647), (100.45, 38.93)),
    'Gaotai': ((4297, 7471), (99.82, 39.38)), 'Lanzhou': ((5957, 8937), (103.83, 36.06)),
    'Xining': ((5128, 8787), (101.78, 36.62)), 'Taiyuan': ((9135, 7382), (112.55, 37.87)),
    'Daizhou': ((9181, 6871), (112.96, 39.07)), 'Ningwu': ((8950, 6916), (112.30, 39.00)),
    'Baode': ((8477, 7056), (111.09, 39.02)), 'Pianguan': ((8501, 6755), (111.49, 39.44)),
    'Xinzhou': ((9149, 7116), (112.73, 38.42)), 'Sanbeise': ((8616, 2626), (114.53, 48.07)),
}
LAKES = {'Hulun Nur': ((9370, 1900), (117.40, 48.95)), 'Buir Nur': ((9650, 2420), (117.70, 47.80)),
         'Dalai Nur': ((10018, 4481), (116.65, 43.30))}
# Frame ticks: (lon or lat, value, px). Taken at the centre of the tick label on the inner neatline.
TICKS = [('lon', 104, (5157, 667)), ('lon', 108, (6307, 657)), ('lon', 112, (7487, 655)), ('lon', 118, (9277, 642)),
         ('lon', 124, (11187, 630)), ('lon', 100, (4590, 9280)), ('lon', 104, (6203, 9270)), ('lon', 110, (8638, 9253)),
         ('lat', 48, (12738, 940)), ('lat', 44, (12750, 3037)), ('lat', 40, (12763, 5112)), ('lat', 48, (600, 3258)),
         ('lat', 50, (598, 2313))]


def design(s, kind):
    s = np.atleast_2d(np.asarray(s, float)); x = (s[:, 0] - 8000) / 4000; y = (s[:, 1] - 5000) / 4000
    cols = [np.ones_like(x), x, y] + ([x * x, x * y, y * y] if kind == 'quadratic' else [])
    return np.stack(cols, 1)


def fit(src, dst, kind): return np.linalg.lstsq(design(src, kind), dst, rcond=None)[0]


NAMES = list(TOWNS)
SRC = np.array([TOWNS[n][0] for n in NAMES], float)
DST = np.array([P(*TOWNS[n][1]) for n in NAMES])


def loo(kind):
    e = []
    for i in range(len(NAMES)):
        m = np.ones(len(NAMES), bool); m[i] = False
        M = fit(SRC[m], DST[m], kind); e.append(np.hypot(*(design(SRC[i], kind) @ M - DST[i])[0]) / 1000)
    return np.array(e)


KIND = 'quadratic'
M = fit(SRC, DST, KIND)
LOO = loo(KIND)


def px_to_xy(pts): return design(pts, KIND) @ M


def px_to_ll(pts):
    xy = px_to_xy(pts); lon, lat = P(xy[:, 0], xy[:, 1], inverse=True)
    return np.c_[lon, lat]


def local_error_km(lon, lat, k=5):
    """Leave-one-out error near a point: inverse-distance mean of the k nearest towns."""
    x, y = P(lon, lat); d = np.hypot(DST[:, 0] - x, DST[:, 1] - y) / 1000
    o = np.argsort(d)[:k]; w = 1 / (d[o] + 20)
    return float((LOO[o] * w).sum() / w.sum())


# Lines: name -> chunks of (band, waypoints[, search margin]); 'y' yellow band, 'r' red band,
# 'k' the dark-grey Gobi frontier (red, blue or yellow band nearby). Chunks join end to start.
LINES = {
    # The Khingan line enclosing Barga within Heilongjiang (heavy red, yellow band on the east).
    'barga-heilongjiang': [('r', [(10545, 680), (10520, 950), (10470, 1150), (10490, 1400), (10430, 1700), (10420, 2000),
                                  (10460, 2300), (10440, 2550), (10430, 2715)])],
    # Heavy red: Barga against Khalkha, from the Russian border near Manzhouli to the Khingan.
    'frontier-barga': [('r', [(9040, 1640), (9040, 2000), (9020, 2360), (8940, 2420), (8980, 2540), (9060, 2640),
                              (9160, 2690), (9300, 2680), (9460, 2540), (9640, 2400), (9740, 2260), (9840, 2240),
                              (10000, 2280), (10100, 2360), (10300, 2470), (10430, 2715)])],
    # Heavy red: Khalkha against Inner Mongolia, from the Khingan to the west edge of the frame.
    'frontier-khalkha': [('r', [(10430, 2715), (10200, 2760), (10000, 3000), (9900, 3300), (9700, 3500), (9400, 3800),
                                (9150, 4000), (8950, 4250), (8700, 4250), (8500, 4150), (8300, 4320), (8220, 4500),
                                (8170, 4700), (8140, 4900), (8030, 5080), (7900, 5200), (7660, 5355)]),
                         ('k', [(7660, 5355), (7530, 5480), (7350, 5525), (7100, 5510), (6850, 5445), (6670, 5390),
                                (6525, 5480), (6345, 5640), (6130, 5840), (5910, 5985), (5625, 6120), (5410, 6135),
                                (5120, 6075), (4760, 5910), (4400, 5790), (4100, 5740), (3800, 5665), (3600, 5675),
                                (3400, 5800), (3200, 5950), (2990, 5990)], 60)],
    # The long yellow line from the Alashan corner of the Ordos north-east past Üde and through the
    # eastern Gobi to the Khingan; it crosses the red frontier twice (see the report).
    'yellow-north': [('y', [(6300, 6560), (6600, 6250), (6900, 5900), (7200, 5600), (7330, 5530), (7480, 5380),
                            (7800, 5000), (8100, 4700), (8300, 4200), (8500, 4000), (8800, 3700), (9100, 3500),
                            (9400, 3350), (9700, 3300), (10000, 3220), (10300, 3060), (10500, 2990)])],
    # Yellow, from the Khingan junction south to the Rehe line.
    'jirim-west': [('y', [(10430, 2730), (10480, 2900), (10500, 2990), (10560, 3150), (10630, 3300)])],
    'chahar-suiyuan': [('y', [(8130, 5030), (8350, 5130), (8500, 5200), (8780, 5330), (8700, 5480), (8600, 5600),
                              (8500, 5750), (8470, 5850), (8530, 5950), (8620, 6100), (8680, 6250), (8730, 6420)])],
    'chahar-rehe': [('y', [(10330, 3060), (10250, 3500), (10200, 3800), (10150, 4100), (10050, 4400), (9950, 4700),
                           (10000, 5000), (9930, 5150), (9900, 5300), (9930, 5420)])],
    # Along the heavy red (Great Wall) line from Guyuan past Kalgan to the Shanxi junction.
    'chahar-zhili': [('r', [(9930, 5420), (9880, 5550), (9820, 5700), (9650, 5830), (9450, 5870), (9400, 5890)])],
    'rehe-zhili': [('r', [(9930, 5420), (10050, 5550), (10200, 5700), (10380, 5820)])],
    # Rehe's north edge against the part of Jirim under Mukden, then the heavy red line to Shanhaiguan.
    'rehe-fengtian': [('y', [(10630, 3300), (10750, 3220), (10900, 3175), (11050, 3220), (11180, 3310), (11260, 3450),
                             (11400, 3610), (11480, 3720), (11490, 3850), (11560, 3935), (11720, 3975), (11850, 4060),
                             (11930, 4180), (11990, 4260)]),
                      ('r', [(11990, 4260), (11950, 4500), (11900, 4700), (11850, 4900), (11750, 5100), (11700, 5300),
                             (11600, 5500), (11530, 5620)])],
    # Across Jirim: the part under Mukden (V) against the part under Heilongjiang (VII).
    'jirim-fengtian-heilongjiang': [('y', [(10430, 2730), (10600, 2700), (10800, 2560), (10950, 2300), (11080, 2120),
                                           (11300, 2280), (11500, 2380), (11700, 2500), (11900, 2650), (12020, 2720)])],
    'jilin-heilongjiang': [('y', [(12020, 2720), (12200, 2600), (12400, 2450), (12500, 2300), (12650, 2120), (12720, 2070)])],
    'fengtian-jilin': [('y', [(12020, 2720), (11950, 2900), (11980, 3100), (12100, 3220), (12350, 3240), (12550, 3150),
                              (12740, 3200)])],
    # Alashan and the Torghuts (Gansu) against Ulanqab (Suiyuan) and the Ordos.
    'gansu-suiyuan': [('y', [(5520, 6110), (5800, 6250), (6000, 6350), (6300, 6540), (6450, 6600), (6820, 6700),
                             (6800, 7000), (6760, 7300), (6760, 7600), (6800, 7700)])],
}


def masks(path):
    Image.MAX_IMAGE_PIXELS = None
    im = Image.open(path).convert('RGB')
    if im.width != REF_W:
        im = im.resize((REF_W, round(im.height * REF_W / im.width)), Image.LANCZOS)
    rgb = np.asarray(im); hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
    H, S, V = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    return {'y': (H >= 18) & (H <= 32) & (S >= 110) & (V >= 150),
            'r': ((H <= 8) | (H >= 165)) & (S >= 70) & (V >= 120),
            'b': (H >= 85) & (H <= 115) & (S >= 40),
            'dark': V < 95, 'grey': rgb.max(2) < 135}


def band_mask(K, band, sl):
    if band == 'k': return (K['r'][sl] | K['b'][sl] | K['y'][sl]).astype(np.uint8)
    return K[band][sl].astype(np.uint8)


def snap(K, p, band, r=70):
    x, y = p; sl = (slice(y - r, y + r), slice(x - r, x + r)); B = band_mask(K, band, sl)
    near = cv2.dilate(B, np.ones((13, 13), np.uint8)) > 0
    ys, xs = np.nonzero(K['dark'][sl] & near)
    if len(xs) == 0: ys, xs = np.nonzero(B)
    if len(xs) == 0: return snap(K, p, band, 160) if r < 150 else p
    i = np.argmin((xs - r) ** 2 + (ys - r) ** 2); return (int(xs[i] + x - r), int(ys[i] + y - r))


def route(K, wps, band, pad):
    pts = []
    for a, b in zip(wps[:-1], wps[1:]):
        x0 = max(min(a[0], b[0]) - pad, 0); y0 = max(min(a[1], b[1]) - pad, 0)
        x1 = max(a[0], b[0]) + pad; y1 = max(a[1], b[1]) + pad; sl = (slice(y0, y1), slice(x0, x1))
        B = cv2.morphologyEx(band_mask(K, band, sl), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        near = cv2.dilate(B, np.ones((31, 31) if band == 'k' else (13, 13), np.uint8)) > 0
        D = K['grey'][sl] if band == 'k' else K['dark'][sl]
        cost = np.where(D & near, 1.0, np.where(B > 0, 2.5, np.where(near, 6.0, 40.0)))
        m = MCP_Geometric(cost); m.find_costs([(a[1] - y0, a[0] - x0)], [(b[1] - y0, b[0] - x0)])
        seg = [(c + x0, r + y0) for r, c in m.traceback((b[1] - y0, b[0] - x0))]
        pts += seg if not pts else seg[1:]
    return cv2.approxPolyDP(np.array(pts, np.float32).reshape(-1, 1, 2), 3.0, False).reshape(-1, 2).astype(int).tolist()


def trace(K):
    out = {}
    for name, chunks in LINES.items():
        pts = []
        for ch in chunks:
            band, w = ch[0], [snap(K, p, ch[0]) for p in ch[1]]
            if pts: w[0] = tuple(pts[-1])
            r = route(K, w, band, ch[2] if len(ch) > 2 else 150); pts += r if not pts else r[1:]
        out[name] = pts
    return out


def clip(ll):
    inside = (ll[:, 0] >= FRAME[0]) & (ll[:, 0] <= FRAME[1]) & (ll[:, 1] >= FRAME[2]) & (ll[:, 1] <= FRAME[3])
    idx = np.nonzero(inside)[0]
    return ll[idx[0]:idx[-1] + 1] if len(idx) else ll[:0]


def report():
    print('fit: %s, leave-one-out median %.1f km, worst %.1f km (%s)' % (KIND, np.median(LOO), LOO.max(), NAMES[int(LOO.argmax())]))
    ea = loo('affine'); print('     affine leave-one-out median %.1f km, worst %.1f km' % (np.median(ea), ea.max()))
    for n, (px, (lon, lat)) in LAKES.items():
        x, y = px_to_xy(px)[0]; X, Y = P(lon, lat); print('lake %-10s %.1f km' % (n, np.hypot(x - X, y - Y) / 1000))
    for kind, v, px in TICKS:
        lon, lat = px_to_ll(px)[0]
        e = (lon - v) * 111.3 * np.cos(np.radians(lat)) if kind == 'lon' else (lat - v) * 111.1
        print('tick %s %d: %+.1f km' % (kind, v, e))


if __name__ == '__main__':
    report()
    if len(sys.argv) < 2: sys.exit('usage: trace_zaitsev_1923.py SCAN')
    px = trace(masks(sys.argv[1]))
    out = {k: [[round(float(a), 3), round(float(b), 3)] for a, b in clip(px_to_ll(v))] for k, v in px.items()}
    dst = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'zaitsev-1923-lines.json')
    json.dump(out, open(dst, 'w'), separators=(',', ':'))
    for k, v in out.items(): print(k, len(v), v[0] if v else None, v[-1] if v else None)
