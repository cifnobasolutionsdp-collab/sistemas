"""Lista de verificación de transparencia, cálculo y publicación del CAT.

Es una guía operativa de referencia para SOCAPS y SOFOMES. Debe contrastarse
con el texto vigente de cada disposición (Banxico, CONDUSEF, CNBV) antes de
usarse como evidencia de cumplimiento.
"""
from __future__ import annotations

from datetime import date

from .cat import FECHA_REFORMA, LEYENDA_GARANTIA

ENTIDADES = {
    "socap": {
        "nombre": "Sociedad Cooperativa de Ahorro y Préstamo (SOCAP)",
        "corto": "SOCAP",
        "ley": "Ley para Regular las Actividades de las Sociedades Cooperativas de Ahorro y Préstamo (LRASCAP)",
        "supervisor": "CNBV (supervisión) · CONDUSEF (protección al usuario) · Banxico (CAT)",
        "usuario": "socio",
    },
    "sofom_er": {
        "nombre": "SOFOM Entidad Regulada (SOFOM E.R.)",
        "corto": "SOFOM E.R.",
        "ley": "Ley General de Organizaciones y Actividades Auxiliares del Crédito (LGOAAC)",
        "supervisor": "CNBV (supervisión) · CONDUSEF (protección al usuario) · Banxico (CAT)",
        "usuario": "cliente",
    },
    "sofom_enr": {
        "nombre": "SOFOM Entidad No Regulada (SOFOM E.N.R.)",
        "corto": "SOFOM E.N.R.",
        "ley": "Ley General de Organizaciones y Actividades Auxiliares del Crédito (LGOAAC)",
        "supervisor": "CONDUSEF (supervisión en materia de usuarios) · CNBV (PLD/FT) · Banxico (CAT)",
        "usuario": "cliente",
    },
}

_BANXICO = "Banxico — Circular 21/2009"
_BANXICO_14 = "Banxico — Circular 14/2026 (modifica la Circular 21/2009)"
_LTOSF = "LTOSF"
_CONDUSEF = "CONDUSEF — disposiciones de transparencia y sanas prácticas aplicables"


