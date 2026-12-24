"""Rioja Alta: geocodifica cada empresa (Nominatim/OSM), saca su parcela del Catastro, el croquis SVG y las naves vecinas.
Lo ejecuta GitHub Actions (el Catastro no es accesible desde el entorno de edición)."""
import json, math, re, sys, time, unicodedata, xml.etree.ElementTree as ET
import requests
from pyproj import Transformer
from shapely.geometry import Polygon, Point
from shapely.ops import unary_union

T = Transformer.from_crs("EPSG:4326", "EPSG:25830", always_xy=True)
H = {"User-Agent": "dossier-ceis-rioja-alta/1.0 (app de bomberos, github.com/rauladper-oss/dossier-rioja-alta)"}
W, HGT, PXM = 560, 400, 1.6
INV = json.load(open("tools/inventario.json"))
LOG = []
CENT = {"Haro": (42.5767, -2.8467), "Nájera": (42.4166, -2.7330), "Santo Domingo": (42.4413, -2.9530), "Baños de Río Tobía": (42.3345, -2.7613),
        "Ezcaray": (42.3253, -3.0128), "Tricio": (42.4060, -2.7180), "Casalarreina": (42.5490, -2.9090), "Briones": (42.5442, -2.7850),
        "Cenicero": (42.4810, -2.6440), "Anguiano": (42.2640, -2.7660), "Alesanco": (42.4140, -2.8150), "San Asensio": (42.4960, -2.7500), "Uruñuela": (42.4440, -2.7080)}

exec(open("tools/catastro_funcs.py").read())

def town(dirc):
    for k in CENT:
        if k.lower() in dirc.lower():
            return k
    return None

def nomi(q):
    t = get("https://nominatim.openstreetmap.org/search", params={"q": q, "format": "json", "limit": 3, "countrycodes": "es"})
    time.sleep(1.2)
    try:
        return json.loads(t) if t else []
    except Exception:
        return []

def hav(a, b):
    p = math.pi / 180; dl = (b[1] - a[1]) * p; df = (b[0] - a[0]) * p
    h = math.sin(df / 2) ** 2 + math.cos(a[0] * p) * math.cos(b[0] * p) * math.sin(dl / 2) ** 2
    return 12742000 * math.asin(math.sqrt(h))

def slug(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:40]

try:
    GEO = json.load(open("tools/ra_coords.json"))
except Exception:
    GEO = {}
PARQ = {"haro": "Travesía del Comercio 2, Haro, La Rioja", "najera": "Carretera de Huércanos, Nájera, La Rioja"}
for k, q in PARQ.items():
    if "parque_" + k not in GEO:
        r = nomi(q) or nomi(q.split(",", 1)[1])
        if r:
            GEO["parque_" + k] = [float(r[0]["lat"]), float(r[0]["lon"]), "nominatim"]

ids = set()
for e in INV["empresas"]:
    cid = slug(e["n"])
    while cid in ids:
        cid += "-2"
    ids.add(cid); e["_id"] = cid
    if cid in GEO:
        continue
    tw = town(e["dir"]); c0 = CENT.get(tw)
    limpio = re.sub(r"\b(Pol\.?|Polígono|Pab\.?\s*\d+|parc\.?|nave)\b[^,]*,?", "", e["dir"], flags=re.I)
    hit = None
    for q in [f'{e["n"]}, {tw or ""}, La Rioja', f'{e["dir"]}, La Rioja', f'{limpio}, La Rioja']:
        for r in nomi(q):
            ll = (float(r["lat"]), float(r["lon"]))
            if c0 and hav(ll, c0) > 6000:
                continue
            hit = (ll, q); break
        if hit:
            break
    if hit:
        GEO[cid] = [hit[0][0], hit[0][1], "osm: " + hit[1]]
    elif c0:
        GEO[cid] = [c0[0], c0[1], "centro del pueblo"]
    print("geo", cid, GEO.get(cid), flush=True)
json.dump(GEO, open("tools/ra_coords.json", "w"), ensure_ascii=False, indent=0)

try:
    prop = json.load(open("tools/ra_prop.json"))
except Exception:
    prop = {}
try:
    cq = json.load(open("croquis.json"))
except Exception:
    cq = {}
