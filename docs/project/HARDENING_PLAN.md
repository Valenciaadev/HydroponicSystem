# Desktop Consolidation / Hardening — Audit y diseño

Actualizado: 2026-09-05

Estado: **7.0A AUDIT COMPLETA / 7.0B DESIGN COMPLETO / 7.1–7.6 IMPLEMENTADAS / 7.7 ACTUAL**

Este documento define el alcance técnico de la Fase 7. No cambia la arquitectura objetivo Edge/Arduino ni autoriza acciones sobre hardware real. El código y Git continúan siendo la fuente del estado implementado.

## 1. Baseline confirmado

- Rama: `feature/db-v2`.
- Baseline funcional Domain 7: `04b8eb3`.
- Checkpoint de continuidad: `5909fbc`.
- Core DB v2: 21 tablas, una vista, schema version 3.
- Validación aislada: fresh install, 22/22 tests SQL, limpieza y upgrade v2→v3 **OK**.
- Suite Python/DB: 31/31 **OK**.
- `pip check` y `compileall` con `.venv` Python 3.10.11: **OK**.
- Working tree previo a esta auditoría: únicamente los dos cambios temporales conocidos de `main.py`.

## 2. Mapa actual del Desktop

| Capa | Implementación real | Estado |
|---|---|---|
| Entry point/coordinación | `main.py` (967 líneas) | **TRANSITIONAL**: UI, sesión, lifecycle, safety, serial fallback y Automation timer en un módulo. |
| Configuración | `config/runtime.py`, `config/security.py`, variables cargadas también desde módulos DB | **NEEDS HARDENING**: carga `.env` repetida y orden-dependiente. |
| Persistencia | siete repositories DB v2 + `models/db_connection.py` | **IMPLEMENTED**, con factories/excepciones no uniformes. |
| Compatibilidad UI/telemetría | `models/database.py` (928 líneas) | **TRANSITIONAL**: adapters v2, transformación, filtros temporales y gráficas mezclados; conserva un connector legacy muerto. |
| Dominio | `services/` para commands, dosing y Automation | **IMPLEMENTED**, exports de paquete incompletos. |
| UI | PyQt Views | **IMPLEMENTED**, varias Views grandes y con acceso directo a repositories/adapters. |
| Hardware local | `models/hardware_thread.py` | **TRANSITIONAL / DEFERRED**: serial, PoolKit, GPIO, protocolo y calibración temporal. |
| DB | `database/` + verificadores aislados | **IMPLEMENTED / REPRODUCIBLE**. |
| Tests | SQL + 31 tests Python centrados en Domain 7 | **PARTIAL**: falta cobertura de Domains 1–6, configuración y lifecycle. |
| Operación | launchers Windows/Linux y Compose DEV | **PARTIAL**: documentación extensa desactualizada y defaults DEV mejorables. |

## 3. Hallazgos confirmados

### Alta prioridad — dentro de Hardening

1. `main.py` importa `config.runtime` antes de que otro módulo cargue `.env`. Por ello, ejecutar Python directamente puede ignorar `HYDROBOX_MODE`, cámara y hardware definidos solo en `.env`.
2. `models/database.py` declara una segunda configuración/conexión MariaDB con default `hydrophonic_sys`, pero ninguna ruta activa llama ese connector; el resto del módulo ya usa repositories v2.
3. `models/db_connection.py` conserva un `connect_db()` público cuyo default es legacy, aunque todos los repositories activos usan `connect_v2_db()`.
4. `.env.example` aún presenta `HYDROBOX_DB_NAME=hydrophonic_sys`, en contradicción con el Core canónico `hydrobox` y con el código repository real.
5. Compose contiene credenciales DEV fallback versionadas. No se detectó un `.env` real versionado, pero el arranque debería exigir configuración explícita para evitar usar defaults conocidos por accidente.
6. `models.repositories.__all__` omite `NutrientRepository` y `AutomationRepository`; `services.__init__` solo exporta `DosingService`.
7. No existe verificador único del Desktop que encadene compile/dependency checks, Core y suite Python/DB.
8. `README.md` supera 3,000 líneas y aún afirma transición DB v1, 17 tablas y defaults legacy. Su longitud y contradicciones impiden usarlo como guía operativa confiable.
9. No hay tests Python para configuración, seguridad, lifecycle de aplicación ni repositories de Domains 1–6 fuera de las pruebas SQL.
10. Una segunda instancia Desktop puede ejecutar la recuperación de Automation sobre una instancia ya activa; no existe exclusión de proceso documentada.

### Prioridad media — dentro de Hardening

1. Los repositories no comparten una política uniforme de `connection_factory` ni tipo de error cuando DB no está disponible.
2. `models/database.py` mezcla queries mediante adapters, contratos tuple legacy y construcción Matplotlib.
3. El manejo de errores usa ampliamente `print()` y `except Exception`; todavía no existe logging estructurado ni política uniforme para errores presentables al usuario.
4. Varias Views y repositories superan 700–1,200 líneas, dificultando pruebas y ownership.
5. Los módulos crean repositories globales al importarse; esto complica aislamiento y dependency injection.
6. No hay CI visible, configuración de linter/type checker ni reporte de cobertura.

