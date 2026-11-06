# Calendarios Edge: admisión, autoridad y convivencia

2026-11-03. #27/Fase31. Diseño de integración sobre el mismo store, coordinador,
escritor y worker. Cursor/reserva SQLite12 ya implementados en b69ccd2. No es
un nuevo motor ni evidencia de ejecución autónoma terminada.

## Resultado de la auditoría

- DEC-076: una intervención externa vigente suprime umbrales temporalmente;
  el hold es configurable,300s por defecto. No cambiar esa duración aquí.
- DEC-095: cinco minutos de prioridad manual local por actuador suprimen reglas/
  horarios y rechazan órdenes centrales; salida de UI no envía OFF ni los acorta.
- El actor del contrato local v1 solo reconoce smart_rule y local_recovery.
  CommandCoordinator.submit tampoco admite actor calendario. Reutilizarlos como
  etiqueta falsa perdería identidad, autoridad e idempotencia.
- SmartRuleRunner ordena umbrales por prioridad,OFF yUUID; el antiguo calendario
  Core ordena por next_run_at eID numérico. Ese ID no es portable ni define una
  precedencia explícita entre dos estados opuestos en el mismo instante.
- automation_occurrences_local conserva definición completa/versión/hash/revisión,
  execution_uuid por calendario/instante. Cursor y reserva pueden incluirse en la
  transacción del escritor mediante AutomationPlanner.plan_in_transaction.
- El importador actual de hechos y Sync existentes ya separan registro de envío/
  ACK. No duplicar esa arquitectura ni fabricar otra orden central para historia.

## Política de convivencia

Safety físico conserva su prioridad máxima. La prioridad local manual sigue
intacta. Un calendario admitido aplica el hold externo existente sobre umbrales,
sin renombrar su procedencia como external. Al vencer, umbrales reevalúan evidencia
actual como hoy; no se mantiene un target garantizado contra safety.

DEC-098 aceptada expresamente en esta sesión: entre calendarios set_state del
mismo actuador y EXACTO instante UTC gana Apagar; los candidatos opuestos quedan
omitidos, sin guardarse para ejecutar después. Si piden lo mismo, elegir UUID de
calendario menor como desempate técnico estable y registrar los demás como
redundantes, sin varios WRITE idénticos. No ordenar UUID como fecha/autoridad.

Instantes distintos mantienen orden cronológico y misfire del cursor instalado;
no agruparlos como simultáneos ni reemplazar su historia por el último valor.
Una intervención local vigente consume la ocurrencia afectada como omitida,
con razón original durable y sin retenerla para después de los cinco minutos.
No aplicar este desempate a run_for o dosificación: aún no son acciones admitidas
por el primer tramo de registro físico y necesitan diseño/calibración propios.

## Registro versionado preparado

hydrobox.local-command-registration.v2 tiene actor automation con UUID/versión de
calendario, execution_uuid, scheduled_for y definition_hash; autoridad original
explícita en authority_change_uuid. CommandUUID se deriva de executionUUID con
otro namespace de nombre, ambos estables y sin versión. Espejo de schema/fixtures
y validadores puros preparados, sin endpoint/productor/serial conectados.
Ver Web docs/sync/local-command/v2/README.md y Desktop protocol/local-command/v2.
V1, local recovery y smart rules existentes permanecen estrictos e intactos.

## Transacción de admisión futura

1. Preparar candidato temporal con definición/versión/hash e identidad de
   ocurrencia, autoridad automática original y sesión física. Si no existe cabeza
   causal, inicializarla con mecanismo existente antes de formar candidato;
   inicialización no habilita actuar. No recapturar autoridad tras esperar cola.
2. El único escritor revalida reloj/misfire, versión activa/cursor/acción,
   autoridad original automática, prioridad manual y contradicciones inciertas.
   Resolver candidatos simultáneos antes de ofrecer un WRITE; después de esperar,
   revalidar también conjunto/definiciones ganadoras. Ningún cálculo de UI concede
   permiso ni crea un segundo reloj/ejecutor.
