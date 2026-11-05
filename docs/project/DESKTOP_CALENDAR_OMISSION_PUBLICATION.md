# Publicación de omisiones originales de calendario

Implementación local 2026-11-05; publicación/CI exactas en CURRENT_STATE.md.

## Frontera de admisión

CommandCoordinator añade la identidad outbox de cada omisión dentro de la misma
transacción owner que ganador, intento, cursores, reservas y decisión de arbitraje.
Si falla ese enqueue, tampoco se escribe al peer físico. No se crea un comando
para la perdedora ni se presenta la omisión como ACK físico.

El helper original_omission vuelve a leer la decisión única del journal y su
evidencia original: definiciones de las ocurrencias, ganador, registro, hash,
scope sitio/dispositivo, actuador, instante y autoridad automática original.
No consulta la cabeza actual ni recalcula desde el calendario editado. Añade
authority_change_uuid desde el registro ganador para formar los13 campos del
contrato ya publicado. El evento usa decided_at original, no created_at del
outbox ni el reloj de la recuperación.

## Persistencia y recuperación

Misma tabla outbox y clave automation-omission:{execution_uuid}; ningún campo
de versión/motivo permite otra identidad para esa resolución. Un cuerpo distinto
para la misma clave falla por conflicto. El vínculo command_uuid del outbox
apunta al GANADOR solo como dependencia; no convierte la omisión en una orden.

El mismo flush recupera un número acotado de decisiones anteriores que todavía
no tengan esa identidad outbox. Revalida originales y encola bajo transacción.
Una decisión corrupta falla explícitamente; no se reconstruye desde datos actuales.
Una resolución ya encolada, incluso terminal, no se vuelve a producir al reiniciar.

SQLite14 añade únicamente idx_journal_type_id sobre journal(event_type,id).
La auditoría detectó que faltaba ese acceso para buscar omisiones entre la
telemetría histórica. No añade tabla, columna, cursor de recuperación o worker.
La migración13→14 es transaccional y conserva todas las filas; el fallo tras
crear el índice revierte también índice y versión. La prueba consulta EXPLAIN
de la SQL realmente ejecutada, sin depender de tiempos del equipo.

## Orden causal y transporte

Se reutiliza pending_sync_outbox y su filtro de registro local ANTES de LIMIT.
Autoridad original publicada → recibo durable del registro ganador → omisión.
La publicación requiere los recibos originales validados de autoridad y ganador.
Si ese registro espera o se rechaza, la omisión permanece local y la salud/
telemetría independiente sigue drenando. El rechazo del registro ya conserva su
journal de intervención; no se inventa un recibo del servidor para la omisión.

El mapper existente mantiene su nombre público por compatibilidad. Lotes sin
omisiones conservan versión1 y su UUID anterior. Si contienen una omisión,
elige el sobre2 con namespace propio, validando los eventos anteriores con v1.
HTTPS consume la MISMA ruta autenticada y requiere la versión explícita; no hay
downgrade, otro cliente API, otra cola ni reenvío físico por fallo HTTP.

Respuesta perdida: se conserva el cuerpo/UUID y el outbox pendiente; el retry
HTTP existente recibe el duplicado y guarda su recibo. Aun después de reiniciar,
no se vuelven a enviar órdenes COMMAND. Los límites de seguridad y las reglas de
recuperación QUERY siguen siendo los existentes.

## Alcance pendiente

Este bloque publica solo las decisiones simultaneous_off y redundant_state
producidas por el ingreso set_state reversible actual. No compone un runner
global, habilita run_for/dosis, inventa otras omisiones ni activa hardware.
Core11/receptor Web deben estar publicados antes del consumidor. No migra Core
persistente ni configura Jetson/servidor. #27 sigue abierta; A19–A21 después de
Desktop offline, según el orden solicitado por el usuario.

## Evidencia final local

724 pruebas enumeradas por plataforma: Windows669 ejecutadas/55 skips PASS
88.691s; Linux715 ejecutadas/9 skips PASS34.562s. Incluyen respuesta perdida y
reinicio sin nuevos frames COMMAND, rollback antes de I/O, cuerpos alterados,
recuperación tras baja del calendario, drenaje de salud con dependencias pendientes
o rechazadas, HTTPS mismo scope/ruta sin downgrade, upgrade13→14 con todas las
filas conservadas y EXPLAIN de consulta real.13 guardas de ecosistema y15
comprobaciones espejo PASS; Mobile28 operaciones intactas. No son pruebas físicas.
