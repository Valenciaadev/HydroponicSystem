# Desktop — migración B: un mismo flujo API

2026-10-21. **B aceptada por el usuario; migración parcial, no terminada.**
Desktop #27/Fase31 sigue OPEN. Sustituye como destino el doble login de DEC-080.
No autoriza deployment, secretos, hardware ni contratos incompatibles.
No implementar A como paso intermedio.

**Estado vigente2026-10-23:** Main8cc27c2/5085ea2 publicados; su CI
40024818286 pasa ejecución AMD64/ARM64 y falla solo uploader/cuota. Main API
ya compone login/Home/cámara/PDF compartidos con ajustes API explícitos,
sin runtime Core, bypass Admin development ni fallback por fallo de red. Sin
ajustes compartidos conserva la ruta legacy anterior, todavía no retirada.
Salida/cambio de sesión drena trabajo y cierra solo UI/playback/familia humana,
sin OFF ni detener fuente Edge. cc29cd4 publicado añade acceso al broker Web y pasa
7 casos contra HTTPS/Laravel/Core canónico temporales. No prueba SMTP, vídeo
físico ni operación offline DEC-088. CI propia40037547116 sobre0e48062 pasa
ejecución2136/2083 enumerados y falla solo cuota uploader. El diseño posterior
DESKTOP_LOCAL_OFFLINE_DESIGN.md es PROPUESTO, sin canal/autoridad local activos.
[Detalle vigente](DESKTOP_API_MAIN.md);
las secciones siguientes conservan la evidencia histórica de cada puerto.

## Resultado exigido

Desktop, Web y Mobile usan la misma autoridad de cuentas, permisos y sitio del
backend existente. Desktop no autentica en Core para después pedir otro login
API: una sesión humana API debe servir a sus funcionalidades, incluida cámara.
El servidor autoriza cada operación. La UI no eleva privilegios mediante
selector de rol, ID local o coincidencia de correo.

No se crea otro backend/API, almacén de usuarios ni sincronizador de passwords.
La migración no fusiona las cuentas Core y API existentes: no borrar usuarios/
historial ni vincularlos automáticamente por email/ID.

## Primer bloque implementado: 3ae8d96

- [APIConfig](../../config/api.py): origen HTTPS/sitio sin relay. Nombres no
  secretos HYDROBOX_API_BASE_URL y HYDROBOX_API_SITE_KEY. No carga .env ni activa
  Main; no adopta silenciosamente la configuración antigua de cámara.
- [APIClient](../../services/api_client.py): extracción del transporte seguro
  existente y token/refresh/logout/me. Misma CA/hostname, sin redirects ni
  proxies heredados, respuesta acotada/envelope v1 y errores públicos fijos.
  La identidad general exige profile:read, no camera:read ni relay configurado.
  Este adapter cubre autenticación; no afirma soportar todavía todos los
  DTO/listados paginados de dominio.
- [APIHumanSession](../../services/api_session.py): login, invalidación local,
  expiración, renovación serializada y cleanup best-effort comunes. Tokens solo
  en memoria; sin contraseña retenida, Qt o DB. Refresh incierto no se repite.
  Dos workers comparten una rotación; cada revalidación consulta rol/sitio/scopes
  actuales. Otro UUID nunca sustituye una identidad de la misma generación,
  aunque conserve el correo. La propiedad principal presenta datos locales;
  no sustituye autorización server-side de una futura mutación.
- [CameraAPI](../../services/camera_api.py) y
  [CameraSession](../../services/camera_session.py) ya reutilizan estas bases,
  no copias del código de autenticación ni otro token store. Conservan sus
  endpoints, camera:read y aliases de imports anteriores.

**Compartir implementación aún no significa que Main y cámara compartan la
misma instancia.** El arranque sigue Core y la UI de cámara mantiene
temporalmente su diálogo/expiración anteriores. No presentar esto como B
terminada ni extender el sidecar a control. Cambiar Main ahora dejaría vistas
dependientes de IDs Core sin actor válido. Al integrar la sesión global, la
expiración de un grant de vídeo no deberá cerrar el login del usuario.

## Formulario/controlador preparados: cf45fc1

[APILoginController](../../controllers/api_login_controller.py) recibe la sesión
del owner, no crea otra ni consulta Core. Usa BackgroundCall existente; login y
cleanup se ejecutan fuera de Qt. Entrega APIPrincipal con UUID/rol/sitio de me,
sin selector de privilegios ni conversión a un actor Core numérico.
[APILoginDialog](../../views/api_login_dialog.py) usa componentes/tema compartidos,
texto plano, contraseña enmascarada y vaciada al enviar/cerrar. No altera Main.

[APILoginAttempt](../../services/api_login_attempt.py) es single-use y libera
credenciales pendientes incluso al cancelar antes de empezar en el pool. Si la
API ya recibió el login, la generación de APIHumanSession impide resucitarlo y
hace cleanup remoto best-effort. No se reintenta automáticamente una escritura
ni se declara revocación confirmada cuando falla el cierre remoto.

El controller vive más que el formulario, conserva busy hasta terminar trabajo/
cleanup y bloquea otro login mientras tanto. Main deberá inicializar cliente/
sesión (incluida carga CA) fuera de Qt e integrar ese busy en su barrera de
salida. Aún no hay ese wiring ni un segundo runtime activo. Un formulario
finalizado desconecta sus señales: no cancela el acceso de una cuenta posterior
ni revoca la sesión transferida al destruirlo después de aceptar.

24 pruebas nuevas de intento/Qt y una guarda CI;153 finales PASS Windows2.602s
y Linux4.181s. No sumar ejecuciones repetidas como casos diferentes. Un caso
ejercita formulario/controller/sesión y APIClient real con transporte fake;
sin credenciales reales ni DB/API desplegada. Compilación5 archivos/pip check/
diff PASS. Durante desarrollo se corrigió un fallo de señales al reutilizar un
formulario terminado; suites finales sin omisiones.40 adicionales tema→login/
cámara PASS Windows18.070s/Linux35.443s. Publicado después con53473c5 por
autorización; CI39335746128 SUCCESS ambos intento1,1379/1334 UI/API,24 casos
de test_api_login ejecutados por job sin fallos, scripts17/media27 ambos/runtime/
lifecycle/renders/artifacts PASS. No cubre el adapter posterior a5c0c2f.

## Catálogos por sitio preparados: a5c0c2f

[APICatalogs](../../services/api_catalogs.py) implementa los cinco GET ya
publicados: crops, sensors, actuators, nutrients y rangos por crop_key. Usa la
misma APIHumanSession/cliente, no otra autenticación ni conexión DB. Devuelve
tuplas de DTO frozen con claves lógicas, no filas/IDs Core. Conserva orden de
respuesta, activos/inactivos, false/0/null y desired/reported/availability por
separado. No deduce ACK, frescura física ni estado online por recibir HTTP200.

