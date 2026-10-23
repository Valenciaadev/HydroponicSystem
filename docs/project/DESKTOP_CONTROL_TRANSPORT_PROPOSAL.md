# CTRL-01 — propuesta mínima de integración productiva

2026-10-19. Desktop #27/Fase31 OPEN. **IDENTIDAD B ACEPTADA después de esta
auditoría (DEC-086); transporte productivo aún NO implementado.** El usuario
elige flujo API único Desktop/Web/Mobile, no A. Primer bloque3ae8d96 y alcance
restante en [migración B](DESKTOP_API_IDENTITY_MIGRATION.md). La aceptación no
autoriza deployment, secretos, hardware ni resolver OFF/Automation por suposición.

## 1. Resultado de la auditoría

Producción selecciona DisabledEdgeCommandGateway y DEV Simulated desde
[CoreControlPortsFactory](../../services/control_ports_factory.py).
El owner de control, sus lecturas y cierre ya están integrados; no rehacerlos.
Un transporte real no puede limitarse a sustituir esa clase:

| Frontera | Código existente | Implicación verificable |
|---|---|---|
| Creación/entrega Desktop | [ActuatorCommandService](../../services/actuator_command_service.py) persiste Core y llama submit; True marca sent, False/excepción marca failed, con posible restore del desired. | Un timeout tras entrega puede producir failed aunque el receptor ya tenga la orden. No es un resultado negativo físico demostrado. |
| Dosificación Desktop | [DosingService](../../services/dosing_service.py) usa calibraciones temporales para convertir ml a run_for(duration_ms). | No habilitar este cálculo para bombas reales por conectar red. Contrasta con DEC-006/053. |
| Entrada humana API | [rutas](../../../Web/routes/api.php), [ControlController](../../../Web/app/Http/Controllers/Api/V1/ControlController.php), [middleware](../../../Web/app/Http/Middleware/RequireApiV1Access.php). | POST exige usuario API activo, rol/scope/sitio e Idempotency-Key. Usuario Core o EdgePrincipal no equivale a ese principal humano. |
| Creación central | [ControlRepository](../../../Web/app/Repositories/Core/ControlRepository.php) crea pending y [outbox](../../../Web/app/Services/MqttV1/MqttIntentOutbox.php) opcional dentro de la transacción. | POST no es un «enviar comando ya creado localmente»: crear también en Desktop duplica responsabilidades/puede causar conflicto. |
| Feed hacia Edge | [SyncCommandFeedRepository](../../../Web/app/Repositories/Core/SyncCommandFeedRepository.php) lee commands pending/sent no expirados, y dosing_requests pending. | Leer no cambia estado; también puede entregar filas Core creadas por Desktop si comparten DB. No asumir que «no publiqué MQTT» significa «Edge no lo recibió». |
| Recepción Edge | [catch-up](../../edge/src/hydrobox_edge/application/catch_up_coordinator.py), [ingress](../../edge/src/hydrobox_edge/application/mqtt_ingress.py). | HTTPS/MQTT convergen en inbox/journal existentes; no otro broker, journal o protocolo Desktop paralelo. Dosing queda pending_calibration; no demuestra aplicación física. |
| Autoridad de sesión | DEC-080 acepta API humana separada **solo cámara**; [executor](../../services/control_executor.py) usa actor Core y seis OFF sistémicos. | No reutilizar silenciosamente token de cámara para control ni convertir Core ID/correo en identidad API. OFF/scheduler no deben fingir un usuario humano. |

Ocho pruebas existentes PASS: test_actuator_command_service,
test_desktop_edge_command_contract, test_dosing_service_compatibility,0.112s.
Puertos sintéticos, no DB/hardware. Una sonda adicional hace un handoff simulado
y lanza TimeoutError antes de responder: el servicio actual marca failed y
restaura desired. Confirma la incompatibilidad de esa semántica con una entrega
remota ambigua, no un fallo físico observado. QA ignorado del workspace:
`.hydrobox-review-20261019/control-transport-audit/`.

## 2. Dirección técnica recomendada

Reutilizar la ruta online aceptada en DEC-032/033/034/048/060/062:

`Desktop → API HTTPS → intención Core/outbox → MQTT o catch-up HTTPS → Edge → Arduino`.

La API autoriza y crea la intención online una vez; Edge conserva ownership
físico/deduplicación/calibración y Sync comunica evidencia. No crear otra API,
MQTT cliente Desktop ni abrir MariaDB a Internet. El canal Edge local autenticado
offline sigue siendo objetivo aceptado, no una implementación ni un fallback
implícito de esta propuesta online. No sustituirlo por comandos directos/legacy.

