# Desktop #27 — matriz de aceptación y trazabilidad

## Estado vigente de cámara y recuperación — 2026-11-10

UI local candidata preparada después de 8bfa34b: misma navegación/tema de Home,
cinco vistas sobre datos de Edge, misma cámara/control, sin identidad API simulada
ni páginas Core legacy. Opt-in V4; aún no instalada ni aceptada físicamente.
146 Windows/150 Linux de regresión y seis E2E Core/cámara nativos sintéticos PASS.
No equivalen a integración de sensores, cableado, Nano o piloto. Detalle en
DESKTOP_LOCAL_POLICY_READS.md; A16 sigue parcial hasta despliegue/aceptación.

Desktop y cámara 5a74bf38c7c083c23700af4897ed1dcd0085482b están instalados.
El propietario aceptó continuidad y calidad desde el menú y login normal tras
la segunda corrección. El primer perfil 368 fue rechazado visualmente pese a
sus contadores favorables; esos contadores no sustituyen aceptación humana.

La recuperación con el perfil 5a74 se ha solicitado y sigue pendiente. Las pruebas
de reentrada y reinicio en la misma sesión aceptadas con 7f se conservan como
evidencia histórica, sin atribuirlas a 5a74. Tampoco se dan por comprobados cortes
de API, reinicio completo, varios viewers o medios remotos Web/Mobile.

Conexiones, sensores y Nano quedan diferidos por el propietario. Se continúa con
software de #27: regresión nativa durante decode y preparación de la interfaz
habitual offline, sin flasheo, comandos físicos ni despliegue de nuevos servicios.
La tabla sigue siendo provisional. A13–A18 y #27 abiertos; A19–A21 van después.

Los apartados siguientes documentan cortes históricos, no el estado vigente.

## Cámara nativa con login normal: instalada, aceptación pendiente — 2026-11-10

Normal APIHumanSession +MEDIA2/HTTPS/socket/decoder/Home implementados opt-in.
Regresiones2339Desktop/1176Edge por plataforma PASS,3E2E Main/Unix/PyAV/Qt,
4TLS reales temporales y2Laravel/Python PASS. Ver CURRENT_STATE para logs,
skips, SHA y CI. Package42873569186 (ambas arquitecturas) y Ecosystem42873569252
SUCCESS. Tras autorización específica, proveedor Web648 y consumidor Desktop/
cámara4ff instalados en VM/Jetson. Nueve hashes instalados y prueba sintética
del SDK1280x720 PASS; cámara12797 active/enabled, Core5736 sin restart, SDK y
launcher conservados. Backup final Jetson termina en -r2; incidente APT previo
sin desempaquetar conservado, instalación final por dpkg local sin dependencias
nuevas. Falta aceptación humana del login NORMAL y vídeo en esa misma sesión;
la aceptación recovery anterior no la sustituye. No dar por probados todavía
cambio de vistas, cierre/reentrada, caída API y reinicio cámara en login normal.
Prueba humana normal reportó imagen ausente. Causa reproducida: cabecera nosniff
duplicada por Laravel+Nginx, rechazada por parser4ff. Fix8cefa42,28Linux incluyendo
TLS/Unix reales PASS yCI propia Package42884590039/Ecosystem42884589798 SUCCESS.
Aplicado SOLOcámara8cefa42/PID13471, Core5736 yDesktop4ff/SDK conservados. Nueva
aceptación humana normal sigue pendiente; no marcar vídeo ni reconexión aprobados.
Después el dueño confirmó vídeo al REABRIR normal, pero reportó parpadeo~1s
también en recovery. Medición diagnosticó cadena H264 rota por descartes. Perfil
independiente368923e, CI propia42892255938/42892255858 SUCCESS, aplicado SOLOcámara
PID14766; Core5736/Desktop4ff/SDK intactos. Comparación30s:497→0esperasIDR y13→0
live-to-wait; CPU≈50%UNnúcleo. Aceptación VISUAL de estabilidad normal/recovery
pendiente. Ver DESKTOP_CAMERA_INDEPENDENT_FRAMES; no confundir counters con GUI.
No cerrar A15/A17/#27 ni asumir distribución remota Web/Mobile por este avance.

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


