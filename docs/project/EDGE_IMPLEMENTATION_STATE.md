# HD-007 — Evidencia y alcance restante

Actualizado: 2026-09-05. **IMPLEMENTADO PARCIALMENTE / SIMULATION ONLY**.

## Bloques verificables

| Commit | Unidad | Verificación al cierre |
|---|---|---|
| `19b6d79` | Paquete/config/SQLite/health/logging/CLI seguro | foundation |
| `a672f87` | Codec independiente, fakes serial/bus, supervisor | 28/28 Edge |
| `5c29594` | Sesión, inbox durable, dispatch/ACK/ERROR, telemetría, outbox, API fake | 49/49 Edge Python 3.10.11 |
| `927cef5` | Stop/cancel drena tareas; timeouts connect/handshake/close; cleanup falla sin reconectar | 53/53 Edge Python 3.10.11 |
| `7c3f5d5` | Framing incremental, timeout parcial, descarte hasta LF y buffer máximo 512 bytes | 60/60 Edge Python 3.10.11 |
| `e656785` | Enlace físico simulado: owner único, handshake/heartbeat, write lock, reconexión y shutdown | 66/66 suite previa + 7/7 PhysicalLink final |
| `d97f1b0` | Recovery de comandos, timers retry/QUERY, presupuesto durable y no replay cross-session | 71/71 Edge Python 3.10.11 |

La tercera unidad recuperó 15 archivos staged incompletos. La revisión añadió
regresiones para send incierto, ACK accepted perdido/tardío, errores terminales,
resultado inmutable, correlación durable, heartbeat obsoleto/regresivo, wrap,
capabilities y retry budget conservado al reabrir SQLite.

## Invariantes ya aplicados

- Registrar intención de envío antes de serial; send fallido/cancelado puede
  haber entregado bytes. No confundir received, sent, accepted y completed.
- Deadline limita aceptación, no prueba ausencia de ejecución: tras envío
  ambiguo expirado o accepted se usa QUERY; UNKNOWN_COMMAND no prueba fracaso.
- Hasta tres intentos COMMAND por UUID (primero + dos retries), mismo envelope;
  presupuesto durable y retry cada 750 ms. QUERY queda rate-limited a 2 s;
  `run_for` espera además su duración después del ACK accepted.
- Resultado conocido se consulta tras restart sin serial. Ningún command ambiguo
  se reproduce automáticamente al cambiar boot/session.
- ACK real completed puede llegar sin accepted observado. ACK accepted tardío
  no retrocede el estado. Evidencia terminal contradictoria falla sin sobrescribir.
- Uptime monotónico con wrap, heartbeat armed fresco y margen conservador de
  100 ms para simulación, no valor físico calibrado. Reconnect renueva sesión.
- Outbox interna conserva UUID/session/boot y creación UTC en SQLite; valores
  missing no se convierten en cero. JSON durable rechaza NaN/infinito.
- Fake API permite releer cursores y conserva idempotency keys. No es una API
  desplegada ni fija un contrato compartido con Web/Mobile.

## Trabajo pendiente para cerrar HD-007

1. **Lifecycle base COMPLETADO:** cleanup stop/cancel en connect/handshake/
   disconnect/backoff, timeout de conexión/negociación/cierre y pruebas colgadas.
   Requiere adapters cooperativos; no puede matar código nativo bloqueante.
2. **Enlace físico COMPLETADO EN SIMULACIÓN:** `PhysicalLink` integra stream,
   sesión, router y supervisor con un reader, writes serializados, heartbeat,
   stale/reconnect y cierre cancelable. Pendiente composition root de proceso,
   exclusión de instancia y colas/runtime completos. CLI actual solo
   check-config/self-test.
3. **Serial stream base COMPLETADO:** buffering máximo 512 bytes, fragmentación,
   ruido, LF/CRLF y timeout parcial configurable (1000 ms default simulado).
   Integración con owner, polling de expire(), handshake simulado, heartbeat y
   detección offline completados; falta validación con adapter real/hardware.
4. **Command lifecycle COMPLETADO EN SIMULACIÓN:** timers 750 ms/retries y QUERY
   por operación, deadline original, dedupe negociado, recuperación durable,
   no replay cross-session y mapeo conservador de resultados. Falta conectarlo
   al composition root/entrada central y validar contrato remoto definitivo.
5. **Telemetry:** assembler de batches, timeout parcial, detección de gaps/replay
   de secuencia y freshness. Hoy se persisten muestras, no snapshots completos.
6. **Sync:** retry/partial ACK/resume simulados; el publish del bus no equivale a
   recepción durable central. Auth, ACL, retained, topics/payloads/API definitivos
   necesitan sus contratos; no reutilizar los legacy ni introducir secretos.
7. **Arquitectura interna:** application aún importa codec/SystemClock concretos;
   completar inversión por ports al integrar runtime, sin duplicar el codec.
8. **Reproducibilidad:** venv Edge propio, build/install DEV y locks de build;
   runtime sin deps externas hoy. Validación Linux/JetPack/aarch64 sigue pendiente.
9. **Hardening transversal:** failure injection storage lleno/no escribible,
   migración incompatible, logging sensible, health/freshness y proceso restart.
10. Revisar criterios de HD-007, regresión, documentación y commit local antes
    de considerarla terminada. No cerrar #12 por tener solo unit tests verdes.

## Límites

No tocamos Core SQL, DB persistente, Desktop físico, firmware ni legacy.
Ningún adapter real implementado ni hardware probado. El protocolo v1 Accepted
no se cambia. Push, deployment, credenciales y hardware real siguen gated.
