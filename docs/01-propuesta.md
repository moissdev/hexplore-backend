# Hexplore — Propuesta del proyecto (documento canónico)

> **Para Claude:** este documento define **qué** es Hexplore y **por qué** funciona así. Es la fuente de verdad del modelo del problema. El **cómo** se construye está en `02-tecnico.md`; las reglas de trabajo, en `03-flujo-de-trabajo.md`.
> - No inventes valores numéricos: todos los parámetros están en la sección 9 de este documento y en `02-tecnico.md`.
> - Si el código y este documento no coinciden, detente y pregunta antes de cambiar cualquiera de los dos.
> - Ante cualquier cambio de modelo, registra la decisión en `docs/DECISIONS.md` y actualiza este documento.

**Versión del documento:** 1.1 · **Materia:** Fundamentos de Inteligencia Artificial · **Autor:** Moisés Pérez Sánchez

---

## 1. Resumen en una frase

Hexplore es una aplicación web que genera un territorio sintético de 20 × 20 km y usa un **algoritmo genético (AG) de codificación real** para decidir **cuántos apiarios abrir, dónde ubicarlos y cuántas colmenas asignar a cada uno**, maximizando el beneficio neto de la producción de miel sin sobrecargar la floración ni exponer a las abejas a zonas de riesgo.

**Nombre:** *Hex* (celda hexagonal del panal) + *explore* (el AG explora configuraciones y las abejas exploran su entorno). En la interfaz, «Hex» y «plore» van en dos tonos de ámbar.

**Propósito del proyecto:** mostrar el comportamiento de un AG en un problema realista. No pretende predecir resultados económicos reales; los valores están basados en literatura y calibrados para que el modelo sea coherente.

## 2. Contexto

- México produjo 60 297 t de miel en 2025 (décimo lugar mundial); Yucatán es el principal estado productor.
- Las abejas pecorean (recolectan néctar y polen) alrededor de la colmena: la mayoría de los viajes ocurren a ~2 km, aunque pueden volar 10–14 km. Por eso la producción depende sobre todo de la vegetación cercana y los apiarios cercanos compiten por las mismas flores.
- La agricultura intensiva (con plaguicidas) es un riesgo para las colonias. Las normas de apicultura orgánica piden 3 km libres de plaguicidas sintéticos dentro de un radio de 6.4 km.
- El apicultor decide ubicación y número de colmenas de forma empírica. Demasiadas colmenas en una zona causan **sobrecarga** (cae la producción por colmena); demasiados apiarios elevan costos fijos.

## 3. Problemática

Dado un territorio con vegetación, cultivos, agua, caminos, zonas urbanas y zonas de riesgo, determinar **cuántos apiarios, dónde y con cuántas colmenas** para maximizar el beneficio sin sobrecarga, con mínima exposición a riesgo y respetando zonas prohibidas.

Dificultades:
1. **Decisiones acopladas:** número, ubicación y tamaño de apiarios dependen entre sí.
2. **Rendimientos decrecientes:** la floración por zona es limitada; más colmenas producen más solo hasta saturar.
3. **Objetivos en conflicto:** la mejor floración puede estar junto a zonas de riesgo o lejos de caminos; concentrar colmenas causa competencia.

**Base teórica:** variante del *problema de localización de instalaciones con costo fijo* (facility location problem), aplicada a un escenario poco explorado (apicultura con producción limitada por floración y riesgos ambientales).

## 4. Territorio (mapa)

- Territorio de **20 × 20 km**, generado proceduralmente a partir de una **semilla** (entero).
- **Doble resolución:**
  - **Cuadrícula fina (visual):** 200 × 200 celdas de 100 m. Se genera y se dibuja a esta resolución.
  - **Cuadrícula de evaluación:** 100 × 100 celdas de 200 m. Cada celda agrupa 2 × 2 celdas finas. La función de aptitud trabaja **solo** sobre esta cuadrícula.
