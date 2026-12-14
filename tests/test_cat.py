"""Pruebas del motor del CAT y del módulo de transparencia."""
import os
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.transparencia.cat import (  # noqa: E402
    LEYENDA_GARANTIA,
    ErrorCAT,
    ParametrosCredito,
    calcular_cat,
    cat_publicidad,
    leer_cats,
    percentil,
    capas_cat,
    periodo_referencia,
    redondear_cat,
)

ANTES = date(2027, 11, 15)
DESPUES = date(2027, 11, 16)


def test_cat_sin_costos_igual_a_tasa_efectiva():
    # 30 % anual mensual sin comisiones: CAT = (1 + 0.30/12)^12 - 1 = 34.49 %
    r = calcular_cat(ParametrosCredito(monto=10_000, plazo_pagos=12, tasa_anual=30, fecha_calculo=DESPUES))
    assert r["cat_exacto"] == pytest.approx(34.4889, abs=0.01)
    assert r["cat"] == 34.5


def test_tasa_cero_sin_costos_da_cat_cero():
    r = calcular_cat(ParametrosCredito(monto=1_200, plazo_pagos=12, tasa_anual=0))
    assert r["cat"] == 0.0


def test_comision_y_seguro_elevan_el_cat():
    base = calcular_cat(ParametrosCredito(monto=10_000, plazo_pagos=12, tasa_anual=30))["cat_exacto"]
    con_comision = calcular_cat(ParametrosCredito(monto=10_000, plazo_pagos=12, tasa_anual=30,
                                                   comision_apertura_pct=3))["cat_exacto"]
    con_seguro = calcular_cat(ParametrosCredito(monto=10_000, plazo_pagos=12, tasa_anual=30,
                                                 seguro_prima_periodica=50))["cat_exacto"]
    assert con_comision > base and con_seguro > base


def test_comision_financiada_tambien_entra_al_cat():
    p = dict(monto=10_000, plazo_pagos=12, tasa_anual=30, comision_apertura_pct=3)
    pagada = calcular_cat(ParametrosCredito(**p))["cat_exacto"]
    financiada = calcular_cat(ParametrosCredito(**p, comision_apertura_financiada=True))["cat_exacto"]
    base = calcular_cat(ParametrosCredito(monto=10_000, plazo_pagos=12, tasa_anual=30))["cat_exacto"]
    assert financiada > base
    assert financiada == pytest.approx(pagada, abs=0.3)


def test_seguro_opcional_e_iva_no_entran_al_cat():
    base = calcular_cat(ParametrosCredito(monto=10_000, plazo_pagos=12, tasa_anual=30, iva=0))
    otro = calcular_cat(ParametrosCredito(monto=10_000, plazo_pagos=12, tasa_anual=30, iva=16,
                                          seguro_opcional_periodico=80))
    assert otro["cat_exacto"] == pytest.approx(base["cat_exacto"])
    assert otro["monto_total_pagar"] > base["monto_total_pagar"]


def test_garantia_en_efectivo_segun_regimen():
    p = dict(monto=10_000, plazo_pagos=12, tasa_anual=30, garantia_pct=10, tiie_fondeo=7, rendimiento_garantia=2)
    previo = calcular_cat(ParametrosCredito(**p, fecha_calculo=ANTES))
    nuevo = calcular_cat(ParametrosCredito(**p, fecha_calculo=DESPUES))
    assert previo["regimen"]["clave"] == "c21_2009"
    assert nuevo["regimen"]["clave"] == "c14_2026"
    assert nuevo["cat"] > previo["cat"]
    assert LEYENDA_GARANTIA in nuevo["leyenda_cat"]
    assert LEYENDA_GARANTIA not in previo["leyenda_cat"]
    assert any("16-nov-2027" in a for a in previo["advertencias"])
    # 4.2 d Bis: 1,000 × (7 % − 2 %) ÷ 12 periodos = 4.17
    assert nuevo["filas"][0]["costo_garantia"] == pytest.approx(4.17)


def test_garantia_con_rendimiento_mayor_a_tiie_da_costo_neto_negativo():
    # 4.2 d Bis: «costo neto» = TIIE de Fondeo − rendimiento; puede ser negativo.
    r = calcular_cat(ParametrosCredito(monto=10_000, plazo_pagos=12, tasa_anual=30, garantia_pct=10,
                                       tiie_fondeo=6, rendimiento_garantia=8, fecha_calculo=DESPUES))
    assert r["filas"][0]["costo_garantia"] < 0
    assert r["cat_con_garantia"] < r["cat_sin_garantia"]
    assert LEYENDA_GARANTIA in r["leyenda_cat"]


