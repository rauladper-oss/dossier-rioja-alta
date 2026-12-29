"""Coordenadas (OpenStreetMap/Nominatim), croquis del Catastro (SVG) y naves vecinas de las empresas de Rioja Alta.
Lo ejecuta GitHub Actions: el Catastro y Nominatim no son accesibles desde el entorno de edición."""
import json, math, os, re, time, unicodedata, xml.etree.ElementTree as ET
import requests
from pyproj import Transformer
from shapely.geometry import Polygon, Point
from shapely.ops import unary_union

T = Transformer.from_crs("EPSG:4326", "EPSG:25830", always_xy=True)
H = {"User-Agent": "dossier-ceis-rioja-alta/1.0 (+https://github.com/rauladper-oss/dossier-rioja-alta)"}
W, HGT, PXM = 560, 400, 1.6
LOG = []
BOX = (-3.15, 42.65, -2.55, 42.20)
PUEBLO = {"haro": (42.5767, -2.8467), "nájera": (42.4161, -2.7296), "santo domingo": (42.4405, -2.9535),
          "cenicero": (42.4810, -2.6440), "ezcaray": (42.3260, -3.0130), "baños de río tobía": (42.3360, -2.7600), "tricio": (42.4030, -2.7190),
          "casalarreina": (42.5490, -2.9090), "briones": (42.5442, -2.7850), "anguiano": (42.2640, -2.7640), "alesanco": (42.4140, -2.8160),
          "san asensio": (42.4960, -2.7500), "uruñuela": (42.4440, -2.7090), "huércanos": (42.4270, -2.6940)}

def get(url, **kw):
    for i in range(6):
        try:
            r = requests.get(url, headers=H, timeout=60, **kw)
            if r.status_code == 200:
                return r.text
            LOG.append(f"HTTP {r.status_code} {url[:140]}")
        except Exception as e:
            LOG.append(f"ERR {e} {url[:140]}")
        time.sleep(4 + i * 6)
    return ""

def norm(s):
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()

def pueblo_de(dirc):
    d = norm(dirc)
    for k, v in PUEBLO.items():
        if norm(k) in d:
            return k, v
    return None, None

def nomi(q):
    t = get("https://nominatim.openstreetmap.org/search", params={"q": q, "format": "json", "limit": 3, "countrycodes": "es",
            "viewbox": ",".join(map(str, BOX)), "bounded": 1})
    time.sleep(1.2)
    try:
        return json.loads(t) if t else []
    except Exception:
        return []

def geocode(e):
    pk, pv = pueblo_de(e["dir"])
    cerca = lambda r: pv is None or (abs(float(r["lat"]) - pv[0]) < 0.04 and abs(float(r["lon"]) - pv[1]) < 0.05)
    nombre = re.sub(r"\(.*?\)", "", e["n"]).strip()
    for r in nomi(f"{nombre}, {pk or ''}, La Rioja"):
        if cerca(r) and r.get("class") not in ("place", "boundary", "highway"):
            return float(r["lat"]), float(r["lon"]), "nombre"
    calle = re.sub(r"(Pol\.?|Polígono)[^,]*,?", "", e["dir"]).replace(" s/n", "")
    for r in nomi(f"{calle}, La Rioja, España"):
        if cerca(r):
            return float(r["lat"]), float(r["lon"]), ("número" if r.get("class") in ("place", "building") else "calle")
    for f in (lambda: callejero(e, pk), lambda: overpass(e, pv), lambda: photon(e, pk, pv)):
        try:
            r = f()
        except Exception as ex:
            LOG.append(f"geo {e['n']}: {ex}"); r = None
        if r:
            return r
    if pv:
        return pv[0], pv[1], "pueblo"
    return None

MUNI_CAT = {"haro": "HARO", "nájera": "NAJERA", "santo domingo": "SANTO DOMINGO DE LA CALZADA", "baños de río tobía": "BAÑOS DE RIO TOBIA",
            "cenicero": "CENICERO", "ezcaray": "EZCARAY", "tricio": "TRICIO", "casalarreina": "CASALARREINA", "briones": "BRIONES",
            "anguiano": "ANGUIANO", "alesanco": "ALESANCO", "san asensio": "SAN ASENSIO", "uruñuela": "URUÑUELA", "huércanos": "HUERCANOS"}