APIHumanSession.read serializa autorización/GET/validación con el lock existente,
actualiza me, comprueba catalog:read y descarta lecturas de otra generación.
El caller que encola desde Qt debe capturar/pasar expected_generation ANTES de
encolar y mantener su guarda de presentación. El callback es interno, GET-only,
no una vía para POST/OFF/dosis. Una401 del GET desprende sesión sin replay;
un permiso de recurso denegado no transforma el resultado en éxito ni obliga
a revocar una sesión todavía válida para profile. No login Core/fallback ni
reintentos automáticos. Un error no se convierte en catálogo vacío.

El transporte admite array data solo con collection=True; auth/cámara conservan
el objeto data por defecto y sus límites TLS/origen/redirects/MIME/64KiB. Estos
catálogos no son paginados: una continuación o exceso de tamaño falla completo,
sin truncar ni entregar parcialmente. Tipos, campos, keys/enums, unicidad y
rangos finitos se validan antes de devolver DTO; no coerces bool a int ni mezcla
un token con otro sitio tras cambiar la configuración.

32 pruebas nuevas + una guarda de inclusión en ambos jobs CI;186 finales PASS
Windows2.724s y Linux4.205s, compile5/pip check/diff PASS. Un caso une transporte
HTTPSJSONTransport/cliente/sesión/adaptador reales con respuestas controladas;
otro contrasta rutas/campos/enums con OpenAPI Web. Ese contraste puede omitirse
solo en checkout Desktop standalone sin Web; aquí pasó en ambas plataformas.
También11 tests/74 aserciones Laravel CatalogApiTest PASS1.90s, SQLite en memoria
y .env.testing.example sanitizado; sin modificar cuenta/DB local. El primer
comando PHP no abrió autoload bajo sandbox; ejecución nativa autorizada pasó.
Una aserción inicial esperaba cancelled al cambiar sitio durante me; el cliente
ya lo rechaza antes con forbidden y sin GET de catálogo. Se corrigió la aserción,
no se omitió esa guarda ni se cambió autorización para hacerla pasar.

**No selecciona aún estas lecturas desde las vistas ni modifica Main.** Las
vistas actuales esperan IDs/filas Core; se adaptarán al cubrir ciclos/telemetría
y las restantes operaciones. No presentar estos DTO como un reemplazo drop-in
de SensorRepository. No Web/Mobile/SQL/contratos nuevos. Producción Disabled;
publicado después con3e6a080 por autorización. CI39339937955 SUCCESS ambos
intento1:1411/1366 UI/API (2 skips OpenAPI por checkout standalone cada job),
catálogos32 enumeradas/31 ejecutadas+1 omitida por job; scripts18/media27 ambos/
runtime/lifecycle/renders/artifacts PASS. No cubre c30c98f posterior.

## Ciclos y telemetría preparados: c30c98f

[APIMonitoring](../../services/api_monitoring.py) reutiliza la sesión del owner
y las rutas v1 publicadas: cycles (filtro active), cycles/{cycle_uuid} y
telemetry/measurements. active_cycle usa active=true/limit=2 y rechaza una
respuesta ambigua, parcial o que ignore el filtro: no adivina un cultivo por
orden de catálogo/ID. None solo significa lista activa completa realmente vacía;
404 conserva el error público existente, no se convierte en ausencia ficticia.

GET paginado devuelve APIPage frozen (items/has_more/next_cursor), no una lista
aparentemente completa. Una llamada lee UNA página (25 por defecto,1–100);
el caller futuro debe decidir el alcance necesario para su vista, conservar
filtros/contexto y no tratarla como snapshot de todo el historial. No bucle de
descarga ilimitado, cola, spool, cache ni pager/botón nuevo en UI. Esta paginación
ya pertenece al contrato HTTP; no revive DEC-085. No cambia el refresco automático.
No afirma implementar aún agregados, última lectura por sensor/cultivo ni PDF API.

Query se envía separada y codificada en HTTPSJSONTransport, después de validar
origen/base sin query. Cursor opaco solo es valor de query de la misma ruta;
no se abre como URL ni se envía bearer a un host del cursor. page=True conserva
metadatos v1 y valida continuidad; collection=True sigue exigiendo catálogos
completos. Auth/cámara conservan modo objeto y TLS/CA/origen/sin redirects/64KiB.
Respuesta excesiva falla entera, no trunca ni reintenta silenciosamente.

DTOs de ciclo/medición/lectura inmutables usan UUID/keys, no IDs Core ni filas DB.
Captura e ingestión UTC se conservan por separado; intervalo [from,before).
Un cero es real; un sensor omitido sigue ausente, no cero/sincronizado/fresco.
Tipos estrictos/números finitos, filtros, unicidad y límites se validan antes de
entregar. APIHumanSession.read revalida cycle:read o telemetry:read y descarta
respuestas de otra generación/configuración. Caller Qt deberá capturar
expected_generation ANTES del worker y guardar presentación, igual que catálogos.
Sin segunda sesión, Core fallback, WRITE ni nueva política de retry/logout.

29 pruebas nuevas + guarda de ejecución en ambos jobs CI;216 finales PASS
Windows2.492s/Linux4.205s, sin skips locales; compile4/pip check/diff PASS.
Caso end-to-end une transporte/cliente/sesión/adapter con HTTPS controlado, no
servidor desplegado. El ensayo inicial falló porque el transporte rechazaba la
query en URL: se añadió parámetro query codificado, conservando la validación
estricta de configuración. No se omitió el caso.27 pruebas/109 aserciones Laravel
CycleApiTest+TelemetryApiTest PASS2.37s con SQLite memoria/config testing sanitizada.
No cuenta/DB local modificada. Un contraste OpenAPI requiere checkout Web y
puede omitirse solo en Desktop standalone, como los anteriores.

Límite observado: el fixture de paginación Laravel inserta batches sin values
y puede responder readings=[]; eso no cumple Readings de OpenAPI (objeto con
al menos una lectura). El adapter lo rechaza sin fabricar cero. La ingestión
normal exige valores; antes de wiring verificar datos/contrato de ese caso, no
tomar el test de paginación aislado como validación de cada payload de lectura.

