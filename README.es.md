# Clinical Planning Database

[English](README.md) · **Español**

La base de datos completa de una red de centros de investigación clínica (operación, planes, precios,
salarios y personal) y el SQL que la convierte en un presupuesto y un plan de contratación. Todas las
filas son inventadas.

[![CI](https://github.com/josuebernalr49-source/clinical-planning-database/actions/workflows/ci.yml/badge.svg)](https://github.com/josuebernalr49-source/clinical-planning-database/actions/workflows/ci.yml)
[![Explorador](https://github.com/josuebernalr49-source/clinical-planning-database/actions/workflows/pages.yml/badge.svg)](https://josuebernalr49-source.github.io/clinical-planning-database/?lang=es)
![Python 3.11 | 3.12 | 3.13 | 3.14](https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13%20%7C%203.14-blue)
![DuckDB](https://img.shields.io/badge/SQL-DuckDB-FFF000?logo=duckdb&logoColor=black)
[![Licencia: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

| Empieza aquí | |
|---|---|
| 🔎 **[Abre la base en tu navegador](https://josuebernalr49-source.github.io/clinical-planning-database/?lang=es)** | Lee las respuestas, cambia el SQL y ejecútalo. No hay que instalar nada. |
| 📝 **[Lee el memo del presupuesto 2027](docs/budget-2027.es.md)** | Qué significan las cifras y qué se le pide aprobar a la gerencia. |
| ⬇️ **[Descarga los datos y el presupuesto en Excel](https://github.com/josuebernalr49-source/clinical-planning-database/releases/latest)** | Archivo DuckDB, archivos Parquet y un libro con selector de escenario. |

[![El explorador web: una pregunta, su gráfica y su SQL](docs/img/explorer.es.png)](https://josuebernalr49-source.github.io/clinical-planning-database/?lang=es)

> **Contexto.** Construí esto desde cero después de trabajar en el equipo de planeación de negocio de
> una red de centros de investigación clínica (2026). Las preguntas son las que un equipo de
> planeación responde cada mes. La red, sus estudios, personas, precios y salarios son ficticios y
> salen del generador de este repositorio. No se usó código ni datos de ninguna empresa.

## El problema de negocio

Un equipo de planeación recibe las mismas preguntas todos los meses. ¿Vamos según el presupuesto? Si
no, ¿por qué? ¿Cuánta gente hay en cada estudio? ¿A quién contratamos? ¿Qué va a traer el próximo
año? Las respuestas viven en cuatro lugares que no se hablan entre sí:

- **El registro de actividades**: qué se agendó, qué ocurrió y qué se digitó, visita por visita.
- **Los planes**: un presupuesto al año y una reproyección por trimestre, cada uno con tres escenarios.
- **Los contratos**: cuántos sujetos necesita cada estudio, para cuándo y a qué precio.
- **La nómina**: quién está disponible en cada centro y cuánto cuesta.

«¿Cuánto va a traer 2027 y a quién necesitamos?» cruza los cuatro. Este proyecto los pone en una sola
base donde cada cifra tiene una única definición, y responde con SQL que cualquiera puede leer.

## Qué hay adentro

<!-- size -->
**1.099.756 filas** en 22 tablas y 9 vistas: 29.070 personas contactadas, 20.067 sujetos en un estudio, 1.018.079 citas y 26.206 filas de planes. 26 preguntas de negocio y 18 controles de datos, todo en SQL.
<!-- /size -->

| Pieza | Qué te da |
|---|---|
| [Base de datos](docs/data-dictionary.md) | Tablas con llaves que se cumplen, y vistas donde cada regla de negocio se escribe una sola vez |
| [Libro de preguntas](docs/questions.md) | Un archivo SQL por pregunta de negocio, con la técnica que muestra y su respuesta |
| [Controles de datos](docs/data-quality.md) | Consultas que devuelven las filas que rompen una regla |
| [Cuaderno](notebooks/01_from_the_log_to_the_decision.ipynb) | Todo el camino en doce pasos, desde las visitas de una persona hasta las decisiones (en inglés) |
| [Explorador web](https://josuebernalr49-source.github.io/clinical-planning-database/?lang=es) | La misma base funcionando dentro del navegador, en español e inglés |
| [Presupuesto en Excel](https://github.com/josuebernalr49-source/clinical-planning-database/releases/latest) | Fórmulas vivas sobre los datos: cambia el escenario y todo lo sigue |
| [Memo de decisión](docs/budget-2027.es.md) | Dos páginas para la gerencia, escritas a partir de las respuestas |
| `planning-db` | Un comando que construye todo lo anterior |

La documentación técnica está en inglés.

## Qué dicen los datos

<!-- findings -->
| Cifra | Qué significa | Consulta |
|---|---|:---:|
| **-17,7 %** | Hasta noviembre de 2026, el ingreso va $1,9M por debajo del presupuesto. El 90 % de la brecha es trabajo que no ocurrió, no precios; solo LUMEN-118 explica el 49 % de las actividades faltantes. | [14](docs/questions.md#14-why-did-2026-revenue-miss-the-budget-volume-mix-or-price) |
| **19,4 % → 5,5 %** | El presupuesto 2026 supuso que cada estudio se pondría al día y falló por 19,4 %. Rehecho con el ritmo real y solo con los datos de ese día, falla por 5,5 %. Por eso el presupuesto 2027 cambió de método. | [23](docs/questions.md#23-would-the-new-planning-method-have-worked-last-year) |
| **$8,0M** | El presupuesto 2027 es de $8,0M de ingreso, con un rango de $6,4M a $8,6M. Es 24 % menos que 2025, y el 28 % depende de estudios que no han empezado. | [13](docs/questions.md#13-what-does-the-2027-budget-look-like-in-each-scenario) |
| **46 %** | El 46 % de la distancia entre el 2027 pesimista y el optimista viene de un solo estudio, FJORD-220, que aún no empieza. Su fecha de inicio merece seguimiento semanal. | [25](docs/questions.md#25-what-makes-the-difference-between-the-pessimistic-and-the-optimistic-2027) |
| **-33 %** | Con los estudios de hoy, 2028 trae 33 % menos ingreso que 2026, y 2029, 72 % menos. Conservar el tamaño de 2026 exige $3,1M de trabajo nuevo para 2028 y $6,6M para 2029. | [26](docs/questions.md#26-how-long-does-the-work-we-already-have-last) |
| **5 de 5** | Al ritmo de los últimos seis meses, 5 de 5 contratos abiertos no cumplen su fecha de enrolamiento. El peor es LUMEN-118 / ALB, con 10 meses de retraso. | [8](docs/questions.md#8-which-studies-will-miss-their-enrollment-deadline-and-by-how-much) |
| **53,6 % → 50,4 %** | La misma canasta de trabajo dejó 53,6 % de margen en 2024 y dejará 50,4 % en 2027: los precios suben 3 % al año, los insumos 5 % y los salarios 6 %. | [15](docs/questions.md#15-does-the-same-work-still-leave-the-same-margin) |
| **6,0 → 3,0 FTE** | A los centros que crecen les faltan 6,0 personas de tiempo completo en 2027 mientras ALB tiene 20,7 libres. La digitación y las llamadas se pueden hacer desde ALB: solo hay que contratar 3,0 ($66k en el año). | [18](docs/questions.md#18-who-do-we-have-to-hire-in-2027-where-and-from-which-month) |
| **$1,1M** | Si nadie actúa, $1,1M de la nómina 2027 (43 %) paga horas sin trabajo detrás, y $644k son de ALB. No reemplazar a quien se vaya de ahí es la primera decisión. | [19](docs/questions.md#19-how-much-do-the-hours-nobody-uses-cost-us) |
| **$141k** | 569 visitas ejecutadas no tienen precio: cerca de $141k que nadie facturó. Otras 1.107 no tienen tiempo estándar: 3.482 horas que ningún plan de personal ve. | [16](docs/questions.md#16-what-work-did-we-do-that-nobody-priced-or-timed) |
| **5,9 %** | GLACIER-150 se canceló en octubre y siguió en el plan optimista. De quedarse ahí, inflaría 2027 en $505k (5,9 %). | [24](docs/questions.md#24-what-happens-if-nobody-removes-a-cancelled-study-from-the-plan) |
| **14,9 %** | En BRS se pierde el 14,9 % de las visitas de seguimiento agendadas un lunes; el promedio de la red es 7,2 %. Llamar el viernes es lo primero que hay que probar. | [3](docs/questions.md#3-on-which-days-and-at-which-sites-do-people-miss-their-visits) |
| **7 días** | CMB tarda 7 días en digitar una visita; ALB, 2. Hay 292 formularios con más de 30 días. | [5](docs/questions.md#5-how-long-does-data-entry-take-and-how-many-forms-are-pending) |
<!-- /findings -->

![Ingreso por año: ejecutado, planeado en estudios en marcha y planeado en estudios sin empezar](docs/img/order_book.es.png)

![Gente que falta y gente libre por centro y mes de 2027](docs/img/capacity_2027.es.png)

## ¿Se puede confiar en las respuestas?

Los datos reales nunca te dicen si un análisis estaba bien. Los inventados sí. El generador sigue
tasas y vacíos que **no están guardados en la base**, y el SQL tiene que encontrarlos:

<!-- truth -->
| Escondido en la simulación | Valor real | Encontrado por el SQL | Consulta |
|---|---|---|:---:|
| Visitas perdidas en BRS, comparadas con ALB | 2,1× | 2,0× | [3](docs/questions.md#3-on-which-days-and-at-which-sites-do-people-miss-their-visits) |
| Visitas perdidas los lunes, comparadas con martes a jueves | 1,7× | 1,8× | [3](docs/questions.md#3-on-which-days-and-at-which-sites-do-people-miss-their-visits) |
| Adultos de 18 a 64 años que dejan ATLAS-301 cada mes | 1,7 % | 1,7 % | [9](docs/questions.md#9-how-long-do-subjects-stay-younger-against-older-adults-in-atlas-301) |
| Adultos de 65 años o más que dejan ATLAS-301 cada mes | 0,6 % | 0,6 % | [9](docs/questions.md#9-how-long-do-subjects-stay-younger-against-older-adults-in-atlas-301) |
| Personas que no pasan la selección de LUMEN-118 | 24 % | 24 % | [10](docs/questions.md#10-how-many-people-do-we-call-to-enroll-one-subject) |
| Enrolamiento real de LUMEN-118, como parte de su contrato | 74 % | 73 % | [22](docs/questions.md#22-which-studies-keep-promising-to-catch-up) |
| Centro que más tarda en digitar sus formularios | CMB | CMB | [5](docs/questions.md#5-how-long-does-data-entry-take-and-how-many-forms-are-pending) |
| Aumento anual de los precios | 3,0 % | 3,0 % | [15](docs/questions.md#15-does-the-same-work-still-leave-the-same-margin) |
| Aumento anual de insumos y auxilios | 5,0 % | 5,0 % | [15](docs/questions.md#15-does-the-same-work-still-leave-the-same-margin) |
| Aumento anual de los salarios | 6,0 % | 6,0 % | [15](docs/questions.md#15-does-the-same-work-still-leave-the-same-margin) |
| Actividades que nadie valorizó | CORAL-205: Unscheduled Visit, LUMEN-118 Substudy: Substudy Visit B | CORAL-205: Unscheduled Visit, LUMEN-118 Substudy: Substudy Visit B | [16](docs/questions.md#16-what-work-did-we-do-that-nobody-priced-or-timed) |
| Actividades que nadie midió | HARBOR-330: Extension Month 6 | HARBOR-330: Extension Month 6 | [16](docs/questions.md#16-what-work-did-we-do-that-nobody-priced-or-timed) |
<!-- /truth -->

Las mismas cifras también se comprueban por otros lados:

- **Dos implementaciones.** El ingreso y la salida de cada sujeto y la necesidad de personal de cada
  mes coinciden, fila por fila, con el código en Python de otros dos proyectos:
  [enrollment-scenario-forecast](https://github.com/josuebernalr49-source/enrollment-scenario-forecast)
  y [workforce-capacity-planner](https://github.com/josuebernalr49-source/workforce-capacity-planner)
  ([script](scripts/cross_check.py)).
- **Dos motores.** El explorador puede volver a ejecutar todas las preguntas en tu navegador y comparar
  el resultado con el guardado: abre *Controles* y presiona *Ejecutar todo en mi navegador*.
- **La base rechaza las filas malas.** Las llaves, las referencias y los valores permitidos son
  restricciones, no buenas intenciones.
- **La documentación no puede mentir.** Las cifras de esta página se escriben desde la base, y la
  integración continua falla cuando una deja de ser cierta.

## Cómo encaja todo

```mermaid
flowchart LR
    TRUTH["Verdad escondida<br/>tasas y vacíos"] -.-> GEN
    REF["Datos de referencia<br/>centros · estudios · protocolos"] --> GEN[Generador]
    GEN --> DB[("Tablas<br/>llaves y controles")]
    DB --> MART["Vistas<br/>reglas de negocio"]
    MART --> Q["Preguntas<br/>SQL"]
    MART --> C["Controles de datos<br/>SQL"]
    Q --> WEB[Explorador web]
    Q --> MEMO[Memo de decisión]
    MART --> XL[Presupuesto en Excel]
    DB --> OUT[Parquet · CSV]
    Q -. "comparar" .-> TRUTH
```

El generador sigue a cada persona por su protocolo, día por día: llamadas, visitas, citas perdidas,
segundas fechas, retiros, formularios digitados tarde. Después arma cada plan solo con lo que se sabía
el día en que se publicó. [Cómo se hacen los datos](docs/how-the-data-is-made.md) lo explica y dice qué
deja por fuera.

## Inicio rápido

```bash
git clone https://github.com/josuebernalr49-source/clinical-planning-database.git
cd clinical-planning-database
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -e .

planning-db build                 # output/planning.duckdb, en menos de un minuto
planning-db findings --lang es    # qué dicen los datos, en palabras
planning-db questions --lang es   # la lista de preguntas de negocio
planning-db ask 13 --lang es      # responde una (--sql muestra la consulta, --csv la guarda)
planning-db check --lang es       # ejecuta los controles de datos
planning-db case --lang es --out output/case   # presupuesto en Excel, memo y figuras
planning-db site --out output/site             # el explorador web

planning-db demo --lang es        # todo, con una red más pequeña
```

Para usar los datos sin instalar nada, descárgalos de la
[última versión](https://github.com/josuebernalr49-source/clinical-planning-database/releases/latest)
y ábrelos con DBeaver, Power BI, la línea de comandos de DuckDB o Python:

```python
import duckdb

con = duckdb.connect("planning.duckdb", read_only=True)
con.sql("""
    SELECT study_code, sum(revenue_usd) AS revenue, sum(margin_usd) AS margin
    FROM mart.pnl_month
    WHERE series = 'Conservative' AND year(month) = 2027
    GROUP BY study_code
    ORDER BY revenue DESC
""")
```

[data/sample](data/sample) tiene las primeras filas de cada tabla en CSV, para verlas en GitHub.

## Las preguntas

<!-- questions -->
**Operación**

- [1. ¿Cuánto trabajo ejecutó cada centro por año?](docs/questions.md#1-how-much-work-did-each-site-execute-every-year)
- [2. ¿Qué parte del presupuesto 2026 ejecutó cada estudio?](docs/questions.md#2-how-much-of-the-2026-budget-did-each-study-execute)
- [3. ¿Qué días y en qué centros falta la gente a sus visitas?](docs/questions.md#3-on-which-days-and-at-which-sites-do-people-miss-their-visits)
- [4. ¿Cuántas visitas ocurrieron dentro de la ventana que permite el protocolo?](docs/questions.md#4-how-many-visits-happened-inside-the-window-the-protocol-allows)
- [5. ¿Cuánto tarda la digitación y cuántos formularios están pendientes?](docs/questions.md#5-how-long-does-data-entry-take-and-how-many-forms-are-pending)

**Sujetos**

- [6. ¿Cuántos sujetos hubo activos cada mes y por qué cambió la cifra?](docs/questions.md#6-how-many-subjects-were-active-each-month-and-why-did-the-number-change)
- [7. ¿Cuántos sujetos distintos estuvieron activos en cada año?](docs/questions.md#7-how-many-different-subjects-were-active-in-each-year)
- [8. ¿Qué estudios no van a cumplir su fecha de enrolamiento y por cuánto?](docs/questions.md#8-which-studies-will-miss-their-enrollment-deadline-and-by-how-much)
- [9. ¿Cuánto permanecen los sujetos? Adultos jóvenes y mayores en ATLAS-301](docs/questions.md#9-how-long-do-subjects-stay-younger-against-older-adults-in-atlas-301)
- [10. ¿A cuántas personas llamamos para enrolar a un sujeto?](docs/questions.md#10-how-many-people-do-we-call-to-enroll-one-subject)

**Dinero**

- [11. ¿Qué estudios dejan dinero? 2026 hasta el último mes completo](docs/questions.md#11-which-studies-make-money-2026-up-to-the-last-complete-month)
- [12. ¿Cuánto dependemos de los patrocinadores más grandes?](docs/questions.md#12-how-much-do-we-depend-on-our-biggest-sponsors)
- [13. ¿Cómo queda el presupuesto 2027 en cada escenario?](docs/questions.md#13-what-does-the-2027-budget-look-like-in-each-scenario)
- [14. ¿Por qué el ingreso 2026 no llegó al presupuesto? Volumen, mezcla o precio](docs/questions.md#14-why-did-2026-revenue-miss-the-budget-volume-mix-or-price)
- [15. ¿El mismo trabajo sigue dejando el mismo margen?](docs/questions.md#15-does-the-same-work-still-leave-the-same-margin)
- [16. ¿Qué trabajo hicimos que nadie valorizó o nadie midió?](docs/questions.md#16-what-work-did-we-do-that-nobody-priced-or-timed)

**Personal**

- [17. ¿Dónde faltará gente y dónde sobrará en 2027?](docs/questions.md#17-where-will-people-be-missing-and-where-will-they-be-idle-in-2027)
- [18. ¿A quién hay que contratar en 2027, dónde y desde qué mes?](docs/questions.md#18-who-do-we-have-to-hire-in-2027-where-and-from-which-month)
- [19. ¿Cuánto nos cuestan las horas que nadie usa?](docs/questions.md#19-how-much-do-the-hours-nobody-uses-cost-us)
- [20. ¿Fue un mes flojo o solo un mes corto?](docs/questions.md#20-was-it-a-weak-month-or-just-a-short-one)

**Planeación**

- [21. ¿Qué tan buenos son nuestros planes?](docs/questions.md#21-how-good-are-our-plans)
- [22. ¿Qué estudios siguen prometiendo que se van a poner al día?](docs/questions.md#22-which-studies-keep-promising-to-catch-up)
- [23. ¿El nuevo método de planeación habría funcionado el año pasado?](docs/questions.md#23-would-the-new-planning-method-have-worked-last-year)
- [24. ¿Qué pasa si nadie saca del plan un estudio cancelado?](docs/questions.md#24-what-happens-if-nobody-removes-a-cancelled-study-from-the-plan)
- [25. ¿Qué explica la diferencia entre el 2027 pesimista y el optimista?](docs/questions.md#25-what-makes-the-difference-between-the-pessimistic-and-the-optimistic-2027)
- [26. ¿Hasta cuándo alcanza el trabajo que ya tenemos?](docs/questions.md#26-how-long-does-the-work-we-already-have-last)
<!-- /questions -->

## Reglas clave

| Término | Definición |
|---|---|
| Trabajo ejecutado | Citas en estado *CRF entered* (digitada) o *Closed* (hecha, con el formulario pendiente) |
| Corte | Último mes completo. El mes en curso nunca se compara con uno completo |
| Sujeto | Persona con trabajo ejecutado que demuestra que está en el estudio. Los eventos adversos y las consultas de datos no cuentan, los subestudios comparten los sujetos de su estudio, y en los estudios madre-lactante el sujeto es el lactante |
| Ingreso y salida | Los hitos del protocolo. Si faltan, hay reglas escritas para retirados, completados y estudios terminados |
| Balance | Apertura + ingresos − salidas = cierre, para cada centro, estudio y mes |
| Escenario | Pesimista, conservador (el presupuesto) y optimista: tres grupos de supuestos, no un rango de probabilidad |
| Plan vigente | Los estudios abiertos siguen el ritmo real de sus últimos seis meses, nunca el del contrato |
| FTE | Cantidad × minutos ÷ 60 ÷ (días hábiles × horas de la jornada) |
| Margen de contribución | Ingreso − costos variables − costo de las horas que exige el trabajo |
| Estudios cancelados | Nunca llegan a las vistas |

## Estructura del proyecto

```text
clinical-planning-database/
├── src/planning_db/
│   ├── reference/        # centros, estudios, protocolos, feriados (CSV) y truth.toml
│   ├── sql/
│   │   ├── schema/       # tablas, llaves, restricciones y comentarios
│   │   ├── marts/        # vistas con las reglas de negocio
│   │   ├── questions/    # un archivo por pregunta de negocio
│   │   ├── checks/       # un archivo por regla de datos
│   │   └── extracts/     # entradas de los reportes y de los proyectos hermanos
│   ├── subjects.py, appointments.py, planning.py, finance.py   # el generador
│   ├── database.py       # construcción: esquema → datos → restricciones → vistas
│   ├── library.py        # lee los archivos SQL y los ejecuta
│   ├── findings.py       # qué dicen los datos, en dos idiomas
│   ├── recovery.py       # la verdad escondida contra las respuestas
│   ├── workbook.py, figures.py, case.py   # presupuesto en Excel, gráficas y memo
│   ├── web/, explorer.py # el explorador web (DuckDB-Wasm y Plotly, sin servidor)
│   ├── docs.py           # escribe la documentación y la comprueba
│   └── cli.py            # planning-db
├── docs/                 # memo, libro de preguntas, diccionario de datos, ADR
├── notebooks/            # del registro crudo a la decisión, paso a paso
├── data/sample/          # primeras filas de cada tabla
├── scripts/              # comparación con los proyectos hermanos
└── tests/
```

## Pruebas y calidad

- **Todo control puede fallar.** Una prueba rompe cada regla a propósito y confirma que su consulta lo
  nota.
- **Cada fórmula del libro se comprueba** contra la base, en los tres escenarios.
- **Reproducible.** La misma semilla construye la misma base, fila por fila, en Windows y en Linux.
- **Integración continua** en Python 3.11 a 3.14, con los paquetes más antiguos y más nuevos
  permitidos: estilo, pruebas, la demo y la documentación contra una base recién construida. El
  explorador se publica desde ahí, así que el repositorio no guarda archivos grandes.

```bash
pip install -e ".[dev]"
ruff check . && ruff format --check .
pytest --cov
```

## Decisiones de diseño

| ADR | Decisión |
|---|---|
| [0001](docs/adr/0001-invented-data-not-anonymized-data.md) | Datos inventados, no datos anonimizados |
| [0002](docs/adr/0002-business-rules-live-in-sql-views.md) | Las reglas de negocio viven en vistas SQL, una sola vez |
| [0003](docs/adr/0003-the-truth-stays-out-of-the-database.md) | La verdad escondida no entra en la base |
| [0004](docs/adr/0004-plans-follow-the-real-pace.md) | Los planes siguen el ritmo real, no el del contrato |
| [0005](docs/adr/0005-duckdb-file-built-not-stored.md) | Un archivo DuckDB, construido en CI y no guardado en git |
| [0006](docs/adr/0006-documentation-written-from-the-data.md) | Documentación escrita desde los datos |

## Habilidades que demuestra

| Responsabilidad de un Business Planning Partner | Dónde se ve en este repositorio |
|---|---|
| Responder por el presupuesto anual | Tres escenarios con backlog y pipeline, un modelo de Excel con fórmulas vivas y un memo de decisión |
| Explicar la brecha con el presupuesto | Puente de precio, volumen y mezcla, y el estudio que explica la mitad de las actividades faltantes |
| Mejorar la forma de planear | Una prueba hacia atrás que compara el método viejo con el nuevo antes de usarlo |
| Planear la capacidad con operaciones | FTE por centro, cargo y mes; a quién contratar, a quién cubrir a distancia y cuánto cuestan las horas libres |
| Mirar más allá del año | Cartera de trabajo hasta 2031 y el trabajo nuevo que necesita cada año |
| Encontrar dinero que se escapa | Trabajo sin precio, trabajo sin tiempo estándar, un estudio cancelado que sigue en el plan |
| Modelar y gobernar los datos | Modelo relacional con llaves, una definición por cifra, controles y diccionario de datos |
| Comunicar | Hallazgos en palabras sencillas, en español e inglés, con la consulta que demuestra cada uno |

**Técnicas de SQL:** funciones de ventana, *gaps and islands*, cruces por fechas de vigencia, `GROUPING
SETS`, `QUALIFY`, análisis de supervivencia, anti-joins, medidas semiaditivas y precio-volumen-mezcla.

## Parte de un conjunto

Esta base es el punto en común de otros cuatro proyectos:
[clinical-ops-etl](https://github.com/josuebernalr49-source/clinical-ops-etl) limpia las exportaciones
crudas,
[enrollment-scenario-forecast](https://github.com/josuebernalr49-source/enrollment-scenario-forecast)
proyecta los sujetos activos,
[workforce-capacity-planner](https://github.com/josuebernalr49-source/workforce-capacity-planner)
convierte el plan en personas, y
[pipeline-regression-harness](https://github.com/josuebernalr49-source/pipeline-regression-harness)
demuestra que un cambio no movió ninguna cifra. `planning-db export <proyecto> --out <carpeta>` escribe
la carpeta de entrada de los dos planeadores.

## Próximos pasos

- Caja: cuándo se factura y se cobra cada actividad, no solo cuándo ocurre.
- Un modelo para negociar precios: qué aumento conservaría el margen de 2024.
- Un reporte de Power BI sobre las vistas.

## Licencia y autor

Publicado con la [licencia MIT](LICENSE). Hecho por **Josue Bernal**, planeación de negocio y analítica
([GitHub](https://github.com/josuebernalr49-source)).
