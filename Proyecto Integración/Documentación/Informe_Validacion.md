# Expediente de Integración y Validación — Happy Kids

## Etapa 1: Línea Base y Alcance

### 1.1 Ficha del Entorno y de las Versiones
* **Caso de negocio:** Tienda de juguetes didácticos *Happy Kids*.
* **Integrantes del equipo:** Sebastián Sepúlveda Ríos (trabajo individual).
* **Versión / commit inicial:** [Completar hash o etiqueta de commit inicial].
* **Entorno de ejecución:** Docker Desktop / Docker Compose (`happy-kids-net`) en equipo local de desarrollo con Visual Studio Code, navegador web y servicios FastAPI (`uvicorn`).
* **Estado de línea base y avance de integración:**
  * **Backend:** Cinco microservicios FastAPI (`clients-service` puerto 8001, `inventory-service` puerto 9001, `orders-service` puerto 8002, `payments-service` puerto 8003, `graphql-gateway` puerto 8000) sobre la red puente `happy-kids-net` con volumen compartido `./data:/app/data`, autenticación PBKDF2 + salt y HMAC en clientes, validación M2M (`x-internal-token` / `INVENTORY_TOKEN`), reserva/liberación de stock, cálculo de totales, validación de pagos y consulta `resumen_pedido` en GraphQL.
  * **Frontend:** Interfaz HTML/CSS/JS (`index.html`, `catalogo.html`, `producto.html`, `carrito.html`, `script.js`, `style.css`) migrada a renderizado dinámico contra `http://localhost:9001`, `http://localhost:8002` y `http://localhost:8003`, con persistencia de carrito, producto seleccionado y última orden en `localStorage`, selectores de cantidad `-` / `+` y diseño unificado en `style.css`.
  * **Alcance restante:** Conexión desde la interfaz del flujo de login/perfil (`F02`) y consulta `resumen_pedido` en GraphQL (`F05`), auditoría de documentación/reporte técnico en LaTeX y grabación del video de demostración al cierre.

### 1.2 Inventario de Flujos (`F01`–`F05`)
| ID | Requisito | Objetivo del usuario | Rol | Pantalla | Servicios y protocolos | Datos afectados | Criticidad y justificación | Estado actual | Responsable | Dependencia externa y tipo | Criterio asociado |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| F01 | Catálogo y detalle | Ver juguetes disponibles y su detalle | Visitante / Cliente | `index.html`, `catalogo.html`, `producto.html` | `inventory-service` (`GET /api/v1/products`), HTTP/REST | `inventory_db.json` (lectura) | Alta: base de precios y productos para comprar | Integrado en UI (`index.html`, `catalogo.html`, `producto.html`) | Sebastián Sepúlveda Ríos | Ninguna (servicio propio) | CA01 |
| F02 | Cuenta y sesión | Registrarse, iniciar sesión y ver perfil | Visitante / Cliente auth | Interfaz web (pendiente en UI) | `clients-service` (`POST /api/v1/clients`, `login`, `GET /api/v1/clients/{id}`), REST + Bearer | `clients_db.json` | Alta: protege identidad y datos personales | Backend listo; sin flujo conectado en UI | Sebastián Sepúlveda Ríos | Ninguna (servicio propio) | CA02 |
| F03 | Pedido y stock | Crear pedido desde el carrito reservando stock | Cliente | `catalogo.html`, `producto.html`, `carrito.html` | `orders-service` (`POST /api/v1/orders`, `GET`) -> `inventory-service` (`/internal/*` + token) | `orders_db.json`, `inventory_db.json` | Crítica: integridad de stock y total calculado | Integrado en UI (`carrito.html`) y validado con stock insuficiente | Sebastián Sepúlveda Ríos | Ninguna (servicios propios) | CA03 |
| F04 | Pago de pedido | Pagar pedido pendiente y actualizar estado | Cliente | `carrito.html` | `payments-service` (`POST /api/v1/payments`) -> `orders-service` (`GET`, `PATCH /status`) | `payments_db.json`, `orders_db.json` | Crítica: evita cobros inválidos o duplicados | Integrado en UI (`carrito.html`) y verificado con orden pagada | Sebastián Sepúlveda Ríos | Ninguna (servicios propios) | CA04 |
| F05 | Resumen GraphQL | Consultar resumen agregado del pedido | Cliente | Vista de resumen / pedido | `graphql-gateway` (`POST /graphql`, `resumen_pedido`) -> `orders-service` + `inventory-service` | Lectura agregada de pedidos e inventario | Media-Alta: valida agregación multiservicio | Gateway listo; sin consumo desde UI | Sebastián Sepúlveda Ríos | Ninguna (servicios propios) | CA05 |

