# Desktop #27 — matriz de aceptación y trazabilidad

Actualizado: 2026-11-03. Issue OPEN, fases 31–34 no cerradas. Ordena evidencia
existente y sesiones pendientes; no agrega funcionalidades ni acepta deuda
crítica. Referencias: [guía operativa](DESKTOP_OPERATING_GUIDE.md),
[deuda](RELEASE_DEBT_INVENTORY.md), [readiness](DEPLOYMENT_READINESS.md).

Ampliación aceptada explícitamente2026-10-21: DEC-088 añade A13–A18 como
condición de cierre, según [alcance offline](DESKTOP_LOCAL_OFFLINE_REQUIREMENTS.md).
No son resultados PASS ni una excepción implícita a pruebas físicas.

Ampliación aceptada explícitamente 2026-10-26: A19–A21 exigen equivalencia
funcional Web/Mobile/Desktop y candidata preparada para piloto antes de cerrar
#27. Es requisito pendiente, no una declaración de paridad ya implementada.

## Corte de calendario2026-11-04

**Receptor calendario v2 — 2026-11-04, Web0bdeef94491167349e07856d490331905f98b1fd LOCAL.**
Mismo endpoint sync/local-commands: intent edge_local/pending, registro inmutable
y ocurrencia originales se importan juntos. Autoridad histórica automática
original, sin recapturar cabeza ni definición actuales; duplicado conserva recibo.
Sin despacho, desired/reportado, MQTT, ACK ficticio, migración ni DB persistente.
Core10/SQLite12 intactos. Ver Web docs/sync/local-command/v2/RECEIVER.md.

Verificación:644 Laravel/5223 aserciones PASS45.43s Windows. MariaDB canónico
combinado38 PASS/239 aserciones23.62s Windows; cinco nuevos PASS7.18s Windows y
76.05s Linux/45 aserciones por plataforma, mismos límites. Incluyen rollback
final y dos workers bloqueados por InnoDB; no prueban arbitraje OFF del runner.
Pint/sintaxis/parser/diff PASS. Desktop pin Web0bdeef9, once tests de contratos
PASS1.678s y once espejos canónicos PASS, Mobile28 operaciones intactas.

Preparado para publicar Web primero y verificar su CI propia; Desktop después.
No atribuir runs anteriores a estos commits. Baseline anterior PUBLICADA:
Web3faea18/CI41927306469 SUCCESS, Desktopc0c57ea/CI41927740680 SUCCESS.
Mobile3fc51e2 solo AGENTS, sin workflow nuevo para ese SHA.

Siguiente: cliente y productor v2 en mismo store/outbox/Sync. Publicar autoridad
histórica antes de hecho v2 y recibo antes de resultados; v1 local_recovery
conserva orden hecho→autoridad. Evitar bloqueo circular mediante selección
acotada de trabajo listo, no cola/worker nuevos. Después admisión/recuperación y
composición simulada; OFF gana según DEC-098, run_for/dosis/omisiones y retiro
legacy pendientes. Cámara local real/A13–A18 y aceptación pendientes; A19–A21
DESPUÉS de Desktop. #27/Fase31 OPEN.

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

Orden explícito del usuario (2026-10-26): revisión actual de las tres apps;
después reanudar y completar el trabajo Desktop/B/offline pausado; solo entonces
abordar A19–A21 y el resto de aceptación. Ser requisito de cierre no les concede
prioridad sobre ese bloque Desktop. La pausa y los gates existentes se mantienen.

- **A19 Automatizaciones y reglas inteligentes:** inventariar y completar las
  acciones de cada cliente según rol y contrato vigente: consultar, crear,
  modificar y activar/pausar o eliminar cuando estén permitidas. Mismos datos,
  identidad/sitio, validaciones, estados, horarios/zona y tratamiento de errores
  sobre la API común. Cambios visibles entre clientes sin depender de pulsar
  continuamente Actualizar. Diseños adaptados a cada dispositivo con terminología
  y recorridos coherentes; no se exige identidad de píxeles. **PENDIENTE de
  inventario por acción/cliente, implementación y aceptación cruzada.**
- **A20 Dosificación SCADA:** revisar el modal de bombas peristálticas y su
  pestaña de automatización en Web/Mobile/Desktop. Conectar o sustituir las
  opciones transicionales para usar el flujo común vigente, sin otro scheduler
  ni funciones antiguas que aparenten integración. Conservar permisos, unidades,
  límites, calibración y distinción solicitado/reportado. No ampliar acciones
  físicas admitidas por las reglas ni activar dosificación automática por este
  criterio documental. **PENDIENTE de auditoría, homologación y pruebas.**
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
| A15 Cámara local offline | Previsualización tras perder API/relay y al arrancar sin servidor; fallo cámara no derriba control; no doble captura ni grabación exigida. | [alcance](DESKTOP_LOCAL_OFFLINE_REQUIREMENTS.md), runtime cámara existente | Runtime de captura única y fan-out local/remoto preparado y probado sin hardware; API/publicación lenta no bloquean el port local. PENDIENTE autorización/transporte/decoder/preview Desktop, captura real y prueba Jetson; WHEP central no satisface este caso. |
| A16 Recuperación local | Ingresar tras reiniciar offline sin sesión API válida con cuenta propia de Jetson; negar contraseña incorrecta/operaciones centrales y registrar sin secretos. | [alcance](DESKTOP_LOCAL_OFFLINE_REQUIREMENTS.md), DEC-088 | Perfil/hash/sesiones/intentos, canal/CLI sudo y UI explícita implementados y probados en software. PENDIENTE provisión real y aceptación de reinicio offline Jetson. No usuario global/default, credencial en Git ni token vencido aceptado. |
| A17 Autonomía local | Reglas y horarios habilitados/versionados continúan sin Internet/API/broker y con Desktop cerrado; reinicio recupera política segura sin duplicar ocurrencias. | [alcance](DESKTOP_LOCAL_OFFLINE_REQUIREMENTS.md), DEC-035 | Feed/copia/cursor durable/reserva CAS publicados b69ccd2/857dbdb, CI41739253062 SUCCESS. Contrato puro v2 actor/autoridad LOCAL Web4e8dd58/Desktop258f2ab, pruebas focales; endpoint sigue rechazando v2. DEC-097/098 aceptadas. PENDIENTES receptor de hechos, productor/admisión/recuperación/arbitraje compuesto, run_for/dosis/omisiones, serial real/aceptación y retiro del ejecutor anterior. Ver DESKTOP_AUTOMATION_ADMISSION_DESIGN.md. Reserva/contrato no equivalen a actuación; umbrales no cubren calendarios. |
| A18 Persistencia/reconexión | Conservar mediciones/resultados durante corte/reinicio y sincronizar una vez; no repetir órdenes terminales/dosis ni ejecutar remotas caducadas; fallo de store visible. | [alcance](DESKTOP_LOCAL_OFFLINE_REQUIREMENTS.md), [operación Sync](SYNC_OFFLINE_OPERATIONS.md) | Base SQLite/outbox/Sync y autoridad causal/rechazos/recuperación QUERY probados en simulación. PENDIENTE integración física/aceptación conjunta offline y restore representativo. No retención infinita garantizada. |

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
