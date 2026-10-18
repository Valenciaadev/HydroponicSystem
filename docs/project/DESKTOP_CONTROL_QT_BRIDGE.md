# Puente Qt de control — unidad aislada

Actualización de estado 2026-10-17: Main ya lo usa mediante su controlador global
en la integración local DESKTOP_CONTROL_RUNTIME.md. Se conserva abajo la historia
de la unidad aislada, no una prohibición vigente del wiring conjunto aprobado.

2026-10-17. Fase31/PERF-01/#27 OPEN; DEC-082/DEC-083 Accepted.
Código94e299e publicado con8749972. CI39004595764 SUCCESS ambos jobs intento1,
25 bridge confirmadas en ambos;945/900 UI/API (1 skip por job),15 scripts y
ambos27 media/runtime/renders/artifacts PASS, sin rerun. Preparación posterior
c18e01e/e088c52 publicados con c5edb3d; propia CI39006924900 SUCCESS ambos
intento1,961/916 UI/API,15 preparatorias/14 Summary confirmadas ambas:
DESKTOP_CONTROL_INTEGRATION_PREPARATION.md; no wiring nuevo.

## Diseño de este corte

ControlBridge recibe un ControlExecutor explícito, propiedad del controller de
proceso. No construye factories productivas ni se importa desde Main/Views.
Solo Qt llama su API; el owner nunca guarda QObject, callbacks de vistas ni
señales. Un QTimer consulta receipts no bloqueantes y snapshot/cache del owner;
una única señal privada queued entrega eventos públicos inmutables en Qt.
No invoca puertos, SQL, join con espera ni result con timeout positivo.

Registro acotado por operación: startup, manual, tick, status, safe_off. Tick y
status también se coalescen antes de consultar al owner. Rechazos inmediatos se
devuelven al llamador sin acumular notificaciones. request_id no es command_uuid.
La admisión no acredita autorización: controller/vista deberán capturar rol,
actor, sesión y contexto vigentes, y traducir validaciones de dominio seguras.

Una manual mantiene busy incluso después del resultado hasta reconcile con su
request_id y epoch exactos. Esa confirmación solo libera presentación después
de una futura relectura; no confirma ACK ni es rollback/retry. Logout invalida
entregas y busy de la sesión anterior, pero la barrera del owner sigue impidiendo
nuevas órdenes hasta seis OFF. Generación local y epoch se comprueban otra vez
al entregar cada evento queued, incluso frente a reentrada desde un slot.
El consumidor también debe comparar epoch/generación y su revisión de página:
Qt puede invocar varios slots de una misma emisión y uno puede navegar/cerrar
sesión antes del siguiente. No pasar closures que retengan una vista desechable.
La reconciliación futura debe pertenecer al controller de proceso, no depender
de que siga viva la página que abrió la acción; de lo contrario busy quedaría
sin una relectura que lo libere tras navegación en la misma sesión.

Exit espera receipt de OFF/close Y join(0) verdadero antes de shutdown_ready.
Qt sigue vivo y el controller futuro deberá mostrar espera e interceptar quit.
No timeout/abort ni cierre físico garantizado. Destruir un consumidor Qt
desconecta sus slots; destruir el bridge NO mata al owner ni cierra recursos.
El controller de proceso debe conservar owner/bridge hasta salida normal.

Este bridge entrega resultados/estados de control y telemetría queued, NO ingiere
ni descarta snapshots del gateway. Owner c61c982 ya tiene suscripción/ingestión
afín. Selección de factory desde controller y wiring conjunto de todas las rutas
siguen para integración. Factory Core/códigos seguros c18e01e ya están
probados sin activarse; no reutilizar el gateway iniciado por Main en este owner.
No doble engine, cambio de SQL/contratos/transporte, hardware ni mejora UX real.

## Extensión de telemetría aislada

Código fbbacce publicado con bdde06a por autorización; propia CI39086084333
SUCCESS ambos intento1,1019/974 UI/API (1 skip por job),25 telemetry_bridge/
25 inbox/25 bridge/30 owner/15 preparación/14 Summary en ambos;15 scripts,
ambos27 media/runtime/renders/artifacts PASS, sin rerun. No es la CI del inbox.

TelemetryDelivery frozen contiene TelemetryState, epoch y generación. La propiedad
telemetry solo se consulta en Qt; telemetry_changed se emite desde el wake privado
queued existente, después de state_changed y antes de resultados de control.
poll consulta solo caches del owner: nunca llama ingest, SQL, puertos o waits.
Un único slot reemplazable de presentación conserva el último estado; no hay
lista de eventos/receipts de medidas ni señales emitidas por el productor.
Coalescing ocurre solo POST ingestión: no cambia los intentos de persistencia.

Los contadores son ABSOLUTOS del proceso, no del usuario ni un evento por error.
Así un fallo o rechazo no desaparece si last_result ya muestra un éxito posterior.
latest_inserted identifica la última inserción observada, NO una inserción nueva
por cada emisión: comparar request_id/contador; duplicate no cambia esa identidad.
No representa orden físico/captured_at global ni confirma ACK/recuperación durable.

Construcción/invalidation toman como baseline los dos request_id históricos y
ocultan sus last_result/latest_inserted en el nuevo contexto; conservan contadores.
No reproducir una medición queued de la sesión anterior como evento del nuevo
usuario. Una ingestión que termina después de ese baseline sí puede presentarse
en la nueva generación: persistencia es global, no se cancela con logout.
El controller futuro deberá releer estado autorizado al entrar; el baseline no
sustituye esa READ ni es ACL. Una lectura cache no implica actualización de DB.

