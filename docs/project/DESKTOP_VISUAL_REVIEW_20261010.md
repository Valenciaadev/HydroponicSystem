# Revisión Desktop recibida el 10 de octubre de 2026

Estado: **IMPLEMENTADO LOCALMENTE / REVISIÓN DEL USUARIO PENDIENTE**.
Corresponde a HD-021 / Desktop #26. No avanzar de fase ni cerrar el issue hasta
la revisión general solicitada. No publicar esta iteración antes de esa revisión.

Segunda revisión: `0f9c026` corrige las 13 imágenes adicionales y sustituye la
distribución de Inicio descrita aquí. Estado y evidencia actuales en
`DESKTOP_VISUAL_FOLLOWUP.md` (185/185 Python). Este documento conserva la
trazabilidad de la primera entrega; no implica aceptación del usuario.

## Evidencia y alcance

Se leyó completo `Correcciones e Imágenes de la interfaz.docx` y se inspeccionaron
las 43 capturas de `Evidencia Windows y Linux.zip`. El usuario reporta diferencias
casi inexistentes entre Windows y Linux; las capturas entregadas son de Windows.
Esto no convierte su comentario en una matriz nueva de capturas Linux.

| Perfil entregado | Viewport lógico de referencia |
|---|---|
| 1920×1080, 100 % | 1920×1080 |
| 1920×1080, 125 % | 1536×864 |
| 2560×1440, 125 % | 2048×1152 |
| 2560×1440, 150 % | 1707×960 |

Los originales se conservan intactos en Downloads. La extracción, contactos y
renders con datos sintéticos están fuera del repo, en
`../.hydrobox-review-20261010/`; no se versionan fotos personales ni usuarios reales.

## Correcciones realizadas

| Hallazgo del reporte | Cambio que debe revisar el usuario |
|---|---|
| Ventanas indistinguibles | Borde blanco fino, superficie común y esquinas cuadradas en diálogos/alertas, incluidas ventanas construidas dinámicamente. |
| Login se minimiza al cerrar el error | La alerta depende de la ventana principal del formulario; al cerrarla se restaura foco/activación. Regresión cubierta para ambos login. |
| Input y aceptar del acceso administrativo pegados | Separación de 16 px y altura calculada a partir del contenido. |
| Cámara rectangular | Preview cuadrado; permanece remoto y sin reproducción WHEP Desktop. |
| Alertas técnicas en tabla y navegación | Botón Avisos con campana abre panel de notificaciones, tarjetas con problema/recomendación y filtros de actuales, pendientes, resueltos y todos. |
| Acciones de alertas ambiguas | Una sola acción, «Ya la revisé», registra ACK humano; no resuelve el incidente. El problema se cierra solo con recuperación confirmada. |
| Términos ingleses/operacionales | Calendario en español y traducción de estados/acciones; fechas de Automation en hora local. Keys/UUID del dominio no se traducen ni cambian. |
| Info Historial demasiado grande | Icono de 18 px en botón de 30 px. |
| Exportación PDF sin feedback | Botón Exportar PDF con icono vectorial, borde, hover, estado deshabilitado/cursor y tooltip explicativo cuando no hay mediciones. |
| Logo borroso/descentrado | Escala según densidad física del monitor y centrado en sidebar; headers también rasterizan a densidad física. |
| Input de búsqueda recortado | Se retira padding/min-height incompatible con el alto interior fijo; permanece centrado. |
| Historial Automation técnico | Cuatro columnas: Programada, Regla, Acción y Resultado; sin UUID/command key en la tabla. Enviado sigue distinto de ejecución confirmada. |
| Scroll en todas las vistas y doble scroll | Cada página maneja su desplazamiento; solo Inicio/Historial usan wrapper exterior. Automation y sus listas no están dentro de otro scroll. Rail transparente, solo thumb y hover; barras solo si hacen falta. |
| Calendario y flechas de horas/números | Calendario comparte paleta y locale; flechas SVG blancas para spinboxes/editores de hora. |
| Colores distintos en Automation/Smart Rules | Paleta común y normalización de superficies legacy a tokens centrales; se conservan colores semánticos de seguridad/estado. |
| Configuración/accesibilidad/cuenta | Botón junto a Avisos: texto 90–120 %, contraste alto y datos de la sesión/cuenta en lectura. Preferencias locales mediante QSettings; usuario propio fuera de Gestión. No hay editor de roles ni credenciales en Configuración. |
| Apertura de Automation más lenta | Navegación reutiliza la consulta reciente durante 10 s; Actualizar y todas las mutaciones recargan inmediatamente. No se atribuye una mejora en milisegundos sin medición del equipo real. |
| Inicio desaprovecha ancho y se amontona | Se reorganizó: seis tarjetas en los perfiles entregados; dos paneles de gráfica con sus indicadores horizontales y preview cuadrado. Reflujo se recalcula al redimensionar. Ausencia de datos muestra «—», no ceros inventados. |
| Actuadores enormes y lenguaje técnico | Tarjetas compactas, estado confirmado separado de última orden y texto comprensible. Detalle solicitado queda en tooltip/características. |
| Sensores muestran Freshness | «Lectura», «Actualizada», «Dato antiguo» y «Sin lectura», sin confundir ausencia con cero. |
| Sidebar desplazable y textos cortados | Espaciado compacto y ancho calculado con sizeHint de los botones según la fuente/plataforma; scroll solo para alturas realmente insuficientes. |

