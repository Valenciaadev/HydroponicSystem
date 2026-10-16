# Automatizaciones — creación pausada fuera de Qt

2026-10-16. Fase31 / PERF-01 / HD-022 / #27. Implementación 181655f publicada
con 2ddf6e5; CI propia 38885230796 SUCCESS ambos intento 1.
Sin SQL, dependencias o contratos nuevos.

## Auditoría / alcance

AutomationView.create_rule calculaba definition en Qt tras catálogos/editor y
llamaba create_automation en Qt. AutomationDialog nuevo ya produce enabled=False
y created_by_user_id del contexto aceptado. AutomationService normaliza acción/
calendario y deja next_run_at=None estando pausada; AutomationRepository inserta
regla/calendario/días en su conexión/transacción, hace commit/cierra y consulta
get_rule. Fallo de esa última READ puede ocurrir con creación ya persistida.

Solo crear Automatizaciones defer_load=True (ruta Home) pasa a worker. Editor,
validación de formulario y captura de la definición siguen en Qt. La lectura
de catálogos conserva su worker previo; aquí no se reimplementa.
Servicio/SQL/creador/pausa/calendario no se reescriben. Crear Smart Rules, editar,
activar/eliminar y control físico se auditarán aparte; no se mueven aquí.
Standalone/defer_load=False conserva ejecución síncrona. No nuevo framework,
autoridad DB, actor/versión esperada, retry ni sent/ACK o desired/reported.

## Snapshot / aceptación

- Tras aceptar editor, se verifica usuario/epoch antes de capturar y despachar.
  AutomationCreateSnapshot frozen contiene pares clave/valor planos; secuencias
  se copian a tuplas recursivas (weekdays sin alias mutable). Se admiten solo
  tipos escalares existentes de la definición, Decimal/date/datetime/time y
  secuencias planas; no widgets/callables/dicts arbitrarios. repr no expone campos.
- Este worker acepta solo enabled=False (o el default False existente), la
  creación pausada real del editor. Un valor inesperado o QWidget en la definición
  se rechaza antes del despacho con el error boundary existente, sin SQL ni
  activar nada. No modifica el contrato del servicio, que no se reemplaza.
- Worker captura puerto create_automation y snapshot únicamente. Construye su
  dict de kwargs en worker; no recibe editor/getter de sesión/QWidget ni conexión
  Qt. Creador y todos los campos se conservan aunque se modifique el dict original
  o cambie sesión después. No recaptura actor. El servicio usa su hora normal al
  procesar; no se cambia algoritmo de calendario/timestamps ni se promete SLA.
- Dispatch es aceptación, incluso aún en pool. Ocultar/cerrar/cambiar sesión/
  destruir después no cancela ni revierte una creación aceptada; intención
  caducada antes sí se descarta. No retry de creación tras error o resultado raro.

## Writer / resultado

Crear y duplicar comparten slot/pending por página, independiente del decorador
de interacción, hasta resolver la relectura. Se generalizan nombres/messages y
request/result con kind; las17 regresiones de duplicación siguen vigentes.
No se abre un segundo writer que solape ambas acciones. Busy «Creando…», aviso
de operación aceptada, lista/contadores no disponibles sin fabricar cero.

La READ anterior pierde delivery y no libera pending. Refresh coalescido espera
WRITE y después el slot READ si seguía ocupado. Mutaciones/formularios/historial
de esa página bloqueados hasta resolver READ. No exclusión global entre clientes.

El helper comparte validación del resultado pausado con duplicación: UUID
canónico, False/entero0 estricto, next_run_at explícito None. Retorna solo bool/
mensaje público, nunca fila completa/excepción privada. None/bool/ID/estado/
calendario inesperados/excepción no confirman. No retry ni rollback fingido por
fallo post-commit. Una relectura coincidente no confirma un WRITE ambiguo.

