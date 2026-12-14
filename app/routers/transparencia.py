"""Transparencia: simulador del CAT, CAT de publicidad y disposiciones de publicación."""
from __future__ import annotations

import csv
import io
from datetime import date

from fastapi import APIRouter, File, Form, Request, UploadFile
from fastapi.responses import Response

from ..plantillas import templates
from ..transparencia.cat import (
    FECHA_REFORMA,
    PERIODICIDADES,
    ErrorCAT,
    PLAZO_REVOLVENTE_MESES,
    TIIE_FONDEO_DEFECTO,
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

VALORES_INICIALES = {
    "entidad": "socap",
    "producto": "Crédito personal",
    "monto": "50000",
    "plazo_pagos": "24",
    "periodicidad": "mensual",
    "tipo_tasa": "fija",
    "tasa_anual": "36",
    "tasa_referencia": "",
    "sobretasa": "",
    "tasa_moratoria": "54",
    "base_dias": "360",
    "amortizacion": "pagos_fijos",
    "iva": "16",
    "iva_intereses": "1",
    "comision_apertura_pct": "2",
    "comision_apertura_monto": "0",
    "comision_apertura_financiada": "",
    "otras_comisiones_iniciales": "0",
    "comision_administracion": "0",
    "seguro_prima_unica": "0",
    "seguro_prima_unica_financiada": "",
    "seguro_prima_periodica": "45",
    "seguro_opcional_periodico": "0",
    "garantia_pct": "10",
    "garantia_monto": "0",
    "tiie_fondeo": str(TIIE_FONDEO_DEFECTO),
    "rendimiento_garantia": "2",
    "base_dias_tiie": "360",
    "fecha_inicio": "",
    "fecha_calculo": "",
}


def _num(valor: str | None, defecto: float = 0.0) -> float:
    if valor is None or str(valor).strip() == "":
        return defecto
    return float(str(valor).replace(",", "").replace("$", "").replace("%", "").strip())


def _fecha(valor: str | None, defecto: date) -> date:
    if not valor:
        return defecto
    return date.fromisoformat(valor)


def _parametros(datos: dict) -> ParametrosCredito:
    hoy = date.today()
    try:
        return ParametrosCredito(
            monto=_num(datos.get("monto")),
            plazo_pagos=int(_num(datos.get("plazo_pagos"), 1)),
            periodicidad=datos.get("periodicidad", "mensual"),
            tasa_anual=_num(datos.get("tasa_anual")),
            tipo_tasa=datos.get("tipo_tasa", "fija"),
            tasa_referencia=_num(datos.get("tasa_referencia")),
            sobretasa=_num(datos.get("sobretasa")),
            tasa_moratoria=_num(datos.get("tasa_moratoria")),
            base_dias=int(_num(datos.get("base_dias"), 360)),
            amortizacion=datos.get("amortizacion", "pagos_fijos"),
            iva=_num(datos.get("iva"), 16),
            iva_intereses=bool(datos.get("iva_intereses")),
            comision_apertura_pct=_num(datos.get("comision_apertura_pct")),
            comision_apertura_monto=_num(datos.get("comision_apertura_monto")),
            comision_apertura_financiada=bool(datos.get("comision_apertura_financiada")),
            otras_comisiones_iniciales=_num(datos.get("otras_comisiones_iniciales")),
            comision_administracion=_num(datos.get("comision_administracion")),
            seguro_prima_unica=_num(datos.get("seguro_prima_unica")),
            seguro_prima_unica_financiada=bool(datos.get("seguro_prima_unica_financiada")),
            seguro_prima_periodica=_num(datos.get("seguro_prima_periodica")),
            seguro_opcional_periodico=_num(datos.get("seguro_opcional_periodico")),
            garantia_pct=_num(datos.get("garantia_pct")),
            garantia_monto=_num(datos.get("garantia_monto")),
            tiie_fondeo=_num(datos.get("tiie_fondeo")),
            rendimiento_garantia=_num(datos.get("rendimiento_garantia")),
            base_dias_tiie=int(_num(datos.get("base_dias_tiie"), 360)),
            fecha_inicio=_fecha(datos.get("fecha_inicio"), hoy),
            fecha_calculo=_fecha(datos.get("fecha_calculo"), hoy),
        )
    except (TypeError, ValueError) as exc:
        raise ErrorCAT(f"Revise los datos capturados: {exc}") from exc


@router.get("/cat")
def simulador_cat(request: Request):
    consulta = dict(request.query_params)
    datos = {**VALORES_INICIALES, **consulta} if consulta else dict(VALORES_INICIALES)
    if consulta:  # casillas desmarcadas no viajan en el formulario
        for casilla in ("iva_intereses", "comision_apertura_financiada", "seguro_prima_unica_financiada"):
            datos[casilla] = consulta.get(casilla, "")
    hoy = date.today().isoformat()
    datos["fecha_inicio"] = datos.get("fecha_inicio") or hoy
    datos["fecha_calculo"] = datos.get("fecha_calculo") or hoy
    if datos.get("entidad") not in ENTIDADES:
        datos["entidad"] = "socap"

    resultado, error = None, None
    if consulta.get("calcular"):
        try:
            p = _parametros(datos)
            resultado = calcular_cat(p)
        except ErrorCAT as exc:
            error = str(exc)
        if resultado and consulta.get("formato") == "csv":
            return _csv_tabla(resultado, datos)

    return templates.TemplateResponse(
        request,
        "transparencia_cat.html",
        {
            "datos": datos,
            "resultado": resultado,
            "error": error,
            "periodicidades": PERIODICIDADES,
            "entidades": ENTIDADES,
            "entidad": ENTIDADES[datos["entidad"]],
            "fecha_reforma": FECHA_REFORMA,
            "consulta": request.url.query,
        },
    )


def _csv_tabla(resultado: dict, datos: dict) -> Response:
    salida = io.StringIO()
    w = csv.writer(salida)
    w.writerow(["Producto", datos.get("producto", "")])
    w.writerow(["Régimen", resultado["regimen"]["nombre"]])
    w.writerow(["CAT (%) sin IVA", f"{resultado['cat']:.1f}"])
    w.writerow(["Leyenda", resultado["leyenda_cat"]])
    w.writerow([])
    columnas = ["numero", "fecha", "saldo_inicial", "capital", "interes", "iva_interes", "comision",
                "iva_comision", "seguro", "seguro_opcional", "costo_garantia", "pago_cat", "pago_total", "saldo_final"]
    w.writerow(columnas)
    for f in resultado["filas"]:
        w.writerow([f[c].isoformat() if c == "fecha" else f[c] for c in columnas])
    return Response(
        content="﻿" + salida.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="simulacion_cat.csv"'},
    )


VALORES_REVOLVENTE = {
    "entidad": "sofom_enr",
    "producto": "Línea de crédito revolvente",
    "linea": "30000",
    "tipo_tasa": "fija",
    "tasa_anual": "45",
    "tasa_referencia": "",
    "sobretasa": "",
    "tasa_moratoria": "67.5",
    "base_dias": "360",
    "plazo_meses": str(PLAZO_REVOLVENTE_MESES),
    "iva": "16",
    "iva_intereses": "1",
    "comisiones_iniciales": "0",
    "anualidad": "800",
    "comision_mensual": "0",
    "seguro_mensual": "30",
    "seguro_opcional_mensual": "0",
    "pago_minimo_pct": "5",
    "garantia_pct": "0",
    "garantia_monto": "0",
    "tiie_fondeo": str(TIIE_FONDEO_DEFECTO),
    "rendimiento_garantia": "0",
    "base_dias_tiie": "360",
    "fecha_inicio": "",
    "fecha_calculo": "",
}


def _parametros_revolvente(d: dict) -> ParametrosRevolvente:
    hoy = date.today()
    try:
        return ParametrosRevolvente(
            linea=_num(d.get("linea")),
            tasa_anual=_num(d.get("tasa_anual")),
            tipo_tasa=d.get("tipo_tasa", "fija"),
            tasa_referencia=_num(d.get("tasa_referencia")),
            sobretasa=_num(d.get("sobretasa")),
            tasa_moratoria=_num(d.get("tasa_moratoria")),
            base_dias=int(_num(d.get("base_dias"), 360)),
            plazo_meses=int(_num(d.get("plazo_meses"), PLAZO_REVOLVENTE_MESES)),
            iva=_num(d.get("iva"), 16),
            iva_intereses=bool(d.get("iva_intereses")),
            comisiones_iniciales=_num(d.get("comisiones_iniciales")),
            anualidad=_num(d.get("anualidad")),
            comision_mensual=_num(d.get("comision_mensual")),
            seguro_mensual=_num(d.get("seguro_mensual")),
            seguro_opcional_mensual=_num(d.get("seguro_opcional_mensual")),
            pago_minimo_pct=_num(d.get("pago_minimo_pct")),
            garantia_pct=_num(d.get("garantia_pct")),
            garantia_monto=_num(d.get("garantia_monto")),
            tiie_fondeo=_num(d.get("tiie_fondeo"), TIIE_FONDEO_DEFECTO),
            rendimiento_garantia=_num(d.get("rendimiento_garantia")),
            base_dias_tiie=int(_num(d.get("base_dias_tiie"), 360)),
            fecha_inicio=_fecha(d.get("fecha_inicio"), hoy),
            fecha_calculo=_fecha(d.get("fecha_calculo"), hoy),
        )
    except (TypeError, ValueError) as exc:
        raise ErrorCAT(f"Revise los datos capturados: {exc}") from exc


@router.get("/cat-revolvente")
def simulador_revolvente(request: Request):
    consulta = dict(request.query_params)
    datos = {**VALORES_REVOLVENTE, **consulta}
    if consulta:
        datos["iva_intereses"] = consulta.get("iva_intereses", "")
    hoy = date.today().isoformat()
    datos["fecha_inicio"] = datos.get("fecha_inicio") or hoy
    datos["fecha_calculo"] = datos.get("fecha_calculo") or hoy
    if datos.get("entidad") not in ENTIDADES:
        datos["entidad"] = "sofom_enr"
    resultado, error = None, None
    if consulta.get("calcular"):
        try:
            resultado = calcular_cat_revolvente(_parametros_revolvente(datos))
        except ErrorCAT as exc:
            error = str(exc)
        if resultado and consulta.get("formato") == "csv":
            salida = io.StringIO()
            w = csv.writer(salida)
            w.writerow(["Producto", datos.get("producto", "")])
            w.writerow(["Régimen", resultado["regimen"]["nombre"]])
            w.writerow(["CAT (%) sin IVA", f"{resultado['cat']:.1f}"])
            w.writerow(["Leyenda", resultado["leyenda_cat"]])
            w.writerow([])
            cols = ["numero", "fecha", "saldo", "capital", "interes", "iva_interes", "comision", "anualidad",
                    "iva_comision", "seguro", "seguro_opcional", "costo_garantia", "pago_cat", "pago_total"]
            w.writerow(cols)
            for f in resultado["filas"]:
                w.writerow([f[c].isoformat() if c == "fecha" else f[c] for c in cols])
            return Response(content="\ufeff" + salida.getvalue(), media_type="text/csv; charset=utf-8",
                            headers={"Content-Disposition": 'attachment; filename="simulacion_cat_revolvente.csv"'})
    return templates.TemplateResponse(
        request,
        "transparencia_revolvente.html",
        {"datos": datos, "resultado": resultado, "error": error, "entidades": ENTIDADES,
         "entidad": ENTIDADES[datos["entidad"]], "fecha_reforma": FECHA_REFORMA,
         "plazo_regulatorio": PLAZO_REVOLVENTE_MESES, "consulta": request.url.query},
    )


@router.get("/cat-publicidad")
def publicidad(request: Request):
    return templates.TemplateResponse(
        request,
        "transparencia_publicidad.html",
        {"resultado": None, "error": None, "form": {"fecha_calculo": date.today().isoformat(),
                                                    "origen": "otorgados", "metodo": "rango_cercano"}},
    )


@router.post("/cat-publicidad")
async def calcular_publicidad(
    request: Request,
    cats: str = Form(""),
    archivo: UploadFile | None = File(None),
    fecha_calculo: str = Form(""),
    origen: str = Form("otorgados"),
    metodo: str = Form("rango_cercano"),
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
        registros = leer_cats(texto)
        resultado = cat_publicidad(
            registros,
            _fecha(fecha_calculo, date.today()),
            origen=origen,
            metodo=metodo,
            hay_garantia=bool(garantia),
            vigencia_desde=_fecha(vigencia_desde, None) if vigencia_desde else None,
            vigencia_hasta=_fecha(vigencia_hasta, None) if vigencia_hasta else None,
        )
    except (ErrorCAT, ValueError) as exc:
        error = str(exc)
    return templates.TemplateResponse(
        request, "transparencia_publicidad.html", {"resultado": resultado, "error": error, "form": form}
    )


@router.get("/disposiciones")
def disposiciones(request: Request, entidad: str = "socap", fecha: str = ""):
    if entidad not in ENTIDADES:
        entidad = "socap"
    try:
        fecha_ref = _fecha(fecha, date.today())
    except ValueError:
        fecha_ref = date.today()
    return templates.TemplateResponse(
        request,
        "transparencia_disposiciones.html",
        {
            "entidad_clave": entidad,
            "entidad": ENTIDADES[entidad],
            "entidades": ENTIDADES,
            "fecha": fecha_ref,
            "regimen": regimen(fecha_ref),
            "requisitos": requisitos(entidad, fecha_ref),
        },
    )