Actualizado: 2026-11-10. Issue OPEN, fases 31–34 no cerradas. Ordena evidencia
existente y sesiones pendientes; no agrega funcionalidades ni acepta deuda
crítica. Referencias: [guía operativa](DESKTOP_OPERATING_GUIDE.md),
[deuda](RELEASE_DEBT_INVENTORY.md), [readiness](DEPLOYMENT_READINESS.md).

Ampliación aceptada explícitamente2026-10-21: DEC-088 añade A13–A18 como
condición de cierre, según [alcance offline](DESKTOP_LOCAL_OFFLINE_REQUIREMENTS.md).
No son resultados PASS ni una excepción implícita a pruebas físicas.

Ampliación aceptada explícitamente 2026-10-26: A19–A21 exigen equivalencia
funcional Web/Mobile/Desktop y candidata preparada para piloto antes de cerrar
#27. Es requisito pendiente, no una declaración de paridad ya implementada.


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


## Corte actual de software — 2026-11-08

A13/A14/A16 tienen canal/UI/guardas preparados, sin aceptación física. A15 añade
cliente3/autoridad/Unix MEDIA/PyAV/preview Qt y composición opcional de Core y
cámara; ocho recorridos nativos sintéticos incluyen caída de auth, recuperación
misma sesión, arranque sin API, reinicio Core con SQLite y salida Desktop sin
parar fuente/publicador remoto simulado. Uno usa GStreamer1.20 vivo con fuente
sintética y decodifica1280×720; no sustituye aceptación física.
A17 tiene calendario headless y aislamiento remoto compuestos; A18 ya tiene
retención30d de confirmados con reloj fiable y nunca pendientes en Sync existente.
No marcar ninguno como aceptación de Jetson/HIL. Nano/perfil/sketch/wiring y
calibración esperan inventario del usuario. A19–A21 DESPUÉS del bloque Desktop,
como se acordó. CI/SHA/evidencia vigente en CURRENT_STATE; los cortes de abajo
son históricos y no deben usarse para volver a implementar lo ya preparado.

## Corte de calendario2026-11-04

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

## Estados y baseline

- **Software verificado:** puertos sintéticos/DB temporal o CI del SHA indicado;
  no implica hardware, servidor o aceptación humana nueva.
- **Aceptado por usuario:** reporte explícito con alcance registrado, sin
  atribuir al agente pruebas físicas no realizadas.
- **Pendiente:** falta evidencia concreta. Tener un test no sustituye ejecutarlo;
  un run anterior no cubre código posterior.
- **Gated:** requiere autorización/diseño/acceso/hardware; no simular su cierre.

