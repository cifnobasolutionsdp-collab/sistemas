"""Lista de verificación de cálculo, publicación y transparencia del CAT.

Los numerales de Banco de México citan la Circular 21/2009 según la modificó la
Circular 14/2026 (DOF 13-nov-2026, en vigor el 16-nov-2027). Los requisitos de
CONDUSEF son una guía de referencia: contrástelos con las disposiciones de
transparencia vigentes aplicables a cada tipo de entidad.
"""
from __future__ import annotations

from datetime import date

from .cat import FECHA_REFORMA, LEYENDA_GARANTIA

ENTIDADES = {
    "sofom_enr": {
        "nombre": "SOFOM Entidad No Regulada (SOFOM E.N.R.)",
        "corto": "SOFOM E.N.R.",
        "ley": "Ley General de Organizaciones y Actividades Auxiliares del Crédito (LGOAAC)",
        "supervisor": "CONDUSEF (transparencia y usuarios) · CNBV (PLD/FT) · Banxico (CAT)",
        "condusef": "Disposiciones de transparencia de la CONDUSEF para SOFOM E.N.R.",
        "usuario": "cliente",
    },
    "sofom_er": {
        "nombre": "SOFOM Entidad Regulada (SOFOM E.R.)",
        "corto": "SOFOM E.R.",
        "ley": "Ley General de Organizaciones y Actividades Auxiliares del Crédito (LGOAAC)",
        "supervisor": "CNBV (supervisión) · CONDUSEF (transparencia y usuarios) · Banxico (CAT)",
        "condusef": "Disposiciones de transparencia de la CONDUSEF para instituciones de crédito y SOFOM E.R.",
        "usuario": "cliente",
    },
    "socap": {
        "nombre": "Sociedad Cooperativa de Ahorro y Préstamo (SOCAP)",
        "corto": "SOCAP",
        "ley": "Ley para Regular las Actividades de las Sociedades Cooperativas de Ahorro y Préstamo (LRASCAP)",
        "supervisor": "CNBV (supervisión) · CONDUSEF (transparencia y usuarios) · Banxico (CAT)",
        "condusef": "Disposiciones de transparencia de la CONDUSEF aplicables a las SOCAP",
        "usuario": "socio",
    },
}

C14 = "Circ. 21/2009 mod. por Circ. 14/2026"
LTOSF = "LTOSF"


