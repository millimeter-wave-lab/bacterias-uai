"""Lo que se sabe de cada planilla, en palabras.

Las descripciones vienen de la pestaña «Guía de archivos» del dashboard (dashboard_ftir/src/guia.js),
pasadas a texto plano. Lo demás —las planillas que no están en el inventario y la discusión sobre qué
mide la concentración en los enjuagues— está tomado de CLAUDE.md, que recoge las aclaraciones del
usuario. Las cifras no se escriben aquí: salen del inventario al abrir la pestaña, para que ficha e
inventario no puedan contradecirse.
"""


# Nombre del archivo en el inventario (o el de la planilla, cuando no está inventariada).
DESCRIPCIONES = {
    '0810_': 'Primer día. Duplicados de Salmonella (ST) y E. coli (EC) en las concentraciones '
             'indicadas (10¹, 10³, 10⁵, 10⁷ y 10⁹), resuspendidos en suero salino (SF). Además se '
             'midieron blancos de suero salino y de agua peptonada (BPW) y 2 espectros de «jugo de '
             'pollo». 32 acumulaciones.',
    '1410': 'Solo Salmonella pura a 10⁵, 10⁷ y 10⁹, medida en dos medios (BPW y SF), 3 réplicas por '
            'condición, con 3 blancos de cada medio. MirrIR, 32 acumulaciones. Dos de los blancos '
            'están fechados el 08/10 y no el 14/10, y son copias de los de ese día: no los cuentes '
            'como blancos independientes del 14/10.',
    '1211': 'ST y EC puras en BPW a 10³, 10⁴ y 10⁶ con 4 réplicas, sobre los dos portaobjetos '
            '(NORMAL y MirrIR), más 3 blancos de BPW por portaobjetos. Las hojas NORMAL no traen el '
            'portaobjetos escrito; se asumió NORMAL.',
    '1711': 'ST y EC puras en BPW a 10⁴ y 10⁶ (6 réplicas, ambos portaobjetos); mezclas ST+EC (hojas '
            '«STEC») a 10⁴ y 10⁶ en BPW y en SF (2 réplicas); y blancos de BPW (6 por portaobjetos) y '
            'de SF (2 por portaobjetos). Es el único día con SF y BPW junto a los dos portaobjetos.',
    '1811': 'Primer enjuague de pollo (sin inocular), a 10², 10⁴ y 10⁶, 4 réplicas, ambos '
            'portaobjetos, más blancos «BPW C». Aquí la concentración es el recuento de la flora que '
            'creció en BPW; no es Salmonella. El «BLANCO BPW C» es medio comercial, distinto del BPW '
            'preparado en el laboratorio y sin matriz de pollo: no lo juntes con los otros blancos.',
    '2411': 'EC en exponentes pares (10², 10⁴, 10⁶, 10⁸) y ST en impares (10³, 10⁵, 10⁷, 10⁹), más '
            'mezclas 10²⁻³ y 10⁴⁻⁵ (3 réplicas), todo en BPW sobre ambos portaobjetos y con 8 blancos '
            'por portaobjetos. Hay entre 6 y 11 espectros por condición porque algunas hojas son '
            'sub-mediciones (x.1 y x.2) de la misma condición.',
    '2511': 'ST y EC puras en BPW a 10², 10³, 10⁴ y 10⁶ con 10 réplicas cada una, sobre ambos '
            'portaobjetos, y 10 blancos por portaobjetos. Es el archivo más grande y el de mejor '
            'replicación.',
    '2711_M': 'Mezclas ST+EC a 10⁴, 10⁶ y 10⁸ con 6 réplicas, sobre ambos portaobjetos, y 4 blancos '
              'de BPW por portaobjetos.',
    '2711_E_N': 'Enjuagues sobre portaobjetos NORMAL: enjuague sin inocular (10⁷ y 10⁹) y enjuague '
                'inoculado con ST (10⁶ y 10⁸), 4 réplicas cada uno, más 2 blancos de BPW. Qué mide '
                'la concentración del inoculado está sin resolver: míralo abajo.',
    '2711_E_M': 'Los mismos enjuagues que 2711_E_N (sin inocular a 10⁷ y 10⁹; inoculado con ST a 10⁶ '
                'y 10⁸; 4 réplicas) pero sobre portaobjetos MirrIR. No incluye blancos.',
    '2212': 'Lavados de carcasa de pollo de una planta: con plumas, eviscerada y '
            'fría, cada una sin filtrar y filtrada, 3 mediciones por condición, más 2 blancos de BPW. '
            'MirrIR según el laboratorio, 32 acumulaciones. Es una medición preliminar, sin recuento de '
            'Salmonella. Las 3 mediciones son del mismo depósito. Cada condición se midió en un bloque seguido, entre las 13:44 y las 14:16: muestra, '
            'filtrado y hora van juntos. EVISCERADA 1 es distinta de sus otras dos mediciones: A máx 1,30 '
            'contra 0,30 y 0,32, aunque se midió en MirrIR y por la cara recubierta.',
    # Planillas que están en la carpeta pero no en los inventarios que carga la aplicación.
    '1512': 'ST y EC en BPW a 10⁶ y 10⁷, 4 réplicas, sobre ambos portaobjetos, más 4 blancos de BPW '
            'por portaobjetos. Cada espectro está guardado dos veces: en versión ORIGINAL y '
            'CORREGIDA, así que las 80 hojas son 40 mediciones. Ocho hojas escriben «ORIGINA;», es un '
            'error de tipeo de la planilla.',
    'uc christus_1512': 'Sesión de UC CHRISTUS, con un protocolo distinto del resto del proyecto: la '
                        'muestra se trata con etanol y agua. Tres condiciones con 3 réplicas sobre '
                        'cada portaobjetos: ST tratada, su blanco de BPW tratado y el portaobjetos '
                        'vacío (PO) como control del sustrato. La concentración es desconocida (el '
                        'usuario supone > 10⁹ UFC/mL) y las hojas no escriben el medio. No comparar '
                        'con las demás fechas: son preparaciones distintas.',
    '1612': 'Enjuagues de pollo en tres variantes sobre ambos portaobjetos, 4 lecturas cada una: sin '
            'inocular (10⁴, 10⁶, 10⁸), inoculado con E. coli (10⁵, 10⁷, 10⁹) e inoculado con '
            'Salmonella (10⁷, 10⁹, 10¹¹). Más 4 blancos de BPW por portaobjetos. 32 acumulaciones. '
            'Dos avisos: las 4 hojas numeradas son lecturas del mismo depósito, no preparaciones '
            'independientes; y cada clase se midió en un bloque seguido, así que clase, hora y '
            'posición en el bloque van juntas. Las terceras mediciones de cada bloque salieron al '
            'nivel del blanco de BPW.',
    '2209': 'Planilla de septiembre, con el mismo eje que las demás. No está en el inventario y no '
            'se ha analizado. Junto con 2309 y 3009 suma 38 espectros, no los 64 que faltarían para '
            'llegar a los 676 de la sesión del dashboard: no está claro que sean las tres planillas '
            'que faltan.',
    '2309': 'Planilla de septiembre, con el mismo eje que las demás. No está en el inventario y no '
            'se ha analizado. Ver la nota de 2209.',
    '3009': 'Planilla de septiembre, con el mismo eje que las demás. No está en el inventario y no '
            'se ha analizado. Ver la nota de 2209.',
    'Prueba 1': 'Prueba con otro eje (7469 puntos en vez de 1869): no se puede juntar con las demás '
                'en un mismo cálculo.',
    'Prueba 2': 'Prueba. No se ha revisado.',
}


