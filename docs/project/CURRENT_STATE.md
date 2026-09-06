# HydroBox — Estado actual

Actualizado: **2026-09-06**. Leer junto con `AGENTS.md`; Git/código tienen prioridad.

## Git y protección

| Repo | Rama | HEAD de referencia | Estado |
|---|---|---|---|
| Desktop — Valenciaadev/HydroponicSystem | feature/db-v2 | `ea20e5d` funcional; documentación posterior | cambios documentales del checkpoint |
| Web — Luisgabrielmancillas/HydroBoxWeb | feature-valencia | `681eb6d` | limpio en última verificación |
| Mobile — Alexis-Dev3loper/HydroBox | feature-valencia | `ab4cc19` | limpio en última verificación |

Último push Desktop confirmado: `054bd31`. **NO hay push nuevo autorizado**.
Consultar `git log -5` para el HEAD documental literal.

`../Firmware/` y `../Legacy-Reference/` siguen READ-ONLY. No hardware, flash,
servicios legacy, secretos, deployment ni DB destructiva. `hydrophonic_sys`
nunca es base de pruebas. Los puertos temporales `/dev/ttyUSB0` y
`/dev/ttyUSB99` ya fueron retirados de `main.py` en HD-010.

## Punto exacto

**Fase 17 / HD-012 — Sync / Offline / Outbox — AUDIT/DESIGN.**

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
- `models/hardware_thread.py` permanece **LEGACY / INACTIVO** y no se importa
  desde entrypoints, Services ni Views.
- DEV usa adapters simulados explícitos; Production queda fail-closed hasta que
  exista transporte Desktop/API↔Edge autenticado. No se ha decidido endpoint,
  envelope MQTT/HTTPS ni identidad offline.

Fase 15 (calibración) continúa diferida: requiere wiring/hardware verificado y
autorización explícita. Fase 16 está implementada solo en simulación. Fase 17
empieza por contrato/ownership; HD-012 depende también del diseño API `WB-002`,
que aún no se considera satisfecho.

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
- No se modificó schema Core v3 ni se ejecutó hardware. La conexión histórica
  rechazada en 127.0.0.1:3306 NO demuestra corrupción.

## Siguiente acción EXACTA

1. Auditar Core `sync_outbox`, SQLite Edge inbox/journal/outbox, `SyncCoordinator`
   y `FakeCentralApi`; identificar productores, consumidores y stores distintos.
2. Contrastar HD-012 con `DEC-032`–`DEC-035`, el estado real de `WB-002` y los
   contratos Web/Mobile legacy; no convertir fakes/topics internos en API.
3. Diseñar envelope/versiones, cursors, ACK de ingestión, retry/backoff,
   dedupe, ordering, conflictos, retención y recovery antes de implementar.
4. Registrar explícitamente cualquier decisión de source of truth o contrato
   incompatible como HARD GATE. Continuar solo con piezas no bloqueadas.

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