3. En MISMA transacción: plan_in_transaction, reserva/avance CAS, decisión de
   conflicto/omisión si corresponde; para ganadora, intención/registro original,
   hold e intento. Fallo de cualquiera revierte todo. Reserva duplicada no se
   convierte en otro COMMAND. Una ocurrencia reservada sin admisión no es replay.
4. Solo tras commit, I/O guardada. Tiempo/boot/versión/hash/actuador/capabilities y
   límites se comprueban en su frontera existente. Intervención/edición invalida
   candidatos no admitidos. Persistencia fallida nunca avanza cursor ni genera ACK.
5. Tras incertidumbre de I/O, conservar UUID/parámetros/sesión/autoridad originales;
   resolver con QUERY/evidencia, nunca COMMAND automático con otra sesión. Un
   reinicio no transforma reserva antigua en nueva orden física.

La decisión de omisión tendrá evidencia durable original en el journal y enlace
por execution_uuid; no disfrazarla de fallo/ACK Arduino ni cambiar retroactivamente
el recorded/skipped original. Definir su publicación de historial antes de componer
el runtime. SQLite/SQL aditivos solo si pruebas reales muestran que las tablas/
journal existentes no bastan, no añadirlos por comodidad.

## Receptor e historia central preparados localmente

Web0bdeef9 implementa selección explícita de schema del endpoint existente,
sin relajación v1. Ver v2/RECEIVER.md y CURRENT_STATE para pruebas/publicación.
Diseño implementado:
Importar intención/procedencia/enlace de ocurrencia con sus restricciones únicas
por comando y calendario/instante, todo o nada. La proyección de acción usa el
snapshot original, no el calendario editado. No exigir is_enabled actual para
aceptar historia autenticada; regla/actuador histórico deben pertenecer al scope.
Recibo antiguo se resuelve antes de ventana temporal como en el importador actual.

Cadena de autoridad histórica original antes de aceptar registro v2; nunca recapturar
la cabeza actual ni usar un recibo como habilitación física. Mismo outbox/Sync y
gate registro→recibo durable→resultados. Estado de ejecución central respeta
DEC-028: dispatched no equivale a ACK ni reportado. Ocurrencias omitidas requieren
proyección explícita sin command ficticio. Core10/SQLite12 aún sin cambios nuevos.

## Almacenamiento y Sync de hechos preparados, sin ejecución

Implementado localmente2026-11-04; ver DESKTOP_AUTOMATION_FACT_SYNC.md y
CURRENT_STATE para evidencia y publicación. Auditoría de partida: command_inbox
tenía CHECK de tres orígenes y los filtros
Sync solo reconocen smart_rule/local_recovery. Usar automation exige SQLite13:
reconstrucción transaccional de esa tabla para ampliar SOLO el CHECK, preservando
filas/enlaces existentes. Desactivar FK solo antes de esa migración, comprobar
foreign_key_check antes de COMMIT y restituir enforcement incluso tras fallo.
Probar fresh, upgrade12 con cadena/recibos y fallo después del DROP/rollback.
No tocar Core10 ni aplicar migraciones a bases reales por este desarrollo.

Selección explícita v1/v2 compartida para transporte/store/Sync, manteniendo los
validadores cerrados originales. Automation requiere transacción del owner,
ocurrencia recorded y snapshot/acción/hash originales más generación automática
histórica del mismo scope. Guardar hecho no agrega ese origen a pending_commands:
queda excluido del recuperador físico hasta implementar admisión propia.

El mismo outbox ordena autoridad original→hecho v2→recibo durable→resultados.
V1 recuperación conserva hecho→autoridad local. Filtrar dependencias antes de
LIMIT en SQLite evita que muchos v2 esperando autoridad oculten un v1 listo que
necesita la cadena; no otra cola/worker ni barridos crecientes. Validar recibos/
hashes originales en Python antes de HTTP y antes de exportar resultados;
corrupción/conflicto se bloquean explícitamente. Reinicio/respuesta perdida
reintentan HTTP con mismo cuerpo/UUID, nunca serial ni una autorización actual.

## Ingreso interno set_state preparado: guardado dentro del escritor

