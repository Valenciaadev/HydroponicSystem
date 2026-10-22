# B / #27 — Usuarios y Preferencias: auditoría y política aceptada

2026-10-21. **DEC-089 ACEPTADA; LISTA/ALTA PUBLICADAS, MUTACIONES API LOCALES.**
36fa72f/f613e0c y Web abf4922 publicados por autorización. Primera unidad protege
bajas/aprobación existentes: desactivación con UUID/historial preservados,
último administrador global/por sitio bajo bloqueo, grant explícito y atómico
al aprobar/activar y frontera de sitio/actor. Detalle y límites en
Web/docs/API_ACCOUNTS_IMPLEMENTATION.md. Web df73bfc publicado/CI verde añade
schema/perfil propio API y reglas Blade compartidas. fc619d7 publicado/CI verde
añade lista/consulta/alta administrativas.4786844 LOCAL añade edición/estado/
baja lógica/reset versionados; consumidores Desktop y Main pendientes.
Baseline HISTÓRICA auditada: Web0fda12f y
Desktopd6f677c/4d81286. Main sigue Core.
No otro backend, vinculación Core/API por ID/email ni cambios en servidor real.

## Qué existe y qué falta realmente

| Función | Estado real | Cambio útil para B |
|---|---|---|
| Identidad/API | token/refresh/logout/me ya funcionan; UUID portable, rol, estado, scopes y sitios. | Reutilizar UNA APIHumanSession. No cambiar el envelope de me para acomodar el perfil ni pedir segundo login. |
| Apariencia | SettingsDialog/theme guardan paleta/tamaño/contraste en QSettings; aplican sin servidor. | Conservar local. No endpoint, sincronizador, cache ni tabla de preferencias nueva. |
| Mi cuenta Desktop | ProfileService/Core: nombre de pila, email, teléfono; conserva apellidos/rol/password. Ambas clases de usuario. | Perfil API propio derivado del bearer; ningún ID editable. Conservar estos datos al migrar. |
| Mi cuenta Web | df73bfc publicado: perfil/password Blade y API comparten servicio/reglas; cookie/CSRF conservados. API propia tiene ETag UUID:versión y actor bearer. | Consumidor Desktop estrecho con la misma sesión, sin segundo login ni suplantar cookie. |
| Datos de cuenta | df73bfc publicado añade nombres/apellidos/teléfono nullable y account_version en users auth, conserva name/UUID/datos previos. Core sigue siendo otra autoridad/DB. | Migración solo probada en entornos temporales; no dividir nombres ni copiar perfiles Core por email. |
| Gestión Desktop | Lista activos por rol/búsqueda, alta activa admin/operator, edición de nombres/email/password opcional, baja lógica; excluye al actor propio. | Listado/lectura/alta/edición/desactivación API por UUID y sitio. Contrato server-side antes de adaptar UI. |
| Gestión Web | Gestión Blade admin de operadores: solicitudes, activar/suspender/rechazar. abf4922 publicado preserva identidad en rechazo/baja propia, protege último admin y asigna sitio explícito al aprobar. | AccountLifecycleService reutilizado por la API local4786844, no otro controller HTML ni API legacy. |
| Gestión API | fc619d7 publicado: listado/UUID/alta con sitio, solo admin y grant atómico.4786844 local completa edición/estado/baja/reset con ETag, revocación y servicios existentes. | Publicar/verificar la unidad local; luego consumirla desde Desktop con la misma sesión, no duplicar reglas. |
| Password/recuperación | Laravel ya cambia password propia con contraseña actual/confirmación y tiene Password broker por correo. Observer revoca familias API ante password/rol/suspensión/baja y cierra grants de cámara. | Reutilizar hasher, broker y revocación. No reset offline de cuentas centrales, contraseña local clonada ni almacenamiento de password en Desktop. |

La API v1 df73bfc publicada contiene perfil/password propios. fc619d7 publicado
añade lista/consulta/alta;4786844 local añade edición/estado/baja/reset de otras cuentas.
profile:write estrecho se emite para ambos roles; user:read/write solo admin
al crear/rotar tokens. Tokens existentes no ganan scopes. GET me no es un perfil
ampliado ni autorización para escribir. APIHumanSession.write es administrativo: el perfil
propio del operador requerirá una operación estrecha con scope fijo, como el
acuse humano, sin abrir command/automation write a operadores.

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

## Superficie API mínima (perfil/lista/alta publicados; mutaciones locales4786844)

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
| PATCH /users/{user_uuid} | Local4786844: user:write + administrator, ETag fuerte; datos y aprobar/activar/suspender compartiendo validación/perfil/lifecycle. Sin cambio de rol. |
| DELETE /users/{user_uuid} | Local4786844: user:write + administrator, ETag fuerte; baja LÓGICA, revocación sin pérdida de identidad/historial. |
| PUT /users/{user_uuid}/password | Local4786844: user:write + administrator, ETag fuerte; reset de OTRA cuenta, hasher/revocación compartidos. No reset propio. |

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
4786844 Web LOCAL:402 Laravel/3764 aserciones29.56s,10 MariaDB/90 Windows9.15s/
Linux120.81s,96 Desktop0.995s PASS.20 frontend/build/audit0/Pint/sintaxis y locks
PASS. Dos carreras adicionales observan espera InnoDB: reset con ETag antiguo
412 y admin suspendido401 al intentar desactivar al restante. Revalidación bajo
bloqueo, guardas de último admin y revocación conservadas. Ningún schema nuevo,
rol existente editable, reset propio, credencial persistida ni retry automático.
Falta autorización de push4786844 y checkpoint Desktop/CI propia; después
consumidor Desktop de cuentas/perfil en la misma APIHumanSession, antes de
conectar formularios existentes. Main Core y DEC-088 pendientes.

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
Perfil/password y lista/alta publicados/CI verde; mutaciones4786844 locales y CI propia pendientes.
No activar Main, otra issue/backend ni declarar B/#27 terminadas.
La evidencia34/106/3 corresponde a la auditoría histórica, no a las features
nuevas; usar el checkpoint actual de implementación.
