# Desktop #27 — punto actual y pendientes

## Estado vigente: cámara normal aceptada; hardware diferido — 2026-11-10

Avance posterior: productor IPC V4, cliente y controller conectan las consultas
de políticas instaladas a la candidata de Home local con las cinco vistas.
Pruebas de SQLite/Unix, Qt/API y composición nativa aprobadas; detalle y límites
en [lectura local de políticas](DESKTOP_LOCAL_POLICY_READS.md). Aún no desplegada
o aceptada en Jetson; no cambia el grado de aceptación física de #27.

El propietario confirmó que la cámara instalada con Desktop/cámara 5a74 funciona
con continuidad y calidad desde el menú normal. La pausa posterior ya fue
levantada por su instrucción de continuar. Recuperación con este mismo perfil
sigue pendiente de confirmación humana; hay una pregunta enviada. No repetir la
instalación por tratarse de una nueva sesión ni inferir aceptación de otros casos.

Trabajo actual sin hardware: asegurar la regresión del QLabel durante decode y
preparar la reutilización de Inicio, Sensores, Actuadores, Automatizaciones y
Reglas en la sesión local. Las dos últimas necesitan lectura autorizada de las
definiciones instaladas en Edge; el IPC actual aún no las entrega. No existe
todavía una interfaz offline equivalente a Home ni edición central desconectada.

Arduino, conexiones, sensores y calibración esperan la información del dueño.
No se activan serial, MQTT o órdenes físicas. La paridad Web/Mobile A19–A21
conserva su posición posterior al bloque Desktop/offline. #27 permanece abierta.

Los apartados siguientes conservan checkpoints históricos.

## Login normal con vídeo nativo: instalado, esperando aceptación — 2026-11-10

Código opt-in local: misma APIHumanSession, MEDIA2 sobre captura/socket/receptor
existentes, HTTPS independiente de recovery, leases<=1s y recuperación explícita.
2339Desktop y1176Edge PASS por Windows/Linux (skips de plataforma documentados),
3E2E Main/Unix/PyAV/Qt y4TLS nativos,2harness Laravel real/Python PASS. Revisión
visual125% y paquete temporal PASS. CI/publicación exactas en CURRENT_STATE.
Proveedor Web648023b y consumidor4ff1446 tienen CI propia SUCCESS y fueron
desplegados con permiso explícito en VM/Jetson. Backend healthy/Core12; Desktop
reinstalado y cámara actualizada por release separada. Cámara12797 enabled/active,
Core5736 sin restart; nueve hashes y SDK sintético1280x720 PASS. La instalación
final usó dpkg local tras un fallo APT anterior al desempaquetado; ambos intentos
y rollback quedan guardados. Aceptación humana login NORMAL/vídeo pendiente,
pregunta enviada. No confundir instalación/verificación sintética con esa prueba.
Plan/resultados en DESKTOP_NORMAL_LOCAL_CAMERA_DEPLOYMENT_PLAN y CURRENT_STATE.
La primera prueba humana normal reportó imagen ausente. Se reprodujo el rechazo
de nosniff duplicado por Laravel+Nginx; fix8cefa42 con28Linux/TLS/Unix yCI propia
verde Package42884590039/Ecosystem42884589798. Ya aplicado SOLOcámara/PID13471,
Core5736 yDesktop4ff/SDK conservados. Segunda prueba GUI pendiente, no aceptación.
El dueño confirmó después vídeo al reabrir normal, con parpadeo también en recovery.
Diagnóstico y fix independiente368923e yaaplicado SOLOcámara/PID14766 trasCI verde
Package42892255938/Ecosystem42892255858. En30s, esperasIDR497→0 ylive-to-wait13→0
con descartes aún presentes; Core/Desktop/SDK conservados. Confirmación VISUAL
de estabilidad normal/recovery todavía pendiente; no cerrar aceptación por contadores.
Core/SDK/password/SQLite/DeviceAllow intactos. Web/Mobile vídeo remoto y Nano/HIL
siguen pendientes; #27 abierta, A19–A21 después de Desktop.

## Aceptación física de cámara local — 2026-11-10

El propietario confirmó tres recorridos en la Jetson: vídeo que se actualiza,
cierre completo de Desktop y nueva entrada con vídeo, y recuperación automática
del vídeo en la MISMA sesión tras reiniciar únicamente hydrobox-camera.service.
En este último caso no cerró la ventana ni introdujo otra contraseña. Un primer
reinicio con la app cerrada solo probó arranque; no se contó como reconexión.

Fuente de cámara7fdfdfa843b62275e707627be9fc341eb381ff5b, NV12 explícito720p30
en el mismo adaptador GStreamer, sandbox y dispositivo autorizado. PID final8148,
NRestarts0; enabled y active. Core conserva fuente9059798/PID5736/NRestarts0 y
startmonotonic4264704825: no se reinició para esta corrección. Desktop2dcf4c3,
SDK, API, contraseña y SQLite conservados. No Nano/MQTT/actuadores/relay activados.

Al cerrar el visor se comprobó /dev/video0 libre en seis muestras durante26s,
con ambos servicios activos. Durante vídeo, dos muestras separadas10s dieron
44,380,160–44,482,560bytes de memoria del servicio y deltaCPU5.833s (~58% de
un núcleo). Muestra breve, no benchmark/SLA ni medición de30fps sostenidos.
No se guardaron imágenes. Habilitado inicio automático tras aceptación; aún
no se ha probado un reinicio completo del SO con este servicio habilitado.

CI propia7fdfdfa: Package42793586642 SUCCESS ambas arquitecturas; Ecosystem
42793586544 SUCCESS9pasos en intento2. El intento1 agotó1200s en escalado Qt:
causa NO establecida ni corregida por el rerun. Evidencias separadas conservadas.
Diagnóstico local discovery sin DB:2318tests PASS393.557s/11skips, sesión73543exit0.

A15 tiene aceptación física parcial; faltan cortes/reinicio offline reales y
aceptación integrada del alcance. A13/A14/A17/A18 siguen pendientes de integración
física/HIL. A16 tiene provisión e ingreso gráfico aceptados, no toda la matriz.
La interfaz habitual offline se integra al final de ese bloque; A19–A21 después.
Web/Mobile todavía no reciben vídeo de este perfil local. #27 permanece abierta.


