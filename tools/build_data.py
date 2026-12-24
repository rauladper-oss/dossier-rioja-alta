"""Genera data.js de la app de Rioja Alta a partir de tools/inventario.json y de la biblioteca de materiales."""
import json, re, unicodedata, urllib.parse as up
import os
B = os.path.join(os.path.dirname(os.path.abspath(__file__)), "")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
try:
    PROP = json.load(open(B + "ra_prop.json"))
except Exception:
    PROP = {}
INV = json.load(open(B + "inventario.json"))
MAT = {m[0]: m for m in json.load(open(B + "mat_lib.json"))}
SH = json.load(open(B + "shared.json"))

ZN = {"NA": "Zona NA · Nájera: polígonos San Fernando y La Pedregosa", "NB": "Zona NB · Nájera: Cascajares, Arenales y Ctra. N-120",
      "NC": "Zona NC · Santo Domingo de la Calzada: polígono San Lázaro", "ND": "Zona ND · Valle del Najerilla: Baños de Río Tobía, Anguiano, Tricio, Alesanco",
      "NE": "Zona NE · Ezcaray y valle del Oja", "NF": "Zona NF · Cenicero, San Asensio, Uruñuela, Huércanos y pueblos",
      "HA": "Zona HA · Haro: polígono Entrecarreteras", "HB": "Zona HB · Haro: polígono Fuenteciega (Haro II)",
      "HC": "Zona HC · Haro: Barrio de la Estación (bodegas)", "HD": "Zona HD · Haro: casco, Avda. Santo Domingo y carreteras",
      "HE": "Zona HE · Casalarreina, Briones y pueblos del parque de Haro"}
PARQ = {"najera": ("Nájera", "Parque de bomberos CEIS Nájera, Carretera de Huércanos, Nájera"),
        "haro": ("Haro", "Parque de bomberos CEIS Haro, Travesía del Comercio 2, Haro")}

