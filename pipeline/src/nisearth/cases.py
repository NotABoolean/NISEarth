"""Declarative study-case catalog and search metadata for NISEarth."""

from __future__ import annotations

from typing import Any

CASES: dict[str, dict[str, Any]] = {
    "dana": {
        "title": "DANA Adam — La Safor (Valencia)",
        "kind": "flood",
        "iso3": "ESP",
        "bbox": (-0.30, 38.82, 0.02, 39.08),
        "window": ("2026-06-01", "2026-11-14"),
        "event": "2026-10-19",  # pico de lluvia noche 18-19 oct
        "pair": ("2026-10-11", "2026-10-23"),  # misma pasada 167 desc
        "track": 167,
        "s1_pair": ("2026-10-16", "2026-10-22"),  # Sentinel-1 pasada 8 desc
        "ems": {"code": "EMSR935", "date": "2026-10-20"},
        "search": {
            "country_code": "ESP",
            "country": {"es": "España", "en": "Spain"},
            "admin_area": "Valencia",
            "keywords": ["dana", "inundacion", "flood", "oliva", "safor", "valencia", "emsr935"],
        },
    },
    "niebla": {
        "title": "Incendio de Niebla (Huelva)",
        "kind": "fire",
        "iso3": "ESP",
        "bbox": (-6.80, 37.36, -6.20, 37.68),  # perímetro EFFIS (id 606000) + margen
        "window": ("2026-06-01", "2026-11-14"),
        "event": "2026-08-06",  # inicio; estabilizado ~15 ago
        "pair": ("2026-07-21", "2026-08-26"),
        "track": 23,
        "s1_pair": ("2026-07-21", "2026-08-26"),
        "s1_track": 147,
        "search": {
            "country_code": "ESP",
            "country": {"es": "España", "en": "Spain"},
            "admin_area": "Huelva",
            "keywords": ["incendio", "fire", "wildfire", "niebla", "huelva", "andalucia", "effis"],
        },
    },
    "rasuwa": {
        "title": "Colapso del Langtang Lirung y riada de Rasuwa (Nepal)",
        "region": "world",
        "kind": "landslide",
        "iso3": "NPL",
        "bbox": (85.25, 28.15, 85.58, 28.36),
        "window": ("2026-06-01", "2026-11-14"),
        "event": "2026-08-26",  # EMSR927 GLOF
        "pair": ("2026-08-19", "2026-08-31"),
        "track": 98,
        "s1_pair": ("2026-08-16", "2026-08-28"),
        "s1_track": 85,
        "ems": {"code": "EMSR927", "date": "2026-08-26"},
        "search": {
            "country_code": "NPL",
            "country": {"es": "Nepal", "en": "Nepal"},
            "admin_area": "Bagmati · Rasuwa",
            "keywords": [
                "deslizamiento",
                "landslide",
                "glof",
                "riada",
                "rasuwa",
                "langtang",
                "nepal",
                "himalaya",
            ],
        },
    },
    "granada": {
        "title": "Serie sísmica de Granada (Santa Fe · Alhendín)",
        "kind": "earthquake",
        "iso3": "ESP",
        "bbox": (-3.90, 36.98, -3.36, 37.28),
        "window": ("2026-06-01", "2026-11-14"),
        "event": "2026-08-14",
        "insar": {
            "mode": "pairs",
            "pairs": [
                (87, "2026-07-26", "2026-08-19"),
                (95, "2026-07-26", "2026-08-19"),
                (167, "2026-07-19", "2026-08-24"),
            ],
            "hotspot": (-3.6316, 37.1147),
            "res": 0.0005,
            "vmax_cm": 4.0,
            "fringe_cm": 2.0,
            "exclude_km": 12,
        },
        "search": {
            "country_code": "ESP",
            "country": {"es": "España", "en": "Spain"},
            "admin_area": "Granada",
            "keywords": ["terremoto", "sismo", "earthquake", "granada", "santa fe", "alhendin", "insar"],
        },
    },
    "venezuela": {
        "title": "Doblete sísmico de Venezuela (Yaracuy · La Guaira)",
        "region": "world",
        "kind": "earthquake",
        "iso3": "VEN",
        "seismic_source": "usgs",
        "bbox": (-68.90, 10.21, -66.75, 10.85),
        "window": ("2026-06-01", "2026-07-15"),
        "event": "2026-06-24",
        "insar": {
            "mode": "pairs",
            "pairs": [
                (162, "2026-06-13", "2026-06-25"),
                (54, "2026-06-17", "2026-06-29"),
                (61, "2026-06-18", "2026-06-30"),
                (126, "2026-06-22", "2026-07-04"),
            ],
            "main_track": 162,
            "hotspot": (-67.2109, 10.5500),
            "hotspot2": (-68.2500, 10.5400),
            "disc_km": 1.2,
            "iono": True,
            "detrend": "x_dem",
            "excl_lat_min": 10.28,
            "res": 0.0012,
            "vmax_cm": 40.0,
            "fringe_cm": 11.9,
            "exclude_km": 32,
        },
        "official": {
            "url": "https://science.nasa.gov/earth/earth-observatory/where-venezuelas-earthquakes-shifted-the-ground/",
            "image": (
                "https://assets.science.nasa.gov/content/dam/science/esd/eo/images/iotd/2026/"
                "where-venezuela’s-earthquakes-shifted-the-ground/venezuela_nisar_20260630.jpg"
            ),
            "credit": (
                "NASA Earth Observatory/Lauren Dauphin; datos: Eric Fielding, "
                "equipo científico NISAR (JPL)"
            ),
            "date": "2026-07-10",
            "claim": "Hasta ~60 cm de desplazamiento hacia el oeste junto al aeropuerto de Maiquetía",
        },
        "search": {
            "country_code": "VEN",
            "country": {"es": "Venezuela", "en": "Venezuela"},
            "admin_area": "Yaracuy · La Guaira",
            "keywords": [
                "terremoto",
                "sismo",
                "earthquake",
                "venezuela",
                "yaracuy",
                "la guaira",
                "caracas",
                "insar",
            ],
        },
    },
    "lorca": {
        "title": "Subsidencia del Alto Guadalentín (Lorca)",
        "kind": "subsidence",
        "iso3": "ESP",
        "bbox": (-1.86, 37.56, -1.42, 37.84),
        "window": ("2026-06-01", "2026-11-14"),
        "event": "2026-06-25",
        "insar": {
            "mode": "chain",
            "track": 159,
            "hotspot": (-1.608, 37.605),
            "res": 0.0005,
            "vmax_cm": 4.0,
            "fringe_cm": 2.0,
            "exclude_km": 11,
        },
        "search": {
            "country_code": "ESP",
            "country": {"es": "España", "en": "Spain"},
            "admin_area": "Murcia · Lorca",
            "keywords": [
                "subsidencia",
                "subsidence",
                "hundimiento",
                "lorca",
                "guadalentin",
                "murcia",
                "era5",
                "t100",
            ],
        },
    },
    "lapalma": {
        "title": "Colada del Tajogaite (La Palma)",
        "kind": "volcano",
        "iso3": "ESP",
        "bbox": (-18.00, 28.56, -17.84, 28.68),
        "window": ("2026-06-01", "2026-11-14"),
        "event": "2021-09-19",
        "insar": {
            "mode": "chain",
            "track": 131,
            "hotspot": (-17.895, 28.617),
            "res": 0.0003,
            "vmax_cm": 3.0,
            "fringe_cm": 2.0,
            "exclude_km": 3.5,
            "context": {
                "osm_relation": 13249829,
                "ref_label": "Colada de 2021: © OpenStreetMap (relación 13249829)",
            },
        },
        "search": {
            "country_code": "ESP",
            "country": {"es": "España", "en": "Spain"},
            "admin_area": "Canarias · La Palma",
            "keywords": ["volcan", "volcano", "colada", "lava", "tajogaite", "la palma", "canarias", "insar"],
        },
    },
    "alora": {
        "title": "Talud del AVE en Álora (Málaga)",
        "kind": "landslide",
        "iso3": "ESP",
        "bbox": (-4.76, 36.78, -4.58, 36.92),
        "window": ("2026-06-01", "2026-11-14"),
        "event": "2026-02-04",
        "insar": {
            "mode": "chain",
            "track": 95,
            "hotspot": (-4.70, 36.87),
            "res": 0.0003,
            "vmax_cm": 3.0,
            "fringe_cm": 1.5,
            "exclude_km": 2,
            "context": {"rail": True},
            "s1_pair": ("2026-02-03", "2026-02-09"),
        },
        "search": {
            "country_code": "ESP",
            "country": {"es": "España", "en": "Spain"},
            "admin_area": "Málaga · Álora",
            "keywords": [
                "deslizamiento",
                "talud",
                "landslide",
                "ave",
                "tren",
                "rail",
                "alora",
                "malaga",
                "insar",
            ],
        },
    },
    "cdmx": {
        "title": "Subsidencia de Ciudad de México",
        "region": "world",
        "iso3": "MEX",
        "risk_places": "city|town|suburb",
        "kind": "subsidence",
        "bbox": (-99.25, 19.25, -98.85, 19.60),
        "window": ("2025-10-20", "2026-02-21"),
        "event": "2025-10-25",
        "insar": {
            "mode": "chain",
            "track": 113,
            "res": 0.0005,
            "vmax_cm": 12.0,
            "fringe_cm": 5.0,
            "exclude_km": 8,
            "hotspot": (-99.051, 19.269),
            "fit_above_m": 2280,
        },
        "official": {
            "url": "https://www.jpl.nasa.gov/images/pia26709-us-indian-spacecraft-captures-mexico-city-subsidence/",
            "image": "https://d2pn8kiwq2w21t.cloudfront.net/original_images/PIA26709.jpg",
            "credit": "NASA/JPL-Caltech/David Bekaert",
            "date": "2026-04-28",
            "claim": "Más de 2 cm/mes de hundimiento (25 oct 2025 – 17 ene 2026)",
        },
        "search": {
            "country_code": "MEX",
            "country": {"es": "México", "en": "Mexico"},
            "admin_area": "Valle de México",
            "keywords": ["subsidencia", "subsidence", "hundimiento", "cdmx", "mexico", "chalco", "insar"],
        },
    },
    "krasheninnikov": {
        "title": "Volcán Krasheninnikov (Kamchatka)",
        "region": "world",
        "iso3": "RUS",
        "kind": "volcano",
        "change": "lava",
        "bbox": (160.12, 54.52, 160.42, 54.67),
        "window": ("2026-06-01", "2026-11-15"),
        "event": "2025-08-03",
        "pair": ("2026-07-13", "2026-09-23"),
        "track": 80,
        "lava": {"crater": (160.290, 54.603), "radius_km": 7, "min_db": 2.5},
        "official": {
            "url": "https://svs.gsfc.nasa.gov/5675",
            "image": "https://svs.gsfc.nasa.gov/vis/a000000/a005600/a005675/nisar_volcano_annotated.00500_print.jpg",
            "credit": (
                "NASA Scientific Visualization Studio: Alex Kekesi (ADNET); "
                "ciencia: Matthew Pritchard (Cornell), Paul A. Rosen y Marco Lavalle (JPL)"
            ),
            "date": "2026-09-24",
            "claim": (
                "Timelapse de 17 imágenes NISAR (25 dic 2025 – ago 2026): "
                "la lava llena la caldera interior y se abre en abanico hacia el este"
            ),
        },
        "search": {
            "country_code": "RUS",
            "country": {"es": "Rusia", "en": "Russia"},
            "admin_area": "Kamchatka",
            "keywords": [
                "volcan",
                "volcano",
                "lava",
                "erupcion",
                "krasheninnikov",
                "kamchatka",
                "rusia",
                "russia",
            ],
        },
    },
    "mozambique": {
        "title": "Inundaciones del Limpopo (Mozambique)",
        "region": "world",
        "iso3": "MOZ",
        "kind": "flood",
        "bbox": (32.75, -25.10, 33.30, -24.40),
        "window": ("2025-12-01", "2026-02-15"),
        "event": "2026-01-15",
        "pair": ("2026-01-05", "2026-01-17"),
        "track": 114,
        "water_db": -14.0,
        "official": {
            "url": "https://svs.gsfc.nasa.gov/5661",
            "image": "https://svs.gsfc.nasa.gov/vis/a000000/a005600/a005661/Post_Chokwe.png",
            "credit": (
                "NASA SVS: Zoey N. Armstrong (Navteca); "
                "Alexandra Christensen y Bruce Chapman (JPL); Andrew Wang (JPL)"
            ),
            "date": "2026-08-06",
            "claim": (
                "Más de 600 000 desplazados; el radar ve el agua bajo las nubes "
                "que tapaban a Sentinel-2"
            ),
        },
        "search": {
            "country_code": "MOZ",
            "country": {"es": "Mozambique", "en": "Mozambique"},
            "admin_area": "Gaza · Limpopo",
            "keywords": ["inundacion", "flood", "limpopo", "chokwe", "mozambique", "africa"],
        },
    },
    "langtang": {
        "title": "Colapso del glaciar del Langtang Lirung (Nepal)",
        "published": False,
        "region": "world",
        "iso3": "NPL",
        "kind": "landslide",
        "bbox": (85.40, 28.18, 85.65, 28.36),
        "window": ("2026-06-01", "2026-08-20"),
        "event": "2026-08-26",
        "insar": {
            "mode": "chain",
            "track": 98,
            "hotspot": (85.5083, 28.2897),
            "res": 0.0005,
            "vmax_cm": 15.0,
            "fringe_cm": 5.0,
            "exclude_km": 3,
            "until": "2026-08-19",
        },
        "official": None,
    },
}


def published_cases() -> dict[str, dict[str, Any]]:
    """Return only cases intended for public web export."""
    return {cid: cfg for cid, cfg in CASES.items() if cfg.get("published", True)}
