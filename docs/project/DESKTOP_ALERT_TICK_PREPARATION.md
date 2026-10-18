# Evaluación periódica de avisos — preparación aislada

Actualización2026-10-18: f8aa729/20dd1b3/dd926e4 publicados; propia CI39109315217
SUCCESS ambos intento1. Wiring conjunto Main/admisión ACK/cierre compuesto
9a23814/efe8bfa ya publicado/CI39112802554 verde
ambos; ACK worker posterior e22e0f9/77e785b publicado, propia CI39144022656
SUCCESS ambos intento1 en DESKTOP_ALERT_REVIEW_RESPONSIVENESS.md.
El resto conserva el corte preparatorio, no describir Main actual como WRITE Qt.

2026-10-18. Código local f8aa729; fix test-only CI-07 20dd1b3 separado.
Desktop #27 / Fase31 / PERF-01 OPEN. No selección desde Main,
hardware, SQL nuevo ni cambio de política funcional. El diagnóstico anterior
e9f344a/a38b2ab ya está publicado y su propia CI39107628390 pasó ambos jobs
intento1. Esa CI no acredita el componente nuevo de este documento.

## Alcance y propiedad

`services/alert_tick.py` crea AlertService y su repository desde una factory
inerte dentro de un único hilo por evaluación. Nunca recibe servicios,
conexiones, widgets ni identidad de la GUI. AlertRepository existente abre y
cierra una conexión por método; transacciones, cooldown, apertura/repetición/
resolución e intentos/retry de notificación conservan su código de dominio.
No hay close ficticio de servicios ni conexión compartida entre Qt y worker.

AlertTickResult frozen transporta solo outcome/códigos/tipo acotado y cinco
conteos copiados. Un error puede ocurrir después de commits parciales: se
informa unconfirmed, no rollback ni cero escrituras garantizadas. Contadores
predeterminados en ese resultado no son un conteo durable de trabajo realizado.
Summary inesperado tampoco se presenta como éxito o como payload público.
No se transportan excepciones/args/tracebacks, SQL o filas a Qt.
last_result representa solo la última evaluación, no un ledger de toda la vida
del proceso. Una evaluación posterior completa no confirma retroactivamente
los efectos parciales de otra fallida. El wiring deberá conservar esa frontera
en su diagnóstico de cierre; no convertir «reanudada» en «todo confirmado».

`controllers/alert_tick_controller.py` conserva el job y un poll hijo Qt hasta
terminar el hilo real y join(0). Emite estados/resultados en Qt; no llama quit,
no espera bloqueando la GUI y no depende de una página ni de un login.
El propietario de proceso deberá retenerlo hasta shutdown_ready: destruirlo
antes no es una forma admitida de cancelar o cerrar una escritura.

## Admisión, temporizadores y cierre

- Construcción inerte. start explícito programa inicio1s/periodo30s con timers
  hijos; QA admite intervalos distintos. No singleShot global superviviente.
- Un solo job. Una petición durante busy no es admitida ni crea cola. Se
  evalúa estado actual, no se acumulan ticks atrasados; no auto retry del job.
- Cada evaluación usa recursos nuevos en su propio hilo no daemon. Excepciones
  de creación/start y salida extraordinaria del worker producen incertidumbre,
  no busy perpetuo o éxito inventado. Diagnósticos deduplicados por código/tipo;
  recuperación reinicia esa deduplicación y conserva conteos originales.
- request_exit detiene timers, cierra admisión y espera evaluación iniciada y
  entrega/join. Nunca aborta SQL/notifier, repite WRITE ni promete plazo/SLA.
  shutdown_ready se emite una vez; ninguna petición desde hilo ajeno es admitida.
- Reentrada durante entrega no inicia otro tick. Cierre solicitado desde un
  consumidor del resultado se anuncia solo después de terminar esa entrega.

## Estado real y trabajo que NO está implementado aquí