- **Sistema de coordenadas:** origen en la esquina superior izquierda; `x` crece hacia el este (derecha), `y` crece hacia el sur (abajo); unidades en metros; `x, y ∈ [0, 20000)`.
- El mapa se genera **una vez** antes de evolucionar; es parte de la base de conocimiento y **no cambia durante la evolución**.

### 4.1 Catálogo de zonas

| Código | Clave | Etiqueta | Potencial melífero `p` | Riesgo `r` | ¿Prohibida? |
|---|---|---|---|---|---|
| 0 | `selva` | Vegetación nativa | 1.0 | 0 | No |
| 1 | `matorral` | Matorral | 0.6 | 0 | No |
| 2 | `cultivo_bajo` | Cultivo de bajo insumo | 0.5 | 0 | No |
| 3 | `intensiva` | Agricultura intensiva | 0.7 | 1 | No (exposición máxima) |
| 4 | `pastizal` | Pastizal | 0.2 | 0 | No |
| 5 | `urbana` | Zona urbana | 0.1 | 0 | Sí |
| 6 | `agua` | Cuerpo de agua | 0.0 | 0 | Sí |
| 7 | `camino` | Camino | 0.0 | 0 | Sí |

- **Franja de amortiguamiento:** celdas (no intensivas) a ≤ 1 000 m de agricultura intensiva tienen `r = 0.5`.
- **Distancia de seguridad:** celdas a < 500 m de zona urbana también están **prohibidas** para apiarios.
- La agricultura intensiva tiene potencial alto (0.7) a propósito: es atractiva para producir miel pero expone a las colonias. Es el conflicto central del modelo.

### 4.2 Proporciones del generador

| Zona | Rango válido (% del mapa) |
|---|---|
| Vegetación nativa | 35–45 |
| Matorral | 10–20 |
| Pastizal | 10–20 |
| Cultivos (de ellos, 30–50 % intensivos) | 15–25 |
| Agua | 2–5 |
| Urbana | 2–5 |
| Caminos | Los necesarios para conectar poblados |

## 5. Variables de decisión (cromosoma)

Codificación real con **ranuras**. Máximo `N_MAX = 12` ranuras; cada una tiene 3 genes reales → cromosoma de **36 genes**:

```
[x_1, y_1, colmenas_1,  x_2, y_2, colmenas_2,  …,  x_12, y_12, colmenas_12]
```

| Variable | Significado | Dominio |
|---|---|---|
| `x_i` | Coordenada este del apiario (m) | [0, 20000) |
| `y_i` | Coordenada sur del apiario (m) | [0, 20000) |
| `colmenas_i` | Colmenas del apiario (real; se redondea al evaluar) | [0, 60] |

- Una ranura está **activa** si `round(colmenas_i) ≥ 1`. Si vale 0 está **inactiva**: no produce, no cuesta y no se dibuja (conserva su posición por si una mutación la reactiva).
- **Derivados (no controlados directamente):** número de apiarios activos, total de colmenas, celda de evaluación de cada apiario (`floor(coord / 200)`).

## 6. Modelo de producción

Notación (sobre la cuadrícula de evaluación):
- `A`: apiarios activos; `n_i`: colmenas del apiario `i`.
- `p_c`: potencial de la celda `c`; `K_c = p_c · K_MAX`: miel aprovechable de la celda por temporada (kg).
- `d_ic`: distancia entre el centro de la celda del apiario `i` y el centro de la celda `c` (m).
- `w(d) = exp(−d/λ)` si `d ≤ R`, si no `0`, con `λ = 2000 m`, `R = 6000 m`.
- `q`: producción potencial de una colmena sin limitación de floración (kg).

Pasos:
1. **Reparto del esfuerzo de pecoreo:** `e_ic = w(d_ic)·p_c / Σ_c' w(d_ic')·p_c'`; demanda `D_ic = n_i · q · e_ic`.
2. **Saturación:** `T_c = Σ_i D_ic`; entregado `P_ic = D_ic · min(1, K_c / T_c)`.
3. **Miel total:** `M = Σ_i Σ_c P_ic`.

