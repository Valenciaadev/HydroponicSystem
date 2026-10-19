# HydroBox Desktop — empaquetado Linux

Estado: **HD-020 / PUBLICADO Y VERIFICADO EN CI**. Este documento describe el
paquete; no acredita todavía una instalación física Jetson.

## Formato y targets

El formato primario es un paquete Debian `.deb` nativo por arquitectura:

- `desktop` / `amd64`: Ubuntu 22.04, Python 3.10 y dependencias Python privadas
  instaladas dentro del paquete;
- `jetson` / `arm64`: Ubuntu compatible con Python 3.10–<3.12, dependencias
  comunes privadas y PyQt/NumPy/Matplotlib provistos por el sistema. El runner
  ARM64 no confirma compatibilidad con una versión real de JetPack.

TZ-01 fija `pytz==2026.5` (IANA 2026e) en las dependencias comunes privadas de
ambos perfiles. Es Python/datos puros, no un reemplazo de Qt/NumPy de apt;
el descriptor Jetson ya no depende de `python3-tz`. El launcher da prioridad
al vendor, y ambos jobs comprueban el origen importado y conversiones civiles.
TZ-01 publicado con 34e3bf9: 38284259117 SUCCESS ambos jobs, primer intento.
TZ-02 también está publicada (`1e526d8`/`3cfc6a6`, CI38292151664 ambos SUCCESS).
Ver
`DESKTOP_TIMEZONE_DATA.md` para calendarios existentes y hora del OS.

El paquete Jetson debe construirse nativamente en ARM64. AppImage queda
pospuesto hasta validar Qt y la plataforma real; mantener dos formatos ahora
duplicaría la matriz sin evidencia operativa.
Desktop no incluye OpenCV ni captura de cámara: media pertenece al proceso
Edge separado. Añadir un receptor WHEP no autoriza abrir un dispositivo local.

HD-022 añade receiver nativo **opcional** y UI local, manteniendo Qt5. Manifest
extra empaquetado como documentación, no instalado silenciosamente en el host;
Linux media exige glibc >=2.34. Ver `DESKTOP_CAMERA_RECEIVER.md` antes de habilitar
en Jetson: wheels ARM64 no confirman compatibilidad JetPack real. Descriptor
amd64 ahora declara también GLib, Fontconfig y FreeType, requeridos por Qt.

## Layout instalado

```text
/usr/bin/hydrobox-desktop
/usr/lib/hydrobox-desktop/app/
/usr/lib/hydrobox-desktop/vendor/
/usr/share/applications/hydrobox-desktop.desktop
/usr/share/icons/hicolor/512x512/apps/hydrobox-desktop.png
/usr/share/doc/hydrobox-desktop/desktop.env.example
/usr/share/doc/hydrobox-desktop/camera-receiver.txt
~/.config/hydrobox/desktop.env
~/.local/state/hydrobox/logs/
```

El launcher cambia al directorio inmutable de la aplicación para conservar los
assets relativos existentes, carga las dependencias privadas sin pedir activar
un venv y crea una configuración por usuario con permisos `0600`. Nunca copia un
`.env` real ni incluye credenciales.

## Construcción

En un host Linux limpio con `python3`, `pip` y `dpkg-deb`:

```bash
./packaging/linux/build-deb.sh --version 1.0.0 --profile desktop
```

Para Jetson, únicamente en ARM64:

```bash
./packaging/linux/build-deb.sh --version 1.0.0 --profile jetson --arch arm64
```

El modo `--test-package` omite dependencias únicamente para probar layout,
instalación, upgrade y desinstalación en un contenedor aislado. No produce un
artefacto publicable.

La CI Linux construye paquetes completos en runners nativos `amd64` y `arm64`,
valida scripts/desktop entry, inspecciona que no contengan configuración o
componentes físicos, los instala, arranca Qt offscreen y confirma que una
segunda instancia sea rechazada. El runner ARM64 valida Ubuntu y el perfil de
dependencias Jetson, no JetPack ni hardware físico.

## Configuración y operación

Al primer arranque se crea `~/.config/hydrobox/desktop.env`. El operador debe
completar allí la conexión Core y el access code, sin editar `/usr/lib`. Los
logs rotativos se escriben bajo XDG State. Estos comandos no muestran secretos:

```bash
hydrobox-desktop --version
hydrobox-desktop --print-paths
```

Upgrade reemplaza exclusivamente archivos administrados por dpkg; configuración
y logs del usuario se conservan. `dpkg --remove hydrobox-desktop` retira la
aplicación y conserva esos datos. Su eliminación explícita es una operación del
usuario y no forma parte del desinstalador automático.

## Límites

- El paquete Desktop no contiene Edge, firmware, GPIO, serial ni PoolKit.
- Production continúa fail-closed para control físico hasta configurar el
  transporte Edge productivo en su fase autorizada.
- La validación `amd64` no acredita `arm64`, JetPack, cámara, wiring ni hardware.
- La publicación en un repositorio APT, firma de paquetes y actualización
  remota pertenecen a deployment/release y requieren autorización posterior.
