"""Motor de cálculo del Costo Anual Total (CAT).

Base normativa
--------------
* Circular 21/2009 de Banco de México, "Disposiciones de carácter general que
  establecen la metodología de cálculo, fórmula, componentes y supuestos del
  CAT", modificada por la **Circular 14/2026** (DOF 13-nov-2026), en vigor el
  **16 de noviembre de 2027** (``FECHA_REFORMA``). Destinatarias expresas:
  SOFOM reguladas y no reguladas y sociedades cooperativas de ahorro y préstamo.
* Ley para la Transparencia y Ordenamiento de los Servicios Financieros.

Ecuación (numeral 4.1)::

    Σ_j  A_j / (1 + CAT)^t_j  =  Σ_k  B_k / (1 + CAT)^s_k

Supuestos que aplica el motor (numerales de la Circular 21/2009 reformada):

* 4.2 a): lo que se financie para cubrir comisiones, seguros o costos se suma a
  la disposición y se registra como pago en una sola exhibición a la firma.
  (Es equivalente a descontarlo del monto entregado.)
* 4.2 c): comisiones por contratación, disposición, administración,
  preoriginación o equivalentes.
* 4.2 d Bis): costo de las garantías en efectivo = intereses que el cliente
  obtendría invirtiendo la garantía a la TIIE de Fondeo publicada en el DOF más
  reciente, con capitalización simple y la misma periodicidad de pago del
  crédito, **menos** los rendimientos que la entidad le pague. Se considera el
  plazo de extinción de la garantía cuando es menor al del crédito.
* 5.1 a): el cliente paga oportunamente; **no** se consideran cargos por pago
  anticipado, pago tardío ni incumplimiento (sin moratorios).
* 5.1 f): periodos uniformes (semestres, trimestres, meses, periodos de 28
  días, quincenas, catorcenas, decenas o semanas); en créditos de un solo pago
  al vencimiento, el exponente es días ÷ 360.
* 5.2: CAT de publicidad = percentil 66 de la distribución del CAT de Contrato
  (``cat_publicidad``).
* 5.4: créditos revolventes (``calcular_cat_revolvente``).
* 7: un solo valor, un decimal, "Sin IVA", "de publicidad" con vigencia y la
  leyenda de garantía en efectivo (``LEYENDA_GARANTIA``).
"""
from __future__ import annotations

import calendar
import math
from dataclasses import dataclass, field, replace
from datetime import date, timedelta

FECHA_REFORMA = date(2027, 11, 16)
LEYENDA_GARANTIA = "El CAT refleja el costo asociado a la garantía en efectivo exigida"
MINIMO_CONTRATOS_PUBLICIDAD = 100
TIIE_FONDEO_DEFECTO = 6.25
PLAZO_REVOLVENTE_MESES = 36  # 5.4.2: treinta y seis meses de treinta días

# periodicidad -> (periodos por año [5.1 f)], días por periodo para intereses, etiqueta, plural)
PERIODICIDADES: dict[str, tuple[int, int, str, str]] = {
    "semanal": (52, 7, "Semanal", "semanales"),
    "decenal": (36, 10, "Decenal", "decenales"),
    "catorcenal": (26, 14, "Catorcenal", "catorcenales"),
    "quincenal": (24, 15, "Quincenal", "quincenales"),
    "28_dias": (13, 28, "Cada 28 días", "de 28 días"),
    "mensual": (12, 30, "Mensual", "mensuales"),
    "bimestral": (6, 60, "Bimestral", "bimestrales"),
    "trimestral": (4, 90, "Trimestral", "trimestrales"),
    "semestral": (2, 180, "Semestral", "semestrales"),
    "anual": (1, 360, "Anual", "anuales"),
    "pago_unico": (0, 0, "Un solo pago al vencimiento", "único al vencimiento"),
}


class ErrorCAT(ValueError):
    """Parámetros inválidos o ecuación sin solución."""


# --------------------------------------------------------------------------- #
# Utilidades
# --------------------------------------------------------------------------- #

def regimen(fecha_calculo: date) -> dict:
    """Régimen normativo aplicable según la fecha de cálculo."""
    if fecha_calculo >= FECHA_REFORMA:
        return {
            "clave": "c14_2026",
            "nombre": "Circular 21/2009 modificada por la Circular 14/2026",
            "descripcion": (
                "En vigor desde el 16 de noviembre de 2027: incluye el costo de las garantías en efectivo "
                "(TIIE de Fondeo) y en publicidad se informa el CAT de publicidad (percentil 66)."
            ),
            "incluye_garantia": True,
        }
    return {
        "clave": "c21_2009",
        "nombre": "Circular 21/2009 (texto previo a la Circular 14/2026)",
        "descripcion": (
            "Régimen aplicable hasta el 15 de noviembre de 2027. La Circular 14/2026 entra en vigor el "
            "16 de noviembre de 2027; se muestra el CAT reformado como comparativo para la transición."
        ),
        "incluye_garantia": False,
    }


def _sumar_meses(fecha: date, meses: int) -> date:
    mes = fecha.month - 1 + meses
    anio = fecha.year + mes // 12
    mes = mes % 12 + 1
    return date(anio, mes, min(fecha.day, calendar.monthrange(anio, mes)[1]))


