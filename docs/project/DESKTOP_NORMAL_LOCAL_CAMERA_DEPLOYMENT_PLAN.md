# Plan de actualización: cámara local en el login normal

Estado2026-11-10: despliegue autorizado explícitamente por el dueño y ejecutado.
La verificación técnica terminó; falta aceptación humana del login normal con
vídeo. Los inventarios y comandos propuestos más abajo son el plan histórico;
NO repetirlos ni ejecutar de nuevo los helpers por leer este documento.

## Resultado real del despliegue

Actualización del diagnóstico y corrección: el dueño probó login normal y obtuvo
«Sin imagen autorizada». El proveedor respondía201/200, pero el parser4ff rechazaba
nosniff duplicado por Laravel+Nginx. Corrección8cefa42 verificada con28pruebas Linux,
incluidas TLS/Unix reales: solo permite ese valor idéntico; conserva rechazo de
framing ambiguo y todos los controles de permiso. CI propia Package42884590039 y
Ecosystem42884589798 SUCCESS; evidencia descargada confirma9pasos ySHA exacto.
Actualizada únicamente la fuente de cámara a8cefa42:113archivos comparados, solo
uno diferente. PID13471/start50285344699/enabled/active/NRestarts0; Core5736 y
hashes Desktop4ff/config/SDK conservados. Servidor no modificado por el arreglo.
Backup `/root/hydrobox-camera-nosniff-20261110-8cefa42` resultpassed conserva
source.conf4ff para rollback, service.log yresult.json; NO repetir helper.
La aceptación humana de vídeo normal sigue pendiente; active no acredita imagen.

- CI Package42873569186 SUCCESS amd64/arm64; Ecosystem42873569252 SUCCESS;
  proveedor Web648023b CI42808961717 SUCCESS.
- VM: cinco PHP648 aplicados, solo app recreada y Nginx recargado; app/nginx/db
  healthy, ready/Core12 y prueba inválida403. DBPID1222 sin cambio. Imagen app
  `sha256:86eeaae688fe76da720ee97c10f32416795c7b3f8e26e114fd674f67a173e113`.
  Conservar el tercer Compose `compose.native-camera.yaml` al operar app.
- Jetson: Desktop4ff y fuente de cámara4ff instalados; cámaraPID12797, start
  monotónico48107079870, NRestarts0 y enabled/active. Nueve hashes Desktop PASS.
  SDK1420 archivos y launcher sin cambio; verificador instalado recibe fixture
  1280x720 con Python3.10.12/Qt5.15.3/PyAV existente. Esto es prueba sintética.
- Core mantiene PID5736/start4264704825/current905/AF_UNIX, sin restart. Ninguna
  migración, reset de contraseña, descarga de dependencias, cambio de SDK,
  DeviceAllow, Arduino, MQTT ni actuación física por esta instalación.
- API URL y device opt-in añadidos a configuraciones existentes preservando
  bytes restantes, propietarios y modos. Solo cámara añade AF_INET/AF_INET6.

Backup VM: `/root/hydrobox-native-camera-20261110-4ff1446` (result passed).
Backup Jetson final: `/root/hydrobox-native-camera-20261110-4ff1446-r2`
(result passed, logs y DEB previo). El backup Jetson sin-r2 conserva el primer
intento fallido: APT --no-download devolvió error de pathname ANTES de
desempaquetar; main anterior y dpkg audit seguían intactos. Se revalidaron todas
las preimágenes y dependencias iguales antes de usar `dpkg --install` local en
R2. No se repitió el helper con su backup existente ni se ocultó el fallo.

Paquete Jetson v2 corregido: `.artifacts/hydrobox-normal-camera-jetson-4ff1446-v2.zip`,
59075569bytes, SHA256
`1bbd35b13a634a176fcd5f910168e305cdc044f36cf2a4a6c5ba26f1078ad04d`.
Incluye DEB nuevo, rollback anterior, fuente113archivos, drop-in y metadatos;
sin SDK ni credenciales. No sustituye el ZIP de revisión histórico inmutable.
Helper R2 local `.artifacts/apply-normal-camera-jetson-4ff1446-r2.py`, SHA256
`7bf3648d36ff834fa2680745971838d1ea8450234f450a059a85f4dc7e9bfb40`.

Pendiente: dueño abre Desktop con login normal, confirma vídeo vivo y después
recorridos de vistas/cierre/reentrada, API no disponible y reinicio de cámara.
La aceptación física recovery previa se conserva; no acredita este nuevo login.

## Resultado y alcance

Inicio normal utilizará el vídeo nativo con la sesión API que ya usa Desktop.
Recovery seguirá disponible con su propia contraseña y sin depender de API.
Web/Mobile conservan pendiente la distribución remota; no habrá relay/TURN nuevo.

