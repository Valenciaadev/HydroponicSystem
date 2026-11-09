# Cuadros locales: formato acotado y vencimiento original

2026-11-08, #27/DEC-102. Preparación software; no sockets de media, captura o UI
activados. Auth/decoder ya preparados por separado; evidencia en CURRENT_STATE.

El socket MEDIA será local Unix, entre cámara y Desktop en la MISMA Jetson y
namespace de tiempo Linux, con propietarios/peer UID verificados. No es formato
para Internet ni reloj compartido entre servidor Debian/Jetson. Cada extremo
deberá leer/verificar el boot_id local; desconocido/distinto falla cerrado.

Para impedir recepción+TTL (que sumaría retardo a1s), el header lleva deadline
monotónico ABSOLUTO del lease conservador del cliente cámara, redondeado hacia
abajo a milisegundos. Python3.10 documenta time.monotonic como system-wide;
SystemClock existente usa ese reloj. Referencia primaria:
https://docs.python.org/3.10/library/time.html#time.monotonic
Es inferencia de diseño para procesos locales; no sustituye validación E2E ni
autoriza extrapolar tiempos entre contenedores con namespaces distintos.

Prefix:4 bytes big-endian del tamaño del header JSON,1–512. Header exacto:
v entero1, codec h264-annexb, sequence0..2^63-1, captured_at UTC con6 decimales,
bytes1..2MiB, deadline_ms entero no negativo, boot_id UUID canónico local,
site_key y device_key explícitos. Sin password, ticket ni lease secreto en cuadros.
Payload: exactamente bytes octetos. No JSON/base64 del vídeo ni vídeo por Core.

Lector valida tamaño ANTES de reservar/leer header o payload; JSON cerrado con
claves únicas, sin NaN/Infinity. Scope/boot exactos y 0<deadline_ms-now_ms<=1000.
Tras leer payload vuelve a comprobar deadline: bytes tardíos se descartan, no
se renueva plazo. Decoder valida Annex-B/IDR/dimensiones/cadena existentes; este
codec de framing NO certifica H264 ni autoriza iniciar captura.

Sender/receiver deberán comprobar permiso antes de cada oferta/entrega y tras
decode nativo. El reloj de borrado de imagen corre fuera del decode bloqueante:
si ya no llegan cuadros o el nativo tarda, UI/mailbox no conservarán imagen LIVE
después del deadline. EOF/stop/logout invalidan su propia generación de inmediato.
El receiver no calcula deadline desde llegada ni acepta un header como prueba
independiente de autenticación. Primero se validarán ticket y peer del canal.

Una AU pendiente por viewer, máximo4 viewers. Captura única ofrece sin esperar
I/O; auth renueva500ms fuera del bucle capture y slow viewer pierde cuadros o se
desconecta, nunca crea cola ilimitada. Renovación sin frames no alarga imagen vieja.
Falta adapter MEDIA/receiver/cliente3/controlador/composición y pruebas E2E1s,
backpressure, reinicio, cámara física y concurrencia Web/Mobile. No declararlos
terminados por validar solamente este formato puro.

Framing puro implementado: local_media_protocol.py,8 casos nuevos. Con31
regresiones de auth/cliente,39 PASS en Windows1.267s y Linux0.481s (contenedor sin
red/devices). Prefix/bounds antes de lectura, exactitud de payload, vencimiento
tras I/O, boot/scope incorrectos, claves duplicadas/tipos/fechas/códigos ajenos y
ausencia de secrets. No nuevo consumo nativo/transporte/dep ni suite HIL.
