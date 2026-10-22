# B / #27 — Usuarios y Preferencias: auditoría y política aceptada

2026-10-22. **USUARIOS PUBLICADO; PASSWORD PROPIO UI e020d77 LOCAL.**
36fa72f/f613e0c y Web abf4922 publicados por autorización. Primera unidad protege
bajas/aprobación existentes: desactivación con UUID/historial preservados,
último administrador global/por sitio bajo bloqueo, grant explícito y atómico
al aprobar/activar y frontera de sitio/actor. Detalle y límites en
Web/docs/API_ACCOUNTS_IMPLEMENTATION.md. Web df73bfc publicado/CI verde añade
schema/perfil propio API y reglas Blade compartidas. fc619d7 publicado/CI verde
añade lista/consulta/alta administrativas.4786844 publicado/CI verde añade
edición/estado/baja lógica/reset versionados.342c93c publicado con5d500de prepara
APIAccounts;4ae3648 publicado con12a2ad3 prepara controller.16b78f6 publicado
condd476fa conecta Mi cuenta;8d7b592 publicado con918a46d conecta Usuarios.
e020d77 local completa UI de password propio. Main sigue pendiente.
Baseline HISTÓRICA auditada: Web0fda12f y
Desktopd6f677c/4d81286. Main sigue Core.
No otro backend, vinculación Core/API por ID/email ni cambios en servidor real.

## Password propio: unidad local e020d77

Push8d7b592/918a46d autorizado/cumplido. CI propia39867051872 sobre918a46d
FAILURE ambos intento1 solo cuota uploader:2017/1972 UI/API enumeradas,
11 omitidas/job (2006/1961 ejecutadas PASS), scripts39 amd64/media27 ARM64 PASS.
Build/runtime/lifecycle ejecutados PASS; media amd64/upload posterior SKIPPED.
No verde integral, borrados ni reruns. Esta CI no valida el nuevo bloque local.

SettingsDialog conserva Mi cuenta y añade página interna de cambio propio,
no otro modal/login/backend/executor. Comparte APIAccountController/sesión,
actual+nueva/confirmación, PUT profile/password con UUID/ETag. Administrador y
operador usan profile:write, nunca reset administrativo propio ni PATCH implícito.
Rechazo422 conserva sesión y borrador de datos personales; readback no prueba
password ni provoca replay. Confirmado/incierto desprende su generación y emite
authentication_required sin credenciales; el futuro root debe iniciar login
normal al terminar busy, no reautenticar con una contraseña retenida.

Campos secretos se limpian al admitir/volver/ocultar, aun desocultados, sin
trim/hash/persistencia/DTO/logs. Cierre previo cancela payload pendiente; HTTP
iniciado termina sin liberar busy. No garantía de borrado físico en Python.
Respuesta rápida puede desprender sesión antes de volver de admisión: se
conserva solo el intent hasta la entrega validada por el owner. Guards de
generación/cliente/sitio y destrucción reentrante; aviso viejo no sale al nuevo
login. Main/Core no cambia: esta unidad sigue siendo un puerto opcional.

17 nuevas en módulo ya incluido en ambos jobs CI.902 regresiones Windows37.544s/
Linux53.363s PASS sin skips;195 finales tras último ajuste Windows11.403s/
Linux15.513s PASS sin skips. Compile2/pip check/diff PASS. Render Linux sintético
Grafito/Océano120% perfil/password/validación/conflicto inspeccionado; todas las
paletas probadas. Sin DB/cuentas/SMTP/servidor/hardware/dependencias nuevas.
Gate push e020d77/checkpoint y CI propia; después composición Main/login API,
espera de operaciones/cámara/cierre. DEC-088 y B/#27/Fase31 siguen abiertos.

## Lista y formularios Usuarios: unidad publicada8d7b592

