# Calendarios Edge: primer horario y cursor local

2026-11-03. #27/Fase31. Primera recepción aceptada explícitamente por el usuario:
empezar al recibir, sin recuperar horarios anteriores. Preparación local;
persistencia del cursor/reserva implementada después según
DESKTOP_AUTOMATION_CURSOR_STORAGE.md; admisión/composición pendientes.

## Estado comprobado

- La API crea calendarios pausados y aumenta versión en cada edición/habilitación.
  Sus updates dejan next_run_at central en NULL; no hay worker de calendario en
  Web. No usar ese cursor como fuente del nuevo ejecutor Edge.
- El motor Core anterior de Desktop calcula al habilitar desde now menos un
  microsegundo: admite el instante exacto, omite los anteriores. Su cursor durable
  se conserva entre ticks; si una ocurrencia supera misfire, registra skipped y
  avanza desde now, sin reproducir todo el historial.
- El cálculo existente elige horario estándar en una hora DST ambigua y avanza
  por minutos hasta180 en un hueco. Fechas persistidas UTC; días ISO1..7.
- Edge ya conserva definiciones y reserva ocurrencias por calendario/instante,
  sin versión en identidad. Esa reserva todavía no calcula ni autoriza actuaciones.

## Primera descarga o nueva versión (aceptada)

Inicializar desde el instante de instalación completa del calendario, incluyendo
ese instante exacto y omitiendo los anteriores. Ejemplo: horario de bomba10:00,
primera recepción10:02 → no encender atrasado; daily irá al siguiente día válido,
once queda agotado localmente. La recepción parcial/fallida no inicializa nada.

Para una definición ya instalada, reiniciar o perder Internet no reinicializa
su cursor: un horario pendiente dentro de la tolerancia configurada podrá
evaluarse; fuera de ella queda skipped y el cursor salta al futuro desde now.
La diferencia corresponde a conocer ya el calendario antes de la interrupción.

Alternativa descartada por el usuario: en primera recepción permitir también el último horario
vencido dentro de su tolerancia configurada. Con misfire300, el ejemplo10:00→10:02
sería candidato a encendido; con más de cinco minutos quedaría fuera. Esto cambia
el comportamiento visible. Se conserva únicamente la tolerancia para un cursor
ya instalado; no se usa para retroceder el inicio de una versión recién recibida.

## Invariantes del cursor

Un único cursor UTC por UUID/versión, con evidencia de inicialización/último avance.
Descargar igual revisión o reiniciar no lo renueva. Cambiar versión invalida el
cursor previo para nuevos candidatos; el historial original permanece. Pausa/baja
impide nuevas reservas. Nunca derivar permisos físicos de haber calculado una fecha.

Avanzar cursor y registrar ocurrencia debe formar parte de la misma transacción
del owner que la futura admisión. Un candidato calculado antes de editar/borrar
debe revalidar versión/presencia/cursor bajo el escritor. No reenviar un registro
ya reservado ni inferir ACK. Un cursor agotado once no deshabilita la definición
central ni edita su versión silenciosamente.

Ante retroceso UTC respecto a la evidencia de planificación, detener nuevos
candidatos afectados y mostrar incertidumbre; no retroceder cursor ni duplicar.
No cambiar reloj del OS ni usar timestamps futuros como si fueran actuales.
Tratamiento concreto del reloj debe probarse antes de composición, conservando
los demás actuadores y la prioridad manual local ya aceptada.

## Reutilización técnica y siguiente límite

El algoritmo puro de ScheduleCalculator reside como fuente canónica en
edge/src/hydrobox_edge/domain/schedule_calculator.py, sin cambios respecto al
algoritmo anterior (SHA256 normalizado3d12ff027efef8a88b6f602c644ea0ef256a29f11d87b8a740b353ed627ab2af).
El import Desktop existente conserva su API mediante un wrapper
de código fuente. El constructor Debian instala el mismo archivo en services,
de modo que el cliente empaquetado no importe el runtime Edge. Se prueban ambos
imports y el artefacto; no se copian dos algoritmos mantenidos por separado.

automation_planning.py prepara ese cálculo compartido y decisiones puras de cursor
con la política aceptada, sin activar planner/runner. Después implementar
persistencia de cursor/reserva transaccionales con pruebas de tiempo/reinicio.
Arbitraje horario/umbral, procedencia de órdenes, run_for/dosis, retiro del motor
anterior y composición física quedan fuera de esta elección; deben resolverse
antes de habilitar el ejecutor. No hay despliegue ni migración real por este diseño.

