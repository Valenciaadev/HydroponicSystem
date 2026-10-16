# Revisión Desktop — Usuarios, cursores, Hortalizas y salida

2026-10-16. Correcciones 3652ffe, solicitadas por el usuario dentro de Fase 31 / #27.
No inicia ni cierra otra issue; no cambia SQL, permisos, contratos o hardware.

## Causas y cambios

- **Agregar usuario:** development entra por `show_admin_panel` sin ejecutar
  login ni establecer `current_user`. La guarda de identidad es correcta;
  «la sesión o la lista cambió» era una explicación engañosa para esta entrada.
  No se elimina esa guarda ni se fabrica un ID. Si falta identidad, el botón
  presenta un aviso claro y una confirmación temática para volver al selector
  habitual e iniciar sesión real de administrador. Aceptar reutiliza solo la
  salida/navegación existentes; **no** llama directamente switch_to_admin, pues
  evitaría el paso previo de clave de administrador del selector. La revisión
  descartó ese atajo antes de commit. Cancelar no navega ni guarda. Tras autenticarse,
  el usuario vuelve a Gestión y pulsa Agregar: no se reproduce automáticamente
  una intención anterior. Con identidad/lista vigentes abre el formulario real.
  Lista obsoleta, otra sesión, página oculta o WRITE pendiente siguen protegidos.
- **Cursor bloqueado con botón habilitado:** ThemeFilter elegía el cursor al
  Polish/Show, mientras las READ/WRITE habilitan controles después. Ahora escucha
  EnabledChange (también cambios heredados del padre) y sincroniza solo cursor:
  mano al habilitar, prohibido al deshabilitar. No altera disponibilidad, SQL,
  delivery de workers ni fuerza una reaplicación del tema para arreglarlo.
- **Cambiar cultivo recortado:** su frame tenía altura fija 48 px, pero el
  botón temático necesitaba 56 px con padding a fuente normal. Se reproduce
  geometría `(2, 2, 328, 56)` dentro de frame de 48 px. Ahora conserva mínimo
  48, deja crecer el layout según size hint y alinea ambos botones arriba.
  No se cambia la selección, rangos o persistencia del cultivo.
- **Confirmar cierre de sesión:** se retiran rellenos blue/gray y hover fijos;
  ambos botones usan variant outline y los tokens del tema. Superficie modal
  común, anchura 450–560, altura calculada por contenido y etiqueta con wrap,
  sin recorte por altura fija. Se libera el diálogo al terminar. Salida normal
  y recuperación de Agregar siguen al selector; clave y login conservan su ruta
  habitual. La limpieza/media/safe-off sigue siendo del controlador,
  sin duplicarla desde Home ni hacer pruebas físicas.

## Evidencia

Antes del fix: las cinco regresiones iniciales fallaron por cursor, clipping,
botones sin variante y ausencia de recuperación de login. Después se amplía
a 12 casos: botones/formulario reales, cancelación y aceptación del login sin
WRITE ni replay, fallo de navegación, sesión/lista obsoletas, página oculta/
pending, salida normal de operador, EnabledChange propio/heredado, geometría
en dos tamaños y fuentes 100/125/150, tres paletas y cambios de tema en vivo.
Fixtures Home con persistencia sustituida, nunca cuentas ni cultivos reales.
Los dos jobs Linux incluyen triggers/comando y guard de cobertura del módulo.

12 nuevas PASS. **216/216 finales por perfil: Windows con QT_QPA_PLATFORM=windows
explícito, Linux vendor y Linux venv system-site-packages**, sin red ni JetPack/
HIL en los perfiles Linux. **887/887 oficiales finales** fresh Corev7/MariaDB10.6
temporal, verificador/cleanup y ausencia del contenedor exacto
`hydrobox-automation-repository-test-20261016043036-587862` confirmados.
Compilación/pip check/diff/staging completo revisados PASS. Snapshot QA de los
ocho archivos fuente/tests/workflow coincide con el código probado.
Un test anterior de PDF falló bajo sandbox por WinError5 en os.replace del
temporal (seguido por error del dummy sin window en su rama de fallo). La misma
prueba pasa fuera del sandbox sin cambios de código; se amplía la verificación
allí. No se debilitan tests ni se modifica PDF para ocultarlo.

Primer oficial ampliado: 887 ejecutadas, un error en HomeViewSmokeTests porque
su StubView de Usuarios no tenía authentication_required. Se añade StubUserView
con señal real y una aserción de su conexión a recuperación de login. No se
omite prueba ni se cambia el producto para aceptar un fixture incompleto;
repetición oficial con el fixture corregido: 887/887 PASS y cleanup. Después
la revisión conservó también la clave del selector, retirando el atajo directo
a AdminLoginView del candidato local. Una prueba exige selector sin llamada
directa a switch_to_admin. Se repitieron matriz/oficial sobre esa versión final,
con los resultados anteriores, sin atribuirle los del candidato previo.
Los contenedores de los dos cortes anteriores también fueron eliminados y se
comprobó su ausencia. No rerun remoto que oculte fallos.

Capturas aisladas en `.hydrobox-review-20261016/ui-followup/`, fuera de Git:
Hortalizas, registro, recuperación y salida en Grafito. Offscreen Windows no
dibujó texto en las capturas; se descartaron para revisar texto y se volvieron a
generar con `QT_QPA_PLATFORM=windows` explícito. Importar el fixture visual pone
offscreen por defecto, así que quitar la variable no basta para afirmar nativo.
Las capturas nativas sí muestran textos y bordes completos; no son aceptación
física del usuario ni de Jetson/Linux. No se tocaron sus preferencias guardadas.

## Continuidad

181655f y 2ddf6e5 publicados con autorización. CI propia 38885230796 SUCCESS
ambos jobs, intento 1, SHA 2ddf6e5454b24b5ee063a44750088659af4fc88f:
736/691 UI/API, 19 de creación por arquitectura, 15 scripts y ambos 27 media;
pipeline runtime/renders/artifacts verde. Esa CI NO acredita estas correcciones.

Después del push autorizado de este fix y su propia CI, retomar la auditoría de
creación pausada de Smart Rules; edición/activación/eliminación/control siguen
separados. #27 permanece OPEN, fases 32–34 pendientes. Sin acciones Jetson.
En futuras preguntas de push, indicar commits/rama y el trabajo concreto que
seguirá, diciendo si inicia/cierra issue o continúa dentro de #27.