Main y vistas siguen Core: aún NO se seleccionan estos ports. Antes de integrar
fuentes, auditar selección/cambio de cultivo API frente a la transacción Core
actual: POST/PATCH separados no garantizan el mismo cambio atómico. Conservar
refresco automático y no activar el login único con mutaciones incompatibles.
Web/Mobile sin cambios en ese corte, sin SQL/servidor/Jetson. Publicado después
con cbcc761 por autorización; CI39341538846 SUCCESS ambos intento1,
1440/1395 UI/API (3 skips OpenAPI cada job), monitoreo29 enumeradas/28 ejecutadas
y1 omitida por job; scripts19/media27 ambos/runtime/lifecycle/renders/artifacts
PASS, sin rerun. No cubre la extensión Web4cbe5a8 posterior.
#27 sigue OPEN, no comienza una issue nueva.

## Cambio de cultivo: extensión API Web4cbe5a8

Auditoría: CropRepository.select_crop de Desktop cierra/abre ciclos en una
transacción. Web ya implementaba la misma semántica en CycleRepository.selectCrop
(catálogo habilitado y ciclo bloqueados; seleccionar el actual es no-op), pero
v1 solo ofrecía create/patch de ciclos separados. No reemplazar esa selección
por cerrar el viejo y crear otro con dos peticiones HTTP: la segunda puede fallar.

Web4cbe5a8 añade `POST /api/v1/sites/{site_key}/crop-selection`, sin tocar los
GET/POST/PATCH anteriores ni duplicar la operación de dominio. Reutiliza
selectCrop dentro de ApiV1Idempotency existente, misma conexión/transacción Core.
Solo recibe crop_key; servidor fija UUID/instante/default_cycle_days/source
api_v1. Exige administrador humano activo, membresía de sitio, cycle:write,
throttle de escritura y UUID Idempotency-Key. Desconocido/inactivo/additional
fields/IDs locales se rechazan. No actor Core inventado, cambio de sesión,
transporte físico ni dos bases/cuentas nuevas.

200 devuelve CycleEnvelope, incluso cuando seleccionar el actual no cambia
nada. Misma key/body devuelve la respuesta ORIGINAL sin volver a seleccionar:
si otro cliente cambió el cultivo, ese replay puede mostrar un ciclo ya cerrado.
La integración deberá reconciliar por GET activo; no fingir snapshot vigente,
reintentar WRITE automáticamente ni emitir otra key por un resultado incierto.
No se añade política ETag ni comportamiento distinto al selector Web actual:
una nueva selección explícita sigue siendo la última operación aceptada.

21 casos nuevos de ruta +1 contrato OpenAPI; suite Laravel completa245/2563
aserciones PASS11.48s, SQLite en memoria y configuración testing sanitizada.
63 focales/1410 aserciones PASS3.15s; incluye Web existente, Mobile consumer,
referencias/examples OpenAPI. Cinco PHP syntax/Pint y diff PASS.148 regresiones
Desktop API/cámara/packaging PASS0.143s contra OpenAPI ampliado. Sin cambios
frontend/dependencias, manifest Mobile, esquema ni DB/cuenta local. Pruebas
inyectan fallo al INSERT del ciclo y al registro idempotente y verifican rollback
de TODO el cambio; no son prueba de concurrencia MariaDB real ni de deployment.

Publicado después por autorización junto con Desktopc6aa2cb documental:
CI Web39343204713 SUCCESS backend/frontend intento1,245 Laravel/2563 aserciones,
13 Node cámara+7 estilos, audits PHP/npm y build PASS. Desktop docs-only no
disparó CI Linux; no atribuir a ese checkpoint una CI nueva ni cobertura del
consumidor posterior8370c18. Sin deployment. #27/Fase31 sigue OPEN.

## Consumidor de selección Desktop preparado: 8370c18

[APICropSelection](../../services/api_crop_selection.py) recibe UNA sesión API
del owner. Valida crop_key y emite exactamente un POST crop-selection con key
UUID generada para esa intención explícita; no hace PATCH+POST, reintento ni
fallback Core. APIHumanSession.write reutiliza autorización/me/refresh y lock
de read: exige scope WRITE y administrador actual. No es una vía para ACK de
operador, permisos locales ni otra familia de tokens. Autorización final del
servidor; refresh incierto y POST401 nunca se repiten automáticamente.

APICropSelectionResult frozen distingue not_sent/confirmed/rejected/unconfirmed,
respuesta seleccionada y estado actual. Se hace GET activo automáticamente una
vez después de un intento POST si sigue la misma sesión/configuración. Un GET
correcto NO demuestra que un POST sin respuesta se ejecutó; una consulta fallida
NO deshace un cambio confirmado. Una respuesta 200 malformada (o invalid_response
que también representa422) se trata conservadoramente como incierta. Sin ciclos
fingidos si GET vacío, payloads descartados al cambiar cuenta/sitio. Metadatos de
resultado no implican ACK físico ni snapshot permanente. Cada submit nuevo es
otra selección explícita, NO usarlo como botón de retry por timeout.

[APICropSelectionController](../../controllers/api_crop_selection_controller.py)
reutiliza BackgroundCall existente, con parent de proceso por defecto: bloquea
doble clic mientras termina POST+GET, captura generación ANTES de encolar, no
QWidget/getter de actor Core en worker. Desprender presentación de una página
no aborta escritura aceptada ni cierra login global. Guardas tras changed también
evitan publicar datos anteriores ante logout o nuevo submit reentrante. Textos
públicos fijos, sin mensajes de red/DB. Al integrar Main, el owner compartirá
esta sesión y esperará busy al salir; todavía no existe ese wiring.

30 pruebas nuevas + guarda de inclusión CI;247 finales PASS Windows4.325s/
Linux8.237s, sin skips locales; compile5/pip check/diff PASS. Caso con transporte/
cliente/sesión reales y HTTPS controlado, no servidor desplegado; tests cubren
timeout tras cambio, fallo GET, permisos/UUID, refresh, sesión/sitio, cola, doble
clic y señales reentrantes. Linux efímero sin red/workspace solo lectura. No
Web/Mobile/SQL/dependencias/hardware/servidor nuevos en ese corte. Publicado con
8720cff por autorización posterior: propiaCI39388894150 SUCCESS ambos intento1,
1470/1425 UI/API (3 OpenAPI skips/job),30 nuevos de selección por job y27 media
ambos, runtime/lifecycle/renders/artifacts verdes. Main y vistas todavía Core:
B NO terminada ni #27 cerrada. No atribuir esa CI a los sucesores siguientes.

## Fuentes de monitoreo preparadas: Web874339c/Desktopd6b973c publicadas

La auditoría comprobó que Sensores requiere latest no ausente por sensor y que
gráficas de Inicio consultan AVG de todo el historial y10 recientes globales.
No es equivalente a la última página ni al Dashboard Web por cultivo. Core
SyncIngestRepository admite batches sin measurement_values si todos los sensores
son no-ok; readings=[] es deuda real del feed antiguo, no solo fixture.