Aviso visible tras READ y nuevo check usuario/epoch. READ/render/dispatch de
reconciliación fallidos tras resultado confirmado se distinguen de creación;
no segundo SQL WRITE. Hide/show mismo u otro actor no revive aviso viejo. Si
oculta, READ al mostrar; destrucción desconecta delivery, no aborta callable.
Errores privados solo tipo/componente/operación/outcome y fallback/allowlist.

## Verificación

19 nuevas sobre AutomationView(defer_load=True), no fixture Home completo:
clic Nueva y Guardar reales, catálogos/editor/validación Qt, creator/pausa/días
capturados, progreso/thread worker/delivery Qt; dict/lista mutable posterior,
rechazo de QWidget/valor enabled fuera de alcance; filas/errores privados y
validación pública; mutaciones cruzadas/refresh/historial, hide/show/actor,
pool pendiente con snapshot frozen y cierre/destrucción; READ previa/lenta/
fallida/render/dispatch, guardas antes y después de definición/antes de aceptar,
cancelación, hide durante READ. Caso con servicio/repository reales y conexión
inyectada verifica creador7/pausa/next_runNone, días y commit una vez antes de
lectura fallida. No se heredan tests ni se duplica discovery de fixtures.

19 nuevas y67 focales intermedias offscreen PASS. **165/165 finales Windows Qt
nativo, Linux vendor y Linux venv system-site-packages PASS**, perfiles Linux
offline/network none sobre imagen existente; no es JetPack/HIL. **875/875
oficiales** fresh Corev7/MariaDB10.6 temporal, verificador/cleanup y ausencia
del contenedor exacto `hydrobox-automation-repository-test-20261016034625-061979`
confirmados. Compile/pip check/diff/staging completo revisados PASS.
Triggers/comandos y guard de cobertura en ambos jobs CI.
QA ignorado `.hydrobox-review-20261016/rule-create/`, sin .env ni DB persistente.

Push previoe68b8ce/08c5c02 cumplido: propia CI38882119558 SUCCESS ambos jobs,
intento1, SHA08c5c025257ab3e5742192c48ea71e7f6d3f0947,717/672 UI/API,
17 duplicación confirmadas en cada arquitectura,15 scripts y ambos27 media;
pipeline runtime/renders/artifacts verde, sin rerun. Ese run acredita duplicar,
NO esta nueva creación.

Después, push autorizado 181655f/2ddf6e5 cumplido: CI 38885230796 SUCCESS
ambos jobs, intento 1, SHA 2ddf6e5454b24b5ee063a44750088659af4fc88f:
736/691 UI/API, 19 de creación por arquitectura, 15 scripts y ambos 27 media;
pipeline runtime/renders/artifacts verde, sin rerun. No rehacer este bloque.
Sucesor de revisión UI publicado: DESKTOP_REVIEW_20261016.md, revisión3652ffe/
28eccb6 y ajuste ca8a0e8/8bd1201 con sus propias CI verdes. Creación Smart
5d486d2 publicada con044939d en DESKTOP_SMART_RULE_CREATION_RESPONSIVENESS.md;
907 oficiales y197 focales finales por perfil PASS. Propia CI38936085755 SUCCESS
ambos intento1,768/723 UI/API y19 creación Smart ambas. No rehacer Auto/Smart.
Sucesor de edición local: DESKTOP_SMART_RULE_EDIT_RESPONSIVENESS.md.

## Pendientes / límites

Después de verificar/publicar edición Smart, auditar otras WRITE por operación:
edición con actor/versión/estado y activación/eliminación/control
separados según efectos operativos. No mover lo físico de golpe ni introducir
reintentos/rollback/ACK ficticios. No garantía ante pérdida de proceso/conexión,
cancelación SQL, durabilidad extra, menor latencia/RSS o SLA DB/red/Jetson.
Volumen/paging/disco/draw Historial, CI-01, manuales y aceptación integral siguen
pendientes; #27/PERF-01/CTRL-01/OPS-01 abiertos. Sin Jetson/servidor/hardware,
secretos, contratos, deployment ni cambios Web/Mobile.
