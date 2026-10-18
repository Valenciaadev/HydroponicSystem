# Ejecutor de control — primera unidad aislada

Actualización de estado 2026-10-17: el owner ya se conecta conjuntamente al
runtime local de Main/Views: DESKTOP_CONTROL_RUNTIME.md. El corte histórico
inferior fue aislado; sus límites de evidencia no acreditan el wiring nuevo.

2026-10-16. Código6b397f6 publicado con b887f88. Fase31/PERF-01/#27 OPEN, DEC-082 Accepted.
Sin wiring: Main, Views,
servicios de dominio, SQL, gateway y Automation existentes no se modifican ni
se activan mediante este módulo. No hay factory productiva/default ni transporte.

## Implementación

services/control_executor.py mantiene un Thread dedicado no-daemon, Condition y
cola acotada por tipo (una manual, un tick y un status pendiente; barrera reserva
su entrada tras descartar pendientes). Constructor no crea puertos ni arranca
hilo; start explícito construye ControlPorts dentro del owner, inicia gateway,
ejecuta recovery best-effort y publica estado inicial. Una factory de confianza
debe devolver recursos NUEVOS y limpiarlos si falla antes de devolverlos; no
introspección que garantice ausencia de QWidget en factories arbitrarias.

Servicios/repositorios/gateway se invocan en ese mismo hilo. No Qt, callbacks UI
ni lambda de vista en jobs. ControlIntent frozen acepta claves canónicas,
epoch, actor original, target int o Decimal de dosis; servicio conserva validación
de dominio/calibración. None DEV se conserva para set_state, no para dosis UI.
Cada admisión tiene receipt/request_id LOCAL distinto de command_uuid; no es
idempotencia durable ni dedupe/retry entre procesos o nuevas acciones explícitas.
El owner no es una ACL de usuarios: el futuro bridge debe conservar verificación
de rol/sesión y presentación de validaciones públicas, sin enviar getters UI al hilo.

Receipts no ejecutan callbacks; done/result(timeout=0) permiten polling sin
espera. Resultados frozen conservan accepted real, UUID canónico y warning de
tracking, no filas privadas/exceptions/tracebacks. Excepción del servicio da
resultado ambiguo con accepted=None, no rechazo seguro. Aceptación conocida con
correlación inválida sigue accepted=True pero outcome unconfirmed. Batch OFF
accepted significa TODOS aceptados, no ACK; failed_keys enumera no confirmados.

snapshot toma solo el lock y devuelve copia frozen de estado/cache; nunca toca
gateway en Qt. refresh_status se coalesce y ejecuta is_available/status_snapshot
en owner. Cache solo admite modo/conexión conocidos y datetime; falla cerrada
ante error, sin filtrar campos libres/diagnósticos. No polling autónomo nuevo.
Fallo de recovery se registra acotado, startup devuelve RECOVERY_UNCONFIRMED
y no introduce deshabilitación permanente nueva, como el Main actual.

## Admisión y cierre

El paso de queued a active se hace bajo el mismo lock que leave/epoch. Logout
descarta pendientes con resultado explícito sin entrar al servicio; lo activo
termina sin abort/retry. Manual nueva se rechaza busy mientras hay operación
activa; ticks/status repetidos comparten receipt sin crecer la cola. La barrera
impide nuevas admisiones hasta seis OFF, actor None/restore=False. Todos se
intentan pese a fallo parcial; offline no crea comandos. Logout después reabre
admisión/Automation con epoch nuevo, pero rechaza un intent del epoch anterior.

Exit cierra admisión permanentemente y coalesce con OFF ya pendiente/activo.
Después de la operación iniciada y el batch, close se ejecuta en owner. Receipt
de salida se completa después del intento de close; fallo de close conserva
aceptación de OFF y devuelve CLOSE_UNCONFIRMED, no repite el batch. Estado closed
significa hilo terminado, no prueba de transporte cerrado o parada física.
join(timeout=0) solo observa: no mata hilo ni convierte timeout en cancelación;
self-join se rechaza. Factory/start fallidos completan pendientes y limpian el
gateway recibido. Un puerto bloqueado puede mantener vivo el owner; se conserva
la espera elegida, no se promete SLA ni garantía en apagado forzado.

## Evidencia y alcance pendiente