La cuenta propia se puede consultar en Configuración. La edición de perfil y
selección de paletas arbitrarias son **PENDIENTES**, no se presentan como
implementadas: este corte ofrece lectura de cuenta, tamaño de texto y contraste.
Dosificación manual y contratos de dominio/hardware mantienen sus responsabilidades.

## Verificación y límites

- Suite integral: 178 pruebas Python contra MariaDB temporal, pip check y
  compilación. Core: 42 casos SQL, fresh v7 y upgrades v2→v3→v4→v5→v6→v7.
- Suite focal final Windows: 43 pruebas de UX/estados/bootstrap; cobertura nueva
  incluye ambos login, separación del acceso, sidebar/listas con registros,
  no scroll anidado, identidad propia, preferencias e idempotencia de tema.
- Linux desechable: 22 pruebas focales; último ajuste de sidebar verificado
  también con sus 10 pruebas específicas. Contenedores propios se retiran al salir.
- Renderer `scripts/render-visual-review.py`: páginas reales con seis sensores,
  seis actuadores, 28 automatizaciones, usuarios sintéticos, modales, calendario,
  historial Automation y vacíos de Historial. Se revisaron capturas Windows con
  Qt windows y Linux offscreen en los cuatro perfiles.
- El manifiesto registra tamaño lógico y DPR efectivo. El backend offscreen
  puede sumar su DPI virtual al factor pedido; no se afirma equivalencia con
  monitor/compositor/JetPack real. Se corrigió el renderer para inyectar el
  viewport del perfil también en los modales (la pantalla virtual predeterminada
  no representa la resolución indicada).
- CI quedó ampliada para ejecutar regresiones y publicar esta evidencia. Aún
  no hay ejecución remota de esta iteración porque no se ha hecho push.
- No se modificó SQL, DB persistente, Edge, Firmware, Legacy-Reference, Web o
  Mobile. La cámara sigue sin stream real dentro de Desktop.

## Revisión general pendiente

Repetir los cuatro perfiles del reporte sobre el nuevo commit, especialmente
1080p/125 % en Jetson: ambos login con credenciales erróneas, acceso Admin,
Inicio, Actuadores/Sensores con estados reales, Historial vacío/con datos/PDF,
buscador, registro/características, Automation (alta/edición/calendario/historial),
Smart Rules avanzadas, Avisos (revisar no resuelve) y Configuración.

Registrar diferencias concretas y confirmar aceptación antes de push/cierre de
HD-021. No avanzar al siguiente módulo durante esta revisión.