M = lambda *ks: [MAT[k] for k in ks if k in MAT]
T = {
 "pinturas": dict(sem="ROJO", group="Química · pinturas y barnices", mats=["Lacas, barnices y pinturas con disolvente (incluida nitrocelulosa)", "Isocianatos (MDI/TDI) para fabricar espuma o adhesivos (I)", "Polioles y aditivos de poliuretano (I)", "Palés de madera y embalaje", "Botellas de gas (propano, butano, acetileno, carretillas)"],
   pel=["Disolventes inflamables en bidones, IBC y depósitos: incendio de charco y BLEVE de envases.", "Atmósferas explosivas en salas de mezcla y llenado.", "Humo tóxico (isocianatos, CO, NOx) y aguas de extinción contaminadas."],
   pro=["Aproximación con viento a la espalda; zonificar con las distancias de los productos ONU.", "Espuma AR sobre derrames y charcos de disolvente; agua solo para enfriar envases.", "Enfriar IBC y depósitos expuestos; no entrar en almacén de disolventes con fuego desarrollado.", "ERA obligatorio; contener aguas de extinción (imbornales y red de pluviales)."]),
 "poliuretano": dict(sem="ROJO", group="Espumas y poliuretano", mats=["Espuma de poliuretano (bloques, rollos, plantillas)", "Isocianatos (MDI/TDI) para fabricar espuma o adhesivos (I)", "Polioles y aditivos de poliuretano (I)", "Panel sándwich con núcleo de poliuretano o EPS"],
   pel=["Espuma de poliuretano: fuego de propagación muy rápida, goteo ardiendo y flashover.", "Humo muy tóxico (HCN, CO, isocianatos).", "Isocianatos: reacción con agua y vapores irritantes."],
   pro=["Defensiva si el almacén de espuma está envuelto: proteger naves vecinas.", "Agua en gran caudal o espuma; ventilación con control.", "ERA obligatorio incluso en el remate; medir HCN/CO."]),
 "plasticos": dict(sem="ROJO", group="Plásticos y resinas", mats=["Granza y piezas de plástico (PP, PE, PS, ABS) y moldes", "Film plástico (PP, PE, PET) y bobinas de etiquetas", "Aceite hidráulico de inyectoras y prensas", "Palés de madera y embalaje"],
   pel=["Plástico fundido que fluye ardiendo y extiende el fuego.", "Humo negro denso y tóxico; visibilidad nula.", "Resinas y catalizadores (peróxidos) en poliéster: reacción violenta con calor (inferencia)."],
   pro=["Agua en gran caudal con espumógeno; cortar el avance del plástico fundido.", "ERA obligatorio; ventilación con control.", "Contener aguas de extinción."]),
 "madera": dict(sem="ÁMBAR", group="Madera y mueble", mats=["Madera maciza y tableros (aglomerado, MDF, melamina)", "Polvo y serrín de madera (aspiración, silos, filtros)", "Lacas, barnices y pinturas con disolvente (incluida nitrocelulosa)", "Adhesivos termofusibles y colas al agua"],
   pel=["Gran carga de fuego en madera, tableros y mueble acabado.", "Explosión de polvo en silos, filtros y aspiración.", "Cabina de barnizado y almacén de lacas con disolvente."],
   pro=["Parar la aspiración y no remover polvo depositado (riesgo de explosión secundaria).", "Silos y filtros: no abrir; inertizar o enfriar desde fuera.", "Agua en gran caudal; proteger cabina de barniz y almacén de disolventes."]),
 "tablero": dict(sem="ROJO", group="Tablero y madera industrial", mats=["Madera maciza y tableros (aglomerado, MDF, melamina)", "Polvo y serrín de madera (aspiración, silos, filtros)", "Aceite térmico (calefacción de prensas y moldes)", "Calderas, autoclaves y vapor", "Adhesivos termofusibles y colas al agua"],
   pel=["Grandes acopios de madera y tablero al aire libre y en nave.", "Explosión de polvo en silos, ciclones y secaderos.", "Aceite térmico y calderas de biomasa: fuego en circuito y fugas calientes."],
   pro=["Incendios en acopios: dividir y crear cortafuegos; vigilancia de rebrotes durante horas.", "Silos y secaderos: no abrir; inertizar o enfriar desde fuera.", "Cortar aceite térmico en origen; proteger calderas."]),
 "fitosanitarios": dict(sem="ROJO", group="Fitosanitarios y abonos", mats=["Fitosanitarios y plaguicidas", "Abonos con nitrato amónico", "Fumigantes (fosfuro de aluminio) y biocidas <i>(inferencia)</i>", "Palés de madera y embalaje"],
   pel=["Productos tóxicos: humo y aguas de extinción muy contaminantes.", "Fosfuro de aluminio: con agua desprende fosfina, tóxica e inflamable.", "Abonos con nitrato amónico: comburente; riesgo de explosión en incendio con contaminación."],
   pro=["Zonificar con las distancias del producto ONU más peligroso; confinar a sotavento.", "Agua mínima y controlada; nada de agua sobre fumigantes.", "Contener todas las aguas de extinción; avisar a la depuradora."]),
 "enologicos": dict(sem="ÁMBAR", group="Productos enológicos y química ligera", mats=["Anhídrido sulfuroso / sulfitos para conservar fruta <i>(inferencia)</i>", "Productos de limpieza industrial (ácidos, álcalis, clorados)", "Hidróxido sódico en solución (sosa cáustica)", "Ácido sulfúrico"],
   pel=["Anhídrido sulfuroso y sulfitos: gas tóxico con el calor.", "Corrosivos (sosa, ácidos) y clorados: reacciones peligrosas al mezclarse.", "Aguas de extinción contaminadas."],
   pro=["ERA obligatorio; zonificar según producto.", "No mezclar ácidos y clorados con agua a chorro; diluir con control.", "Contener aguas de extinción."]),
 "residuos": dict(sem="ROJO", group="Residuos y reciclaje", mats=["Film plástico (PP, PE, PET) y bobinas de etiquetas", "Cartón, cajas y papel embalado", "Baterías de litio (SAI, carretillas, almacenamiento, vehículos)", "Vehículos (combustible, neumáticos, airbags, baterías)"],
   pel=["Acopios grandes de residuos mezclados: fuego profundo y rebrotes.", "Baterías de litio ocultas en la chatarra: incendio y explosión.", "Humo tóxico y aguas muy contaminadas."],
   pro=["Dividir acopios con maquinaria del propio gestor; remojo y vigilancia.", "Baterías: agua en gran caudal y separación; vigilar reignición.", "Contener aguas de extinción."]),
 "metal": dict(sem="VERDE", group="Metal y carpintería metálica", mats=["Taller de metal: corte, soldadura y mecanizado", "Botellas de gas (propano, butano, acetileno, carretillas)", "Pintura de estructuras (líquida o en polvo) (I)"],
   pel=["Botellas de acetileno, oxígeno y propano: estallido con el calor.", "Virutas de aluminio y magnesio: arden con agua.", "Aceites de corte y taladrinas."],
   pro=["Localizar y enfriar botellas desde protección; retirarlas si es seguro.", "Polvo metálico: arena o polvo D, nunca agua a chorro.", "Cortar gas y electricidad."]),
 "alimentaria": dict(sem="ÁMBAR", group="Alimentaria con frío industrial", mats=["Amoníaco como refrigerante (si las cámaras lo usan) (I)", "Refrigerantes HFC en cámaras", "Panel sándwich con núcleo de poliuretano o EPS", "Aceite de fritura y precocinado <i>(inferencia)</i>", "Cartón, cajas y papel embalado"],
   pel=["Cámaras de panel sándwich: fuego oculto en el núcleo y propagación rápida por cubierta.", "Fuga de amoníaco (si lo usan): tóxico e inflamable.", "Secaderos y hornos: grasa y humo."],
   pro=["Preguntar el refrigerante; si es amoníaco, zonificar y ERA.", "Panel sándwich: controlar el avance por cubierta y abrir paneles para llegar al núcleo.", "Cortar gas y electricidad de la sala de máquinas."]),
 "textil": dict(sem="ÁMBAR", group="Textil", mats=["Textiles sintéticos y forros (poliéster, nailon)", "Yute, esparto y fibras vegetales", "Cartón, cajas y papel embalado"],
   pel=["Fibras y borra: propagación rápida y fuego latente.", "Pelusa acumulada en máquinas y conductos.", "Humo tóxico de sintéticos."],
   pro=["Agua con humectante; remover fardos y vigilar rebrotes.", "Limpiar el fuego de conductos y filtros.", "ERA obligatorio."]),
 "butacas": dict(sem="ROJO", group="Butacas y asientos (espuma y tapizado)", mats=["Espuma de poliuretano (bloques, rollos, plantillas)", "Textiles sintéticos y forros (poliéster, nailon)", "Taller de metal: corte, soldadura y mecanizado", "Lacas, barnices y pinturas con disolvente (incluida nitrocelulosa)"],
   pel=["Espuma de poliuretano y tapizados: fuego muy rápido y humo muy tóxico.", "Taller de metal y pintura de estructuras.", "Gran carga de fuego en producto acabado."],
   pro=["Defensiva si el almacén de espuma está envuelto; proteger naves vecinas.", "ERA obligatorio; medir HCN/CO.", "Agua en gran caudal o espuma."]),
 "bodega": dict(sem="ÁMBAR", group="Bodega", mats=["CO₂ de la fermentación del vino", "Barricas de roble y parque de crianza", "Refrigerantes HFC en cámaras", "Amoníaco como refrigerante (si las cámaras lo usan) (I)", "Productos de limpieza industrial (ácidos, álcalis, clorados)"],
   pel=["CO₂ de fermentación (septiembre-noviembre): asfixia en depósitos, fosos y calados.", "Naves de barricas: gran carga de fuego en roble y humo en calados sin ventilación.", "Depósitos de vino y alcohol: derrames que arrastran el fuego (inferencia)."],
   pro=["Medir CO₂ y O₂ antes de entrar en depósitos, fosos y calados; ERA.", "Calados: ventilación forzada y control de rutas de humo.", "Preguntar refrigerante de cámaras; contener vino derramado (DBO muy alta)."]),
 "alcohol": dict(sem="ROJO", group="Vinagre y alcoholes", mats=["Alcoholes y bases cosméticas (etanol) (I)", "Barricas de roble y parque de crianza", "Productos de limpieza industrial (ácidos, álcalis, clorados)"],
   pel=["Alcohol etílico en depósitos: incendio de charco con llama poco visible.", "Vapores inflamables en salas de destilación.", "Ácido acético concentrado: corrosivo."],
   pro=["Espuma AR para alcoholes; la espuma normal no sirve.", "Enfriar depósitos expuestos; zonificar con la distancia del producto.", "Contener derrames y aguas de extinción."]),
 "cereal": dict(sem="ÁMBAR", group="Cereal, silos y secaderos", mats=["Polvos orgánicos (excipientes, extractos vegetales, azúcares) (I)", "Semillas tratadas con fungicidas <i>(inferencia)</i>", "Fumigantes (fosfuro de aluminio) y biocidas <i>(inferencia)</i>"],
   pel=["Explosión de polvo en silos, elevadores y secaderos.", "Autocalentamiento del grano y fuego latente.", "Fumigantes en silo: fosfina."],
   pro=["No abrir silos en fuego; inertizar o enfriar desde fuera.", "Preguntar si han fumigado; medir fosfina.", "Vaciado controlado con el personal del silo."]),
 "maquinaria": dict(sem="VERDE", group="Maquinaria y recambios", mats=["Vehículos (combustible, neumáticos, airbags, baterías)", "Gasóleo de calefacción o de carretillas", "Taller de metal: corte, soldadura y mecanizado", "Aceites de proceso, plastificantes y lubricantes"],
   pel=["Maquinaria con gasóleo y neumáticos.", "Aceites y lubricantes almacenados.", "Botellas de gas del taller."],
   pro=["Agua con espumógeno sobre combustible y neumáticos.", "Enfriar botellas; cortar electricidad.", "Contener aceites."]),
}
GEN = dict(sem="SIN DATOS", group="Industria (sin evaluar)", mats=[], pel=["Actividad por confirmar en la visita."], pro=["Reconocimiento con la persona responsable antes de actuar."])

