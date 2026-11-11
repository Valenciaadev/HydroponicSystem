# Jetson: servicio candidato de cámara local — #27

2026-11-10. Preparación revisable; NO instala ni activa cámara, usuarios o unidades.

## Estado comprobado y propósito

El propietario ya pudo entrar a recuperación y abrir la tabla después de reiniciar.
La interfaz habitual offline se integrará al final del bloque, dentro de #27.
La cámara local reutiliza esa sesión y contraseña; no crea otra cuenta humana.

Consulta SSH de esta unidad: Edge enabled/active, cero reinicios desde el arranque;
GNOME y su gestor ya incluyen el grupo lector. Existe la MX Brio705 por by-id,
video-index0 es un dispositivo de caracteres root:video660. GStreamer1.20.3,
python3-gi3.42.1 y GIR1.20.3 están presentes; v4l2src, appsink, jpegdec,
videoconvert, x264enc y h264parse disponibles. El Python3 del sistema importa
CameraConfig/local_camera_assembly del release instalado sin abrir captura.
No existe todavía usuario/unidad hydrobox-camera ni drop-in auth de Core.

python3-gst-1.0 no está instalado. Esto no impide los imports comprobados; no
se instalará incidentalmente. La prueba física determinará si las operaciones
GI del pipeline requieren algo adicional. No se ha abierto V4L2 en esta unidad.

## Candidato y separación de permisos

- `edge/deploy/local-recovery/hydrobox-camera.service`: mismo módulo
  `hydrobox_edge.camera_main --run-local-preview`, Python del sistema para GI,
  código root-owned de `/opt/hydrobox-edge/current/src`. No usa ni modifica el
  venv del Core o el SDK recvonly de Desktop; tampoco requiere un nuevo .deb.
- `hydrobox-camera.sysusers.conf`: nuevo usuario Linux nologin, UID asignado por
  el host y distinto de Core/fkppl. No es otro administrador de HydroBox.
- Grupo primario de proceso `hydrobox-local`, ya existente, para sockets750/660;
  `video` solo como grupo suplementario del servicio. No cambia grupos de fkppl.
  La identidad del kernel sigue comprobándose en cada canal: pertenecer al grupo
  no permite suplantar al lector ni al Core. SQLite/admin se mantienen privados.
- AF_UNIX únicamente, capacidades vacías, NoNewPrivileges, ProtectSystem=strict,
  ProtectHome, RestrictSUIDSGID. Core state/admin/read ocultos adicionalmente al
  proceso cámara. No conexiones API, MQTT, WebRTC remoto, TURN ni puertos TCP.
- MEDIA `/run/hydrobox-camera-preview/preview.sock`, propietario cámara y grupo
  lector, padre750/socket660, gestionado por systemd y cerrado por el runtime.
  Auth `/run/hydrobox-edge-camera-auth/auth.sock`, propietario Core; se reutiliza
  `camera-auth.conf` existente en el MISMO hydrobox-edge.service.
- `DevicePolicy=closed`: la unidad sola no concede acceso a ninguna cámara.
  `camera-device.conf.example` NO es instalable sin sustituir su marcador por el
  único by-id video-index0 comprobado. Revisar su destino antes de iniciar y
  tras reconexión/reasignación de nodo; no permitir `/dev/video*` ni todo USB/GPIO.
- Wants/After hacia Edge, sin Requires/BindsTo/PartOf: parar o reiniciar Core no
  propaga un apagado al proceso de cámara. La autorización local caduca y la
  imagen se limpia; cerrar Desktop retira solo al espectador. Sin espectadores,
  el perfil local queda idle. El pipeline se abre bajo demanda autenticada.

## Intervención propuesta, después de aprobación específica

1. Cerrar solo HydroBox por el propietario. Revalidar by-id, resolución de nodo,
   release9059798 y hashes del bundle; comprobar ausencia de procesos usando ese
   dispositivo mediante metadatos. No abrirlo para inventariarlo.
2. Conservar copias root0600 de edge.env y unidades/drop-ins que se modifiquen,
   y copia privada de desktop.env. No copiar SQLite en caliente ni leer su
   credencial. No cambiar fuente Edge, esquema, contraseña, SDK o API normal.
3. Crear únicamente hydrobox-camera nologin; consultar su UID asignado y comprobar
   separación de roles. Instalar el unit y su DeviceAllow para el by-id concreto.
   No añadir el usuario a sudo/dialout/docker ni dar acceso al Core state.
4. Construir camera.env root0600 solo con los identificadores de sitio/dispositivo
   existentes en Edge, sin exportarlos al chat ni copiar el resto de edge.env.
   Completar el template local con viewer UID1000, Core UID993 y UID nuevo de cámara.
   No leer claves API/MQTT ni generar otra contraseña/token persistente.