Se comprueban epoch/generación otra vez después de slots reentrantes, y QObject
destruido después de cada emisión pública. Consumidores deben validar también
contexto/generación/revisión de página: otro slot de LA MISMA emisión puede cerrar
sesión antes de que Qt invoque el suyo. Conectar slots QObject, no closures que
retengan widgets desechables. Destruir bridge no cierra el owner del proceso.

En exit, poll obtiene el cache de telemetría DESPUÉS de comprobar receipt+join(0),
para incluir el drenaje que pudo terminar durante ese poll. Telemetría final se
entrega antes de shutdown_ready; después no hay nuevas notificaciones ni reinicio
del timer. Un callback tardío puede seguir incrementando rechazos del inbox cerrado:
no SQL, nuevo snapshot ni promesa de notificación GUI tras finalizar el shutdown.

25 pruebas nuevas cubren afinidad, frozen, ingestión retenida/Qt vivo,100 intentos
con un wake, duplicados, error seguido de éxito/rechazo, baseline/logout/epoch
externo, reentrada entre señales y dentro de la misma, GC de consumidor/bridge,
drain error/final join, arranque inline y factory sin puerto de telemetría.
Paths/comandos y guard de ambos jobs incluyen el módulo nuevo. Main/Views siguen
síncronos: esto prueba el adapter aislado, no latencia integral ni cámara/hardware.

Código final fbbacce:1168 oficiales fresh Corev7/MariaDB10.6.23 temporal PASS,
sin skips/fallos; cleanup/ausencia de
hydrobox-automation-repository-test-20261017185533-ad9939 confirmados.154 focales
por perfil Windows Qt windows explícito/Linux vendor/venv offline PASS, compile/
pip check/diff/staging PASS. Sin cambios producto/tests durante suite ni después.
QA ignorado .hydrobox-review-20261017/telemetry-bridge. Propio push/CI cumplidos
arriba; CI39084202831 pertenece al inbox padre, NO a esta extensión de25 casos.
Controller posterior AISLADO local63188e8,35 nuevas sin DB +una Core/189 focales
por perfil PASS: DESKTOP_CONTROL_CONTROLLER.md. No wiring Main/Views todavía.

## Evidencia

25 pruebas nuevas con puertos simulados: heartbeat Qt durante llamada retenida,
afinidad, DTO frozen/cache sin secretos, registro/wakeup acotados, coalescing,
busy hasta reconcile exacto, actor original/None DEV/Decimal/tracking, rechazo
inmediato, error ambiguo sin retry, descarte queued e iniciado tras logout,
logout→exit con un batch, espera close/join real, cierre antes de start/fallido,
destrucción/GC de consumidor y bridge sin retención en owner, reentrada desde
slots, epoch externo entre poll/delivery y API desde hilo incorrecto.
No duplicación de tests por herencia ni aceptación Edge convertida en ACK.

142 focales Windows Qt windows explícito y Linux vendor/venv offline PASS.
1087 oficiales fresh Corev7/MariaDB10.6 temporal PASS, incluyendo el código
final de este commit y los dos guardas de arranque del owner anterior.
Cleanup/ausencia exacta del contenedor
hydrobox-automation-repository-test-20261016223229-8c2e34 confirmados. Compilación,
pip check/diff/revisión de staging PASS. Tests añadidos a paths y comandos de
ambos jobs, con guard que analiza ambos. QA ignorado control-bridge/.

Push previo autorizado6b397f6/b887f88 cumplido: CI39002637323, SHA exacto
b887f88e2d8005c0dbd486f7075a40199d33fa8b, ambos jobs SUCCESS intento1, sin rerun.
920/875 UI/API (1 skip cada uno),30 owner confirmadas en ambos,15 scripts y
ambos27 media/runtime/renders/artifacts PASS. Ese run NO incluye94e299e.
Push del bridge/checkpoint cumplido con SU CI arriba. Corte posterior
c18e01e/e088c52 prepara factory Core/códigos,20 nuevas +1 heartbeat robusto,
1108 oficiales/cleanup y173 finales por perfil Windows/Linux PASS.
Publicado con c5edb3d; propia CI39006924900 SUCCESS ambos intento1. Auditoría
2c50a7e publicada con11bc3da, CI39011160167 SUCCESS ambos intento1,969/924 UI/API,
ocho contrato ambas y resto del pipeline verde. DEC-083 aceptada; c61c982
implementa inbox/ingestión afín aislados,25 nuevas sin DB +dos Core,1143 oficiales/
cleanup y129 finales por perfil Windows/Linux PASS. Publicado con b5a282b;
propia CI39084202831 SUCCESS ambos intento1, SHA b5a282b exacto,994/949 UI/API
(1 skip por job),25 inbox/8 contrato/15 preparación/14 Summary/25 bridge/30 owner
confirmadas ambas;15 scripts/ambos27 media/runtime/renders/artifacts PASS, sin rerun.
DESKTOP_CONTROL_TELEMETRY_POLICY.md. La extensión descrita arriba implementa cache/
notificaciones de telemetría queued aisladas;25 nuevas,154 focales por perfil
Windows/Linux PASS. Evidencia oficial/commits en CURRENT_STATE. Controller/
reconciliación/cierre aislados ya implementados después; pendiente wiring
CONJUNTO, no wiring parcial ni más de un owner/engine. No inicia/cierra otra issue ni requiere
acción del usuario en Jetson/servidor. Fases32–34 siguen pendientes.
