# Desktop — TZ-01: datos horarios reproducibles

2026-10-12. Fase 31 / #27. Corrección local de dependencia y empaquetado;
no implementación de transporte ni autorización para calendarios físicos.

## Causa y corrección

El venv Windows y el runtime pip Linux tenían `pytz==2022.1` / IANA 2022a.
La sonda UTC `2026-10-12 12:00` se mostraba `07:00/-05` en México central.
[IANA 2022f](https://data.iana.org/time-zones/tzdb-2022f/NEWS) retiró DST tras
2022 en la mayor parte de México; [reglas Mexico_City](https://data.iana.org/time-zones/tzdb-2022f/northamerica)
dan `06:00/-06` para esa fecha. No es un problema del lector async.

Se fija solo `pytz==2026.5` / IANA 2026e en `requirements/base.txt`, común a
desktop, linux-package y jetson. Se retiran los dos pins antiguos y la
dependencia apt `python3-tz` del paquete/perfil CI. Se conserva pytz/localize,
Python 3.10, Qt5 y todas las dependencias nativas/versiones restantes.
El venv Jetson `--system-site-packages` usa su instalación pip propia; `.deb`
usa su vendor antes que site-packages. No desinstalar python3-tz del host.

[PyPI 2026.5](https://pypi.org/project/pytz/2026.5/) publica un wheel
`py2.py3-none-any` sin dependencia nativa; metadatos y hash contrastados:
`e658af3757f9e26a9d25dd2aff38335acd92bc9104f890a894b2c1ba28311b03`.
La versión disponible fue comprobada, no se actualizó pip/Qt/framework.
PyPI recomienda zoneinfo en Python moderno y advierte del límite de pytz en
2038: una migración futura requiere pruebas/política explícitas; este slice
de compatibilidad no certifica fechas desde 2038 ni sustituye la biblioteca.

## Contratos conservados

- Core DATETIME/UTC naive sigue siendo UTC, no hora local ni nuevo contrato.
- Formatter y editor convierten solo para presentar/definir nuevas fechas.
  Editar un once existente sin cambiar su hora mantiene el mismo instante UTC.
- Recurrencias siguen hora civil/IANA y cursor estrictamente posterior.
  Gap diario avanza a la primera hora válida; fold usa la ocurrencia estándar.
  El editor once sigue rechazando gaps y eligiendo la ocurrencia estándar.
- No SQL/migration/WRITE/recalibración, offsets fijos globales, fake ACK ni
  modificación automática de timestamps/calendarios existentes.

## Evidencia

18 regresiones iniciales reprodujeron el baseline obsoleto (13 failures con
subtests + 1 error de fold). Tras el pin, 21 tests horarios + 2 de packaging
nuevos; expectativas explícitas, no calculadas con el helper bajo prueba:
México invierno/verano 2026, histórico DST 2021, frontera Tijuana, daily/
weekdays y medianoche local, antiguos gap/fold mexicanos inexistentes en 2026,
política Nueva York, once/UTC/naive, editor cargar/guardar, zona inválida,
telemetría y periodos rolling de México 2026.

53/53 focales Windows y 53/53 Linux vendor; otros 53/53 Linux venv con
system-site-packages, comprobando que el pytz viejo externo no fue borrado
ni importado. **558/558 oficiales**, fresh Core v7 en MariaDB temporal y
cleanup PASS. Compilación, pip check, Bash syntax y diff check PASS.
QA fuera de Git: `.hydrobox-review-20261012/tz01/`, fuente 81ce1ba + mounts
explícitos/wheel sin red ni .env. Linux local es amd64/Python 3.10, no JetPack
ni ARM físico. CI preparada para ambos paquetes: comprueba path real de pytz
bajo vendor y corre estos tests con el intérprete del runtime correspondiente.
El run anterior 38225873712 verde NO cubre este cambio nuevo.

Seguimiento: 8a6e596/34e3bf9 publicados con autorización, 38284259117 SUCCESS
ambos jobs primer intento: 416/356 UI/API (1 skip OpenAPI por runner), 21
horarios/6 calendario/import vendor, ambos 27 media/controller y renders/
runtime/upgrade/remove/artifacts. No cubre el slice posterior TZ-02.

## Límites / siguiente auditoría

La dependencia no actualiza el reloj, zona ni tzdata del OS. Telemetría/
Historial usan actualmente hora del OS (`astimezone()` sin destino), mientras
Automation usa `HYDROBOX_TIMEZONE`. No se unifican silenciosamente en este slice.
Los tests de periodos inyectan México IANA; no certifican cualquier host.

Sonda adicional confirmó otra causa, TZ-02: aritmética rolling conserva el
offset del datetime pytz inicial al cruzar DST. `now=2026-11-12 12:00` New York,
`local_period_start_utc(1)` devuelve `2026-10-12 05:00`, pero medianoche civil
de ese día es `04:00 UTC`. El pin nuevo no corrige ese algoritmo. Auditar/fijar
fuente horaria y aritmética de Historial en el siguiente slice, incluyendo
DST histórico/frontera, etiquetas y límites UTC. No llamar a TZ-01 una
certificación horaria integral ni modificar resultados esperados para ocultarlo.
Seguimiento: algoritmo corregido localmente en 1e526d8; endpoints civiles,
clipping mensual y fuente OS rule-bearing. OS-local vs Automation/IANA se
conserva, no se unifica silenciosamente. Ver DESKTOP_TELEMETRY_PERIOD_TIMEZONE.md
para 27 regresiones, errores de endpoints gap/fold y límites operativos.

Antes de operación real: revisar recurrencias/cursors preexistentes calculados
con datos viejos, comparar intención civil y UTC, y acordar su actualización
explícita/no destructiva con el operador. No ajustar once/históricos por
suposición. El engine aún puede leer el primer next_run_at antiguo antes de
calcular la siguiente recurrencia; actualizar pytz no lo invalida por sí solo.
No se ha inspeccionado ni tocado una DB persistente. CTRL-01/OPS-01/#27 abiertos.
