"""Paso 3: procesar los recortes y exportar todo lo que necesita la web.

Entrada:  data/work/<caso>/<YYYYMMDD>_p<pasada>.tif   (de 02_extract.py; bandas HH y HV en dB)
Salida:   web/public/data/<caso>/
            hh_<fecha>.png, hv_<fecha>.png, rgb_<fecha>.png   (una por fecha)
            change.png   (diferencia después - antes, en dB, paleta divergente)
            mask.png     (agua nueva / zona quemada, transparente)
            manifest.json
          data/work/<caso>/mask.tif   (máscara georreferenciada para 04_context.py)

Qué hace, en orden:
  1. Filtro de speckle (Lee) — el "granulado" típico del radar.
  2. Detección de cambio entre el par antes/después:
     - inundación: agua nueva = HH(después) por debajo del umbral de Otsu  Y  caída de HH ≥ 3 dB
     - incendio:   zona quemada = HV cae (> 0.6 dB) PERO HH no cae (< 1.2 dB), suavizado ~300 m.
                   El fuego elimina hojas y ramas (volumen -> HV) pero troncos y suelo siguen
                   devolviendo HH. La cosecha/arado cambia toda la superficie: caen HH y HV a la vez.
                   Umbrales calibrados con el perímetro EFFIS del incendio de Niebla (IoU 0.60).
  3. Limpieza morfológica y eliminación de manchas pequeñas.
  4. Serie temporal: HH y HV medios dentro de la máscara en todas las fechas.

Uso: python pipeline/03_process.py dana
"""
import argparse
import json

import numpy as np
import rasterio
from config import CASES, WEB_DATA, WORK
from nisearth.core.geo import pixel_area_km2
from nisearth.core.sar import (
    clean_binary_mask,
    detect_debris_mask,
    detect_fire_mask,
    detect_flood_mask,
    detect_landslide_mask,
    detect_lava_mask,
    lee_filter,
    mean_db,
)
from nisearth.core.sar import (
    contrast_stretch as stretch,
)
from nisearth.io.render import diverging_webp as diverging_png
from nisearth.io.render import gray_webp as gray_png
from nisearth.io.render import mask_png as _render_mask_png
from nisearth.io.render import rgb_webp as rgb_png
from nisearth.schemas import build_index_item, write_json_atomic


def mask_png(mask, path, color):
    _render_mask_png(mask, path, color)


def _rivers(cid, case):
    """Ríos de OpenStreetMap (waterway=river) en el bbox, con copia en data/work/<caso>/rivers.geojson."""
    import urllib.parse
    import urllib.request
    cache = WORK / cid / "rivers.geojson"
    if cache.exists():
        return json.loads(cache.read_text())
    x0, y0, x1, y1 = case["bbox"]
    q = f'[out:json][timeout:120];way["waterway"="river"]({y0},{x0},{y1},{x1});out geom tags;'
    req = urllib.request.Request("https://overpass-api.de/api/interpreter", data=urllib.parse.urlencode({"data": q}).encode(),
                                 headers={"User-Agent": "nasa-space-apps-sar-pipeline"})
    d = json.loads(urllib.request.urlopen(req, timeout=180).read())
    gj = {"type": "FeatureCollection", "features": [
        {"type": "Feature", "properties": {"name": e.get("tags", {}).get("name")},
         "geometry": {"type": "LineString", "coordinates": [[g["lon"], g["lat"]] for g in e["geometry"]]}}
        for e in d["elements"] if "geometry" in e]}
    cache.write_text(json.dumps(gj))
    return gj


def river_mask(cid, case, shape, buffer_m):
    from rasterio.features import rasterize
    from rasterio.transform import from_bounds
    from shapely.geometry import LineString
    x0, y0, x1, y1 = case["bbox"]
    h, w = shape
    tr = from_bounds(x0, y0, x1, y1, w, h)
    deg = buffer_m / 111_320 / np.cos(np.radians((y0 + y1) / 2))
    lines = [LineString(f["geometry"]["coordinates"]).buffer(deg) for f in _rivers(cid, case)["features"]
             if len(f["geometry"]["coordinates"]) > 1]
    return rasterize(lines, out_shape=shape, transform=tr).astype(bool) if lines else np.zeros(shape, bool)


