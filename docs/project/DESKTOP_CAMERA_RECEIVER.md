# Receptor de cámara Desktop — módulo software local

2026-10-10 — HD-022 / Desktop #27. DEC-074 + DEC-080, Qt5 conservado.
**Implementado, publicado y verificado en CI Linux amd64/ARM64.**
No equivale a cámara/relay/servidor funcionando en producción.

## Puerto B de sesión compartida — implementado local2026-10-23

Main todavía usa Core. Solo al inyectar explícitamente `APICameraPlayback` en
SummaryView API se activa este puerto; exige el mismo APIHumanSession que su
APIMonitoringSource. Sin puerto no crea un CameraSession/login legacy oculto.
El fullscreen existente reutiliza un receptor y no solicita credenciales.

APICameraPlayback usa el transporte/CA/base/sitio del cliente humano y el origen
relay explícito; no carga otro almacén, token humano ni TLS en Qt. El grant de
vídeo sigue siendo privado/en memoria. APIHumanSession autoriza create/close
con el scope publicado camera:read para ambos roles, sin usarlos como GET ni
dar permiso de actuadores. HTTP iniciado termina sin replay. Una respuesta
perdida sin UUID conocido puede dejar un grant hasta TTL; no promete rollback.

Desconectar, hide, expiry o fallo retiran únicamente su receptor/grant, no la
identidad humana. Cleanup DELETE apunta solo a ese UUID; una generación nueva
no presta su bearer a un ticket antiguo. API401 real sí conserva la invalidación
de auth. Si el logout humano ocurre antes, cleanup es best-effort y no recupera
tokens: revocación de familia del backend/TTL retiran el grant. No hay renovación
automática del playback: expirar permite reconectar sin otro login mientras la
identidad siga válida; continuidad indefinida no está acreditada.

El CameraController compartido pertenece a QApplication, no a la vista. Al
destruirla cierra admisión y no pinta en widgets eliminados. busy incluye entrega
y los BackgroundCall existentes hasta que termina limpieza de receptor y API.
Stop solo marca flags/retira frames en Qt; wait_stopped hace join en worker.
Main debe retener este owner, cortar admisión y esperar busy junto con los demás
owners ANTES de destruirlos/retirar identidad; aún no está conectado en Main.
Cerrar UI no detiene fuente/publicación Edge ni viewers Web/Mobile (DEC-090).

Verificación sintética:21 casos nuevos de generación, scope, expiry, cancelación,
reentrancia, view destruida, espera de media y puerto Summary;345 regresiones
PASS Windows63.601s/Linux90.418s sin skips, codecs VP8/H264 locales incluidos.
No nueva DB/endpoint/cola, captura, grabación, servidor ni hardware real.

## Qué está conectado

Inicio mantiene sus tarjetas/gráficas y el recuadro blanco. Clic abre pantalla
completa; ahí se ofrece Conectar/Desconectar cámara y una cuenta/sitio API
visibles, separados del usuario Core. El diálogo de acceso explica esa frontera,
usa password oculto y limpia el campo al enviar. Ni API email ni UUID se usan
para sustituir la identidad/permisos del login local.

Una sesión API válida obtiene el grant WHEP existente. `camera_media.py` negocia
HTTPS y recibe únicamente vídeo mediante aiortc; `camera_controller.py` pinta
los frames en Qt. Preview y fullscreen comparten **un receptor**; volver con
Esc/X/Volver conserva preview, no crea otro peer. Salir de Inicio, logout,
expiración o fallo detiene vídeo y desprende la sesión API. No cambia scheduling,
SQL, control físico ni Web/Mobile.

El token humano v1 conserva los scopes generales que el servidor asigna al rol;
no se inventa un token server-side «solo cámara». Este consumidor limita sus
operaciones a auth/me/create/close cámara. Reducir los scopes emitidos requeriría
diseñar esa capacidad en la API, no ocultarlos en Desktop. El grant media sí
es distinto y acotado a reproducción/sitio/sesión por el contrato existente.

La autorización pendiente en una cola de workers también queda invalidada:
la generación se captura al enviar el formulario, no al comenzar la llamada.
Una respuesta tardía no restaura tokens después de cancelar. Auth/signalling/
decoding/cleanup están fuera de UI; el timer presenta como máximo un último
frame cada 66 ms. No se escala de nuevo un pixmap si frame y viewport no cambian.

