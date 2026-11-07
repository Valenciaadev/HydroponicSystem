# Respuestas remotas inválidas y continuidad — 2026-11-07

Después de4397c69/b9b6868 publicados (CI42346705308 en curso), clasificar SOLO
validación de respuesta externa, sin capturar ProtocolViolation globalmente.
No otro transporte/API/worker/DB ni cambio del contrato wire o autorización.

## Frontera

RemoteProtocolViolation hereda ProtocolViolation y TransientAdapterError: sigue
siendo rechazo cerrado, ahora con backoff automático. Se genera en HTTPS al
leer JSON/tamaño/content-type/envelope/recibos/ETag/definiciones de respuesta;
validación de solicitud local, scope y serial conservan ProtocolViolation base.
Validadores compartidos se invocan con un helper estrecho SOLO para valores
recibidos; captura ProtocolViolation, no StoreError/bug/KeyError/cancelación.

Consistencia entre páginas de feeds de calendarios/reglas y envelopes de catchup
se etiqueta remota después de leer API. Revisión cacheada local inválida y fallos
al instalar/persistir siguen críticos. Última copia íntegra no se borra ni reemplaza
por datos parciales/incorrectos. Cambios concurrentes de store no se ocultan.

Sync conserva originales/UUID/batch; respuesta inválida a POST no es ACK ni
permite nueva actuación. Reintento de metadata idempotente ya existente, con
last_error_code fijo sync.remote_response_invalid y sin contenido sensible.
Workers muestran DEGRADED_REMOTE mientras se reintenta y limpian ese diagnóstico
al recibir una respuesta válida; errores permanentes siguen intervención, según
el bloque anterior. Política no depende del botón Actualizar.

## Validación requerida

Negativos HTTP conservan rechazo cerrado y ahora son reintentables; solicitudes
locales inválidas no hacen HTTP y NO se etiquetan remotas. Feed parcial inválido
conserva copia/cursor tras restart; nuevo intento válido instala automáticamente.
Recibo ilegible/respuesta perdida reenvía exactamente metadata, nunca COMMAND.
Runtime/core/health siguen activos mientras API retorna datos inválidos. Store,
conflicto idempotente y bug inesperado conservan fallo. Sin hardware/DB reales.
Cámara/HIL/dosificación/retención30d y A19–A21 siguen pendientes; #27 OPEN.

## Implementación local verificada — 2026-11-07

887 Edge enumeradas por plataforma: Windows831 ejecutadas/56 skips PASS130.835s;
Linux877 ejecutadas/10 skips PASS50.697s. Diez casos nuevos: seis frontera HTTP/
workers, metadata/restart, cache parcial, runtime continuo y prioridad de
clasificación entre endpoints. Focales70 PASS5.808s y19 PASS6.367s. Log workspace
.artifacts/remote-protocol-*20261107.log. Sin prueba en vuelo, hardware ni red real.

Solo se etiquetan respuestas/revisiones/páginas/recibos recibidos. Solicitud local
fuera de scope/JSON/batch y metadata cacheada inválida conservan fallo base y no
hacen HTTP. Store/bug/KeyError/ValueError no se transforman por el helper. El
wire/catálogos/permisos/Core12/SQLite14/locks no cambian. No otro servicio/tarea.

Health no limpia el fallo Sync durante idle/backoff sin recibo. Respuesta válida
lo limpia automáticamente; Retry-After conserva precedencia y una desconexión
simultánea genérica no esconde la respuesta inválida. Se corrigió esa prioridad
tras reproducirla al iniciar el runtime, sin relajar validadores ni timeouts.
Source principal y pruebas de aplicación verifican idempotencia, no ACK físico.

Siguiente auditoría: retención30d aceptada con pendientes y pruebas activas fijados;
terminal_at de outbox conserva fecha ORIGINAL del recibo servidor, no fecha de
entrega local. Sent legacy sin receipt NO equivale a confirmado. No implementar
borrado por fecha aislada ni podar autoridad causal por antigüedad. Ver continuidad
para publicación/CI exactas. HIL/cámara/dosing/aceptación aún pendientes; #27 OPEN.
