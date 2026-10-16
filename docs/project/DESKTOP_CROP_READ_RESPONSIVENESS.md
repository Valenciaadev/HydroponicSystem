# PERF-01 — Lecturas de Gestión de hortalizas

2026-10-11. HD-022 / Desktop #27 abierto. a2dd80c publicado con 03d6d1b;
CI 38179656840 SUCCESS amd64/ARM64, primer intento.

## Alcance

Home administrativo crea CropManagementView con defer_load=True. Catálogo y
rangos por cultivo se consultan en BackgroundCall y se entregan juntos al hilo
Qt. Las tarjetas no consultan la DB al presentar ese snapshot. El selector
consulta solo el catálogo en su propio worker y abre con estado Cargando.
No se comparte un cursor/conexión UI ni se accede a widgets desde el worker.
Las funciones de lectura y la identidad se capturan antes de encolar.

Actualizar permite retry explícito. Error de catálogo no equivale a catálogo
vacío; fallo de rangos mantiene el catálogo pero muestra indisponibilidad, no
límites cero ficticios. Logs acotados contienen operación/tipo/outcome, sin SQL,
diagnóstico privado ni payloads. Se conservan tarjetas, centrado, paletas,
badge de cultivo actual y permisos: esta página sigue siendo administrativa.

## Ownership y selección

- Una lectura de catálogo en vuelo por vista. Refresh descarta entrega antigua
  y acumula una sola relectura. No cancela SQL ni libera el slot antes del fin.
- Hide limpia catálogo/rangos, descarta entrega y cierra el selector. Show
  consulta otra vez; éxito o fallo de una identidad distinta no se presenta.
- Cada selector conserva su diálogo/layout exactos. Cerrar descarta entrega;
  reabrir no permite que el resultado antiguo modifique el diálogo nuevo.
- Selección conserva una sola escritura síncrona encolada con QTimer, sin
  marca optimista ni retry automático. Se captura su identidad antes de encolar;
  si cambia antes de ejecutar, no se escribe para la nueva sesión.
- Tras escribir, la relectura es async. Guardando permanece hasta terminar;
  una lectura antigua descartada no libera la guardia del guardado encolado.
- Solo escritura confirmada emite crop_changed, después de la relectura y si
  la vista conserva la identidad. Confirmada + refresh fallido indica que se
  guardó pero no se pudo actualizar. Resultado ambiguo no declara éxito,
  rollback ni reintento. Cambiar de sesión no revierte una escritura ejecutada.
- Constructor/load_crops/load_crop_buttons síncronos siguen disponibles para
  compatibilidad. Home real opta por la ruta async; compat no es async.

No cambian SQL, transacciones, contrato bool de update_crop_selection ni
servicios de dominio. BackgroundCall existente mantiene delivery queued.

## Evidencia

16 regresiones nuevas: demora de catálogo y de rangos con timer Qt activo,
constructor <500 ms en fixture, worker distinto/UI delivery, coalescing,
identidad éxito/fallo, hide/show, selector cerrado/reabierto/fallo, rangos
fallidos sin cero, partial render, confirmación/relectura fallida y guardia de
selección ante una lectura antigua y cambios de sesión. Event tiene timeout
de seguridad; no son mediciones de DB/red/Jetson ni SLA de todos los clicks.

95/95 pruebas focales Windows y 95/95 Linux aislado sin red/.env, render
responsive Linux PASS. Suite oficial: 405/405 Python contra MariaDB temporal,
fresh Core v7 y cleanup confirmado. Incluye las dos regresiones de renderer
CI-02, un cambio independiente. Compilación/pip check/diff check PASS.
Fixture visual espera ambos lectores solo para comprobar geometría/datos en
QA; no añade una espera bloqueante a Home de producción.

## Pendiente

Push autorizado de a2dd80c/219a8a9/03d6d1b cumplido. CI 38179656840 SUCCESS:
253/193 UI/API (1 skip por runner), 16 Cultivos + 2 lifecycle, ambos 27 media/
controller, runtime/artifacts; amd64 también renders/upgrade/remove.
PERF-01 global sigue abierto: escrituras, otros catálogos/lecturas iniciales,
Summary tiene nuevo slice local separado; Historial/PDF y renders grandes. No se trasladó
Matplotlib/figuras, transporte físico ni cámara. No DB persistente, Jetson,
hardware, OS, secretos ni deployment modificados; #27 permanece abierto.

Seguimiento 2026-10-15: DESKTOP_CROP_SELECTION_LIFECYCLE.md corrige la
selección encolada tras hide/show del mismo usuario, con epoch/request/timer
hijo y confirmación ligada a la vida de página. 4cee604 publicado con78fcf9b,
12 nuevas, 753 oficiales/cleanup y74 focales Windows/Linux por perfil.
CI38828001544 SUCCESS ambos intento1, 614/569 UI/API y12 nuevas ambos.
Sucesor WRITE async local: DESKTOP_CROP_WRITE_RESPONSIVENESS.md. No rehacer
READ ni tratar hide como rollback/abort de una escritura aceptada. El slot
worker permanece ocupado hasta terminar, independiente de vida de página.
