# Permisos de cámara compuestos en Core

Implementación opt-in del 2026-11-08. No se ha configurado ni iniciado en Jetson.
No añade protocolo, cuenta, migración, base de datos ni proceso al núcleo.

## Configuración explícita

`EdgeConfig.local_camera_auth` es None por defecto. Para habilitarla deben estar
definidos `HYDROBOX_EDGE_LOCAL_CAMERA_AUTH_SOCKET` y
`HYDROBOX_EDGE_LOCAL_CAMERA_SERVICE_UID`, además del endpoint y allowlist de
lectores locales ya existentes. La plantilla los deja vacíos.

El UID de servicio de cámara debe ser distinto de todos los lectores. Su
directorio de socket debe estar separado de lectura, administración y estado/DB
privados. Se valida sintaxis/rango/rutas sin acceder al filesystem. El arranque
verifica permisos reales mediante el endpoint existente; no crea ni repara los
directorios y no instala credenciales.

## Un mismo dueño y sesión

La composición pasa esa configuración y el site/device originales al
`LocalReadWorker` existente. Al abrir lectura después de un provisionamiento
válido construye `LocalCameraAuthority` sobre su MISMO `LocalRecoveryAccess` y
reloj. El servidor de lectura ofrece IPC3 explícito y mantiene IPC1/2 por conexión.
El socket auth1 acepta únicamente el UID de servicio de cámara, con capacidad
separada de las cuatro sesiones humanas.

Una instalación posterior mediante el canal administrativo usa el mismo callback
de arranque de lectura. La autoridad no aparece antes de instalar la credencial;
no se crea otra sesión ni se copia el token humano a la cámara. El ticket/lease
mantiene la referencia original: cerrar el humano revoca su permiso de cámara y
conserva otros lectores y la serial del cultivo.

## Fallos y cierre

Si el socket auth no puede arrancar, lectura y cultivo siguen operando y health
registra `LOCAL_CAMERA_AUTH_UNAVAILABLE`, sin texto del proveedor/rutas. Si no
arranca la lectura, cámara informa `LOCAL_CAMERA_READ_UNAVAILABLE`. No hay fallback
de identidad ni reparación automática de permisos. Un error permanente de
configuración requiere corregirla administrativamente y reiniciar el servicio;
no se resuelve pulsando Actualizar en Desktop.

La parada drena admin, auth de cámara y lectura, cierra la autoridad y espera las
operaciones de recuperación antes de liberar SQLite. Aunque un cierre falle, se
intenta drenar los demás y se informa fallo estático. Una cancelación durante el
arranque conserva esos dueños hasta terminar la limpieza. Una parada recibida
mientras arranca lectura no abre después el socket de cámara.

Esto es el cierre del proceso Core explícito. Cerrar Desktop o su sesión no
detiene Core, la captura o los espectadores Web/Mobile.

## Pruebas y trabajo restante

Se ejecutaron configuración pura, defaults, separación de roles/directorios,
estado sin provisionar, activación tras callback administrativo, fallo de inicio,
cancelación y drenado. En Linux aislado se probó el runtime completo con serial
simulada y proceso cliente con UID10001: consume ticket del humano original,
logout revoca lease, otra sesión y la serial permanecen; parada retira endpoints
propios; un directorio inseguro no se repara y no detiene lecturas/cultivo.

La suite completa de Edge y los resultados exactos están en CURRENT_STATE. CI
añade esta unidad al paso de roles ejecutado como root SOLO en fixture efímera,
para que los tres casos con UIDs reales no queden omitidos en el runner normal.
No hubo cámara, Nano, red, datos reales ni cambios en Core12/SQLite16.

Permanece componer el servidor MEDIA y el cliente auth en el proceso cámara
existente, probar el arranque conjunto, y después validar permisos/boot/namespace,
rendimiento y dispositivos en Jetson. El ejecutable de cámara sigue limitado a
check-config/self-test hasta resolver los gates físicos y de publicación.
