# Actualización correctiva de Desktop y cámara — 2026-11-11

Alcance de la tarea del dueño: corregir modal fugaz de logout y cortes de cámara
en la instalación existente. Son fases separadas y con rollback propio. No
actualizar Core, SQLite, SDK, credenciales ni permisos de hardware por comodidad.

## Fase 1: Desktop / logout

El dueño confirmó HydroBox cerrada. Instalar el DEB ARM64 de f97e2ca después de
comprobar SHA y CI Package42974329811/Ecosystem42974329821 SUCCESS.
Paquete SHA256 `58c22f34fbf64e6710c3620890ab9593ac5a86d69ce9e9dbe3111caebbe619da`.
Rollback: DEB5a74 SHA256
`b332d28c5c1d6ce47781b6d341ab8a5f050ba6d7538203099413d3eca1d28d78`.

Helper revisable del workspace `.artifacts/install-desktop-logout-f97e2ca.py`:

- Preflight de ARM64/dpkg, proceso UI cerrado (incluye launcher con main.py
  relativo), hashes de ambos paquetes y Depends idénticos; sin descargas APT/pip.
- Extraer paquetes a temporal y cotejar TODOS los archivos viejos instalados.
  Restringir destinos nuevos a rutas de la app, documentación/launcher/iconos.
- Verificar opt-in V4 ausente/0. El paquete contiene la candidata, pero no cambia
  configuración ni activa su proveedor o esa UI en la Jetson.
- Guardar copia rollback y resultado privado en
  `/root/hydrobox-desktop-logout-20261111-f97e2ca` antes de dpkg.
- Instalar; cotejar archivos nuevos, dpkg audit y SDK sintético. PID/inicio/restarts
  de Core/cámara, source.conf, configuraciones y hashes SDK deben quedar idénticos.
- Si falla, reinstalar el DEB anterior y conservar el diagnóstico privado.

El ZIP se copia primero a staging root protegido y se comprueba su hash antes
de extraer sus tres miembros permitidos (apply.py/new.deb/rollback.deb). No
ejecutar código mutable desde Projects con privilegios. No repetir helper si
ya existe el backup: inspeccionar su resultado antes de decidir otra acción.

Aceptación: abrir desde menú, login normal, logout y reentrada; no modal antiguo
fugaz. Un cierre lento puede mostrar solo el aviso de operaciones pendientes.
No afirmar aceptación humana por el test Qt o por dpkg.

Resultado: f97 instalado y973archivos verificados; SDK sintético PASS,
servicios/configuración intactos. El dueño confirmó el11nov que el modal fugaz
ya no aparece. No repetir el instalador: existe checkpoint privado de resultado.

## Fase 2: fuente de cámara / renovación

937bc4e corrige el handoff atómico de lease. Se comprobó su CI propia antes de
aplicar el overlay de la fuente instalada5a74 que cambia SOLO
`hydrobox_edge/camera/unix_local_media.py`; conservar los otros112 archivos.
No sustituir todo Edge por HEAD: Core sigue en905. Registrar manifest completo,
preimágenes/hashes y source.conf; crear release propio y rollback al anterior.
Reiniciar únicamente cámara, conservando DeviceAllow y config/SDK. Core no debe
reiniciarse. La UI recuperará el mismo permiso/sesión cuando corresponda.

Probar login normal y recuperación durante varios minutos sin trazador, observar
LED y continuidad. Si persisten cortes por vencimiento/timeout real, medirlos
antes de cambiar límites. El fix no elimina la revocación ni amplía permisos.
HomeV4 conserva un fallo de integración sintética pendiente y sigue desactivada.

## Fase 3: dispositivo listo al arrancar

Es otro cambio persistente, aprobado y aplicado por separado. Regla udev específica + unidad de
dispositivo y activación separada según DESKTOP_LOCAL_CAMERA_SERVICE_PLAN.md.
No instalarlo incidentalmente con estas correcciones de fuente/paquete; preparar
su render privado y revisar ese alcance antes de modificar activación/udev.
Reinicio de Ubuntu y desconexión/reconexión física requieren coordinación.

Preparación11nov completada inicialmente en la propia Jetson, sin instalación: dos archivos
privados renderizados y systemd249 verify PASS en
`/root/hydrobox-camera-device-ready-prep-20261111`. Alcance después aprobado:
instalar solo regla/drop-in exactos, retirar solo enable de cámara en
multi-user.target sin --now, recargar reglas/definiciones, emitir change solo
en el nodo comprobado y reiniciar solo cámara una vez. Core y su SQLite,
credenciales, SDK y DeviceAllow deben permanecer idénticos. Rollback documentado
en DESKTOP_LOCAL_CAMERA_SERVICE_PLAN.md; no reiniciar Ubuntu automáticamente.

Resultado11nov: fase2 aplicada con CI937 verde,113archivos verificados y Core
intacto. Fase3 aprobada y aplicada, checkpoint v4 complete/passed; mismo
DeviceAllow y ocho guardas PASS. Los intentos previos ejecutaron rollback y
quedan registrados. La aceptación de estabilidad sigue ABIERTA: el dueño aún
reporta cortes/LED; no atribuir resolución por el estado active de los servicios.

## Fase 2b: candidato de retiro TLS, pendiente

Commit0b064f456bdd0e406b69d0870f1c4c41788fd319; comprobar Package42985304255
y Ecosystem42985304145 SUCCESS para ese SHA antes de aplicar. El builder local
`.artifacts/build-camera-tls-0b064f4.py` bloquea el ZIP aplicable mientras no exista
el recibo CI exacto. No actualizar Desktop/Core al instalar esta corrección.

Overlay de113archivos de937-camera-handoff, cambia exclusivamente
`hydrobox_edge/camera/https_local_verifier.py`; mantiene el handoff ya instalado.
Helper revisado SHA256
`7d6c6adc657612a6eac1361e967095b6f6a8aacbb74e7e86679aed5f4957e664`.
Exige preimágenes completas, root ownership, Core798/cámara9610 y source.conf
exacto antes de mutar. Pin/hash del ZIP completo y staging root privado antes
de ejecutar, como en fase2; no ejecutar Projects con privilegios.

Backup futuro `/root/hydrobox-camera-tls-20261111-0b064f4`; abortar antes de
repetir si existe. Solo source.conf a release nuevo y restart de cámara. Comprobar
113hashes, Core sin restart, mismos permisos, SDK/config/Desktop y los archivos
udev/device-ready idénticos, enable de cámara aún retirado. Error restaura
source.conf y reinicia solo cámara, guardando resultado privado. No alterar
las contraseñas, SQLite ni los límites de autorización250ms/1000ms.

Después observar login normal y recuperación sin trazador durante varios
minutos. El dueño debe confirmar LED/vídeo; un estado active no basta. Boot y
hotplug permanecen pruebas independientes. Plan aún no aplicado al guardar esto.
