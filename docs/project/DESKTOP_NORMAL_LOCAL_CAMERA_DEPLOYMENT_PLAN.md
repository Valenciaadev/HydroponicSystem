# Plan de actualización: cámara local en el login normal

Candidato2026-11-10, NO ejecutado. Implementación autorizada solo localmente;
este documento no autoriza despliegue. Revisar CI y comandos concretos del
inventario actual antes de modificar VM o Jetson. No instalar la plantilla
network.conf.example por existir en Git.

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

El paquete y comandos finales aún deben incorporar SHA/hashes/rutas del inventario
real y aprobación de despliegue. Ningún comando de este plan fue ejecutado.
