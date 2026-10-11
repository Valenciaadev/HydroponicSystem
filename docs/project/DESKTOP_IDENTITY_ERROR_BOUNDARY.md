# ERR-03 — Diagnósticos seguros de identidad Desktop

Actualizado: 2026-10-11. HD-022 / Desktop #27 permanece abierto.

## Alcance publicado

- `admin_login_view`: errores de consulta de correo de recuperación, hash/
  actualización de contraseña, llamada de login y establecimiento de sesión.
- `worker_login_view`: llamada de login y establecimiento de sesión.
- `registration_view`: hash/alta de usuario, tanto formulario normal como
  bootstrap con rol fijo. No se modifica el ownership del formulario.
- `views/identity_errors.py`: logs con evento/componente/operación/tipo/outcome
  fijos o acotados. Nunca texto de excepción, traceback, SQL, campos del
  formulario, correo, ID, contraseña ni hash. No depende de que un redactor
  global reconozca datos privados.

Una excepción `ValueError` arbitraria no es una validación pública segura.
Se conservan únicamente mensajes literales en allowlists separadas de registro
y contraseña. Roles/estados dinámicos y errores internos del hash quedan fuera.
El conflicto DB `errno=1062` se convierte en mensaje fijo de correo duplicado,
sin revelar clave/constraint. La validación local existente sigue intacta.

Errores inesperados de escritura dicen **no se pudo confirmar**, no afirman
rollback ni ausencia de efectos: el repository puede fallar después del commit,
durante relectura/cleanup. No hay retry automático. No se cierra el formulario,
emite éxito ni navega por el fallo del repository/hash/session capturado.
El flujo válido sigue usando exactamente los mismos métodos y argumentos.

## Invariantes y límites

No se cambia SQL, transacciones, bcrypt, límite de intentos, validación de
campos, roles/scopes, admin access code, filtros active_only/administrator,
sesiones API/cámara ni política/procedimiento de recuperación. Los límites
actuales de recuperación no quedan aprobados como seguros por sanear mensajes.
No se rediseña la autenticación ni se garantiza rollback de sesión parcial.

El controller `login_user` ya registraba solo tipo de excepción; sus pruebas de
throttling y consulta fallida se mantienen. Las vistas ahora contienen también
una excepción inesperada propagada por esa llamada, sin navegación ni éxito.
No es un saneamiento universal de identidad/entrypoint: bootstrap `main.py`,
callbacks posteriores de navegación/presentación y otras fronteras mantienen
su propio alcance. ERR-02 residual, PERF-01 y operaciones físicas siguen aparte.
Las lecturas/escrituras siguen síncronas; no hay promesa de latencia Jetson.

## Evidencia local

`tests/test_identity_error_boundary.py`: **16 regresiones**, Qt real/offscreen
y repositories/hash/parent simulados. Diagnóstico adversarial sintético con
SQL/correo/password; ausencia en UI/log/stdout y logs sin traceback. Incluye:

- recuperación: fallo vs ausencia vs usuario válido, filtro admin activo;
- hash/contraseña/alta: fallo RuntimeError y ValueError arbitrario, no éxito/
  cierre/retry; validaciones fijas, conflicto 1062 y argumentos válidos;
- login/sesión: ambos roles, fallos y gates de rol/credenciales/navegación;
- registro normal y fixed-role, validación local sin acceso a persistencia.

**71/71 focales Windows** (identidad, auth security, usuarios, presentación y
UX) y **80/80 Linux** (los mismos + preferencias) PASS. Linux usa contenedor
efímero `--network none`, tar de archivos versionados y cinco mounts de fuente
read-only; sin `.env`, DB persistente ni hardware. Evidencia fuera de Git en
`.hydrobox-review-20261011/err03-identity/`. Compilación y pip check PASS.
**328/328 Python oficiales** con MariaDB temporal, fresh Core v7 y cleanup
confirmado; no SQL modificado ni DB persistente tocada. Avisos Qt/matplotlib
no bloqueantes. Sin nueva aceptación visual ni prueba física de identidad.
Publicado `411918b`/`12c45ea`; CI `38170104376` SUCCESS amd64/ARM64.
Logs confirman 148/98 UI/API (1 skip OpenAPI por runner sin checkout Web),
incluidos los 16 tests identidad y auth security. Ambos jobs además pasan 27
media/controller, runtime/artifacts; lifecycle amd64 y paquete ARM64 nativo
verdes. No JetPack/HIL ni nueva CI transversal. Este run precede el módulo
local posterior de Actuadores/dosificación y no lo acredita.
