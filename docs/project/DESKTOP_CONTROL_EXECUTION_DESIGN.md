# Control Desktop fuera de Qt — diseño aceptado

Estado posterior 2026-10-17: integración conjunta local implementada en
DESKTOP_CONTROL_RUNTIME.md. Main/Views activos usan un owner, READ separado y
espera visible de cierre. El inventario «actual/síncrono» inferior corresponde
al corte de diseño original; preservar historial, no reactivar esas rutas en Main.

2026-10-16. Fase31 / PERF-01 / Desktop #27 OPEN. **DEC-082 Accepted** por el
usuario junto con el push1520256/e17843a (cumplido, sin nueva CI Linux por paths).
Ejecutor aislado6b397f6 publicado/verificado con b887f88:
DESKTOP_CONTROL_OWNER.md,30 propias/117 finales por perfil;1060 oficiales antes
del ajuste final de arranque en ese corte. CI39002637323 SUCCESS ambos intento1,
30 owner en ambos. Bridge Qt94e299e publicado con8749972: CI39004595764 SUCCESS
ambos intento1,25 bridge confirmadas ambas. Preparación c18e01e/e088c52:
factory Core/códigos públicos y heartbeat robusto,20 nuevas +1 variante,
1108 oficiales/cleanup y173 finales por perfil Windows/Linux PASS;
DESKTOP_CONTROL_INTEGRATION_PREPARATION.md. Publicada con c5edb3d;
propia CI39006924900 SUCCESS ambos intento1,961/916 UI/API y15 preparatorias/
14 Summary confirmadas ambas. Auditoría2c50a7e: ocho caracterizaciones/104
focales por perfil PASS. Auditoría publicada con11bc3da, CI39011160167 SUCCESS
ambos intento1,969/924 UI/API y ocho contrato ambas, resto verde. DEC-083 aceptada
2026-10-17 tras explicación: c61c982 implementa inbox/ingestión afín,25 nuevas
sin DB +dos Core;1143 oficiales/cleanup y129 finales por perfil Windows/Linux
PASS. Publicado con b5a282b; CI39084202831 propia SUCCESS ambos intento1,
994/949 UI/API (1 skip cada uno),25 inbox y resto del pipeline verdes.
Delivery Qt posterior aislado:25 nuevas/154 focales por perfil Windows/Linux PASS,
DESKTOP_CONTROL_QT_BRIDGE.md. DESKTOP_CONTROL_TELEMETRY_POLICY.md;
todavía sin integración en runtime. No transporte real,
DB migration, responsabilidad Edge/API nueva ni sustitución del engine.

Baseline publicado d242de9/673dbc0: propia CI38979082421 SUCCESS ambos
intento1,890/845 UI/API (1 skip por job),19 toggle manual/17 dosis/1 retenida
catálogo/23 eliminación confirmadas ambas;15 scripts y ambos27 media/runtime/
renders/artifacts PASS. Sin rerun. Eso no acredita un executor nuevo ni los
tres tests DB locales posteriores, que tienen evidencia separada al final.

## 1. Hallazgos comprobados

| Entrada actual | Unidad síncrona actual | Actor / política |
|---|---|---|
| ActuatorView.toggle_state | request_set_state y refresco posterior en Qt | Actor capturado de vista; None DEV existente |
| ActuatorManagementDialog.supply_doses | request_manual_dose en Qt | Actor original válido; metadata READ ya en worker |
| AuthenticationWindow._run_automation_tick | tick completo, hasta limit=100 ocurrencias | Actor None de sistema; lock solo del engine |
| _recover_automation_executions | fail_abandoned_running al iniciar | Recovery separado de cancelación física |
| request_safe_off | Seis llamadas set_state OFF, best-effort | Actor None; restore_desired_state_on_failure=False |
| _shutdown_safely | SAFE_OFF, unsubscribe y close | Guarda global _app_closing; cierre hoy síncrono |

main crea/inicia y consulta el mismo gateway desde Qt. El Protocol no define
thread-safety ni afinidad. InProcessSimulatedEdgeGateway crea un loop asyncio
en start y usa run_until_complete en submit; no compartirlo concurrentemente
entre pool/timer/cierre. BackgroundCall es una herramienta de un slot por
instancia, no un owner global de control ni un coordinador de shutdown.

Logout limpia identidad, navega y cierra Home antes de SAFE_OFF. Detiene los
timers HIJOS de Home, no automation_timer del AuthenticationWindow. Un tick
posterior puede generar nuevas solicitudes: logout no equivale a pausar reglas
ni a enclavamiento físico. Conservar esa semántica, compatible con la transición
del engine Desktop en DEC-035; no mover el scheduler a Edge en este slice.

### Corrección de una hipótesis del checkpoint anterior

La guía anterior advertía que una restauración manual podría sobrescribir OFF
si se intercalaban operaciones. Eso NO es un fallo actual demostrado: el SQL de
ActuatorRepository.mark_failed ya condiciona el UPDATE por desired_state Y
desired_changed_at=requested_at del comando fallido, ambos DATETIME(6).
Se añaden tres pruebas con MariaDB temporal: OFF posterior de igual target pero
timestamp distinto queda intacto; fallo de la intención aún actual puede
restaurar la anterior; fallo sistémico sin restore conserva OFF, sin evidencia
reported inventada. No probar unicidad absoluta del reloj ni concurrencia
cross-proceso a partir de esos casos; no alterar SQL por una hipótesis.

