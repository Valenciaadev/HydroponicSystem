# B / #27 — Usuarios y Preferencias: auditoría y política aceptada

2026-10-21. **POLÍTICA ACEPTADA DEC-089; IMPLEMENTACIÓN PARCIAL LOCAL.**
36fa72f documental publicado por autorización. Primera unidad Web protege
bajas/aprobación existentes: desactivación con UUID/historial preservados,
último administrador global/por sitio bajo bloqueo, grant explícito y atómico
al aprobar/activar y frontera de sitio/actor. Detalle y límites en
Web/docs/API_ACCOUNTS_IMPLEMENTATION.md. Schema/perfil propio y gestión API
todavía no implementados; no nuevos endpoints/scopes ni cambio Main.
Baseline auditada: Web0fda12f y Desktopd6f677c/4d81286 publicados; primera
corrección Web abf4922 local. Main sigue Core.
No otro backend, vinculación Core/API por ID/email ni cambios en servidor real.

## Qué existe y qué falta realmente

| Función | Estado real | Cambio útil para B |
|---|---|---|
| Identidad/API | token/refresh/logout/me ya funcionan; UUID portable, rol, estado, scopes y sitios. | Reutilizar UNA APIHumanSession. No cambiar el envelope de me para acomodar el perfil ni pedir segundo login. |
| Apariencia | SettingsDialog/theme guardan paleta/tamaño/contraste en QSettings; aplican sin servidor. | Conservar local. No endpoint, sincronizador, cache ni tabla de preferencias nueva. |
| Mi cuenta Desktop | ProfileService/Core: nombre de pila, email, teléfono; conserva apellidos/rol/password. Ambas clases de usuario. | Perfil API propio derivado del bearer; ningún ID editable. Conservar estos datos al migrar. |
| Mi cuenta Web | Cookie/CSRF, PATCH /profile solo name/email; limpia email_verified_at al cambiar email. | Exponer perfil humano por API sin suplantar sesión Blade ni quitar su CSRF. |
| Datos de cuenta | Web users tiene name completo, email y api_uuid; NO nombres/apellidos separados/teléfono. Core los tiene en user_profiles, otra autoridad/DB. | Migración aditiva en la DB de autenticación Web; conservar name y datos existentes. No dividir automáticamente nombres completos ni copiar perfiles Core por email. |
| Gestión Desktop | Lista activos por rol/búsqueda, alta activa admin/operator, edición de nombres/email/password opcional, baja lógica; excluye al actor propio. | Listado/lectura/alta/edición/desactivación API por UUID y sitio. Contrato server-side antes de adaptar UI. |
| Gestión Web | Gestión Blade admin de operadores: solicitudes, activar/suspender/rechazar. abf4922 local preserva identidad en rechazo/baja propia, protege último admin y asigna sitio explícito al aprobar. | Reutilizar AccountLifecycleService desde la futura API; no copiar el controller HTML ni habilitar API legacy. |
| Password/recuperación | Laravel ya cambia password propia con contraseña actual/confirmación y tiene Password broker por correo. Observer revoca familias API ante password/rol/suspensión/baja y cierra grants de cámara. | Reutilizar hasher, broker y revocación. No reset offline de cuentas centrales, contraseña local clonada ni almacenamiento de password en Desktop. |

La API v1 actual **no contiene** estas operaciones de gestión/perfil/password.
La matriz API_SECURITY permite gestión solo a administrator, pero aún no emite
scopes user:read/write o profile:write. GET me no es un perfil ampliado ni una
autorización para escribir. APIHumanSession.write es administrativo: el perfil
propio del operador requerirá una operación estrecha con scope fijo, como el
acuse humano, sin abrir command/automation write a operadores.

## Hallazgos reproducidos sin tocar datos reales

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
de la implementación nueva. Los hallazgos1/3 se corrigen en la primera unidad
local de ciclo de cuentas; el2 continúa pendiente del schema/perfil aditivo.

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

## Superficie API mínima propuesta (no registrada todavía)

Prefijo /api/v1/sites/{site_key}; mismo Sanctum, binding Core/sitio,
membresía activa, rate limits y Problem Details. UUID de usuario es el api_uuid
ya existente, no IDs Core o Laravel expuestos ni otro namespace de identidad.

| Operación | Permiso y propósito |
|---|---|
| GET /profile | profile:read; solo el usuario del bearer, datos personales/versionados. |
| PATCH /profile | profile:write; nombre/contacto propios, jamás rol/estado/UUID/password por mass assignment. |
| PUT /profile/password | profile:write; contraseña actual+nueva/confirmación, revocación tras guardar. |
| GET /users | user:read + administrator; páginas acotadas y búsqueda/rol/estado en servidor, sin hashes/tokens. |
| POST /users | user:write + administrator; alta y membresía atómicas, password hasheado solo en servidor. |
| GET /users/{user_uuid} | user:read + administrator, target perteneciente al sitio. |
| PATCH /users/{user_uuid} | user:write + administrator; datos y aprobar/activar/suspender según política compartida. |
| DELETE /users/{user_uuid} | user:write + administrator; baja LÓGICA, no DELETE físico ni pérdida de historial. |
| PUT /users/{user_uuid}/password | user:write + administrator; reset explícito separado de edición inocua. |

No ampliar el manifiesto Mobile de26 operaciones ni cambiar me/envelopes/rutas
actuales de forma incompatible. Consumidores antiguos siguen funcionando; la
adopción de las capacidades nuevas será explícita. Nuevos scopes se emiten en
token/rotación posterior, no aparecen mágicamente en access tokens existentes.
DTO de cuenta propuesto: user_uuid, name visible compatible, first_name,
paternal_last_name, maternal_last_name y phone nullable, email, role_key,
status_key, email_verified_at y version. Nada de password/hash/token/IDs
numéricos. PATCH parcial conserva lo no editado; los campos estructurados
faltantes de una cuenta previa no se rellenan con una separación inventada.

## Detalles técnicos que deben probarse al implementar, no nueva arquitectura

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
- WRITE una sola vez, UUID/precondiciones y resultado ambiguo conservado; GET
  posterior no prueba qué password quedó ante respuesta perdida. Borrar inputs
  de secretos al admitir; conservar solo material efímero necesario para TLS
  en worker, nunca password en snapshots de presentación/cache/repr/log/resultados.
  No hashing de password en cliente ni traslado de hashes Core al backend Web.
- Probar upgrade/fresh install con cuentas previas y nombres no separables,
  no migraciones sobre DB persistente. Validación de nombres/teléfono coherente
  entre alta/perfil (hoy Desktop alta exige10 dígitos; perfil permite formato
  opcional hasta20 caracteres). No truncar contraseñas por bytes/Unicode.
- Probar ambos roles, actor/target/sitio, atributos extra, conflicto/timeout,
  último admin concurrente, revocación real y aceptación Web→API tras aprobación.
  SMTP/hardware/despliegue conservan sus gates y no se acreditan con mocks.

## Evidencia y siguiente paso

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

Gate funcional cumplido: política aceptada y36fa72f documental publicado.
Primera unidad local protege bajas/aprobación Web con reglas compartibles;
antes de publicarla revisar pruebas/commits actuales en CURRENT_STATE.
Siguiente unidad: schema aditivo/perfil propio API/shared validation con pruebas
de permisos, compatibilidad y revocación; después gestión administrativa y
adaptación Desktop. No activar Main, otra issue/backend ni declarar B/#27
terminadas. La evidencia34/106/3 anterior corresponde a la auditoría histórica,
no acredita las features nuevas; ver checkpoint actual de implementación.
