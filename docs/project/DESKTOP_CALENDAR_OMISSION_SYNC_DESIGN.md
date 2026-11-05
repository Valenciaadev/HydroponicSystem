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
