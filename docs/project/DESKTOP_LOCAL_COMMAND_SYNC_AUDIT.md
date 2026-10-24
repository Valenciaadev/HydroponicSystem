# Órdenes nacidas en Edge: auditoría y siguiente cambio mínimo

2026-10-24. Desktop base `1ff9034`, Web base `de771ea`.
Estado: **auditoría completada; registro local propuesto, no implementado ni aceptado por este documento**.
Actualización posterior2026-10-24: usuario autoriza preparar el contrato y
publicar el checkpoint; DEC-094 acepta ese alcance, no WRITE. Contrato puro
Web591f9f9/Desktop5527208 preparado localmente; DESKTOP_LOCAL_COMMAND_CONTRACT.md
describe evidencia, CI previa y siguiente unidad. Las secciones siguientes
conservan el corte de auditoría anterior, no un registro de ejecución ya activo.
#27/Fase31 sigue abierta. Ningún acceso WRITE local, despliegue o hardware habilitado.

## 1. Resultado verificable

La recuperación de lectura y su herramienta sudo no bastan para activar control.
Falta conservar y registrar la intención original local antes de sincronizar sus
resultados. Subirla como nueva solicitud central sería incorrecto: podría volver
a despacharse. No hace falta otro servidor, DB, coordinador o botón de actualización.

| Frontera auditada | Evidencia de código | Consecuencia |
|---|---|---|
| Admisión física Edge | `edge/src/hydrobox_edge/application/command_coordinator.py::submit` persiste request, TTL, wire/session y origen antes de I/O; solo admite `external`/`smart_rule` | Reutilizar ese owner. El registro actual no identifica un operador de recuperación. |
| Proveniencia de reglas | `smart_rule_runner.py` llama submit antes de `record_smart_rule_intent`; `event_store.py` hace UPSERT por actuador | Esa fila mutable no es un historial inmutable por orden ni garantiza la proveniencia antes del primer envío. No reconstruirla por el estado más reciente o por un UUID. |
| Ingress Desktop | `desktop_command_ingress.py` transforma set_state/run_for; no autentica personas | Puerto interno, no endpoint humano local. No exponerlo directamente. |
| Mapper Sync v1 | `sync_v1_mapper.py` tiene lista cerrada de topics; `command.received` solo admite transport mqtt/https | No inventar transport local ni colar un evento desconocido. Los resultados no contienen la intención completa. |
| Ingestión central | `Web/app/Repositories/Core/SyncIngestRepository.php::command` exige UUID preexistente | Un resultado local desconocido acaba rechazado, no registrado. |
| Control central | `ControlRepository.php::createCommand` crea pending, cambia desired_state y añade MQTT outbox | NO reutilizar este flujo para importar hechos históricos. |
| Catch-up | `SyncCommandFeedRepository.php::page` selecciona pending/sent no vencidos sin distinguir origen | Insertar una orden local pendiente sin exclusión explícita puede convertirla en una nueva solicitud ejecutable. No esconderla fingiendo ACK/fallo/vencimiento. |
| Recibos | Ingest crea recibo rechazado terminal; `SyncCoordinator` conserva rechazo y retira item pendiente | Registrar primero; un alta posterior no repara un evento ya rechazado. Mantener UUID, no regenerarlo para eludir deduplicación. |
| Evidencia antigua | Ingest aplica ventana automática de 30 días | No ampliar esa política ni prometer reconciliación ilimitada por este cambio. |

Estas son fronteras de código/pruebas sintéticas, no validación física de la Jetson.
El coordinador evita replay automático entre sesiones físicas; eso no demuestra
que una orden remota antigua no desplace una local reciente: el arbitraje WRITE
continúa siendo un gate independiente.

## 2. Fallo corregido durante la auditoría