El motivo de owner único sigue siendo válido: orden y afinidad de submit/close,
completitud de persistencia/tracking y lifecycle. Serializar solo submit no
abarca esa operación completa, aunque exista la protección SQL anterior.

## 2. Frontera recomendada

Un owner de control de larga vida por AuthenticationWindow/proceso, no por
vista; cola interna acotada y un único ejecutor afín. Construir servicios,
repositories y gateway desde factories dentro del owner, sin conexiones DB
compartidas. Iniciar, suscribir, consultar, enviar, desuscribir y cerrar gateway
en ese mismo hilo. No pasar un gateway ya iniciado en Qt a un pool.

La elección de QThread/worker y su bridge es interna y deberá verificarse antes
de integración. La frontera propuesta no presupone que un gateway inyectado
arbitrario pueda migrarse: diseñar factory explícita y conservar helpers/tests
síncronos standalone sin activar dos engines o dos owners productivos.

Qt captura intención inmutable y autorización/sesión/epoch vigente antes de
encolar: key canónica, actor original, target o cantidad normalizada, request_id
LOCAL y tipo de operación. No QWidget, getter de sesión, lambda de vista,
diálogo, conexión SQL o contraseña en el worker. request_id no es command_uuid:
este último lo genera el repository solo si se inicia la operación durable.

El owner ejecuta íntegramente servicio→persistencia→submit→tracking/fallo. No
partir el servicio en callbacks Qt; no cambiar calibración, restauración,
transacciones, ACK, política de errores ni añadir reintentos. El servicio
conserva accepted=True con tracking_error cuando corresponda. Un resultado
ambiguo se informa como tal, nunca como rechazo seguro ni rollback fingido.

Entregar a Qt solo resultado público acotado/correlación y copias de estado,
sin exceptions con frames/filas privadas. Estado del gateway disponible a Qt
mediante snapshot inmutable/cache; edge_available no invoca gateway desde otro
hilo. Cache es informativa: el servicio revalida disponibilidad en el owner.
Telemetría/eventos cruzan señales queued, nunca un callback QWidget ejecutado
directamente en el hilo de control. Ingestión READ/WRITE ajena conserva su
frontera actual hasta su propia auditoría; no ampliar este slice por costumbre.

## 3. Política de admisión/cierre — aceptada por el usuario

Encolar no significa entregar a Edge ni crear un comando durable. El paso a
STARTED y la invalidación de sesión deben resolverse atómicamente en el
coordinador, sin consultar QWidget desde worker. Estos son estados INTERNOS,
no estados nuevos de actuator_commands ni del contrato compartido.

| Evento | Propuesta |
|---|---|
| Manual en curso | No aceptar otra manual; controles busy hasta resultado/reconciliación |
| Tick mientras existe otro pendiente/en curso | Coalescer; no acumular una cola de ticks de 5s |
| Hide/navegación de página | Descartar UI obsoleta; no cancelar por sí sola trabajo admitido |
| Logout antes de STARTED | Invalidar epoch y descartar manual pendiente sin llamar servicio/DB/gateway |
| Logout después de STARTED | No abortar operación; esperar resultado y descartar su UI vieja |
| Barrera logout | Después de lo ya iniciado, ejecutar seis OFF como un batch, continuando ante error |
| Login nuevo durante barrera | Permitir login, pero no nuevos envíos manuales hasta terminar barrera |
| Tras barrera logout | Reabrir admisión; Automation puede volver a tick, no pausar reglas durablemente |
| Salida de aplicación | Cerrar admisión/timer del scheduler; terminar lo iniciado, seis OFF, close del owner y después salir |

Un tick ya iniciado es hoy un batch completo de hasta100 ocurrencias. Esta
primera migración preservaría ese límite y el claim/misfire de Domain7; OFF
no lo interrumpe a mitad. Evaluar quanta menores por separado si la latencia
resulta inaceptable: no introducir cancelación de ocurrencias tras claim ni
replay por retraso del worker. Calcular now al ejecutar, con el reloj existente.
Recovery se encola antes del primer tick; no corre concurrente con él.

Los ticks pendientes aún no iniciados se descartan/coalescen al poner barrera;
no se han reclamado ocurrencias. Después del logout, la siguiente consulta
evalúa reglas con su misfire/cursor existentes, no reproduce un backlog en memoria.
No garantía de equidad/SLA hasta probarla; la cola y el contador busy deben ser
acotados y reservar capacidad para la barrera, sin retries implícitos de dosis.

Cerrar sesión/salir repetidamente debe coalescer la barrera, incluso si OFF ya
está activo; logout→exit cierra admisión permanentemente sin duplicar seis OFF.
Una operación STARTED puede fallar antes de crear comando; no se le fuerza un
estado durable artificial. Una operación descartada antes de STARTED nunca se
presenta como aceptada por Edge. Mensajes distintos para pendiente, no enviada,
aceptada/no confirmada y error ambiguo; no cambiar mensajes por simple hide.

