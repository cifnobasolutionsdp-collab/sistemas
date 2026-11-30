/* Recalcula el carrito en el servidor con los precios de catalogo.js.
   Nunca se confía en el precio que manda el navegador. */
const { PRODUCTS, TIENDA } = require("../../../catalogo.js");
const bySku = Object.fromEntries(PRODUCTS.map(p => [p.k, p]));

function nombreBonito(n) {
  return n.length > 120 ? n.slice(0, 117) + "…" : n;
}

function preciarCarrito(items, entrega) {
  if (!Array.isArray(items) || !items.length) return { error: "El carrito está vacío." };
  if (items.length > 60) return { error: "Demasiados productos en un solo pedido." };
  const lineas = [];
  for (const it of items) {
    const p = bySku[it && it.k];
    const q = Number(it && it.q);
    if (!p) return { error: `El producto ${it && it.k} ya no está en el catálogo.` };
    if (p.p == null) return { error: `${p.k} todavía no tiene precio; no se puede pagar en línea.` };
    if (!Number.isInteger(q) || q < 1 || q > TIENDA.maxPiezasPorProducto) return { error: `Cantidad no válida para ${p.k}.` };
    lineas.push({ sku: p.k, nombre: nombreBonito(p.n), precio: p.p, cantidad: q, enTransito: p.st === 0 });
  }
  const subtotal = lineas.reduce((s, l) => s + l.precio * l.cantidad, 0);
  let envio = 0;
  if (entrega === "domicilio" && TIENDA.envioDomicilio > 0) {
    envio = TIENDA.envioGratisDesde > 0 && subtotal >= TIENDA.envioGratisDesde ? 0 : TIENDA.envioDomicilio;
  }
  return { lineas, subtotal, envio, total: subtotal + envio };
}

function limpiar(v, max = 200) {
  return String(v == null ? "" : v).replace(/[\u0000-\u001f]/g, " ").trim().slice(0, max);
}

function respuesta(statusCode, body) {
  return { statusCode, headers: { "Content-Type": "application/json", "Cache-Control": "no-store" }, body: JSON.stringify(body) };
}

function origen(event) {
  return process.env.URL || `https://${event.headers.host}`;
}

module.exports = { preciarCarrito, limpiar, respuesta, origen };
