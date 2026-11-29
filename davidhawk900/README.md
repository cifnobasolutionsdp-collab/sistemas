# davidhawk900

Sitio web estático (un solo archivo `index.html`, sin servidor ni base de datos) para la tienda de simuladores y la comunidad de simracing davidhawk900.

## Qué incluye
- **Tienda**: 66 productos de la lista Quantum del 26-nov-2026 con su precio sugerido de venta (MSRP), filtros por segmento, categoría, disponibilidad, búsqueda y orden. El carrito se guarda en el navegador.
- **Pedido**: al finalizar se genera un pedido con folio para enviarlo por WhatsApp o correo. No se cobra nada en línea.
- **Arma tu simulador**: configurador de base + volante + pedales + extras con total en vivo y medidor de torque.
- **Carreras y eventos**: calendario con cuenta regresiva e inscripción.
- **Torneos**: llave interactiva de 8 pilotos y premios.
- **Ranking**: tabla de tiempos por circuito y sistema de puntos (datos de ejemplo).
- **Semáforo de salida**: minijuego de tiempo de reacción.

## Antes de publicar
Edita el bloque `CONFIG` al inicio del `<script>` en `index.html`:
- `whatsapp`: tu número con lada de país, solo dígitos (ej. `5215512345678`).
- `email`: tu correo de ventas.
- `ivaIncluido`: confirma con Quantum si el MSRP incluye IVA.

Los eventos (`EVENTS`), pilotos (`PLAYERS`), tiempos (`TRACKS`) y premios (`PRIZES`) son ejemplos editables en el mismo archivo.
Los precios están vigentes hasta el 6-dic-2026; cuando cambie la lista, actualiza el arreglo `PRODUCTS`.

## Cómo publicarlo
Sube `index.html` a cualquier hosting estático: Netlify, Vercel, GitHub Pages o Cloudflare Pages (todos tienen plan gratuito) y conecta tu dominio `davidhawk900.com` cuando lo contrates.
