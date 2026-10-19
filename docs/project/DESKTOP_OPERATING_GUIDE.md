# Desktop — guía de usuario, operación y recuperación

Actualizado: 2026-10-19. Describe el software existente, no acredita un piloto
operativo ni autoriza instalaciones, migraciones, hardware o acceso al servidor.
La [matriz de aceptación](DESKTOP_ACCEPTANCE_MATRIX.md) separa evidencia y pendientes.

## 1. Instalación y acceso

Usar [instalación/configuración](../../README.md),
[paquete Linux y actualización](DESKTOP_LINUX_PACKAGING.md) y
[Core fresh/upgrade](../../database/README.md). No ejecutar fresh install sobre
una DB existente ni borrar su volumen para resolver un error de arranque.
La baseline DB probada no equivale a una versión apta para el servidor nuevo:
ver [preparación del despliegue](DEPLOYMENT_READINESS.md).

Desde el repositorio, `run-dev.ps1` / `run-dev.sh` abren desarrollo;
`run-production.ps1` / `run-production.sh` abren producción. El paquete Linux
usa `hydrobox-desktop`. No mezclar ambos mecanismos de instalación.

Desarrollo entra directamente al panel administrador y simula el gateway.
**No es un entorno desechable:** los CRUD y las consultas usan la DB configurada.
No crear usuarios, cambiar cultivos o reglas sobre datos reales como prueba.
Producción exige selección/login Core y mantiene el control físico deshabilitado
hasta resolver CTRL-01; cambiar el launcher no instala un transporte.

Para operar con cuenta, seleccionar el tipo de usuario y completar el acceso
con credenciales autorizadas. El administrador tiene gestión de usuarios,
hortalizas, automatizaciones y reglas; el trabajador no recibe esas vistas.
Un panel DEV sin identidad Core no sirve para probar permisos o crear usuarios:
seguir el aviso para iniciar sesión real, sin inventar un ID ni quitar guardas.
No hay credenciales por defecto que deban copiarse de una guía o enviarse por chat.

Si aparece una segunda instancia, volver a la ya abierta. No borrar locks ni
matar procesos sin diagnosticar: el bloqueo evita arrancar otro motor.

## 2. Recorrido habitual

### Inicio y Sensores

Consultar valor, fecha/lectura y estado: cero no significa ausencia y «sin
lectura» no es una medición válida. Revisar si el dato está actualizado antes
de tomar decisiones. Las lecturas recibidas actualizan la interfaz; no es
necesario pulsar Actualizar continuamente. Sensores y los rangos de Inicio
pueden recuperarse de fallos de catálogo con su temporizador existente de 5 s
mientras están visibles, sin solapar consultas. Esto no crea telemetría si
Edge no la envía ni garantiza una frecuencia de adquisición.

Características muestra metadatos, no calibra. Si falta un rango, no asumir
límites cero. Ante un error persistente registrar el síntoma y revisar la
conexión con el responsable, sin reiniciar a ciegas.

### Hortalizas y listas administrativas

Desplegar una hortaliza muestra sus rangos; no la selecciona como cultivo.
«Cultivo actual» identifica la selección persistida. Usar «Cambiar de cultivo»
para modificarla y esperar confirmación/relectura.

Usuarios, hortalizas, automatizaciones, reglas y Avisos consultan cambios cada
15 s mientras la vista o diálogo correspondiente está abierto. No es push ni
un plazo máximo: I/O lento o una interacción/escritura en curso posponen el
refresco. Se mantienen filtros y formularios; vistas ocultas no consultan
continuamente y se recargan al entrar. Actualizar permite una lectura explícita,
no es requisito de operación normal.

Al guardar, esperar el resultado. Si falla la lectura posterior, no asumir
rollback ni repetir la escritura automáticamente. Comprobar el estado mediante
lectura antes de intentarlo otra vez. Ante conflicto de versión, revisar datos
actuales, no sobrescribirlos a ciegas.

### Actuadores, dosis, automatizaciones y reglas

Solo una cuenta autorizada debe solicitar cambios. Una dosis expresa cantidad
en ml; confirmar equipo y cantidad antes de enviar. DEV no acredita calibración,
disponibilidad o éxito físico. Estado solicitado y reportado son distintos.
«Enviado», `sent`, `dispatched` o guardado confirmado no prueban ejecución física
ni ACK. Si falla la reconciliación, reintentar la lectura, no reenviar una dosis
sin comprobarla. No repetir acciones por demora.

En reglas/automatizaciones comprobar equipo, acción, calendario, zona y estado
habilitado/pausado. Guardar o habilitar no prueba ejecución real; consultar el
historial de ejecuciones. Cerrar sesión no pausa Automation ni es una parada
eléctrica. El transporte productivo sigue pendiente:
[inventario CTRL-01](RELEASE_DEBT_INVENTORY.md).

### Historial y exportación PDF

1. Elegir periodo y esperar a que la carga permita exportar. Abrir tabla o
   gráficas según lo necesario; carga/error no equivalen a «sin datos».