Web874339c añade únicamente GET telemetry/summary autenticado con sitio/scopes/
throttle existentes. Respuesta máxima6 latest,6 averages,10 recent; AVG/COUNT
en SQL sin materializar el historial en Desktop/PHP. Fechas individuales, cero
real, null/count0 ausente, empates UUID como feed. Nuevo SummaryMeasurement
permite readings={} para todo ausente. No modifica el contrato feed/ingesta ni
Mobile; antes de migrar Historial/PDF tratar explícitamente esa deuda. Respuesta
pequeña no garantiza SQL de tiempo constante ni snapshot multiquery atómico.

[APIMonitoringSource](../../services/api_monitoring_source.py) compone los GET
ya existentes + [APIMonitoring.summary](../../services/api_monitoring.py), con
una sesión, config/cliente y generación explícita capturada ANTES de encolar.
Snapshots frozen para sensors/home/crops, sensores activos ordenados, selección
crop_key/cycle_uuid, rangos faltantes None en vez del cero del adapter legacy.
No Qt, DB, IDs Core, fallback, caché, polling nuevo ni WRITE. Error en cualquier
sublectura falla el snapshot completo; no simula éxito vacío ni conserva una
caché. Cada call siguiente consulta otra vez; los timers existentes de la vista
deberán controlar actualización/recuperación al conectarlo. No prometer snapshot
atómico entre endpoints ni actualización push.

20 tests nuevos + guarda en ambos jobs;268 finales PASS Windows2.844s/Linux4.937s
sin skips locales, compile4/pip check/diff PASS.257 Laravel/2676 aserciones11.85s,
47 focales/1155 aserciones3.00s, syntax5/Pint PASS. SQLite memoria y Linux
efímero sin red/mount readonly; HTTPS controlado, no servidor real ni prueba
MariaDB de volumen. Sin schema/deps/hardware/servidor ni wiring de widgets.
Publicadas por autorización con2a9b55c: CI39390425777 Web SUCCESS ambos intento1,
257 Laravel/2676 aserciones,20 Node/audits/build; CI39390426376 Desktop SUCCESS
ambos intento1,1490/1445 UI/API (4 skips OpenAPI/job),source19 ejecutadas+1
contrato cross-repo omitido/job,27 media ambos. No cubre el sucesor91e871c.

## Vistas API opcionales conectadas:91e871c/3db1c52 publicadas con d567256

SummaryView/SensorView/CropManagementView y SensorInfoDialog admiten api_source
explícito, usando la misma APIHumanSession. Contexto gen/UUID/cliente/config se
captura antes de encolar; callback comprueba ownership. Ningún worker captura
un QWidget ni resuelve actor Core. No inyectar APIPrincipal en setter Core.
Main todavía no suministra la fuente: el arranque real permanece Core hasta
cubrir las demás rutas; no es fallback API→DB. La rama API de cada entrada de
compatibilidad delega a worker API o rechaza IDs numéricos.

Timers existentes5s Inicio/Sensores y15s Cultivos controlan refresco/recovery
READ visible; catálogo vacío también se reconsulta. No nuevo polling owner.
Modal sensor reutiliza timer de la vista para recuperar metadata fallida.
Inicio mantiene fecha individual/freshness y gauges; gráficas reciben arrays
API acotados en el renderer existente, sin I/O allí. API missing no se dibuja
como0; renderer Core mantiene compatibilidad. Datos idénticos evitan repintar
widgets, no evitan consultas ni forman caché/spool. Fallo READ no aparenta vacío;
ocultar/cambiar cuenta/sitio limpia snapshot/rangos/gráficas. Textos API planos
o escapados en tooltip.

Cultivos recibe además APICropSelectionController de proceso con la MISMA sesión;
sin writer queda solo lectura. Cerrar/destruir la página no aborta/repite POST
aceptado. UI/scopes/admin y servidor guardan selección; reconciliación GET no
convierte un POST incierto en confirmado. api_crop_changed(str) es distinto de
crop_changed(int); Inicio reconsulta servidor al recibirlo. Rangos ausentes
dicen «Sin rango configurado», no «0–0». Cámara en ruta API opcional no abre el
sidecar antiguo: preview queda deshabilitado hasta owner compartido en Main;
ruta Core actual intacta. No activar Main incompleto ni implementar doble login.

3db1c52 garantiza recovery por timer si falla dibujar una gráfica y los datos
no cambian: presentationFailed no se conserva como render completado ni obliga
a reabrir la aplicación. Sin cambios al renderer Core/retry de WRITE.
34 tests Qt nuevos+guarda ambos jobs;438 finales Windows16.648s/Linux34.634s
PASS sin skips locales, compile8/pip check/diff PASS. API sintética y Qt offscreen, no aceptación
manual ni servidor real. Linux efímero sin red/workspace readonly. No nuevos
contratos Web/Mobile/SQL/deps ni hardware. Push autorizado cumplido, propia
CI39393262684 sobre d567256 SUCCESS ambos intento1,1524/1479 UI/API (4 skips
OpenAPI/job),34 nuevas vistas y27 media ambos/scripts22 amd64/runtime/renders/
artifacts PASS. No cubre sucesor c13674d. #27/Fase31 OPEN.

## Actuadores y características API opcionales: c13674d publicado con6fb5f99

Misma fuente/sesión y GET catálogo de actuadores existentes. Lista activa por
clave lógica, metadata por key, state frozen sin IDs Core. Constructor api_source
explícito en página/modal no construye repositorios/servicio de órdenes Core ni
consulta actor/gateway local. Main aún no lo suministra, ruta Core intacta.
API se mantiene SOLO lectura: toggles deshabilitados, dosis directa rechazada,
incluso si el padre conserva un controller Core o permisos. No doble INSERT/POST.

Contexto capturado antes de worker y cotejado en entrega. Timer5s existente
actualiza página y modal; timer1s existente invalida presentación de sesión
anterior. No nueva arquitectura/timer/pager/cache ni polling de página oculta.
Vacío/fallo READ/render se recuperan automáticamente, sin cerrar el modal ante
fallo transitorio. No inventar orden/ACK a partir del catálogo; deseado/reportado,
null y disponibilidad se presentan distintos, con fechas originales. Labels API
plain text. Catálogo idéntico conserva widgets, no datos almacenados para omitir
la consulta. API accesible no se presenta como Edge físico disponible.

