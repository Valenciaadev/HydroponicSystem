# HydroBox — Estado actual

Actualizado: **2026-09-06**. Leer junto con `AGENTS.md`; Git/código tienen prioridad.

## Git y protección

| Repo | Rama | HEAD de referencia | Estado |
|---|---|---|---|
| Desktop — Valenciaadev/HydroponicSystem | feature/db-v2 | `812f8e4` funcional; documentación posterior | cambios documentales del checkpoint |
| Web — Luisgabrielmancillas/HydroBoxWeb | feature-valencia | `681eb6d` | limpio en última verificación |
| Mobile — Alexis-Dev3loper/HydroBox | feature-valencia | `ab4cc19` | limpio en última verificación |

Último push Desktop confirmado: `054bd31`. **NO hay push nuevo autorizado**.
Consultar `git log -5` para el HEAD documental literal.

`../Firmware/` y `../Legacy-Reference/` siguen READ-ONLY. No hardware, flash,
servicios legacy, secretos, deployment ni DB destructiva. `hydrophonic_sys`
nunca es base de pruebas. Los puertos temporales `/dev/ttyUSB0` y
`/dev/ttyUSB99` ya fueron retirados de `main.py` en HD-010.

## Punto exacto

**HD-011 / Desktop #16 — harness unificado de contratos y simulación
end-to-end — AUDIT/DESIGN pendiente.**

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
- `models/hardware_thread.py` permanece **LEGACY / INACTIVO** y no se importa
  desde entrypoints, Services ni Views.
- DEV usa adapters simulados explícitos; Production queda fail-closed hasta que
  exista transporte Desktop/API↔Edge autenticado. No se ha decidido endpoint,
  envelope MQTT/HTTPS ni identidad offline.

Fase 15 (calibración) continúa diferida: requiere wiring/hardware verificado y
autorización explícita. Fase 16 está implementada solo en simulación; HD-011
cierra la cobertura unificada antes de iniciar Fase 17 Sync/Offline.

## Verificación vigente

- Desktop/Core fresh install MariaDB 10.6 temporal: **85/85**, cleanup OK.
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
- No se modificó schema Core v3 ni se ejecutó hardware. La conexión histórica
  rechazada en 127.0.0.1:3306 NO demuestra corrupción.

## Siguiente acción EXACTA

1. Leer la issue HD-011 / Desktop #16 y auditar los harness existentes:
   `protocol/v1`, Edge Python, firmware host C++ y
   `tests/test_desktop_edge_command_contract.py`.
2. Definir una matriz única de escenarios/fixtures sin duplicar los golden:
   command, telemetry, ACK/STATE, retry/dedupe, disconnect, error y replay.
3. Crear un verificador reproducible que ejecute Desktop→Edge→Firmware/Core con
   simulación, timeouts y cleanup explícitos.
4. Ejecutar regresión, documentar evidencia y cerrar HD-011 solo si todos sus
   criterios comprobables pasan. Transporte real, HIL y deployment siguen gated.

## Pendientes que NO deben perderse

- No existen adapters productivos serial/MQTT/HTTPS, endpoint local autenticado,
  servicios systemd ni validación JetPack/aarch64.
- El bridge in-process es solo test; no es arquitectura de deployment.
- Automation headless, sync de reglas y reconciliación distribuida siguen
  pendientes; el timer Desktop continúa transicionalmente.
- La outbox SQLite Edge, Core `sync_outbox` y futura API central son stores
  diferentes; no confundirlos.
- Arduino_junto.ino = CURRENT CANDIDATE / BASELINE; sketch sanitizado = LEGACY.
  Wiring, pinout, niveles, calibración y firmware flasheado siguen TBD/GATED.
- Web/Mobile conservan riesgos legacy documentados, incluido `passwordPlain`.
- Smart Rules es posterior y determinista. ML/IA permanece casi al final, tras
  operación real y dataset evaluado/confiable.
