# Desktop B — Avisos: lectura y revisión humana

2026-10-21. #27/Fase31 OPEN. Web auditado en0fda12f; consumidor Desktop
203c141 LOCAL. No cambio de API, Main, evaluación local o autoridad física.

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

## Implementado en203c141, aún sin UI/Main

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
rollback. Consumidor para worker, no I/O en Qt; todavía no controller/source,
inyección AlertView o Main. No sustituye DEC-088/offline ni aceptación real.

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

## Próximo trabajo acotado

Publicar consumidor/continuidad con autorización y verificar su propia CI.
Después conectar opcionalmente el panel Avisos existente a este consumidor,
con READ/ACK fuera de Qt y owner que sobreviva al cierre del panel, misma
sesión, refresco automático y separación de lease/evaluación Core. Sin otro
backend, cache/cola/retry de ACK ni activar Main. Rotular paginación/conteos
consultados honestamente; no convertir Actualizar en requisito de uso normal.
Root/cámara global, cuentas/perfil y DEC-088 continúan pendientes en #27.