Push16b78f6/dd476fa autorizado/cumplido. CI39857630592 sobredd476fa FAILURE
ambos intento1 solo cuota uploader:1982/1937 UI/API enumeradas,11 omitidas/job
(1971/1926 ejecutadas PASS), scripts38 amd64/media27 ARM64 PASS. Build/runtime/
lifecycle ejecutados PASS; media amd64/upload posterior SKIPPED. No verde
integral, borrados o reruns; esta CI no valida el nuevo bloque Usuarios local.

UserManagementView acepta APIAccountController opcional. APIUsersViewMixin
adapta tarjetas y RegistrationView/EditDialog/cadena de desactivación existentes,
con el mismo owner/sesión. No otro formulario/login/HTTP/backend/executor/store,
hash local ni ID Core. Main no inyecta todavía estos ports opcionales.

- GET por páginas50 explícitas, activos como la ruta anterior, sin incluir al
  actor propio. Búsqueda/rol server-side, cursor opaco y Anterior/Siguiente;
  conteo solo de página. Timer15s existente solo visible, debounce250ms para no
  consultar por cada tecla. Lecturas de filtro anterior no reemplazan resultados.
- Modal conserva su DTO/versión/borrador. No se refresca debajo de él; al cerrar
  consulta automáticamente. Tras WRITE, el owner conserva su READ por UUID
  (primera página al crear) y la vista consulta además la página con los filtros/
  cursor ACTUALES; la primera página no filtrada del alta no se presenta como
  resultado filtrado. Sin descargas completas ni reintentos de mutación.
- Alta reutiliza formulario/selector de rol; PATCH solo campos cambiados con
  ETag fuerte. Legacy name completo sin división ni duplicar apellidos; nullable
  no se vuelve campo obligatorio artificial. Baja lógica usa confirmaciones
  existentes. API sigue autorizando cada operación/último admin/sitio.
- Reset de contraseña de OTRA cuenta es botón/confirmación explícitos en el
  mismo editor; no PATCH+PUT implícitos ni promesa de atomicidad entre ambos.
  Cambios de datos pendientes deben guardarse primero. No cambio de roles ni
  reset propio. Valor literal sin trim/hash/persistencia; validación acotada
  existente antes de preguntar. Un GET posterior no prueba una contraseña.
- Campo secreto se limpia al admitir, incluso con el toggle de visibilidad.
  Cierre antes de iniciar libera payload pendiente; después no aborta HTTP ni
  libera busy. No garantía de borrado físico de memoria Python. Guards de
  sesión/actor/cliente/sitio, target presente por UUID/DTO y señales reentrantes;
  destruir la vista en admisión/entrega no ejecuta fallback Core ni otra WRITE.
- Confirmado/rechazado/incierto conservan su significado pese al refresco.
  Error de consulta no es página vacía exitosa; timer recupera sin Actualizar
  obligatorio. Temas/filtros se conservan; editor con scroll y confirmación
  pequeña ampliada solo en rama API para mostrar progreso sin recortar texto.

35 nuevas+guarda CI ambos jobs.881 regresiones Windows65.795s/Linux98.652s PASS
sin skips;153 focales posteriores Windows7.277s/Linux10.618s y70 finales
Windows3.630s/Linux5.647s PASS sin skips. Compile6/pip check/diff PASS. Linux
sin red con repositorios readonly; todas las cuentas/HTTP son sintéticos.
Render Linux Grafito120% lista/alta/validación/editor inspeccionado; tests de
todas las paletas y geometría de progreso de desactivación PASS. Sin DB/cuentas/
SMTP/servidor/hardware reales, dependencias ni contratos compartidos nuevos.

Gate histórico8d7b592/checkpoint cumplido; CI y password propio local arriba.
Wiring/auditoría Main/cámara/cierre y DEC-088 siguen pendientes; B/#27 OPEN.

## Formulario Mi cuenta: unidad publicada16b78f6

Push4ae3648/12a2ad3 autorizado/cumplido. CI39854211919 sobre12a2ad3 FAILURE
ambos intento1 solo cuota uploader:1958/1913 UI/API enumeradas,11 omitidas/job
(1947/1902 ejecutadas PASS), scripts37 amd64/media27 ARM64 PASS. Build/runtime/
lifecycle ejecutados PASS; media amd64/upload posterior SKIPPED. No verde
integral, borrado de artefactos ni rerun; no atribuir esta CI al nuevo formulario.

