# Preparación de integración de control

Estado posterior 2026-10-17: wiring conjunto implementado localmente en
DESKTOP_CONTROL_RUNTIME.md. Main ya no posee gateway/engine activos en Qt.
Lo inferior conserva la auditoría y evidencia del corte preparatorio original;
sus menciones «sin wiring» no describen el runtime nuevo ni le acreditan CI.

2026-10-16. Fase31/PERF-01/#27 OPEN. DEC-082 Accepted; no wiring activo.
Código c18e01e; test-only e088c52, publicados con c5edb3d por autorización.
CI39006924900 propia SUCCESS ambos jobs intento1, sin rerun. DEC-083 aceptada
2026-10-17 tras explicación; recepción afín c61c982, sin wiring. Detalle
en DESKTOP_CONTROL_TELEMETRY_POLICY.md; no repetir gate funcional aceptado.

Logs/metadata verifican SHA c5edb3d486c98917b219ba04cf8def1a56fa0dcb,961/916
UI/API (1 skip por job),15 preparatorias/14 Summary/25 bridge/30 owner en ambos,
15 scripts y ambos27 media/runtime/renders/artifacts PASS. Cinco Core DB son
pruebas locales anteriores; no forman parte del paquete Linux sin DB.
Node20 uploader sigue como aviso no bloqueante histórico, no fallo nuevo.

## Auditoría y alcance de este corte

Main aún crea gateway/repositories/engine en Qt. ActuatorView y el modal de
dosis llaman servicios síncronos; Automation y seis OFF comparten ese gateway.
No basta reemplazar manual o solo submit: la integración deberá cambiar TODAS
las rutas juntas. El bridge anterior mantiene busy hasta reconcile, pero la
relectura y la espera visible aún deben pertenecer al controller de proceso.

CoreControlPortsFactory captura exclusivamente un bool explícito development.
Su constructor no crea recursos ni consulta ambiente/DB. Al llamarla dentro
del owner crea gateway nuevo (simulado solo True; deshabilitado False), tres
repositories nuevos y servicios/engine nuevos que comparten esos repositories,
NO conexiones. El engine usa exactamente los mismos servicios de commands y
dosing que la entrada manual. No gateway inyectado ya iniciado, Qt, serial,
transporte, calibración nueva ni segundo scheduler. Fallo de construcción limpia
el gateway parcial sin ocultar el error original. Factory sin invocación desde
Main: no activar automáticamente por importar el módulo.

El owner anterior hacía genérica cualquier excepción: perdía las seis
validaciones de dosis que el modal ya muestra de forma segura. Este corte
centraliza únicamente esa allowlist y la transforma en códigos públicos locales.
Qt reconstruye solo mensajes constantes a partir de códigos; no cruza excepción,
fila, contexto, SQL, correo ni texto libre. El mismo texto en RuntimeError,
DispatchError u otra operación sigue genérico. Error desconocido permanece
unconfirmed/accepted=None, sin retry/rollback/ACK ni afirmar que no se persistió.
No se cambia DosingService, normalización Decimal, calibración ni SQL.

## Antes del wiring conjunto

1. Suscripción/ingestión de telemetría afín: IMPLEMENTADA AISLADA c61c982 bajo
   DEC-083, todavía sin selección desde Main. Callback actual puede ejecutarse en
   el hilo del productor. Nunca poner ingest/DB en Qt ni mandar QWidget al owner.
   No coalescer ni descartar snapshots ANTES de persistir; conservar identidad
   de evento, idempotencia, cero/missing, UTC y duplicados sin nuevas medidas.
   Definir y probar presión de entrada y cierre antes de conectar un productor.
   El corte original de preparación no creaba cola; el inbox posterior prueba
   presión/drenaje con25 nuevas sin DB +dos Core,1143 oficiales/cleanup y129
   finales por perfil Windows/Linux PASS. Publicado con b5a282b; propia
   CI39084202831 SUCCESS ambos intento1,994/949 UI/API (1 skip cada uno),25 inbox
   y resto del pipeline verde. Delivery Qt posterior implementado AISLADO:
   DESKTOP_CONTROL_QT_BRIDGE.md,25 nuevas/154 focales por perfil PASS; no wiring.
2. Controller global AISLADO local63188e8 implementa actor/rol/epoch y READ global
   aunque se destruya página;35 nuevas sin DB +una Core/189 focales por perfil
   Windows/Linux PASS. DESKTOP_CONTROL_CONTROLLER.md; todavía sin activación Main.
