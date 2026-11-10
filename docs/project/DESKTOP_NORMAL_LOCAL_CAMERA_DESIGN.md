# Cámara local con sesión API normal: candidato de integración

2026-11-10. Diseño APROBADO para implementación/pruebas locales y pushes ordinarios;
el propietario respondió «Sí, implementar y probar ese diseño». Deploy/red real/
secretos quedan fuera de esa autorización. Implementación por etapas. #27/Desktop,
una captura existente; no Arduino, MQTT, actuadores ni relay.

## Comportamiento aceptado

Vídeo nativo en Desktop/Jetson con login API normal, sin contraseña de recuperación
adicional. El dueño aceptó pausar ESTE visor si el servidor no puede verificar
el permiso y ofrecer recuperación explícita. Sin cambio automático de identidad
ni efecto sobre otros espectadores. Recovery conserva independencia de API.

## Frontera comprobada

Home exige APICameraPlayback y LocalCameraAuthority reconoce solo recuperación.
Los grants WHEP actuales tienen otro audience y exigen relay. La unidad de cámara
está limitada a AF_UNIX. No basta conectar el receptor: no copiar el secreto de
firma del servidor, usar un maestro oculto ni confiar en un booleano de la GUI.

## Propuesta concreta

1. Conservar captura, proceso y socket MEDIA. Añadir handshake explícito2;
   watch1 de recuperación, Core/auth1, MEDIA header1 y decoder compatibles.
2. Cámara verifica SO_PEERCRED y emite nonce32bytes ligado a ESA conexión,
   UID, boot y sitio/dispositivo. Desktop verifica UID del servicio antes de
   usar el desafío. Máximo4 viewers compartidos y pendientes/timeouts acotados.
3. Desktop usa la MISMA APIHumanSession para solicitar
   `POST /api/v1/sites/{site_key}/camera-local/grants`, body cerrado
   `{device_key, challenge}`. Exigir Sanctum, camera:read, usuario/rol/membresía
   activos y familia refresh del token original. Site/device coinciden con la
   configuración Core del servidor; no identificadores elegidos libremente.
4. Laravel Crypt cifra/autentica documento cerrado con purpose/version,
   user/family, site/device, nonce e issued/expires. Reutiliza APP_KEY mediante
   biblioteca existente, sin compartirla con Jetson ni crear otra clave, tabla,
   migration o cuenta. Grant solo en memoria/repr oculto, nunca logs/URL/archivos.
   Validez máxima reutiliza TTL de cámara existente300s y vigencia de familia;
   NO permite cinco minutos sin verificación. Reemitir requiere misma sesión API.
5. Desktop devuelve prueba por el MISMO canal MEDIA2. Cámara consulta por HTTPS
   `POST /api/v1/sites/{site_key}/camera-local/verify`, body cerrado
   `{device_key, challenge, grant}`. Se autentica por prueba cifrada, sin bearer
   humano en cámara ni contraseña de recuperación. Verifica propósito, scope,
   configuración, nonce/expiración y estado actual de usuario/rol/membresía,
   familia y token. Respuesta sin identidad privada: versión, scope local,
   sitio/device y presupuesto relativo<=1000ms. No-store/errores fijos/rate limit.
6. Verificación cada500ms, deadline monotónico desde INICIO de solicitud,
   descontando I/O. Timeout/buffers acotados. Fallo/denegación/vencimiento limpia
   imágenes en máximo1s; nunca prolongar por hora/TTL enviados desde Desktop.
   Auth HTTP y auth Unix de recuperación con límites/propietarios independientes:
   caída del servidor no cierra recovery/Core ni captura requerida por otros.
7. Nonce de un uso, válido solo en su conexión y retirado al EOF/reinicio.
   Logout/cambio de cuenta limpia solo ese canal/RGB y descarta resultados tardíos.
   Una prueba no sirve en otro canal, UID, sitio, device o boot.
8. Home usa local solo con configuración explícita. Fuera de Jetson conserva
   reproductor remoto; no fallback silencioso tras fallo. Recuperación requiere
   acción humana que drena la sesión API y abre la entrada ya existente.

## Despliegue separado

Backend local opt-in, deshabilitado por defecto, sin exigir relay. No leer ni
copiar APP_KEY/credenciales. Cámara requeriría HTTPS saliente solo al origen API
explícito, con TLS verificado/sin redirects. Preparar drop-in AF_INET/AF_INET6
específico, sin instalarlo durante desarrollo. Core conserva AF_UNIX y no se
reinicia. Mantener SDK, password, SQLite y DeviceAllow. Revisar plan/rollback
concreto antes de intervención real; este diseño no autoriza por sí solo deploy.

## Orden y pruebas

Proveedor Web primero: permisos/nonce/expiración/revocación/refresh/logout por
familia, malformados y ausencia de filtraciones, en DB temporal. No crear filas
WHEP ni demanda remota. Publicar/verificar antes de fijar consumidor. Después
MEDIA2/HTTPS/receptor: peer/boot/replay/límites/cancelación/fallo API aislado,
compat watch1 y header1. Finalmente Home/lifecycle y E2E Linux sintético, seguido
del plan de despliegue y aceptación física. No marcar #27/A10/A15 completos.

No volver a pedir aprobación de implementación local de este mismo diseño.
