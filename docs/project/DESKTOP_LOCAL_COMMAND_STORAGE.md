# Registro local — almacenamiento Core v8 y frontera de despacho

## Vigente2026-10-25: metadata de autoridad, no control manual activado

Desktop512b7ab LOCAL prepara SQLite Edge v9 (independiente de Core v9).
Mantiene el mismo owner/SQLite/inbox/outbox/Sync/HTTPS: dos tablas de autoridad
para historial/cabeza, sin segunda cola ni proceso de ejecución. Migration9
reconstruye inbox transaccionalmente copiando sus nueve columnas originales
para ampliar CHECK de origin; conserva payload/hash/status/fechas e IDs.
No backfill de generaciones/autores. Fresh/v8→v9 y rollback de esquema/datos,
reinicio y contención concurrente verificados solo en SQLite temporal.

Origen local_recovery exige procedencia original y transacción; no se hace
pasar por regla. Está EXCLUIDO de pending_commands antes del límite: no puede
entrar al recorrido físico legacy ni quitar turnos a órdenes externas por
existir como metadata preparada. CommandCoordinator.submit no lo admite aún.

Historial/cabeza/publicación se guardan atómicamente. Sync valida recibos del
predecesor y registro original antes de publicar un cambio, uno por flush.
Luego persiste recibo de autoridad antes de exportar resultados recovery.
Resultados de reglas conservan su contrato previo. Recibos genéricos no pueden
liberar autoridad; repetir un cambio no retrocede cabeza ni renueva el periodo.
Conflictos retienen descendientes/resultados y otros actuadores/telemetría drenan.
Los detalles de pruebas/CI y limitaciones vigentes están en CURRENT_STATE y
DESKTOP_LOCAL_COMMAND_SYNC_AUDIT. No timer, v2 ejecutable, IPC WRITE ni hardware
activados por estos métodos. No schema Core ni contratos JSON compartidos cambiados.

## Corte anterior: registro/recibo durables y exportación selectiva de resultados

2026-10-24. Desktopb9a11f0/8d72c7b PUBLICADOS; CI40145357070 terminó con spine
SUCCESS y job/global FAILURE solo uploader/cuota2026-10-25T00:21:20Z. Edge377/8
skips9.490s, Desktop2356/9 skips209.642s, Protocol18,peer2, MariaDB registro5/34,
Web200/2674, harness3 PASS0.932s, Android BUILD SUCCESSFUL8m30s y spine8 PASS.
Sin rerun/borrado/pago ni verde integral. Esa CI no cubre Desktopecc259d,
PUBLICADO con00ec5a2 y verificado en propia CI40146797973: spine SUCCESS,
job/global FAILURE solo uploader/cuota00:44:49Z. Edge397/9 skips9.058s,
Desktop2356/9 skips247.133s, harness4 PASS1.385s y Android BUILD SUCCESSFUL9m3s;
resto de resultados exactos en CURRENT_STATE. Sin rerun/borrado/pago nuevos.

ecc259d integra registro en el MISMO SyncCoordinator/adapter HTTPS/CentralApi:
uno por tick con timeout/TLS/token Edge previos. Envía exclusivamente los hechos
originales de inbox; no llama submit/recovery ni serial. El recibo válido liga
UUID+hash, queda en el outbox existente bajo transacción y solo después se
exportan command_received/accepted/result dependientes. El estado físico puede
ser terminal antes de registrar: no se usa pending_commands como inventario.

SQLite Edge v8 añade UNA columna nullable command_uuid a outbox e índices.
Permite filtrar resultados retenidos ANTES del límite de1000, sin analizar claves
textuales ni depender de JSON1 de SQLite. Sin tabla/cola/owner/worker/dependencia
adicional. Upgrade v7 enlaza eventos anteriores conservando IDs/payload/hash y
encola solo intenciones cuyo cuerpo original YA existía. No crea autores antiguos;
la ausencia de proveniencia deja advertencia local_command.registration_unavailable
y retiene sus resultados. Fresh, upgrade v1/v5/v6/v7, rollback y credencial/guard
sintéticos se verifican; Core MariaDB v8 y sus instaladores NO cambian.