def test_garantia_que_se_extingue_antes():
    p = dict(monto=10_000, plazo_pagos=12, tasa_anual=30, garantia_pct=10, fecha_calculo=DESPUES)
    todo = calcular_cat(ParametrosCredito(**p))
    seis = calcular_cat(ParametrosCredito(**p, garantia_periodos=6))
    assert [f["costo_garantia"] > 0 for f in seis["filas"]] == [True] * 6 + [False] * 6
    assert seis["cat_exacto"] < todo["cat_exacto"]


def test_tasa_variable_usa_referencia_mas_sobretasa():
    fija = calcular_cat(ParametrosCredito(monto=10_000, plazo_pagos=12, tasa_anual=20))
    var = calcular_cat(ParametrosCredito(monto=10_000, plazo_pagos=12, tipo_tasa="variable",
                                         tasa_referencia=8, sobretasa=12, tasa_anual=99))
    assert var["cat_exacto"] == pytest.approx(fija["cat_exacto"])
    assert var["advertencias"]


@pytest.mark.parametrize("periodicidad", ["semanal", "decenal", "catorcenal", "quincenal", "28_dias", "mensual",
                                          "bimestral", "trimestral", "semestral", "anual"])
@pytest.mark.parametrize("amortizacion", ["pagos_fijos", "capital_constante"])
def test_tabla_amortiza_todo_el_capital(periodicidad, amortizacion):
    r = calcular_cat(ParametrosCredito(monto=25_000, plazo_pagos=10, tasa_anual=40, periodicidad=periodicidad,
                                       amortizacion=amortizacion, comision_apertura_pct=2,
                                       comision_apertura_financiada=True))
    assert r["filas"][-1]["saldo_final"] == 0
    assert r["totales"]["capital"] == pytest.approx(r["principal"], abs=0.01)
    assert r["cat"] > 40


def test_redondeo_un_decimal_y_leyenda_sin_iva():
    assert redondear_cat(0.34449) == 34.4
    assert redondear_cat(0.34450) == 34.5
    r = calcular_cat(ParametrosCredito(monto=50_000, plazo_pagos=12, tasa_anual=24))
    assert r["leyenda_cat"].startswith("CAT 26.8% Sin IVA")


@pytest.mark.parametrize("kwargs", [
    dict(monto=0, plazo_pagos=12),
    dict(monto=1000, plazo_pagos=0),
    dict(monto=1000, plazo_pagos=12, periodicidad="diaria"),
    dict(monto=1000, plazo_pagos=12, otras_comisiones_iniciales=1000),
    dict(monto=1000, plazo_pagos=12, comision_administracion=-1),
    dict(monto=1000, periodicidad="pago_unico", plazo_dias=0),
])
def test_validaciones(kwargs):
    with pytest.raises(ErrorCAT):
        calcular_cat(ParametrosCredito(**kwargs))


def test_sin_moratoria():
    with pytest.raises(TypeError):
        ParametrosCredito(monto=1000, tasa_moratoria=10)


# --------------------------------------------------------------------------- #
# Casos de referencia del Excel «Ejemplos simuladores» y del taller (PPT)
# --------------------------------------------------------------------------- #

def test_ppt_lamina_13_caso_base():
    assert calcular_cat(ParametrosCredito(monto=50_000, plazo_pagos=12, tasa_anual=24))["cat"] == 26.8


def test_ppt_lamina_17_capas():
    p = ParametrosCredito(monto=50_000, plazo_pagos=12, tasa_anual=24, comision_apertura_pct=2,
                          seguro_prima_periodica=45, garantia_pct=10, tiie_fondeo=7, fecha_calculo=DESPUES)
    assert [c["cat"] for c in capas_cat(p)] == [26.8, 31.8, 34.3, 35.9]
    r = calcular_cat(p)
    assert r["filas"][0]["costo_garantia"] == pytest.approx(29.17)
    p.garantia_pct = 20
    assert calcular_cat(p)["cat"] == 37.5