21 Qt+2 source nuevos, módulos ya cubiertos en ambos jobs CI.521 finales PASS
Windows16.371s/Linux31.743s sin skips locales, compile5/pip check/diff PASS.
API sintética/Qt offscreen/Linux efímero sin red/mount readonly; no aceptación
manual ni servidor/hardware. Sin Web/Mobile/schema/deps nuevos. Push autorizado
cumplido, propia CI39394992650 SUCCESS ambos intento1 sobre6fb5f99:1547/1502
UI/API (4 skips OpenAPI/job),21 Qt Actuadores y27 media por job, scripts22 amd64/
runtime/lifecycle/renders/artifacts PASS. No cubre sucesor c7d5941; #27/Fase31 OPEN.

## Consumidor de comandos/dosis: c7d5941 publicado conff38b18

APIControl no es otro backend: usa APIHumanSession y las cuatro rutas existentes
POST commands/dosing-requests y GET por UUID, con scope/admin/sitio revalidados.
Generación obligatoria capturada por caller antes del worker, cliente/config
ligados y expires_at UTC explícito, sin TTL nuevo. UUID de intención y otra
Idempotency-Key v4 por acción; POST único expected202 y GET automático por el
mismo UUID. Respuesta debe corresponder a parámetros originales. Confirmed
solo describe registro API; GET no reclasifica un POST ambiguo ni dispara retry.
No afirmar fallo por404/422/timeout o rollback al cerrar sesión. Se retiran
payloads si cambia identidad/config; resultado conserva solo clasificación/UUID.

DTO frozen preserva estados, evidencia física/fechas/cero/null separados, sin
IDs Core ni diagnósticos libres del servidor. Dosis ml positiva/finita hasta
decimal(10,3), rechaza precisión extra sin redondear ni convertir a duración.
run_for solo lectura de registros existentes, no WRITE nuevo. No Qt, DB,
spool/cache/timer/login nuevo ni control local. No controller/vistas/Main aún:
rama API sigue explícitamente solo lectura. OFF/scheduler no usan este token.

24 nuevas+guarda ambos jobs/paths,411 focalizadas Windows5.872s/Linux10.681s
PASS sin skips locales, compile3/pip check/diff PASS.8 Laravel ControlApiTest/
51 aserciones SQLite memoria PASS2.53s. HTTPS sintético con transporte/sesión
reales, no servidor/hardware; Linux efímero sin red/mount readonly. Sin cambios
Web/Mobile/schema/deps. Push autorizado cumplido, propia CI39396289732 SUCCESS
ambos intento1 sobreff38b18:1571/1526 UI/API (5 skips OpenAPI/job), consumidor
23 ejecutadas+1 omitida/job,27 media ambos/scripts23 amd64/runtime/renders/
artifacts PASS. No cubre sucesor a811ab3.

## Controller de comandos/dosis: a811ab3 publicado conabdca0f

APIControlController es owner aplicación, nunca formulario. Reutiliza un solo
BackgroundCall para ambos tipos de intención, la misma sesión/APIControl y
escalares frozen, sin Qt/actor Core en callable. Captura generación antes de
principal/cola, valida input sin red en Qt y revalida autoridad en worker.
Busy incluye POST+GET y entrega/señales Qt, bloqueando doble click/reentrada
sin encolar ni reemplazar la intención. Desprender UI no aborta/reintenta
escritura ni cierra login; owner persiste aunque formulario se destruya.
Resultado obsoleto no se publica, mensajes fijos separan registro de ejecución.

close_admission es idempotente y solo cierra nuevas admisiones/desprende UI,
no logout/cancelación del trabajo encolado ni seis OFF. Al integrar root deberá
coordinar invalidación de generación, espera busy y barrera de cierre. No afirmar
esa integración global terminada ni inventar autoridad sistémica/recuperación
ante kill. Caller aporta expiración, sin TTL nuevo ni conversión ml→tiempo.

22 nuevas+guarda CI ambos jobs/paths,434 focalizadas Windows6.580s/Linux10.354s
PASS sin skips locales, compile3/pip check/diff PASS. Qt offscreen/HTTPS sintético,
Linux efímero sin red/mount readonly; sin Main/views/Web/Mobile/schema/deps/
hardware/servidor nuevos en ese corte. Push autorizado cumplido; propia CI39397734807
SUCCESS ambos intento1 sobreabdca0f,1593/1548 UI/API (5 OpenAPI skips/job),22
controller por job,27 media ambos/scripts24 amd64/runtime/renders/artifacts PASS.
No cubre sucesor73a23fc; #27/Fase31 OPEN.

## Writer opcional de Actuadores/dosis: 73a23fc publicado cona58ef69

Página y modal reciben explícitamente APIControlController de la misma sesión
que api_source; otra sesión se rechaza, sin controller solo lectura. Sin
ActuatorRepository/ActuatorCommandService/DosingService ni actor/gateway Core
en ruta API. UI guarda permisos/rol/busy; worker/API revalidan autoridad. No
red/CA initialization en Qt ni otra instancia/login. No cambio de Main.

Toggle espera estado de servidor, sin ejecución optimista. Un turno para
commands/dosing, POST único+GET por UUID; resultado incierto no se reenvía por
timers. Lecturas anteriores pierden entrega durante WRITE; al terminar se
reconsulta con slots/timers existentes. Modal carga bomba/nutriente activos
mediante catálogo/dosing_actuator_key, rechaza asociación ambigua y recupera
automáticamente ausencia/fallo READ. No heurística por nombre/ID Core, ni
conversión ml→duración: Decimal valida precisión antes de float. Vigencia5min
replica Web CoreScadaControlGateway, no política de scheduler/OFF.

Resultado/mensajes ligados a intención y contexto propios, no otro formulario,
incluso ante navegación/logout durante señales de admisión. Ocultar/destruir
UI no aborta WRITE/reconciliación ni sesión. Registro no equivale a evidencia
física; hint sin recortes en modal API. Sin nueva cola/poller/cache/spool.

26 Qt nuevas+2 helper/1 guarda CI ambos jobs/paths;480 finales PASS Windows7.959s/
Linux12.172s sin skips locales, compile7/pip check/diff PASS. Qt offscreen/API
sintética; Linux efímero sin red/mount readonly. No aceptación manual/servidor/
hardware/Web/Mobile/schema/deps nuevos. Push autorizado cumplido. Propia
CI39490648627 FAILURE ambos intento1 por cuota artifact uploader:1621/1576
UI/API PASS (5 OpenAPI skips/job),26 nuevas/job; media27 ARM64 PASS, media
amd64 SKIPPED tras fallo. No CI integral verde. No rerun ciego ni borrados.

## Automatizaciones/ejecuciones: lector7e309aa publicado y writer local

