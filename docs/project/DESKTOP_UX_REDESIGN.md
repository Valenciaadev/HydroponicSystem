# HydroBox Desktop — Rediseño UX adelantado

Actualizado: **2026-09-06**

Estado: **IMPLEMENTADO / PRIMERA BASE VISUAL CONSISTENTE** en `f27581a`.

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

### Revisión visual reproducible

`scripts/render-desktop-ux.py` genera previews deterministas de Automation, su
editor y las dos tarjetas vacías sin DB ni hardware. La revisión con el backend
gráfico Windows se completó correctamente.

## Verificación

- tests UX/config/lifecycle focalizados: **18/18**;
- suite Desktop/DB temporal oficial: **92/92 Python**, **22/22 SQL**, fresh
  install y upgrade v2→v3 correctos, cleanup OK;
- previews Automation/lista/editor/Inicio generadas con exit 0;
- `git diff --check` correcto;
- sin cambios a schema Core, firmware externo, legacy-reference ni hardware.

## Alcance que permanece posterior

Este bloque adelanta la coherencia base y los defectos observados; no declara
completas las fases posteriores de:

- health/freshness y lifecycle físico visible (Fase 24);
- cámara endurecida (Fase 28);
- validación Responsive/HiDPI completa en Windows/Linux/Jetson (Fase 30);
- accesibilidad y pulido integral de todas las vistas (Fases 31–34).

Esas fases requieren contratos/hardware/plataformas que todavía no existen. La
base visual creada aquí debe reutilizarse cuando se implementen.
