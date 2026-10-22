# Desktop B — Avisos: lectura y revisión humana

2026-10-21. #27/Fase31 OPEN. Web auditado en0fda12f; consumidor Desktop
203c141 publicado con59a8ff6; panel opcional d6f677c publicado con4d81286. No cambio
de API, Main, evaluación local o autoridad física.

## Contrato real y adaptación mínima

- `GET sites/{site_key}/alerts`: `alert:read`, página1..100/cursor opaco,
  orden last_occurred_at/UUID descendente. Controller también admite filtros
  status_key=open/acknowledged/resolved y severity=info/warning/critical.
  Estos dos filtros implementados no están enumerados en parámetros OpenAPI;
  no se modifica ese contrato/manifiesto compartido en este bloque.
- `POST alerts/{alert_uuid}/acknowledgements`: `alert:acknowledge`, HTTP201,
  Idempotency-Key UUID y actor portable derivado por servidor del bearer.
  Administrador y operador con permiso/sitio activos pueden revisar. No se
  envía ID Core ni UUID de actor inventado, solo cuerpo JSON vacío.
- ACK registra revisión humana; no resuelve, no confirma recuperación ni
  ejecución física. Resuelta o revisada con otra identidad devuelve409.
  Replay del mismo actor/key devuelve la proyección de entonces, que incluso
  puede estar resuelta tras la revisión. Nunca atribuir resolución al ACK.
- No existe GET de alerta por UUID ni receipt público del actor/key. Un
  listado posterior no prueba autoría de un ACK cuya respuesta se perdió.
  No añadir endpoint nuevo ni recorrer todo el historial para inventar prueba.
- La vista Desktop actual sigue Core: actor numérico, lectura limitada200 y
  lease AlertTickController que coordina evaluación/revisión local. Esas
  piezas no son identidad API ni se mezclan con un ACK remoto. Su conteo no
  debe presentarse como agregado global API al adaptar el panel.

Fuentes: Web routes/api.php, AlertController, Core/AlertRepository,
RequireApiV1Access, AlertApiTest, HD_016_ALERTS_IMPLEMENTATION, OpenAPI;
Desktop AlertView, AlertReviewRequest/AlertTickController, APIHumanSession.

## Consumidor203c141 publicado, sin wiring Main

APIAlerts usa APIHumanSession/cliente/config/sitio compartidos. Lectura de una
página explícita, DTO frozen/UUID/keys/fechas UTC, validación de todos los
campos, tamaño/cursor/duplicados; ausencia de datos no sustituye fallo. Sin
total, cache, polling adicional, DB/Core ni fallback. La paginación no es un
snapshot atómico entre solicitudes. Summary/detail son contenido del aviso,
no diagnósticos HTTP: no loguearlos y renderizarlos como texto plano en UI.

La sesión incorpora un único método acknowledge_alert de scope FIJO,
reutilizando su lock/renovación/revalidación. No relaja write administrativo
ni read. Operador puede revisar pero no escribir comandos/definiciones aunque
presente sus scopes. El servidor sigue siendo autoridad de rol/sitio/scopes.

Cada acción genera UUID de idempotencia propio y hace un POST. Resultado
not_sent/confirmed/rejected/unconfirmed y registered al instante de respuesta,
no current inventado. Sin retry ni GET posterior interno. Una lectura del
panel podrá actualizarse automáticamente después, sin reclasificar timeout.
Sesión/config anterior descarta payload; invalidación tras201 válida no afirma
rollback. Consumidor para worker, no I/O en Qt; en su corte todavía sin
controller/panel, implementados opcionalmente en d6f677c abajo. Main pendiente.
No sustituye DEC-088/offline ni aceptación real.

## Evidencia

26 nuevas+guarda CI ambos jobs/paths.677 regresiones finales Windows15.274s y
Linux16.984s PASS sin skips: todos los módulos test_api_*, CameraAPI, Avisos
UI/lectura/revisión/controller locales y packaging. Incluyen26 nuevas, scopes,
operador/admin, pérdida de respuesta, conflictos, sesión/config obsoletas,
refresh/serialización y transporte HTTPS sintético real con opener inyectado.
Linux efímero sin red, workspace readonly. Compile4/pip check/diff PASS.
Web7 AlertApi/contrato Mobile PASS256 aserciones1.24s, SQLite en memoria;
no cambios Web/Mobile/locks, DB persistente, servidor o hardware.