DESKTOP_API_AUTOMATION_AUDIT.md registra fuentes, diferencias y orden finito.
CRUD Automation existente conserva UUID/versión/If-Match/idempotencia, pero
next_run_at queda null al habilitar; no acredita autonomía. DEC-035 ya sitúa
calendarios en Edge: feed/runner aún faltan. No implementarlos incidentalmente
en UI ni usar tokens humanos para scheduler/OFF. Smart Rules necesita CRUD
humano: su feed Edge actual no sustituye gestión. Historial API global no filtra
regla ni conserva nombre/snapshot de acción para el modal completo Desktop.

APIAutomations prepara3 GET humanos existentes, misma sesión y generation
obligatoria, config/cliente ligados, DTO frozen con versiones/fechas/keys y
acciones/horarios discriminados. Sin Core/DB, WRITE, reloj de scheduler, nueva
autenticación, cache/spool, timer ni wiring UI/Main. Página sigue explícita, no
se convierte silenciosamente en «todas las reglas/ejecuciones».25 nuevas+guarda
CI ambos jobs/paths,345 focalizadas PASS Windows8.520s/Linux8.305s sin skips;
compile3/pip check/diff PASS.6 Laravel/33 aserciones SQLite memoria PASS1.86s.
API sintética/Linux sin red/readonly; no servidor/hardware/aceptación manual.
Publicado conf300aeb por autorización. Propia CI39493320734 FAILURE ambos
intento1 por cuota uploader:1646/1601 UI/API PASS (6 skips OpenAPI/job), scripts26
amd64, media27 ARM64 PASS/media amd64 SKIPPED tras uploader. Limpieza autorizada
de95 .deb/6724048363 bytes cumplida;94 artifacts restantes intactos por IDs,
incluidos6 paquetes de3 últimos verdes y capturas/evidencias. No otros borrados
ni uploader desactivado. Log indica recálculo6–12h, no CI integral verde.

d36da49 publicado conc558d5d prepara create/update de definiciones sobre el CRUD existente:
POST201 UUID e idempotencia separados, pausado/version1; PATCH200 If-Match entero
fuerte/version+1 y412 version_conflict explícito. Admite solo nombre/acción/
horario, no is_enabled/delete. JSON desligado antes de auth/I/O y sesión revalida
rol/admin/scopes/sitio/generación, sin Core/DB. Un WRITE+GET automático por UUID,
sin retries. registered no se confunde con current (otro escritor puede editar
entre respuestas); GET coincidente no confirma una escritura ambigua. Logout
descarta payload de cuenta, sin fingir rollback.24 nuevas+guarda CI,410
focalizadas Windows6.670s/Linux8.752s PASS sin skips locales;6 Laravel/33
aserciones memoria PASS2.25s, compile4/pip check/diff PASS. Su publicación/CI
propias: push cumplido, CI39495437655 FAILURE ambos intento1 por cuota uploader,
1670/1625 UI/API PASS (7 skips OpenAPI/job), scripts27 amd64/media27 ARM64 PASS;
media amd64 SKIPPED tras uploader, no CI verde integral. No wiring vistas/Main
ni scheduler por ese bloque.

76539fb publicado con053f828 prepara controller de proceso sobre esas definiciones: mismo
patrón BackgroundCall/owner aplicación, un slot create/update con input desligado
antes de encolar y generación/config/UUID guardados. Busy hasta entrega Qt,
señales reentrantes no admiten otra intención; desprender formulario conserva
WRITE/GET/login. close_admission no cancela lo iniciado ni sustituye logout/OFF.
19 nuevas+guarda CI,430 focalizadas Windows7.395s/Linux8.267s PASS sin skips,
compile3/pip check/diff PASS. No wiring UI/Main ni activación de horarios.

Propia CI39500819490 FAILURE ambos intento1 por cuota uploader:1689/1644 UI/API
PASS (7 skips OpenAPI/job), scripts28 amd64/media27 ARM64 PASS; media amd64
SKIPPED tras uploader, sin CI verde ni nuevos borrados/reruns.

f6fa780 publicado con26529ea conecta lectura/crear/editar API opcionales en la vista y editor
existentes, sin servicios/repositorios/actor Core en esa ruta. Source consulta
todos los cursores en worker antes de presentar, sin partial success tras error;
memoria O(N)/conteos consultados no snapshot global atómico. Timer15s/catálogos/
modales existentes, no nuevo cache/spool/paginador. PATCH solo campos editados
con versión, ml3 decimales y timestamps subsegundo no editados conservados;
cancelar/sin cambios no escribe. Guardas de sesión/modal/hide y reconciliación
automática sin WRITE retry. Acciones no portadas bloqueadas, Main aún Core.
19 nuevas+guarda CI,654 focalizadas Windows/Linux+96 finales+19 posteriores
PASS, compile5/pip check/diff PASS. Propia CI39509710857 FAILURE ambos intento1
por cuota uploader:1708/1663 UI/API PASS (7 skips/job), scripts29 amd64/media27
ARM64 PASS; media amd64 SKIPPED tras uploader. No CI verde ni nuevo borrado.