Esto es una recomendación de integración sobre contratos presentes, no la
selección de topología, runtime, PKI o enlace universidad↔casa.

## 3. Opciones evaluadas (B elegida; A no se implementa)

El usuario eligió B expresamente, no por autorizar un push. La comparación
siguiente conserva el coste auditado de ambas opciones:

### A. Conservar login Core y conexión API explícita para control

Es la extensión más acotada del patrón de cámara, pero requiere ampliar
DEC-080 explícitamente. El usuario inicia sesión API al conectar control remoto,
no en cada orden. Identidad/sitio API se muestran separados; no equivalencia por
correo/ID ni elevación del rol Core. Los dos contextos se validan según el alcance
del cliente y la API siempre vuelve a autorizar. Tokens en memoria y lifecycle
API existente, sin guardar passwords ni reenviar refresh ambiguos.

Conserva las otras vistas/login Core. **Coste UX:** hay dos identidades y un
inicio de sesión API adicional cuando no se tiene una conexión vigente; no
prometer login único ni acceso remoto de todas las vistas. Credenciales/sesión
de cámara no se adoptan automáticamente por ser técnicamente utilizables.

### B. Un único login API para Desktop

Reduce la doble identidad para el usuario y alinea clientes públicos, pero
no es reemplazar el gateway: exige diseñar transición de login, cuenta/usuarios,
permisos, recuperación, lecturas/CRUD Core y operación offline. Core y API tienen
identidades separadas; tampoco aquí se puede mapear por ID/correo implícito.
Aceptada por el usuario; el alcance/orden vigente está en la migración B.

La recomendación histórica de A por menor alcance queda descartada por la
elección del usuario. No añadir un segundo login contra el requisito integrado.

## 4. Alcance finito tras resolver la identidad

Antes de wiring productivo, cerrar juntos estos límites; no presentar un cliente
HTTP aislado como CTRL-01 terminado:

1. **Adapter/servicio online:** usar endpoints existentes, UUID e Idempotency-Key
   estables, expiración y sitio capturados antes de enviar. En esa ruta no crear
   primero otra fila Core ni llamar a DosingService temporal. DTO API no es una
   fila Core: no forzar api_uuid dentro de requested_by_user_id numérico.
2. **Resultado incierto:** timeout/respuesta inválida tras posible envío conserva
   la identidad para consultar/reconciliar, sin failed/restore deseado/reenvío
   automático ficticios. 202 significa pending; GET/404 no autoriza crear otra
   dosis con UUID nuevo. No inventar status público ni ampliar contratos sin gate.
3. **Vida del proceso:** mantener owner/slot/join y guardas de sesión sin widget
   en worker. DEC-090 acepta que logout/exit B no solicite seis OFF; aplicar
   esa separación sin perder las barreras de DEC-082/083. Definir autoridad de
   apagado explícito/Automation sin usuario; no usar una sesión revocada ni
   introducir un principal de servicio/mapping por conveniencia.
4. **Dosis y autonomía:** API puede guardar intención en ml; Edge actual la deja
   pendiente de calibración. Resolver calibración/HIL y correlación antes de
   habilitar dosis físicas. Automation headless y entrada offline tienen autoridad
   objetivo ya definida; no mover scheduler ni prometer continuidad por conectar
   solamente controles manuales. Registrar qué queda bloqueado hasta su cierre.
5. **Recepción:** escoger una sola ruta de persistencia de telemetría/evidencia;
   no insertar otra vez en Desktop lo que Sync ya proyectó en Core. Health de API,
   transporte y dispositivo son distintos; conectar HTTPS no pone hardware online.

No cambiar seguridad, outbox/receipts, formato MQTT/serial, schema o responsables
de capas incidentalmente. Si falta un contrato para alguno de estos puntos,
presentar la extensión mínima y resolver su gate antes de implementarla.

## 5. Verificación requerida, no resultados de este corte

- API client con respuestas controladas: éxito,401/403/404/409/422/429/5xx,
  TLS/hostname inválidos, timeout antes/después de aceptación y cuerpo truncado.
- Una intención por acción; misma identidad/idempotencia y ausencia de doble
  escritura/publish; conflictos no reemplazan otra solicitud.
- Sesión/sitio cambian durante login/POST/GET/refresh y al logout; no entrega a
  otra identidad ni captura de tokens por logs/QSettings/frames.
- Reconciliación, ausencia/freshness, seis OFF/scheduler/cierre según política
  acordada; sin retry físico por un error de lectura.
- Pruebas contra Laravel aislado y journal Edge simulado, incluyendo restart,
  duplicado, expiración y red cortada. No se reemplazan por un Mock que siempre
  devuelve True. Luego CI de los repos realmente modificados.
