# davidhawk900

Tienda de simuladores MOZA, carreras, torneos y el podcast *Entre Juegos y Manzanas*.
Es un sitio estático con tres funciones de servidor para cobrar en línea. Está pensado para publicarse gratis en **Netlify**.

## Archivos
| Archivo | Para qué sirve |
|---|---|
| `index.html` | La página completa: tienda, carrito, configurador, eventos, torneo, ranking, podcast. |
| `catalogo.js` | **Única lista de precios.** La lee la página y también el servidor al cobrar. Aquí se configuran el envío y el IVA (`TIENDA`). |
| `img/` | Logo, banner y favicon. |
| `netlify/functions/stripe-checkout.js` | Crea el cobro de Stripe: tarjeta, Apple Pay, Google Pay, OXXO y meses sin intereses. |
| `netlify/functions/paypal.js` | Crea y confirma el cobro de PayPal, incluida la opción de tarjeta sin cuenta PayPal. |
| `netlify/functions/lib/carrito.js` | Recalcula el total con los precios de `catalogo.js`; ignora cualquier precio que mande el navegador. |
| `netlify.toml` | Configuración de Netlify (publica la carpeta y expone las funciones en `/api/...`). |

## Formas de pago
1. **Tarjeta, Apple Pay u OXXO (Stripe).** El cliente paga en la página segura de Stripe y regresa a la tienda con su folio.
2. **PayPal.** Botones de PayPal y de tarjeta de débito o crédito dentro del mismo pedido.
3. **Transferencia o pago en tienda.** Genera el pedido para enviarlo por WhatsApp o correo; no se cobra nada.

Mientras no actives Stripe o PayPal, esas opciones funcionan en **modo demostración** (muestran el pedido, no cobran).

## Cómo activarlo, paso a paso
1. **Netlify**: crea una cuenta en netlify.com → *Add new site* → *Import from Git* → elige este repositorio y pon **Base directory** = `davidhawk900`. (O arrastra la carpeta `davidhawk900` a *Netlify Drop*, aunque así no se instalan las funciones de pago; usa Git.)
2. **Stripe** (stripe.com, cuenta en México):
   - Activa en *Settings → Payment methods* las formas que quieras: tarjetas, Apple Pay, Google Pay, OXXO.
   - Copia tu **clave secreta** (`sk_test_…` para pruebas, `sk_live_…` para cobrar).
   - En Netlify → *Site configuration → Environment variables* agrega `STRIPE_SECRET_KEY`. Opcional: `STRIPE_MSI` = `1` para meses sin intereses.
   - En `index.html`, bloque `CONFIG.pagos`, cambia `stripe: true`.
3. **PayPal** (developer.paypal.com → *Apps & Credentials*):
   - Crea una app y copia **Client ID** y **Secret**.
   - En Netlify agrega `PAYPAL_CLIENT_ID`, `PAYPAL_CLIENT_SECRET` y, cuando quieras cobrar de verdad, `PAYPAL_ENV` = `live`.
   - En `index.html`, pon el Client ID en `CONFIG.pagos.paypalClientId` (el Client ID es público; el Secret **solo** va en Netlify).
4. **Prueba** con las tarjetas de prueba de Stripe (`4242 4242 4242 4242`) y una cuenta sandbox de PayPal antes de pasar a claves *live*.
5. **Dominio**: en Netlify → *Domain management* conecta `davidhawk900.com` cuando lo compres (Netlify da el certificado HTTPS gratis).

Nunca pongas claves secretas dentro de `index.html` ni en el repositorio.

## Otros ajustes
- `CONFIG.whatsapp`, `CONFIG.email`: tus datos de contacto.
- `CONFIG.podcast`: enlaces de Apple Podcasts, Spotify y YouTube.
- `TIENDA.envioDomicilio` / `envioGratisDesde` en `catalogo.js`: costo de envío que se cobra en línea (0 = se cotiza aparte).
- `TIENDA.ivaIncluido`: confirma con Quantum si el precio sugerido ya incluye IVA.
- Los eventos (`EVENTS`), pilotos (`PLAYERS`), tiempos (`TRACKS`) y premios (`PRIZES`) en `index.html` son ejemplos.
- Precios vigentes al 6-dic-2026: cuando llegue la lista nueva, actualiza `catalogo.js`.

## Dónde ver los pedidos pagados
- Stripe: *Payments* en dashboard.stripe.com (cada pago trae el folio `DH…`, nombre, teléfono, ciudad y forma de entrega).
- PayPal: *Actividad* en tu cuenta (el folio va como número de factura).
