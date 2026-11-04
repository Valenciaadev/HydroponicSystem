# Hechos de calendario: persistencia y publicación en Sync existente

2026-11-04. #27/Fase31, unidad local. Requiere receptor Web0bdeef9 publicado,
CI41930843902 SUCCESS. Transporte preparado en Desktop12a308a. La unidad actual
no compone runner ni concede admisión física; CURRENT_STATE conserva SHA/CI.

## Conservación y límites

El mismo command_inbox/outbox/journal guarda origen automation, cuerpo v2 y hash
originales. Exige transacción del owner, reserva recorded existente y snapshot
original coherente: calendario/versión/instante/hash/acción y UUID de orden,
request local consistente y autoridad histórica automática del mismo scope,
no posterior al hecho. La fecha admitida no precede a la reserva. Un historial
puede importar después de editar/pausar la definición; guardar metadata no
permite ejecutar ese calendario antiguo. Un origen falso smart_rule/external
se rechaza, los validadores v1/v2 siguen cerrados y el selector solo reconoce v2
explícito. No convertir versión desconocida ni recibo en permiso físico.

Automation continúa EXCLUIDO de pending_commands/pending_actuator_commands.
El coordinador de envío tampoco admite ese origen aún. No añadir otra DB,
cola, worker o servicio. El futuro ingreso debe revalidar definición habilitada,
revisión, reloj, prioridad y autoridad después de esperar al escritor y componer
cursor/reserva/intención/intento en la misma transacción antes del I/O guardado.
Ese ingreso, recuperación QUERY y arbitraje OFF aceptado siguen pendientes.

## SQLite13, independiente de Core10

Solo ampliar CHECK de origin en command_inbox mediante reconstrucción atómica;
conservar columnas, filas y relaciones. El catálogo actual no tiene índices
secundarios/triggers de producto en esa tabla que haya que reconstruir; la PK
se conserva. Outbox/journal/autoridad/ocurrencias no se recrean ni se reinician.
Foreign keys se desactivan únicamente fuera de la transacción de esa migración,
se comprueba foreign_key_check antes de COMMIT y se restauran siempre. Fallo
tras DROP/rename revierte tabla, filas y versión. FK anterior dañada aborta;
no declarar migración válida ni reparar datos silenciosamente. Lectores antiguos
rechazan una DB13; no se aplica downgrade. Solo bases temporales por este trabajo,
ninguna DB persistente/Jetson/servidor provisionados.

## Orden causal y fallos

Original autoridad publicada→hecho v2→recibo durable→resultados, sin exigir que
la autoridad histórica vuelva a ser cabeza actual. Validar contenido/hash/scope
de la publicación original antes de HTTP y de exportar resultados. Recuperación
v1 conserva hecho→autoridad local. SQL filtra dependencias ANTES de LIMIT para
que más de cien calendarios esperando no oculten un v1 listo del que depende
la cadena. Solo una publicación de hecho y una de autoridad por tick, en el
coordinador existente. No escaneo creciente ni otra cola.

Respuesta perdida reintenta HTTP con cuerpo/UUID/autoridad originales; recibo
duplicate conserva el registro anterior. Fallo al guardar recibo mantiene los
resultados locales aunque HTTP haya tenido éxito. Conflicto/cuerpo/recibo inválido
bloquean explícitamente esa publicación, sin liberación ni reintento automático.
Telemetría/salud independientes pueden drenar. No sustituir recuperación física
por ese reintento HTTP, no fabricar ACK/estado reportado y no enviar órdenes
históricas al feed central.

## Verificación y siguiente paso

Quince pruebas nuevas: metadata sin recuperación física, snapshot/actor/scope,
historial tras edición/baja, cadena causal/reinicio/respuesta perdida, gate de
resultados y salud independiente, conflicto/recibo corrupto/fallo al persistir,
rollback final del outbox, más de cien hechos esperando y fresh/upgrade12→13/
rollback/FK dañada/lector antiguo. Suite completa674 enumeradas: Windows619 PASS/55 skips92.734s; Linux
nativo665 PASS/9 skips29.464s. Once contratos/pins root PASS2.461s; compile/diff
PASS. Logs calendar-storage-*.txt en CURRENT_STATE. Fallos intermedios de fixtures
se corrigieron sin cambiar guardas ni límites.

Siguiente: admisión set_state en el coordinador/escritor existentes, unida al
planificador, con serial simulado y recuperación sin COMMAND repetido. Run_for/
dosis/omisiones, retiro del ejecutor anterior, composición, cámara local real,
HIL y aceptación siguen pendientes. A19–A21 después de Desktop. #27 permanece
abierta; estos hechos y sus tests no acreditan autonomía operativa completa.