## 4. Cierre Qt y límites reales

Interceptar salida normal ANTES de app.quit/aboutToQuit, mantener event loop y
mostrar «Cierre en curso» mientras el owner termina y hace OFF/close. No usar
un callback queued de vuelta a Qt después de destruirlo como única limpieza.
aboutToQuit/atexit/señales siguen siendo fallback best-effort, no una garantía
de finalización en apagado forzado. No QThread.terminate, matar transacciones,
anunciar parada física o soltar recursos mientras se usan.

No existe timeout universal verificado para cada llamada DB/gateway inyectable.
Un owner bloqueado puede demorar la barrera/cierre. Esta propuesta NO promete
cierre rápido ni OFF prioritario sobre I/O en curso. No inventar un timeout y
reintentar la orden. El usuario aceptó la espera visible y el descarte previo
al inicio: la alternativa «drenar también todo lo encolado» podría ejecutar
acciones aún no iniciadas tras logout. No ampliar esa aceptación a hardware.

SAFE_OFF conserva actor None, seis keys y restore=False, no los derechos de un
usuario nuevo. Su resultado es aceptación local/best-effort, no ACK Arduino ni
enclavamiento. Un fallo del batch se registra sin impedir los restantes OFF;
no relanzar automáticamente el batch entero ni fabricar confirmación.

## 5. Plan de implementación tras aceptación

1. Owner/puertos/snapshots/resultados independientes de UI; factories fake y
   pruebas de afinidad, slot/admisión/barrera/close y errores ambiguos. Sin wiring.
   IMPLEMENTADO6b397f6, publicado con CI propia. Factory Core c18e01e publicada,
   sin wiring productivo. Inbox posterior c61c982 implementa ingestión aislada.
2. Bridge Qt y cache/eventos queued; probar worker lento con Qt activo, ventana
   destruida y cierre antes de arrancar, sin objetos de vista retenidos.
   IMPLEMENTADO94e299e, publicado con CI propia para resultados/estados;25 nuevas/142 por perfil y
   1087 oficiales PASS en ese corte. Extensión posterior de delivery de telemetría
   también implementada aislada; no coalesce/desecha snapshots de persistencia.
3. Integrar TODAS las rutas de control del proceso bajo el mismo owner: manual,
   dosis, recovery/tick, SAFE_OFF y cierre. No publicar un híbrido que deje
   gateway compartido entre Qt y owner. Mantener standalone sync explícito.
   Preparación c18e01e verifica factory/servicios reales con Core temporal
   y códigos seguros. Ingestión/presión/drenaje aislados existen en c61c982 bajo
   DEC-083, publicados con CI propia; delivery Qt posterior aislado probado.
   Extensión publicada con bdde06a, propia CI39086084333 SUCCESS ambos intento1,
   1019/974 UI/API (1 skip por job) y resto verde. Controller global/reconciliación/
   cierre aislados local63188e8:35 nuevas sin DB +una Core/189 focales por perfil
   PASS, DESKTOP_CONTROL_CONTROLLER.md. Después propia CI, wiring conjunto.
   No pérdida de medidas implícita.
4. Verificar None DEV/actor autenticado, rol, UUID/amount, calibración, claim,
   desired/reported y accepted/tracking/failure; snapshots READ obsoletos no
   re-habilitan ni sobrescriben reconciliación posterior al WRITE.
5. Suite oficial con DB temporal, Windows Qt nativo, perfiles Linux y CI propia
   de cada checkpoint. Sin HIL ni transporte real; nuevos pushes con aprobación.

## 6. Evidencia de este diseño

Sonda local ignorada control-design/probe_policy.py: 12 escenarios PASS de
modelo de política (cola manual/tick, barrera, logout→exit, fallo sin replay,
no close duplicado, Automation tras logout). Es un modelo secuencial, NO prueba
de hilos, Qt, SQL, transporte, rendimiento ni implementación del owner.
No se añade al runtime ni sustituye tests reales.

Evidencia del corte1520256, ya publicado:
tests/test_actuator_evidence_repository.py.1032 oficiales PASS sobre fresh
Corev7/MariaDB10.6 temporal; cleanup y ausencia del contenedor exacto
hydrobox-automation-repository-test-20261016170241-b0d81f confirmados.76 focales
de control/Automation/gateway PASS con Qt windows explícito; compile/pip check/
diff PASS. La sonda12 no forma parte del conteo oficial ni acredita Linux DB/HIL.
No se leyó .env ni se tocó DB persistente. Ese checkpoint test-only/Markdown no
cambió runtime/workflow y no disparó linux-package.yml; su suite DB es evidencia
LOCAL, no inventar nuevos jobs remotos para ese commit. El owner posterior sí
añade código/workflow y requiere su propia publicación/CI.
El usuario aceptó después de ese corte; consultar DEC-082. La aceptación no
demuestra implementación integral ni rendimiento; nuevos pushes siguen gated.
