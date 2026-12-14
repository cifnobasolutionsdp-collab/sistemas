"""Transparencia: simuladores del CAT, CAT de publicidad y disposiciones de publicación."""
from __future__ import annotations

import csv
import io
from datetime import date

from fastapi import APIRouter, File, Form, Request, UploadFile
from fastapi.responses import Response

from ..plantillas import templates
from ..transparencia.cat import (
    FECHA_REFORMA,
    METODOS_PAGO_MINIMO,
    PERIODICIDADES,
    PLAZO_REVOLVENTE_MESES,
    TIIE_FONDEO_DEFECTO,
    TIPOS_EXCLUIDOS,
    ErrorCAT,
    ParametrosCredito,
    ParametrosRevolvente,
    calcular_cat,
    calcular_cat_revolvente,
    cat_publicidad,
    leer_cats,
    regimen,
)
from ..transparencia.disposiciones import ENTIDADES, requisitos

router = APIRouter(prefix="/transparencia", tags=["transparencia"])

TIIE = str(TIIE_FONDEO_DEFECTO)

# Ejemplo base del taller (diapositivas 13 y 17), con la TIIE de Fondeo vigente por omisión.
VALORES_INICIALES = {
    "entidad": "sofom_enr", "producto": "Crédito personal", "monto": "50000", "plazo_pagos": "12",
    "periodicidad": "mensual", "plazo_dias": "30", "tipo_tasa": "fija", "tasa_anual": "24",
    "tasa_referencia": "", "sobretasa": "", "base_dias": "360", "amortizacion": "pagos_fijos",
    "iva": "16", "iva_intereses": "1", "comision_apertura_pct": "2", "comision_apertura_monto": "0",
    "comision_apertura_financiada": "", "otras_comisiones_iniciales": "0", "otros_costos_financiados": "",
    "comision_administracion": "0", "seguro_prima_unica": "0", "seguro_prima_unica_financiada": "",
    "seguro_prima_periodica": "45", "seguro_opcional_periodico": "0", "garantia_pct": "10",
    "garantia_monto": "0", "tiie_fondeo": TIIE, "rendimiento_garantia": "0", "garantia_periodos": "0",
    "fecha_inicio": "", "fecha_calculo": "",
}
CASILLAS = ("iva_intereses", "comision_apertura_financiada", "seguro_prima_unica_financiada",
            "otros_costos_financiados")

VALORES_REVOLVENTE = {
    "entidad": "sofom_enr", "producto": "Línea de crédito revolvente", "linea": "30000", "tipo_tasa": "fija",
    "tasa_anual": "45", "tasa_referencia": "", "sobretasa": "", "base_dias": "360",
    "plazo_meses": str(PLAZO_REVOLVENTE_MESES), "iva": "16", "iva_intereses": "1",
    "metodo_pago_minimo": "intereses_mas_capital", "pago_minimo_pct_saldo": "5", "pago_minimo_pct_linea": "1.25",
    "comisiones_iniciales": "0", "comision_administracion": "800", "periodicidad_administracion": "anual",
    "seguro_mensual": "30", "seguro_opcional_mensual": "0", "garantia_pct": "0", "garantia_monto": "0",
    "tiie_fondeo": TIIE, "rendimiento_garantia": "0", "garantia_meses": "0", "fecha_inicio": "", "fecha_calculo": "",
}


def _num(valor, defecto: float = 0.0) -> float:
    if valor is None or str(valor).strip() == "":
        return defecto
    return float(str(valor).replace(",", "").replace("$", "").replace("%", "").strip())


def _fecha(valor, defecto):
    return date.fromisoformat(valor) if valor else defecto


def _datos(request: Request, iniciales: dict, casillas: tuple) -> tuple[dict, dict]:
    consulta = dict(request.query_params)
    datos = {**iniciales, **consulta}
    if consulta:  # casillas desmarcadas no viajan en el formulario
        for c in casillas:
            datos[c] = consulta.get(c, "")
    hoy = date.today().isoformat()
    datos["fecha_inicio"] = datos.get("fecha_inicio") or hoy
    datos["fecha_calculo"] = datos.get("fecha_calculo") or hoy
    if datos.get("entidad") not in ENTIDADES:
        datos["entidad"] = iniciales["entidad"]
    return datos, consulta


