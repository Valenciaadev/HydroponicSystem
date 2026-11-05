# Historia de omisiones temporizadas — ampliación explícita

Diseño local2026-11-05 para DEC-100/A17. No proveedor/productor activos aún.

## Mismo flujo y compatibilidad

Reutilizar POST sync/events, principal Edge/scope sync:write, batch explícito2,
UUID/recibos/ingesta transaccional existentes. V1 de batch y de omisión conservan
sus formas cerradas. El tipo automation.occurrence_omitted declarará payload_version2
solo para candidato run_for; payload_version1 conserva set_state. No fabricar
target_state, ganador, orden, grant o ACK para representar un conflicto.

Comunes (10): execution_uuid, rule_uuid, rule_version, definition_hash,
scheduled_for, actuator_key, duration_seconds, snapshot_revision, reason, decided_at.
Duración entera1..4294967295 del feed/historia, no permiso de registro/admisión
físicos. Actuadores reversibles existentes; tiempos UTC6 y UUID deterministas.

- simultaneous_off / redundant_duration: añadir winner_execution_uuid,
  winner_command_uuid y authority_change_uuid. Envelope correlaciona la orden
  ganadora ORIGINAL; receptor comprueba recibo/definición/acción/autoridad de
  esa admisión. OFF requiere ganador set_state0; redundante requiere run_for de
  igual duración. El candidato pierde, no tiene comando ni ACK propios.
- duration_conflict: añadir witness cerrado con execution_uuid, rule_uuid,
  rule_version, definition_hash, snapshot_revision, duration_seconds. El testigo
  es otra ocurrencia del MISMO actuador/instante y duración diferente, declarada por el Edge autenticado y vinculada
  a identidad/versión/hash originales. Elegir determinísticamente el menor UUID de
  ocurrencia original que tenga duración diferente. Envelope correlation_uuid
  NULL: no ganador/orden/autoridad física admitida que pueda correlacionarse.

El testigo hace cada hecho de tamaño acotado e independiente del número total de
calendarios del grupo. La pertenencia original permanece comprometida por hash
en el journal local; publicar una omisión por ocurrencia con clave estable
'automation-omission:{execution_uuid}'. El mismo UUID no cambia por editar
regla/duración; contenido distinto es conflicto, no otra ejecución.

## Proveedor antes de consumidor

Core12 propuesto modifica SOLO CHECK de sync_ingest_events.payload_version:
1 o2 exclusivamente si event_type=automation.occurrence_omitted. No nueva tabla,
columna ni ampliación genérica de versiones de eventos. Mantener Core11 hasta
probar instalación nueva y upgrade real efímero11→12. No migrar DB persistente.

Receptor valida scope Edge, identidades/versión conocidas y coherencia de los
hechos originales. Core no tiene archivo de todas las definiciones anteriores:
los hashes/acciones de un conflicto sin ganador son hechos declarados por el
Edge autenticado, no una prueba de definición histórica emitida por el servidor.
No afirmar que se rehashan versiones antiguas ausentes ni comparar contra la
acción actual después de una edición/baja. Las omisiones con ganador sí se
vinculan a su registro inmutable y autoridad originales existentes. Proyecta
execution skipped con action_key run_for/duración original y command_uuid NULL.
Rechazar si ya existe intención/ejecución física propia incompatible. No MQTT,
catch-up, estado deseado/reportado ni evidencia física. Validación del testigo no
exige que su evento llegue primero; sí que su UUID de calendario y esa versión sean conocidos (versión actual no menor).
El conflicto lógico sin ganador no declara una autorización de actuación;
conserva identidad de dispositivo autenticada, versiones y fecha de decisión.

Probar PHP/Python/esquemas/fixtures byte a byte, negativos estrictos, v1 intacto,
idempotencia/edición/baja/reordenamiento, rollback y concurrencia MariaDB reales.
Después publicar proveedor y verificar CI/pin; SOLO entonces activar mapper y
recuperación en outbox/Sync existentes, sin reenviar actuaciones físicas.
Admisión run_for/runner/dosing/calibración/HIL continúan separados y pendientes.