## Límites de la implementación local

initialize_cursor valida la definición y calcula desde recepción inclusiva;
plan_step recibe un cursor ya conocido y devuelve idle/exhausted/due/skipped y
el siguiente estado inmutable. due solo expresa elegibilidad temporal, no permiso
de actuar. UUID de ocurrencia sigue calendario/instante; versión/hash deben
coincidir. El punto del cursor debe corresponder al calendario, su cronología
debe ser válida y now no puede retroceder respecto al último avance. No se
renueva la marca de tiempo en polling idle ni se recorre todo el backlog.

La copia local conserva installed_at cuando llega igual versión en una revisión
distinta por otro calendario; una versión nueva obtiene su nueva recepción.
En producción la hora se toma al completar/validar todas las páginas, no antes
de esperar HTTP/lock. Se guardan seis decimales, evitando redondear una recepción
posterior hacia un once ya vencido. now explícito en tests representa esa hora
de recepción simulada. Lecturas anteriores con milisegundos siguen válidas.

Los pasos puros no están conectados al worker ni guardan por sí mismos el cursor.
La capa transaccional posterior persiste inicialización/avance y reserva del
mismo owner, revalidando versión/presencia/cursor; prueba reinicios/fallo intermedio.
Ese tramo usa SQLite12 aditivo, Core10 y contratos públicos intactos. Luego
admisión/autoridad/arbitraje y composición, sin habilitar hardware por metadata.

## Contrato interno durable (implementado posteriormente)

SQLite12 añade una fila de
automation_cursors_local por rule_uuid, con rule_version, definition_hash,
initialized_at, next_due_at nullable y last_advanced_at. Solo el último cursor;
las ocurrencias anteriores ya conservan su snapshot en el registro existente.
Índice de próximo vencimiento para consultar los activos, sin escanear journal.
Core10 no cambia por persistir un cursor estrictamente local. Detalle/pruebas
en DESKTOP_AUTOMATION_CURSOR_STORAGE.md; no implica ejecución habilitada.

La transacción del owner deberá leer definición activa/hash/primera recepción
y cursor. Si no hay cursor para esa versión, initialize_cursor usa la recepción
durable de esa versión, no la hora de reinicio, polling ni servidor updated_at.
Una copia antigua sin cursor podrá inicializarse desde su installed_at conocido,
sin inventar evidencia anterior; probar ese upgrade con bases temporales.

Dentro de la misma transacción: plan_step, reserva de ocurrencia si corresponde,
y guardado condicionado al cursor/versión leídos. Si cualquiera falla, rollback
de todos. Una edición/baja o avance concurrente invalida el candidato. Duplicado
histórico puede avanzar cursor pero no concede nuevo envío. Idle no escribe ni
renueva fechas. Once agotado conserva next_due_at NULL localmente.

La posterior admisión física deberá extender esa misma transacción bajo el
escritor existente, conservando actor/ocurrencia y autoridad originales. No crear
una cola de reservas que se reproduzca como órdenes. Antes de hacerlo, resolver
contrato del actor calendario y prioridades frente a reglas: el contrato físico
actual aún no admite un actor calendario. Cinco minutos de prioridad humana
local conservan su política ya aceptada. Retirar cualquier ejecutor antiguo del
mismo sitio antes de habilitar el nuevo. Ningún WRITE se activa en esta propuesta.

## Evidencia del cálculo compartido (checkpoint anterior)

635 Edge enumeradas por plataforma: Windows580 PASS/55 omisiones previas77.487s,
Linux626 PASS/9 omisiones previas64.884s. Catorce casos Edge nuevos respecto al
checkpoint anterior:12 de planificación pura y2 de recepción.86 pruebas focales
Desktop/calendario/packaging PASS1.055s; nueve tests de contratos/pins y nueve
verificaciones canónicas PASS. Compilación y diff sin errores.

Debian amd64 construido con --test-package en contenedor sin red, extraído y
comparado byte a byte con el módulo canónico. Import y cálculo civil/DST funcionan
sin paquete Edge en el artefacto. Es prueba de ensamblado, no instalación/runtime
Qt completo ni validación Jetson/ARM64. CI Linux-package vigila también el archivo
canónico para validar ambos targets al publicarlo. Pytz2026.5/locks sin cambios.
Logs workspace .artifacts/recovery-20261103/automation-planning-*.txt.

El checkpoint previo bc98e86 fue publicado con autorización y su Ecosystem
41728428892 terminó SUCCESS. Ese verde no pertenece a los cambios locales nuevos.
