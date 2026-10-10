# HydroBox — Estado actual

Actualizado: **2026-10-10**. Leer junto con `AGENTS.md`; Git y código real
tienen prioridad. **Última corrección visual aceptada; cierre de HD-021 aún
listo para publicación y CI con el alcance operativo aceptado.**

## Repositorios y Git

| Repo / rama | Publicado | Último bloque local |
|---|---|---|
| Desktop `feature/db-v2` | `1fd6f79` | `f61704e`: paletas y edición segura de cuenta propia |
| Web `feature-valencia` | `be7e19b` | sin cambios en esta etapa |
| Mobile `feature-valencia` | `698dda9` | sin cambios en esta etapa |

El checkpoint `64ee095` + `1fd6f79` ya estaba publicado: se corrigió la
mención documental obsoleta de «publicación pendiente». La iteración del
10 de octubre queda local con su checkpoint documental; **sin push** hasta
revisión. No hay cambios locales previos del usuario al iniciar este bloque.
No modificar `../Firmware/`, `../Legacy-Reference/`, DB persistente ni secretos.

## Fase y subfase exactas

- Última fase publicada completa: **Fase 29 / HD-019 — Smart Rules**.
- Actual: **Fase 30 / HD-021 — Responsive / HiDPI**, Desktop #26 sigue abierto.
- Subfase: **Preferencias completas y verificadas**, más aceptación visual del
  usuario en sus perfiles de uso. DEC-079 excluye 1366×768 y 4K de aceptación
  física; Linux fue aceptado por reporte del usuario. Publicar y comprobar CI
  antes de cerrar #26; no fabricar evidencia física/JetPack/HIL.
- Fuentes recibidas: `Correcciones e Imágenes de la interfaz.docx` completo y
  43 capturas de `Evidencia Windows y Linux.zip`. El usuario reporta similitud
  Linux/Windows; las imágenes entregadas son Windows.
- Perfiles de esta revisión: 1080p 100/125 % y 2K 125/150 %.

## Último bloque confirmado

Mapa inicial: `DESKTOP_VISUAL_REVIEW_20261010.md`. Segunda revisión (13 imágenes,
ambos roles, cámara fullscreen y optimización): `DESKTOP_VISUAL_FOLLOWUP.md`.
Tercera revisión (nueve imágenes): `DESKTOP_VISUAL_ROUND3.md`, que reemplaza la
distribución de Inicio y ubicación de utilidades de las anteriores.
El ajuste posterior `22bc594` amplía cámara y tarjetas según la última captura;
ver el apartado «Ajuste final de tamaños» de `DESKTOP_VISUAL_ROUND3.md`.

- Inicio: seis tarjetas arriba, dos gráficas apiladas a la izquierda, cámara a
  la derecha y seis gauges en tarjetas individuales debajo. Clic amplía el estado remoto
  actual; Volver/Esc/X regresan. Sin streaming real ni captura Desktop.
  Cámara sin límite cuadrado fijo: ocupa todo el ancho de la columna derecha;
  columnas 1:1, gauges con altura mínima 132 px y sensores 160 px lógicos.
- Cada vista posee su scroll; Automation ya no tiene wrapper exterior/doble
  scroll. Sidebar compacto, con ancho según fuente y texto.
- Avisos abre panel de notificaciones con tarjetas, instrucciones claras,
  filtros y una acción «Ya la revisé». ACK humano sigue distinto de resolución.
- Preferencias ofrece paletas HydroBox/Océano/Grafito y tamaño/contraste locales
  QSettings. Mi cuenta edita nombre/correo/teléfono de la sesión Core, conserva
  apellidos/rol/estado/contraseña, valida datos y guarda fuera del hilo Qt con
  rollback por duplicado. El usuario actual queda fuera de Gestión. No hay
  editor de credenciales, identidad API ni paletas arbitrarias.
- Modales/alertas con borde blanco; login conserva su ventana al cerrar errores;
  acceso Admin con separación; buscador centrado; PDF con estado/tooltip;
  calendario/flechas tematizados; iconos a densidad física; textos de estado e
  historial Automation en español/hora local.
- Navegación Automation reutiliza lectura reciente 10 s; Actualizar y
  mutaciones recargan inmediatamente. No se cambió scheduling ni SQL.
- Avisos se reutiliza y vuelve a mostrar contenido después de cambios de fuente.
  Modales centrados en la pantalla del propietario, bordes scoped, tarjetas
  recuperadas, logo 112 px, grupo sidebar/logo centrado y hover explícito.
