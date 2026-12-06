# Resultados experimentales — Hexplore

- Fecha: 2026-12-06
- `ENGINE_VERSION`: 1.0.0
- Mapas: 10 (1001–1010)
- Corridas por método y mapa: 30 (voraz: 1, determinista)
- Presupuesto: 30 000 evaluaciones
- Máquina: Linux x86_64, 2 núcleos, Python 3.12.3, 2 procesos
- Tiempo total: 40.6 min

Generado por `scripts/run_experiments.py` (`02-tecnico.md` §9; `01-propuesta.md` §11; D60). La aptitud de los tres métodos se normaliza con el mismo `B_alc` de cada mapa. El AG usa los criterios de paro de producción más el tope de evaluaciones y sin el límite de 25 s; la voraz es determinista y se ejecuta una vez por mapa.

## Criterio de éxito

- El AG supera a la búsqueda aleatoria (media mayor y Mann–Whitney unilateral, p < 0.05) en **10 de 10** mapas.
- La media del AG iguala o supera a la voraz en **10 de 10** mapas.
- Veredicto: **cumplido** (aleatoria en todos los mapas y voraz en la mayoría).
- Corridas infactibles: ninguna.

## Resumen global

| Método | Corridas | Factibles | Aptitud (media ± desv.) | Beneficio medio (MXN) | Apiarios | Colmenas | Evaluaciones | Gen. al 95 % | Tiempo por corrida (s) |
|---|---|---|---|---|---|---|---|---|---|
| AG | 300 | 100.0 % | 0.8362 ± 0.0283 | 19 129 | 4.3 | 91.5 | 15 648 | 41.8 | 5.1 |
| Aleatoria | 300 | 100.0 % | 0.6407 ± 0.0343 | 12 536 | 3.6 | 72.7 | 30 000 | — | 11.1 |
| Voraz | 10 | 100.0 % | 0.7745 ± 0.0632 | 16 876 | 4.5 | 91.0 | 3 097 | — | 0.5 |

## Aptitud por mapa

| Mapa | AG (media ± desv.) | AG máx. | AG factibles | Aleatoria (media ± desv.) | Voraz | p (AG > aleatoria) | AG ≥ voraz (corridas) | Gen. al 95 % (AG) |
|---|---|---|---|---|---|---|---|---|
| 1001 | 0.8237 ± 0.0133 | 0.8602 | 100.0 % | 0.6030 ± 0.0266 | 0.6886 | < 0.0001 | 100.0 % | 45.2 |
| 1002 | 0.8044 ± 0.0299 | 0.8826 | 100.0 % | 0.6270 ± 0.0227 | 0.7726 | < 0.0001 | 93.3 % | 37.5 |
| 1003 | 0.8826 ± 0.0085 | 0.9138 | 100.0 % | 0.6865 ± 0.0262 | 0.8514 | < 0.0001 | 100.0 % | 36.8 |
| 1004 | 0.8463 ± 0.0211 | 0.8999 | 100.0 % | 0.6608 ± 0.0196 | 0.8118 | < 0.0001 | 100.0 % | 37.3 |
| 1005 | 0.8111 ± 0.0097 | 0.8187 | 100.0 % | 0.6113 ± 0.0183 | 0.7757 | < 0.0001 | 96.7 % | 34.0 |
| 1006 | 0.8337 ± 0.0165 | 0.8588 | 100.0 % | 0.6526 ± 0.0230 | 0.8217 | < 0.0001 | 80.0 % | 43.5 |
| 1007 | 0.8286 ± 0.0265 | 0.8948 | 100.0 % | 0.6336 ± 0.0254 | 0.6711 | < 0.0001 | 100.0 % | 32.8 |
| 1008 | 0.8494 ± 0.0116 | 0.8734 | 100.0 % | 0.6341 ± 0.0225 | 0.8198 | < 0.0001 | 100.0 % | 51.3 |
| 1009 | 0.8360 ± 0.0279 | 0.8771 | 100.0 % | 0.6324 ± 0.0270 | 0.7107 | < 0.0001 | 100.0 % | 66.7 |
| 1010 | 0.8459 ± 0.0116 | 0.8678 | 100.0 % | 0.6655 ± 0.0313 | 0.8214 | < 0.0001 | 90.0 % | 32.4 |

## Mejor solución por mapa (medias de las corridas)

| Mapa | AG: apiarios / colmenas | Aleatoria: apiarios / colmenas | Voraz: apiarios / colmenas | AG: beneficio (MXN) | Voraz: beneficio (MXN) |
|---|---|---|---|---|---|
| 1001 | 4.2 / 93.1 | 3.6 / 71.6 | 5.0 / 100.0 | 19 594 | 15 161 |
| 1002 | 4.5 / 90.8 | 3.8 / 74.3 | 5.0 / 95.0 | 18 074 | 17 325 |
| 1003 | 4.2 / 91.6 | 3.6 / 76.0 | 4.0 / 90.0 | 20 269 | 19 426 |
| 1004 | 4.2 / 87.7 | 3.7 / 74.1 | 5.0 / 100.0 | 18 590 | 17 547 |
| 1005 | 4.2 / 91.7 | 3.5 / 71.4 | 5.0 / 95.0 | 18 689 | 17 515 |
| 1006 | 4.5 / 90.8 | 3.5 / 69.5 | 5.0 / 100.0 | 18 371 | 18 048 |
| 1007 | 4.4 / 90.1 | 3.6 / 72.6 | 3.0 / 60.0 | 18 560 | 10 258 |
| 1008 | 4.4 / 94.6 | 3.3 / 68.4 | 4.0 / 85.0 | 20 521 | 19 464 |
| 1009 | 4.9 / 96.0 | 3.8 / 74.6 | 5.0 / 100.0 | 19 273 | 15 480 |
| 1010 | 4.1 / 88.4 | 3.8 / 74.8 | 4.0 / 85.0 | 19 346 | 18 532 |