3. Controller coordina cierre/read/owner sin bloquear Qt. Integrar antes de quit:
   Qt vivo y espera visible hasta operación iniciada,
   seis OFF/close/join. Mantener fallbacks best-effort sin prometer SLA físico.
4. Manual/dosis/ticks/recovery/OFF/close bajo UN owner, sin pasar el gateway entre
   Qt y worker ni arrancar dos engines. Standalone síncrono explícito conserva
   su compatibilidad; no alterar transportes ni contratos compartidos.

La factory no es ACL ni garantía por introspección sobre factories arbitrarias.
No mejora de latencia real ni aceptación física hasta integrar y verificar.

## Evidencia de publicación anterior y pruebas de este corte

Push autorizado94e299e/8749972 cumplido. CI39004595764 sobre SHA exacto
87499729c215c9ac88ba1e8997df313ea6130f3b SUCCESS amd64/ARM64 intento1, sin rerun:
945/900 UI/API (1 skip cada uno),25 ControlBridgeTests confirmadas en ambos,
15 scripts y ambos27 media/runtime/renders/artifacts PASS. Ese run acredita
bridge, NO la factory ni los códigos posteriores de este documento.

15 pruebas preparatorias simulan persistencia con servicios reales y prueban
recursos frescos/compartidos solo dentro del owner, afinidad, cleanup parcial,
perfiles explícitos, códigos exactos/formatter hostil/GC y delivery Qt.
Cinco pruebas ADICIONALES usan Corev7/MariaDB10.6 temporal y gateway simulado:
actor original/None DEV, ocho sent manual+OFF sin reported/ACK, dosis Decimal
8.3→3452 ms sin nutrient_application, claim once sin duplicar y validación
real de cantidad mínima, además de fail-closed sin gateway activo. Restauran
solo filas propias y estados capturados; reloj aislado evita recovery/claims
sobre fixtures ajenos. Estas cinco son locales del verificador DB, NO del
empaquetado Linux sin DB. No sumar conteos solapados ni afirmar HIL.

Se conserva el fallo inicial de la prueba de factory: fixture de nutriente sin
actuator_key, no un fallo de DosingService. Primera suite1107 terminó con cinco
errores de fixture por role_key=worker en vez de operator y un fallo de heartbeat
de Inicio. No se modificaron roles ni SQL;20 casos Core/preparatorios pasaron
después en nueva DB temporal. Inicio esperaba una ventana fija de80 ms: una
sonda con timer160 ms reproduce la misma aserción con ticks=0 y consulta aún
retenida ANTES de teardown. No demuestra la causa del retraso original.
La prueba ahora espera un evento REAL mientras la consulta sigue retenida,
con deadline y mismas guardas de hilo/SQL; se añade caso160 ms. No se cambió
SummaryView ni se relajó la afirmación de no bloquear Qt con READ.

La segunda suite1108 falló SOLO en nuestro test Qt: cache ready no implica que
startup ya se haya entregado. La sonda reproduce startup+dose queued; el test
se corrige capturando request_id y reteniendo deliberadamente startup. Conserva
exactamente un resultado para ESA dosis; no se modifica el bridge para ocultar
un evento legítimo. Se conservan ambos logs fallidos y sondas ignoradas.

Resultado final del conjunto c18e01e/e088c52:1108 oficiales PASS sobre fresh
Corev7/MariaDB10.6 temporal, runner completo con fail-fast y sin skips/fallos;
cleanup/ausencia exacta de hydrobox-automation-repository-test-20261016231827-1d09ee
confirmados.173 finales por perfil Windows Qt windows explícito/Linux vendor/
venv offline PASS, incluidos heartbeat160 ms y correlación Qt retenida.
Compilación/pip check/diff/revisión de staging PASS. QA control-preparation/.
15 preparatorias entran en paths/comandos/guard de ambos jobs; cinco Core DB
solo en el verificador local, no inventar evidencia SQL/ARM64. Nuevos pushes
requieren aprobación para verificar SU CI. Push de preparación cumplido arriba.
Después entrada afín de telemetría con política de presión/cierre aceptada,
controller/reconciliación y wiring conjunto, no transporte
real ni decisiones implícitas de perder medidas. Auditoría2c50a7e/11bc3da ya
publicada, CI39011160167 SUCCESS ambos intento1,969/924 UI/API y ocho casos ambas,
resto del pipeline verde. El inbox posteriorc61c982 tiene evidencia separada
arriba; no atribuirle CI vieja. #27/Fase31 sigue OPEN.
