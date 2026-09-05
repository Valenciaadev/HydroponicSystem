# HydroBox — Estado actual

Actualizado: **2026-09-05**

## Repositorios y Git

| Repo | Rama | HEAD | Working tree |
|---|---|---|---|
| Desktop — `Valenciaadev/HydroponicSystem` | `feature/db-v2` | `64ede4c` (HD-006 accepted; continuidad posterior) | sin cambios de usuario pendientes |
| Web — `Luisgabrielmancillas/HydroBoxWeb` | `feature-valencia` | `681eb6d` | limpio |
| Mobile — `Alexis-Dev3loper/HydroBox` | `feature-valencia` | `ab4cc19` | limpio |

## Protección vigente

`Desktop/main.py` conserva temporalmente:

- `DEFAULT_ENVIRONMENT_SERIAL_PORT`: `/dev/ttyACM0` → `/dev/ttyUSB0`.
- `poolkit_port`: `/dev/ttyUSB0` → `/dev/ttyUSB99`.

Son **TEMPORALES**. `/dev/ttyUSB99` es artificial. El usuario autorizó su commit
en `5c9c2c3`, pero no deben convertirse en contrato/configuración final; `HD-010`
los resolverá al retirar el acceso físico transicional.

Los tres `AGENTS.md` incorporan permanentemente el flujo autónomo/recuperación:
Desktop `b8b4e7b`, Web `681eb6d` y Mobile `ab4cc19`.

`Firmware/` y `Legacy-Reference/` son solo lectura hasta sus fases formales. No ejecutar Edge legacy ni modificar sketches.

## Última fase terminada

Fase 13 / `HD-006` — Protocolo físico versionado v1 — **COMPLETADO / CONTRATO
ACCEPTED** en `86f2f44` y `64ede4c`.

- `protocol/v1/SPEC.md` define framing ASCII canónico con CRC16, handshake,
  sessions/capabilities, commands, deadline monotónico, dedupe, ACK por etapas,
  state, telemetría y safety.
- Golden fixtures y codec/validator Python son referencia no productiva; el
  simulador cubre retry/ACK perdido, expiry y wrap, idempotency conflict, reset,
  watchdog, safety limits y `all_off`.
- 18/18 tests de protocolo/simulador, `compileall` y `pip check`: **OK** con el
  venv Python 3.10; no se abrió serial ni se tocó firmware/hardware.
- `DEC-039`–`DEC-043` están **Accepted**. Esto autoriza implementar el contrato
  mediante simulación en Edge/Firmware, pero no wiring, flash o pruebas reales.

Fase 12 / `HD-005` — Auditoría I/O y plan del Arduino único — **COMPLETADO COMO
AUDIT/DESIGN READ-ONLY** en `9c11841`.

- `ARDUINO_IO_AUDIT.md` cubre las seis `sensor_key` y seis `actuator_key`, pins,
  buses, calibraciones, recursos, gaps y plan de validación segura.
- Se confirmaron incompatibilidades de `BAON`/`BAOFF`, aliases de shutdown no
  soportados y `OK:<cmd>` falso para comandos desconocidos; no se corrigieron ni
  probaron con hardware.
- Candidate y copia legacy coinciden tras normalizar finales de línea; esto no
  confirma el binario flasheado.
- `Firmware/` y `Legacy-Reference/` permanecieron sin cambios; no se abrieron
  puertos ni se compiló/flasheó firmware.

Fase 11 / `HD-004` — Diseño del runtime Edge reproducible — **COMPLETADO COMO
DISEÑO** en `0169241`.

- `EDGE_RUNTIME_DESIGN.md` define layout, lifecycle, health, reconexión,
  configuración, failure policy, simuladores y pruebas sin crear todavía
  `edge/`, instalar dependencias ni ejecutar servicios.
- `DEC-036` acepta un único proceso `hydrobox-edge-core` owner del serial y
  cámara opcional aislada.
- `DEC-037` acepta SQLite detrás de `EventStore` como persistencia durable local
  inicial.
- `DEC-038` acepta CPython 3.10, PEP 621, venv independiente y locks con hashes
  por plataforma; JetPack/Linux aarch64 real continúa sin validar.
- La implementación moderna queda para `HD-007`, después de `HD-005`/`HD-006`.

Fase 9 — Contención y seguridad Edge legacy — **IMPLEMENTADA A NIVEL
REPOSITORIO** en `a2fd23f`.

- `EDGE_LEGACY_AUDIT.md` inventaría 13 archivos y sus responsabilidades sin
  ejecutar el Edge legacy.
- El scan estático no encontró secretos concretos en la copia sanitizada; la
  rotación/revocación real de credenciales históricas no pudo confirmarse y
  permanece como acción externa requerida.
