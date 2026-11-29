
# MANUAL DE ADMINISTRACIÓN
## Sistema de Gestión de Parqueadero UAM

**Versión:** 1.0  
**Proyecto:** Parqueadero UAM  
**Tipo de documento:** Manual de administración  
**Estado:** En elaboración

---

# Tabla de contenido

1. Introducción
2. Objetivo del manual
3. Alcance
4. Requisitos de acceso
5. Administración de usuarios y roles
6. Administración de tarifas
7. Administración de cupos
8. Copias de seguridad y restauración
9. Consulta de logs
10. Administración de datos maestros
11. Auditoría del sistema
12. Solución de problemas frecuentes

---

# 1. Introducción

# 2. Objetivo del manual

# 3. Alcance

# 4. Requisitos de acceso

### Roles y estructura de usuarios

El sistema define dos roles para identificar los niveles de autorización de los usuarios:

**Administrador (`ADMINISTRADOR`)**

Cuenta con autorización para superar las comprobaciones de roles implementadas mediante el mecanismo de autorización del sistema.

**Operador (`OPERADOR`)**

Cuenta con autorización para las operaciones que requieren específicamente el rol de operador. No supera las comprobaciones que exigen el rol de administrador.

#### Información del usuario

Cada registro de usuario contiene:
- Identificador único.
- Nombre de usuario.
- Contraseña almacenada mediante hash.
- Nombre completo.
- Rol asignado.
- Estado de la cuenta (activa o inactiva).
- Fecha y hora de creación.

Las cuentas nuevas se inicializan activas por defecto. La fecha de creación se registra utilizando la zona horaria UTC.

#### Consideraciones de seguridad

El rol se utiliza para determinar si un usuario cumple los requisitos de autorización de una operación. La aplicación de estas restricciones depende de que los endpoints correspondientes incorporen las dependencias de autorización.

## Administración de tarifas

### Objetivo

El módulo de administración de tarifas permite consultar y gestionar las tarifas de estacionamiento aplicables a los vehículos que ingresan a una sede. El sistema diferencia las tarifas correspondientes a automóviles y motocicletas, y permite manejar versiones con periodos de vigencia.

### Consulta de tarifas

Al ingresar al módulo, el sistema consulta las tarifas registradas para la sede configurada.

La interfaz permite:
- Consultar todas las tarifas.
- Filtrar las tarifas correspondientes a automóviles.
- Filtrar las tarifas correspondientes a motocicletas.
- Visualizar indicadores de cantidad de tarifas activas y registros por tipo de vehículo.

### Creación de una tarifa

Para registrar una nueva tarifa, el usuario debe abrir el formulario de creación e ingresar la información solicitada:

- Tipo de vehículo: automóvil o motocicleta.
- Tarifa diurna.
- Tarifa nocturna.
- Fecha y hora de inicio de vigencia, cuando se indique.

Al guardar, el sistema registra una nueva versión de tarifa. Si la operación es exitosa, muestra un mensaje de confirmación y actualiza automáticamente el listado.

### Historial de versiones

El módulo permite consultar el historial de versiones de tarifas, seleccionando el tipo de vehículo correspondiente.

Esta funcionalidad facilita la revisión de las tarifas registradas y sus respectivos periodos de vigencia.

### Cierre de vigencia

El usuario puede seleccionar una tarifa y solicitar el cierre de su vigencia. Para ello debe indicar la fecha y hora de finalización.

El sistema valida que:
- Se haya seleccionado una tarifa.
- Se haya indicado una fecha y hora.
- La fecha sea válida.
- La fecha de finalización sea posterior al inicio de vigencia.

Una vez confirmado el cierre, el sistema actualiza el listado principal y, si el historial está abierto, también lo actualiza.

### Reglas y validaciones

- No se permiten valores negativos en las tarifas.
- La tarifa nocturna debe ser inferior a la tarifa diurna.
- Se permite configurar una tarifa gratuita para motocicletas, cuando ambas tarifas tienen valor cero.
- La fecha de finalización de una vigencia debe ser posterior a su fecha de inicio.

### Recomendaciones administrativas

