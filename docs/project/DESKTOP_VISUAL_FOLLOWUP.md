# Segunda revisión visual de Desktop

Actualizado: 2026-10-10. **IMPLEMENTADO LOCALMENTE / ACEPTACIÓN PENDIENTE**.
Esta iteración prioriza las 13 imágenes nuevas del usuario, Inicio y capacidad
de respuesta, para Administrador y Trabajador. Mantener HD-021 abierto y
detenerse para revisión general; no avanzar a otro módulo ni hacer push.

La tercera revisión `e92020e`, trazada en `DESKTOP_VISUAL_ROUND3.md`, reemplaza
la distribución de Inicio y mueve Avisos/Preferencias fuera de navegación.
Los apartados siguientes describen el corte anterior, no esa ubicación actual.

## Hallazgos de las imágenes y solución

| Imagen / problema | Corrección |
|---|---|
| Avisos vacío después de cambiar fuente | Se reutiliza un único diálogo; el contenido permanece vinculado y se muestra en cada apertura. Antes se ocultaba al cerrar y nunca se volvía a mostrar. |
| Configuración sin feedback | Guardar cambia a «Aplicando cambios…», se deshabilita y Qt pinta el estado antes de aplicar. Timer propiedad del diálogo evita callbacks al destruirlo. |
| Avisos y Configuración mal colocados/sin hover | Dos entradas con texto, Avisos y Preferencias; ambas comparten feedback de hover/presionado. |
| Gestionar dosis sin borde | Se aplica borde blanco por selector del diálogo, incluso cuando su constructor sustituye el estilo después de Polish. |
| Sidebar descentrado / logo pequeño | Grupo logo/sidebar centrado verticalmente con espacios simétricos; logo 112 px lógicos y densidad del monitor. |
| Fondo del texto de confirmación Trabajador | Los estilos simples quedan limitados a su propietario, sin pintar fondos en todos los hijos. |
| Fondo del texto de clave Admin | Misma corrección de alcance; la etiqueta permanece sobre la superficie de la ventana. |
| Buscador/filtro sin tarjeta | Fondo diferenciado y borde del contenedor restaurados. |
| Rangos de hortalizas sin tarjetas | Se conservan superficies distintas para página/tarjeta y borde explícito; títulos admiten dos líneas. |
| Selección de usuario sin borde | Regla de borde scoped aplicada al AuthenticationWindow real que contiene selección. |
| Login sin borde | La misma ventana mantiene el borde al alternar ambos formularios. |
| Botones sin feedback, incluido PDF | Hover/presionado explícitos por botón. Deshabilitado conserva bloqueo, cursor y tooltip; no permite exportar datos inexistentes. |
| Info de tarjetas desalineado | Padding/min-height del botón acotados; título e icono comparten alineación vertical. Títulos largos envuelven sin recorte Linux. |

El tema anterior fusionaba fondo, superficie y tarjeta en un solo color. El
mapping ahora conserva sus funciones. El estilo y locale se inicializan una
sola vez, y al cambiar preferencias se revisan los estilos locales necesarios.

## Inicio y cámara

Se reemplazó la distribución de tres columnas de la primera revisión: en ancho
normal, seis mediciones arriba, cámara más grande a la izquierda y ambas
gráficas apiladas a la derecha. Se mantienen estados vacíos e indicadores; se
retiraron los rectángulos pintados detrás de cada gauge.

El recuadro es accesible mediante clic/teclado y abre pantalla completa. Volver,
Esc y X regresan al Inicio sin cerrar el panel principal. Es presentación de la
sesión remota actual; **NO IMPLEMENTA streaming WHEP**, captura física ni una
sesión simulada de video. El estado sin cámara también puede ampliarse.

Todos los QDialog de HydroBox se centran al abrirse en la pantalla de su
propietario. Cámara fullscreen conserva su modo, sin centrado de ventana normal.

## Optimización aplicada y límites

- Lecturas de Avisos, refresco de Automation/Smart Rules, cuenta, características
  y contexto de dosis se ejecutan mediante BackgroundCall. Las actualizaciones
  periódicas de Actuadores/Sensores también salen del hilo de UI.
- Un trabajo por frontera a la vez; resultado por señal Qt queued al hilo de
  UI; errores liberan el slot. Destruir la vista desconecta la entrega.
- Se eliminó la lectura duplicada del nutriente al abrir Gestionar dosis. La
  validación de dominio al solicitar dosis permanece en DosingService.
- Diálogos temporales de preferencias, registro e historial/editor se liberan;
  ya no acumulan widgets ocultos que encarecen reaplicar el tema.
- Estado operacional sin cambios no vuelve a pulir las etiquetas en cada tick.

Benchmark `scripts/benchmark-desktop-navigation.py`, viewport lógico 1536×864,
Qt Windows y repositorios simulados: mediana **14.81 ms Admin / 19.23 ms
Trabajador**; máximo **33.53 ms / 27.67 ms** respectivamente. Es coste de
navegación y procesamiento visual local: no acredita red, DB real ni Jetson.
El test con una lectura detenida verifica que se puede procesar otro clic.
Mutaciones de dominio y otros flujos históricos siguen usando sus servicios;
no se afirma que absolutamente todas las operaciones sean asíncronas.

## Verificación

- 185/185 pruebas Python con MariaDB temporal Core v7; compilación y pip check.
- 21/21 Linux focales en contenedor desechable; capturas Linux offscreen y
  Windows Qt windows para ambos roles, incluidos Avisos y cámara fullscreen.
- Regression: Avisos abierto repetidamente con fuentes 90/100/110/120 % en
  ambos roles, indicador al guardar, centrar modal, error/cierre de worker,
  interacción durante lectura lenta y retorno de cámara.
- DB persistente, SQL, Edge, Firmware, Legacy-Reference, Web y Mobile intactos.
- CI incorpora el nuevo módulo; no ejecutada remotamente sin push.

## Continuidad

Esperar revisión del usuario. El primer reporte sigue trazado en
`DESKTOP_VISUAL_REVIEW_20261010.md`; esta página corrige sus regresiones y
reemplaza su distribución de Inicio. Edición de perfil/paletas arbitrarias del
apartado propuesto de Configuración siguen **PENDIENTES**; no confundirlas con
esta entrega de correcciones. Retomarlas después de aceptar esta base visual.