def requisitos(entidad: str, fecha: date) -> list[dict]:
    """Requisitos agrupados, marcando los que introduce la Circular 14/2026."""
    reforma = fecha >= FECHA_REFORMA
    usuario = ENTIDADES[entidad]["usuario"]
    r: list[dict] = []

    def agregar(grupo, requisito, detalle, fuente, nuevo=False, aplica=True):
        r.append({"grupo": grupo, "requisito": requisito, "detalle": detalle, "fuente": fuente,
                  "nuevo": nuevo, "aplica": aplica, "vigente": (not nuevo) or reforma})

    g = "1. Cálculo del CAT"
    agregar(g, "Ecuación de equivalencia financiera",
            "Igualar el valor presente de las disposiciones con el de los pagos, con el tiempo en años y "
            "fracciones de año; el CAT es la tasa anual efectiva resultante.", _BANXICO)
    agregar(g, "Expresión del CAT",
            "Porcentaje anual con un decimal y sin IVA.", _BANXICO)
    agregar(g, "Intereses ordinarios",
            "Incluir los intereses ordinarios con la tasa pactada. Si la tasa es variable, usar el valor de la "
            "referencia vigente a la fecha de cálculo.", _BANXICO)
    agregar(g, "Comisiones",
            "Incluir comisiones por contratación, apertura, disposición, administración, preoriginación o "
            "equivalentes, aun cuando se financien dentro del crédito.", _BANXICO_14, nuevo=True)
    agregar(g, "Seguros obligatorios",
            "Incluir las primas de seguros que se exijan para contratar o mantener el crédito, aun financiadas. "
            "Los seguros opcionales no forman parte del CAT.", _BANXICO_14, nuevo=True)
    agregar(g, "Costo de garantías en efectivo",
            "Incluir los intereses que el monto depositado como garantía generaría a la TIIE de Fondeo, menos "
            "el rendimiento que la entidad pague por mantenerlo (aplica, p. ej., al ahorro o garantía líquida "
            f"exigida al {usuario}).", _BANXICO_14, nuevo=True)
    agregar(g, "Conceptos excluidos",
            "IVA, intereses moratorios, comisiones por incumplimiento y seguros opcionales.", _BANXICO)

    g = "2. Publicación y difusión del CAT"
    agregar(g, "CAT en publicidad (régimen previo)",
            "Mostrar 'CAT PROMEDIO' con la leyenda 'sin IVA', 'Para fines informativos y de comparación', "
            "fecha de cálculo y vigencia de la oferta.", _BANXICO, aplica=not reforma)
    agregar(g, "CAT de publicidad (percentil 66)",
            "La cifra anunciada es el percentil 66 del CAT de los contratos del último semestre (si fueron "
            "100 o más); con menos de 100, el percentil 66 proyectado para los siguientes seis meses. La "
            "palabra 'de publicidad' sigue a 'CAT'.", _BANXICO_14, nuevo=True)
    agregar(g, "Leyenda 'sin IVA'",
            "Inmediatamente después del valor del CAT.", _BANXICO_14, nuevo=True)
    agregar(g, "Leyenda de garantía en efectivo",
            f"Cuando se exija garantía en efectivo: '{LEYENDA_GARANTIA}', inmediatamente después del valor "
            "numérico del CAT.", _BANXICO_14, nuevo=True)
    agregar(g, "Vigencia de la oferta",
            "La publicidad debe precisar el periodo de vigencia de la oferta.", _BANXICO_14, nuevo=True)
    agregar(g, "Prominencia",
            "El CAT debe destacarse en forma notoria, con la misma o mayor visibilidad que la tasa de interés.",
            _BANXICO)
    agregar(g, "CAT individual en carátula, contrato y estado de cuenta",
            f"Informar al {usuario} el CAT del crédito específico (no el de publicidad) en la oferta "
            "vinculante, la carátula, el contrato y los estados de cuenta.", f"{_BANXICO} · {_LTOSF}")
    agregar(g, "Simulador y página de internet",
            "Poner a disposición del público el CAT y la información de comisiones de cada producto en "
            "sucursales y en la página de internet de la entidad.", f"{_LTOSF} · {_CONDUSEF}")

    g = "3. Transparencia ante el usuario (CONDUSEF)"
    agregar(g, "Registro de contratos de adhesión (RECA)",
            "Registrar los modelos de contrato de adhesión y su carátula antes de ofrecerlos; publicar el "
            "número de registro en el contrato.", _CONDUSEF)
    agregar(g, "Carátula del contrato",
            "CAT, tasa de interés anual ordinaria y moratoria (indicando si es fija o variable), monto o línea "
            "de crédito, plazo, monto total a pagar o mínimo, comisiones relevantes, seguros y advertencias.",
            _CONDUSEF)
    agregar(g, "Advertencias en carátula",
            "Incumplir tus obligaciones te puede generar comisiones e intereses moratorios. Contratar créditos "
            "que excedan tu capacidad de pago afecta tu historial crediticio. El avalista, obligado solidario "
            "o coacreditado responderá como obligado principal frente a la entidad.", _CONDUSEF)
    agregar(g, "Tabla de amortización",
            f"Entregar al {usuario} la tabla de amortización con fechas, capital, intereses, IVA, comisiones y "
            "saldo insoluto.", _CONDUSEF)
    agregar(g, "Estados de cuenta",
            "Incluir CAT, tasa, comisiones cobradas en el periodo, saldo, fecha límite de pago y datos de la "
            "Unidad Especializada (UNE).", _CONDUSEF)
    agregar(g, "Unidad Especializada de Atención a Usuarios (UNE)",
            "Publicar domicilio, teléfono y correo de la UNE y los datos de contacto de la CONDUSEF.",
            _CONDUSEF)
    agregar(g, "Publicidad veraz",
            "La publicidad no debe inducir a error; debe incluir el CAT, la tasa y la referencia a requisitos "
            "de contratación y comisiones.", _CONDUSEF)
    agregar(g, "Registro de Prestadores de Servicios Financieros (SIPRES)",
            "Mantener actualizada la información de la entidad en el SIPRES.", _CONDUSEF)

    g = "4. Comisiones"
    agregar(g, "Registro y notificación de comisiones",
            "Informar las comisiones (y sus modificaciones) a la autoridad competente antes de cobrarlas y "
            f"darlas a conocer al {usuario} con la anticipación que fije la disposición aplicable.", _LTOSF)
    agregar(g, "Prohibición de comisiones no pactadas",
            "No cobrar comisiones que no estén en el contrato ni por conceptos no permitidos (p. ej., dos "
            "comisiones por un mismo hecho generador).", _LTOSF)

    g = "5. Créditos revolventes"
    agregar(g, "Supuestos de cálculo",
            "Suponer que se dispone del monto total de la línea al inicio y que el saldo es constante durante 36 "
            "meses de 30 días, liquidándose al cierre del tercer año, sin importar el plazo real ni la renovación "
            "automática.", _BANXICO_14)
    agregar(g, "Comisiones y seguros en revolventes",
            "Incluir anualidad, comisiones periódicas y seguros obligatorios para contratar o mantener la línea; "
            "excluir cargos por pago tardío, sobregiro o incumplimiento.", _BANXICO_14, nuevo=True)
    agregar(g, "Publicidad de tarjetas",
            "Además del CAT de publicidad, la publicidad de tarjetas de crédito debe incluir la tasa de interés "
            "ordinaria anual.", _BANXICO_14, nuevo=True)
    agregar(g, "CAT en estados de cuenta de tarjetas",
            "Mostrar el CAT conforme a la segmentación por clase de tarjeta y rango de línea que publique Banxico.",
            _BANXICO_14, nuevo=True)

    if entidad == "socap":
        agregar("6. Específico SOCAP", "Operación sólo con socios",
                "El crédito se otorga a socios; el ahorro o la parte social exigidos como garantía deben "
                "valuarse en el CAT como garantía en efectivo a partir del 16-nov-2027.", "LRASCAP · " + _BANXICO_14,
                nuevo=True)
    elif entidad == "sofom_enr":
        agregar("6. Específico SOFOM E.N.R.", "Dictamen y supervisión de CONDUSEF",
                "Mantener el registro vigente ante CONDUSEF y atender la supervisión de transparencia, RECA, "
                "UNE y publicidad.", _CONDUSEF)
    else:
        agregar("6. Específico SOFOM E.R.", "Supervisión de CNBV",
                "Además de CONDUSEF, la CNBV supervisa como entidad regulada; aplican sus disposiciones prudenciales.",
                "LGOAAC")
    return r
