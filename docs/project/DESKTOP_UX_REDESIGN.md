# HydroBox Desktop — Rediseño UX adelantado

Actualizado: **2026-09-07**

Estado: **IMPLEMENTADO / BASE VISUAL REFINADA** en `f27581a` + `c23950c` +
`99616b1` + `a46d281`.

## Motivo

La validación manual del usuario detectó cuatro problemas que impedían usar el
Desktop como referencia de producto antes de continuar Web:

- Automation no seguía los colores, tarjetas ni espacios del resto de la app;
- sus modales exponían timezone IANA, gracia de misfire, estado y campos de
  otras acciones al mismo tiempo;
- History mostraba una alerta modal al iniciar cuando una instalación aún no
  tenía mediciones;
- las dos zonas de gráficas de Inicio se reducían a texto suelto cuando no había
  datos, sin conservar la forma visual del dashboard.

## Principios aplicados

- Una instalación nueva sin datos está sana: usa estados vacíos, no warnings.
- La interfaz pregunta intención de producto; el motor conserva parámetros
  técnicos seguros.
- Cada acción muestra solo sus campos relevantes.
- Crear una automatización no la activa accidentalmente.
- Errores de carga durante construcción de pantallas permanecen inline y
  reintentables; acciones explícitas pueden usar diálogos tematizados.
- Un tema global cubre widgets Qt y mensajes, mientras las vistas legacy pueden
  migrarse gradualmente sin perder sus overrides actuales.

## Resultado implementado

### Sistema visual

`views/theme.py` define paleta, tipografía, superficies, bordes, estados,
botones, controles, tablas, tooltips y `QMessageBox`. `main.py` lo aplica antes
de construir cualquier vista. `SummaryView` dejó de reemplazar el stylesheet
global con uno exclusivo para tooltips.

`views/ui_components.py` incorpora `EmptyStateCard`, compartido por Automation e
Inicio.

### Automation

- cabecera, métricas y lista de reglas mediante tarjetas;
- labels humanos para acción, calendario, estado y próxima ejecución;
- acciones por tarjeta, sin depender de seleccionar una fila de tabla;
- estado vacío y error de carga no modal;
- historial vacío dentro del diálogo;
- editor dividido en “qué” y “cuándo”;
- campos condicionales para estado, duración, nutriente/cantidad y calendario;
- timezone, misfire/retry y estado inicial no son editables;
- una regla nueva queda pausada; edición conserva configuración interna y
  estado previo.

### Inicio e Historial

Las gráficas de promedio y mediciones recientes conservan dos tarjetas visibles
con el mensaje “Sin datos para mostrar” hasta recibir telemetría. History dibuja
el estado vacío en sus gráficas/tabla y no abre un warning durante el arranque.

La segunda revisión oculta por completo canvases, tabla, encabezados,
paginación y exportación PDF cuando el filtro no tiene datos. Con datos, la
tabla es responsiva y selecciona filas; pH y ORP usan ejes separados para evitar
una escala engañosa.

### Modales y vistas administrativas

- las barras de modales ya no ofrecen minimizar/maximizar/ayuda; solo la ventana
  principal conserva esos controles;
- los `QMessageBox` controlados usan flags de modal con cierre únicamente;
- cancelar “Agregar usuario” no recarga ni acumula avisos vacíos;
- buscador y flechas de selects quedan centrados y visibles;
- “Cambiar de cultivo” reutiliza la forma visual de “Agregar usuario”; rangos
  se muestran con máximo dos decimales;
- características de sensores/actuadores y dosis tienen mayor alto y separación;
- Automation vive dentro de una tarjeta exterior y “Actualizar” conserva fondo
  visible como “Ver historial”.

### Revisión visual reproducible

`scripts/render-desktop-ux.py` genera previews deterministas de Automation, su
editor, Inicio, Historial vacío/con datos, Hortalizas y Usuarios sin DB ni
hardware. La revisión con el backend gráfico Windows se completó correctamente.

## Refinamiento 2026-09-07

- Alertas unificadas en un diálogo HydroBox centrado, sin icono nativo ni botón
  de ayuda/minimizado; confirmaciones conservan resultados `Yes`/`No` reales.
- Registro, características de sensor/actuador y dosis evitan comprimir campos;
  los formularios largos usan scroll dentro de alturas aptas para pantallas
  comunes.
- Los entrypoints de características/dosis mantienen una referencia modal y
  muestran un error visible si la construcción falla.
- Automation adopta la superficie `#28243C`, icono y márgenes de las demás
  vistas, elimina el fondo oscuro bajo las tarjetas y da contorno a Cancelar.
- `render-desktop-ux.py dialogs` genera previews deterministas de registro,
  alertas, características y dosis.

## Verificación

- regresiones UX focalizadas: **19/19**;
- suite Desktop: **101/101 Python**; Core v4: **25/25 SQL**, fresh install,
  upgrade v2→v3 y upgrade v3→v4 correctos, cleanup OK;
- previews Automation/lista/editor, Inicio, Historial, Hortalizas y Usuarios
  generadas con exit 0;
- `git diff --check` correcto;
- el refinamiento UX no cambió schema Core, firmware externo, legacy-reference
  ni hardware.

## Refinamiento modal posterior — 2026-09-07

- La barra frameless reserva 40 px y neutraliza el `min-height` global en sus
  botones; la `X` completa queda centrada dentro de un control de 32 px.
- Características de actuadores/sensores y Agregar usuario fijan altura mínima
  por campo y contenido desplazable, por lo que labels e inputs ya no se
  comprimen ni superponen.
- Gestionar dosis recupera sus dimensiones anteriores `480×440` (mínimo
  `460×410`) sin modificar validación, Edge gateway ni lógica de dosificación.
- `render-desktop-ux.py dialogs` fue actualizado con las dimensiones vigentes;
  los previews se generaron con exit 0.
- Verificación posterior: regresión UX focalizada 9/9 y suite Desktop 101/101.

## Alcance que permanece posterior

Este bloque adelanta la coherencia base y los defectos observados; no declara
completas las fases posteriores de:

- health/freshness y lifecycle físico visible (Fase 24);
- cámara endurecida (Fase 28);
- validación Responsive/HiDPI completa en Windows/Linux/Jetson (Fase 30);
- accesibilidad y pulido integral de todas las vistas (Fases 31–34).

Esas fases requieren contratos/hardware/plataformas que todavía no existen. La
base visual creada aquí debe reutilizarse cuando se implementen.
