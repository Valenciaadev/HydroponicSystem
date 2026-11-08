# Decodificador de vista local — diseño y evidencia

2026-11-08, #27. Unidad interna Desktop, sin transporte/autorización nuevos.
Baseline557a557 con CI42521841419 SUCCESS. Implementado/verificado localmente;
publicación/CI propia en CURRENT_STATE. Nano no disponible; unidad independiente.

## Decisión de implementación

Reutilizar PyAV16.1.0 del extra camera-receiver existente, no otro motor ni paquete
de captura. Crear un decoder por consumidor en el worker de media, nunca Qt.
Recibe AU H.264 Annex-B de la captura Edge candidata MJPEG720p30→H264; publica
RGBFrame en el mailbox LatestFrame existente. Stop cierra ese mailbox bajo lock,
de modo que una operación nativa tardía no pueda publicarlo después. No importar
Edge desde Desktop ni abrir dispositivos/red,
crear listeners, almacenar vídeo o conceder sesiones. No se compone aún en UI.

Inicialmente y tras pérdida/error se espera IDR con SPS/PPS en el mismo AU,
como emite el h264parse config-interval=-1 preparado. Duplicados/viejos no avanzan
decodificación. Un nuevo origen/sesión necesita nuevo decoder, no rejuvenecer
paquetes anteriores. AU máximo2MiB, NALs acotadas y máximo un AUD; dimensiones
máximas1280x720, un hilo codec, max_pixels921600 consumido por FFmpeg. Sin parser
de red de tamaño ilimitado ni acumulación de fragmentos en este helper.

La captura asigna sequence después de leer appsink; un drop interno puede dejar
secuencias consecutivas. Por eso también se invalida la cadena ante separación
captured_at>50ms o retroceso, específico del candidato30fps, y se espera otro
IDR. No inferir continuidad de secuencias sin revisar las fechas. No promete que
se decodifiquen frames sueltos arbitrarios. La composición futura debe hacer
consumo continuo y desacoplar la consulta de demanda: el poll1s/2s actual del
CameraRuntime no es una cadencia de30fps, y este helper NO lo activa/corrige solo.

Frescura2s al admitir y entregar, también con elapsed monotónico para no revivir
un frame si retrocede UTC. Un cierre marca stop sin esperar; operación nativa
iniciada debe drenarse en el worker, sin devolución tardía ni flush de frames
al cerrar. No garantiza interrupción inmediata de código nativo ni RSS fijo.
Datos inválidos descartan contexto y esperan keyframe; runtime ausente se informa
como unavailable, import opcional y sin cambiar locks/requirements.

## Lo que todavía falta

Autenticación/revocación del canal local y transporte entre procesos, composición
de captura única/preview/publisher/CLI, WHIP y pruebas E2E reales. Este helper no
autoriza leer vídeo por poseer una contraseña ni expande los scopes del IPC1/2.
No nueva API, contrato serial/MQTT/Sync, schema, worker, listener ni permisos.
Cerrar Desktop no cierra captura Edge ni viewers de Web/Mobile (DEC-090).

## Verificación prevista

Casos de metadata/frescura/stop/generaciones implícitas, pérdida/IDR/corrupción,
formato/tamaño/dimensiones/codec ausente y no I/O por import. Encoder/decoder
PyAV reales con imágenes sintéticas en Windows/Linux. Contraste sintético con
el encoder GStreamer1.20 existente, sin V4L2 ni cámara. Suites/CI según archivos
afectados, sin declarar hardware Jetson ni rendimiento30fps por simulación.

Fuentes primarias y versión inspeccionada:
- https://github.com/PyAV-Org/PyAV/blob/v16.1.0/av/codec/context.pyx
- https://github.com/FFmpeg/FFmpeg/blob/n8.0/libavcodec/options_table.h

Wheel Windows local16.1.0 informa libavcodec62.11.100. Prueba preliminar de open
con max_pixels/threads consume ambas opciones (options queda vacío). Esto no
acredita memoria/CPU de la Jetson ni compatibilidad de un bitstream arbitrario.

## Verificación final local

20 pruebas nuevas y75 regresiones:95/95 Windows2.069s y Linux2.387s, sin omisiones.
Incluyen receiver WHEP H264/VP8, controlador y37 packaging. Misma fuente congelada
en .artifacts/camera-local-decoder-final-20261108.tar; no source cambios tras suite.
Logs camera-local-decoder-{windows,linux}-final-20261108.log en workspace.

Encoder/decoder PyAV16.1.0/libavcodec62.11.100 reales en ambas plataformas:
720p RGB, pérdida/IDR, corrupción y rechazo1080p por el límite antes de reformat.
Fixture GStreamer1.20.3 real de35AU/19392B JSON, solo videotestsrc-black/JPEG y
pipeline candidato. Prueba descarta un AU ANTES de numerarlo y recupera en el
siguiente IDR por timestamps, aunque las secuencias recibidas sean contiguas.
Hash del pipeline obliga a revisar/regenerar ante cambio del productor. Fixture
es de tests, no un nuevo contrato IPC ni vídeo real almacenado en Git.

Generación aislada sin red/dispositivos con imagen local
hydrobox-camera-gst120-20261105:local y script generate_camera_decoder_fixture.py.
Para regenerar en entorno de tests preparado, elegir ruta de salida NUEVA:

```sh
python3 scripts/generate_camera_decoder_fixture.py --output /tmp/camera-local-test.json
```

No sobreescribe archivos existentes. Revisar antes de sustituir fixture versionada.
La suite usa ese golden incluso sin GStreamer instalado en el consumidor.
Workflow Linux package existente ejecutará los20 casos en amd64/arm64 dentro
del extra de media ya fijado, con triggers de tests/fixture/generador incluidos.
No otro workflow ni dependencias/runtime base añadidos.

Un test inicial asumió que importar services no cargaba QtCore: el paquete ya
lo importa desde su __init__ antes de esta unidad. Prueba corregida para contrastar
baseline y asegurar que decoder no añade Qt ni importa av/abre hilos al importar.
No se refactorizó services/__init__ lateralmente ni se ocultó un fallo del codec.