Web2256351/Desktop5135638 publicados conbf3ab65 añaden filtro/proyección histórica opt-in en
API existente y consumidor de la misma sesión. Snapshot de acción ya en Core,
sin migración; default lean/cursor previo/Mobile intactos. No nombre/versión
históricos inventados.406 focalizadas Windows/Linux y262 Laravel memoria PASS;
CI Web39512254928 backend SUCCESS/frontend npm audit high; Desktop39512267271
FAILURE por cuota uploader (1721/1676 UI/API PASS,8 skips/job), no verde global.
Webbc289da publicado, propia CI39569533585 SUCCESS backend/frontend intento1,
262 Laravel/2736 aserciones,20 Node/audits/build PASS.
Desktop88a370c publicado con4d38cd9 conecta modal existente a worker por UUID/global, ventana
previa200 explícita y recuperación automática por timer15s, sin nombre/versión
históricos inventados ni Core fallback.480 focalizadas Windows/Linux PASS.
Propia CI39569554043 FAILURE ambos cuota uploader,1733/1688 UI/API PASS (8 skips),
scripts30 amd64/media27 ARM64 PASS; media amd64 SKIPPED, no verde global.
3f86568 publicado cona2c05eb añade copia pausada (POST de definición seleccionada/nuevo UUID)
y DELETE versionado/204 con confirmación/READ automático y sin retry, mismo
worker/resultado/API. Timeout o404/lista vacía no confirma borrado; no cancela
físico ni pierde historial.496 focalizadas Windows/Linux PASS, compile7/pip/diff.
Push autorizado cumplido; CI39631658185 FAILURE ambos intento1 por cuota uploader:
1741/1696 UI/API ejecutadas PASS+8 OpenAPI omitidas/job, scripts30 amd64/media27
ARM64 PASS; media amd64 SKIPPED tras uploader. No CI verde ni nuevo borrado/rerun.
Auditoría/diseño humano
Smart Rules terminados en DESKTOP_API_AUTOMATION_AUDIT.md y aceptados por usuario:
misma API/scopes/tabla v7, crear pausada y editar/eliminar solo pausadas;
activas en lectura/409 al mutar, sin enable/pause ni efecto sobre feed Edge.
Checkpointeca5d69 publicado, docs-only sin run nuevo. Web0fda12f publicado implementa
los5 endpoints humanos sobre Core v7 existente/OpenAPI, sin nueva DB/migración.
297 Laravel/2965 aserciones memoria PASS,3 Core MariaDB reales25 aserciones PASS,
incluido lock concurrente/412;48 finales/PHP-l8/Pint/diff PASS. Rutas/schemas
OpenAPI previos/manifest Mobile/feed Edge intactos. Push autorizado cumplido
Web0fda12f/Desktopb6d3083/99eb7e7. Propia CI Web39658334073 SUCCESS backend/frontend
intento1:297 Laravel/2965 aserciones,20 Node/audits/build PASS; Desktop docs-only
sin run nuevo. Consumidor b8ffcbf publicado con7f58485 usa misma sesión y Decimal exacto,
create pausada/PATCH/DELETE versionado, sin retry/DB.32 nuevas+guarda CI y387
focalizadas Windows/Linux PASS sin skips; compile3/pip/diff PASS. Propia CI
39664964900 FAILURE ambos intento1 por cuota uploader:1772/1727 UI/API ejecutadas
PASS+9 omitidas/job, scripts31 amd64/media27 ARM64 PASS; media amd64 SKIPPED,
sin verde integral/borrado/rerun.6e685ea publicado con3e9efe6 prepara controller heredando
lifecycle existente y fuente completa/catálogos,32 nuevas+guarda CI y455
Windows/Linux PASS, compile6/pip/diff PASS. Propia CI39689732207 FAILURE ambos
intento1 SOLO cuota uploader,1804/1759 UI/API ejecutadas PASS+9 omitidas/job,
32 controller/source por job. e7c90a5 publicado con4ad81db conecta lista/editor opcionales con
misma sesión/timer, decimales exactos y control de pausadas;477 Windows/Linux
PASS sin skips, compile5/pip/diff. Propia CI39691397787 FAILURE ambos SOLO cuota
uploader,1821/1776 ejecutadas PASS+9 omitidas/job; media amd64 SKIPPED.
Avisos auditados y consumidor203c141 publicado con59a8ff6, misma sesión y permiso específico
de revisión humana para operador/admin, no WRITE administrativo ni resolución.
677 Windows/Linux PASS sin skips y7 Laravel256 aserciones memoria PASS.
Propia CI39696266972 FAILURE ambos SOLO cuota uploader,1846/1801 ejecutadas
PASS+10 omitidas/job; media amd64 SKIPPED. Panel/owner API opcionales d6f677c
publicado con4d81286: misma sesión, BackgroundCall/reader/timer existentes, páginas100 y
conteos explícitos; acuse una vez+READ automático sin Core/lease/resolución.
710 Windows/Linux PASS sin skips. Main aún Core; ver DESKTOP_API_ALERTS_AUDIT.md.
No habilitación física ni operación offline validada.
Propia CI39697606288 FAILURE ambos SOLO cuota uploader:1878/1833 ejecutadas
PASS+10 omitidas/job, media amd64 SKIPPED. Auditoría Usuarios/Preferencias
completada: DESKTOP_API_ACCOUNTS_AUDIT.md. Política de preservación/bajas/
provisión aceptada DEC-089;36fa72f/f613e0c y Web abf4922 publicados.
Web df73bfc y Desktop4881113 publicados; CI Web39722815597 SUCCESS ambos intento1:
350 Laravel,6 MariaDB,20 frontend/audits/build. fc619d7 Web publicado añade
lista/consulta/alta administrativa por sitio, misma auth y dedupe mínimo sin
fingerprint de password.374 Laravel,8 MariaDB Windows/Linux y96 Desktop PASS.
CI propia39726180266 SUCCESS ambos intento1:374 Laravel,8 MariaDB,20 frontend.
4786844 publicado completa edición/estado/baja lógica/reset de otras cuentas con
ETag y servicios existentes;402 Laravel/10 MariaDB Windows/Linux/96 Desktop
PASS; propia CI39727051115 verde ambos intento1:402 Laravel/10 MariaDB/20 frontend.
Consumidor Desktop342c93c LOCAL: APIAccounts/sesión común, nueve operaciones,
perfil con scope fijo para ambos roles y WRITE administrativo separado.670
regresiones Windows/Linux PASS;33 nuevas más guarda CI. Sin secretos en DTO ni
replay;422 conserva sesión, password propia confirmada/incierta exige relogin
sin afectar generación posterior. Gate push/CI; después owner/controller y
formularios existentes. No Main migrado.
Autoridad OFF/scheduler,
root Main/cámara, cuentas, resto de ports y
aceptación conservan límites/gates, no B completa.

## Trabajo restante finito y orden

DEC-088 amplía obligatoriamente el cierre de #27 con operación local offline
en Jetson y cuenta de recuperación propia limitada, incluida entrada tras
reinicio sin sesión API. Ver DESKTOP_LOCAL_OFFLINE_REQUIREMENTS.md / A13–A18.
No es un segundo login cotidiano ni permiso para el fallback Core implícito
prohibido por B. Diseñar la excepción local y su arbitraje antes del wiring
definitivo; sensores/actuadores/cámara locales y autonomía Edge deben quedar
implementados/aceptados en esta misma issue, no solo los ports online.

1. Formulario/controller API preparado/probado en cf45fc1; integración Main
   pendiente hasta cubrir rutas de dominio. No usar su resultado en el setter
   Core actual ni activar un login que abra mutaciones incompatibles.
