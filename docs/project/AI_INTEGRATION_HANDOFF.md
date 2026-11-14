# HydroBox: punto de partida para visión artificial / YOLO

**Complemento 14 de noviembre de 2026:** el reparto de tareas, ramas propias,
documentos AI separados y solicitudes de integración se define en
[AI_WORKSTREAM_COORDINATION](AI_WORKSTREAM_COORDINATION.md). Esa referencia
actualiza el corte operativo de abajo: recuperación de cámara aceptada estable,
login normal con cortes pendientes; candidato Nano compilado sin cableado ni
carga autorizados. No se inspeccionó la instalación real para esta actualización.

Referencia: **10 de noviembre de 2026**. El propietario inicia colaboración en
machine learning, redes convolucionales y YOLO. Este documento describe el
código existente y propone cómo preparar esa colaboración. **No define un
contrato aprobado de IA ni declara un modelo integrado.**

## Qué puede comenzar ahora

Investigación, selección/etiquetado de dataset, entrenamiento, evaluación y
prototipo de inferencia con imágenes o vídeos de prueba pueden avanzar en
paralelo. La integración de producción sigue necesitando contrato, datos
confiables, compatibilidad y aceptación. Esto no cierra #27 ni adelanta A19–A21
respecto al bloque Desktop/offline.

Las Smart Rules existentes son umbrales deterministas con hysteresis, debounce,
cooldown y autoridad; no son ML ni deben reemplazarse incidentalmente por YOLO.
Una detección visual tampoco demuestra por sí sola enfermedad, carencia o
necesidad de dosificación: las clases y el uso agronómico deben validarse.

## Repositorios y responsabilidades verificadas

