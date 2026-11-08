# Cámara local: autorización y transporte entre los procesos existentes

2026-11-08, #27. Modelo y adapters internos locales, sin composición/activación. Usuario
aceptó explícitamente comprobación500ms/margen máximo1s (DEC-102).
Decoder9f5d530 publicado/CI42528863295 SUCCESS amd64/arm64; cadencia810eb38
publicada, CI propia en CURRENT_STATE. No hardware/Jetson/despliegue autorizado.

## Restricciones comprobadas en código

LocalRecoveryAccess liga el grant al objeto de conexión creado por Core, no solo
al UID. Copiar su token a otro socket/proceso NO permite autorizarlo. IPC1/2 son
JSON de4KiB/32KiB, cuatro conexiones, sin operaciones de media. No ampliar esos
límites ni pasar vídeo/nativos por Edge core. DEC-036 mantiene cámara en proceso
separado. No compartir credenciales/hash/SQLite de recuperación con cámara.

## Flujo propuesto, sin otra cuenta ni backend

1. Desktop usa la misma sesión de recuperación local. Extensión IPC3 compatible
   agrega camera_ticket; IPC1/2 conservan campos/scopes/bounds y comportamiento.
   V3 se selecciona explícitamente al configurar la nueva vista, sin downgrade
   ni reenvío de contraseña a cámara ni a otro endpoint tras error.
2. Core valida su sesión/canal/UID originales y emite ticket opaco, en memoria,
   específico del sitio/dispositivo y UID del solicitante, un uso y5s. Un ticket
   posterior del mismo canal sustituye el anterior: no crece una cola de permisos.
3. Desktop conecta al socket Unix MEDIA del proceso cámara, verifica servidor/
   directorio/SO_PEERCRED y entrega solo ese ticket. Cámara comprueba al viewer
   por UID real del kernel, no por un UID elegido por Desktop.
4. Cámara presenta el ticket al Core por socket Unix de autorización privado,
   separado del socket de cuatro clientes y del admin root. Reutiliza componentes
   del owner Core, no otro servicio/DB. Solo UID de servicio cámara explícito,
   distinto de UIDs humanos; no login/password/actuadores por ese canal.
5. Core consume ticket, valida referencia a sesión ORIGINAL y devuelve lease de
   lectura de cámara. Cámara renueva contra Core; vídeos van directamente entre
   cámara y Desktop, nunca por el proceso Core ni por SQLite/MQTT/API pública.
6. Preview/fullscreen comparten receptor y decoder preparados. Una interrupción
   de cámara puede reconectar con ticket fresco mientras persista la solicitud
   de vista y la sesión local original, con backoff y generación; no vuelve a
   pedir contraseña ni requiere Actualizar. Logout/stop/expiry impiden reconexión.

## Política funcional aceptada — DEC-102

Comprobar la sesión en Core cada500ms, con lease máximo1s. Si Core no
responde o ya no permite esa sesión, la vista LOCAL se pausa a más tardar al
vencer ese segundo, sin conservar última imagen como LIVE. Se reconecta cuando
vuelva la autorización de la misma sesión; si la sesión expiró/reinició Core,
requiere login local normal, sin replay de contraseña ni restaurar token viejo.

Esto NO requiere Internet ni servidor central. No modifica el cultivo ni la
cámara de Web/Mobile: la captura/publicación remota continúa con sus grants
válidos. En ausencia de toda demanda autorizada queda idle, sin grabación.
El cierre voluntario del cliente limpia su mailbox de inmediato; la cota1s
describe revocación/fallo del verificador frente a un consumidor que siga unido.

No prometer instantaneidad por tener una caché de permisos. Cerrar la vista o
sesión limpia inmediatamente SU imagen; el margen1s se aplica a pérdida de
autorización/servicio con un consumidor que todavía siga unido. No nuevo login
ni extensión del TTL absoluto8h. Aceptación solo para implementación software,
sin despliegue, usuarios/secretos reales ni hardware.

## Fronteras y presupuesto concretos del candidato

- Sesión máxima8h/idle30min/fallos5-en5min y cooldown30s existentes intactos.
  Lectura de cámara cuenta actividad, igual que las lecturas automáticas ya
  aceptadas. Lease <= restante ABSOLUTO de la sesión original, nunca8h+1s.