# Las banderas de la columna «nota» del inventario, dichas en una frase. None = no se muestra.
NOTAS = {
    'portaobjetos normal inferido (sin etiqueta)':
        lambda n: f'{n} hojas sin portaobjetos escrito: se asumió NORMAL',
    'números guardados como texto en el xlsx':
        lambda n: f'{n} hojas con números guardados como texto en el xlsx (la aplicación los convierte)',
    'sub-medición (x.1, x.2)':
        lambda n: f'{n} hojas son sub-mediciones (x.1, x.2) de una misma condición',
    'absorbancia >1.2 en 1800-900':
        lambda n: f'{n} espectro{"s" if n > 1 else ""} con absorbancia máxima > 1,2 '
                  f'(posible pérdida de linealidad)',
    'banda 1640 < 3x ruido':
        lambda n: f'{n} espectro{"s" if n > 1 else ""} con la banda de 1640 cm⁻¹ por debajo de '
                  f'3× el ruido',
    'medido el 08/10 (no el 14/10)':
        lambda n: f'{n} blancos se midieron el 08/10, no el 14/10, y son copias de los de ese día',
    'blanco "BPW C" sin etiqueta de portaobjetos, asumido normal':
        lambda n: f'{n} blancos «BPW C» sin portaobjetos escrito: se asumió NORMAL',
    '32 acumulaciones (resto 40)': None,          # ya sale en la cabecera de la ficha
}