## Controles y límites

- Solo `video/recvonly`: no audio, envío, dispositivo, grabación, MediaPlayer,
  OpenCV, Picamera2, V4L2 o proceso legacy. Runtime importado al conectar, no
  durante el arranque de todas las vistas.
- TLS/CA/hostname obligatorios, sin redirects ni proxy heredado. Bearer media
  distinto del API; solo en header/memoria, nunca URL/QSettings/log/DB.
- `Location` WHEP se valida antes de enviar DELETE: HTTPS, mismo origen exacto,
  sin userinfo/query/fragment/controles/backslash. Headers adversariales tienen
  pruebas. No habilitar excepciones SSL/cleartext para «probar rápido».
- SDP máximo 64 KiB. Socket timeout 5 s y lectura con deadline 10 s entre reads;
  un read adicional de hasta 5 s puede transcurrir. Oferta/local/remote SDP con
  límites; espera inicial máxima 15 s y recv de frame máximo 8 s.
- Mailbox de UI de **un frame**, overwrite/drop al detener; frames fuente de
  hasta 3840×2160 y copias Qt limitadas a 1920×1080. Esto **no garantiza límites
  internos/pre-decode de FFmpeg/aiortc** ni presupuesto CPU real Jetson. HIL
  debe medir codec, FPS, bitrate, RSS y sobrecarga de todos los procesos.
- LIVE solo después de un frame decodificado. HTTP 201, peer creado o SDP
  aceptado no significan vídeo. Deadline monotónico de media conserva el TTL
  aunque el reloj civil retroceda.
- Sin servidores STUN públicos por defecto (`iceServers=[]`). No se inventan
  TURN credentials/Link extensions. Se necesita un relay con candidatos ICE
  alcanzables; NAT/TURN/firewall institucional permanecen por configurar/probar.
- Cleanup remoto es best-effort, sin prometer revocación durante caída/expiry.
  Peer/frame/tokens locales se descartan de inmediato; el servidor conserva TTL.
  Web d45ebbc publicado corrige logout a su familia auth: conserva otros clientes
  de la cuenta. Requiere su migration antes de activar y drenar grants históricos
  sin ownership; no aplicada aquí a DB real. Password/baja/revocación global
  conservan el cierre global por seguridad. Ver Web CAMERA_CLIENT_LIFECYCLE.md.

## Runtime opcional y compatibilidad

`requirements/camera-receiver.txt` fija 13 paquetes: aiortc 1.15.0, PyAV 16.1.0
y dependencias completas. No altera PyQt5 ni los manifests Core/Jetson. Windows
venv instaló este extra y `pip check` pasó. Resolución binary-only completa de
Windows amd64, Linux amd64 y Linux ARM64/Python 3.10 pasó; reportes en `.artifacts/`
del workspace, no contienen credenciales y no se incluyen en Git.

El extra Linux elegido requiere **glibc >=2.34**; la matriz objetivo es Ubuntu
22.04. No asumir que una Nano/JetPack existente lo cumple ni actualizar su OS
por iniciativa. El runtime básico sigue funcionando sin este extra: Conectar
explica su ausencia y no solicita contraseñas. En un checkout compatible:

```text
<python-del-venv-desktop> -m pip install --only-binary=:all: -r requirements/camera-receiver.txt
```

El `.deb` no instala silenciosamente media ni modifica Python del host. Incluye
el manifest en `/usr/share/doc/hydrobox-desktop/camera-receiver.txt`. La activación
en el equipo instalado necesita preparar el extra para el intérprete del launcher
de manera operativa explícita. Una guía definitiva para la Jetson requiere
conocer OS/Python/glibc reales. Recibidos2026-11-09: Orin/Ubuntu22.04 ARM64,
Python3.10.12/glibc2.35. Cumple perfil declarado; instalación real pendiente.
La [guía de receptor Jetson](DESKTOP_JETSON_RECEIVER_PREPARATION.md) prepara un
venv aislado y selección explícita por PYTHONPATH conservando el launcher. No
confundir resolución de wheels/CI nativa con aceptación en esa Jetson.
La CI prepara el extra solo en un directorio temporal de sus runners.

