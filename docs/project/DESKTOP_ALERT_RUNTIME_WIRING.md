# Avisos periódicos activos y cierre compuesto

Actualización2026-10-18:9a23814/efe8bfa publicados; propia CI39112802554 SUCCESS
ambos intento1. ACK worker posterior e22e0f9/77e785b publicado con propia
CI39144022656 SUCCESS ambos intento1:
DESKTOP_ALERT_REVIEW_RESPONSIVENESS.md/CURRENT_STATE describen el presente.
La frase «ACK sigue síncrono» de este corte histórico no describe Main actual.

2026-10-18. Código local9a23814. Desktop #27 / Fase31 / PERF-01 OPEN. El usuario autorizó el wiring
conjunto después de explicar tick de segundo plano, admisión común con «Ya la
revisé» y espera de cierre. No es autorización de hardware, SQL, deployment o
pushes posteriores.

## Baseline publicado

Push autorizado f8aa729/20dd1b3/dd926e4 cumplido. Propia CI39109315217 SUCCESS
amd64/ARM64 intento1, SHA dd926e4e01804289e57c43c668c336b99f7bd282.
1114/1069 UI/API (un skip OpenAPI por job),24 alert_tick_controller,8 runtime,
9 UserRead incluido100ms,27 application_control y cobertura previa conservada;
15 scripts, ambos27 media/runtime, renders y tres artifacts finalizados PASS.
Sin rerun. CI-01/Node20 sigue separado. Esa CI acredita la preparación aislada,
no el wiring local descrito a continuación ni Core/HIL.

## Propiedad y admisión activas

Main crea un AlertTickController de proceso antes de ApplicationControlRuntime.
Su scheduler hijo mantiene inicio1s/periodo30s; se retiran servicio Qt, timer
duplicado y singleShot global anteriores. AlertService/AlertRepository se crean
frescos en el worker por evaluación; transacciones, política/cooldown/notificador
y conexiones por método conservan su implementación. No se comparte un servicio
Qt ni se construye otro gateway/engine. Producción Disabled/DEV Simulated.

Un slot común cubre evaluación, entrega del resultado y revisión humana. Un tick
durante busy no se admite ni se encola. Mientras se evalúa, «Ya la revisé» muestra
un aviso recuperable y NO escribe ni afirma ACK. El usuario puede volver a
intentarlo al terminar; no hay revisión automática diferida.

ACK humano sigue síncrono en Qt en este slice. Reserva una lease opaca, exclusiva
y one-shot, liberada en finally. No puede empezar otro tick/revisión mientras se
escribe. Tras la señal de reserva se revalidan actor, token EXACTO de sesión,
generación de lectura, página activa y cierre antes de invocar el servicio.
Mismo actor tras relogin no adopta tarjetas antiguas. Hide/refresh/logout/cierre
reentrantes invalidan la operación aún no iniciada. Una operación iniciada no se
aborta ni se repite; su entrega/relectura se descarta si pierde el contexto.
ACK sigue distinto de resolución. No nuevo contrato, SQL, rollback ni fake ACK.

## Cierre de proceso

ApplicationControlRuntime cierra admisión de avisos y control, presenta espera
con el tema vigente y retiene Main hasta AMBOS cierres: control/OFF/telemetría/
READ y evaluación/revisión/entrega/join de avisos. El orden de finalización no
importa; la señal compuesta/presentación se emite una vez. El finally del runner
también mantiene Qt y el bloqueo de instancia hasta la barrera compuesta.

No timeout/abort/SLA de SQL o notificador; la salida puede esperar. Se preservan
contadores acumulados de evaluaciones/revisiones no confirmadas e intentos de
notificación fallidos observados. Un tick posterior completo reinicia solo la
deduplicación de diagnóstico, NO borra incertidumbre anterior. Esos contadores
no son un ledger durable ni reconstruyen commits parciales de un tick fallido.
Se muestran al cerrar sin exponer mensajes privados; no retry nuevo ni garantía
ante cierre forzado/fallo DB/proceso. El retry de dominio ya existente permanece.

## Verificación del wiring local

20 casos nuevos sintéticos: afinidad Main/factory/scheduler único, ambos órdenes
de cierre, finally/bloqueo de instancia, startup cancelado, fallos/recuperación,
notificación fallida conservada, exclusión ACK/tick, lease ajena/replay, sesión
del mismo actor, señales reentrantes actor/hide/refresh/exit, proveedor de
identidad fallido, ACK ambiguo sin retry y READ obsoleta descartada.
Segundo caso Core temporal verifica el camino Main activo con AlertService,
transacciones/incidente/evento/intento delivered reales y conexiones cerradas
fuera de Qt; no toca DB persistente ni notificaciones de fixtures ajenas.

Oficial final1285/1285 PASS,401.175s, Windows Qt windows/fresh Corev7/
MariaDB10.6.23 temporal, sin skips/fallos. Contenedor
hydrobox-automation-repository-test-20261018020437-a44691 eliminado/ausencia
confirmada.149 focales Linux por perfil PASS: vendor48.255s y venv48.525s offline.
Windows148 focales61.020s preceden último caso runner;20 activas finales3.105s,
incluido runner, y todas en oficial. No sumar cortes ni presentar149 focales
Windows separados. Sin rerun ni fallo nuevo. Compile/pip check/diff/staging PASS.
QA ignorado: `.hydrobox-review-20261018/alert-wiring`. Los13 archivos fuente/
tests/workflow congelados conservan SHA256 durante/después de la suite oficial
y coinciden con overlay Linux. La CI del wiring requiere otro push autorizado.

## Siguiente unidad exacta

Después de publicar/verificar la CI propia del wiring, mover el WRITE de «Ya la
revisé» a un worker con recursos frescos, conservando la lease de proceso hasta
terminación real/join, actor/token/generación, relectura y barrera compuesta.
Ahora ese WRITE todavía puede detener Qt y la reacción visual al cierre; no
declarar PERF-01 resuelto. No crear cola/retry de revisiones ni ampliar políticas
de admisión sin aprobación. Las otras rutas, paging/draw/disco, CI-01 y fases32–34
siguen abiertas; no cerrar #27 ni empezar otra issue por este checkpoint.