5. Añadir a edge.env SOLO LOCAL_CAMERA_AUTH_SOCKET/LOCAL_CAMERA_SERVICE_UID y el
   drop-in auth. `daemon-reload`, validar units/config sin captura, y reiniciar
   UNA VEZ el mismo Core preparatorio. Sus sesiones locales anteriores vencerán;
   conservará la contraseña y datos privados. Serial/MQTT/API siguen disabled.
6. Añadir a desktop.env SOLO HYDROBOX_LOCAL_CAMERA_SOCKET y
   HYDROBOX_LOCAL_CAMERA_SERVER_UID, preservando API/local/launcher/SDK.
7. Iniciar el servicio de cámara local y comprobar UID, sandbox, sockets, ausencia
   de transportes remotos y estado idle. No confundir active con vídeo aceptado.
   El propietario entra de nuevo con su contraseña local, provocando la demanda
   que abre exclusivamente la cámara USB permitida, MJPEG1280×720@30.
8. Obtener confirmación de imagen en recuperación, comprobar cierre del visor
   sin apagar Edge, reconexión de sesión y estados tras reinicio de servicios.
   La prueba física se limita a vídeo; no enviar órdenes, abrir Nano o activar GPIO.
   Medir CPU/memoria/errores sin guardar imágenes; sin afirmar30fps físicos antes
   de medir. Decidir enable de cámara después de esa aceptación de arranque.

## Reversión

Parar/deshabilitar SOLO hydrobox-camera. Restaurar pares locales de configuración
y drop-ins del backup de esta intervención, recargar systemd y reiniciar el MISMO
Core una vez si se retiró auth. No restaurar una unidad905 obsoleta: conservar
los permisos corregidos9ff2e9d. Verificar recuperación sin cámara y API normal.
Conservar usuario sin privilegios, logs y backups para diagnóstico; no borrar
SQLite, contraseña o directorios de otros servicios. No reinstalar Desktop/SDK.

## Evidencia y límites

24 pruebas focales Linux PASS16.965s: sysusers bajo root temporal, parseo real
systemd249, roles nuevos distintos, kernel impide leer state/admin de Core,
endpoint MEDIA real660 creado/retirado bajo UID cámara, regresión de perfiles y
vídeo GStreamer sintético hacia Main. Fuente V4L2 sustituida antes de abrirla.
No probaron PID1 ni el sandbox efectivo de la nueva unidad. Eso se verificará
en la intervención real autorizada; las comprobaciones de DAC no lo sustituyen.
Logs/CI/SHA exactos y estado de aprobación se guardan en CURRENT_STATE.

Este perfil solo resuelve preview local. Web/Mobile requieren medios remotos y
su topología/contrato todavía pendientes; no tendrán vídeo por activar este unit.
No termina A13–A18/#27 ni sustituye firmware/calibración/HIL pendientes.

La CI inicial8971c52 detectó que la aserción de advertencias estaba incluyendo
snapd.service del runner. Se acotó a las unidades de HydroBox y se comprobó con
una directiva realmente inválida en una copia temporal.24 focales finales Linux
PASS14.152s. El template permanece igual; CI del commit corregido debe ser verde.
111 hashes de código en la Jetson coinciden con el runtime referenciado en el
bundle, comprobado sin instalar servicios ni acceder a vídeo. No actualizar el
runtime por este candidato de configuración.

El siguiente contraste CI alcanzó la comprobación DAC y mostró que el UID nuevo
no podía importar desde el checkout privado del runner. El fixture ahora usa una
copia temporal legible de src y su propio cwd/PYTHONPATH; no cambia permisos del
host o checkout. Dos pruebas de unidades pasaron con checkout privado simulado
(umask077). La privacidad de state/admin permanece700. Templates sin cambios;
resultado propio de CI del ajuste final aún requerido.

Candidato final c547b1dc1d74053bfa23e751a94834d06a454bda publicado. CI propia
42768827632 COMPLETED SUCCESS, rolesLinux y nueve pasos de integración passed.
Bundle local camera-local-service-c547b1d.zip verificado contra Git/manifiesto y
CI propia. Permiso específico para instalar/arrancar cámara solicitado; todavía
no aplicado en Jetson. CURRENT_STATE conserva checksum y estado de respuesta.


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
## Incidencia adicional pendiente: corte periódico observado — 2026-11-10

