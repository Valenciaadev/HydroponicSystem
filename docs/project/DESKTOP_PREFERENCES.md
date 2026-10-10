# Preferencias y cuenta propia

Implementado el 2026-10-10. Apariencia y Mi cuenta son dos pestañas, con
guardado separado. Disponible para Administrador y Trabajador autenticados.

## Apariencia

Paletas predefinidas HydroBox, Océano y Grafito; texto 90/100/110/120 % y alto
contraste. QSettings guarda `font_percent`, `contrast` y `palette` en este
equipo. No modifica datos de dominio ni se sincroniza entre aplicaciones.
Una key de paleta inválida vuelve a HydroBox. No hay edición de colores libres.
Warning/danger/success mantienen sus colores; el borde blanco de ventanas se
conserva. El tema se aplica a páginas existentes y a diálogos nuevos, sin
reinicializar Fusion. Guardar muestra progreso y errores de almacenamiento.

## Mi cuenta

ProfileService recibe la sesión del host, no un ID introducido por el usuario.
Solo edita nombre (first_name), correo y teléfono. Los apellidos se conservan,
al igual que rol, estado y contraseña. Teléfono opcional; límites 80/255/20
caracteres. No hay editor de credenciales ni de identidad API Web.

La lectura y escritura se realizan fuera del hilo Qt. La transacción bloquea
la fila y rechaza cuentas inexistentes/inactivas. Un correo duplicado revierte
todos los cambios; el error visible no contiene SQL ni información del otro
usuario. Cambiar correo elimina email_verified_at: no se simula verificación.
El nuevo correo sirve para el siguiente login Core. El nombre visible de la
sesión se actualiza solo tras éxito y si sigue siendo el mismo usuario.
Cerrar/Esc se bloquea mientras se guarda, evitando un resultado ambiguo.
Sin sesión o con fallo de lectura los campos permanecen deshabilitados.

## Evidencia

200/200 Python contra MariaDB temporal; fresh Core v7 y cleanup confirmado.
31/31 focales Windows y Linux offscreen. Tres tests nuevos de repository
prueban ambos roles, rollback por duplicado y revocación por cuenta inactiva;
nueve tests de servicio/UI cubren límites, whitelist pública, ID propio,
idempotencia de tema, persistencia local, errores/reintento y geometría 120 %.
`76f3302` añade wrapping de fechas/lectura y regresión de overflow horizontal
en Inicio al usar fuente muy grande. CI final: `38085836723`.
Compilación, pip check y diff check correctos. No se modificó SQL ni DB local.

Renderer: `scripts/render-visual-review.py <salida> 1080-125 --preferences-only`
y `--worker`. Captura ambos tabs y Home con cada paleta/fuente 120 %, usando
datos sintéticos. Evidencia local fuera de Git en
`../.hydrobox-review-20261010/preferences-windows/` y `preferences-linux/`.
Manifiestos registran tamaño real y DPR; Linux offscreen no es monitor Jetson.

## Alcance de aceptación

DEC-078 completa el alcance funcional de Configuración. DEC-079 registra la
exclusión explícita de 1366×768 y 4K; se aceptan perfiles habituales 1080p
100/125 % y 2K 125/150 % con revisión Windows/Linux reportada por el usuario.
Esto no acredita pruebas físicas realizadas por el agente, nuevo JetPack,
wiring, HIL ni streaming. Hardware/deployment mantienen sus gates.

CI `38085836723` final SUCCESS amd64/arm64; 43/43 UI instalada incluyen
la regresión de fuente grande. Desktop #26 CLOSED / COMPLETED en el alcance
operativo aceptado. Siguiente unidad: HD-022 / Desktop #27.
