# Adaptador opcional de captura GStreamer

Estado: preparado y probado con vídeo sintético; sin composición ni captura real.
Fecha: 2026-11-05. Continúa A15/#27; no constituye aceptación física.

## Alcance

`edge/src/hydrobox_edge/camera/gstreamer_capture.py` implementa el port CaptureDevice
existente. Importarlo o construirlo no carga GI ni abre dispositivos. Requiere un
camino POSIX absoluto explícito; no elige automáticamente `/dev/video0`. Ese camino
se asigna como propiedad del source, nunca se interpola en la cadena GStreamer.
No añade API, proceso, socket, tabla, configuración de activación ni capturas Desktop.

Perfil candidato basado en el inventario MX Brio705 recibido: MJPEG1280x720/30fps,
decodificación JPEG, I420, x264 software de baja latencia, H.264 constrained-baseline,
Annex B/AU y SPS/PPS en IDR. No presupone NVENC ni H.264 nativo de esa cámara.
El perfil es fijo en este adaptador inicial; no hay fallback silencioso. Todavía
no está seleccionado desde CLI/config ni se ha medido su coste en la Jetson.

## Recursos y fallos

Un lock serializa apertura/lectura/cierre. Las llamadas GI se ejecutan fuera del
loop asyncio; cancelar, incluso repetidamente, espera la operación ya iniciada
antes de liberar el owner. Una apertura parcial se limpia; un cierre fallido
conserva el recurso y bloquea nuevas lecturas hasta poder limpiarlo. Los errores
externos se convierten en códigos fijos, sin texto del driver/rutas en el error.

El appsink conserva como máximo un buffer y descarta atrasados; no espera EOS al
cerrar. Cada AU admitida tiene entre1 byte y2MiB. Su edad se calcula traduciendo
PTS mediante el segmento a running-time y comparándolo con clock/base-time;
rechaza edad desconocida, futura o superior a2s. Esto evita confundir el offset
PTS de x264 con la hora de captura. No guarda vídeo en SQLite ni en archivos.

## Verificación reproducible

En Ubuntu22.04 con Python del sistema3.10/GStreamer1.20 y paquetes python3-gi,
python3-gst-1.0, gir1.2-gstreamer-1.0, gstreamer1.0-tools y plugins base/good/bad/ugly:

```bash
bash scripts/verify-camera-gstreamer.sh
```

El script solo ejecuta tests. El fixture sustituye v4l2src por videotestsrc/jpegenc
y mantiene reales encoder/parser/caps/bus/clock/appsink/NULL. No pasa dispositivos
ni abre V4L2. Diez pruebas de ciclo de vida/fallos y una nativa:11 PASS1.465s en
contenedor Ubuntu22.04 sin red, readonly y tmpfs. Logs locales ignorados:
`.artifacts/camera-gst120-native-final-20261105.log` (desde raíz del workspace).
El mismo script queda en el workflow Ecosystem existente; no otro workflow/servicio.
La suite habitual omite explícitamente el caso nativo cuando no se solicita.

## Pendiente

No hay todavía autenticación/transporte/decoder de preview local, integración
WHIP ni composición de esta captura en CameraRuntime/CLI. El transporte/decoder
debe gestionar pérdidas y esperar IDR para resincronizar: cola acotada no promete
que cada AU se entregue o pueda decodificarse aisladamente. Tampoco hay prueba
arm64/USB/CPU/temperatura/latencia/rendimiento, permisos de dispositivo, selección
estable de cámara ni HIL. No instalar/habilitar/capturar en Jetson por esta evidencia.
El cierre de Desktop sigue separado de Edge y no debe detener el cultivo ni la
cámara de otros clientes. No cambiar los límites de auth/TTL existentes.

Fuentes oficiales para las API utilizadas:
- https://gstreamer.freedesktop.org/documentation/app/appsink.html
- https://gstreamer.freedesktop.org/documentation/x264/index.html
- https://gstreamer.freedesktop.org/documentation/videoparsersbad/h264parse.html
- https://gstreamer.freedesktop.org/documentation/additional/design/synchronisation.html