Al repetir un batch previamente rechazado, Web devolvía `status=duplicate` con
`error` no nulo. Tanto el adapter HTTPS como el coordinador Edge rechazan esa
combinación. Una respuesta perdida podía dejar el envío pendiente sin poder
consumir su recibo terminal aunque Web ya hubiese guardado el rechazo.

Corrección mínima en `resolveExistingReceipt`: el recibo de éxito previo continúa
siendo duplicate sin error; el rechazo previo continúa rejected con su código.
No modifica el recibo almacenado ni reejecuta proyecciones, crea órdenes, altera
permisos, cambia schemas/fixtures o convierte un error en aceptación.

La regresión Laravel envía un resultado para UUID desconocido, verifica rechazo,
inserta después la orden SOLO en SQLite de prueba y repite el mismo batch:
continúa rechazado, un recibo, cero eventos proyectados y orden aún pending.
El harness Edge→adapter HTTPS→Laravel simula pérdida de respuesta tras commit y
reapertura SQLite: reintenta el mismo resultado, guarda rejected, deja cero items
pendientes y no crea ni cambia ninguna orden de control. Bridge por stdin en vez
de red/TLS real; reloj/credenciales sintéticos, sin serial ni hardware.

## 3. Propuesta acotada para el próximo tramo (aún no autorización WRITE)

1. Conservar en la **misma transacción de admisión local**, antes de I/O, una
   proveniencia inmutable por command_uuid y la intención completa: actuador,
   set_state/estado, UTC admitida y evidencia de sesión física. Para recuperación:
   principal_uuid local/generación del acceso verificado, sin token/password ni
   identidad API inventada. Para reglas: UUID/versión/evidencia, no la fila mutable
   del último actuador. No rellenar proveniencias antiguas que no puedan probarse.
2. Añadir un registro de intención Edge versionado a la API Web existente,
   separado semánticamente de crear una orden ejecutable. Concretar su schema,
   operación OpenAPI, límites y golden fixtures antes de implementar. El principal
   Edge autenticado fija sitio/dispositivo: el actor local es una atribución
   auditada por ese dispositivo, **no una cuenta central ni privilegios nuevos**.
3. Persistir orden histórica y metadata de origen/idempotencia de manera atómica
   en Core. Mantener estado pendiente si no hay evidencia: registrar admisión no
   demuestra envío/ACK. Excluir ese origen de TODO feed/publicador de ejecución,
   independientemente del estado o vigencia. Sin MQTT outbox ni cambios a
   desired_state por importar historia; reported cambia solo con evidencia válida.
4. Mismo UUID + misma identidad y cuerpo canónico devuelve el mismo recibo.
   Colisión con orden central/otro dispositivo/payload distinto es conflicto,
   sin apropiarse de la orden ni modificarla. Revisar también los endpoints humanos
   que buscan UUIDs existentes; coincidencia de payload no autoriza cambiar origen.
5. Edge conserva admisión/registro pendientes durables mientras no haya conexión.
   Solo después de aceptación/duplicado exitoso del registro envía los resultados
   dependientes con los UUIDs originales. Una respuesta perdida repite **registro
   de hechos**, nunca ejecución física. El rechazo de registro queda visible y no
   libera sus resultados como si se hubiese aceptado. No bloquear telemetría ajena.
6. Empezar con set_state reversible y proveniencia local demostrable. Dosificación,
   calibración, apagado global y calendarios necesitan sus contratos/evidencias;
   no admitirlos por analogía. No interpretar esta primera unidad como todo offline.

Core necesitará evolución **aditiva**, con fresh install y upgrade desde versión7
en MariaDB temporal; SQLite Edge necesitaría migración solo si añade estructuras.
Auditoría de implementación posterior2026-10-24: b9a11f0 reutiliza payload/hash
idempotentes de command_inbox para procedencia original, por lo que Edge sigue
v7 sin tabla ni migración nuevas. Ver DESKTOP_LOCAL_COMMAND_STORAGE.md para
estado/evidencia vigente; esta sección conserva la propuesta del corte inicial.
No aplicar nada a DB persistentes ni activar UI WRITE como efecto de aprobar el
registro. No otro repositorio API ni transporte de ejecución.

