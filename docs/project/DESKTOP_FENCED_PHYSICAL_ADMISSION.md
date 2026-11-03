# Admisión y recuperación física v2 — integración local

Actualizado2026-11-03. Dentro de DEC-095/DEC-096 y Desktop #27/Fase31.
Entrada MQTT/HTTPS v2 conectada localmente al coordinador, store y escritor
existentes, con peer simulado. No hardware, servidor o WRITE humano.

## Problema concreto

El ingreso anterior convierte una orden al payload físico y pierde su
precondición original. Además, comprobar autorización antes de esperar el
escritor serial permite que cambie durante esa espera. El rechazo previo al
despacho no puede representar una orden cuyo envío ya se intentó: esa orden
podría haber llegado al controlador aunque falte su respuesta.

## Implementación

- `CommandCoordinator.submit_fenced(message_id)` carga el mensaje del mismo
  inbox MQTT/HTTPS, comprueba bytes/hash, schema, sitio, dispositivo y UUID.
  Solo admite el `set_state` reversible que permite el contrato v2 existente.
  No acepta otra copia de la orden como sustituto de esa evidencia original.
- El payload del mismo `command_inbox` conserva una referencia inmutable al
  mensaje, topic, hash y generación originales, junto al request y envelope
  serial. No tabla, migración, schema público, worker, cola o configuración nueva.
  SQLite sigue9, Core10; protocolo físico v1 sin cambios.
- `PhysicalLink.send_guarded` utiliza su mismo lock y límite de envíos.
  La guarda síncrona se ejecuta **dentro** de la tarea de envío, después de la
  espera: no se coloca antes del `wait_for` que cede el turno al event loop.
  Solo True permite ofrecer bytes; False o excepción no escriben. Los fallos
  de política/storage anteriores a I/O no rompen la conexión.
- Bajo esa guarda, una transacción única revalida la autoridad original y
  registra admisión, hold externo existente, handoff MQTT y primer intento.
  Un duplicado concurrente no renueva hold, deadline, generación ni presupuesto.
  El handoff queda durable antes de I/O para que una caída no permita clasificar
  después ese intento como un rechazo previo al despacho.
- Se vuelven a comprobar vigencia UTC y preparación/deadline físico después
  del commit síncrono: guardar en disco también puede consumir tiempo. Si el
  intento ya quedó durable, se conserva como ambiguo y no se fabrica un rechazo
  o confirmación aunque finalmente no se ofrezcan bytes.
- Si la autoridad o vigencia falla antes de la primera admisión, inbox/journal/
  outbox guardan el rechazo original en la misma transacción, reutilizando
  `command.rejected` y su mapper. No comando físico, uptime, ACK o estado ficticio.
- Si ya hubo intento y cambia la autoridad, vence la orden o se agota el
  presupuesto de tres intentos, solo se permite QUERY, con el intervalo
  existente. ACK accepted se consulta después de su espera; terminales no se
  reejecutan. Nunca se transforma incertidumbre en fallo/expiración inventados.
- La recuperación existente vuelve a `submit_fenced` cuando ve esa referencia.
  Conserva envelope, sesión y presupuesto originales; otra sesión física no
  permite replay automático. El recorrido payload-only rechaza un UUID v2
  pendiente o admitido, en lugar de rebajarlo a v1.
- Una comprobación cruzada liga la acción serial al request del mensaje
  original; recalcular el hash de un payload físico alterado no lo legitima.

## Límite de integración

`composition.py` ya entrega el mismo `DesktopCommandIngress` a MQTT/HTTPS y
conserva el mismo coordinador para recuperación y reglas. El ingreso v2 llama
`submit_fenced(message_id)`, sin convertirlo en payload v1. Solo el coordinador
registra handoff/intento dentro del escritor; ingress lee esa evidencia durable
incluso si el transporte falla después. `handed_off` no significa ACK físico.
Sin enlace listo queda received y el worker existente recupera su original.
Los duplicados entre MQTT y el feed HTTPS no generan otra admisión ni hold.

Se cerró la vía de OTRO UUID remoto v1 para los tres actuadores reversibles
con autoridad inicializada. Mientras no existe cabeza, v1 conserva compatibilidad;
cuando existe, ni el modo automático posterior legitima el payload remoto viejo.
Los comandos scoped pasan por el mismo `send_guarded`, cuya guarda vuelve a
consultar autoridad después de esperar el escritor y antes de ofrecer bytes.
La composición normal siempre configura sitio/dispositivo; la ruta sin scope
permanece como soporte de las pruebas/protocolo anteriores, no como alternativa
de despliegue. Un sender scoped sin esa capability falla cerrado.

La regla local conserva una instantánea privada de sitio/dispositivo/generación
en el payload del inbox existente. Puede operar sin Internet en automático;
la intervención local suprime solo ese actuador. Un intento de otra generación
no se vuelve a ejecutar: si fue incierto solo QUERY, con el límite existente.
No se rellena generación en registros antiguos ni se cambia el contrato de
registro local, su hash, Sync, MQTT o protocolo físico. ALL_OFF interno mantiene
la vía safety y no se incorpora al ingreso humano. El hold v1 scoped se registra
con su primer intento dentro del escritor, no mientras aguarda en la cola.
Una exclusión no mata el worker ni registra una intención de regla no enviada;
otros actuadores continúan. No se inventa command.rejected v2 para un payload v1.

