# HydroBox — Estado actual

Actualizado: **2026-09-05**. Leer junto con `AGENTS.md`; Git/código tienen prioridad.

## Git y protección

| Repo | Rama | HEAD de referencia | Estado |
|---|---|---|---|
| Desktop — Valenciaadev/HydroponicSystem | feature/db-v2 | `cdf526b` (funcional; documentación posterior) | limpio al cerrar este checkpoint |
| Web — Luisgabrielmancillas/HydroBoxWeb | feature-valencia | `681eb6d` | limpio, verificado |
| Mobile — Alexis-Dev3loper/HydroBox | feature-valencia | `ab4cc19` | limpio, verificado |

Último push confirmado: Desktop `054bd31`. Commits Edge locales:
`19b6d79` foundation, `a672f87` codec/fakes/supervisor,
`5c29594` sesión física/evidencia durable, `fa1b755` continuidad, `927cef5`
lifecycle cancelable/acotado, `7c3f5d5` framing incremental limitado,
`e656785` enlace físico, `d97f1b0` recovery de comandos, `7d00cdc` batches/
freshness, `cdcb7bd` sync central simulado, `830b8b5` composition root y
`cdf526b` instalación DEV offline.
**NO hay push nuevo autorizado**.
Consultar `git log -5` para el HEAD literal del checkpoint documental.

`main.py` conserva `/dev/ttyUSB0` y `/dev/ttyUSB99`: cambios TEMPORALES
commiteados con autorización en `5c9c2c3`; HD-010 los resolverá, no normalizarlos.
Los AGENTS permanentes ya están commiteados. `../Firmware/` y
`../Legacy-Reference/` siguen READ-ONLY. No servicios legacy, hardware, flash,
secretos, deployment ni DB destructiva. `hydrophonic_sys` nunca es DB de prueba.

## Punto exacto

**Fase 11 — HD-007 / Desktop #12: Modernización Edge, IMPLEMENTACIÓN SIMULADA.**
No está terminada la issue ni el runtime productivo.

- Domain 7 y retirada scheduler legacy: completados en `04b8eb3`.
- Hardening, contratos y baseline Desktop: completados; freeze `f7d9f5f`.
- Backlog ola 1: 19 issues con guías; reparto DIFERIDO, sin assignees.
- HD-001–HD-006: auditorías/diseños cerrados. DEC-031–043 Accepted.
  Issues Desktop #8–#11 cerradas en la ejecución previa; #12 continúa abierta.
- HD-007 foundation, codec, enlace físico y coordinadores: IMPLEMENTADOS, simulation only.
  SQLite inbox/journal/outbox; sesión v1, capabilities, heartbeat fresco, expiry
  conservador y retries temporizados/acotados; un solo lector y escritor serial;
  ACK/ERROR correlacionados por UUID+boot+sesión; recuperación ordenada y QUERY
  rate-limited. Estado terminal no se inventa si un envío quedó ambiguo y nunca
  se repiten automáticamente órdenes de otra sesión física.
  SQLite schema v2 persiste batches de seis muestras, parciales y replay durable;
  freshness nunca rejuvenece duplicados. Sync central fake exige ACK explícito,
  parcial e idempotente. Composition root con lock de proceso, supervisores y
  shutdown integral funciona sólo con adapters fake/disabled.

## Recuperación y pruebas

La interrupción más reciente se recuperó sin cambios parciales ocultos. Desde
entonces se cerraron comandos (`d97f1b0`), telemetría (`7d00cdc`), sync
(`cdcb7bd`) y runtime simulado (`830b8b5`) en commits separados.

Verificación actual: **87/87 Edge** y compileall OK con **Python 3.10.11**.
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

Referencia protocolo HD-006 **18/18 revalidada** en esta ejecución.
Evidencia histórica NO reejecutada: Desktop/Core v3, 22/22 SQL y 59/59 Python/DB,
fresh/upgrade aislados
(ver `DESKTOP_BASELINE.md`). No se usó MariaDB en este bloque.
La conexión histórica rechazada en 127.0.0.1:3306 NO demuestra corrupción.

## Siguiente acción EXACTA

1. Ejecutar failure injection pendiente: store no escribible/lleno, schema
   futuro incompatible, shutdown excedido y backpressure/soak acelerado.
2. Validar `install-dev.sh` y runtime en Linux/CI cuando exista ese entorno;
   Jetson/aarch64 sigue fuera de esta máquina.
3. Revisar criterios completos HD-007, contratos internos y diff; actualizar
   documentación y cerrar Desktop #12 sólo si toda la evidencia es suficiente.
   Ver `EDGE_IMPLEMENTATION_STATE.md` y criterios `EDGE_RUNTIME_DESIGN.md`.
4. Después HD-008 firmware simulado; integración Desktop HD-010 según roadmap.
   Hardware/flash/deployment reales y push mantienen HARD GATE.

## Pendientes que NO deben perderse

- No existen adapters reales serial/MQTT/HTTPS, servicios systemd ni integración
  Desktop↔Edge; el Desktop sigue usando HardwareThread transicional.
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