SettingsDialog acepta api_controller opcional con exclusión de account/Core
profile_service. Reutiliza sus tres campos y apariencia, no crea otro formulario,
API/login/executor/store. GET al mostrar, PATCH parcial con UUID/versión base y
READ posterior del owner existente, fuera de Qt. Ambos roles editan solo perfil
propio; backend mantiene autoridad. Main aún no inyecta este port opcional.

- Poll15s solo visible recupera READ fallido/cambios externos sin Actualizar.
  No pisa borrador ni adelanta su versión cuando el usuario está editando.
  Un rechazo/conflicto actualiza automáticamente desde servidor, sin replay.
- Guardado confirmado, rechazado e incierto mantienen semánticas distintas.
  Un GET no demuestra autoría ni convierte timeout en éxito; profile_saved solo
  sale con WRITE confirmado y observación válida de la misma cuenta/contexto.
  Falta de READ posterior deshabilita versión antigua hasta nueva observación.
- first_name estructurado conserva apellidos; legacy first_name=null se presenta
  completo y actualiza name sin inventar separación. PATCH solo campos cambiados;
  no roles, password, ID Core ni adopción por email. Apariencia local independiente.
- Hide detiene poll, limpia presentación/PII y descarta solo su intento pendiente.
  No aborta WRITE comenzado ni libera busy; root futuro debe retener owner/esperar.
  Cambios de generación/actor/cliente/sitio y cierre/destrucción reentrante evitan
  resultados a un diálogo viejo o al login siguiente. Cancelación externa de
  presentación recupera consulta por timer sin repetir mutaciones.

24 pruebas nuevas y guarda CI en ambos jobs.847 regresiones Windows59.726s y
Linux98.145s PASS sin skips; después guardas finales,108 focales Windows13.719s/
Linux17.893s y24 finales Windows2.463s/Linux3.238s PASS sin skips. Compile3,
pip check y diff PASS. Linux sin red con repositorios readonly, transporte
sintético; sin DB/cuentas/SMTP/hardware reales. Render Linux Grafito/Océano120%
normal/conflicto inspeccionado, conservando temas y campos; Windows offscreen
sin textos utilizables, no se presenta como validación visual Windows.

Gate histórico16b78f6/dd476fa cumplido; CI y Usuarios local arriba.
UI password propio e020d77 local arriba; Main/cámara/cierre y DEC-088 pendientes.

## Controller cuentas/perfil: unidad publicada4ae3648

Push autorizado342c93c/5d500de cumplido. CI39747876073 sobre5d500de FAILURE
ambos intento1 exclusivamente por cuota de almacenamiento de artefactos.
1921 UI/1876 API enumeradas,11 omitidas/job (1910/1865 ejecutadas PASS),
scripts36 amd64 y media27 ARM64 PASS; builds/runtime/lifecycle ejecutados PASS.
Media amd64/upload posterior SKIPPED. No verde integral ni borrados/reruns.

4ae3648 añade APIAccountController (parent aplicación Qt) y APIAccountAttempt,
reutilizando BackgroundCall y UNA APIHumanSession. No otro executor/login,
cache/DB, Core fallback o persistencia de credenciales. Vistas/Main no cambian.

- Lista/UUID/perfil y seis mutaciones fuera de Qt. Un solo slot hasta terminar
  WRITE+READ y entrega de señales; la reentrada no admite otra mutación.
- Tras alta consulta primera página limitada50; tras edición/desactivación/reset
  consulta el UUID; perfil y password propia rechazada consultan perfil. Esta
  observación no cambia el estado de WRITE, prueba contraseñas, adopta por email
  ni repite POST/PATCH/DELETE/PUT. Los formularios deberán conservar sus filtros
  y refrescar automáticamente su lista al completar, sin botón obligatorio.
