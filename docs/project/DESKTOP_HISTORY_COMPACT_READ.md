# Desktop — PERF-01: proyección compacta de lecturas Historial

2026-10-12. No migración/DDL, contrato API compartido, layout, renderer, WRITE,
política horaria, hard cap de filas ni paginación SQL nuevos.

## Auditoría y cambio acotado

`models.database._get_measurements` pedía 16 columnas/dicts a get_snapshots,
incluidas nueve metadata que descartaba al producir seis valores y fecha para
Historial. El repository nuevo get_history_rows usa cursor dictionary=False
y SELECT de ph, orp, water_temperature, water_level, air_temperature,
air_humidity, captured_at. WHERE/params conservan start >= / end < y orden
captured_at DESC, measurement_batch_id DESC; no LIMIT, offsets o muestreo.
Cursor y conexión se cierran ante execute/fetch/create/close fallidos.

Los cinco adapters públicos de Historial usan esa proyección, pero conservan
su firma, strict/fallback, límites civiles OS, listas de tuples de siete,
valores/None/ceros/Decimal y conversión horaria. history_row_to_legacy_tuple
comprueba ancho/tipo y reutiliza utc_naive_to_local sin reescribir timestamps,
microsegundos o política OS/IANA. Fallo/malformado no es un empty exitoso;
mensajes/logs siguen acotados. No SQL en Views ni conexiones compartidas UI.

La API get_snapshots completa conserva su SELECT/dictionary/metadata y no se
modifica: consumidores de metadata pueden seguir utilizándola. Los mocks de
dos módulos existentes ahora inyectan errores en get_history_rows, el port
real, para no pasar accidentalmente por un TypeError de un Mock sin configurar.
Views/queued/contexto/tuples compartidos/staging PDF y sync compat intactos.

## Evidencia y límites

13 regresiones unit nuevas: columnas/cursor/no límite/orden/params, fallos y
cleanup, API completa intacta, cinco filtros/contrato/precisión/formato previo,
errores privados/default/strict/malformado/empty. Dos integration reales
comparan proyección vs API completa, mismos captured_at con desempate por ID,
bound inclusivo/exclusivo, ceros/missing/all-missing y adapter completo. Se
ejecutan SOLO mediante el verificador oficial con MariaDB temporal, no en
los jobs UI sin DB. Fixtures con UUID propios y cleanup, nunca DB persistente.

685/685 oficiales, fresh Core v7/MariaDB temporal/cleanup PASS antes de la
guarda posterior de cobertura CI. Upgrade v6→v7 + verificador fresh y
mariadb-check PASS/cleanup en otro contenedor aislado; database/ (DDL,
migrations/views) sin cambios.
239/239 focales Windows y Linux vendor/venv, incluyendo módulos Sensores/
Características/estado operativo restaurados. Final 13/13 Windows de
packaging/Avisos y 26/26 en cada perfil Linux de compact/packaging/Avisos,
incluida guarda ampliada al cuarto módulo. Compile/pip/diff PASS.

Muestra única sintética 80 000 filas, cursor fake que construye el resultado
dentro del intervalo tracemalloc: peak Python pipeline dict-full→compact
62.70→19.06 MiB, ambos entregan 80 000 tuples de siete. Datos numéricos/fecha
compartidos; no RSS, servidor real, red, tiempos/SLA/Jetson medidos. Evita
metadata/dicts sobrantes, no hace bounded-memory el resultado final.
Todo el periodo/JSON/PDF sigue en memoria; SQL paging/streaming, costo de view
y datos voluminosos reales requieren siguiente auditoría. No truncar para
obtener una cifra pequeña. Sin layout nuevo ni aceptación física nueva.
QA externa perf01-projection, fuente 1dc30d2 + mounts explícitos, Linux sin
red/.env/wheel pytz pinneado, no nuevas dependencias. CI añade el unit y
compat adapters ambos jobs y triggers para unit/integration.

## CI-03 detectado al verificar el push anterior

6b16b41/5031915 publicados con autorización; CI 38325214996 SUCCESS ambos
jobs intento 1, SHA 5031915, 528/434 UI/API (1 skip OpenAPI por runner), ambos
27 media/controller, runtime/renders/upgrade/remove/artifacts. No rerun.
El conteo ARM menor motivó audit de las listas desde SHA: el cambio anterior
omitió sensor_read_responsiveness, sensor_info_lifecycle,
operational_status_views y alert_view del comando ARM64: 34 tests ausentes.
La suite oficial Windows de ese corte sí los incluía. No reinterpretar la
CI verde incompleta como prueba de cobertura conservada ni fallo de Qt/OS.

Fix local separado 1dc30d2 restaura todos los módulos del baseline anterior
y convierte la línea ARM a lista legible. Nueva guarda en test_linux_packaging
examina comandos unittest ejecutados de ambos jobs, no solo triggers/nombres
en comentarios; falló en ARM antes del fix y pasó después. En este sucesor se
amplía también a alert_view. Coverage corregida localmente, su CI propia sigue
requiriendo push autorizado; no rerun del SHA defectuoso para esconder el cambio.

Seguimiento: 1dc30d2/60f3086/87d78f5 publicados con autorización. CI propia
38327422582 SUCCESS ambos jobs intento 1, SHA87d78f5: 549/489 UI/API (1 skip
cada uno), 15 scripts y ambos 27 media/renders/runtime/artifacts. Logs confirman
guard y cuatro módulos/34 tests ARM restaurados: CI-03 corregida/publicada,
historial previo conservado. Stream READ dc5c4a2/535464a publicados, propia CI
38330053483 SUCCESS ambos jobs intento 1: DESKTOP_HISTORY_STREAM_READ.md,
sin full raw list y contexto/unread/cleanup conservados, no SQL paging.
PDF page-volume0dc3b51/7407771 publicado, 38333106002 SUCCESS ambos intento1:
DESKTOP_HISTORY_PDF_PAGE_VOLUME.md. Framesdd605e3/gutter38cfeb8 publicados con
86100f5/38372793520 SUCCESS ambos intento1: DESKTOP_BACKGROUND_RETENTION.md y
DESKTOP_SIDEBAR_NATIVE_GUTTER.md. Sucesor local2e5aab1: DESKTOP_PROFILE_ERROR_BOUNDARY.md.

Siguiente: publicar/verificar ese sucesor; después retención
total/SQL paging/draw visible/metadata disco/escrituras de dominio. #27/PERF-01/
CTRL-01/OPS-01 abiertos; no HIL, hardware, servidor/Jetson, secretos, deployment,
calendarios/timestamps guardados ni ACK fingido. Web/Mobile sin cambios.