| Repositorio / rama de integración | Código para revisar | Responsabilidad |
| --- | --- | --- |
| [Desktop / feature/db-v2](https://github.com/Valenciaadev/HydroponicSystem/tree/feature/db-v2) | `edge/src/hydrobox_edge/`, `services/`, `views/`, `database/`, `protocol/` | UI local, Edge autónomo, captura, Core SQL y contratos físicos. |
| [Web / feature-valencia](https://github.com/Luisgabrielmancillas/HydroBoxWeb/tree/feature-valencia) | `app/`, `routes/api.php`, `docs/api/openapi.json`, `docs/sync/` | Identidad/API central, datos y presentación Web. |
| [Android / feature-valencia](https://github.com/Alexis-Dev3loper/HydroBox/tree/feature-valencia) | `app/src/main/java/com/hydrobox/app/`, `docs/api/v1/` | Cliente HTTPS, cache de lectura y presentación móvil. |

Crear una rama propia desde el commit coordinado. `main`, el HEAD de integración
y las instalaciones pueden diferir. Leer AGENTS y README de cada repo antes de
modificarlo; consultar [CURRENT_STATE](CURRENT_STATE.md) para la continuidad real.

## Límites existentes que hay que conservar

1. **Captura con un propietario.** El proceso de cámara Jetson abre el USB;
   Desktop consume vídeo autorizado. Revisar
   [ports](../../edge/src/hydrobox_edge/camera/ports.py),
   [composición](../../edge/src/hydrobox_edge/camera/composition.py),
   [runtime](../../edge/src/hydrobox_edge/camera/runtime.py) y
   [captura GStreamer](../../edge/src/hydrobox_edge/camera/gstreamer_capture.py).
   No hay un port de IA listo para conectar: sus interfaces existentes no se
   consideran permiso para crear otro consumidor sin contrato/autorización.
2. **Frames codificados no son tensores.** El recorrido actual entrega vídeo
   codificado para reproducción. Conversión de color, decodificación, muestreo,
   cola y descarte para inferencia necesitan un adapter explícito; no bloquear
   el loop de cámara ni asumir dimensiones, formato RGB o un reloj nuevo.
3. **Identidad separada.** Web autentica personas y Edge como principales
   distintos. La sesión normal y la recuperación local no se suplantan entre sí.
   No compartir contraseñas, APP_KEY, tokens humanos o SQLite privada con ML.
4. **Persistencia con propietario.** Core MariaDB 12 pertenece a `database/`;
   Laravel tiene tablas `web_` y excepciones explícitas. SQLite Edge 16 tiene su
   owner y outbox. No escribir directamente en esas bases desde un prototipo.
5. **Control físico protegido.** Inferencia inicial produce observaciones o
   recomendaciones. Cualquier control futuro pasaría por servicios de dominio,
   permisos y autoridad existentes; nunca serial, GPIO o MQTT directo del modelo.

## Estado del hardware y de los medios

Jetson comprobada: Python 3.10.12/aarch64, glibc 2.35, L4T R36.4.7,
GStreamer 1.20.3. Hay cámara USB y visor nativo instalados. Continúan abiertos
los cortes periódicos del LED/captura y la recuperación de permisos al arrancar.
No usar esa instalación como baseline estable de rendimiento sin resolverlos.

La publicación Web/Mobile por relay WebRTC todavía no tiene aceptación real;
los contratos/clientes preparados no son un stream disponible para entrenamiento.
No añadir exposición pública, TURN, puertos o grabación automática por este trabajo.

No se ha fijado versión YOLO, framework, formato de pesos, CUDA/TensorRT de
inferencia ni ubicación final del proceso. Antes de elegirlos hay que comprobar
el stack instalado y consumo de CPU/GPU/RAM junto con cámara y Edge. No actualizar
paquetes de JetPack, NumPy, Qt ni SDK de cámara para satisfacer un instalador ML.

## Contrato por acordar antes de integrar (propuesta, no API existente)

| Tema | Decisión necesaria |
| --- | --- |
| Objetivo | Qué detectamos, taxonomía de clases y límites de las conclusiones. |
| Entrada | Imágenes/vídeo autorizados, cámara/sitio, instante UTC original, dimensiones y procedencia. |
| Resultado | Identidad idempotente, versión/hash del modelo, clase, puntuación, coordenadas y su sistema de referencia. |
| Estados | Distinguir sin detecciones, no evaluado, entrada caducada, modelo no disponible y error. |
| Transporte | Canal de frames y entrega de observaciones; versionado/autorización antes de crear endpoint o evento Sync. |
| Offline | Qué conservar/reintentar, límites de disco, retención y deduplicación; no purgar pendientes por conveniencia. |
| UI | Qué necesita ver cada rol; mostrar fecha/modelo/procedencia, no presentar una imagen antigua como live. |
| Privacidad | Permisos para dataset, etiquetas, almacenamiento y uso de imágenes; sin grabación por defecto. |

Estos campos son una lista de diseño, no un JSON que hoy acepte `/api/v1`.
No reutilizar `measurement` o eventos Sync cerrados para meter detecciones
incompatibles; tampoco convertir un endpoint de cámara en una API de resultados.

## Entrega sugerida del primer prototipo

- Dataset documentado, con permisos/procedencia, clases, criterio de anotación y
  separación de entrenamiento/validación/prueba que evite fuga entre tomas del
  mismo cultivo o secuencia.
- Código reproducible en entorno aislado, versiones y hashes del modelo;
  inferencia con archivos de prueba, sin necesitar credenciales ni hardware real.
- Resultados medidos: precisión por clase, errores, latencia, memoria y efecto
  de iluminación/distancia/oclusiones. No prometer FPS sin medir en el target.
- Ejemplos de salida propuestos y un caso vacío/error, para acordar el contrato
  con Web, Edge y las tres interfaces antes de implementar persistencia.
- Plan para fallo/desconexión/modelo ausente sin detener cámara o cultivo,
  límites de carga/cola y rollback sin modificar la instalación actual.

Pesos y datasets grandes deben distribuirse mediante un almacenamiento de
artefactos acordado con hashes/licencias, no subirse al repositorio por defecto.
La documentación de integración puede prepararse desde ahora; nuevas
migraciones, contratos, dependencias de plataforma y despliegues se revisarán
cuando exista una propuesta concreta.
