# Dosificación manual — sesión y ciclo de vida del modal

2026-10-16. Código c6b24cb publicado con2474542/1add2a9. Propia CI38976160243
SUCCESS ambos jobs intento1:871/826 UI/API (1 skip por job),17 dosis/1 retenida
catálogos/23 eliminación confirmadas ambas;15 scripts y ambos27 media/runtime/
renders/artifacts PASS. Sin rerun; no acredita remotamente el toggle sucesor
local d242de9 (DESKTOP_ACTUATOR_TOGGLE_LIFECYCLE.md).

Fase31 / ERR-07 / HD-022 / Desktop #27 OPEN. Corrección UI acotada
tras auditar control/dosificación; no mueve todavía sus solicitudes a workers,
no modifica servicios/SQL/calibración/gateway/contratos ni habilita transporte.

## Auditoría y reproducción

El toggle de Actuadores y supply_doses persistían y entregaban la orden en Qt.
ActuatorCommandService guarda set_state y desired_state, invoca submit_command
y marca sent; rechazo/excepción usa mark_failed y restauración según política
existente. DosingService resuelve nutriente/calibración/duración, guarda run_for,
invoca gateway y marca sent; no crea nutrient_applications. Tracking fallido tras
aceptación sigue siendo aceptación sin aplicación/ACK confirmado, no retry.

El gateway productivo por defecto sigue Disabled; DEV usa Simulated. El puente
InProcessSimulatedEdgeGateway mantiene un event loop asyncio propio. El contrato
no declara seguridad de concurrencia/afinidad y Main comparte gateway con ticks
y SAFE_OFF de logout/salida. No mover estos puertos a un pool por analogía con
CRUD de reglas: antes hay que diseñar ownership/serialización/aceptación y
conservar orden, UUID, identidad y resultado ambiguo. No afirmar que todas las
implementaciones de gateway son thread-safe, ni cambiar transporte por este slice.

Fallo UI reproducido con tres pruebas y solo puertos falsos: un modal abierto
por7 enviaba request_manual_dose con9 tras cambiar sesión; ocultar/reabrir el
mismo modal permitía un nuevo envío con7; reentrar supply_doses desde el fake
de servicio llamaba dos veces. Las tres aserciones protectoras fallaron antes
del fix. No fueron dosis físicas ni una DB real. No fallo Qt/OS atribuido.

## Diseño e implementación

Captura en Qt el ID válido original del control_owner, separado del parent
modal; int positivo exacto, no bool/string ni identidad fabricada. Una sesión
ausente puede consultar metadata, pero no suministrar: la ruta UI manual ya
requería requester autenticado. No añade autorización SQL ni mapping API/Core.

Guarda al mostrar/recibir contexto, en el timer de controles, al solicitar y
justo antes de llamar servicio. Un cambio observado queda invalidado aunque el
usuario original vuelva. Hide/close/done invalidan este modal one-shot y su
delivery READ, sin liberar antes el slot de consulta. Reabrir la instancia vieja
no consulta ni suministra; abrir una nueva con identidad nueva sí funciona.
Getter fallido/identidad inválida falla cerrado sin mostrar detalle privado.
No detecta cambios transitorios no observados entre consultas con el mismo ID:
no se añadió un número de generación global a la sesión del controlador.

submitting cubre preflight, servicio y notificación; evita reentrada y que el
timer re-habilite Suministrar. No es cancelación o idempotencia durable entre
ventanas/clientes: una nueva acción explícita válida sigue siendo posible al
terminar. Actor pasado al servicio es el capturado, no la sesión reemplazante.

Si cambia contexto o se destruye el diálogo durante una llamada aceptada,
descarta notificación obsoleta; no aborta/restaura/repite la operación. Aviso de
expiración dice que no se enviarán MÁS dosis desde esa ventana, no que una
solicitud anterior se haya cancelado. Mantiene mensajes de error/tracking y
distinción accepted/sent/ACK. El envío sigue síncrono en Qt en esta etapa.

ActuatorView conserva una única raíz modal y rechaza reentrada antes de
construir otra; hide rechaza la raíz activa. No sobrescribe el owner de un modal
ya abierto. Cierre/limpieza existing deleteLater se conservan. No modifica el
callback Encender/Apagar, que sigue como frontera de auditoría separada.

## Pruebas y trazabilidad

17 nuevas sin herencia que duplique discovery: tres controles negativos, actor
válido/ausente/inválido/provider, preflight y timer, retorno del actor original,
hide/show/close/done, busy durante request y mensaje, reentrada de error/éxito,
lectura retenida y delivery viejo/slot, cambio de sesión tras resultado aceptado/
tracking fallido/excepción, destrucción durante llamada, gates rol/gateway,
nuevo modal válido y modal real de la vista al ocultar, raíz única.
Matriz inicial60/60 PASS con servicios/control/status/compat/guard packaging.
Triggers/comandos/guard CI incluyen módulo en amd64 y ARM64, sin quitar cobertura.
Compilación y pip check PASS. QA ignorado .hydrobox-review-20261016/dose-lifecycle/.

1009/1009 oficiales PASS, fresh Corev7/MariaDB10.6 temporal, cleanup y ausencia
del contenedor exacto hydrobox-automation-repository-test-20261016160806-ea39fb
confirmados.135/135 finales por perfil Windows Qt windows explícito/Linux vendor/
venv PASS, Linux offline/network none sobre imagen existente; no JetPack/HIL.
Después, fix test-only2474542 para CI-06 y153 focales finales por perfil PASS:
ver DESKTOP_RULE_CATALOG_TEST_SYNC.md. La suite1009 precede esa prueba adicional;
no afirmar suite oficial completa1010 en ese corte. Diff/staging revisados;
push/CI de este slice cumplidos como consta arriba. Web/Mobile sin cambios.

## Continuidad y límites

Auditoría/guardas del callback Encender/Apagar cumplidas en sucesor local d242de9,
sin control async nuevo: DESKTOP_ACTUATOR_TOGGLE_LIFECYCLE.md. Después de su
propia publicación/CI, continuar diseño de control fuera de Qt compatible con gateway,
SAFE_OFF y ticks. Solo simulación; no enviar hardware, añadir retry automático,
cambiar política de restauración o afirmar parada/ACK. Nuevos snapshots/writers
requieren diseño y pruebas antes de integrarlos, no un callable QWidget en pool.

ERR-07 se acota al modal; no saneamiento universal ni cierre de PERF-01. Otras
WRITE, volumen/paging/draw/disco, CI-01, manuales y aceptación integral siguen
pendientes. #27/PERF-01/CTRL-01/OPS-01 abiertos; no Jetson/servidor/deployment,
secretos/.env/DB persistente ni cambios Web/Mobile/Firmware/Legacy.
