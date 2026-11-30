/* Catálogo davidhawk900 — UNA sola fuente de precios.
   La usan la página (navegador) y las funciones de pago (servidor), así nadie puede alterar un precio desde el navegador.
   Campos: s=segmento, b=marca, c=categoría, k=SKU, n=nombre, new=1 si es novedad,
   p=precio de venta en MXN (null = por anunciar), st=piezas en almacén, tr=piezas en tránsito, eta=llegada estimada.
   Fuente: lista Quantum Distribuidores del 26-nov-2026 (precio sugerido de venta), vigente al 6-dic-2026. */
var TIENDA = {
  moneda: "MXN",
  ivaIncluido: true,         // Confírmalo con tu lista: ¿el precio sugerido ya incluye IVA?
  envioDomicilio: 0,         // Costo de envío a domicilio en MXN que se cobra en línea (0 = gratis / se cotiza aparte)
  envioGratisDesde: 0,       // Si es > 0, el envío es gratis a partir de este subtotal
  maxPiezasPorProducto: 10
};

var PRODUCTS = [
  {"s":"carreras","b":"MOZA","c":"Bases direct drive","k":"RS080","n":"BASE R9 V3 WHEEL BASE","new":0,"p":7999,"st":0,"tr":9,"eta":"11 dic 2026"},
  {"s":"carreras","b":"MOZA","c":"Bases direct drive","k":"RS081","n":"R12 V2 WHEEL BASE","new":0,"p":12199,"st":0,"tr":7,"eta":"22 dic 2026"},
  {"s":"carreras","b":"MOZA","c":"Bases direct drive","k":"RS101","n":"BASE R16 ULTRA WHEEL BASE","new":1,"p":13699,"st":0,"tr":8,"eta":"11 dic 2026"},
  {"s":"carreras","b":"MOZA","c":"Bases direct drive","k":"RS090","n":"R21 ULTRA WHEEL BASE – 21NM TORQUE – BASE PROFESIONAL PARA SIM RACING","new":0,"p":19569,"st":0,"tr":8,"eta":"11 dic 2026"},
  {"s":"carreras","b":"MOZA","c":"Bases direct drive","k":"RS091","n":"R25 ULTRA 25NM – BASE DE VOLANTE PROFESIONAL PARA SIMULADOR","new":0,"p":24339,"st":0,"tr":5,"eta":"22 dic 2026"},
  {"s":"carreras","b":"MOZA","c":"Volantes","k":"RS046","n":"MOD ARO REDONDO 12 PULGADAS PARA VOLANTE ESX","new":1,"p":1629,"st":0,"tr":10,"eta":"11 dic 2026"},
  {"s":"carreras","b":"MOZA","c":"Volantes","k":"RS052","n":"VOLANTE ESX STEERING WHEEL PARA PC Y XBOX","new":1,"p":3499,"st":0,"tr":50,"eta":"11 dic 2026"},
  {"s":"carreras","b":"MOZA","c":"Volantes","k":"RS047","n":"KS FORMULA – VOLANTE ESTILO F1 PARA SIMULADOR DE CARRERAS","new":0,"p":5649,"st":0,"tr":55,"eta":"11 dic 2026"},
  {"s":"carreras","b":"MOZA","c":"Volantes","k":"RS057","n":"VOLANTE CS V2P STEERING WHEEL","new":0,"p":6229,"st":0,"tr":6,"eta":"11 dic 2026"},
  {"s":"carreras","b":"MOZA","c":"Volantes","k":"RS060","n":"VOLANTE TRUCK STEERING WHEEL","new":0,"p":6949,"st":0,"tr":13,"eta":"11 dic 2026"},
  {"s":"carreras","b":"MOZA","c":"Volantes","k":"RS093","n":"VOLANTE CS PRO STEERING WHEEL","new":1,"p":8659,"st":0,"tr":8,"eta":"11 dic 2026"},
  {"s":"carreras","b":"MOZA","c":"Volantes","k":"RS25","n":"VOLANTE RS V2 STEERING WHEEL LEATHER VERSION","new":0,"p":8999,"st":6,"tr":0,"eta":null},
  {"s":"carreras","b":"MOZA","c":"Volantes","k":"RS095","n":"KS PRO STEERING WHEEL – VOLANTE PROFESIONAL PARA SIM RACING","new":0,"p":9069,"st":0,"tr":35,"eta":"11 dic 2026"},
  {"s":"carreras","b":"MOZA","c":"Volantes","k":"RS056","n":"VOLANTE GS V2P STEERING WHEEL","new":0,"p":9959,"st":1,"tr":5,"eta":"11 dic 2026"},
  {"s":"carreras","b":"MOZA","c":"Volantes","k":"RS096","n":"VOLANTE REVUELTO SIM-RACING STEERING WHEEL","new":1,"p":10149,"st":0,"tr":3,"eta":"11 dic 2026"},
  {"s":"carreras","b":"MOZA","c":"Volantes","k":"RS068","n":"VOLANTE FSR2 FORMULA WHEEL","new":0,"p":16389,"st":3,"tr":0,"eta":null},
  {"s":"carreras","b":"MOZA","c":"Pedales","k":"RS103","n":"MÓDULO DE RETROALIMENTACIÓN HÁPTICA PHF","new":1,"p":739,"st":0,"tr":75,"eta":"11 dic 2026"},
  {"s":"carreras","b":"MOZA","c":"Pedales","k":"RS073","n":"PLACA DE ACELERADOR CRP2 FULL LENGTH","new":1,"p":959,"st":0,"tr":5,"eta":"11 dic 2026"},
  {"s":"carreras","b":"MOZA","c":"Pedales","k":"RS113","n":"KIT DE RENDIMIENTO ACELERADOR / EMBRAGUE SRP LITE2","new":1,"p":989,"st":0,"tr":5,"eta":"11 dic 2026"},
  {"s":"carreras","b":"MOZA","c":"Pedales","k":"RS107","n":"PEDAL SRP LITE2 CLUTCH PEDAL","new":1,"p":1179,"st":0,"tr":45,"eta":"11 dic 2026"},
  {"s":"carreras","b":"MOZA","c":"Pedales","k":"RS102","n":"KIT DE RETROALIMENTACIÓN HÁPTICA PARA…","new":1,"p":1219,"st":0,"tr":55,"eta":"11 dic 2026"},
  {"s":"carreras","b":"MOZA","c":"Pedales","k":"RS108","n":"KIT DE RENDIMIENTO DE FRENO SRP LITE2","new":1,"p":1219,"st":0,"tr":5,"eta":"11 dic 2026"},
  {"s":"carreras","b":"MOZA","c":"Pedales","k":"RS099","n":"SRP2 CLUTCH PEDAL","new":0,"p":1329,"st":0,"tr":20,"eta":"11 dic 2026"},
  {"s":"carreras","b":"MOZA","c":"Pedales","k":"RS067","n":"CRP2 CLUTCH PEDAL","new":0,"p":2869,"st":0,"tr":13,"eta":"11 dic 2026"},
  {"s":"carreras","b":"MOZA","c":"Pedales","k":"RS083","n":"PLACA BASE PARA MBOOSTER","new":1,"p":2899,"st":0,"tr":5,"eta":"11 dic 2026"},
  {"s":"carreras","b":"MOZA","c":"Pedales","k":"RS098","n":"SRP2 RACING PEDALS","new":0,"p":4169,"st":0,"tr":25,"eta":"11 dic 2026"},
  {"s":"carreras","b":"MOZA","c":"Pedales","k":"RS11","n":"SRP DOUBLE PEDALS WITH BASE","new":0,"p":4309,"st":0,"tr":0,"eta":null},
  {"s":"carreras","b":"MOZA","c":"Pedales","k":"RS066","n":"CRP2 PEDALS (THROTTLE + BRAKE)","new":0,"p":10699,"st":0,"tr":5,"eta":"11 dic 2026"},
  {"s":"carreras","b":"MOZA","c":"Pedales","k":"RS082","n":"PAQUETE MBOOSTER ACTIVE PEDAL BUNDLE","new":0,"p":20799,"st":1,"tr":7,"eta":"11 dic 2026"},
  {"s":"carreras","b":"MOZA","c":"Pedales","k":"RS076","n":"PEDAL MBOOSTER ACTIVE PEDAL","new":0,"p":22219,"st":0,"tr":1,"eta":"22 dic 2026"},
  {"s":"carreras","b":"MOZA","c":"Tableros","k":"RS032","n":"TABLERO ES FORMULA MOD","new":0,"p":1089,"st":0,"tr":19,"eta":"11 dic 2026"},
  {"s":"carreras","b":"MOZA","c":"Tableros","k":"RS072","n":"TABLERO CM2 RACING DASH","new":0,"p":5119,"st":0,"tr":2,"eta":"22 dic 2026"},
  {"s":"carreras","b":"MOZA","c":"Bundles y simuladores completos","k":"RS053","n":"PAQUETE R3 RACING SIMULATOR PARA XBOX Y PC","new":0,"p":7479,"st":0,"tr":150,"eta":"11 dic 2026"},
  {"s":"carreras","b":"MOZA","c":"Bundles y simuladores completos","k":"RS105","n":"SIMULADOR R5 PRO RACING SIMULATOR","new":1,"p":10339,"st":0,"tr":61,"eta":"11 dic 2026"},
  {"s":"carreras","b":"MOZA","c":"Bundles y simuladores completos","k":"RS20","n":"PACK R5 RACING SIMULATOR BUNDLE (R5 BASE + ES WHEEL + SR-P LITE PEDAL + 15 DEGREE DESKTOP MOUNTING)","new":0,"p":10699,"st":0,"tr":0,"eta":null},
  {"s":"carreras","b":"MOZA","c":"Bundles y simuladores completos","k":"RS112","n":"SIMULADOR R5 PRO TRUCK DRIVING SIMULATOR","new":1,"p":12769,"st":0,"tr":32,"eta":"11 dic 2026"},
  {"s":"carreras","b":"MOZA","c":"Bundles y simuladores completos","k":"RS071","n":"PAQUETE TRUCKING BUNDLE (R5 BASE + TSW TRUCK WHEEL + SR-P LITE PEDAL + CLAMP PARA VOLANTE TRUCK)","new":0,"p":13619,"st":0,"tr":0,"eta":null},
  {"s":"carreras","b":"MOZA","c":"Accesorios","k":"RS069","n":"KIT DE RENDIMIENTO CRP2","new":1,"p":799,"st":0,"tr":5,"eta":"11 dic 2026"},
  {"s":"carreras","b":"MOZA","c":"Accesorios","k":"RS089","n":"PLACA DE MONTAJE UNIVERSAL","new":1,"p":919,"st":0,"tr":5,"eta":"11 dic 2026"},
  {"s":"carreras","b":"MOZA","c":"Accesorios","k":"RS100","n":"SRP2 REAR SUPPORT BRACKET","new":0,"p":959,"st":7,"tr":5,"eta":"11 dic 2026"},
  {"s":"carreras","b":"MOZA","c":"Accesorios","k":"RS063","n":"BOTÓN DE PARO DE EMERGENCIA E-STOP","new":1,"p":1099,"st":0,"tr":10,"eta":"11 dic 2026"},
  {"s":"carreras","b":"MOZA","c":"Accesorios","k":"RS079","n":"PERILLA PARA ACTIVE SHIFTER","new":1,"p":1139,"st":0,"tr":15,"eta":"11 dic 2026"},
  {"s":"carreras","b":"MOZA","c":"Accesorios","k":"RS094","n":"PADDLES ADD-ON KIT","new":1,"p":1219,"st":0,"tr":10,"eta":"11 dic 2026"},
  {"s":"carreras","b":"MOZA","c":"Accesorios","k":"RS050","n":"UNIVERSAL HUB KIT","new":1,"p":1249,"st":0,"tr":10,"eta":"11 dic 2026"},
  {"s":"carreras","b":"MOZA","c":"Accesorios","k":"RS12","n":"ABRAZADERA R9 TABLE CLAMP","new":0,"p":1249,"st":4,"tr":10,"eta":"22 dic 2026"},
  {"s":"carreras","b":"MOZA","c":"Accesorios","k":"RS07","n":"ADAPTADOR QUICK RELEASE 70MM","new":1,"p":1329,"st":0,"tr":15,"eta":"11 dic 2026"},
  {"s":"carreras","b":"MOZA","c":"Accesorios","k":"MP003","n":"KIT DE ADAPTADORES DE PERFIL HMA","new":1,"p":1419,"st":0,"tr":10,"eta":"11 dic 2026"},
  {"s":"carreras","b":"MOZA","c":"Accesorios","k":"RS062","n":"ABRAZADERA CLAMP PARA VOLANTE TRUCK","new":0,"p":1399,"st":0,"tr":10,"eta":"11 dic 2026"},
  {"s":"carreras","b":"MOZA","c":"Accesorios","k":"RS31","n":"FRENO DE MANO HBP HANDBRAKE","new":0,"p":2499,"st":1,"tr":5,"eta":"22 dic 2026"},
  {"s":"carreras","b":"MOZA","c":"Accesorios","k":"RS061","n":"BARRA DE EXTENSIÓN PARA BASE","new":1,"p":2669,"st":0,"tr":10,"eta":"11 dic 2026"},
  {"s":"carreras","b":"MOZA","c":"Accesorios","k":"RS039","n":"PALANCA DE CAMBIOS HGP SHIFTER","new":0,"p":3499,"st":0,"tr":20,"eta":"11 dic 2026"},
  {"s":"carreras","b":"MOZA","c":"Accesorios","k":"RS065","n":"MULTIFUNCIONAL MULTI-FUNCTION STALKS","new":0,"p":5229,"st":0,"tr":20,"eta":"11 dic 2026"},
  {"s":"carreras","b":"MOZA","c":"Accesorios","k":"RS059","n":"SGP SHIFTER (palanca de cambios secuencial)","new":0,"p":null,"st":0,"tr":15,"eta":"22 dic 2026"},
  {"s":"carreras","b":"TRAK RACER","c":"Rigs / cockpits","k":"TRX-SIM-AUTO","n":"TRX V2 RACING SIMULATOR (cockpit completo)","new":0,"p":119000,"st":1,"tr":0,"eta":null},
  {"s":"vuelo","b":"MOZA","c":"Bases y controles de vuelo","k":"AS002","n":"MH16 FLIGHTSTICK","new":1,"p":2479,"st":0,"tr":2,"eta":"11 dic 2026"},
  {"s":"vuelo","b":"MOZA","c":"Bases y controles de vuelo","k":"AS017","n":"AB6 FLIGHT SIMULATOR BASE – CONTROL PROFESIONAL PARA SIMULADOR DE VUELO","new":0,"p":10659,"st":1,"tr":6,"eta":"22 dic 2026"},
  {"s":"vuelo","b":"MOZA","c":"Bases y controles de vuelo","k":"AS001","n":"AB9 FORCE FEEDBACK – BASE AVANZADA PARA SIMULADOR DE VUELO","new":0,"p":12859,"st":0,"tr":3,"eta":"22 dic 2026"},
  {"s":"vuelo","b":"MOZA","c":"Simuladores (llegan por primera vez)","k":"AS003","n":"MÓDULO DE EJE Z","new":0,"p":null,"st":0,"tr":8,"eta":"22 dic 2026"},
  {"s":"vuelo","b":"MOZA","c":"Simuladores (llegan por primera vez)","k":"AS008","n":"PANEL DE ACELERADOR MTP","new":0,"p":null,"st":0,"tr":4,"eta":"22 dic 2026"},
  {"s":"vuelo","b":"MOZA","c":"Simuladores (llegan por primera vez)","k":"AS012","n":"YOKE MFY","new":0,"p":null,"st":0,"tr":6,"eta":"22 dic 2026"},
  {"s":"vuelo","b":"MOZA","c":"Simuladores (llegan por primera vez)","k":"AS015","n":"MÓDULO DE ACELERADOR TQB","new":0,"p":null,"st":0,"tr":8,"eta":"22 dic 2026"},
  {"s":"vuelo","b":"MOZA","c":"Simuladores (llegan por primera vez)","k":"AS016","n":"MÓDULO DE ACELERADOR TQA","new":0,"p":null,"st":0,"tr":8,"eta":"22 dic 2026"},
  {"s":"vuelo","b":"MOZA","c":"Simuladores (llegan por primera vez)","k":"AS019","n":"PEDALES DE TIMÓN MRP","new":0,"p":null,"st":0,"tr":6,"eta":"22 dic 2026"},
  {"s":"vuelo","b":"MOZA","c":"Simuladores (llegan por primera vez)","k":"AS033","n":"BASE DE YOKE AY90 FORCE FEEDBACK","new":0,"p":null,"st":0,"tr":4,"eta":"22 dic 2026"},
  {"s":"vuelo","b":"MOZA","c":"Simuladores (llegan por primera vez)","k":"MP001","n":"ACTUADOR DE MOVIMIENTO HMA150","new":0,"p":null,"st":0,"tr":3,"eta":"22 dic 2026"},
  {"s":"otros","b":"MOZA","c":"Simulador agrícola","k":"RS104","n":"CONSOLA DE TRACTOR FARMING CONTROL SYSTEM","new":0,"p":null,"st":0,"tr":3,"eta":"22 dic 2026"}
];

if (typeof module !== "undefined") module.exports = { PRODUCTS, TIENDA };