Actualizado2026-11-03. Issue [HD-022: Cerrar pulido, documentación y testing integral](https://github.com/Valenciaadev/HydroponicSystem/issues/27),
OPEN, XXL, fases 31–34. Este resumen responde a la consulta del usuario;
CURRENT_STATE y Git conservan el estado exacto de commits/CI.


## Interfaz offline integrada — aclaración del propietario (2026-11-10)

El propietario confirmó que, después de reiniciar Ubuntu, su contraseña local
abre la tabla de sensores y actuadores. Esto acepta el ingreso gráfico y la
presentación provisional de lecturas; NO acredita sensores/control/cámara físicos
ni aceptación completa del offline.

La tabla actual es transitoria. Antes de completar el bloque offline de #27 se
debe reutilizar la interfaz habitual de Desktop (navegación, temas y componentes),
con Inicio, Sensores, Actuadores, Automatizaciones y Reglas inteligentes según
compatibilidad local. Cámara sigue dentro del alcance offline ya acordado.
La sesión se identifica claramente como local y solo ofrece acciones autorizadas
por los contratos existentes. Consultar reglas/calendarios instalados y su estado
no concede edición central sin conexión: conservar límites vigentes, dependencias
de API y restricciones de control/dosificación. Mostrar por qué una acción no
está disponible y distinguir datos actuales, antiguos y sin lectura.

No crear otra app, backend, cuenta central o ejecutor. La interfaz consumirá los
servicios/adaptadores locales existentes de Edge; cerrar sesión o ventana no
interrumpirá cultivo/cámara. La tabla puede conservarse como diagnóstico, pero
no será la única interfaz offline final. Validar los recorridos local/API, arranque
sin servidor, reconexión y permisos por vista con el propietario.

Orden aceptado: dejar esta integración visual para el cierre del bloque offline,
continuar primero sus capacidades pendientes y después A19–A21. Es requisito de
esta misma #27, no refinamiento opcional posterior a la issue.


## Punto actual

Omisiones: contrato puro PHP/Python y fixtures preparados, sin batch v2/SQL/
receptor nuevo activados. Sync v1 sigue cerrado. Campos/tests/publicación y
siguiente exacto en CURRENT_STATE y DESKTOP_CALENDAR_OMISSION_SYNC_DESIGN.md.

**Arbitraje OFF y omisiones locales verificados2026-11-04.**
Selector determinista y revisión del conjunto dentro del escritor existente;
ganador/cursor/reservas/intento/omisiones atómicos. Journal original y vínculo de
grupo sitio/dispositivo/actuador/instante impiden replay, sin comando para quien
se omite ni otra tabla/cola/esquema.703 Edge enumeradas: Windows648 PASS/55 skips
104.558s; Linux694 PASS/9 skips33.577s,14 nuevas. Sin runner/HIL compuestos.
Próximo: historial central de omisiones en Sync existente, luego composición y
acciones restantes. SHA/CI en CURRENT_STATE; ver DESKTOP_CALENDAR_STATE_ARBITRATION.md.

Ingreso interno set_state preparado localmente2026-11-04: mismo coordinador/
escritor y transacción planner/reserva/intención/intento; tras espera revalida
autoridad/definición/prioridad y conserva deadline/margen. Solo QUERY tras
incertidumbre y prueba original, metadata no habilita I/O. Quince nuevas,689
Edge por plataforma PASS con omisiones previstas; SHA/CI en CURRENT_STATE y
DESKTOP_CALENDAR_PHYSICAL_ADMISSION.md. Sin runner/arbitraje OFF ni HIL compuestos;
A17/#27 abiertas, run_for/dosis/omisiones/retiro legacy/cámara/aceptación pendientes.

**Calendarios: hechos v2 conservados y Sync preparado localmente — 2026-11-04.**
Web0bdeef94491167349e07856d490331905f98b1fd PUBLICADO, CI41930843902 SUCCESS.
Desktop5d42a437b2f179229edffa8ddd384336b5a1eedd PUBLICADO y Ecosystem41931116748
SUCCESS. Transporte Desktop12a308acd1c327efda2fb2f6f3fdb3365643437d LOCAL;
unidad posterior SQLite13/store/Sync verificada y lista para commit/publicación.

Misma API/store/inbox/outbox/Sync. Origen automation conserva snapshot/autoridad
históricos y queda excluido de recuperación física. SQLite13 amplía solo CHECK
con rebuild/FK/rollback atómicos; Core10 intacto. Autoridad original publicada→
hecho→recibo durable→resultados; v1 recuperación conserva hecho→autoridad.
Selección lista antes de LIMIT evita bloqueo circular. Sin nueva DB/cola/worker,
runner compuesto, despacho, ACK ficticio, DB persistente ni hardware afectados.
Ver DESKTOP_AUTOMATION_FACT_SYNC.md y DESKTOP_AUTOMATION_ADMISSION_DESIGN.md.

Verificación final de esta unidad:674 Edge enumeradas, Windows619 PASS/55 skips
92.734s; Linux nativo665 PASS/9 skips29.464s. Quince pruebas nuevas cubren historia,
reinicio/respuesta perdida, conflicto/recibos dañados, gate de resultados, más de
cien hechos esperando y fresh/upgrade12→13/rollback/FK/lector antiguo. Fallos
intermedios fueron tres fixtures corregidos (request malformado, schema futuro y
salida CLI), sin cambiar protecciones/límites. Once tests root/pin PASS2.461s,
compile/diff PASS. Logs .artifacts/recovery-20261103/calendar-storage-*.txt.
No atribuir CI de5d42a43 a este código aún no publicado.

Siguiente: publicar transporte+esta unidad y comprobar CI propia. Continuar con
admisión set_state en coordinador/escritor existente y planner transaccional:
versión/hash/reloj/autoridad/prioridad comprobados después de esperar, intento
durable antes de I/O y QUERY tras incertidumbre sin COMMAND repetido. Política
OFF DEC-098 aceptada aún por aplicar, no volver a preguntar. Run_for/dosis/
omisiones, retiro legacy/composición y cámara real/A13–A18 siguen pendientes.
A19–A21 DESPUÉS de Desktop. #27/Fase31 OPEN.

## Checkpoint anterior de cámara, publicado

**Cámara local: fan-out interno LOCAL061f6e0, 2026-11-03.** Control3371dc1/69f58a3
PUBLICADO, paquetes41639369277 SUCCESS, Ecosystem41639369271 SUCCESS. Nueva
unidad mantiene captura única ante API/publicación lentas/fallidas y salida de
consumidor local; TTL/rotación/grant rechazado afectan solo remoto. Último frame,
no cola creciente, HTTP/captura iniciados drenados sin entregas tardías.15 nuevas,
584 Edge:Windows529/55 skips,Linux575/9 skips previos PASS; compile/espejos PASS.
No preview Desktop físico ya disponible: falta auth/transporte/decoder/adapters
según inventario Jetson (recibidas L4T36.4.7/ARM64 y GStreamer1.20.3; faltan
plugins/caps V4L2), provisión/HIL y aceptación. Detalle
DESKTOP_LOCAL_CAMERA_FANOUT.md. Calendario headless se puede revisar mientras
llega el perfil Jetson; A19–A21 después de Desktop. #27 OPEN.

## Checkpoint anterior del control local, publicado

**Control local IPC/UI LOCAL3371dc1, 2026-11-03.** Push autorizado
14de0da/f873176 cumplido y Ecosystem41616991076 SUCCESS. Nueva unidad conecta
sesión de recuperación al mismo coordinador por IPC v2 y BackgroundCall Desktop:
tres set_state, UUID único, prioridad restante y resultados pendientes separados
del estado reportado. Timeout no repite; login explícito permite consultar el
resultado. Cerrar canal antes de admisión revoca; después drena sin OFF. V1
continúa read-only; Desktop nuevo requiere Edge v2 actualizado. Sin hardware,
provisión real o schema/worker/DB nuevos.569 Edge Windows514/55 skips yLinux560/
9 skips PASS,67/68 Desktop/Main PASS y diez IPC finales PASS. Omisiones y evidencia
en CURRENT_STATE; simulación no es HIL.12 casos nuevos Desktop y10 Edge.
Siguiente: publicar/verificar, auditar cámara offline con único owner; después
calendarios y aceptación restante. A19–A21 posteriores a Desktop; #27 OPEN.

## Checkpoint anterior del temporizador, publicado

**Temporizador local LOCAL14de0da, 2026-11-03.**437b712/072dfa5 PUBLICADOS,
CI Ecosystem41613330059 SUCCESS. Devolución automática causal a los cinco minutos
en el MISMO worker/store/Sync: época/ancla monotónica durable, resto original
tras otro arranque, sin renovar por polling/logout/duplicados ni UTC ajustado
dentro del arranque. Diagnóstico de reloj no bloquea otros actuadores. Reglas
reevalúan generación/definición/evidencia actuales, sin memo/UUID viejo ni ACK
inventado.26 nuevas;559 Edge Windows513/46 skips,Linux550/9 skips existentes,
74 focales y contratos PASS. Sin hardware o DB real. La admisión humana aún
no está compuesta ni expuesta; IPC v1 sigue read-only. Siguiente: push/CI de
esta unidad, conectar IPC/control Desktop y continuar la aceptación pendiente.
#27 OPEN; A19–A21 conservan su orden posterior a Desktop.

## Checkpoint anterior de admisión, publicado

**Admisión local interna PUBLICADO437b712, 2026-11-03.** Autorización de push
anterior cumplida: Webe73df30 y Desktop41de50f/cb69547 PUBLICADOS; CI
Web41605333478 y Ecosystem41605332878 SUCCESS. El nuevo bloque obtiene actor
de la sesión local y revalida tras cola; registro/autoridad/hold/intento atómicos,
duplicados sin renovar y recuperación solo QUERY. No supera una actuación
contradictoria incierta ni ALL_OFF pendiente.22 casos nuevos;533 Edge por
plataforma: Windows487 PASS/46 skips, Linux524 PASS/9 skips existentes.
Compile/diff/contratos PASS. Sin ampliar el IPC read-only ni activar composición/
UI WRITE. Siguiente: publicar/verificar esta unidad, temporizador/devolución y
reglas actuales con reloj/reinicio; después WRITE IPC/UI. #27 OPEN.

## Checkpoint anterior, ya publicado

**Revisión de presentación terminada; Desktop/B/offline reanudado2026-11-03.**
Push autorizado hasta Desktopf34389d/Webe17a867 cumplido. CI de paquetes
Desktop41601023439 y Ecosystem41601023491 SUCCESS. Web41601066318 falló en
audit; PUBLICADOe73df30 corrige dos dependencias con615 Laravel/32 Node/build y
auditorías PASS. Su CI propia41605333478 pasó después.

Desktop PUBLICADO41de50f conecta MQTT/HTTPS/recovery al mismo coordinador/escritor
por referencia del inbox original. Bloquea la ruta remota v1 cuando existe
autoridad para ese actuador, incluso con otro UUID y tras esperar I/O. Reglas
locales conservan generación y aislamiento por actuador; incertidumbre solo
QUERY, sin ACK ficticio ni replay tras reconexión.80 focales PASS;511 Edge por
plataforma: Windows465 PASS/46 skips, Linux502 PASS/9 skips existentes. Compile/
contratos PASS, sin hardware/DB persistente/servicios o contratos nuevos.

Siguiente: publicar/verificar estos commits locales, luego admisión local
autenticada y devolución causal automática por actuador a los cinco minutos,
con reevaluación de reglas actuales; después IPC/UI WRITE y aceptación restante.
Control offline humano y timer aún NO implementados. Cámara/calendarios,
HIL/manuales y homologación/piloto siguen pendientes según matriz. #27 OPEN.

## Contexto histórico y alcance conservado

**Prioridad aclarada por el usuario 2026-10-26:** terminar revisión de las tres
interfaces → retomar el bloque Desktop/B/offline donde quedó pausado → al
completar ese bloque, continuar con A19–A21 y el resto de aceptación conjunta.
No adelantar la homologación por haberla añadido al alcance. La pausa de la
revisión ya terminó; #27 no se cierra al terminar solo su bloque Desktop.

**Ampliación obligatoria 2026-10-26 — paridad entre clientes y piloto.**
El usuario exige que antes de cerrar ESTA issue Web/Mobile/Desktop estén al
mismo nivel funcional del alcance acordado. Se añaden A19 automatizaciones/
reglas con acciones y permisos coherentes, A20 modal/pestaña de dosificación
SCADA integrada al flujo común, y A21 candidata conjunta validada para piloto.
DESKTOP_ACCEPTANCE_MATRIX detalla criterios; estado PENDIENTE de inventario por
acción/cliente, implementación y evidencia. No basta Desktop/API listos ni
trasladar diferencias a otra issue. Coordinar Web #10/Mobile #10 existentes.
Esta ampliación documentaba alcance durante la pausa; no acreditaba despliegue/HIL.
CURRENT_STATE contiene la revisión Web y la unificación MariaDB locales más
recientes; los checkpoints siguientes describen el trabajo previo a la pausa.

**Checkpoint previo a la pausa: productor PUBLICADO; coordinador físico v2 preparado LOCALb2a0907.**
Push autorizado Web8ef3c13 y Desktopa7c6886/b10076b cumplido. Web CI40260138713
SUCCESS; Desktop40260167294 spine SUCCESS/nueve etapas, global SOLO cuota.
Productor mantiene decisión original/recibos y MISMO inbox/journal/outbox/Sync.
Nueva preparación conserva fuente/fence/request/envelope en coordinador existente,
comprueba autoridad tras cola dentro del escritor y registra admisión/intento/
handoff atómicos antes de I/O. Tras incertidumbre solo QUERY si cambia autorización;
sin fake ACK, replay entre sesiones o rechazo inventado. Vía payload-only no puede
rebajar el mismo UUID v2.495 casos enumerados finales por plataforma: Windows449
PASS/46 skips38.025s y Linux486 PASS/9 skips40.773s;25 métodos nuevos sin omisiones.
Falta push/CI de esa preparación y conectar MQTT/HTTPS/recovery, cerrando también
bypass v1/legacy por otro UUID antes de activarlo. Entrada v2 sigue received;
no otro backend/worker/cola/migración. DESKTOP_FENCED_PHYSICAL_ADMISSION.md.
Productor local autenticado, timer/devolución, IPC/UI WRITE, cámara/calendarios,
HIL/manuales/aceptación siguen pendientes. #27/Fase31 OPEN, sin hardware ni DB real.

**Checkpoint anterior2026-10-25:** diagnóstico9f8cb86+0179c9c PUBLICADO. CI40240775435
pasó spine/nueve etapas, global falla SOLO uploader/cuota; no timeout nuevo ni
causa única anterior confirmada. Web LOCALe3a73e9 y Desktop local preparan receptor
command.rejected y Core10, sin productor/mapper/recovery Edge activados. Misma API/
Sync, identidad/precondición originales, failed/expired sin ACK ni estado físico.
Core10 conserva34 tablas/una vista; fresh/verdadero CHECK9→10 temporales35 checks
PASS. Laravel607 Windows/Linux PASS, contratos finales, Edge458 Windows/harness6,
MariaDB30 Windows/Linux nativo PASS. Contrastes montados anteriores tuvieron
timeouts en casos antiguos; detalle exacto en CURRENT_STATE, sin deadlines/skips
relajados. Falta push/CI de este receptor y después productor/históricos/recibos
en el mismo inbox/outbox/Sync, antes de handoff físico/WRITE. #27 sigue OPEN.

**Checkpoint anterior2026-10-25:** Weba76fa34 y Desktop6b78065 PUBLICADOS; Web CI40233815483
SUCCESS. Desktop CI40233823371 falló por timeout1200s de simulación Y cuota;
harness6/TLS1 PASS, etapas posteriores sin acreditar. LOCAL9f8cb86 corrige pérdida/
retención de logs de verificadores;10 escenarios Windows/Linux PASS y reproducción
local final siete bloques PASS, Desktop2359/8 skips sobre Core9 temporal. CI nueva
aún no acreditada; no afirmar causa original resuelta. Detalle en CURRENT_STATE. La unidad
PUBLICADA añade recepción/rechazo terminal v2 en MISMO inbox/owner SQLite,
compartido por MQTT/HTTPS. Conserva UUID/cuerpo original, rechaza sin cabeza/en
modo local/con generación antigua y no revive tras reinicio/devolución. Expiry
válido no envenena el cursor; errores de persistencia no permiten ACK/avance.
No tablas/colas/config nuevas.457 pruebas Edge Windows/Linux PASS;14 nuevas,
42 focales y6 harness Laravel real PASS. Weba76fa34 es solo documentación.

Un match v2 aún queda received, sin ingresar al coordinador físico v1 ni perder
su precondición. command.received solo prueba transporte; el rechazo durable
local aún no se publica como estado al servidor. Revisión automática bloqueó
el parche del nuevo evento compartido; diseño exacto Sync/Core10 en
DESKTOP_COMMAND_REJECTION_DESIGN.md ya fue aprobado explícitamente por el usuario,
ACCEPTED / NO IMPLEMENTADO; ver DEC-096. Resolver primero el timeout. No se aplicó
funcionalidad nueva ni se migró una DB. Falta esa publicación sin
inventar uptime/ACK y admisión/recovery físico con fence original, antes de
productor/timer/restart, exclusión de bypass legacy e IPC/UI WRITE. Cámara/
calendarios/HIL/manuales/aceptación siguen pendientes; #27/Fase31 OPEN. Sin
Jetson/servidor/DB persistente/hardware modificados. No aceptación física probada.

**Corte anterior Edge2026-10-25:** Web6663fd3 y Desktop30a8ef3 PUBLICADOS. Web
CI40182634361 SUCCESS; Desktop40182648686 spine SUCCESS/nueve pasos, job/global
FAILURE solo uploader/cuota. Sin rerun/borrado/verde integral.
Nuevos LOCALES Desktop512b7ab y Web4dd112d: SQLite Edge v9 prepara cadena/cabeza
y origen recovery explícito, publica en MISMO Sync/API con recibos durables
antes de resultados y conserva UUID/cuerpo tras reinicio/respuesta perdida.
Conflictos no rebasan ni repiten actuación; otros actuadores/telemetría drenan.
No otro backend/worker, control físico o actor humano inventado. Origen recovery
fuera del recorrido físico legacy; IPC/UI aún solo lectura.
442 Edge enumerados por plataforma (Windows397 PASS/45 skips, Linux434 PASS/8
skips),26 casos nuevos, harness Laravel real5 PASS,10 contratos y ocho espejos
PASS. Fresh/upgrade v8→v9 y rollback temporales; no Core SQL o DB real cambiados.
Siguiente: publicar/verificar propios commits y fijar precondición ORIGINAL al
crear solicitudes centrales v2, antes de feeds/ingress/rechazo durable. Timer/
restart/control offline IPC/UI, cámara/calendarios/HIL/manuales/aceptación aún
pendientes. No Jetson/servidor tocados ni WRITE activado. #27/Fase31 OPEN.

**Corte anterior2026-10-24:** Web66b1333/Desktop53aa1df/b153f8f publicados; registro
transaccional en MISMA API y harness sin replay. Web CI40135284765 SUCCESS;
estado conjunto en CURRENT_STATE. Desktopb9a11f0 PUBLICADO conserva intención/autor
de reglas ANTES de I/O en inbox/SQLite v7 existente, sin otra tabla/migración.
377 Edge enumerados por plataforma, Windows334 PASS/43 skips, Linux371 PASS/6
skips; rollback/reinicio/no backfill. Desktopecc259d PUBLICADO integra envío/recibo
durable antes de resultados en Sync existente, SQLite Edge v8 aditivo sin tabla
nueva.397 casos por plataforma y harness Laravel real4 PASS; telemetría ajena
sigue tras conflictos locales. Sin DB real, WRITE manual ni hardware activos.
Push00ec5a2 cumplido, CI propia40146797973 en CURRENT_STATE. Arbitraje auditado;
política cinco minutos/devolución automática aceptada DEC-095. Fix publicado4a7a68c
impide que recuperación de reglas eluda hold externo (400 casos por plataforma);
no habilita WRITE. Contrato aditivo puro preparado LOCAL Web5e203a7/Desktop05165e3;
416 Edge/478 Laravel verificados, no endpoints/control activos. Sigue publicación/
CI propia y storage transaccional de autoridad, con fresh/upgrade temporales;
DESKTOP_LOCAL_COMMAND_SYNC_AUDIT.md detalla diagnóstico y límites.
DESKTOP_LOCAL_COMMAND_STORAGE.md detalla evidencia/gates. #27 sigue abierta.
Los apartados siguientes conservan el historial de cortes anteriores.

**Último corte2026-10-24 (registro local):** auditoría/fix publicados y Web CI verde;
ecosystem Desktop funcional PASS, cuota uploader bloqueada. Web591f9f9 y
Desktop5527208 LOCAL preparan contrato compartido, identidad original/actor y
recibo sin ACK/replay, validadores puros/fixtures/guardas. Sin endpoint ni DB/WRITE.
423 Laravel Windows y43 focales Linux,38 Edge ambos y7 contratos/pin PASS.
Sigue evolución aditiva Core fresh+upgrade temporal y exclusión de despacho,
antes del endpoint/productor/control. DEC-094/DESKTOP_LOCAL_COMMAND_CONTRACT.md.
#27 sigue abierta; cámaras/calendarios/arbitraje/HIL/manuales aún pendientes.

**Último corte2026-10-24:** sudo097d9a2/1ff9034 publicados; CI propia40088922331
funcional PASS, fallo exclusivamente uploader/cuota (detalle en CURRENT_STATE).
Recuperación local aún solo
sensores/estado; no control físico ni provisión real. Auditoría de órdenes locales
terminada en DESKTOP_LOCAL_COMMAND_SYNC_AUDIT.md: registro/proveniencia antes de
sync de resultados, sin reenviar ejecución ni crear otro backend. Propuesta aún
no aceptada; arbitraje WRITE separado. Web754c685 LOCAL corrige rechazo repetido
incompatible con Edge;416 Laravel PASS por plataforma,18 focales Windows/Linux, harness real
2 PASS y28 fronteras por plataforma. Test/pin/docs Desktop locales preparados,
sin nueva API ni migración. Pendientes registro local, WRITE/arbitraje, cámara/
calendarios reales y aceptación/documentación final. No cerrar #27.

Los apartados siguientes conservan el historial anterior, no el estado vigente.

**Último corte2026-10-23:** Home4d8617d/fc804a1 publicados; CI40019922356
runtime/tests PASS ambos, fallo solo uploader/cuota. Main API implementado
localmente con misma sesión para login/Home/cámara/PDF y salida coordinada
sin OFF/cerrar captura Edge. Activo solo con configuración API compartida;
sin ella conserva entrada legacy, no es fallback ante fallo del servidor.
Faltan CI propia/aceptación conjunta B con backend aislado, revisión de acceso
al broker Web y DEC-088 obligatorio (operación local/autonomía/recuperación),
despliegue/cámara real, auditoría/manuales/aceptación final. No nueva issue ni
cierre de #27 por el wiring. Detalle DESKTOP_API_MAIN.md y CURRENT_STATE.
Los párrafos siguientes son el registro cronológico de cortes previos.

**Fase 31: cierre de deuda técnica y matriz de errores/rendimiento.** No hemos
terminado documentación final ni aceptación integral. El inventario ya existe;
se corrigen bloques acotados con evidencia, no se considera cerrada la issue
por sumar commits/tests. No hay porcentaje medido ni se inventa uno.

Actualización2026-10-23: DEC-090 aceptada: cerrar UI/sesión B no apaga cultivo;
Edge debe continuar; apagado explícito autorizado y autonomía siguen pendientes.
Main legacy no cambia aún. e1504da prepara Historial/PDF API en la vista y
coordinador existentes, worker/cursor completo, refresh60s visible, ausencia sin
ceros y PDF del clic independiente.1203+179 Windows/Linux PASS sin skips.
Publicado hasta3b8036e, no activado en Main. Antes de integrar root: alinear mapa vacío
del feed/schema Web, cámara humana compartida y espera de owners. Coste O(N)
todavía por medir con carga real; DESKTOP_API_HISTORY.md. #27/DEC-088 OPEN.

Mismo día: aclaración DEC-090 exige que tampoco se detenga cámara Edge ni
viewers Web/Mobile al cerrar Desktop, incluida misma cuenta. Web d45ebbc LOCAL
corrige logout que cerraba todos sus grants; ownership por familia auth con
migration aditiva, todavía sin aplicar en DB real.411 Laravel/12 MariaDB PASS
por plataforma; Edge14 tests sintéticos PASS, no streaming físico acreditado.
CI39930051765 de3b8036e FAILURE: AMD64 cuota uploader, ARM64 segfault Qt en
temas.3132ded LOCAL corrige lifetime parcial/cleanup tests;56 focales Windows/
Linux y1981 principal Linux PASS. No afirmar solución nativa hasta nueva CI.
Entrada cámara Edge no compone aún captura/WHIP real ni servicio instalado.
Actualización posterior:3132ded/2e91119/d45ebbc publicados con permiso. Web
CI39972003927 verde; runtime ARM64/AMD64 PASS en39971990580, fallo solo cuota.
Spine39971990571 encontró4 contratos ausentes por pin Web antiguo; fix local
alinea SHA Webde771ea/Mobile196229b,169 Windows/163 Linux focales PASS. Web y
Mobile locales alinean mapa vacío/missing sin alterar ingestión:415 Laravel
ambos,85 Mobile+lint/build y61 Desktop ambos PASS. Pendientes CI de este corte,
owner cámara común, luego Main; no grabación/streaming real acreditados.
Ese corte ya se publicó: Web39988963062/Mobile39988975138 verdes; spine39988987270
funcional PASS, solo falla cuota uploader. a8e1475 publicado añade owner cámara
compartido, puerto Summary, stop/expiry sin logout humano y limpieza worker
esperada;21 nuevas,345 regresiones+125 finales Windows/Linux PASS sin skips.
Main/Home siguen Core: falta inyección/cierre integral. Su CI39995850506 sobre
bb56101 pasa runtime AMD64/2086 tests enumerados (11 omitidos), falla uploader
por cuota; ARM64 build PASS pero runtime/tests139 durante repolish de temas.
Se reprodujo el mismo riesgo sin dominios: GC reentrante libera ventanas cíclicas
mientras Qt recorre punteros nativos; heap corrupto Windows/segfault Linux.
5abc2c0 publicado conserva wrappers solo durante cambio global de tema;
prueba aislada verifica supervivencia durante repolish y liberación posterior.
64 focales Windows PASS; Linux106 módulos en orden CI:2034 enumerados/471.156s
PASS (11 omitidos); no es validación ARM64 nativa. Compilación/pip check/diff
PASS. Su propia CI39998633550 sobre1dcf84b pasa build/runtime/lifecycle ambos,
2087/2034 enumerados (11 omitidos/job), prueba nueva ambos y36 media ARM64;
solo falla cuota uploader, sin segfault ni aceptación Jetson física.

4d8617d LOCAL integra Home opcional completo sobre puertos API existentes y una
sesión: ambos roles, todos los dominios y Mi cuenta, sin Core fallback. Rol del
servidor, contexto retenido contra Home viejo; delegación de logout/exit y
barrera READ/WRITE/PDF/media/modales antes de destruir vistas. Stop público
Usuarios/Cultivos aun nunca mostrados; owner Cultivos busy durante entrega y
cierre de admisión.16+2 nuevas;487 finales por plataforma Windows/Linux PASS,
sin omisiones; compile/pip/diff PASS. Dos timeouts Linux previos de READ inicial
en editor no concluyentes, nuevo diagnóstico y ensayo final PASS sin ampliar
espera: vigilar su CI propia. Main aún Core, no selecciona esta composición.
Siguiente: push propio/CI y composición Main/login/cierre API, después DEC-088
y aceptación pendiente; no nueva issue ni cierre de #27 por este ajuste.

## Ya aplicado y verificado en software

2026-10-21: push autorizado fc619d7/d20b532 cumplido. CI Web39726180266
SUCCESS ambos intento1:374 Laravel/3538 aserciones,8 MariaDB/69 y20 frontend/
audits/build PASS. La anterior df73bfc/39722815597 también verde.
Web fc619d7 publicado añade lista/consulta/alta administrativa de otras cuentas por
sitio: misma API/auth, scopes solo admin, DTO explícito, cursor scoped y grant
atómico. Comprobante mínimo sin payload/password fingerprints; repeat409+
Location, no credencial reaplicada.374 Laravel/3538,8 MariaDB/69 Windows/Linux,
96 Desktop identidad/login/cámara PASS; build/20 frontend/audit0/Pint/sintaxis
PASS, locks/manifest intactos. Sin Main/DB real/servidor/hardware/SMTP.
Web4786844 publicado completa PATCH datos/estado, baja lógica y reset separado de
OTRA cuenta, versión fuerte y servicios/último admin existentes. No cambio de
rol/reset propio/schema.402 Laravel/3764,10 MariaDB/90 Windows9.15s/Linux120.81s
y96 Desktop0.995s PASS;20 frontend/build/audit0/Pint/sintaxis/locks PASS.
Carreras reales: reset obsoleto412 y admin suspendido401 sin dejar cero admins.
Push4786844/afa0198 cumplido; CI propia Web39727051115 SUCCESS ambos intento1:
402 Laravel/10 MariaDB/20 frontend/audits/build PASS.
Consumidor Desktop342c93c publicado con5d500de prepara cuentas/perfil sobre la misma sesión
API; scope fijo propio para ambos roles, admin solo otras cuentas, sin DTO de
secretos/retry/DB ni otro login.33 pruebas nuevas+guarda CI;670 regresiones
Windows11.199s/Linux12.043s PASS sin skips,65 finales tras ajuste equivalente
de método HTTP/compile5/pip/diff PASS. Password propia confirmada/incierta exige
login normal solo para su generación; rechazo422 conserva sesión.
Push342c93c/5d500de autorizado/cumplido; CI propia39747876073 FAILURE ambos
solo cuota uploader,1910/1865 UI/API ejecutadas PASS+11 omitidas/job,
scripts36 amd64/media27 ARM64 PASS; media amd64 SKIPPED, no verde integral.
4ae3648 publicado con12a2ad3 prepara owner/controller en BackgroundCall existente, intento
single-use de secretos y READ automático tras escritura/conflicto. Un slot,
sin otro executor/cache/login ni replay. Cancelar presentación libera secretos
si no comenzó; WRITE iniciado termina y slot sigue ocupado. Relogin propio
solo para su generación, sin datos tardíos al siguiente usuario.
37 nuevas+guarda CI;708 regresiones Windows12.170s/Linux12.696s PASS sin skips,
compile5/pip/diff PASS. Sin DB/cuentas reales/SMTP/hardware.
CI39854211919 sobre12a2ad3 FAILURE ambos solo cuota uploader:1958/1913 UI/API
enumeradas,11 omitidas/job;1947/1902 ejecutadas PASS. Scripts37 amd64/media27
ARM64 PASS; media amd64 SKIPPED. No verde integral, borrados ni reruns.
16b78f6 publicado condd476fa conecta formulario Mi cuenta existente al mismo owner/API sesión:
GET/PATCH versión fuerte/READ automático, poll visible15s sin pisar borrador ni
adelantar su versión. Preserva nombres legacy/apellidos/QSettings local; hide
descarta presentación, no WRITE iniciado. Guards contexto/destrucción reentrante;
24 nuevas+guarda CI;847 regresiones y24 finales Windows/Linux PASS sin skips.
Compile3/pip/diff PASS; render Linux Grafito/Océano120% normal/conflicto revisado.
CI39857630592 sobredd476fa FAILURE ambos solo cuota uploader:1982/1937 UI/API
enumeradas,11 omitidas/job;1971/1926 ejecutadas PASS. Scripts38 amd64/media27
ARM64 PASS; media amd64 SKIPPED. No verde integral, borrados ni reruns.
8d7b592 publicado con918a46d conecta lista/formularios Usuarios existentes al mismo owner/sesión:
páginas50 con filtros/cursor/UUID, alta/PATCH/baja/reset de OTRA cuenta y refresh
automático sin replay/adopción por email. Reset separado, no PATCH+PUT implícitos;
password literal sin trim/hash/persistencia y liberación pendiente al cerrar.
35 nuevas+guarda CI;881 regresiones y70 finales Windows/Linux PASS sin skips.
Compile6/pip/diff PASS; render Linux Grafito120% lista/alta/editor revisado.
CI39867051872 sobre918a46d FAILURE ambos intento1 solo cuota uploader:
2017/1972 UI/API enumeradas,11 omitidas/job (2006/1961 ejecutadas PASS),
scripts39 amd64/media27 ARM64 PASS. Media amd64/upload posterior SKIPPED;
sin verde integral, borrados ni reruns.
e020d77 LOCAL completa password propio dentro de Mi cuenta con página interna
actual+nueva/confirmación, mismo owner/sesión y PUT versionado. No reset admin
propio, PATCH implícito ni replay;422 conserva sesión/borrador. Confirmado/
incierto exige login normal solo para su generación; aviso sin credenciales.
Cierre libera lo pendiente, no aborta HTTP iniciado.17 nuevas;902 regresiones
y195 finales Windows/Linux PASS sin skips; compile2/pip/diff PASS. Render Linux
Grafito/Océano120% perfil/password/validación/conflicto revisado. Main aún Core.
Gate push/CI nueva unidad; después composición Main/login API/cámara/cierre,
esperando operaciones iniciadas; DEC-088 offline sigue pendiente y obligatorio;
B/#27 no terminan con esta unidad. La demo Mobile externa de presentación no
cuenta como offline real ni integración de B.

Checkpoint histórico de perfil antes del push/CI confirmados arriba:
2026-10-21:36fa72f/f613e0c documentales y Web abf4922 publicados; DEC-089.
abf4922 protege bajas lógicas/último admin global y por sitio,
rechazo conserva UUID/historial; aprobación/activación otorga membresía en
transacción auth. Listas/acciones respetan sitio y admin explícitamente
provisionado, sin backfill; no cierre de sesión si última baja es rechazada.
CI Web39713772186 FAILURE:312 Laravel PASS, detector wait Linux y npm audit
fallaron. Causas reproducidas: engine confirma espera aunque metadatos no;
detector corregido por thread exacto, npm11.17.0 fijado sin desactivar audit.
Web df73bfc LOCAL prepara schema personal aditivo y perfil/password propios
en API existente; ETag UUID:versión/reglas Blade compartidas y revocación de
familias/grants bajo lock.350 Laravel/3313 aserciones,6 MariaDB/50 Windows y
Linux,96 Desktop identidad/login/cámara PASS;20 frontend/build/Pint/audit PASS.
Locks/manifest Mobile intactos; sin DB real/servidor/hardware. Recuperación sin
tests/containers pendientes; falta push y CI nueva, no repetir suites completas.
Después: gestión administrativa por sitio/dedupe alta auth sin digest de
password, consumidores y Main; DEC-088 pendiente. Continúa B, no cierre #27.
Detalle: DESKTOP_API_ACCOUNTS_AUDIT.md y Web/docs/API_ACCOUNTS_IMPLEMENTATION.md.

2026-10-21: d6f677c/4d81286 publicados por autorización. Propia CI39697606288
FAILURE ambos intento1 SOLO cuota uploader:1878/1833 UI/API ejecutadas PASS+
10 omitidas/job, módulo32 panel cubierto; scripts35 amd64/media27 ARM64 PASS.
Media amd64/upload posterior SKIPPED; no verde integral/borrado/rerun.
En ese checkpoint, auditoría Usuarios/Preferencias solo documentación propuesta:
DESKTOP_API_ACCOUNTS_AUDIT.md. Tres sondeos memoria/Mail fake reproducen baja
física del último admin Web, campos faltantes y aprobación sin membresía API.
34 Laravel485 aserciones y106 Desktop Windows PASS. No cambios runtime ni
contratos/migrations implementados en esa auditoría. Gate funcional cumplido
en DEC-089 y primer fix runtime arriba; Main/DEC-088/#27 siguen pendientes.

2026-10-21:203c141/59a8ff6 publicados por autorización. Propia CI39696266972
FAILURE ambos intento1 SOLO cuota uploader:1846/1801 UI/API ejecutadas
PASS+10 omitidas/job,25 casos consumidor PASS+1 omitido/job, scripts34 amd64/
media27 ARM64 PASS; media amd64/upload posterior SKIPPED, no verde integral.
d6f677c publicado conecta Avisos API opcional a misma sesión/reader/timer con owner
de aplicación para POST único y READ automático, sin Core/lease ni root nuevo.
Páginas100 explícitas/filtros/conteos, guardas de sesión y cierre de panel;
710 Windows/Linux PASS sin skips,32 nuevas+guarda CI, compile5/pip/diff PASS.
Renders Linux sintéticos Grafito normal/error inspeccionados; no aceptación
nativa/HIL/offline ni Main migrado. Su push/CI y audit de cuentas cumplidos arriba;
no otra issue. Ver DESKTOP_API_ALERTS_AUDIT.md.

2026-10-21: e7c90a5/4ad81db publicados por autorización. CI39691397787 FAILURE
ambos intento1 SOLO cuota uploader:1821/1776 UI/API ejecutadas PASS+9 omitidas/job,
17 vistas nuevas/job, scripts33 amd64/media27 ARM64 PASS; media amd64 SKIPPED.
Avisos auditados: API existente permite lectura y revisión con identidad
portable, también operador. Consumidor203c141 publicado misma sesión/permiso fijo,
POST único sin retry/actor Core/GET UUID inventado; no resuelve ni fake ACK.
26 nuevas+guarda CI,677 Windows/Linux PASS sin skips,7 Laravel256 aserciones
memoria PASS; compile4/pip/diff PASS. Su push/CI y panel opcional cumplidos
arriba, aún sin Main/offline. Ver DESKTOP_API_ALERTS_AUDIT.md.

2026-10-21: push autorizado Web0fda12f/Desktopb6d3083/99eb7e7 cumplido. CI Web
39658334073 SUCCESS backend/frontend intento1:297 Laravel/2965 aserciones,
20 Node/audits/build PASS. Desktop docs-only sin run nuevo en99eb7e7. Consumidor humano
Smart Rules b8ffcbf publicado con7f58485 reutiliza sesión API: lecturas y create pausada/PATCH/
DELETE con UUID/versión/Decimal, sin retry ni habilitación/DB.32 nuevas+guarda CI;
387 focalizadas Windows/Linux PASS sin skips, compile3/pip/diff PASS. Propia CI
39664964900 FAILURE ambos intento1 SOLO cuota uploader:1772/1727 UI/API ejecutadas
PASS+9 omitidas/job, scripts31 amd64/media27 ARM64 PASS; media amd64 SKIPPED,
no CI integral verde ni nuevo borrado/rerun. Controller/fuente6e685ea publicado con3e9efe6
reutiliza lifecycle/worker, catálogos/lista completa sin cache ni truncación;
32 nuevas+guarda CI y455 Windows/Linux PASS, compile6/pip/diff PASS. Propia CI
39689732207 FAILURE ambos intento1 SOLO cuota uploader,1804/1759 UI/API ejecutadas
PASS+9 omitidas/job;32 casos nuevos/job, scripts32 amd64/media27 ARM64 PASS.
Media amd64 SKIPPED; no rerun/borrado ni CI integral verde.
e7c90a5 publicado conecta lista/editor API opcionales con misma sesión/timer/worker,
precisión decimal4 y control de pausadas, sin fallback;17 nuevas+guarda CI y477
Windows/Linux finales PASS, compile5/pip/diff PASS. Su push/CI y auditoría Avisos
cumplidos arriba; Main/operación física/offline siguen pendientes.
Requisito obligatorio DEC-088/A13–A18 conservado, #27/Fase31 OPEN.

2026-10-20: Web874339c y Desktopd6b973c/2a9b55c publicados por autorización.
CI39390425777 Web SUCCESS backend/frontend intento1,257 Laravel/2676 aserciones,
20 Node/audits/build. CI39390426376 Desktop SUCCESS ambos intento1,1490/1445
UI/API (4 skips OpenAPI/job),source19 ejecutadas+1 omitida/job y27 media ambos.
91e871c publicado con d567256 conecta fuentes a tres vistas/modal por inyección opcional,
reutilizando workers/timers. Últimos/fechas por sensor, gráficas API sin SQL,
rangos ausentes no0, selección POST único/controller compartido/key signal.
3db1c52 publicado corrige recovery automático del render con payload idéntico.
34 nuevas+guarda CI;438 Windows/Linux finales PASS,
compile8/pip check/diff PASS. No fallback Core ante red/API; Core predeterminado
permanece hasta que Main inyecte API después de cubrir otros dominios. Cámara
API opcional no abre doble login: owner compartido aún pendiente; cámara Core
actual intacta. Propia CI39393262684 sobre d567256 SUCCESS ambos intento1,
1524/1479 UI/API (4 skips OpenAPI/job),34 vistas nuevas/27 media por job,
scripts22 amd64/runtime/lifecycle/renders/artifacts PASS.

c13674d publicado con6fb5f99 prepara Actuadores/características con misma API/sesión explícita,
workers/contexto por generación y timers existentes. Vacío/fallo READ/render se
recuperan automáticamente sin exigir Actualizar/reabrir modal; no polling oculto.
Deseado/reportado/null/disponibilidad separados, sin ACK/conectividad Edge
fingidos ni datos de órdenes inventados. Rama API solo lectura, ni actor/DB/
controller Core ni dosis directa/control físico aunque padre tenga permisos.
Main actual intacto, aún Core.21 Qt+2 source nuevas;521 finales por plataforma
Windows/Linux PASS, compile5/pip check/diff PASS. Propia CI39394992650 SUCCESS
ambos intento1 sobre6fb5f99,1547/1502 UI/API (4 skips OpenAPI/job),21 Qt
Actuadores por job/27 media ambos/scripts22 amd64/runtime/renders/artifacts PASS.

c7d5941 publicado conff38b18 prepara consumidor API de comandos/dosis, misma sesión/autoridad,
UUID/idempotencia/POST202 único+GET por UUID, sin retry de WRITE. Confirmación
solo de registro API, no ejecución; respuesta perdida conserva incertidumbre.
Dosis decimal(10,3) sin redondear ni convertir ml→tiempo; sin DTO/ID Core, Qt,
DB/fallback, cache/spool, nuevo login o autoridad sistémica.24 nuevas+guarda CI,
411 focalizadas Windows/Linux PASS y8 Laravel/51 aserciones SQLite memoria
PASS; compile3/pip check/diff PASS. No controller/vistas/Main aún; rama API
de Actuadores continúa solo lectura. Propia CI39396289732 SUCCESS ambos intento1,
1571/1526 UI/API (5 OpenAPI skips/job), consumidor23 ejecutadas+1 omitida/job,
27 media ambos/scripts23 amd64/runtime/renders/artifacts PASS.

a811ab3 publicado conabdca0f prepara controller de proceso sobre misma sesión/APIControl,
un worker para comandos Y dosis, busy hasta entrega Qt/señales y doble click
bloqueado sin cola. Desprender/destruir vista no aborta lo iniciado ni login;
guardas de sesión/config y mensajes sin falsa ejecución. close_admission solo
cierra admisión, no logout/OFF/cancelación ni barrera Main ya integrada.
22 nuevas+guarda CI;434 focalizadas Windows/Linux PASS, compile3/pip check/diff
PASS en ese corte. Propia CI39397734807 SUCCESS ambos intento1 sobreabdca0f,
1593/1548 UI/API (5 OpenAPI skips/job),22 controller por job,27 media ambos/
scripts24 amd64/runtime/renders/artifacts PASS. No cubre sucesor73a23fc.

73a23fc publicado cona58ef69 conecta writer opcional Actuadores/modal dosis con misma sesión/
source, sin actor/repositorio/servicio/gateway Core ni nuevo login. Un slot
comandos Y dosis, UI/permisos y revalidación worker/servidor, POST único+GET y
refresco automático existente sin WRITE retry. Catálogo resuelve asociación
nutriente/bomba activa/única, ml validados sin redondear/duración; vigencia5min
igual al flujo Web auditado. Guardas de intención/página/señales reentrantes,
cerrar UI no cancela operación ni login; registro != ACK físico. Sin controller
solo lectura.26 Qt+2 helper/1 guarda nuevos,480 focalizadas Windows/Linux PASS,
compile7/pip check/diff PASS; API sintética/offscreen/Linux sin red/readonly.
Push autorizado cumplido, propia CI39490648627 FAILURE ambos intento1 por cuota
de artifacts.1621/1576 UI/API PASS (5 skips OpenAPI/job),26 nuevas/job; media27
ARM64 PASS, media amd64 SKIPPED por uploader. No CI integral verde.
Inventario anterior189 artifacts/8.15GB. Limpieza posteriormente autorizada y
cumplida:95 .deb/6.72GB eliminados,94 artifacts restantes intactos por IDs,
incluidos6 paquetes de3 últimos runs verdes, capturas/evidencias; logs/código
intactos. Binarios borrados ya no recuperables desde GitHub.

7e309aa publicado conf300aeb prepara lecturas API Automation/ejecuciones con misma sesión,
UUID/versión/DTO frozen, sin scheduler/WRITE/DB/wiring Main.25 nuevas+guarda CI,
345 focalizadas Windows/Linux PASS;6 Laravel/33 aserciones memoria PASS. Auditoría
DESKTOP_API_AUTOMATION_AUDIT.md demuestra que faltan CRUD humano Smart Rules,
filtro/proyección histórica y sync/runner de calendarios Edge. No usar feed de
dispositivo desde cliente ni inventar próxima ejecución/ACK. Propia
CI39493320734 FAILURE ambos intento1 por cuota todavía rechazada tras limpieza:1646/1601
UI/API PASS (6 skips OpenAPI/job), scripts26 amd64, media27 ARM64 PASS/media
amd64 SKIPPED tras uploader. No CI verde ni rerun ciego; recálculo6–12h según log.

d36da49 publicado conc558d5d prepara create/update de definiciones Automation misma API/sesión:
POST201 pausado/version1/UUID e idempotencia separados, PATCH200 If-Match/version+1,
412 explícito y GET automático por UUID sin retry WRITE. Respuesta registrada
y definición actual separadas, timeout conserva incertidumbre aunque GET coincida;
guardas de rol/scope/sitio/generación y payload de cuenta descartado tras logout.
24 nuevas+guarda CI ambos jobs/paths;410 focalizadas Windows6.670s/Linux8.752s
PASS sin skips locales,6 Laravel/33 aserciones SQLite memoria PASS2.25s,
compile4/pip check/diff PASS. Linux sin red/readonly y API HTTPS sintética;
no prueba contra servidor real. No enable/delete/controller/vistas/Main nuevos,
scheduler ni cambios Web/Mobile/contrato. Push cumplido; propia CI39495437655
FAILURE ambos intento1 por cuota uploader:1670/1625 UI/API PASS (7 skips
OpenAPI/job), scripts27 amd64/media27 ARM64 PASS; media amd64 SKIPPED tras
uploader. No CI verde ni nuevos borrados/reruns. Recálculo6–12h según log.
76539fb publicado con053f828 prepara controller de proceso sobre esas definiciones: owner
aplicación/BackgroundCall, un slot create/update/busy hasta entrega, input JSON
desligado antes de encolar, guardas de cuenta/sitio y señales reentrantes.
Destruir/desprender formulario no cancela WRITE/GET/login; close_admission
idempotente no es logout/OFF ni barrera root integrada.19 nuevas+guarda CI,
430 focalizadas Windows7.395s/Linux8.267s PASS sin skips, compile3/pip check/diff
PASS. Sin wiring UI/Main, scheduler, DB/hardware o cambios Web/Mobile nuevos.
Propia CI39500819490 FAILURE ambos intento1 por cuota uploader:1689/1644 UI/API
PASS (7 skips OpenAPI/job), scripts28 amd64/media27 ARM64 PASS; media amd64
SKIPPED tras uploader. No CI verde ni nuevos borrados/reruns.
f6fa780 publicado con26529ea conecta API opcional en AutomationView/editor existentes: listado
completo por cursor en worker, conteos consultados no atómicos/O(N), timer15s
existente y recuperación automática de READ/render. Create pausada y PATCH de
campos editados/versionado, ml3 decimales y subsegundos no editados preservados;
guardas de sesión/modal/hide, sin WRITE retry ni Core en ruta API. Acciones
no portadas deshabilitadas/bloqueadas; no cambio Main/hardware/scheduler.
19 nuevas+guarda CI,654 focalizadas Windows/Linux+96 finales+19 posteriores
PASS; compile5/pip check/diff PASS. Propia CI39509710857 FAILURE ambos intento1
por cuota uploader:1708/1663 UI/API PASS (7 skips/job), scripts29 amd64/media27
ARM64 PASS; media amd64 SKIPPED tras uploader. No verde ni nuevos borrados.
Web2256351/Desktop5135638 publicados conbf3ab65 preparan filtro y proyección histórica opt-in
en el GET existente y consumidor de la misma sesión: acción almacenada, no
definición actual; default lean/Mobile intactos, sin esquema nuevo ni nombre/
versión históricos fingidos.13 nuevas+guarda CI,406 focalizadas Windows/Linux
y262 Laravel/2736 aserciones memoria PASS. CI propia Web39512254928 backend
SUCCESS/frontend npm audit2 high; Desktop39512267271 FAILURE ambos por cuota
uploader,1721/1676 UI/API PASS (8 skips/job), scripts30 amd64/media27 ARM64 PASS;
media amd64 SKIPPED tras uploader. No verde integral ni nuevos borrados/reruns.
Webbc289da publicado corrige dos parches compatibles; propia CI39569533585
SUCCESS backend/frontend intento1:262 Laravel/2736 aserciones,20 Node/audits/build.
Desktop88a370c publicado con4d38cd9 conecta modal global/por UUID fuera de Qt, ventana200
explícita, timer15s existente refresca/recover automático y guardas sin
reconstrucción histórica.12 nuevas,480 focalizadas Windows/Linux PASS.
Propia CI39569554043 FAILURE ambos por cuota uploader;1733/1688 UI/API PASS
(8 skips/job), scripts30 amd64/media27 ARM64 PASS; media amd64 SKIPPED.
3f86568 local añade duplicación pausada por POST y eliminación lógica con
confirmación/If-Match/204, misma sesión/worker y READ automático. Original e
historial conservados;412/timeout sin retry ni borrado inferido de ausencia.
16 nuevas,496 focalizadas Windows/Linux PASS; push/CI propios pendientes.
Después auditar/diseñar CRUD humano Smart Rules en API compartida. Las
extensiones humanas restantes siguen pendientes, no registrarlas como realizadas.
Main aún Core, sin hardware/transporte nuevo; luego resto de ports/cuentas/Main.
No #27 cerrada, deployment,
hardware ni aceptación real. Sin cambios Mobile/esquema DB; parches Web acotados arriba.

Los cortes locales siguientes quedan sustituidos por las publicaciones/CI
indicadas arriba; se conservan como trazabilidad histórica:

2026-10-20:8370c18/8720cff publicados por autorización, propiaCI39388894150
SUCCESS ambos intento1,1470/1425 UI/API (3 OpenAPI skips/job),30 casos nuevos
de selección y27 media por job; runtime/lifecycle/renders/artifacts verdes.
Sucesores LOCALES Web874339c/Desktopd6b973c preparan consulta API summary y
fuentes inmutables de Inicio/Sensores/Hortalizas con la misma sesión humana.
Últimos por sensor con su fecha, AVG SQL global de todo el historial y10
recientes (sin descargar páginas ni falsa ausencia/cero); rangos faltantes None.
Sin nuevas mutaciones/cache/polling/DB/fallback.257 Laravel/2676 aserciones y268
Desktop Windows/Linux finales PASS;20 tests nuevos+guarda CI. Falta publicar/
verificar CI propia y conectar fuentes a widgets/workers/timers existentes,
incluyendo modal de sensor. Main sigue Core; B/#27 no terminadas. Feed anterior
readings=[] queda como deuda real de snapshots all-missing de Sync, no solo
fixture. No esquema/deps/Mobile/hardware/servidor nuevos ni UI API ya aceptada.

El siguiente párrafo conserva el corte local anterior, sustituido por la
publicación/CI de8720cff indicadas arriba:

2026-10-19: Web4cbe5a8 y Desktopc6aa2cb publicados con autorización.
CI Web39343204713 SUCCESS backend/frontend intento1,245 Laravel/20 Node,
audits/build PASS. Desktop docs-only sin CI nueva por paths.8370c18 local
prepara selección API en worker sobre sesión compartida: POST único+GET activo
automático, resultado incierto/confirmado separado, revalidación rol/scopes,
guardas de contexto y busy hasta acabar. Sin Core/login nuevo ni retry de WRITE.
30 nuevas+guarda CI;247 finales Windows/Linux por plataforma PASS y compile/pip
check/diff PASS. No wiring Main/vistas, no B terminada, publicación/CI propias
pendientes. Siguiente adaptar lecturas Inicio/Sensores/Hortalizas a API/keys con
refresco automático; revisar alcance real de páginas/últimos datos. #27 OPEN.

2026-10-19: c30c98f/cbcc761 publicados con autorización, remoto exacto cbcc76187614f2cad0d6f489dc91e44bfbb22bc2.
CI39341538846 SUCCESS ambos intento1,1440/1395 UI/API (3 skips OpenAPI por job),
monitoreo28 ejecutadas+1 omitida por job; scripts19/media27 ambos/runtime/
renders/artifacts PASS, sin rerun. No cubre Web4cbe5a8 posterior. Auditoría cambio
de cultivo concluye que los POST/PATCH actuales no sustituyen una selección
atómica. Web4cbe5a8 local añade POST crop-selection sobre selectCrop e idempotencia
existentes: mismo ciclo no-op, cambio cierra/abre junto, key repetida no revierte
selección posterior, administrador/sitio/scope obligatorios. Sin SQL/migraciones/
hardware/frontend ni cambio Mobile.21 ruta+1 contrato nuevos,245 Laravel/2563
aserciones PASS11.48s (SQLite memoria),63 focales PASS, syntax/Pint/diff y148
regresiones Desktop API PASS. Tests de fallos prueban rollback ciclo+registro.
Publicación/CI Web propias pendientes. Desktop aún no consume la ruta; siguiente
adapter compartiendo sesión y reconciliación automática sin replay de WRITE.
No wiring Main ni B completa ni cierre de #27. Detalle en migración B.

2026-10-19: a5c0c2f/3e6a080 publicados con autorización; CI39339937955 SUCCESS
ambos intento1,1411/1366 UI/API (2 skips OpenAPI cada job), catálogos31 ejecutadas
y1 skip por job; scripts18/media27 ambos/runtime/renders/artifacts PASS.
c30c98f local prepara ciclos/ciclo activo/show y telemetría GET con filtros UTC,
páginas explícitas y la misma sesión API. Sin IDs Core, cero fingido, cache,
spool, pager UI, mutaciones o cambio Main.29 nuevas+guarda CI y216 finales
Windows/Linux PASS por plataforma;27 Laravel/109 aserciones SQLite memoria PASS,
compile/pip check/diff PASS. Publicación/CI propia pendiente. Siguiente: auditar
cambio de cultivo API frente a selección atómica actual antes de wiring de
Inicio/Sensores/Hortalizas, sin perder actualización automática. B parcial y
#27 OPEN; no servidor/Jetson nuevos. Detalle en migración B.

2026-10-19: cf45fc1/53473c5 publicados con autorización; CI39335746128 SUCCESS
ambos intento1,1379/1334 UI/API,24 nuevas por job confirmadas; scripts17/media27
ambos/runtime/renders/artifacts PASS. Catálogos preparados a5c0c2f locales:
cinco GET por sitio con la misma sesión, DTO sin IDs Core, deseado/reportado
separados, arrays completos validados, guardas sesión/config y sin fallback DB.
32 nuevas+guarda CI;186 Windows/Linux finales por plataforma PASS y11 Laravel/
74 aserciones SQLite memoria PASS. Compile/pip check/diff PASS. No wiring Main/
vistas ni B completa; siguiente lectura API de ciclos/telemetría para preparar
Inicio/Sensores/Hortalizas. Detalle en migración B. #27 sigue OPEN.

2026-10-19: c87f829/3ae8d96/ceb16f6 publicados con autorización; CI39333789520
SUCCESS ambos intento1 sobreceb16f6,1355/1310 UI/API,32 nuevas confirmadas por
job; scripts16/media27 ambos/runtime/renders/artifacts PASS. No cubrecf45fc1:
formulario/controlador API preparado en worker, misma sesión inyectada, UUID/
rol/sitio sin actor Core ni selector de rol. Cancelación antes/durante llamada,
credenciales pendientes liberadas, cleanup asíncrono y señales de formularios
viejos desconectadas.24 tests nuevos+guarda CI;153 Windows/Linux finales por
plataforma PASS,40 adicionales tema→login/cámara por plataforma y compile/pip
check/diff PASS. Main aún Core: no login nuevo
activo ni B completa. Detalle en DESKTOP_API_IDENTITY_MIGRATION.md.
Siguiente: lectura de catálogos API por sitio compartiendo sesión; seguir con
ports y contratos faltantes antes de wiring Main. #27 permanece OPEN.

2026-10-19: usuario acepta B (DEC-086), mismo flujo API Desktop/Web/Mobile,
sin A intermedia.3ae8d96 extrae APIClient/APIHumanSession y cámara reutiliza esas
bases; no segunda implementación auth.128 finales PASS Windows/Linux por
plataforma,32 nuevas+guarda CI, compilación/pip check/diff PASS. CI propia remota
pendiente de push. Main sigue Core: B parcial, no login único activo aún.
DESKTOP_API_IDENTITY_MIGRATION.md fija pendientes: login API en worker/roles/
sitio, ports de dominio, API aditiva usuarios/perfil/reset e integración con una
instancia Main/cámara; OFF/offline/calibración conservan gates. No Web/Mobile/
DB/servidor/hardware nuevos. #27 no se cierra por este bloque.

Auditoría anterior (elección A/B resuelta por DEC-086 después):

2026-10-19: c1c1cf2/4af999f publicados con autorización, docs-only sin CI nueva
por paths. Guía/matriz disponibles; runtime798fe1c conserva propia CI39297712097
verde ambos. Auditoría CTRL-01 completada sin runtime/SQL nuevos: propuesta
DESKTOP_CONTROL_TRANSPORT_PROPOSAL.md recomienda reutilizar API online/inbox
Edge, no gateway de red enchufado al bool actual. Timeout puede marcar failed
tras handoff, dosis Desktop sigue temporal y Edge deja ml pending_calibration.
Ocho tests/una sonda sintéticos PASS. Gate de identidad: A Core + API explícita
para control, o B login API único/migración mayor; ninguna aceptada. OFF/
Automation/resultado incierto/calibración siguen límites antes de integración.

2026-10-19: ca6a355/30abda9/798fe1c publicados por autorización. CI39297712097
SUCCESS ambos intento1,1323/1278 UI/API,13 nuevas confirmadas ambos logs;
scripts15/media27 por arquitectura/runtime/artifacts verdes, sin rerun.
Guía DESKTOP_OPERATING_GUIDE.md y DESKTOP_ACCEPTANCE_MATRIX.md locales en
c1c1cf2, sin runtime nuevo: operación/recuperación y12 requisitos trazables con
estados, pruebas y ficha de evidencia.71 enlaces y11 packaging PASS; no son
sesiones ejecutadas ni cierre de Fase32–34. README/packaging/readiness alineados
con software publicado/VM doméstica, sin instalar nada. Siguiente tras publicar
docs autorizadas: propuesta mínima de CTRL-01 antes de su gate de implementación.

2026-10-19:4cacfe6/dc17b95 publicados con autorización; CI39285507387 SUCCESS
ambos intento1,1310/1265 UI/API. La contradicción previa queued/success quedó
resuelta con jobs/logs finales; sin rerun. Padre5402f95 con propia CI39281813778
SUCCESS ambos,1290/1245 UI/API.
Excepción DEC-084 aceptada expresamente2026-10-19 y publicada:
PDF conserva datos/periodo/año al Exportar mientras Historial sigue actualizando,
incluida READ fallida/en curso. Acciones explícitas/sesión/guardado admitido
conservados; se libera la referencia antigua al terminar/invalidar. Doce guardas
activas y una de retención nuevas;30abda9,291 pruebas finales PASS por perfil
Windows/Linux, compilación/diff limpios. Propia CI39297712097 arriba.
Sin spool/cache/pager ni pausa manual de Historial.

2026-10-19,4cacfe6 publicado: listas Usuarios/Cultivos/Automation/Smart Rules/Avisos
consultan cambios cada15s solo visibles y sin formulario/WRITE/READ activo.
No reconstruyen tarjetas iguales ni pierden filtros/desplegable/scroll/avisos.
Descartan entrega iniciada antes de abrir un formulario o cambiar sesión;
reintentan únicamente lecturas, nunca escrituras. Veinte tests nuevos;492
regresiones por perfil Windows/Linux PASS y80 finales por perfil tras últimos
ajustes. No servidor, DB real, feed push ni garantía de inmediatez. Siguiente: convivencia Historial/PDF,
sin cambiar DEC-084 silenciosamente, después aceptación/manuales finitos.

Push de2df4702/ad5ebb9/e3df6d3/5402f95 autorizado/cumplido. CI39281813778 sobre
5402f95 terminó SUCCESS ambos intento1; no atribuir esa CI al sucesor4cacfe6.

2026-10-19, e3df6d3 publicado: Sensores recupera catálogo y Inicio recupera rangos
tras errores READ usando sus timers existentes5s, sin pulsar Actualizar ni abrir
otra vista. No solapan/encolan consultas, no reintentan escrituras y respetan
hide/stop/sesión. Cinco pruebas nuevas;134 focales por perfil Windows/Linux PASS,
sin DB/hardware; CI propia39281813778 SUCCESS ambos. Ese corte no resuelve
la cancelación PDF al refrescar; las listas se completan en4cacfe6 arriba.
Inventario del servidor doméstico y acceso Web/Mobile solo login sin VPN en
DEPLOYMENT_READINESS; no instalación ni publicación real. Historial/PDF y
aceptación/manuales siguen pendientes. #27 continúa abierta.

Push130df9a/e8e7a5a autorizado/cumplido2026-10-19; propia CI39224834906, conclusión
en CURRENT_STATE. Ocho guardas de retención sin runtime/SQL nuevos.
DEC-085 RETIRADA/Superseded2026-10-19: propuesta de copia temporal/pager/manual
freeze nunca implementada. No construirla ni sustituirla por otra arquitectura.
Auditoría pedida por usuario DESKTOP_ISSUE27_FUNCTION_AUDIT.md:35 grupos,
65 archivos runtime, valor/límites y evidencia112 regresiones/3 comprobaciones
Windows PASS. Ese corte no cambió runtime; no decir que todo necesita Actualizar
ni que todo tiene sincronización remota. Priorizar cierre finito de #27.

Publicación anterior39cb56c/da07c43 cumplida: CI39176573535 propia SUCCESS ambos intento1,
1277/1232 UI/API (1 skip por job),31 application_pdf/36 PDF controller/31 PDF job/18 graph_cooperative/15 graph_demand/22 history_read/
16 history_pdf/27 alert_review/20 application_alerts/24 alert_tick_controller/9 UserRead/8 alert_runtime/27 activas/29 controller/6 READ/25 telemetry_bridge/25 inbox/25 bridge/30 owner/
15 preparación/14 Summary ambas,
15 scripts/ambos27 media/runtime/renders/artifacts PASS, sin rerun.
DEC-083 aceptada explícitamente tras explicar presión/RAM/cierre y límites.
c61c982 implementa inbox afín con capacidad32 externa +un slot inline,
presión en productor no Qt, corte/rechazo, OFF prioritario/drenaje, callbacks
tardíos y caches/receipts públicos.25 nuevas sin DB +dos Core temporales;
1143 oficiales/cleanup y129 finales por perfil Windows/Linux PASS. No Main/
Views/SQL/gateway/contratos nuevos ni recuperación durable/ACK/retry físico.
DESKTOP_CONTROL_TELEMETRY_POLICY.md. Extensión posterior de bridge queued de
telemetría implementada AISLADA:25 nuevas/154 focales por perfil Windows/Linux
PASS. Cache frozen/contadores absolutos, sin replay histórico al invalidar;
reentrada/destrucción y final drain antes de shutdown. Código fbbacce,
1168 oficiales fresh Corev7/MariaDB10.6.23 temporal/cleanup PASS, sin skips/fallos;
publicado con CI propia arriba. Nuevo local63188e8 implementa controller global,
tokens de sesión/rol/actor/DEV, READ tras WRITE aunque se destruya la página,
busy hasta READ válida (fallo permite retry SOLO READ) y cierre que espera owner
y READ admitida con Qt vivo.35 nuevas sin DB +una Core;189 focales por perfil
Windows/Linux y1204 oficiales fresh Corev7/MariaDB10.6 temporal/cleanup PASS,
sin skips/fallos. DESKTOP_CONTROL_CONTROLLER.md. Ese corte aislado ya está
publicado/verificado por la CI indicada arriba.
Integración conjunta posterior implementada en Main/Home/ActuatorView/
dosis/recovery/tick/OFF/telemetría/cierre. UN owner/factory fresca, READ separado,
tokens/busy/retry SOLO READ, espera visible con el tema actual antes de quit y
contadores finales aun sin sesión.27 nuevas activas +una Core adicional;
1232 oficiales finales fresh Corev7/MariaDB10.6.23 temporal/cleanup y301 focales
finales por perfil Windows/Linux PASS, sin skips/fallos oficiales. Código4ed09a8,
DESKTOP_CONTROL_RUNTIME.md; publicada/verificada por su propia CI indicada arriba.
No gateway híbrido ni doble engine, transporte/SQL/hardware nuevos.
Auditoría siguiente corrige inventario obsoleto y encuentra tick/ACK de avisos
aún WRITE Qt. e9f344a acota diagnóstico periódico (sin str/error
privado), seis regresiones nuevas y71 focales por perfil Windows/Linux PASS.
No cambia el dominio ni migra esas escrituras; ya publicado/verificado arriba.
Preparación posterior aislada f8aa729:24 nuevas sin DB +una Core; CI-07 test-only
20dd1b3 corrige aserción80ms de un test previo, sin cambio Usuarios/SQL.1264
oficiales finales/cleanup y115 focales por perfil Windows/Linux PASS. Recursos frescos, un job/no cola,
cierre tras join y diagnósticos frozen; ya publicada/verificada arriba.
Wiring posterior9a23814 publicado/verificado arriba selecciona tick en Main, lease común con ACK humano,
contexto exacto tras señales y cierre compuesto control/READ Y avisos, incluso
finally/bloqueo de instancia. Recuperación no borra incertidumbre anterior.
20 nuevas sintéticas +segundo caso Core activo;1285 oficiales/cleanup y149
focales por perfil Linux PASS (Windows148 previas +20 activas finales, todas en
oficial). Fuente13 archivos congelada/verificada; detalles CURRENT_STATE.
ACK humano worker posterior e22e0f9 publicado/verificado arriba: request/result frozen, servicio
fresco/lease hasta join/entrega, no adopción por sesión/generación nuevas,
relectura y cierre compuesto.27 nuevas sin DB +un Core ACK real; ver evidencia
final CURRENT_STATE y DESKTOP_ALERT_REVIEW_RESPONSIVENESS.md:176 finales por
perfil Windows/Linux PASS;1312 oficiales/cleanup antes de última guarda UI.
Auditoría residual Historial completada SIN runtime nuevo:
DESKTOP_HISTORY_RESIDUAL_AUDIT.md.117 focales Windows PASS, caracterización
sintética de periodo completo/tabla15/draw agregado/rename final Qt. Próximo
arreglo70ab7c3 publicado con2d8ce87: dibujo cooperativo Qt en cuatro pasos,
guardas de contexto/cache/reentrada/destrucción/error y PDF independiente.
18 nuevas sin DB;293 finales por perfil Windows/Linux PASS, propia CI verde arriba.
DESKTOP_HISTORY_GRAPH_COOPERATIVE.md; checkpoint de auditoría7387481 publicado,
solo documental sin CI nueva. DEC-084 Accepted2026-10-18: job PDF puro aislado
af9cb77 publicado con0119da5/cac269b,29 nuevas sin DB;322 finales por perfil
Windows/Linux PASS y propia CI verde arriba. Coordinador posterior92a0fb0 AISLADO en su corte
implementado con36 nuevas +dos de logging worker/78 focales Windows PASS;
360 finales por perfil Windows/Linux PASS tras mover diagnóstico también fuera
de Qt. Publicado cone256be6 y propia CI verde arriba.
DESKTOP_HISTORY_PDF_CONTROLLER.md. Wiring activo39cb56c publicado conda07c43
en Main/Home/HistoryView/selector/barrera conjunta PDF/control/avisos:31 pruebas
nuevas,391 finales corregidas por perfil Windows/Linux PASS. DESKTOP_HISTORY_PDF_RUNTIME.md.
Auditoría posterior130df9a de retención sin runtime nuevo: seis ciclos de25 000
filas/tres canvases reutilizados; datos/figuras liberables, ciclos iniciales
recogibles no fuga persistente demostrada. Ocho guardas nuevas y226 finales por
perfil Windows/Linux PASS. DESKTOP_HISTORY_ACTIVE_RETENTION.md. Guardas ya
publicadas; diseño de volumen/paging RETIRADO, DEC-085 Superseded arriba.
No implementar política de copia/retención ni SQL por inercia.
Disco/paging/volumen end-to-end siguen abiertos. No Fase32 aún.
#27/Fase31 OPEN, fases32–34 pendientes; no otro issue ni hardware.

Preparación anterior:94e299e/8749972 publicados por autorización, CI39004595764 SUCCESS
ambos intento1,945/900 UI/API (1 skip por job),25 bridge confirmadas ambas;
15 scripts y ambos27 media/runtime/renders/artifacts PASS. Sin rerun.
Preparación c18e01e: factory Core con recursos nuevos y mismos servicios
manual/Automation afines; allowlist de validación → códigos públicos → mensaje
fijo Qt sin excepción/fila/frames ni accepted=False inventado. Sin cambio SQL,
calibración, dominio, roles, gateway o wiring activo.
20 nuevas (15 sin DB +5 Core temporal) más test-only e088c52 con variante
heartbeat160ms;1108 oficiales/cleanup y173 finales por perfil Windows/Linux PASS.
Se conservan fallos locales de fixtures/ventana80ms y test Qt que confundía
startup con dosis; corregidos con datos canónicos, evento real y request_id.
No causa específica probada del retraso original de timer ni bug SQL/hardware.
DESKTOP_CONTROL_INTEGRATION_PREPARATION.md. Push cumplido arriba; después de
aceptar política, entrada afín de telemetría sin descartar snapshots admitidos
antes del intento de persistencia, controller/reconciliación/salida y wiring de las
rutas, sin gateway híbrido/doble engine. #27 Fase31 OPEN; no inicia/cierra otra
issue, no transporte/hardware ni acción en Jetson/servidor ahora.

Historial del bridge anterior (publicado/verificado arriba):

6b397f6/b887f88 publicados por autorización, CI39002637323 SUCCESS
amd64/ARM64 intento1,920/875 UI/API (1 skip cada uno),30 owner confirmadas en
ambos,15 scripts y ambos27 media/runtime/renders/artifacts PASS. Sin rerun.
Bridge Qt AISLADO local94e299e entrega receipts/estados frozen queued con
generación/epoch, conserva busy hasta reconcile y espera OFF/close+join(0) antes
de shutdown_ready. No retención de ventanas en owner ni abort/retry/ACK ficticio.
25 nuevas,142 focales por perfil Windows/Linux y1087 oficiales fresh Corev7/
MariaDB10.6 temporal/cleanup PASS. DESKTOP_CONTROL_QT_BRIDGE.md.
Propio push/CI del bridge cumplidos arriba. Después auditoría/preparación de integración conjunta:
factories afines, suscripción/ingestión/medidas, errores públicos y controller/
reconciliación/cierre antes de quit; no gateway híbrido/doble engine. Sin wiring
Main/Views ni telemetría nueva todavía; control actual sigue síncrono, no mejora
UX/latencia real. #27 Fase31 OPEN, no inicia/cierra otra issue ni requiere Jetson.

Historial del owner anterior (publicado/verificado arriba):

Usuario aceptó DEC-082 y push1520256/e17843a cumplido; test DB/docs
no generó CI Linux nueva. Ejecutor aislado local6b397f6: un hilo afín/factories,
intent/result frozen, receipts/cache sin callbacks Qt, admisión/epoch/barrera
y seis OFF sistémicos/close. Sin abort/retry/ACK ficticio ni wiring Main/Views.
30 nuevas;1060 oficiales/cleanup antes del ajuste final de arranque y117 finales
por perfil Windows/Linux PASS. Fallo restringido asyncio/socketpair diagnosticado
con sonda independiente; fallo OS Thread.start reproducido/corregido antes de commit.
Guía DESKTOP_CONTROL_OWNER.md. Propio push/CI cumplidos arriba; bridge Qt local
posterior94e299e, todavía sin wiring parcial. No UX/latencia real
mejorada ni factory productiva/telemetría nueva. #27 Fase31 permanece OPEN.

Historial del corte de diseño (su Proposed fue aceptado después):

Nuevo corte: d242de9/673dbc0 publicados, propia CI38979082421 SUCCESS ambos
intento1,890/845 UI/API (1 skip por job),19 toggle/17 dosis/1 retenida catálogo/
23 eliminación ambas;15 scripts y ambos27 media/runtime/renders/artifacts PASS.
Auditoría y diseño del control fuera de Qt terminados como propuesta, no wiring:
DESKTOP_CONTROL_EXECUTION_DESIGN.md / DEC-082 Proposed. Preservar Automation
tras logout, None DEV/actor original, seis OFF sistémicos y resultados ambiguos.
Elegir explícitamente descarte de manual aún no iniciado al logout/salida y
espera visible hasta terminar lo iniciado/OFF/close antes de conectar runtime.
No asumir un timeout universal ni parada física.

Se corrigió una hipótesis previa: SQL YA protege restore por estado/timestamp;
no fallo demostrado ni SQL nuevo.1520256 añade tres pruebas DB,1032 oficiales
fresh Corev7/MariaDB10.6 temporal/cleanup/ausencia confirmada y76 focales Windows
PASS. Modelo ignorado de política12 PASS no es executor ni prueba de hilos/Qt.
Push del checkpoint pendiente; nuevo test DB/docs no dispara linux-package.yml.
#27 sigue Fase31 OPEN, control síncrono y fases32–34 pendientes.

Historial inmediato anterior (el estado vigente es el corte superior):

Último corte: c6b24cb/2474542/1add2a9 publicados. Propia CI38976160243
SUCCESS ambos jobs intento1,871/826 UI/API (1 skip por job),17 dosis/1 retenida
catálogo/23 eliminación confirmadas ambas;15 scripts y ambos27 media/runtime/
renders/artifacts PASS. Corrige CI-06 sin rerun ni reinterpretar el fallo anterior.

Código d242de9 ya publicado: guardas toggle manual de sesión original/reentrada,
tarjeta/revisión de vista y entrega tardía. Conserva None DEV existente y seis
OFF de SAFE_OFF con actor de sistema, sin cambios de servicios/SQL/gateway ni
envío fuera de Qt.19 nuevas;1029 oficiales/cleanup y154 por perfil Windows Qt
windows/Linux vendor/venv PASS; después de ajuste test/config del workflow,69
finales por perfil PASS. No serialización global ni mejora de latencia medida.
Guía DESKTOP_ACTUATOR_TOGGLE_LIFECYCLE.md. Propio push/CI cumplidos como consta
arriba; diseño propuesto requiere aceptación antes de wiring.
No inicia/cierra otra issue ni requiere Jetson ahora.

Detalle histórico anterior (las menciones a local/pendiente describen ese corte,
no nuevas solicitudes de publicación):

- Guardas modal dosis localc6b24cb: tres negativos reproducidos solo con puertos
  falsos; actor original válido/guardas antes de WRITE y delivery, invalidación
  latched por cambio observado/hide/close/done, modal one-shot y busy durante
  request/notificación. No adopta sesión nueva ni reentra; hide de ActuatorView
  rechaza raíz única. Solicitud aceptada no se cancela, resultado viejo se
  descarta sin confirmar aplicación.17 nuevas,1009 oficiales fresh Corev7/
  MariaDB10.6 temporal/cleanup y135 finales por perfil Windows Qt windows
  explícito/Linux vendor/venv PASS. Servicio/SQL/calibración/gateway y envío Qt
  síncrono intactos; no worker físico. DESKTOP_DOSING_MODAL_LIFECYCLE.md.
- CI-06: propia CI38973294768 ARM SUCCESS808 UI/API/27 media/artifact; amd64
  FAILURE853 UI/API por prueba catálogos que afirma WRITE antes de ejecutarse,
  GeneratorExit secundario. Reproducción retenida también en archivefd07e8a.
  Fix test-only local2474542 espera writer/pending/READ y teardown, conserva
  payload/una llamada y añade caso retenido crear/editar × Auto/Smart.153 finales
  por perfil PASS. Suite1009 precede nueva prueba; no oficial1010 ni rerun remoto.
  DESKTOP_RULE_CATALOG_TEST_SYNC.md; ambos commits locales esperan push/CI propia.
- Eliminación Auto y Smart async17a1578 publicada con11166b2: confirmación Qt/No predeterminado,
  target copiado y snapshot frozen antes de modal/pool, UUID y versión solo
  Smart; guarda de sesión tras modal. Auto conserva borrado lógico/next_run
  limpio sin expected_version; Smart conflicto/not-found/versión+1. Ambos
  conservan historial/reloj del repository, servicios/SQL/transacción; aviso
  no confirma parada física. Writer/pending hasta READ, usuario/epoch, puerto/
  snapshot sin QWidget y bool/mensaje acotado; no retry/rollback post-commit ni
  abort al cerrar. Standalone sync conserva target anterior al modal.23 nuevas,
  75 iniciales,992 oficiales fresh Corev7/MariaDB10.6 temporal/cleanup y282
  finales por perfil Windows Qt windows explícito/Linux vendor/venv PASS;
  compile/pip check/diff/staging PASS, sin fallos nuevos. Guía
  DESKTOP_RULE_DELETE_RESPONSIVENESS.md; propia CI38973294768 roja por CI-06
  arriba,23 eliminación confirmadas ambas; no acreditar runtime/renders/media
  amd64 saltados. Sin rerun ni causa Qt/OS atribuida. No rehacer borrado lógico.
- Habilitar/pausar Auto y Smart async24e2501 publicados confd07e8a: UUID/estado deseado frozen
  antes de pool, versión solo Smart. Auto conserva calendario/hora normal y
  next_run, sin expected_version; Smart conserva no-op con misma versión y
  conflicto/not-found. Writer/pending hasta READ, usuario/epoch y bool/mensaje
  acotado sin QWidget/getter; no retry/rollback post-commit ni abort al cerrar.
  Confirmar habilitación no confirma ejecución física. Servicio/SQL/standalone
  intactos.22 nuevas,969 oficiales fresh Corev7/MariaDB10.6 temporal/cleanup y259
  finales por perfil Windows Qt windows explícito/Linux vendor/venv PASS;
  compile/pip check/diff/staging PASS. Cuatro fixtures READ adaptados a async,
  matriz74 final verde; no fallo nativo atribuido. Guía
  DESKTOP_RULE_TOGGLE_RESPONSIVENESS.md; propia CI38949242042 SUCCESS ambos
  intento1,830/785 UI/API y22 nuevas confirmadas ambas,15 scripts y ambos27
  media/runtime/renders/artifacts. Sin rerun. No acredita eliminación sucesora.
- Edición Auto asyncb97bb4f publicada con9beb14e: target/estado copiados antes del editor,
  snapshot frozen plano/días/Decimal/actor y puerto sin QWidget. Conserva activa/
  pausada/creador/calendario y hora normal del servicio, sin expected_version
  inventado. Writer/pending común hasta relectura, usuario/epoch y bool/mensaje
  con UUID/estado/versión positiva/next_run; no retry/rollback post-commit ni
  abort al cerrar. Servicio/SQL/standalone intactos.21 nuevas,947 oficiales fresh
  Corev7/MariaDB10.6 temporal/cleanup y237 finales por perfil Windows Qt windows
  explícito/Linux vendor/venv PASS; compile/pip check/diff/staging PASS.
  DESKTOP_AUTOMATION_EDIT_RESPONSIVENESS.md; propia CI38940720034 SUCCESS ambos
  intento1,808/763 UI/API y21 nuevas confirmadas ambas,15 scripts y ambos27
  media/runtime/renders/artifacts. Sin rerun. No acredita toggle sucesor local.
- Edición Smart async1970225 publicada con48aea7a: target/versión/estado copiados antes del editor,
  snapshot frozen plano/puerto sin QWidget; conserva estado activo/pausado y
  creador persistido. Writer/pending común hasta relectura, usuario/epoch,
  bool/mensaje con UUID/estado/version+1; conflicto/not-found públicos, no
  retry/rollback post-commit ni abort al cerrar. Servicio/SQL/standalone intactos.
  19 nuevas,926 oficiales fresh Corev7/MariaDB10.6 temporal/cleanup y216 finales
  por perfil Windows Qt windows explícito/Linux vendor/venv PASS; compile/
  pip check/diff/staging PASS. Propia CI38938948050 SUCCESS ambos intento1,
  787/742 UI/API,19 edición Smart ambas,15 scripts y ambos27 media/runtime/
  renders/artifacts; sin rerun. DESKTOP_SMART_RULE_EDIT_RESPONSIVENESS.md.
  No acredita edición Auto sucesora; activación/eliminación/control separados.
- Creación pausada Smart Rules async5d486d2 publicada con044939d: snapshot frozen definición/
  Decimal/creador y puerto sin QWidget, writer/pending común hasta relectura,
  usuario/epoch y bool/mensaje sin fila privada. Confirmación UUID/pausa/versión
  sin calendario Auto; no retry/rollback post-commit ni abort al cerrar.
  Servicio/SQL/edición/expected_version/activación/eliminación/control intactos;
  standalone sync.19 nuevas,907 oficiales fresh Corev7/MariaDB10.6 temporal/
  cleanup y197 finales Windows Qt windows explícito/Linux vendor/venv por perfil
  PASS; compile/pip check/diff/staging PASS. Propia CI38936085755 SUCCESS ambos
  intento1,768/723 UI/API,19 creación Smart ambas,15 scripts y ambos27 media/
  runtime/renders/artifacts; sin rerun. DESKTOP_SMART_RULE_CREATION_RESPONSIVENESS.md.
  No acredita el sucesor local de edición ni trata una regla activa como creación pausada.
- Ajuste de proporciones/centrado de acciones Hortalizas ca8a0e8 publicado con8bd1201: grupo adaptable
  arriba, Actualizar/Cambiar con centro común y alturas parecidas, fuente/padding
  iguales. Sin SQL/callbacks/guardas cambiados; una regresión nueva,13 en módulo.
  88/88 finales Windows Qt windows explícito/Linux vendor/venv PASS, compile/
  pip check/diff/staging PASS. DESKTOP_REVIEW_20261016.md; propia CI38933934180
  SUCCESS ambos intento1,749/704 UI/API,13 revisión ambas,15 scripts y ambos27
  media/runtime/renders/artifacts; sin rerun. No valida creación Smart sucesora.
- Revisión UI del 2026-10-16 publicada3652ffe: recuperación de login real para Agregar sin
  identidad (incluida entrada development), sin fabricar actor ni eludir guardas;
  cursor sincronizado con EnabledChange, botón de cultivo completo/alineado
  arriba y confirmación de salida temática.12 nuevas,887 oficiales/cleanup y
  216 focales finales por perfil Windows Qt windows explícito/Linux vendor/venv
  PASS, compile/pip check/diff/staging PASS y capturas nativas inspeccionadas.
  Preserva clave de administrador vía selector, sin atajo directo ni replay;
  fallos intermedios y corrección de fixture Home en DESKTOP_REVIEW_20261016.md.
  Con28eccb6, propia CI38889298917 SUCCESS ambos intento1,748/703 UI/API,
  12 revisión por arquitectura,15 scripts y ambos27 media/runtime/renders/artifacts.
  No inicia/cierra issue ni acredita el seguimiento de proporciones posterior.
  Preguntas de push deben explicar qué se hará
  después y si continúa #27 o cambia de issue, como pidió el usuario.
- Creación pausada Automatizaciones async 181655f publicada: definición/creador/días
  capturados en snapshot frozen plano, puerto sin QWidget; writer/pending común
  con duplicación hasta relectura, guardas usuario/epoch y resultado acotado.
  No retry/rollback post-commit; cerrar/sesión/destruir no aborta WRITE aceptado.
  19 nuevas,165 focales Windows/Linux por perfil y875 oficiales fresh Corev7/
  MariaDB10.6 temporal/cleanup/ausencia de contenedor PASS; compile/pip check/
  diff/staging PASS. DESKTOP_RULE_CREATION_RESPONSIVENESS.md. Con 2ddf6e5:
  CI propia38885230796 SUCCESS ambos intento1,736/691 UI/API,19 creación por
  arquitectura,15 scripts y ambos27 media/runtime/renders/artifacts. No valida
  la revisión UI posterior. Crear Smart Rules/editar/activar/eliminar/control separados.
- Duplicación pausada Automatizaciones async e68b8ce publicada con08c5c02: puerto/UUID puros,
  slot independiente del decorador, pending hasta relectura, usuario/epoch y
  bool/mensaje sin fila privada. Creador/pausa/sin próxima ejecución conservados;
  fallo post-commit no implica rollback/retry.17 nuevas/146 focales Windows/Linux
  por perfil PASS; otras WRITE no se mueven ni transporte físico. Guía
  DESKTOP_RULE_DUPLICATE_RESPONSIVENESS.md. Propia CI38882119558 SUCCESS ambos
  intento1,717/672 UI/API,17 duplicación por arquitectura,15 scripts y ambos27
  media/runtime/renders/artifacts; sin rerun. No acredita nueva creación local.
- Duplicación (bloque publicado):856/856 oficiales fresh Corev7/MariaDB10.6 temporal,
  verificador/cleanup/ausencia de contenedor restante y compile/pip check/diff/
  staging PASS. No nuevas condiciones de dominio/contratos/hardware/Web/Mobile.
- Alta gestionada async99d2baf publicada: snapshot frozen/rol capturado/hash+SQL worker,
  mismo slot/pending con edición/desactivación hasta relectura, guardas actor/epoch,
  bool/mensaje sin fila privada. Error post-commit no implica rollback/retry;
  registro inicial/standalone sync y SQL/roles/permisos intactos.19 nuevas,142
  focales Windows/Linux por perfil PASS. DESKTOP_USER_REGISTRATION_RESPONSIVENESS.md;
  con d61316f: propia CI38880774819 SUCCESS ambos intento1,700/655 UI/API,
  19 nuevas en cada arquitectura,15 scripts y ambos27 media/renders/runtime/
  upgrade/remove/artifacts; sin rerun/SIGSEGV nuevo.
- Alta (bloque publicado):839/839 oficiales fresh Corev7/MariaDB10.6 temporal, verificador/
  cleanup y ausencia de contenedor restante PASS; compile/pip check/diff/staging
  PASS. No nuevos contratos/SQL, hardware, Web/Mobile ni cierre de #27.
- Edición/hash async1bf954d publicada: snapshot frozen, puertos puros, un writer/pending
  compartido con desactivación hasta relectura, guardas de contexto/señal/aviso,
  bool/mensaje sin fila privada en delivery. Contraseña vacía conserva hash;
  post-commit get_by_id fallido no implica rollback ni retry. No cambia SQL ni
  standalone/alta. DESKTOP_USER_EDIT_RESPONSIVENESS.md. Con8da5d43: propia
  CI38876751940 SUCCESS ambos intento1,681/636 UI/API,18 edición/16 desactivación/
  13 Cultivos/19 lifecycle confirmadas en cada arquitectura y ambos27 media/
  renders/runtime/artifacts; sin rerun/SIGSEGV nuevo.
- CI-05 b8f78b7 publicada/CI38876751940 verde: espera acotada, no tres pulsos en60ms.
  Primer oficial819 tuvo un fallo en test anterior de Cultivos; control negativo
  reproduce aserción. Se conservan mínimo3 pulsos/thread/busy/WRITE retenido/
  relectura y nuevo caso lento40ms. No runtime/SQL nuevos, ni rerun remoto para
  ocultar el fallo. DESKTOP_QT_PROGRESS_PROBE.md; no rehacerlo.
- Bloque anterior:820/820 oficiales fresh Corev7/MariaDB10.6 temporal,
  verificador/cleanup y ausencia de contenedor restante PASS;123/123 Windows
  Qt nativo y cada perfil Linux vendor/venv. Compile/pip check/diff/staging PASS.
  Sin cambios Web/Mobile, hardware o contratos; push/CI cumplidos con8da5d43.
- Desactivación async16c9fae publicada: Home defer_load admite port/ID/allowlist puros
  una vez en worker, slot por página/pending hasta relectura; guarda usuario/epoch
  y señal/aviso actuales, sin retry/rollback fingido o abort de WRITE aceptado.
  16 nuevas, 801 oficiales/cleanup y92 focales Windows/Linux por perfil PASS;
  compile/pip check/diff PASS. SQL/último admin/compat sync intactos.
  Con4cf69c4: propia CI38836808930 SUCCESS ambos intento1, 662/617 UI/API,
  16 nuevas ambas arquitecturas y ambos27 media/renders/runtime/artifacts;
  sin rerun/SIGSEGV nuevo. DESKTOP_USER_WRITE_RESPONSIVENESS.md.
- CI-04 publicado en039d07d: paleta explícita de test y ThemeFilter
  local, sin alterar UI/QSettings/filtro de QApplication. Nueva regresión en
  procesos frescos para ambos órdenes; control negativo publicado falla como
  previsto. 76 focales Windows/Linux por perfil, 29 invertidas Windows y17 por
  perfil Linux PASS; compile/pip check/diff PASS. Solo tests/CI, sin repetir DB.
  Con9964f0a: propia CI38835196285 SUCCESS ambos intento1, 646/601 UI/API,
  regresión confirmada en ambas y ambos27 media/renders/runtime/artifacts;
  sin rerun/SIGSEGV nuevo. DESKTOP_VISUAL_TEST_ISOLATION.md; no aislamiento
  universal de todas las suites ni cierre de PERF-01.
- Guarda Usuarios1546073 publicada: alta/edición/desactivación ligadas al usuario/epoch
  y cadena de diálogos con parent; impide WRITE previo o presentación posterior
  en otra sesión. 19 nuevas, 784 oficiales/cleanup y75 focales Windows/Linux por
  perfil PASS. Esa guarda no movía hash/SQL; standalone/bootstrap compatible.
  Con7f20ae9: propia CI38832353569 SUCCESS ambos intento1, 645/600 UI/API,
  19 nuevas en cada arquitectura y ambos27 media/renders/runtime/artifacts;
  sin rerun/SIGSEGV nuevo. DESKTOP_USER_MODAL_LIFECYCLE.md. CI-04 documenta
  dependencia de orden visual anterior reproducida también ena7cd978 (17, un
  fallo); sucesor039d07d publicado corrige contexto sin omitir comprobación del borde.
- WRITE Cultivos en worker `d1a661c` publicado: Home defer_load conserva port/ID y slot
  hasta terminar aunque cambie la página; sin QWidget/actor mutable, retry o
  rollback fingido. Relectura y confirmación usuario/epoch, compat sync.
  12 nuevas, 765 oficiales/cleanup y86 focales Windows/Linux por perfil PASS;
  compilación/pip check/diff PASS. Cona7cd978: propia CI38830040398 SUCCESS
  ambos intento1, 626/581 UI/API, 12 nuevas ambos y ambos27 media/renders/
  runtime/artifacts; sin rerun/SIGSEGV nuevo.
  DESKTOP_CROP_WRITE_RESPONSIVENESS.md; no rendimiento global ni HIL.
- Guarda de intención Cultivos `4cee604` publicada: mismo usuario tras
  hide/show ya no revive callback antiguo ni libera uno nuevo; timer hijo y
  confirmación ligada al epoch. 12 nuevas, 753 oficiales/cleanup y74 focales
  Windows/Linux por perfil; compilación/pip check/diff PASS.
  No WRITE background ni rollback. Diagnóstico de hook destroyed local
  descartado conservado: DESKTOP_CROP_SELECTION_LIFECYCLE.md. Publicado con
  78fcf9b/CI38828001544 SUCCESS ambos intento1, 614/569 UI/API, 12 nuevas
  ambos y ambos27 media/renders/runtime/artifacts; sin cerrar ERR/PERF globales.
- Entrada JSON del renderer por temporal worker `f2f44b3` publicada:
  writer compartido/lotes512, stdin por handle, sin bytes JSON completos en
  padre. 11 nuevas, 741 oficiales/cleanup y139 focales Windows/Linux por
  perfil PASS; compilación/pip check/diff PASS. Protocolo,
  renderer/SQL/PDF intactos; I/O/espacio temporal adicional. Snapshot/JSON hijo/
  PDF final siguen completos; no RSS/SLA/end-to-end. Push f2f44b3/a9186cc
  cumplido; propia CI38825858316 SUCCESS ambos intento1, 602/557 UI/API,
  11 nuevas confirmadas en ambos, 15 scripts y ambos27 media/renders/runtime/
  upgrade/remove/artifacts. DESKTOP_HISTORY_PDF_INPUT_STREAM.md.
- Retención PDF durante entrega del temporal `15fd367` publicada: separar escritura
  de entrega libera bytes/memoryviews sin cambiar receipt/guardas/rename/cleanup.
  Seis nuevas, 730 oficiales/cleanup y 128 focales Windows/Linux por perfil;
  muestra trazada al ofrecer archivo 8 400 486→10 297 bytes, no RSS/SLA global.
  DESKTOP_HISTORY_PDF_STAGE_RETENTION.md. Push15fd367/51f118f cumplido;
  propia CI38699565376 SUCCESS ambos intento1, 591/546 UI/API, seis retención
  confirmadas en ambos, 15 scripts y ambos27 media/renders/runtime/artifacts.
- Seguimiento solicitado el 15 de octubre: cierres de Nueva automatización/
  Nueva regla corregidos en `c51fc54` (adaptación clicked(bool), dos pruebas de
  clic/catálogos/editor real). Paletas y ajustes de controles en `01b9d5b`,
  incluyendo dosis/Características/registro/filtro/Actualizar/distintivo del
  cultivo y selección/clave/logins. Seis regresiones visuales nuevas, tres
  paletas, roles y cambios en vivo. 724 oficiales/cleanup, 99 Windows nativo y
  cada perfil Linux, seis finales de fixture en los tres perfiles; capturas
  nativas sintéticas revisadas. Ver DESKTOP_THEME_REVIEW_20261015.md.
  Publicado con `4bb4512`: `38697424027` SUCCESS ambos intento 1, 585/540
  UI/API (1 skip cada uno), cinco perfil/ocho temas-clics confirmadas y ambos
  27 media/renders/runtime/artifacts. #27 y PERF-01 siguen abiertos.
- Responsive/HiDPI y correcciones visuales aceptadas de HD-021/#26; perfiles
  humanos 1080p 100/125 % y 2K 125/150 %. 4K/1366 son regresión automatizada,
  no aceptación física requerida por el usuario (DEC-079).
- Varias fronteras de errores: identidad/usuarios, control/dosing, Reglas,
  cierre/cámara y PDF. No saneamiento universal; no cambiar sent por ACK.
- Sesión API humana separada para cámara y receiver Desktop/WHEP con codecs
  sintéticos Windows/Linux amd64/ARM64; Web/Mobile con hardening y spine
  verificados. No cámara/relay/JetPack reales.
- Lecturas async de Usuarios, Cultivos, rangos de Inicio, Avisos, Sensores,
  Características y listas de Reglas. Gráficas/draw y escrituras no pasan
  automáticamente a async. Listas Reglas be21198/b69ee14 publicadas con
  autorización: CI 38211588255 SUCCESS ambos jobs, primer intento.
- Ownership nativo del renderer corregido/verificado; se conservan los dos
  fallos históricos SIGSEGV y sus límites causales, sin retries silenciosos.
- Guardas modal/WRITE Reglas 912b7c0/262a3af publicadas; CI 38217592720 SUCCESS
  ambos jobs. Catálogos d686ebb/aab4834 publicados, CI 38222219355 SUCCESS.
  Historial ejecuciones async ce582e6/81ce1ba publicado: 38225873712 SUCCESS
  ambos jobs primer intento, 389/329 UI/API (1 skip cada uno), 27 media ambos.
- TZ-01 8a6e596/34e3bf9 publicado, CI 38284259117 SUCCESS ambos jobs primer
  intento (416/356 UI/API, 1 skip cada uno, import vendor/21 horarios/6 calendario).
- TZ-02 1e526d8/3cfc6a6 publicado: 38292151664 SUCCESS ambos jobs intento 1,
  443/383 UI/API (1 skip cada uno), 27 periodos y ambos 27 media/renders/runtime.
- Historial general READ 66bc6b0/3eb2b02 publicado: 38297903083 SUCCESS ambos
  jobs intento 1, 465/405 UI/API (1 skip cada uno), 22 READ y ambos 27 media.
- PDF aislado b692c06: 15 nuevas propias, 622 oficiales sin duplicados
  y 98 focales finales Windows/Linux. Home ambos roles, datos puros/renderer
  sin Qt/Core, cancel/contexto/commit guardados y QA PDF revisada.
  Publicado con 761c33d: 38303472107 SUCCESS ambos jobs intento 1, 480/420
  UI/API (1 skip cada uno), 15 PDF y ambos 27 media/renders/runtime/artifacts.
  Guía DESKTOP_HISTORY_PDF_RESPONSIVENESS.md.
  No timestamps/calendarios persistidos tocados ni #27 cerrada.
- Gráficas Historial a demanda 54aaea8, Home ambos roles, sin trabajo
  GUI cerrado; reutilización/contexto/cleanup/error/rc_context/sync compat.
  15 nuevas + 1 guarda de PDF cancelado/incompleto. 637 oficiales/cleanup antes
  de esa guarda; 116 focales finales Windows y 115 Linux previos + 53 finales
  en cada perfil. Capturas tabla/gráficas/error inspeccionadas; no SLA global.
  Publicado con be71f56; 38320960352 SUCCESS ambos jobs intento 1,
  496/436 UI/API (1 skip cada uno), 15 demand/16 PDF y ambos 27 media/artifacts.
  Guía DESKTOP_HISTORY_GRAPH_DEMAND.md.
- Copias/JSON Historial 7aa6a55: worker READ freeze tuples, captura
  PDF compartida sin scan Qt, batches 512/cancel sin truncar/renderer nuevo.
  14 nuevas, 651 oficiales/cleanup antes del test extra child, 130 finales
  Windows/Linux cada perfil; child real 513 filas/24 páginas. Peak sintético
  padre 80k 22.81→4.69 MiB, no SLA/Jetson/RSS. Publicado con a889c3f:
  38323036901 SUCCESS ambos jobs intento 1, 510/450 UI/API (1 skip cada uno),
  14 copias y ambos 27 media/renders/runtime/artifacts;
  DESKTOP_HISTORY_SNAPSHOT_VOLUME.md. Datos/JSON/PDF completos siguen en memoria.
- Staging PDF 6b16b41: write/close/unlink worker, commit guardado Qt,
  receipt/cancel/lease/busy/destrucción/cleanup seguros, sync compat intacta.
  18 nuevas, 670 oficiales/cleanup y 148 focales Windows/Linux cada perfil.
  Sin SLA de rename/metadata/red/OS ni fsync; volumen total y WRITE aún pendientes.
  Publicado con 5031915; 38325214996 SUCCESS ambos jobs intento 1,
  528/434 UI/API (1 skip cada uno), ambos 27 media/renders/runtime/artifacts;
  ARM omitió cuatro módulos/34 tests en ese cambio (CI-03), no toda la cobertura.
  DESKTOP_HISTORY_PDF_STAGING.md.
- Fix CI-03 1dc30d2 restaura todos los módulos y añade guarda, ampliada
  en 60f3086. Compact READ 60f3086: 16 dict fields→7 tuple fields,
  firmas/rows/bounds/order/horario y full API intactos. 13 unit + 2 DB reales,
  685 oficiales/cleanup antes de guarda posterior, upgrade v6→v7/fresh PASS,
  239 focales Windows/Linux por perfil y cobertura/Avisos final 13/26.
  Peak fake80k 62.70→19.06 MiB, no SQL paging/SLA/Jetson. Publicados con
  87d78f5; 38327422582 SUCCESS ambos jobs intento 1, 549/489 UI/API
  (1 skip cada uno), cuatro módulos/guard confirmados y ambos 27 media/artifacts;
  DESKTOP_HISTORY_COMPACT_READ.md. CI-03 corregida con evidencia propia.
- Stream READ dc5c4a2: fetchmany512/contexto propio, sin full raw list,
  mismos rows/bounds/order/horario, errores tardíos sin datos parciales y
  desconexión con unread/salida/mapper error. 10 unit/2 DB reales, 698 oficiales/
  cleanup, 251 focales Windows/Linux cada perfil, peak fake80k19.07→11.11 MiB.
  No bounded-memory total/SQL paging/SLA/HIL. Publicado con 535464a;
  38330053483 SUCCESS ambos jobs intento 1, 559/499 UI/API (1 skip cada uno),
  diez stream en ambos y ambos 27 media/renders/runtime/artifacts;
  DESKTOP_HISTORY_STREAM_READ.md.
- PDF page-volume 0dc3b51: sin segunda lista completa de filas en el
  child, solo slices de 23/header. Cinco pruebas nuevas, 703 oficiales/cleanup,
  256 focales Windows/Linux cada perfil; QA byte-identical24 filas/3 páginas,
  render/inspección/filas/headers/pies PASS. Layout/protocolo/sync compat intactos;
  PDF/JSON/periodo completos aún, no SLA global. Publicado con 7407771,
  38333106002 SUCCESS ambos intento 1, 564/504 UI/API (1 skip cada uno), cinco
  page-volume ambos y ambos 27 media/renders/runtime/artifacts;
  DESKTOP_HISTORY_PDF_PAGE_VOLUME.md.
- Frames BackgroundCall dd605e3: libera callable/traceback de error y
  cause/context, conserva typed diagnostics/queued/cancel/slot; siete pruebas
  GC-disabled/weakrefs fallan antes/pasan después. 710 oficiales/cleanup,
  417 focales Linux por perfil. Windows416/417 único fallo gutter publicado,
  independiente de retención; DESKTOP_BACKGROUND_RETENTION.md.
- Gutter nativo 38cfeb8: Qt11 vs fijo10 reproducido baseline/current,
  margen real y fallback0 sin layout; tolerancia original intacta. Una nueva,
  36 finales Windows/Linux por perfil y 11 packaging Windows/Linux PASS,
  VisualFollowup/Home smoke añadidos ARM/guard; DESKTOP_SIDEBAR_NATIVE_GUTTER.md.
  Publicados con 86100f5, propia CI38372793520 SUCCESS ambos intento1,
  572/527 UI/API (1 skip cada uno), siete retención/nueva gutter ambos y ambos
  27 media/renders/runtime/artifacts. No cierre global de PERF-01.
- ERR-04 Mi cuenta 2e5aab1: ValueError privado reproducido queued ambos
  roles, allowlist6/fallback no confirmado/log solo tipo/operación/outcome,
  actor/CRUD/writer/retry explícito intactos. Cinco nuevas, 716 oficiales/cleanup,
  116 focales Windows/Linux cada perfil, guard CI; DESKTOP_PROFILE_ERROR_BOUNDARY.md.
  Publicado con 4bb4512, propia CI38697424027 SUCCESS ambos intento 1;
  no saneamiento universal o nuevas guardas de sesión.

## Falta para poder cerrar #27

**Ampliación aceptada2026-10-21 — obligatoria en esta misma issue:**
[operación local offline Jetson](DESKTOP_LOCAL_OFFLINE_REQUIREMENTS.md),
DEC-088 y matriz A13–A18. Sensores actuales, estado/control seguro de actuadores
y cámara local, recuperación con cuenta propia limitada tras reiniciar sin
servidor/sesión API; reglas/calendarios autónomos Edge y persistencia/sync sin
replay. Pendiente de implementación/aceptación. No cerrar #27 solo por completar
la API online ni trasladar esto a una issue posterior sin decisión del usuario.

1. **Deuda técnica restante:** Cultivos/Usuarios/registro/control conjunto ya
   publicados con evidencia arriba; no rehacerlos. Tick de avisos migrado
   junto con admisión ACK/cierre compuesto ya publicados/CI propia verde.
   ACK humano worker YA PUBLICADO/CI propia verde, conservando lease/contexto/join.
   No reabrir ese trabajo como pendiente. Auditar rendimiento residual Historial;
   No declarar rendimiento integral resuelto;
   revisar/alinear zona
   OS y sitio y calendarios existentes antes de operación real, rendimiento
   draw visible/volumen representativo de Historial y escrituras. SQL paging y
   spool NO son requisitos automáticos: DEC-085 retirada por utilidad no demostrada.
   Verificar flujos concretos del cliente antes de dar por completa la
   matriz de errores/compatibilidad/accesibilidad y mantenimiento CI-01.
2. **Transporte/operación:** CTRL-01 aún deja control productivo deshabilitado;
   auditoría/propuesta local terminada, B elegida (DEC-086), migración parcial;
   falta integrar root/ports y validar OFF/Automation/timeout/calibración antes de
   habilitarlo. No extender token de cámara ni mapear IDs implícitamente. OPS-01:
   captura/encoder/publicador Jetson, relay/TURN, red/PKI y deployment físico.
   Simulación no demuestra funcionamiento real de las tres aplicaciones.
3. **Manuales completos (fase 32):** guía de usuario/operación/mantenimiento/
   recuperación escrita en c1c1cf2 y enlazada a instalación/seguridad; resta
   revisión contra candidata y procedimientos reales del host/hardware.
   No toda la documentación final está aceptada por esta incorporación.
4. **Testing consolidado (fase 33):** matriz DESKTOP_ACCEPTANCE_MATRIX A01–A12
   ya relaciona requisitos, módulos y evidencia conocida; falta ejecutar/cerrar
   sesiones funcionales/representativas y regresión final, offline/restart/HIL
   acordados con excepciones explícitas, sin inventar resultados.
5. **Aceptación integral antes del piloto (fase 34):** checklist y evidencia
   end-to-end en entorno acordado. Deuda crítica aceptada para release cerrada,
   no solo todos los tests de host verdes.
6. **Equivalencia de las tres aplicaciones (A19–A21, aceptada 2026-10-26):**
   automatizaciones/reglas y dosificación SCADA coherentes entre Web, Mobile y
   Desktop, según rol y el mismo flujo/API. Inventario por cliente, implementación,
   validación cruzada y aceptación de candidata para piloto pendientes. No cerrar
   #27 con una sola interfaz completa o con pestañas legacy sin integración.

## Orden y gates

Seguimos primero las fronteras locales seguras de Fase 31; después manuales,
consolidación y aceptación. La necesidad de infraestructura/hardware se
comunicará con pasos concretos antes de esas sesiones; no se requiere ninguna
acción en Jetson/servidor por el slice actual. La VM doméstica ya está preparada
e inventariada, pero no desplegada ni con publicación/enlace elegidos. Push adicional, transporte arquitectónico,
secretos, deployment y hardware conservan sus gates. No se cierra #27 ahora.