SIGLA = [(r"^(c/|calle)\s*", "CL"), (r"^(avda\.?|avenida)\s*", "AV"), (r"^(travesía|travesia|trav\.?)\s*", "TR"), (r"^(camino|cno\.?)\s*", "CM"), (r"^(plaza|pza\.?)\s*", "PZ")]
STOP = {"bodegas", "bodega", "embutidos", "sociedad", "limitada", "grupo", "cooperativa", "hijos", "productos", "industrial", "industriales"}

def callejero(e, pk):
    """Calle y número -> referencia catastral -> centro de la parcela (servicio de callejero del Catastro)."""
    if not pk or pk not in MUNI_CAT:
        return None
    parte = re.split(r",", re.sub(r"\(.*?\)", "", e["dir"]))[0].strip()
    m = re.match(r"(.+?)\s+(\d+)", parte)
    if not m:
        return None
    calle, num = m.group(1).strip(), m.group(2)
    sig = "CL"
    for pat, sg in SIGLA:
        if re.match(pat, calle, re.I):
            sig = sg; calle = re.sub(pat, "", calle, flags=re.I); break
    calle = re.sub(r"^(del|de la|de los|de las|de|la|los|las|el)\s+", "", calle.strip(), flags=re.I)
    base = "https://ovc.catastro.meh.es/ovcservweb/OVCSWLocalizacionRC/"
    t = get(base + "OVCCallejero.asmx/Consulta_DNPLOC", params={"Provincia": "LA RIOJA", "Municipio": MUNI_CAT[pk], "Sigla": sig,
            "Calle": norm(calle).upper(), "Numero": num, "Bloque": "", "Escalera": "", "Planta": "", "Puerta": ""})
    a, b = re.search(r"<pc1>(\w+)</pc1>", t), re.search(r"<pc2>(\w+)</pc2>", t)
    if not (a and b):
        LOG.append(f"callejero sin resultado {e['n']}: {sig} {calle} {num}"); return None
    rc = a.group(1) + b.group(1)
    t2 = get(base + "OVCCoordenadas.asmx/Consulta_CPMRC", params={"Provincia": "", "Municipio": "", "SRS": "EPSG:4326", "RC": rc})
    x, y = re.search(r"<xcen>(-?[\d.]+)</xcen>", t2), re.search(r"<ycen>(-?[\d.]+)</ycen>", t2)
    if x and y:
        return float(y.group(1)), float(x.group(1)), "catastro"
    return None

def clave(e):
    pal = [w for w in re.findall(r"[A-Za-zÁÉÍÓÚÑáéíóúñ]{4,}", re.sub(r"\(.*?\)", "", e["n"])) if norm(w) not in STOP]
    return max(pal, key=len) if pal else None

def overpass(e, pv):
    k = clave(e)
    if not k or not pv:
        return None
    q = f'[out:json][timeout:25];nwr(around:5000,{pv[0]},{pv[1]})["name"~"{k}",i];out center 5;'
    t = get("https://overpass-api.de/api/interpreter", params={"data": q})
    time.sleep(1.5)
    try:
        els = json.loads(t).get("elements", []) if t else []
    except Exception:
        return None
    for el in els:
        c = el.get("center") or el
        if "lat" in c and el.get("tags", {}).get("highway") is None:
            return float(c["lat"]), float(c["lon"]), "nombre"
    return None

def photon(e, pk, pv):
    if not pv:
        return None
    t = get("https://photon.komoot.io/api/", params={"q": f"{re.sub(r'[(].*?[)]', '', e['n'])} {pk}", "lat": pv[0], "lon": pv[1], "limit": 5})
    time.sleep(1.2)
    try:
        fs = json.loads(t).get("features", []) if t else []
    except Exception:
        return None
    for f in fs:
        lon, lat = f["geometry"]["coordinates"]
        pr = f.get("properties", {})
        if abs(lat - pv[0]) < 0.04 and abs(lon - pv[1]) < 0.05 and pr.get("osm_key") not in ("place", "highway", "boundary"):
            return lat, lon, "nombre"
    return None