Reporte del propietario después de pausar: cada minuto o menos el LED físico se
apaga y vuelve a encenderse alrededor de un segundo después, con corte visible
en la aplicación. Modo de acceso no especificado; causa aún sin diagnosticar.
No confundir vídeo recuperado con estabilidad aceptada ni asumir relación con
el EPERM de arranque. Al retomar, correlacionar demanda/autorización, ciclo de
captura, reinicios del servicio y eventos USB/V4L2 antes de cambiar configuración.
Este reporte no activa pruebas ni despliegue durante la pausa.

## Incidencia de arranque y recuperación — 2026-11-10

Después de arrancar la Jetson, el propietario reportó ausencia de vídeo tanto en
recuperación como con login normal. No se había desplegado la candidata Home V4.
La cámara seguía en5a74 y Core905. Permisos UID/socket, identificadores y SDK
sintético eran correctos; una traza de8s limitada a openat/connect demostró siete
intentos del servicio sobre su by-id autorizado rechazados con EPERM.

Reiniciar SOLO cámara, conservando config/source/DevicePolicy/DeviceAllow, produjo
PID5361 con FD sobre video0. Core798 no se reinició. El dueño confirmó que volvió
vídeo que se actualiza; no precisó modo. No se declara aceptación de ambos modos
por separado ni solución persistente del arranque.

El nodo presente no está seguido por systemd: dev-video0.device inactive/dead,
tags udev seat/uaccess sin systemd. Pendiente plan de seguimiento del dispositivo
autorizado y orden de servicio para aplicar el permiso cuando el nodo exista.
No ampliar DeviceAllow a todos los vídeos/GPU/USB ni instalar reglas aún. Conservar
la restricción actual; probar arranque y reconexión cuando el plan esté revisado.
No reiniciar Ubuntu para demostrarlo sin coordinar el trabajo del propietario.
SSH diagnóstico cerrado correctamente; el trazador ya terminó. No cambios
persistentes de permisos, dispositivos o código aplicados durante esta incidencia.

### Arreglo persistente del dispositivo (aplicado, aceptación de boot pendiente)