def slug(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:40]

def rutas(n, dirc, muni):
    dest = f"{n}, {dirc}"
    orden = [muni] + [m for m in PARQ if m != muni]
    out = []
    for m in orden:
        lab, org = PARQ[m]
        o, d = up.quote(org), up.quote(dest)
        out.append({"label": f"desde {lab}", "nav": f"https://www.google.com/maps/dir/?api=1&origin={o}&destination={d}&travelmode=driving&dir_action=navigate",
                    "alt": f"https://www.google.com/maps/dir/?api=1&origin={o}&destination={d}&travelmode=driving",
                    "loc": f"https://www.google.com/maps/search/?api=1&query={d}"})
    return out

def lee(f):
    try: return json.load(open(B + f))
    except Exception: return {}
GEO, PROP = lee("ra_coords.json"), lee("ra_prop.json")
def proptxt(p):
    if not p or not p.get("ok"): return []
    v = p.get("vecinas") or []
    out = []
    pegadas = [d for d, r in v if d < 1]
    out.append("Naves pegadas (a menos de 1 m): %d. Propagación directa por medianera y cubierta: comprobar muro cortafuegos." % len(pegadas) if pegadas else "Nave exenta: no hay edificios a menos de 1 m.")
    out.append(f"Edificios a menos de 10 m: {p.get('n10',0)}; a menos de 25 m: {p.get('n25',0)}. Por debajo de unos 10 m, el calor radiante de una nave envuelta puede incendiar fachadas y cubiertas vecinas: cortinas de agua.")
    if p.get("parque_m"): out.append(f"El parque queda a {p['parque_m']/1000:.1f} km en línea recta.")
    if not p.get("parcela"): out.append("<i>Ubicación aproximada (dirección de OpenStreetMap): confirmar la parcela en la visita.</i>")
    return out
