# HydroBox — Estado actual

Actualizado: **2026-09-06**. Leer junto con `AGENTS.md`; Git/código tienen
prioridad.

## Git y protección

| Repo | Rama | Referencia confirmada | Estado |
|---|---|---|---|
| Desktop — Valenciaadev/HydroponicSystem | `feature/db-v2` | `8fc0675` publicado; mapa de issues en el HEAD documental | cobertura remota completa; checkpoint final por publicar |
| Web — Luisgabrielmancillas/HydroBoxWeb | `feature-valencia` | `c8d7c5b` | limpio, publicado `0/0`; WB-002 cerrado |
| Mobile — Alexis-Dev3loper/HydroBox | `feature-valencia` | `ab4cc19` | limpio, publicado `0/0` |

`../Firmware/` y `../Legacy-Reference/` siguen READ-ONLY. No hardware, flash,
deployment, secretos ni DB destructiva. `hydrophonic_sys` no se modifica.

## Punto exacto

**Checkpoint Desktop UX y cobertura remota completados. Fase actual: 18 / Web
WB-003.**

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
- WB-001 y WB-002 están publicados; API v1 está **ACEPTADA COMO DISEÑO**, pero
  todavía no existen endpoints `/api/v1`.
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
- Web: OpenAPI **18/18** (664 assertions); Pest completo **49/49** (756
  assertions); Pint focalizado correcto. El Pint global conserva deuda legacy
  preexistente: 56 archivos con estilo pendiente entre 115 analizados.
- Mobile no se revalidó en este checkpoint.

## Siguiente acción EXACTA

1. Auditar e iniciar Web `WB-003`: catálogos, ciclos y telemetría API v1, sin
   retirar `/api/*` legacy ni implementar antes contratos sync de HD-012.
2. Implementar por vertical slices contra el OpenAPI aceptado, con tests de
   autorización, validación, paginación, UTC/UUID e idempotencia aplicable.
3. Mantener Web #5 y el Epic #1 actualizados con evidencia; no hacer push de los
   nuevos commits Web sin una autorización posterior.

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
- Smart Rules es determinista y posterior; ML/IA permanece casi al final tras
  operación real y dataset evaluado/confiable.