Implementado localmente; ver DESKTOP_CALENDAR_PHYSICAL_ADMISSION.md para evidencia
y CURRENT_STATE para publicación. Sin composición automática: submit_calendar en el MISMO
CommandCoordinator. Recibe definición/instante candidatos y UUID de autoridad
capturado antes de esperar. Rechaza generación ausente/local/cambiada, versión/
hash/baja/prioridad/contradicciones y capacidades no válidas después de esperar.
AutomationPlanner.plan_in_transaction une cursor/reserva a intención/outbox/
marca de admisión/intento en el mismo COMMIT del callback síncrono send_guarded.
Si el próximo instante ya no coincide o fue skipped/duplicate, no escribir.

No renovar deadline al esperar: hecho conserva el plazo físico original y TTL
restante >=100ms; guardar requested_ttl_ms para identidad del llamador. Revalidar
sesión/deadline después del COMMIT en PhysicalLink existente. Un fallo allí ya
es ambiguo: recuperación y duplicados solo QUERY con misma sesión/UUID, nunca
COMMAND. Metadata sin marca+snapshot+intento original no entra en recuperación.
La marca no equivale a permiso: verificar cuerpo/hash/ocurrencia/autoridad/intento.

Probar I/O retenida, edición/intervención mientras espera, rollback de cada
frontera, respuesta perdida, sesión nueva y ausencia de ACK/WRITE repetido con
serial simulado. No runner/arbitraje OFF ni endpoint/IPC/hardware nuevos por
este ingreso; componer solo después del conjunto de políticas/omisiones.

## Arbitraje dentro del ingreso, preparado localmente

DEC-098 aplicada al conjunto releído bajo el escritor: ganador OFF/UUID estable,
cursores/reservas/intento y omisiones de perdedoras en el mismo COMMIT. Reserva
temporal no se reescribe; resolución durable original separada en journal, sin
comando/ACK ficticio, con vínculo de grupo para impedir segunda admisión. Preview
READ comparte cálculo con escritura.703 Edge por plataforma verificados; ver
DESKTOP_CALENDAR_STATE_ARBITRATION.md y CURRENT_STATE para cifras/publicación.
Falta publicar historia central de esas omisiones antes de componer runtime.

## Secuencia finita y evidencia necesaria

1. Contrato puro v2 de set_state y pruebas PHP/Python/mirrors: publicado y verificado. Receptor HTTP local Web0bdeef9 preparado.
2. Receptor transaccional local Web0bdeef9 verificado sobre Core temporal: duplicados,
   colisión de UUID/ocurrencia, pausa/edición/baja, pérdida de respuesta, scope,
   generación histórica, rollback y cero despacho/feed/desired. Publicar primero.
3. Transporte/store/Sync de hechos preparados; falta admisión/recuperación
   set_state en mismo coordinador: serial simulado,
   espera/edición/prioridad/empates, reinicio y ausencia de COMMAND repetido.
4. Completar run_for/dosis, calibración/evidencia y omisiones; retirar ejecutor
   anterior del sitio y componer feed+calendario en worker existente. No declarar
   A17 terminado con solo tres set_state ni dos ejecutores simultáneos.
5. Integración/cámara local/serial real/HIL y aceptación A13–A18 autorizados.
   A19–A21 después del bloque Desktop; #27 sigue OPEN.

Todos los tests actuales de esta preparación son sintéticos, sin DB persistente,
credenciales, captura, aprovisionamiento Jetson/servidor ni acción física.

## Auditoría previa al runner compuesto — 2026-11-05

Admisión interna set_state/run_for y Sync de omisiones con/sin ganador ya
preparados; SHA/CI/pruebas actuales en CURRENT_STATE. No confundir los límites
históricos del primer tramo con el código presente. Composition todavía solo
instala SmartRuleWorker y feed de umbrales, no AutomationFeedCoordinator/runner.

Antes de componer, cerrar dos puntos del diseño original: el hold externo sobre
umbrales debe instalarse atómicamente al admitir calendario y conservarse tras
reinicio, sin recapturar duración en duplicados. Para otro calendario posterior,
distinguir hold cuya orden original es automation de intervención manual/remota;
la guarda de incertidumbre y la autoridad local siguen independientes. No borrar
holds ajenos ni suprimir safety; reutilizar tabla/política existentes.

