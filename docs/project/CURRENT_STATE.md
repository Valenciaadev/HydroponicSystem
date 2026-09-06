# HydroBox — Estado actual

Actualizado: **2026-09-05**. Leer junto con `AGENTS.md`; Git/código tienen prioridad.

## Git y protección

| Repo | Rama | HEAD de referencia | Estado |
|---|---|---|---|
| Desktop — Valenciaadev/HydroponicSystem | feature/db-v2 | `7c3f5d5` (funcional; documentación posterior) | limpio al cerrar este checkpoint |
| Web — Luisgabrielmancillas/HydroBoxWeb | feature-valencia | `681eb6d` | limpio, verificado |
| Mobile — Alexis-Dev3loper/HydroBox | feature-valencia | `ab4cc19` | limpio, verificado |

Último push confirmado: Desktop `054bd31`. Commits Edge locales:
`19b6d79` foundation, `a672f87` codec/fakes/supervisor,
`5c29594` sesión física/evidencia durable, `fa1b755` continuidad y `927cef5`
lifecycle cancelable/acotado y `7c3f5d5` framing incremental limitado.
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
- HD-007 bloques foundation, codec y coordinadores: IMPLEMENTADOS, simulation only.
  SQLite inbox/journal/outbox; sesión v1, capabilities, heartbeat fresco, expiry
  conservador y retries acotados; ACK/ERROR correlacionados por UUID+boot+sesión;
  estado terminal no se inventa si un envío quedó ambiguo.
  Telemetría y reported state conservan procedencia. Sync actual solo publica
  outbox por bus fake; no confirma persistencia central ni implementa API/MQTT final.

## Recuperación y pruebas

La interrupción dejó 15 archivos en staging, sin commit. Se revisaron y
completaron con correcciones de ACK perdido/reordenado, expiración ambigua,
presupuesto de reintentos durable y validación de capabilities. Cierre: `5c29594`.

Verificación actual: **60/60 Edge**, compileall y pip check OK con **Python 3.10.11**.
Lifecycle validado con stop/cancel durante connect, handshake, disconnect y
backoff; timeout de connect/handshake/close y ausencia de tareas huérfanas.
Framing: 15 golden en todos los cortes, byte a byte, CRLF, 512 bytes exactos,
oversize, ruido, timeout parcial, reset y 7 errores canónicos:

```powershell
./edge/scripts/verify.ps1 -PythonPath "$PWD/.venv/Scripts/python.exe"
```

El launcher Python falla dentro del sandbox pero funciona con aprobación nativa.
**El intérprete sí existe; no reconstruir el venv por ese fallo.** La afirmación
anterior de intérprete eliminado era incorrecta. No se cambiaron dependencias.

Referencia protocolo HD-006 **18/18 revalidada** en esta ejecución.
Evidencia histórica NO reejecutada: Desktop/Core v3, 22/22 SQL y 59/59 Python/DB,
fresh/upgrade aislados
(ver `DESKTOP_BASELINE.md`). No se usó MariaDB en este bloque.
La conexión histórica rechazada en 127.0.0.1:3306 NO demuestra corrupción.

## Siguiente acción EXACTA

1. Integrar runtime **solo simulado**: un owner del stream serial que componga
   `FrameStream`, `PhysicalSession`, `PhysicalEventRouter` y supervisor.
   Adaptar el router a frames ya validados sin parsear dos veces. Probar
   handshake end-to-end, fragmentación, desconexión y restart sin replay.
2. Incorporar heartbeat/colas, temporizadores retry/QUERY, batches parciales y
   freshness. Supervisor y framing base ya están cerrados: NO reconstruirlos.
3. Terminar instalación DEV reproducible en venv Edge independiente y pruebas
   de startup/restart/shutdown end-to-end antes de cerrar HD-007.
   Ver `EDGE_IMPLEMENTATION_STATE.md` y criterios `EDGE_RUNTIME_DESIGN.md`.
4. Después HD-008 firmware simulado; integración Desktop HD-010 según roadmap.
   Hardware/flash/deployment reales y push mantienen HARD GATE.

## Pendientes que NO deben perderse

- No existen adapters reales serial/MQTT/HTTPS, servicios systemd ni integración
  Desktop↔Edge; el Desktop sigue usando HardwareThread transicional.
- Topics/API definitivos, sync central, Automation headless y controles operativos
  no se deducen de los fakes. No confundir outbox SQLite con Core sync_outbox.
- Arduino_junto.ino = CURRENT CANDIDATE / BASELINE; sketch sanitizado = LEGACY.
  Ultrasónico histórico Raspberry GPIO → Arduino único objetivo. Wiring no verificado.
- JetPack/aarch64, calibración y firmware flasheado siguen sin confirmar.
- Rotación real de credenciales históricas no confirmada; Web/Mobile conservan
  riesgos legacy documentados (incluido passwordPlain), fuera de HD-007.
- Smart Rules es posterior y determinista; ML/IA va casi al final, tras operación
  real y dataset confiable. No cambiar el orden del ROADMAP.