- Intents congelados: solo operación/UUID/versión. Datos/credenciales validados
  y copiados a intento single-use, referencias liberadas antes de readback.
  Hide/close previo al inicio descarta payload pendiente; si comenzó, no aborta
  la petición ni libera el slot temprano. No borrado físico de memoria Python.
- READ fallido conserva estado de WRITE, pero no muestra observación vieja.
  Cambio de sesión/actor/cliente/sitio descarta presentación y no usa generación
  nueva para readback. Excepciones arbitrarias no cruzan Qt con campos secretos.
- Password propia confirmada/incierta desprende sesión en el consumidor;
  controller entrega aviso sin credenciales únicamente si sigue desprendida
  EXACTAMENTE esa generación. Otro login descarta el resultado.422 preserva
  sesión. El owner futuro debe esperar busy antes de logout/salida y conectar
  el regreso al login normal; no renovar con password retenido.

37 nuevas+guarda CI en ambos jobs;708 regresiones API/cámara/packaging Windows
12.170s y Linux12.696s PASS sin skips.98 focales previas por plataforma PASS;
compile5/pip check/diff PASS. Todo sintético, sin DB/usuarios/SMTP/servidor/
hardware. Un test intentaba sign_in reentrante dentro del lock del WRITE;
se corrigió para simular un login entre fin HTTP y entrega Qt, no se relajó
el lock de producción. Sus procesos de prueba fueron identificados/detenidos.

Gate histórico push4ae3648/checkpoint cumplido; CI y Mi cuenta arriba.
Formularios administrativos opcionales8d7b592 publicados; Main Core/DEC-088
pendientes, B/#27/Fase31 abiertos.

## Qué existe y qué falta realmente

| Función | Estado real | Cambio útil para B |
|---|---|---|
| Identidad/API | token/refresh/logout/me ya funcionan; UUID portable, rol, estado, scopes y sitios. | Reutilizar UNA APIHumanSession. No cambiar el envelope de me para acomodar el perfil ni pedir segundo login. |
| Apariencia | SettingsDialog/theme guardan paleta/tamaño/contraste en QSettings; aplican sin servidor. | Conservar local. No endpoint, sincronizador, cache ni tabla de preferencias nueva. |
| Mi cuenta Desktop | Main aún Core;16b78f6 publicado conecta formulario opcional a controller4ae3648; e020d77 local añade password actual+nueva/confirmación para ambos roles. | Publicar/verificar password propio y conectar Main; login normal tras cambio confirmado/incierto, no otro login ni reset admin propio. |
| Mi cuenta Web | df73bfc publicado: perfil/password Blade y API comparten servicio/reglas; cookie/CSRF conservados. API propia tiene ETag UUID:versión y actor bearer. | Consumidor Desktop estrecho con la misma sesión, sin segundo login ni suplantar cookie. |
| Datos de cuenta | df73bfc publicado añade nombres/apellidos/teléfono nullable y account_version en users auth, conserva name/UUID/datos previos. Core sigue siendo otra autoridad/DB. | Migración solo probada en entornos temporales; no dividir nombres ni copiar perfiles Core por email. |
| Gestión Desktop | Core anterior conservado;8d7b592 publicado conecta lista/alta/edición/baja/reset a API, mismos formularios con filtros/cursor/UUID y refresh automático. | Main pendiente. CI propia sin verde integral por cuota; no confundir integración opcional con arranque API ya migrado. |
| Gestión Web | Gestión Blade admin de operadores: solicitudes, activar/suspender/rechazar. abf4922 publicado preserva identidad en rechazo/baja propia, protege último admin y asigna sitio explícito al aprobar. | AccountLifecycleService reutilizado por la API publicada4786844, no otro controller HTML ni API legacy. |
| Gestión API | fc619d7/4786844 publicados/CI verde;342c93c/4ae3648 publicados preparan consumidor/controller y8d7b592 publicado conecta Usuarios opcional. | No duplicar backend, reglas ni permisos; Main sigue pendiente. |
| Password/recuperación | Laravel ya cambia password propia con contraseña actual/confirmación y tiene Password broker por correo. Observer revoca familias API ante password/rol/suspensión/baja y cierra grants de cámara. | Reutilizar hasher, broker y revocación. No reset offline de cuentas centrales, contraseña local clonada ni almacenamiento de password en Desktop. |

