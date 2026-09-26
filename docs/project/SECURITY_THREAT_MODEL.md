# HydroBox — Threat model y plan de hardening HD-017

Actualizado: **2026-09-26**

Estado: **IMPLEMENTADO / VERIFICADO / PUBLICADO; OPERACIÓN REAL GATED**.

Este documento describe el baseline de seguridad verificable del ecosistema. No
autoriza deployment, secretos reales, acceso a hardware ni cambios incompatibles
de contratos. Los valores sensibles se representan siempre como `<secret>`.

## Alcance y objetivos

HD-017 cubre Desktop/Core, Web/API, Mobile, Edge, MQTT, protocolo físico,
persistencia, paquetes, CI y operación futura. Los objetivos son:

- autenticar actores humanos y dispositivos por fronteras separadas;
- aplicar autorización y mínimo privilegio antes de leer o mutar dominio;
- cifrar y autenticar todo salto de red productivo;
- impedir que datos, logs, backups o artefactos publiquen secretos;
- limitar abuso, replay, duplicados y agotamiento de recursos;
- conservar evidencia durable sin equiparar envío, ACK humano y ACK físico;
- fallar cerrado ante configuración productiva insegura;
- producir pruebas negativas, runbooks y riesgos residuales explícitos.

## Activos

| Activo | Propietario lógico | Impacto principal |
|---|---|---|
| Identidades, roles, sesiones y refresh tokens | Web/API | Acceso no autorizado al ecosistema |
| Comandos, dosing y Automation | Core/API/Edge | Activación física indebida o pérdida de control |
| Telemetría, alertas, ACK y trazabilidad | Core/Edge | Decisiones erróneas o evidencia falsificada |
| Credenciales DB, MQTT, API y certificados | Operación | Compromiso lateral o suplantación |
| MariaDB Core, DB Web y SQLite Edge | Cada runtime | Pérdida, corrupción o exposición de datos |
| Firmware, protocolo, calibración y pinout | Edge/Firmware | Riesgo físico; permanece hardware-gated |
| Cámara e imágenes | Edge/cámara | Privacidad y exposición remota |
| Paquetes, locks, CI y releases | Cada repo | Ataque de supply chain |
| Logs, backups y diagnósticos | Operación | Fuga de secretos o pérdida de recuperación |

## Actores

- **Administrator / Operator / Viewer:** humanos autenticados con permisos
  distintos; ningún rol implica acceso directo a DB o broker.
- **Edge device:** identidad de máquina separada de usuarios humanos.
- **Arduino:** peer físico autenticado por sesión/protocolo local, no usuario API.
- **Servicios universitarios:** reverse proxy, Web/API, MariaDB, MQTT, backup y
  observabilidad; aún **PLANNED / DEPLOYMENT GATED**.
- **Atacante de red, cliente comprometido, usuario abusivo o dependencia
  comprometida:** actores hostiles considerados explícitamente.

## Trust boundaries

```mermaid
flowchart LR
    H[Human clients] -->|HTTPS + bearer/session| API[Web / API]
    API -->|DB private + least privilege| DB[(MariaDB)]
    API -->|MQTT mTLS + ACL| MQ[Broker]
    MQ -->|MQTT mTLS + exact topics| E[Edge]
    E -->|Serial v1 + session + CRC| A[Arduino]
    E -->|local private store| S[(SQLite)]
    E -. isolated process .-> C[Camera]
    CI[CI / package inputs] -->|verified locks and review| R[Artifacts]
```

Cada flecha es una frontera de confianza. HTTPS, MQTT, DB y serial no comparten
credenciales ni convierten automáticamente una confirmación de transporte en
evidencia de ejecución.

## Controles confirmados

- API v1 usa tokens cortos, refresh rotatorio hasheado y revocación por familia;
  aplica membresía por sitio, rol y scopes.
- Mobile exige URL HTTPS, cifra tokens con Android Keystore y excluye sesión/DB
  de backup y transferencia.
- Edge productivo exige HTTPS validado y MQTT mTLS, topics exactos, QoS 1,
  persistencia antes de ACK y logs redactados.
