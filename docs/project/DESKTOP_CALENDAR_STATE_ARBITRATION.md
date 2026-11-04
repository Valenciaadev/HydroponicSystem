# Calendarios simultáneos: Apagar gana y omisiones durables

2026-11-04. DEC-098 aceptada por usuario. Implementación local en el MISMO
planner/coordinador/escritor/store; sin otra tabla, DB, cola, worker o esquema.
SHA/CI y resultados finales en CURRENT_STATE. No compone todavía el runner.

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
