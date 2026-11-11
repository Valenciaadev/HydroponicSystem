# #27 — Operación local Jetson sin Internet ni servidor

## Candidata visual local preparada — 2026-11-10

La composición local del mismo HomeView ya presenta Inicio, Sensores, Actuadores,
Automatización y Reglas inteligentes, con su navegación/tema y una sesión local
real, distinta de la identidad API. Reutiliza visor/control existentes. Los
catálogos instalados se consultan por IPC V4, sin edición central desconectada.
V2/V3 y la tabla diagnóstica siguen por defecto; la candidata requiere opt-in V4
y actualización coordinada. No se ha instalado esta UI en la Jetson ni aceptado
su uso físico. Pruebas y alcance en DESKTOP_LOCAL_POLICY_READS.md y CURRENT_STATE.

Sensores, conexiones, Nano y calibración están diferidos por el dueño hasta que
entregue el inventario. No cerrar A13–A18/#27 ni adelantar A19–A21 por este avance.
Los cortes siguientes de interfaz pendiente corresponden al historial.

## Aceptación física de cámara local — 2026-11-10

El propietario confirmó tres recorridos en la Jetson: vídeo que se actualiza,
cierre completo de Desktop y nueva entrada con vídeo, y recuperación automática
del vídeo en la MISMA sesión tras reiniciar únicamente hydrobox-camera.service.
En este último caso no cerró la ventana ni introdujo otra contraseña. Un primer
reinicio con la app cerrada solo probó arranque; no se contó como reconexión.

Fuente de cámara7fdfdfa843b62275e707627be9fc341eb381ff5b, NV12 explícito720p30
en el mismo adaptador GStreamer, sandbox y dispositivo autorizado. PID final8148,
NRestarts0; enabled y active. Core conserva fuente9059798/PID5736/NRestarts0 y
startmonotonic4264704825: no se reinició para esta corrección. Desktop2dcf4c3,
SDK, API, contraseña y SQLite conservados. No Nano/MQTT/actuadores/relay activados.

Al cerrar el visor se comprobó /dev/video0 libre en seis muestras durante26s,
con ambos servicios activos. Durante vídeo, dos muestras separadas10s dieron
44,380,160–44,482,560bytes de memoria del servicio y deltaCPU5.833s (~58% de
un núcleo). Muestra breve, no benchmark/SLA ni medición de30fps sostenidos.
No se guardaron imágenes. Habilitado inicio automático tras aceptación; aún
no se ha probado un reinicio completo del SO con este servicio habilitado.

CI propia7fdfdfa: Package42793586642 SUCCESS ambas arquitecturas; Ecosystem
42793586544 SUCCESS9pasos en intento2. El intento1 agotó1200s en escalado Qt:
causa NO establecida ni corregida por el rerun. Evidencias separadas conservadas.
Diagnóstico local discovery sin DB:2318tests PASS393.557s/11skips, sesión73543exit0.

A15 tiene aceptación física parcial; faltan cortes/reinicio offline reales y
aceptación integrada del alcance. A13/A14/A17/A18 siguen pendientes de integración
física/HIL. A16 tiene provisión e ingreso gráfico aceptados, no toda la matriz.
La interfaz habitual offline se integra al final de ese bloque; A19–A21 después.
Web/Mobile todavía no reciben vídeo de este perfil local. #27 permanece abierta.