- Verificar los valores antes de registrar una nueva versión.
- Revisar el tipo de vehículo al crear la tarifa.
- Consultar el historial antes de realizar cambios en la política tarifaria.
- Confirmar cuidadosamente la fecha y hora de cierre de una vigencia.
- Mantener un registro de los cambios tarifarios realizados.


# Administración de cupos

## 1. Descripción general

El módulo de administración de cupos permite consultar y configurar la capacidad de estacionamiento de una sede, diferenciando los espacios destinados a automóviles y motocicletas.

La pantalla presenta información sobre la capacidad total, los vehículos ocupando espacios y los cupos disponibles. También permite modificar la capacidad máxima para cada tipo de vehículo.

## 2. Información presentada

### 2.1. Resumen general

En la parte superior se presentan tres indicadores:

- **Capacidad total:** suma de las capacidades configuradas para carros y motos.
- **Vehículos ocupando cupo:** cantidad total de vehículos que actualmente ocupan espacios.
- **Cupos disponibles:** cantidad total de espacios libres.

### 2.2. Información por tipo de vehículo

El sistema presenta dos tarjetas:

**Carros**
- Cantidad de espacios ocupados.
- Cantidad de espacios disponibles.
- Capacidad total configurada.
- Porcentaje de ocupación.

**Motocicletas**
- Cantidad de espacios ocupados.
- Cantidad de espacios disponibles.
- Capacidad total configurada.
- Porcentaje de ocupación.

Las barras de progreso permiten visualizar gráficamente el porcentaje de ocupación de cada tipo de vehículo.

## 3. Consultar la información

1. Iniciar sesión en el sistema.
2. Ingresar al módulo Administración de cupos.
3. Esperar a que finalice la consulta automática.
4. Revisar los indicadores generales.
5. Consultar las tarjetas de carros y motocicletas.
6. Si se requiere actualizar la información, seleccionar el botón Actualizar información.

## 4. Modificar la capacidad

1. Ingresar al módulo Administración de cupos.
2. Ubicar la sección Configurar capacidad.
3. Introducir la nueva capacidad para carros.
4. Introducir la nueva capacidad para motos.
5. Verificar los valores ingresados.
6. Seleccionar Guardar cambios.
7. Esperar el mensaje de confirmación.
8. Verificar que los indicadores y las tarjetas reflejen los nuevos valores.

## 5. Cancelar cambios

Si se modificaron los valores del formulario, pero todavía no se han guardado, se puede seleccionar Cancelar cambios.

El sistema vuelve a consultar la información registrada en el backend y restablece los valores del formulario.

## 6. Validaciones

El sistema verifica que:

- Las capacidades sean números enteros.
- Los valores sean mayores o iguales a cero.
- La capacidad de carros no sea inferior a la cantidad de vehículos ocupados.
- La capacidad de motos no sea inferior a la cantidad de motocicletas ocupadas.

Si alguna validación no se cumple, el sistema muestra un mensaje de error y no realiza la actualización.

## 7. Mensajes del sistema

Durante la utilización del módulo pueden aparecer los siguientes mensajes:

- **Cargando información de cupos:** indica que se está consultando la información.
- **La capacidad de los cupos se actualizó correctamente:** confirma que la actualización fue exitosa.
- **No fue posible consultar los cupos:** informa un problema durante la consulta.
- **No fue posible actualizar los cupos:** informa un problema durante el guardado.

## 8. Recomendaciones administrativas

- Verificar la ocupación antes de reducir la capacidad.
- No configurar una capacidad inferior a los vehículos actualmente estacionados.
- Confirmar los valores antes de guardar.
- Actualizar la información después de realizar cambios.



### Servicios de autenticación

El sistema dispone de dos servicios principales para gestionar el acceso y la identificación de los usuarios autenticados.

**Inicio de sesión**

- Método HTTP: POST.
- Ruta: `/auth/login`.
- Función: validar las credenciales del usuario e iniciar una sesión.
- Respuesta exitosa: token de tipo Bearer e información básica del usuario.
- Error de autenticación: HTTP 401 cuando las credenciales son inválidas o la cuenta está inactiva.

**Consulta del perfil**

