# Sistema de Administración de Riesgos de Crédito — SOCAPS / SOFOMES

Sistema web orientado a **Sociedades Cooperativas de Ahorro y Préstamo
(SOCAPS)** y **SOFOMES**, para apoyar el cumplimiento de las normas y
requerimientos en materia de **Administración de Riesgos de Crédito** de la
Ley de Instituciones de Crédito, la **LRASCAP** y las disposiciones de la
**CNBV**.

> Los parámetros de riesgo sembrados (probabilidades de incumplimiento,
> severidades y porcentajes de reserva) son valores de referencia
> **parametrizables desde los catálogos**; deben ajustarse a la disposición
> vigente aplicable a cada entidad.

## Módulos

### 1. Mantenimiento y Consultas de Catálogos
Alta, consulta, edición y baja de:

- Producto de Crédito · Sucursales · Plazas · Regiones · Monedas
- Tipo de Cartera · Localidad · Actividades (con sector económico)
- Definición de Garantías (con % de cobertura)
- Calificaciones de Crédito (rangos de días de mora, **Probabilidad de
  Incumplimiento** y severidad)
- Reservas Preventivas (% de reserva por calificación)
- Límites (individuales y generales)

### 2. Consultas
Todas incluyen **Saldo Vigente y Saldo Vencido**:

- Préstamos otorgados por plazo
- Préstamos otorgados por monto
- Evolución histórica de la cartera (por periodo, con IMOR)
- Distribución de la cartera por: producto, sucursal, plaza, sector
  económico y región
- Seguimiento de límites individuales y generales (posición actual, uso del
  límite y estatus Cumple / Cercano / Excedido)

### 3. Procesos
- **Carga de información**: importación del lay out CSV
  (`docs/layout_carga.md`) con validación renglón a renglón, rechazos
  reportados e historial de cargas. La recarga es idempotente.
- **Cálculo de Provisionamiento de cartera**: califica cada crédito por días
  de mora y aplica el % de reserva preventiva; reporta desglose por
  calificación, reserva total, reserva/cartera e ICOR.
- **Cálculo de VaR**: simulación Monte Carlo por incumplimiento con
  **pérdida esperada, pérdida no esperada, VaR** al nivel de confianza
  elegido, **escenarios de estrés** (multiplicadores de PI) e **índice de
  concentración Herfindahl-Hirschman** (por acreditado y por dimensión).
- **Análisis de VaR**: histórico de cálculos con su detalle completo.

### 4. Reportes
- **Reporte Ejecutivo**: indicadores generales, provisionamiento, VaR,
  calificación de la cartera y principales concentraciones (imprimible/PDF).
- **Reporte de distribución de la cartera**: todas las dimensiones en un
  solo reporte imprimible.
- **Reportes personalizados**: dimensión, periodo, orden y número de
  renglones a elección, con **exportación a CSV**.

### 5. Transparencia (CAT)
Basado en el texto de la **Circular 14/2026** de Banxico (DOF 13-nov-2026, en
vigor el **16-nov-2027**), que modifica la Circular 21/2009 y aplica a SOFOM
E.R., SOFOM E.N.R. y SOCAP. El régimen se elige por la fecha de cálculo. Se
supone pago oportuno: **no se consideran intereses moratorios** ni cargos por
atraso o pago anticipado (num. 5.1 a).

- **Simulador del CAT** (`/transparencia/cat`): periodicidades del num. 5.1 f
  (semanal, decenal, catorcenal, quincenal, 28 días, mensual… y un solo pago con
  exponente días/360); intereses (tasa fija o referencia + sobretasa);
  comisiones y costos exigidos, aun financiados (num. 4.2 a); seguros
  obligatorios (5.1 g); **costo de la garantía en efectivo** = garantía × (TIIE
  de Fondeo − rendimiento) ÷ periodos por año, que puede ser negativo y puede
  extinguirse antes del plazo (4.2 d Bis). Muestra el CAT **capa por capa**,
  la leyenda «CAT X.X% Sin IVA» con la leyenda de garantía, el monto total a
  pagar (num. 6), la tabla de pagos y la exportación a CSV.