### Verificación necesaria de esa implementación futura

- Registro repetido/concurrente, mismo UUID distinto contenido/origen/dispositivo,
  y sitio/scope no autorizado; ninguna colisión modifica la orden existente.
- Fallo/rollback de admisión antes de serial: cero envío. Proveniencia disponible
  tras crash entre admisión y primer I/O; no inferir un resultado desconocido.
- Respuesta de registro perdida, reinicio y resultados adelantados: no hay ACK
  falso, resultado rechazado terminal ni segundo COMMAND por sincronizar.
- Órdenes locales pending/sent/terminales ausentes de catch-up y MQTT; UUIDs
  centrales siguen funcionando con sus contratos actuales.
- Sin conexión sigue la ejecución autorizada local sin esperar aceptación central;
  solo la exportación de resultados depende del recibo central.
- Telemetría y resultados de órdenes centrales siguen drenando; pendientes locales
  rechazados quedan auditables, sin loops de replay ni actualización manual obligada.
- No cambiar implícitamente ventana30d, TTL físico, reglas de seguridad o prioridades.

## 4. Evidencia del checkpoint

- Regresión Laravel nueva: FAIL reproducido antes del fix (duplicate vs rejected).
- Después: suite Laravel completa **416 PASS, 3877 aserciones** por plataforma:
  Windows20.76s y Linux185.43s, sin omisiones.
- Sync Laravel/contratos: **18 PASS, 149 aserciones**, Windows2.90s/Linux23.91s.
  Linux sin red, fuentes read-only y storage efímero; warning de cache de resultados
  Pest por vendor read-only, no fallo de las pruebas ni cambio de permisos.
- Harness real Edge/Laravel SQLite temporal Windows: **2 PASS, 1.727s**, incluida
  pérdida de respuesta/restart/rechazo durable. No equivale a TLS/serial/HIL real.
- Fronteras sync/mapper/HTTPS/reglas/ingress: **28 PASS**, Windows1.188s/Linux1.467s.
- Primera variante del fixture usaba command.received incompleto; se sustituyó por
  resultado de expiración válido y reloj controlado, sin inventar transport local.
  Primer comando focal usó cwd equivocado; repetido desde Edge con todos los casos.
  Primera invocación PHP Linux duplicó entrypoint; corregida sin modificar imagen.
- La ampliación a toda la suite Linux dio inicialmente18 fallos de vistas y398
  PASS180.02s: la reproducción focal mostró `Please provide a valid cache path`.
  El tmpfs nuevo de storage no tenía framework/views. Se prepararon esos directorios
  SOLO en tmpfs del contenedor y se repitió la suite; no se cambió producto para
  reparar el entorno ni se omitieron los casos. Repetición completa416 PASS/3877
  aserciones185.43s, incluida la vista SCADA antes fallida. Cache Pest también en
  tmpfs, sin el warning de vendor read-only de la primera corrida focal.

No cambios frontend/Mobile/dependencias, nueva API de registro, migración ni
permisos/secretos reales en esta unidad. Publicación nueva conserva aprobación humana.

CI propia del checkpoint previo `1ff9034`, corrida40088922331 terminada: paso
ecosystem PASS; job/global FAILURE únicamente uploader/cuota11:27:07Z. Protocol18,
Edge353/6 skips6.951s, peer2, Desktop2353/9 skips229.928s, Web131/2152 aserciones,
Android BUILD SUCCESSFUL8m51s, mirrors/Sync/MQTT mTLS/contrato7/ecosistema6 pasos
PASS. Esa CI NO incluye Web754c685 ni Desktop084e147 locales. Pin Desktop nuevo
exige publicar Web primero. Sin rerun, borrar artefactos, pagar o afirmar verde integral.