- Método HTTP: GET.
- Ruta: `/auth/perfil`.
- Función: consultar la información del usuario autenticado.
- Información devuelta: identificador, nombre de usuario, nombre completo y rol.
- Requisito: disponer de una autenticación válida.

El sistema utiliza tokens JWT para identificar las sesiones y el esquema Bearer para enviar el token en las solicitudes protegidas.



### Control de acceso y autorización

El sistema implementa un mecanismo de autenticación mediante tokens JWT y autorización basada en roles.

#### Validación de sesiones

Para acceder a los recursos protegidos, las solicitudes deben incluir un token de autenticación en el encabezado HTTP mediante el esquema Bearer.

El sistema verifica:
- La presencia del token.
- La validez y vigencia del token.
- La identificación del usuario.
- La existencia y el estado activo de la cuenta.
- La coincidencia entre el identificador del usuario y el registrado en el token.

#### Autorización por roles

El sistema dispone de una dependencia denominada `requerir_rol`, que permite comprobar si el usuario autenticado posee el rol exigido por una operación.

Cuando el usuario cumple la condición, puede continuar con la operación. Si no cuenta con el rol requerido, el sistema responde con HTTP 403 (Forbidden).

#### Respuestas de seguridad

- HTTP 401: autenticación ausente, inválida o usuario no autorizado para iniciar sesión.
- HTTP 403: el usuario no cuenta con el rol requerido.
- HTTP 503: servicio de autenticación temporalmente no disponible.


Almacenamiento y estructura de usuarios

Los usuarios del sistema se almacenan en la tabla usuarios de la base de datos PostgreSQL.

Cada registro contiene un identificador UUID, nombre de usuario, hash de contraseña, nombre completo, rol, estado de la cuenta y fecha de creación.

Restricciones de integridad

La base de datos aplica las siguientes restricciones:

El identificador del usuario es la clave primaria.

El nombre de usuario es obligatorio y único.

El nombre de usuario debe almacenarse en minúsculas, sin espacios al inicio o al final y no puede estar vacío.

Los roles permitidos son OPERADOR y ADMINISTRADOR.

Las cuentas se crean activas por defecto.

La fecha de creación se establece automáticamente.

Estas restricciones permiten mantener la integridad de los registros y evitar inconsistencias en la administración de las cuentas.


### Carga inicial de usuarios de demostración

El sistema dispone de un procedimiento técnico para cargar usuarios de demostración en la base de datos PostgreSQL.

Este procedimiento está restringido al entorno de desarrollo y permite inicializar las cuentas de administrador y operador.

#### Usuarios incluidos

- `admin`: Administrador de Parqueadero UAM.
- `operador1`: Operador de Turno UAM.

#### Procedimiento

El script de carga obtiene las contraseñas mediante variables de entorno o las solicita de forma interactiva en la consola.

Las contraseñas se procesan mediante Argon2 antes de almacenarse en la base de datos.

El proceso utiliza una transacción y evita sobrescribir registros existentes cuando encuentra conflictos. También verifica la correspondencia entre los identificadores y nombres de usuario definidos para las cuentas de demostración.

#### Restricciones

- Solo puede ejecutarse en el entorno de desarrollo.
- Requiere una conexión PostgreSQL.
- No debe utilizarse como procedimiento de creación de cuentas para producción.
- Las contraseñas de demostración deben mantenerse bajo control y no publicarse en documentación ni repositorios.
# 8. Copias de seguridad y restauración

# 9. Consulta de logs

# 10. Administración de datos maestros
### Consulta de registros de auditoría

El módulo de auditoría permite consultar los registros de actividad mediante diferentes criterios de búsqueda.

Los filtros disponibles son:

- Usuario: permite identificar las operaciones asociadas a un usuario.
- Acción: permite filtrar por el tipo de operación realizada.
- Entidad: permite identificar el elemento del sistema relacionado con la operación.
- Fecha inicial: establece el comienzo del periodo de consulta.
- Fecha final: establece el límite del periodo de consulta.
- Límite de resultados: determina la cantidad máxima de registros solicitados.

El sistema establece un límite predeterminado de 100 registros por consulta.

Esta funcionalidad permite realizar seguimiento de las operaciones registradas y facilitar la revisión de la actividad del sistema.



