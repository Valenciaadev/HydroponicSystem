# HydroBox — Estado actual

Actualizado: **2026-09-06**. Leer junto con `AGENTS.md`; Git/código tienen prioridad.

## Git y protección

| Repo | Rama | HEAD de referencia | Estado |
|---|---|---|---|
| Desktop — Valenciaadev/HydroponicSystem | feature/db-v2 | `73d6be7` (funcional; documentación posterior) | limpio al cerrar este checkpoint |
| Web — Luisgabrielmancillas/HydroBoxWeb | feature-valencia | `681eb6d` | limpio, verificado |
| Mobile — Alexis-Dev3loper/HydroBox | feature-valencia | `ab4cc19` | limpio, verificado |

Último push confirmado: Desktop `054bd31`. Commits Edge locales:
`19b6d79` foundation, `a672f87` codec/fakes/supervisor,
`5c29594` sesión física/evidencia durable, `fa1b755` continuidad, `927cef5`
lifecycle cancelable/acotado, `7c3f5d5` framing incremental limitado,
`e656785` enlace físico, `d97f1b0` recovery de comandos, `7d00cdc` batches/
freshness, `cdcb7bd` sync central simulado, `830b8b5` composition root y
`cdf526b` instalación DEV offline; `61a3df1` failure injection, `47be863`
inversión de ports y `1cc9e59` MessageBus/health. Firmware host: `81f9e22`
codec/parser y `692b4c2` runtime/safety. HD-009: `0001b2f` harness real en host
y `73d6be7` proyección Core.
**NO hay push nuevo autorizado**.
Consultar `git log -5` para el HEAD literal del checkpoint documental.

`main.py` conserva `/dev/ttyUSB0` y `/dev/ttyUSB99`: cambios TEMPORALES
commiteados con autorización en `5c9c2c3`; HD-010 los resolverá, no normalizarlos.
Los AGENTS permanentes ya están commiteados. `../Firmware/` y
`../Legacy-Reference/` siguen READ-ONLY. No servicios legacy, hardware, flash,
secretos, deployment ni DB destructiva. `hydrophonic_sys` nunca es DB de prueba.

## Punto exacto

**Fase 16 — HD-010 / Desktop #15: integración Desktop ↔ Edge y retirada del
acceso físico transicional.** Fase 15 (calibración) está diferida porque requiere
hardware verificado y autorización explícita.

- Domain 7 y retirada scheduler legacy: completados en `04b8eb3`.
- Hardening, contratos y baseline Desktop: completados; freeze `f7d9f5f`.
- Backlog ola 1: 19 issues con guías; reparto DIFERIDO, sin assignees.
- HD-001–HD-006: auditorías/diseños cerrados. DEC-031–043 Accepted.
  Issues Desktop #8–#11 cerradas previamente; #12–#14 también están cerradas.
- HD-007: **COMPLETADO / SIMULATION ONLY**; Desktop #12 cerrada.
  Foundation, codec, enlace físico y coordinadores están implementados.
  SQLite inbox/journal/outbox; sesión v1, capabilities, heartbeat fresco, expiry
  conservador y retries temporizados/acotados; un solo lector y escritor serial;
  ACK/ERROR correlacionados por UUID+boot+sesión; recuperación ordenada y QUERY
  rate-limited. Estado terminal no se inventa si un envío quedó ambiguo y nunca
  se repiten automáticamente órdenes de otra sesión física.
  SQLite schema v2 persiste batches de seis muestras, parciales y replay durable;
  freshness nunca rejuvenece duplicados. Sync central fake exige ACK explícito,
  parcial e idempotente. Composition root con lock de proceso, supervisores,
  MessageBus fake y shutdown integral funciona sólo con adapters fake/disabled.
  Codec/reloj/session IDs entran por ports/inyección; failure injection cubre
  storage, schema futuro, shutdown, backpressure y soak.
- HD-008 / Desktop #13: bloque host-simulated **COMPLETADO** e issue cerrada.
  `firmware/`
  contiene codec/parser C++ propio, loop único, HAL, handshake, capabilities,
  sesión/heartbeat, commands idempotentes, QUERY, telemetría, backpressure,
  safe boot, watchdog, max-on y `all_off`. Tres binarios pasan con GCC 14.2.0,
  ASan/UBSan y un trace de 39 frames validado por el oráculo Python. Wiring,
  pinout, placa, drivers, calibración y flash reales siguen TBD/GATED.
- HD-009 / Desktop #14: **COMPLETADO / END-TO-END SIMULADO** e issue cerrada.
  El peer C++ y el `PhysicalLink` real pasan bytes v1, conservan UUID/boot/session
  y prueban accepted/completed, STATE ON/OFF, safe state y retry idempotente.
  Core mantiene accepted como sent, proyecta completed/error/expiry y actualiza
  `reported_state` solo desde STATE mediante `PhysicalEvidenceService`.