Consecuencia: la competencia y la saturación **emergen del modelo**; no son penalizaciones artificiales. Las abejas no pecorean fuera del mapa.

## 7. Variables a optimizar

| Variable | Definición | Unidad | Rango |
|---|---|---|---|
| `beneficio_neto` | `v·M − F·|A| − c_col·Σ n_i` | MXN/temporada | real |
| `exposicion` | `Σ P_ic·r_c / M` (0 si `M = 0`) | fracción | [0, 1] |
| `distancia_acceso` | Promedio, sobre apiarios activos, de la distancia de su celda al camino más cercano | m | ≥ 0 |
| `competencia` | `Σ_{c: k_c ≥ 2} max(0, T_c − K_c) / Σ_c T_c` (`k_c` = nº de apiarios con `D_ic > 0` en `c`) | fracción | [0, 1] |
| `sobrecarga` | `Σ_c max(0, T_c − K_c) / Σ_c T_c` | fracción | [0, 1] |

Siempre `competencia ≤ sobrecarga`. El número de apiarios y colmenas **no** se optimiza por separado: se minimiza de forma natural dentro del beneficio neto (un apiario o colmena de más cuesta y, si la floración está saturada, no produce).

## 8. Objetivos, restricciones y aptitud

### 8.1 Objetivos

| # | Objetivo | Sentido |
|---|---|---|
| O1 | `beneficio_neto` | Maximizar |
| O2 | `exposicion` | Minimizar |
| O3 | `distancia_acceso` | Minimizar (referencia `d_ref = 2000 m`) |
| O4 | `competencia` | Minimizar |

### 8.2 Restricciones (se manejan con reglas de Deb)

| # | Restricción | Cumplimiento |
|---|---|---|
| R1 | Zonas prohibidas | Ningún apiario activo en celda prohibida (agua, camino, urbana o a < 500 m de urbana) |
| R2 | Sobrecarga máxima | `sobrecarga ≤ S_MAX = 0.20` (cada colmena obtiene en promedio ≥ 80 % de su potencial) |

`violacion = (nº de apiarios activos en celda prohibida) + max(0, sobrecarga − S_MAX) / S_MAX`. Un individuo es **factible** si `violacion = 0`.

### 8.3 Aptitud (maximizar)

```
aptitud = w_b · max(0, beneficio_neto) / B_alc
        + w_e · (1 − exposicion)
        + w_a · (1 − min(1, distancia_acceso / d_ref))
        + w_c · (1 − competencia)
```

- Pesos: `w_b = 0.55`, `w_e = 0.20`, `w_a = 0.15`, `w_c = 0.10`.
- `B_alc`: **beneficio alcanzable estimado del mapa** (D22). Se calcula una vez por mapa con una búsqueda voraz que solo maximiza el beneficio respetando las restricciones (ver `02-tecnico.md` §5.5). Normaliza el beneficio a una escala comparable con los demás términos; el término **no** se recorta, así que una solución que supere la estimación obtiene más de `w_b` por beneficio. Si ningún apiario es rentable en el mapa, se usa `B_ref = Σ_c K_c · (v − c_col / q)` (beneficio potencial de toda la floración), y el término de beneficio vale 0.
- Antes se usaba `B_ref` como normalizador (D6), pero es ~5 veces el beneficio alcanzable: el término de beneficio quedaba en ≤ 0.11 y dominaban los términos secundarios, de modo que un solo apiario pequeño junto a un camino superaba a soluciones con 3–5 veces más beneficio (D22).
- **Regla:** si no hay apiarios activos, `aptitud = 0`. Evita que una solución vacía obtenga puntos por «no exponer» ni «no competir».

### 8.4 Comparación de individuos (reglas de Deb)