2. Pulsar Exportar PDF y elegir destino/confirmar sobrescritura en el selector.
   El informe conserva periodo, datos ya cargados y año capturados al pulsarlo.
   No consulta nuevamente la DB para añadir filas durante la exportación.
3. Las mediciones nuevas siguen actualizando Historial, incluso al elegir
   destino. Ese refresco o su fallo de lectura no cancelan el PDF anterior.
4. Cambiar periodo, Actualizar manualmente, abandonar la vista, cerrar sesión
   o salir cancelan antes del permiso interno de guardado final. No hay un
   segundo botón humano. Una vez admitido ese guardado se intenta una sola vez,
   aunque después cambie vista/sesión o se pida salir.
5. Esperar a que termine. Solo hay una exportación por proceso, sin cola.
   Comprobar el archivo elegido; ante guardado no confirmado no asumir éxito
   ni ausencia del archivo, y no repetir sobrescrituras a ciegas.

Las mediciones posteriores se incluirán en otra exportación cuando su lectura
esté lista. El PDF contiene datos del cultivo: proteger el destino y no adjuntar
un informe real completo como diagnóstico. No hay garantía ante apagado forzado
ni memoria máxima certificada. Ver [política PDF](DESKTOP_HISTORY_PDF_COMMIT_POLICY.md).

### Avisos, Preferencias y cámara

Abrir los botones inferiores izquierdos. «Ya la revisé» registra revisión humana;
no resuelve el problema ni confirma ACK físico. El estado resuelto requiere la
recuperación determinada por el sistema. La lista conserva su límite de 200
avisos; no es un archivo histórico ilimitado.

Apariencia guarda paleta/texto/contraste para este usuario del equipo, no para
Web/Mobile. Mi cuenta guarda nombre, correo y teléfono de la cuenta Core propia;
no cambia rol, contraseña ni identidad API. El nuevo correo sirve para el
siguiente login Core. Sin cuenta o lectura válida, no forzar campos deshabilitados.
Ver [Preferencias](DESKTOP_PREFERENCES.md).

La cámara remota se abre desde su recuadro. Requiere configuración, extra opcional
y login API separado; cuenta Core no equivale a identidad API. No guardar tokens
en archivos ni inferir vídeo real del recuadro. Configurar solo tras revisar
[receptor](DESKTOP_CAMERA_RECEIVER.md) y el gate de infraestructura. Desktop no
captura la cámara local/Jetson.

## 3. Fin de sesión y salida

Cerrar sesión pide confirmación y vuelve al selector. Un resultado/formulario
viejo no se adopta por otra sesión. Una operación ya admitida puede terminar;
logout no significa rollback ni apagado físico confirmado.

Para salir, esperar el diálogo de cierre. El proceso conserva Qt vivo hasta
terminar control/lecturas admitidas, intentos OFF, avisos y PDF, incluido su
guardado/limpieza. No hay timeout universal de disco/DB. Los contadores finales
de fallos no son éxitos ni órdenes para reintentar dosis. Ante riesgo físico,
aplicar el procedimiento autorizado: cerrar la ventana no sustituye una parada
física verificada.

## 4. Mantenimiento y recuperación para el responsable

- **Antes de actualizar:** registrar commit/versión, plataforma, modo, schema
  Core y configuración no secreta. Tener respaldo y plan de regreso verificado;
  un paquete anterior no revierte una migración. No actualizar Qt/media o
  dependencias de plataforma incidentalmente.
- **Preservar datos:** secretos fuera de Git; preferencias locales y Core son
  persistencias distintas. Seguir los paths Linux documentados, no escribir en
  `/usr/lib/hydrobox-desktop`. No borrar DB, volúmenes, archivos o journals para
  «limpiar» un error.
- **Si no abre:** conservar mensaje público/versión; comprobar si existe otra
  instancia y revisar rutas/permisos con el responsable. No usar `--test-package`
  como paquete productivo ni DEV para eludir autenticación.
- **DB/red cortadas:** distinguir error de lista vacía/dato fresco. Mantener
  evidencia y consultar al volver la conexión. Desktop no promete CRUD offline
  ni reenvío durable automático de cada acción. Edge/Sync es otra frontera:
  [operación offline](SYNC_OFFLINE_OPERATIONS.md).
- **Escritura incierta:** no repetirla; correlacionar ID y estado durable con
  [trazabilidad](OBSERVABILITY_RUNBOOK.md). Si no se confirma, registrar «no
  confirmado», no «revertido».
- **Reinicio tras fallo:** confirmar que terminó el proceso anterior, preservar
  logs/estado y usar el mismo launcher autorizado. No prueba recuperación física
  ni autoriza borrar locks o repetir comandos.
- **Backup/restauración:** seguir [seguridad y recuperación](SECURITY_OPERATIONS.md).
  Probar restore aislado, nunca sobre DB persistente/hardware activos como ensayo.
  Ver [readiness](DEPLOYMENT_READINESS.md) para servidor.

Reportar fecha/zona, commit, OS/escala, modo, vista, pasos, mensaje público e ID
durable si existe. Redactar nombres/correos en capturas. No enviar `.env`, claves,
tokens, hashes de contraseña, SQL/payloads privados ni cambiar DB para fabricar
una confirmación.