### Administración y consulta de auditoría

El módulo de auditoría permite consultar los registros de actividad del sistema para realizar seguimiento de las operaciones almacenadas.

#### Acceso al módulo

La consulta de auditoría está restringida a usuarios autenticados con el rol `ADMINISTRADOR`.

Los operadores no tienen autorización para utilizar este endpoint.

#### Consulta de registros

La API dispone del endpoint GET `/auditoria`, que permite filtrar los registros mediante:

- Identificador del usuario.
- Tipo de acción.
- Entidad relacionada.
- Fecha inicial.
- Fecha final.
- Límite de resultados.

El límite predeterminado es de 100 registros y se permite solicitar entre 1 y 500 registros por consulta.

#### Seguridad

El acceso se controla mediante autenticación JWT y validación del rol de administrador.

Si el usuario no cumple el requisito de autorización, el sistema rechaza la solicitud.

#### Finalidad administrativa

Esta funcionalidad permite revisar la actividad registrada, identificar operaciones asociadas a usuarios y consultar eventos dentro de periodos específicos.

### Almacenamiento de los registros de auditoría

Los registros de auditoría se almacenan en la base de datos PostgreSQL, mediante SQLAlchemy, en la tabla `auditorias`.

La tabla contiene los siguientes campos:

- `id`: identificador único del registro, de tipo UUID y clave primaria.
- `usuario_id`: identificador del usuario relacionado con la operación. Admite valores nulos.
- `username`: nombre del usuario asociado al evento.
- `accion`: operación realizada.
- `entidad`: módulo o entidad relacionada.
- `entidad_id`: identificador del elemento afectado.
- `fecha_hora`: fecha y hora del evento, con soporte de zona horaria.
- `detalles`: información adicional almacenada en formato JSON.

Los campos principales son obligatorios, excepto `usuario_id`. El campo `detalles` tiene un valor predeterminado de objeto JSON vacío.

**Consideración administrativa:** la información de auditoría permite consultar la trazabilidad de las operaciones que efectivamente generen registros. La existencia de esta tabla no significa que todas las operaciones del sistema estén auditadas.



### Registro y consulta de auditoría

El sistema dispone de un repositorio de auditoría implementado con SQLAlchemy para almacenar y consultar los eventos registrados en PostgreSQL.

**Registro de eventos**

Cuando se registra una auditoría, el repositorio transforma la información del dominio en un modelo de persistencia y la agrega a la sesión de base de datos. El método `registrar()` confirma la transacción mediante `commit()`. Si ocurre un error, ejecuta `rollback()` y propaga la excepción.

También dispone de `registrar_sin_commit()`, que permite agregar un evento a la sesión sin confirmar la transacción de manera independiente.

**Consulta de eventos**

Los registros pueden consultarse aplicando los siguientes filtros:

- Usuario: identificador del usuario.
- Acción: operación realizada.
- Entidad: módulo o elemento relacionado.
- Fecha inicial: límite inferior del periodo.
- Fecha final: límite superior del periodo.
- Límite: cantidad máxima de resultados.

Los resultados se presentan ordenados por fecha y hora descendente, mostrando primero los registros más recientes. El repositorio restringe la cantidad máxima de resultados a 500 registros por consulta.


### Auditoría de cambios en carriles

El sistema registra las operaciones de activación y desactivación de carriles mediante el módulo de auditoría.

Esta funcionalidad está disponible para usuarios con rol de administrador.

Cuando se modifica el estado de un carril, el sistema registra:

- Usuario administrador que realizó la operación.
- Acción ejecutada: `ACTIVAR_CARRIL` o `DESACTIVAR_CARRIL`.
- Identificador del carril afectado.
- Nombre del carril.
- Tipo de carril.
- Estado resultante de la operación.
- Fecha y hora del evento.

El cambio de estado y el registro de auditoría se confirman dentro de la misma transacción de base de datos. Si ocurre un error y se revierte la transacción, ambos cambios se revierten.

**Importante:** la auditoría de carriles documentada aquí corresponde específicamente a los cambios de estado. No debe interpretarse como un registro automático de todas las operaciones realizadas sobre los carriles.



