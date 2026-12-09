const INVENTORY_API_URL = "http://localhost:9001";
const ORDERS_API_URL = "http://localhost:8002";
const PAYMENTS_API_URL = "http://localhost:8003";

let catalogoActual = [];
let errorCatalogo = null;

function formatearPrecio(valor) {
    const numero = Number(valor) || 0;
    return `$${numero.toLocaleString("es-CL")}`;
}

function formatearDetalleError(data, status) {
    if (!data) return `Error HTTP ${status}`;
    const raw = data.detail !== undefined ? data.detail : data;
    if (typeof raw === "string") return raw;
    try {
        return JSON.stringify(raw);
    } catch (_) {
        return `Error HTTP ${status}`;
    }
}

function obtenerCarrito() {
    try {
        return JSON.parse(localStorage.getItem("carritoHappyKids")) || [];
    } catch (_) {
        return [];
    }
}

function guardarCarrito(carrito) {
    localStorage.setItem("carritoHappyKids", JSON.stringify(carrito));
    actualizarContadorCarrito();
}

function actualizarContadorCarrito() {
    const carrito = obtenerCarrito();
    const totalItems = carrito.reduce((sum, item) => sum + item.cantidad, 0);
    document.querySelectorAll(".cart-count, .contador-carrito").forEach((el) => {
        el.textContent = totalItems;
    });
}

function inferirMetadatosProducto(prod) {
    const texto = `${prod.nombre || ""} ${prod.desc || ""}`.toLowerCase();
    const edades = ["0-2", "3-5", "6-8", "9+"];
    const categorias = [];

    if (texto.includes("madera")) categorias.push("madera");
    if (texto.includes("rompecabezas")) categorias.push("rompecabezas");
    if (texto.includes("musical")) categorias.push("musicales");
    if (texto.includes("cientific") || texto.includes("microscopio")) categorias.push("cientificos");

    return { edades, categorias };
}

async function cargarCatalogoDesdeBackend() {
    try {
        const respuesta = await fetch(`${INVENTORY_API_URL}/api/v1/products`, {
            method: "GET",
            headers: { "Accept": "application/json" }
        });

        if (!respuesta.ok) {
            throw new Error(`HTTP ${respuesta.status}`);
        }

        const data = await respuesta.json();
        const productos = Array.isArray(data.productos) ? data.productos : [];

        catalogoActual = productos.map((prod) => {
            const meta = inferirMetadatosProducto(prod);
            return {
                id: String(prod.id),
                nombre: String(prod.nombre),
                emoji: String(prod.emoji || "🧸"),
                precio: Number(prod.precio) || 0,
                desc: String(prod.desc || ""),
                edades: meta.edades,
                categorias: meta.categorias
            };
        });
        errorCatalogo = null;
    } catch (error) {
        catalogoActual = [];
        errorCatalogo = `No se pudo cargar el catálogo desde el servicio de inventario (${error.message}).`;
    }
}

function crearTarjetaProducto(prod) {
    const tarjeta = document.createElement("div");
    tarjeta.className = "producto";
    tarjeta.innerHTML = `
        <div class="imagen-placeholder">${prod.emoji}</div>
        <h3>${prod.nombre}</h3>
        <p>${prod.desc}</p>
        <p class="precio">${formatearPrecio(prod.precio)}</p>
        <button type="button" class="btn-agregar" data-id="${prod.id}">Añadir al Carrito</button>
    `;

    tarjeta.querySelector(".imagen-placeholder").addEventListener("click", () => {
        localStorage.setItem("productoSeleccionado", JSON.stringify(prod));
        window.location.href = `producto.html?id=${encodeURIComponent(prod.id)}`;
    });

    tarjeta.querySelector("h3").addEventListener("click", () => {
        localStorage.setItem("productoSeleccionado", JSON.stringify(prod));
        window.location.href = `producto.html?id=${encodeURIComponent(prod.id)}`;
    });

    tarjeta.querySelector(".btn-agregar").addEventListener("click", () => {
        agregarAlCarrito(prod.id, 1);
    });

    return tarjeta;
}

function renderizarGrilla(contenedor, listaProductos, mensajeVacio) {
    if (!contenedor) return;

    contenedor.innerHTML = "";

    if (errorCatalogo) {
        contenedor.innerHTML = `<p>${errorCatalogo}</p>`;
        return;
    }

    if (!listaProductos.length) {
        contenedor.innerHTML = `<p>${mensajeVacio || "No hay productos disponibles."}</p>`;
        return;
    }

    listaProductos.forEach((prod) => {
        contenedor.appendChild(crearTarjetaProducto(prod));
    });
}

