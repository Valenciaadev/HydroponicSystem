# Continuidad local ante fallo remoto permanente — 2026-11-07

Auditoría tras composición4397c69 local y productor bca92c5 publicado. Alcance
mínimo de DEC-035/088: un error de autenticación/configuración API/MQTT no debe
cerrar serial, store, calendarios/reglas instalados ni acceso local. No modifica
qué órdenes se admiten, permisos ni autoridad; no cambia source of truth.

## Cambio interno previsto

* AdapterSupervisor conserva comportamiento fatal por defecto (serial/bugs).
  Solo las instancias API/bus remotas mantienen su tarea en espera de stop tras
  PermanentAdapterError, health failed y sin reconexión automática. finally sigue
  cerrando/drenando adapter; no listener/worker/proceso adicionales.
* SyncWorker y CatchUpWorker contienen SOLO PermanentAdapterError de sus llamadas
  remotas y quedan en espera, con diagnóstico fijo/categorizado, sin secretos ni
  fallback humano/legacy. Lo pendiente continúa pendiente. Transient/429 mantienen
  backoff/reconexión automáticos existentes; no requerir pulsar Actualizar.
* Componentes sync/command_feed/policy_feed visibles en HealthMonitor cuentan
  como degradación remota, con liveness y uso local disponibles si store/serial
  están sanos. No ocultar el fallo por un connect ONLINE de otro componente.
* StoreError, error inesperado y conflicto idempotente NO se absorben. Protección
  serial y límites del hardware siguen intactos. No autoriza WRITE real ni deploy.

Un error permanente requiere intervención administrativa en su configuración;
esta unidad no implementa hot reload de credenciales ni genera/lee secretos reales.
Cierre de UI/logout no cambia este lifecycle. No apagar cultivo/cámara por UI.

## Pruebas requeridas

Runtime completo con caché aprobada y API rechazada continúa serial/calendario,
misma tarea/counters, intento único sin ACK ficticio y diagnóstico remoto visible.
Fallo de connect permanente no provoca reconexiones ni termina núcleo local.
Stop drena/cierra el adapter; cancelación se propaga; defaults serial fatales
intactos. Pruebas de StoreError/bug conservan fallo, rechazo de credenciales no
vacía la caché ni marca los eventos como confirmados.

Límite separado por auditar: ProtocolViolation puede proceder de respuesta
remota o de datos locales. NO capturarlo indiscriminadamente: preparar una
clasificación en la frontera HTTP/feeds antes de aislar esa categoría. Hasta
entonces no declarar continuidad completa/A17 aceptada. Retención30d, cámara,
serial real/HIL/dosificación y A19–A21 mantienen sus pendientes.

## Implementación en validación — 2026-11-07

Franja permanente implementada con close antes de espera y salida/cancelación
controladas. Health agrega sync/command_feed/policy_feed como degradación remota
sin ocultar readiness local. Config/API/bus son los únicos supervisores aislados;
serial conserva default fatal. Sin nuevos componentes runtime ni cambios SQL/API.
Un error de cleanup sigue fatal. Se reprodujo una carrera cancel/close terminado
que perdía cancelación al esperar con wait_for en Python3.10; mismo helper existente
_operation_or_stop ahora drena esa fase con su timeout original.15 focales PASS
incluyen cancelación, cleanup, defaults y negativos Store/Protocol/Conflict/bug.
Flujo runtime con setup/auth remotos fallidos conserva cache/COMMAND único y
pending sin recibo:2 pruebas PASS7.290s, peer sin ACK físico. Regresión total aún
en vuelo al escribir; comprobar CURRENT_STATE para resultado y SHA/CI.

## Regresión final — 2026-11-07

877 Edge enumeradas por plataforma: Windows821 ejecutadas/56 skips PASS116.324s;
Linux867 ejecutadas/10 skips PASS45.692s. Ocho casos nuevos (siete unitarios y un
flujo con setup/auth como subcasos);15 focales de lifecycle/negativos PASS0.943s
y2 flujos PASS7.290s. Mismas tareas/timeout/DB/contratos, sin hardware ni red real.
No test en vuelo. Logs workspace .artifacts/remote-*20261107.log.

La primera prueba quiet de aislamiento quedó esperando; se detuvo solo por PID
comprobado. Diagnóstico acotado20s reprodujo la carrera cancel/close terminado;
se corrigió con el primitivo existente, sin ampliar límites ni desactivar casos.
Se mantiene ProtocolViolation fuera de esta contención: distinguir respuesta
externa de dato local es el siguiente bloque, nunca capturarlo indiscriminadamente.
No afirmar #27 completa ni HIL/arm64/piloto acreditados por esta regresión.
