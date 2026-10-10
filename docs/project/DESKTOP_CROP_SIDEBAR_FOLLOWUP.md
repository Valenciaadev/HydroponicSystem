# Ajuste de hortalizas y sidebar

2026-10-10 — `911fb7f`, implementación local posterior al cierre de #26.
Atiende las dos nuevas capturas del usuario antes de continuar HD-022.

- Rangos: bloque título/rango/valores centrado en ambos ejes, con márgenes
  simétricos y stretches iguales. Se conservan los valores y unidades del catálogo.
- Cultivo seleccionado: fondo de selección, borde y etiqueta «✓ Cultivo actual».
  Selector con ID y estado supera la regla normal del propietario; antes la
  normalización de estilos impedía distinguir el fondo seleccionado. La etiqueta
  sigue la selección, no el desplegable abierto, y se actualiza con la UI existente.
- Sidebar/logo: centrado horizontal explícito, ancho acorde a los márgenes y
  compensación del gutter de las páginas. Se retira el inset duplicado del stack;
  cada página conserva sus propios márgenes. Utilidades abajo a la izquierda
  conservan su ancho de texto y siguen fuera de navegación, en ambos roles.

35/35 pruebas focales Windows/offscreen: revisión visual, followup, preferencias,
responsive y home smoke. Tres regresiones nuevas comprueban geometría de los seis
rangos, color/etiqueta al alternar selección en las tres paletas y centrado del
sidebar/logo con fuente 100/120 % en ambos roles. Compilación y diff check OK.
Capturas Qt Windows 1080p/125 %, ambos roles, con rangos sintéticos; manifiestos
en `../.hydrobox-review-20261010/crop-sidebar-windows/`, fuera de Git.

No se repitió la suite MariaDB ni la CI/Linux en este cambio de presentación.
No se modificó DB, SQL, services, hardware, Web ni Mobile. El usuario aceptó el
corte y autorizó commit/push antes del siguiente issue. Publicación y CI se
registran en CURRENT_STATE; #26 permanece cerrado. Publicado en `0dc2fd1`:
CI `38088172455` SUCCESS amd64/arm64, 46/46 UI contra paquete instalado.

Desktop #27 / HD-022 no es exclusivo de cámara: incluye pulido, documentación,
tests y aceptación integral antes del piloto. WHEP Desktop sigue como deuda que
debe inventariarse/priorizarse; el recuadro fullscreen actual no reproduce video.
