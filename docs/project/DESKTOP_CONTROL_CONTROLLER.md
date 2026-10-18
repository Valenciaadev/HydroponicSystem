# Controlador global de control

2026-10-17. Fase31/PERF-01/Desktop #27 OPEN. DEC-082/083 Accepted.
El corte aislado63188e8 ya se publicó con2e37b4d y pasó su CI39087140651
en ambos jobs intento1. Wiring conjunto posterior implementado localmente:
DESKTOP_CONTROL_RUNTIME.md. Las secciones/evidencias inferiores describen la
unidad aislada original; no confundir su CI con la del runtime nuevo.

## Alcance implementado

ControlController recibe UN ControlExecutor y una factory explícita de repository
READ fresco, además de development bool estricto. Constructor inerte: no arranca
timer, gateway, SQL ni factory. Construir/usar desde Qt y retenerlo a nivel de
proceso, no como hijo de una página desechable. Conserva un bridge, un scheduler
QTimer y como máximo UN READ job/una manual pendiente de reconciliación.
No crea otro engine ni elige transporte/configuración por ambiente.

Solo el código confiable de autenticación llama activate_session con actor/rol
Core ya validados. No es login, consulta de permisos DB ni autorización API.
La sesión frozen incluye epoch, serial local, actor y rol, sin contraseña/email.
Cada petición debe llevar EL MISMO token emitido: una copia igual no acredita
la sesión. Re-login del mismo actor invalida token/presentación, sin sobrescribir
una sesión más nueva creada por un slot reentrante. Epoch externo falla cerrado.

Administrador admite toggle/dosis; operador no muta. None se permite solo para
toggle con development=True explícito, nunca inventa identidad Core para dosis.
ControlIntent conserva Decimal/actor/key/epoch; el owner revalida disponibilidad
y dominio. ControlAdmission.admitted solo significa entrada local, no creación
durable/envío/ACK físico. Rechazo inmediato no espera evento async ni inicia READ.

## WRITE → READ sin dependencia de una vista

Al terminar una manual en el owner, el controlador inicia una lectura aunque no
quede viva la página que la abrió. write_finished entrega resultado seguro con
read=None; no llama una función QWidget desde el worker. La manual continúa busy
hasta READ válida + bridge.reconcile(request_id, epoch). Un error ambiguo de
WRITE también se relee: no se vuelve rechazo seguro ni se repite la operación.

services/control_reads.py crea el repository dentro del worker READ (separado
del hilo afín que posee el gateway). Usa los dos métodos existentes:
list_actuators(active_only=False) y list_latest_commands_by_actuator. Repositories
cierran sus conexiones como antes; no comparten conexión/gateway/servicios con
el owner ni cambian SQL. Son dos consultas, NO un snapshot transaccional: otro
comando de Automation/proceso puede ser ya el más reciente al releer.

Solo salen seis ActuatorRead frozen en orden canónico: desired/reported separados,
disponibilidad/timestamps UTC, UUID de última orden y StatusPresentation constante
del servicio actual. No error_message, actor SQL, IDs de filas, nombres privados,
excepciones/frames o QWidget. sent sigue siendo sent, reported missing no se vuelve
cero ni ACK. Datos incompletos/invalidos o fallo de factory/query → resultado
READ_UNCONFIRMED, nunca éxito parcial/rollback o reintento WRITE.

Si READ falla, mantener busy y exponer reconciliation_failed/read_phase=failed.
retry_reconciliation exige token vigente y reintenta SOLO READ explícitamente;
no auto-retry DB/WRITE ni consultas solapadas. Esta guarda es interna/reversible,
la UX activa posterior muestra estado y acción READ en ControlStatusPanel.
Logout/navegación no abortan el READ admitido: el slot global sigue retenido
hasta fin; se descarta su presentación si sesión cambió. Nueva sesión no puede
solapar manual mientras ese slot siga ocupado. Una página destruida no impide
liberar el bridge tras una READ válida.

Tras READ, comprobar contexto otra vez DESPUÉS de state_changed: un slot puede
iniciar otra manual/reintentar READ/cerrar sesión. No publicar un snapshot viejo
encima de la nueva operación. Consumidores también comprueban token/request_id/
revisión de página: Qt puede invocar otro slot de la MISMA emisión después de
que uno anterior cambie de sesión. Conectar slots QObject, no closures de páginas.

## Scheduler, telemetría y salida