Baseline publicada: Desktop `798fe1c` (fix PDF `30abda9`), Web `04ea933`, Mobile
`468dd11`. PDF local final: 291 PASS Windows +291 PASS Linux, 13 nuevas, sin
DB/hardware; QA `.hydrobox-review-20261019/pdf-live-export/` fuera de Git.
CI propia: [39297712097](https://github.com/Valenciaadev/HydroponicSystem/actions/runs/39297712097);
resultado/logs en CURRENT_STATE. No atribuir el run39285507387 del padre
`dc17b95` al nuevo fix. Los módulos enlazados contienen casos positivos/negativos.

## Paridad de clientes y candidata para piloto — A19–A21

El 29 de noviembre el propietario priorizó calendarios, reglas, dosificación y
pruebas cruzadas en la laptop. La aceptación en Jetson continúa con recuperación
V4 y después con cámara. Las pruebas de Arduino y sensores requieren acceso al
banco. Las condiciones de aceptación y despliegue siguen vigentes.

- **A19 Automatizaciones y reglas inteligentes:** inventariar y completar las
  acciones de cada cliente según rol y contrato vigente: consultar, crear,
  modificar y activar/pausar o eliminar cuando estén permitidas. Mismos datos,
  identidad/sitio, validaciones, estados, horarios/zona y tratamiento de errores
  sobre la API común. Cambios visibles entre clientes sin depender de pulsar
  continuamente Actualizar. Diseños adaptados a cada dispositivo con terminología
  y recorridos coherentes. En la laptop, una definición de regla pausada
  editada en Web apareció en Desktop y Mobile. El operador consultó las
  políticas y el administrador gestionó las definiciones según su permiso.
  Queda pendiente la aceptación de la candidata instalada. La activación de
  reglas inteligentes está sujeta al contrato de autoridad.
- **A20 Dosificación SCADA:** revisar el modal de bombas peristálticas y su
  pestaña de automatización en Web/Mobile/Desktop. Conectar o sustituir las
  opciones transicionales para usar el flujo común vigente, sin otro scheduler
  ni funciones antiguas que aparenten integración. Conservar permisos, unidades,
  límites, calibración y distinción solicitado/reportado. No ampliar acciones
  físicas admitidas por las reglas ni activar dosificación automática por este
  criterio documental. Cada cliente registró una solicitud de 1.25 ml en la
  misma instancia aislada de Core y mostró el estado pendiente de calibración.
  La confirmación de aplicación necesita calibración y banco.
- **A21 Aceptación conjunta para piloto:** demostrar A19/A20 y A01–A18 en una
  candidata con referencias de las tres aplicaciones y entorno acordado.
  Registrar recorridos entre clientes, permisos/errores, propagación de cambios,
  autonomía Edge, cámara y recuperación aplicables; trazabilidad a pruebas y
  evidencia, defectos bloqueantes cerrados y aceptación del usuario. API/builds
  o Desktop por sí solos no acreditan paridad ni preparación integral. **PENDIENTE.**

La paridad no convierte Web/Mobile en controladores físicos offline: la
recuperación local de Jetson conserva A13–A18. El código se implementa en su repo
propietario, pero #27 no se cierra dejando estas diferencias para después salvo
decisión expresa del usuario. Coordinar los checkpoints Web #10/Mobile #10 ya
previstos; no sustituir evidencia por cerrar enlaces. Piloto preparado no equivale
a operación estable ya desplegada: servidor/Jetson, HIL y despliegue conservan
sus autorizaciones y evidencias; fase 35 no se declara ejecutada aquí.

## Matriz software / usuario

«Pendiente de sesión» requiere entorno acordado, evidencia y resultado; no
modificar DB real ni accionar hardware para rellenar una casilla.

| ID / requisito | Caso observable | Prueba o guía | Estado y falta concreta |
|---|---|---|---|
| A01 Identidad/roles | Login ambos roles; DEV no equivale a cuenta; sesión nueva no adopta resultados anteriores; errores sin secretos. | [auth](../../tests/test_auth_security.py), [identidad](../../tests/test_identity_error_boundary.py), [sesión/control](../../tests/test_application_control.py) | Software cubierto; recorrido de release con cuentas de prueba autorizado pendiente. No aceptar permisos productivos desde DEV. |
| A02 Tema/accesibilidad | Tema en selector/login/modales, teclado/foco/contraste/texto y acciones accesibles sin recortes. | [paletas](../../tests/test_theme_compatibility.py), [HiDPI](../../tests/test_responsive_hidpi.py), [alcance visual](RESPONSIVE_HIDPI_VALIDATION.md), [Preferencias](DESKTOP_PREFERENCES.md) | #26 aceptado por usuario en 1080p 100/125 % y 2K 125/150 %, Windows/Linux reportados. No reabrir 1366/4K. Falta registrar recorrido final de teclado/errores de #27. |
| A03 Lecturas/freshness | Ausencia/error/stale no se presentan como cero o dato fresco; catálogo se recupera sin pulsar continuamente Actualizar. | [Sensores](../../tests/test_sensor_read_responsiveness.py), [Inicio](../../tests/test_summary_read_responsiveness.py) | Recuperación5s publicada `e3df6d3`, CI39281813778 propia. No acredita frecuencia/confiabilidad del sensor físico. |
| A04 Listas vivas | Cambios remotos visibles sin perder filtros/formularios; sin consultas solapadas ni entregas viejas tras hide/sesión. | [Usuarios](../../tests/test_user_read_responsiveness.py), [Cultivos](../../tests/test_crop_read_responsiveness.py), [Reglas](../../tests/test_rule_read_responsiveness.py), [Avisos](../../tests/test_alert_read_responsiveness.py) | Polling15s `4cacfe6`, CI39285507387 ambos PASS. Falta sesión multi-cliente de release; no push ni refresco de vistas ocultas. |
| A05 Escrituras/errores | Una escritura con actor original; conflicto/READ posterior fallida no generan retry WRITE ni rollback ficticio. | [registro](../../tests/test_user_registration_responsiveness.py), [cultivo](../../tests/test_crop_write_responsiveness.py), [perfil](../../tests/test_profile_error_boundary.py), [inventario](RELEASE_DEBT_INVENTORY.md) | Slices CRUD publicados/verificados. Falta recorrido funcional consolidado con altas/ediciones de datos exclusivamente de prueba. |
| A06 PDF/Historial vivo | Medición durante selector/render/READ fallida no cancela informe capturado; acción explícita/sesión cancela antes de admisión. Guardado admitido único. | [Main/PDF](../../tests/test_application_pdf.py), [retención](../../tests/test_history_active_retention.py), [política](DESKTOP_HISTORY_PDF_COMMIT_POLICY.md) | DEC-084/enmienda aceptada; `30abda9`,291 PASS por perfil; propia CI arriba. Falta exportación de aceptación con volumen representativo/destino local. |
| A07 Control/cierre | UI responde con I/O retenida; solicitado no es reportado. Core legacy conserva barrera/seis OFF. En B, DEC-090: salir de UI/sesión espera trabajos, pero no apaga cultivo ni fuente de cámara; apagado seguro explícito autorizado, sin ACK ficticio. | [control](../../tests/test_application_control.py), [PDF/cierre](../../tests/test_application_pdf.py), [runtime](DESKTOP_CONTROL_RUNTIME.md) | Core y composición B cubiertos en software; salida/logout B no envían OFF. Autonomía completa/calendarios y HIL PENDIENTES. CTRL-01 P1 GATED: producción Disabled/DEV Simulated. HIL/parada física no aceptados por estos tests. |
| A08 Avisos | «Ya la revisé» registra revisión, no resolución; error de ACK no se reenvía solo. | [revisión](../../tests/test_alert_review.py), [Main/avisos](../../tests/test_application_alerts.py), [READ](../../tests/test_alert_read_responsiveness.py) | Software cubierto; sesión apertura/revisión/recuperación real pendiente. Límite200, no histórico ilimitado. |
| A09 Tiempo/calendario | Periodos civiles/UTC/DST coherentes; revisar zona OS/sitio y próximos horarios persistidos. | [periodos](../../tests/test_telemetry_period_timezone.py), [TZ-02](DESKTOP_TELEMETRY_PERIOD_TIMEZONE.md), [IANA](DESKTOP_TIMEZONE_DATA.md) | Cálculos corregidos/publicados; alineación OS/calendarios existentes pendiente operativa. No cambiar reloj ni recalcular DB sin autorización. |
| A10 Cámara | Identidad API humana compartida como destino B; expiración/cleanup no reviven vídeo ni exponen tokens; reproducción real en tres aplicaciones y local offline A15. DEC-090: cerrar/matar Desktop o su sesión no detiene fuente Edge ni viewers Web/Mobile, incluida la misma cuenta; abrir viewers con Desktop ausente desde el inicio. | [controller](../../tests/test_camera_controller.py), [receptor](DESKTOP_CAMERA_RECEIVER.md), [diseño](CAMERA_STREAMING_DESIGN.md), Web CAMERA_CLIENT_LIFECYCLE.md | Receiver/codecs/auth y wiring API compartido verificados en software; fuente local/remota independiente preparada en runtime con simulación, no media real. Captura Jetson, relay/TURN, red universidad↔casa y media end-to-end OPS-01 GATED. |
| A11 Instalación/restart/offline | Install/upgrade/remove/segunda instancia seguros; Core fresh/upgrade aislados; restart/offline sin fingir resultado físico. | [packaging](../../tests/test_linux_packaging.py), [verificador](../../verify-desktop.ps1), [harness](CONTRACT_SIMULATION_HARNESS.md), [Sync/offline](SYNC_OFFLINE_OPERATIONS.md) | Evidencia histórica por frontera/CI de paquetes; este corte no ejecuta Core/restore/HIL nuevos. Falta regresión oficial final y validar DB mantenida para servidor. |
| A12 Rendimiento representativo | Lecturas/escrituras/PDF no congelan interacción; volumen realista termina/libera datos sin SLA inventado. | [gráficas](../../tests/test_history_graph_cooperative.py), [retención](../../tests/test_history_active_retention.py), [auditoría](DESKTOP_ISSUE27_FUNCTION_AUDIT.md) | Liveness/retención sintéticas, no RSS/latencia de producto. Falta acordar volumen/host y medir. DEC-085 retirada: spool/paging no son requisitos automáticos. |
| A13 Sensores locales offline | Con Internet cortado y, por separado, servidor inaccesible, mostrar mediciones locales nuevas y freshness; sensor detenido no parece dato vivo. | [alcance](DESKTOP_LOCAL_OFFLINE_REQUIREMENTS.md), Edge SQLite/telemetría existentes | Canal autenticado y UI automática verificados, incluido Qt→socket real Linux con DB temporal. PENDIENTE serial real/prueba Jetson; simulación no acredita lecturas físicas en pantalla. |
| A14 Actuadores locales offline | Estado reportado separado del solicitado; control autorizado entra una vez al mismo coordinador Edge, safety/límites/calibración intactos. | [alcance](DESKTOP_LOCAL_OFFLINE_REQUIREMENTS.md), DEC-033/076/088 | Canal v2, arbitraje autenticado/cinco minutos y UI de tres set_state verificados en simulación; IPC v1 permanece read-only. PENDIENTE serial real/HIL autorizado y aceptación conjunta. Sin ACK fingido ni bypass por ser maestro. |
| A15 Cámara local offline | Previsualización tras perder API/relay y al arrancar sin servidor; fallo cámara no derriba control; no doble captura ni grabación exigida. | [alcance](DESKTOP_LOCAL_OFFLINE_REQUIREMENTS.md), runtime cámara existente | Vídeo físico NV12 aceptado por el dueño en Jetson: imagen viva, cierre/reentrada y reconexión automática de la misma sesión tras reiniciar solo cámara. Servicio enabled/active; Core y credencial conservados. Software/sintéticos ya verificados. ACEPTACIÓN PARCIAL: faltan cortes/reinicio offline e integración final; no acredita Web/Mobile ni30fps sostenidos. Ver DESKTOP_CAMERA_CAPTURE_FORMAT.md y CURRENT_STATE. |
| A16 Recuperación local | Ingresar tras reiniciar offline sin sesión API válida con cuenta propia de Jetson; negar contraseña incorrecta/operaciones centrales y registrar sin secretos. | [alcance](DESKTOP_LOCAL_OFFLINE_REQUIREMENTS.md), DEC-088 | Perfil/hash/sesiones/intentos y CLI sudo preparados; provisión real y acceso gráfico en Jetson confirmados por el dueño tras reiniciar Ubuntu. Falta completar matriz negativa/reinicio sin servidor y UI habitual offline; no marcar A16 completa por aceptar el login. Credencial privada conservada, sin default ni token vencido. |
| A17 Autonomía local | Reglas y horarios habilitados/versionados continúan sin Internet/API/broker y con Desktop cerrado; reinicio recupera política segura sin duplicar ocurrencias. | [alcance](DESKTOP_LOCAL_OFFLINE_REQUIREMENTS.md), DEC-035 | Feed/tick de calendarios y umbrales compuestos en tareas existentes con política/versionado/cursor/dedupe/arbitraje y QUERY tras incertidumbre, sin ACK físico fingido ni COMMAND repetido. Core12/SQLite16/Sync2 conservan historia/autoridad original. Fallos remotos clasificados dejan núcleo local disponible. Retención30d compuesta con gate horario. PySerial probado en PTY pero perfil/CLI físicos aún gated. PENDIENTES dosificación/calibración, firmware de placa, integración serial real/HIL y aceptación de autonomía, sin asumir retirados todos los ejecutores de otros clientes. Ver DESKTOP_CALENDAR_RUNTIME_COMPOSITION.md y CURRENT_STATE. |
| A18 Persistencia/reconexión | Conservar mediciones/resultados durante corte/reinicio y sincronizar una vez; no repetir órdenes terminales/dosis ni ejecutar remotas caducadas; fallo de store visible. | [alcance](DESKTOP_LOCAL_OFFLINE_REQUIREMENTS.md), [operación Sync](SYNC_OFFLINE_OPERATIONS.md) | SQLite/outbox/Sync/autoridad causal/rechazos y recuperación QUERY verificados en simulación. Retención30d ya compuesta en SyncWorker existente, reloj systemd/UTC/monotónico fiable, lotes pequeños y writer físico libre; nunca purga pendientes ni prueba causal/recuperación activa. PENDIENTES validar reloj/retención en Jetson, corte físico/reconexión/aceptación y restore representativo. No retención infinita ni garantía ante fallo de disco/proceso. Ver DESKTOP_RETENTION_RUNTIME.md y CURRENT_STATE. |

## Criterios finitos antes de cerrar #27

**A13–A18 deben implementarse y validarse dentro de #27**, incluido el arranque
offline y los casos negativos de seguridad. No dejarlos como backlog posterior;
solo una nueva decisión expresa del usuario puede cambiar ese alcance.

1. Conciliar deuda por severidad/capacidad; resolver críticas o llevar excepción
   explícita al responsable del release. CTRL-01 no desaparece por tener hilos
   ni por desplegar una API.
2. Revisar guía de usuario/operación e instalación/mantenimiento/recuperación y
   contratos contra la candidata. No declarar manuales completos por sumar enlaces.
3. Registrar CI propia y verificación oficial final con DB temporal, contratos,
   seguridad/offline/restart, artefactos y cleanup. No repetir suites completas
   tras cada cambio documental; sí antes del corte de release acordado.
4. Completar sesiones A01/A02/A04/A05/A06/A08/A09/A12 y A19–A21 con datos/cuentas de prueba
   y resultados positivos/negativos. Reutilizar aceptación visual válida sin
   pedir monitores excluidos.
5. Resolver gate de transporte y coordinar HIL/calibración de #18 al disponer
   del hardware. Distinguir ese prerrequisito de software simulado.
6. Preparar preflight, rollback y restore drill del host doméstico. Ejecución
   real pertenece al gate correspondiente/#28; no exigir «#28 ya desplegada»
   como requisito circular para comenzar #28. Web/Mobile públicos solo login,
   HTTPS, sin VPN de usuario final; DB no pública.
7. Obtener aceptación explícita del alcance end-to-end y excepciones; mantener
   #27 abierta mientras falte evidencia obligatoria. CI no es aceptación humana,
   HIL ni funcionamiento real del ecosistema.

CI-01 (uploader pinned) permanece inventariada por separado; no actualizar
runtime incidentalmente ni omitir auditorías para conseguir verde. Esta matriz
no abre una refactorización general.

## Ficha de evidencia para cada sesión pendiente

```text
ID Axx / fecha y zona / responsable:
Commits Desktop-Web-Mobile y versiones de artefactos:
OS, arquitectura, resolución/escala y modo:
Entorno aislado o real autorizado / alcance y autorización si aplica:
Datos de prueba (sin PII), precondición, pasos y resultado esperado:
Observado: PASS / FAIL / NO EJECUTADO; ID de incidencia:
Prueba negativa/recuperación y cleanup comprobado:
Log/captura/manifiesto sanitizados; ubicación y checksum del artefacto:
Limitaciones y aceptación explícita del responsable:
```

No rellenar casillas con estimaciones o evidencia de otra arquitectura. Registrar
SHA/attempt de CI, no solo conteos. No adjuntar secretos, PDFs reales completos,
hashes de contraseña ni payloads privados.