La cola reutiliza status sent como TERMINAL de entrega, no envío/ACK físico.
receipt_status accepted representa registered en esa cola; receipt_json conserva
el recibo registered/duplicate ORIGINAL sin convertir su contrato. Un recibo
genérico de evento no puede liberar registro. Rechazo permanente/conflicto/
recibo inválido: receipt_status rejected, recibo NULL, diagnóstico fijo
registration.intervention_required + journal; resultados siguen pendientes.
No falsifica rechazo físico ni descarta evidencia. Otro registro/telemetría/
orden central puede continuar. Retry-After/transitorios usan backoff existente,
sin intervención manual rutinaria.401/403 conservan fallo de autoridad global,
sin fallback a cuenta humana. Reconfigurar sitio/dispositivo no traslada el hecho.

Verificación: Edge397 enumerados FINAL, Windows353 PASS/44 skips25.162s,
Linux390 PASS/7 skips67.101s.15 casos sync/upgrade,4 HTTPS nuevos y1 harness
nuevo; este último comparte opt-in previo y se EJECUTA en harness explícito.
Harness Python→adapter→kernel Laravel/SQLite temporal Windows4 PASS3.511s:
registro perdido tras COMMIT, reinicio, duplicado original y luego resultado
aceptado, un registro central, cero COMMAND/MQTT/desired fabricados. No red TLS/HIL.
Caso con1002 resultados retenidos demuestra paso de telemetría parcial con0.0
y salud ajenas. Rollback local de recibo/admisión no libera resultados; reintentos
no cambian actor/fecha. Retry-After durable, otra intención tras conflicto y
credencial/guard preservados. Contratos/frontera9 PASS0.916s; compileall/diff/
ContractsOnly PASS. No cambios Web/Mobile/fixtures compartidos ni DB del usuario.

Incidencias de pruebas: cuatro expectativas v7 de focal inicial se actualizaron
por evolución explícita; guard de schema futuro usa9, no se elimina. Context
manager sqlite3 del fixture no cerraba conexión Windows: cierre explícito, sin
reintentos de borrado. Primer cambio saltaba barrera due de eventos centrales:
se conservó la barrera previa y el test original, filtrando solo dependencias
locales. Suite Windows inicial encontró otros dos fixtures de schema y pasó al
corregirlos. Linux inicial: esos dos fixtures y dos timeouts READY del runtime
(80.158s). Focal16 PASS4.973s y repetición completa congelada397 PASS con7 skips
67.101s sin ampliar timeouts ni cambiar runtime. No se demostró una causa estable
de esos timeouts; no atribuirlos de forma concluyente a carga o al producto.

Auditoría de arbitraje terminada; contrato técnico siguiente en
DESKTOP_LOCAL_COMMAND_SYNC_AUDIT.md. CI del registro ya verificada; política
cinco minutos/devolución automática aceptada DEC-095. Falta contrato/admisión/UI
antes de preparar control manual. Recuperación permanece read-only; sin deployment,
hardware, cámara/calendarios reales ni cierre #27. Versiones SQLite Edge8 y Core8
son independientes; no se migró ninguna instalación persistente del usuario.

## Corte anterior: procedencia durable Edge antes del envío

2026-10-24. Endpoint Web66b1333 y harness Desktop53aa1df/b153f8f PUBLICADOS.
Web CI40135284765 SUCCESS:462 Laravel/4197 aserciones,12 MariaDB cuentas/100,
backend/frontend/build/audit0. CI conjunta40135296595 sobreb153f8f TERMINADA:
spine SUCCESS, job/global FAILURE solo uploader/cuota21:57:26Z. Protocol18,
Edge360/8 skips7.965s, peer2, Desktop2356/9 skips243.623s, Core45 checks,
MariaDB registro5/34, Web200/2674 PASS; Android BUILD SUCCESSFUL9m5s y8 pasos
spine PASS. Harness real Python/PHP3 PASS1.121s. Sin rerun/borrado/pago ni verde
integral, ni CI nativa nueva por ese push. No cubre b9a11f0 local.
Nuevo LOCAL Desktopb9a11f0, sin deployment ni activación física/manual offline.

