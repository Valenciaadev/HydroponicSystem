# Cámara nativa con login API normal

2026-11-10. Implementación local del diseño aprobado DEC-103. Sin despliegue
en VM/Jetson por esta unidad. Estado de publicaciones/CI y suites finales en
CURRENT_STATE.md. No completa la issue #27 ni la distribución Web/Mobile.

## Componentes reutilizados

Home conserva APIHumanSession, controles, permisos y cierre existentes.
APILocalCameraPlayback pide una prueba para el desafío del canal usando esa
misma sesión; no solicita otra contraseña. APILocalCameraController usa el
LocalCameraReceiver, lector de frames, LocalH264Decoder y propietarios de
limpieza existentes. No abre V4L2, no importa Edge desde la GUI, no usa WHEP
para un visor local y no tiene acceso al SQLite privado de Core.

El proceso de cámara conserva CameraAssembly/CameraRuntime, captura y socket
MEDIA. APILocalAuthority añade exclusivamente presupuestos para visores API.
UnixLocalCameraAuthClient sigue autorizando recovery por su canal original;
las solicitudes HTTPS no comparten su bloqueo ni su conexión. Un fallo API
no revoca recovery ni cierra una captura requerida por otros espectadores.

## Protocolo y aislamiento

El codec canónico sigue en `edge/src/hydrobox_edge/camera/local_media_protocol.py`.
La copia de desarrollo `services/camera_local_protocol.py` es idéntica; el
constructor .deb copia el codec canónico. Header1 binario y watch1 de recovery
no cambian. MEDIA2 añade tres mensajes JSON cerrados, ASCII y acotados a4096bytes:

1. Desktop verifica permisos del endpoint y SO_PEERCRED del servidor, y envía
   `{v:2,op:"challenge"}`.
2. Cámara devuelve boot_id, sitio/dispositivo, nonce aleatorio de32bytes y un
   deadline monotónico de30s. La conexión/UID ya fue admitida por kernel.
3. Desktop pide `/camera-local/grants` usando la sesión normal y devuelve
   `{v:2,op:"watch",challenge,grant}` por ESA conexión. El nonce debe coincidir;
   no se acepta directamente watch2 ni una prueba de otro canal. EOF, cierre o
   reinicio retiran el canal. No hay fallback automático hacia recovery.

El grant opaco de Laravel solo se conserva en memoria. Cámara no recibe bearer
humano, contraseña local, APP_KEY ni un secreto de firma. HTTPS usa origen
explícito, TLS con CA/hostname verificados, sin proxy automático/redirects.
El receptor requiere boot/scope/deadline correctos antes de pedir la prueba.

Verificación API: presupuesto1..1000ms contado desde INICIO de petición, no
desde la respuesta. Renovación a500ms, intercambio completo máximo250ms y
buffers acotados. El presupuesto anterior solo vale hasta su propio deadline.
El decoder y Qt conservan deadline, margen100ms y poll50ms; Qt revalida después
de escalar para no pintar RGB vencido. El TTL máximo300s del grant no permite
300s de uso sin verificación; al expirar se solicita otro en la misma identidad.

## UX y ciclo de vida

La configuración explícita abre vídeo al mostrar Inicio. Ocultar la vista o
desconectar retira solo ese visor. Un resultado tardío no restaura vídeo ni
solapa workers; una nueva intención visible espera la limpieza anterior.
Al caer/revocarse API se limpia el RGB y aparece «Recuperación local», con
reintentos cada2s en la MISMA sesión. Elegir recovery drena la sesión API antes
de abrir su acceso existente y exige la contraseña local al usuario. Nunca se
inicia recovery en silencio. Logout/salir no solicita apagados físicos.

Fuera de este opt-in, Home conserva el reproductor remoto anterior. No combinar
la selección nativa con `HYDROBOX_CAMERA_RELAY_ORIGIN`.

## Configuración no confidencial

Desktop: API base/site existentes + LOCAL_CAMERA_SOCKET/LOCAL_CAMERA_SERVER_UID
del perfil recovery ya instalado + `HYDROBOX_API_LOCAL_CAMERA_DEVICE_KEY`.

Cámara: `HYDROBOX_CAMERA_LOCAL_API_BASE_URL`; CA absoluta opcional mediante
`HYDROBOX_CAMERA_LOCAL_API_CA_FILE`, o trust store del sistema. Requiere preview
local completo y adapter local/whip. No habilita publicación remota ni transport
API/MQTT de Core. La plantilla instalada AF_UNIX sigue igual: todavía necesita
un plan y autorización específicos para permitir HTTPS real.

Backend proveedor: Web648023b, CI42808961717 SUCCESS (backend/frontend), flag
`HYDROBOX_CAMERA_LOCAL_ENABLED=false` por defecto. Sin tablas/migraciones/clave
adicionales. Contrato cerrado en Web/docs/api/LOCAL_CAMERA_GRANTS.md. No activar
ni editar APP_KEY durante la integración.

## Evidencia local y límites

17 pruebas nuevas de adaptador/UI PASS en Windows (2.947s). Tres E2E Linux
Main→MEDIA2 real→H264 sintético→PyAV→Qt PASS (8.369s), incluyendo revocación en
menos de1s, reconexión misma identidad y logout sin OFF. La API de esos E2E es
simulada; no son aceptación física ni conexión con Laravel desplegado.

TLS loopback real: CA/hostname, certificado no confiable, respuesta lenta y
cancelación cubiertos con certificados desechables. Suites finales, skips,
incidentes y artefactos exactos se registran en CURRENT_STATE antes del push.
No atribuir una suite fallida o una CI de otro SHA como éxito del candidato.

Harness adicional `tests.test_api_local_camera_web` opt-in:2PASS1.830s con PHP8.3
y Laravel reales, SQLite exclusivamente en memoria y clave sintética. Prueba
que Desktop acepta el grant cifrado real y que el parser Edge acepta el envelope
real; nonce distinto y logout de familia original se deniegan, segunda familia
permanece válida. Es intercambio por proceso de prueba, no despliegue ni prueba
HTTP/TLS contra producción; HTTPS y MEDIA/Qt se validan en sus E2E separados.
El workflow de ecosistema lo ejecuta contra el SHA proveedor fijado.

Regresiones:2339Desktop Windows PASS482.756s/4skips, Linux PASS506.113s/11skips;
1176Edge finales Windows PASS148.736s/133skips y Linux PASS88.139s/9skips. Skips por
plataforma/opt-in, no cobertura ficticia.57focales finales tras el ajuste de
padding PASS2.980s. Paquete .deb --test-package extraído/importado sin Edge PASS;
no instalación productiva. Render2Home al125% revisado, vídeo y oferta recovery.
La revisión reprodujo y corrigió tracking de writer al cancelar su cierre TLS:
la regresión falla antes y pasa en ambas suites finales. No confundirlo con el
incidente Qt histórico de CI cuya causa sigue sin demostrarse.

Pendiente: CI propia de paquete amd64/arm64 y ecosistema, actualización autorizada
de servidor/Jetson y aceptación humana. No hay Arduino, órdenes, MQTT ni relay
Web/Mobile activados por esta unidad. Mantener A19–A21 después de Desktop.
