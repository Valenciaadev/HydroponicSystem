# Historial central de descartes de calendario — diseño2026-11-06

Alcance: continuar A17/#27 después del runner publicado ec22f3c. No cambia cuándo
se omite una tarea: publica decisiones terminales que el owner ya conserva en
automations.policy_skipped. No otra API/DB/cola/worker ni permiso de actuación.

## Forma compatible y acotada

Misma ruta Sync/events, credencial Edge/sitio/dispositivo y batch2. Mismo evento
automation.occurrence_omitted, payload2, identidad automation-omission:{execution}.
Core12 ya permite esa combinación; no requiere migration adicional. Añadir una
variante cerrada discriminada por razones distintas, conservando EXACTAMENTE
las formas anteriores y rechazo v1. Publicar/verificar proveedor antes de pin y
productor; un servidor antiguo no debe recibir la nueva variante.

Diez campos: execution_uuid, rule_uuid, rule_version, definition_hash,
snapshot_revision, scheduled_for, action, reason, decided_at, proof. Actor/scope
no duplicados en cuerpo: proceden del principal y la ruta. correlation/causation
NULL: no existe orden propia, ganador o ACK. UUID de ocurrencia original y UTC6.
Action conserva set_state, run_for o nutrient_dose original del feed. La cantidad
lógica de nutriente se transporta como decimal CANÓNICO string con3 decimales,
igual al criterio Sync existente; no se calcula calibración ni tiempo físico.

Razones y proof cerrados:

* misfire: kind+grace_seconds1..3600; decisión estrictamente después de due+gracia.
* local_priority: kind+change_uuid; autoridad local original del mismo scope.
* authority_changed: kind+requested_change_uuid+observed_change_uuid distintos;
  requested automático y antecesor histórico de observed, cadena acotada1000.
* external_hold: kind+hold original con actuator_key (propio o *), command_uuid,
  hold_until y updated_at; periodo contiene decidido. Timestamps del hold se
  preservan UTC con3 o6 decimales, no se vuelven a capturar al sincronizar.

Las dos razones de autoridad solo admiten los tres actuadores reversibles del
contrato de autoridad. Misfire/hold pueden declarar acciones lógicas del feed,
incluida dosificación, sin habilitarlas físicamente.

## Evidencia y persistencia servidor

Receptor reutiliza transacción/recibos/idempotencia/ventana existente. Bloquear
fila de actuador antes del catálogo/historial, igual al ingreso actual. Validar
calendario conocido con techo de versión suficiente, nunca reinterpretar su
acción/hash al editar/deshabilitar/borrar. Core no archiva todas las definiciones:
gracia, definición y hold son hechos del Edge autenticado, no prueba central de
un JSON histórico que el servidor no tiene. El hold externo puede identificar
intervención observada sin registro central: no fabricar ni exigir un comando
local falso para darle nombre. Si es conocida como automation, rechazar ese hold.

Las referencias de autoridad sí deben existir en historial inmutable, cotejar
scope/forma/hash y fecha original, sin comparar con head actual. El productor
espera sus recibos originales ANTES de enviar el hecho. Para authority_changed
caminar la cadena original, sin inferir permiso ni cambiar autoría por reloj.
No deducir expiración del periodo humano solo sumando UTC: su temporizador local
ya valida anclas monotónicas; la proyección declara historia, no actuación.

Crear automation_execution skipped con acción/valores originales, finished_at
decidido y motivo, command_id/started_at NULL. Rechazar colisión con cualquier
comando/ejecución propia. No modificar estados, outbox de órdenes, autoridad,
feed, MQTT ni evidencia física. Duplicado devuelve recibo original aun después
de30d, edición/baja o nuevos cambios de autoridad, conforme Sync existente.

## Secuencia y verificación

1. DTO puro PHP/Python, schema y fixtures espejo de positivos y negativos; v1 y
   omisiones2 anteriores intactos. No transporte/productor todavía.
2. Receptor Web sobre las MISMAS tablas Core12: API/scopes, rollback, duplicados,
   orden de autoridad, edición/baja, acción original y cero efectos físicos;
   concurrencia MariaDB temporal con las guardas existentes. Publicar proveedor.
3. Fijar SHA verificado del proveedor en Ecosystem; añadir mapper/journal/outbox
   existentes, recibos de autoridad filtrados antes del LIMIT, recuperación de
   journal sin outbox, pérdida de respuesta/reinicio sin repetir actuaciones.
4. Solo después componer feed/tick en worker existente. HIL/cámara/calibración,
   retención segura30d y aceptación siguen pendientes; A19–A21 después de Desktop.

No desplegar, migrar DB persistente ni activar hardware por este diseño. C02
permanece local separado en Web/infra/c02; nunca incluirlo por git add global.

## Implementación local verificada — 2026-11-06

Proveedor Web8e1dc41252a969bfa11b96915d79e1c2c59e67a4 publicado y CI42344026226
SUCCESS. Consumidor local fija ese SHA;20 mirrors + manifiesto Mobile =21 checks,
16 pruebas root de pin/drift PASS. Las13 formas batch anteriores conservadas.

Planner agrega journal/cursor/ocurrencia/outbox en la misma transacción del owner;
mapper reconstruye desde automation_policy_skip y compara los bytes originales.
Scope coincide y cantidades lógicas se serializan a3 decimales sin redondeo.
Depende de recibos de autoridad originales cuando corresponde; SQL filtra esa
espera ANTES del LIMIT1000, no bloquea health por más de mil descartes esperando.
Recibo corrupto o evidencia ausente falla explícitamente antes de HTTP. Un hold
observado sin registro no necesita ni fabrica orden central.

Flush existente recupera hasta limit hechos antiguos por idx_journal_type_id y
clave única de omisión, sin tabla/migration/cola/worker adicionales. No recaptura
reloj, head ni definición. Un recibo terminal rechazado no vuelve a publicarse.
Respuesta perdida reintenta solo metadata con UUID/batch/acción/fecha idénticos.
Los historiales siguen sin comando/ACK físicos. No retención/purga en este cambio.

Verificación:856 Edge enumeradas por plataforma. Windows800 ejecutadas/56 skips
PASS112.010s; Linux846 ejecutadas/10 skips PASS23.281s. Once pruebas nuevas Sync,
cuatro contractuales y una de índice/límites;19 runner previas incluidas.
Laravel844/6863 PASS32.82s, MariaDB17/244 Win9.65s yLinux72.09s PASS.
Contratos12 positivos/100 negativos/25 batches compartidos, v1 cerrado intacto.

Incidentes de verificación: ejecución Windows sin permisos del sandbox quedó
sin salida; se detuvieron SOLO los dos PID del test comprobados y la ejecución
con permisos pasó. Primera fixture Linux omitía services/local_read_client.py y
fallaron9 pruebas IPC; se corrigió el archivo de entrada del harness, sin cambiar
fuente ni guardas, y suite completa pasó. Fixtures MariaDB/Linux limpiadas.
Logs workspace .artifacts/policy-*20261106.log, imagen Python local y wheels
pytz/paho fijados por hash, red deshabilitada. No prueba arm64/HIL/servidor real.

Próximo: publicar/verificar este consumidor y componer feed/tick preparados en
CommandRecoveryWorker existente, respetando lifecycle/owner y pruebas simuladas.
Run_for físico/dosing/calibración, cámara, retención30d segura y aceptación siguen
sujetos a su evidencia. A19–A21 DESPUÉS de Desktop; #27 no cierra por esta unidad.
