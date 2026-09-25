# HydroBox — Estado actual

Actualizado: **2026-09-25**. Leer junto con `AGENTS.md`; Git y código real
tienen prioridad.

## Repositorios y protección

| Repo | Rama | Baseline funcional publicado | Estado |
|---|---|---|---|
| Desktop — `Valenciaadev/HydroponicSystem` | `feature/db-v2` | `1efe73f` | HD-016 publicado y verificado |
| Web — `Luisgabrielmancillas/HydroBoxWeb` | `feature-valencia` | `25f7e41` | API/contrato HD-016 publicados; pruebas locales verdes |
| Mobile — `Alexis-Dev3loper/HydroBox` | `feature-valencia` | `0c8f450` | MB-007/HD-016 publicado y verificado en CI |

Cambios locales que deben preservarse en Web y nunca incluirse por accidente:

- borrado `public/build/assets/app-CBXlD_rK.css`;
- modificación `public/build/manifest.json`;
- archivo nuevo `public/build/assets/app-BQgwC3io.css`.

Desktop y Mobile estaban limpios al iniciar este checkpoint. `../Firmware/` y
`../Legacy-Reference/` siguen **READ-ONLY**. No hubo deployment, secretos,
hardware real ni migración sobre DB persistente.

## Fase y subfase exactas

- Última fase cerrada: **Fase 26 / HD-016 — Alertas y notificaciones**.
- Estado: **COMPLETADA / VERIFICADA / PUBLICADA**.
- Issues cerradas: Desktop #21 y Mobile #8.
- Fase actual: **Fase 27 / HD-017 — Seguridad integral**.
- Subfase: **DESIGN COMPLETA / IMPLEMENTACIÓN SLICE A WEB EN CURSO**.
- WB-008 sustituirá posteriormente la UX Web legacy; no bloqueó la API durable
  ni el consumidor Mobile ya publicados.

## Baseline confirmado de HD-016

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
- Notificación in-app/pull está implementada. Email, push del sistema, SMS y
  escalamiento externo permanecen **PLANNED**.

## Verificación confirmada

- Core v6: fresh install, **39/39** tests de integridad, cleanup y upgrades
  v2→v3→v4→v5→v6 en MariaDB temporal.
- Desktop: **145/145** pruebas Python/DB con Qt offscreen, `pip check` y
  compilación; contenedor temporal eliminado.
- Web: suite completa **186 passed / 2,199 assertions** antes del ajuste del
  manifiesto; después, pruebas focales Alert+consumer **7 passed / 266
  assertions** y Pint focal limpio.
- Desktop CI [`36112737787`](https://github.com/Valenciaadev/HydroponicSystem/actions/runs/36112737787):
  success; jobs amd64 y arm64 construyen, instalan y verifican runtime/lock.
- Mobile CI [`36112739068`](https://github.com/Alexis-Dev3loper/HydroBox/actions/runs/36112739068):
  success; `testDebugUnitTest`, `lintDebug` y `assembleDebug`; **73 tests** en
  source y manifest con 26 IDs únicos.
- No se ejecutó Vite para preservar `public/build` ni se tocó una DB real.

## Riesgos y pendientes conocidos

- Core v6 continúa sin dimensión multi-sitio: cada conexión API queda ligada a
  un solo `HYDROBOX_CORE_SITE_KEY` de forma fail-closed.
- Los productores Desktop son válidos para el runtime local; el ownership único
  y despliegue futuro deben evitar múltiples schedulers sobre la misma DB.
- Web aún muestra notificaciones legacy en su UX; su sustitución corresponde a
  WB-008 y debe consumir el dominio durable, no recalcularlo.
- GitHub Actions advierte deprecación de Node 20 y de `setup-java@v4`; es deuda
  de CI no bloqueante que debe resolverse durante hardening.
- HD-017 confirmó rutas Web legacy `/api/*` y Chatify API sin la frontera de
  autorización v1. Su retiro/protección puede romper consumidores no
  inventariados: `SEC-001`/`SEC-002` y `DEC-073` permanecen **HARD GATE**.
- Web tampoco protege todavía `/notificaciones` y `/traducir`, no aplica los
  rate limits v1 aceptados ni posee CI propio; son remediaciones compatibles
  del Slice A.
- Broker/PKI/servidor universitario/Jetson/HIL/cámara continúan gated.

## Siguiente acción EXACTA

1. Implementar Slice A de `SECURITY_THREAT_MODEL.md`: auth/throttling de
   utilities Web, rate limits API v1, headers y guard productivo con pruebas.
2. Añadir CI/audits reproducibles sin incluir los tres artefactos Vite locales
   del usuario.
3. Continuar con permisos Edge, login Desktop, cleartext Mobile, Dependabot y
   runbooks de operación.
4. Detener el cierre de HD-017 ante `SEC-001`/`SEC-002`: retirar o cambiar el
   contrato legacy requiere decisión explícita y evidencia WB-006.
