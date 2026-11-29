# Lectura local de políticas instaladas

## Propósito y límites

Unidad de #27 posterior a la aceptación de cámara normal 5a74. Prepara datos de
Automatizaciones y Reglas inteligentes para la interfaz habitual de recuperación
que pidió el propietario. No reemplaza todavía la tabla provisional ni acredita
paridad con Web/Mobile. Arduino, sensores, conexiones y calibración se difieren
hasta recibir el inventario; esta unidad no usa dispositivos.

Se reutilizan el owner Edge, su SQLite privada, el canal Unix y la misma sesión
local ya autenticada. Desktop no abrirá SQLite ni se hará pasar por una cuenta
API. No hay daemon, base, backend, credencial o ejecutor nuevos. No hay cambio de
esquema SQLite 16/Core 12 ni despliegue real por esta unidad.

## Contrato aditivo V4

V1 (lectura), V2 (control) y V3 (cámara) conservan exactamente sus operaciones y
respuestas. V4 solo está disponible cuando el owner aporta LocalPolicySource.
La versión queda fija por conexión: un cliente antiguo no se actualiza o degrada
en silencio. Las factorías de Desktop existentes siguen eligiendo V2/V3.

Login V4 añade `policies.installed.read` a los permisos de lectura. Control y
cámara se anuncian únicamente si sus proveedores ya están disponibles, igual
que antes. No se concede edición de políticas. Cada petición verifica el token
y su canal con LocalRecoveryAccess; EOF, logout y vencimiento siguen retirando
solamente esa sesión. Los límites de sesión, reintentos y contraseña no cambian.

Petición (los identificadores de ejemplo no son credenciales):

```json
{"v":4,"id":"page-1","op":"policy_page","token":"<token local privado>","collection":"automations","after":null,"revision":null}
```

Colecciones permitidas: `automations` y `smart_rules`. Primera página con ambos
cursores null. Para continuar se envían el UUID `next_after` y la misma revisión
devueltos por la página anterior. Se rechazan cursores sin revisión, UUID no
canónicos, campos extra y cualquier operación no definida para esa versión.

Datos de respuesta:

```json
{"collection":"automations","revision":"<SHA-256 de la revisión instalada>","items":[{"definition":"<objeto de definición validado>","received_at":"<fecha UTC de recepción>"}],"next_after":"<último UUID o null>"}
```

`definition` es el objeto del feed existente, sin secretos, journal, outbox ni
datos de sesión. No se inventan nombres de Smart Rules ausentes en su feed.
`received_at` es `installed_at` de cada calendario, conservado si su versión no
cambió; para Smart Rules es `updated_at` del snapshot local y puede avanzar en
una nueva recepción. No es una medición en vivo ni prueba de ejecución física.

Una colección nunca recibida devuelve revisión null y lista vacía. Un snapshot
recibido vacío conserva su revisión, por lo que ambos estados se distinguen.
Calendarios retirados (`is_active=0`) no se muestran. Smart Rules incluyen las
definiciones almacenadas habilitadas o deshabilitadas; normalmente su feed
central solo entrega habilitadas. Una bandera guardada no prueba un actuador
encendido ni que un calendario haya ocurrido.

Si cambia la revisión entre páginas se devuelve `changed`, sin cerrar la sesión.
El consumidor debe descartar la lista incompleta y volver a la primera página
por una nueva lectura; nunca mezclar revisiones ni enviar acciones por refrescar.
La revisión sigue siendo la del feed instalado y presupone su contrato existente
de no reutilizar una revisión con contenidos diferentes. No se hace merge.

## Acotación y almacenamiento

- Página fija de ocho definiciones, ordenadas por UUID; consulta keyset de nueve
  filas para detectar continuación. Sin OFFSET ni lectura completa del catálogo.
- Cada definición canónica queda limitada a 3072 bytes. SQLite recorta la columna
  a 3073 caracteres y devuelve su longitud, evitando materializar una fila enorme.
  El formato canónico ASCII permite comparar esa longitud con el límite de bytes.
- Cada página valida contenido, UUID, versión, hash, bandera y fecha antes de
  devolver elementos. Corrupción o exceso fallan sin una lista parcial.
- Se usan la revisión y las tablas existentes dentro de una transacción del mismo
  owner. No se cambian registros, cursores de ejecución, journal u outbox. La
  transacción existente usa BEGIN IMMEDIATE; adquiere la reserva habitual del
  owner, pero esta consulta no escribe filas.
- Siguen 4096 bytes por petición, 32768 por respuesta y cuatro conexiones máximas.
  No se amplían colas, permisos del filesystem ni red.

