"""Motor de cálculo del Costo Anual Total (CAT).

Base normativa
--------------
* Circular 21/2009 del Banco de México (reglas del CAT) y su modificación por
  la **Circular 14/2026** (DOF 13-nov-2026), que entra en vigor el
  **16 de noviembre de 2027** (``FECHA_REFORMA``).
* Ley para la Transparencia y Ordenamiento de los Servicios Financieros (LTOSF).

Ecuación del CAT (Circular 21/2009)::

    Σ_j  A_j / (1 + i)^t_j  =  Σ_k  B_k / (1 + i)^s_k

``A_j`` son las disposiciones del crédito, ``B_k`` los pagos que realiza el
acreditado, ``t_j``/``s_k`` el tiempo en años (y fracción) transcurrido desde
el inicio de la operación, e ``i`` el CAT expresado como tasa anual efectiva.
El CAT se reporta en porcentaje con un decimal y **sin IVA**.

Cambios de la Circular 14/2026 que el motor incorpora (a partir de
``FECHA_REFORMA``):

* Comisiones de contratación, apertura, disposición, administración,
  preoriginación o equivalentes, y primas de seguros obligatorios, aun cuando
  se financien dentro del propio crédito.
* El **costo de las garantías en efectivo**: los intereses que el monto
  depositado generaría a la TIIE de Fondeo, menos el rendimiento que la entidad
  pague por mantenerlo. Cuando existe, debe acompañarse de la leyenda
  ``LEYENDA_GARANTIA`` inmediatamente después del valor del CAT.
* En publicidad, el "CAT promedio" se sustituye por el **CAT de publicidad**,
  el percentil 66 de la distribución del CAT de los contratos (ver
  ``cat_publicidad``).

Los criterios que el texto oficial pudiera precisar de forma distinta (método
del percentil, base de días de la TIIE de Fondeo, etc.) están expuestos como
parámetros para ajustarlos sin cambiar el código.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date, timedelta

FECHA_REFORMA = date(2027, 11, 16)
LEYENDA_GARANTIA = "El CAT refleja el costo asociado a la garantía en efectivo exigida"
MINIMO_CONTRATOS_PUBLICIDAD = 100

# periodicidad -> (pagos por año, días por periodo, días naturales para fechas)
PERIODICIDADES: dict[str, tuple[int, int, int]] = {
    "semanal": (52, 7, 7),
    "catorcenal": (26, 14, 14),
    "quincenal": (24, 15, 15),
    "mensual": (12, 30, 30),
    "bimestral": (6, 60, 60),
    "trimestral": (4, 90, 90),
    "semestral": (2, 180, 180),
    "anual": (1, 360, 365),
}


class ErrorCAT(ValueError):
    """Parámetros inválidos o ecuación sin solución."""


@dataclass
class ParametrosCredito:
    monto: float
    plazo_pagos: int
    periodicidad: str = "mensual"
    tasa_anual: float = 30.0  # % anual ordinaria, sin IVA
    tipo_tasa: str = "fija"  # fija | variable
    tasa_referencia: float = 0.0  # % (p. ej. TIIE) a la fecha de cálculo, sólo tasa variable
    sobretasa: float = 0.0  # puntos porcentuales, sólo tasa variable
    tasa_moratoria: float = 0.0  # % anual, informativa (no entra al CAT)
    base_dias: int = 360
    amortizacion: str = "pagos_fijos"  # pagos_fijos | capital_constante
    iva: float = 16.0  # % IVA sobre intereses y comisiones (informativo; el CAT es sin IVA)
    iva_intereses: bool = True
    # Comisiones
    comision_apertura_pct: float = 0.0
    comision_apertura_monto: float = 0.0
    comision_apertura_financiada: bool = False
    otras_comisiones_iniciales: float = 0.0  # investigación, preoriginación, contratación…
    comision_administracion: float = 0.0  # por periodo
    # Seguros
    seguro_prima_unica: float = 0.0
    seguro_prima_unica_financiada: bool = False
    seguro_prima_periodica: float = 0.0
    seguro_opcional_periodico: float = 0.0  # se muestra, no entra al CAT
    # Garantía en efectivo (ahorro / garantía líquida)
    garantia_pct: float = 0.0
    garantia_monto: float = 0.0
    tiie_fondeo: float = 0.0  # % anual
    rendimiento_garantia: float = 0.0  # % anual que paga la entidad
    base_dias_tiie: int = 360
    # Fechas
    fecha_inicio: date = field(default_factory=date.today)
    fecha_calculo: date = field(default_factory=date.today)

    @property
    def tasa_aplicable(self) -> float:
        if self.tipo_tasa == "variable":
            return self.tasa_referencia + self.sobretasa
        return self.tasa_anual

    @property
    def comision_apertura(self) -> float:
        return round(self.monto * self.comision_apertura_pct / 100 + self.comision_apertura_monto, 2)

    @property
    def garantia(self) -> float:
        return round(self.monto * self.garantia_pct / 100 + self.garantia_monto, 2)

    def validar(self) -> None:
        if self.monto <= 0:
            raise ErrorCAT("El monto del crédito debe ser mayor a cero.")
        if self.plazo_pagos < 1 or self.plazo_pagos > 1200:
            raise ErrorCAT("El número de pagos debe estar entre 1 y 1,200.")
        if self.periodicidad not in PERIODICIDADES:
            raise ErrorCAT(f"Periodicidad no reconocida: {self.periodicidad}.")
        if self.base_dias not in (360, 365) or self.base_dias_tiie not in (360, 365):
            raise ErrorCAT("La base de días debe ser 360 o 365.")
        if self.amortizacion not in ("pagos_fijos", "capital_constante"):
            raise ErrorCAT("Método de amortización no reconocido.")
        if self.tasa_aplicable < 0:
            raise ErrorCAT("La tasa de interés no puede ser negativa.")
        negativos = [
            self.comision_apertura_pct, self.comision_apertura_monto, self.otras_comisiones_iniciales,
            self.comision_administracion, self.seguro_prima_unica, self.seguro_prima_periodica,
            self.seguro_opcional_periodico, self.garantia_pct, self.garantia_monto, self.tiie_fondeo,
            self.rendimiento_garantia, self.iva, self.tasa_moratoria,
        ]
        if any(v < 0 for v in negativos):
            raise ErrorCAT("Comisiones, seguros, garantías y tasas no pueden ser negativos.")
        entregado = self.monto - self._cargos_iniciales_no_financiados()
        if entregado <= 0:
            raise ErrorCAT("Las comisiones y primas iniciales no pueden igualar o superar el monto del crédito.")

    def _cargos_iniciales_no_financiados(self) -> float:
        cargos = self.otras_comisiones_iniciales
        if not self.comision_apertura_financiada:
            cargos += self.comision_apertura
        if not self.seguro_prima_unica_financiada:
            cargos += self.seguro_prima_unica
        return cargos


def regimen(fecha_calculo: date) -> dict:
    """Régimen normativo aplicable según la fecha de cálculo."""
    if fecha_calculo >= FECHA_REFORMA:
        return {
            "clave": "c14_2026",
            "nombre": "Circular 21/2009 modificada por la Circular 14/2026",
            "descripcion": (
                "En vigor desde el 16 de noviembre de 2027: incluye el costo de garantías en efectivo "
                "(TIIE de Fondeo) y en publicidad se utiliza el CAT de publicidad (percentil 66)."
            ),
            "incluye_garantia": True,
            "etiqueta_publicidad": "CAT de publicidad",
        }
    return {
        "clave": "c21_2009",
        "nombre": "Circular 21/2009 (texto previo a la Circular 14/2026)",
        "descripcion": (
            "Régimen aplicable hasta el 15 de noviembre de 2027. La Circular 14/2026 entra en vigor "
            "el 16 de noviembre de 2027; se muestra el CAT reformado como comparativo para la transición."
        ),
        "incluye_garantia": False,
        "etiqueta_publicidad": "CAT PROMEDIO",
    }


def _sumar_meses(fecha: date, meses: int) -> date:
    mes = fecha.month - 1 + meses
    anio = fecha.year + mes // 12
    mes = mes % 12 + 1
    dias_mes = [31, 29 if (anio % 4 == 0 and (anio % 100 != 0 or anio % 400 == 0)) else 28,
                31, 30, 31, 30, 31, 31, 30, 31, 30, 31][mes - 1]
    return date(anio, mes, min(fecha.day, dias_mes))


def fecha_pago(inicio: date, periodicidad: str, k: int) -> date:
    meses = {"mensual": 1, "bimestral": 2, "trimestral": 3, "semestral": 6, "anual": 12}
    if periodicidad in meses:
        return _sumar_meses(inicio, meses[periodicidad] * k)
    if periodicidad == "quincenal":
        base = _sumar_meses(inicio, k // 2)
        return base + timedelta(days=15) if k % 2 else base
    return inicio + timedelta(days=PERIODICIDADES[periodicidad][2] * k)


def tabla_amortizacion(p: ParametrosCredito) -> list[dict]:
    """Tabla de amortización con desglose de conceptos que integran el CAT."""
    p.validar()
    por_anio, dias_periodo, _ = PERIODICIDADES[p.periodicidad]
    tasa_periodo = p.tasa_aplicable / 100 * dias_periodo / p.base_dias
    principal = p.monto
    if p.comision_apertura_financiada:
        principal += p.comision_apertura
    if p.seguro_prima_unica_financiada:
        principal += p.seguro_prima_unica
    n = p.plazo_pagos
    if p.amortizacion == "pagos_fijos":
        if tasa_periodo == 0:
            cuota = principal / n
        else:
            cuota = principal * tasa_periodo / (1 - (1 + tasa_periodo) ** -n)
        cuota = round(cuota, 2)
    else:
        cuota = None
    capital_constante = round(principal / n, 2)

    garantia = p.garantia
    tasa_garantia = max(p.tiie_fondeo - p.rendimiento_garantia, 0.0) / 100
    costo_garantia = round(garantia * tasa_garantia * dias_periodo / p.base_dias_tiie, 2)
    iva = p.iva / 100

    filas = []
    saldo = round(principal, 2)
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
        seguro = p.seguro_prima_periodica
        pago_cat = capital + interes + comision + seguro  # sin IVA
        pago_total = pago_cat + iva_interes + iva_comision + p.seguro_opcional_periodico
        filas.append({
            "numero": k,
            "fecha": fecha_pago(p.fecha_inicio, p.periodicidad, k),
            "tiempo_anios": k / por_anio,
            "saldo_inicial": saldo,
            "capital": capital,
            "interes": interes,
            "iva_interes": iva_interes,
            "comision": comision,
            "iva_comision": iva_comision,
            "seguro": seguro,
            "seguro_opcional": p.seguro_opcional_periodico,
            "costo_garantia": costo_garantia,
            "pago_cat": round(pago_cat, 2),
            "pago_total": round(pago_total, 2),
            "saldo_final": saldo_final,
        })
        saldo = saldo_final
    return filas


def flujos_cat(p: ParametrosCredito, filas: list[dict], incluir_garantia: bool) -> list[tuple[float, float]]:
    """Flujos (tiempo en años, monto) desde la óptica del acreditado.

    Positivo = disposición recibida (A_j); negativo = pago realizado (B_k).
    """
    inicial = p.monto - p._cargos_iniciales_no_financiados()
    flujos = [(0.0, inicial)]
    for f in filas:
        pago = f["pago_cat"] + (f["costo_garantia"] if incluir_garantia else 0.0)
        flujos.append((f["tiempo_anios"], -pago))
    return flujos


def _vpn(flujos: list[tuple[float, float]], i: float) -> float:
    return sum(monto / (1 + i) ** t for t, monto in flujos)


def resolver_cat(flujos: list[tuple[float, float]]) -> float:
    """Resuelve la tasa anual efectiva ``i`` (fracción) que iguala disposiciones y pagos."""
    bajo, alto = -0.9999, 1.0
    f_bajo = _vpn(flujos, bajo)
    while _vpn(flujos, alto) * f_bajo > 0:
        alto *= 2
        if alto > 1e7:
            raise ErrorCAT("No fue posible resolver la ecuación del CAT con los datos proporcionados.")
    i = 0.3
    for _ in range(200):  # bisección robusta (el VPN es monótono en i para estos flujos)
        i = (bajo + alto) / 2
        f_i = _vpn(flujos, i)
        if abs(f_i) < 1e-9 or (alto - bajo) < 1e-13:
            break
        if f_i * f_bajo > 0:
            bajo, f_bajo = i, f_i
        else:
            alto = i
    return i


def redondear_cat(i: float) -> float:
    """CAT en porcentaje con un decimal (redondeo aritmético, no bancario)."""
    return math.floor(i * 1000 + 0.5) / 10


def calcular_cat(p: ParametrosCredito) -> dict:
    """Calcula CAT, tabla de amortización, totales y leyendas obligatorias."""
    p.validar()
    reg = regimen(p.fecha_calculo)
    filas = tabla_amortizacion(p)
    hay_garantia = p.garantia > 0 and p.tiie_fondeo > p.rendimiento_garantia

    i_con = resolver_cat(flujos_cat(p, filas, incluir_garantia=True))
    i_sin = resolver_cat(flujos_cat(p, filas, incluir_garantia=False))
    i_oficial = i_con if reg["incluye_garantia"] else i_sin

    por_anio = PERIODICIDADES[p.periodicidad][0]
    tasa = p.tasa_aplicable
    tasa_efectiva = ((1 + tasa / 100 / por_anio) ** por_anio - 1) * 100

    totales = {
        k: round(sum(f[k] for f in filas), 2)
        for k in ("capital", "interes", "iva_interes", "comision", "iva_comision", "seguro",
                  "seguro_opcional", "costo_garantia", "pago_cat", "pago_total")
    }
    cargos_iniciales = p.otras_comisiones_iniciales + p.comision_apertura + p.seguro_prima_unica
    iva_iniciales = round((p.otras_comisiones_iniciales + p.comision_apertura) * p.iva / 100, 2)
    monto_total_pagar = round(
        totales["pago_total"]
        + (0 if p.comision_apertura_financiada else p.comision_apertura)
        + (0 if p.seguro_prima_unica_financiada else p.seguro_prima_unica)
        + p.otras_comisiones_iniciales + iva_iniciales, 2
    )

    cat = redondear_cat(i_oficial)
    leyenda_cat = f"CAT {cat:.1f}% sin IVA. Para fines informativos y de comparación."
    if reg["incluye_garantia"] and hay_garantia:
        leyenda_cat = f"CAT {cat:.1f}% sin IVA. {LEYENDA_GARANTIA}. Para fines informativos y de comparación."

    advertencias = []
    if p.tipo_tasa == "variable":
        advertencias.append(
            "Tasa variable: el CAT se calcula con el valor de la tasa de referencia vigente a la fecha "
            "de cálculo; debe indicarse la referencia, la sobretasa y que el CAT puede variar."
        )
    if p.seguro_opcional_periodico > 0:
        advertencias.append("Los seguros opcionales no forman parte del CAT; se incluyen sólo en el monto total a pagar.")
    if p.garantia > 0 and not hay_garantia:
        advertencias.append(
            "La garantía en efectivo no genera costo para el CAT porque el rendimiento pagado es igual o "
            "mayor a la TIIE de Fondeo."
        )
    if p.garantia > 0 and p.tiie_fondeo == 0:
        advertencias.append("Capture la TIIE de Fondeo vigente a la fecha de cálculo para valuar la garantía en efectivo.")
    if not reg["incluye_garantia"] and hay_garantia:
        advertencias.append(
            "A partir del 16-nov-2027 el CAT deberá incluir el costo de la garantía en efectivo "
            f"(CAT reformado: {redondear_cat(i_con):.1f}%)."
        )

    return {
        "regimen": reg,
        "cat": cat,
        "cat_exacto": i_oficial * 100,
        "cat_con_garantia": redondear_cat(i_con),
        "cat_sin_garantia": redondear_cat(i_sin),
        "hay_garantia": hay_garantia,
        "garantia": p.garantia,
        "leyenda_cat": leyenda_cat,
        "tasa_aplicable": tasa,
        "tasa_efectiva": tasa_efectiva,
        "tasa_moratoria": p.tasa_moratoria,
        "comision_apertura": p.comision_apertura,
        "cargos_iniciales": round(cargos_iniciales, 2),
        "iva_iniciales": iva_iniciales,
        "monto_entregado": round(p.monto - p._cargos_iniciales_no_financiados(), 2),
        "principal": filas[0]["saldo_inicial"],
        "pago_periodico": filas[0]["pago_total"],
        "monto_total_pagar": monto_total_pagar,
        "totales": totales,
        "filas": filas,
        "advertencias": advertencias,
    }


# --------------------------------------------------------------------------- #
# CAT de publicidad
# --------------------------------------------------------------------------- #

def percentil(valores: list[float], q: float, metodo: str = "rango_cercano") -> float:
    """Percentil ``q`` (0-100). ``rango_cercano``: menor valor con al menos q% de observaciones ≤ él."""
    if not valores:
        raise ErrorCAT("No hay valores de CAT para calcular el percentil.")
    datos = sorted(valores)
    if metodo == "rango_cercano":
        rango = max(1, math.ceil(q / 100 * len(datos)))
        return datos[rango - 1]
    if metodo == "interpolacion":
        pos = (len(datos) - 1) * q / 100
        bajo = math.floor(pos)
        alto = min(bajo + 1, len(datos) - 1)
        return datos[bajo] + (datos[alto] - datos[bajo]) * (pos - bajo)
    raise ErrorCAT(f"Método de percentil no reconocido: {metodo}.")


def leer_cats(texto: str) -> list[tuple[float, float | None]]:
    """Lee renglones ``cat`` o ``cat,monto`` (acepta ';' o tabulador; ignora encabezados)."""
    registros = []
    for renglon in texto.replace("\r", "").split("\n"):
        renglon = renglon.strip()
        if not renglon:
            continue
        partes = [x.strip().replace("%", "").replace("$", "") for x in renglon.replace(";", ",").replace("\t", ",").split(",")]
        try:
            cat = float(partes[0])
        except ValueError:
            continue  # encabezado u otro texto
        monto = None
        if len(partes) > 1 and partes[1]:
            try:
                monto = float(partes[1].replace(" ", ""))
            except ValueError:
                monto = None
        registros.append((cat, monto))
    return registros


def cat_publicidad(
    registros: list[tuple[float, float | None]],
    fecha_calculo: date,
    origen: str = "otorgados",
    metodo: str = "rango_cercano",
    hay_garantia: bool = False,
    vigencia_desde: date | None = None,
    vigencia_hasta: date | None = None,
) -> dict:
    """CAT de publicidad (percentil 66) y CAT promedio (régimen previo).

    ``origen``: ``otorgados`` (contratos de los últimos seis meses) o
    ``proyeccion`` (créditos que se espera otorgar en los siguientes seis meses,
    permitido sólo cuando hubo menos de 100 contratos).
    """
    if not registros:
        raise ErrorCAT("Capture al menos un CAT.")
    cats = [c for c, _ in registros]
    if any(c < 0 for c in cats):
        raise ErrorCAT("Los valores de CAT no pueden ser negativos.")
    n = len(cats)
    p66 = percentil(cats, 66, metodo)
    promedio = sum(cats) / n
    con_monto = [(c, m) for c, m in registros if m]
    ponderado = sum(c * m for c, m in con_monto) / sum(m for _, m in con_monto) if con_monto else None

    observaciones = []
    if origen == "otorgados" and n < MINIMO_CONTRATOS_PUBLICIDAD:
        observaciones.append(
            f"Con {n} contratos (menos de {MINIMO_CONTRATOS_PUBLICIDAD}) en el semestre, el CAT de publicidad debe "
            "estimarse con el percentil 66 de los créditos que se espera otorgar en los siguientes seis meses (proyección)."
        )
    if origen == "proyeccion" and n >= MINIMO_CONTRATOS_PUBLICIDAD:
        observaciones.append(
            f"Se capturó una proyección con {n} registros; si en el último semestre se otorgaron "
            f"{MINIMO_CONTRATOS_PUBLICIDAD} o más contratos, debe usarse la distribución real de esos contratos."
        )

    reg = regimen(fecha_calculo)
    valor = redondear_cat(p66 / 100)
    vigencia = ""
    if vigencia_desde and vigencia_hasta:
        if vigencia_hasta < vigencia_desde:
            raise ErrorCAT("La vigencia final de la oferta no puede ser anterior a la inicial.")
        vigencia = f" Vigencia de la oferta: del {vigencia_desde:%d/%m/%Y} al {vigencia_hasta:%d/%m/%Y}."
    garantia = f" {LEYENDA_GARANTIA}." if hay_garantia else ""
    leyenda_nueva = (
        f"CAT de publicidad {valor:.1f}% sin IVA.{garantia} Para fines informativos y de comparación. "
        f"Fecha de cálculo: {fecha_calculo:%d/%m/%Y}.{vigencia}"
    )
    base_promedio = ponderado if ponderado is not None else promedio
    leyenda_previa = (
        f"CAT PROMEDIO {redondear_cat(base_promedio / 100):.1f}% sin IVA. Para fines informativos y de comparación. "
        f"Fecha de cálculo: {fecha_calculo:%d/%m/%Y}.{vigencia}"
    )
    if vigencia == "":
        observaciones.append("Indique el periodo de vigencia de la oferta: la publicidad debe precisarlo.")

    return {
        "regimen": reg,
        "n": n,
        "origen": origen,
        "metodo": metodo,
        "percentil_66": p66,
        "cat_publicidad": valor,
        "promedio_simple": promedio,
        "promedio_ponderado": ponderado,
        "minimo": min(cats),
        "maximo": max(cats),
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


# --------------------------------------------------------------------------- #
# Créditos revolventes (tarjetas de crédito y líneas revolventes)
# --------------------------------------------------------------------------- #
TIIE_FONDEO_DEFECTO = 6.25
PLAZO_REVOLVENTE_MESES = 36  # 36 meses de 30 días (Circular 21/2009 vigente, Circular 14/2026)


@dataclass
class ParametrosRevolvente:
    """Supuestos del CAT para créditos revolventes.

    * El acreditado dispone del monto total de la línea al inicio.
    * La línea (saldo) es constante durante 36 meses de 30 días cada uno y se
      liquida al cierre del tercer año, sin importar el plazo real ni la
      renovación automática.
    * Paga cada mes los intereses ordinarios, comisiones y seguros obligatorios
      (cumple oportunamente: sin cargos por pago tardío, sobregiro ni
      incumplimiento).
    * La anualidad se cobra al inicio de cada año del horizonte.
    """
    linea: float
    tasa_anual: float = 45.0
    tipo_tasa: str = "fija"
    tasa_referencia: float = 0.0
    sobretasa: float = 0.0
    tasa_moratoria: float = 0.0
    base_dias: int = 360
    plazo_meses: int = PLAZO_REVOLVENTE_MESES
    iva: float = 16.0
    iva_intereses: bool = True
    comisiones_iniciales: float = 0.0  # apertura, contratación, emisión de plástico…
    anualidad: float = 0.0
    comision_mensual: float = 0.0  # administración, manejo de cuenta…
    seguro_mensual: float = 0.0  # obligatorio
    seguro_opcional_mensual: float = 0.0
    pago_minimo_pct: float = 0.0  # informativo (carátula / estado de cuenta)
    garantia_pct: float = 0.0
    garantia_monto: float = 0.0
    tiie_fondeo: float = TIIE_FONDEO_DEFECTO
    rendimiento_garantia: float = 0.0
    base_dias_tiie: int = 360
    fecha_inicio: date = field(default_factory=date.today)
    fecha_calculo: date = field(default_factory=date.today)

    @property
    def tasa_aplicable(self) -> float:
        if self.tipo_tasa == "variable":
            return self.tasa_referencia + self.sobretasa
        return self.tasa_anual

    @property
    def garantia(self) -> float:
        return round(self.linea * self.garantia_pct / 100 + self.garantia_monto, 2)

    def validar(self) -> None:
        if self.linea <= 0:
            raise ErrorCAT("El monto de la línea de crédito debe ser mayor a cero.")
        if self.plazo_meses < 1 or self.plazo_meses > 600:
            raise ErrorCAT("El horizonte de cálculo debe estar entre 1 y 600 meses.")
        if self.base_dias not in (360, 365) or self.base_dias_tiie not in (360, 365):
            raise ErrorCAT("La base de días debe ser 360 o 365.")
        if self.tasa_aplicable < 0:
            raise ErrorCAT("La tasa de interés no puede ser negativa.")
        valores = [self.tasa_moratoria, self.iva, self.comisiones_iniciales, self.anualidad, self.comision_mensual,
                   self.seguro_mensual, self.seguro_opcional_mensual, self.pago_minimo_pct, self.garantia_pct,
                   self.garantia_monto, self.tiie_fondeo, self.rendimiento_garantia]
        if any(v < 0 for v in valores):
            raise ErrorCAT("Comisiones, seguros, garantías y tasas no pueden ser negativos.")
        if self.comisiones_iniciales + self.anualidad >= self.linea:
            raise ErrorCAT("Las comisiones iniciales y la anualidad no pueden igualar o superar la línea de crédito.")


def calcular_cat_revolvente(p: ParametrosRevolvente) -> dict:
    """CAT de un crédito revolvente bajo los supuestos de ``ParametrosRevolvente``."""
    p.validar()
    reg = regimen(p.fecha_calculo)
    tasa = p.tasa_aplicable
    interes = round(p.linea * tasa / 100 * 30 / p.base_dias, 2)
    iva = p.iva / 100
    garantia = p.garantia
    costo_garantia = round(garantia * max(p.tiie_fondeo - p.rendimiento_garantia, 0) / 100 * 30 / p.base_dias_tiie, 2)
    hay_garantia = costo_garantia > 0

    filas = []
    for k in range(1, p.plazo_meses + 1):
        anualidad = p.anualidad if k % 12 == 0 and k < p.plazo_meses else 0.0  # inicio de los años 2, 3…
        capital = p.linea if k == p.plazo_meses else 0.0
        comisiones = p.comision_mensual + anualidad
        iva_interes = round(interes * iva, 2) if p.iva_intereses else 0.0
        iva_comision = round(comisiones * iva, 2)
        pago_cat = round(capital + interes + comisiones + p.seguro_mensual, 2)
        filas.append({
            "numero": k,
            "fecha": fecha_pago(p.fecha_inicio, "mensual", k),
            "tiempo_anios": k / 12,
            "saldo": p.linea,
            "capital": capital,
            "interes": interes,
            "iva_interes": iva_interes,
            "comision": p.comision_mensual,
            "anualidad": anualidad,
            "iva_comision": iva_comision,
            "seguro": p.seguro_mensual,
            "seguro_opcional": p.seguro_opcional_mensual,
            "costo_garantia": costo_garantia,
            "pago_cat": pago_cat,
            "pago_total": round(pago_cat + iva_interes + iva_comision + p.seguro_opcional_mensual, 2),
        })

    inicial = p.linea - p.comisiones_iniciales - p.anualidad

    def flujos(con_garantia: bool) -> list[tuple[float, float]]:
        f = [(0.0, inicial)]
        for x in filas:
            f.append((x["tiempo_anios"], -(x["pago_cat"] + (x["costo_garantia"] if con_garantia else 0.0))))
        return f

    i_con, i_sin = resolver_cat(flujos(True)), resolver_cat(flujos(False))
    i_oficial = i_con if reg["incluye_garantia"] else i_sin
    cat = redondear_cat(i_oficial)
    leyenda = f"CAT {cat:.1f}% sin IVA. Para fines informativos y de comparación."
    if reg["incluye_garantia"] and hay_garantia:
        leyenda = f"CAT {cat:.1f}% sin IVA. {LEYENDA_GARANTIA}. Para fines informativos y de comparación."

    totales = {k: round(sum(f[k] for f in filas), 2)
               for k in ("interes", "iva_interes", "comision", "anualidad", "iva_comision", "seguro",
                         "seguro_opcional", "costo_garantia", "pago_cat", "pago_total")}
    iva_iniciales = round((p.comisiones_iniciales + p.anualidad) * iva, 2)
    advertencias = []
    if p.tipo_tasa == "variable":
        advertencias.append("Tasa variable: se usa el valor de la tasa de referencia vigente a la fecha de cálculo.")
    if p.seguro_opcional_mensual > 0:
        advertencias.append("Los seguros opcionales no forman parte del CAT.")
    if not reg["incluye_garantia"] and hay_garantia:
        advertencias.append(
            "A partir del 16-nov-2027 el CAT deberá incluir el costo de la garantía en efectivo "
            f"(CAT reformado: {redondear_cat(i_con):.1f}%)."
        )
    if p.plazo_meses != PLAZO_REVOLVENTE_MESES:
        advertencias.append(
            f"El horizonte regulatorio es de {PLAZO_REVOLVENTE_MESES} meses; se calculó con {p.plazo_meses} "
            "sólo como análisis de sensibilidad."
        )

    return {
        "regimen": reg,
        "cat": cat,
        "cat_exacto": i_oficial * 100,
        "cat_con_garantia": redondear_cat(i_con),
        "cat_sin_garantia": redondear_cat(i_sin),
        "hay_garantia": hay_garantia,
        "garantia": garantia,
        "leyenda_cat": leyenda,
        "tasa_aplicable": tasa,
        "tasa_efectiva": ((1 + tasa / 100 * 30 / p.base_dias) ** 12 - 1) * 100,
        "tasa_moratoria": p.tasa_moratoria,
        "interes_mensual": interes,
        "pago_mensual": filas[0]["pago_total"],
        "pago_minimo": round(p.linea * p.pago_minimo_pct / 100, 2),
        "monto_neto_inicial": round(inicial, 2),
        "iva_iniciales": iva_iniciales,
        "monto_total_pagar": round(totales["pago_total"] + p.linea + p.comisiones_iniciales + p.anualidad
                                   + iva_iniciales, 2),
        "totales": totales,
        "filas": filas,
        "advertencias": advertencias,
    }