def river_len_km(cid):
    from pyproj import Geod
    from shapely.geometry import LineString
    g = Geod(ellps="WGS84")
    feats = json.loads((WORK / cid / "rivers.geojson").read_text())["features"]
    return sum(g.geometry_length(LineString(f["geometry"]["coordinates"])) for f in feats if len(f["geometry"]["coordinates"]) > 1) / 1000


# ---------------------------------------------------------------- principal
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("case", choices=CASES)
    ap.add_argument("--all-tracks", action="store_true", help="usar todas las pasadas en la serie (por defecto solo la del par)")
    args = ap.parse_args()
    cid, case = args.case, CASES[args.case]

    src = WORK / cid
    files = sorted(src.glob("*_p*.tif"))
    if not args.all_tracks:
        files = [f for f in files if f.stem.endswith(f"_p{case['track']}")]
    if not files:
        raise SystemExit(f"No hay recortes en {src}. Ejecuta antes 02_extract.py {cid}")

    stack = {}
    profile = None
    for f in files:
        d = f.stem.split("_")[0]
        date = f"{d[:4]}-{d[4:6]}-{d[6:]}"
        with rasterio.open(f) as ds:
            profile = ds.profile
            hh, hv = ds.read(1), ds.read(2)
        stack[date] = (lee_filter(hh), lee_filter(hv))
        print(f"[lee] {date}")
    dates = sorted(stack)

    before, after = case["pair"]
    if before not in stack or after not in stack:
        raise SystemExit(f"Faltan las fechas del par {case['pair']} (hay: {dates})")
    hh_b, hv_b = stack[before]
    hh_a, hv_a = stack[after]
    d_hh, d_hv = hh_a - hh_b, hv_a - hv_b

    # ---- detección de cambio
    plain_flood = case["kind"] == "flood" and not case.get("change")
    if plain_flood:
        mask, water_before, water_after, thr = detect_flood_mask(hh_b, hh_a, water_db=case.get("water_db"))
        delta, color = d_hh, (40, 150, 255)
        extra = {"otsu_threshold_db": round(thr, 2),
                 "permanent_water_km2": None}
    elif case.get("change") == "debris":
        db = case["debris"]
        near = river_mask(cid, case, d_hh.shape, db["buffer_m"])
        mask = detect_debris_mask(d_hh, d_hv, near, min_db=db["min_db"])
        delta, color = d_hh, (196, 140, 90)
        extra = {"rule": f"|dHH| o |dHV| > {db['min_db']} dB (media 3x3) a menos de {db['buffer_m']} m de los ríos (OSM)",
                 "river_km": round(river_len_km(cid), 1)}
    elif case.get("change") == "lava":
        lv = case["lava"]
        h_, w_ = d_hh.shape
        x0, y0, x1, y1 = case["bbox"]
        lon = x0 + (np.arange(w_) + 0.5) * (x1 - x0) / w_
        lat = y1 - (np.arange(h_) + 0.5) * (y1 - y0) / h_
        LX, LY = np.meshgrid((lon - lv["crater"][0]) * 111.32 * np.cos(np.radians(lv["crater"][1])), (lat - lv["crater"][1]) * 110.57)
        near = np.hypot(LX, LY) <= lv["radius_km"]
        mask = detect_lava_mask(d_hh, d_hv, near, min_db=lv["min_db"])
        delta, color = d_hh, (255, 196, 40)
        extra = {"rule": f"dHH>{lv['min_db']} & dHV>{lv['min_db']} dB (media 5x5), a menos de {lv['radius_km']} km del cráter"}
    elif case["kind"] == "landslide":
        mask = detect_landslide_mask(d_hv)
        delta, color = d_hv, (163, 230, 53)
        extra = {"rule": "dHV<-1.5 & media9x9(dHV)<-1.3"}
    else:
        mask = detect_fire_mask(d_hh, d_hv)
        delta, color = d_hv, (255, 90, 30)
        extra = {"rule": "dHV<-0.6 & dHH>-1.2 (media 15x15)"}
    min_sz = 30 if case.get("change") in ("lava", "debris") else 40 if case["kind"] == "flood" else 60 if case["kind"] == "landslide" else 500
    mask = clean_binary_mask(mask, min_size=min_sz)

    px_km2 = pixel_area_km2(case["bbox"], mask.shape)
    area_km2 = float(mask.sum() * px_km2)
    if plain_flood:
        extra["permanent_water_km2"] = round(float((water_before & water_after).sum() * px_km2), 1)
    print(f"[mask] {mask.sum()} px = {area_km2:.1f} km²")

    # ---- exportación para la web
    out = WEB_DATA / cid
    out.mkdir(parents=True, exist_ok=True)
    for old in [*out.glob("*.png"), *out.glob("*.webp")]:
        old.unlink()
    all_hh = np.concatenate([stack[d][0][np.isfinite(stack[d][0])] for d in dates])
    all_hv = np.concatenate([stack[d][1][np.isfinite(stack[d][1])] for d in dates])
    hh_lim, hv_lim = stretch(all_hh), stretch(all_hv)
    ratio_lim = (2.0, 12.0)

    frames, s_hh, s_hv = [], [], []
    for d in dates:
        hh, hv = stack[d]
        tag = d.replace("-", "")
        gray_png(hh, out / f"hh_{tag}.png", *hh_lim)
        gray_png(hv, out / f"hv_{tag}.png", *hv_lim)
        rgb_png(hh, hv, out / f"rgb_{tag}.png", (hh_lim, hv_lim, ratio_lim))
        frames.append({"date": d, "track": case["track"], "hh": f"hh_{tag}.webp", "hv": f"hv_{tag}.webp", "rgb": f"rgb_{tag}.webp"})
        s_hh.append(round(mean_db(hh, mask) or np.nan, 2))
        s_hv.append(round(mean_db(hv, mask) or np.nan, 2))
    diverging_png(delta, out / "change.png")
    mask_png(mask, out / "mask.png", color)

    # máscara georreferenciada para el paso de contexto
    prof = {**profile, "count": 1, "dtype": "uint8", "nodata": 0}
    with rasterio.open(src / "mask.tif", "w", **prof) as dst:
        dst.write(mask.astype("uint8"), 1)

    lon0, lat0, lon1, lat1 = case["bbox"]
    mpath = out / "manifest.json"
    prev = json.loads(mpath.read_text()) if mpath.exists() else {}
    metrics = (
        [{"id": "area", "label": "Agua nueva detectada", "value": round(area_km2, 1), "unit": "km²"}]
        if plain_flood else
        [{"id": "area", "label": "Lava nueva o más brillante (radar)", "value": round(area_km2 * 100), "unit": "ha"},
         {"id": "hhrise", "label": "Subida media de HH sobre la lava", "value": round(float(np.nanmean(d_hh[mask])), 1), "unit": "dB"}]
        if case.get("change") == "lava" else
        [{"id": "area_debris", "label": "Cauce con cambio fuerte de señal (radar)", "value": round(area_km2 * 100), "unit": "ha"}]
        if case.get("change") == "debris" else
        [{"id": "area", "label": "Superficie deslizada / GLOF (radar)", "value": round(area_km2 * 100), "unit": "ha"},
         {"id": "hvdrop", "label": "Caída media de HV", "value": round(float(np.nanmean(d_hv[mask])), 1), "unit": "dB"}]
        if case["kind"] == "landslide" else
        [{"id": "area", "label": "Superficie quemada (radar)", "value": round(area_km2 * 100), "unit": "ha"},
         {"id": "hvdrop", "label": "Caída media de HV", "value": round(float(np.nanmean(d_hv[mask])), 1), "unit": "dB"}]
    )
    # conservar métricas añadidas por 04_context.py
    keep = [m for m in prev.get("metrics", []) if m["id"] not in {x["id"] for x in metrics} and not prev.get("mock")]
    manifest = {
        "id": cid,
        "title": case["title"],
        "kind": case["kind"],
        "event": case["event"],
        "mock": False,
        "bbox": [lon0, lat0, lon1, lat1],
        "center": [(lon0 + lon1) / 2, (lat0 + lat1) / 2],
        "coordinates": [[lon0, lat1], [lon1, lat1], [lon1, lat0], [lon0, lat0]],
        "pair": {"before": before, "after": after},
        "frames": frames,
        "layers": {"mask": "mask.png", "change": "change.webp"},
        "series": {"dates": dates, "hh": s_hh, "hv": s_hv},
        "metrics": metrics + keep,
        "overlays": prev.get("overlays", {}) if not prev.get("mock") else {},
        "stats": extra,
        "change": case.get("change"),  # regla especial (lava, debris) o None
    }
    # conservar lo que añaden otros pasos (04_context, 05_external: firms, daily, …)
    if not prev.get("mock"):
        for k, v in prev.items():
            manifest.setdefault(k, v)

    # ---- Sentinel-1 (banda C), si existe: mismas rejilla y escalas de color propias
    s1_dir = src / "s1"
    s1_files = sorted(s1_dir.glob("*_s1p*.tif")) if s1_dir.exists() else []
    if s1_files and case.get("s1_pair"):
        # solo la pasada del par: misma geometría en toda la serie
        trk = case.get("s1_track") or next((f.stem.split("_s1p")[1] for f in s1_files if f.stem.startswith(case["s1_pair"][1].replace("-", ""))), None)
        s1_files = [f for f in s1_files if f.stem.endswith(f"_s1p{trk}")]
    if s1_files and case.get("s1_pair"):
        s1 = {}
        for f in s1_files:
            d = f.stem.split("_")[0]
            with rasterio.open(f) as ds:
                s1[f"{d[:4]}-{d[4:6]}-{d[6:]}"] = (lee_filter(ds.read(1)), lee_filter(ds.read(2)), f.stem.split("_s1p")[1])
        vv_all = np.concatenate([v[0][np.isfinite(v[0])] for v in s1.values()])
        vh_all = np.concatenate([v[1][np.isfinite(v[1])] for v in s1.values()])
        vv_lim, vh_lim = stretch(vv_all), stretch(vh_all)
        s1_frames = []
        for d in sorted(s1):
            vv, vh, trk = s1[d]
            tag = f"{d.replace('-', '')}_p{trk}"
            gray_png(vv, out / f"s1vv_{tag}.png", *vv_lim)
            gray_png(vh, out / f"s1vh_{tag}.png", *vh_lim)
            rgb_png(vv, vh, out / f"s1rgb_{tag}.png", (vv_lim, vh_lim, (2.0, 12.0)))
            s1_frames.append({"date": d, "track": int(trk), "hh": f"s1vv_{tag}.webp", "hv": f"s1vh_{tag}.webp", "rgb": f"s1rgb_{tag}.webp",
                              "mean_hh": round(mean_db(vv, mask) or np.nan, 2), "mean_hv": round(mean_db(vh, mask) or np.nan, 2)})
        b1, a1 = case["s1_pair"]
        if b1 in s1 and a1 in s1:
            d_vh = s1[a1][1] - s1[b1][1]
            d_vv = s1[a1][0] - s1[b1][0]
            diverging_png(d_vv if case["kind"] == "flood" else d_vh, out / "s1_change.png")
            manifest["s1"] = {"pair": {"before": b1, "after": a1}, "frames": s1_frames, "change": "s1_change.webp",
                              "delta_in_mask": {"vv": round(float(np.nanmean(d_vv[mask])), 2), "vh": round(float(np.nanmean(d_vh[mask])), 2)}}
            print(f"[s1] {len(s1_frames)} fechas; en la máscara ΔVV {manifest['s1']['delta_in_mask']['vv']} dB, ΔVH {manifest['s1']['delta_in_mask']['vh']} dB")
        manifest["nisar_delta_in_mask"] = {"hh": round(float(np.nanmean(d_hh[mask])), 2), "hv": round(float(np.nanmean(d_hv[mask])), 2)}

    write_json_atomic(mpath, manifest, indent=1)

    # índice de casos para el globo (solo publicados)
    if case.get("published", True):
        ipath = WEB_DATA / "index.json"
        index = json.loads(ipath.read_text(encoding="utf-8")) if ipath.exists() else []
        index = [i for i in index if i["id"] != cid] + [build_index_item(cid, case, manifest)]
        write_json_atomic(ipath, index, indent=1)
    print(f"[ok] {len(frames)} fechas exportadas -> {out}")


if __name__ == "__main__":
    main()
