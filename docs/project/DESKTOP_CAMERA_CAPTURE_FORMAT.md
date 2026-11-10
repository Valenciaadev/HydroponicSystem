# Formato explícito de captura local — #27

2026-11-10. Corrección del capturador existente; no modifica MEDIA, autenticación,
sesiones, decodificador, SQLite ni permisos físicos.

## Evidencia real de Jetson

La MX Brio705 anuncia NV12 y MJPEG a1280×720/30. Con el servicio UID992, el mismo
sandbox y DeviceAllow para su by-id, GStreamer1.20 negoció sizeimage1638400 en
MJPEG pero recibió buffers MMAP1092266. Falló el pool antes de entregar imágenes,
incluso eliminando el decodificador JPEG del diagnóstico. V4L2 nativo capturó tres
cuadros equivalentes a /dev/null con esos mismos permisos. USB negociado5000M.

Un diagnóstico del mismo backend con entrada NV12 produjo H26423870bytes, sin
guardar imágenes ni acceder a GPU. Fue un cuadro; no acredita calidad,30fps
sostenido ni aceptación de vídeo en el visor real. No se atribuye el fallo a los
warnings NVIDIA de registro de plugins ni se amplían dispositivos permitidos.

## Configuración

`HYDROBOX_CAMERA_CAPTURE_FORMAT` admite únicamente `mjpeg` y `nv12` (normalizados
al cargar el entorno). Ausente conserva `mjpeg`. Un valor vacío, `auto`, otro
formato o una cadena GStreamer arbitraria se rechaza antes de abrir captura.
No hay descubrimiento o fallback automático tras un fallo. Construcción y
check-config/self-test siguen sin abrir recursos.

Ambas selecciones usan el mismo adaptador y dos grafos fijos720p30:

- MJPEG: V4L2 → image/jpeg → jpegdec → videoconvert → I420.
- NV12: V4L2 → video/x-raw NV12 → videoconvert → I420.

Después comparten x264 de baja latencia, H264parse, AnnexB/AU y appsink acotado.
El path del dispositivo sigue asignándose como propiedad, nunca interpolado en
el grafo. Se conservan los límites de cuadro, timestamp, backpressure y cleanup.
El template local indica NV12 para este inventario; el template genérico conserva
MJPEG y exige verificar los formatos del dispositivo antes de seleccionar otro.

## Verificación

37 focales Linux PASS17.774s: configuración cerrada, captura y cancelación,
GStreamer1.20 real con fuente sintética para ambos grafos, permisos y composición
hasta Main/Qt/PyAV. El nuevo recorrido NV12 prueba carga nativa sin bloquear
sensores, imagen1280×720 que cambia, una sola captura, ausencia de publicador
remoto y cierre del visor sin detener Core. Ningún dispositivo físico se abre
en esas pruebas. Regresión completa y CI propia se registran en CURRENT_STATE.

## Actualización autorizada de Jetson

Se conserva el Core activo y su symlink9059798. La corrección se instala como
release root-owned nuevo y verificado por SHA/manifiesto. Un drop-in SOLO de
hydrobox-camera.service selecciona ese directorio/PYTHONPATH; no se editan fuentes
del release existente ni se reinicia Core para cambiar código de cámara.

Con copia root0600 de camera.env y del estado previo del drop-in, se añade solo
CAPTURE_FORMAT=nv12. Un check-config bajo el UID992 precede al arranque normal.
La unidad, usuario, DeviceAllow, endpoints, configuración Desktop, SDK y contraseña
se conservan. Comprobar ausencia de overrides diagnósticos antes de arrancar.
El dueño verifica vídeo desde recuperación con su contraseña privada; observar
estado/consumo y cierre del visor sin retener imágenes. El permiso físico ya fue
otorgado: no volver a pedirlo para esta corrección dentro del mismo alcance.

