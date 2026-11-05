# Historia de omisiones temporizadas — ampliación explícita

2026-11-05, DEC-100/A17. Proveedor Web656c029 y Core12b1554ed publicados con
CI propia SUCCESS. Productor de conflictos sin ganador preparado localmente;
SHA/CI y pruebas finales del consumidor en CURRENT_STATE. No admisión física.

## Mismo flujo y compatibilidad

Reutilizar POST sync/events, principal Edge/scope sync:write, batch explícito2,
UUID/recibos/ingesta transaccional existentes. V1 de batch y de omisión conservan
sus formas cerradas. El tipo automation.occurrence_omitted declarará payload_version2
para run_for o ON indefinido en conflicto mixto DEC-101; payload_version1
conserva sus formas set_state originales. No fabricar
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

Core12 verificado modifica SOLO CHECK de sync_ingest_events.payload_version:
1 o2 exclusivamente si event_type=automation.occurrence_omitted. No nueva tabla,
columna ni ampliación genérica de versiones de eventos. Fresh y upgrade real efímero11→12 verificados; una DB existente no se
actualiza por publicar código. No migrar DB persistente.

Receptor valida scope Edge, identidades/versión conocidas y coherencia de los
hechos originales. Core no tiene archivo de todas las definiciones anteriores:
los hashes/acciones de un conflicto sin ganador son hechos declarados por el
Edge autenticado, no una prueba de definición histórica emitida por el servidor.
No afirmar que se rehashan versiones antiguas ausentes ni comparar contra la
acción actual después de una edición/baja. Las omisiones con ganador sí se
vinculan a su registro inmutable y autoridad originales existentes. Proyecta
execution skipped con acción/estado/duración originales y command_uuid NULL.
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

## Productor local de conflictos sin ganador

AutomationPlanner incluye outbox en su transacción original de cursores,
reservas y compromisos por miembro. Categoría interna automation_omission_v2
selecciona explícitamente versión2; no otro outbox/worker ni topic MQTT.
Mapper conserva su API/nombre anterior; los eventos legacy siguen en batch1.

Cada hecho se reconstruye de ocurrencia y grupo originales validados, incluido
el testigo determinista de duración diferente. Nunca recapturar catálogo,
reloj, cabeza de autoridad o ganador actuales al publicar/recuperar. El Sync
existente recupera vínculos anteriores sin outbox con índice journal(event_type,id)
SQLite14 y LIMIT existente; un recibo terminal no vuelve a crear el mismo hecho.
Perder respuesta/reiniciar repite solo metadatos con UUID/cuerpo/fecha originales.
No requiere recibo de comando/autoridad inexistentes para un conflicto sin ganador.

Mapper compara la fila outbox contra el hecho original antes de enviar. Una
corrupción o scope distinto falla explícitamente. La proyección remota existe
en la consulta de historial actual con motivo/duración originales; la alineación
de vistas A19–A21 sigue después del offline Desktop. Seis pruebas de productor
cubren rollback, recuperación, pérdidas, rechazo terminal y health legacy; suite
completa/SHA/CI en CURRENT_STATE. Omisiones temporizadas con ganador, ingreso
run_for/runner y HIL todavía pendientes. Mezcla ON indefinido definida por DEC-101.

## DEC-101: conflicto mixto sin ganador

Aceptado por usuario: ON indefinido+temporizada simultáneos omite TODOS los
miembros; OFF/safety siguen superiores. El mismo selector, planner, journal y
productor admiten activation_conflict sin otra tabla/cola/migration. Los métodos
con nombre histórico duration_conflict conservan su API; razón y miembros se
reconstruyen de reservas originales. Grupos duration_conflict anteriores
conservan sus bytes/hashes, sin reabrirse por un catálogo posterior.

Payload2 incorpora dos formas cerradas11: duration_seconds propio/testigo
con target_state1, o target_state1 propio/testigo duration_seconds. El testigo
opuesto se selecciona por UUID estable; correlation NULL. No campos ficticios,
comando/autoridad/ACK. Misma identidad y recuperaciones de solo metadatos.
Proveedor actualizado/CI/pin deben preceder al push consumidor. Core12/SQLite14
no cambian.9 fixtures válidos/123 negativos,13 batches espejo; pruebas/CI propias
en CURRENT_STATE. No habilita RUN_FOR físico ni termina A17/#27.

## Omisiones temporizadas con ganador — ingreso interno preparado2026-11-05

Cuando OFF vence a run_for o dos duraciones idénticas coalescen, guardar el
miembro temporizado omitido en journal automations.timed_occurrence_omitted.
La reconstrucción coteja reservas/definiciones, decisión, acción/duración/hash/
revisión del ganador e intento original. El helper comparte comprobaciones de
recibos con v1, pero conserva validación/cuerpo explícitos2 y sus13 campos.
No reinterpretar catálogo, reloj ni autoridad actuales al recuperar/publicar.

El outbox2 enlaza winner_command_uuid para aplicar el filtro de dependencias
ANTES del LIMIT; espera recibos de autoridad y registro originales. Conflictos
sin ganador mantienen vínculo NULL. El mapper compara el hecho completo,
correlaciona la orden ganadora y conserva UUID/fecha. Sync recupera journal sin
outbox de forma acotada en el worker existente; recibo terminal no se reencola.
SQLite14/Core12/contratos compartidos sin cambios, v1 intacto. Falta runner global,
HIL/dosing/calibración y visibilidad final después de offline. Ver CURRENT_STATE.
