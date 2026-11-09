# Desktop sin configuración de acceso

2026-11-09. Corrección acotada de arranque de #27; no es despliegue ni activación
física. Usuario confirmó cliente/receiver instalados en Jetson, pero resumen real
muestra config_exists=false, API/local ausentes y SSH sin sesión gráfica.

## Hallazgo

create_authentication_window usa AuthenticationWindow legacy cuando faltan los
ajustes API y locales, aun en production. La compatibilidad temporal está
registrada en DESKTOP_API_MAIN; el paquete nuevo no debe seleccionar de forma
implícita el controlador antiguo al faltar configuración de una instalación B.
La ausencia de ajustes no equivale a un servidor caído ni autoriza recuperación.

## Cambio mínimo

Reutilizar APIAuthenticationWindow con config=None/local_config=None para mostrar
un estado unconfigured y solo salida. No fabricar APIConfig, sitio, endpoints,
usuarios, tokens o sockets ni crear formulario de credenciales utilizable. No
escribir configuración ni abrir DB, red, Core, cámara o actuadores. Cierre por la
misma barrera API/local existente, sin seis OFF.

| Configuración | Arranque |
| --- | --- |
| API válida y/o local válida | Flujo compartido actual |
| Sin ambas, production | Ventana de configuración pendiente, sin iniciar sesión |
| Sin ambas, development explícito | Compatibilidad de desarrollo previa |
| Parcial/inválida | Rechazo previo actual; nunca elegir legacy por error |

La compatibilidad development permanece hasta el retiro final planificado; no
cambia contratos, DB, autorización ni las políticas de cultivo/cámara. No añade
editor de configuración ni servicio de polling/configuración remota. La GUI no
sustituye configurar una API accesible o provisionar Core local en la Jetson.

## Verificación

Selección production/development, ningún factory de Core/API/Home invocado al
estar sin configurar, ningún token/login/control local, salida completa sin OFF,
validación inválida cerrada y regresiones de acceso API/local. Revisar render de
la ventana con tema existente y comprobar paquete nativo en sus CI propias.
No declarar aceptación física por estos tests ni instalar en Jetson sin revisión.

## Evidencia local final

121 casos focales Windows PASS20.219s/exit0. Corridas iniciales con fixture Home
API innecesaria terminaron OK pero salieron con access violation; se conservaron
logs y baseline119/exit0. Prueba sin configuración tiene ahora fixture propia,
sin sesión/Home ajenos, y drena DeferredDelete antes de quitar mocks. No atribuir
el fallo nativo a una causa de producto no demostrada ni omitirlo del contexto.
121 casos finales Linux y render Ubuntu con fuentes reales PASS; tiempos/CI
propia en CURRENT_STATE. Render100% HydroBox y125% Grafito muestra texto y salida
completos sin recortes. Captura Windows offscreen sin fuentes no se usó para
aceptación visual ni provocó cambios de temas.

El informe del servidor confirma servicios locales, pero aún ninguna API HTTPS
validada desde Jetson. No utilizar como API de Jetson el ready loopback de VM.
Este cambio solo habilita una ventana honesta de configuración pendiente.

## Comprobación en la Jetson del operador

El 9 de noviembre el usuario aportó fotografía de la aplicación instalada: el
helper verificó los hashes de Main y la raíz compartida, el log confirmó modo
production y la ventana mostró el aviso completo con Salir. Se confirma apertura
gráfica nativa del cliente d8afdc3, conservando el runtime opcional existente.
La foto no acredita cierre limpio, login, API accesible ni cámara/sensores físicos.
La ausencia de configuración sigue siendo el estado esperado hasta preparar el
acceso real. No repetir instalación ni usar development para omitir el aviso.
