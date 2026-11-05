# Calendarios simultáneos: Apagar, omisiones y conflictos de duración

2026-11-04. DEC-098 aceptada por usuario. Implementación local en el MISMO
planner/coordinador/escritor/store; sin otra tabla, DB, cola, worker o esquema.
SHA/CI y resultados finales en CURRENT_STATE. No compone todavía el runner.

## Extensión local DEC-100 — 2026-11-05

Usuario aceptó omitir ambas activaciones temporizadas de distinta duración,
registrar/mostrar conflicto, OFF sobre temporizada y no ejecutar lo omitido
más tarde. CalendarActionCandidate/arbitrate_calendar_actions preparan esas
reglas sin modificar CalendarStateCandidate/arbitrate_calendar_states, usados
para validar la historia set_state ya publicada. Misma duración se coalesce por
UUID estable; duraciones distintas dejan a todos los miembros SIN ganador.
Otro actuador u otro microsegundo es independiente. El rango del feed no se
confunde con límites de registro/sesión/safety. ON indefinido más temporizada
sin OFF permanece cerrado: no se ha definido esa mezcla.

AutomationPlanner.resolve_duration_conflict es un ingreso interno sin I/O:
relee todos los candidatos del instante dentro de una transacción del mismo
store. Solo si el grupo tiene conflicto sin ganador reserva las ocurrencias,
avanza sus cursores y registra resolución original en el journal existente.
Si hay OFF o temporizadas idénticas no consume nada: el ingreso del ganador
se resolverá en el coordinador existente, no en otro ejecutor.

La resolución guarda sitio/dispositivo/actuador/UTC6, fecha original y miembros
con UUID, versión/hash de definición, revisión y duración originales. Cada
ocurrencia tiene un compromiso de pertenencia por SHA256 del grupo en el mismo
journal. Lectura/duplicado verifican snapshots y compromiso; eliminar un miembro,
reescribir duración o repetir una resolución produce error. No se compara con
el catálogo actual para reinterpretar lo que ocurrió antes. Pausa/edición/reinicio
no reabren el grupo. Una admisión previa no puede convertirse en conflicto;
la guarda del coordinador también impide admitir después otro estado del grupo.
El fallo de cualquier reserva/cursor/grupo/compromiso revierte todo.

No tabla, migration, cola, worker, ACK ni comando adicionales. SQLite14/Core11
se conservan. Esto todavía NO publica el conflicto ni lo muestra en UI: el
formato de omisión v1 exige ganador/orden/target_state, por lo que NO se utiliza
con un ganador ficticio. Falta su contrato aditivo de historia y receptor en el
Sync existente, y el de omisiones temporizadas con ganador, antes de activar
admisión run_for/runner. Pruebas y SHA/CI exactas en CURRENT_STATE.

## Implementación set_state anterior (DEC-098)

## Decisión bajo la frontera del escritor

Agrupar solo set_state del mismo actuador/instante UTC6. Estado0 gana sobre1;
entre peticiones iguales, menor UUID de calendario es desempate estable y evita
WRITE redundante. Instantes separados por un microsegundo y otros actuadores
son independientes. Mismo UUID de ocurrencia con versiones/hashes distintos
es conflicto, no dos órdenes. Duplicado idéntico se coalesce. Selector puro no
modifica entradas ni autoriza I/O.

AutomationPlanner.preview comparte el cálculo con plan_in_transaction, sin
avanzar cursores. Dentro del escritor, después de comprobar definición original,
autoridad/prioridad/contradicciones, releer candidatos actuales. Un OFF añadido
mientras ON espera entra en la selección; un llamador perdedor se rechaza sin
reservar ni consumir cursor. El futuro runner debe invocar al ganador.

Al ADMITIR al ganador: en la MISMA transacción guardar su cursor/reserva,
intención/outbox/intento y, para cada perdedora, cursor/reserva y resolución de
omisión original. Fallo de cualquier frontera revierte todo antes del I/O. No
crear comando ni ACK para las perdedoras. Motivos internos simultaneous_off y
redundant_state conservan UUID/versión/hash/instante/revisión, ganador y fecha.
Una omisión no vuelve a intentarse si el ganador falla o cambia la conexión.

## Conservación e idempotencia

La reserva recorded/skipped original describe la evaluación temporal y no se
reescribe. La omisión por arbitraje es resolución separada e inmutable en el
journal existente, enlazada por execution_uuid. Su lectura comprueba snapshots,
selección, instante y admisión/intento originales del ganador. Duplicado retorna
la fecha original; cambio de motivo/ganador o evidencia corrupta falla.

Otro registro del mismo journal fija la admisión del grupo sitio/dispositivo/
actuador/instante. Comprobar cuerpo/procedencia del ganador antes de admitir un
segundo candidato. Un catálogo recibido después no cambia la decisión ya
admitida ni ejecuta otra orden del mismo grupo. Reinicio, pausa y retorno de
autoridad no reviven ocurrencias omitidas. Consulta usa el índice existente de
aggregate_id; no escaneo creciente de comandos ni otra tabla de decisiones.

## Evidencia y límite pendiente

Siete escenarios puros cubren permutaciones, precisión, independencia, versiones,
coalescencia y tipos; siete de integración cubren OFF/empates, catálogo durante
espera, rollback, reinicio/pausa/duplicado, decisión ya admitida y corrupción.
Pruebas seriales simuladas:703 enumeradas, Windows648 PASS/55 skips104.558s;
Linux nativo694 PASS/9 skips33.577s. Compile/diff PASS; resultados en CURRENT_STATE y logs
calendar-arbitration-*.txt fuera de Git. Sin hardware/DB persistente migrados.

Las omisiones quedan LOCALES por ahora. Falta contrato/receptor/publicador de su
historial central antes de componer runtime, además de omisiones por prioridad/
misfire/bajas según diseño, run_for/dosis y retiro del ejecutor anterior. Ningún
evento físico se usa como sustituto de esa resolución. Cámara local real y HIL/
aceptación A13–A18 pendientes; A19–A21 después de Desktop. #27/A17 abiertas.
