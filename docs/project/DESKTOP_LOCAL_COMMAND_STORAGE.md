# Registro local — almacenamiento Core v8 y frontera de despacho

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