@pytest.mark.parametrize("dias, esperado", [(30, 42.6), (15, 103.3)])
def test_ppt_lamina_20_pago_unico(dias, esperado):
    # 10,000 que se liquidan con 10,300: tasa por periodo 3 %
    tasa = 3 * 360 / dias
    r = calcular_cat(ParametrosCredito(monto=10_000, periodicidad="pago_unico", plazo_dias=dias, tasa_anual=tasa))
    assert r["filas"][0]["pago_cat"] == pytest.approx(10_300)
    assert r["cat"] == esperado


def test_excel_un_solo_pago():
    a = calcular_cat(ParametrosCredito(monto=150_000, periodicidad="pago_unico", plazo_dias=180, tasa_anual=13.5,
                                       comision_apertura_pct=2.5))
    assert a["cat"] == 19.9
    b = calcular_cat(ParametrosCredito(monto=50_000, periodicidad="pago_unico", plazo_dias=90, tasa_anual=24,
                                       comision_apertura_monto=1_000, seguro_prima_unica=500, garantia_monto=10_000,
                                       tiie_fondeo=8.5, fecha_calculo=DESPUES))
    assert b["filas"][0]["costo_garantia"] == pytest.approx(212.5)
    assert b["cat"] == 44.9


def test_excel_garantia_liquida_suma_el_costo():
    # La hoja «garantia liq» resta los intereses de la garantía (29.0 %); 4.2 d Bis los suma como costo.
    r = calcular_cat(ParametrosCredito(monto=150_000, plazo_pagos=24, tasa_anual=24, comision_apertura_pct=2,
                                       seguro_prima_periodica=45, garantia_pct=10, tiie_fondeo=6.2,
                                       fecha_calculo=DESPUES))
    assert r["cat_sin_garantia"] == 30.3
    assert r["cat"] == 31.6


# --------------------------------------------------------------------------- #
# CAT de publicidad (5.2)
# --------------------------------------------------------------------------- #

MAS_100 = [(0.278, 60000), (0.294, 50000), (0.312, 40000), (0.339, 30000), (0.351, 25000), (0.365, 20000),
           (0.398, 15000), (0.413, 12000), (0.447, 10000), (0.456, 8000), (0.469, 7000), (0.482, 5000)]


def test_percentil_66():
    datos = list(range(1, 151))
    assert percentil(datos, 66) == pytest.approx(99.34)  # PERCENTIL.INC
    assert percentil(datos, 66, "rango_cercano") == 99


def test_excel_mas_100_percentil_y_ponderado():
    texto = "\n".join(f"{c},{m},10" for c, m in MAS_100)
    r = cat_publicidad(leer_cats(texto), DESPUES)
    assert r["n"] == 120
    assert r["percentil_66"] == pytest.approx(41.3)
    assert r["promedio_ponderado"] == pytest.approx(33.63, abs=0.01)
    assert not any("proyectada" in o for o in r["observaciones"])


def test_excel_menos_100_proyeccion():
    r = cat_publicidad(leer_cats("0.34,,26\n0.35,,18"), DESPUES, origen="proyeccion")
    assert r["n"] == 44 and r["cat_publicidad"] == 35.0


def test_ppt_lamina_23_percentil():
    valores = [38.2, 39.1, 39.9, 40.2, 40.7, 41.0, 41.5, 42.8, 43.3, 44.1, 45.6, 46.9]
    assert round(percentil(valores, 66), 1) == 42.9


def test_exclusiones_y_periodo_de_referencia():
    texto = "\n".join(f"{c},{m},10" for c, m in MAS_100) + "\n20,50000,30,empleado\n15,10000,5,reestructura"
    r = cat_publicidad(leer_cats(texto), DESPUES)
    assert r["n"] == 120 and sum(r["excluidos"].values()) == 35
    assert periodo_referencia(date(2027, 11, 20)) == (date(2027, 5, 1), date(2027, 10, 31))


def test_cat_publicidad_regimenes_y_observaciones():
    regs = [(float(c), 10_000.0) for c in range(30, 130)]  # 100 contratos (formato de tuplas)
    nuevo = cat_publicidad(regs, DESPUES, vigencia_desde=DESPUES, vigencia_hasta=date(2028, 5, 16),
                           hay_garantia=True)
    assert nuevo["leyenda_vigente"].startswith("CAT de publicidad")
    assert "Sin IVA" in nuevo["leyenda_vigente"]
    assert LEYENDA_GARANTIA in nuevo["leyenda_vigente"]
    assert "igencia" in nuevo["leyenda_vigente"]
    previo = cat_publicidad(regs, ANTES)
    assert previo["leyenda_vigente"].startswith("CAT PROMEDIO")
    pocos = cat_publicidad(regs[:20], DESPUES)
    assert any("proyectada" in o for o in pocos["observaciones"])


