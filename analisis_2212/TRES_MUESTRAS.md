# Plumas, Eviscerada y Fría entre sí, 22-12-2026, sin corrección del blanco

MirrIR, un depósito por condición y 3 mediciones de cada uno (2 en Eviscerada sin filtrar: `EVISCERADA 1` queda fuera por parecerse a vidrio). Cadena D. No hay p: es descriptivo. El criterio de separación y las 126 cadenas son los de `CLUSTERS.md`; varias de estas cifras ya se habían visto allí.

**Qué es la muestra filtrada** (usuario, 28-12-2026): la misma muestra pasada por una membrana que debería haberla dejado sin partículas. No consta el tamaño de poro ni si se comprobó que no quedaran partículas.

## Separación (figura 9)

| Par | Sin filtrar: separación (cadenas que separan) | Filtradas: separación (cadenas) |
|---|---|---|
| Plumas – Eviscerada | 1,38 (54 %) | 1,05 (62 %) |
| Plumas – Fría | 1,36 (57 %) | 1,63 (90 %) |
| Eviscerada – Fría | 1,23 (43 %) | 0,24 (0 %) |

- **Plumas es la distinta.** Sin filtrar, su centro está a 14,8 y 15,4 de los otros dos, que están a 3,4 entre sí. La separación es justa porque la nube de Plumas es muy dispersa.
- **Eviscerada y Fría se parecen.** Sin filtrar se separan en menos de la mitad de las cadenas; filtradas, en ninguna.
- El vecino más cercano es siempre de la misma muestra (8 de 8 y 9 de 9), pero es otra medición del mismo depósito: no prueba que la muestra sea la causa.
- Un agrupamiento sin etiquetas en 3 grupos no recupera las tres muestras (ARI 0,36 y 0,48): sin filtrar junta Eviscerada con Fría y parte Plumas; filtradas, junta Fría con dos de Eviscerada.
- Con `EVISCERADA 1`, Eviscerada sin filtrar no se separa de ninguna (0,44 y 0,12). Las filtradas no cambian.

## Qué las distingue (figuras 10 y 11, alturas medianas)

| Banda (cm⁻¹) | Sin filtrar: Eviscerada / Fría respecto de Plumas | Filtradas: Eviscerada / Fría respecto de Plumas |
|---|---|---|
| 3300 | −30 %* / −31 %* | 0 % / −4 % |
| 1640 | −13 %* / −12 %* | 1 % / −3 % |
| 1581 | 7 %* / 12 %* | −8 %* / −9 % |
| 1402 | 21 %* / 26 %* | 2 % / 1 % |
| 1080 | 20 %* / 26 %* | 0 % / −12 %* |

\* Los rangos de las mediciones no se tocan.

- Sin filtrar, Plumas tiene más 3300 y 1640 y menos 1402 y 1080. Filtradas, esas diferencias de altura casi desaparecen, salvo 1080 en Fría, y 1581 pasa a ser mayor en Plumas. En la forma normalizada (figura 10), Plumas sigue siendo distinta: 1640 y 1402 más bajas que en Fría.
- Eviscerada y Fría sin filtrar difieren en 5 % o menos en las cinco bandas.

## Qué aporta saber que el filtro quita partículas
- **Plumas:** al filtrar, la nube se vuelve 6 veces más compacta (mayor distancia interna 9,5 → 1,5; más compacta en las 126 cadenas) y se acerca a las otras dos (14,8 → 8,2 y 15,4 → 6,1), aunque sigue separada de ambas. Encaja con partículas repartidas de forma desigual en el depósito. Es una hipótesis: Plumas sin filtrar fue también lo primero que se midió.
- **No se ve en las otras dos:** Fría filtrada es más compacta en el 13 % de las cadenas. En Eviscerada no se puede decir: hay 2 mediciones sin filtrar y el resultado depende de `EVISCERADA FILTRADO 3`.
- **Lo que se ve después de filtrar** (1581, 1402 y parte de 1080, en las tres) sería material disuelto, si la membrana retuvo las partículas. El blanco BPW tiene bandas cerca de 1402 y 1080, pero no en 1581: esa no se explica por el BPW del blanco.
- Del tamaño de poro depende si la membrana también retuvo bacterias (con 0,22 o 0,45 µm sería lo esperable; conocimiento general, sin fuente). La filtrada solo serviría de control sin bacterias si se comprueba con un cultivo.

Tablas: `n` a `q` en `tablas/`. Scripts: `tres_muestras_2212.py` y `figuras_documento_2212.py`.
