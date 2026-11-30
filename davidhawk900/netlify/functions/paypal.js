/* PayPal Checkout: crea y captura órdenes. El botón de PayPal también ofrece "Tarjeta de débito o crédito" sin cuenta PayPal.
   Variables de entorno en Netlify:
     PAYPAL_CLIENT_ID, PAYPAL_CLIENT_SECRET   credenciales de tu app en developer.paypal.com (obligatorias)
     PAYPAL_ENV                               "live" para cobrar de verdad; cualquier otro valor usa sandbox (pruebas) */
const { preciarCarrito, limpiar, respuesta } = require("./lib/carrito");

const API = () => process.env.PAYPAL_ENV === "live" ? "https://api-m.paypal.com" : "https://api-m.sandbox.paypal.com";
const dinero = v => ({ currency_code: "MXN", value: v.toFixed(2) });

async function token() {
  const auth = Buffer.from(`${process.env.PAYPAL_CLIENT_ID}:${process.env.PAYPAL_CLIENT_SECRET}`).toString("base64");
  const r = await fetch(`${API()}/v1/oauth2/token`, {
    method: "POST",
    headers: { Authorization: `Basic ${auth}`, "Content-Type": "application/x-www-form-urlencoded" },
    body: "grant_type=client_credentials"
  });
  if (!r.ok) throw new Error("No se pudo autenticar con PayPal");
  return (await r.json()).access_token;
}

exports.handler = async (event) => {
  if (event.httpMethod !== "POST") return respuesta(405, { error: "Método no permitido" });
  if (!process.env.PAYPAL_CLIENT_ID || !process.env.PAYPAL_CLIENT_SECRET) return respuesta(503, { error: "PayPal aún no está configurado en el servidor." });

  let body;
  try { body = JSON.parse(event.body || "{}"); } catch { return respuesta(400, { error: "Solicitud no válida." }); }

  try {
    const t = await token();
    const headers = { Authorization: `Bearer ${t}`, "Content-Type": "application/json" };

    if (body.accion === "crear") {
      const entrega = body.entrega === "domicilio" ? "domicilio" : "tienda";
      const carrito = preciarCarrito(body.items, entrega);
      if (carrito.error) return respuesta(400, { error: carrito.error });
      const folio = limpiar(body.folio, 20);
      const orden = {
        intent: "CAPTURE",
        purchase_units: [{
          reference_id: folio || "pedido",
          invoice_id: folio || undefined,
          description: `Pedido ${folio} davidhawk900`,
          custom_id: limpiar(`${body.nombre || ""} | ${body.telefono || ""} | ${body.ciudad || ""} | ${entrega}`, 127),
          amount: { ...dinero(carrito.total), breakdown: { item_total: dinero(carrito.subtotal), shipping: dinero(carrito.envio) } },
          items: carrito.lineas.map(l => ({ name: l.nombre.slice(0, 127), sku: l.sku, quantity: String(l.cantidad), unit_amount: dinero(l.precio), category: "PHYSICAL_GOODS" }))
        }],
        application_context: { brand_name: "davidhawk900", locale: "es-MX", shipping_preference: entrega === "domicilio" ? "GET_FROM_FILE" : "NO_SHIPPING" }
      };
      const r = await fetch(`${API()}/v2/checkout/orders`, { method: "POST", headers, body: JSON.stringify(orden) });
      const data = await r.json();
      if (!r.ok) { console.error("PayPal crear:", JSON.stringify(data)); return respuesta(502, { error: "No pudimos crear la orden de PayPal." }); }
      return respuesta(200, { id: data.id });
    }

    if (body.accion === "capturar") {
      const id = limpiar(body.id, 40);
      if (!/^[A-Z0-9]+$/.test(id)) return respuesta(400, { error: "Orden no válida." });
      const r = await fetch(`${API()}/v2/checkout/orders/${id}/capture`, { method: "POST", headers });
      const data = await r.json();
      if (!r.ok || data.status !== "COMPLETED") { console.error("PayPal capturar:", JSON.stringify(data)); return respuesta(502, { error: "El pago no se completó. No se hizo ningún cargo." }); }
      return respuesta(200, { estado: data.status, id: data.id, pagador: data.payer && data.payer.name && data.payer.name.given_name });
    }

    return respuesta(400, { error: "Acción no válida." });
  } catch (e) {
    console.error(e);
    return respuesta(502, { error: "PayPal no respondió. Intenta de nuevo en un momento." });
  }
};