def rc_at(lat, lon):
    base = "https://ovc.catastro.meh.es/ovcservweb/OVCSWLocalizacionRC/OVCCoordenadas.asmx/"
    t = get(base + "Consulta_RCCOOR", params={"SRS": "EPSG:4326", "Coordenada_X": lon, "Coordenada_Y": lat})
    pc1, pc2, ldt = re.search(r"<pc1>(\w+)</pc1>", t), re.search(r"<pc2>(\w+)</pc2>", t), re.search(r"<ldt>([^<]*)</ldt>", t)
    if pc1 and pc2:
        return pc1.group(1) + pc2.group(1), (ldt.group(1) if ldt else ""), 0
    t = get(base + "Consulta_RCCOOR_Distancia", params={"SRS": "EPSG:4326", "Coordenada_X": lon, "Coordenada_Y": lat})
    best = None
    for blk in re.findall(r"<coordd>.*?</coordd>", t, re.S):
        a, b = re.search(r"<pc1>(\w+)</pc1>", blk), re.search(r"<pc2>(\w+)</pc2>", blk)
        d, l = re.search(r"<dis>([\d.,]+)</dis>", blk), re.search(r"<ldt>([^<]*)</ldt>", blk)
        if a and b and d:
            dv = float(d.group(1).replace(",", "."))
            if best is None or dv < best[2]:
                best = (a.group(1) + b.group(1), l.group(1) if l else "", dv)
    return best or (None, "", None)

def polys(gml, kind):
    out = []
    try:
        root = ET.fromstring(gml.encode("utf-8") if isinstance(gml, str) else gml)
    except Exception as e:
        LOG.append(f"XML {kind} {e} {gml[:200]}")
        return out
    for mem in root.iter():
        if not mem.tag.endswith("}member") and not mem.tag.endswith("}featureMember"):
            continue
        feat = list(mem)[0] if len(mem) else None
        if feat is None:
            continue
        fid = feat.attrib.get("{http://www.opengis.net/gml/3.2}id", "") or feat.attrib.get("gml:id", "")
        m = re.search(r"(\d{7}[A-Z]{2}\d{4}[A-Z]|\d{5}[A-Z]\d{8})", fid)
        ref = m.group(1) if m else ""
        uso = ""
        for el in feat.iter():
            if el.tag.endswith("}currentUse") and el.text:
                uso = el.text
        for pl in feat.iter():
            if pl.tag.endswith("}posList") and pl.text:
                v = [float(x) for x in pl.text.split()]
                pts = list(zip(v[0::2], v[1::2]))
                if len(pts) >= 3:
                    out.append((ref, pts, uso))
    return out

def wfs(svc, types, bbox):
    for tn in types:
        t = get(f"https://ovc.catastro.meh.es/INSPIRE/{svc}.aspx", params={"service": "wfs", "version": "2.0.0", "request": "GetFeature", "typeNames": tn,
                "bbox": ",".join(f"{x:.1f}" for x in bbox), "srsName": "EPSG::25830"})
        if "posList" in t:
            return t
        LOG.append(f"{svc} {tn} sin geometría: {t[:200]}")
    return ""

def fixorder(pts, cx):
    x, y = pts[0]
    if abs(x - cx) > 5000 and abs(y - cx) < 5000:
        return [(b, a) for a, b in pts]
    return pts


from concurrent.futures import ThreadPoolExecutor
T0 = time.time()
def get(url, **kw):
    for i in range(4):
        if time.time() - T0 > 1500:
            return ""
        try:
            r = requests.get(url, headers=H, timeout=40, **kw)
            if r.status_code == 200:
                return r.text
            LOG.append(f"HTTP {r.status_code}")
        except Exception as e:
            LOG.append(f"ERR {str(e)[:80]}")
        time.sleep(6)
    return ""
OUT = []
def zona(q):
    cand = []
    for cid, n, ll, fo, num in q["l"]:
        cx, cy = Transformer.from_crs("EPSG:4326", "EPSG:25830", always_xy=True).transform(ll[1], ll[0]); bb = (cx-230, cy-200, cx+230, cy+200)
        B = [(r, fixorder(p, cx), u) for r, p, u in polys(wfs("wfsBU", ["BU.Building"], bb), "BU")]
        prox = sorted((Polygon(p).buffer(0).distance(Point(cx, cy)), r, u) for r, p, u in B if len(p) > 3)[:3]
        pub = [x for x in prox if "public" in x[2].lower() and x[0] < 30]
        cand.append(dict(id=cid, n=n, num=num, fo=fo, prox=prox, rc=pub[0][1] if pub else None, B=[[r, [[round(x-cx, 1), round(cy-y, 1)] for x, y in p], u] for r, p, u in B]))
        print(q["z"], q["c"], q["s"], n, len(B), prox[:2], flush=True)
        time.sleep(3)
        if pub: break
    q["l"] = cand; OUT.append(q)
os.makedirs("salidas", exist_ok=True)
with ThreadPoolExecutor(1) as ex:
    list(ex.map(zona, json.load(open("tools/centros_pedir.json"))))
json.dump(OUT, open("salidas/centros2.json", "w"), ensure_ascii=False)
print(len(OUT), LOG[-10:])
