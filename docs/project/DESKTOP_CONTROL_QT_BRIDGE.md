# Puente Qt de control — unidad aislada

2026-10-16. Fase31/PERF-01/#27 OPEN; DEC-082 Accepted.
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

Este bridge entrega resultados/estados de control queued, NO ingiere ni descarta
telemetría del gateway. Owner localc61c982 ya tiene suscripción/ingestión afín;
eventos de medidas/errores queued,
selección de factory desde controller y wiring conjunto de todas las rutas
siguen para integración. Factory Core/códigos seguros c18e01e ya están
probados sin activarse; no reutilizar el gateway iniciado por Main en este owner.
No doble engine, cambio de SQL/contratos/transporte, hardware ni mejora UX real.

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
ocho contrato ambas y resto del pipeline verde. DEC-083 aceptada; localc61c982
implementa inbox/ingestión afín aislados,25 nuevas sin DB +dos Core,1143 oficiales/
cleanup y129 finales por perfil Windows/Linux PASS. Propio push/CI pendientes.
DESKTOP_CONTROL_TELEMETRY_POLICY.md. Después cache/notificaciones de telemetría
queued en Qt con generación/reentrada/destrucción y coalescing solo POST ingestión,
controller/reconciliación/cierre antes de quit; no wiring
parcial ni más de un owner/engine. No inicia/cierra otra issue ni requiere
acción del usuario en Jetson/servidor. Fases32–34 siguen pendientes.