### 1.3 Recorridos Críticos Seleccionados
1. **Recorrido Crítico 1 (Lectura + Agregación):** `F01` y `F05` (catálogo desde interfaz y `resumen_pedido` en GraphQL).
2. **Recorrido Crítico 2 (Cambio persistente + Reglas de negocio):** `F03` y `F04` (creación de pedido con descuento real de stock, cálculo de total, pago validado y persistencia tras reinicio).
3. **Recorrido Crítico 3 (Acceso protegido / Identidad y permisos):** `F02` y control M2M de `F03` (login con token, consulta de perfil propio vs. rechazo sin token o de perfil ajeno, y bloqueo `403` en ruta interna sin `x-internal-token`).

### 1.4 Dependencias y Componentes Condicionales (Analítica y gRPC)
* **Dependencias propias:** Los cinco contenedores en `docker-compose.yml` (`clients-service`, `inventory-service`, `orders-service`, `payments-service`, `graphql-gateway`) son servicios propios locales sobre `happy-kids-net`; no hay brokers de mensajería externos ni pasarelas externas reales en la composición actual.
* **Analítica y gRPC:** No aplican en esta iteración porque no forman parte del alcance funcional resuelto en la arquitectura actual del caso.

### 1.5 Reproducibilidad y Restauración del Estado Inicial
* **Iniciar entorno:** `docker compose up --build -d` y verificar con `docker compose ps`.
* **Restaurar estado inicial:** Ejecutar `docker compose down`, eliminar los archivos `*.json` dentro de `./data` y volver a ejecutar `docker compose up --build -d`.

---

## Etapa 2: Criterios y Protocolos de Prueba

### 2.1 Criterios de Aceptación Observables (`CA01`–`CA05`)
* **CA01 (`F01`):** La interfaz muestra los productos con `stock > 0` obtenidos desde `GET /api/v1/products` (nombre, precio, emoji, descripción); ante fallo del servicio, informa error sin mostrar datos falsos.
* **CA02 (`F02`):** Con credenciales válidas se obtiene sesión/token y se muestra el perfil propio (`client_id`, `nombre`, `email`, `direccion`, `role`) sin exponer hash ni salt; sin token (`401`) o consultando otro cliente (`403`), se deniega sin revelar datos ajenos.
* **CA03 (`F03`):** Al crear pedido (`POST /api/v1/orders`), se descuenta el stock real en `inventory_db.json`, se calcula `subtotal` y `total` sumando `precio_unitario * cantidad`, se guarda en estado `"pendiente_pago"` y la interfaz muestra el ID y total; si excede stock o es inválido, se rechaza (`400`/`409`) sin descontar stock indebidamente.
* **CA04 (`F04`):** Al pagar (`POST /api/v1/payments`) con el monto exacto de una orden pendiente, se registra el pago (`"aprobado"`), pasa la orden a `"pagado"` y se refleja en la interfaz; si ya está pagada (`409`) o el monto no coincide (`400`), se rechaza sin duplicar cobros.
* **CA05 (`F05`):** `resumen_pedido(orderId)` en `POST /graphql` agrega datos reales de `orders-service` e `inventory-service` (vía `x-internal-token`), calcula `subtotal` y devuelve `orderId`, `clientId`, `estado`, `total` e `items` con `infoProducto` (`nombre`, `precio`, `emoji`).

### 2.2 Alcance de Medición
* No se miden métricas de rendimiento ni carga concurrente en esta evaluación; solo se verifica el funcionamiento correcto dentro de los timeouts locales configurados (`5s` entre servicios).

### 2.3 Fichas de Prueba (`P01`–`P09`)
* **P01 (Éxito Lectura + GraphQL — `F01`, `F05`, `CA01`, `CA05`):**
  * *Precondiciones:* Contenedores `Up`, estado inicial restaurado, pedido de prueba existente (`ORD-1000` con 2 unidades de `PROD-101` a `12990`).
  * *Procedimiento:* Cargar catálogo en navegador y consultar `resumen_pedido(orderId: "ORD-1000")`.
  * *Resultado esperado:* Se listan `PROD-101` (`$12.990`) y `PROD-102` (`$8.500`); GraphQL devuelve `orderId: "ORD-1000"`, `total: 25980`, `subtotal: 25980` y datos reales de `PROD-101`.
  * *Verificación:* Captura UI, respuesta JSON correlacionada por `orderId` y revisión de `inventory_db.json` / `orders_db.json`.
  * *Restauración:* Procedimiento estándar de restauración si se alteran datos.