def _parametros(d: dict) -> ParametrosCredito:
    hoy = date.today()
    try:
        return ParametrosCredito(
            monto=_num(d.get("monto")), plazo_pagos=int(_num(d.get("plazo_pagos"), 1)),
            periodicidad=d.get("periodicidad", "mensual"), plazo_dias=int(_num(d.get("plazo_dias"), 30)),
            tasa_anual=_num(d.get("tasa_anual")), tipo_tasa=d.get("tipo_tasa", "fija"),
            tasa_referencia=_num(d.get("tasa_referencia")), sobretasa=_num(d.get("sobretasa")),
            base_dias=int(_num(d.get("base_dias"), 360)), amortizacion=d.get("amortizacion", "pagos_fijos"),
            iva=_num(d.get("iva"), 16), iva_intereses=bool(d.get("iva_intereses")),
            comision_apertura_pct=_num(d.get("comision_apertura_pct")),
            comision_apertura_monto=_num(d.get("comision_apertura_monto")),
            comision_apertura_financiada=bool(d.get("comision_apertura_financiada")),
            otras_comisiones_iniciales=_num(d.get("otras_comisiones_iniciales")),
            otros_costos_financiados=bool(d.get("otros_costos_financiados")),
            comision_administracion=_num(d.get("comision_administracion")),
            seguro_prima_unica=_num(d.get("seguro_prima_unica")),
            seguro_prima_unica_financiada=bool(d.get("seguro_prima_unica_financiada")),
            seguro_prima_periodica=_num(d.get("seguro_prima_periodica")),
            seguro_opcional_periodico=_num(d.get("seguro_opcional_periodico")),
            garantia_pct=_num(d.get("garantia_pct")), garantia_monto=_num(d.get("garantia_monto")),
            tiie_fondeo=_num(d.get("tiie_fondeo"), TIIE_FONDEO_DEFECTO),
            rendimiento_garantia=_num(d.get("rendimiento_garantia")),
            garantia_periodos=int(_num(d.get("garantia_periodos"))),
            fecha_inicio=_fecha(d.get("fecha_inicio"), hoy), fecha_calculo=_fecha(d.get("fecha_calculo"), hoy),
        )
    except (TypeError, ValueError) as exc:
        raise ErrorCAT(f"Revise los datos capturados: {exc}") from exc


def _parametros_revolvente(d: dict) -> ParametrosRevolvente:
    hoy = date.today()
    try:
        return ParametrosRevolvente(
            linea=_num(d.get("linea")), tasa_anual=_num(d.get("tasa_anual")), tipo_tasa=d.get("tipo_tasa", "fija"),
            tasa_referencia=_num(d.get("tasa_referencia")), sobretasa=_num(d.get("sobretasa")),
            base_dias=int(_num(d.get("base_dias"), 360)),
            plazo_meses=int(_num(d.get("plazo_meses"), PLAZO_REVOLVENTE_MESES)),
            iva=_num(d.get("iva"), 16), iva_intereses=bool(d.get("iva_intereses")),
            metodo_pago_minimo=d.get("metodo_pago_minimo", "intereses_mas_capital"),
            pago_minimo_pct_saldo=_num(d.get("pago_minimo_pct_saldo")),
            pago_minimo_pct_linea=_num(d.get("pago_minimo_pct_linea")),
            comisiones_iniciales=_num(d.get("comisiones_iniciales")),
            comision_administracion=_num(d.get("comision_administracion")),
            periodicidad_administracion=d.get("periodicidad_administracion", "anual"),
            seguro_mensual=_num(d.get("seguro_mensual")),
            seguro_opcional_mensual=_num(d.get("seguro_opcional_mensual")),
            garantia_pct=_num(d.get("garantia_pct")), garantia_monto=_num(d.get("garantia_monto")),
            tiie_fondeo=_num(d.get("tiie_fondeo"), TIIE_FONDEO_DEFECTO),
            rendimiento_garantia=_num(d.get("rendimiento_garantia")),
            garantia_meses=int(_num(d.get("garantia_meses"))),
            fecha_inicio=_fecha(d.get("fecha_inicio"), hoy), fecha_calculo=_fecha(d.get("fecha_calculo"), hoy),
        )
    except (TypeError, ValueError) as exc:
        raise ErrorCAT(f"Revise los datos capturados: {exc}") from exc


