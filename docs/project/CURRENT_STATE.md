# HydroBox — Estado actual

Actualizado: **2026-10-10**. Leer junto con `AGENTS.md`; Git y código real
tienen prioridad. **Detenido para revisión general del usuario.**

## Repositorios y Git

| Repo / rama | Publicado | Último bloque local |
|---|---|---|
| Desktop `feature/db-v2` | `1fd6f79` | `0f9c026`: segunda revisión visual, diálogos y capacidad de respuesta |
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
- Subfase: **correcciones del reporte real IMPLEMENTADAS y PROBADAS; aceptación
  visual general PENDIENTE**. El usuario pidió detenerse al terminar.
- Fuentes recibidas: `Correcciones e Imágenes de la interfaz.docx` completo y
  43 capturas de `Evidencia Windows y Linux.zip`. El usuario reporta similitud
  Linux/Windows; las imágenes entregadas son Windows.
- Perfiles de esta revisión: 1080p 100/125 % y 2K 125/150 %.

## Último bloque confirmado

Mapa inicial: `DESKTOP_VISUAL_REVIEW_20261010.md`. Segunda revisión (13 imágenes,
ambos roles, cámara fullscreen y optimización): `DESKTOP_VISUAL_FOLLOWUP.md`.

- Inicio reestructurado de nuevo: seis tarjetas arriba, cámara más grande a la
  izquierda y dos gráficas apiladas a la derecha. Clic amplía la sesión remota
  actual; Volver/Esc/X regresan. Sin streaming real ni captura Desktop.
- Cada vista posee su scroll; Automation ya no tiene wrapper exterior/doble
  scroll. Sidebar compacto, con ancho según fuente y texto.
- Avisos abre panel de notificaciones con tarjetas, instrucciones claras,
  filtros y una acción «Ya la revisé». ACK humano sigue distinto de resolución.
- Configuración ofrece tamaño de texto/contraste y lectura de la cuenta propia;
  preferencias locales QSettings. El usuario actual queda fuera de Gestión.
  Edición de perfil y paletas arbitrarias no están implementadas.
- Modales/alertas con borde blanco; login conserva su ventana al cerrar errores;
  acceso Admin con separación; buscador centrado; PDF con estado/tooltip;
  calendario/flechas tematizados; iconos a densidad física; textos de estado e
  historial Automation en español/hora local.
- Navegación Automation reutiliza lectura reciente 10 s; Actualizar y
  mutaciones recargan inmediatamente. No se cambió scheduling ni SQL.
- Avisos se reutiliza y vuelve a mostrar contenido después de cambios de fuente.
  Modales centrados en la pantalla del propietario, bordes scoped, tarjetas
  recuperadas, logo 112 px, grupo sidebar/logo centrado y hover explícito.
- BackgroundCall mueve lecturas de listas, cuenta, características/contexto de
  dosis y actualización periódica sensores/actuadores fuera de UI; un job por
  frontera, resultados queued y entrega descartada al destruir la vista.
  Guardar preferencias pinta «Aplicando cambios…» antes de aplicar; el tema no
  reinicializa Fusion/paleta/locale ni repule estados sin cambios.

## Verificación

- **185/185 Python** contra MariaDB temporal en la última ejecución.
- **42/42 SQL**, fresh Core v7 y upgrades v2→v3→v4→v5→v6→v7; cleanup OK.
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

1. **Esperar la revisión general del usuario** sobre `0f9c026`, especialmente
   ambos roles, Avisos después de cambiar fuente, Inicio/cámara fullscreen,
   modales/bordes/hover y respuesta al clic en Jetson. No iniciar Web ni otra fase.
2. Si reporta defectos, reproducirlos, corregirlos y repetir pruebas pertinentes;
   volver a detenerse para revisión.
3. Después de aceptación, publicar únicamente con autorización y comprobar CI.
   Cerrar HD-021 solo con su evidencia/criterios completos; después retomar el
   orden de `ROADMAP.md`.