Intentos iniciales corregidos, no contados como verdes: fixture Response dict
en lugar de bytes, indentación YAML detectada por guarda y módulo inexistente
test_camera_session en comando amplio. PHP sandbox informaba autoload existente
no legible (is_file=true/is_readable=false): pruebas autorizadas fuera del
sandbox PASS; dump-autoload sin scripts/plugins solo regeneró archivos ignorados.

## Publicación y CI del consumidor

Push203c141/59a8ff6 autorizado y cumplido. Propia CI39696266972 sobre59a8ff6
FAILURE ambos intento1 SOLO cuota upload-artifact.1856/1811 UI/API enumeradas,
10 omitidas/job (1846/1801 ejecutadas PASS); consumidor26 enumeradas/job,
25 ejecutadas PASS+1 OpenAPI omitida sin Web sibling. Scripts34 amd64/media27
ARM64 PASS, builds/runtime/lifecycle ejecutados PASS. Media amd64/upload
posterior SKIPPED. No CI verde integral ni nuevos borrados/reruns.

## Panel/owner opcionales d6f677c publicado con4d81286

AlertView recibe APIAlerts y opcional APIAlertController de la MISMA sesión;
rechaza mezclar servicio Core o sesión distinta. Sin API conserva su servicio,
actor/lease, filtros y evaluación actuales. Main aún no inyecta este port.
APIAlertController usa BackgroundCall y parent QApplication, no otro ejecutor:
un slot por revisión, ocupado hasta entrega Qt/reentrante. Sin retry, persistencia,
cancelación, logout ni autoridad OFF. Root futuro debe retenerlo y esperar busy.

El panel reutiliza su reader/timer15s y recuperación READ, no otro polling.
Páginas100/filtro servidor (pendientes/revisados/resueltos/todos), cursor opaco
y botones Anterior/Siguiente. Conteos rotulados «en esta página», no globales;
no drena todos los incidentes cada15s ni limita silenciosamente el total a200.
Al cambiar filtro reinicia cursor; al cambiar sesión/ocultar descarta tarjetas,
cursores y aviso de revisión. Datos API se presentan como texto plano ANTES de
asignarlos a QLabel; fechas UTC originales adaptadas a datetime aware para
formato local, no reemplazadas por hora de lectura ni «—».

Acuse disponible solo para tarjeta actual abierta con permiso y owner libre.
POST en worker; cerrar/destruir panel no aborta lo admitido ni permite segundo
acuse mientras termina. READ automático posterior, sin reinterpretar resultado
incierto como éxito aunque la alerta aparezca revisada por otro actor. Error
READ conserva advertencia de revisión confirmada si existió, pero no muestra
lista vacía confirmada. Error/estado de red recuperable por timer sin Actualizar
obligatorio; acción humana «Ya la revisé» y navegación antigua siguen explícitas.

32 pruebas nuevas+guarda CI ambos jobs/paths;710 finales Windows16.740s y
Linux17.553s PASS sin skips. Todos los test_api_*, CameraAPI, Avisos locales,
lectura/review/controller y packaging. Incluyen heartbeat Qt durante READ/POST,
reentrancia, scopes, sesión obsoleta, conflicto/timeout sin retry, render/error
con datos idénticos, páginas/fechas/texto, hide/destrucción/retención de owner.
Compile5/pip/diff PASS. Linux aislado sin red/DB/hardware/workspace readonly.
Renders sintéticos Grafito normal/error inspeccionados en
workspace/.hydrobox-review-20261021/alert-api-{panel,unavailable}.png. Primer
render detectó fechas«—», corregidas/probadas/rerenderizadas antes de commit.
No aceptación nativa, API desplegada, root Main migrado ni offline DEC-088.

## Próximo trabajo acotado

Push autorizado d6f677c/4d81286 cumplido. Propia CI39697606288 sobre4d81286
FAILURE ambos intento1 SOLO cuota uploader:1888/1843 UI/API enumeradas,
10 omitidas/job (1878/1833 ejecutadas PASS), módulo32 panel cubierto,
scripts35 amd64/media27 ARM64 PASS. Builds/runtime/lifecycle ejecutados PASS;
media amd64/upload posterior SKIPPED. Sin verde integral, borrados o reruns.
Auditoría posterior Usuarios/Preferencias terminada; alcance y gate funcional
en DESKTOP_API_ACCOUNTS_AUDIT.md antes de implementar sus ports. No otro
backend/login, activar Main o empezar otra issue. Root/cámara global,
cuentas/perfil y DEC-088 continúan pendientes en #27.