D, ids = [], set()
for e in INV["empresas"]:
    t = T.get(e.get("cat"), GEN); z = e["z"]; muni = "haro" if z.startswith("H") else "najera"
    i = slug(e["n"]); 
    while i in ids: i += "-2"
    ids.add(i)
    mats = M(*(e.get("mats") or t["mats"]))
    D.append({"id": i, "name": e["n"], "sem": e.get("sem", t["sem"]), "group": t["group"], "zone": z, "zoneName": ZN[z], "muni": muni,
      "addr": e["dir"], "tel": e.get("tel", "No localizado"),
      "datos": f"{e['act']}. <i>Ficha tipo según la actividad: confirmar en la visita materiales, cantidades, instalaciones y contactos.</i>",
      "matC": "Por confirmar en la visita.", "matI": ", ".join(m[0] for m in mats) + " <i>(inferencia por actividad)</i>" if mats else "Por confirmar.",
      "pel": t["pel"], "pci": "Verificar en la visita: extintores, BIE, hidrantes cercanos, detección, rociadores, sectorización y cortes de suministro.",
      "per": "Pedir responsable de emergencias, horario y teléfono 24 h.", "pro": t["pro"],
      "neigh": "", "hist": "Sin antecedentes encontrados.", "routes": rutas(e["n"], e["dir"], muni), "mat": mats, "prop": proptxt(PROP.get(i)),
      **({"geo": GEO[i][:2]} if i in GEO and GEO[i][2] != "centro del pueblo" else {})})
    for k in ("datos", "matC", "matI", "pel", "pro", "pci", "per", "hist", "group", "neigh"):
        if k in e:
            D[-1][k] = e[k]
    p = PROP.get(i)
    if p:
        d = D[-1]
        if p.get("src") in ("nombre", "número", "calle", "marcada"):
            d["ll"] = [round(p["lat"], 6), round(p["lon"], 6)]
        pr = []
        if p.get("src") == "pueblo":
            pr.append("<b>Ubicación sin localizar</b>: solo se conoce el pueblo. Marcar la nave en el mapa en la visita.")
        else:
            if p.get("src") == "calle":
                pr.append("<b>Ubicación aproximada</b> (por la calle): confirmar que el croquis es la nave de la empresa.")
            if p.get("pegadas"):
                pr.append(f"Naves pegadas (medianera): <b>{p['pegadas']}</b>. Propagación directa por medianera y cubierta: comprobar muro cortafuegos.")
            elif p.get("cerca") is not None:
                pr.append(f"Nave exenta: la nave más cercana está a {p['cerca']:.0f} m.")
            pr.append(f"Edificios a menos de 10 m: {p.get('d10', 0)}; a menos de 25 m: {p.get('d25', 0)}. Por debajo de unos 10 m, el calor radiante puede incendiar fachadas y cubiertas vecinas: cortinas de agua.")
            if p.get("viv") is not None:
                pr.append(f"Viviendas más cercanas (Catastro): <b>{p['viv']} m</b>.")
        pr.append(f"Parque de {PARQ[muni][0]} a {p['parque_m']/1000:.1f} km en línea recta.")
        d["prop"] = pr

