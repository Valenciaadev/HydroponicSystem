# CI-04 — contexto explícito de la prueba de formularios

2026-10-15. HD-022 / Desktop #27, Fase 31. Código `039d07d` publicado con9964f0a;
CI propia verde. Solo tests y selección de tests en CI; sin cambios
de interfaz, SQL, permisos, dependencias o comportamiento de escritura.

## Causa y corrección

La reproducción previa en archive limpio de `a7cd978` ejecutó las suites
ThemeCompatibility→DesktopUx: 17 tests, un fallo. La primera suite instala el
ThemeFilter de aplicación y lo deja activo con la paleta HydroBox. El test de
formularios esperaba el literal legacy `#30EACE` después de eventos Polish:
el tema ya lo había convertido correctamente en `#60D4B8`. No era un defecto
de la interfaz ni de las guardas de Usuarios. No se atribuye a Qt/Windows/Linux.

El test declara preferencias HydroBox/100 %/sin contraste y construye un
ThemeFilter local, **sin instalarlo en QApplication**. Normaliza expresamente
los tres campos inspeccionados y exige el borde de 2 px con el token primary
de esa paleta. No acepta cualquiera de los dos colores ni elimina la comprobación
del borde. Mantiene todas las aserciones de dimensiones, espaciado, columnas,
ausencia de scroll y geometría. No cambia preferencias de aplicación/QSettings
ni retira el filtro que otra suite ya había instalado.

## Regresión y evidencia

Un nuevo test lanza dos procesos Python frescos con el mismo intérprete del
runner: formularios→aplicación de tema y tema→formularios. Cada proceso ejecuta
los dos casos reales con resultado y conteo comprobados; timeout 60 s por proceso,
entorno de desarrollo, cámara deshabilitada y .env inexistente. No es una
normalización dentro de un worker ni un test que se descubre recursivamente.
El caso de temas conserva su comprobación raster del borde en las tres paletas.

Control negativo Linux: archive publicado `7f20ae9` + únicamente el test nuevo
(sin el fix) falla precisamente en la aserción raw antigua. Después de superponer
el patch completo, pasa; no se usa el fallo esperado para omitir otros errores.
QA temporal fuera de Git: `.hydrobox-review-20261015/visual-isolation/`.

- Windows Qt nativo: 76/76 focales (incluidas 19 de Usuarios y la regresión nueva).
  Otras 29/29 con las suites visuales completas en orden invertido + packaging
  y la regresión de procesos frescos.
- Linux vendor: 76/76 focales y 17/17 visuales completas en orden invertido.
- Linux venv system-site-packages: 76/76 focales y 17/17 invertidas.
- Compilación, pip check, diff y staging revisados: PASS. Módulo/triggers y guarda
  de comando ejecutado incorporados en ambas arquitecturas de CI.

No se repite MariaDB por este cambio exclusivo de tests/CI: no se modifican
repositories ni código de producción. Los 784/784 oficiales y cleanup del bloque
Usuarios pertenecen a `1546073`, no incluyen este nuevo test. No inventar un
conteo oficial actualizado ni usar una CI anterior como CI propia de `039d07d`.

## Continuidad

El push anterior1546073/7f20ae9 sí quedó verificado por propia CI38832353569:
SUCCESS ambos intento1, SHA7f20ae9, 645/600 UI/API, 19 lifecycle Usuarios en
cada arquitectura, 15 scripts y ambos27 media/renders/runtime/upgrade/remove/
artifacts. Sin rerun/SIGSEGV; no es CI de039d07d.

Push039d07d/9964f0a cumplido: propia CI38835196285 SUCCESS ambos intento1,
SHA9964f0a, 646/601 UI/API, regresión CI-04 confirmada en ambas arquitecturas,
15 scripts y ambos27 media/renders/runtime/upgrade/remove/artifacts. Sin rerun/
SIGSEGV nuevo; no independencia universal de todas las suites ni CI del sucesor.

La auditoría siguiente produjo16c9fae local: desactivación en worker con
contrato bool/conexión propia, guardas y relectura sin retry/rollback fingido.
DESKTOP_USER_WRITE_RESPONSIVENESS.md; su propio push/CI pendientes. Alta/edición
siguen sync, sin mezclar su hash/lectura después de commit o control físico/Reglas.
No cambiar sent/ACK.
#27/PERF-01/CTRL-01/OPS-01 siguen abiertos; no acción Jetson ahora.
