# HydroBox Edge

Estado: **HD-007 EN IMPLEMENTACIÓN / SIMULATION ONLY**

Runtime Edge moderno y aislado para Jetson y desarrollo local. Esta carpeta no
reutiliza el Edge legacy, no contiene secretos y no abre serial, MQTT, API ni
hardware mientras solo se usen los adapters `fake`/`disabled`.

## Baseline actual

- CPython objetivo: 3.10; paquete PEP 621 independiente del Desktop.
- Core actual sin dependencias externas; locks vacíos y deterministas.
- Configuración únicamente mediante variables `HYDROBOX_EDGE_*` explícitas.
- Producción rechaza adapters fake, serial deshabilitado y ausencia total de
  transporte central.
- SQLite local con WAL, migración v1, journal y outbox idempotente.
- Health separa storage, hardware y conectividad remota.
- Logging JSON/texto redacta campos sensibles.
- Codec Edge independiente validado contra todos los fixtures físicos v1.
- Fakes serial/MQTT-like programables y supervisor cancelable con backoff.
- Timeouts connect/handshake/close y cleanup de tareas en cancelación; un cierre
  fallido impide reconectar. Los adapters deben cooperar con la cancelación.
- Framing incremental con buffer máximo de 512 bytes, timeout parcial,
  LF/CRLF y descarte de líneas inválidas integrado al enlace físico simulado.
- Handshake exige las 12 capabilities canónicas y activación explícita.
- Enlace físico simulado con un reader, writes serializados, heartbeat `armed`,
  detección stale, reconexión y shutdown cancelable.
- Commands se persisten antes del envío; `sent != ACK`, expiry, retry/QUERY
  temporizados, recovery durable y replay entre sesiones están protegidos.
- ACK, errores, reported state y telemetría alimentan journal/outbox durable;
  zero y missing permanecen distintos.
- Fake API modela idempotencia, conflictos, rate limit y command cursors.
- Tests usan directorios temporales y no conectan servicios reales.

Verificación del checkpoint `d97f1b0`: **71/71 tests Edge** con Python 3.10.11.
El composition root del proceso, batches/freshness y API/sync final
siguen pendientes; detalle en `../docs/project/EDGE_IMPLEMENTATION_STATE.md`.

Los adapters reales `pyserial`, `mqtt` y `https` todavía no están
implementados. Elegirlos no inicia una conexión; el runtime productivo seguirá
fail-closed hasta que existan y estén verificados.

## Verificación

Desde la raíz Desktop, con un intérprete CPython 3.10:

```powershell
./edge/scripts/verify.ps1 -PythonPath <python-3.10>
```

```bash
./edge/scripts/verify.sh /path/to/python3.10
```

El override de versión de los scripts solo permite validar compatibilidad local
durante desarrollo. No cambia el baseline ni autoriza release/deployment.

## Configuración segura

Copiar los nombres de `.env.example` a un mecanismo local no versionado y
reemplazar `<absolute-state-directory>`. El runtime no carga `.env` desde el
directorio actual.

Pruebas seguras disponibles:

```text
python -m hydrobox_edge --check-config
python -m hydrobox_edge --self-test
```

`--self-test` solo abre la base SQLite indicada y la cierra. No inicia adapters.

## Límites vigentes

- no deployment ni servicios systemd;
- no credenciales, broker, API o DB central reales;
- no serial, pinout, wiring, flash o cargas físicas;
- no importar `Legacy-Reference/` ni `Firmware/`;
- cambios incompatibles al protocolo v1 requieren HARD GATE.