- Solo tras autorización: HTTPS/PKI/red y Edge reales, después HIL/calibración
  segura. No accionar bombas para probar conectividad.

## 6. Gate y siguiente paso exacto

La elección B está resuelta. Continuar con DESKTOP_API_IDENTITY_MIGRATION.md;
concretar lifecycle/autoridad de OFF/Automation antes de su wiring productivo.
La aceptación no autoriza deployment, credenciales,
hardware, nuevo schema o contratos incompatibles. Producción sigue Disabled y
CTRL-01/#27 OPEN mientras esas fronteras no estén verificadas y aceptadas.

## 7. Auditoría de Main2026-10-23: dependencias reales y decisión aceptada

Tras publicar por autorización e020d77/8a9543b/4265613, se revisó el arranque
real antes de cambiarlo. La frase anterior «después conectar Main» omitía
dependencias todavía sin migrar; no se deben saltar ni reemplazar con un
fallback Core. La UI de password propio publicada sigue siendo opcional,
no el arranque API integrado.

| Frontera | Evidencia real | Trabajo necesario antes de activar B |
|---|---|---|
| Identidad/root | main.py AuthenticationWindow crea ApplicationControlRuntime y AlertTickController; set_authenticated_user exige ID Core numérico. | Un owner con la sesión API, UUID/rol/sitio autorizados, inicialización TLS fuera de Qt y espera de workers; sin convertir UUID a ID ni iniciar ambos runtimes. |
| Páginas | HomeView construye todavía las páginas sin sus puertos API opcionales y abre Preferencias con ProfileService. | Inyectar los controllers/fuentes compartidos ya publicados en todas las rutas alcanzables, sin otro login ni actor Core. |
| Historial/PDF | HistoryView no acepta fuente API; _history_read_ports selecciona funciones de models.database. El PDF usa esa observación y su coordinador de proceso. | Migrar consultas/periodos/promedios y el origen del PDF sin DB directa, sin truncar a una página HTTP ni presentar ausencia como cero. Reutilizar la reserva/guardas de exportación existentes. |
| Cámara | CameraController legacy crea/posee CameraSession y login adicional; stop invalida esa identidad y expire_if_due incluye expiración del grant. En Summary API el preview está explícitamente deshabilitado hasta el owner común. | Usar la identidad humana compartida y separar cierre/expiración de vídeo de logout global; conservar limpieza/espera del receptor. No basta inyectar la instancia humana en el controller legacy. |
| Cierre/autonomía | DEC-082/083 y ApplicationControlRuntime solicitan seis OFF al logout/exit. Las escrituras humanas API requieren sesión/rol/scopes/sitio; no son autoridad sistémica sin usuario. | Elegir semántica de cerrar interfaz frente a apagar el cultivo; después concretar el canal/autoridad necesario. No reutilizar tokens revocados ni inventar principal de servicio o transportes. |

Actualización posterior a la auditoría: e1504da prepara el puerto opcional API
de Historial/PDF y conserva el coordinador existente; no está inyectado en Main.
Readings vacío ya alineado en Webde771ea/Mobile196229b publicados; carga O(N)
sigue por medir. a8e1475 LOCAL prepara cámara con identidad compartida y espera
de receiver/API worker, sin logout por media; puerto Summary aún sin Main/Home.
Ver DESKTOP_API_HISTORY.md. La semántica de cierre ya está aceptada a continuación.

**Política aceptada por el usuario2026-10-23 (DEC-090), aún no activada:** en el flujo B,
cerrar sesión/ventana desconecta usuario y vídeo, corta nuevas admisiones,
descarta lo aún no iniciado y espera trabajo ya iniciado sin replay; no solicita
seis OFF por el mero cierre de UI. Edge sigue ejecutando reglas/horarios
habilitados. El apagado seguro se reserva a una acción explícita autorizada,
con su contrato/safety/receipts, sin fingir ACK. Esto no decide el comportamiento
eléctrico ante apagado de Jetson o pérdida de energía, ni implementa calibración
o ejecución Edge de horarios todavía pendiente. No supone que la política Core
actual pause permanentemente las reglas: DEC-082 permite continuar tras OFF.

El usuario respondió «Sí: cerrar la interfaz no debe apagar el cultivo».
DEC-090 sustituye para B el OFF automático de DEC-082/083, no sus barreras
de trabajo y cierre. La ruta Core legacy no ha cambiado. La autoridad y el
contrato de la acción explícita de apagado todavía deben concretarse.

Continuar Historial/PDF, cámara compartida y composición root. No activar Main
incompleto, deshabilitar Historial como sustituto de migrarlo ni introducir
otro executor/cache/backend para eludir este gate. B/#27/DEC-088 siguen abiertos.