### Alcance actual de la auditoría

El sistema dispone de un módulo de auditoría que permite almacenar y consultar eventos en la base de datos PostgreSQL.

La consulta de registros permite aplicar filtros por usuario, acción, entidad y periodo de fechas. Los resultados se ordenan desde el evento más reciente hasta el más antiguo y tienen un límite máximo de 500 registros por consulta.

Actualmente, la operación de negocio cuya generación de auditoría se encuentra verificada es el cambio de estado de los carriles:

- Activación de carriles.
- Desactivación de carriles.

Estos eventos identifican al administrador responsable, el carril afectado, la acción ejecutada, el estado resultante y la fecha y hora de la operación.

**Limitación:** aunque la arquitectura dispone de componentes para registrar auditorías, no se ha comprobado que los demás módulos generen estos eventos. Por tanto, la auditoría debe considerarse parcial y no como una trazabilidad completa de todas las operaciones del sistema.



### Administración de usuarios y roles

El sistema implementa autenticación mediante credenciales y control de acceso basado en roles.

Actualmente se encuentran definidos dos roles:

- **ADMINISTRADOR:** puede superar las verificaciones de autorización para los roles implementados en el sistema.
- **OPERADOR:** cuenta con acceso sujeto a los permisos asignados a los endpoints correspondientes.

El sistema dispone de los siguientes mecanismos:

- Inicio de sesión mediante usuario y contraseña.
- Generación y validación de tokens JWT.
- Consulta del perfil del usuario autenticado.
- Verificación del estado activo de la cuenta.
- Validación de permisos según el rol.

**Limitación administrativa:** no se ha identificado una API para crear, editar, eliminar, activar, desactivar o cambiar roles de usuarios desde una interfaz de administración. Existe un mecanismo de carga inicial de usuarios de demostración para entornos de desarrollo.

Por tanto, la gestión de cuentas no debe documentarse como una funcionalidad disponible en un panel administrativo.



### Configuración del almacenamiento de usuarios

La autenticación utiliza PostgreSQL como fuente de información para consultar las cuentas registradas.

La aplicación configura un repositorio de usuarios mediante SQLAlchemy, utilizando la sesión de base de datos proporcionada por la infraestructura del sistema.

Cuando se realiza una solicitud que requiere identificar al usuario, el mecanismo de autenticación consulta el repositorio para verificar:

- Existencia del usuario.
- Estado activo de la cuenta.
- Validez de la contraseña durante el inicio de sesión.
- Correspondencia entre el usuario y la identidad contenida en el token JWT.

Si el repositorio de usuarios no está disponible, la aplicación cuenta con un manejador específico para responder a esta condición.


### Inicio de sesión y control de acceso

El sistema dispone de una pantalla de inicio de sesión para que los usuarios accedan mediante sus credenciales.

La autenticación utiliza tokens JWT y contempla los siguientes componentes:

- **Servicio de autenticación:** gestiona el inicio de sesión, la información del usuario y su sesión.
- **Protector de rutas:** controla el acceso a las rutas que requieren autenticación.
- **Interceptor HTTP:** incorpora el token en las solicitudes y gestiona respuestas relacionadas con la autenticación.
- **Control por roles:** permite restringir determinadas opciones de navegación según el perfil del usuario.

Los roles disponibles son `ADMINISTRADOR` y `OPERADOR`.

El menú de navegación contempla las siguientes secciones:

- Panel principal.
- Control de ingreso.
- Administración de carriles.
- Gestión de tarifas.
- Administración de cupos.

Las opciones de administración de carriles, tarifas y cupos están identificadas para el rol administrador.

**Limitación:** actualmente no se identifica una pantalla para crear, modificar o eliminar usuarios, ni para administrar sus roles desde el frontend.

### Control de acceso y navegación por roles

El frontend implementa protección de rutas mediante un mecanismo de autenticación y autorización basado en roles.

Las rutas del panel principal y del control de ingreso requieren que el usuario haya iniciado sesión.

Las rutas de administración de carriles, tarifas y cupos requieren el rol `ADMINISTRADOR`.

El menú lateral adapta las opciones visibles de acuerdo con el rol del usuario autenticado.

