# Lavados de pollo del 22-12-2026: comparación entre muestras

20 espectros MirrIR: 6 condiciones × 3 mediciones y 2 blancos BPW. Medición preliminar, sin recuento de *Salmonella*. Se compara **solo dentro de esta fecha**.

Las 3 mediciones de cada condición son del **mismo depósito** y con el secado estándar (aclaración del usuario, 28-12-2026). Su dispersión mide la **repetibilidad de la medición**, no la variación entre muestras. Con un depósito por condición no hay p válido.

**Criterio, fijado después del vistazo y antes de calcular estas distancias:** dos condiciones se distinguen si la menor distancia entre ellas supera la mayor distancia dentro de cualquiera de las dos. Se mira en dos representaciones: SNV (1800–900) y cadena D (1900–900). EVISCERADA 1 queda fuera, decisión tomada tras ver su espectro; con ella, ningún caso de EVISCERADA sin filtrar cumple el criterio.

## Resultado por caso

| Caso | SNV | Cadena D | Qué cambia (medianas) |
|---|---|---|---|
| **Filtrado contra sin filtrar** | | | |
| PLUMAS | no | sí | 1640 −15 %, 3300 −28 %, 1581 +19 %, 1402 +20 %; el máximo pasa de 1630 a 1581 |
| EVISCERADA | no | no | nada claro |
| FRÍA | **sí** | **sí** | 1080 −27 %; el resto cambia 6 % o menos |
| **Entre muestras, sin filtrar** | | | |
| PLUMAS – EVISCERADA | no | sí | 1080 +20 %, 1402 +21 %, 1640 −13 %, 3300 −30 % en EVISCERADA |
| PLUMAS – FRÍA | no | sí | 1080 +26 %, 1402 +26 %, 1640 −12 %, 3300 −31 % en FRÍA |
| EVISCERADA – FRÍA | no | sí, por poco | 5 % o menos |
| **Entre muestras, filtradas** | | | |
| PLUMAS – EVISCERADA | no | sí, por poco | 1581 −8 % en EVISCERADA |
| PLUMAS – FRÍA | **sí** | **sí** | 1080 −12 % en FRÍA |
| EVISCERADA – FRÍA | no | no | 1080 −12 % en FRÍA |
| **Contra el blanco BPW** | | | |
| PLUMAS | no | sí | el blanco tiene 1640 y 1540 más altas |
| EVISCERADA FILTRADO | no | sí | ídem |
| Las otras cuatro | **sí** | **sí** | ídem |

Figura: `figuras/4_comparacion_por_caso.png`. Tablas: `e_comparacion_casos.csv`, `f_bandas_por_caso.csv`, `g_deriva_mismo_deposito.csv`.

## Lectura
- **PLUMAS sin filtrar es la más distinta de las tres**, y también la menos repetible. Al filtrarla se acerca a las otras en la cadena D (en SNV, no a FRÍA): pierde el exceso en 1640 y 3300. Puede ser agua residual, material retenido por el filtro o el orden (fue lo primero que se midió).
- **EVISCERADA y FRÍA son las más parecidas.** Sin filtrar se distinguen por poco, solo en la cadena D y con 2 mediciones de EVISCERADA; filtradas, no se distinguen.
- **El filtrado cambia PLUMAS y FRÍA de forma distinta.** La razón 1080/1581 baja en las tres (−13 %, −17 % y −25 %), pero solo en FRÍA los rangos no se tocan.
- **Cautela con la banda de 1080:** en EVISCERADA FILTRADO varía de 0,222 a 0,306 dentro de un mismo depósito (27 % del máximo), tanto como la baja que aparece al filtrar FRÍA.
- **Todas se distinguen del blanco BPW** en la cadena D. No implica bacterias: el lavado puede llevar grasa, proteína o sales del pollo, y no consta que su líquido sea BPW.

## EVISCERADA 1
Se midió en MirrIR y por la cara recubierta, y es el mismo depósito que EVISCERADA 2 y 3. Aun así su espectro es casi idéntico al de vidrio: 1,30 en 902 cm⁻¹ y r = 0,994 con un portaobjetos NORMAL vacío (0,49–0,59 con un MirrIR vacío; `tablas/soporte_vidrio.csv`). Queda descartado el lado equivocado. Hipótesis por comprobar: un punto sin depósito y con el recubrimiento dañado, o un espectro guardado con otro nombre. En la misma tabla, dos hojas MirrIR del 12-11 (`EC 10E6 MirrIR 3` y `4`) muestran lo mismo (r = 0,986 y 0,994).

## Límites
- Un depósito por condición: una diferencia puede ser del depósito y no de la muestra.
- Cada condición se midió en un bloque seguido, y el CO₂ sube con la hora (0,003 → 0,035): condición y hora van juntas.
- Con 3 contra 3 mediciones, que los rangos de una banda no se toquen ocurre por azar una de cada 10 veces (3 contra 2, una de cada 5; 2 contra 2, una de cada 3), y aquí se miraron 9 medidas en 15 casos.
- En los espectros con máximo en ~1581, la «altura 1640» se toma en el borde de la ventana (1622) y mezcla dos bandas.
- La ventana de 1581 se añadió en el vistazo, después de ver los espectros. Las asignaciones de banda no están verificadas.
