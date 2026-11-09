# Receptor local de cámara Desktop — preparación

Estado: implementado y probado aisladamente el 2026-11-08; sin activación en
configuración, diálogo de recuperación, Main ni procesos productivos. #27 abierta.

## Una misma sesión, un permiso limitado

`LocalCameraControlClient` selecciona explícitamente IPC3 y hereda lectura y
control2. Emite el ticket de un uso por el canal humano ya autenticado; mantiene
el token maestro dentro del cliente. No repite contraseña, crea otra identidad,
reemplaza el login API ni degrada silenciosamente a IPC2. El estado busy permite
reintentar después sin cerrar la sesión. Defaults actuales siguen IPC2.

`LocalCameraReceiver` consume ese ticket en un worker propio. Reutiliza la
validación de filesystem, inode y UID de `UnixReadConnection` antes de enviar
datos. Verifica boot/scope del framing canónico y acota cabecera/payload antes de
reservar o leer. Las lecturas tienen un plazo total, y el payload además queda
limitado por el deadline original del permiso. No convierte un TTL recibido en
otro plazo nuevo. Solo es válido en el mismo host/boot/namespace monotónico.

## Imagen que vence sin esperar al decoder

El vencimiento original acompaña cada AU hasta `LocalH264Decoder`. Se comprueba
antes y después de trabajo nativo y al almacenar RGB. `LatestFrame` conserva el
deadline aun después de entregar el RGB a Qt: `take/state` retiran la imagen al
caducar aunque no lleguen otros cuadros o el worker esté retenido. Una renovación
de permiso sin RGB nuevo no prolonga la copia ya mostrada. WHEP sin deadline
conserva su comportamiento anterior.

Stop invalida la imagen inmediatamente y despierta la lectura del socket, sin
join ni destrucción de codec en Qt. El worker cierra sus recursos; su propietario
deberá esperar la finalización fuera de Qt antes de retirar el objeto. La vista
debe borrar sus propias copias al ver cualquier estado no válido. El receptor no
toca el login, la captura, espectadores remotos, actuadores ni calendarios.

## Empaquetado y comprobaciones

El .deb copia el codec puro canónico, como el calculador de calendarios; no incluye
Edge. En desarrollo se carga solo ese archivo fijo, evitando importar el adapter
HTTP por `camera.__init__`. Sin dependencias nuevas; PyAV sigue siendo opcional y
se importa al comenzar la reproducción, nunca abre un dispositivo.

Pruebas ejecutadas:

- Windows: 151 focales, más 51 de receptor/paquete tras corregir el import.
- Linux: 152 focales, incluido borrado de ambas etiquetas Qt y retención del
  decoder en un worker mientras vence la imagen.
- Tres E2E Linux con Core y proceso de cámara bajo UID distinto: ticket de la
  sesión original → socket → H264 sintético → PyAV → RGB1280×720; vencimiento sin
  nuevos cuadros; peer incorrecto no consume el ticket; stop conserva el login.
- Edge completo: 1095 casos enumerados en cada plataforma, con skips previstos;
  los tres opcionales nativos se ejecutaron separadamente en Linux.
- .deb AMD64 temporal construido/extraído, codec idéntico e import sin Edge.
  No se instaló. 39 pruebas de empaquetado en Python mínimo sin dependencias.

Evidencias, tiempos, fallos intermedios corregidos y CI exacta están en
`CURRENT_STATE.md`. El workflow de paquete ejecuta los casos opcionales también
en ARM64; ese resultado remoto no debe suponerse antes de verificarlo.

## Trabajo restante

Integrar vista y reconexión con ticket fresco automático en la misma sesión;
coordinar cierre/worker y copias Qt; seleccionar IPC3 solo con configuración
explícita; componer autoridad/transporte en los procesos Core/cámara existentes.
Después se validará DEC-102 de extremo a extremo visual y sobre Jetson. Estas
pruebas no acreditan latencia física, rendimiento30fps ni continuidad Web/Mobile
real; no abren cámara, red, hardware o base productiva.