for e in INV["empresas"]:
    cid = e["_id"]; g = GEO.get(cid)
    if not g or g[2] == "centro del pueblo" or cid in prop:
        continue
    lat, lon = g[0], g[1]
    muni = "haro" if e["z"].startswith("H") else "najera"
    pk = GEO.get("parque_" + muni)
    cx, cy = T.transform(lon, lat)
    rc, ldt, dist = rc_at(lat, lon)
    pc = rc[:14] if rc else None
    hw, hh = W / PXM / 2, HGT / PXM / 2
    bb = (cx - hw, cy - hh, cx + hw, cy + hh)
    P = [(r, fixorder(p, cx, cy)) for r, p in polys(wfs("wfsCP", ["CP.CadastralParcel", "cp:CadastralParcel"], bb), "CP")]
    B = [(r, fixorder(p, cx, cy)) for r, p in polys(wfs("wfsBU", ["BU.Building", "bu:Building"], bb), "BU")]
    mine_p = [Polygon(p) for r, p in P if pc and r == pc]
    if mine_p:
        c = unary_union(mine_p).centroid; ox, oy = c.x, c.y
    else:
        ox, oy = cx, cy
    sx = lambda x: (x - (ox - hw)) * PXM
    sy = lambda y: ((oy + hh) - y) * PXM
    pth = lambda pts: " ".join(f"{sx(x):.1f},{sy(y):.1f}" for x, y in pts)
    gg = [f'<rect x="0" y="0" width="{W}" height="{HGT}" fill="#fff" stroke="#1f2935" stroke-width="0.8"/>']
    for r, p in P:
        if r != pc:
            gg.append(f'<polygon points="{pth(p)}" fill="none" stroke="#8c99a3" stroke-width="0.3"/>')
    for r, p in B:
        own = pc and r == pc
        gg.append(f'<polygon points="{pth(p)}" fill="{"#e37373" if own else "#b8c2c9"}" stroke="{"#8c1a1a" if own else "#69757f"}" stroke-width="{0.6 if own else 0.4}"/>')
    for r, p in P:
        if pc and r == pc:
            gg.append(f'<polygon points="{pth(p)}" fill="none" stroke="#c42626" stroke-width="2"/>')
    if not mine_p:
        gg.append(f'<path d="M{sx(cx)-6},{sy(cy)} h12 M{sx(cx)},{sy(cy)-6} v12" stroke="#c42626" stroke-width="2"/>')
    dd = None
    if pk:
        PX, PY = T.transform(pk[1], pk[0])
        dx, dy = PX - ox, PY - oy; dd = math.hypot(dx, dy) or 1
        ux, uy = dx / dd, -dy / dd
        x0, y0 = W / 2 + ux * 120, HGT / 2 + uy * 85
        x1, y1 = W / 2 + ux * 165, HGT / 2 + uy * 125
        ang = math.atan2(uy, ux)
        h1 = (x1 - 9 * math.cos(ang - 0.45), y1 - 9 * math.sin(ang - 0.45)); h2 = (x1 - 9 * math.cos(ang + 0.45), y1 - 9 * math.sin(ang + 0.45))
        gg.append(f'<path d="M{x0:.1f},{y0:.1f} L{x1:.1f},{y1:.1f} M{h1[0]:.1f},{h1[1]:.1f} L{x1:.1f},{y1:.1f} L{h2[0]:.1f},{h2[1]:.1f}" stroke="#1a5eb3" stroke-width="2.2" fill="none"/>')
        tx = min(max(x1 - 75, 4), W - 154); ty = min(max(y1 + (14 if uy >= 0 else -8), 12), HGT - 6)
        nom = "Haro" if muni == "haro" else "Nájera"
        gg.append(f'<rect x="{tx-2:.1f}" y="{ty-10:.1f}" width="152" height="13" fill="#fff"/><text x="{tx:.1f}" y="{ty:.1f}" font-family="Helvetica,Arial" font-weight="700" font-size="8.5" fill="#1a5eb3">Parque {nom}: {dd/1000:.1f} km en línea recta</text>')
    gg.append('<polygon points="538,14 531,40 538,34 545,40" fill="#1f2935"/><text x="534" y="11" font-family="Helvetica,Arial" font-weight="700" font-size="11" fill="#1f2935">N</text>')
    gg.append(f'<rect x="8" y="{HGT-28}" width="120" height="20" fill="#fff"/><rect x="12" y="{HGT-22}" width="40" height="4" fill="#1f2935"/><rect x="52" y="{HGT-22}" width="40" height="4" fill="#fff" stroke="#1f2935"/><text x="12" y="{HGT-11}" font-size="7" font-family="Times">0</text><text x="46" y="{HGT-11}" font-size="7" font-family="Times">25</text><text x="88" y="{HGT-11}" font-size="7" font-family="Times">50 m</text>')
    svg = f'<svg viewBox="0 0 {W} {HGT}" xmlns="http://www.w3.org/2000/svg" preserveAspectRatio="xMinYMin meet">{"".join(gg)}</svg>'
    ok = bool(P or B)
    if ok:
        cq[cid] = {"svg": svg, "pc": pc or "", "l": ldt}
    own_b = [Polygon(p) for r, p in B if pc and r == pc and len(p) > 2]
    own = unary_union(own_b) if own_b else (unary_union(mine_p) if mine_p else Point(cx, cy).buffer(15))
    nb = []
    for r, p in B:
        if pc and r == pc:
            continue
        try:
            nb.append((round(own.distance(Polygon(p)), 1), r))
        except Exception:
            pass
    nb.sort(); seen, near = set(), []
    for d, r in nb:
        if r in seen:
            continue
        seen.add(r); near.append([d, r])
        if len(near) == 6:
            break
    prop[cid] = {"pc": pc, "ldt": ldt, "dist_punto": dist, "parcela": bool(mine_p), "naves_propias": len(own_b), "vecinas": near,
                 "n10": len({r for d, r in nb if d < 10}), "n25": len({r for d, r in nb if d < 25}), "parque_m": round(dd) if dd else None, "ok": ok}
    print(cid, pc, len(P), len(B), near[:2], flush=True)
    time.sleep(1.5)
json.dump(cq, open("croquis.json", "w"), ensure_ascii=False)
json.dump(prop, open("tools/ra_prop.json", "w"), ensure_ascii=False, indent=0)
open("tools/ra_log.txt", "w").write("\n".join(LOG[-300:]))
print("croquis:", len(cq), "propagación:", len(prop))
