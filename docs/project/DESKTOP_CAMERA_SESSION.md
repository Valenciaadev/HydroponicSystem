# Cámara Desktop — sesión API humana, primer módulo

2026-10-10 — HD-022 / #27. DEC-080 Accepted. **Implementado localmente como
módulo; NO integrado a UI ni receptor WHEP.** Mantiene Core login y perfiles
sin cambios. No es una declaración de streaming operativo.

Seguimiento: el módulo siguiente **ya conecta UI + receptor nativo local**,
sin modificar el login Core. Estado/evidencia vigentes en
`DESKTOP_CAMERA_RECEIVER.md`; los apartados siguientes conservan el alcance
histórico del primer módulo publicado hasta `d697c7d`.

## Fronteras implementadas

- `config/camera_api.py`: configuración explícita de base `/api/v1`, sitio y
  origen HTTPS de relay autorizado por el operador. Sin los tres valores, no
  se habilita; no carga archivos de entorno por su cuenta.
- `services/camera_api.py`: token/refresh/logout, `me`, create/close del contrato
  publicado. TLS/CA/hostname obligatorios; sin redirecciones ni proxy heredado;
  timeout de socket 8 s, respuesta máxima 64 KiB y deadline de lectura 15 s
  comprobado entre reads (puede transcurrir un read adicional de hasta 8 s).
  Errores públicos fijos, sin texto del servidor ni excepciones crudas.
- `services/camera_session.py`: sesión en memoria, una operación de red a la
  vez, refresh rotatorio y revalidación de permisos. UUID API nunca procede de
  Core. Las respuestas tardías se descartan mediante generación y se solicita
  cierre/revocación de sus recursos. Create conserva su Idempotency-Key tras
  timeout para el reintento explícito; no reproduce automáticamente refresh.

Solo se aceptan cuentas API activas administrator/operator, `profile:read`,
`camera:read` y membresía del sitio configurado. Grant HTTPS debe pertenecer al
relay esperado y a la ruta WHEP del sitio/session_uuid recibido. El bearer de
API es distinto del grant media; ninguno va en URL. Una respuesta 201 y estado
`requested` no demuestran frames ni estado LIVE.

La API actual **no tiene endpoint renew de cámara**. Renovar consiste en cerrar
y crear otra sesión autorizada, no inventar una operación adicional. El refresh
humano solo renueva autorización API, no prolonga el TTL de media.

## Uso futuro y ownership UI

No configurar credenciales reales todavía. Los únicos nombres nuevos son:

```dotenv
HYDROBOX_CAMERA_API_BASE_URL=https://<api-host>/api/v1
HYDROBOX_CAMERA_SITE_KEY=<site-key>
HYDROBOX_CAMERA_RELAY_ORIGIN=https://<relay-host>
```

Son ejemplos de nombres, no configuración válida/desplegada. La futura UI
deberá obtener estos valores del entorno ya cargado, mostrar API/identidad/sitio
separados y pedir email/password explícitos sin persistencia. Este módulo no
está importado por main/Home/Summary y no modifica la configuración local.

`sign_in` y `open_camera` deben ejecutarse en worker, nunca hilo Qt. En salida,
`invalidate()` desprende estado local inmediatamente y devuelve CleanupTicket;
`cleanup(ticket)` se ejecuta en worker. Un timer UI llamará `expire_if_due()` y
detendrá media antes de cleanup. La entrega Qt también deberá comprobar que el
owner/generación siguen vigentes: el módulo por sí solo no administra widgets.
Reparentar un único receptor entre preview/fullscreen; Esc/X/Volver no deben
duplicar peers ni dejar vídeo tras logout. Aún no se implementan esos hooks UI.

El cleanup puede devolver false si la API está caída o el access ya expiró.
No hace refresh para logout ni afirma revocación remota. El servidor mantiene
TTL; una revocación garantizada durante una caída requiere infraestructura, no
un fake cliente. Desprender referencias Python no garantiza borrado forense de
memoria; no se ofrece tal garantía.

El logout v1 actual revoca la familia humana correspondiente y el backend
cierra todas las sesiones de cámara de ese usuario, incluso abiertas desde
otro cliente. Es comportamiento existente de HumanTokenService, no cambio
cross-repo de este módulo; deberá explicarse en la futura UI de desconexión.

## Receptor y dependencias: pendiente, sin upgrade incidental

Se contrastaron las fuentes oficiales el 10 de octubre:

- [PyQtWebEngine 5.15.7](https://pypi.org/project/PyQtWebEngine/5.15.7/)
  publica binding Windows/Linux x86-64, no wheel Linux ARM64.
- [Qt runtime WebEngine 5.15.19](https://pypi.org/project/PyQtWebEngine-Qt5/)
  publica Linux x86-64/macOS; esa release no aporta wheel Windows/ARM64 Linux.
  No inferir soporte, parches o seguridad del motor a partir del binding.
- [aiortc](https://github.com/aiortc/aiortc/blob/main/pyproject.toml) admite Python
  3.10 y separa recepción WebRTC de Qt. Es una alternativa a evaluar, no una
  dependencia añadida ni compatibilidad JetPack confirmada.

Próxima unidad: evaluar un receptor nativo recvonly compatible con Qt5 antes de
cambiar framework. Verificar wheels/versiones/ABI del conjunto completo en
Windows, Linux amd64 y arm64, H.264/VP8, cleanup, TLS y consumo. Si exige migrar
el stack o comprometer aislamiento, presentar el gate arquitectónico.
No se instala WebEngine antiguo ni se habilita un fallback MJPEG/HLS por
silencio. No se abre captura local ni se toca `Firmware/Legacy-Reference`.

Para WHEP futuro: POST/DELETE confinados al origen autorizado, redirects
rechazados, Location adversarial validado antes de enviar el grant, buffers
acotados y sin grabación. Recepción de frames valida LIVE, no HTTP 201.
Relay/TURN, captura/encoder/publicador Jetson, PKI y prueba E2E real siguen
OPS-01/gates; unitarios no los sustituyen.

## Evidencia

39 pruebas nuevas: configuración, HTTPS, límites/deadline, metadatos v1,
permisos, contratos, tokens, idempotencia, expiración y cancelaciones en vuelo.
Una comprueba paths contra OpenAPI del checkout Web: pasa en este workspace;
se marca skip explícito al ejecutar Desktop aislado, no se copia el manifiesto.
Los otros 38 tests son autocontenidos. CI Linux incorpora el módulo en ambos
perfiles; **aún no ejecutada para este corte local**. Suite oficial: **246/246**
Python con fresh Core v7 y cleanup de MariaDB temporal. Focales UI/API **67/67**;
revalidación final API/frontera física **41/41**, compileall, pip check y diff
check correctos. Las pruebas usan datos
sintéticos, no credenciales reales, servidor, relay ni cámara.
