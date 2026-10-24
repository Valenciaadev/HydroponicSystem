# Registro local — almacenamiento Core v8 y frontera de despacho

## Actualización: endpoint API implementado localmente

2026-10-24. Almacenamiento/guardas c3a538a/d92f07c/cfc5049 ya PUBLICADOS y su CI
funcional pasó; solo falla subida de artefactos por cuota. Web66b1333 y
Desktop53aa1df LOCALES añaden el endpoint y su prueba transversal, sin deployment.

POST /api/v1/sites/{site_key}/sync/local-commands reutiliza Sanctum, principal
Edge, scope sync:write, vínculo Core site/device y rate limit existentes.
Comprueba autoridad antes de buscar incluso un duplicado. Guarda orden histórica
edge_local+recibo en una transacción; no ControlRepository, MQTT, desired/reported
ni ACK inferido. Recibo registered201/duplicate200, mismo UUID/hash/fecha original.
Actor/identidad/cuerpo distinto o UUID central/origen local sin recibo dan409.
Solo una violación real de unicidad consulta el ganador después de rollback;
no captura cualquier error como un supuesto duplicado exitoso.

Primer registro usa30d; duplicado exitoso se busca después de auth y antes de edad.
Cuerpo>4096 da413; contrato/JSON/clave inválidos422; mismatch de dispositivo del
cuerpo403, binding no autorizado404/config incompleta503. Fallos PDO/SQL503 sin
diagnósticos privados ni recibo ficticio. Expiración conserva admitted_at+TTL,
incluido intent vencido; overflow DATETIME se rechaza, no retima historia.
Sin política adicional de reloj futuro sobre Sync v1. Web exige Core v8 explícito
antes de desplegar, no auto-migración ni nuevo schema en esta unidad.

Pruebas finales:

- Laravel completo Windows462 PASS/4197 aserciones20.81s. Linux completo461
  PASS/4192 en238.55s antes de añadir el caso PDO final; luego35 casos HTTP finales
  PASS/168 en38.68s Linux, incluido PDO. Sin omisiones nuevas.
- 35 casos HTTP incluyen ambos actores,46 mutaciones compartidas, token sintético
  REAL revocado, scope/clase/sitio/dispositivo,30d/retry, payload, rollback,
  conflictos y Sync físico separado que no cambia reported/desired ni recibo.
- MariaDB10.6.23 con SQL Core canónico:5 pruebas/34 aserciones PASS Windows4.53s
  y Linux55.93s. Procesos PHP separados intercalan tras SELECT vacío real: duplicado
  idéntico, otro actor, central/local en ambos sentidos y fallo de recibo.
  DB RAM/guard de propiedad, sin env real, volúmenes persistentes ni SQL simulado.
  Linux usa solo loopback compartido entre contenedores, sin puertos publicados.
- Harness Edge→Laravel existente ampliado:3 PASS2.543s Windows con recibo real
  validado por Python después de perder respuesta. Un registro central, cero
  MQTT, desired intacto y ningún command en ejecutor Edge. Stdin/kernel Laravel,
  no red HTTP/TLS/hardware. Nuevo caso comparte opt-in del harness, no se oculta
  en su ejecución explícita; la suite Edge normal lo omite como sus otros casos.
- Contratos/pins7 PASS0.467s, mirrors/ContractsOnly/Pint/py_compile/PS syntax/diff
  PASS. CI existente añade MariaDB/PDO MySQL y reemplaza ausencia de ruta por
  pruebas de autorización/registro; no workflow ni dependencia de aplicación nuevos.

Primer negativo HTTP se codificaba con postJson, que transformaba1.0 en1; fixture
corregido para preservar el token decimal, sin relajar producto. Fixture Sync
manual falló422 por UUID de batch arbitrario; usa batchUuidFor existente y pasa,
sin modificar el contrato. No errores pendientes de este bloque.

No productor Edge, WRITE manual ni I/O físico activados. Sigue publicación/CI
propia y proveniencia inmutable antes de I/O en el owner/store existente; luego
consumidor de recibo y gate de resultados. No inferir actores viejos. #27 abierta.

## Corte anterior: almacenamiento (evidencia histórica)

2026-10-24. #27/Fase31 OPEN. Webc3a538a y Desktopd92f07c LOCALES, sin publicar.
Continúan DEC-094; no habilitan endpoint, WRITE, arbitraje ni hardware offline.
SQL canónico en database/core; especificación Web docs/sync/local-command/v1/STORAGE.md.

## Unidad terminada

- Una columna de origen central/edge_local en actuator_commands, sin alterar
  estados ni atribuir actores a historia antigua. Default conserva órdenes previas.