GENV = ["<b>Viento:</b> en Rioja Alta domina el viento del NO y O que baja por el valle del Ebro; los valles del Oja y del Najerilla canalizan el aire en eje N-S, con brisas de montaña por la noche y de valle por el día.",
        "Antes de atacar: comprobar dirección y fuerza del viento (pestaña de viento en directo), poner el primer vehículo a barlovento y proteger primero lo que queda a sotavento.",
        "Confinamiento de población: si hay viviendas a sotavento a menos de unos 300 m y el humo es tóxico, proponer confinamiento por el 112."]
out = "// Empresas de Rioja Alta (parques de Nájera y Haro) · generado por tools/build_data.py\n"
out += "const D = " + json.dumps(D, ensure_ascii=False) + ";\n"
out += "const ZN = " + json.dumps(ZN, ensure_ascii=False) + ";\n"
SH["ONU"].update({"Depósito fijo de GLP (propano)": [["1978-dep", "Propano en depósito fijo", "115"]], "Metanol": [["1230", "Metanol", "131"]]})
for k in ["ONU", "CK", "BANDS", "META", "LOGO"]:
    out += f"const {k} = " + json.dumps(SH[k], ensure_ascii=False) + ";\n"
out += "const GENV = " + json.dumps(GENV, ensure_ascii=False) + ";\n"
open(os.path.join(ROOT, "data.js"), "w").write(out)
print(len(D), "empresas")
