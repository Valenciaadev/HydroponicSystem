# Jetson: candidato de servicio Edge para recuperación local

Fecha: 2026-11-09. Perfil Core instalado y activo en Jetson, con transportes
deshabilitados; contraseña local establecida y verificada por status IPC. Desktop
API/local configurado con copia; prueba gráfica pendiente de nueva sesión Ubuntu
para cargar el grupo lector. Cámara no activada.
El resto del documento conserva la receta y límites del candidato revisado.

## Resultado y límite del perfil

Se incorpora `hydrobox-edge --run-local-recovery` al CLI existente. Reutiliza el
mismo runtime, escritor SQLite, lock de instancia, canal administrativo sudo y
lector local. No crea otro backend, proceso auxiliar, identidad Web o esquema.
Es un perfil temporal del futuro `hydrobox-edge.service`, no un segundo Core.

Antes de abrir SQLite exige Linux, usuario de servicio no root distinto de los
lectores, ambos endpoints explícitos, base `edge.sqlite3` dentro del state-dir y
serial/MQTT/API deshabilitados. Rechaza fakes y selección física. Camera-auth
puede añadirse explícitamente con un UID de cámara distinto del Core y lectores;
no abre captura ni concede control físico. Se mantiene `development` explícito: las exigencias de producción
no se relajan y siguen requiriendo serial real. El `--run` anterior no cambia.

No produce valores simulados, abre USB, despacha órdenes ni conecta al servidor.
Permite preparar/aprovisionar la credencial de recuperación y leer la proyección
local existente. Sin enlace físico las seis variables se muestran sin evidencia
viva. No realiza retención ni sincronización en este perfil. Esto NO acredita
operación offline del cultivo ni cámara, y no debe presentarse como tal.

Desktop continúa con el login API normal ya comprobado por el propietario. No
reemplazarlo por recuperación ni configurar un fallback de contraseña Web.

## Archivos candidatos

En `edge/deploy/local-recovery/`:

- `hydrobox-edge.service`: plantilla del único Core, sin dependencia de red,
  `Restart=on-failure`, límite de tres arranques/minuto y apagado SIGTERM.
- `hydrobox-edge.sysusers.conf`: propone `hydrobox-edge` sin shell y grupo
  `hydrobox-local`. Linux asignaría UID/GID; no fijar números ni ejecutarlo aún.
- `edge-recovery.env.example`: inventario sin secretos; el UID lector es un
  placeholder que falla hasta sustituirlo por el usuario gráfico inventariado.
- `camera-auth.conf`: drop-in opcional del mismo Core que administra el directorio
  auth separado, con modo0750. Requiere además las dos variables comentadas y el
  UID de cámara revisado. No instalarlo como una unidad independiente.
- `camera-local.env.example`: configuración del nuevo arranque local de cámara;
  todavía requiere perfil/dispositivo/roles y revisión física. Ver
  [perfil local de cámara](DESKTOP_CAMERA_LOCAL_RUN_PROFILE.md).

La plantilla no incluye instalador, enable automático, contraseña por defecto ni
tokens API. No ejecutar los ejemplos como si ya fueran configuración real.

## Carpetas, permisos y aislamiento

| Ruta propuesta | Propietario / modo | Uso |
| --- | --- | --- |
| `/opt/hydrobox-edge/releases/<SHA>/` | root, sin escritura del servicio | Copia verificada de `edge/`, con `src/` y lock |
| `/opt/hydrobox-edge/current` | enlace administrado por root | Release elegida, nunca un checkout modificable por Desktop |
| `/opt/hydrobox-edge/venv` | root, sin escritura del servicio | CPython 3.10 y dependencias del lock existente, aislado del SDK de cámara |
| `/etc/hydrobox/edge.env` | root:root, 0600 | Variables cargadas por systemd; sin contraseña de recuperación |
| `/var/lib/hydrobox-edge` | servicio, 0700 | Único SQLite de Edge, lock y archivos auxiliares 0600 |
| `/run/hydrobox-edge-admin/private` | servicio:hydrobox-local, 0700 | Socket administrativo 0600, cliente root mediante sudo |
| `/run/hydrobox-edge-read` | servicio:hydrobox-local, 0750 | Socket lector 0660; allowlist UID y autenticación siguen obligatorios |

El grupo primario del servicio conserva el grupo lector del socket; no se usa SGID, incompatible con RestrictSUIDSGID. El
usuario gráfico necesitaría pertenecer al grupo lector tras revisión explícita;
ese grupo nunca concede acceso al directorio SQLite ni al administrativo.
El UID del servicio NO puede ser fkppl/1000. No usar `DynamicUser`: Desktop
comprueba el UID estable del servidor y lo necesita también tras reinicios.