* **P02 (Fallo Dependencia — `F01`, `F05`, `CA01`, `CA05`):**
  * *Precondiciones:* Entorno `Up`; detener `happy-kids-inventory` (`docker compose stop inventory-service`).
  * *Procedimiento:* Intentar cargar catálogo o consultar `resumen_pedido` desde la interfaz.
  * *Resultado esperado:* Mensaje de error comprensible en UI y error controlado (`502`/red) sin simular éxito ni alterar `./data/`.
  * *Verificación:* Captura UI, respuesta de error y `docker compose ps`.
  * *Restauración:* `docker compose start inventory-service`.
* **P03 (Recuperación — `F01`, `F05`, `CA01`, `CA05`):**
  * *Precondiciones:* Viene de `P02` con `inventory-service` detenido.
  * *Procedimiento:* Iniciar `inventory-service` (`docker compose start inventory-service`) y recargar catálogo / `resumen_pedido`.
  * *Resultado esperado:* Vuelve a cargar catálogo y resumen agregado con los datos reales persistidos.
  * *Verificación:* Captura UI, respuesta exitosa y comprobación en JSON.
  * *Restauración:* Procedimiento estándar si es necesario.
* **P04 (Éxito Pedido + Pago + Persistencia — `F03`, `F04`, `CA03`, `CA04`):**
  * *Precondiciones:* Estado inicial limpio (`PROD-101` con `stock: 15`, `precio: 12990`), cliente identificado (`CLI-001` o `CLI-002`).
  * *Procedimiento:* Añadir 2 unidades de `PROD-101` en UI, crear pedido, pagar `25980`, recargar (`F5`) y ejecutar `docker compose restart`.
  * *Resultado esperado:* Orden creada (`total: 25980`, `"pendiente_pago"`), stock de `PROD-101` en `13`, pago `"aprobado"`, orden en `"pagado"` y persistencia intacta tras recargar y reiniciar.
  * *Verificación:* Capturas UI, respuestas con `order_id` y `payment_id`, e inspección de `orders_db.json`, `inventory_db.json` y `payments_db.json`.
  * *Restauración:* Detener compose, limpiar JSONs de datos y levantar de nuevo.
* **P05 (Rechazo Reglas de Negocio — `F03`, `F04`, `CA03`, `CA04`):**
  * *Precondiciones:* `PROD-101` con `stock: 15` y una orden ya pagada.
  * *Procedimiento:* Intentar pedir `99` unidades de `PROD-101` y reintentar pagar una orden ya `"pagado"`.
  * *Resultado esperado:* Rechazos `400` (sin stock) y `409` (ya pagada), aviso en UI y sin cobro duplicado ni descuento indebido.
  * *Verificación:* Capturas UI, códigos de respuesta y revisión de `payments_db.json` / `inventory_db.json`.
  * *Restauración:* Procedimiento estándar de restauración.
* **P06 (Reintento / Consistencia — `F03`, `F04`, `CA03`, `CA04`):**
  * *Precondiciones:* Orden en `"pendiente_pago"` con stock descontado.
  * *Procedimiento:* Enviar dos solicitudes iguales de pago para esa orden y luego ejecutar `docker compose restart`.
  * *Resultado esperado:* Primer pago aprobado y orden `"pagado"`; segundo rechazado (`409`); tras reinicio persiste un solo pago y estado `"pagado"`.
  * *Verificación:* Ambas respuestas de pago, `payments_db.json` y `orders_db.json` tras reinicio.
  * *Restauración:* Procedimiento estándar de restauración.
* **P07 (Éxito Login y Perfil — `F02`, `CA02`):**
  * *Precondiciones:* Servicios `Up` y cliente `CLI-001` (`ana@ejemplo.com`) disponible.
  * *Procedimiento:* Iniciar sesión en UI con `CLI-001` y consultar su perfil.
  * *Resultado esperado:* Autenticación exitosa y visualización de datos públicos de `CLI-001` sin mostrar hash ni salt.
  * *Verificación:* Captura UI y respuesta de perfil depurada (sin exponer secretos/tokens).
  * *Restauración:* Cerrar sesión / limpiar estado en navegador.