Aceptado por el usuario: **2026-10-21**. DEC-088. Requisito obligatorio de cierre
de Desktop [#27 / HD-022](https://github.com/Valenciaadev/HydroponicSystem/issues/27),
no backlog de una issue posterior. Estado: **SOFTWARE PREPARADO POR UNIDADES; INTEGRACIÓN FÍSICA Y ACEPTACIÓN
JETSON PENDIENTES**. No es una declaración de offline físico completo.


## Interfaz offline integrada — aclaración del propietario (2026-11-10)

El propietario confirmó que, después de reiniciar Ubuntu, su contraseña local
abre la tabla de sensores y actuadores. Esto acepta el ingreso gráfico y la
presentación provisional de lecturas; NO acredita sensores/control/cámara físicos
ni aceptación completa del offline.

La tabla actual es transitoria. Antes de completar el bloque offline de #27 se
debe reutilizar la interfaz habitual de Desktop (navegación, temas y componentes),
con Inicio, Sensores, Actuadores, Automatizaciones y Reglas inteligentes según
compatibilidad local. Cámara sigue dentro del alcance offline ya acordado.
La sesión se identifica claramente como local y solo ofrece acciones autorizadas
por los contratos existentes. Consultar reglas/calendarios instalados y su estado
no concede edición central sin conexión: conservar límites vigentes, dependencias
de API y restricciones de control/dosificación. Mostrar por qué una acción no
está disponible y distinguir datos actuales, antiguos y sin lectura.

No crear otra app, backend, cuenta central o ejecutor. La interfaz consumirá los
servicios/adaptadores locales existentes de Edge; cerrar sesión o ventana no
interrumpirá cultivo/cámara. La tabla puede conservarse como diagnóstico, pero
no será la única interfaz offline final. Validar los recorridos local/API, arranque
sin servidor, reconexión y permisos por vista con el propietario.

Orden aceptado: dejar esta integración visual para el cierre del bloque offline,
continuar primero sus capacidades pendientes y después A19–A21. Es requisito de
esta misma #27, no refinamiento opcional posterior a la issue.


## Corte actual — 2026-11-08

Los checkpoints siguientes son históricos. Login/lecturas/provisión sudo y
control manual acotado están preparados. Calendarios headless, aislamiento de
fallos remotos y retención30d confirmados/nunca pendientes están compuestos en
Edge. Cámara añade permiso de la misma sesión, cliente3, transporte Unix, decoder
nativo y preview automático, más composición opt-in en Core/cámara existentes.
Cinco E2E sintéticos con Linux/Qt/PyAV y UIDs separados verifican el flujo; no
acreditan cámara ni control físicos. JetPack/L4T36.4.7, GStreamer1.20.3, plugins
requeridos y caps MJPEG1280×720@30 de MX Brio705 ya fueron recibidos: no volver a
pedir ese inventario. Faltan perfil/roles/arranque y aceptación Jetson, firmware/
variante Nano, sensores/conexiones/calibración y medios remotos reales.
CI/SHA y resultados en CURRENT_STATE y DESKTOP_LOCAL_CAMERA_PROCESS_COMPOSITION.md.
A13–A18 siguen abiertos para aceptación; A19–A21 conservan prioridad posterior.

Auditoría/diseño2026-10-23: [propuesta mínima](DESKTOP_LOCAL_OFFLINE_DESIGN.md)
contrasta el código vigente y ordena seis unidades finitas dentro de #27.
El canal IPC fue aprobado después (DEC-091). Seguridad concreta y contrato de
registro local estaban pendientes en esa auditoría; avances concretos abajo.
774f3e0 publicado implementa la proyección pura; c4ce197 publicado conserva
identidad/edad del estado reportado en SQLite v6 y cache monotónica. No pantalla
offline disponible ni acceso autenticado ya conectado. Detalle en el diseño.
DEC-092 Accepted concreta perfil de recuperación; base interna8b83755 añade
credencial/sesiones/intentos con SQLite v7 aditivo, publicada.95aeecf publicado
conecta adapter IPC de lectura con validación peer Linux; sin activar arranque,
credenciales reales. Cliente publicadoe116de8 valida servidor antes del password.
74f0d0b publicado conecta entrada/formulario y lecturas automáticas con configuración
explícita; probado Qt→IPC→Edge temporal Linux, no servicio Jetson activo ni
offline completo. WRITE/cámara/calendario/provisión siguen pendientes.
e8fa1e5 PUBLICADO compone IPC opt-in en owner/store/link existente, sin crear cuenta
ni directorio; falta provisión administrativa real y aceptación Jetson. Fallo de
endpoint no detiene cultivo; cierre drena hash/canales antes de DB/lock.
93f959b PUBLICADO prepara provisión/rotación interna;097d9a2 LOCAL implementa
canal/CLI sudo separados de lectores, con peer/permiso/TTY y mismo owner/store/
worker. Sin activación/provisión Jetson real; DESKTOP_LOCAL_PROVISIONING.md.
Detalle DESKTOP_LOCAL_READ_IPC.md.

## Actualización de implementación — 2026-11-03

Los checkpoints superiores son históricos. Lecturas/login/provisión local de
software ya están preparados; no falta diseñarlos de nuevo.14de0da/f873176
PUBLICADOS con CI41616991076 SUCCESS añaden temporizador/devolución. Nueva
unidad LOCAL conecta control seguro IPC v2/Desktop en mismo owner/coordinador:
solo ventilador/lámpara/bomba de agua, cinco minutos, resultado pendiente y
consultas sin replay. V1 sigue read-only; Desktop nuevo requiere Edge v2.
Ver DESKTOP_LOCAL_CONTROL_IPC.md y CURRENT_STATE para pruebas y límites exactos.
Faltan cámara local sin API/relay, autonomía de calendarios, adapter físico real,
provisión/aceptación Jetson y matriz A13–A18. No operación offline física completa.

La unidad siguiente de cámara separa captura única de demanda/publicación remota
y port local en memoria, con584 Edge por plataforma PASS y límites en
DESKTOP_LOCAL_CAMERA_FANOUT.md. No preview disponible por esa preparación:
auth/canal/decoder/captura y WHIP reales siguen pendientes. Se solicitaron
versiones JetPack/L4T/GStreamer; ya recibidas:L4T36.4.7/ARM64 y
GStreamer1.20.3. Falta inventario de plugins/caps antes de fijar integración.

## Alcance aceptado

Desktop estará instalado en la propia Jetson. Perder Internet, API, servidor o
broker no debe impedir la operación local de sensores, actuadores y cámara ni
la ejecución autónoma de reglas/automatizaciones ya recibidas y habilitadas.
Esto presupone alimentación, almacenamiento y enlaces físicos funcionales;
no promete continuidad ante avería/agotamiento de disco o corte eléctrico.

- Sensores: lecturas locales actuales, timestamps/freshness y error/ausencia
  explícitos; nunca presentar el último valor guardado como medición en vivo.
- Actuadores: estado reportado local separado del solicitado; control manual
  autorizado a través del MISMO coordinador/journal Edge, con UUID, dedupe,
  límites/safety y evidencia real. No serial/GPIO directo desde la pantalla,
  fake ACK, doble despacho o bypass de calibración/dosificación/HIL.
- Cámara: previsualización local autenticada sin API/grant/relay central como
  requisito de disponibilidad. Conservar un único owner de captura y separación
  de fallos respecto al control; no se pide grabación automática de vídeo.
  Aclaración2026-10-23/DEC-090: cerrar sesión/ventana Desktop solo cierra su
  playback, nunca el servicio Edge de captura/publicación ni los viewers Web/
  Mobile autorizados. Probar también la misma cuenta en varios clientes; logout
  local no es revocación global. El servicio puede esperar demanda cuando no
  hay viewers; no convertirlo en grabación permanente por esta aclaración.
- Autonomía: Edge debe ejecutar localmente las últimas reglas/horarios
  habilitados/versionados recibidos, aunque Desktop esté cerrado. Completar
  calendario headless/sync/dedupe; no dejarlo como deuda posterior al cierre.
- Persistencia: reutilizar SQLite durable Edge para mediciones/resultados/
  estados/reglas y eventos pendientes. No otra MariaDB réplica, multi-master
  general ni guardar vídeo en la DB. Capacidad/fallos de guardado son visibles,
  sin prometer retención offline infinita o recuperación garantizada de hardware.
- Reconexión: sincronizar evidencia idempotente, conservar trazabilidad local
  y reconciliar versiones sin merge silencioso. No repetir órdenes terminales,
  dosis o solicitudes remotas caducadas ni sobrescribir una acción local válida.

## Usuario maestro: recuperación local limitada, no backdoor

Cuenta exclusiva de cada Jetson, provisionada explícitamente; contraseña propia
guardada mediante hash, nunca texto plano/contraseña universal en código/Git.
Permite entrar tras reiniciar sin servidor, aunque no haya sesión API vigente.
No se hace pasar por una cuenta API/Core ni reutiliza tokens vencidos.

Alcance: sensores, cámara y estado/control manual local seguro. Sin administrar
cuentas centrales, resetear contraseñas remotas ni editar configuración/reglas
compartidas. Entrada explícita y visible como recuperación/modo local; no un
segundo login cotidiano ni fallback silencioso de la identidad online B.
Acceso restringido al equipo local, sin exposición de red anónima; registrar
localmente intentos y acciones, sin secretos. Protecciones físicas no anulables.

Antes de implementar deben concretarse provisión/rotación/recuperación,
protección del store, sesiones e intentos y arbitraje online↔local. No inventar
valores de TTL ni afirmar revocación central instantánea sin conexión. El
usuario aceptó la capacidad y límites, no credenciales reales ni parámetros
criptográficos concretos. Cualquier decisión adicional importante conserva gate.

## Base existente frente a faltantes

`edge/.../adapters/sqlite/event_store.py` ya implementa SQLite/WAL, journal,
outbox, telemetría, reported_states, smart_rules_local y estado del runner.
SyncCoordinator difiere envíos fallidos y conserva eventos; hay feed/runner
de umbrales con pruebas simuladas. **Eso no equivale a pantalla offline.**

Faltan autenticación de recuperación, canal local autenticado Desktop↔Edge,
lecturas/control UI, cámara local y completar autonomía de calendarios e
integración física. Main ofrece localmente una ruta API explícita y conserva
la entrada legacy sin ajustes compartidos; ninguna es la recuperación offline
aceptada. Producción fail-closed y serial real Edge todavía pendientes. El
receptor de cámara actual usa grants/relay; no satisface
por sí solo la previsualización offline. No duplicar ese flujo como solución.

Auditoría2026-10-21:15 pruebas existentes SyncCoordinator/SmartRuleFeed/Runner
PASS0.210s en contenedor Linux sin red, SQLite temporal/código readonly. No son
pruebas del usuario maestro, pantalla/cámara offline ni hardware real.

## Cierre y pruebas obligatorias

La matriz [A13–A18](DESKTOP_ACCEPTANCE_MATRIX.md) exige: corte de Internet,
servidor inaccesible con red local funcional, corte de broker, arranque/reinicio
offline sin sesión central válida, salida de Desktop conservando autonomía,
fallos del sensor/cámara, credenciales incorrectas y acciones no autorizadas,
reconexión sin duplicar órdenes y trazabilidad hasta la API.

Registrar candidato/entorno/pasos/resultados y autorización HIL; simulación no
demuestra sensores/cámara/actuadores físicos. Dar al usuario los pasos Jetson
cuando corresponda y solicitar autorización antes de accionar hardware. No
cerrar #27 dejando estas capacidades como futuras, salvo nueva decisión expresa
del usuario. Esta aceptación NO autoriza deployment, secretos, pruebas físicas
ni los pushes de commits actualmente pendientes.
