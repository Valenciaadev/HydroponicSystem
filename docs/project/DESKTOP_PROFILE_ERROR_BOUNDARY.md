# Desktop — ERR-04: errores de la cuenta propia

2026-10-13. Preferencias/Mi cuenta para Administrador y Trabajador. Seguimiento
de auditoría Fase 31, no traslado de WRITE a otro thread ni rediseño de perfil.

## Defecto y alcance

SettingsDialog._profile_failed mostraba str(error) para cualquier ValueError.
La prueba queued con ProfileService real y repository inyectado reprodujo
texto SQL/correo/clave sintéticos en ambos roles. RuntimeError ya tenía fallback,
pero no había diagnóstico acotado de esta operación. ERR-01/ERR-03 no cubrían
esta frontera de edición propia.

profile_failure_message acepta únicamente seis ValueError fijos: validación
de nombre/correo/teléfono, sesión, cuenta no disponible y correo duplicado.
Todo lo demás informa que el guardado no se pudo confirmar; no afirma rollback
o ausencia de cambios. report_identity_failure registra solo evento/componente/
operación update_profile/tipo/outcome unconfirmed, sin traceback, identidad,
campos, SQL, contraseña o mensaje de excepción.

Conserva validación local antes de llamar al service, actor de sesión, campos
permitidos, reglas de cuenta activa/duplicado y transacción existente.
Writer queued/busy/success/profile_saved/reintento explícito intactos. No retry
automático, fake ACK, cambio de autorización, login Core/API, SQL/DDL ni nuevas
garantías de lifecycle/sesión. No saneamiento universal de Preferencias; lectura
de cuenta y cualquier otra frontera siguen con su comportamiento actual.

## Evidencia y siguiente paso

Cinco regresiones nuevas: ValueError/RuntimeError reales queued para ambos
roles con UI/log/stdout sin datos privados; duplicado vía errno1062/service
mantiene texto fijo/un intento; allowlist no admite RuntimeError o ValueError
arbitrarios; input inválido no escribe; retry explícito conserva actor/success
solo después de resultado confirmado. Falla previa de exposición reproducida;
no fixtures duplicados importados como suites ni tests omitidos.

716/716 oficiales Core v7/MariaDB temporal/cleanup PASS; 116/116 focales Windows
nativo, Linux vendor y venv system-site-packages cada uno. Incluyen identidad/
Preferencias/visual/Home/BackgroundCall/guard CI. Compile/pip/diff PASS. Sin SQL
nuevo, no repetir upgrades por un cambio de presentación. QA fuera Git:
profile-boundary, source86100f5 + mounts explícitos, sin red/.env y wheel común.
Unit añadida a ambos jobs/triggers y guard exige comando real en cada job.

Publicación previa dd605e3/38cfeb8/86100f5 cumplida; propia CI38372793520 SUCCESS
ambos jobs intento1, SHA86100f5: 572/527 UI/API (un skip cada uno), 15 scripts
y ambos27 media/renders/runtime/upgrade/remove/artifacts. Logs confirman siete
retención y nueva gutter en ambas arquitecturas, sin rerun/SIGSEGV nuevo.
Ese run no acreditaba Mi cuenta. Seguimiento: push autorizado 2e5aab1/549caa6/
c51fc54/01b9d5b/4bb4512 cumplido; CI38697424027 SUCCESS ambos intento 1,
585/540 UI/API (1 skip cada uno), cinco regresiones perfil/ocho temas-clics
confirmadas en ambos, 15 scripts y ambos27 media/renders/runtime/artifacts.
Sin rerun/SIGSEGV nuevo. Sucesor15fd367 publicado con51f118f, CI38699565376
SUCCESS ambos intento1: DESKTOP_HISTORY_PDF_STAGE_RETENTION.md. Input JSON
worker posterior publicado cona9186cc/CI38825858316 SUCCESS ambos intento1:
DESKTOP_HISTORY_PDF_INPUT_STREAM.md.
#27/PERF-01/CTRL-01/OPS-01 abiertos. Web/Mobile sin cambios, no DB persistente,
secretos, hardware/Jetson/servidor/deployment o contratos nuevos. Tras verificar
CI propia, continuar auditoría de volumen/paginación, disco y escrituras.