function agregarAlCarrito(productoId, cantidad) {
    const prod = catalogoActual.find((item) => item.id === String(productoId));
    if (!prod) return;

    const carrito = obtenerCarrito();
    const existente = carrito.find((item) => item.id === prod.id);

    if (existente) {
        existente.cantidad += Number(cantidad) || 1;
    } else {
        carrito.push({
            id: prod.id,
            nombre: prod.nombre,
            emoji: prod.emoji,
            precio: prod.precio,
            cantidad: Number(cantidad) || 1
        });
    }

    guardarCarrito(carrito);
}

function renderizarDetalleProducto() {
    const contenedorDetalle = document.getElementById("detalle-producto");
    if (!contenedorDetalle) return;

    if (errorCatalogo) {
        contenedorDetalle.innerHTML = `<div class="detalle-card"><p>${errorCatalogo}</p></div>`;
        return;
    }

    const params = new URLSearchParams(window.location.search);
    const idParam = params.get("id");
    let prod = catalogoActual.find((item) => item.id === idParam);

    if (!prod) {
        try {
            const guardado = JSON.parse(localStorage.getItem("productoSeleccionado"));
            if (guardado && guardado.id) {
                prod = catalogoActual.find((item) => item.id === guardado.id) || guardado;
            }
        } catch (_) {
            prod = null;
        }
    }

    if (!prod && catalogoActual.length) {
        prod = catalogoActual[0];
    }

    if (!prod) {
        contenedorDetalle.innerHTML = `<div class="detalle-card"><p>Producto no encontrado.</p></div>`;
        return;
    }

    localStorage.setItem("productoSeleccionado", JSON.stringify(prod));

    contenedorDetalle.innerHTML = `
        <div class="detalle-card">
            <div class="detalle-imagen">${prod.emoji}</div>
            <div class="detalle-info">
                <h2>${prod.nombre}</h2>
                <p class="detalle-precio">${formatearPrecio(prod.precio)}</p>
                <p class="detalle-desc">${prod.desc}</p>
                <div class="detalle-acciones">
                    <div class="cantidad-grupo">
                        <label for="cantidad-producto">Cantidad</label>
                        <div class="controles-cantidad">
                            <button type="button" id="btn-restar-detalle" class="btn-cantidad" aria-label="Disminuir cantidad">-</button>
                            <input type="number" id="cantidad-producto" min="1" value="1">
                            <button type="button" id="btn-sumar-detalle" class="btn-cantidad" aria-label="Aumentar cantidad">+</button>
                        </div>
                    </div>
                    <button type="button" id="btn-agregar-detalle" class="btn-agregar btn-agregar-detalle">Añadir al Carrito</button>
                </div>
            </div>
        </div>
    `;

    const inputCant = document.getElementById("cantidad-producto");
    const btnRestar = document.getElementById("btn-restar-detalle");
    const btnSumar = document.getElementById("btn-sumar-detalle");
    const btnAgregar = document.getElementById("btn-agregar-detalle");

    const leerCantidad = () => Math.max(1, parseInt(inputCant ? inputCant.value : "1", 10) || 1);

    if (btnRestar && inputCant) {
        btnRestar.addEventListener("click", () => {
            inputCant.value = Math.max(1, leerCantidad() - 1);
        });
    }

    if (btnSumar && inputCant) {
        btnSumar.addEventListener("click", () => {
            inputCant.value = leerCantidad() + 1;
        });
    }

    if (inputCant) {
        inputCant.addEventListener("change", () => {
            inputCant.value = leerCantidad();
        });
    }

    if (btnAgregar) {
        btnAgregar.addEventListener("click", () => {
            agregarAlCarrito(prod.id, leerCantidad());
        });
    }
}