El FakeSerialTransport inmediato ofrece la misma capability para sus pruebas
sin cola; el runtime conserva PhysicalLink como único dueño de I/O/lock. No
se agregó servicio, cola, flag, tabla o migración. SQLite9 y Core10 sin cambios.

Unidad posterior LOCAL437b712 prepara el ingreso local autenticado interno,
sin componerlo ni ampliar IPC read-only; ver DESKTOP_LOCAL_AUTHENTICATED_ADMISSION.
Siguen pendientes timer/devolución causal y WRITE IPC/UI. Ese tramo deberá
reevaluar la regla actual al devolver autoridad,
sin reutilizar la intención vieja por coincidir su estado deseado. No declarar
que el periodo de cinco minutos o el control offline humano ya están activos.

La frontera comprobada es la entrada al transporte simulado. El futuro adapter
serial real deberá conservar esta guarda junto al escritor de I/O y no añadir
otra espera de admisión después. No se valida ese adapter, cableado o Arduino
mediante estas pruebas. Tampoco se completa cámara, calendarios, HIL o #27.

## Evidencia y errores corregidos

Integración2026-11-03:80 pruebas focales PASS12.014s (40 admisión/14 recepción/
26 reglas). Suite final Windows:511 enumeradas,465 PASS/46 skips existentes,
33.098s. Compile y ocho contratos/espejos PASS. Logs actuales en
`.artifacts/recovery-20261103/edge-ingress-*.txt` del workspace.
Linux:511 enumeradas,502 PASS/9 skips existentes,43.400s en python3.10-slim
ya instalado, sin red y con wheel Paho2.1.0 local. Fuente/protocolo/cliente
montados solo lectura, copiados al filesystem temporal nativo del contenedor;
sin volúmenes, DB persistente o dispositivos. No skips/deadlines relajados.

Pruebas nuevas:otro UUID v1, autoridad nacida mientras aguarda I/O, QUERY de
intento previo, generación de regla inmutable, aislamiento por actuador/safety,
recuperación sin starvation, sender sin guarda, supresión sin intención falsa,
MQTT→HTTPS y HTTPS→MQTT, simultaneidad, enlace offline/reapertura, cambio de
cabeza en cola, escritura incierta/reconexión y presupuesto sin ACK.
Dos fixtures iniciales se corrigieron: ALL_OFF creaba el hold global y evitaba
que la regla llegara a la cola; el bloqueo sintético ahora ocupa solo I/O.
Otro fixture ordenaba las claves JSON de MQTT de forma diferente al feed: se
conservó el orden original y el rechazo de bytes distintos, sin relajar hashes.

La evidencia siguiente corresponde a la preparación anterior b2a0907:

25 métodos nuevos cubren espera de escritor y de tarea, cambio de generación/
devolución, UTC/TTL agotados al guardar, cancelación, duplicados concurrentes,
rollback de admisión/handoff/rechazo, falta de capability de escritor, scope,
bytes/payload alterados, reapertura, presupuesto y ACK real del peer sintético.
Suites finales CPython3.10:495 enumerados por plataforma. Windows449 PASS/
46 skips,38.025s; Linux486 PASS/9 skips,40.773s. Ningún skip añadido por este
bloque. Compile/diff y ocho contratos/espejos canónicos PASS. Tiempos y salida
en logs locales `fenced-physical-*-verified.log`.

Durante la verificación se corrigió una transacción anidada del rechazo; se
mantiene un solo owner/BEGIN, sin habilitar transacciones anidadas. El ACK del
router conserva uptime serial como texto: se interpreta con el mismo criterio
del coordinador anterior, sin cambiar el protocolo. Un fixture llamó inicialmente
a un método de mapper inexistente; se corrigió para usar el batch público real.

Las primeras suites completas se invocaron sin `-t .` y fallaron al importar
dos módulos con imports relativos. Se corrigió el comando según `verify.sh`,
no los tests, sus límites o skips. Las invocaciones Windows en sandbox se
interrumpieron sin resultados; las corridas efectivas usaron el venv CPython3.10
con loopback asyncio permitido. Linux utiliza copia nativa efímera, sin red,
wheel Paho existente y sin DB persistente o dispositivo montados.

## Publicación previa, distinta de esta preparación

2026-11-03: push autorizado de16 commits Desktop hasta f34389d y10 Web hasta
e17a867 realizado; Mobile196229b sin cambios. Desktop41601023439 SUCCESS en
AMD64/ARM64, artefactos subidos; Ecosystem41601023491 SUCCESS. Estos runs cubren
el checkpoint anterior, no la integración local nueva.
Web41601066318 falló por dos avisos nuevos de dependencias. Corrección local
e73df30: symfony/mime7.4.22 y follow-redirects1.16.2; auditorías sin avisos,
615 Laravel/5002 aserciones,32 Node y build PASS. Push/CI propios pendientes.

Autorización cumplida: Web8ef3c13 y Desktopa7c6886/b10076b publicados.
Web CI40260138713 SUCCESS. Desktop CI40260167294: nueve etapas spine SUCCESS;
job/global FAILURE únicamente por cuota al subir el artefacto,02:56:59Z del26
(fecha local25). Protocol18, Edge470, peer2, Desktop2359, MariaDB30/184,
perfil Laravel349/3426 y Android BUILD SUCCESSFUL8m49s. No rerun/borrado/pago.
Esa ejecución no cubre los cambios locales de este documento.
