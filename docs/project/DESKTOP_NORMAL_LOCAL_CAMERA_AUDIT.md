# Cámara local en el acceso normal de Desktop — #27

2026-11-10. Requisito confirmado por el propietario; auditoría de código,
todavía sin implementación del enlace de autorización ni despliegue de este flujo.

## Comportamiento solicitado

En Desktop instalado en la Jetson, la interfaz normal debe reproducir mediante
el canal nativo local, además de ofrecerlo en recuperación. El acceso normal
conserva su usuario API y no pide la contraseña maestra de recuperación para
ver la cámara. El servicio independiente de cámara mantiene la propiedad única
del dispositivo y comparte captura cuando existan espectadores remotos.

Web/Mobile usan la API para autenticar y autorizar la reproducción remota;
el vídeo viaja por su transporte de medios, no dentro de respuestas JSON.
Cerrar Desktop o su sesión retira solo su reproducción, sin detener Edge ni
otros espectadores. No abrir V4L2 desde la GUI ni crear otra captura/backend.

## Fronteras comprobadas

- `views/api_application.py::_open_home` crea hoy APICameraPlayback únicamente
  con relay_origin explícito. Sin relay no compone cámara para Home.
- `views/api_home.py::HomeAPIPorts.validate` exige APICameraPlayback y la MISMA
  sesión API humana. No acepta LocalCameraPlayback como sustitución directa.
- `controllers/local_camera_playback.py` recibe tickets desde LocalReadController.
  `LocalCameraAuthority` los liga a la sesión ORIGINAL de recuperación, su canal,
  UID y alcance; no conoce ni valida una identidad API.
- El MEDIA Unix, el decodificador PyAV/Qt y la captura independiente ya existen.
  El dueño aceptó vídeo físico y reconexión en recuperación; esa evidencia no
  demuestra autorización ni reproducción en el login normal.

## Trabajo necesario, antes de conectar Home

Diseñar y validar la acreditación de una sesión API autorizada hacia un permiso
local de cámara, acotado al sitio/dispositivo, usuario y sesión originales. No
aceptar un booleano de la GUI, la sola pertenencia a un grupo Linux, otra cuenta
o un token de recuperación inventado. Conservar `camera:read`, la expiración,
la revocación, limpieza tras logout/cambio de cuenta y rechazo de respuestas
tardías. No cambiar la contraseña ni ampliar las capacidades de recuperación.

Después adaptar los puertos de reproducción y Home para reutilizar receptor
local y captura únicos. Probar cuentas sin permiso, sitio incorrecto, cambio de
sesión, caída de cámara/servidor, cierre y convivencia con otros espectadores.
Concretar primero la política durante desconexión y el contrato de acreditación;
esta auditoría no inventa nuevos TTL, endpoints, secretos ni esquemas IPC.

Este requisito permanece dentro de #27 y del bloque Desktop; A19–A21 siguen
después. No se declara implementado por corregir la pantalla provisional.