function renderizarCarrito() {
    const listaCarrito = document.getElementById("lista-carrito");
    const subtotalCarrito = document.getElementById("subtotal-carrito");
    const envioCarrito = document.getElementById("envio-carrito");
    const totalCarrito = document.getElementById("total-carrito");
    if (!listaCarrito) return;

    const carrito = obtenerCarrito();
    listaCarrito.innerHTML = "";

    if (!carrito.length) {
        listaCarrito.innerHTML = `<p>Tu carrito está vacío.</p>`;
        if (subtotalCarrito) subtotalCarrito.textContent = formatearPrecio(0);
        if (envioCarrito) envioCarrito.textContent = formatearPrecio(0);
        if (totalCarrito) totalCarrito.textContent = formatearPrecio(0);
        return;
    }

    let subtotalTotal = 0;

    carrito.forEach((item, index) => {
        const precioUnit = Number(item.precio) || 0;
        const cantidad = Number(item.cantidad) || 0;
        const subtotal = precioUnit * cantidad;
        subtotalTotal += subtotal;

        const fila = document.createElement("div");
        fila.className = "item-carrito";
        fila.innerHTML = `
            <div class="imagen-mini">${item.emoji || "🧸"}</div>
            <div class="detalles-item">
                <h3>${item.nombre}</h3>
                <p class="precio-item">${formatearPrecio(subtotal)}</p>
            </div>
            <div class="controles-cantidad">
                <button type="button" class="btn-cantidad btn-restar">-</button>
                <input type="number" min="1" value="${cantidad}" readonly>
                <button type="button" class="btn-cantidad btn-sumar">+</button>
            </div>
            <button type="button" class="btn-eliminar">✕</button>
        `;

        fila.querySelector(".btn-restar").addEventListener("click", () => {
            const actual = obtenerCarrito();
            if (!actual[index]) return;
            if (actual[index].cantidad > 1) {
                actual[index].cantidad -= 1;
            } else {
                actual.splice(index, 1);
            }
            guardarCarrito(actual);
            renderizarCarrito();
        });

        fila.querySelector(".btn-sumar").addEventListener("click", () => {
            const actual = obtenerCarrito();
            if (!actual[index]) return;
            actual[index].cantidad += 1;
            guardarCarrito(actual);
            renderizarCarrito();
        });

        fila.querySelector(".btn-eliminar").addEventListener("click", () => {
            const actual = obtenerCarrito();
            actual.splice(index, 1);
            guardarCarrito(actual);
            renderizarCarrito();
        });

        listaCarrito.appendChild(fila);
    });

    if (subtotalCarrito) subtotalCarrito.textContent = formatearPrecio(subtotalTotal);
    if (envioCarrito) envioCarrito.textContent = formatearPrecio(0);
    if (totalCarrito) totalCarrito.textContent = formatearPrecio(subtotalTotal);
}

function renderizarResumenOrdenConPago(orden) {
    const estadoPedido = document.getElementById("estado-pedido");
    if (!estadoPedido || !orden) return;

    const yaPagada = orden.estado === "pagado";

    estadoPedido.innerHTML = `
        <p>Orden <strong>${orden.order_id}</strong> | Estado: <strong>${orden.estado}</strong> | Total: <strong>${formatearPrecio(orden.total)}</strong></p>
        ${yaPagada ? "" : `<button type="button" id="btn-confirmar-pago" class="btn-agregar">Confirmar Pago (${orden.order_id})</button>`}
        <div id="resultado-pago"></div>
    `;

    const btnPago = document.getElementById("btn-confirmar-pago");
    if (btnPago) {
        btnPago.addEventListener("click", () => confirmarPagoOrden(orden));
    }
}

async function confirmarPagoOrden(orden) {
    const resultadoPago = document.getElementById("resultado-pago");
    const btnPago = document.getElementById("btn-confirmar-pago");
    if (!resultadoPago || !orden) return;

    if (btnPago) btnPago.disabled = true;
    resultadoPago.innerHTML = `<p>Procesando pago...</p>`;

    try {
        const respuesta = await fetch(`${PAYMENTS_API_URL}/api/v1/payments`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "Accept": "application/json"
            },
            body: JSON.stringify({
                order_id: orden.order_id,
                client_id: orden.client_id || "CLI-001",
                monto: Number(orden.total) || 0,
                metodo_pago: "tarjeta"
            })
        });

        const data = await respuesta.json().catch(() => ({}));

        if (!respuesta.ok) {
            const detalle = formatearDetalleError(data, respuesta.status);
            resultadoPago.innerHTML = `<p>No se pudo confirmar el pago: ${detalle}</p>`;
            if (btnPago) btnPago.disabled = false;
            return;
        }

        const ordenActualizada = { ...orden, estado: data.estado_orden || data.estado || "pagado" };
        localStorage.setItem("ultimaOrdenHappyKids", JSON.stringify(ordenActualizada));
        renderizarResumenOrdenConPago(ordenActualizada);
        const nuevoResultado = document.getElementById("resultado-pago");
        if (nuevoResultado) {
            nuevoResultado.innerHTML = `<p>Pago <strong>${data.payment_id || "confirmado"}</strong> aprobado.</p>`;
        }
    } catch (error) {
        resultadoPago.innerHTML = `<p>Error de conexión con el servicio de pagos (${error.message}).</p>`;
        if (btnPago) btnPago.disabled = false;
    }
}

