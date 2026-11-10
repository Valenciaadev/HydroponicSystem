# Perfil de arranque local de cámara — #27

2026-11-09. Candidato implementado/probado localmente, sin activación física.

La composición y captura GStreamer ya existen, pero el CLI de cámara solo admite
check/self-test. Para preparar la visualización local sin resolver todavía el
relay, se añadió un perfil explícito `local` y `--run-local-preview` al mismo
proceso cámara. No otro servidor, captura desde Qt, API, DB o transporte de vídeo.

El perfil requiere cámara habilitada, scope sitio/dispositivo canónico, endpoints
MEDIA/auth y roles separados, más un path explícito estable `/dev/v4l/by-id/...`.
No descubre dispositivos ni interpola ese path en una cadena GStreamer. Mantiene
el pipeline MJPEG720p30 recibido del inventario y el capturador existente.

La selección local rechaza configuración API/credenciales remotas y no cambia
el requisito `production → whip`. El modo de preparación sigue explícito y
no se presenta como despliegue físico aceptado. Check/self-test no abren recursos.
El arranque exige Linux, UID de cámara no root distinto de Core y lectores.

Si falla la apertura de MEDIA local, este perfil termina con error estático y
limpia recursos; no queda activo sin su único visor posible. Los otros perfiles
conservan la degradación local que permite continuar publicación remota.

La demanda remota está deshabilitada de forma explícita (cero sesiones, sin grant)
y su publicador rechaza open/publish; no es un grant ficticio ni un fallback de
red. CameraAssembly/CameraRuntime/Unix MEDIA existentes conservan demanda local
autenticada, limpieza, cadence500ms/deadline1s y una sola captura. Sin viewers,
idle; con espectadores remotos futuros el perfil WHIP seguirá separado.

El perfil preparatorio Core admite camera-auth opcional ya implementado solo
con UID de cámara separado del propio Core/lectores. No serial/coordinador físico
ni scope de control. Se usa la misma sesión/credencial de recuperación local.

Pruebas ejecutadas: configuración completa/incompleta, ningún I/O en
check/defaults/construcción, arranque/stop/SIGTERM, rechazo de perfiles/roles antes
de GStreamer, composición con fakes explícitos únicamente en fixtures y continuidad
de permisos/limpieza del runtime ya existente. CLI real de cámara en idle con GI
prohibido, SIGTERM y Core sin transports; fuente GStreamer1.20 sintética en la
composición local con UID separado, que entrega1280×720 a Main sin API. La fuente
V4L2 se sustituye antes de abrir; no se accede a USB en las pruebas.

Regresión:1143 pruebas enumeradas por plataforma, Windows PASS156.131s/119 skips,
Linux nativo con GStreamer opt-in PASS86.321s/9 skips. Después se añadió la guarda
de fallo MEDIA local:33 focales finales por plataforma PASS (Windows1.213s,
Linux12.550s), incluyendo ese caso y regresión de composición, roles/CLI/systemd
y preview sintético. El error previo del nuevo fixture administrativo omitía
status antes de provision: se corrigió el fixture sin cambiar el protocolo.
Resultados/CI exactos en CURRENT_STATE. No atribuir CI del padre a esta unidad.

Instalación real y unidad cámara requieren además review de permisos y dependencias
GI/GStreamer, inventario by-id actual y activación física concreta. Este documento
no ejecuta servicios ni hace que el SDK/receptor instalado capture por sí solo.