def requisitos(entidad: str, fecha: date) -> list[dict]:
    """Requisitos agrupados. ``nuevo`` marca lo que introduce o modifica la Circular 14/2026."""
    reforma = fecha >= FECHA_REFORMA
    e = ENTIDADES[entidad]
    u = e["usuario"]
    cond = "CONDUSEF — " + e["condusef"]
    r: list[dict] = []

    def add(grupo, requisito, detalle, fuente, nuevo=False, aplica=True):
        r.append({"grupo": grupo, "requisito": requisito, "detalle": detalle, "fuente": fuente,
                  "nuevo": nuevo, "aplica": aplica, "vigente": (not nuevo) or reforma})

    g = "1. Alcance y definiciones"
    add(g, "Entidades obligadas",
        "La Circular 14/2026 nombra expresamente a las SOFOM reguladas y no reguladas y a las sociedades "
        "cooperativas de ahorro y préstamo.", C14 + ", num. 1 (Entidades)", nuevo=True)
    add(g, "Producto Específico",
        "Unidad sobre la que se calcula y publica el CAT: productos con un mismo nombre comercial o, en una "
        "campaña con mejores condiciones, el subconjunto de créditos al que aplica la oferta.",
        C14 + ", num. 1", nuevo=True)
    add(g, "TIIE de Fondeo",
        "TIIE a plazo de un día hábil que publica Banxico (Circular 3/2012). Se usa para valuar las garantías "
        "en efectivo.", C14 + ", num. 1", nuevo=True)

    g = "2. Cálculo del CAT"
    add(g, "Fórmula",
        "Igualar el valor presente de las disposiciones (Aj) con el de los pagos (Bk); el CAT es la tasa anual "
        "que resuelve la ecuación.", "Circ. 21/2009, num. 4.1")
    add(g, "Costos financiados",
        "Lo que se financie para cubrir comisiones, seguros o cualquier costo exigido se suma a la disposición "
        "y se registra como pago en una sola exhibición a la firma (o cuando sea exigible de contado).",
        C14 + ", num. 4.2 a)", nuevo=True)
    add(g, "Comisiones",
        "Contratación, disposición, administración, preoriginación o equivalentes, aunque tengan otro nombre. "
        "Se usa el monto registrado ante la autoridad; puede ser menor o cero sólo si una promoción lo "
        "establece en el contrato.", C14 + ", num. 4.2 c) y párrafo tercero", nuevo=True)
    add(g, "Garantías en efectivo",
        "Costo = intereses que el cliente obtendría invirtiendo la garantía a la TIIE de Fondeo publicada en el "
        "DOF más reciente, con capitalización simple y la misma periodicidad de pago del crédito, menos los "
        "rendimientos que la entidad pague. Considerar aumentos, disminuciones y extinción anticipada pactados.",
        C14 + ", num. 4.2 d Bis)", nuevo=True)
    add(g, "Exclusiones",
        "Deducciones fiscales del cliente y reducciones de tasa o comisiones por eventos fuera de su control "
        "(salvo el estado de cuenta de revolventes).", C14 + ", num. 4.2 j)", nuevo=True)
    add(g, "Pago oportuno (sin moratorios)",
        "Se supone que el cliente cumple oportunamente: no se consideran cargos por pago anticipado, pago "
        "tardío o incumplimiento.", C14 + ", num. 5.1 a)", nuevo=True)
    add(g, "Valores no conocidos",
        "Estimarlos con elementos aprobados por el órgano interno, contratos de adhesión registrados, estudios "
        "de mercado y datos históricos; conservar la evidencia tres años.", C14 + ", num. 5.1 c)", nuevo=True)
    add(g, "Cambios pactados", "Si los elementos varían en fechas conocidas, se consideran en la fecha pactada.",
        C14 + ", num. 5.1 e)", nuevo=True)
    add(g, "Periodos uniformes",
        "Año de 2 semestres, 4 trimestres, 12 meses, 13 periodos de 28 días, 24 quincenas, 26 catorcenas, 36 "
        "decenas o 52 semanas. Un solo pago al vencimiento: exponente = días ÷ 360.", C14 + ", num. 5.1 f)",
        nuevo=True)
    add(g, "Seguros obligatorios",
        "Estimar la prima con la información disponible; a solicitud del cliente, calcular el CAT con la "
        "cotización de la aseguradora que proponga (si cumple las características). Evidencia tres años.",
        C14 + ", num. 5.1 g)", nuevo=True)

    g = "3. CAT de publicidad"
    add(g, "Menos de 100 contratos",
        "Si en los seis meses previos (contados desde el último día del mes anterior) se originaron menos de 100 "
        "contratos del Producto Específico: percentil 66 de la distribución proyectada para los seis meses "
        "siguientes.", C14 + ", num. 5.2.1", nuevo=True)
    add(g, "100 contratos o más",
        "Percentil 66 de la distribución del CAT de Contrato de los créditos otorgados en esos seis meses. En "
        "promociones, se recalculan esos créditos con los términos promocionales.", C14 + ", num. 5.2.2",
        nuevo=True)
    add(g, "Contratos excluidos",
        "Créditos a empleados y personas relacionadas, reestructuras (aunque se documenten como nuevos) y "
        "créditos de promociones que mejoren condiciones (salvo 5.2.2).", C14 + ", num. 5.2.3", nuevo=True)
    add(g, "Evidencia", "Conservar cálculos, estimaciones y parámetros del CAT de publicidad durante tres años.",
        C14 + ", num. 5.2.4", nuevo=True)
    add(g, "CAT promedio (régimen previo)",
        "Hasta el 15-nov-2027 se publica el CAT promedio con la leyenda 'Sin IVA', fecha de cálculo y vigencia.",
        "Circ. 21/2009 (texto previo)", aplica=not reforma)

    g = "4. Créditos revolventes"
    add(g, "Pago Mínimo, tasa y línea constantes",
        "La metodología del Pago Mínimo y la tasa son constantes; el monto total de la línea es constante "
        "durante tres años.", C14 + ", num. 5.4.1 iii)", nuevo=True)
    add(g, "Comisión por administración",
        "Monto y periodicidad registrados. Si es anual, se cobra cada año el último día del mes de celebración "
        "del contrato, constante tres años. Sólo comisiones del titular (no tarjetas adicionales).",
        C14 + ", num. 5.4.1 iv)", nuevo=True)
    add(g, "Garantía en efectivo",
        "Costo constante tres años o el plazo menor pactado para su devolución.", C14 + ", num. 5.4.1 v)",
        nuevo=True)
    add(g, "Plazo", "36 meses de 30 días; el saldo insoluto se amortiza al final del último periodo del tercer "
        "año, aunque la línea tenga otro plazo o se renueve.", "Circ. 21/2009, num. 5.4.2")
    add(g, "CAT 0.0% en promociones",
        "Sólo si la promoción no cobra intereses y su acceso no tiene comisión. Si hay comisión por "
        "administración, indicar que no se considera en el cálculo del CAT.", C14 + ", num. 5.4.3.1", nuevo=True)
    add(g, "Estado de cuenta",
        "Tasa y comisión por administración vigentes a la fecha de corte; en tarjetas con cuadro comparativo, "
        "CAT según la segmentación por clase de tarjeta y rango de línea que publique Banxico.",
        C14 + ", num. 5.4.3.3", nuevo=True)
    add(g, "Disposiciones a plazo fijo",
        "Cada disposición a plazo fijo se informa con el CAT de un crédito a plazo fijo al momento de disponer.",
        C14 + ", num. 5.4.3.4 y 5.4.3.5", nuevo=True)
    add(g, "Tabla de amortización por disposición",
        "Entregar la tabla de amortización de cada disposición a plazo fijo (Circular 16/2007).",
        C14 + ", num. 5.4.3.5 i)", nuevo=True, aplica=entidad == "sofom_er")

    g = "5. Información al público"
    add(g, "Un solo valor", "Mostrar el CAT como un solo valor, sin máximos ni mínimos.", C14 + ", num. 7 i)",
        nuevo=True)
    add(g, "Un decimal", "Expresar el CAT de forma notoria, en porcentaje, redondeado a un decimal.",
        C14 + ", num. 7 ii)", nuevo=True)
    add(g, "«Sin IVA»", "Incorporar la leyenda «Sin IVA» inmediatamente después del valor numérico.",
        C14 + ", num. 7 iii)", nuevo=True)
    add(g, "«de publicidad» y vigencia",
        "En publicidad, inmediatamente después de «CAT», la leyenda «de publicidad» y el periodo de vigencia de "
        "la oferta.", C14 + ", num. 7 iv)", nuevo=True)
    add(g, "Leyenda de garantía en efectivo",
        f"Si se exige garantía en efectivo: «{LEYENDA_GARANTIA}», inmediatamente después del valor del CAT.",
        C14 + ", num. 7 v)", nuevo=True)
    add(g, "Ofertas preaprobadas o personalizadas",
        "Incluir el CAT específico de la oferta; si no se pueden determinar los seguros, el CAT de publicidad.",
        C14 + ", num. 7", nuevo=True)
    add(g, "Publicidad de tarjetas de crédito",
        "Incluir también la tasa de interés ordinaria anual correspondiente al CAT de publicidad y la comisión "
        "por administración del producto.", C14 + ", num. 7", nuevo=True)
    add(g, "Simuladores en internet o apps",
        "El CAT debe obtenerse con las características específicas del crédito simulado, sin omitir ningún "
        "elemento de costo del contrato (incluida la garantía en efectivo).", C14 + ", num. 7", nuevo=True)
    add(g, "Monto total a pagar", "Incluir el monto total a pagar en la carátula de los contratos de adhesión "
        "(créditos distintos a revolventes).", C14 + ", num. 6", nuevo=True)
    add(g, "Requerimientos de Banxico", "Entregar a Banco de México la información que requiera para verificar "
        "el cumplimiento.", C14 + ", num. 8", nuevo=True)

    g = "6. Transparencia ante el usuario (CONDUSEF)"
    add(g, "Contratos de adhesión (RECA)",
        "Registrar el contrato de adhesión y su carátula antes de ofrecerlo; el CAT del contrato debe "
        "coincidir con la metodología de Banxico.", cond)
    add(g, "Carátula",
        "CAT, tasa de interés ordinaria (fija o variable), monto o línea, plazo, monto total a pagar, "
        "comisiones, seguros y advertencias.", cond)
    add(g, "Tabla de amortización",
        f"Entregar al {u} la tabla de amortización con fechas, capital, intereses, IVA, comisiones y saldo.",
        cond)
    add(g, "Estados de cuenta", "Incluir CAT, tasa, comisiones del periodo, saldo, fecha límite de pago y "
        "datos de la Unidad Especializada (UNE).", cond)
    add(g, "Registro de comisiones",
        "Registrar las comisiones y sus modificaciones ante la autoridad antes de cobrarlas; el CAT debe usar "
        "el monto registrado.", f"{LTOSF} · {C14}, num. 4.2")
    add(g, "UNE y datos de CONDUSEF", "Publicar los datos de la Unidad Especializada y de la CONDUSEF.", cond)
    add(g, "Publicidad veraz", "No inducir a error; anunciar el CAT conforme al numeral 7.", f"{cond} · {LTOSF}")
    add(g, "SIPRES", "Mantener actualizado el registro en el Sistema de Registro de Prestadores de Servicios "
        "Financieros.", cond)
    if entidad == "socap":
        add(g, "Ahorro o parte social como garantía",
            f"Si al {u} se le exige mantener ahorro o depósito como condición del crédito, valuarlo como garantía "
            "en efectivo (TIIE de Fondeo menos el rendimiento que paga la cooperativa).",
            C14 + ", num. 4.2 d Bis)", nuevo=True)
    return r
