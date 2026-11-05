# Integración mínima del preview local — auditoría y diseño preliminar

2026-11-05. Preparación de A15; no contrato publicado ni preview implementado.
Adaptador de captura probado/publicado0177a5f; ver DESKTOP_GSTREAMER_CAPTURE.md.

## Fronteras comprobadas en el código

- LocalRecoveryAccess liga el token a un channel creado por el servidor después
  de validar SO_PEERCRED. Comprueba generación, idle y límite absoluto existentes.
  Logout/EOF/rotación invalidan esa sesión. No se puede copiar el token a otro canal.
- UnixLocalReadServer y clientes usan versiones1/2 cerradas y respuestas de32KiB.
  No contienen media. No insertar imágenes en snapshot ni ampliar silenciosamente
  sus límites. Sensores/control deben conservar disponibilidad si falla cámara.
- CameraRuntime es owner de captura dentro del proceso de cámara aislado. La
  demanda LocalPreview es un port interno, no un mecanismo de autenticación.
  camera_main todavía solo implementa check-config/self-test; no hay captura
  activada por CLI. Las sesiones HTTP centrales no autorizan recuperación local.
- Desktop ya dispone opcionalmente de PyAV y de RGBFrame/LatestFrame en
  services/camera_media.py. Reutilizar esas piezas antes de añadir otro runtime
  de decodificación o cola de imágenes.

## Dirección de integración

Conservar autenticación humana en el Edge existente y la cámara en su proceso
separado. El preview debe solicitarse desde el mismo canal local autenticado;
el servidor revalida sesión/generación al admitir y antes de entregar media.
Ni bearer Web ni password local se entregan al proceso de cámara. Una extensión
explícita/versionada del IPC existente puede transportar peticiones de preview;
las versiones1/2 deben seguir rechazando operaciones/campos media desconocidos.
No otra API HTTP, cuenta de usuario, base de datos o acceso directo a SQLite.

El puente interno hacia el proceso de cámara será privado, autenticado por
identidad del proceso Linux y con endpoint/propietario verificados en ambos
sentidos, reutilizando los validadores Unix existentes. No confiar en UID,
rol, ruta o identidad declarados en un DTO. Solo Edge autorizado consume ese
puente; la UI no lo utiliza para eludir su sesión. Su framing/versionado/límites
exactos se deben fijar y probar antes de implementar, sin asumir otro socket ya
instalado ni copiar credenciales a archivos. Ningún cambio real de permisos.

Cada consumidor conserva como máximo la última AU; espera IDR para iniciar o
resincronizar tras pérdidas y valida tamaño/edad/codec antes de decodificar.
Decodificación y escrituras lentas quedan fuera del loop de comandos y de Qt;
la entrega reutiliza RGBFrame/LatestFrame con dimensiones/memoria acotadas.
Desconexión/cancelación descarta frames pendientes y drena trabajo iniciado.
Salir de Desktop termina solo su demanda local; la demanda remota vigente sigue.

## Comprobaciones de aceptación antes de composición

Sin API/relay/Internet: login local y preview; misma captura para demanda remota
más local; revocación/EOF/rotación durante lectura no entrega frame tardío;
otra conexión/UID no hereda autorización; cliente lento/cámara caída no bloquean
sensores/control; límites de framing, memoria, codec, edad e IDR; reinicio de
cada proceso; ausencia de vídeo/secretos en DB/logs. Primero fuentes sintéticas
Linux/Python3.10 y regresión v1/v2; después Jetson/HIL explícitamente autorizado.
No declarar A15 cerrado por el adaptador ni por este diseño. A17 sigue primero
cuando se resuelva su decisión funcional; A19–A21 permanecen posteriores.
