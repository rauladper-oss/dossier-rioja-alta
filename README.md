# Empresas Rioja Alta · CEIS-Rioja

App de visitas de prevención (parques de Nájera y Haro). Datos en `tools/inventario.json`; se genera `data.js` con `python3 tools/build_data.py`.

## Cómo está montada (28 dic 2026)

- `index.html`: inicio, fichas, viento y zonas, y croquis de empresas, colegios y mayores. Lee `datos.json` y `croquis-1..8.json`.
- `empresas.html`: la app anterior de empresas (con `app.js`, `data.js`…). Pone revisión, planos, guía y foto aérea.
- `centros.html`: copia de la app de colegios y mayores. Pone sus revisiones y su guía.
- `datos.json` y los croquis se generan a partir de `data.js`, `croquis.json` y la app de centros con los guiones de `tools/nueva` (guardados tal como se usaron; las rutas de carpeta hay que ajustarlas). **Si cambian los datos o los croquis, hay que volver a generarlos.**
- Al publicar cambios, sube el número de versión de `sw.js`.
- La versión anterior completa está en el historial de git.

- `mas.js` (28 dic 2026): empresas añadidas de los demás pueblos. Sale de `tools/ampliacion/lista.py`; los croquis vienen del Catastro.
