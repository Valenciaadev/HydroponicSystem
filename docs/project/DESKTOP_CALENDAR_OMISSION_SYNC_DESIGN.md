# Historia central de omisiones: diseño versionado en Sync existente

2026-11-04. #27/Fase31. Diseño para el siguiente tramo; sin despliegue, DB real,
hardware ni activación de productor. No extender silenciosamente el enum cerrado
de Sync v1: conservar sus validadores/cuerpos/UUID y añadir formato explícito de
batch v2 en el MISMO endpoint sync/events/credencial/scope/outbox/coordinador.
No usar command.failed/rejected ni inventar orden/uptime/ACK para una omisión.

## Hecho exacto inicial

Evento automation.occurrence_omitted, aggregate_type automation_execution,
aggregate_key execution_uuid; payload_version propio1 y occurred_at igual a
decided_at. correlation_uuid es winner_command_uuid; causation_uuid null, sin
atribuir un evento físico inexistente. UUID de evento usa event_uuid_for existente
con sitio/dispositivo y clave automation-omission:{execution_uuid}, sin versión ni
motivo que permitan duplicar una resolución. Batch v2 tendrá namespace v2 propio;
no colisionar con IDs de batches v1 ni cambiar UUIDs/recibos de eventos previos.

Payload cerrado de13 campos: execution_uuid, rule_uuid, rule_version,
definition_hash, scheduled_for, actuator_key, target_state, snapshot_revision,
winner_execution_uuid, winner_command_uuid, authority_change_uuid, reason,
decided_at. Versiones/estados son enteros estrictos, sin bool/float/coerción;
UUID/sha256 canónicos y tiempos UTC6 reales. Identidad de ocurrencia y orden
ganadora deterministas; perdedora y ganadora distintas. Decisión no anterior al
horario. Primera variante solo simultaneous_off/redundant_state, realmente
guardadas por el ingreso actual; otras omisiones requieren variante explícita,
no campos/valores ficticios para rellenar esta forma.

## Receptor y proyección antes del productor

Core11 ampliará únicamente los CHECK necesarios de catálogo Sync/versiones,
reutilizando automation_executions e historial de ingesta. Probar fresh/upgrade10
solo en bases temporales. Misma autorización de sitio/dispositivo sync:write.
Receptor debe comprobar registro v2 GANADOR ya importado: cuerpo/hash/scope,
actuador/instante/UUID de ocurrencia y orden, autoridad histórica automática
original y enlace de ejecución. No pedir que vuelva a ser la cabeza actual.
Para simultaneous_off: perdedora ON/ganadora OFF. Para redundant_state: mismo
estado y UUID de calendario ganador menor. Versiones/hash originales quedan en
el evento; no sustituir acción por definición editada/pausada/soft-deleted actual.

Insertar perdedora automation_executions skipped, acto original set_state,
actuator_command_id null, started_at null y finished_at decidido. Sin command
ficticio, desired/reportado/MQTT/catch-up ni ACK. Recibo y proyección atómicos;
unicidad calendario/instante y UUID impide reescribir ejecución del motor anterior.
Duplicados conservan recibo original antes de ventana automática; conflicto de
contenido/scope/procedencia no reescribe historia. Estado físico del ganador no
reclasifica la omisión: fallo posterior no autoriza replay de la perdedora.

## Productor posterior, misma persistencia

Leer resolución ORIGINAL del journal por execution_uuid, comprobar snapshots/
ganador/intento y derivar authority_change_uuid del registro ganador inmutable.
No recapturar cabeza/definición/reloj actuales. Encolar en outbox existente en la
misma transacción owner y recuperar decisiones previas de forma acotada. Gate:
autoridad→registro ganador→recibo durable→omisión→recibo. Salud/telemetría sin
relación siguen drenando; HTTP idempotente no reintenta actuación física.

Batch v2 valida eventos existentes mediante sus validadores v1 originales y
la variante nueva cerrada por separado; v1 sigue rechazando tipo/versión nuevos.
Publicar/probar receptor/Core11 primero, fijar proveedor y después productor.
Sin fallback de v2 a v1. Antes de componer runner: duplicado/respuesta perdida,
rollback, colisiones con ejecutor anterior, pausa/edición/baja, pérdida de cadena,
precisión, corrupción y concurrencia real sobre MariaDB temporal.

El primer checkpoint prepara SOLO contrato puro/fixtures PHP-Python y esquema,
sin habilitar batch v2 en HTTP ni modificar SQL/Core10/SQLite13. Las pruebas deben
mostrar que el endpoint/validator v1 actuales siguen rechazando el evento nuevo.
Después implementar receptor y batch v2 compatibles explícitos según este diseño.
Run_for/dosis, otras omisiones, retiro legacy, cámara/HIL y A19–A21 siguen pendientes.

## Auditoría de puntos reales para la siguiente implementación

- Core DDL: database/core/ddl/tables/23_sync_ingest_batches.sql limita el batch
  a payload_version1; Core11 debe admitir IN(1,2). El CHECK de payload_version en
  24_sync_ingest_events.sql permanece1, porque el payload del evento nuevo es su
  primera versión. Ampliar además sync_ingest_events_ck_event_type_aggregate;
  no otra tabla/columna. Actualizar fresh install, migration010→011 y verificadores.