start explícito arranca bridge + timer de5s. tick sistémico se coalesce por el
bridge/owner; conserva recovery previo y Automation tras logout/barrera, sin
actor humano ni pausa durable nueva. Logout borra identidad/presentación antes
de la barrera y no detiene el scheduler. No es enclavamiento físico.

Telemetría solo se presenta con sesión vigente. Baseline al activar también
oculta last_result/latest_inserted previos, con contadores absolutos del proceso:
no replay de snapshot anterior en un login nuevo. El inbox sigue admitiendo/
persistiendo independientemente de la página; no se coalesce antes de ingestión.

request_exit es idempotente: cierra admisión de UI, detiene scheduler, invalida
sesión y pide salida al bridge/owner. No app.quit, espera bloqueante ni abort.
state.closing permite que ApplicationControlRuntime muestre espera ANTES de quit.
shutdown_ready SOLO después de OFF/unsubscribe/drain/close/join(0) del owner y
completar el READ global ya admitido. Incluye resultado público de cierre y
bandera read_failed, no promete apagado físico ni recuperación durable.
El wiring de salida también debe inspeccionar bridge.telemetry.state, que conserva
los contadores finales del proceso aunque ya no haya sesión para emitir
TelemetryUpdate a una página; no ocultar un fallo de drenaje por un OFF aceptado.
Un READ/WRITE/DB/gateway bloqueado puede demorar la salida sin SLA aceptado.

Retener controller/owner hasta shutdown_ready. Destruir controller o consumidor
no mata el owner, no cancela SQL, no acredita cierre ni recibe callbacks tardíos.
El worker READ solo conserva factory/correlación, la suelta al terminar y devuelve
DTO seguro por señal queued a QObject; no conserva controller/widget.

## Evidencia y próximo paso

Código63188e8 publicado con2e37b4d; CI39087140651 SUCCESS ambos intento1,
1054/1009 UI/API (1 skip por job),29 controller y6 READ confirmadas ambas;
scripts/runtime/renders/27 media/artifacts PASS. Integración activa posterior
local, evidencia separada en DESKTOP_CONTROL_RUNTIME.md/CURRENT_STATE.

35 nuevas sin DB (29 controller +6 READ), una nueva Core temporal.189 focales
Windows Qt windows explícito/Linux vendor/venv offline PASS.1204 oficiales fresh
Corev7/MariaDB10.6.23 temporal PASS (389.820s), sin skips/fallos; incluye código
final63188e8. Cleanup/ausencia de
hydrobox-automation-repository-test-20261017192712-e357ec confirmados. Sin cambios
producto/tests durante la suite ni después; solo documentación. Compilación/
pip check/diff/revisión staging PASS. Sin fallos nuevos ni rerun remoto.
Paths/comandos/guard de ambos jobs contienen los dos módulos nuevos; el caso
Core solo se ejecuta localmente con el verificador temporal oficial.
QA ignorado .hydrobox-review-20261017/control-controller.

Push fbbacce/bdde06a autorizado/cumplido. Su propia CI39086084333 SUCCESS ambos
jobs intento1, SHA bdde06ae4f84dd8b969477a292b2aa1d164ae731.1019/974 UI/API
(1 skip por job),25 telemetry_bridge/25 inbox/25 bridge/30 owner/15 preparación/
14 Summary en ambos;15 scripts, ambos27 media/runtime, renders/artefactos PASS.
Sin rerun. Esa CI NO incluye este controlador ni READ nuevos.

Después del push/CI PROPIOS de esta unidad, se implementó localmente Main/Home/
ActuatorView/dosis, recovery/tick, OFF, suscripción/medidas y cierre. Reutilizar
factory Core fresca dentro del único owner y factory READ separada. Interceptar
close/quit ANTES de aboutToQuit, mostrar espera con tema actual y cerrar solo
tras shutdown_ready; fallbacks best-effort no equivalen al flujo normal.
Observar también los contadores finales de telemetría antes de soltar el bridge.
Mantener rutas síncronas standalone explícitas para compatibilidad, no un híbrido
activo/doble engine. Probar actores/roles/DEV, destrucción de páginas/modales,
relectura obsoleta, logout→exit, fallos de DB/control y timers con Qt vivo.
No activa hardware, relay/cámara real, transporte, SQL/contratos ni Web/Mobile;
no inicia/cierra otra issue. #27/Fase31 OPEN; fases32–34 pendientes.