Main todavía ejecuta `_run_alert_tick` síncrono y AlertView conserva ACK humano
síncrono. Este componente no mejora la latencia del camino activo por existir.
No sustituir silenciosamente una factory por el servicio ya creado en Qt.

Antes de activar deben conectarse conjuntamente:

1. Factory fresca/scheduler de proceso en Main, retirando el tick/timer anterior
   para no evaluar dos veces. QA migra factories, no servicios compartidos.
2. Admisión común con ACK humano. Antes Qt serializaba tick y ACK; mover solo
   tick permitiría concurrencia nueva. Mientras ACK siga síncrono, reservar su
   WRITE y rechazar/esperar explícitamente la revisión si tick está ocupado,
   conservando actor/contexto/relectura y sin ACK/resolución ficticios. No
   introducir solapamiento de intentos/retries de notificación.
3. Cierre compuesto con control. La espera visible debe aguardar control/READ
   Y avisos, incluidos fallback/finally y reentrada. No terminar Qt al recibir
   solo el shutdown_ready de control. Conservar resultados no confirmados.

ACK en segundo plano es un bloque posterior; no está resuelto por crear este
ejecutor. Logout no cancela la evaluación sistémica ni adopta actor humano.
Si la implementación exige una decisión funcional distinta, mantener su gate.

## Verificación

24 casos sin DB: afinidad/factory fresca/servicio real con repository sustituido,
conteos frozen, schema/errores/resumen inválido, Qt activo durante retención,
no solapamiento/cola/retry, start/cierre/reentrada y terminación del hilo.
106 focales iniciales por perfil (incluidos esos24) pasan en Windows Qt `windows`
10.341s, Linux vendor5.237s y venv5.189s offline. No SLA de runtime real.
La primera ejecución de21 casos previos también pasó, antes de tres guardas
adicionales de revisión; no sumarla a la evidencia final.

Suite oficial inicial:1199 casos/306.673s, fallo en aserción anterior de Usuarios
(2 pulsos, mínimo3 en80ms), no verde. Baseline byte-idéntico y sonda100ms
reproducen en Windows/archive limpio Linux. Fix separado test-only conserva
progreso mientras READ sigue retenida; DESKTOP_QT_PROGRESS_PROBE.md/CI-07.
115 focales finales por perfil PASS: Windows9.802s, vendor6.043s y venv5.801s.
Oficial final1264/1264 PASS,363.965s, fresh Corev7/MariaDB10.6.23 temporal,
sin skips/fallos. Contenedor
hydrobox-automation-repository-test-20261018014054-8ab036 eliminado/ausencia
confirmada. No cambio producto/SQL por CI-07 ni rerun remoto.

Un caso Core temporal usa AlertService real, reloj/snapshot aislados y schema/
transacciones/notificación reales. Comprueba incidente abierto + evento + intento
delivered y conexiones cerradas en hilo distinto de Qt. No ejecuta notificaciones
reintentables de fixtures ajenas. Se verifica en la suite oficial, no en CI sin DB.
El caso Core pasó tanto en la primera suite parcial como en la final. Fuente
final congelada durante/después de la suite; SHA256 de siete archivos producto/
tests/workflow coincide con overlay Linux. Compile/pip check/diff/staging PASS.
El resultado1199 fallido no se cuenta como verde ni se suma a los1264 finales.

Paths/comandos/guard de ambos jobs añaden test_alert_tick_controller, conservando
test_alert_runtime y cobertura previa. La nueva CI propia requiere otro push
autorizado. No atribuirle39107628390, que solo cubre el diagnóstico anterior:
1089/1044 UI/API (1 skip OpenAPI por job),8 runtime ambas,15 scripts/ambos27 media/
runtime/renders/tres artifacts PASS, sin rerun. QA ignorado:
`.hydrobox-review-20261018/alert-tick`. Web/Mobile sin cambios.