COMO_LEER = """CÓMO LEER LOS NOMBRES

Archivo: DDMM = día y mes de 2026 (2411 = 24/11). Sufijos: _M mezclas; _E_N y _E_M enjuagues sobre
portaobjetos NORMAL y MirrIR.

Hoja (= un espectro): «ST 10E4 NORMAL 3» es Salmonella, concentración 10⁴, portaobjetos NORMAL,
réplica 3. «BLANCO BPW MIRRIR 1» es un blanco de BPW. «STEC» es mezcla; «ENJUAGUE CON ST» es
enjuague inoculado. «BWP» es un error de tipeo de BPW. «10E2-3» son las dos concentraciones de una
mezcla. En 1512, el sufijo ORIGINAL o CORREGIDO es la versión del mismo espectro, no otra réplica.
En 1612, el número final es la lectura dentro del bloque, no una preparación distinta.
En 2212, «FRIA FILTRADO 2» es el lavado de carcasa fría, filtrado, medición 2.

Portaobjetos: NORMAL o MirrIR. Medio: BPW (agua peptonada tamponada) o SF (suero fisiológico); el
jugo de pollo va directo, sin medio.

El nombre de la hoja es la única identidad de cada espectro, y es inconsistente entre planillas.
Por eso la aplicación trae el inventario: los metadatos de las fichas se aplican solos a los
espectros que coinciden en archivo y hoja.

Instrumento: JASCO FT/IR-4600 con ATR PRO ONE a 45°. 32 acumulaciones el 08/10 y el 14/10, 40 desde
el 12/11. Eje de 399,19 a 4001,57 cm⁻¹, 1869 puntos, resolución 8 cm⁻¹."""


REGLAS = """REGLAS DE COMPARACIÓN

No mezclar tipos de portaobjetos (MirrIR con NORMAL) ni medios de cultivo (BPW con SF). La única
excepción es diagnosticar el efecto del portaobjetos, y entonces se dice.

Comparar concentraciones solo dentro de ±1 log. Los blancos se comparan con todas.

Primero definir patrones dentro de una misma fecha; cruzar fechas viene después.

La unidad independiente es la preparación: (fecha, clase, concentración, portaobjetos, medio). Las
réplicas son espectros del mismo tubo y no cuentan como muestras distintas. En 1612, además, las
cuatro lecturas numeradas son del mismo depósito.

Las mezclas ST+EC y el jugo de pollo quedan fuera de las comparaciones ST contra EC.

Trampas de los datos: los blancos de BPW tienen una banda en 1640 cm⁻¹ de 0,20 a 0,25, muy por
encima de la de las muestras con bacterias (0,01 a 0,05), que parece película seca de peptona. El
CO₂ y el vapor de agua varían mucho entre sesiones y son confusores que dependen del día."""


CONCENTRACION = """QUÉ SIGNIFICA LA CONCENTRACIÓN

Salmonella (ST) y E. coli (EC): UFC/mL nominales de la bacteria pura, ±1 log.

Mezcla ST+EC: cada hoja 10Ex-y indica las dos concentraciones.

Enjuague sin inocular: UFC/mL de la flora natural del pollo que creció en BPW, sea lo que sea. No
es Salmonella. A mayor concentración, más tiempo de incubación: dentro de esta clase, concentración
y tiempo van confundidos.

Enjuague inoculado (con ST o con EC): la concentración lograda por la bacteria inoculada tras las
horas de incubación. No es la dosis del inóculo ni el recuento total de la muestra, que incluye la
flora de fondo y es desconocido. (Aclaración del usuario del 21-12-2026.)

Por eso la regla de ±1 log no se aplica entre un enjuague sin inocular y uno inoculado: miden cosas
distintas.

Blanco y jugo de pollo no llevan concentración. En los lavados de carcasa de 2212 no hay recuento.

SIN RESOLVER — el enjuague inoculado del 27-11: para esa fecha consta que el usuario confirmó el
03-12-2026 que la cifra es el recuento total, mientras que el inventario la describe como inóculo
añadido y la aclaración del 21-12 habla de concentración lograda. No consta cuál vale para el 27-11,
así que esa comparación queda en suspenso hasta preguntarlo.

Cada concentración es un tubo: concentración y preparación van confundidas en todo el proyecto."""
