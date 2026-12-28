"""Comprueba la pestaña Guía: que lo que dice cuadre con el inventario y con lo que hay abierto.

Lo que se verifica: que las cifras de cada ficha salgan del inventario y no de un texto escrito a
mano, que la marca del índice cambie al abrir una planilla, que las planillas de la carpeta sin
inventariar aparezcan dichas como tales, y que esté el aviso sin resolver sobre qué mide la
concentración del enjuague inoculado del 27-11.

Uso (desde app_ftir):  ..\\.venv\\Scripts\\python -B pruebas\\prueba_guia.py
"""

import collections
import csv
from pathlib import Path
import sys
import tkinter as tk

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from FTIR_Centro.app import Centro
from FTIR_Datos import planillas
from FTIR_Guia import textos
from FTIR_Guia.panel import exponente


def elegir(g, clave):
    i = g.claves.index(clave)
    g.indice.selection_clear(0, 'end')
    g.indice.selection_set(i)
    g.mostrar()
    return g.indice.get(i)


def main():
    root = tk.Tk()
    root.attributes('-alpha', 0.0)
    app = Centro(root, Path(__file__).resolve().parent/'.trabajo')
    app.tabs.select(3)
    root.update()
    g = app.guia

    # ---- el inventario, leído aparte, es la vara de medir ----
    filas = []
    for nombre in planillas.INVENTARIOS:
        with (planillas.carpeta_inventario()/nombre).open(encoding='utf-8', newline='') as f:
            filas += csv.DictReader(f)
    por_archivo = collections.Counter(r['archivo'] for r in filas)
    print(f'inventario: {len(por_archivo)} planillas, {len(filas)} espectros')

    for seccion in ('como', 'reglas', 'conc'):
        elegir(g, seccion)
        assert len(g.texto.get('1.0', 'end').strip()) > 200, f'la sección {seccion} está vacía'
    elegir(g, 'conc')
    texto_conc = g.texto.get('1.0', 'end')
    assert 'SIN RESOLVER' in texto_conc and '27-11' in texto_conc, \
        'falta el aviso de la contradicción del 27-11'
    assert 'concentración lograda' in texto_conc, 'falta la aclaración del 21-12'
    print('las tres secciones están, con el aviso sin resolver del 27-11')

    # ---- cada ficha, contra el inventario ----
    for archivo, esperados in sorted(por_archivo.items()):
        elegir(g, archivo)
        cabecera = g.cabecera.cget('text')
        assert f'{esperados} espectros en el inventario' in cabecera, \
            f'{archivo}: la cabecera dice «{cabecera}»'
        suma = sum(int(g.tabla.item(f, 'values')[5]) for f in g.tabla.get_children())
        assert suma == esperados, f'{archivo}: la tabla suma {suma} y el inventario tiene {esperados}'
        assert textos.DESCRIPCIONES.get(archivo), f'{archivo} no tiene descripción escrita'
    print(f'las {len(por_archivo)} fichas del inventario cuadran con sus tablas')

    # las concentraciones, en orden y con su exponente
    elegir(g, '2411')
    valores = {v[0] + '|' + v[2]: v[3] for v in
               (g.tabla.item(f, 'values') for f in g.tabla.get_children())}
    assert valores['E. coli (EC)|MIRRIR'] == '10² · 10⁴ · 10⁶ · 10⁸', valores['E. coli (EC)|MIRRIR']
    assert valores['Salmonella (ST)|NORMAL'] == '10³ · 10⁵ · 10⁷ · 10⁹', valores['Salmonella (ST)|NORMAL']
    assert valores['Mezcla ST+EC|MIRRIR'] == '10²⁻³ · 10⁴⁻⁵', valores['Mezcla ST+EC|MIRRIR']
    assert exponente('') == '—' and exponente('raro') == 'raro'
    print(f'2411: EC {valores["E. coli (EC)|MIRRIR"]} · ST {valores["Salmonella (ST)|NORMAL"]} · '
          f'mezclas {valores["Mezcla ST+EC|MIRRIR"]}')

    # ---- 2212: lavados de carcasa, con sus campos propios al abrirla ----
    p = next(x for x in planillas.listar()[0] if x.ruta.name == '2212.xlsx')
    app.almacen.poner(p.nombre, planillas.abrir(p))
    root.update()
    assert len(app.almacen) == 20 and '20 abiertos ahora' in (elegir(g, '2212') and g.cabecera.cget('text'))
    assert {'tipo', 'muestra', 'filtrado'} <= set(app.almacen.campos_utiles()), app.almacen.campos_utiles()
    cuenta = collections.Counter(app.almacen.valor(k, 'muestra') for k in app.almacen.datos)
    assert cuenta == {'con plumas': 6, 'eviscerada': 6, 'fría': 6, '(sin dato)': 2}, cuenta
    cuenta = collections.Counter(app.almacen.valor(k, 'filtrado') for k in app.almacen.datos)
    assert cuenta == {'sí': 9, 'no': 9, '(sin dato)': 2}, cuenta
    app.almacen.limpiar()
    root.update()
    print('2212: 20 espectros, con muestra y filtrado para agrupar')

    # ---- planillas de la carpeta que no están en el inventario ----
    lista, carpeta = planillas.listar()
    sin_inventario = [a for a, f in g.fichas.items() if not f['inventariada']]
    assert sin_inventario, 'no detectó ninguna planilla sin inventariar'
    for archivo in sin_inventario:
        linea = elegir(g, archivo)
        assert 'sin inventario' in g.cabecera.cget('text'), f'{archivo}: {g.cabecera.cget("text")}'
        assert not g.tabla.get_children(), f'{archivo} no debería traer tabla'
        assert linea.startswith('○') or linea.startswith('●'), f'{archivo} debería estar en la carpeta'
    print(f'{len(sin_inventario)} planillas en la carpeta sin inventariar: {", ".join(sorted(sin_inventario))}')

    # ---- al abrir una planilla, la guía lo nota ----
    assert elegir(g, '1811').startswith('○'), 'no debería estar abierta todavía'
    p = next(x for x in lista if x.ruta.name == '1811.xlsx')
    app.almacen.poner(p.nombre, planillas.abrir(p))
    root.update()
    linea = elegir(g, '1811')
    assert linea.startswith('●'), f'tras abrirla el índice dice «{linea}»'
    assert '32 abiertos ahora' in g.cabecera.cget('text'), g.cabecera.cget('text')
    assert '1 abierta ahora' in g.resumen.cget('text'), g.resumen.cget('text')
    cuerpo = g.texto.get('1.0', 'end')
    assert 'BPW C' in cuerpo and 'comercial' in cuerpo, 'falta la advertencia del blanco comercial'
    assert 'números guardados como texto' in cuerpo, 'falta el aviso de los números como texto'
    print(f'al abrir 1811: «{linea}» · {g.cabecera.cget("text")[:64]}…')

    # la ficha avisa si lo abierto no cuadra con el inventario
    app.almacen.datos.pop(sorted(app.almacen.datos)[0])
    app.almacen.avisar()
    root.update()
    elegir(g, '1811')
    assert 'inventario cuenta 32' in g.texto.get('1.0', 'end'), 'no avisa del desajuste'
    print('quitando un espectro, la ficha avisa de que no cuadra con el inventario')

    root.destroy()
    print('OK')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