CommandCoordinator recibe identidad configurada del owner y actor smart_rule de
SmartRuleRunner ANTES de submit: UUID/versión/evidencia. Guarda en el payload
existente de command_inbox local_registration (cuerpo contractual),
local_intent_hash y local_site_key. Sitio está fuera del hash compartido porque
es el path HTTP autenticado; también queda conservado para no trasladar historia
al cambiar configuración. UTC milisegundos, TTL y sesión/uptime se capturan una
vez durante admisión. Sin secretos/usuario Core/token; actor es atribución Edge,
no autoridad humana API.

Auditoría del store/installers: payload_json y payload_hash ya conservan intención
completa con conflicto de UUID/contenido dentro de transaction BEGIN/COMMIT.
transition_command solo cambia estado/evidencia. NO hace falta otra tabla ni
migración: Edge SQLite sigue v7, distinto de Core MariaDB v8. Fresh, upgrade
anterior y registros v7 reabiertos conservan compatibilidad. No reconstruir autor
de filas viejas desde smart_rule_intents ni añadirlo retroactivamente.

Reintento conserva actor/cuerpo/hash/fecha/sitio/dispositivo originales; tipado
estricto también al reintentar (True/1.0 no son versión1). Recovery usa el actor
guardado, sin consultar la regla actual. Conserva dedupe/reintento físico previo
dentro de sesión y prohibición de replay entre sesiones. Importar historia al
servidor NO llama submit. Estado terminal no altera intención. Sin nuevo productor
HTTP, recibo durable ni gate de resultados en esta unidad; siguen como próximo
tramo. Órdenes externas permanecen sin etiqueta local, local_recovery WRITE
se rechaza hasta su gate propio. No cambia prioridad/hold.

Verificación FINAL: Edge377 enumerados, Windows334 PASS/43 skips16.432s,
Linux371 PASS/6 skips57.071s sin red, fuentes read-only y SQLite efímero.17 casos
nuevos incluyen observador DB separado antes de send, rollback de admisión/COMMIT,
envío incierto, reinicio, conflicto de actor/sitio/dispositivo y no backfill.
Incluye upgrade v1→v7/fresh y protección de recuperación local previos. Skips
Linux: peer Firmware no configurado y harnesses Sync/MQTT opt-in; Windows añade
casos Unix no aplicables. Sin nuevos skips. Frontera Desktop→Edge2 PASS Windows
0.085s/Linux0.108s,
contratos/pin7 PASS0.523s, py_compile/diff/ContractsOnly PASS.

Focal inicial52: un caso RUN_FOR esperaba llegar al contrato local, pero el
simulador solo anunciaba set_state y lo rechazó antes correctamente. Se amplió
SOLO el anuncio del fixture y52 PASS Windows2.651s/Linux3.435s. Windows sandbox
se detuvo creando socketpair del event loop (traceback acotado lo confirmó);
mismos tests fuera del sandbox pasan. Se cerraron solo sus dos PID propios
comprobados23248/14584. No timeouts/skips relajados en producto.

Próximo tramo: extender CentralApi/adapter HTTPS existentes para enviar solo el
registro de hechos; guardar su recibo validado con el mismo store/owner antes
de liberar eventos dependientes en Sync. No usar pending_commands como inventario
de sincronización: excluye terminales físicos y registrar historia no depende de
que la orden siga ejecutable. No llamar recovery/submit desde ese envío ni
rellenar autores viejos. Conflictos/errores de autoridad visibles, reintentos del
registro con el mismo cuerpo; telemetría ajena y órdenes centrales no deben
quedar detrás de una intención local sin recibo. Aún sin WRITE manual ni HIL.

## Corte anterior: endpoint API implementado y después publicado

2026-10-24. Almacenamiento/guardas c3a538a/d92f07c/cfc5049 ya PUBLICADOS y su CI
funcional pasó; solo falla subida de artefactos por cuota. Web66b1333 y
Desktop53aa1df LOCALES añaden el endpoint y su prueba transversal, sin deployment.

POST /api/v1/sites/{site_key}/sync/local-commands reutiliza Sanctum, principal
Edge, scope sync:write, vínculo Core site/device y rate limit existentes.
Comprueba autoridad antes de buscar incluso un duplicado. Guarda orden histórica
edge_local+recibo en una transacción; no ControlRepository, MQTT, desired/reported
ni ACK inferido. Recibo registered201/duplicate200, mismo UUID/hash/fecha original.
Actor/identidad/cuerpo distinto o UUID central/origen local sin recibo dan409.
Solo una violación real de unicidad consulta el ganador después de rollback;
no captura cualquier error como un supuesto duplicado exitoso.