El unit limita direcciones a AF_UNIX, oculta dispositivos y HOME, deja capacidades
vacías y protege el filesystem salvo state/runtime. No concede dialout, video,
GPIO o Docker. No abre puertos TCP/UDP. No modifica el runtime de cámara existente.

`StateDirectory` administra el directorio privado persistente. `RuntimeDirectory`
administra ambos directorios efímeros y su retirada al parar el servicio; los comandos
`ExecStartPre` crean el subdirectorio administrativo privado y ajustan el lector
como usuario del servicio. systemd restaura el modo del directorio administrado
entre comandos; por eso el endpoint administrativo usa un subdirectorio0700. El proceso sigue rechazando padres inseguros y sockets preexistentes:
no añadir un `rm *.sock` ni relajar el IPC. La limpieza/recreación real por PID1
después de un cierre brusco sigue pendiente de prueba en Jetson. Nunca mezclar
estos directorios administrados con el runtime de otro servicio.

## Secuencia antes de instalar en Jetson

1. Revisar este candidato, el SHA publicado y su CI. Inventariar solo existencia
   de cuentas/grupos/rutas/unidades, sin leer secretos ni abrir dispositivos.
2. Preparar el bundle Edge con manifiesto, lock y release exactos. No está dentro
   del `.deb` Desktop: un git pull o reinstalar ese paquete no instala Edge.
3. Instalar dependencias desde el lock con hashes en un venv Core separado, sin
   `--system-site-packages`. Copiar `src` root-owned y comprobar imports/versión.
   No instalar todavía captura, PyQt, MariaDB cliente ni herramientas de placa.
4. Resolver usuarios/grupo, rutas y UID lector; revisar configuración final y
   rollback. Conservar cualquier estado previo antes de crear/abrir una base.
5. Tras activar únicamente este perfil, el propietario establece su contraseña
   local mediante el CLI sudo existente en una terminal propia. No enviarla por
   chat, argumentos, variables de entorno o archivos; no reutilizar la de Web.
6. Solo después configurar el endpoint/UID en Desktop, preservando su API y el
   launcher con SDK. Probar login explícito local, lecturas sin falsos valores,
   cierre de UI, reinicio ordenado y vuelta al login API.
7. Cámara y cultivo continúan separados y pendientes. Activación física requiere
   perfil/inventario/firmware y su propia prueba; no cambiar `disabled` a `fake`
   ni a `pyserial` en este perfil para simular que se completó.

Rollback: retirar únicamente el acceso local de Desktop restaurando su copia de
configuración, y parar/deshabilitar esta preparación cuando se haya confirmado
que no atiende un cultivo real. Conservar state/credencial/logs y release anterior.
No borrar SQLite ni ejecutar dos servicios sobre el mismo state-dir. Cuando se
integre operación física será un cambio del mismo Core, nunca dejar ambos activos.

## Evidencia y pendientes

La prueba de proceso usa el CLI real con UIDs distintos en Linux, scrypt real,
SQLite temporal y el cliente real de Desktop. Verifica provisión exclusivamente
por el canal root, ausencia de lector antes de provisionar, lectura sin valores
vivos, falta de scope de control, rechazo de un segundo owner, cierre SIGTERM,
persistencia de la generación y rechazo de la sesión antigua tras reinicio.

La comprobación systemd usa Ubuntu 22.04/systemd 249 dentro de contenedor:
sysusers se aplica SOLO bajo `--root` temporal. Se crean directorios de fixture y
se ejecutan install/chmod reales bajo el UID de servicio para verificar sus modos.
`systemd-analyze verify`
en esa versión no admite `--root`; se valida una copia del unit sustituyendo
únicamente la ruta del intérprete por un stub temporal, que no se ejecuta.
No se prueba PID1, sandbox efectivo, enable, arranque real ni reboot de Jetson.

Regresión final: 1134 pruebas enumeradas en cada plataforma; Windows PASS166.996s
con118 skips, Linux nativo PASS71.610s con11 skips. Siete focales Linux finales
PASS7.108s incluyen las comprobaciones de CLI/UID/credencial y systemd. El primer
harness Linux carecía de dependencias/rutas y falló; no se contabiliza como verde.
No se ejecutó aún la CI del nuevo commit ni una instalación de Edge en Jetson.

Resultados exactos y fallos de entorno se registran en CURRENT_STATE. A13–A18
siguen pendientes de aceptación física; A19–A21 permanecen después de Desktop.
