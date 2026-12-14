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
    # costo por periodo: 1,000 × (7 % − 2 %) × 30/360 = 4.17
    assert nuevo["filas"][0]["costo_garantia"] == pytest.approx(4.17)


def test_garantia_con_rendimiento_mayor_a_tiie_no_cuesta():
    r = calcular_cat(ParametrosCredito(monto=10_000, plazo_pagos=12, tasa_anual=30, garantia_pct=10,
                                       tiie_fondeo=6, rendimiento_garantia=8, fecha_calculo=DESPUES))
    assert not r["hay_garantia"]
    assert r["cat_con_garantia"] == r["cat_sin_garantia"]


def test_tasa_variable_usa_referencia_mas_sobretasa():
    fija = calcular_cat(ParametrosCredito(monto=10_000, plazo_pagos=12, tasa_anual=20))
    var = calcular_cat(ParametrosCredito(monto=10_000, plazo_pagos=12, tipo_tasa="variable",
                                         tasa_referencia=8, sobretasa=12, tasa_anual=99))
    assert var["cat_exacto"] == pytest.approx(fija["cat_exacto"])
    assert var["advertencias"]


@pytest.mark.parametrize("periodicidad", ["semanal", "catorcenal", "quincenal", "mensual", "trimestral", "anual"])
@pytest.mark.parametrize("amortizacion", ["pagos_fijos", "capital_constante"])
def test_tabla_amortiza_todo_el_capital(periodicidad, amortizacion):
    r = calcular_cat(ParametrosCredito(monto=25_000, plazo_pagos=10, tasa_anual=40, periodicidad=periodicidad,
                                       amortizacion=amortizacion, comision_apertura_pct=2,
                                       comision_apertura_financiada=True))
    assert r["filas"][-1]["saldo_final"] == 0
    assert r["totales"]["capital"] == pytest.approx(r["principal"], abs=0.01)
    assert r["cat"] > 40


def test_redondeo_un_decimal():
    assert redondear_cat(0.34449) == 34.4
    assert redondear_cat(0.34450) == 34.5


@pytest.mark.parametrize("kwargs", [
    dict(monto=0, plazo_pagos=12),
    dict(monto=1000, plazo_pagos=0),
    dict(monto=1000, plazo_pagos=12, periodicidad="diaria"),
    dict(monto=1000, plazo_pagos=12, otras_comisiones_iniciales=1000),
    dict(monto=1000, plazo_pagos=12, comision_administracion=-1),
])
def test_validaciones(kwargs):
    with pytest.raises(ErrorCAT):
        calcular_cat(ParametrosCredito(**kwargs))


def test_percentil_66():
    datos = list(range(1, 151))
    assert percentil(datos, 66) == 99  # ceil(0.66 × 150) = 99
    assert percentil(datos, 66, "interpolacion") == pytest.approx(99.34)


def test_cat_publicidad_regimenes_y_observaciones():
    regs = [(float(c), 10_000.0) for c in range(30, 130)]  # 100 contratos
    nuevo = cat_publicidad(regs, DESPUES, vigencia_desde=DESPUES, vigencia_hasta=date(2028, 5, 16),
                           hay_garantia=True)
    assert nuevo["leyenda_vigente"].startswith("CAT de publicidad 95.0% sin IVA")
    assert LEYENDA_GARANTIA in nuevo["leyenda_vigente"]
    assert "Vigencia de la oferta" in nuevo["leyenda_vigente"]
    assert not nuevo["observaciones"]
    previo = cat_publicidad(regs, ANTES)
    assert previo["leyenda_vigente"].startswith("CAT PROMEDIO")
    pocos = cat_publicidad(regs[:20], DESPUES)
    assert any("proyección" in o for o in pocos["observaciones"])


def test_leer_cats_con_encabezado_y_montos():
    regs = leer_cats("cat,monto\n45.2%,$30000\n52.8;15000\n\n60\n")
    assert regs == [(45.2, 30000.0), (52.8, 15000.0), (60.0, None)]


@pytest.fixture(scope="module")
def cliente():
    with TestClient(app) as c:
        yield c


@pytest.mark.parametrize("ruta", ["/transparencia/cat", "/transparencia/cat-publicidad",
                                  "/transparencia/disposiciones", "/transparencia/disposiciones?entidad=sofom_enr&fecha=2027-12-01"])
def test_rutas_transparencia(cliente, ruta):
    assert cliente.get(ruta).status_code == 200