**Opciones generales:**
- Panel general.
- Control de ingreso.
- Control de salida.
- Caja y pagos.
- Historial.

**Opciones administrativas:**
- Administración de carriles.
- Gestión de tarifas.
- Administración de cupos.

La visibilidad de una opción en el menú no garantiza que su ruta esté implementada. Las rutas de salida, caja e historial aparecen en la configuración del menú, pero no se encontraron definidas en el archivo de rutas revisado.


### Administración de carriles

El módulo de carriles permite realizar las siguientes operaciones:

- Crear carriles asociados a una sede.
- Consultar los carriles registrados para una sede.
- Consultar un carril por su identificador.
- Actualizar el nombre y tipo de un carril.
- Activar o desactivar un carril.

La activación y desactivación requieren el rol `ADMINISTRADOR`. Estas operaciones generan un registro de auditoría que identifica al usuario responsable y el carril afectado.

Las operaciones de creación, consulta y actualización están disponibles mediante los endpoints correspondientes del backend. En las funciones revisadas no se encontró una dependencia explícita de autenticación o autorización para estas operaciones.

**Consideración de seguridad:** se debe verificar y completar la protección de los endpoints de creación, consulta y actualización para garantizar que el acceso a la administración de carriles esté controlado también desde el backend.


### Registro de pagos en efectivo

El sistema dispone de una funcionalidad para registrar pagos en efectivo asociados a los cobros generados.

Para registrar un pago, el sistema recibe:

- Identificador del cobro.
- Clave de idempotencia.
- Valor del pago.

Cuando la operación se completa correctamente, devuelve el identificador del pago, el cobro relacionado, el medio de pago, el valor registrado y la fecha y hora de la transacción.

El mecanismo de idempotencia permite controlar solicitudes repetidas mediante una clave asociada a la operación.

**Consideración de seguridad:** el endpoint de registro de pagos no declara una dependencia explícita de autenticación o autorización por rol en el router revisado. Se recomienda verificar y aplicar los controles correspondientes en el backend.




### Generación de cobros

El sistema cuenta con un proceso de generación de cobros asociado a las estancias de los vehículos.

Para generar un cobro se utiliza la placa del vehículo, la sede, el tipo de vehículo, el día operativo y la fecha y hora de cálculo.

Antes de crear un nuevo registro, el sistema verifica si ya existe un cobro para la misma placa, sede y día operativo. Si encuentra uno, devuelve el registro existente para evitar duplicidades.

Cuando no existe un cobro previo, el sistema consulta el módulo de tarifas para determinar la tarifa aplicable y registra:

- Sede.
- Identificador y versión de la tarifa.
- Placa del vehículo.
- Día operativo.
- Tipo de tarifa aplicada.
- Valor calculado.
- Fecha y hora de generación.

El registro se incorpora a la sesión de base de datos y su confirmación definitiva depende de la transacción que ejecuta el proceso.

La generación del cobro y el registro del pago son procesos diferentes. El pago se registra posteriormente mediante el módulo de pagos.



### Almacenamiento y control de cobros

Los cobros generados se almacenan en PostgreSQL, en la tabla `cobros`.

Cada registro contiene el identificador del cobro, la sede, la tarifa utilizada, su versión, la placa del vehículo, el día operativo, el tipo de tarifa aplicada, el valor calculado y la fecha y hora de generación.

La base de datos incorpora restricciones para garantizar la integridad de la información:

- Cada cobro tiene un identificador único.
- La sede y la tarifa deben existir previamente.
- No se permite eliminar una sede o tarifa que tenga cobros asociados.
- No pueden existir dos cobros con la misma placa, sede y día operativo.

Estas restricciones ayudan a mantener la consistencia de los cobros y evitan registros duplicados para una misma combinación operativa.


### Flujo operativo de cobros y pagos

El sistema integra los módulos de accesos, cobros, estancias y pagos para gestionar las operaciones económicas asociadas a los vehículos.

**Generación del cobro**

Durante el proceso de registro de ingreso, el módulo de accesos invoca el servicio `GenerarCobro`. Este servicio consulta la tarifa aplicable y crea el registro correspondiente, evitando duplicidades para una misma placa, sede y día operativo.