Un fallo de lectura cierra solo ese canal con diagnóstico acotado; no filtra
detalles privados ni detiene otros lectores, la cámara o el cultivo.

## Implementación y aceptación

Fuente: `SqliteEventStore.local_policy_page`; proveedor del mismo LocalReadWorker;
operación V4 en UnixLocalReadServer. Las pruebas usan SQLite y sockets Linux
temporales con credencial sintética, nunca una DB o contraseña real.

Pruebas ejecutadas: paginación y orden; cero cambios de filas; snapshot
ausente/vacío; definiciones retiradas y deshabilitadas; revisión cambiada; filas
corruptas/excesivas; versión y campos; token de otro canal; compatibilidad V1;
fallo de fuente sin afectar otro lector. 105 Linux del productor y regresiones,
43 Windows de clientes/límites y 83 Linux de clientes/empaquetado PASS; resultados
y logs exactos en CURRENT_STATE. El E2E del cliente real requiere el vendor de
Desktop; se omite expresamente en un entorno que solo tenga dependencias Edge.

Consumidor explícito: `LocalPolicyClient` comparte conexión, token y exclusión
de operaciones con el cliente local existente. Valida versión, scopes, revisión,
UUID en orden, tamaño y contenido antes de entregar DTOs inmutables. Reutiliza
los parsers puros de acciones y horarios; esto no crea una identidad API ni hace
peticiones HTTP. `changed` permite una consulta nueva con el mismo login; datos
inválidos o un resultado tardío tras close se retiran. No se hacen reintentos
automáticos ni se guardan listas o contraseñas. V2/V3 siguen siendo los clientes
elegidos por las factorías de GUI instaladas.

Conexión al controller preparada: `HYDROBOX_LOCAL_POLICIES_ENABLED=1` selecciona
V4 explícitamente. El valor predeterminado 0 mantiene V2/V3. La opción exige un
socket/UID completos y solo acepta 0/1; no descubre servicios ni degrada versión.
`LocalReadController.request_policies` usa su único BackgroundCall, conserva la
sesión/principal y no crea otro trabajador o timer. Lee una página por solicitud;
no baja todas, no reintenta ni despacha acciones. Un cambio de revisión retira solo
esa colección; una pérdida de permiso retira la sesión/datos. Close descarta
resultados tardíos y vacía las páginas. Cámara y sensores mantienen su owner.
44 pruebas Qt en Windows y Linux PASS para este cableado y sus regresiones.

Las cinco pantallas ya están integradas como candidata local: el mismo HomeView
recibe LocalHomePorts explícito, con navegación y tema habituales. Inicio muestra
las últimas lecturas y el mismo visor, Sensores muestra evidencia al recibir,
Actuadores reutiliza el control autorizado y Automatización/Reglas consultan
páginas instaladas de solo lectura. No se construyen páginas API/Core legacy.
Las gráficas históricas, la administración central y la dosificación no se
inventan a partir del snapshot; conservan sus dependencias y límites anteriores.

La tabla V2/V3 permanece como diagnóstico si la opción es 0. V4 añade la interfaz
habitual sin otra app o login. Un vencimiento oculta Home y retira datos; una nueva
entrada renueva su contexto, vuelve a Inicio y no hereda páginas o confirmaciones.
Preferencias solo ofrece Apariencia, sin cuenta central local ficticia.

146 pruebas Windows y 150 Linux PASS para Home/recuperación/API/empaquetado;
estas últimas incluyen cuatro casos de cámara normal nativa. Seis E2E adicionales
con Core/cámara de UIDs distintos, Unix, Qt, PyAV y GStreamer sintético PASS:
incluyen V4, agua en cero, navegación a políticas, retorno de vídeo con el mismo
login y cierre sin detener los owners. Ver CURRENT_STATE para logs y limitaciones.

El recorrido de las cinco vistas sin API quedó comprobado en Jetson el 29 de
noviembre de 2026. Activar V4 requiere un proveedor compatible. Las pruebas
sintéticas no acreditan lecturas de sensores, control físico ni vídeo en Jetson.

La sesión autenticada V4 abre el panel en pantalla completa y usa «Cerrar
sesión» del menú. «Volver» permanece en el acceso local y en el diálogo de
lecturas V2/V3. Cuando vence la sesión V4, el formulario local vuelve a su
tamaño de acceso. En GNOME con Mutter 42.9, el panel autenticado usa una ventana
normal para que el compositor pueda aplicar la pantalla completa. El acceso
local conserva su diálogo modal. La transición conserva la misma sesión y
las mismas vistas. Se comprobó el tamaño real de la ventana durante el login,
el vencimiento y el reingreso en Mutter/X11 con Qt 5.15.