def _csv(nombre: str, datos: dict, resultado: dict, columnas: list[str]) -> Response:
    salida = io.StringIO()
    w = csv.writer(salida)
    w.writerow(["Producto", datos.get("producto", "")])
    w.writerow(["Régimen", resultado["regimen"]["nombre"]])
    w.writerow(["CAT (%) Sin IVA", f"{resultado['cat']:.1f}"])
    w.writerow(["Leyenda", resultado["leyenda_cat"]])
    w.writerow(["TIIE de Fondeo (%)", datos.get("tiie_fondeo", "")])
    w.writerow(["Fecha de cálculo", datos.get("fecha_calculo", "")])
    w.writerow([])
    w.writerow(columnas)
    for f in resultado["filas"]:
        w.writerow([f[c].isoformat() if c == "fecha" else f[c] for c in columnas])
    return Response(content="﻿" + salida.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{nombre}"'})


@router.get("/cat")
def simulador_cat(request: Request):
    datos, consulta = _datos(request, VALORES_INICIALES, CASILLAS)
    resultado, error = None, None
    if consulta.get("calcular"):
        try:
            resultado = calcular_cat(_parametros(datos))
        except ErrorCAT as exc:
            error = str(exc)
        if resultado and consulta.get("formato") == "csv":
            return _csv("simulacion_cat.csv", datos, resultado,
                        ["numero", "fecha", "saldo_inicial", "capital", "interes", "iva_interes", "comision",
                         "iva_comision", "seguro", "seguro_opcional", "costo_garantia", "pago_cat", "pago_total",
                         "saldo_final"])
    return templates.TemplateResponse(request, "transparencia_cat.html", {
        "datos": datos, "resultado": resultado, "error": error, "periodicidades": PERIODICIDADES,
        "entidades": ENTIDADES, "entidad": ENTIDADES[datos["entidad"]], "fecha_reforma": FECHA_REFORMA,
        "consulta": request.url.query,
    })


@router.get("/cat-revolvente")
def simulador_revolvente(request: Request):
    datos, consulta = _datos(request, VALORES_REVOLVENTE, ("iva_intereses",))
    resultado, error = None, None
    if consulta.get("calcular"):
        try:
            resultado = calcular_cat_revolvente(_parametros_revolvente(datos))
        except ErrorCAT as exc:
            error = str(exc)
        if resultado and consulta.get("formato") == "csv":
            return _csv("simulacion_cat_revolvente.csv", datos, resultado,
                        ["numero", "fecha", "saldo_inicial", "capital", "interes", "iva_interes", "pago_minimo",
                         "comision", "iva_comision", "seguro", "seguro_opcional", "costo_garantia", "pago_cat",
                         "pago_total", "saldo_final"])
    return templates.TemplateResponse(request, "transparencia_revolvente.html", {
        "datos": datos, "resultado": resultado, "error": error, "entidades": ENTIDADES,
        "entidad": ENTIDADES[datos["entidad"]], "fecha_reforma": FECHA_REFORMA,
        "plazo_regulatorio": PLAZO_REVOLVENTE_MESES, "metodos_pago_minimo": METODOS_PAGO_MINIMO,
        "consulta": request.url.query,
    })


@router.get("/cat-publicidad")
def publicidad(request: Request):
    return templates.TemplateResponse(request, "transparencia_publicidad.html", {
        "resultado": None, "error": None, "tipos_excluidos": TIPOS_EXCLUIDOS,
        "form": {"fecha_calculo": date.today().isoformat(), "origen": "otorgados", "metodo": "interpolacion"},
    })


@router.post("/cat-publicidad")
async def calcular_publicidad(
    request: Request,
    cats: str = Form(""),
    archivo: UploadFile | None = File(None),
    fecha_calculo: str = Form(""),
    origen: str = Form("otorgados"),
    metodo: str = Form("interpolacion"),
    garantia: str = Form(""),
    vigencia_desde: str = Form(""),
    vigencia_hasta: str = Form(""),
):
    form = {"cats": cats, "fecha_calculo": fecha_calculo, "origen": origen, "metodo": metodo,
            "garantia": garantia, "vigencia_desde": vigencia_desde, "vigencia_hasta": vigencia_hasta}
    resultado, error = None, None
    try:
        texto = cats
        if archivo is not None and archivo.filename:
            texto = (await archivo.read()).decode("utf-8-sig", errors="replace")
        resultado = cat_publicidad(
            leer_cats(texto), _fecha(fecha_calculo, date.today()), origen=origen, metodo=metodo,
            hay_garantia=bool(garantia),
            vigencia_desde=_fecha(vigencia_desde, None), vigencia_hasta=_fecha(vigencia_hasta, None),
        )
    except (ErrorCAT, ValueError) as exc:
        error = str(exc)
    return templates.TemplateResponse(request, "transparencia_publicidad.html", {
        "resultado": resultado, "error": error, "form": form, "tipos_excluidos": TIPOS_EXCLUIDOS,
    })


@router.get("/disposiciones")
def disposiciones(request: Request, entidad: str = "sofom_enr", fecha: str = ""):
    if entidad not in ENTIDADES:
        entidad = "sofom_enr"
    try:
        fecha_ref = _fecha(fecha, date.today())
    except ValueError:
        fecha_ref = date.today()
    return templates.TemplateResponse(request, "transparencia_disposiciones.html", {
        "entidad_clave": entidad, "entidad": ENTIDADES[entidad], "entidades": ENTIDADES, "fecha": fecha_ref,
        "regimen": regimen(fecha_ref), "requisitos": requisitos(entidad, fecha_ref),
    })