- Avisos/Preferencias fuera de la navegación, anclados en la esquina inferior
  izquierda. Gradientes de tarjetas limitados al QFrame propietario: textos e
  iconos no heredan el fondo celeste. Scroll y detalles de hortalizas
  transparentes, sin tarjeta/rectángulo adicional detrás.
- BackgroundCall mueve lecturas de listas, cuenta, características/contexto de
  dosis y actualización periódica sensores/actuadores fuera de UI; un job por
  frontera, resultados queued y entrega descartada al destruir la vista.
  Guardar preferencias pinta «Aplicando cambios…» antes de aplicar; el tema no
  reinicializa Fusion/paleta/locale ni repule estados sin cambios.

## Verificación

- **199/199 Python** contra MariaDB temporal en la última ejecución, fresh
  Core v7 y cleanup OK.
- **42/42 SQL** y upgrades v2→v3→v4→v5→v6→v7 en la validación anterior;
  no se modificó SQL en esta revisión.
- Primera revisión: **43 pruebas focales Windows** y **22 Linux**; ajuste sidebar:
  **10/10 Windows y Linux**. Compilación, pip check y diff check correctos.
- Renders de páginas reales con repositorios simulados, registros y modales en
  los cuatro perfiles; Windows Qt windows y Linux offscreen revisados.
  El manifiesto registra viewport/DPR efectivo y clasificación; no equivale a
  aceptación sobre monitor/compositor/JetPack físico.
- CI Linux ampliada para tests/renders; **no ejecutada remotamente** en esta
  iteración porque no hubo push.
- Segunda revisión: **21/21 focales Linux**, regressions de ambos roles y
  fuentes 90/100/110/120 %. Benchmark UI simulado Qt Windows: mediana 14.81 ms
  Admin / 19.23 ms Trabajador; máximo 33.53 / 27.67 ms. No mide DB/red/Jetson
  reales ni significa que todos los flujos sean asíncronos.
- Tercera revisión: **23/23 focales Windows/offscreen y Linux/offscreen**.
  Windows Qt windows: ambos roles en los cuatro viewports con DPR efectivo
  1.25 del host; Linux contenedor: ambos roles, viewport 1536×864 y escala 1.25.
  Fixtures con seis hortalizas/rangos, detalles abiertos y órdenes sent sin ACK.
  Ver manifiestos locales y límites en `DESKTOP_VISUAL_ROUND3.md`.
- Ajuste de tamaños: **23/23 focales Windows/offscreen** y ocho capturas Qt
  Windows de Inicio (cuatro viewports, ambos roles). Sin scroll extra en los
  perfiles normales. No se repitió la suite DB ni Linux en este cambio de layout;
  sus resultados anteriores permanecen históricos, no evidencia nueva.
- Preferencias: **31/31 focales Windows y Linux/offscreen**, ambos roles,
  tres paletas y fuente 120 %. Capturas de ambos tabs/Home revisadas; ver
  `DESKTOP_PREFERENCES.md`. Confirmación de sesión, errores/rollback y reintento.
- DB DEV local fue actualizada v4→v7 el 2026-09-27; no se volvió a modificar
  durante esta tarea. No usar `hydrophonic_sys` para pruebas.

## Contexto de ecosistema que sigue vigente

Core v7; Edge moderno y firmware host simulado; serial/GPIO/PoolKit/cámara física
retirados del Desktop. `desired != reported`, `sent != ACK`; ninguna
dosificación se registra aplicada por un clic. Web/Mobile usan los contratos
versionados ya publicados. `DEC-074` mantiene WebRTC WHIP/WHEP con sesiones
efímeras y relay universitario. Desktop aún no reproduce WHEP.
Captura/encoder, relay/TURN, servidor, PKI, wiring/calibración/HIL y deployment
reales permanecen bajo sus gates. ML sigue después de operación/dataset fiable.

## Siguiente acción EXACTA

1. Publicar los commits validados en `origin/feature/db-v2`: el usuario autorizó
   commit/push/cierre tras completar Preferencias y explícitamente ajustó el
   alcance de resolución en DEC-079. No pedir de nuevo esa misma autorización.
2. Comprobar CI del último SHA, especialmente suite Desktop y Linux packages;
   corregir fallos propios antes del cierre. #26 aún OPEN en este checkpoint.
3. Registrar en #26 las excepciones 1366/4K, aceptación Windows/Linux reportada,
   hashes y evidencia automatizada. Cerrar solo como entrega visual operativa;
   no afirmar nueva prueba física Jetson, HIL ni streaming.
4. Después actualizar continuidad/roadmap al cierre y dejar como siguiente
   unidad Fase 31 — Pulido técnico. Web/Mobile no cambiaron en esta etapa.
