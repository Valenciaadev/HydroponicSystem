# Control Desktop — integración activa de proceso

2026-10-17. Desktop #27/Fase31/PERF-01 OPEN; DEC-082/083 Accepted.
Este documento sustituye el estado «sin wiring» de las guías preparatorias.
No inicia/cierra otra issue ni activa hardware, transporte, relay o servidor.
Código4ed09a8 publicado con28b56be; propia CI39089540692 SUCCESS ambos intento1.

Actualización2026-10-18: wiring9a23814/efe8bfa publicado/CI39112802554 verde ambos extiende la espera de proceso a
control/READ Y avisos/revisión/join, incluido finally/bloqueo de instancia.
No cambia owner/SQL/transporte/control de este baseline. Ver
DESKTOP_ALERT_RUNTIME_WIRING.md y CURRENT_STATE para evidencia/CI propias;
esta CI histórica no acredita la extensión posterior. ACK worker posterior
e22e0f9 publicado con77e785b, propia CI39144022656 SUCCESS ambos intento1,
se documenta en DESKTOP_ALERT_REVIEW_RESPONSIVENESS.md; misma barrera.

## Unidad integrada

Main crea ApplicationControlRuntime, que retiene UN ControlController/bridge/
ControlExecutor hasta el cierre. CoreControlPortsFactory recibe development
explícito y crea gateway, repositories, services, engine e ingestión dentro del
hilo afín. No se pasa un gateway ya iniciado a Main. Producción sigue Disabled;
DEV sigue Simulated. El constructor de Main ya no acepta gateway/ingest externos:
para QA se inyectan factories frescas, no recursos iniciados en Qt.

Se retiran juntos gateway/subscribe/ingest/engine/timer de Automation de Qt.
El único scheduler de5s pertenece al controlador y recovery ocurre una vez en
startup del owner, antes del primer tick. Logout no pausa reglas durables:
tras la barrera, Automation continúa como antes. SAFE_OFF conserva seis keys,
actor None y restore_desired_state_on_failure=False.

ActuatorView activo carga metadata con una factory READ nueva en worker y
recibe snapshots de estado frozen. Toggle usa token exacto/actor/rol/epoch y no
invoca servicios/SQL/gateway en Qt. No presenta el click como estado persistido:
espera READ. El modal de dosis conserva metadata async y envía Decimal finito
positivo mediante el mismo controller; no inventa actor para DEV anónimo.
Administrador controla, operador consulta; None DEV solo permite toggle.

Las rutas síncronas de ActuatorView/dosis sin ControlController y los helpers
standalone request_safe_off/_create_default_edge_gateway se conservan para
compatibilidad/pruebas explícitas. Main activo siempre tiene controller: no
selecciona esa rama ni un segundo engine. No se comparten conexiones/gateway
entre owner y READ, ni cambia SQL, calibración, persistencia o seguimiento.

## Reconciliación y UI desechable

WRITE admitido ocupa el slot global hasta READ válida, incluso con página/modal
destruido. No se cancela una operación iniciada por hide/logout/cierre. READ
fallida conserva busy. Home muestra ControlStatusPanel en todas sus páginas,
con resultado acotado, espera y «Volver a consultar»: reintenta SOLO READ.
No existe reintento automático de WRITE/dosis ni rollback físico inferido.

Lecturas periódicas de la página se descartan al empezar una manual o cambiar
sesión/página. No pueden sobrescribir la reconciliación. Tokens/revisiones y
busy se vuelven a comprobar en cada consumidor: otro slot de la misma señal
puede iniciar una nueva manual o invalidar la sesión. Re-login del mismo actor
también expira la página/modal anteriores. No se liberan servicios de control
al destruir vistas. La comparación de token no sustituye autenticación Core.

## Telemetría

Suscripción/ingestión/unsubscribe pertenecen al owner y DEC-083. La cola no
descarta mediciones admitidas. Un productor externo espera fuera de Qt; el hilo
GUI no puede usar esa entrada. Cada admitida se intenta persistir idempotentemente
con su UUID/UTC/cero/missing originales. No hay journal/garantía de recuperación
ante fallo de DB/proceso ni ACK de transporte nuevo.

Solo después de insertar, la cache entrega el último snapshot a la UI de la
sesión actual. La presentación se coalesce, no la persistencia. No hay garantía
de señal por medición: Historial vuelve a consultar Core. Duplicados no producen
otra inserción/presentación. Baseline al activar impide replay histórico. Tras
una emisión, se vuelve a comprobar la sesión antes de avisar Historial; Summary
también rechaza la señal si un slot anterior cerró esa sesión.

Los errores se observan como contadores absolutos incluso sin usuario. En el
cierre se inspecciona bridge.telemetry.state DESPUÉS de join y drenaje: un OFF
aceptado no convierte una ingestión fallida ni un rechazo en éxito. Logs usan
solo campos/códigos acotados admitidos, no filas, payloads, SQL o excepciones.

## Cierre normal antes de quit

