# Ingreso interno de calendario en el escritor existente

## Supresiones terminales locales — 2026-11-05

El planner puede resolver misfire, prioridad local, hold externo o cambio causal
mientras esperaba el escritor, en el journal existente automations.policy_skipped.
No otro estado físico, comando, ganador ni ACK. El callback confirma cursor/
reserva/decisión y devuelve false; el rechazo se lanza DESPUÉS del commit para
no deshacer la omisión. Reintento/reinicio consulta esa decisión y no revive la
activación. Cambios de definición siguen rechazándose sin adoptar otra versión.

La prueba cerrada conserva gracia de definición original, referencia local de
autoridad, periodo de hold o cadena hasta generación solicitada (máximo1000
vínculos). Al leer, se cotejan ocurrencia/snapshot/acción y pruebas originales,
no el head/hold/reloj actuales. Una generación ajena no se adopta. Los misfires
anteriores conservan recorded_at original; se reutiliza su status skipped actual.

resolve_policy_skip es wrapper para transacción propia; el escritor llama
resolve_policy_skip_in_transaction y conserva prohibición de anidar transacciones.
Estas formas son PRIVADAS, sin cambio HTTP/Sync/Core/SQLite ni publicación de
nuevas razones. No pasar este journal por omisión1/2 inventando un ganador.
Queda pendiente representación central y composición del feed/runner. Pruebas/
SHA/CI actuales en CURRENT_STATE; no hardware ni piloto acreditado.

## Convivencia con umbrales — 2026-11-05

La admisión de calendario instala el hold externo existente, por defecto300s
configurables, en la MISMA transacción de ocurrencias/intento/omisiones/grupo.
SmartRuleRunner ya consulta ese hold antes de contribuir una orden; al vencer
reevalúa evidencia actual. La guarda de incertidumbre sigue independiente.
No es la prioridad manual local ni cambia su ancla monotónica de cinco minutos.

Un calendario posterior puede atravesar solo el hold de una admisión automation
original íntegra, de su mismo actuador y sitio/dispositivo; no un UUID desconocido,
una intención sin admisión, otro origen o un hold global. Se comprueba primero
el global para no ocultar una intervención corta detrás de un calendario largo.
Reinicio/duplicado/QUERY conservan fecha original y no renuevan el periodo.
Fallos después de instalar hold o grupo revierten toda la admisión antes de I/O.
Sin tabla, migración, contrato ni worker nuevos. Evidencia/SHA/CI en CURRENT_STATE.

## Extensión temporizada interna — 2026-11-05

El mismo submit_calendar/coordinador/escritor admite set_state y run_for de los
tres actuadores reversibles; aún no está compuesto el runner global. RUN_FOR
conserva segundos originales convertidos exactamente a milisegundos y registro
explícito3, sin target_state ficticio. La sesión valida operación negociada y
max_on_ms antes de esperar y nuevamente dentro del escritor. No usa calibración
ni dosificación. La duración del feed por sí sola no concede actuación física.

El callback revisa catálogo/autoridad/prioridad/conjunto simultáneo y deadline
monotónico original. OFF vence, duraciones idénticas eligen un UUID estable,
duraciones distintas o ON+temporizada sin OFF no admiten comandos. Planner
resuelve esos conflictos por el mecanismo durable existente. El ganador, todas
las reservas/cursores/omisiones y outbox se confirman en una misma transacción
antes del primer byte; un fallo revierte todo. El grupo conserva nombre histórico
state_admitted y misma identidad, sin tabla o segunda ruta de ejecución.

La recuperación valida registro2/3, acción/hash/snapshot/autoridad e intento
originales. Después de incertidumbre solo QUERY en la sesión original; otra
sesión/boot no reenvía COMMAND. Metadata sin prueba de admisión falla antes de
consultar sesión o enviar. Pruebas y publicación exactas en CURRENT_STATE;
esto no acredita hardware, runner headless, piloto ni cierre de #27.


2026-11-04. #27/Fase31. Preparado localmente con serial simulado; no HIL,
runner, endpoint/IPC nuevo ni activación de hardware. Publicación/CI exactas en
CURRENT_STATE. Requiere hechos v2/SQLite13 preparados en cf2499c y Web0bdeef9.

submit_calendar pertenece al CommandCoordinator existente. Solo set_state de
fan/water_pump/led_lamp; no reinterpretar run_for/dosis. Congela la definición y
recibe UUID de autoridad original antes de esperar. UUID de ocurrencia/orden
deterministas mantienen identidad entre reinicios/ediciones, sin versión nueva
que permita repetir una orden ya admitida.

Dentro del callback síncrono send_guarded, después de adquirir el escritor:
comprobar definición habilitada exacta, autoridad automática original vigente,
prioridad manual, contradicciones y siguiente instante del planner. La misma
transacción une cursor, reserva, intención/outbox y primer intento antes del
I/O. Cualquier fallo revierte todo; no avanzar por un candidato distinto/skipped.
La primera recepción y precisión UTC6 siguen DEC-097. El futuro runner todavía
debe resolver conjunto/omisiones y OFF según DEC-098 antes de componerlo.

PhysicalLink conserva comprobaciones de sesión/capacidad y deadline antes/después
de admitir. El plazo no se renueva al esperar: ttl_ms del hecho conserva el
restante físico, incluido el margen de incertidumbre existente, mínimo100ms.
requested_ttl_ms mantiene la identidad del pedido inicial. Si el COMMIT consume
el plazo, queda intento conservador y ningún byte; no convertirlo en nueva orden.

La evidencia automation_admission conserva revisión del snapshot y TTL pedido,
no una opción de configuración ni permiso. Para recuperar/duplicar se comprueban
cuerpo/hash/acción/snapshot/ocurrencia, autoridad histórica/scope, wire original,
plazo y exactamente un intento. Metadata sin esa evidencia continúa excluida;
no se puede promover una reserva de historial al llamador físico. Recuperación
solo QUERY con sesión original, jamás COMMAND. Sesión nueva mantiene evidencia
sin replay. Cambio de autoridad posterior no recaptura permiso para ejecutar;
consultar historia no actúa ni restaura la generación antigua.

Quince pruebas nuevas cubren COMMIT antes del primer byte, rollback en cinco
fronteras, edición/intervención en espera, prioridad, TTL restante/plazo consumido
por disco, duplicado/reinicio, sesión nueva, evidencia dañada, metadata sin
admisión, candidato equivocado y rechazo de writer no guardado/run_for.
Suite completa689 enumeradas: Windows634 PASS/55 skips104.043s; Linux nativo680
PASS/9 skips29.878s. Compilación/diff PASS. Logs calendar-admission-*.txt fuera de
Git. Focal inicial corrigió solo fixtures: constructor de sesión, margen de
incertidumbre y TTL demasiado corto; no se amplió ninguna protección/límite.

Siguiente: arbitraje del conjunto y omisiones sin replay, componer calendario/
feed/worker únicos, completar run_for/dosis y retirar ejecutor anterior. Cámara
local real, HIL/aceptación A13–A18 pendientes; A19–A21 después de Desktop.
No declarar A17/#27 terminadas por preparar este ingreso.