def fecha_pago(inicio: date, periodicidad: str, k: int, dias_pago_unico: int = 0) -> date:
    if periodicidad == "pago_unico":
        return inicio + timedelta(days=dias_pago_unico)
    meses = {"mensual": 1, "bimestral": 2, "trimestral": 3, "semestral": 6, "anual": 12}
    if periodicidad in meses:
        return _sumar_meses(inicio, meses[periodicidad] * k)
    if periodicidad == "quincenal":
        base = _sumar_meses(inicio, k // 2)
        return base + timedelta(days=15) if k % 2 else base
    return inicio + timedelta(days=PERIODICIDADES[periodicidad][1] * k)


def _vpn(flujos: list[tuple[float, float]], i: float) -> float:
    return sum(monto / (1 + i) ** t for t, monto in flujos)


def resolver_cat(flujos: list[tuple[float, float]]) -> float:
    """Tasa anual efectiva ``i`` (fracción) que iguala disposiciones (+) y pagos (−)."""
    bajo, alto = -0.9999, 1.0
    f_bajo = _vpn(flujos, bajo)
    while _vpn(flujos, alto) * f_bajo > 0:
        alto *= 2
        if alto > 1e9:
            raise ErrorCAT("No fue posible resolver la ecuación del CAT con los datos proporcionados.")
    i = 0.0
    for _ in range(300):
        i = (bajo + alto) / 2
        f_i = _vpn(flujos, i)
        if abs(f_i) < 1e-10 or (alto - bajo) < 1e-14:
            break
        if f_i * f_bajo > 0:
            bajo, f_bajo = i, f_i
        else:
            alto = i
    return i


def redondear_cat(i: float) -> float:
    """CAT en porcentaje con un decimal (numeral 7 ii), redondeo aritmético."""
    return math.floor(i * 1000 + 0.5) / 10


def leyenda_cat(cat: float, garantia_exigida: bool, publicidad: bool = False, vigencia: str = "") -> str:
    """Leyenda conforme al numeral 7 (CAT, "Sin IVA", "de publicidad" y vigencia, garantía)."""
    etiqueta = "CAT de publicidad" if publicidad else "CAT"
    texto = f"{etiqueta} {cat:.1f}% Sin IVA."
    if garantia_exigida:
        texto += f" {LEYENDA_GARANTIA}."
    texto += " Para fines informativos y de comparación."
    if vigencia:
        texto += f" {vigencia}"
    return texto


# --------------------------------------------------------------------------- #
# Créditos a plazo fijo
# --------------------------------------------------------------------------- #

@dataclass
class ParametrosCredito:
    monto: float
    plazo_pagos: int = 12
    periodicidad: str = "mensual"
    plazo_dias: int = 30  # sólo para periodicidad "pago_unico"
    tasa_anual: float = 24.0  # % anual ordinaria sin IVA
    tipo_tasa: str = "fija"  # fija | variable
    tasa_referencia: float = 0.0  # valor de la referencia a la fecha de cálculo
    sobretasa: float = 0.0
    base_dias: int = 360
    amortizacion: str = "pagos_fijos"  # pagos_fijos | capital_constante
    iva: float = 16.0
    iva_intereses: bool = True
    # Comisiones (montos registrados ante la autoridad; menores o cero sólo por promoción en contrato)
    comision_apertura_pct: float = 0.0
    comision_apertura_monto: float = 0.0
    comision_apertura_financiada: bool = False
    otras_comisiones_iniciales: float = 0.0  # contratación, preoriginación, disposición, costos exigidos
    otros_costos_financiados: bool = False
    comision_administracion: float = 0.0  # por periodo
    # Seguros obligatorios (prima estimada; o la cotización que aporte el cliente, 5.1 g)
    seguro_prima_unica: float = 0.0
    seguro_prima_unica_financiada: bool = False
    seguro_prima_periodica: float = 0.0
    seguro_opcional_periodico: float = 0.0  # no entra al CAT
    # Garantía en efectivo (4.2 d Bis)
    garantia_pct: float = 0.0
    garantia_monto: float = 0.0
    tiie_fondeo: float = TIIE_FONDEO_DEFECTO
    rendimiento_garantia: float = 0.0  # % anual que la entidad paga al cliente por la garantía
    garantia_periodos: int = 0  # 0 = durante todo el plazo; si se extingue antes, número de periodos
    # Fechas
    fecha_inicio: date = field(default_factory=date.today)
    fecha_calculo: date = field(default_factory=date.today)

    @property
    def es_pago_unico(self) -> bool:
        return self.periodicidad == "pago_unico"

    @property
    def tasa_aplicable(self) -> float:
        return self.tasa_referencia + self.sobretasa if self.tipo_tasa == "variable" else self.tasa_anual

    @property
    def comision_apertura(self) -> float:
        return round(self.monto * self.comision_apertura_pct / 100 + self.comision_apertura_monto, 2)

    @property
    def garantia(self) -> float:
        return round(self.monto * self.garantia_pct / 100 + self.garantia_monto, 2)

    @property
    def n_pagos(self) -> int:
        return 1 if self.es_pago_unico else self.plazo_pagos

    def cargos_iniciales(self) -> dict:
        """Cargos a la firma: (total, financiados) — 4.2 a)."""
        financiados = 0.0
        financiados += self.comision_apertura if self.comision_apertura_financiada else 0.0
        financiados += self.seguro_prima_unica if self.seguro_prima_unica_financiada else 0.0
        financiados += self.otras_comisiones_iniciales if self.otros_costos_financiados else 0.0
        total = self.comision_apertura + self.seguro_prima_unica + self.otras_comisiones_iniciales
        return {"total": total, "financiados": financiados, "contado": total - financiados}

    def validar(self) -> None:
        if self.monto <= 0:
            raise ErrorCAT("El monto del crédito debe ser mayor a cero.")
        if self.periodicidad not in PERIODICIDADES:
            raise ErrorCAT(f"Periodicidad no reconocida: {self.periodicidad}.")
        if self.es_pago_unico:
            if not 1 <= self.plazo_dias <= 3650:
                raise ErrorCAT("El plazo en días debe estar entre 1 y 3,650.")
        elif not 1 <= self.plazo_pagos <= 1200:
            raise ErrorCAT("El número de pagos debe estar entre 1 y 1,200.")
        if self.base_dias not in (360, 365):
            raise ErrorCAT("La base de días debe ser 360 o 365.")
        if self.amortizacion not in ("pagos_fijos", "capital_constante"):
            raise ErrorCAT("Método de amortización no reconocido.")
        if self.tasa_aplicable < 0:
            raise ErrorCAT("La tasa de interés no puede ser negativa.")
        valores = [
            self.comision_apertura_pct, self.comision_apertura_monto, self.otras_comisiones_iniciales,
            self.comision_administracion, self.seguro_prima_unica, self.seguro_prima_periodica,
            self.seguro_opcional_periodico, self.garantia_pct, self.garantia_monto, self.tiie_fondeo,
            self.rendimiento_garantia, self.iva, self.garantia_periodos,
        ]
        if any(v < 0 for v in valores):
            raise ErrorCAT("Comisiones, seguros, garantías y tasas no pueden ser negativos.")
        if self.monto - self.cargos_iniciales()["contado"] <= 0:
            raise ErrorCAT("Los cargos pagados a la firma no pueden igualar o superar el monto del crédito.")


def tabla_amortizacion(p: ParametrosCredito) -> list[dict]:
    """Tabla de pagos con los conceptos que integran el CAT."""
    p.validar()
    cargos = p.cargos_iniciales()
    principal = round(p.monto + cargos["financiados"], 2)
    iva = p.iva / 100
    tasa_g = (p.tiie_fondeo - p.rendimiento_garantia) / 100  # neto; puede ser negativo (4.2 d Bis)

    if p.es_pago_unico:
        dias = p.plazo_dias
        interes = round(principal * p.tasa_aplicable / 100 * dias / p.base_dias, 2)
        costo_garantia = round(p.garantia * tasa_g * dias / 360, 2)
        iva_interes = round(interes * iva, 2) if p.iva_intereses else 0.0
        comision = p.comision_administracion
        pago_cat = round(principal + interes + comision + p.seguro_prima_periodica, 2)
        return [{
            "numero": 1, "fecha": fecha_pago(p.fecha_inicio, "pago_unico", 1, dias), "tiempo_anios": dias / 360,
            "saldo_inicial": principal, "capital": principal, "interes": interes, "iva_interes": iva_interes,
            "comision": comision, "iva_comision": round(comision * iva, 2), "seguro": p.seguro_prima_periodica,
            "seguro_opcional": p.seguro_opcional_periodico, "costo_garantia": costo_garantia, "pago_cat": pago_cat,
            "pago_total": round(pago_cat + iva_interes + round(comision * iva, 2) + p.seguro_opcional_periodico, 2),
            "saldo_final": 0.0,
        }]

    por_anio, dias_periodo = PERIODICIDADES[p.periodicidad][:2]
    tasa_periodo = p.tasa_aplicable / 100 * dias_periodo / p.base_dias
    n = p.plazo_pagos
    if p.amortizacion == "pagos_fijos":
        cuota = principal / n if tasa_periodo == 0 else principal * tasa_periodo / (1 - (1 + tasa_periodo) ** -n)
        cuota = round(cuota, 2)
    else:
        cuota = None
    capital_constante = round(principal / n, 2)
    # 4.2 d Bis: capitalización simple con la misma periodicidad de pago del crédito
    costo_garantia = round(p.garantia * tasa_g / por_anio, 2)
    periodos_garantia = p.garantia_periodos or n

    filas, saldo = [], principal
    for k in range(1, n + 1):
        interes = round(saldo * tasa_periodo, 2)
        if k == n:
            capital = saldo
        elif cuota is not None:
            capital = round(cuota - interes, 2)
        else:
            capital = capital_constante
        capital = min(capital, saldo)
        saldo_final = round(saldo - capital, 2)
        iva_interes = round(interes * iva, 2) if p.iva_intereses else 0.0
        comision = p.comision_administracion
        iva_comision = round(comision * iva, 2)
        pago_cat = round(capital + interes + comision + p.seguro_prima_periodica, 2)
        filas.append({
            "numero": k, "fecha": fecha_pago(p.fecha_inicio, p.periodicidad, k), "tiempo_anios": k / por_anio,
            "saldo_inicial": saldo, "capital": capital, "interes": interes, "iva_interes": iva_interes,
            "comision": comision, "iva_comision": iva_comision, "seguro": p.seguro_prima_periodica,
            "seguro_opcional": p.seguro_opcional_periodico,
            "costo_garantia": costo_garantia if k <= periodos_garantia else 0.0,
            "pago_cat": pago_cat,
            "pago_total": round(pago_cat + iva_interes + iva_comision + p.seguro_opcional_periodico, 2),
            "saldo_final": saldo_final,
        })
        saldo = saldo_final
    return filas


def flujos_cat(p: ParametrosCredito, filas: list[dict], incluir_garantia: bool) -> list[tuple[float, float]]:
    """Flujos (años, monto) desde la óptica del cliente: + disposición, − pago.

    4.2 a): A_0 = monto + financiamiento de cargos; B_0 = todos los cargos exigidos a la firma.
    """
    cargos = p.cargos_iniciales()
    flujos = [(0.0, p.monto + cargos["financiados"] - cargos["total"])]
    for f in filas:
        flujos.append((f["tiempo_anios"], -(f["pago_cat"] + (f["costo_garantia"] if incluir_garantia else 0.0))))
    return flujos


def _cat_simple(p: ParametrosCredito, incluir_garantia: bool) -> float:
    return resolver_cat(flujos_cat(p, tabla_amortizacion(p), incluir_garantia))


def capas_cat(p: ParametrosCredito) -> list[dict]:
    """CAT capa por capa: intereses → + comisiones → + seguros → + garantía en efectivo."""
    sin_nada = replace(p, comision_apertura_pct=0, comision_apertura_monto=0, otras_comisiones_iniciales=0,
                       comision_administracion=0, seguro_prima_unica=0, seguro_prima_periodica=0)
    con_comisiones = replace(p, seguro_prima_unica=0, seguro_prima_periodica=0)
    capas = [
        ("Sólo intereses", _cat_simple(sin_nada, False)),
        ("+ comisiones y costos exigidos", _cat_simple(con_comisiones, False)),
        ("+ seguros obligatorios", _cat_simple(p, False)),
    ]
    if p.garantia > 0:
        capas.append(("+ garantía en efectivo (TIIE de Fondeo)", _cat_simple(p, True)))
    return [{"capa": nombre, "cat": redondear_cat(i), "cat_exacto": i * 100} for nombre, i in capas]


def calcular_cat(p: ParametrosCredito) -> dict:
    """CAT de un crédito a plazo fijo, tabla de pagos, totales, capas y leyendas."""
    p.validar()
    reg = regimen(p.fecha_calculo)
    filas = tabla_amortizacion(p)
    garantia_exigida = p.garantia > 0
    i_con = resolver_cat(flujos_cat(p, filas, True))
    i_sin = resolver_cat(flujos_cat(p, filas, False))
    i_oficial = i_con if reg["incluye_garantia"] else i_sin
    cat = redondear_cat(i_oficial)

    if p.es_pago_unico:
        tasa_efectiva = ((1 + p.tasa_aplicable / 100 * p.plazo_dias / p.base_dias) ** (360 / p.plazo_dias) - 1) * 100
    else:
        por_anio, dias = PERIODICIDADES[p.periodicidad][:2]
        tasa_efectiva = ((1 + p.tasa_aplicable / 100 * dias / p.base_dias) ** por_anio - 1) * 100

    totales = {k: round(sum(f[k] for f in filas), 2)
               for k in ("capital", "interes", "iva_interes", "comision", "iva_comision", "seguro",
                         "seguro_opcional", "costo_garantia", "pago_cat", "pago_total")}
    cargos = p.cargos_iniciales()
    iva_iniciales = round((p.otras_comisiones_iniciales + p.comision_apertura) * p.iva / 100, 2)
    # Numeral 6: monto total a pagar (con IVA) para la carátula
    monto_total_pagar = round(totales["pago_total"] + cargos["contado"] + iva_iniciales, 2)

    advertencias = []
    if p.tipo_tasa == "variable":
        advertencias.append(
            "Tasa variable: el CAT se calcula con el valor de la referencia a la fecha de cálculo (5.1 c). "
            "Conserve la evidencia del valor utilizado durante tres años."
        )
    if p.seguro_opcional_periodico > 0:
        advertencias.append("Los seguros opcionales no forman parte del CAT; sólo se suman al monto total a pagar.")
    if garantia_exigida and p.rendimiento_garantia > p.tiie_fondeo:
        advertencias.append(
            "El rendimiento que paga la entidad supera la TIIE de Fondeo: el costo neto de la garantía es "
            "negativo y reduce el CAT (4.2 d Bis, rendimientos con signo negativo)."
        )
    if garantia_exigida and not reg["incluye_garantia"]:
        advertencias.append(
            "A partir del 16-nov-2027 el CAT deberá incluir el costo de la garantía en efectivo "
            f"(CAT conforme a la Circular 14/2026: {redondear_cat(i_con):.1f}%)."
        )
    if (p.seguro_prima_unica or p.seguro_prima_periodica) > 0:
        advertencias.append(
            "Prima de seguro estimada con la información disponible (5.1 g). A solicitud del cliente, recalcule "
            "con la cotización de la aseguradora que él proponga y conserve la evidencia tres años."
        )

    return {
        "regimen": reg,
        "cat": cat,
        "cat_exacto": i_oficial * 100,
        "cat_con_garantia": redondear_cat(i_con),
        "cat_sin_garantia": redondear_cat(i_sin),
        "garantia_exigida": garantia_exigida,
        "hay_garantia": garantia_exigida,
        "garantia": p.garantia,
        "leyenda_cat": leyenda_cat(cat, garantia_exigida and reg["incluye_garantia"]),
        "tasa_aplicable": p.tasa_aplicable,
        "tasa_efectiva": tasa_efectiva,
        "comision_apertura": p.comision_apertura,
        "cargos_iniciales": round(cargos["total"], 2),
        "cargos_financiados": round(cargos["financiados"], 2),
        "iva_iniciales": iva_iniciales,
        "monto_entregado": round(p.monto - cargos["contado"], 2),
        "principal": filas[0]["saldo_inicial"],
        "pago_periodico": filas[0]["pago_total"],
        "monto_total_pagar": monto_total_pagar,
        "totales": totales,
        "filas": filas,
        "capas": capas_cat(p),
        "advertencias": advertencias,
    }


# --------------------------------------------------------------------------- #
# Créditos revolventes (numeral 5.4)
# --------------------------------------------------------------------------- #

METODOS_PAGO_MINIMO = {
    "intereses_mas_capital": "Intereses + % del saldo insoluto (según contrato)",
    "tarjeta_13_2011": "Regla de tarjetas: mayor entre % del saldo + intereses + IVA y % de la línea",
    "solo_intereses": "Sólo intereses (saldo constante hasta el mes 36)",
}


@dataclass
class ParametrosRevolvente:
    """Supuestos del numeral 5.4.

    * 5.4.1 iii): la metodología del Pago Mínimo y la tasa son constantes; el
      monto total de la línea es constante durante tres años. Se supone que el
      cliente dispone de la línea total al inicio y cubre el Pago Mínimo cada mes.
    * 5.4.1 iv): comisión por administración (o equivalente) registrada; si es
      anual, se cobra cada año el último día del mes de celebración del contrato
      (con el pago del primer periodo de cada año); constante tres años. Sólo las
      del titular (no tarjetas adicionales).
    * 5.4.1 v): costo de la garantía en efectivo constante tres años, o el plazo
      menor pactado para su devolución.
    * 5.4.2: 36 meses de 30 días; el saldo insoluto se amortiza al final del
      último periodo del tercer año.
    * 5.1 a): pago oportuno; sin cargos por atraso, sobregiro ni incumplimiento.
    """
    linea: float
    tasa_anual: float = 45.0
    tipo_tasa: str = "fija"
    tasa_referencia: float = 0.0
    sobretasa: float = 0.0
    base_dias: int = 360
    plazo_meses: int = PLAZO_REVOLVENTE_MESES
    iva: float = 16.0
    iva_intereses: bool = True
    metodo_pago_minimo: str = "intereses_mas_capital"
    pago_minimo_pct_saldo: float = 5.0  # % del saldo insoluto (capital)
    pago_minimo_pct_linea: float = 1.25  # % de la línea (sólo regla de tarjetas)
    comisiones_iniciales: float = 0.0  # contratación, apertura, emisión…
    comision_administracion: float = 0.0
    periodicidad_administracion: str = "anual"  # anual | mensual
    seguro_mensual: float = 0.0  # obligatorio
    seguro_opcional_mensual: float = 0.0
    garantia_pct: float = 0.0
    garantia_monto: float = 0.0
    tiie_fondeo: float = TIIE_FONDEO_DEFECTO
    rendimiento_garantia: float = 0.0
    garantia_meses: int = 0  # 0 = 36 meses; menor si el contrato pacta devolverla antes
    fecha_inicio: date = field(default_factory=date.today)
    fecha_calculo: date = field(default_factory=date.today)

    @property
    def tasa_aplicable(self) -> float:
        return self.tasa_referencia + self.sobretasa if self.tipo_tasa == "variable" else self.tasa_anual

    @property
    def garantia(self) -> float:
        return round(self.linea * self.garantia_pct / 100 + self.garantia_monto, 2)

    def validar(self) -> None:
        if self.linea <= 0:
            raise ErrorCAT("El monto de la línea de crédito debe ser mayor a cero.")
        if not 1 <= self.plazo_meses <= 600:
            raise ErrorCAT("El horizonte de cálculo debe estar entre 1 y 600 meses.")
        if self.base_dias not in (360, 365):
            raise ErrorCAT("La base de días debe ser 360 o 365.")
        if self.metodo_pago_minimo not in METODOS_PAGO_MINIMO:
            raise ErrorCAT("Método de Pago Mínimo no reconocido.")
        if self.periodicidad_administracion not in ("anual", "mensual"):
            raise ErrorCAT("Periodicidad de la comisión por administración no reconocida.")
        if self.tasa_aplicable < 0:
            raise ErrorCAT("La tasa de interés no puede ser negativa.")
        valores = [self.iva, self.pago_minimo_pct_saldo, self.pago_minimo_pct_linea, self.comisiones_iniciales,
                   self.comision_administracion, self.seguro_mensual, self.seguro_opcional_mensual,
                   self.garantia_pct, self.garantia_monto, self.tiie_fondeo, self.rendimiento_garantia,
                   self.garantia_meses]
        if any(v < 0 for v in valores):
            raise ErrorCAT("Comisiones, seguros, garantías y tasas no pueden ser negativos.")
        if self.pago_minimo_pct_saldo > 100 or self.pago_minimo_pct_linea > 100:
            raise ErrorCAT("Los porcentajes del Pago Mínimo no pueden superar 100%.")
        if self.comisiones_iniciales >= self.linea:
            raise ErrorCAT("Las comisiones iniciales no pueden igualar o superar la línea de crédito.")


def calcular_cat_revolvente(p: ParametrosRevolvente) -> dict:
    p.validar()
    reg = regimen(p.fecha_calculo)
    tasa_mes = p.tasa_aplicable / 100 * 30 / p.base_dias
    iva = p.iva / 100
    garantia = p.garantia
    costo_garantia = round(garantia * (p.tiie_fondeo - p.rendimiento_garantia) / 100 / 12, 2)
    meses_garantia = min(p.garantia_meses or p.plazo_meses, p.plazo_meses)

    filas, saldo = [], p.linea
    for k in range(1, p.plazo_meses + 1):
        interes = round(saldo * tasa_mes, 2)
        iva_interes = round(interes * iva, 2) if p.iva_intereses else 0.0
        if k == p.plazo_meses:
            capital = saldo
            pago_minimo = round(capital + interes + iva_interes, 2)
        else:
            if p.metodo_pago_minimo == "solo_intereses":
                capital = 0.0
            elif p.metodo_pago_minimo == "intereses_mas_capital":
                capital = round(saldo * p.pago_minimo_pct_saldo / 100, 2)
            else:  # tarjeta_13_2011
                pm = max(saldo * p.pago_minimo_pct_saldo / 100 + interes + iva_interes,
                         p.linea * p.pago_minimo_pct_linea / 100)
                capital = round(pm - interes - iva_interes, 2)
            capital = min(max(capital, 0.0), saldo)
            pago_minimo = round(capital + interes + iva_interes, 2)
        if p.periodicidad_administracion == "anual":
            comision = p.comision_administracion if (k - 1) % 12 == 0 else 0.0
        else:
            comision = p.comision_administracion
        iva_comision = round(comision * iva, 2)
        pago_cat = round(capital + interes + comision + p.seguro_mensual, 2)
        filas.append({
            "numero": k, "fecha": fecha_pago(p.fecha_inicio, "mensual", k), "tiempo_anios": k / 12,
            "saldo_inicial": round(saldo, 2), "capital": capital, "interes": interes, "iva_interes": iva_interes,
            "pago_minimo": pago_minimo, "comision": comision, "iva_comision": iva_comision,
            "seguro": p.seguro_mensual, "seguro_opcional": p.seguro_opcional_mensual,
            "costo_garantia": costo_garantia if k <= meses_garantia else 0.0,
            "pago_cat": pago_cat,
            "pago_total": round(pago_cat + iva_interes + iva_comision + p.seguro_opcional_mensual, 2),
            "saldo_final": round(saldo - capital, 2),
        })
        saldo = round(saldo - capital, 2)

    def flujos(con_garantia: bool) -> list[tuple[float, float]]:
        f = [(0.0, p.linea - p.comisiones_iniciales)]
        f += [(x["tiempo_anios"], -(x["pago_cat"] + (x["costo_garantia"] if con_garantia else 0.0))) for x in filas]
        return f

    i_con, i_sin = resolver_cat(flujos(True)), resolver_cat(flujos(False))
    i_oficial = i_con if reg["incluye_garantia"] else i_sin
    cat = redondear_cat(i_oficial)
    garantia_exigida = garantia > 0

    # 5.4.3.1: CAT 0.0% sólo si la promoción no cobra intereses ni comisión alguna por el acceso;
    # si existe comisión por administración, se indica que no se considera en el cálculo.
    promocion_cero = None
    if p.tasa_aplicable == 0 and p.comisiones_iniciales == 0 and p.seguro_mensual == 0:
        promocion_cero = "CAT 0.0% Sin IVA."
        if p.comision_administracion > 0:
            promocion_cero += " La comisión por administración no se considera en el cálculo del CAT."

    totales = {k: round(sum(f[k] for f in filas), 2)
               for k in ("capital", "interes", "iva_interes", "comision", "iva_comision", "seguro",
                         "seguro_opcional", "costo_garantia", "pago_cat", "pago_total")}
    iva_iniciales = round(p.comisiones_iniciales * iva, 2)

    advertencias = []
    if p.tipo_tasa == "variable":
        advertencias.append("Tasa variable: se usa el valor de la referencia a la fecha de cálculo (5.1 c).")
    if p.seguro_opcional_mensual > 0:
        advertencias.append("Los seguros opcionales no forman parte del CAT.")
    if garantia_exigida and not reg["incluye_garantia"]:
        advertencias.append(
            "A partir del 16-nov-2027 el CAT deberá incluir el costo de la garantía en efectivo "
            f"(CAT conforme a la Circular 14/2026: {redondear_cat(i_con):.1f}%)."
        )
    if p.plazo_meses != PLAZO_REVOLVENTE_MESES:
        advertencias.append(
            f"El plazo regulatorio es de {PLAZO_REVOLVENTE_MESES} meses de 30 días (5.4.2); se calculó con "
            f"{p.plazo_meses} sólo como análisis de sensibilidad."
        )
    if p.metodo_pago_minimo == "tarjeta_13_2011":
        advertencias.append(
            "Regla de Pago Mínimo de tarjetas: verifique los porcentajes vigentes de las Circulares 34/2010 y "
            "13/2011 a las que remite la definición de Pago Mínimo."
        )

    publicidad_tarjeta = (
        f"Tasa de interés ordinaria anual: {p.tasa_aplicable:.2f}% sin IVA. Comisión por administración: "
        f"${p.comision_administracion:,.2f} {'anual' if p.periodicidad_administracion == 'anual' else 'mensual'} sin IVA."
    )

    return {
        "regimen": reg,
        "cat": cat,
        "cat_exacto": i_oficial * 100,
        "cat_con_garantia": redondear_cat(i_con),
        "cat_sin_garantia": redondear_cat(i_sin),
        "garantia_exigida": garantia_exigida,
        "hay_garantia": garantia_exigida,
        "garantia": garantia,
        "leyenda_cat": leyenda_cat(cat, garantia_exigida and reg["incluye_garantia"]),
        "promocion_cero": promocion_cero,
        "publicidad_tarjeta": publicidad_tarjeta,
        "tasa_aplicable": p.tasa_aplicable,
        "tasa_efectiva": ((1 + tasa_mes) ** 12 - 1) * 100,
        "interes_primer_mes": filas[0]["interes"],
        "pago_minimo_primer_mes": filas[0]["pago_minimo"],
        "saldo_mes_36": filas[-1]["saldo_inicial"],
        "monto_neto_inicial": round(p.linea - p.comisiones_iniciales, 2),
        "iva_iniciales": iva_iniciales,
        "monto_total_pagar": round(totales["pago_total"] + p.comisiones_iniciales + iva_iniciales, 2),
        "totales": totales,
        "filas": filas,
        "advertencias": advertencias,
    }


# --------------------------------------------------------------------------- #
# CAT de publicidad (numeral 5.2)
# --------------------------------------------------------------------------- #

TIPOS_EXCLUIDOS = {  # 5.2.3
    "empleado": "Créditos a empleados",
    "relacionada": "Créditos a personas relacionadas",
    "reestructura": "Financiamientos provenientes de reestructura",
    "promocion": "Créditos originados por una promoción que mejora términos",
}


def percentil(valores: list[float], q: float, metodo: str = "interpolacion") -> float:
    """Percentil ``q`` (0-100).

    ``interpolacion``: interpolación lineal, igual a PERCENTIL.INC de Excel.
    ``rango_cercano``: menor valor con al menos q% de observaciones ≤ él.
    """
    if not valores:
        raise ErrorCAT("No hay valores de CAT para calcular el percentil.")
    datos = sorted(valores)
    if metodo == "interpolacion":
        pos = (len(datos) - 1) * q / 100
        bajo = math.floor(pos)
        alto = min(bajo + 1, len(datos) - 1)
        return datos[bajo] + (datos[alto] - datos[bajo]) * (pos - bajo)
    if metodo == "rango_cercano":
        return datos[max(1, math.ceil(q / 100 * len(datos))) - 1]
    raise ErrorCAT(f"Método de percentil no reconocido: {metodo}.")


def leer_cats(texto: str) -> list[dict]:
    """Renglones ``cat[,monto[,cantidad[,tipo]]]`` (separador coma, punto y coma o tabulador).

    ``cantidad`` agrupa contratos con el mismo CAT (como en la plantilla de Excel); ``tipo``
    marca exclusiones del 5.2.3 (empleado, relacionada, reestructura, promocion). Se ignoran
    encabezados. Los CAT pueden venir en porcentaje (41.3) o en decimal (0.413): si todos son
    menores o iguales a 1 se interpretan como decimales.
    """
    registros = []
    for renglon in texto.replace("\r", "").split("\n"):
        renglon = renglon.strip()
        if not renglon:
            continue
        partes = [x.strip() for x in renglon.replace(";", ",").replace("\t", ",").split(",")]
        limpio = [x.replace("%", "").replace("$", "").replace(" ", "") for x in partes]
        try:
            cat = float(limpio[0])
        except ValueError:
            continue
        def num(i):
            try:
                return float(limpio[i]) if len(limpio) > i and limpio[i] else None
            except ValueError:
                return None
        cantidad = num(2)
        tipo = partes[3].strip().lower() if len(partes) > 3 else ""
        registros.append({"cat": cat, "monto": num(1), "cantidad": int(cantidad) if cantidad else 1, "tipo": tipo})
    if registros and all(r["cat"] <= 1 for r in registros):
        for r in registros:
            r["cat"] *= 100
    return registros


def periodo_referencia(fecha_calculo: date) -> tuple[date, date]:
    """Seis meses previos, contados a partir del último día natural del mes anterior (5.2.1/5.2.2)."""
    fin = fecha_calculo.replace(day=1) - timedelta(days=1)
    inicio = _sumar_meses(fin.replace(day=1), -5)
    return inicio, fin


def cat_publicidad(
    registros: list,
    fecha_calculo: date,
    origen: str = "otorgados",
    metodo: str = "interpolacion",
    hay_garantia: bool = False,
    vigencia_desde: date | None = None,
    vigencia_hasta: date | None = None,
) -> dict:
    """CAT de publicidad (percentil 66) y, como referencia, el CAT promedio del régimen previo."""
    regs = [r if isinstance(r, dict) else {"cat": r[0], "monto": r[1], "cantidad": 1, "tipo": ""} for r in registros]
    if not regs:
        raise ErrorCAT("Capture al menos un CAT.")
    if any(r["cat"] < 0 or r["cantidad"] < 1 for r in regs):
        raise ErrorCAT("Los CAT no pueden ser negativos y la cantidad debe ser al menos 1.")
    excluidos = {}
    validos = []
    for r in regs:
        if r["tipo"] in TIPOS_EXCLUIDOS:
            excluidos[r["tipo"]] = excluidos.get(r["tipo"], 0) + r["cantidad"]
        else:
            validos.append(r)
    if not validos:
        raise ErrorCAT("Todos los registros corresponden a créditos excluidos (5.2.3).")
    cats = [r["cat"] for r in validos for _ in range(r["cantidad"])]
    n = len(cats)
    p66 = percentil(cats, 66, metodo)
    promedio = sum(cats) / n
    con_monto = [r for r in validos if r["monto"]]
    ponderado = (sum(r["cat"] * r["monto"] * r["cantidad"] for r in con_monto)
                 / sum(r["monto"] * r["cantidad"] for r in con_monto)) if con_monto else None

    observaciones = []
    if origen == "otorgados" and n < MINIMO_CONTRATOS_PUBLICIDAD:
        observaciones.append(
            f"Con {n} contratos (menos de {MINIMO_CONTRATOS_PUBLICIDAD}) en los seis meses previos, debe usarse el "
            "percentil 66 de la distribución proyectada de los créditos que se prevé otorgar en los seis meses "
            "siguientes (5.2.1)."
        )
    if origen == "proyeccion" and n >= MINIMO_CONTRATOS_PUBLICIDAD:
        observaciones.append(
            f"Si en los seis meses previos se originaron {MINIMO_CONTRATOS_PUBLICIDAD} o más contratos, debe "
            "usarse la distribución real de esos contratos, no una proyección (5.2.2)."
        )
    reg = regimen(fecha_calculo)
    valor = redondear_cat(p66 / 100)
    vigencia = ""
    if vigencia_desde and vigencia_hasta:
        if vigencia_hasta < vigencia_desde:
            raise ErrorCAT("La vigencia final de la oferta no puede ser anterior a la inicial.")
        vigencia = f"Vigencia de la oferta: del {vigencia_desde:%d/%m/%Y} al {vigencia_hasta:%d/%m/%Y}."
    else:
        observaciones.append("Indique el periodo de vigencia de la oferta: es obligatorio en la publicidad (7 iv).")
    fecha = f"Fecha de cálculo: {fecha_calculo:%d/%m/%Y}."
    leyenda_nueva = leyenda_cat(valor, hay_garantia, publicidad=True, vigencia=f"{vigencia} {fecha}".strip())
    base_promedio = ponderado if ponderado is not None else promedio
    leyenda_previa = (f"CAT PROMEDIO {redondear_cat(base_promedio / 100):.1f}% Sin IVA. Para fines informativos y "
                      f"de comparación. {fecha} {vigencia}".strip())
    inicio, fin = periodo_referencia(fecha_calculo)
    return {
        "regimen": reg,
        "n": n,
        "excluidos": {TIPOS_EXCLUIDOS[k]: v for k, v in excluidos.items()},
        "origen": origen,
        "metodo": metodo,
        "percentil_66": p66,
        "cat_publicidad": valor,
        "promedio_simple": promedio,
        "promedio_ponderado": ponderado,
        "minimo": min(cats),
        "maximo": max(cats),
        "periodo_inicio": inicio,
        "periodo_fin": fin,
        "leyenda_vigente": leyenda_nueva if reg["clave"] == "c14_2026" else leyenda_previa,
        "leyenda_nueva": leyenda_nueva,
        "leyenda_previa": leyenda_previa,
        "observaciones": observaciones,
        "histograma": _histograma(cats),
    }


def _histograma(valores: list[float], bins: int = 20) -> list[dict]:
    minimo, maximo = min(valores), max(valores)
    ancho = (maximo - minimo) / bins or 1
    conteo = [0] * bins
    for v in valores:
        conteo[min(int((v - minimo) / ancho), bins - 1)] += 1
    tope = max(conteo) or 1
    return [{"desde": minimo + ancho * b, "conteo": c, "altura": c / tope * 100} for b, c in enumerate(conteo)]
