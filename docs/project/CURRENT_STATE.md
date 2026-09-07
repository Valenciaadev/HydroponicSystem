# HydroBox — Estado actual

Actualizado: **2026-09-06**. Leer junto con `AGENTS.md`; Git/código tienen
prioridad.

## Git y protección

| Repo | Rama | Referencia confirmada | Estado |
|---|---|---|---|
| Desktop — Valenciaadev/HydroponicSystem | `feature/db-v2` | este checkpoint documental; parent `861c176` | sin cambios de código; cobertura remota completa |
| Web — Luisgabrielmancillas/HydroBoxWeb | `feature-valencia` | `d69ba23` local; `c8d7c5b` publicado | limpio, `0 behind / 2 ahead`; WB-003 validado localmente, no publicado |
| Mobile — Alexis-Dev3loper/HydroBox | `feature-valencia` | `ab4cc19` | limpio, publicado `0/0` |

`../Firmware/` y `../Legacy-Reference/` siguen READ-ONLY. No hardware, flash,
deployment, secretos ni DB destructiva. `hydrophonic_sys` no se modifica.

## Punto exacto

**WB-003 completado y validado localmente. Fase actual: 18 / Web WB-004
AUDIT-DESIGN.**

- Domains 1–7, scheduler legacy, Hardening, baseline y backlog: completados.
- HD-001–HD-011 y Epic Desktop #5: cerrados con evidencia; integración física
  real, board adapter, calibración y HIL siguen pendientes/gated.
- `f27581a`: tema global, Automation mediante tarjetas, editor condicional y
  estados vacíos no modales en Inicio/Historial/Automation.
- `6f8c36b`: Desktop retira flags/puertos físicos obsoletos y documenta la
  preparación real de `.env`, Edge y firmware.
- La DB DEV local `hydrobox` se actualizó de Core v2 a v3 mediante migration 003;
  las cuatro tablas Automation pasan `mariadb-check` y el repository puede
  consultarlas. La base legacy permaneció intacta.
- WB-001 y WB-002 están publicados. WB-003 añade localmente once rutas
  `/api/v1`: cinco catálogos, cuatro operaciones de ciclos y dos de telemetría.
  Usa Core v3 separado, keys/UUID/UTC, cursor firmado, idempotencia, principal
  Edge y autorización por scope/rol/sitio; `/api/*` legacy permanece intacto.
- Core v3 no tiene dimensión multi-sitio: la implementación liga fail-closed
  cada conexión a `HYDROBOX_CORE_SITE_KEY`. Multi-tenancy real sigue pendiente.
- HD-012 tiene auditoría completa y quedó desbloqueado por WB-002; los schemas
  sync específicos continúan bajo su ownership.
- El roadmap completo está materializado en **56 issues**: Desktop #5–#40, Web
  #1–#10 y Mobile #1–#10. Las 37 nuevas issues tienen guías detalladas y ningún
  assignee; HD-028 quedó cerrado con evidencia, el resto conserva su estado real.
- No existen adapters productivos serial/MQTT/HTTPS, servicios Jetson, wiring o
  pinout aceptado.

## Verificación vigente

- Desktop oficial: **92/92 Python**, **22/22 SQL**, fresh install y upgrade
  v2→v3 correctos, cleanup OK.
- UX focalizada/config/lifecycle: **18/18**; previews deterministas generadas.
- DB DEV local: schema version 3, cuatro tablas `automation_*` íntegras y
  `AutomationRepository` OK con 0 reglas.
- Edge: **101/101** (99 pass + 2 omitidos sin peer); harness Edge↔Firmware 2/2.
- Firmware host: golden valid/invalid, soak y sanitizers correctos en última
  ejecución.
- Web: OpenAPI **18/18** (664 assertions); Pest completo **87/87** (939
  assertions); WB-003 funcional **38/38** (183 assertions), 198 PHP válidos,
  Pint focalizado de 21 archivos y build Vite correctos. El Pint global conserva deuda legacy
  preexistente: 56 archivos con estilo pendiente entre 115 analizados.
- Mobile no se revalidó en este checkpoint.

## Siguiente acción EXACTA

1. Auditar Web `WB-004` contra OpenAPI, Core v3 y la evidencia HD-009: commands,
   dosing y Automation, sin alterar contratos sync de HD-012 ni rutas legacy.
2. Diseñar slices que conserven `desired != reported`, `sent != ACK`, expiry,
   manual dosing y ETag/versionado de Automation; después implementar y probar.
3. Mantener Web #5/#6 y Epic #1 actualizados. No hacer push de `659f5a4` ni
   `d69ba23`, ni de commits Web posteriores, sin aprobación explícita.

## Pendientes que NO deben perderse

- `models/hardware_thread.py` es LEGACY/inactivo; no reintroducir I/O físico en
  Desktop.
- `.env` Desktop solo configura aplicación/Core/cámara/timezone; pins y serial
  productivo pertenecen a Edge/Firmware futuros. Ver `HARDWARE_READINESS.md`.
- La outbox SQLite Edge, Core `sync_outbox` y futura API central son stores
  distintos; HD-012 debe definir su relación.
- Arduino_junto.ino = CURRENT CANDIDATE / BASELINE; sketch probe sanitizado =
  LEGACY. Wiring, niveles y calibración son TBD/GATED.
- Web/Mobile conservan riesgos legacy, incluido `passwordPlain` en Mobile.
- WB-003 no ejecutó migrations ni pruebas contra una DB MariaDB compartida;
  token issuance/refresh, bootstrap Edge, rate limiting y TLS siguen pendientes.
- Smart Rules es determinista y posterior; ML/IA permanece casi al final tras
  operación real y dataset evaluado/confiable.