async function crearPedidoDesdeCarrito() {
    const estadoPedido = document.getElementById("estado-pedido");
    const botonPagar = document.getElementById("btn-proceder-pago");
    const carrito = obtenerCarrito();

    if (!estadoPedido) return;

    if (!carrito.length) {
        estadoPedido.innerHTML = `<p>Agrega al menos un juguete antes de crear el pedido.</p>`;
        return;
    }

    const payload = {
        client_id: "CLI-001",
        items: carrito.map((item) => ({
            producto_id: String(item.id),
            cantidad: Number(item.cantidad) || 1
        }))
    };

    if (botonPagar) botonPagar.disabled = true;
    estadoPedido.innerHTML = `<p>Procesando pedido y reservando stock...</p>`;

    try {
        const respuesta = await fetch(`${ORDERS_API_URL}/api/v1/orders`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "Accept": "application/json"
            },
            body: JSON.stringify(payload)
        });

        const data = await respuesta.json().catch(() => ({}));

        if (!respuesta.ok) {
            const detalle = formatearDetalleError(data, respuesta.status);
            estadoPedido.innerHTML = `<p>No se pudo crear el pedido: ${detalle}</p>`;
            return;
        }

        localStorage.setItem("ultimaOrdenHappyKids", JSON.stringify(data));
        guardarCarrito([]);
        renderizarCarrito();
        renderizarResumenOrdenConPago(data);
    } catch (error) {
        estadoPedido.innerHTML = `<p>Error de conexión con el servicio de pedidos (${error.message}).</p>`;
    } finally {
        if (botonPagar) botonPagar.disabled = false;
    }
}

function configurarCheckout() {
    const botonPagar = document.getElementById("btn-proceder-pago");
    if (!botonPagar) return;
    botonPagar.addEventListener("click", crearPedidoDesdeCarrito);

    try {
        const ultimaOrden = JSON.parse(localStorage.getItem("ultimaOrdenHappyKids"));
        if (ultimaOrden && ultimaOrden.order_id) {
            renderizarResumenOrdenConPago(ultimaOrden);
        }
    } catch (_) {
    }
}

function configurarFiltrosCatalogo() {
    const grillaCatalogo = document.getElementById("grilla-catalogo");
    if (!grillaCatalogo) return;

    const inputBuscar = document.getElementById("buscar-producto");
    const checkboxesEdad = Array.from(document.querySelectorAll(".filtro-edad"));
    const checkboxesCategoria = Array.from(document.querySelectorAll(".filtro-categoria"));
    const rangePrecio = document.getElementById("filtro-precio");
    const labelPrecioMax = document.getElementById("valor-precio-max");

    const aplicarFiltros = () => {
        const texto = (inputBuscar ? inputBuscar.value : "").trim().toLowerCase();
        const edadesSeleccionadas = checkboxesEdad.filter((cb) => cb.checked).map((cb) => cb.value);
        const categoriasSeleccionadas = checkboxesCategoria.filter((cb) => cb.checked).map((cb) => cb.value);
        const precioMax = rangePrecio ? Number(rangePrecio.value) : 50000;

        if (labelPrecioMax) {
            labelPrecioMax.textContent = formatearPrecio(precioMax);
        }

        const filtrados = catalogoActual.filter((prod) => {
            const coincideTexto =
                !texto ||
                prod.nombre.toLowerCase().includes(texto) ||
                prod.desc.toLowerCase().includes(texto);

            const coincideEdad =
                !edadesSeleccionadas.length ||
                edadesSeleccionadas.some((edad) => prod.edades.includes(edad));

            const coincideCategoria =
                !categoriasSeleccionadas.length ||
                categoriasSeleccionadas.some((cat) => prod.categorias.includes(cat));

            const coincidePrecio = prod.precio <= precioMax;

            return coincideTexto && coincideEdad && coincideCategoria && coincidePrecio;
        });

        renderizarGrilla(grillaCatalogo, filtrados, "No se encontraron juguetes con ese filtro.");
    };

    renderizarGrilla(grillaCatalogo, catalogoActual, "No hay productos disponibles.");

    if (inputBuscar) inputBuscar.addEventListener("input", aplicarFiltros);
    checkboxesEdad.forEach((cb) => cb.addEventListener("change", aplicarFiltros));
    checkboxesCategoria.forEach((cb) => cb.addEventListener("change", aplicarFiltros));
    if (rangePrecio) rangePrecio.addEventListener("input", aplicarFiltros);
}

document.addEventListener("DOMContentLoaded", async () => {
    actualizarContadorCarrito();
    await cargarCatalogoDesdeBackend();

    const grillaDestacados = document.getElementById("grilla-destacados");
    if (grillaDestacados) {
        renderizarGrilla(grillaDestacados, catalogoActual, "No hay productos destacados disponibles.");
    }

    configurarFiltrosCatalogo();
    renderizarDetalleProducto();
    renderizarCarrito();
    configurarCheckout();
});