La API v1 df73bfc publicada contiene perfil/password propios. fc619d7 publicado
añade lista/consulta/alta;4786844 publicado añade edición/estado/baja/reset de otras cuentas.
profile:write estrecho se emite para ambos roles; user:read/write solo admin
al crear/rotar tokens. Tokens existentes no ganan scopes. GET me no es un perfil
ampliado ni autorización para escribir. APIHumanSession.write sigue administrativo;
342c93c añade change_profile con scope FIJO profile:write para ambos roles,
como el acuse humano, sin abrir command/automation write a operadores.

## Hallazgos históricos reproducidos sin tocar datos reales

Tres sondeos efímeros Laravel con SQLite en memoria y Mail::fake:

1. El único admin activo puede usar DELETE /profile con su password y queda
   físicamente eliminado; contador de administradores activos pasa1→0.
   ProfileController no comparte la defensa del repositorio Desktop.
2. PATCH /profile no persiste phone/first_name enviados: no son campos del
   request validado y esas columnas no existen en users Web. No adaptar la UI
   aparentando guardar valores que la autoridad central ignora.
3. GestionController.accept deja al operador Activo sin crear una membresía
   api_site_memberships. Aprobar registro Web no demuestra acceso al sitio API.

Sondeos: workspace/.hydrobox-review-20261021/account-audit.php, fuera de Git;
3 sondeos /13 aserciones reproducen el comportamiento existente, **no son una aprobación
de ese comportamiento ni tests permanentes que lo obliguen a permanecer**.
La baja propia física estaba cubierta por ProfileTest previo; su expectativa
se actualizó conscientemente a identidad preservada, no se presentó como fallo
de la implementación nueva. Los hallazgos1/3 se corrigen en abf4922 publicado;
el2 está cubierto por schema/perfil aditivo de df73bfc publicado.

## Política funcional aceptada (implementación incremental)

- Preservar nombres/apellidos/teléfono mediante extensión aditiva de users
  Web; mantener name como nombre visible compatible. Campos nuevos nullable
  para cuentas existentes, sin inferir dónde termina cada apellido ni truncar
  nombres existentes. Adaptar también los formularios Blade para evitar datos
  estructurados desactualizados cuando otro cliente edita el nombre.
- Mantener permisos actuales: administrador gestiona cuentas; operador solo su
  perfil/password. Alta administrativa conserva elección de rol y edición de
  contraseña de otra cuenta; no añadir cambios de rol de cuentas existentes si
  no los exige la UI actual. Primer admin sigue provisión explícita, no alta
  pública por selector/clave local Desktop.
- **Unificar bajas normales (administrativas y propias Web) como desactivación,
  no borrado físico**, conservando identidad/historial. Rechazo de solicitud no
  debe borrar una identidad reutilizada; deja cuenta inactiva. Impedir dejar
  el sitio sin administrador activo, también bajo dos bajas concurrentes.
  Esta diferencia funcional con Web fue aceptada explícitamente (DEC-089).
- Al aprobar/crear acceso, asignar explícitamente la membresía del sitio
  configurado dentro de la misma transacción. No regalar membresías a todos los
  usuarios existentes ni inferir acceso desde una cuenta Core/email coincidente.
  Lista/target fuera del sitio no se revela. Roles actuales son globales y el
  backend liga UN Core a UN sitio: no prometer multitenancy general. Cuentas con
  membresías ajenas requieren revisión explícita antes de mutar su acceso global;
  no extender privilegios de un admin de sitio a identidades de otros sitios.
