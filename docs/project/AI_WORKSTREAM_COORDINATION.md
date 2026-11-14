# HydroBox — coordinación entre integración e IA

Referencia inicial: **14 de noviembre de 2026**. Acuerdo operativo solicitado por
el propietario para dos colaboradores en equipos, cuentas y ramas independientes.
Este archivo separa responsabilidades; no declara una integración IA terminada.

## Dos frentes y dos continuidades

| Frente | Responsable | Continuidad que mantiene | Alcance |
| --- | --- | --- | --- |
| Integración/piloto | Manuel y su sesión de desarrollo | `docs/project/CURRENT_STATE.md`, `ROADMAP.md`, `DECISIONS.md` y matriz de #27 | Desktop/offline, Core, cámara, firmware/Nano, hardware/HIL y después paridad Web/Mobile A19–A21. |
| IA/visión | Colaborador y su propia sesión | `docs/ai/CURRENT_STATE_AI.md`, `BACKLOG_AI.md`, `DECISIONS_AI.md`, `CHANGELOG_AI.md`, `INTEGRATION_REQUESTS.md` en Desktop | Objetivo visual, datos, etiquetas, experimentos, entrenamiento y evaluación; prototipo con archivos autorizados. Integración productiva solo tras acordar contratos. |

La issue [#27](https://github.com/Valenciaadev/HydroponicSystem/issues/27)
continúa asignada al frente integración. IA no debe tomar sus pendientes por leer
un «continúa» histórico en AGENTS/CURRENT_STATE. Integración no debe ejecutar
tareas AI-xxx del colaborador sin un traspaso explícito. Si cambia el responsable,
registrar quién entrega, quién recibe, alcance, commit y decisión del propietario.

Este es el documento canónico de coordinación del ecosistema. Web/Mobile enlazan
esta referencia; no mantener tres acuerdos contradictorios. Es una instantánea
versionada: un archivo en una rama no comunica cambios automáticamente a otra.

## Ramas y workspace

Mantener tres clones hermanos `Desktop/`, `Web/`, `Mobile/`, cada uno con su Git.
El colaborador usa otro directorio/equipo; no comparte nuestro working tree,
`.venv`, bases, `.env`, datos persistentes ni configuración de Codex.

| Repo | Integración actual, reservada | Rama IA propuesta |
| --- | --- | --- |
| Desktop / HydroponicSystem | `feature/db-v2` | `feature/ia-vision` |
| Web / HydroBoxWeb | `feature-valencia` | `feature/ia-vision` |
| Mobile / HydroBox | `feature-valencia` | `feature/ia-vision` |

La rama IA es una propuesta de nombre; comprobar su existencia y el SHA base
antes de crearla. El paquete no crea ramas ni transmite autorizaciones del otro
colaborador. Push ordinario a las ramas IA requiere confirmación inicial del
responsable; después puede continuar sin pedir permiso por cada push cubierto.
No push a ramas de integración/main, force, tags, merge o despliegue por herencia.

## Superficies de trabajo iniciales

- IA: `Desktop/experiments/vision/` y `Desktop/docs/ai/` en su rama. Son espacios
  reservados para prototipos/documentación; no una decisión sobre el runtime de
  producción. Los paths pueden acordarse de nuevo antes de empezar a escribir.
- Web/Mobile: inicialmente `docs/ai/` para propuestas de consumo y UI; no añadir
  una pantalla, dependencia o endpoint de producción solo para preparar el entorno.
- Integración: conserva `edge/`, `firmware/`, `database/`, `protocol/`, cámaras,
  servicios de dominio, login, recuperación, automatizaciones y reglas vigentes.
- AI puede leer esas superficies. Para modificarlas propone primero una unidad
  acotada; el propietario acuerda responsable/archivos/contrato y orden de cambios.
- Un bug compartido se registra con reproducción y propietario. Evitar que ambos
  lo corrijan en paralelo. Usar staging selectivo y preservar cambios ajenos.

## Arquitectura que se conserva

Solo tres repositorios principales. Laravel Web/API es el backend central HTTPS;
MariaDB Core 12 contiene el dominio y Laravel conserva `web_` y sus excepciones.
Edge es el dueño de SQLite 16, sincronización, autoridad y operación autónoma.
Desktop es una interfaz; Mobile/Web son clientes. Arduino ejecuta el protocolo
físico. Las reglas inteligentes actuales son deterministas, no redes neuronales.

El proceso de cámara es el propietario de la captura USB. No abrir la misma
cámara con `cv2.VideoCapture`, crear otra captura/servicio o bloquear su loop para
inferir. Usar archivos de prueba al principio. Muestreo y entrega de frames a IA
necesitan contrato: formato/color, origen, reloj, límites, permisos, backpressure,
aislamiento de fallos y limpieza. El vídeo codificado actual no es un tensor RGB.

La inferencia inicial produce observaciones/recomendaciones. Nunca escribe en
MariaDB/SQLite ni envía serial/GPIO/MQTT u órdenes a bombas directamente. Cualquier
control futuro conserva autorización, seguridad y evidencia existentes. No usar
eventos Sync cerrados o medidas de sensores para esconder un payload de IA.

## Estado de referencia, no estado remoto consultado hoy

Código base verificado antes de este acuerdo:

| Repo | Commit de código/documentación anterior |
| --- | --- |
| Desktop | `cd820e6fa9bb0907c407acbcca479abe76ba2738` |
| Web | `3782797aed4d39c3032e63dc0fc5f7163f6e3dab` |
| Mobile | `a4d2b7dfb998b5676b180a2cb9aa13456eaa0b8d` |

CI Desktop de `cd820e6`: [43249776504](https://github.com/Valenciaadev/HydroponicSystem/actions/runs/43249776504),
SUCCESS consultado el 14 de noviembre. No equivale a piloto ni a despliegue.
El manifiesto del paquete registra además los commits documentales de entrega.

Preparados: API/clientes, Core 12, SQLite 16/outbox/retención, motores de reglas y
calendarios, cámara nativa y recuperación. La aceptación operativa no está completa.
La cámara en recuperación fue confirmada estable; login normal conserva cortes.
Corrección TLS `0b064f4` publicada/probada, no instalada en el último checkpoint.
Home offline habitual está publicada como candidata, no instalada; permanece
la tabla provisional. Firmware Nano `5513840` compilado y probado, pines sin
asignar y arranque bloqueado; chip, drivers restantes, calibración y HIL pendientes.

Servidor privado preparado con Laravel/MariaDB y acceso HTTPS privado; no implica
Internet público, MQTT físico o vídeo Web/Mobile operativos. Último perfil Edge
instalado mantiene serial/MQTT/transporte central deshabilitados. Jetson indicada
apagada por el dueño: no intentar SSH ni asumir disponibilidad. No se inspeccionó
producción para elaborar este paquete. Consultar CURRENT_STATE para historial y
pedir una validación nueva antes de cualquier prueba real.

## Cómo coordinar un cambio compartido

1. Publicar una propuesta `AI-INT-xxx` en `docs/ai/INTEGRATION_REQUESTS.md` de la
   rama IA: objetivo, repo/archivos, base SHA, contrato propuesto, compatibilidad,
   datos/privacidad, pruebas, coste de recursos, rollback y responsable solicitado.
2. Compartir rama/commit o PR y el Markdown con el otro responsable. El revisor
   obtiene ese commit mediante fetch autorizado/lectura; no hace pull/merge ciego
   ni cambia el working tree activo para leerlo (`git show <sha>:<ruta>` sirve).
3. El propietario resuelve el reparto. Registrar aceptación concreta y fuente de
   esa decisión. «Propuesto» no significa «aprobado» por estar escrito en un MD.
4. Si cambia un contrato, preparar primero proveedor/versionado/fixtures, luego
   consumidores. Acordar la unidad y no actualizar espejos incompatibles a medias.
5. Cada frente publica su trabajo propio con evidencia y contexto. Revisar los
   SHA de ambos antes de integrar. Merge/despliegue siguen su autorización propia.

Separar commit base del experimento, último commit de integración revisado y
commit aprobado para integración. No cambiar el baseline por ver un HEAD nuevo.
La igualdad de ramas remotas no prueba igualdad de instalaciones.

## Flujo continuo y guardado

Auditar → diseñar → implementar → probar → revisar diff → commit → checkpoint →
push autorizado → confirmar SHA/CI → seguir con el siguiente AI-xxx propio.
Guardar antes de cada push y después del resultado; el checkpoint posterior se
incluye en la próxima unidad normal, sin un bucle de pushes documentales.
Actualizar después de una unidad significativa y antes de tareas largas.

Ante interrupción, inspeccionar Git/procesos/artefactos/CI antes de repetir.
Ante «para», cerrar la operación propia de forma segura, guardar y detenerse.
Mantener reserva del 10% de cuota de cinco horas o semana si esa sesión tiene
una lectura fiable; no inferir cuotas de la otra cuenta ni del contexto del chat.
Si no hay consulta disponible, documentarlo y pedir cómo proceder; no inventar
porcentajes o prometer vigilancia exacta. No usar resets/cambiar cuenta para seguir.

## Herramientas y límites de la entrega

Los repos contienen scripts, locks y tests; el paquete contiene instrucciones y
plantillas. No incluye credenciales, cuentas, configuración personal de Codex,
claves SSH/Tailscale, bases, datos de cultivo, pesos ni dependencias instaladas.
No es necesario instalar skills/plugins de este equipo para comenzar con Git,
archivos Markdown y el entorno aislado del prototipo. Elegir framework/YOLO y
licencias requiere evidencia del objetivo/dataset/target; aún no están fijados.

Leer también [handoff técnico IA](AI_INTEGRATION_HANDOFF.md). Las decisiones del
runtime de producción, nuevos contratos/migraciones y el acceso a hardware se
acuerdan antes de aplicarlos; no quedan autorizados por trabajar en otra rama.
