# HydroBox — Estado actual

Actualizado: **2026-09-06**. Leer junto con `AGENTS.md`; Git/código tienen prioridad.

## Git y protección

| Repo | Rama | HEAD de referencia | Estado |
|---|---|---|---|
| Desktop — Valenciaadev/HydroponicSystem | feature/db-v2 | `1b803d8` | publicado; `0/0` frente a origin antes de este checkpoint documental |
| Web — Luisgabrielmancillas/HydroBoxWeb | feature-valencia | `1d42298` | limpio; dos commits WB-001 locales, no publicados |
| Mobile — Alexis-Dev3loper/HydroBox | feature-valencia | `ab4cc19` | limpio en última verificación |

Último baseline Desktop publicado y confirmado: `1b803d8`. Los 35 commits que
estaban por delante de `origin/feature/db-v2` se publicaron el 2026-09-06.
Consultar `git log -5` para el HEAD documental literal.

`../Firmware/` y `../Legacy-Reference/` siguen READ-ONLY. No hardware, flash,
servicios legacy, secretos, deployment ni DB destructiva. `hydrophonic_sys`
nunca es base de pruebas. Los puertos temporales `/dev/ttyUSB0` y
`/dev/ttyUSB99` ya fueron retirados de `main.py` en HD-010.

## Punto exacto

**Fase 17 / HD-012 — Sync / Offline / Outbox — AUDIT COMPLETA; diseño bloqueado
solo por WB-002. Subfase actual: Fase 18 / WB-002 diseño API central v1.**

- Domain 7 y scheduler legacy: completados en `04b8eb3`.
- Desktop Hardening/baseline/backlog: completados; freeze `f7d9f5f`.
- HD-001–HD-006: auditorías/diseños/contrato v1 cerrados.
- HD-007: Edge moderno **COMPLETADO / SIMULATION ONLY**.
- HD-008: firmware C++17 **COMPLETADO / HOST-SIMULATED ONLY**.
- HD-009: ACK/reported state **COMPLETADO / END-TO-END SIMULADO**.
- HD-010: **COMPLETADO / END-TO-END SIMULADO** mediante:
  - `38b3150`: Services entregan registros Core completos al gateway Edge;
  - `7c21f0d`: `main.py` y Views retiran serial/PoolKit/GPIO/HardwareThread;
  - `812f8e4`: ingress Desktop→Edge e ingestión Core de telemetría.
- HD-011: **COMPLETADO / SIMULATION ONLY** en `ea20e5d`; el comando único
  reutiliza los golden v1, aplica timeouts y cleanup etiquetado y no hace pull.
- GitHub Desktop: `HD-E01` y sus hijos `HD-001`–`HD-011` (#5–#16) están
  **CLOSED / COMPLETED**; el Epic conserva explícitamente fuera de alcance el
  hardware, calibración, HIL y deployment reales.
- WB-001: **COMPLETADO** en Web `e4e03c2` + `1d42298`; baseline desde locks,
  entorno sanitizado/SQLite, 31 tests y contratos Mobile legacy congelados.
- `models/hardware_thread.py` permanece **LEGACY / INACTIVO** y no se importa
  desde entrypoints, Services ni Views.
- DEV usa adapters simulados explícitos; Production queda fail-closed hasta que
  exista transporte Desktop/API↔Edge autenticado. No se ha decidido endpoint,
  envelope MQTT/HTTPS ni identidad offline.

Fase 15 (calibración) continúa diferida: requiere wiring/hardware verificado y
autorización explícita. Fase 16 está implementada solo en simulación. Fase 17
ya tiene inventario/gaps en `SYNC_OFFLINE_AUDIT.md`; HD-012 depende del diseño
API `WB-002`, que está OPEN; su dependencia WB-001 ya quedó completada.

## Verificación vigente

- Desktop/Core fresh install MariaDB 10.6 temporal: **86/86**, cleanup OK.
- Edge Python 3.10.11: **101/101** (99 pass + 2 omitidos sin peer configurado),
  compileall incluido.
- Harness dedicado Edge↔Firmware C++ real: **2/2** en última ejecución.
- Firmware host: 15 valid + 7 invalid golden, runtime/application, 256-command
  soak, uint32 wrap y trace de 39 frames con ASan/UBSan en última ejecución.
- Contrato Desktop→Edge simulado: `set_state` y `run_for` conservan UUID,
  llegan al journal SQLite y producen frames v1.
- Telemetría Edge→Core: UUID/UTC/source identity, zero/missing, batch vacío,
  replay idempotente y conflicto cubiertos en MariaDB temporal.
- Escaneo estático: flujo Desktop activo sin imports físicos.
- Harness HD-011: siete pasos acotados, imágenes locales/no-pull, preflight
  negativo exit 1 y cero procesos/containers residuales.
- Web WB-001: Composer/platform/186 PHP válidos, Pest **31/31** (92
  assertions), npm lock sin cambios y Vite **56 módulos**; todo sin DB real.
- No se modificó schema Core v3 ni se ejecutó hardware. La conexión histórica
  rechazada en 127.0.0.1:3306 NO demuestra corrupción.

## Siguiente acción EXACTA

1. En Web, recuperar y terminar el borrador WB-002 como diseño aditivo
   `/api/v1`, manteniendo `/api/*` legacy intacto.
2. Completar OpenAPI, seguridad, errores, idempotencia, paginación, lifecycle de
   commands, matriz de compatibilidad y contract tests de ejemplos.
3. Revisar/commitear el diseño Web y actualizar continuidad antes del HARD GATE
   de autorización, identidad Edge y retención offline.
4. No implementar endpoints ni fijar envelope sync/identidad offline hasta que
   el contrato WB-002 cierre sus decisiones y cualquier HARD GATE.

## Pendientes que NO deben perderse

- No existen adapters productivos serial/MQTT/HTTPS, endpoint local autenticado,
  servicios systemd ni validación JetPack/aarch64.
- El bridge in-process es solo test; no es arquitectura de deployment.
- Automation headless, sync de reglas y reconciliación distribuida siguen
  pendientes; el timer Desktop continúa transicionalmente.
- La outbox SQLite Edge, Core `sync_outbox` y futura API central son stores
  diferentes; HD-012 debe definir su relación sin confundirlos.
- Arduino_junto.ino = CURRENT CANDIDATE / BASELINE; sketch sanitizado = LEGACY.
  Wiring, pinout, niveles, calibración y firmware flasheado siguen TBD/GATED.
- Web/Mobile conservan riesgos legacy documentados, incluido `passwordPlain`.
- Smart Rules es posterior y determinista. ML/IA permanece casi al final, tras
  operación real y dataset evaluado/confiable.