- 24_sync_ingest_events.event_payload LONGTEXT conserva cuerpo original y su
  event_hash; usarlo para procedencia, no guardar solo motivo en ejecución.
- 21_automation_executions.sql ya admite skipped con error_message no vacío,
  started_at NULL y finished_at no NULL; preserva unicidad regla/instante y comando.
  No ampliar estados ni inventar actuator_command_id por importar esta historia.
- Web SyncController.store llama SyncBatch::validateEnvelope; SyncIngestRepository
  vuelve a llamar validateSingleEvent por cada elemento y proyecta dentro de su
  transacción con recibo. Seleccionar versión explícita en AMBOS puntos, dejando
  v1 intacto. La proyección nueva queda en match existente, sin otro repositorio
  de ingesta/servicio. Los elementos anteriores del batch v2 usan su validador v1.
- UUID de batch v1 depende de dispositivo y lista ordenada de UUID de eventos.
  V2 necesita namespace propio para que sobre diferente no colisione con v1.
  UUID/recibos de eventos existentes se conservan entre batches; no reejecutarlos.
- El contrato puro actual NO valida ganador/autoridad contra DB: esos vínculos
  requieren receptor. No activar mapper/HTTP v2 por haber pasado36 contratos.

Verificación del corte puro: PHP36/421 aserciones por plataforma, Python12 por
plataforma, seis nuevos en cada lenguaje. Root12 guards/pins y13 espejos canónicos
PASS, Mobile28 operaciones intactas. Contratos nuevos no debilitan v1: los tests
comprueban rechazo actual y ausencia de registro de comando ficticio. Commits y
CI exactas se registran en CURRENT_STATE. No SQL ni ejecución nuevos por esta auditoría.

## Implementación local del receptor — 2026-11-05

Core11 conserva34 tablas y las columnas actuales. Migration011 amplía SOLO
CHECK de batch payload_version IN(1,2) y el par evento/aggregate de omisión;
evento payload_version permanece1. Verificador propio crea fresh y restaura
CHECK reales Core10 antes de upgrade;24 comprobaciones PASS, conservando cuerpo,
hash, UUID, recibo y precisión históricos. Registro local fresh/upgradev7 también
PASS45 checks. Toda prueba en contenedor propio tmpfs; DB persistente intacta.

Web tiene receptor local en la MISMA ingesta, con batchv2 explícito y v1 intacto.
Valida registro/autoridad/ocurrencia GANADORA originales y motivo; inserta skipped
sin crear orden ni modificar estados/MQTT. SQLite45 API/338 aserciones PASS;
suite Laravel670/5509 PASS; OpenAPI/contratos focales36/1406 PASS tras documentar
la selección explícita. MariaDB Windows6 nuevas/59 aserciones PASS5.19s, incluidos
rollback final y dos lotes diferentes concurrentes con mismo UUID y cuerpo igual
o conflictivo. Ver resultados finales Linux/publicaciones en CURRENT_STATE.
Productor Edge, selección HTTPv2 y runner NO compuestos por este bloque.

## Auditoría del productor existente — siguiente unidad

No otro mapper/coordinador/cola: extender el mapper actual conservando su API
pública y contratos v1. Si el lote contiene automation.occurrence_omitted, usar
batchv2 y su namespace; lotes exclusivamente anteriores mantienen versión1/UUID
anteriores. HTTPS selecciona validador por versión explícita, sin downgrade.

Punto atómico real: CommandCoordinator.submit_calendar/admit, después de
record_automation_omission y antes de salir de la transacción owner. Helper de
aplicación lee automation_omission original, registro ganador y autoridad original,
añade authority_change_uuid y valida los13 campos; enqueue_outbox existente con
clave automation-omission:{execution_uuid}. No import application desde SQLite.

Outbox ya dispone command_uuid/índice; _command_link puede asociar este topic al
winner_command_uuid SIN convertir la omisión en comando. pending_sync_outbox ya
filtra dependencia local antes de LIMIT; reutilizar esa guarda para que omisiones
esperando recibo ganador no oculten salud/telemetría. Mapper valida recibos reales
del ganador y su autoridad, no cabeza actual. Bloqueo/rechazo de registro ganador
ya tiene journal explícito; omisión permanece local sin inventar recibo central.

Recuperación acotada: seleccionar journal automations.occurrence_omitted sin la
identidad outbox original ANTES de LIMIT, en flush existente. Helper revalida
snapshot/ganador/intento y decisión UTC original; nunca recalcular con catálogo,
reloj o autoridad actuales. Sin nueva columna/tabla. Auditoría posterior detecta índice de journal necesario:
SQLite14 agrega solo(event_type,id), documentado en DESKTOP_CALENDAR_OMISSION_PUBLICATION.md.
Pruebas: transacción rollback completa, reinicio antes/después de enqueue,
respuesta perdida, dependencias pendientes/rechazadas sin bloquear otras lecturas,
mezcla v1/v2 y corrupción explícita, invariancia de frames físicos. Sin runner.
