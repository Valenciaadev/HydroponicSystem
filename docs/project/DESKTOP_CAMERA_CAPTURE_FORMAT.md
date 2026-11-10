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