def test_leer_cats_con_encabezado_y_formatos():
    regs = leer_cats("cat,monto\n45.2%,$30000\n52.8;15000\n\n60\n")
    assert [r["cat"] for r in regs] == [45.2, 52.8, 60.0]
    assert [r["monto"] for r in regs] == [30000.0, 15000.0, None]
    assert [r["cat"] for r in leer_cats("0.278\n0.30")] == pytest.approx([27.8, 30.0])


# --------------------------------------------------------------------------- #
# Web
# --------------------------------------------------------------------------- #

@pytest.fixture(scope="module")
def cliente():
    with TestClient(app) as c:
        yield c


@pytest.mark.parametrize("ruta", ["/transparencia/cat", "/transparencia/cat-publicidad", "/transparencia/cat-revolvente",
                                  "/transparencia/disposiciones",
                                  "/transparencia/disposiciones?entidad=socap&fecha=2027-12-01",
                                  "/transparencia/disposiciones?entidad=sofom_er&fecha=2027-12-01"])
def test_rutas_transparencia(cliente, ruta):
    assert cliente.get(ruta).status_code == 200


def test_simulador_web_y_csv(cliente):
    q = ("calcular=1&monto=50000&plazo_pagos=24&periodicidad=mensual&tasa_anual=36&garantia_pct=10"
         "&tiie_fondeo=6.25&fecha_calculo=2027-12-01")
    r = cliente.get(f"/transparencia/cat?{q}")
    assert r.status_code == 200 and "Sin IVA" in r.text and LEYENDA_GARANTIA in r.text
    assert "tasa_moratoria" not in r.text
    csv = cliente.get(f"/transparencia/cat?{q}&formato=csv")
    assert csv.headers["content-type"].startswith("text/csv")
    assert "saldo_final" in csv.text
    assert "mayor a cero" in cliente.get("/transparencia/cat?calcular=1&monto=0").text
    unico = cliente.get("/transparencia/cat?calcular=1&monto=10000&periodicidad=pago_unico&plazo_dias=30"
                        "&tasa_anual=36&comision_apertura_pct=0&seguro_prima_periodica=0&garantia_pct=0")
    assert "42.6%" in unico.text


def test_publicidad_web(cliente):
    cats = "\n".join(f"{c},{m},10" for c, m in MAS_100) + "\n0.2,1000,3,empleado"
    r = cliente.post("/transparencia/cat-publicidad", data={"cats": cats, "fecha_calculo": "2027-12-01",
                                                          "origen": "otorgados", "metodo": "interpolacion"})
    assert r.status_code == 200 and "41.3%" in r.text and "Excluidos" in r.text


# --------------------------------------------------------------------------- #
# Créditos revolventes (5.4)
# --------------------------------------------------------------------------- #
from app.transparencia.cat import (  # noqa: E402
    PLAZO_REVOLVENTE_MESES,
    TIIE_FONDEO_DEFECTO,
    ParametrosRevolvente,
    calcular_cat_revolvente,
)


def test_tiie_fondeo_por_omision():
    assert TIIE_FONDEO_DEFECTO == 6.25
    assert ParametrosRevolvente(linea=1000).tiie_fondeo == 6.25


@pytest.mark.parametrize("metodo", ["intereses_mas_capital", "tarjeta_13_2011", "solo_intereses"])
def test_revolvente_sin_costos_igual_a_tasa_efectiva_mensual(metodo):
    r = calcular_cat_revolvente(ParametrosRevolvente(linea=30_000, tasa_anual=45, metodo_pago_minimo=metodo))
    assert r["cat_exacto"] == pytest.approx(((1 + 0.45 / 12) ** 12 - 1) * 100, abs=0.01)
    assert r["cat"] == 55.5
    assert len(r["filas"]) == PLAZO_REVOLVENTE_MESES == 36
    assert r["filas"][-1]["saldo_final"] == 0  # 5.4.2: el saldo se liquida en el mes 36
    assert r["totales"]["capital"] == pytest.approx(30_000)


