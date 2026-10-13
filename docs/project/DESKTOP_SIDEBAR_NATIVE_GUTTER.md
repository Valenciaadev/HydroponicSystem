# Desktop — margen nativo del sidebar

2026-10-12. Fallo detectado al ampliar las pruebas Windows nativas del
ownership de BackgroundCall. La suite oficial offscreen anterior pasó
710/710; la focal nativa dio 416/417 y falló el centrado a 1.5 px frente
a la tolerancia existente de <=1. No ampliar esa tolerancia ni repetir
silenciosamente hasta verde.

Sonda QA comparó código publicado 7407771 y actual: ambos roles/texto100/120,
tras 20 y 100 ms daban el mismo desplazamiento. Sidebar/logo center117,
espacio237 a texto100; center137/espacio277 a texto120. Viewport216/256,
sin scrollbar, en ambos códigos. El cambio de BackgroundCall no causa el
desplazamiento y esperar más no lo elimina. Qt usa gutter11 en este Windows
frente a la compensación fija10. Linux offscreen usa otro margen.

_apply_sidebar_size ahora mide el margen de la página Inicio y lo usa para
el inset de la columna y su ancho total: width + 16 + gutter. No tamaño de
botones/logo nuevos, reordenación, permisos ni salto SQL. Si una página vacía
sin layout es inyectada, usa cero porque no hay gutter del contenido.
La primera matriz final detectó ese caso en ambos smoke Home, corregido
sin retirar tests ni poner layout ficticio en sus fixtures.

Regresión nueva prueba gutters9/11/15, ambos roles, tolerancia original,
logo/navigation y horizontal-scroll0. Centrado original texto100/120 sigue
incluido. 11 finales Windows retención/centrado/renderer PASS antes del caso
sin layout; **36/36 finales Windows nativo, Linux vendor y venv tipo Jetson
cada uno**, incluidos matriz responsive/visual/Home/lifecycle y retención.
VisualFollowup/Home smoke añadidos al comando ARM64 y el primero a triggers;
guard de ambos comandos exige esos módulos, no solo referencias en comentarios.
11/11 packaging Windows y Linux PASS; compile/diff PASS. Sin repetir suite DB porque
este ajuste no cambia SQL; la evidencia oficial anterior permanece distinguida.
No layout de aplicación reemplazado ni threads/DB/contratos nuevos.

QA perf01-background-retention fuera Git, sin `.env` ni DB persistente.
No nueva aceptación física de resolución/HiDPI: DEC-079 y #26 siguen con el
alcance humano ya aceptado. #27/PERF-01/CTRL-01/OPS-01 permanecen abiertos;
Publicación dd605e3/38cfeb8/86100f5 cumplida: propia CI38372793520 SUCCESS ambos
intento1, 572/527 UI/API (1 skip cada uno), siete retención/nueva gutter confirmadas
ambos y ambos27 media/renders/runtime/artifacts. Sin nueva aceptación física.
ERR-04 Mi cuenta local2e5aab1: DESKTOP_PROFILE_ERROR_BOUNDARY.md; CI propia pendiente.