- Cambio de contraseña propia exige actual+confirmación; reset administrativo
  conserva autoridad admin y revoca familias/grants del destinatario. Cambio
  propio de password exige nuevo login normal, no renovación automática con
  password retenido. No prometer invalidación de todas las cookies Blade: el
  observer auditado revoca API/grants, no demuestra logout de cada navegador.
  Las mutaciones administrativas son sobre OTRA cuenta; no permitir resetear
  la contraseña propia por el endpoint admin para saltarse contraseña actual.
  La UI Desktop ya separa al actor de su lista; el servidor debe imponer la
  frontera, no confiar en ocultar un botón. Autogestión usa perfil propio.
- Recuperación usa el broker Laravel existente. Primero enlazar de forma
  explícita al flujo HTTPS Web, sin contraseña/token en QSettings/log ni otro
  login cotidiano. Entrega real de correo depende del despliegue/SMTP, aún no
  validada. No añadir un servicio de correos o endpoints redundantes por inercia.

La cuenta de recuperación Jetson DEC-088 permanece separada y limitada; no
administra cuentas SaaS, resetea contraseñas centrales ni sustituye esta API.

## Superficie API mínima (toda publicada; consumidor342c93c publicado)

Prefijo /api/v1/sites/{site_key}; mismo Sanctum, binding Core/sitio,
membresía activa, rate limits y Problem Details. UUID de usuario es el api_uuid
ya existente, no IDs Core o Laravel expuestos ni otro namespace de identidad.

| Operación | Permiso y propósito |
|---|---|
| GET /profile | Publicado df73bfc: profile:read; solo el usuario del bearer, datos personales/versionados. |
| PATCH /profile | Publicado df73bfc: profile:write; nombre/contacto propios, jamás rol/estado/UUID/password por mass assignment. |
| PUT /profile/password | Publicado df73bfc: profile:write; contraseña actual+nueva/confirmación, revocación tras guardar. |
| GET /users | Publicado fc619d7: user:read + administrator; páginas1..100, búsqueda/rol/estado, cursor actor/sitio/filtros; sin hashes/tokens. |
| POST /users | Publicado fc619d7: user:write + administrator; alta/membresía/comprobante atómicos en auth, password solo en users. Repeat completado409+Location sin reaplicar contraseña. |
| GET /users/{user_uuid} | Publicado fc619d7: user:read + administrator, target visible del sitio; actor/membresías ajenas excluidos. |
| PATCH /users/{user_uuid} | Publicado4786844: user:write + administrator, ETag fuerte; datos y aprobar/activar/suspender compartiendo validación/perfil/lifecycle. Sin cambio de rol. |
| DELETE /users/{user_uuid} | Publicado4786844: user:write + administrator, ETag fuerte; baja LÓGICA, revocación sin pérdida de identidad/historial. |
| PUT /users/{user_uuid}/password | Publicado4786844: user:write + administrator, ETag fuerte; reset de OTRA cuenta, hasher/revocación compartidos. No reset propio. |

No ampliar el manifiesto Mobile de26 operaciones ni cambiar me/envelopes/rutas
actuales de forma incompatible. Consumidores antiguos siguen funcionando; la
adopción de las capacidades nuevas será explícita. Nuevos scopes se emiten en
token/rotación posterior, no aparecen mágicamente en access tokens existentes.
DTO propio implementado (reutilizable para gestión): user_uuid, name visible compatible, first_name,
paternal_last_name, maternal_last_name y phone nullable, email, role_key,
status_key, email_verified_at y version. Nada de password/hash/token/IDs
numéricos. PATCH parcial conserva lo no editado; los campos estructurados
faltantes de una cuenta previa no se rellenan con una separación inventada.

## Detalles técnicos de implementación, no nueva arquitectura

- Reusar reglas de cuenta en Blade/API: no añadir seguridad solo al endpoint
  nuevo mientras DELETE /profile o Gestión permiten eludirla. Mantener UI/theme
  y workers útiles, no un editor paralelo ni botón Actualizar obligatorio.
- Versión/precondición fuerte para no sobrescribir una edición de otro cliente;
  rechazo412 visible y nueva lectura automática, nunca merge/retry del WRITE.
  Guardas de último admin reales con transacción/bloqueo ordenado y prueba
  concurrente MariaDB temporal; SELECT COUNT en SQLite no lo acredita.