- Una tabla local_command_registrations: FK al padre local, sitio/dispositivo,
  cuerpo canónico ASCII con actor original, SHA-256 y registered_at milisegundos.
  Recibo/origen/intent local inmutables; evidencia de estado puede avanzar.
- Fresh Core v8:31 tablas,1 vista,versiones1–8. Migration008 desde v7 aditiva,
  sin modificar datos operativos previos. DDL MariaDB no es rollback atómico.
- Feed Sync y selector Core transicional filtran central ANTES del límite.
  Historial sigue visible. Creación central rechaza UUID local aunque coincidan
  campos físicos; no apropiarse de una orden local por retry.
- Append MQTT rechaza origen local; worker existente también bloquea outbox local
  accidental antes de publicar. Solo marca terminal ese outbox, nunca fabrica
  sent/failed/expired/ACK de la orden local para esconder pending. Sin nuevo retry.
- CI existente añade prueba fresh+upgrade y casos feed/MQTT; pin Webc3a538a exige
  publicar Web primero. Sin workflow/dependencia/servicio/DB adicionales.

SQL verifica relaciones, JSON/size/hash/identidad acotada e inmutabilidad, NO
sustituye validación de contrato, autoridad actual, edad o correspondencia
cuerpo↔orden. La próxima transacción API deberá crear orden histórica+recibo
juntos, sin desired_state/outbox. Esa operación aún NO está conectada.

## Evidencia local

- Core completo MariaDB10.6.23: fresh, schema,42/42 integridad, limpieza y upgrades
  v2→v3→v4→v5→v6→v7 PASS, más fresh/v7→v8 con45 comprobaciones PASS. V7 conserva
  sus conteos completos mediante parámetro explícito, no auto-detección/fallback.
  Se revalidaron verificador histórico final y fresh/upgrade final45 PASS.
- Conservación command pendiente y outbox antes/después de008; hash golden,
  FK que rechaza padre central, update/delete/UUID duplicado, JSON/hash/keys
  inválidos, rollback de orden al fallar recibo y no cambio desired/reported/MQTT.
  Solo contenedores nuevos sin red/puertos/montajes del usuario, eliminados al
  acabar; cleanup retira también el volumen anónimo propio de la imagen MariaDB.
- Laravel completo Windows428 PASS/4029 aserciones36.44s; focal final Linux42
  PASS/371 aserciones54.24s, sin red y storage/cache tmpfs.5 casos nuevos, incluye
  pending/sent aún vigentes, rechazo de alias y lectura de historia conservada.
- Python cola/historial+base5 PASS Windows0.115s/Linux0.390s; contratos/pins más
  esos casos12 PASS0.392s. Harness Edge→Laravel real stdin/SQLite temporal2
  PASS1.777s. No HTTP/TLS/serial/HIL nuevo. Pint/py_compile/diff/ContractsOnly PASS.
- Fallos iniciales SQL1267 (collation hash),1406 (clave versión larga) y fixture
  PowerShell que eliminaba .000Z reproducidos/corregidos sin relajar checks.
  Hash compara bytes; clave v8 cabe en VARCHAR32; fecha de fixture conserva UTCms.
  Primer PHP sandbox no pudo cargar vendor; mismo test fuera del sandbox PASS.

## CI propia publicada (NO cubre estos commits nuevos)

Push autorizado Web591f9f9 y Desktop5527208/c7de763 cumplido. Web40127213085
SUCCESS backend/frontend:423 Laravel/3992,12 MariaDB/100,20 frontend,build/audit0.
Desktop40127219173 sobrec7de763: verificación ecosystem SUCCESS; job/global FAILURE
SOLO uploader/cuota20:02:40Z. Protocol18, Edge359/7 skips5.905s, peer2,
Desktop2354/9 skips152.251s, Web138/2267; Android BUILD SUCCESSFUL6m4s;
harness Sync2 PASS0.491s, mirrors/Sync/MQTT mTLS/contrato7/ecosistema6 pasos PASS.
Sin rerun/borrado/pago ni verde integral. CI Linux no-root conserva skips previstos.

## Siguiente unidad

Solicitar push Webc3a538a y Desktopd92f07c + continuidad; comprobar su propia CI.
Después implementar registro transaccional/idempotente en la MISMA API con
principal Edge y sitio/dispositivo autorizados, conflictos UUID/origen/cuerpo,
recibo original ante respuesta perdida y ventana30d sin retimar. Pruebas en DB
temporal. Todavía sin productor Edge, exposición WRITE, arbitraje ni I/O real.

Deployment de esta revisión Web requiere aplicar Core v8 ANTES, con autorización
y respaldo. NO se migró DB persistente, configuró Jetson ni activó servicios.
Cámara/calendarios/aceptación/manuales siguen pendientes; #27 no se cierra.