* **P08 (Rechazo Sin Sesión o Recurso Ajeno — `F02`, `CA02`):**
  * *Precondiciones:* Servicios `Up`; sesión activa como `CLI-002` (o `CLI-001`) para la parte de recurso ajeno.
  * *Procedimiento:* Pedir perfil sin token y pedir perfil de otro cliente (`CLI-001` desde `CLI-002`).
  * *Resultado esperado:* Rechazos `401` y `403`, mensaje de acceso denegado en UI y ningún dato del otro perfil expuesto.
  * *Verificación:* Códigos `401`/`403` y captura UI.
  * *Restauración:* Cerrar sesión.
* **P09 (Límite Credenciales y M2M — `F02`, `F03`, `CA02`, `CA03`):**
  * *Precondiciones:* Servicios `Up`.
  * *Procedimiento:* Intentar login con contraseña incorrecta y consultar `/internal/stock` sin `x-internal-token`.
  * *Resultado esperado:* Rechazos `401` (`Credenciales inválidas`) y `403` (`Acceso interno denegado`).
  * *Verificación:* Respuestas `401`/`403` y captura UI del login fallido.
  * *Restauración:* Limpiar formulario.

---

## Etapa 3: Ejecución, Evidencias y Hallazgos

### 3.1 Registro de Pruebas Ejecutadas
| Caso / Escenario | Flujo | Resultado | Evidencia y Observaciones |
| :--- | :--- | :--- | :--- |
| Carga dinámica en `index.html`, `catalogo.html` y `producto.html` | `F01` | Aprobado | `index.html` renderiza los productos en **Lo más vendido** (`Oso de Peluche Educativo` `$12.990`, `Rompecabezas de Madera` `$8.500`), actualiza el contador del carrito y navega a `producto.html?id=...` con selectores `-` / `+` de cantidad. |
| Compra y pago de pedido (`ORD-1000`) | `F03`, `F04` | Aprobado | Se creó la orden `ORD-1000` (`CLI-001`, `Oso de Peluche Educativo` x2 y `Rompecabezas de Madera` x1, total `$34.480`) y tras confirmar el pago quedó en estado `"pagado"`, ocultando el botón de confirmar pago para evitar cobros repetidos. |
| Rechazo por stock insuficiente (`PROD-101`, 50 unidades) | `F03` (`P05` parcial) | Aprobado | Al intentar crear un pedido por `50` unidades de `PROD-101` (`$649.500`), el backend rechazó la operación y `carrito.html` mostró `No se pudo crear el pedido: Sin stock suficiente para PROD-101` manteniendo el carrito intacto. |

### 3.2 Hallazgos y Correcciones Aplicadas
* **Enlace dinámico de páginas y detalle de producto:** Se conectaron `index.html` (`#grilla-destacados`, contador de carrito) y `producto.html` (`#detalle-producto`, controles `-` / `+` y botón **Añadir al Carrito**) con `script.js`.
* **Estilos y estabilidad de `style.css`:** Se corrigió la escala del logo en el encabezado para evitar desbordes, se limpiaron fragmentos pegados por error y líneas truncadas en `style.css`, y se incorporaron los estilos de la tarjeta de detalle, controles de cantidad y disposición de filtros en `catalogo.html`.
* **Alineación con `docker-compose.yml`:** Se verificó que la composición define los 5 servicios FastAPI en `happy-kids-net` con volumen `./data:/app/data` (`8001`, `9001`, `8002`, `8003`, `8000`).

---

## Etapa 4: Cierre, Deuda Técnica y Próximos Pasos

### 4.1 Pendientes Conocidos
1. Integrar en la interfaz web el flujo de autenticación/perfil de `clients-service` (`F02`, pruebas `P07`–`P09`) y la consulta `resumen_pedido` de `graphql-gateway` (`F05`, `P01`/`P02`/`P03` en GraphQL).
2. Completar las evidencias de fallo/recuperación de dependencia (`P02`–`P03`) y reintento/reinicio (`P04`, `P06`) en la tabla de ejecución.

### 4.2 Secuencia Final de Cierre
1. Finalizar y auditar la documentación técnica (incluyendo el reporte en LaTeX) con la arquitectura y pruebas reales.
2. Grabar el video de demostración del sistema como paso final del proyecto.