def test_simulador_web_y_csv(cliente):
    q = "calcular=1&monto=50000&plazo_pagos=24&periodicidad=mensual&tasa_anual=36&garantia_pct=10&tiie_fondeo=6.25&fecha_calculo=2027-12-01"
    r = cliente.get(f"/transparencia/cat?{q}")
    assert r.status_code == 200 and "CAT sin IVA" in r.text and LEYENDA_GARANTIA in r.text
    csv = cliente.get(f"/transparencia/cat?{q}&formato=csv")
    assert csv.headers["content-type"].startswith("text/csv")
    assert "saldo_final" in csv.text
    error = cliente.get("/transparencia/cat?calcular=1&monto=0")
    assert "mayor a cero" in error.text


def test_publicidad_web(cliente):
    cats = "\n".join(str(30 + i * 0.5) for i in range(120))
    r = cliente.post("/transparencia/cat-publicidad", data={"cats": cats, "fecha_calculo": "2027-12-01",
                                                          "origen": "otorgados", "metodo": "rango_cercano"})
    assert r.status_code == 200 and "CAT de publicidad" in r.text


# --------------------------------------------------------------------------- #
# Créditos revolventes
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


def test_revolvente_sin_costos_igual_a_tasa_efectiva_mensual():
    r = calcular_cat_revolvente(ParametrosRevolvente(linea=30_000, tasa_anual=45))
    assert r["cat_exacto"] == pytest.approx(((1 + 0.45 / 12) ** 12 - 1) * 100, abs=1e-6)
    assert len(r["filas"]) == PLAZO_REVOLVENTE_MESES == 36
    assert r["filas"][-1]["capital"] == 30_000
    assert all(f["saldo"] == 30_000 for f in r["filas"])


def test_revolvente_anualidad_al_inicio_de_cada_anio():
    r = calcular_cat_revolvente(ParametrosRevolvente(linea=30_000, tasa_anual=45, anualidad=800))
    meses_con_anualidad = [f["numero"] for f in r["filas"] if f["anualidad"]]
    assert meses_con_anualidad == [12, 24]  # la primera se cobra en t = 0
    assert r["monto_neto_inicial"] == 29_200
    base = calcular_cat_revolvente(ParametrosRevolvente(linea=30_000, tasa_anual=45))
    assert r["cat_exacto"] > base["cat_exacto"]


def test_revolvente_garantia_con_tiie_625():
    p = dict(linea=20_000, tasa_anual=40, garantia_pct=100, rendimiento_garantia=1)
    previo = calcular_cat_revolvente(ParametrosRevolvente(**p, fecha_calculo=ANTES))
    nuevo = calcular_cat_revolvente(ParametrosRevolvente(**p, fecha_calculo=DESPUES))
    # 20,000 × (6.25 % − 1 %) × 30/360 = 87.50 mensuales
    assert nuevo["filas"][0]["costo_garantia"] == pytest.approx(87.50)
    assert nuevo["cat"] > previo["cat"]
    assert LEYENDA_GARANTIA in nuevo["leyenda_cat"]
    assert any("16-nov-2027" in a for a in previo["advertencias"])


def test_revolvente_iva_y_seguro_opcional_fuera_del_cat():
    a = calcular_cat_revolvente(ParametrosRevolvente(linea=10_000, tasa_anual=50, iva=0))
    b = calcular_cat_revolvente(ParametrosRevolvente(linea=10_000, tasa_anual=50, iva=16, seguro_opcional_mensual=40))
    assert a["cat_exacto"] == pytest.approx(b["cat_exacto"])


def test_revolvente_validaciones():
    with pytest.raises(ErrorCAT):
        calcular_cat_revolvente(ParametrosRevolvente(linea=0))
    with pytest.raises(ErrorCAT):
        calcular_cat_revolvente(ParametrosRevolvente(linea=1000, anualidad=1000))


def test_revolvente_web_y_csv(cliente):
    assert cliente.get("/transparencia/cat-revolvente").status_code == 200
    q = "calcular=1&linea=30000&tasa_anual=45&anualidad=800&garantia_pct=50&fecha_calculo=2027-12-01"
    r = cliente.get(f"/transparencia/cat-revolvente?{q}")
    assert r.status_code == 200 and "CAT sin IVA" in r.text and LEYENDA_GARANTIA in r.text
    assert 'value="6.25"' in cliente.get("/transparencia/cat-revolvente").text
    csv = cliente.get(f"/transparencia/cat-revolvente?{q}&formato=csv")
    assert csv.headers["content-type"].startswith("text/csv") and "anualidad" in csv.text
    assert "mayor a cero" in cliente.get("/transparencia/cat-revolvente?calcular=1&linea=0").text