2. Migrar ports de lecturas/mutaciones Desktop a API con la misma sesión.
   Catálogos preparados en a5c0c2f y ciclos/telemetría en c30c98f; siguiente:
   fuentes d6b973c/Web874339c publicadas y wiring opcional de widgets/modal en
   91e871c/3db1c52 publicadas con d567256. Actuadores/características opcionales
   solo lectura c13674d publicada con6fb5f99. Consumidor commands/dosing c7d5941
   publicado conff38b18; controller a811ab3 publicado conabdca0f. Writer opcional
   Actuadores/modal73a23fc publicado cona58ef69 (CI bloqueada por cuota). Auditoría
   Automation/Reglas completada y lector7e309aa publicado conf300aeb, CI también
   bloqueada por cuota pese a limpieza autorizada/cumplida. Consumidor create/
   update versionado d36da49 publicado conc558d5d (CI39495437655 cuota uploader).
   Controller76539fb publicado con053f828 (CI39500819490 cuota uploader).
   Wiring opcional f6fa780/26529ea publicado (CI39509710857 cuota uploader).
   Datos de historial Web2256351/Desktop5135638 publicados conbf3ab65; modal
   existente88a370c publicado con4d38cd9, refresco automático probado.
   Webbc289da publicado/CI verde.3f86568/a2c05eb duplicar/eliminar publicados,
   CI39631658185 bloqueada por cuota arriba. Gestión humana Smart Rules aceptada
   e implementada/publicada Web0fda12f con CI propia39658334073 verde, sin cambiar
   feed Edge ni habilitación. Consumidor Desktop b8ffcbf/7f58485 publicado;
   CI39664964900 cuota uploader, sin fallo de tests ejecutados ni CI verde.
   Controller/fuente6e685ea/3e9efe6 publicado/CI39689732207 cuota uploader.
   Lista/editor opcionales e7c90a5/4ad81db publicados con misma sesión/timer/worker,
   sin fallback/enable/pause/otra identidad. CI39691397787 cuota uploader.
   Avisos auditados; consumidor203c141/59a8ff6 publicado/CI39696266972 cuota
   uploader. Panel opcional d6f677c/4d81286 publicado con READ/ACK en worker y
   actualización automática, sin Main; CI39697606288 cuota uploader.
   Auditoría Usuarios/Preferencias completada; política aceptada DEC-089 en
   DESKTOP_API_ACCOUNTS_AUDIT.md. Web abf4922 publicado protege bajas/aprobación;
   df73bfc y fc619d7 publicados/CI verde preparan esquema/perfil propio y
   lista/consulta/alta.4786844 publicado/CI verde completa edición/estado/baja/
   reset API; consumidor342c93c local, owner/formularios y rutas Core restantes pendientes.
   Contratos humanos restantes siguen pendientes según auditoría.
   Selección preparada en8370c18 sobre
   la extensión atómica Web4cbe5a8 publicada. Revisar readings vacías y
   alcance real de páginas/últimos datos.
   Conservar workers/guardas útiles, filtros y refresco automático; no convertir
   fallos de escritura en reintentos automáticos. No doble INSERT Core + POST
   para commands/dosing; conservar resultado ambiguo y sent != ACK.
3. Completar contratos aditivos faltantes en v1: gestión de usuarios, edición
   de perfil/password y recuperación. Reutilizar cuentas/servicios del backend
   Web; documentar autorización, validación y revocación, probar Laravel aislado
   y actualizar OpenAPI. No reset local ni cambios incompatibles para Mobile.
   Auditoría2026-10-21 reproducida: baja física de único admin y aprobación sin
   membresía corregidas en abf4922 publicado, con política DEC-089 aceptada.
   Schema personal y perfil/password propios compartiendo reglas Blade
   publicados en df73bfc/CI verde; campos nullable preservan datos sin inferencia.
   fc619d7 publicado/CI39726180266 verde prepara lista/consulta/alta con dedupe
   en auth sin fingerprint de password; repeat409+Location, no credenciales
   reaplicadas.4786844 publicado/CI39727051115 verde añade edición/estado/baja/reset de otras cuentas,
   versiones fuertes, último admin y token revalidados bajo bloqueo. No schema/
   roles/reset propio nuevos. Consumidor342c93c local probado con sesión API
   común y scope fijo profile:write sin abrir WRITE general al operador.
   Tras push autorizado/CI: owner/controller BackgroundCall, intents single-use
   de secretos y READ automático tras escritura/conflicto sin replay, después
   formularios existentes. Recuperación sigue enlace al broker Web, no otro reset.
4. Integrar Main y cámara con UNA instancia API. Retirar del arranque normal
   login Core, selección de rol que pretenda autorizar y login API adicional
   de cámara; retirar DB directa de las rutas migradas. Probar ambos roles,
   cambio de cuenta/sitio, expiración/revocación y caída de red.
5. Verificar cierre/operación conjunta según DEC-090 aceptada2026-10-23:
   logout/exit B no apaga cultivo; desconecta UI/vídeo, corta admisión y espera
   trabajo iniciado. Apagado explícito autorizado/Edge autónomo por verificar;
   B no autoriza usar tokens humanos revocados ni inventar principal de servicio.
   Conserva barreras DEC-082/083; solo sustituye sus OFF automáticos en B.

Historial/PDF preparado2026-10-23 en e1504da: misma fuente API/sesión y vista
existente, sin Core fallback; recorrido completo por cursores, periodos locales,
ausencia sin ceros, refresh60s visible y PDF del clic en coordinador existente.
1203 regresiones/179 finales Windows/Linux PASS; no Main ni CI propia publicada.
Pendientes de activación: alinear readings vacío de feed/schema Web, cámara con
identidad compartida y root/espera. Coste O(N)/backfills, no snapshot SQL global;
ver DESKTOP_API_HISTORY.md. No cerrar B/#27 por completar este puerto.

No finalizar B por mostrar un login exitoso: todas las rutas alcanzables deben
respetar identidad API, sin fallback Core implícito. Producción sigue Disabled
hasta completar transporte/autoridad/aceptación. Servidor, relay, calibración y
pruebas físicas siguen separados.

## Evidencia de este bloque

32 pruebas nuevas en [test_api_identity](../../tests/test_api_identity.py), más
una guarda de cobertura en [test_linux_packaging](../../tests/test_linux_packaging.py).
128 tests finales PASS Windows (1.481s) y Linux Python3.10 (3.048s): contratos/
transporte/sesión de cámara, controlador Qt, auth/errores de identidad, UX y
packaging. Publicado con ceb16f6 por autorización posterior: CI39333789520
SUCCESS ambos intento1,1355/1310 UI/API,32 casos nuevos confirmados por job,
scripts16/media27 ambos/runtime/lifecycle/renders/artifacts verdes. No cubre
el formulario posteriorcf45fc1 ni autoriza su publicación automáticamente.

Dos casos usan sesión + adapter + transporte reales con respuestas HTTPS
controladas: no son una sesión contra Laravel desplegado. Compilación de nueve
archivos, pip check y diff checks PASS. Un comando inicial de UI incluyó por
error test_desktop_ux (inexistente): produjo ImportError además de 31 tests
verdes; corregido a test_desktop_ux_regressions, suites finales sin omisiones.
Linux: contenedor efímero sin red, workspace solo lectura y temporales en /tmp;
sin MariaDB persistente. Ningún cambio Web/Mobile/Edge/Firmware ni servidor.