- Protocolo v1 usa sesión, `boot_id`, CRC, IDs idempotentes y ACK por etapas.
- Desktop usa bcrypt, comparación constante para access code y logging con
  redacción defensiva.
- Core separa desired/reported, envío/ACK, ACK humano/ACK físico y conserva
  identidades durables.
- Web no registra por defecto `/api/*` legacy ni `chatify/api/*`; conserva
  opt-ins explícitos de rollback y mantiene `/api/v1` y Chatify Web autenticado.
- Los repos versionan locks; `.env`, credenciales y configuración local están
  excluidos. La búsqueda de auditoría no encontró una credencial real versionada.

## Registro de riesgos

| ID | Severidad | Hallazgo / amenaza | Estado y tratamiento |
|---|---|---|---|
| SEC-001 | Critical | Rutas Web legacy `/api/*` permiten lectura, login y mutaciones sin auth moderna. | **MITIGATED / PUBLISHED.** `DEC-073`/Web `0a36aa3`: no se registran por defecto; opt-in temporal conserva rollback. Eliminación definitiva espera evidencia de cero uso. |
| SEC-002 | Critical | Chatify cargaba rutas API con middleware `api` solamente. | **MITIGATED / PUBLISHED.** Web `0a36aa3`: API separada default-off; `/chatify` conserva auth/active/verified/restricciones y pruebas. |
| SEC-003 | High | `/notificaciones` y `/traducir` estaban fuera del grupo autenticado; traducción no acotaba volumen. | **MITIGATED / PUBLISHED.** Web `56e40c0`: auth/active/verified, 30/min y validación acotada; CI Web y ecosistema verdes. |
| SEC-004 | High | API v1 limitaba auth, pero no lecturas, mutaciones físicas ni lotes Edge según la política aceptada. | **MITIGATED / PUBLISHED.** Web `56e40c0`: buckets 120/30/10/60 por riesgo y pruebas negativas; CI Web y ecosistema verdes. |
| SEC-005 | High | Faltaban guard productivo y headers Web para HTTPS/cookies/debug/DB/MQTT. | **MITIGATED / PUBLISHED.** Web `56e40c0`: bootstrap fail-closed y headers defensivos; deployment real sigue gated. |
| SEC-006 | High | Edge validaba presencia de credenciales, pero no permisos POSIX de key/token/store. | **MITIGATED / PUBLISHED.** Desktop `5569b23`: producción exige owner-only, rechaza symlinks y protege SQLite/sidecars; CI Linux/ecosistema verde. Jetson real sigue gated. |
| SEC-007 | Medium | Mobile exigía HTTPS en código, pero Android no prohibía cleartext a nivel de plataforma. | **MITIGATED / PUBLISHED.** Mobile `3f64c67`: `usesCleartextTraffic=false` y prueba; CI Mobile/ecosistema verde. |
| SEC-008 | Medium | No había CI Web; acciones no estaban inmovilizadas por SHA y Dependabot security alerts estaba deshabilitado. | **PARTIAL / MITIGATED.** CI/audits, SHA pins y Dependabot están publicados y verdes en los tres repos; falta habilitar security alerts manualmente y atender el aviso de actions con runtime Node 20. |
| SEC-009 | Medium | Login Desktop no limitaba intentos y rutas de auth exponían texto de excepción. | **MITIGATED / PUBLISHED.** Desktop `5569b23`: límite 5/5 min, bloqueo 15 min, IDs hasheados y eventos redactados; pruebas pasan. |
| SEC-010 | High | Cámara transicional expone ownership Desktop y Web conserva URL HTTP fija al MJPEG legacy; una implementación futura podría filtrar stream/tokens o retener media. | **AUDITED / DESIGN GATED BY HD-018.** `CAMERA_STREAMING_DESIGN.md` exige proceso aislado, auth/site scope, sesión efímera, media cifrada, límites y cero retención por defecto. Transporte/roles esperan decisión; no abrir puertos ni cámara real. |
| SEC-011 | High | Backups/restores y rotación/revocación no tienen evidencia operativa desplegada. | **DOCUMENTED / DEPLOYMENT GATED.** `SECURITY_OPERATIONS.md` y el runbook Web fijan procedimiento y evidencia; el primer drill real sigue pendiente. |
| SEC-012 | Medium | Dependencias Desktop antiguas requieren una matriz de compatibilidad; Mobile/Gradle necesita audit en CI. | **PARTIAL.** Web Composer/npm reportan 0; Desktop `pip check` pasa y Dependabot queda configurado. Vulnerability scan Desktop/Mobile y upgrades probados siguen pendientes. |