- **CAT de créditos revolventes** (`/transparencia/cat-revolvente`): línea total
  dispuesta, tasa y metodología de **Pago Mínimo** constantes, 36 meses de 30
  días con el saldo insoluto liquidado en el mes 36 (5.4.2); comisión por
  administración anual en los meses 1, 13 y 25 o mensual (5.4.1 iv); garantía
  constante (5.4.1 v); aviso de CAT 0.0% en promociones (5.4.3.1) y datos de
  publicidad de tarjetas. TIIE de Fondeo por omisión: **6.25 %**.
- **CAT de publicidad** (`/transparencia/cat-publicidad`): percentil 66 con
  interpolación lineal (igual a `PERCENTIL.INC` de Excel) sobre contratos
  agrupados (`cat,monto,cantidad,tipo`), exclusiones del 5.2.3, periodo de
  referencia de seis meses, regla de 100 contratos y leyendas con vigencia.
- **Disposiciones Banxico / CONDUSEF** (`/transparencia/disposiciones`): lista
  de verificación por tipo de entidad (SOCAP, SOFOM E.R., SOFOM E.N.R.).
- **Versión independiente**: `docs/simulador_cat.html` reúne las cuatro
  pantallas en un solo archivo que se abre en el navegador, sin instalar nada.
  Su motor en JavaScript replica `app/transparencia/cat.py`; tras modificar
  `app/transparencia/disposiciones.py`, regenere su lista con
  `python scripts/generar_simulador_html.py`.

Las pruebas (`tests/test_cat.py`) reproducen los casos del taller y de la
plantilla de Excel: 26.8 %, capas 26.8 → 31.8 → 34.3 → 35.9 %, pago único
42.6 % y 103.3 %, 19.9 % y 44.9 %, percentiles 41.3 %, 35.0 % y 42.9 %.

> Los requisitos de la CONDUSEF y los porcentajes de la regla de Pago Mínimo
> de tarjetas son referencias que deben contrastarse con la normativa vigente.

## Tecnología

- Python 3.10+ · FastAPI · SQLAlchemy 2 · Jinja2
- Base de datos: SQLite por omisión; configurable vía `DATABASE_URL`
  (PostgreSQL, SQL Server, etc.) para producción.
- Interfaz 100 % web en español; los usuarios sólo necesitan un navegador.

## Instalación y arranque (ambiente de pruebas)

```bash
pip install -r requirements.txt

# Crear esquema y sembrar catálogos + cartera de demostración (6 periodos)
python scripts/seed.py

# Levantar el sistema
uvicorn app.main:app --reload
```

Abrir <http://localhost:8000>. Para sembrar sólo catálogos (sin cartera de
demostración): `python scripts/seed.py --sin-cartera`.

Archivo de ejemplo del lay out: `data/layout_ejemplo.csv` (se regenera con
`python scripts/generar_layout_ejemplo.py`); cárguelo desde
**Procesos → Carga de información** para probar el flujo completo.

## Pruebas

```bash
pytest
```

Cubren: clasificación por mora, provisionamiento, pérdida esperada y
escenarios de estrés del VaR (con reproducibilidad por semilla), índice de
concentración, validación de la carga CSV y pruebas de humo de todas las
rutas de la aplicación.

## Producción

1. Definir `DATABASE_URL` hacia la base de producción y ejecutar
   `python scripts/seed.py --sin-cartera` para los catálogos iniciales.
2. Desplegar con un servidor ASGI, por ejemplo:
   `uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4`
   detrás de un proxy inverso (nginx/IIS) con TLS.
3. Integrar la autenticación corporativa de la entidad (el sistema no
   incluye control de acceso; debe protegerse a nivel de red o proxy antes
   de exponerse a usuarios finales).

## Etapas de implementación

El plan de etapas (definición del lay out, ambientes de prueba y producción,
capacitación y validaciones) está documentado en
`docs/etapas_implementacion.md`.
