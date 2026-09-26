# HydroBox — Estado actual

Actualizado: **2026-09-25**. Leer junto con `AGENTS.md`; Git y código real
tienen prioridad.

## Repositorios y protección

| Repo / rama | Publicado | Último bloque local | Estado local |
|---|---|---|---|
| Desktop `feature/db-v2` | `dcf0901` | `08eba23` + este checkpoint | HD-017 implementado; publicación/CI pendientes |
| Web `feature-valencia` | `9c40e73` | `0a36aa3` | Gate legacy default-off probado; CI remota pendiente |
| Mobile `feature-valencia` | `676112f` | `3f64c67` | cleartext/pins/Dependabot listos; CI remota pendiente |

Cambios locales del usuario en Web que deben preservarse y nunca incluirse:

- borrado `public/build/assets/app-CBXlD_rK.css`;
- modificación `public/build/manifest.json`;
- nuevo `public/build/assets/app-BQgwC3io.css`.

`../Firmware/` y `../Legacy-Reference/` siguen **READ-ONLY**. No hubo deployment,
secretos, hardware real ni migración sobre DB persistente. Todos los commits
HD-017 siguen locales y **NO se hizo push**.

## Fase y subfase exactas

- Última fase cerrada: **Fase 26 / HD-016 — Alertas y notificaciones**, publicada.
- Fase actual: **Fase 27 / HD-017 — Seguridad integral**.
- Estado: **IMPLEMENTACIÓN COMPLETA LOCALMENTE / PUBLICACIÓN Y CI PENDIENTES**.
- Gate `SEC-001`/`SEC-002`: **ACEPTADO Y MITIGADO LOCALMENTE** mediante
  `DEC-073`; el retiro definitivo del código continúa gated por evidencia de
  cero consumidores.
- Fase siguiente tras cierre/publicación/CI: **Fase 28 / HD-018 — Cámara**.

## HD-017 implementado localmente

### Desktop/Edge coordinador

- `8c78b60`: threat model, riesgos `SEC-001`–`SEC-012` y decisiones 072/073.
- `5569b23`: intent limiter Desktop (5 fallos/5 min, bloqueo 15 min), logging
  de auth redactado, permisos Edge productivos `0700`/`0600`, rechazo de
  symlinks/permisos amplios, SQLite sidecars privados, SHA pins y Dependabot.
- `2cc1bf3`: `SECURITY_OPERATIONS.md`, matriz de riesgos/controles, incidentes,
  rotación y backup/restore documentados. Operación real sigue gated.

### Web/API

- `56e40c0`: utilities autenticadas/acotadas, rate limits v1 por riesgo,
  security headers y baseline productivo fail-closed.
- `38ab0af`: Composer/npm audit en cero, CI Web, actions por SHA y Dependabot.
- `0a36aa3`: `/api/*` legacy y `chatify/api/*` quedan default-off con opt-in
  temporal de rollback; API v1 y Chatify Web autenticado permanecen activos.
- Los artefactos Vite del usuario quedaron fuera de los tres commits Web.

### Mobile

- `3f64c67`: `usesCleartextTraffic=false`, test de backup/transport, actions por
  SHA, Dependabot y documentación. No existe JDK local; requiere CI al publicar.

## Verificación confirmada

- Web: **195 passed / 2,255 assertions**; gate/rollback **12/12**; Composer audit
  **0 advisories**; npm audit **0 vulnerabilities**; build Vite temporal OK.
- Edge: **154 tests** (**150 pass + 4 skips explícitos**) y compileall.
- Desktop seguridad/logging: **12/12**; Edge focal permisos/transports/store:
  **29/29**; `pip check` y compileall pasan.
- Core v6 aislado: fresh install, **39/39** integridad, cleanup y upgrades
  v2→v3→v4→v5→v6; todos los contenedores temporales se eliminaron.
- La suite Desktop global contra la DB local falló solo porque esa DB no tiene
  tablas Core v5/v6. Un intento con DB inaccesible confirmó que los tests de
  repository no se omiten sin DB. No se alteró la DB local ni se interpreta como
  regresión/corrupción; el baseline SQL aislado sí quedó verde.
- Mobile local: manifest XML validado. Gradle no se ejecutó por ausencia de JDK;
  `testDebugUnitTest`, lint y assemble deben confirmarse en CI tras push.

## Riesgos y pendientes

- `SEC-001`/`SEC-002` **MITIGATED LOCALLY:** el arranque normal no registra
  rutas Mobile legacy ni Chatify API. Los flags de rollback son explícitos y
  default `false`; no se borró código, tablas ni procedures.
- Riesgo residual: no existe telemetría operacional que descarte clientes
  externos/versiones Mobile antiguas. Por ello el código legacy se conserva y
  su eliminación definitiva no está autorizada todavía.
- Dependabot security alerts debe habilitarlo manualmente un owner si GitHub no
  lo activa; vulnerability scan Desktop/Mobile y CI Linux/Android siguen
  pendientes de publicación.
- Broker/PKI/servidor universidad/Jetson/HIL/cámara, restore drill y revocación
  reales continúan **GATED**.

## Siguiente acción EXACTA

1. Revisar y commitear este checkpoint canónico.
2. Solicitar autorización de push para Desktop (`8c78b60`…checkpoint), Web
   (`56e40c0`…`0a36aa3`) y Mobile (`3f64c67`).
3. Verificar CI Web/Mobile/Desktop, corregir solo regresiones propias y registrar
   runs/hashes finales.
4. Cerrar Desktop #22 / HD-017 solo cuando la CI pase; después continuar
   automáticamente con Fase 28 / HD-018 Cámara.