- Referencia en memoria a sesión/canal original, no bearer humano almacenado en
  cámara ni credencial maestra. No se usa esa referencia para órdenes físicas.
- Ticket/lease distintos, aleatorios256b, servidor solo índices hash; no DB/log/
  URLs/QSettings. Máximo4 slots originales; expirados/revocados/sustituidos no
  generan cola. Ticket consumido no se reproduce para fabricar lease nuevo.
- Lease ligado a conexión de servicio cámara y UID viewer; desconexión de ese
  servicio invalida sus leases. Reinicio Core borra permisos transitorios, no
  credencial recuperable. Rotación/logout/idle/8h se comprueban en el owner.
- Deadline cliente calculado conservadoramente desde INICIO de consulta, no
  desde recepción tardía; timeout de consulta250ms y renovación500ms. Cero o
  tiempo agotado significa denegado, no extender el deadline con un retry.
- Canal auth: JSON cerrado y acotado, sin vídeo. Scope fijo site/device según
  configuración existente; no inventar IDs propuestos ni autorizar otro sitio.
  No usar socket admin ni añadir UID cámara al login humano para simplificarlo.
- Media Unix: handshake acotado, máximo4 espectadores, un AU pendiente por
  consumidor y límites2MiB/Annex-B/seq/captured_at del decoder preparado. Framing
  binario separado de IPC1/2; header máximo512B. Datos parciales/oversize/timeout
  cierran ese stream; un viewer lento no bloquea captura ni otros viewers.
- Solo paths/UIDs explícitos con propietarios/grupos/permisos verificados. No
  chmod, provisión de usuarios, permisos de dispositivos o instalación automáticos.
  Todo opt-in y deshabilitado por defecto hasta composición verificada.

## Orden de implementación y pruebas

1. Referencia interna a lectura original y presupuesto restante, sin nuevo wire/
   listener/TTL elegido. Tests de caducidad/rotación/logout/objeto canal/owner,
   incluido límite exacto8h, reloj regresivo y ausencia de permiso de actuadores.
2. Política resuelta: autoridad efímera ticket/lease, contrato compatible y
   adapters Unix/roles preparados. Ver DESKTOP_LOCAL_CAMERA_AUTH_IPC.md; todavía
   no compuestos por runtime/CLI. No conectar permisos de otro canal.
3. Media server en proceso cámara y cliente/receiver en el mismo worker Desktop;
   plugin del controlador existente, sin captura ni decoder en Qt.
4. Prueba E2E sintética Unix real/Linux, restart/corte/revocación/inactividad,
   respuestas perdidas, backpressure y carga conjunta sin bloquear Core.
5. Solo después perfiles/servicios/hardware explícitamente revisados, no por
   aprobar este diseño. Nano no disponible no se sustituye por un pinout supuesto.

Esta etapa mantiene source of truth/procesos/tecnologías aceptados; la ventana
de revocación local ya fue aceptada (DEC-102). No afecta contratos Web/Mobile,
Core12/SQLite16 ni relay/TURN/publicación del servidor C02.

## Modelo interno verificado — 2026-11-08

LocalRecoveryAccess prepara referencia owner-only a la sesión/canal original y
presupuesto absoluto. LocalCameraAuthority implementa tickets/leases con límites,
namespace separado, vínculo UID/scope/conexión, hashes solo en memoria, sustitución
del mismo canal y limpieza selectiva. No crea sockets ni autoriza órdenes.
24 casos nuevos (10 referencia y14 autoridad); con20 regresiones de recuperación,
44 PASS3.640s. Suite Edge1017 enumeradas/plataforma: Windows942 PASS/75 skips
137.697s y Linux1007 PASS/10 skips54.639s. Clientes/UI Desktop45 PASS/1 skip3.280s.
Cubren cierre/rotación/idle/8h, validación lenta cruzando TTL, permisos de otro
canal/UID/sitio/servicio, un uso/replay, límites4, fallo de store y recuperación
sin rehash/password, referencias no utilizables como token de control, y cero
persistencia de permisos/secretos. DB solo temporal; Linux sin red ni dispositivos.
No prueba todavía transporte, imagen o cota E2E1s: falta componer adapters y vista.
No se aplicó nada a Jetson ni se cambió contrato IPC1/2 o SQLite16/Core12.
