# Telemetría afín — política aceptada e implementación aislada

Actualización de estado 2026-10-17: suscripción/ingestión/drenaje afines ya se
conectan en el runtime local de Main, sin gateway Qt compartido. Véase
DESKTOP_CONTROL_RUNTIME.md. Auditoría y evidencias inferiores son históricas.

2026-10-17. HD-022/Desktop #27, Fase31/PERF-01 OPEN.
**ACCEPTED por el usuario, DEC-083. Implementación y wiring requieren evidencia separada.**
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

## Política aceptada

No es posible prometer a la vez memoria acotada, productor siempre libre y
conservación de un flujo ilimitado sin otro mecanismo durable. Coalescer
snapshots crudos, descartarlos o crear un spool/ACK/replay nuevos serían
comportamientos distintos no autorizados por DEC-082 (que trata de control).

Alcance aceptado, sin nuevo almacenamiento ni transporte:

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
de recepción: aceptación explícita del 2026-10-17 después de explicar estos
límites, no inferida de DEC-082. Push2c50a7e/11bc3da autorizado y cumplido.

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

## Implementación del inbox (sin wiring de aplicación)

Código c61c982 publicado con b5a282b por autorización; propia CI39084202831
SUCCESS ambos jobs intento1, SHA b5a282bacaf140de9d20afaba60282acb7c8b5ef.
994/949 UI/API (1 skip por job),25 inbox/8 contrato/15 preparación/14 Summary/
25 bridge/30 owner confirmadas ambas;15 scripts y ambos27 media/runtime/renders/
artifacts PASS, sin rerun. No usar CI de11bc3da como propia del inbox.

ControlExecutor acepta telemetry_capacity positivo estricto (default32).
ControlPorts añade telemetry opcional; factories anteriores de cuatro puertos
siguen sin suscripción. CoreControlPortsFactory crea MeasurementRepository y
EdgeTelemetryIngestionService frescos dentro del owner, sin abrir conexión en
constructor. El servicio/SQL/DDL y gateway/contratos existentes no cambian.

TelemetryInbox comparte Condition con admisión/cierre del owner. Callback
registrado antes de start; recibe desde productores, valida con normalizador
existente y captura solo UUID/source_record/time UTC/seis escalares inmutables.
No dict mutable, fila SQL, callback de vista ni excepción en el resultado.
La frontera afín rechaza objetos numéricos custom mutables que float(obj) admita;
int/float/str/Decimal exactos y missing preservan la semántica del servicio.

La capacidad externa cuenta queued + active. Productor extranjero espera
espacio sin timeout/retry; al cortar admisión se despierta con
TelemetryAdmissionError(NOT_ACCEPTING). Su payload mientras espera pertenece
al productor: no prometer límite de memoria de hilos/transportes externos.
Hilo creador/main (futuro Qt consumidor) se rechaza sin espera/SQL. No hay
introspección universal de Qt: el controller debe construir el owner desde
su hilo GUI y no enviar eventos a través de widgets/callbacks de presentación.

Callback en el propio owner usa UN slot inline reservado adicional, incluso
con inbox lleno, para no esperarse a sí mismo. Ingestión recursiva se rechaza
con REENTRANT_INGEST. Esto puede adelantar el evento inline a los pendientes;
no hay promesa de orden global entre productores. Los admitidos externos son
FIFO; control ordinario/telemetría alternan cuando ambos esperan. La barrera
OFF siempre tiene prioridad después de lo iniciado. No SLA de equidad/latencia.

Salir corta admisión atómicamente con leave. Después de iniciado/OFF, se
desuscribe en owner con productores ya despertados; esto evita deadlock si un
unsubscribe espera a un productor. Se intentan todos los admitidos, se suelta
la referencia al servicio y después se cierra gateway. Un callback capturado
antes de unsubscribe pero invocado tarde conserva solo el inbox cerrado, no
puertos/servicios/Qt. Logout NO corta admisión ni descarta snapshots.

TelemetryReceipt es observación no bloqueante por defecto, no ACK durable.
TelemetryResult/State frozen publican inserted/duplicate/unconfirmed, batch ID
validado, contadores y únicamente el último resultado/última inserción para
presentación. Duplicado no genera aviso de inserción; error no se vuelve éxito
por drenar el resto. Ningún snapshot crudo se coalesce antes de ingestión.
Datos de error/log son códigos/tipo, no texto libre ni frames. La UI futura
deberá observar también los contadores de rechazo/no confirmados, no confundir
accepted de seis OFF con éxito de telemetría/apagado físico.

El receipt de salida sigue pendiente hasta drenaje/unsubscribe/close; el bridge
existente anuncia shutdown_ready solo con join(0) verdadero. La extensión posterior
de ControlBridge ya presenta cache frozen/errores queued de forma aislada, todavía
SIN delivery a las vistas activas. Main conserva su receptor
síncrono: no afirmar mejora UX integral ni un gateway híbrido instalado.

25 nuevas pruebas sin DB (incluida Qt viva durante ingestión/cierre retenidos),
dos nuevas Core temporales y extensión de checks de factory/guard CI.129 focales
por perfil Windows Qt windows explícito/Linux vendor/venv offline PASS.
1143 oficiales PASS sobre fresh Corev7/MariaDB10.6 temporal, sin skips/fallos;
cleanup/ausencia del contenedor hydrobox-automation-repository-test-20261017005245-0e5a9b
confirmados. Después solo se precisó el nombre del caso de arranque (sin cambiar
su cuerpo);129 focales finales vuelven a cubrirlo. Compilación/pip check/diff/
revisión de staging PASS. Resultado final/commits en CURRENT_STATE.
QA ignorado .hydrobox-review-20261017/control-inbox; sin hardware/DB persistente.

Push anterior2c50a7e/11bc3da cumplido: propia CI39011160167 SUCCESS ambos
intento1, SHA11bc3da60e082d32b3d84f5a8f6fbf7b55e8ec35,969/924 UI/API (1 skip
por job),ocho caracterizaciones/15 preparatorias/14 Summary confirmadas ambas,
15 scripts y ambos27 media/runtime/renders/artifacts PASS, sin rerun. Esa CI
NO incluye la implementación posterior del inbox ni sus nuevos casos.

Extensión posterior: DESKTOP_CONTROL_QT_BRIDGE.md documenta un único slot de
presentación, contadores absolutos, baseline sin replay histórico al invalidar,
guardas de sesión/reentrada/destrucción y estado final antes de shutdown_ready.
25 nuevas pruebas;154 focales por perfil Windows/Linux PASS. No cambia admisión,
SQL ni persistencia y no activa Main/Views. Evidencia oficial/commits en CURRENT_STATE.