La supresión por prioridad manual y el misfire requieren decisión terminal
original sin reenvío atrasado. Las omisiones1/2 actuales no admiten razón genérica
sin ganador/testigo: diseñar proyección explícita antes de ampliar contratos,
nunca fabricar un ganador para registrar esa supresión. Selector/cursores ya
existen; no otro motor, cola, scheduler o fuente de verdad. A19 después de Desktop.

Implementación local del hold2026-11-05: mismo callback instala periodo configurado
atómicamente; siguiente calendario valida su admisión original, global primero.
46 focales y805 Edge por plataforma PASS con skips esperados; SHA/CI exactas en
CURRENT_STATE. La segunda brecha (decisión terminal de supresión/misfire) y
composición aún pendientes. No suponer que cerrar esta convivencia activa runner.

## Siguiente unidad: supresión terminal local, sin contrato compartido nuevo

Primero preparar decisiones internas en journal/cursores actuales para misfire,
prioridad manual vigente y cambio de autorización mientras esperaba el escritor.
Conservar ocurrencia/definición/revisión/fecha y prueba original (referencia de
autoridad o copia de hold), sin crear comando/ganador/ACK. La lectura posterior
valida originales, no el head/hold/reloj actuales. Resolver y avanzar cursor en
una transacción; el código que rechaza después del commit no debe deshacer esa
decisión ni volver a ejecutar la tarea al expirar prioridad o reiniciar.

Misfire se comprueba contra gracia de definición original. Prioridad local valida
el head vigente al decidir y conserva su cambio inmutable después. Hold externo
conserva periodo original y scope global/actuador; cambio de autoridad comprueba
cadena causal, sin adoptar un UUID ajeno. Skip no admite actuación física.
No ampliar Sync/Web/Core ni publicar estos hechos hasta diseñar y probar su
representación explícita. El journal local es preparación de runner, no piloto
completo ni historial central ya integrado. Composición espera esas pruebas.

## Runner interno preparado — 2026-11-05

AutomationRunner ofrece tick sobre el mismo planner/coordinador/store/clock;
no crea bucle, worker, transporte o API. Consume copia completa local, sin red.
Inicializa autoridad automática solo para un ganador reversible mediante el
mismo constructor usado por recuperación local, verificando sitio/dispositivo.
No necesita login humano para el funcionamiento automático; metadata no concede
admisión física. Conflictos sin ganador no crean siquiera autoridad innecesaria.

OFF/empates/conflictos usan selector y escritor originales. Prioridad vigente
consume la ocurrencia; tras reinicio se comprueba también el intervalo histórico
local, incluidas renovaciones: [inicio, retorno). Un calendario exactamente al
retorno usa la nueva generación. UTC ambiguo o cadena incompleta no se convierten
en permiso de actuación. Se conservan límites negociados/TTL y recuperación QUERY;
un envío incierto no vuelve a COMMAND desde otro tick.

El snapshot completo se valida antes de exponer candidato. El recorrido cede
entre lotes32, siempre fuera de transacción; el escritor revisa catálogo y cursor
actuales. No hay escritura de cursores/journal por calendarios futuros idle.
Fallos durables StoreError se propagan, no se ocultan como bloqueo temporal.
Acciones no soportadas no toman calibración del feed; duración fuera de capacidad
no actúa y puede vencer según su gracia original. No ACK ficticio.

57 focales y840 Edge enumeradas por plataforma PASS con skips previstos.19 nuevos
casos; incluye refresco entre lotes con OFF, scope ajeno, bootstrap, pérdida de
respuesta, renovaciones, primer recibo tardío y UTC incierto. Pruebas/SHA/CI en
CURRENT_STATE. Medición idle10000 local: journal_delta0; gap cooperativo0.912s
bajo pruebas paralelas, sin acreditar rendimiento Jetson/10000 envíos simultáneos.

PENDIENTE: representación central explícita de nuevas supresiones, composición de
pull/feed y tick dentro del worker existente, dosing/calibración y HIL. No activar
composición ni publicar journal privado por omisión1/2 con un ganador inventado.
No piloto ni cierre de A17/#27 por preparar esta clase.