## Abuse cases y criterios negativos

1. Un cliente anónimo no puede obtener notificaciones, traducir contenido,
   consultar Chatify API ni mutar dominio.
2. Un Viewer o token sin scope no puede crear comandos, dosing, ACK o reglas.
3. Un atacante no puede reutilizar un refresh token rotado sin revocar su familia.
4. Un request repetido con la misma idempotency key converge; una colisión con
   payload distinto falla.
5. Una orden expirada, no autorizada o dirigida a otro sitio/dispositivo no
   llega al Edge.
6. PUBACK, HTTP 2xx o write serial no se promocionan a ACK físico.
7. Edge no inicia producción con transporte fake, TLS incompleto, secreto
   legible por terceros o estado incompatible.
8. Mobile no acepta HTTP ni restaura tokens/sesión desde backup.
9. Logs, diagnósticos, exceptions y CI no muestran tokens, passwords, headers,
   payloads sensibles ni claves privadas.
10. Configuración productiva con debug, URL no HTTPS, cookies débiles o DB/MQTT
    inseguros falla antes de servir tráfico.

## Plan de implementación verificable

### Slice A — Web/API

- autenticar y limitar utilities Web;
- aplicar rate limits v1 por clase de riesgo;
- agregar security headers y validación productiva fail-closed;
- **COMPLETADO / PUBLICADO:** proteger/deshabilitar Chatify API y demostrar que
  Chatify Web autenticado permanece activo;
- crear CI con tests, formato, build y audits de locks;
- **COMPLETADO / PUBLICADO:** resolver SEC-001 mediante gate aceptado default-off
  sin eliminar todavía el rollback WB-006.

### Slice B — Edge/Desktop

- validar permisos de secretos y estado Edge en producción;
- proteger intentos de login Desktop y redactar fallos;
- cubrir configuración insegura, replay, expiración y denegaciones con tests.

### Slice C — Mobile y supply chain

- bloquear cleartext en Android y verificar manifest;
- actualizar acciones soportadas y añadir configuración Dependabot por ecosistema;
- documentar hashes/locks, revisión de upgrades y alertas que requieren owner.

### Slice D — Operación y cierre

- runbook de incidentes, revocación, rotación, backup/restore y evidencia;
- matriz final control→test→estado→owner;
- registrar riesgos residuales y los gates de infraestructura real;
- no marcar HD-017 completa mientras exista una exposición Critical sin
  mitigación aceptada o aceptación explícita del riesgo.

## Ownership

| Superficie | Owner de implementación | Owner de operación futura |
|---|---|---|
| Web/API/auth | Repo Web | Administrador servidor universidad |
| Core/DB/backup | Repo Desktop + Web adapters | DBA/infraestructura universidad |
| MQTT/PKI/ACL | Web + Edge | Administrador broker/PKI |
| Edge/SQLite/serial | Repo Desktop `edge/` | Operador Jetson |
| Mobile/session | Repo Mobile | Equipo Mobile / release owner |
| Arduino/cámara | Firmware/Edge | Responsable hardware; gated |
| CI/dependencias/releases | Cada repo | Maintainers de cada repo |

## Condición de cierre

HD-017 solo puede cerrarse cuando cada fila del registro tenga mitigación
probada, riesgo residual aceptado explícitamente o un gate documentado que
impida exposición. CI local no sustituye validación de TLS/ACL/backup en la
infraestructura real; esa evidencia se obtendrá durante deployment autorizado.