Close del login/Home, su barra X/Alt+F4 y señales de proceso solicitan salida al
runtime. setQuitOnLastWindowClosed(False) evita que retirar Home termine Qt.
Runtime invalida identidad, para alertas, muestra ShutdownWaitDialog con el tema
actual y pide exit al controller. La espera es visible y no bloqueante; no hay
abort/timeout/SLA. Esc/Alt+F4 no pueden ocultarla mientras haya trabajo pendiente.
Se retiran páginas/timers, no el controlador ni el bridge de proceso.

Se termina lo iniciado, se solicitan los seis OFF, se corta/rechaza lo no admitido,
se hace unsubscribe, se intentan todas las admitidas y se cierra/join el owner.
Además se espera el READ global que ya estaba en curso. Solo shutdown_ready
habilita quit. Si hubo OFF/tracking/close/READ o telemetría sin confirmar, se
mantiene una explicación con botón Cerrar; no se oculta el fallo por salir.
Esc/Alt+F4 después de terminar tienen el mismo efecto que Cerrar.

aboutToQuit/atexit/finally no ejecutan un segundo SAFE_OFF síncrono. El finally
defensivo mantiene un QEventLoop si un tercero llamó directamente QApplication.quit
o terminó el loop saltándose el flujo normal. Es fallback, no un mecanismo para
cancelar I/O ni garantía ante kill/apagado/crash. Qt5 no publica QEvent.Quit:
no se instala un filtro sobre un evento inexistente. No hacer join bloqueante
ni liberar el lock/owner antes de acabar el drenaje/READ.

## Evidencia y continuidad

Push autorizado63188e8/2e37b4d cumplido. CI39087140651 sobre SHA exacto
2e37b4dfaaff8fe20378cfa593e604fa26fac20b SUCCESS amd64/ARM64, intento1 sin rerun:
1054/1009 UI/API (1 skip OpenAPI por job),29 controller/6 READ/25 telemetry_bridge/
25 inbox/25 bridge/30 owner en ambos;15 scripts, ambos27 media/runtime,
renders y tres artefactos finalizados. Acredita el controller aislado anterior,
NO esta integración activa nueva.

QA de este corte: .hydrobox-review-20261017/control-wiring (ignorado).
27 casos activos nuevos y un caso Core temporal adicional cubren owner único,
sesiones/rol/DEV, Decimal/actor, Qt vivo, UI destruida, READ retry/stale/reentrada,
logout→exit, cierre esperando READ/join, limpieza fallida, errores de ingestión
sin sesión, paletas y espera no cancelable; catálogo vacío/render parcial,
rechazo por owner ocupado y retiro real de Home. Las pruebas de empaquetado exigen el
módulo activo en ambos jobs. No atribuir estas pruebas locales a CI histórica.

Primeras pruebas detectaron un filtro con QEvent.Quit no disponible en PyQt5 y
campos de log fuera de la allowlist. Se retiró el filtro y se usaron solo campos
permitidos; no son fallos de hardware/SQL ni se ocultaron con un rerun de CI.
Conservar logs locales first/second/debug-qt/third/expanded y suites finales.
Revisión posterior detectó EmptyStateCard sin message y callbacks de render
sin boundary: corregidos con cinco regresiones nuevas. La primera prueba de
Home tenía un stub sin authentication_required, corregido sin cambiar producto.
La suite1227 PASS precede estas últimas guardas; usar la suite final, no sumarlas.

301 focales finales por perfil PASS: Qt Windows explícito50.811s, Linux vendor
43.712s y Linux venv47.802s, ambos offline. SHA-256 de los17 archivos de producto/
tests/workflow coincide con el overlay usado por Linux y la suite Core final;
producto/tests no se editaron durante esas verificaciones. py_compile/pip check/
diff PASS. Avisos nuevos renderizados e inspeccionados con tema Grafito.
1232 oficiales finales fresh Corev7/MariaDB10.6.23 temporal PASS,359.502s,
sin skips/fallos. Cleanup y ausencia de
hydrobox-automation-repository-test-20261017195929-430737 confirmados; el código
final coincide con4ed09a8. Sin cambios producto/tests durante suites finales ni
después. No atribuir estos1232 a empaquetado sin DB ni a CI remota anterior.

La evidencia final y hashes están en CURRENT_STATE. Push propio cumplido;
CI39089540692/28b56be SUCCESS ambos intento1,1081/1036 UI/API (1 skip por job),
27 activas y módulos previos confirmados ambas,15 scripts, ambos27 media/runtime,
renders y tres artifacts finalizados PASS. Sin rerun; Core DB solo local.
Auditoría residual: DESKTOP_ALERT_RUNTIME_AUDIT.md. Avisos tick/ACK siguen WRITE Qt;
el owner aquí documentado no los incluye. Diagnóstico local nuevo no cubierto
por esa CI. PERF-01 permanece abierto antes de manuales y fases32–34.
Sin declarar latencia real/HIL ni cerrar #27 por conteos de pruebas.
