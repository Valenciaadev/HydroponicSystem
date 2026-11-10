# Cuadros independientes en la cámara local

## Problema observado el 10 de noviembre de 2026

El propietario confirmó vídeo al reabrir Desktop con login normal, pero reportó
que la imagen alternaba con «Esperando imagen autorizada» aproximadamente cada
segundo. También ocurría con la recuperación local.

Un observador temporal, activado por el propietario en la misma aplicación,
recogió exclusivamente contadores. En una ventana de56.042seg recibió1511 AUs:
70saltos de secuencia,70saltos de captura superiores a50ms,839AUs descartadas
mientras esperaba un cuadro clave y34transiciones de imagen a espera. Ningún AU
llegó con el permiso vencido. La decodificación consumió5144.660ms acumulados,
unos3.405ms/AU en ese tramo. Core y cámara no se reiniciaron; el kernel no
registró eventos USB/video durante la hora consultada. Esto identifica el
mecanismo de la pausa en software, sin certificar el estado eléctrico del cable.

La captura y cada visor conservan un solo AU, con descarte para limitar latencia.
El H264 anterior dependía de cuadros precedentes y emitía un IDR cada30cuadros.
Tras un descarte, el decodificador correctamente retiraba la cadena incompleta
y esperaba SPS/PPS+IDR; a30fps esa espera podía durar casi un segundo.

## Cambio acotado

El grafo existente pasa de `key-int-max=30` a `key-int-max=1` y conserva
`h264parse config-interval=-1`: cada AU incluye SPS/PPS+IDR y puede decodificarse
sin los cuadros descartados. Se mantienen H264 Annex-B baseline,1280x720,30fps,
bitrate objetivo1500kbit/s, NV12/MJPEG explícitos, una captura y colas de un AU.

No se cambian el transporte, framing, permisos, autenticación, presupuesto de
verificación, vencimiento máximo de imagen, dependencias ni límites del decoder.
No se amplían colas ni se ignoran discontinuidades o cuadros corruptos. El mismo
decoder debe recuperarse con el AU independiente siguiente.

Los cuadros independientes sacrifican eficiencia de compresión. El bitrate sigue
siendo un objetivo del codificador; esta prueba no acredita calidad visual ni
capacidad de cuatro cámaras. En Jetson se debe comprobar continuidad, CPU/RSS y
antigüedad de entrada con la misma sesión, además de la aceptación visual.

## Verificación y despliegue

- Repro nativa con el perfil anterior: el nuevo ensayo falló38subcasos al
  descartar AUs antes o después de asignar secuencia.
- Fixture nuevo generado con videotestsrc/GStreamer1.20, sin cámara ni grabación
  del usuario:35AUs,150720bytes, hash del grafo vinculado al código.
- Decoder/caducidad:33pruebas PASS en Windows y Linux; los ensayos de corrupción,
  referencias interframe antiguas y permisos vencidos permanecen activos.
- Captura sintética GStreamer1.20:13pruebas PASS, con SPS/PPS/IDR en MJPEG yNV12,
  cierre nativo y colas acotadas.
- Main/Unix/H264/PyAV/Qt:3E2E Linux PASS, con revocación, reconexión y logout.

CI propia y validación física aún pendientes al preparar este documento. Después
de CI verde, instalar una release root-owned SOLO del proceso cámara, conservando
Desktop4ff, Core905, SDK, configuración y credenciales. Comparar las113fuentes
contra8cefa42: solo debe cambiar gstreamer_capture.py. Guardar source.conf y estado
previos en un backup exclusivo; rollback restaura esa fuente y reinicia solo
cámara. No modificar el enlace current de Core ni abrir otra captura.

El propietario mantiene abierta la aplicación de diagnóstico. Tomar una copia
de sus contadores justo antes de reiniciar cámara y otra tras al menos30seg de
vídeo recuperado; comparar diferencias, sin inferir vídeo humano por active.
Pedir confirmación visual. #27 permanece abierta; medios remotos y Nano/HIL no
quedan aceptados por este ajuste.