1. Factible gana a infactible.
2. Entre infactibles, gana el de menor `violacion`.
3. Entre factibles, gana el de mayor `aptitud`.

Estas reglas se usan en el torneo de selección y para ordenar la población.

## 9. Parámetros canónicos y su fundamento

### 9.1 Visibles al usuario (solo lectura en la interfaz)

| Etiqueta en la interfaz | Símbolo | Valor | Texto de ayuda | Fundamento |
|---|---|---|---|---|
| Precio de la miel (MXN/kg) | `v` | 50 | Precio de venta a granel | Productor: 50.45–65 MXN/kg en Aguascalientes (2018), 50–55 en Jalisco; Yucatán 2025 cayó a 28–35 por crisis. Se usa un valor sin crisis |
| Costo por colmena (MXN/temporada) | `c_col` | 850 | Manejo, alimentación y medicamentos | ~421 MXN (7 estados, 2007-08) y ~543 MXN (Motul, Yuc., 2017), ajustados por inflación de forma aproximada |
| Costo por apiario (MXN/temporada) | `F` | 5 000 | Terreno, instalación y traslados | Costos fijos de ~3 557 y ~2 490 MXN por apiario, más traslados, ajustados por inflación → 3 700–7 100 |
| Producción máxima por colmena (kg) | `q` | 30 | Si la floración no la limita | Promedios reales 25.4 kg (Ags., 2018) y 29.1 kg (7 estados); el potencial va ligeramente arriba |
| Miel disponible por hectárea (kg) | `K_MAX` | 0.15 kg/ha (= 0.6 kg por celda de 200 m) | En vegetación de máximo potencial | Calibrado por resultados (ver 9.3) |
| Distancia típica de pecoreo (km) | `λ` | 2 | Donde ocurre la mayoría de los vuelos | Mayoría de viajes a ~2 km |
| Distancia máxima de pecoreo (km) | `R` | 6 | Más allá, no se cuenta aporte | Coherente con el radio de 6.4 km de normas orgánicas |

### 9.2 Internos

| Parámetro | Valor |
|---|---|
| Distancia de seguridad a zona urbana | 500 m |
| Franja de amortiguamiento de riesgo | 1 000 m |
| Sobrecarga máxima `S_MAX` | 0.20 |
| Distancia de referencia de acceso `d_ref` | 2 000 m |
| Pesos `w_b, w_e, w_a, w_c` | 0.55, 0.20, 0.15, 0.10 |
| Máximo de apiarios `N_MAX` | 12 |
| Máximo de colmenas por apiario `C_MAX` | 60 |
| Parámetros del AG | Ver `02-tecnico.md`, sección 5 |

### 9.3 Relaciones que hacen interesante el modelo (no romperlas)

- **Umbral de rentabilidad:** `c_col / v = 17 kg` = 57 % del potencial → agregar colmenas a zona saturada deja de convenir.
- **Peso del costo fijo:** `F / c_col ≈ 6` colmenas → no conviene abrir apiarios pequeños ni en zonas pobres.
- **Comportamiento verificado** (simulación preliminar, un apiario aislado en zona homogénea):

| Zona (potencial) | Colmenas óptimas | Miel/colmena | Sobrecarga | Beneficio neto |
|---|---|---|---|---|
| Selva (1.0) | 34 | 25.3 kg | 0.16 | 9 171 MXN |
| Intensiva (0.7) | 24 | 25.3 kg | 0.16 | 4 919 MXN |
| Matorral (0.6) | 21 | 25.1 kg | 0.16 | 3 497 MXN |
| Cultivo bajo insumo (0.5) | 17 | 25.3 kg | 0.16 | 2 086 MXN |
| Pastizal (0.2) | ninguna (no rentable) | — | — | −2 168 MXN en el mejor caso |