Se actualizarían únicamente el proveedor Web de permisos locales, la aplicación
Desktop y la fuente/configuración del proceso de cámara. Core mantendrá fuente,
PID, contraseña, SQLite y AF_UNIX. SDK13 dependencias, DeviceAllow, puertos de
Arduino, MQTT, actuadores y calendarios físicos quedan fuera del cambio.

## Preflight de solo lectura

Antes de preparar un instalador con SHA/hash exactos:

1. Confirmar imágenes/servicios/checkout activos de C02 en VM y contrastar con
   Web648023b, proveedor probado. No imprimir `docker compose config`, `.env`,
   APP_KEY, credenciales, tokens o enlaces de recuperación. Leer solo metadatos
   necesarios y comprobar respaldos/rollback existentes.
2. Confirmar .deb/Desktop, SDK, source.conf de cámara, permisos y UIDs actuales
   de Jetson. Registrar PID/start-monotonic de Core y hash de las configuraciones
   para probar que se conservan. No abrir dispositivos durante el inventario.
3. Verificar origen HTTPS privado y CA desde Jetson; reutilizar identificadores
   ya autorizados del sitio/dispositivo. No copiar ninguna credencial de usuario
   ni claves del servidor. No ampliar grants Tailscale ni usar Funnel.
4. Exigir CI propia SUCCESS de ambos paquetes y ecosistema para SHA consumidor.
   Conservar .deb anterior y release anterior de cámara para rollback.

## Cambios previstos y orden

**Backend primero.** Publicar el código proveedor verificado en la imagen PHP
del despliegue existente, conservando APP_KEY y datos. Activar únicamente
`HYDROBOX_CAMERA_LOCAL_ENABLED=true` y recargar la configuración de ese servicio.
No hay migración ni nueva tabla/clave. Los comandos de build/recreate exactos
dependen del manifiesto activo de C02: deben añadirse tras el preflight, sin
suponer que la imagen o el Compose de un borrador local coincide con producción.
Verificar ready/Core12, login y rechazo de pruebas inválidas antes del consumidor.

**Fuente de cámara aparte.** Crear release root-owned de la cámara desde SHA
consumidor con CI verde, sin cambiar `/opt/hydrobox-edge/current` de Core.
Actualizar únicamente el `source.conf` del proceso cámara para usar esa release.
No reinstalar GI/GStreamer, PyAV, aiortc ni wheels; no resetear permisos o password.

**HTTPS en cámara.** Añadir a `/etc/hydrobox/camera.env` solo
`HYDROBOX_CAMERA_LOCAL_API_BASE_URL` con el origen verificado y, si hace falta,
`HYDROBOX_CAMERA_LOCAL_API_CA_FILE` con CA pública. El adapter local mantiene
deshabilitados demanda/publicación remotas. El drop-in revisable es
`edge/deploy/local-recovery/camera-api-network.conf.example`; permite
AF_UNIX+AF_INET+AF_INET6 en ESE proceso para DNS/HTTPS. No limita por sí mismo
destinos de red; la aplicación fija origen/path/TLS y no sigue redirects.
Core conserva AF_UNIX. No se elimina ninguna otra protección de systemd.

Comandos de referencia SOLO después de revisar archivos, backups y aprobación:

```sh
# Origen de cada archivo = bundle propio validado por SHA/manifiesto, no stdin remoto.
sudo install -m 0644 <bundle>/camera-api-network.conf /etc/systemd/system/hydrobox-camera.service.d/api-network.conf
sudo systemd-analyze verify /etc/systemd/system/hydrobox-camera.service
sudo systemctl daemon-reload
sudo systemctl restart hydrobox-camera.service
sudo systemctl is-active hydrobox-camera.service hydrobox-edge.service
```

Un reinicio de cámara pausará brevemente sus visores. No reiniciar Core ni el SO.
Conservar fuente/configuración previas en backup root-only y abortar si cambió
el inventario frente al preflight. El helper final debe comprobar todo ANTES de
escribir, y registrar hashes sin mostrar contenido confidencial.

**Desktop al final.** Dueño cierra solo HydroBox, conserva Ubuntu y servicios.
Instalar .deb arm64 propio con CI verde, conservar `~/.config/hydrobox/desktop.env`,
SDK y launcher. Añadir solo `HYDROBOX_API_LOCAL_CAMERA_DEVICE_KEY` con el device
autorizado, reutilizando API base/site y socket/UID locales ya existentes.
No configurar relay al mismo tiempo; rechazar selección ambigua.

## Aceptación antes de darlo por operativo

- Usuario abre desde menú, login normal y vídeo que se actualiza sin contraseña local.
- Cambiar vista/volver, ampliar vídeo y cerrar/reabrir Desktop sin apagar cultivo/cámara ajenos.
- Revocar o interrumpir solo verificación API en una prueba controlada: imagen
  retirada<=1s, oferta explícita de recovery. Verificar que recovery y otro visor
  conservan vídeo y que no hay cambio silencioso de identidad.