### Diferido por frontera de fase o HARD GATE

- Mapeo serial, `ALL_OFF`, active-low, B1/B2/B3, puertos, GPIO, PoolKit y calibración: **DEFERRED TO EDGE/ARDUINO**. No cambiar comportamiento físico durante Hardening sin pruebas y diseño de hardware.
- ACK físico, `reported_state`, protocolo definitivo y ownership serial: **DEFERRED TO EDGE/ARDUINO**.
- Sync/outbox productor, API central, Web/Mobile y MQTT: fases posteriores.
- Upgrade de versiones pesadas PyQt/OpenCV/NumPy: requiere matriz de compatibilidad y no se hará como cambio incidental.
- Responsive/HiDPI: fase pospuesta específica.

## 4. Diseño de ejecución

### 7.1 — Runtime, secretos y frontera DB

- Cargar `.env` explícitamente desde una única frontera de configuración antes de evaluar runtime/security/DB.
- Fijar `hydrobox` como nombre canónico del Core; eliminar connector/default muerto a `hydrophonic_sys` sin tocar la DB legacy.
- Validar configuración no secreta (por ejemplo puerto) con errores claros y nunca registrar passwords.
- Eliminar fallbacks de credenciales Compose; exigir `.env.docker` explícito y mantener ejemplos sanitizados.
- Añadir tests aislados de configuración y conexión factory.

Criterio de aceptación: imports deterministas, `.env.example` canónico, ninguna ruta activa/default apunta a `hydrophonic_sys`, Compose rechaza configuración ausente, tests y verificadores existentes pasan.

### 7.2 — Paquetes y repositories testables

- Completar exports públicos de `models.repositories` y `services`.
- Uniformar dependency injection de conexión sin reescribir SQL ni cambiar contratos públicos.
- Añadir tests unitarios de apertura/fallo y smoke de repositories.

Criterio de aceptación: factories inyectables en todos los repositories y errores consistentes, sin cambios de schema.

### 7.3 — Lifecycle y exclusión de instancia

- Separar bootstrap/lifecycle verificable del bloque global de `main.py` cuando no interfiera con las dos líneas temporales del usuario.
- Impedir dos instancias Desktop concurrentes antes de ejecutar recuperación/timers.
- Probar startup/shutdown y guardas de hardware mediante mocks/offscreen; no activar hardware real.

Criterio de aceptación: segunda instancia rechazada de forma segura y lifecycle cubierto sin tocar protocolo físico.

### 7.4 — Compatibilidad de telemetría y presentación

- Retirar código DB muerto de `models/database.py`.
- Separar progresivamente adapters/transformaciones de gráficas, manteniendo los contratos consumidos por Views.
- Añadir tests para missing vs zero, UTC/local y filtros de periodos.

Criterio de aceptación: módulo de compatibilidad menor, sin regresión de UI ni cambios en tablas.

### 7.5 — Errores y logging

- Introducir configuración de logging central y reemplazar primero prints de infraestructura/dominio.
- Mantener mensajes UI concretos y evitar incluir secretos o detalles internos sensibles.
- No silenciar errores operativos importantes; conservar best-effort solo donde safety/cleanup lo exige.

Criterio de aceptación: errores de configuración/DB/Automation trazables y pruebas de rutas negativas.

### 7.6 — Verificación y documentación operativa

- Crear un verificador Desktop reproducible que ejecute checks rápidos y suites aisladas.
- Reescribir README como guía actual, corta y referenciada a `database/README.md` y `docs/project/`.
- Documentar setup Windows/Linux/Jetson sin afirmar empaquetado todavía inexistente.
- Registrar deuda restante y criterios del Baseline Freeze.

Criterio de aceptación: una instalación nueva puede configurarse y verificarse sin instrucciones legacy contradictorias.

### 7.7 — Regresión final de Hardening

- Ejecutar compile, dependency check, Core fresh/upgrade, tests Python/DB y smoke UI offscreen.
- Revisar Git y preservar exactamente los dos cambios temporales de `main.py`.
- Actualizar continuidad y declarar candidato a Desktop Baseline Freeze solo si no quedan fallos críticos abiertos.

## 5. Reglas durante la fase

- Commits pequeños por subfase; staging explícito y revisión completa.
- Nunca incluir los dos cambios temporales de `main.py` en commits de Hardening.
- No usar `hydrophonic_sys` ni la DB DEV persistente en pruebas destructivas.
- No leer, copiar ni versionar secretos reales.
- No cambiar schema SQL en Hardening salvo bug crítico demostrado y revisado como unidad separada.
- No tocar firmware, Edge legacy ni hardware físico.
