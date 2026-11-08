# Autorización local de cámara: contratos y adapters preparados

2026-11-08, #27/DEC-102. Implementación interna opt-in; sin configuración,
listeners de producción, hardware o UI activados. Base modeloa122b13; estado de
su CI y la evidencia final de esta unidad en CURRENT_STATE.md.

## Fronteras

Core mantiene la sesión original de recuperación y su referencia opaca. El
proceso cámara continúa separado (DEC-036): no recibe password, bearer humano,
credencial SQLite ni capacidad de control. El vídeo nunca pasa por este canal.
No API pública, servidor nuevo, DB ni esquema adicional: adapter opcional en el
owner Core existente, todavía sin componer en LocalReadWorker/config/CLI.

## Socket humano existente: versión3 explícita

`decode_request(..., allow_camera=True)` admite3 además de las versiones
habilitadas anteriores. UnixLocalReadServer solo habilita ese flag si recibe una
LocalCameraAuthority. Sin ella continúa rechazando3. La versión queda fija por
conexión; no downgrade ni replay de password. IPC1/2 conservan exactamente sus
formas, límites4KiB/32KiB, scopes y autenticación.

V3 conserva login/snapshot/logout. Control solo si también está habilitado por
su capacidad independiente/coordinador original; no procede del permiso cámara.
Su login añade `camera.local.read`; añade `actuators.local.control` únicamente
si existe el coordinador. Snapshot3 conserva el campo control de2.

Operación nueva exacta: `{v:3,id,op:"camera_ticket",token}`. Token es el grant
HUMANO original de ESA conexión, no un ticket ni lease. No acepta UID/sitio/media
elegidos por el cliente. El UID viewer se obtiene de SO_PEERCRED real y el scope
de la autoridad configurada. Data exacta: ticket, scope, site_key, device_key,
valid_for_ms (5000). Ticket aleatorio de un uso, en memoria; repetir solicitud
sustituye capacidad previa de ese canal, nunca fabrica una cola.

EOF/logout limpia el permiso propio; no cierra otros viewers ni manda OFF.
El cliente Desktop3 todavía falta: no cambiar VERSION de clientes1/2 existentes.

## Socket privado de autorización cámara→Core: versión1 independiente

UnixLocalCameraAuthServer reutiliza UnixLocalEndpoint: filesystem propietario,
sin symlinks/directorios inseguros, SO_PEERCRED antes de crear tarea, cierre
drenado y retirada solo de su inode. No provisiona directorios, usuarios o
permisos de dispositivos. El modo de su propio socket se establece con el
mecanismo existente; los grupos/paths/UIDs reales requieren revisión al componer.

Solo acepta un UID de servicio explícito, distinto de TODOS los viewers humanos
configurados. Una conexión de servicio puede gestionar hasta4 leases, sin ocupar
las4 conexiones humanas. No comparte el socket root de administración. La cámara
debe aportar el UID kernel del espectador de su futuro socket MEDIA; esta
delegación solo se confía porque el peer del canal auth es ese servicio privado.

JSON UTF-8 terminado en newline, máximo4096 bytes en ambos sentidos, claves
exactas y únicas, id ASCII1–64, v entero1. Rechaza booleanos como enteros,
NaN/Infinity, duplicados, objetos profundos, truncados y datos de otros roles.

| op | Campos adicionales a v/id/op | Resultado data |
| --- | --- | --- |
| consume | ticket, viewer_uid, site_key, device_key | lease, scope, site_key, device_key, valid_for_ms |
| renew | lease | mismos campos; resto1–1000ms |
| release | lease | objeto vacío |

Respuesta exacta `{v:1,id,ok:true,data}` o `{v:1,id,ok:false,error:{code}}`.
Códigos cerrados: denied, busy, unavailable, invalid_request, timeout. Sin paths,
errores de proveedor, tokens o diagnósticos libres. Decoder valida correlación,
scope de sitio/dispositivo y duración1–1000ms; una respuesta tardía no autoriza
extender el plazo desde su recepción. Ticket/lease namespaces separados
`lcam-ticket-1.<64hex>` / `lcam-lease-1.<64hex>`; nunca token de actuadores.

Recepción parcial/drenado<=250ms; espera del primer byte5s. Input inválido,
truncado, lento o excesivo cierra solo esa conexión, sin inventar correlación ni
devolver un permiso. Error de autorización válido devuelve código fijo.
Desconectar el servicio revoca sus leases, conserva sesiones humanas/tickets no
consumidos. Deadline y sesión/rotación/logout se comprueban en cada renovación.

## Verificación y límites

Pruebas focales Linux57 PASS3.553s:11 casos nuevos usan socket Unix y DOS UIDs
reales distintos dentro de un contenedor root descartable, sin red/devices. El
subproceso fixture baja UID sin crear cuentas. Comprueban consume/renew/release,
replay, kernel humano excluido del servicio, servicio excluido del login humano,
logout selectivo, desconexión, caducidad, scope/UID incorrectos, compatibilidad
1/2/versión fija,4 humanos+canal auth separado, paquetes parciales y cierre propio.
Un paso CI sudo ejecuta SOLO esa fixture porque el runner normal no puede bajar
UID; no aplicar ese comando ni esas identidades a Jetson. Codec puro valida
entradas adversas y formas cerradas en todas las plataformas.

No hay todavía auth-client/media-server ni receiver/UI3 compuestos. Por tanto,
estas pruebas NO acreditan aún la suspensión de IMAGEN en1s,30fps, consumo,
concurrencia de espectadores Web/Mobile o cámara física. Falta renovar cada500ms,
calcular deadline desde inicio de RPC y no desde llegada, limpiar mailbox al
vencer/revocar/cerrar y probar E2E con fallos/respuestas tardías/backpressure.
Core12/SQLite16, MQTT/Sync, Web/Mobile y C02 permanecen intactos.

Suite final de esta unidad:1041 enumeradas/plataforma. Windows955 PASS/86 skips
143.279s y Linux1031 PASS/10 skips56.607s. Los11 casos de UIDs kernel distintos
sí se ejecutaron en Linux. Fixture tar3.48MB y manifiesto de7 hashes incluyendo
workflow; fuente idéntica a suite final. No pruebas en hardware ni producción.

Corrección harness CI: el primer paso sudo creó bytecode root y bloqueó
compileall posterior no root (42533413000/89dc511 FAILURE). Ejecutar ese paso con
-B y PYTHONDONTWRITEBYTECODE=1 también heredado por hijos. Reproducción aislada:
12 pruebas root PASS1.542s, checkout conserva propietario UID1000 en todos sus
archivos y compileall como UID1000 PASS. No chown/borrado correctivo de host.