- Restaurar API, reconectar misma sesión cuando siga autorizada; cerrar sesión
  normal elimina solo su imagen/canal. Reentrada tiene nonce y permiso nuevos.
- Reiniciar solo cámara con vista abierta: vuelve vídeo sin otra contraseña.
- Comparar Core PID/start-monotonic/hash SQLite y perfiles con preflight; cero
  órdenes físicas o activación de transportes por este cambio.

Esto es aceptación física pendiente, distinta de los E2E sintéticos aprobados.

## Rollback

Primero cerrar Desktop. Restaurar su .deb/config previos y source.conf/camera.env
previos de cámara; retirar SOLO el nuevo `api-network.conf` si lo creó este
instalador, daemon-reload y reiniciar SOLO cámara. Comprobar recovery existente
con el dueño, sin resetear password/SDK/Core. Desactivar local_enabled en PHP y
volver a imagen anterior si corresponde. No revertir base de datos: no hubo
migración. No borrar backups ni releases anteriores hasta aceptación.

## Inventario real contrastado, 10nov; SOLO lectura

SSH interactivo autorizado funcionó en VM y Jetson; sesiones cerradas sin cambios.
El BatchMode inicial no podía desbloquear la identidad SSH. No se copió una clave
ni se guardó una contraseña. La consulta de Compose utilizó `/dev/null` como env,
`--no-interpolate --no-env-resolution`; no se resolvieron secretos.

VM: Compose activo en `/srv/hydrobox/deploy/workspace/Web/infra/c02`, archivos
`compose.yaml` y `compose.private-api.yaml`, parámetros existentes de
`images.lock.env` y `candidate.env`, en ese orden. Los contenedores son
`hydrobox-c02-app-1`, `hydrobox-c02-nginx-1` y `hydrobox-c02-db-1`, healthy.
La imagen app actual es `hydrobox-c02-app:local`, ID
`sha256:c4df9a0489da749555161ecab206e40af47eec316e2975fa1199c20406043d49`.
Routes y config coinciden por SHA con Web8e1dc41; el nuevo proveedor está ausente
tanto en fuente como en imagen. El Compose/Dockerfile coinciden con C02 local.

Jetson: Desktop0.1.0+ci arm64, fuente main anterior; CorePID5736/start4264704825,
fuente9059798f89d45fb3fdd33784a8bbe0484e758482; cámaraPID8148/start17484246762,
fuente7fdfdfa843b62275e707627be9fc341eb381ff5b. Ambos NRestarts0, AF_UNIX, active.
UIDCore993, cámara992, visor1000. SDK existente presente; Desktop cerrado al leer.
Config Desktop600, SHA256
`67c6faec36276e9eb48c15b38b1eeb240642313f3b3f2a6b3087d377e2fd8137`.
No hay relay seleccionado. Sitio `hydrobox-site-01`, dispositivo
`jetson-hydrobox-01`, socket `/run/hydrobox-camera-preview/preview.sock`.
API `https://hydrobox.tailcf7397.ts.net/api/v1`: TLS verificado desde Jetson,
GET/me sin bearer devuelve401. No hubo solicitud autenticada ni captura nueva.

## Archivos y comandos concretos propuestos; NO ejecutados

Origen proveedor: Web648023bffbfb7490a94569958ac6a6914f721b44, CI42808961717 verde.
Se sustituyen SOLO estos cinco PHP tras comprobar sus preimágenes contra8e1dc41:

- `app/Http/Controllers/Api/V1/LocalCameraGrantController.php` (nuevo).
- `app/Services/Camera/LocalCameraGrantService.php` (nuevo).
- `app/Providers/AppServiceProvider.php`.
- `config/hydrobox.php`.
- `routes/api.php`.

El ZIP fuente proveedor está generado directamente con git archive, no con archivos
de trabajo. SHA256
`7d0a89b6697b8d77bb101e569dcda35aaa6686f1bd0523f4e032bc7d0d9b96f9`.
Guardar copia root-only de las tres preimágenes y registrar la ausencia de los
dos archivos nuevos. No sustituir el workspace entero ni tocar `infra/c02` ajeno.
APP_KEY, `app.env`, contraseñas, SQL y volúmenes se conservan sin abrirlos.

Crear **solo tras autorización** `compose.native-camera.yaml` en C02 con:

```yaml
services:
  app:
    image: hydrobox-c02-app:native-camera-648023b
    environment:
      HYDROBOX_CAMERA_LOCAL_ENABLED: "true"
```

Esto evita editar el archivo de secretos. Respaldar la imagen anterior por ID,
conservar tags previos y ejecutar desde C02:

```sh
cd /srv/hydrobox/deploy/workspace/Web/infra/c02
sudo docker compose --env-file images.lock.env --env-file candidate.env \
  -f compose.yaml -f compose.private-api.yaml -f compose.native-camera.yaml build app
sudo docker compose --env-file images.lock.env --env-file candidate.env \
  -f compose.yaml -f compose.private-api.yaml -f compose.native-camera.yaml \
  up -d --no-deps --no-build --force-recreate --wait app
sudo docker compose --env-file images.lock.env --env-file candidate.env \
  -f compose.yaml -f compose.private-api.yaml -f compose.native-camera.yaml \
  exec -T nginx nginx -s reload
```

`--no-deps` mantiene DB y Nginx. Recargar Nginx resuelve de nuevo la dirección
interna de FPM tras recrearlo; no publica puertos nuevos. No ejecutar perfiles
tools ni migraciones. Verificar ready/Core12 y rechazo de una prueba sintética
inválida antes de continuar. Desde entonces la operación de app debe conservar
el tercer Compose; registrarlo para evitar que un mantenimiento revierta el flag.

Consumidor: Desktop4ff14466ce0e5334eec009e68015a2a4a580eb4d. CI de paquete
42873569186 SUCCESS amd64/arm64; CI ecosistema42873569252 debe terminar SUCCESS
antes de aplicar. `.deb` ARM64:29560852bytes, SHA256
`0aa9fb947a8b56d631c7ea9dde208b69ff3180600734e1f5d30f3bbc5de619d6`.
Nueve hashes de su código coinciden con el commit, extraído sin ejecutarlo.

Fuente de cámara ZIP:245165bytes, SHA256
`5288c07eecf7b3e7ac7ee9d98dda6665bf637e9498a0f1be42111ee4571c09a0`.
Instalar su `edge/src/hydrobox_edge` en una release nueva root-owned
`/opt/hydrobox-edge/releases/4ff14466ce0e5334eec009e68015a2a4a580eb4d/src`;
abortar si ya existe. No cambiar el enlace `current` de Core. Respaldar y cambiar
SOLO el source.conf de cámara a esa release (WorkingDirectory y PYTHONPATH).

Conservar todas las líneas actuales de camera.env y añadir solamente:

```dotenv
HYDROBOX_CAMERA_LOCAL_API_BASE_URL=https://hydrobox.tailcf7397.ts.net/api/v1
```

Usar CA del sistema ya verificada; no instalar una CA ni un SDK nuevos. Añadir
SOLO el drop-in api-network.conf revisado, validar unidad, daemon-reload y
reiniciar SOLO hydrobox-camera.service. Rechazar cualquier drift de CorePID,
start-monotonic, rutas o hashes frente al preflight antes de escribir.

Comprobar otra vez que Desktop está cerrado. Instalar su .deb verificado:

```sh
sudo apt-get install --reinstall /home/fkppl/Projects/<bundle-verificado>/hydrobox-desktop_0.1.0+ci_arm64.deb
```

Añadir únicamente a la configuración Desktop existente, preservando modo600 y
propietario, sin exportar ni reescribir otras credenciales:

```dotenv
HYDROBOX_API_LOCAL_CAMERA_DEVICE_KEY=jetson-hydrobox-01
```

`--reinstall` es necesario porque el paquete instalado también tiene versión
0.1.0+ci; verificar hashes de código después, no solo la cadena de versión.
Launcher, SDK, recuperación y Core se conservan. Repetir hashes/PIDs y realizar
la aceptación humana descrita. Si falla, rollback por backups/versiones indicados,
sin reset de contraseña ni migración SQL. El inventario deberá revalidarse si
la actualización ocurre después: esta fotografía no autoriza ignorar cambios.

## Resultado final y paquete de revisión

CI propia4ff1446: Package42873569186 SUCCESS amd64/arm64; Ecosystem42873569252
SUCCESS (21m19s), incluyendo las nueve comprobaciones del harness general y el
nuevo contrato Laravel/Python. No fue necesario repetir esa CI para obtener verde.
Artefacto de evidencia confirma Desktop4ff1446, Web648023b y Mobile196229be.

Paquete local de revisión: `.artifacts/hydrobox-normal-camera-4ff1446.zip`,
29679558bytes, SHA256
`5517e64767237eb4d0eb33afdb8caa76b33ce77e82c24578019b09bca38051b7`.
Contiene .deb, fuente de cámara, cinco PHP, manifiesto, checksums, plan y archivos
aditivos revisables; los .fragment NO reemplazan las configuraciones existentes.
No incluye SDK ni credenciales. Su plan raíz tiene el inventario real; la copia
histórica archivada dentro de camera-source.zip es anterior a ese inventario.

El texto de propuesta anterior precedía a la autorización específica de despliegue.
El resultado ejecutado está al inicio de este documento; no usar este cierre
histórico como indicación de repetir la instalación.
