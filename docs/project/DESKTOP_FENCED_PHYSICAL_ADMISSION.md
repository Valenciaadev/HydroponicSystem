# Admisión y recuperación física v2 — preparación local

2026-10-25. Dentro de DEC-095/DEC-096 y Desktop #27/Fase31. Implementación
simulada en el coordinador, store y escritor existentes; **entrada automática
MQTT/HTTPS v2 todavía sin conectar**. No hardware, servidor o WRITE humano.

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

Reanudación auditada el2026-11-03 tras la presentación: los25 casos de este
coordinador pasan otra vez con peer simulado/SQLite efímera (5.995s). No se ha
activado la ruta. `composition.py` ya entrega el mismo `DesktopCommandIngress`
a `MqttIntentIngress` para MQTT/HTTPS y conserva el mismo coordinador para
`CommandRecoveryWorker` y `SmartRuleRunner`; no falta otro servicio o cola.
El siguiente bloque debe transportar la referencia durable completa hasta
`submit_fenced`, cubrir duplicados entre transportes, desconexión/ACK/reinicio
y bloquear el despacho payload-only de OTRO UUID sobre el mismo actuador.
La guarda actual por UUID no cubre esa última vía: `submit` todavía termina
en `serial.send` sin la precondición original. No basta con cambiar una llamada
en MQTT para habilitar el flujo. La exclusión debe respetar safety y la
recuperación de intentos inciertos, sin inventar rechazo/ACK ni reintentar
actuaciones antiguas. Esta auditoría no amplía el contrato ni habilita hardware.

`MqttIntentIngress` sigue dejando un match v2 en received; todavía no invoca
esta preparación. El método nuevo se ejercita directamente en pruebas. No se
añadió un flag para activar una ruta parcialmente verificada.

Antes de conectar la entrada automática quedan el recorrido completo de ambos
transportes y su recuperación, y la exclusión de vías v1/legacy que todavía
podrían actuar sobre el mismo actuador con otro UUID. La guarda por UUID no
pretende resolver por sí sola esa exclusión global. Después siguen productor
local autenticado, timer/devolución causal y WRITE IPC/UI; no se autoriza ninguno
por completar estas funciones internas.

La frontera comprobada es la entrada al transporte simulado. El futuro adapter
serial real deberá conservar esta guarda junto al escritor de I/O y no añadir
otra espera de admisión después. No se valida ese adapter, cableado o Arduino
mediante estas pruebas. Tampoco se completa cámara, calendarios, HIL o #27.

## Evidencia y errores corregidos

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

Autorización cumplida: Web8ef3c13 y Desktopa7c6886/b10076b publicados.
Web CI40260138713 SUCCESS. Desktop CI40260167294: nueve etapas spine SUCCESS;
job/global FAILURE únicamente por cuota al subir el artefacto,02:56:59Z del26
(fecha local25). Protocol18, Edge470, peer2, Desktop2359, MariaDB30/184,
perfil Laravel349/3426 y Android BUILD SUCCESSFUL8m49s. No rerun/borrado/pago.
Esa ejecución no cubre los cambios locales de este documento.