Rollback: parar solo cámara, restaurar camera.env y el drop-in desde la copia de
esta intervención y recargar systemd. Mantenerla detenida si se vuelve a MJPEG
que falla; preservar Edge, SQLite, credencial y toda evidencia. No enable hasta
comprobar la aceptación de arranque según el plan existente. #27 sigue abierta.

## Resultado de publicación e instalación — 2026-11-10

Publicado `7fdfdfa843b62275e707627be9fc341eb381ff5b` en feature/db-v2.
Package42793586642 pasó ambas arquitecturas, incluido NV12 hasta Main en ARM64.
Ecosystem42793586544 pasó sus nueve bloques en intento2. El intento1 agotó el
límite en sharp_pixmap/Qt; se conserva la evidencia fallida y su causa sigue
sin establecer. El rerun no acredita una corrección de ese incidente.

Instalación autorizada completada con111 hashes verificados y copia privada de
camera.env en /root/hydrobox-camera-nv12-20261110. Release inmutable nuevo y
source.conf exclusivos de cámara, formato nv12. Core conserva fuente9059798,
PID5736 y cero reinicios; configuración Desktop/API, launcher, SDK y contraseña
no cambiados. Cámara activaPID7837, socket992:994/660 bajo directorio750,
DeviceAllow original. No nuevos permisos ni dispositivos, sin activar órdenes.

La prueba visual del dueño sigue pendiente. El servicio continúa sin enable
hasta comprobar aceptación según el plan; idle no acredita vídeo ni30fps reales.
No ejecutar de nuevo el instalador: el stage de respaldo ya existe. Los detalles
operativos y la próxima acción se conservan en CURRENT_STATE.md.

## Aceptación física de cámara local — 2026-11-10

El propietario confirmó tres recorridos en la Jetson: vídeo que se actualiza,
cierre completo de Desktop y nueva entrada con vídeo, y recuperación automática
del vídeo en la MISMA sesión tras reiniciar únicamente hydrobox-camera.service.
En este último caso no cerró la ventana ni introdujo otra contraseña. Un primer
reinicio con la app cerrada solo probó arranque; no se contó como reconexión.

Fuente de cámara7fdfdfa843b62275e707627be9fc341eb381ff5b, NV12 explícito720p30
en el mismo adaptador GStreamer, sandbox y dispositivo autorizado. PID final8148,
NRestarts0; enabled y active. Core conserva fuente9059798/PID5736/NRestarts0 y
startmonotonic4264704825: no se reinició para esta corrección. Desktop2dcf4c3,
SDK, API, contraseña y SQLite conservados. No Nano/MQTT/actuadores/relay activados.

Al cerrar el visor se comprobó /dev/video0 libre en seis muestras durante26s,
con ambos servicios activos. Durante vídeo, dos muestras separadas10s dieron
44,380,160–44,482,560bytes de memoria del servicio y deltaCPU5.833s (~58% de
un núcleo). Muestra breve, no benchmark/SLA ni medición de30fps sostenidos.
No se guardaron imágenes. Habilitado inicio automático tras aceptación; aún
no se ha probado un reinicio completo del SO con este servicio habilitado.

CI propia7fdfdfa: Package42793586642 SUCCESS ambas arquitecturas; Ecosystem
42793586544 SUCCESS9pasos en intento2. El intento1 agotó1200s en escalado Qt:
causa NO establecida ni corregida por el rerun. Evidencias separadas conservadas.
Diagnóstico local discovery sin DB:2318tests PASS393.557s/11skips, sesión73543exit0.

A15 tiene aceptación física parcial; faltan cortes/reinicio offline reales y
aceptación integrada del alcance. A13/A14/A17/A18 siguen pendientes de integración
física/HIL. A16 tiene provisión e ingreso gráfico aceptados, no toda la matriz.
La interfaz habitual offline se integra al final de ese bloque; A19–A21 después.
Web/Mobile todavía no reciben vídeo de este perfil local. #27 permanece abierta.