Primer registro usa30d; duplicado exitoso se busca después de auth y antes de edad.
Cuerpo>4096 da413; contrato/JSON/clave inválidos422; mismatch de dispositivo del
cuerpo403, binding no autorizado404/config incompleta503. Fallos PDO/SQL503 sin
diagnósticos privados ni recibo ficticio. Expiración conserva admitted_at+TTL,
incluido intent vencido; overflow DATETIME se rechaza, no retima historia.
Sin política adicional de reloj futuro sobre Sync v1. Web exige Core v8 explícito
antes de desplegar, no auto-migración ni nuevo schema en esta unidad.

Pruebas finales:

- Laravel completo Windows462 PASS/4197 aserciones20.81s. Linux completo461
  PASS/4192 en238.55s antes de añadir el caso PDO final; luego35 casos HTTP finales
  PASS/168 en38.68s Linux, incluido PDO. Sin omisiones nuevas.
- 35 casos HTTP incluyen ambos actores,46 mutaciones compartidas, token sintético
  REAL revocado, scope/clase/sitio/dispositivo,30d/retry, payload, rollback,
  conflictos y Sync físico separado que no cambia reported/desired ni recibo.
- MariaDB10.6.23 con SQL Core canónico:5 pruebas/34 aserciones PASS Windows4.53s
  y Linux55.93s. Procesos PHP separados intercalan tras SELECT vacío real: duplicado
  idéntico, otro actor, central/local en ambos sentidos y fallo de recibo.
  DB RAM/guard de propiedad, sin env real, volúmenes persistentes ni SQL simulado.
  Linux usa solo loopback compartido entre contenedores, sin puertos publicados.
- Harness Edge→Laravel existente ampliado:3 PASS2.543s Windows con recibo real
  validado por Python después de perder respuesta. Un registro central, cero
  MQTT, desired intacto y ningún command en ejecutor Edge. Stdin/kernel Laravel,
  no red HTTP/TLS/hardware. Nuevo caso comparte opt-in del harness, no se oculta
  en su ejecución explícita; la suite Edge normal lo omite como sus otros casos.
- Contratos/pins7 PASS0.467s, mirrors/ContractsOnly/Pint/py_compile/PS syntax/diff
  PASS. CI existente añade MariaDB/PDO MySQL y reemplaza ausencia de ruta por
  pruebas de autorización/registro; no workflow ni dependencia de aplicación nuevos.

Primer negativo HTTP se codificaba con postJson, que transformaba1.0 en1; fixture
corregido para preservar el token decimal, sin relajar producto. Fixture Sync
manual falló422 por UUID de batch arbitrario; usa batchUuidFor existente y pasa,
sin modificar el contrato. No errores pendientes de este bloque.

En ese corte no había productor Edge, WRITE manual ni I/O físico activados.
La sección vigente actualiza publicación/procedencia; consumidor de recibo y
gate de resultados siguen pendientes. No inferir actores viejos. #27 abierta.

## Corte anterior: almacenamiento (evidencia histórica)

2026-10-24. #27/Fase31 OPEN. Webc3a538a y Desktopd92f07c LOCALES, sin publicar.
Continúan DEC-094; no habilitan endpoint, WRITE, arbitraje ni hardware offline.
SQL canónico en database/core; especificación Web docs/sync/local-command/v1/STORAGE.md.

## Unidad terminada

- Una columna de origen central/edge_local en actuator_commands, sin alterar
  estados ni atribuir actores a historia antigua. Default conserva órdenes previas.
- Una tabla local_command_registrations: FK al padre local, sitio/dispositivo,
  cuerpo canónico ASCII con actor original, SHA-256 y registered_at milisegundos.
  Recibo/origen/intent local inmutables; evidencia de estado puede avanzar.
- Fresh Core v8:31 tablas,1 vista,versiones1–8. Migration008 desde v7 aditiva,
  sin modificar datos operativos previos. DDL MariaDB no es rollback atómico.
- Feed Sync y selector Core transicional filtran central ANTES del límite.
  Historial sigue visible. Creación central rechaza UUID local aunque coincidan
  campos físicos; no apropiarse de una orden local por retry.