- **Competencia:** dos apiarios de 30 colmenas en selva separados 2 km → 1 147 MXN y sobrecarga 0.31; a 4 km → 6 462 MXN y 0.25; a 6 km → 13 768 MXN y 0.17 (solo este es factible).
- El modelo reproduce órdenes de magnitud reales: ~25 kg por colmena (25.4 kg en Ags.) y apiarios de 17–34 colmenas (promedios reales de 20.7 y 25.7 colmenas por apiario).

> Estas cifras sirven como **pruebas de calibración** (ver `02-tecnico.md`, sección 8). Si un cambio en el código las altera, es un cambio de modelo, no un detalle.

## 10. Entradas y salidas

**Entrada única del usuario:** la **semilla del mapa** (entero). Fija el mapa **y** el azar del AG: misma semilla → mismo mapa y mismo resultado.

**Salidas:**
1. Mapa del territorio con zonas, apiarios (con número de colmenas y radio de 2 km) y capa alternativa de calor de pecoreo.
2. Indicadores globales de la solución: aptitud, beneficio neto, miel total, apiarios activos, total de colmenas, exposición, distancia de acceso, competencia, sobrecarga.
3. Ficha por apiario: ubicación, colmenas, miel, exposición, distancia a camino, porcentaje de celdas compartidas.
4. Gráficas de evolución: aptitud mejor/promedio/peor por generación; proporción de factibles.
5. **Tres mejores configuraciones distintas** (se descarta una configuración casi idéntica a otra ya elegida: mismo número de apiarios y cada apiario a < 1 km de su equivalente).
6. Reproducción animada de la evolución (pausar, avanzar, retroceder).

## 11. Evaluación experimental (se ejecuta localmente, no en producción)

- **Mapas:** 10 semillas fijas (1001–1010).
- **Corridas:** 30 por mapa; en modo experimental la semilla del AG varía por corrida.
- **Referencias** con el mismo presupuesto de 30 000 evaluaciones: búsqueda aleatoria y heurística voraz.
- **Métricas:** aptitud final (media y desviación estándar), % de corridas factibles, generación en que se alcanza el 95 % de la aptitud final, apiarios y colmenas de la mejor solución.
- **Criterio de éxito:** el AG supera a la búsqueda aleatoria en todos los mapas y iguala o supera a la voraz en la mayoría.
- **Análisis adicional:** perfiles de pesos («prioridad producción», «prioridad bienestar de las colonias»).

## 12. Fuera de alcance (no implementar sin decisión explícita)

- Calendario mensual de floración (se modela una sola temporada).
- Relieve y viento en el pecoreo (se modela radialmente).
- Importación de mapas reales de INEGI.
- Servicio de polinización de cultivos.
- Configuración de parámetros por el usuario (solo la semilla).
- Modelo de contraste, cuentas de usuario o base de datos.

## 13. Glosario mínimo

- **Apiario:** conjunto de colmenas en un mismo sitio.
- **Pecoreo:** recolección de néctar y polen por las abejas.
- **Sobrecarga:** demanda de pecoreo que la floración no alcanza a cubrir.
- **Reglas de Deb:** criterio de comparación que prioriza la factibilidad sobre la aptitud (Deb, 2000).
- **Ranura:** posición fija del cromosoma que puede representar un apiario activo o inactivo.

## 14. Fuentes principales

- BM Editores (2026), producción de miel 2025; Por Esto (2025–2026), producción y precios en Yucatán; Diario de Yucatán (2025), precios.
- Johnson, L. E., Virginia Tech (tesis): distancias de pecoreo y normas orgánicas. Frontiers in Ecology and Evolution (2015): distancias máximas.
- Zavala Beltrán et al. (2021), *Rev. Mex. Cienc. Pecu.* 12(2): rentabilidad apícola en Aguascalientes.
- Magaña y Leyva (2011), *Contaduría y Administración* 235: costos de producción apícola en México.
- Costos y rentabilidad de la apicultura en el Litoral Centro de Yucatán (2017).
- Deb, K. (2000). *An efficient constraint handling method for genetic algorithms.*
