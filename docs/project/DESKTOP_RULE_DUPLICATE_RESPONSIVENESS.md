# Automatizaciones — duplicación pausada fuera de Qt

2026-10-16. Fase31 / PERF-01 / HD-022 / #27. Implementación e68b8ce publicada
con08c5c02; propia CI38882119558 SUCCESS ambos intento1. Sin SQL, dependencias
o contratos nuevos.

## Auditoría y alcance

AutomationView.duplicate_rule llamaba service.duplicate en Qt. AutomationService
consulta la fuente y delega en AutomationRepository.duplicate_rule: nueva conexión/
transacción, bloqueo de fuente, inserción de regla/calendario/días, commit y
lectura de la nueva regla. Conserva created_by_user_id de la fuente, fuerza
is_enabled=False y next_run_at=None. No genera control físico. No se cambia esa
semántica ni se asigna otro creador por el usuario actual de UI. El fallo de
get_rule posterior al commit no implica rollback ni autoriza repetir la copia.

Solo se mueve Duplicar en AutomationView(defer_load=True), la ruta Home.
Standalone/defer_load=False mantiene compatibilidad síncrona. Crear, editar,
activar, eliminar y WRITEs Smart Rules/control siguen síncronos: se auditarán
aparte. No se agrupan acciones con efecto operativo ni se cambia actor,
transacción/versión esperada, retry, sent/ACK o desired/reported.

## Aceptación / resultado

- Se comprueba contexto usuario/epoch al entrar y antes del despacho. Worker
  captura solo puerto service.duplicate y source_uuid como str, nunca dict de
  tarjeta, QWidget, getter de actor ni conexión/cursor creados en Qt. El servicio
  conserva su factory de conexiones, no una conexión compartida del hilo UI.
- Dispatch es aceptación, aun en pool sin empezar. Hide/close/sesión/destrucción
  posteriores no cancelan ni revierten una copia aceptada. Antes de aceptar,
  una intención caducada no llama al servicio. No retry automático del WRITE.
- Devuelve solo bool/mensaje público, no fila nueva, perfil o excepción privada.
  Solo confirma un dict con UUID canónico distinto de fuente (comparación UUID,
  no solo casing), is_enabled False/entero0 estricto y next_run_at explícito None.
  None/bool/IDs inesperados/fila activa/calendario programado/excepción no
  confirman. Resultado devuelto como pausado no garantiza ausencia de cambios
  concurrentes posteriores por otro cliente. No desactiva automáticamente nada.
- Error desconocido recibe allowlist/fallback existente y log solo tipo,
  componente/operación/outcome, sin UUID, SQL o diagnóstico privado. Un error
  post-commit no se anuncia como rollback efectivo.

## Slot / reconciliación

RuleWriteLifecycle mantiene slot/pending independiente del decorador de
interacciones, que termina al despachar. La guarda persiste hasta resolver la
relectura e impide duplicar, otras mutaciones/formularios e historial de esa
página. SmartRuleView inicializa la misma infraestructura pero no despacha
WRITEs nuevas. No es exclusión global entre páginas, procesos o clientes.

Una READ anterior pierde delivery y no libera busy. Refresh durante WRITE se
coalesce; al terminar se relee una vez para la página visible actual, esperando
el reader si aún está ocupado. Se muestra «Duplicando…», lista/contadores sin
fabricar cero y aviso de operación aceptada. No se libera a la fuerza un slot
SQL en vuelo. Cambio de sesión/epoch descarta el aviso viejo; si oculta, relee al
mostrar; al destruirse, Qt desconecta presentación, no aborta el callable.

La confirmación visible se entrega tras READ y una nueva comprobación del
contexto. Fallo READ/render/dispatch de relectura tras copia confirmada se
presenta separado («Copia confirmada como pausada» / lista no actualizada), sin
repetir la copia. Una READ coincidente no transforma WRITE ambiguo en confirmado.
No se usa «No se envió» para un WRITE ya aceptado que cambió de sesión después.

## Verificación

17 nuevas sobre AutomationView(defer_load=True), no fixture del Home completo:
clic Duplicar real, timer vivo/threads worker-delivery, ID capturado, resultado
acotado; filas/UUID/casing/estado/calendario inesperados/errores privados y
validación fija; duplicados/acciones cruzadas/refresh; hide/show mismo u otro
actor, cambio sin hide, job aún en pool y cierre/destrucción; READ anterior,
reconciliación lenta/fallida/render fallido, dispatch de WRITE/relectura fallido,
guardas antes de aceptar y hide durante READ. Caso con servicio/repository reales
y conexión inyectada verifica creador original, copia pausada/sin ejecución,
commit una vez y lectura post-commit fallida sin segunda copia.

17 nuevas y90 focales intermedias offscreen PASS (esa matriz no incluía todavía
los dos últimos casos nuevos). **146/146 finales Windows Qt nativo, Linux vendor
y Linux venv system-site-packages PASS**. **856/856 oficiales** fresh Corev7/
MariaDB10.6 temporal, verificador/cleanup y ausencia del contenedor exacto
`hydrobox-automation-repository-test-20261016033425-424879` confirmados.
Compile/pip check/diff/staging revisados PASS. Sin rerun remoto.
Triggers/comandos y guard de cobertura presentes en ambos jobs.
QA ignorado `.hydrobox-review-20261016/rule-duplicate/`, sin .env ni DB persistente.

Push previo99d2baf/d61316f cumplido: propia CI38880774819 SUCCESS ambos intento1,
SHAd61316ff97943dd8f27fa5e52bf71e13c0a182df,700/655 UI/API,19 registro en cada
arquitectura,15 scripts y ambos27 media/renders/runtime/upgrade/remove/artifacts.
Sin rerun/SIGSEGV nuevo. Ese run acredita alta gestionada, NO esta duplicación.

Después, push autorizadoe68b8ce/08c5c02 cumplido: CI38882119558 SUCCESS ambos
jobs intento1, SHA08c5c025257ab3e5742192c48ea71e7f6d3f0947.717/672 UI/API,
17 pruebas de duplicación por arquitectura,15 scripts y ambos27 media;
pipeline runtime/renders/artifacts verde, sin rerun. No rehacer este bloque.
El sucesor 181655f comparte writer/pending con creación pausada y preserva
las17 regresiones; publicado con 2ddf6e5, CI propia 38885230796 SUCCESS ambos
intento 1, 736/691 UI/API y19 de creación por arquitectura.
DESKTOP_RULE_CREATION_RESPONSIVENESS.md. Revisión UI posterior local:
DESKTOP_REVIEW_20261016.md; su propia CI sigue pendiente.

## Pendientes / límites

No cancelación SQL, durabilidad extra ni SLA/menor latencia/RSS demostrados.
La copia puede haber persistido aun perdiéndose proceso/conexión. No captura,
servidor, JetPack/relay/hardware ni nueva autorización DB. No cambiar SQL,
policy física o framework por este slice. PERF-01/#27/CTRL-01/OPS-01 abiertos.
Después de verificar el sucesor local, auditar otras WRITEs de reglas por operación,
preservando actor/versión/resultado ambiguo y separando activación/control físico.
Volumen/paging/disco/draw Historial, CI-01, manuales/aceptación siguen pendientes.
