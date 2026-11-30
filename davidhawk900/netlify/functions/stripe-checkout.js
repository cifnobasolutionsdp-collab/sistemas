/* Crea una sesión de Stripe Checkout (tarjeta, Apple Pay / Google Pay, OXXO y lo que actives en tu panel de Stripe).
   Variables de entorno en Netlify:
     STRIPE_SECRET_KEY   sk_test_… para pruebas o sk_live_… para cobrar de verdad (obligatoria)
     STRIPE_MSI          "1" para ofrecer meses sin intereses con tarjeta (requiere cuenta de Stripe en México) */
const { preciarCarrito, limpiar, respuesta, origen } = require("./lib/carrito");

exports.handler = async (event) => {
  if (event.httpMethod !== "POST") return respuesta(405, { error: "Método no permitido" });
  const key = process.env.STRIPE_SECRET_KEY;
  if (!key) return respuesta(503, { error: "Stripe aún no está configurado en el servidor." });

  let body;
  try { body = JSON.parse(event.body || "{}"); } catch { return respuesta(400, { error: "Solicitud no válida." }); }

  const entrega = body.entrega === "domicilio" ? "domicilio" : "tienda";
  const carrito = preciarCarrito(body.items, entrega);
  if (carrito.error) return respuesta(400, { error: carrito.error });

  const folio = limpiar(body.folio, 20) || "DH" + Date.now().toString(36).toUpperCase();
  const base = origen(event);
  const f = new URLSearchParams();
  f.append("mode", "payment");
  f.append("locale", "es-419");
  f.append("success_url", `${base}/?pago=exito&metodo=stripe&folio=${encodeURIComponent(folio)}`);
  f.append("cancel_url", `${base}/?pago=cancelado`);
  f.append("client_reference_id", folio);
  f.append("phone_number_collection[enabled]", "true");
  if (body.email) f.append("customer_email", limpiar(body.email, 120));
  if (entrega === "domicilio") f.append("shipping_address_collection[allowed_countries][0]", "MX");

  carrito.lineas.forEach((l, i) => {
    f.append(`line_items[${i}][quantity]`, String(l.cantidad));
    f.append(`line_items[${i}][price_data][currency]`, "mxn");
    f.append(`line_items[${i}][price_data][unit_amount]`, String(Math.round(l.precio * 100)));
    f.append(`line_items[${i}][price_data][product_data][name]`, l.nombre);
    f.append(`line_items[${i}][price_data][product_data][metadata][sku]`, l.sku);
    if (l.enTransito) f.append(`line_items[${i}][price_data][product_data][description]`, "Preventa: se envía al llegar a almacén");
  });
  if (carrito.envio > 0) {
    const i = carrito.lineas.length;
    f.append(`line_items[${i}][quantity]`, "1");
    f.append(`line_items[${i}][price_data][currency]`, "mxn");
    f.append(`line_items[${i}][price_data][unit_amount]`, String(Math.round(carrito.envio * 100)));
    f.append(`line_items[${i}][price_data][product_data][name]`, "Envío a domicilio");
  }
  if (process.env.STRIPE_MSI === "1") f.append("payment_method_options[card][installments][enabled]", "true");

  const meta = { folio, nombre: body.nombre, telefono: body.telefono, ciudad: body.ciudad, entrega, notas: body.notas };
  for (const [k, v] of Object.entries(meta)) if (v) f.append(`metadata[${k}]`, limpiar(v, 450));
  f.append("payment_intent_data[description]", `Pedido ${folio} davidhawk900`);

  const r = await fetch("https://api.stripe.com/v1/checkout/sessions", {
    method: "POST",
    headers: { Authorization: `Bearer ${key}`, "Content-Type": "application/x-www-form-urlencoded" },
    body: f
  });
  const data = await r.json();
  if (!r.ok) {
    console.error("Stripe:", data.error && data.error.message);
    return respuesta(502, { error: "No pudimos iniciar el pago con Stripe. Intenta de nuevo o elige otro método." });
  }
  return respuesta(200, { url: data.url, folio });
};
