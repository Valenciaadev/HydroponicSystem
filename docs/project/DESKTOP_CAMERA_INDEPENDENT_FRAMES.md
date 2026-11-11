# Cuadros independientes en la cámara local

## Estado vigente: segunda corrección instalada y aceptada en login normal

Desktop y cámara5a74bf38c7c083c23700af4897ed1dcd0085482b instalados tras CI propia
Package42896651353/Ecosystem42896651487 SUCCESS. Diez hashes Desktop,113fuentes
cámara, SDK sintético y preservación Core/config/SDK aprobados; cámaraPID15402,
Core5736 sin reinicio. Backup `/root/hydrobox-camera-quality-20261110-5a74bf3`
conserva rollback4ff/368. El propietario confirmó «Ya funciona» después de abrir
desde el menú normal y comprobar continuidad y calidad durante un minuto. Esa
aceptación no incluye recuperación con el nuevo perfil, pérdida de API, reinicio
completo, varios espectadores ni rendimiento sostenido. La pausa solicitada
después de esa prueba fue levantada explícitamente el 10 de noviembre.

Una regresión adicional observa ahora el QLabel de Home durante el decode
nativo retenido, con Main, Unix MEDIA2, H264 y PyAV reales en un contenedor sin
red ni cámara física. Tras perder AUs independientes debe conservar el RGB
anterior solo hasta su caducidad original, borrarlo aunque se renueve el permiso,
descartar el decode que termine vencido y recuperar vídeo con cuadros nuevos.
El control negativo restaura en memoria el reset invalidante anterior y falla
justamente al encontrar el QLabel sin pixmap. No es evidencia de otro despliegue.

Las secciones siguientes conservan la secuencia histórica de diagnóstico y
correcciones. Sus estados «pendiente» se refieren a esos cortes anteriores.

## Resultado visual posterior y segunda corrección preparada

El propietario NO aceptó el primer perfil: aunque duraba más la imagen, seguía
viendo un parpadeo cada5–6segundos y calidad muy baja. Los contadores posteriores
a feed no observaban el borrado temporal dentro de decode; cero live→wait al
terminar feed no equivalía a continuidad en Qt. Conservar esa limitación de la
medición y la evaluación negativa, sin declarar solucionada la cámara.

La corrección local siguiente mantiene1280x720/30fps y AUs independientes, con
bitrate objetivo8000kbit/s para evitar la pérdida de calidad del objetivo1500.
En Desktop, al recibir SPS/PPS+IDR completo tras una discontinuidad, reinicia las
referencias conservando únicamente el RGB anterior con SUdeadline intacto, hasta
validar y publicar el nuevo. No extiende la vida de una imagen mediante metadata.
El vencimiento, stop, error de decode, corrupción o un AU dependiente retiran la
imagen con el comportamiento previo. Esto evita el intervalo vacío observable
entre invalidate y put; la misma regla sirve al login normal y recuperación.

Dos casos nuevos verifican la imagen ydeadline antiguos durante decode, su
caducidad original antes de obtener otroRGB y borrado de IDRcorrupto. Resultado:
35Windows y38Linux incluyendo3Main/Unix/PyAV/Qt PASS;13GstMJPEG/NV12 PASS. Fixture
regenerado con el nuevo grafo. CI propia/despliegue y calidad VISUAL pendientes.
El nuevo objetivo de bitrate requiere medir recursos y calidad en Jetson; las
mediciones1500 anteriores no acreditan ese perfil.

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

El plan previo exigía, después de CI verde, una release root-owned SOLO del proceso cámara, conservando
Desktop4ff, Core905, SDK, configuración y credenciales. Comparar las113fuentes
contra8cefa42: solo debe cambiar gstreamer_capture.py. Guardar source.conf y estado
previos en un backup exclusivo; rollback restaura esa fuente y reinicia solo
cámara. No modificar el enlace current de Core ni abrir otra captura.

El propietario mantiene abierta la aplicación de diagnóstico. Tomar una copia
de sus contadores justo antes de reiniciar cámara y otra tras al menos30seg de
vídeo recuperado; comparar diferencias, sin inferir vídeo humano por active.
Pedir confirmación visual. #27 permanece abierta; medios remotos y Nano/HIL no
quedan aceptados por este ajuste.

## Resultado aplicado

Fuente368923e651ea4bc0eade01844321aacbc2281df1, CI Package42892255938 SUCCESS
amd64/arm64 y Ecosystem42892255858 SUCCESS; evidencia descargada confirma los9
pasos y el SHA. Actualizada únicamente la fuente de cámara, tras comparar113
archivos con8cefa42: gstreamer_capture.py es el único archivo distinto.
CámaraPID14766/start52571482262/NRestarts0/active; CorePID5736/start4264704825 y
current905 permanecen iguales. Hashes de configuración, Desktop4ff y1420archivos
del SDK preservados. Backup exclusivo
`/root/hydrobox-camera-independent-20261110-368923e` con source.conf anterior,
pre-counters.json, result.json, service.log y post-measurement.json. No repetir
el helper, ya completado con resultado passed.

| Medición en la misma aplicación de diagnóstico | Anterior,30.025s | Nueva,30.028s |
| --- | ---: | ---: |
| AUs recibidas | 768 | 754 |
| Saltos de secuencia | 33 | 38 |
| AUs en espera de IDR tras procesarlas | 497 | 0 |
| Transiciones live→wait tras procesar | 13 | 0 |
| Permisos vencidos al llegar | 0 | 0 |
| Decode superior a33ms | 0 | 0 |
| CPU de cámara, porcentaje de un núcleo | 49.86% | 49.95% |
| RSS de cámara, fotografía enKiB | 109660 | 61524 |

En esta muestra desaparece la espera de referencias aunque siguen los descartes.
La CPU observada es comparable. Las mediciones RSS pertenecen a procesos con
distinta antigüedad: no demuestran una reducción causal de memoria. Los contadores
de entrada/salida rodean decode; una AU puede cruzar el borde de la muestra.
No equivalen a cuadros efectivamente pintados ni acreditan30fps sostenidos.

Falta confirmación visual del propietario durante al menos un minuto en login
normal, y después en recuperación. Tras el reinicio, el observador volvió a
contabilizar AUs decodificadas. La continuidad visual y ausencia de parpadeo
requieren la respuesta del dueño.
