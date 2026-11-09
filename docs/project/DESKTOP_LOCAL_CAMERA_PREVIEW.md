# Vista de cámara en recuperación local

Preparada y verificada aisladamente el 2026-11-08. Selección opt-in, sin configurar
la Jetson ni activar Core, cámara física o transporte productivo. #27 sigue abierta.

## Integración

`LocalReadConfig` acepta opcionalmente socket y UID de cámara. El par debe estar
completo y ser distinto del endpoint y UID de Core. Sin él permanece IPC2, sin
reproducción. Con él se selecciona IPC3 explícitamente; el servidor aún debe
componerse con su autoridad de cámara. No hay detección automática ni downgrade.
La plantilla instalada documenta los cuatro ajustes sin credenciales reales.

`LocalReadController` pide tickets usando su único slot de lectura/control y el
cliente de la sesión original. No recoge otra contraseña. Las respuestas tardías
tras cerrar o cambiar de generación no admiten un receptor. Busy no termina la
sesión: la vista reintenta automáticamente con un ticket fresco después de un
segundo. Un error de la sesión humana sí requiere volver a autenticarse; no se
repite una contraseña antigua ni se restaura una sesión terminada.

`LocalCameraPlayback` pertenece al mismo controlador. La vista visible y una
sesión con scope de cámara admiten un único receptor. Un timer Qt de50ms consume
como máximo un RGB; no hay señal encolada por cada cuadro, otra captura, login,
DB o proceso. Al fallar el stream se retira su worker antes de admitir otro. Una
caída del canal de permisos de cámara puede recuperarse manteniendo el login de
lectura si Core conserva esa misma sesión.

El decoder de esta vista retira el RGB100ms antes del deadline original, reservando
dos periodos de poll. Se vuelve a comprobar la validez después de copiar/escalar
en Qt y antes de pintar. No se suma TTL ni se prolonga una imagen por renovar el
permiso sin un cuadro nuevo. La cota visual requiere que el event loop pueda
progresar: no constituye garantía de tiempo real bajo bloqueo del SO/Qt. La
aceptación física y bajo carga de Jetson continúa pendiente.

## Cierre y presentación

El diálogo muestra la tabla de sensores/actuadores y, solo si está configurada,
la cámara a su lado. El pixmap no impone tamaño a la ventana. Al pausar o cerrar
se borra la copia visible de inmediato. Stop invalida el mailbox y despierta el
socket; un `BackgroundCall` espera el worker y su codec fuera de Qt. Main consulta
ese pendiente antes de retirar objetos o terminar. La limpieza de cámara no
ocupa el slot de lecturas/control: los sensores continúan respondiendo.

Cerrar la vista no envía OFF ni órdenes al cultivo, no termina la captura y no
modifica espectadores Web/Mobile. Un fallo del decoder/conexión no cierra la
sesión humana de lectura. No se han añadido botones de actualización de cámara.

## Evidencia y límites

- 210 regresiones focales Windows (una omitida por Linux) y Linux, más22 casos
  finales de vista/expiración en ambas plataformas tras el último gate de pintura.
- Cuatro casos nativos Linux con Core y cámara de otro UID, Unix real y PyAV.
  El nuevo caso abre el diálogo Qt, muestra H264 sintético, corta permisos,
  comprueba que desaparece la imagen en menos de1s, reinicia solo ese canal y
  recupera vídeo automáticamente sin otro login. Cerrar preserva el proceso de
  cámara, otra sesión humana y colas físicas vacías.
- Main espera una limpieza nativa retenida deliberadamente; ticket tardío no
  abre otro receiver; cleanup no bloquea sensores; expiración durante trabajo Qt
  no pinta una copia tardía. Scope/config incompletos no abren cámara.
- Captura offscreen revisada a125%: tabla y cámara caben en1040×740 lógicos sin
  solaparse. Se cargó Segoe UI solo en el script de render porque el entorno
  offscreen inicialmente no dibujaba fuentes; no se cambió la tipografía del app.

Los fixtures usan sockets/SQLite temporales y vídeo sintético, sin red ni devices.
Los tiempos, manifiestos, fallos corregidos y CI propia están en CURRENT_STATE.
No se volvió a ejecutar todo Edge por añadir un caso opcional y UI: sus1095 casos
anteriores siguen como evidencia histórica y el módulo nativo actualizado sí se
ejecutó. El workflow Linux prueba la vista en AMD64/ARM64; el resultado remoto
de esta unidad debe verificarse después de publicarla.

## Siguiente

Componer autoridad y sockets en los procesos Core/cámara existentes mediante
configuración explícita, probar arranque/cierre y fallo remoto con esos procesos,
y validar en Jetson. La cámara física, red institucional, permisos Linux reales,
inventario Nano/sensores y calibración siguen pendientes de datos del operador.