- Mutaciones, perfiles y membresías viven en la conexión de autenticación Web,
  no en hydrobox_core. ApiV1Idempotency actual usa la conexión Core; copiarlo
  tal cual no da atomicidad con users/auth y su SHA256(payload) NO se debe usar
  para crear un digest rápido de contraseñas. Definir dedupe de alta en la misma
  transacción/DB sin contraseña/plain hash de payload sensible persistidos,
  antes de implementar; no un journal/distributed transaction genérico.
  Resuelto para alta fc619d7: comprobante solo actor/sitio/UUID operación/UUID
  creado/fecha, sin payload/respuesta/fingerprint de contraseña. Toda repetición
  completada409+Location, nunca replay de éxito ni nueva contraseña. Si cuenta
  deja de ser visible404 sin Location. GET no prueba credenciales; no retry
  automático. Una fila por alta; sin TTL/job nuevo ni garbage collector.
- WRITE una sola vez, UUID/precondiciones y resultado ambiguo conservado; GET
  posterior no prueba qué password quedó ante respuesta perdida. Borrar inputs
  de secretos al admitir; conservar solo material efímero necesario para TLS
  en worker, nunca password en snapshots de presentación/cache/repr/log/resultados.
  No hashing de password en cliente ni traslado de hashes Core al backend Web.
- Probar upgrade/fresh install con cuentas previas y nombres no separables,
  no migraciones sobre DB persistente. df73bfc prueba upgrade/fresh y comparte
  nombres/teléfono opcional hasta20 caracteres entre perfil API/Blade; futura
  alta deberá reutilizar esas reglas (Desktop Core exige10 dígitos). Passwords
  bcrypt nuevos superiores a72 bytes se rechazan, sin truncar Unicode.
- Probar ambos roles, actor/target/sitio, atributos extra, conflicto/timeout,
  último admin concurrente, revocación real y aceptación Web→API tras aprobación.
  SMTP/hardware/despliegue conservan sus gates y no se acreditan con mocks.

## Evidencia actual y siguiente paso

fc619d7/d20b532 publicados; CI Web39726180266 SUCCESS ambos intento1:374
Laravel/3538 aserciones5.73s,8 MariaDB/69 1.17s,20 frontend/audits/build PASS.
Desktop docs-only sin CI nueva; último runtime sigue bloqueado por cuota uploader.
fc619d7 evidencia local:374 Laravel/3538 aserciones25.49s,8 MariaDB/69 aserciones
Windows7.00s y Linux PHP8.3 77.50s,96 Desktop identidad/login/cámara1.242s PASS.
20 contratos frontend, Vite, Pint/sintaxis y audit0 PASS. Locks/manifest Mobile
sin cambios. No ejecución sobre datos reales, SMTP, servidor ni hardware.
Dos nuevas carreras InnoDB observadas: alta repetida no duplica y actor dado
de baja no completa alta tras esperar. Pruebas de upgrade/rollback/grant y
scope/cursor/frontera de sitio cubiertas. Contenedores propios retirados.
4786844 Web publicado:402 Laravel/3764 aserciones29.56s,10 MariaDB/90 Windows9.15s/
Linux120.81s,96 Desktop0.995s PASS.20 frontend/build/audit0/Pint/sintaxis y locks
PASS. Dos carreras adicionales observan espera InnoDB: reset con ETag antiguo
412 y admin suspendido401 al intentar desactivar al restante. Revalidación bajo
bloqueo, guardas de último admin y revocación conservadas. Ningún schema nuevo,
rol existente editable, reset propio, credencial persistida ni retry automático.
Push4786844/afa0198 autorizado/cumplido. CI propia Web39727051115 SUCCESS ambos
intento1:402 Laravel5.83s,10 MariaDB1.47s,20 frontend/audits/build PASS. No nueva
CI Desktop por checkpoint docs-only; cuota uploader previa no se declara resuelta.

### Consumidor Desktop publicado342c93c (no seleccionado por vistas)

