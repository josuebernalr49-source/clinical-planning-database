# Presupuesto 2027: memo de decisión

**Para** gerencia de la red · **De** planeación · **Fecha** {date}

*Contoso Clinical Network es una empresa ficticia y todas las cifras son inventadas. Esta página la escribe
`planning-db case` con las respuestas de la base, así que siempre coincide con ella.*

## Qué pedimos aprobar

1. **Un presupuesto base de {revenue:money} de ingreso y {margin:money} de margen de contribución**, con un rango
   de {low:money} a {high:money}.
2. **{hired:n1} cargos nuevos de tiempo completo** ({hire_cost:money} en 2027) en los centros que crecen. {idle_site}
   cubre los otros {covered:n1} a distancia y no reemplaza a quien se vaya: tiene {idle_fte:n1} libres.
3. **Una meta comercial de {to_sell:money} de trabajo nuevo para 2028**, porque la cartera actual no llena
   ese año.
4. **El nuevo método de planeación**: desde ahora los planes siguen el ritmo real de cada estudio, no
   el que dice el contrato.

## La cifra

{table}

El estimado 2026 es enero a noviembre ejecutado más diciembre planeado. {budget}

{range}

## Por qué 2026 no llegó al presupuesto

{bridge}

![Del presupuesto 2026 al ingreso real]({images}/revenue_bridge{suffix}.png)

El presupuesto y las tres reproyecciones repitieron el mismo supuesto: cada estudio atrasado igual
cumpliría su contrato a tiempo. Los sujetos faltantes pasaron a los meses que quedaban, así que el
ritmo que necesitaba {late_study} subió de {pace_first:n0} a {pace_last:n0} sujetos por mes mientras el real
siguió entre {pace_low:n0} y {pace_high:n0}.

![Ritmo planeado y real según cada plan]({images}/hockey_stick{suffix}.png)

{method}

## Qué viene después de 2027

{order_book}

![Ingreso por año y de dónde viene]({images}/order_book{suffix}.png)

## Personal

{people}

{idle}

![Gente que falta y gente libre por centro y mes]({images}/capacity_2027{suffix}.png)

{hiring}

## Qué corregir ya

- **Fechas por renegociar.** {late}
- **Precios y tiempos que nadie definió.** {blind}
- **Trabajo cancelado en el plan.** {cancelled}
- **Visitas perdidas.** {no_shows}
- **Digitación.** {forms}

## Supuestos y límites

- Precios, insumos y salarios siguen sus listas. {squeeze}
- Los escenarios son tres grupos de supuestos sobre ritmo, abandono y fechas de inicio. No son un
  rango de probabilidad.
- La mano de obra es el costo de las horas que exige el trabajo. Las horas libres también se pagan,
  pero se muestran aparte. Ningún equipo está ocupado el 100 % del tiempo, así que no toda hora libre
  es desperdicio.
- Un cargo cuenta solo si la brecha dura tres meses o más. Las brechas cortas son horas extra.

## Cómo comprobarlo

Cada hallazgo es una consulta de [questions.md](questions.md). El libro de Excel de la
[última versión](https://github.com/josuebernalr49-source/clinical-planning-database/releases/latest)
tiene el mismo presupuesto con fórmulas vivas y selector de escenario.
