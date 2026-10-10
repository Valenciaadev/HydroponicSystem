# HydroBox — Estado actual

Actualizado: **2026-10-10**. Leer junto con `AGENTS.md`; Git y código real
tienen prioridad. **Última corrección visual aceptada; cierre de HD-021 aún
pendiente de completar/verificar alcance y evidencia.**

## Repositorios y Git

| Repo / rama | Publicado | Último bloque local |
|---|---|---|
| Desktop `feature/db-v2` | `1fd6f79` | `22bc594`: cámara y tarjetas de Inicio ampliadas |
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
- Subfase: **correcciones visuales aceptadas por el usuario**, quien autorizó
  continuar y publicar/cerrar solo después de comprobar completitud. La auditoría
  del documento reentregado y de GitHub #26 confirmó pendientes abajo.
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

- **188/188 Python** contra MariaDB temporal en la última ejecución, fresh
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

1. Informar el resultado de la auditoría: la recomendación adicional del DOCX
   sobre Configuración está parcial. Tamaño/contraste/consulta de cuenta y
   exclusión del usuario propio existen; selector de paletas y edición propia
   no. El DOCX no define inequívocamente campos editables ni exige edición de
   credenciales: acordar ese alcance, no presentarlo como ya implementado.
2. Registrar/completar aceptación de la matriz #26: el usuario reportó revisión
   Windows/Linux de sus perfiles habituales y ahora acepta la última corrección.
   Eso no acredita los perfiles físicos 1366×768/100 % y 4K/200 % ni un registro
   reproducible de Jetson completo. No sustituirlos por offscreen/runner arm64;
   admitir excepciones solo mediante aceptación explícita de alcance.
3. #26 sigue OPEN, confirmado vía GitHub el 2026-10-10. La nueva autorización
   de push/cierre está condicionada a estar todo listo; no se ejecutó push ni
   cierre en la auditoría. Hay ocho commits locales anteriores de implementación/
   docs hasta `cc5aa7d`, más este checkpoint de auditoría. Sin nuevos cambios de
   aplicación; Web y Mobile permanecen limpios.
4. Una vez resueltos alcance/evidencia, verificar la unidad final, publicar con
   la autorización aplicable, comprobar CI y cerrar #26 solo si cumple sus
   criterios. Después retomar el orden de `ROADMAP.md`.