- Se documentaron 15 riesgos, incluidos retained commands, inversión
  `BAON`/`BAOFF`, ausencia de ACK real, MQTT/DB sin TLS visible, conflicto de
  ownership serial, freshness y cámara sin auth.
- `Legacy-Reference/` y `Firmware/` permanecieron sin cambios.

`HD-002` también está **COMPLETADO**: el usuario aceptó la Opción A,
`DEC-031` asigna Edge/Firmware al repositorio coordinador como componentes
aislados y la decisión quedó registrada en `d4a9332`.

Fase 8C ya estaba implementada: 19 issues de la ola 1 están publicados con
guías específicas y permanecen sin assignees por indicación del usuario.
Baseline Desktop permanece congelado en `f7d9f5f`; su evidencia está en
`DESKTOP_BASELINE.md`.

## Fase actual

Fase 11 — Modernización Edge — **ACTUAL / IMPLEMENTACIÓN SIMULADA**.

Subfase exacta: **`HD-007` / Desktop #12 — implementar el Edge moderno contra
el protocolo físico v1 aceptado, sin hardware ni deployment**.

## Siguiente acción exacta

Cerrar el handoff de `HD-006` y comenzar `HD-007`:

1. publicar los commits locales ya autorizados y sincronizar/cerrar Desktop
   issues #8–#11, sin asignar responsables;
2. auditar Desktop #12 y contrastar sus criterios con
   `EDGE_RUNTIME_DESIGN.md`, `protocol/v1/SPEC.md` y el árbol real;
3. diseñar e implementar el scaffolding Edge moderno y adapters simulados con
   pruebas reproducibles, todavía sin abrir serial/MQTT ni usar hardware;
4. conservar pinout, valores físicos, firmware flash y banco real bajo HARD GATE
   independiente.

Los puertos temporales de `main.py` siguen sin ser contrato definitivo y se
resolverán en `HD-010`.

## Verificaciones vigentes

- Auditoría HD-001: 13 archivos y 20 nombres de variables de configuración
  agrupados en MQTT/MySQL/serial/ultrasónico; dependencias, GPIO, cámara y
  artefactos operativos revisados estáticamente; **sin ejecución ni conexiones**.
- Scan sensible legacy: 0 claves privadas, 0 URLs con credenciales, 0
  asignaciones sensibles concretas y 0 valores sensibles no-placeholder en el
  ejemplo; esto no sustituye rotación externa.
- Firmware recuperado y candidate: equivalentes tras normalizar finales de
  línea/whitespace final; no confirma firmware flasheado.
- Diseño HD-003: código/SQL/Core v3 contrastados; RACI de seis componentes,
  dos secuencias, authority matrix, alternativas, offline/reconexión, trust
  boundaries y lifecycle conceptual documentados; **sin cambios de código/SQL**.
- Diseño HD-004: 18 secciones y checklist 8/8; layout, runtime, store,
  lifecycle, health, reconexión, failure policy, simuladores y matriz de pruebas
  revisados; `git diff --check` limpio; **sin código, servicios ni hardware**.
- Auditoría HD-005: 15 secciones, checklist 10/10 y 12/12 keys canónicas;
  candidate equivalente a la copia recuperada normalizada; `arduino-cli` no
  disponible y target físico sin confirmar, por lo que no se fingió compilación;
  **sin cambios de firmware/hardware**.
- Diseño HD-006: 15 golden frames válidos, 7 negativos y 18/18 tests; CRC known
  vector, round-trip, truncado/ruido, missing/zero, deadline/wrap, dedupe,
  lost-ACK, reset, watchdog, preemption y safety limits: **OK**.
- `database/scripts/verify/verify-core.ps1`: fresh install 21 tablas + 1 view, schema version 3, 22/22 tests SQL, `mariadb-check`, cleanup y upgrade v2→v3: **OK**.
- `database/scripts/verify/verify-automation-repository.ps1`: **59/59 tests OK** contra MariaDB 10.6.23 temporal tras 7.7; contenedor eliminado.
- `verify-desktop.ps1`: regresión final **OK** desde el cierre funcional de Hardening; Python 3.10.11, `pip check`, compileall, Core fresh/upgrade, 22/22 SQL y 59/59 Python/DB. Los contenedores temporales fueron eliminados; la DB DEV persistente no fue usada.
- Factories inyectables, error común y exports públicos de los siete repositories y seis services: **3/3 tests OK**.
- Exclusión de instancia con `QLockFile`, rechazo previo a construir la ventana y liberación normal/fallo: **5/5 tests OK**.
- Compatibilidad de telemetría (missing/zero, UTC/local, periodos y wrappers públicos): **8/8 tests OK**.
- Logging rotativo central, niveles validados, redacción de secretos y rutas negativas DB/Automation: **OK**.
- HomeView admin/worker y navegación Automation mediante widgets simulados en Qt offscreen: **2/2 OK**.
- `py_compile` con `.venv` Python 3.10.11 sobre integración Domain 7: **OK**.
- `pip check` y `compileall` de todo Desktop durante 7.0A: **OK**.
- Compose con `.env.docker` local: **OK**; sin credenciales explícitas: rechazo esperado **OK**.
- Búsqueda de símbolos del scheduler legacy retirado: sin referencias.
- `git diff --check` y revisión completa de staging antes de cada commit: **OK**.
- No se utilizó `hydrophonic_sys` ni la DB DEV persistente para pruebas.
- Auditoría 8A contrastada con Desktop `be33bbe`, Web `ad7ca7d` y Mobile `2e03121`: **OK**; no modificó lógica ni repos secundarios.

