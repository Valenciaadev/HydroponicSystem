# HydroBox — Operación local de Sync / Offline v1

Actualizado: **2026-09-15**.

## Alcance actual

Sync v1 está implementado y validado localmente entre Edge y el backend Laravel.
Edge conserva outbox, retry, receipts y cursor en SQLite; Web conserva batches,
eventos aceptados y receipts en Core v5. MQTT y catch-up HTTPS convergen en el
mismo inbox Edge. Esto no acredita deployment, PKI, credenciales, DNS ni
infraestructura universitaria.

El harness cross-repo usa una aplicación Laravel real y SQLite en memoria a
través de un bridge por stdin. No abre listeners, no usa red externa y no toca
MariaDB ni una DB persistente.

```powershell
.\scripts\verify-sync-v1-cross-repo.ps1 `
  -PythonPath <edge-python-3.10> `
  -PhpPath <php-8.2-or-newer>
```

## Estados y evidencia

- `outbox.status='pending'`: el hecho sigue retenido y puede reintentarse.
- `attempts`, `next_attempt_at` y `last_error_code`: estado durable del retry.
- `receipt_status='accepted|duplicate|rejected'`: resultado terminal por evento.
- `receipt_json`: receipt original completo; no se sobrescribe.
- `sync.commands.cursor.v1`: cursor catch-up durable, escrito solo después de
  persistir la página completa.
- `sync.catch_up.cursor_advanced`: entrada de journal sin payload de credenciales.

`accepted` y `duplicate` liberan el item. `rejected` también es terminal, pero
requiere diagnóstico/reconciliación; no se convierte en un evento nuevo ni se
reintenta automáticamente. Ningún receipt HTTP equivale a ACK físico.

## Health y logging

La conectividad `central_api` es supervisada. Además, el worker de upload:

- conserva detalle durable desde el primer fallo transitorio;
- cambia health a `DEGRADED / SYNC_RETRYING` al alcanzar 10 intentos;
- cambia health a `FAILED / SYNC_RETRY_ERROR` al alcanzar 100 intentos;
- vuelve a `ONLINE` después de un batch terminal exitoso;
- emite `sync.retry_threshold`, `sync.receipts_rejected` y `sync.recovered` sin
  tokens, bodies, certificados, paths ni identificadores de alta cardinalidad.

La configuración global de logging aplica redacción defensiva. No aumentar la
observabilidad registrando Authorization, payloads completos o material TLS.

## Diagnóstico y recuperación

1. Preservar el archivo SQLite Edge; no borrarlo para “desbloquear” un retry.
2. Revisar health y logs estructurados, después `attempts`, `next_attempt_at`,
   `last_error_code`, `receipt_status` y el código de `receipt_json`.
3. Para timeout, 408/425/5xx o desconexión, esperar el backoff durable. Un reinicio
   reutiliza el mismo batch/event UUID y no duplica proyecciones.
4. Para 429, respetar `Retry-After` acotado. No iniciar un loop manual.
5. Para 401/403, mantener el adapter fail-closed y corregir la identidad fuera
   de Git. No copiar tokens a logs o documentación.
6. Para 409 de batch, revisar identidad/idempotencia antes de reanudar.
7. Para receipt `rejected`, resolver su código estable. No editar SQLite ni
   regenerar UUIDs para ocultar el conflicto.
8. Confirmar que command `sent` siga separado de `acknowledged`, y que dosing no
   se complete sin `nutrient.applied` respaldado por evidencia física.

## Límites pendientes

- La retención mínima de 90 días se cumple conservadoramente: v1 no ejecuta
  pruning automático y conserva events/receipts indefinidamente. Un pruning
  acotado para controlar espacio se implementará en una unidad operacional
  posterior y nunca podrá borrar pendientes ni evidencia no reconciliada.
- Métricas, dashboards y alertas integrales pertenecen a HD-015/HD-016.
- Certificados, bootstrap/rotación del principal Edge, rate limiting y despliegue
  institucional siguen bajo seguridad/infraestructura y HARD GATE.
- No se validó hardware, serial real, calibración, Jetson ni HIL en esta fase.
