# Receptor Desktop en Jetson — candidato de preparación

2026-11-09. Cliente c47fcca y receptor opcional ya instalados por el operador;
configuración API/local, GUI y captura física aún pendientes. Los comandos de
instalación de abajo se conservan como referencia, no para repetirlos en ese
entorno ya creado. Estado exacto de paquetes/candidatos y CI en CURRENT_STATE.

## Entorno recibido

Orin Nano8GB, Ubuntu22.04 ARM64/L4T36.4.7; Python3.10.12, glibc2.35 y
GStreamer1.20.3. Usuario gráfico fkppl UID/GID1000, ya miembro de dialout, video,
render, i2c y gpio, entre otros. Estos grupos no autorizan abrir dispositivos ni
reemplazan los roles independientes de Core/cámara. No asignarles UID1000.

La versión menor de Python y glibc satisfacen el perfil declarado del receptor.
El operador instaló los13 wheels offline con hashes y ejecutó el verificador
INSTALADO: status=ok, aarch64/Python3.10.12/glibc2.35/Qt5.15.3 yRGB1280x720
sintético. Esto acredita la carga/decodificación en SU Jetson, no cámara física.
El código y CI ARM64 usan Python3.10/Ubuntu22.04. No cambiar JetPack, Python del
sistema, firmware ni drivers para preparar el receptor.

## Elección operativa mínima

El launcher del paquete ejecuta /usr/bin/python3 y conserva lock/config/logs.
Activar un venv no cambia ese intérprete. Preparar el extra en un venv de usuario
separado y pasar únicamente su site-packages mediante PYTHONPATH al launcher
existente. No instalar con sudo pip ni modificar vendor del .deb. No otro servicio,
API, DB o captura. El venv se reserva para los13 pins de camera-receiver.txt;
PyQt y dependencias básicas siguen procediendo del paquete/sistema.

La aplicación básica sigue funcionando sin el extra. El override de escritorio
será de usuario, mismo ID hydrobox-desktop.desktop; retirarlo recupera el launcher
normal. No cambiar la entrada de /usr/share/applications ni el entorno global.

## Comprobación incluida en el candidato

El candidato incluye verify-camera-runtime.py junto al manifest y una muestra H264
sintética existente en /usr/share/doc/hydrobox-desktop. Exigirá Linux/Python3.10,
glibc>=2.34, todos los pins exactos y cargará el decoder INSTALADO para obtener
RGB1280x720. Solo usa memoria y archivos instalados; no abre cámara, red, IPC,
serial, SQLite ni interfaz gráfica. El resultado no equivale a permiso de cámara,
visualización física, relay o aceptación de Jetson.

La prueba se incorpora a CI AMD64/ARM64 con /usr/bin/python3, que es el
intérprete real del launcher, y sin importar Edge. Los resultados y bloqueos se
anotarán en CURRENT_STATE. Comandos finales de instalación/rollback después de
verificar el candidato; todavía no ejecutar cambios en Jetson.


## Archivos preparados y evidencia local

- Manifest de13 versiones y lock ARM64 con un SHA256 por wheel, sin cambiar pins.
- Resolución binaria CPython3.10/aarch64, tags compatibles con glibc2.35 y grafo
  completo de dependencias contrastados con METADATA;47,121,800bytes descargados.
- Relectura de los13 wheels SIN red con --require-hashes: PASS.
- Paquete de prueba extraído en Ubuntu22.04/Python3.10.12/glibc2.35 AMD64:
  chequeo del decoder instalado PASS1280x720, sin Edge. Casos sin extra y pin
  incorrecto devuelven2; con extra devuelve0. Hook de auditoría niega sockets,
  SQLite, dispositivos y subprocesos salvo /sbin/ldconfig -p, consulta de solo
  lectura que ctypes/ifaddr usa al resolver libc. No se ejecuta ldconfig sin -p.
-39 guards de empaquetado PASS. CI propia ARM64/AMD64 y resultado real de Jetson
  se registran en CURRENT_STATE. Resolver un wheel ARM en Windows no es ejecutarlo.

## Procedimiento propuesto para revisión — todavía NO ejecutado en Jetson

Usar un paquete cuyo SHA, arquitectura, checksum y CI estén registrados. El
candidato anterior3bda6af no contiene este nuevo verificador ni el lock; no
copiar estos comandos sobre ese .deb esperando que existan. El nombre0.1.0+ci
por sí solo no identifica la compilación. Obtener el artefacto del nuevo run y
comprobar su checksum antes de instalar; no descargar la rama como si fuera una
release física validada. La CI general anterior tiene fallos externos pendientes.

1. Revisar instalación base y dependencias del .deb ARM64. Si Desktop ya está
   instalado, registrar versión/paquete original para rollback. El venv necesita
   python3-venv; comprobarlo y revisar su instalación apt si falta. No actualizar
   todo JetPack ni ejecutar autoremove. No sustituir /usr/bin/python3.