- Append MQTT rechaza origen local; worker existente también bloquea outbox local
  accidental antes de publicar. Solo marca terminal ese outbox, nunca fabrica
  sent/failed/expired/ACK de la orden local para esconder pending. Sin nuevo retry.
- CI existente añade prueba fresh+upgrade y casos feed/MQTT; pin Webc3a538a exige
  publicar Web primero. Sin workflow/dependencia/servicio/DB adicionales.

SQL verifica relaciones, JSON/size/hash/identidad acotada e inmutabilidad, NO
sustituye validación de contrato, autoridad actual, edad o correspondencia
cuerpo↔orden. La próxima transacción API deberá crear orden histórica+recibo
juntos, sin desired_state/outbox. Esa operación aún NO está conectada.

## Evidencia local

- Core completo MariaDB10.6.23: fresh, schema,42/42 integridad, limpieza y upgrades
  v2→v3→v4→v5→v6→v7 PASS, más fresh/v7→v8 con45 comprobaciones PASS. V7 conserva
  sus conteos completos mediante parámetro explícito, no auto-detección/fallback.
  Se revalidaron verificador histórico final y fresh/upgrade final45 PASS.
- Conservación command pendiente y outbox antes/después de008; hash golden,
  FK que rechaza padre central, update/delete/UUID duplicado, JSON/hash/keys
  inválidos, rollback de orden al fallar recibo y no cambio desired/reported/MQTT.
  Solo contenedores nuevos sin red/puertos/montajes del usuario, eliminados al
  acabar; cleanup retira también el volumen anónimo propio de la imagen MariaDB.
- Laravel completo Windows428 PASS/4029 aserciones36.44s; focal final Linux42
  PASS/371 aserciones54.24s, sin red y storage/cache tmpfs.5 casos nuevos, incluye
  pending/sent aún vigentes, rechazo de alias y lectura de historia conservada.
- Python cola/historial+base5 PASS Windows0.115s/Linux0.390s; contratos/pins más
  esos casos12 PASS0.392s. Harness Edge→Laravel real stdin/SQLite temporal2
  PASS1.777s. No HTTP/TLS/serial/HIL nuevo. Pint/py_compile/diff/ContractsOnly PASS.
- Fallos iniciales SQL1267 (collation hash),1406 (clave versión larga) y fixture
  PowerShell que eliminaba .000Z reproducidos/corregidos sin relajar checks.
  Hash compara bytes; clave v8 cabe en VARCHAR32; fecha de fixture conserva UTCms.
  Primer PHP sandbox no pudo cargar vendor; mismo test fuera del sandbox PASS.

## CI propia publicada (NO cubre estos commits nuevos)

Push autorizado Web591f9f9 y Desktop5527208/c7de763 cumplido. Web40127213085
SUCCESS backend/frontend:423 Laravel/3992,12 MariaDB/100,20 frontend,build/audit0.
Desktop40127219173 sobrec7de763: verificación ecosystem SUCCESS; job/global FAILURE
SOLO uploader/cuota20:02:40Z. Protocol18, Edge359/7 skips5.905s, peer2,
Desktop2354/9 skips152.251s, Web138/2267; Android BUILD SUCCESSFUL6m4s;
harness Sync2 PASS0.491s, mirrors/Sync/MQTT mTLS/contrato7/ecosistema6 pasos PASS.
Sin rerun/borrado/pago ni verde integral. CI Linux no-root conserva skips previstos.

## Siguiente unidad

Solicitar push Webc3a538a y Desktopd92f07c + continuidad; comprobar su propia CI.
Después implementar registro transaccional/idempotente en la MISMA API con
principal Edge y sitio/dispositivo autorizados, conflictos UUID/origen/cuerpo,
recibo original ante respuesta perdida y ventana30d sin retimar. Pruebas en DB
temporal. Todavía sin productor Edge, exposición WRITE, arbitraje ni I/O real.

Deployment de esta revisión Web requiere aplicar Core v8 ANTES, con autorización
y respaldo. NO se migró DB persistente, configuró Jetson ni activó servicios.
Cámara/calendarios/aceptación/manuales siguen pendientes; #27 no se cierra.
