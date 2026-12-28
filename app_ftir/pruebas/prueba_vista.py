"""Comprueba el gráfico manejable: herramientas del cursor, elipses, leyenda, formas y exportación.

Todo con una planilla de verdad, porque lo que se mide es lo que queda dibujado en el Canvas.
"""

import sys
import tempfile
import tkinter as tk
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding='utf-8')

from FTIR_Centro.app import Centro                                        # noqa: E402
from FTIR_Datos import planillas                                          # noqa: E402
from FTIR_Tema import exportar, grafico                                   # noqa: E402
from FTIR_Tema.plano import dentro_de, elipse_cubriendo, mezclar          # noqa: E402


def raton(**kw):
    return type('E', (), kw)()


def tipos(lienzo, tipo):
    return [i for i in lienzo.find_all() if lienzo.type(i) == tipo]


def relleno(lienzo):
    """Un punto de verdad: los óvalos sin relleno son el halo de la selección o un marcado."""
    for i in tipos(lienzo, 'oval'):
        if lienzo.itemcget(i, 'fill'):
            return i
    raise AssertionError('no hay ningún punto relleno en el gráfico')


def main():
    # ---- la elipse es una elipse, y cubre lo que dice ----
    rng = np.random.default_rng(0)
    P = rng.multivariate_normal([3, -1], [[4, 1.6], [1.6, 1]], size=400)
    M = np.linalg.inv(np.cov((P - P.mean(0)).T))
    for modo, minimo, maximo in (('c68', 0.62, 0.74), ('c95', 0.92, 0.98), ('todos', 1.0, 1.0)):
        contorno = elipse_cubriendo(P, modo)
        dentro = np.mean([dentro_de([tuple(v) for v in contorno], tuple(p)) for p in P])
        d = contorno - contorno.mean(0)
        radio = np.sqrt(np.einsum('ij,jk,ik->i', d, M, d))
        assert minimo <= dentro <= maximo, f'{modo} cubre {dentro:.3f}'
        assert float(np.ptp(radio)) < 1e-9, f'{modo} no es una elipse: radio {radio.min()}–{radio.max()}'
    assert elipse_cubriendo(P[:2], 'c95') is None, 'con dos puntos no hay elipse'
    print('elipses: cubren 68 %, 95 % y todo, y el radio de Mahalanobis es constante en las tres')

    assert mezclar('#000000', '#ffffff', 0.5) == '#808080', mezclar('#000000', '#ffffff', 0.5)
    assert mezclar('#123456', '#ffffff', 1.0) == '#123456'

    root = tk.Tk()
    root.attributes('-alpha', 0.0)
    app = Centro(root, Path(__file__).resolve().parent/'.trabajo')
    lista, _carpeta = planillas.listar()
    elegida = next((p for p in lista if p.ruta.name == '2511.xlsx'), lista[0])
    app.almacen.poner(elegida.nombre, planillas.abrir(elegida))
    app.tabs.select(1)
    root.update()
    panel = app.clusters
    plano = panel.plano
    panel.calcular()
    root.update()
    assert panel.resultado, 'no calculó'
    print(f'{elegida.nombre}: {len(panel.resultado["claves"])} espectros, '
          f'{len(set(panel.resultado["grupos"]))} grupos')

    # ---- elipses en el dibujo: una por grupo, y la casilla las quita ----
    poligonos = len(tipos(panel.lienzo, 'polygon'))
    assert poligonos == len(set(panel.resultado['grupos'])), \
        f'{poligonos} elipses para {len(set(panel.resultado["grupos"]))} grupos'
    panel.con_elipses.set(False)
    panel.dibujar()
    root.update()
    assert not tipos(panel.lienzo, 'polygon'), 'la casilla no quita las elipses'
    panel.con_elipses.set(True)
    panel.modo_elipse.set('todos los puntos')
    panel.dibujar()
    root.update()
    assert tipos(panel.lienzo, 'polygon'), 'no volvieron'
    print(f'elipses en el gráfico: {poligonos}, una por grupo; la casilla y el modo funcionan')

    # ---- zoom, desplazamiento, autoescala e inicio ----
    base = [round(v, 6) for v in plano._limites()]
    plano.acercar()
    cerca = plano._limites()
    assert cerca[1] - cerca[0] < base[1] - base[0], 'acercar no reduce el rango'
    plano.alejar()
    plano.alejar()
    assert plano._limites()[1] - plano._limites()[0] > base[1] - base[0], 'alejar no amplía'
    plano.autoescala()
    assert [round(v, 6) for v in plano._limites()] == base, 'autoescala no vuelve a los puntos'
    plano.herramienta.set('mano')
    plano._pulsar(raton(x=plano._caja[0] + 40, y=plano._caja[1] + 40))
    plano._arrastrar(raton(x=plano._caja[0] + 120, y=plano._caja[1] + 40))
    plano._soltar(raton(x=plano._caja[0] + 120, y=plano._caja[1] + 40))
    root.update()
    movido = plano._limites()
    assert abs(movido[0] - base[0]) > 1e-9, 'la mano no desplaza la vista'
    assert abs((movido[1] - movido[0]) - (base[1] - base[0])) < 1e-6, 'la mano cambió el zoom'
    plano.inicio()
    assert [round(v, 6) for v in plano._limites()] == base, 'el inicio no repone la vista'
    print('cursor: acercar, alejar, mano y volver al inicio dejan la vista como estaba')

    # ---- zoom por caja ----
    plano.herramienta.set('zoom')
    x0, y0, x1, y1 = plano._caja
    plano._pulsar(raton(x=x0 + 30, y=y0 + 30))
    plano._arrastrar(raton(x=x0 + 150, y=y0 + 120))
    plano._soltar(raton(x=x0 + 150, y=y0 + 120))
    root.update()
    assert plano.vista is not None and plano._limites()[1] - plano._limites()[0] < base[1] - base[0], \
        'la caja de zoom no acercó'
    plano.inicio()

    # ---- lazo y caja seleccionan, y la selección se puede apartar ----
    for herramienta in ('lazo', 'caja'):
        plano.inicio()
        plano.herramienta.set(herramienta)
        x0, y0, x1, y1 = plano._caja
        if herramienta == 'lazo':
            camino = [(x0 + 2, y0 + 2), (x1 - 2, y0 + 2), (x1 - 2, y1 - 2), (x0 + 2, y1 - 2)]
            plano._arrastre = ('lazo', camino)
        else:
            plano._arrastre = ('caja', x0 + 2, y0 + 2, x1 - 2, y1 - 2)
        plano._soltar(raton(x=x1 - 2, y=y1 - 2))
        root.update()
        assert len(plano.seleccion) == len(plano.puntos), \
            f'{herramienta}: eligió {len(plano.seleccion)} de {len(plano.puntos)}'
    print(f'lazo y caja atrapan los {len(plano.puntos)} puntos cuando se rodea todo el marco')

    cuantos = len(panel.resultado['claves'])
    plano._elegir([0, 1, 2])
    root.update()
    assert not panel.b_excluir.instate(['disabled']), 'el botón de excluir sigue apagado'
    assert 'seleccionado' in panel.sel_info.cget('text'), panel.sel_info.cget('text')
    panel._excluir_seleccion()
    root.update()
    assert len(panel.excluidos) == 3, panel.excluidos
    assert 'cálculo anterior' in panel.viejo.cget('text'), panel.viejo.cget('text')
    panel.calcular()
    root.update()
    assert len(panel.resultado['claves']) == cuantos - 3, 'no quitó los apartados'
    assert panel.viejo.cget('text') == '', 'sigue diciendo que el gráfico es viejo'
    panel._devolver_excluidos()
    panel.calcular()
    root.update()
    assert len(panel.resultado['claves']) == cuantos, 'no devolvió los apartados'
    print(f'excluir la selección deja {cuantos - 3} espectros y «devolver» los repone')

    # dejar solo la selección
    plano._elegir([0, 1, 2, 3, 4])
    panel._solo_seleccion()
    panel.calcular()
    root.update()
    assert len(panel.resultado['claves']) == 5, f'«dejar solo» dejó {len(panel.resultado["claves"])}'
    panel._devolver_excluidos()
    panel.calcular()
    root.update()
    print('«dejar solo la selección» deja 5 espectros')

    # ---- leyenda: un clic esconde el grupo y otro lo devuelve ----
    caja, grupo = plano._cajas_leyenda[0]
    centro = raton(x=(caja[0] + caja[2])/2, y=(caja[1] + caja[3])/2)
    antes = len(tipos(panel.lienzo, 'oval'))
    plano._pulsar(centro)
    root.update()
    assert plano.ocultos == {grupo}, plano.ocultos
    assert len(tipos(panel.lienzo, 'oval')) < antes, 'esconder el grupo no quitó sus puntos'
    plano._pulsar(centro)
    root.update()
    assert not plano.ocultos and len(tipos(panel.lienzo, 'oval')) == antes, 'no volvió'
    print(f'la leyenda esconde «{grupo}» y lo devuelve con otro clic')

    # ---- nombres y rótulo al pasar el cursor ----
    plano.nombres.set(True)
    plano.dibujar()
    root.update()
    textos = [plano.lienzo.itemcget(i, 'text') for i in tipos(panel.lienzo, 'text')]
    assert any(t in textos for t in [k[1] for k in panel.resultado['claves']]), \
        'con «Nombres» no aparece ninguna hoja'
    plano.nombres.set(False)
    plano.dibujar()
    root.update()
    x, y = plano._xy[0]
    plano._mover_cursor(raton(x=float(x), y=float(y)))
    root.update()
    rotulo = [plano.lienzo.itemcget(i, 'text') for i in plano.lienzo.find_withtag('rotulo')
              if plano.lienzo.type(i) == 'text']
    assert rotulo and panel.resultado['claves'][0][1] in rotulo[0], f'rótulo: {rotulo}'
    plano._mover_cursor(raton(x=4.0, y=4.0))
    assert not plano.lienzo.find_withtag('rotulo'), 'el rótulo se queda pegado lejos de los puntos'
    print(f'nombres y rótulo al pasar: «{rotulo[0].splitlines()[0]}»')

    # ---- forma por, tamaño y opacidad ----
    panel.forma_por.set('portaobjetos')
    panel.dibujar()
    root.update()
    simbolos, formas = panel._formas(panel.resultado['claves'])
    assert len(set(simbolos)) > 1 and len(formas) > 1, f'formas: {formas}'
    assert tipos(panel.lienzo, 'rectangle') or tipos(panel.lienzo, 'polygon'), 'no dibujó otras formas'
    panel.forma_por.set('(ninguno)')
    panel.tam_punto.set(16)
    panel.dibujar()
    root.update()
    grande = plano.lienzo.coords(relleno(panel.lienzo))
    panel.tam_punto.set(3)
    panel.dibujar()
    root.update()
    pequeno = plano.lienzo.coords(relleno(panel.lienzo))
    assert (grande[2] - grande[0]) > (pequeno[2] - pequeno[0]), 'el tamaño no cambia el punto'
    panel.tam_punto.set(8)
    panel.opacidad.set(0.3)
    panel.dibujar()
    root.update()
    claro = plano.lienzo.itemcget(relleno(panel.lienzo), 'fill')
    panel.opacidad.set(1.0)
    panel.dibujar()
    root.update()
    lleno = plano.lienzo.itemcget(relleno(panel.lienzo), 'fill')
    assert claro != lleno, f'la opacidad no cambia el color: {claro} y {lleno}'
    print(f'forma por portaobjetos: {dict(formas)}; tamaño y opacidad se notan en el dibujo')

    # ---- ejes del PCA ----
    panel.eje_x.set('PC1')
    panel.eje_y.set('PC3')
    panel.calcular()
    root.update()
    assert panel.resultado['ejes'][0].startswith('PC1') and panel.resultado['ejes'][1].startswith('PC3'), \
        panel.resultado['ejes']
    panel.dims.set('3D')
    panel.eje_z.set('PC5')
    panel.calcular()
    root.update()
    assert panel.resultado['puntos'].shape[1] == 3 and panel.resultado['ejes'][2].startswith('PC5'), \
        panel.resultado['ejes']
    assert not tipos(panel.lienzo, 'polygon'), 'en 3D no debería dibujar elipses'
    print(f'ejes a elección: {panel.resultado["ejes"]}')
    panel.dims.set('2D')
    panel.eje_y.set('PC2')
    panel.calcular()
    root.update()

    # ---- guardar la figura ----
    carpeta = Path(tempfile.mkdtemp(prefix='ftir_svg_'))
    try:
        n = exportar.a_svg(panel.lienzo, carpeta/'g.svg')
        texto = (carpeta/'g.svg').read_text(encoding='utf-8')
        assert n >= len(panel.resultado['claves']), f'{n} elementos para {len(panel.resultado["claves"])}'
        assert texto.startswith('<svg') and texto.rstrip().endswith('</svg>')
        assert texto.count('<ellipse') >= len(panel.resultado['claves']), 'faltan puntos en el SVG'
        assert '<text' in texto and 'PC1' in texto, 'el SVG no trae los rótulos de los ejes'
        print(f'figura en SVG: {n} elementos, {len(texto)} bytes, con los nombres de los ejes')
    finally:
        import shutil
        shutil.rmtree(carpeta, ignore_errors=True)

    # ---- las cifras del gráfico, con coma ----
    for i in tipos(panel.lienzo, 'text'):
        t = plano.lienzo.itemcget(i, 'text')
        assert not grafico.num(1.5).startswith('1.'), 'num() debería usar coma'
        assert '.' not in t or not t.replace('.', '').replace('-', '').isdigit(), \
            f'cifra con punto en el gráfico: {t!r}'

    root.destroy()
    print('OK')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
