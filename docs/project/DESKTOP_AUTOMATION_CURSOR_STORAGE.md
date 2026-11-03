# Calendarios Edge: cursor y reserva transaccionales

2026-11-03. #27/Fase31. Implementación local conforme a DEC-097 y
DESKTOP_AUTOMATION_PLANNING_DESIGN.md. Reutiliza SQLite EventStore y la
transacción del owner existentes. No compone todavía ejecución de horarios.

## Estado durable

Migración SQLite12 aditiva crea automation_cursors_local: una fila por UUID,
versión/hash de definición, inicialización, próximo vencimiento nullable y último
avance UTC con seis decimales. Índice parcial del próximo vencimiento; sin DB,
daemon, cola o outbox adicionales. Core10 y contratos públicos intactos.

La migración conserva definiciones, ocurrencias, journal, inbox/outbox y metadata;
no inventa cursores ni calcula con el reloj de arranque. AutomationPlanner
inicializa explícitamente desde installed_at de la versión conocida al planificar
por primera vez. Copias previas con milisegundos siguen siendo legibles. Cambiar
de versión toma su nueva recepción; igual versión/reinicio conserva avance.

## Operación atómica

plan_one abre una transacción del store existente. plan_in_transaction permite
que el escritor amplíe la MISMA transacción para una futura admisión; exige
owner activo, sin nested transaction ni otro hardware coordinator.

Dentro: leer definición activa/recibo/cursor validados, calcular el paso puro,
reservar ocurrencia si corresponde, guardar avance condicionado al cursor leído
y escribir journal. Si fallan reserva, cursor, journal o trabajo posterior del
owner, se revierte todo. Dos conexiones concurrentes no reservan el mismo horario
dos veces. save_automation_cursor revalida definición, primera recepción, versión/
hash, transición calculada y comparación completa del cursor anterior en SQL.
Un avance con vencimiento exige que exista su reserva durable.

Idle no modifica cursor, fechas o journal; once agotado conserva NULL localmente,
sin deshabilitar la definición central. Misfire conserva la frontera exacta y
salta desde now sin reproducir todo el backlog. Pausa/baja devuelve inactive y
preserva evidencia anterior. Una edición/baja/avance posterior invalida un cálculo
guardado por un caller antiguo. Corrupción no se trata como ausencia/inicialización.

Si una copia anterior ya tenía una ocurrencia reservada, el planner puede avanzar
el cursor devolviendo duplicate y occurrence=None; conserva el registro original
y no vuelve a ofrecerlo como reserva nueva. Nunca renueva su fecha o decisión.
Retroceso UTC respecto al último avance produce CalendarClockUnavailable antes
de reservar, incluso al recibir otra versión. El fallo de un calendario no
mantiene una transacción que impida planificar otro.

## Límite de integración

due significa elegibilidad temporal y recorded significa reserva. No son permiso,
envío, ejecución o ACK. AutomationPlanner no recibe adaptador físico, no crea
comandos ni outbox y no está conectado al worker. Las pruebas no demuestran aún
operación autónoma completa de A17 ni HIL.

La siguiente integración debe conservar actor/ocurrencia y autoridad originales
en el escritor, revalidar después de esperar y unir admisión al mismo commit.
No reproducir una lista de reservas como órdenes. El contrato físico vigente
todavía no admite actor calendario: resolverlo, así como prioridad horario/umbral
y run_for/dosis, antes de habilitar ejecución. La prioridad humana local de
cinco minutos ya aceptada permanece vigente. No mantener dos ejecutores del sitio.

Fresh12 y upgrade11→12, rollback de migration12 fallida, reserva/cursor/journal
fallidos, CAS obsoleto, edición/baja/reinicio, clock regression, corrupción y
concurrencia se prueban sobre bases temporales. Guarda de versión futura ahora13.
No se migró una DB persistente ni se provisionó Jetson/servidor/hardware.

## Verificación de esta unidad

14 casos de integración nuevos PASS. Suite Edge CPython3.10:649 enumerados en
Windows (594 PASS,55 skips previos,76.768s) y Linux (640 PASS,9 skips previos,
68.556s). Peer C++/protocolo mínimo:2 PASS3.012s, sin instalar pytz en ese peer.
Contratos/pins:9 tests PASS1.434s y9 verificaciones de espejos canónicos PASS;
Mobile conserva28 operaciones. Compile/diff PASS. Evidencia local fuera de Git:
workspace .artifacts/recovery-20261103/automation-cursor-*.txt.

Checkpoint anterior91e4b394664dde0e9043be502e8d0ee8f15cad5b publicado con
Ecosystem41736488669 SUCCESS y Linux-package41736488691 SUCCESS (AMD64/ARM64).
Esos runs verifican el cálculo compartido/packaging anterior, no este nuevo
cursor SQLite12, cuya CI propia requiere publicación posterior autorizada.
