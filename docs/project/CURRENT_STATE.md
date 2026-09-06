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

**Fase 17 / HD-012 — Sync / Offline / Outbox — AUDIT COMPLETA; diseño bloqueado
por la cadena WB-001 → WB-002. Subfase actual: WB-001 baseline Web.**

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
ya tiene inventario/gaps en `SYNC_OFFLINE_AUDIT.md`; HD-012 depende del diseño
API `WB-002`, que está OPEN y a su vez depende de WB-001 OPEN.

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

1. Entrar al repo Web, leer su `AGENTS.md`, recuperar Git real y ejecutar WB-001
   como auditoría/baseline reproducible sin secretos ni modernización funcional.
2. Verificar dependencias, `.env.example`, scripts, tests, DB/procedures y
   contratos legacy; documentar discrepancias y un comando reproducible.
3. Cerrar WB-001 solo con instalación/tests comprobables; después iniciar el
   diseño WB-002/OpenAPI que desbloquea HD-012.
4. No fijar envelope sync, identidad offline ni estados compartidos sin revisar
   el HARD GATE de contrato/source of truth.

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