APIAccounts reutiliza APIHumanSession/APIClient y las nueve operaciones Web
arriba. APIAccount es frozen, UUID/version/ETag, componentes nullable y nombre
legacy preservados; no IDs Core, hashes, tokens ni PII en repr. Un listado es
UNA página explícita, no un conteo global ni un vaciado tras error. Valida
tipos, campos extra, límites, duplicados y cursor repetido. Solo admin gestiona
otros; perfil propio usa UUID bearer y scope fijo sin abrir WRITE general.
Métodos ejecutables solo desde worker; no otro login/cache/DB/Qt ni retry.

Mutaciones devuelven not_sent/confirmed/rejected/unconfirmed. Un201/200 validado
o204 vacío confirma respuesta, no estado futuro. Una respuesta perdida NO se
repite y GET no demuestra contraseña/autoría. Alta nueva usa UUID de comprobante
y409 jamás se convierte en éxito ni adopción de email. Error422 explícito es
rechazo, no incertidumbre: APIError conserva solo HTTP status numérico acotado,
sin cambiar códigos/mensajes públicos ni leer el cuerpo de errores.
Password propia confirmada/incierta desprende condicionalmente su generación
y exige login normal, con logout best-effort; rechazo422 conserva sesión.
No finalización antigua puede cerrar una cuenta posterior. Datos de respuesta
de otra generación/cliente/sitio se descartan sin fingir rollback de éxito.

33 pruebas nuevas más guarda CI en ambos jobs.670 regresiones API/vistas/
cámara/packaging PASS sin skips Windows11.199s/Linux12.043s;275 focales previas
y65 finales tras ajuste equivalente de selección HTTP PASS Windows0.063s/
Linux0.193s. Compile5/pip check/diff PASS. Transporte HTTPS/sesión reales con
opener sintético ejercitados, más contraste OpenAPI que aquí no se omitió.
Sin DB/credenciales/API desplegada/SMTP/hardware ni locks/manifiesto Mobile nuevos.

Push342c93c/5d500de y CI propia cumplidos; resultado de cuota documentado arriba.
4ae3648 publicado con12a2ad3 prepara owner/controller con BackgroundCall existente,
intento single-use y READ automático. CI/gate nuevos de Mi cuenta16b78f6 arriba;
formularios Usuarios8d7b592 locales sin Actualizar obligatorio; Main Core/DEC-088 pendientes.

### Evidencia histórica de la auditoría previa (no del perfil nuevo)

34 tests Laravel existentes PASS /485 aserciones3.66s: AuthTokenAPI,
CameraSessionAPI, Profile, PasswordUpdate/Reset y manifiesto Mobile.106 tests
Desktop existentes PASS15.460s: Preferencias/perfil/errores/auth y ciclos de
lectura/alta/edición/baja/modales de usuarios. No tests/migrations/features nuevos
versionados en este bloque documental. Tres sondeos aislados anteriores
PASS13 aserciones0.99s; no correo/servidor/DB persistente ni hardware real.

Fuentes adicionales: Desktop ProfileService, SettingsDialog, HomeView,
UserManagementView/RegistrationView/UserWriteLifecycle/UserRepository;
Web routes api/web/auth, User, ProfileController/ProfileUpdateRequest,
GestionController, RegisteredUserController, HumanTokenService,
UserSecurityObserver, RequireApiV1Access/ConfiguredCoreSite, PasswordController,
PasswordResetLink/NewPasswordController, ApiV1Idempotency y migrations auth.

Gate funcional cumplido: DEC-089 aceptada; bajas/aprobación Web publicadas.
API de cuentas publicada/CI verde; consumidor342c93c publicado y controller
4ae3648 publicado. CI propia consumidor/controller falló solo cuota uploader;
Mi cuenta16b78f6 publicado/CI39857630592 con fallo solo de cuota; Usuarios8d7b592
local pendiente de publicar/CI (arriba).
No activar Main, otra issue/backend ni declarar B/#27 terminadas.
La evidencia34/106/3 corresponde a la auditoría histórica, no a las features
nuevas; usar el checkpoint actual de implementación.
