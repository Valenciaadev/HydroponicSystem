# Calendarios Edge: registro local de ocurrencias

2026-11-03, #27/Fase31, DEC-088. Preparación local sobre el SQLite EventStore
existente; complementa DESKTOP_AUTOMATION_FEED.md. No activa un ejecutor.

## Identidad y conservación

La identidad usa UUID del calendario + instante programado UTC con seis
decimales y Z. La versión no forma parte de esa identidad: coincide con la
unicidad actual de Core (automation_rule_id, scheduled_for). Editar la acción
no permite registrar otra vez el mismo instante. occurrence_id deriva UUIDv5
estable; no es un command_uuid ni un actor nuevo del contrato físico.

Migración SQLite11 aditiva crea automation_occurrences_local con clave única
por calendario/instante y referencia al UUID conservado en la copia local.
Guarda versión, definición completa/hash, revisión de descarga, instante y
fecha de registro originales. Una actualización/baja del feed no altera esa
evidencia. Core10 y contratos API/Sync/MQTT/serial permanecen intactos.

## Transacción y significado

record_automation_occurrence exige transacción del owner existente, definición
activa con versión exacta y revisión instalada válida. Registro y journal van
en esa transacción, que puede abarcar en el futuro la admisión del mismo
coordinador. SQLite serializa owners concurrentes: solo uno obtiene registro
nuevo. Un duplicado válido devuelve None; no renueva fechas ni reaparece como
una nueva admisión después de una edición/baja/reinicio. Corrupción falla
explícitamente, incluso al consultar un duplicado.

El candidato debe estar venciendo o vencido: no se aceptan instantes futuros.
Dentro de misfire_grace_seconds inclusive queda recorded; exceder la ventana,
incluso por un microsegundo, queda skipped. Se conserva esa decisión original
cuando el reloj retrocede o se reinicia. Es la frontera del motor existente,
sin cambiar la tolerancia, DST o prioridades del producto.

recorded significa reserva durable, NO autorización, envío, ejecución o ACK.
La función todavía recibe el instante de un futuro planificador; no acredita
que ese instante corresponda al calendario. No calcula próximo horario, cursor,
primera activación, backlog o conflicto con umbrales. No hay método de replay,
worker, outbox nuevo, adaptación a smart_rule/external ni llamadas desde runtime.
Guardar run_for/dosis sigue sin autorizar esas acciones.

La futura admisión deberá validar la ocurrencia y la autoridad original dentro
del escritor y vincular la intención física atómicamente. Nunca interpretar un
registro aislado como permiso de reenvío; resolver su evidencia antes de actuar.
Primera descarga/versión nueva, cursor/reloj/DST y conflicto horario/umbral
requieren cerrar el diseño antes de componer el ejecutor. El calendario Core
anterior no puede permanecer como segundo ejecutor del mismo sitio.

## Verificación

Pruebas sintéticas cubren concurrencia entre conexiones SQLite, duplicado tras
editar/borrar/reiniciar, evidencia original, límite exacto de misfire, rollback
del owner/journal, datos corruptos y ausencia de comandos/outbox al registrar.
Fresh install, upgrade10→11 preservando copia/inbox/outbox/journal/metadata y
rollback de migration11 fallida se verifican sobre bases temporales. Guarda de
esquema futuro ahora12, sin retirarla. No se migró una DB persistente.

La CI anterior del checkpoint6089fe0 falló en el peer C++ mínimo por import
global de pytz desde SQLite. Corrección separada eafed4c carga pytz al validar
zonas de calendarios; conserva versión/locks y validación IANA obligatorias.
Regresión -I -S comprueba import mínimo y fallo explícito si se intenta validar
una zona sin esa dependencia. No se añaden paquetes al contenedor C++ ni se
omite una prueba para obtener verde. Evidencia final y CI exactas en
CURRENT_STATE.md; simulación no acredita HIL ni A17 como terminado.

Resultado local:11 pruebas nuevas del registro;620 Edge enumeradas por plataforma,
Windows565 PASS/55 skips70.189s yLinux611 PASS/9 skips60.494s (omisiones previas).
La regresión de import se añadió después de esa colección y pasó aparte en
ambas:Windows0.220s/Linux0.612s. Total621 casos únicos comprobados por plataforma,
sin repetir las suites completas por esa prueba adicional.

verify-contract-simulation.ps1 completó siete etapas:18 casos de protocolo,
Edge, runtime/traza C++ de39 frames, dos pruebas con peer C++ y2374 Desktop
enumeradas/8 skips399.768s contra Core efímero. Nueve tests contratos/pins y
nueve verificaciones canónicas PASS; compile/diff PASS. Logs del workspace
.artifacts/recovery-20261103/automation-occurrences-*.txt; el resumen integral
guarda las etapas y la salida de tests de sus hijos se mostró en consola.