La consulta histórica fallida a `127.0.0.1:3306` solo indicó que no había servidor escuchando. **No es evidencia de corrupción de DB.**

## Observaciones abiertas

- El gateway legacy invierte `BAON`/`BAOFF` respecto al firmware candidate y la
  utilidad manual publica comandos retained; **no ejecutar ni probar con bomba
  real**.
- Gateway de actuadores y publicador de sensores compiten por el mismo serial
  por defecto; el Edge moderno debe tener un solo owner del puerto.
- No pudo confirmarse si credenciales históricas, broker/DB/cámara o servicios
  desplegados fueron retirados/endurecidos. Requiere verificación operacional
  autorizada antes de conectar un runtime nuevo.
- `sent`/`dispatched` siguen siendo aceptación local, no ACK físico; esa confirmación pertenece a Edge + Arduino.
- Desktop aún contiene PoolKit, GPIO ultrasónico, protocolo serial y calibraciones temporales dentro de `HydroBoxHardwareThread`.
- La guía operativa ya refleja DB v2/Core v3 y los verificadores actuales; su ejecución Linux/Jetson aún requiere validación real en esas plataformas.
- PyQt/SIP y una ruta de importación Matplotlib emiten warnings de deprecación en Python 3.10; no producen fallos y la actualización de dependencias pesadas queda fuera de este hardening.
- `sync_outbox` existe, pero todavía no tiene productor Python operativo.
- Web usa DB/API/MQTT legacy y tiene riesgos de seguridad ya documentados; no desviar la fase actual para corregirlos.
- Mobile conserva `passwordPlain` en Room y MQTT 1883 sin TLS; tratar en su fase, sin reproducir secretos.
- El firmware candidate no está confirmado como definitivo ni como binario actualmente flasheado.
- La versión real de JetPack/Ubuntu/Python y la compatibilidad de locks Linux
  aarch64 no están confirmadas; deben validarse antes del primer deployment.
- El protocolo v1 está Accepted y probado en referencia Python, pero aún no
  existe codec Edge independiente, parser firmware ni validación de recursos MCU.
- GitHub Desktop #8–#11 permanece pendiente de sincronizar/cerrar con los
  commits ya autorizados para publicación; no se asignarán responsables.
- El `.venv` Desktop conserva metadata Python 3.10.11, pero su intérprete base
  ya no existe en la ruta registrada. La suite HD-006 se revalidó 18/18 con el
  runtime aislado Python 3.12.14; antes de volver a ejecutar la suite integral
  Desktop debe recuperarse un entorno Python 3.10 reproducible.

## Orden inmediato aceptado

1. Desktop Consolidation / Hardening — **COMPLETADO**;
2. consolidar contratos y documentación — **COMPLETADO**;
3. crear Desktop Baseline Freeze — **COMPLETADO**;
4. generar backlog, Epics y GitHub Issues — **COMPLETADO**;
5. repartir trabajo entre el equipo — **DIFERIDO, issues sin assignee por indicación del usuario**;
6. contención Edge legacy (`HD-001`) — **COMPLETADA**;
7. decidir ownership Edge/Firmware (`HD-002`) — **COMPLETADO**;
8. diseñar arquitectura Edge↔Desktop (`HD-003`) — **COMPLETADO / ACEPTADO**;
9. diseñar runtime Edge reproducible (`HD-004`) — **COMPLETADO COMO DISEÑO**;
10. auditar I/O y diseñar Arduino único (`HD-005`) — **COMPLETADO COMO AUDIT/DESIGN**;
11. especificar protocolo físico versionado (`HD-006`) — **COMPLETADO / ACCEPTED**;
12. implementar Edge moderno con simuladores (`HD-007`) — **ACTUAL**;
13. implementar firmware consolidado (`HD-008`) — **PENDIENTE / FLASH REAL GATED**.

API/servidor/Web/Mobile podrán paralelizarse cuando los contratos estén suficientemente claros. Smart Rules es posterior y ML/IA permanece casi al final, después de operación real y datos confiables.