def test_revolvente_pago_minimo_y_saldo_mes_36():
    r = calcular_cat_revolvente(ParametrosRevolvente(linea=30_000, tasa_anual=45, pago_minimo_pct_saldo=5))
    assert r["filas"][0]["capital"] == 1_500 and r["filas"][0]["interes"] == 1_125
    assert r["saldo_mes_36"] == pytest.approx(4_982.5, abs=1)
    solo = calcular_cat_revolvente(ParametrosRevolvente(linea=30_000, tasa_anual=45, metodo_pago_minimo="solo_intereses"))
    assert solo["saldo_mes_36"] == 30_000


def test_revolvente_comision_anual_en_meses_1_13_25():
    r = calcular_cat_revolvente(ParametrosRevolvente(linea=30_000, tasa_anual=45, comision_administracion=800))
    assert [f["numero"] for f in r["filas"] if f["comision"]] == [1, 13, 25]
    assert r["monto_neto_inicial"] == 30_000
    mensual = calcular_cat_revolvente(ParametrosRevolvente(linea=30_000, tasa_anual=45, comision_administracion=50,
                                                           periodicidad_administracion="mensual"))
    assert all(f["comision"] == 50 for f in mensual["filas"])


def test_revolvente_garantia_con_tiie_625():
    p = dict(linea=30_000, tasa_anual=45, comision_administracion=800, seguro_mensual=30, garantia_pct=20)
    previo = calcular_cat_revolvente(ParametrosRevolvente(**p, fecha_calculo=ANTES))
    nuevo = calcular_cat_revolvente(ParametrosRevolvente(**p, fecha_calculo=DESPUES))
    # 6,000 × 6.25 % ÷ 12 = 31.25 mensuales, constante 36 meses (5.4.1 v)
    assert nuevo["filas"][0]["costo_garantia"] == pytest.approx(31.25)
    assert nuevo["filas"][-1]["costo_garantia"] == pytest.approx(31.25)
    assert (previo["cat"], nuevo["cat"]) == (67.8, 71.3)
    assert LEYENDA_GARANTIA in nuevo["leyenda_cat"]
    assert any("16-nov-2027" in a for a in previo["advertencias"])


def test_revolvente_promocion_cero():
    r = calcular_cat_revolvente(ParametrosRevolvente(linea=10_000, tasa_anual=0, comision_administracion=500))
    assert r["promocion_cero"].startswith("CAT 0.0% Sin IVA")
    assert "comisión por administración no se considera" in r["promocion_cero"]


def test_revolvente_iva_y_seguro_opcional_fuera_del_cat():
    a = calcular_cat_revolvente(ParametrosRevolvente(linea=10_000, tasa_anual=50, iva=0))
    b = calcular_cat_revolvente(ParametrosRevolvente(linea=10_000, tasa_anual=50, iva=16, seguro_opcional_mensual=40))
    assert a["cat"] == b["cat"]


def test_revolvente_validaciones():
    with pytest.raises(ErrorCAT):
        calcular_cat_revolvente(ParametrosRevolvente(linea=0))
    with pytest.raises(ErrorCAT):
        calcular_cat_revolvente(ParametrosRevolvente(linea=1000, comisiones_iniciales=1000))
    with pytest.raises(ErrorCAT):
        calcular_cat_revolvente(ParametrosRevolvente(linea=1000, metodo_pago_minimo="otro"))


def test_revolvente_web_y_csv(cliente):
    assert 'value="6.25"' in cliente.get("/transparencia/cat-revolvente").text
    q = "calcular=1&linea=30000&tasa_anual=45&comision_administracion=800&garantia_pct=20&fecha_calculo=2027-12-01"
    r = cliente.get(f"/transparencia/cat-revolvente?{q}")
    assert r.status_code == 200 and "Sin IVA" in r.text and LEYENDA_GARANTIA in r.text
    assert "tasa_moratoria" not in r.text
    csv = cliente.get(f"/transparencia/cat-revolvente?{q}&formato=csv")
    assert csv.headers["content-type"].startswith("text/csv") and "pago_minimo" in csv.text
    assert "mayor a cero" in cliente.get("/transparencia/cat-revolvente?calcular=1&linea=0").text
