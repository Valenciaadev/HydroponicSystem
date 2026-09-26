# HydroBox — Estado actual

Actualizado: **2026-09-25**. Leer junto con `AGENTS.md`; Git y código real
tienen prioridad.

## Repositorios y protección

| Repo / rama | Publicado | Último bloque local | Estado local |
|---|---|---|---|
| Desktop `feature/db-v2` | `dcf0901` | `2cc1bf3` | HD-017 threat model + Desktop/Edge/runbook listos; continuidad pendiente |
| Web `feature-valencia` | `9c40e73` | `38ab0af` | Slice A Web + CI/audits listos; CI remota pendiente |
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
- Estado: **SLICES COMPATIBLES IMPLEMENTADOS Y PROBADOS LOCALMENTE / HARD GATE**.
- Gate: resolver `SEC-001` y `SEC-002` (`DEC-073`) antes de cerrar HD-017.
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
- Los artefactos Vite del usuario quedaron fuera de ambos commits.

### Mobile

- `3f64c67`: `usesCleartextTraffic=false`, test de backup/transport, actions por
  SHA, Dependabot y documentación. No existe JDK local; requiere CI al publicar.

## Verificación confirmada

- Web: **193 passed / 2,236 assertions**; seguridad **12/12**; Composer audit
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

- `SEC-001` **Critical:** `/api/*` legacy conserva login, lecturas y mutaciones
  anónimas. Mobile actual usa exclusivamente v1, pero no existe telemetría que
  descarte clientes externos/versiones antiguas.
- `SEC-002` **Critical:** Chatify Web usa rutas `web+auth`, pero su API separada
  continúa registrada solo con middleware `api`; no se encontró consumidor
  interno activo de esa API.
- Recomendación pendiente de aceptación: deshabilitar por defecto ambas
  superficies, mantener un opt-in explícito y temporal de rollback, y conservar
  Chatify Web autenticado. Es un cambio incompatible y requiere HARD GATE.
- Dependabot security alerts debe habilitarlo manualmente un owner si GitHub no
  lo activa; vulnerability scan Desktop/Mobile y CI Linux/Android siguen
  pendientes de publicación.
- Broker/PKI/servidor universidad/Jetson/HIL/cámara, restore drill y revocación
  reales continúan **GATED**.

## Siguiente acción EXACTA

1. Obtener decisión sobre `SEC-001`/`SEC-002`: aceptar o rechazar el default-off
   con opt-in de rollback para API legacy y Chatify API.
2. Si se acepta, implementar flags fail-closed, tests negativos, route-list y
   actualizar `DEC-073` a Accepted sin retirar código/DB todavía.
3. Revisar y commitear esta continuidad; solicitar autorización de push para los
   tres repositorios y verificar CI Web/Mobile/Desktop.
4. Cerrar HD-017 solo si las superficies Critical quedan mitigadas y la CI pasa;
   después continuar automáticamente con HD-018.
