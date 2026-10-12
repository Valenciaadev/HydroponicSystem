# Desktop — TZ-02: periodos civiles de telemetría

2026-10-12, Fase 31 / #27. Corrección local de READ y cálculo, no SQL ni
reprocesamiento de fechas persistidas. Continuación de TZ-01 ya publicado.

## Hallazgos reproducidos

`local_period_start_utc(1, now=2026-11-12 12:00 America/New_York)` daba
`2026-10-12 05:00` UTC, cuando la medianoche civil era `04:00` UTC. Restar
meses a un datetime pytz conserva su offset localizado, sin resolver las
reglas de la fecha destino. El clock default `datetime.now().astimezone()`
también ofrecía un offset actual fijo, no las reglas para fechas anteriores.
Actualizar pytz (TZ-01) no corrige esa aritmética.

Otro defecto del mismo cálculo: tres meses hacia atrás desde 2026-05-31
recortaban el inicio a febrero 28; sumar meses desde ese inicio recortado
terminaba la última ventana el 28 de mayo, perdiendo tres días.

## Corrección y política conservada

- Cada endpoint se calcula como fecha/hora civil naive y se localiza en su
  propia fecha. pytz usa `localize(..., is_dst=None)`; objetos dateutil/fold
  usan sus reglas y comprobaciones de existencia/ambigüedad.
- No se hace `normalize()` de un instante calculado con offset viejo: eso
  desplazaría la hora civil objetivo. Week rolling conserva hora local, no
  impone duración fija UTC; atravesar DST puede dar 167/169 horas.
- Meses se anclan individualmente al final solicitado: febrero 28/29,
  marzo 31, abril 30, mayo 31. Extremos contiguos compartidos, orden cronológico
  y `[start,end)` UTC ya usado por MeasurementRepository intactos.
- El endpoint final conserva exactamente el instante aware aportado,
  incluidos fold/microsegundos. `now` naive se rechaza en todos los builders.
  Counts semanales/mensuales <=0 siguen devolviendo `[]`.
- Un endpoint calculado ambiguo/inexistente produce ValueError, sin elegir
  una ocurrencia ni moverlo automáticamente. READ strict distingue error de
  empty; HistoryView mantiene su aviso genérico/retry y no expone la causa.
  Una UI de elección de fold/gap no se implementa incidentalmente.
- **No se cambia la política de zona**: Historial/telemetría siguen OS-local,
  Automation sigue HYDROBOX_TIMEZONE/IANA. `_system_timezone()` obtiene reglas
  de registro Windows (`tzwinlocal`) o de zona OS POSIX (`gettz`); sin fallback
  silencioso UTC si no puede determinarla. No lee configuración de Automation,
  no mapea abreviaturas OS a IANA ni cambia reloj/TZ/registro del host.
- Se conserva `utc_naive_to_local`/snapshots y el formatter anteriores, valores,
  cero vs ausencia, contratos tuples, repos, queries/WRITE y figuras. No worker
  ni cambio de performance aún. `once_at_utc`, `next_run_at` e históricos
  persistidos no se modifican/recalculan.

APIs contrastadas con la dependencia existente dateutil 2.8.1 y
[documentación primaria de zonas](https://dateutil.readthedocs.io/en/stable/tz.html),
sin instalar/actualizar dateutil, Qt ni otras librerías. Las reglas del OS
son responsabilidad operativa; el pin IANA pytz no las reemplaza. Windows
registry/dateutil no acredita todos los cambios históricos IANA: no declarar
exactitud mundial/histórica de cualquier host. Alinear zona OS y sitio y
reiniciar tras cambios operativos sigue pendiente de la instalación real.

## Verificación

27 nuevas regresiones: NY primavera/otoño, México histórico, Tijuana,
medianoche con offset distinto al mediodía, Sao Paulo midnight gap, gap/fold
pytz/dateutil rechazados, final aware fold conservado, clipping/leap months,
orden/labels/UTC/contigüidad, fuente OS/Windows/POSIX/default con clock de reglas,
fallo de fuente/naive, snapshot sin cambio y adapters READ-only/strict.
Expectativas explícitas y mocks de repos, no DB persistente.

El baseline reprodujo offsets/clipping incorrectos. Primer ciclo con helper
nuevo detectó fixture clock Mock incompatible con isinstance; se corrigió el
fixture a subclase datetime, sin debilitar validación productiva ni omitir tests.
**585/585 oficiales**, fresh Core v7/MariaDB temporal/cleanup PASS.
**120/120 focales Windows**, **120/120 Linux vendor** y otros **120/120 Linux
venv system-site-packages**. Sonda nativa Windows usa tzwinlocal; sonda Linux
TZ=America/New_York solo dentro del contenedor verifica reglas OS y display.
Compilación/pip/diff PASS. No layout modificado; fronteras de gráficas/cierre/
PDF e Inicio incluidas en pruebas, sin producir un nuevo PDF ni aceptación visual.

QA fuera de Git `.hydrobox-review-20261012/tz02/`: fuente 34e3bf9 + archivos
explícitos/wheel, Linux sin red/.env. Linux local amd64, no Jetson físico.
CI añade el módulo a ambos paquetes; requiere su propio push/run.
Seguimiento: 1e526d8/3cfc6a6 publicados con autorización, 38292151664 SUCCESS
ambos jobs intento 1: 443/383 UI/API (1 skip OpenAPI por runner), 27 periodos,
ambos 27 media/controller/renders/runtime/upgrade/remove/artifacts. No verifica
el siguiente Historial async local 66bc6b0; ver DESKTOP_HISTORY_READ_RESPONSIVENESS.md.
TZ-01 8a6e596/34e3bf9 fue publicado con autorización y CI 38284259117 SUCCESS
ambos jobs primer intento: 416/356 UI/API (1 skip OpenAPI por runner), 21
horarios y 6 calendario, ambos 27 media/controller, import vendor/renders/
runtime/upgrade/remove/artifacts. Ese run no cubre esta corrección TZ-02.

Siguiente: publicar/verificar este slice y abordar READ async de Historial
general; luego figuras/PDF/escrituras con ownership seguro. #27/PERF-01/CTRL-01/
OPS-01 siguen abiertos. Calendarios existentes creados con datos antiguos,
alineación de zona OS/sitio y pruebas físicas requieren revisión autorizada;
ningún hardware/Jetson/servidor/secreto/DB persistente fue tocado aquí.