30 pruebas nuevas con Event/lock para retener fronteras sin sleeps arbitrarios:
factory/start/recovery/servicio/status/close afines, busy/reentrada/self-join,
snapshots/actor/Decimal/None, descarte queued, manual/tick iniciados, coalescing,
barrier→exit, cierre temprano/fallido, parcial OFF, offline, privacy y errores.
ActuatorCommandService real e InProcessSimulatedEdgeGateway/asyncio se prueban
juntos con repository falso: sent no se convierte en ACK. No DB/hardware real.
Módulo incluido en triggers/comandos/guard de ambos jobs Linux.

Primera ejecución restringida dejó timeout en la creación del loop. Sonda
independiente con faulthandler mostró socket.accept→socketpair→asyncio proactor
durante new_event_loop; idéntica sonda nativa completó. Se detuvo SOLO el proceso
de esa prueba, identificado y validado por command line; el rerun nativo28 PASS.
No se cambió gateway existente ni se ocultó un fallo CI. QA ignorado control-owner/.
1060 oficiales fresh Corev7/MariaDB10.6 temporal PASS; cleanup/ausencia de
hydrobox-automation-repository-test-20261016172104-83da68 confirmados.115 por
perfil Windows/Linux PASS antes de revisión final. Después, sonda mostró que
OS Thread.start fallido dejaba starting/join excepcional: fix previo al commit
con dos pruebas nuevas, incluida observación de start concurrente.117 finales
por perfil Windows Qt windows explícito/Linux vendor/venv offline PASS.
Suite1060 precede ese ajuste de arranque; no afirmar suite oficial completa1062.
Compilación/pip check/diff/staging PASS. Push autorizado6b397f6/b887f88 cumplido:
CI39002637323 SUCCESS amd64/ARM64 intento1,30 owner confirmadas en ambos;
920/875 UI/API (1 skip por job),15 scripts y ambos27 media/runtime/renders/
artifacts PASS, sin rerun. Corte posterior94e299e añade bridge Qt aislado,
25 nuevas/142 por perfil y1087 oficiales/cleanup PASS, incluyendo los guardas
finales de arranque del owner. Bridge publicado con8749972, CI39004595764
SUCCESS ambos intento1,25 bridge en ambos;945/900 UI/API (1 skip por job),
15 scripts y ambos27 media/runtime/renders/artifacts PASS. Sin rerun.
Preparación posterior c18e01e + test-only e088c52: factory Core/códigos y
heartbeat robusto,20 nuevas +1 variante,1108 oficiales/cleanup y173 por perfil
Windows/Linux PASS. Publicados con c5edb3d; propia CI39006924900 SUCCESS ambos
intento1,961/916 UI/API,15 preparatorias/14 Summary confirmadas ambas:
DESKTOP_CONTROL_INTEGRATION_PREPARATION.md. No atribuirle CI de padres.
Auditoría2c50a7e publicada con11bc3da; CI39011160167 SUCCESS ambos intento1,
969/924 UI/API y ocho casos ambas, resto del pipeline verde. DEC-083 aceptada.
c61c982 añade inbox afín/ingestión/cache aislados, capacidad32 externa +un
slot inline, presión/rechazo y drenaje tras OFF.25 nuevas sin DB +dos Core;
1143 oficiales/cleanup y129 finales por perfil Windows/Linux PASS, sin wiring.
DESKTOP_CONTROL_TELEMETRY_POLICY.md. Publicado con b5a282b; propia CI39084202831
SUCCESS ambos intento1,994/949 UI/API (1 skip por job),25 inbox y cobertura
anterior confirmadas ambas; scripts/27 media/runtime/renders/artifacts verdes.

Bridge94e299e ya entrega resultados/estados queued y conserva busy hasta
reconcile explícito. Factory Core c18e01e construye servicios/repositorios
afines sin activarse desde Main. Ingestión afín y delivery Qt de medidas/errores
ya existen aislados (DESKTOP_CONTROL_QT_BRIDGE.md);25 casos nuevos/154 focales
por perfil Windows/Linux PASS, publicados con bdde06a y propia CI39086084333
SUCCESS ambos intento1,1019/974 UI/API (1 skip por job) y resto verde.
Controller global/reconciliación/epoch/cierre aislados local63188e8,35 nuevas sin
DB +una Core/189 focales por perfil PASS: DESKTOP_CONTROL_CONTROLLER.md.
Todavía faltan selección activa de factory, cierre previo a quit con espera
visible, y wiring de TODAS las
rutas. El slot manual de este owner se libera al terminar operación, no al
terminar una futura relectura UI. No construirlo desde Main ni mezclarlo con el
gateway existente antes de esa integración. No hay mejora de UX/latencia real
medida, reducción de memoria global, transporte ni aceptación física nueva.
