# Registro de decisiones

Copia idéntica en `docs/` de ambos repositorios. D1–D12 provienen de `02-tecnico.md` §13.

## D1 · Ejecución completa + reproducción (sin streaming)
- Razón: corrida corta; permite pausar y retroceder al presentar; funciona en cualquier hosting; habilita caché.

## D2 · Doble resolución (100 m visual, 200 m evaluación)
- Razón: contornos detallados sin cuadruplicar el costo (≈5 s frente a ≈18 s medidos).

## D3 · Proporciones por cuantiles
- Razón: cualquier semilla respeta exactamente las proporciones.

## D4 · Semilla única deriva mapa y AG
- Razón: reproducibilidad total; facilita demostración y pruebas.

## D5 · Reglas de Deb + aptitud ponderada
- Razón: la prioridad de la factibilidad no depende de los pesos.

## D6 · `B_ref` = beneficio potencial del mapa
- Razón: escala el beneficio a un rango comparable con los demás términos (con `v·ΣK` el beneficio quedaba en ~0.16 y los términos secundarios dominaban).

## D7 · Aptitud 0 sin apiarios activos
- Razón: evita premiar la solución vacía.

## D8 · Motor puro separado de la API
- Razón: pruebas sencillas y experimentos locales.

## D9 · Dos proyectos Vercel + rewrites
- Razón: mismo origen sin CORS.

## D10 · Sin base de datos
- Razón: el resultado depende solo de la semilla.

## D11 · Dos repositorios (backend y frontend)
- Razón: separación clara de sesiones y despliegues; el contrato de la API es la única dependencia entre ambos.

## D12 · El frontend obtiene `ENGINE_VERSION` de la API
- Razón: actualizar el motor no exige cambios en el frontend.

## D13 · 2026-12-03 · `uvicorn` como dependencia de desarrollo
- Contexto: `02-tecnico.md` §3.3 y `CLAUDE.md` usan `uvicorn app:app --reload --port 8000` para el servidor local, pero §1 no lista `uvicorn` entre las dependencias de desarrollo.
- Decisión: agregar `uvicorn` a `requirements-dev.txt` (solo desarrollo; Vercel no lo necesita).
- Alternativas: `fastapi[standard]` (arrastra más paquetes de los necesarios); no incluirlo (el comando documentado no funcionaría tras `pip install -r requirements-dev.txt`).
- Impacto: `requirements-dev.txt`; `02-tecnico.md` §1 debe agregar `uvicorn` a «Dependencias de desarrollo» (v1.1). Sin cambios de contrato ni de constantes.
- Aprobada por: Moisés.