- HD-010 / Desktop #15 está abierto y desbloqueado. Desktop todavía entrega a
  `HydroBoxHardwareThread`; Edge no consume aún comandos de Desktop/API y no hay
  adapter productivo ni transporte distribuido aceptado.

## Recuperación y pruebas

La interrupción más reciente se recuperó en `0a891a3` con árbol limpio y sin
diff parcial. La trazabilidad de HD-008 se cerró en `001a0d2`; HD-009 quedó
implementado después en dos commits funcionales separados.

Verificación actual: **98 tests Edge** y compileall OK con **Python 3.10.11**
(96 pass + 2 cross-runtime omitidos cuando el peer no está configurado); el
harness dedicado ejecuta esos **2/2** contra firmware C++ real.
Lifecycle validado con stop/cancel durante connect, handshake, disconnect y
backoff; timeout de connect/handshake/close y ausencia de tareas huérfanas.
Framing: 15 golden en todos los cortes, byte a byte, CRLF, 512 bytes exactos,
oversize, ruido, timeout parcial, reset y 7 errores canónicos. El enlace simulado
completa handshake fragmentado, exige heartbeat `armed`, detecta stale, reconecta
con sesión nueva, serializa writes y drena reader/tareas al cerrar:

```powershell
./edge/scripts/verify.ps1 -PythonPath "$PWD/.venv/Scripts/python.exe"
```

El launcher Python falla dentro del sandbox pero funciona con aprobación nativa.
**El intérprete sí existe; no reconstruir el venv por ese fallo.** La afirmación
anterior de intérprete eliminado era incorrecta. No se cambiaron dependencias.
Instalación DEV Windows validada en venv temporal independiente: `pip check`,
import y CLI OK, sin red; el temporal fue eliminado. Script POSIX revisado pero
no ejecutado porque WSL/bash está denegado en este host.

Referencia protocolo HD-006 **18/18 revalidada**. Firmware host: 15 valid + 7
invalid golden, runtime/application suites, 256-command soak, uint32 wrap,
39-frame Python-oracle trace y ASan/UBSan, todo verde en la imagen oficial
`gcc:14.2.0-bookworm`. No se compiló para placa Arduino.
Desktop/Core fresh-install MariaDB 10.6 temporal: **65/65 Python/DB**; el
contenedor fue eliminado. El esquema permaneció Core v3 sin migration.
Evidencia histórica SQL 22/22 y upgrade v2→v3 no se reejecutó en este bloque
(ver `DESKTOP_BASELINE.md`).
La conexión histórica rechazada en 127.0.0.1:3306 NO demuestra corrupción.

## Siguiente acción EXACTA

1. Auditar HD-010 / Desktop #15 contra todos los entrypoints de
   `HydroBoxHardwareThread`, Actuator/Dosing/Automation Services y composition
   Edge; clasificar cada uso como command, telemetry, legacy o shutdown.
2. Diseñar un port Desktop→Edge que preserve `command_uuid` y funcione con un
   adapter simulado sin definir prematuramente HTTP/MQTT productivo.
3. Sustituir primero el handoff de comandos en tests/composición simulada,
   manteniendo manual dosing y Automation sobre servicios de dominio.
4. Retirar acceso PoolKit/GPIO/serial directo solo después de regresión y dejar
   hardware/flash/deployment bajo sus HARD GATES.

## Pendientes que NO deben perderse

- No existen adapters reales serial/MQTT/HTTPS, servicios systemd ni integración
  Desktop↔Edge productiva; el Desktop sigue usando HardwareThread transicional.
- El firmware nuevo es un core C++17 host-simulated con HAL; `std`/memoria,
  composición y drivers deben presupuestarse para la placa real antes de flash.
- Topics/API definitivos, Automation headless y controles operativos no se
  deducen de los fakes. El ACK de `FakeCentralApi` sólo prueba semántica local;
  no confundir outbox SQLite con Core `sync_outbox` ni con una API desplegada.
- Arduino_junto.ino = CURRENT CANDIDATE / BASELINE; sketch sanitizado = LEGACY.
  Ultrasónico histórico Raspberry GPIO → Arduino único objetivo. Wiring no verificado.
- JetPack/aarch64, calibración y firmware flasheado siguen sin confirmar.
- Rotación real de credenciales históricas no confirmada; Web/Mobile conservan
  riesgos legacy documentados (incluido passwordPlain), fuera de HD-007.
- Smart Rules es posterior y determinista; ML/IA va casi al final, tras operación
  real y dataset confiable. No cambiar el orden del ROADMAP.
