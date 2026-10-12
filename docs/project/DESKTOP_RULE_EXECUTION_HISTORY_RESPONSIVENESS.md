# PERF-01 — Historial de ejecuciones en segundo plano

2026-10-12. Fase 31 / HD-022 / Desktop #27 abierto. Slice local; push/CI propia
pendientes. Continúa las guardas y catálogos de editores, no Historial general.

## Alcance y fronteras

Home admin usa defer_load=True: Ver historial abre inmediatamente un diálogo
de solo lectura con progreso indeterminado y Cerrar. Se captura en Qt el método
service.list_history y el UUID opcional de la regla, y el worker lee con
rule_uuid=<capturado> y limit=200. Sin filtro mantiene las últimas ejecuciones
del servicio; no cambia orden, ventana UTC, consultas ni formato de dominio.

El formulario/tabla se construye en Qt. Son las cuatro columnas anteriores:
Programada, Regla, Acción, Resultado; conserva local_time, execution_action y
execution_result. Orden enviada conserva tooltip de no ejecución confirmada;
error_message persistido no se presenta. No hay WRITE, ACK, retry físico ni
resolución de alertas desde este historial. No permisos/roles/scope/API nuevos.

La ruta sin defer_load conserva el historial síncrono anterior y su frontera
ERR-02. No se le atribuye la garantía de latencia/single-flight async ni se
reemplaza el login Core por la sesión API/cámara.

## Ownership y refresh

- El reader vive en la página, separado de listas/catálogos y del popup
  descartable. No libera el slot al cancelar SQL pendiente ni permite que
  cerrar/reabrir arranque queries solapadas en ese reader.
- Cada request contiene diálogo, query plain y contexto Core/epoch. Solo la
  petición y modal exactos y vigentes pueden presentar. Requests repetidas
  coalesce una última lectura; reopen en vuelo espera y descarta datos viejos.
- Close/hide/Home close/finally cancelan delivery y borran filas/cache/tabla.
  No detienen SQL ni hacen rollback. El resultado tardío no abre otro diálogo.
- Cambiar sesión o fallar el provider rechaza el historial y muestra una
  indicación específica de volver a abrirlo si la página sigue activa. No
  afirma que no se hizo READ: el texto «No se envió esta operación» sigue
  reservado a la guarda pre-WRITE anterior. No error modal sobre Home cerrado.
- El mismo owner modal bloquea otra apertura/editor/WRITE mientras está
  abierto. Se conservan closure y cleanup independientes de las guardas.

Actualizar limpia los datos anteriores antes de consultar y deshabilita el
botón mientras carga; Cerrar sigue disponible. Fallo/None/malformed snapshot
son unknown/error, no empty confirmado. El fallo de render parcial destruye
la tabla parcial y permite retry READ explícito con el mismo filtro. Éxito
con [] conserva el empty normal. Completed request se retira antes de pintar:
finished no lanza retry automático después de error o éxito.

## Verificación y límites

18 regresiones nuevas: query demorado/Qt vivo/threads separados, filtro UUID
capturado + limit 200, tabla read-only/orden/UTC/presentación sin diagnóstico ni
ACK fingido, fallo/retry/None/empty, render parcial, refresh sin filas viejas,
coalescing/reopen, éxito/error tardío al cerrar, sesión/provider/hide/Home close,
reentrada, compat sync y render hook fallido sin auto-retry. Los callbacks de
fixtures contienen aserciones para no escapar a Qt como un crash nativo.

Queries nuevas son fixtures; suite oficial usa DB temporal. No se mide una
SLA física de clicks/SQL/Jetson con demoras sintéticas ni se afirma HIL.
**535/535 Python oficiales**, MariaDB temporal/fresh Core v7/cleanup PASS.
**220/220 focales Windows y Linux**, incluidas las 18 regresiones nuevas;
compile/pip/diff PASS. Renders responsive/review Linux ambos roles y loading/
table/empty/error Qt Windows/Linux PASS. Loading/tabla Windows y error Linux
inspeccionados con texto/botones; sin credenciales ni aceptación física nueva.
Evidencia fuera de Git: perf01-rule-execution-history/. QA espera este reader
solo antes de comprobar/capturar, no en navegación productiva.
CI añade el módulo a amd64/ARM64; el run publicado de catálogos no verifica
este código nuevo.

Seguimiento: ce582e6/81ce1ba publicados con autorización, 38225873712 SUCCESS
ambos jobs primer intento (389/329 UI/API, 1 skip por runner, ambos 27 media;
renders/runtime/artifacts/upgrade/remove verdes). El siguiente slice local
8a6e596 corrige los datos TZ-01, con evidencia/límites en DESKTOP_TIMEZONE_DATA.md.
La sonda obsoleta siguiente se conserva como evidencia histórica del hallazgo,
no como estado del venv después de actualizar la dependencia.

La revisión conserva, no certifica, las reglas de zona del helper existente.
Sonda del venv: pytz 2022.1, America/Mexico_City convierte 2026-10-12T12:00Z
a 07:00/-05. Es una deuda previa de datos horarios, no causada por async ni
corregida por las pruebas verdes de compatibilidad. [IANA tzdb 2022f](https://data.iana.org/time-zones/tzdb-2022f/NEWS)
retira DST en la mayor parte de México después de 2022. TZ-01 necesita un
slice propio de dependencias/datos horarios y pruebas de conversión/calendario/
instalación por plataforma; no reescribir timestamps UTC persistidos ni fingir
que el wrapper nuevo corrige el cálculo anterior.

Siguiente: TZ-01 y Historial general/figuras/PDF con ownership seguro; escrituras,
auditoría/manuales/testing/aceptación de #27 siguen abiertos. Sin SQL, DB
persistente, secretos, contratos/framework, servidor/Jetson ni deployment.