Actualización2026-11-11: systemd249.11 comprobado por SSH, sin cambio de paquetes.
Se contrastaron las mismas directivas con la documentación fuente de
[systemd249 device](https://raw.githubusercontent.com/systemd/systemd/v249/man/systemd.device.xml)
y [unit](https://raw.githubusercontent.com/systemd/systemd/v249/man/systemd.unit.xml).
Ejemplos revisables en edge/deploy/local-recovery:

- `99-hydrobox-camera.rules.example`: solo ID_SERIAL de la cámara ya autorizada
  e índice0; añade seguimiento systemd y demanda de su servicio. No MODE/GROUP/RUN.
- `camera-device-ready.conf.example`: BindsTo/After de la unidad escapada del
  by-id actual. No DeviceAllow adicional, no ExecStart o source distintos.

Tres pruebas Linux de unidades/roles PASS2.049s: systemd acepta el drop-in y el
test negativo comprueba que realmente lo leyó. No ejecutan PID1/udev ni prueban
hotplug. Render privado comprobado en la Jetson con systemd249: la unidad
renderizada pasó systemd-analyze; dos archivos preparados en
`/root/hydrobox-camera-device-ready-prep-20261111`. Se comprobó el único by-id
ya autorizado, nodo/index0 e identidad udev. No se instalaron archivos en /etc,
no se recargaron reglas y no se reinició ningún servicio por esa preparación.
Preparación y activación son resultados distintos: el dueño aprobó después la
fase3 y su aplicación v4 terminó complete/passed el11nov. Boot y hotplug físicos
siguen pendientes de prueba coordinada; no se reinició Ubuntu.

Secuencia revisada y aplicada tras aprobación explícita:

1. Guardar bytes/propietarios/modos de unidad/drop-ins y estado enabled; capturar
   PID/inicio de Core y cámara. No copiar credenciales a la documentación.
2. Renderizar en carpeta privada root la regla con el ID_SERIAL leído del mismo
   by-id ya permitido y el drop-in con la salida real de systemd-escape. Guardas:
   único DeviceAllow actual, nodo de caracteres, index0, propietario/modos y
   symlink resolviendo al mismo dispositivo. Sin valores reales en Git.
3. Validar la unidad renderizada y su grafo. Si falta identidad/unidad/devlink,
   detener preparación, sin añadir un permiso genérico para compensarlo.
4. Con autorización de este cambio persistente, instalar ambos archivos exactos
   root-owned. Retirar solo el enable de cámara en multi-user.target SIN --now:
   así el boot sin cámara no espera indefinidamente su dependencia de dispositivo.
5. Recargar definiciones/rules, generar evento change SOLO del nodo comprobado y
   verificar su unidad active. Para el nodo ya presente, no confiar en que añadir
   SYSTEMD_WANTS a una unidad activa vuelva a iniciarla: restart SOLO cámara una
   vez después de comprobar seguimiento, conservando source/config/DeviceAllow.
6. Confirmar captura, mismos permisos, Core sin restart y reconexión del visor.
   Boot y desconexión/reconexión físicos quedan para una ventana coordinada con
   el dueño; no acreditarlos por systemd-analyze ni por este restart.

Rollback: restaurar rule/drop-in previos (retirar solo archivos nuevos propios
si no existían), devolver exactamente enabled/disabled anterior, recargar reglas
y definiciones, restart solo cámara con nodo presente. Conservar Core/SQLite,
SDK, credenciales y el by-id ya autorizado. No aplicar este plan como parte
incidental de un arreglo de UI o del handoff de renovación de permisos.

Resultado privado `/root/hydrobox-camera-device-ready-20261111-v4/result.json`:
ocho guardas PASS, dispositivo active, cámara9610/Core798; Core, fuente de Core,
SDK, Desktop, configuración de aplicación y DeviceAllow intactos. Checkpoints
anteriores base/v2/v3 conservan failure/rollback restored: la comparación inicial
con plain split no interpretaba las comillas/escapes de las listas de systemctl.
La identidad exacta se comprobó contra BindsTo/After guardados usando shlex.split;
no se aceptó una dependencia distinta. La activación espera también a PID1,
con plazo15s, porque settle de udev no acredita que PID1 haya procesado la cola.

El dueño sigue reportando cortes y LED intermitente con ambos fixes instalados.
La primera muestra60s tuvo cero cierres V4L2; medición ampliada en progreso.
No presentar el resultado de instalación como aceptación de estabilidad.

Hipótesis a validar: el servicio arrancó antes de poder resolver el dispositivo
autorizado y conservó una política de acceso que no incluía su número major/minor.
EPERM y recuperación con restart sustentan esta hipótesis, pero todavía no prueban
por sí solos la secuencia exacta del boot. No atribuir la incidencia al cable.

La [documentación oficial de systemd.device](https://www.freedesktop.org/software/systemd/man/latest/systemd.device.html)
explica que el tag udev `systemd` expone la unidad del dispositivo y que
`SYSTEMD_WANTS` inicia dependencias al pasar el dispositivo a activo. Añadirlo a
un dispositivo que ya está activo no equivale a garantizar un arranque inmediato.
Esta consulta corresponde al manual actual; comprobar la versión instalada y sus
manuales antes de generar archivos instalables para Ubuntu/Jetson.

Candidata para revisión:

1. Leer versión de systemd y propiedades udev allowlist del único video-index0 ya
   autorizado. Generar la unidad escapada de su by-id con `systemd-escape --path
   --suffix=device`; no adivinar ni fijar video0, que puede cambiar de número.
2. Preparar regla udev específica de esa identidad e índice. Conservar la identidad
   real en el host; los ejemplos del repositorio usarán marcadores. Añadir tag
   systemd y SYSTEMD_WANTS para la unidad de cámara, sin cambiar MODE/GROUP de
   dispositivos ni conceder otros nodos.
3. Evaluar `BindsTo` y `After` respecto a esa unidad exacta: debe iniciar después de
   existir el dispositivo y detenerse si desaparece. Reaparición debe crear un
   proceso nuevo que vuelva a aplicar el DeviceAllow existente. No reiniciar Core.
4. Revisar activación: evitar que una dependencia ausente retenga el arranque de
   multi-user.target indefinidamente. Si se elige activación por dispositivo,
   documentar retirada/restauración del enlace de enable de cámara y el caso de
   nodo ya presente. No cambiarlo incidentalmente durante un diagnóstico.
5. Conservar manifest/backup de regla, drop-ins y enable state previos; validar
   sintaxis y ausencia de dependencias circulares antes de aplicar. No incluir
   comandos RUN de udev que lancen procesos largos o reinicios de servicios.

Aceptación todavía pendiente: arranque con cámara presente; arranque sin cámara
sin bloquear Ubuntu; conexión posterior; reconexión cambiando número video;
recuperación del visor normal y local con la misma sesión; ausencia de acceso a
otras cámaras; Core y SQLite intactos. Requiere coordinación para el reinicio y
para retirar/reconectar físicamente la cámara. Una validación sintáctica o un
restart aislado no reemplazan estas pruebas. No ampliar permisos para lograrlo.

Rollback propuesto: restaurar exactamente reglas/drop-ins/enable state anteriores,
recargar sus definiciones y reiniciar únicamente cámara con el dispositivo
presente, como en la recuperación ya comprobada. No tocar credenciales, SDK ni
source de Core/Desktop. Este borrador aún no es un plan de despliegue validado.
