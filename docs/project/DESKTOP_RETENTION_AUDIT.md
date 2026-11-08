# Auditoría de retención Edge — 2026-11-07

Estado: AUDITORÍA/DATOS SINTÉTICOS, no GC implementado/activado. Política aceptada:
30 días de registros confirmados, nunca purgar pendientes. Conservar pruebas de
autoridad, recuperación e idempotencia activas. No otra DB/servicio/cola por limpieza.
Core12/SQLite14 vigentes; SQL real/Jetson/VM/DB persistente no se tocaron.

## Hechos verificados en fuente

* event_store.py define outbox pending/sent con receipt_status accepted/duplicate/
  rejected, receipt_json y terminal_at. record_outbox_receipt copia en terminal_at
  el received_at ORIGINAL del recibo Core, incluso al recuperarlo como duplicate;
  no significa hora local de llegada. mark_outbox_sent legacy NO agrega recibo.
* TelemetryCoordinator usa claves previsibles indexadas por UK outbox:
  telemetry:{boot}:{seq}:{index0..5} y telemetry-batch:{boot}:{seq}. Sync mapper
  adjunta al mismo evento los IDs del resumen y muestras. No buscar muestras con
  escaneo JSON de toda la outbox: se pueden consultar hasta seis claves originales.
* telemetry_samples referencia telemetry_batches. Un lote cerrado evita aceptar
  otra muestra tardía aunque el payload ya no exista; borrar también ese marcador
  permite reabrir el mismo boot/seq como nuevo. No equivale a autorización física.
* control_authority_heads referencia changes; changes referencia previous, command
  y outbox. La cadena causal no puede cortarse por edad sin invalidar prueba/FK.
* Recuperadores de journal seleccionan hechos SIN outbox por clave original.
  Borrar solo el envío conservando el journal vuelve a seleccionarlo; puede
  recrear metadata o fallar por evidencia incompleta. Debe tratarse como conjunto.
* latest_telemetry se usa en snapshots locales y SmartRuleRunner. Filtra sensor
  y ordena observed_at/boot/batch/index; esquema14 no tiene índice para esa lectura.

## Experimentos ejecutados, exclusivamente en DB nueva temporal

Artefacto workspace .artifacts/retention-audit-20261107.py y resultado JSON homónimo:

| Comprobación | Resultado observado |
|---|---|
| Borrar muestras y marcador de lote cerrado | Mismo sample pasa a inserted |
| Borrar muestras conservando marcador cerrado | Mismo sample queda late |
| Borrar outbox referenciada por autoridad viva | FK lo impide; rollback |
| sent legacy sin receipt | No está confirmado |
| Borrar outbox dejando journal policy | Se selecciona para recuperación |
| Integridad tras ensayos | ok; DB temporal eliminada |

Esto prueba riesgos de una limpieza ingenua; no acredita una implementación GC ni
que se pueda compactar todo el historial por fecha. No se usaron datos reales.

Segundo artefacto .artifacts/retention-latest-read-audit-20261107.py, JSON homónimo:
fixture5000 lotes/30000 muestras,24 lecturas con query REAL trazada. Sin índice:
SCAN telemetry_samples + TEMP B-TREE,344.382ms. Índice candidato compuesto por
(sensor_key, observed_at DESC, boot_id DESC, batch_seq DESC, sample_index DESC):
SEARCH por sensor,0.492ms, mismos valores/filas/integridad. Medición LOCAL sintética,
no garantía de latencia Jetson/carga real. CREATE INDEX ocurrió SOLO en esa fixture;
no se modificó schema/migration vigente. A30d/15s hay aproximadamente1036800 muestras:
justifica resolver el acceso antes de añadir más consultas periódicas.

## Diseño mínimo propuesto para siguiente unidad

1. Preparar índice de latest_telemetry, potencial SQLite15 SOLO índice; verificar
   fresh14→15, rollback de fallo, reabrir, datos/hash/filas idénticos, query plan y
   rechazo explícito de lector14. No cambiar Core/wire/IPC ni asumir deploy/migración
   real. Pruebas que afirman versión ACTUAL deben usar SCHEMA_VERSION; conservar
   constantes históricas donde prueban específicamente un upgrade antiguo.
2. Selección read-only/dry-run acotada por lote para limpieza de volumen de
   telemetría, usando UK existentes y como máximo seis muestras por lote. Confirmar
   recibo coherente accepted/duplicate y fecha Core original; validar UTC, nunca
   deducir confirmación de sent/attempts/antigüedad de observed_at sola.
3. Mantener pending, open, pending_calibration, rejected/no confirmado, sent legacy,
   evidencia/recuperación activa, heads/ancestros y snapshot/cursor/versión usados.
   Conservar últimos valores necesarios para lectura local y marcadores compactos
   que impiden reapertura de lotes; no añadir otra tabla antes de necesitarla.
4. Mutación futura SOLO tras verificar el plan: transacción del mismo owner,
   lotes pequeños y conjuntos coherentes journal/outbox/payload. Ningún VACUUM
   bloqueante en ciclo serial. Sin otro housekeeping service ni limpieza al logout.
5. Probar frontera30d, fecha futura/inválida, duplicado con recibo antiguo, backlog
   viejo pendiente, rechazo, respuesta perdida, FK, restart, corte dentro del lote,
   reloj incierto y ausencia de reenvío de metadata/actuación. Medir pins y volumen.

No declarar completada la retención30d al podar solo telemetría: identificar aún
qué metadata confirmada puede compactarse sin romper dedupe/pruebas originales.
Retener prueba activa puede superar30d; exponer conteos, no prometer DB de tamaño
fijo. La auditoría es continuidad para #27, no una instrucción de borrar datos.

## Estado de publicación del trabajo previo

Desktop7173670bcece1f022ee8cc7cd721011ffafdb5b4 publicado, CI propia42348941792
pendiente al escribir. Windows831 ejecutadas/56 skips yLinux877/10 skips PASS
(887 enumeradas por plataforma), sin código modificado después de esa verificación.
Web8e1dc41 y Desktopb9b6868 previos con CI propia SUCCESS. C02 separado intacto.
Este documento local acompañará el siguiente checkpoint funcional; no push que
solo documente un push. A17/#27 OPEN; cámara/HIL/dosing/A19–A21 pendientes/orden.