2. Después de acordar e instalar el candidato, ejecutar el bloque siguiente como
   fkppl, SIN sudo pip. Reserva un directorio nuevo y privado, sin tocar un venv
   existente. Si falla, conservar diagnóstico y detenerse antes del paso3.

```sh
(
  set -eu
  umask 077
  hb_receiver_venv="$HOME/.local/share/hydrobox/camera-runtime-py310"
  hb_receiver_wheels="$HOME/.cache/hydrobox/camera-wheels-py310-arm64"
  hb_receiver_lock=/usr/share/doc/hydrobox-desktop/camera-receiver-linux-aarch64-py310.lock
  test "$(id -u)" = 1000
  test "$(uname -m)" = aarch64
  test ! -e "$hb_receiver_venv"
  test -f "$hb_receiver_lock"
  /usr/bin/python3 -c 'import sys; assert sys.version_info[:2] == (3, 10)'
  install -d -m 700 "$HOME/.local/share/hydrobox" "$hb_receiver_wheels"
  /usr/bin/python3 -m venv --system-site-packages "$hb_receiver_venv"
  "$hb_receiver_venv/bin/python" -c 'import sys; assert sys.prefix != sys.base_prefix'
  "$hb_receiver_venv/bin/python" -m pip download --only-binary=:all: \
    --require-hashes --dest "$hb_receiver_wheels" -r "$hb_receiver_lock"
  "$hb_receiver_venv/bin/python" -m pip install --ignore-installed \
    --no-index --find-links "$hb_receiver_wheels" --only-binary=:all: \
    --require-hashes -r "$hb_receiver_lock"
  PYTHONPATH="$hb_receiver_venv/lib/python3.10/site-packages:/usr/lib/hydrobox-desktop/vendor" \
    /usr/bin/python3 -B /usr/share/doc/hydrobox-desktop/verify-camera-runtime.py
)
```

El primer pip descarga de PyPI; la instalación posterior usa solo esos wheels
verificados, sin compilar. Alternativamente copiar previamente el wheelhouse
verificado por un canal acordado y omitir únicamente la descarga. El resultado
esperado del chequeo es status=ok, python3.10.12, glibc2.35, aarch64,13 pins e
imagen sintética1280x720. No se requiere ni se debe conectar Nano/cámara para ello.

3. Solo tras obtener ok, preparar la entrada del menú para ESTE usuario. No se
   ejecuta aún la aplicación: primero revisar/guardar la configuración Desktop
   existente, porque puede seleccionar una API o endpoints locales ya configurados.
   El override usa el mismo ID del paquete; no duplica accesos del menú ni cambia
   globalmente PYTHONPATH. Crear únicamente si todavía no existe:

```sh
(
  set -eu
  hb_receiver_entry="$HOME/.local/share/applications/hydrobox-desktop.desktop"
  test "$(id -u)" = 1000
  test "$HOME" = /home/fkppl
  test ! -e "$hb_receiver_entry"
  install -d -m 700 "$HOME/.local/share/applications"
  (umask 077; set -C; cat > "$hb_receiver_entry" <<'DESKTOP'
[Desktop Entry]
Type=Application
Name=HydroBox
Comment=Monitoreo y operación del sistema hidropónico
Exec=env PYTHONPATH=/home/fkppl/.local/share/hydrobox/camera-runtime-py310/lib/python3.10/site-packages /usr/bin/hydrobox-desktop
Icon=hydrobox-desktop
Terminal=false
Categories=Utility;Science;
StartupNotify=true
DESKTOP
  )
)
```

Para lanzamiento explícito posterior, la misma configuración es:

```sh
PYTHONPATH=/home/fkppl/.local/share/hydrobox/camera-runtime-py310/lib/python3.10/site-packages \
  /usr/bin/hydrobox-desktop
```

No usar sudo para Desktop. El launcher mantiene su lock de instancia, config y
logs, y antepone vendor/app al extra opcional. Las dependencias Core/captura y las
cuentas Linux se configuran aparte; no asignarlas al usuario gráfico ni descubrir
sockets/devices automáticamente. La prueba sintética no habilita control físico.

## Rollback y actualizaciones

Cerrar únicamente la interfaz antes de retirar su override; no parar Core/cámara.
Para desactivar el extra basta renombrar la entrada de usuario como copia con un
nombre que no termine en .desktop, después de comprobar que no existe ese backup:

```sh
(
  set -eu
  hb_receiver_entry="$HOME/.local/share/applications/hydrobox-desktop.desktop"
  test -f "$hb_receiver_entry"
  test ! -e "$hb_receiver_entry.camera-backup"
  mv -- "$hb_receiver_entry" "$hb_receiver_entry.camera-backup"
)
```

El acceso del paquete vuelve a usar su entorno normal; el venv y wheels se
conservan para inspección, sin borrar directorios ni credenciales/config/SQLite.
Si se cambian pins, usar otro directorio versionado y repetir la comprobación
antes de cambiar la entrada. No sobrescribir un venv que use Desktop abierto.
Este rollback no revierte el .deb; para eso registrar y revisar el paquete previo
por separado. Ningún comando de este documento se ejecutó en la Jetson.
