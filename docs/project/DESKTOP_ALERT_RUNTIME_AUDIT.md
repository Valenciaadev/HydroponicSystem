# Auditoría residual de avisos — Fase 31

Actualización2026-10-18: diagnóstico e9f344a/a38b2ab publicado; propia
CI39107628390 SUCCESS ambos intento1,1089/1044 UI/API (1 skip por job),8 runtime
ambas y resto del pipeline verde. Preparación aislada posterior publicada con
dd926e4/propia CI39109315217 SUCCESS ambos intento1. Wiring conjunto posterior
publicado9a23814/efe8bfa con CI39112802554 verde ambos migra tick Main a worker,
serializa admisión ACK y espera cierre compuesto control/READ Y avisos/finally.
ACK worker posterior e22e0f9/77e785b publicado/propia CI39144022656 SUCCESS ambos
intento1. Auditoría siguiente completada sin runtime nuevo:
DESKTOP_HISTORY_RESIDUAL_AUDIT.md; siguiente dibujo cooperativo Qt.
DESKTOP_ALERT_TICK_PREPARATION.md,
DESKTOP_ALERT_RUNTIME_WIRING.md, DESKTOP_ALERT_REVIEW_RESPONSIVENESS.md y CURRENT_STATE sustituyen el diagnóstico/orden
históricos de abajo; no volver a pedir pushes ya cumplidos.

2026-10-17. Desktop #27 / PERF-01 continúa OPEN. Baseline publicado
`4ed09a8` + `28b56be`; su CI propia `39089540692` terminó SUCCESS amd64/ARM64,
intento1. No es evidencia de hardware ni de latencia integral.

## Discrepancia detectada antes de modificar

`RELEASE_DEBT_INVENTORY.md` aún describe la factory Core como preparación
local, control en Qt y PDF pendiente de publicación. Git, Main y CURRENT_STATE
ya contienen esos bloques publicados. No se reimplementan: se actualizará el
inventario con evidencia propia, conservando los límites y el historial.

## Rutas residuales comprobadas

- `AuthenticationWindow._run_alert_tick`: consulta de schema y `AlertService.tick`
  aún síncronos en Qt (inicio y temporizador de 30 s). Tick no es solo READ:
  abre/repite/resuelve incidentes y registra intentos de notificación/reintentos
  existentes. El owner de control no es dueño de este servicio.
- `AlertView._acknowledge`: ACK humano aún síncrono en Qt; solo la relectura
  posterior es asíncrona en el panel activo. ACK no resuelve el incidente.
- El catch periódico guarda `(tipo, str(error))` y envía la excepción completa
  al logger. Un error de DB puede incluir consulta/datos; textos variables
  impiden deduplicar el mismo tipo y `__str__` puede fallar dentro del catch.

## Unidad segura de este corte

Acotar el diagnóstico periódico a evento/operación/tipo/outcome y deduplicar
por tipo, sin retener/renderizar el mensaje ni traceback. Conservar recuperación,
conteos, timer, guard de cierre y semántica de AlertService. No mover las WRITE
todavía ni añadir/cancelar/reintentar operaciones del dominio.

La migración posterior requiere ownership de servicio/recursos, exclusión de
trabajo, entrega ligada a sesión y espera al cerrar por escrituras iniciadas;
no basta un BackgroundCall cancelable ni aplicar DEC-083 de telemetría a los
avisos automáticamente. No se modifica la política existente de notificaciones.

## Verificación y límites del corte e9f344a

Tres controles negativos sobre el baseline fallaron antes del arreglo:
retención privada, deduplicación por texto y error dentro de `__str__`.
Después pasan; seis regresiones nuevas y dos existentes verifican también
fallo de schema, recuperación/conteos originales y guard de cierre.

71 pruebas focalizadas por perfil: Windows Qt `windows` 12.069s, Linux vendor
10.834s y venv9.655s offline, todos PASS. Incluyen avisos, logger, packaging y
27 de integración activa de control. Las primeras ejecuciones Windows/Linux
detectaron una aserción de test propia: logger usa `exc_info=False`, no None.
Se corrigió solo el test y se conservaron logs; no un fallo de producto/Qt/DB.
Además6 pruebas de política/AlertService sin DB PASS (Windows,0.001s), separadas
de las71 por perfil. Compilación, pip check, diff y hashes de cuatro archivos
contra overlay PASS.
No se repitió la suite Core oficial: sin cambio de SQL o servicios de dominio,
la validación de este corte es focalizada y no acredita nuevos1232 oficiales.

Paths/comandos y guarda de ambos jobs incorporan `test_alert_runtime` completo
(ocho casos; antes estaba solo en la suite local). Su CI está pendiente del push
autorizado futuro: no atribuirle la CI del baseline de control.

CI39089540692 exacta sobre28b56be521d2dd44fbfd6a016fbe6d27b97f1237:
1081/1036 UI/API, un skip OpenAPI por job,27 activas/29 controller/6 READ y
módulos previos confirmados en ambas arquitecturas;15 scripts, ambos27 media,
runtime/renders y tres artifacts finalizados PASS. Sin rerun. Core DB del
baseline solo local. CI-01 mantiene aviso Node20 de upload-artifact, separado.
QA ignorado: `.hydrobox-review-20261017/perf-audit` (logs negativos/iniciales/
finales, fuente y overlay congelados, metadata/log CI). Web/Mobile intactos.

## Siguiente bloque exacto

Tras publicar e9f344a y checkpoint con autorización y comprobar su propia CI,
caracterizar el tick periódico retenido y preparar su migración fuera de Qt:
servicio/recursos propios, una operación a la vez, conteos/diagnósticos públicos
y cierre que espere trabajo iniciado. No modificar la política de retry del
dominio ni abandonar notificaciones por destruir vistas. ACK humano posterior
con contexto de sesión/resultado ambiguo/relectura, no incluido implícitamente.
Fase31/#27 sigue OPEN; no comenzar/cerrar otra issue ni activar hardware.
