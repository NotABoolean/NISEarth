# Changelog y Registro de Decisiones de Arquitectura (ADR)

Todos los cambios relevantes del proyecto y las decisiones técnicas que los justifican se documentan aquí siguiendo [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/).

---

## [0.2.3] - 2026-12-08 · Configuración y despliegue en Cloudflare Workers Static Assets

### Registro de Decisiones de Arquitectura (ADRs)

#### ADR-007 · Despliegue estático en el edge con Cloudflare Workers Static Assets (`cf` CLI + `cloudflare.config.ts`)
- **Contexto:** La aplicación web compila a 406 ficheros estáticos (~135 MB en total, con un tamaño máximo por archivo de 5,48 MB, muy por debajo del límite de 25 MiB por archivo y 20 000 archivos del plan gratuito de Cloudflare Workers Static Assets). Cloudflare depreca Pages/Workers Sites para nuevos proyectos en favor de Workers Static Assets gestionados con `cf` y `cloudflare.config.ts`.
- **Decisión:** Configurar un Worker *assets-only* (`nisearth`) mediante `web/cloudflare.config.ts` y `web/vite.config.ts` (`@cloudflare/vite-plugin`) con `compatibilityDate: "2026-12-08"`, `notFoundHandling: "single-page-application"` y observabilidad (`logs` y `traces`) habilitada, desplegando con `cf deploy` (`tsc && cf deploy`) sin añadir servidores intermedios ni buckets R2 innecesarios en esta fase (principio YAGNI).
- **Consecuencia:** Distribución global en la CDN de Cloudflare con coste cero de invocación sobre rutas estáticas y despliegue reproducible desde `npm run deploy`.

### Added
- Configuración tipada en `web/cloudflare.config.ts` para el Worker *assets-only* `nisearth` (`notFoundHandling: "single-page-application"`, observabilidad y trazas activadas) y plugin `@cloudflare/vite-plugin` en `web/vite.config.ts`.
- Script `deploy` en `web/package.json` (`tsc && cf deploy`) y dependencias de desarrollo `cf` y `@cloudflare/vite-plugin`.
- Exclusión de `.cloudflare/` y `.wrangler/` en `.gitignore` y `web/.gitignore`.

### Changed
- Actualizado `name` a `"nisearth"` en `web/package.json` y `og:url` en `web/index.html` a `https://nisearth.notaboolean.workers.dev`.

---

## [0.2.2] - 2026-12-08 · Buscador instantáneo de incidentes y ajuste de scrollbars

### Registro de Decisiones de Arquitectura (ADRs)

#### ADR-006 · Buscador puro en memoria sobre metadatos enriquecidos (`index.json`) y aislamiento de `::-webkit-scrollbar` en contenedores redondeados
- **Contexto:** Con 11 casos distribuidos en tres categorías, localizar un evento concreto exigía recorrer la lista manualmente; además, declarar `scrollbar-width: thin` en `*` hacía que Chromium 121+ en Windows ignorase `::-webkit-scrollbar` y pintase scrollbars nativos con flechas `▲`/`▼` que sobresalían de las esquinas redondeadas (`border-radius: 20px`) de `#cases`.
- **Decisión:** Extraer un módulo puro sin DOM (`web/src/search.ts`) con normalización Unicode NFD y coincidencia multi-término sobre `index.json` + textos editoriales, sincronizado con `GlobeView.setCases()` y renderizado seguro (`textContent`) en estados vacíos; y aislar `scrollbar-width: thin` tras `@supports not selector(::-webkit-scrollbar)` (Firefox) aplicando `::-webkit-scrollbar-button { display: none }` y `margin-block: 18px` en el track de las tarjetas redondeadas.
- **Consecuencia:** Filtrado instantáneo (< 1 ms) por lugar, país, peligro, técnica o sensor con soporte de teclado (`Enter`/`Escape`), y scrollbars contenidos geométricamente dentro del radio de curvatura de las tarjetas.

### Added
- Módulo puro `web/src/search.ts` (`normalizeSearch`, `buildCaseSearchText`, `filterCases`) con soporte multi-término e insensibilidad a tildes y mayúsculas.
- Campo de búsqueda `#case-search`, botón de limpieza `#case-search-clear`, contador `#case-count` y estado vacío en `web/index.html`, `web/src/i18n.ts` y `web/src/main.ts`.
- Método `GlobeView.setCases()` en `web/src/globe.ts` para sincronizar anillos y marcadores del globo con la búsqueda activa.

### Changed
- Alineado `CaseIndexItem` en `web/src/types.ts` con los metadatos enriquecidos de `nisearth.schemas` (`country_code`, `country`, `admin_area`, `keywords`, `technique`, `sensors`).

