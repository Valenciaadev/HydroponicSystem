# Corrección del ingreso local y sus ventanas

2026-11-09. Parte de #27; actualización del cliente Desktop. No cambia Edge,
la contraseña local, permisos de sesión, API, SQLite, firmware ni hardware.

## Problema observado y reproducción

El propietario reportó que Enter o el botón de acceso devolvían la recuperación
al login principal con «Inicio de sesión cancelado». También había una ventana
detrás del formulario, ventanas difíciles de mover y demasiado texto inicial.

La reproducción con QApplication, tema real, dueño API y cliente local sintético
demostró el fallo de Enter: el botón de cerrar de TitleBar era default/autoDefault,
mientras «Acceder localmente» no era default. QTest.keyClick enviaba Close/Hide,
retiraba el diálogo y el dueño volvía a API. El mensaje cancelado pertenecía a la
cancelación de la forma API anterior, no demostraba una contraseña local errónea.
En ese contraste el clic de ratón no reprodujo el cierre; se verifica igualmente
por eventos reales tras el arreglo. No se atribuye a un reinicio de Edge.

## Cambios

- Las acciones de ventana de TitleBar no son autoDefault. El único default del
  formulario local es Acceder; se usa la entrega normal de Return de QDialog,
  sin un segundo click desde returnPressed. Enter en lecturas no cierra sesión.
- El dueño de ciclo de vida queda oculto antes de construir el formulario API o
  local, evitando una ventana de acceso auxiliar detrás. Conserva su presentación
  cuando no hay configuración, falla preparación o hay que mostrar cierre.
- Volver crea una forma API nueva con su indicación normal. Fallos y contraseñas
  inválidas permanecen en el formulario local, sin fallback automático a API.
- Login local compacto y centrado; se retiran notas técnicas y etiquetas
  redundantes. Los errores siguen visibles. Botón «Recuperación local» en ambos
  puntos de entrada; lecturas actualizadas usan texto comprensible sin ACK.
- La etiqueta de TitleBar deja pasar eventos al área de arrastre. Se intenta
  startSystemMove del sistema gráfico y se conserva movimiento manual como
  alternativa; el estado de arrastre se limpia al soltar. Cerrar sigue explícito.

## Verificación y límites

Cinco regresiones nuevas recorren las ventanas con QTest (Return/clic), snapshot
local, errores de servicio, texto/tamaño, una sola forma visible, Volver y ambas
rutas de arrastre. Usan únicamente contraseña y servicios sintéticos. La lista
oficial de módulos no-DB del workflow de paquete se usa para regresión amplia;
no ejecutar discovery indiscriminado de módulos de integración MariaDB.

Se renderizan las formas en Ubuntu/Qt con fuentes reales, HydroBox100 y
Grafito125, antes de entregar. Resultados finales/CI/SHA propios están en
CURRENT_STATE. La aplicación instalada en la Jetson sigue siendo d8afdc3 hasta
actualizar el .deb ARM64 del commit corregido. Conservar ese paquete de rollback,
la configuración API/local y el SDK; no reconstruir la credencial de recuperación.

La aceptación del dispositivo requiere probar después Enter/clic y movimiento
en el escritorio real. Estas pruebas no habilitan Arduino, cámara física ni
permiten declarar operación offline del cultivo completa.

Resultados locales: Windows2318 pruebas no-DB PASS (una omitida); focal final24
PASS. Linux96 focales PASS; broad2318 con dos fallos y seis errores por carpetas
requirements/scripts ausentes del snapshot de laboratorio. Copia aislada corregida
sin tocar producto;206 finales incluyendo todos los módulos afectados PASS.
Seis renders finales revisados en dos perfiles. La suite Linux completa de ese
contraste no se declara verde; CI propia debe resolver el paquete distribuible.

Actualización real Jetson:2dcf4c3 instalado desde artifact ARM64 propio del run
42760885560 (ambos jobs SUCCESS). Seis fuentes instaladas coinciden con Git;
apt solo reinstaló Desktop. Config API/local, launcher, SDK y proceso Edge sin
cambios. SDK sintético instalado1280×720 PASS. Aceptación GUI solicitada al dueño;
Enter/clic/arrastre en GNOME aún pendientes de su respuesta. Ecosystem42760885318
seguía en progreso en este corte; consultar CURRENT_STATE para resultado posterior.

Cierre de CI: Ecosystem42760885318 COMPLETED SUCCESS para2dcf4c3, nueve pasos
passed. Evidencia estructurada guardada en .artifacts/recovery-login-ci-2dcf4c3.
Ambas CI verdes e instalación Desktop verificada; solo falta aceptación gráfica
del dueño. SSH cerrada y Edge active/running NRestarts0 al terminar.
