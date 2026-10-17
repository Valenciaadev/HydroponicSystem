# Telemetría afín — auditoría y política propuesta

2026-10-16. HD-022/Desktop #27, Fase31/PERF-01 OPEN.
**PROPOSED, no aceptada ni implementada. HARD GATE I antes de integrar.**
El push c18e01e/e088c52/c5edb3d fue autorizado y realizado. Su propia CI se
registra en CURRENT_STATE; no atribuirle los ocho casos nuevos de este corte.
CI39006924900 SUCCESS amd64/ARM64 intento1, sin rerun, SHA c5edb3d exacto:
961/916 UI/API (1 skip cada uno),15 preparatorias/14 Summary confirmadas ambas,
15 scripts y ambos27 media/runtime/renders/artifacts PASS.

## Auditoría del código existente

SimulatedEdgeCommandGateway.publish_telemetry ejecuta callbacks directamente
en el hilo que publica; subscribe no elige un hilo. Dos productores pueden
entrar concurrentemente al mismo callback y un callback puede reentrar al
gateway. No hay cola, serialización, presión de entrada ni ownership de DB
implícitos en ese Protocol. El retorno del callback se ignora: devolver False
NO rechaza el evento ni obliga al productor a conservarlo/reintentarlo.

AuthenticationWindow._ingest_edge_telemetry llama al servicio en ESE hilo.
Actualmente captura errores y devuelve sin ACK/replay durable; en éxito emite
dicts Qt y omite duplicados. El servicio conserva identidad RFC4122/source,
UTC, cero/missing, validación e idempotencia Core. No se sustituye ni se cambia
su esquema/transacción para resolver presión local. No hay transporte real
configurado: Disabled no emite y Simulated solo emite al invocarlo explícitamente.

El gateway toma tuple(subscribers) antes de iterar. Un unsubscribe posterior
no retira un callback de esa publicación ya capturada. close tampoco espera
callbacks activos; solo deshabilita publicaciones nuevas. Una excepción de
subscriber se propaga después de un posible fanout parcial; no es transacción
atómica de publicación. Esos límites NO son evidencia de un fallo físico ni
una promesa de thread-safety del gateway completo.

Ocho pruebas de caracterización en test_control_telemetry_contract.py retienen
callbacks con Events (sin sleeps): hilo real de llamadas READ/WRITE del servicio
con repository fake, productor bloqueado antes del siguiente evento, dos
productores concurrentes, unsubscribe con callback ya capturado, close durante
callback, excepción/fanout parcial sin retry, retorno False ignorado y reentrada.
Describen el contrato existente; NO implementan ni prueban saturación de una
cola que todavía no existe. No prueban MariaDB ni transporte/hardware reales.
Commit local2c50a7e:104 focales por perfil Windows Qt windows explícito/Linux
vendor/venv offline PASS; compile/pip check/diff/staging PASS. Triggers, comandos
y guard de ambos jobs incluyen el nuevo módulo para SU futuro push autorizado.
No producto/SQL nuevos: no repetir ni atribuir a este corte los1108 oficiales
del padre. Evidencia ignorada control-telemetry/ (Windows/Linux/CI/logs/metadata).

## Decisión pendiente — recomendación

No es posible prometer a la vez memoria acotada, productor siempre libre y
conservación de un flujo ilimitado sin otro mecanismo durable. Coalescer
snapshots crudos, descartarlos o crear un spool/ACK/replay nuevos serían
comportamientos distintos no autorizados por DEC-082 (que trata de control).

Propuesta acotada, sin nuevo almacenamiento ni transporte:

1. Un inbox acotado de snapshots inmutables para el owner existente. Ningún
   snapshot ADMITIDO se coalesce/descarta por saturación, logout o navegación.
   Mantener validación/idempotencia/UTC del servicio; el DTO público de éxito
   se publica solo después de ingestión y puede coalescerse para presentación,
   nunca antes de intentar persistir. No filas SQL privadas/frames/Qt en worker.
2. Al llenarse, frenar mediante espera al productor de SEGUNDO PLANO, no a Qt.
   La capacidad acota el inbox, no el número de hilos/payloads que un productor
   externo decida crear; no afirmar memoria global acotada. Publicación desde
   Qt no es una ruta válida de entrada asíncrona. Reentrada en el propio owner
   requiere tratamiento explícito, no esperar a una cola que él debe consumir.
3. Logout invalida presentación de la sesión, no mediciones ni suscripción.
   En salida, cortar admisión con una frontera atómica y despertar productores
   que aún esperaban espacio: no fueron admitidos y deben recibir rechazo
   explícito, no False ignorado ni un éxito ficticio. Tampoco reintento automático.
   Un callback ya capturado por el gateway puede llegar después de ese corte;
   debe fallar de forma explícita sin tocar recursos cerrados.
4. Terminar una ingestión ya iniciada; ejecutar los seis OFF pendientes ANTES
   del backlog de telemetría, sin interrumpir una operación/ingestión iniciada.
   Luego intentar TODOS los snapshots admitidos y desuscribir/cerrar/join de
   forma afín. Mantener Qt vivo y mostrar espera hasta fin. La implementación
   debe probar el orden de unsubscribe/drain/close con callbacks tardíos y sin
   esperar desde owner a un productor que a su vez espera al owner.
5. Un fallo de ingestión es resultado NO CONFIRMADO (la DB pudo haber hecho
   commit), no éxito ni pérdida silenciosa. Continuar el resto sin retry ni
   rollback ficticios. Conservar un estado/contador público acotado de errores;
   no copiar excepción/fila a Qt. No afirmar que todas las medidas se guardaron
   por haber drenado la cola ni inventar un ACK de transporte/Arduino.

Consecuencia funcional: la generación/publicación de telemetría puede esperar
cuando Core/control estén ocupados; la salida puede demorarse por el backlog
admitido o I/O bloqueado. Rechazos posteriores al corte/fallos DB NO tienen
garantía durable de recuperación en el gateway actual. La propuesta garantiza
intentos para admitidos, no conservación de datos ante fallo de proceso/DB,
ni captura física que continúe fuera del proceso. Debe aceptarse antes de código
de recepción; no inferir esa aceptación del push anterior ni de DEC-082.

## Después de la aceptación

Implementar inbox/receipts/resultados públicos + ingestión en el owner aislado
y factory Core, sin wiring Main/Views todavía. Probar capacidad retenida,
productores concurrentes, rechazo visible, callbacks inline/tardíos, logout,
OFF priorizado, drenaje, errores ambiguos, unsubscribe/close afines, Qt vivo y
recursos no retenidos. Verificar identidad/idempotencia/UTC/cero/missing con
Core temporal y Windows/Linux. Sin alterar contratos/gateway/DDL/calibración.

Después controller global y reconciliación READ aunque se destruya una página,
salida antes de quit, y wiring CONJUNTO manual/dosis/recovery/tick/OFF/telemetría/
close. No instalar un gateway híbrido compartido entre Qt y owner ni otro engine.
Fases32–34 y aceptación real siguen pendientes; no abrir/cerrar otra issue.
