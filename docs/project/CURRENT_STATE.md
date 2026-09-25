# HydroBox — Estado actual

Actualizado: **2026-09-25**. Leer junto con `AGENTS.md`; Git y código real
tienen prioridad.

## Repositorios y protección

| Repo | Rama | HEAD/local | Origin confirmado | Estado |
|---|---|---|---|---|
| Desktop — `Valenciaadev/HydroponicSystem` | `feature/db-v2` | `7ec4818` + este checkpoint documental | `422529e` | HD-016 implementado localmente |
| Web — `Luisgabrielmancillas/HydroBoxWeb` | `feature-valencia` | `25f7e41` | `4c2e5bc` | API/contrato HD-016 implementados localmente |
| Mobile — `Alexis-Dev3loper/HydroBox` | `feature-valencia` | `0c8f450` | `0fa9ccd` | consumidor/pantalla HD-016 implementados; CI Android pendiente |

Cambios locales que deben preservarse en Web y nunca incluirse por accidente:

- borrado `public/build/assets/app-CBXlD_rK.css`;
- modificación `public/build/manifest.json`;
- archivo nuevo `public/build/assets/app-BQgwC3io.css`.

Desktop y Mobile están limpios antes de este checkpoint. `../Firmware/` y
`../Legacy-Reference/` siguen **READ-ONLY**. No hubo deployment, secretos,
hardware real ni migración sobre DB persistente.

## Fase y subfase exactas

- Últimas fases publicadas: HD-014 UX hardware y HD-015 observabilidad.
- Fase actual: **Fase 26 / HD-016 — Alertas y notificaciones**.
- Estado: **IMPLEMENTACIÓN CROSS-REPO COMPLETA LOCALMENTE / PUBLICACIÓN Y CI
  PENDIENTES**.
- Desktop #21 y Mobile #8 permanecen abiertos hasta verificar los commits
  publicados. WB-008 sustituirá posteriormente la UX Web legacy; no bloquea la
  API durable ni el consumidor Mobile de HD-016.

## Implementado en HD-016

### Desktop/Core v6

- `0adcd2b`: Core schema v6 agrega `alerts`, `alert_events`,
  `alert_acknowledgements` y `alert_notification_attempts`, migration 006,
  lifecycle/dedupe/inmutabilidad y upgrade v5→v6.
- `6625d55`: política/repository/service para out-of-range, nivel de agua
  crítico, stale, Edge/Arduino/actuador offline, command timeout y fallos de
  dosing/Automation. Ausencia inicial y `unknown` no fabrican alertas; cero es
  dato real; cooldown inicial 300 s.
- `b0545ab`: productor periódico y `AlertView` con lista, estados, estadísticas
  y ACK para Administrator/Operator, sin modales automáticos.
- `7ec4818`: separa namespaces de identidad. Desktop usa `core_user` con FK
  Core; Web usa `api_user` + `api_uuid` sin fingir un ID Core.

ACK humano es idempotente, no resuelve el incidente y nunca equivale a ACK
físico. Email, push del sistema, SMS y escalamiento externo siguen **PLANNED**.

### Web/API v1

- `ac90b2b`: listado paginado/filtrado `/alerts` y ACK idempotente, scopes
  `alert:read` / `alert:acknowledge`, Problem Details y tests SQLite.
- `285aca9`: manifiesto Mobile ampliado de 24 a 26 operaciones.
- `25f7e41`: README/AGENTS/OpenAPI y límite de implementación documentados.
- Los artefactos Vite preexistentes continúan fuera de los commits.

### Mobile

- `378818d`: DTO/lifecycle estricto, listado/filtros/cursor, cache GET scoped,
  ACK idempotente solo online, invalidación y `NotificationScreen` real con
  estados, severidad, permisos, vacío/error/offline.
- `0c8f450`: continuidad MB-007/HD-016 actualizada.
- Mobile no deriva alertas desde rangos locales ni persiste ACK local.
- Manifests Web/Mobile: **26 operaciones y bytes idénticos**.

## Verificación confirmada

- Core v6: fresh install, **39/39** tests de integridad, cleanup y upgrades
  v2→v3→v4→v5→v6 en MariaDB temporal.
- Desktop: **145/145** pruebas Python/DB con Qt offscreen, `pip check` y
  compilación; contenedor temporal eliminado.
- Web: suite completa **186 passed / 2,199 assertions** antes del ajuste del
  manifiesto; después, pruebas focales Alert+consumer **7 passed / 266
  assertions** y Pint focal limpio.
- Mobile: **73 tests** presentes en source, manifest con 26 IDs únicos y
  `git diff --check` limpio. El host no tiene JDK/SDK, por lo que
  `testDebugUnitTest`, `lintDebug` y `assembleDebug` requieren CI.
- No se ejecutó Vite para preservar `public/build` ni se tocó una DB real.

## Riesgos y pendientes conocidos

- Core v6 continúa sin dimensión multi-sitio: cada conexión API queda ligada a
  un solo `HYDROBOX_CORE_SITE_KEY` de forma fail-closed.
- Los productores Desktop son válidos para el runtime local; el ownership único
  y despliegue futuro deben evitar múltiples schedulers sobre la misma DB.
- Web aún muestra notificaciones legacy en su UX; su sustitución corresponde a
  WB-008 y debe consumir el dominio durable, no recalcularlo.
- Android necesita verificación real en CI antes de cerrar HD-016/Mobile #8.
- Broker/PKI/servidor universitario/Jetson/HIL/cámara continúan gated.

## Siguiente acción EXACTA

1. Solicitar/aplicar autorización de push para los commits locales Desktop,
   Web y Mobile de HD-016.
2. Esperar CI de los tres repos; en particular Mobile debe pasar
   `testDebugUnitTest`, `lintDebug` y `assembleDebug`.
3. Si CI falla, corregir únicamente el fallo del slice, probar, documentar y
   volver a solicitar push.
4. Si CI pasa, registrar IDs de runs, marcar Fase 26 como
   **COMPLETADA / VERIFICADA / PUBLICADA**, cerrar Desktop #21 y Mobile #8 si
   todos sus criterios están cubiertos, y actualizar este archivo.
5. Continuar automáticamente con **Fase 27 / HD-017 — Seguridad integral**,
   comenzando por audit y threat model. Push, deployment, secretos y hardware
   real siguen siendo HARD GATES.