La prueba Linux mínima descubrió dependencias Qt ausentes en el descriptor del
paquete amd64: se declararon GLib/Fontconfig/FreeType. El perfil ARM usa PyQt del
sistema y sus dependencias; no se le añade un wheel Qt x86 ni captura.

## Evidencia y límites

- **275/275 Python** sobre fresh Core v7/MariaDB temporal y cleanup confirmado,
  incluyendo fuentes Windows reales en el backend offscreen final.
- Revalidación focal final: **75/75 Windows** de API/media/controller/packaging,
  incluida construcción del receptor/carga CA fuera del hilo Qt;
  Linux amd64 final: 77 ejecutadas, **76 pasan + 1 skip explícito** porque
  no se monta Web para la comprobación OpenAPI. Ambos codecs pasan.
- H.264 y VP8 viajan cifrados entre dos peers sintéticos del mismo proceso,
  con descubrimiento ICE restringido a loopback **solo en el fixture**. Producción
  no fija una IP local. No prueba API HTTPS real, relay, NAT/TURN o cámara.
- pip-audit 2.9.0 sobre las 13 versiones: **sin vulnerabilidades conocidas** al
  consultar la base. No certifica ausencia de vulnerabilidades ni revisa todo
  FFmpeg/OS/firmware; no hubo upgrade general de dependencias Core.
- Renders de login, preview y fullscreen de ambos roles con cuenta/píxeles
  sintéticos revisados. Windows/offscreen requiere directorio de fuentes; el
  renderer nuevo falla si no hay fuentes, no acepta capturas con texto ausente.
  Artefactos finales locales: `.hydrobox-review-20261010/camera-receiver-ui-final/`.
- CI histórica `38099983599` del corte publicado `d697c7d`: amd64 SUCCESS, ARM64 FAILURE
  por usar Python setup-actions sin Qt apt. La corrección local selecciona
  `/usr/bin/python3`, como el launcher, y añade codec/controller tests en ambos
  runners. La siguiente CI `38104538905` del publicado `dda4fd1` terminó
  **SUCCESS en ambos jobs**: amd64 ejecutó 92 pruebas UI/API (1 skip OpenAPI sin
  Web) y 27 de media/controller; ARM64 ejecutó 42 API/frontera (1 mismo skip)
  y las 27 media/controller, incluidos H.264/VP8 sintéticos. No es JetPack/HIL.
- La transversal `38104538873` de ese corte falló por usar pins Web/Mobile
  anteriores a la cámara. `a87724a` los ajusta a los commits publicados
  `be7e19b` / `698dda9`, con regresión de presencia del contrato en el pin Web,
  13 pruebas focales y mirrors byte a byte OK. Publicado con autorización hasta
  `b1242db`; repetición `38105257873` SUCCESS: Desktop 276 (2 skips de codecs
  opcionales), contratos, Web focal, Android y ecosistema sin errores. Codecs
  cifrados sintéticos cubiertos por los dos jobs Linux separados, no por HIL.

## Pendientes fuera de este módulo

API/relay/SFU/TURN, publisher/capture/encoder Jetson, certificados, red,
capacidad y E2E/HIL reales: OPS-01/gates. CAM-03 Web `4f24b43` ya confina
Location/cleanup con 223 Laravel + 13 Node y build/verificador locales verdes;
publicado; bloqueo audit histórico `38106924831` resuelto por SEC-WEB-01 en
`c5c7b8d`. Mobile `7edf927` publicado añade defensa equivalente con CSP
relay-only; CI `38107521544` SUCCESS Node/JVM/lint/APK. DEC-081 aceptada y Web
`c5c7b8d` publicado con Tailwind 4/audit 0/tests/QA sintética verdes; CI Web
`38115890458` backend/frontend SUCCESS. Pins Web/Mobile publicados en Desktop
`1fa25e6` después de ambos verdes; nueva transversal `38116391101` SUCCESS.
Artifact confirma Desktop `1fa25e6`/Web `c5c7b8d`/Mobile `7edf927`, seis pasos,
Desktop 277 (2 skips de codecs), Web focal 84, Edge/Firmware y Android verdes.
#27 sigue OPEN y no se
declara el piloto listo por los tests locales del receptor.