**Consulta durante la salida**

El módulo de estancias dispone de una consulta de los cobros asociados a la placa, sede y día operativo del vehículo.

**Registro del pago**

El módulo de pagos permite registrar pagos en efectivo asociados a un cobro existente. La operación utiliza el identificador del cobro, el valor y una clave de idempotencia.

La generación del cobro y el registro del pago son operaciones independientes dentro del sistema.



### Procedimiento de ingreso y generación del cobro

Cuando un vehículo ingresa al parqueadero, el sistema realiza una validación de disponibilidad de cupos según el tipo de vehículo.

Si no existen cupos disponibles y no se trata de un reingreso autorizado, el ingreso es rechazado y la decisión de barrera es mantenerla cerrada.

Cuando el ingreso puede continuar, el sistema:

1. Obtiene la fecha y hora local según la zona horaria configurada para la sede.
2. Calcula el día operativo correspondiente.
3. Genera el primer cobro del día operativo o recupera el cobro existente.
4. Crea el registro de estancia del vehículo con estado `DENTRO`.
5. Confirma el cobro y la estancia dentro de una misma transacción de base de datos.

Durante los reingresos del mismo día operativo, se conserva la tarifa y la versión de tarifa originales, evitando generar un cobro diferente para cada ingreso.

La generación del cobro se realiza durante el ingreso del vehículo y no debe confundirse con el registro posterior del pago.



### Procedimiento de salida de vehículos

El proceso de salida verifica que el vehículo tenga una estancia activa y que el cobro correspondiente al día operativo se encuentre pagado.

El procedimiento realiza las siguientes validaciones:

1. Busca una estancia activa utilizando la placa normalizada y el identificador de la sede.
2. Consulta la configuración de la sede y determina la zona horaria.
3. Calcula el día operativo correspondiente.
4. Busca el cobro asociado a la placa, sede y día operativo.
5. Verifica que exista un pago asociado al cobro.
6. Registra la fecha y hora de salida y cierra la estancia.
7. Autoriza la apertura de la barrera cuando todas las validaciones se completan correctamente.

Si no existe una estancia activa, no se encuentra un cobro vigente, el pago está pendiente o no es posible cerrar la estancia, el sistema deniega la salida.

**Regla de operación:** un vehículo no puede obtener autorización de salida mientras el cobro correspondiente no tenga un pago registrado.



### Cierre de estancias

Cuando se autoriza la salida de un vehículo, el sistema actualiza el registro de estancia en PostgreSQL.

Para completar el cierre, verifica que la estancia exista, que su estado sea `DENTRO` y que todavía no tenga registrada una fecha de salida.

Si la actualización se realiza correctamente, almacena la fecha y hora de salida, cambia el estado a `SALIO` y confirma la transacción mediante `commit()`.

Si no se logra actualizar exactamente un registro, la operación ejecuta `rollback()` y devuelve un resultado negativo.

El proceso de validación del pago se realiza previamente en el caso de uso de registro de salida.
### Registro y validación de pagos

El sistema permite registrar pagos en efectivo asociados a los cobros generados para los vehículos.

Antes de registrar el pago, realiza las siguientes validaciones:

- La clave de idempotencia debe estar informada.
- El valor del pago debe ser mayor que cero.
- El cobro debe existir.
- El cobro no debe tener un pago registrado previamente.
- El valor recibido debe coincidir exactamente con el valor del cobro.

El sistema utiliza una clave de idempotencia para reconocer solicitudes repetidas y evitar registrar dos veces una misma operación.

Si una solicitud ya fue procesada para el mismo cobro, devuelve el pago existente. Si la clave se utiliza para otro cobro, la operación es rechazada.

Los pagos registrados utilizan el medio `EFECTIVO` y almacenan el identificador del cobro, el valor, la fecha y hora de pago y la clave de idempotencia.

El proceso contempla conflictos por solicitudes concurrentes y realiza una verificación adicional para recuperar un pago previamente registrado.

**Regla de negocio:** el importe del pago debe coincidir exactamente con el valor del cobro. El caso de uso revisado no contempla pagos parciales.