### Fixed
- Eliminadas las flechas nativas `▲`/`▼` y reducido/remetido el scrollbar de `#cases`, `#panel` y `.hz-card` dentro del radio de curvatura (`margin-block: 18px` en desktop, `18px 8px` en móvil) en `web/src/style.css`.

---

## [0.2.1] - 2026-12-08 · Eliminación de FOUC y arranque resiliente del Frontend

### Registro de Decisiones de Arquitectura (ADRs)

#### ADR-005 · Desacoplamiento del primer pintado respecto al grafo JS pesado y cortina de arranque resiliente (`#boot`)
- **Contexto:** En modo desarrollo (`vite`), `style.css` se inyectaba desde `src/main.ts` tras resolver módulos pesados (`globe.gl`/Three.js, `maplibre-gl`, `chart.js`), provocando ~500 ms de fogonazo blanco (FOUC), exposición de nodos `.hidden` y botones vacíos hasta completar `fetch('/data/index.json')`.
- **Decisión:** Declarar `<meta name="color-scheme" content="dark" />`, CSS crítico inline (`#05070d`, `.hidden`, `#boot`) y `<link rel="stylesheet" href="/src/style.css" />` directamente en `<head>`; hidratar los textos estáticos (`applyStatic()`) antes de cualquier `await`; y descubrir la interfaz (`body.app-ready`) tras el primer `requestAnimationFrame` posterior a `onGlobeReady`, acotado por un `setTimeout` de seguridad de 1200 ms y liberación en `main().catch(...)`.
- **Consecuencia:** Cero FOUC tanto en `vite` dev como en producción, textos estáticos presentes desde el arranque de `main()` y garantía de que la interfaz nunca queda bloqueada ante fallos de red, texturas o WebGL.

### Added
- Cortina de arranque espacial `#boot` con transición de opacidad controlada por `body.app-ready` y soporte para `prefers-reduced-motion: reduce` en `web/index.html`.
- Callback opcional `onReady?: () => void` en `GlobeView` (`web/src/globe.ts`), disparado en el primer `requestAnimationFrame` tras `onGlobeReady`.
- Temporizador de seguridad (`1200 ms`) y manejador `main().catch(...)` con `markAppReady()` en `web/src/main.ts` junto con validación `indexRes.ok` al cargar `/data/index.json`.

### Changed
- Enlace directo a `/src/style.css` y `<meta name="color-scheme" content="dark" />` con CSS crítico inline en `web/index.html`, eliminando `import './style.css'` de `web/src/main.ts`.
- Inicialización temprana de `document.documentElement.lang`, `applyStatic()` y selector `#lang` al comienzo de `main()`, antes del `await fetch('/data/index.json')`.

### Fixed
- Eliminado el fogonazo blanco inicial (FOUC), la exposición momentánea de contenedores `.hidden` y los botones sin texto durante la carga de módulos en `web/`.

---

## [0.2.0] - 2026-12-07 · Refactorización del Backend (`nisearth`)

### Registro de Decisiones de Arquitectura (ADRs)

#### ADR-001 · Arquitectura *Functional Core, Imperative Shell* en `pipeline/src/nisearth/`
- **Contexto:** El pipeline original mezclaba lógica matemática pura (filtro de Lee, mínimos cuadrados InSAR, media geométrica INFORM), llamadas de red (ASF, Overpass, Open-Meteo, WorldPop) y renderizado de imágenes dentro de scripts monolíticos de hasta 731 líneas (`08_insar.py`, `07_risk.py`). Además, al usar nombres numerados (`02_extract.py`, `03_process.py`), los scripts recurrían a `importlib` dinámicos y código copiado/pegado.
- **Decisión:** Extraer las matemáticas puras a `nisearth.core` (`geo`, `sar`, `insar`, `risk`) sin dependencias de red ni de disco, separar el I/O y la concurrencia en `nisearth.io` (`parallel`, `render`), centralizar la configuración en `nisearth.cases` / `paths` / `env`, y mantener `pipeline/config.py` y los scripts numerados como adaptadores finos retrocompatibles.
- **Consecuencia:** El núcleo científico es 100 % determinista y testeable con `pytest` en milisegundos sin acceso a internet ni credenciales Earthdata.

#### ADR-002 · Contratos tipados sin dependencias externas + barrera anti-fuga de secretos
- **Contexto:** Existían divergencias silenciosas entre los JSON generados por el pipeline y los tipos de la web (por ejemplo, `detrend: "x_dem"` en Venezuela o el subconjunto reducido `snczi_t100_limited` en Lorca), además de escritura directa no atómica y riesgo de serializar URLs con claves API en JSON públicos.
- **Decisión:** Implementar validación estricta en `nisearth.schemas` con Python 3.13 puro (sin añadir Pydantic ni dependencias extra, siguiendo el principio YAGNI) junto con `write_json_atomic()`, que escribe en archivo temporal, verifica con `find_leaked_secrets()` que no aparezcan valores de `EARTHDATA_TOKEN`, `EARTHDATA_PASSWORD` ni `FIRMS_MAP_KEY`, y reemplaza el fichero atómicamente.
- **Consecuencia:** Cualquier desviación de contrato o archivo referenciado ausente en `web/public/data/` se detecta antes de publicar mediante `nisearth validate`.

