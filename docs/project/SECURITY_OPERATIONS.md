# HydroBox — Operación de seguridad y recuperación

Actualizado: **2026-09-26**.

Estado: **RUNBOOK DISEÑADO / EJECUCIÓN REAL PENDIENTE Y GATED**.

Este documento coordina incidentes, revocación, rotación y recuperación entre
Desktop/Core, Web/API, Mobile y Edge. No contiene valores sensibles, no autoriza
deployment ni sustituye las políticas de la universidad. Los pasos exactos del
servidor están en
`../../../Web/docs/runbooks/UNIVERSITY_SERVER_OPERATIONS.md`.

## 1. Principios obligatorios

- Preservar evidencia antes de limpiar o reiniciar; trabajar con timestamps UTC.
- Contener primero, recuperar después y reabrir tráfico gradualmente.
- Nunca copiar tokens, cookies, passwords, private keys o `.env` a tickets,
  commits, chats o logs.
- Rotar identidades por frontera: usuario, API, DB, MQTT y dispositivo no
  comparten credenciales.
- Un backup no es confiable hasta completar un restore drill aislado.
- HTTP 2xx, PUBACK, `sent` y write serial no prueban ejecución física.
- No usar una bomba, cámara, Jetson o Arduino real como smoke test de seguridad.

## 2. Inventario mínimo de secretos — nombres, no valores

| Frontera | Material | Ubicación objetivo | Rotación/revocación |
|---|---|---|---|
| Web runtime | `APP_KEY`, DB/SMTP/provider credentials | secret store/mount del servidor | administrador Web/infra |
| Sesión humana | access/refresh tokens y familias | hashes server-side; Keystore en Mobile | logout/revoke family; reautenticar |
| Core/Web DB | usuarios separados app/migration/backup | MariaDB privada + secret store | DBA; revocar usuario anterior |
| MQTT | CA, certificado y private key por cliente | PKI/secret store; key nunca en Git | revocar certificado/ACL y reemitir |
| Edge API | bearer de dispositivo por archivo | Jetson owner-only `0600` | revocar servidor, instalar reemplazo, reiniciar |
| Edge local | SQLite y state dir | Jetson `0600`/`0700` | no es credencial; proteger/aislar |
| Desktop local | DB password y admin access code | entorno/config local no versionado | operador Desktop/DBA |

Cambiar `APP_KEY` invalida datos cifrados/cookies que dependan de ella; requiere
plan de transición, backup y ventana autorizada. Nunca se rota improvisadamente.

## 3. Respuesta a incidentes

1. Registrar quién detectó, entorno, ventana UTC, componente, identidad durable
   (`request_id`, `command_uuid`, `event_uuid` o `boot_id`/secuencia) y síntoma.
2. No adjuntar payloads completos ni secretos. Conservar logs redactados,
   versión/hash y estado de health.
3. Contener el alcance mínimo: revocar sesión/certificado afectado, aislar el
   servicio del proxy/broker o bloquear la identidad. No apagar evidencia sin
   necesidad.
4. Para riesgo físico, detener nuevas órdenes desde la capa autorizada y seguir
   el procedimiento eléctrico/HIL; no inferir que `sent` apagó un actuador.
5. Determinar si existe exposición, modificación o pérdida; identificar desde
   cuándo y qué identidades/sitios se vieron afectados.
6. Recuperar desde artefacto/backup verificado, rotar material comprometido y
   ejecutar pruebas negativas antes de restablecer tráfico por etapas.
7. Documentar timeline, impacto, causa, controles fallidos, RPO/RTO observado y
   acciones preventivas. Cerrar solo tras confirmar revocación y monitoreo.

## 4. Rotación segura por frontera

### Sesiones humanas

Revocar la familia de refresh tokens comprometida, invalidar access tokens
relacionados y exigir login. Un reuse de refresh ya revoca su familia. No se
modifica una contraseña desde DB ni se envía por correo/chat.

### Identidad Edge API y MQTT

1. Crear identidad reemplazo de mínimo privilegio fuera de Git.
2. Mantener un solapamiento corto solo si el procedimiento aprobado lo exige.
3. Instalar bearer/key con owner `0600`; el state dir debe ser `0700`.
4. Verificar HTTPS hostname/CA y MQTT mTLS/ACL sin publicar comandos físicos.
5. Revocar material anterior y comprobar que falla autenticación.
6. Registrar fingerprint/serial público, owner, fecha y resultado; nunca la key.

### DB y proveedores

Crear credencial nueva, actualizar el secret store, reiniciar/reload controlado,
comprobar health y revocar la anterior. Aplicación, migrations y backup deben
seguir siendo identidades distintas. MariaDB `3306` nunca se publica.

## 5. Backup y restore drill

### Cobertura

- esquemas MariaDB Web y Core con sus versiones;
- persistencia/ACL/config no secreta del broker;
- archivos de aplicación estrictamente necesarios;
- manifiesto con timestamp UTC, versión/digest, checksum y tamaño.

SQLite Edge es una cola/journal local, no reemplaza la autoridad central. Su
respaldo requiere detener o snapshot consistente y conservar permisos; no se
restaura sobre una sesión física activa sin reconciliación explícita.

### Drill aislado

1. Seleccionar una copia y verificar checksum antes de restaurar.
2. Crear DB/red temporal sin ruta a producción, broker o hardware.
3. Restaurar ambos esquemas y validar schema versions, constraints e integridad.
4. Arrancar una API aislada con transportes externos deshabilitados.
5. Probar autenticación/autorización, lecturas y reconciliación idempotente; no
   publicar commands, dosing, MQTT ni notificaciones.
6. Medir tiempo y pérdida máxima observada; guardar evidencia no sensible.
7. Eliminar únicamente el entorno temporal identificado al finalizar.

RPO, RTO, retención y destino cifrado definitivo permanecen **PROPOSED** hasta
que la universidad confirme su política.

## 6. Evidencia requerida antes de producción

| Control | Evidencia mínima | Estado actual |
|---|---|---|
| API auth/authz/rate limit | suites negativas + CI | publicado; CI Web/ecosistema verde |
| HTTPS/cookies/headers | preflight productivo y scan de respuesta | local; servidor pendiente |
| MQTT mTLS/ACL | harness + rechazo de identidad/topic | harness efímero; broker pendiente |
| Edge permissions | test Linux de `0700`/`0600` y rechazo inseguro | CI Linux verde; Jetson pendiente |
| Mobile transport/session | tests, lint, assemble y network policy | CI Mobile/ecosistema verde |
| Dependencias | audits de locks y revisión de updates | Web 0; Desktop/Mobile parcial y vigilado por Dependabot |
| Backup/restore | manifiesto, checksum y drill medido | pendiente de infraestructura |
| Revocación | credencial anterior rechazada | pendiente de infraestructura |
| Incidente | tabletop con timeline/owner/escalamiento | pendiente |

## 7. Gates y handoff manual

Antes de servidor o Jetson reales se entrega al usuario una guía con preflight,
comandos, resultado esperado y rollback. Se detiene para autorización antes de
usar accesos, instalar servicios, inyectar secretos, desplegar, flashear o
energizar hardware. `DEPLOYMENT_READINESS.md` define cuándo ocurren esas
ventanas; `SECURITY_THREAT_MODEL.md` conserva los riesgos residuales.
