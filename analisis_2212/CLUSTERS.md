# Clusters del 22-12-2026: filtrada contra sin filtrar, con y sin corrección del blanco

MirrIR, 6 condiciones × 3 mediciones y 2 blancos BPW. PCA con la cadena D (2ª derivada, SNV, 1900–900 cm⁻¹). **Cada nube es un solo depósito medido varias veces**: las distancias internas son repetibilidad. No hay p.

- **Corrección:** a cada espectro crudo se le resta la media de los dos blancos BPW.
- **Nubes separadas:** la menor distancia entre ellas supera la mayor distancia interna (separación > 1).
- **Robustez:** porcentaje de 126 cadenas de preprocesamiento en que se separan.
- `EVISCERADA 1` queda fuera por parecerse a vidrio, decisión tomada tras ver su espectro. Con ella (figuras `5b` y `6b`), ninguna nube se separa de todas las demás.

## 1. Todas las condiciones (figuras 5 y 8)

| | Sin corrección (7 nubes) | Con corrección (6 nubes) |
|---|---|---|
| Vecino más cercano de la misma condición | 18 de 19 | 16 de 17 |
| Nubes separadas de todas las demás | Plumas, Plumas filtrada, Blanco | Plumas |
| Silueta media | 0,42 | 0,33 |
| Coincidencia con un agrupamiento sin etiquetas (ARI, Ward) | 0,45 | 0,40 |

Sin contar el blanco, la silueta sin corrección es 0,37.

No aparecen 7 ni 6 grupos nítidos. Cortado en 4 grupos (3 con corrección), el agrupamiento sin etiquetas da los mismos bloques: **Plumas sin filtrar**, **las filtradas** y **Eviscerada con Fría sin filtrar**, más el blanco si no se corrige. La excepción es `EVISCERADA FILTRADO 3`, que cae con las sin filtrar.

## 2. Filtrada contra sin filtrar (figuras 6 y 7)

| Muestra | Separación sin / con corrección | Cadenas que separan, sin / con | Conclusión |
|---|---|---|---|
| Plumas | 1,13 / 1,04 | 53 % / 37 % | Separación marginal; con corrección falla en el 63 % de las cadenas |
| Eviscerada | 0,55 / 0,58 | 0 % / 0 % | No se separan |
| Fría | 1,79 / 1,48 | 85 % / 87 % | Se separan en la mayoría de las cadenas |

- **Plumas.** La nube filtrada es muy compacta y la sin filtrar muy dispersa; por eso la separación es justa aunque los centros estén lejos. Al filtrar baja 1640 y suben 1581 y 1402.
- **Eviscerada.** Dos de las tres filtradas se alejan, pero la tercera está más cerca de las sin filtrar (3,6–4,9) que de las otras dos filtradas (6,0–6,6). Quedan solo 2 mediciones sin filtrar.
- **Fría.** Al filtrar baja toda la zona de 1200–900. En 1800–1300 las nubes se separan solo en cerca de la mitad de las cadenas.
- **¿Es el mismo cambio en las tres?** (calculado después de ver el dendrograma) Eviscerada y Fría cambian en una dirección parecida (coseno 0,76), aunque se midieron en orden inverso: Fría sin filtrar primero, Eviscerada filtrada primero. Una deriva constante con la hora no lo explica. Pero esa misma dirección aparece entre mediciones de un solo depósito (`EVISCERADA FILTRADO` 1 y 2 contra la 3, coseno 0,88 con el cambio de Fría): no se puede atribuir al filtrado. Plumas cambia de otra forma (coseno 0,11 con Fría y 0,34 con Eviscerada).

## 3. Qué hace la corrección del blanco
- **No mejora los clusters:** baja la separación de Plumas y Fría, y Plumas filtrada deja de separarse de Eviscerada filtrada.
- **Sobrecorrige:** el blanco absorbe más que las muestras en 1700–1500, y la resta deja valores negativos (mínimos medios de −0,13 a −0,18). Restar el blanco entero no parece adecuado aquí: puede haber menos BPW, menos depósito en contacto o un líquido que no sea BPW (no consta).
- Sin normalización, la resta no cambia ninguna distancia: a todos se les quita lo mismo. Su efecto viene solo de la normalización.

## Límites
- Un depósito por condición: la separación puede ser del depósito y no del filtrado.
- La separación compara mediciones de dos nubes de 2 o 3 puntos; un solo punto la cambia.
- Las 126 cadenas usan los mismos espectros: el porcentaje mide dependencia del preprocesamiento, no confianza estadística.

Tablas: `h` a `m` en `tablas/`. Script: `clusters_2212.py`.
