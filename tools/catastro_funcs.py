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
        for pl in feat.iter():
            if pl.tag.endswith("}posList") and pl.text:
                v = [float(x) for x in pl.text.split()]
                pts = list(zip(v[0::2], v[1::2]))
                if len(pts) >= 3:
                    out.append((ref, pts))
    return out

def wfs(svc, types, bbox):
    for tn in types:
        url = f"https://ovc.catastro.meh.es/INSPIRE/{svc}.aspx"
        t = get(url, params={"service": "wfs", "version": "2.0.0", "request": "GetFeature", "typeNames": tn,
                             "bbox": ",".join(f"{x:.1f}" for x in bbox), "srsName": "EPSG::25830"})
        if "posList" in t:
            return t
        LOG.append(f"{svc} {tn} sin geometría: {t[:200]}")
    return ""

def fixorder(pts, cx, cy):
    # Catastro puede devolver (y,x); detectarlo por distancia al centro
    x, y = pts[0]
    if abs(x - cx) > 5000 and abs(y - cx) < 5000:
        return [(b, a) for a, b in pts]
    return pts