#### ADR-003 · Enriquecimiento retrocompatible de `index.json` para búsqueda instantánea en cliente
- **Contexto:** `web/public/data/index.json` solo contenía coordenadas, título, fecha y tipo, obligando al frontend a conocer de antemano países y provincias en ficheros estáticos (`content.ts`).
- **Decisión:** Añadir metadatos de búsqueda (`country_code`, `country` ES/EN, `admin_area`, `technique`, `sensors`, `keywords`) en `nisearth.cases` y generarlos automáticamente mediante `nisearth rebuild-index`, redondeando `center` a 4 decimales para eliminar ruido IEEE-754 (p. ej. `-0.13999999999999999`).
- **Consecuencia:** El futuro buscador del frontend podrá filtrar por país, región, técnica (`insar`/`backscatter`), sensor o palabra clave en memoria (< 1 ms) sin backend ni base de datos.

#### ADR-004 · Concurrencia acotada por hilos (`ThreadPoolExecutor`) y planificador DAG declarativo
- **Contexto:** Las extracciones remotas de HDF5 (`02_extract.py`, `08_insar.py`) descargaban cada fecha secuencialmente esperando latencia HTTP, y la ejecución completa del pipeline dependía de bucles `bash` manuales en un orden implícito.
- **Decisión:** Incorporar `nisearth.io.parallel.map_parallel` (por defecto `--workers 4`) para lecturas remotas concurrentes y crear el CLI `nisearth` (`plan`, `build`, `validate`, `rebuild-index`) que modela las dependencias `inputs -> outputs` entre ficheros y marcas temporales. Se mantiene el motor InSAR propio en NumPy por transparencia didáctica, documentando explícitamente frente a **MintPy** su alcance (encadenamiento directo de pares sin inversión SBAS redundante ni corrección troposférica 3D externa).
- **Consecuencia:** Extracción remota más rápida y ejecuciones incrementales reproducibles sin introducir orquestadores pesados como Airflow o Dagster.

---

### Added
- Empaquetado estándar en `pyproject.toml` (`nisearth==0.2.0`) con soporte para `uv`, `ruff`, `mypy` y `pytest`.
- Paquete `pipeline/src/nisearth/`:
  - `paths.py`, `env.py`, `cases.py`, `schemas.py`
  - `core/geo.py`, `core/sar.py`, `core/insar.py`, `core/risk.py`
  - `io/parallel.py`, `io/render.py`
  - `cli.py` y `__main__.py` (`python -m nisearth {validate,rebuild-index,plan,build}`)
- Suite de pruebas automatizadas en `pipeline/tests/` (`test_sar_core.py`, `test_insar_core.py`, `test_risk_core.py`, `test_contracts_and_cli.py`).
- Campos de búsqueda en `web/public/data/index.json` generados por `nisearth rebuild-index`.

### Changed
- `pipeline/config.py` pasa a ser una fachada ligera retrocompatible hacia `nisearth`.
- `pipeline/02_extract.py`, `pipeline/03_process.py`, `pipeline/08_insar.py` y `pipeline/s1_hyp3.py` delegan en `nisearth.core`, `nisearth.io` y `nisearth.schemas`, eliminando el uso de `importlib` sobre nombres numerados.
- Limpieza de `.gitignore` (eliminada la traza `.playwright-mcp/` y añadidas cachés de `pytest`, `mypy`, `ruff` y `*.egg-info`).

### Fixed
- Eliminado bloque `s1_dir` ejecutado dos veces y la función `s1_frames` duplicada en `pipeline/08_insar.py`.
- Corregido `KeyError` en `pipeline/make_mock.py` al procesar casos InSAR sin claves `track`/`pair` de nivel superior, y añadido `--out-dir` para pruebas aisladas sin sobreescribir datos reales.
- Filtrado del caso auxiliar `langtang` (`"published": False`) para evitar que aparezca por error en `web/public/data/index.json` al reprocesar con `08_insar.py`.

### Security
- Añadido `find_leaked_secrets()` en `write_json_atomic()` y en `validate_manifest_dict()` / `validate_watch_dict()` para impedir que `FIRMS_MAP_KEY`, `EARTHDATA_TOKEN` o `EARTHDATA_PASSWORD` se serialicen en artefactos JSON públicos.
