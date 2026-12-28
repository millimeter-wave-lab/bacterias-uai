"""Comprueba la pestaña Clusters sin mirar la pantalla: cadena, gráfico, tabla, atípicos y avisos.

Uso (desde app_ftir):  ..\\.venv\\Scripts\\python -B pruebas\\prueba_clusters.py
"""

from pathlib import Path
import re as _re
import sys
import tkinter as tk

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from FTIR_Centro.app import Centro
from FTIR_Tema import grafico
from FTIR_Datos import planillas


def cargar(app, nombre):
    lista, _ = planillas.listar()
    p = next(x for x in lista if x.ruta.name == nombre)
    app.almacen.poner(p.nombre, planillas.abrir(p))
    return p


def puntos_y_elipses(lienzo):
    tipos = [lienzo.type(i) for i in lienzo.find_all()]
    return tipos.count('oval'), tipos.count('polygon')


def main():
    root = tk.Tk()
    # Invisible pero con geometría real: una ventana retirada deja los lienzos en 1x1 y no dibujarían nada.
    root.attributes('-alpha', 0.0)
    app = Centro(root, Path(__file__).resolve().parent/'.trabajo')
    panel = app.clusters
    app.tabs.select(1)                      # una pestaña oculta tampoco recibe tamaño
    root.update()

    assert panel.resultado is None, 'no debería haber resultado antes de calcular'
    panel.calcular()
    assert panel.resultado is None, 'sin datos cargados no debería calcular nada'

    cargar(app, '2711_E_M.xlsx')
    root.update()
    assert len(app.almacen) == 16, f'el almacén tiene {len(app.almacen)} espectros'
    print(f'almacén: {len(app.almacen)} espectros de {app.almacen.archivos()}')

    # ---- la cadena: preajuste D, orden y edición ----
    ed = panel.editor
    assert [b['type'] for b in ed.cadena()] == ['sg', 'crop', 'norm'], ed.resumen()
    assert ed.cadena()[0]['params'] == {'window': 11, 'poly': 3, 'deriv': 2}, 'el preajuste D no es el esperado'
    print(f'cadena por defecto: {ed.resumen()}')

    ed.nuevo.set('corrección de vapor')
    ed.anadir()
    assert ed.pasos[-1]['type'] == 'vapor' and ed.preajuste.get() == 'a mano'
    assert any('antes del recorte' in a for a in ed.avisos()), f'no avisó del orden: {ed.avisos()}'
    print(f'aviso de orden: {ed.avisos()[0]}')
    ed.lista.selection_clear(0, 'end')
    ed.lista.selection_set(len(ed.pasos) - 1)
    for _ in range(3):
        ed.mover(-1)
    assert ed.cadena()[0]['type'] == 'vapor', 'el vapor no subió al principio'
    assert not any('antes del recorte' in a for a in ed.avisos()), 'el aviso debería desaparecer'
    print(f'cadena con vapor: {ed.resumen()}')

    panel.agrupar.set('tipo')
    panel.calcular()
    root.update_idletasks()
    r = panel.resultado
    assert r is not None, 'no calculó con la corrección de vapor'
    assert r['puntos'].shape == (16, 2)
    print(f'con vapor: {r["n_puntos"]} puntos de eje, grupos {sorted(set(r["grupos"]))}')

    ed.lista.selection_clear(0, 'end')
    ed.lista.selection_set(0)
    ed.quitar()
    assert ed.cadena()[0]['type'] != 'vapor', 'no se quitó el bloque'

    # ---- PCA, gráfico y tablas ----
    panel.calcular()
    root.update_idletasks()
    r = panel.resultado
    n_puntos, n_elipses = puntos_y_elipses(panel.lienzo)
    assert n_puntos == 16, f'{n_puntos} puntos dibujados'
    assert n_elipses == 2, f'{n_elipses} elipses'
    print(f'lienzo: {n_puntos} puntos y {n_elipses} elipses; ejes {r["ejes"]}')
    filas = panel.tabla.get_children()
    assert len(filas) == 1, f'{len(filas)} filas en la tabla de separación'
    a, b, sep, ctrl, lectura = panel.tabla.item(filas[0], 'values')
    print(f'  {a} vs {b}: separación {sep}, control {ctrl} → {lectura}')
    assert lectura and ctrl != 'sin control'

    out = [panel.tabla_out.item(f, 'values') for f in panel.tabla_out.get_children()]
    assert out, 'la tabla de atípicos no dice nada'
    print(f'atípicos con T² y Q: {len(out)} filas; la primera dice «{out[0][-1]}»')

    # ---- LOF ----
    panel.usar_lof.set(True)
    panel.calcular()
    root.update_idletasks()
    out = [panel.tabla_out.item(f, 'values') for f in panel.tabla_out.get_children()]
    print(f'con LOF: {len(out)} filas')
    assert out

    # ---- umbral de absorbancia ----
    panel.amax.set('0.03')
    panel.calcular()
    root.update_idletasks()
    assert any('umbral de absorbancia' in a for a in panel.avisos), f'el umbral no filtró: {panel.avisos}'
    print(f'umbral A máx ≤ 0,03: {[a for a in panel.avisos if "umbral" in a][0]}; '
          f'{panel.aviso.cget("text")}')
    assert panel.resultado is None, 'con un solo espectro no debería haber resultado'
    assert panel.titulo.cget('text') == '', 'el título se quedó con las cifras del cálculo anterior'

    panel.amax.set('0.045')                   # deja fuera unos pocos, no casi todos
    panel.calcular()
    root.update_idletasks()
    assert panel.resultado is not None, 'con el umbral flojo sí debería calcular'
    quedan = len(panel.resultado['claves'])
    assert f'{quedan} espectros' in panel.titulo.cget('text'), panel.titulo.cget('text')
    print(f'umbral A máx ≤ 0,045: quedan {quedan} y el título lo dice')
    panel.amax.set('')

    # ---- excluir y recalcular ----
    panel.excluir.set(True)
    panel.calcular()
    root.update_idletasks()
    print(f'excluyendo: {[a for a in panel.avisos if "exclu" in a] or "no había ninguno que excluir"}')
    panel.excluir.set(False)

    # ---- t-SNE ----
    panel.usar_lof.set(False)
    panel.vista.set('tsne')
    panel.calcular()
    root.update_idletasks()
    r = panel.resultado
    assert r is not None and r['ejes'][0].startswith('t-SNE'), f'ejes {r["ejes"] if r else None}'
    assert 'vecindad' in r['nota'], 'falta la advertencia de t-SNE'
    n_puntos, _ = puntos_y_elipses(panel.lienzo)
    assert n_puntos == 16, f'{n_puntos} puntos en t-SNE'
    print(f't-SNE: {n_puntos} puntos. Nota: {r["nota"][:60]}…')
    panel.vista.set('pca')

    # ---- atípicos dentro de cada grupo ----
    panel.usar_t2.set(False)
    panel.usar_q.set(False)
    panel.usar_gdist.set(True)
    panel.usar_gcorr.set(True)
    panel.min_grupo.set(4)                 # 2711_E_M tiene 4 réplicas por condición
    panel.calcular()
    root.update_idletasks()
    marcados = {panel.tabla_out.item(f, 'values')[0]: panel.tabla_out.item(f, 'values')
                for f in panel.tabla_out.get_children()}
    assert 'ninguno marcado' not in marcados, 'el criterio por grupo no marcó nada'
    for valores in marcados.values():
        # Por nombre de columna: la tabla gana columnas y los números se corren.
        celda = dict(zip(panel.tabla_out['columns'], valores))
        assert celda['gd'] or celda['gc'], f'{celda["hoja"]}: sin z de grupo en la tabla'
        assert 'z dist.' in celda['por'] or 'z corr.' in celda['por'], \
            f'{celda["hoja"]}: marcado por «{celda["por"]}»'
        for celda in valores:
            assert not _re.search(r'\d\.\d', str(celda)), f'punto decimal: {celda!r}'
    for nombre, var in (('α', panel.alpha), ('umbral del LOF', panel.t_lof),
                        ('umbral z', panel.z_grupo)):
        assert ',' in var.get() or var.get().isdigit(), \
            f'el campo «{nombre}» trae «{var.get()}»: con punto decimal, no como lo escribe el usuario'
    assert panel._numero(panel.z_grupo) == 3.5 and panel._numero(panel.alpha) == 0.05
    # Que ninguna celda se corte: medirlo aquí evita tener que mirar la ventana para saberlo.
    import tkinter.font as _tkfont
    fuente = _tkfont.Font(font=('Segoe UI', 10))
    estrechas, apretadas = [], []
    # «Espectro» y «Grupo» traen nombres del laboratorio, que pueden ser de cualquier largo: esos
    # se avisan. Las demás columnas las escribe la aplicación, y ahí sí tiene que caber todo.
    for col in panel.tabla_out['columns']:
        ancho = panel.tabla_out.column(col, 'width')
        for fila in panel.tabla_out.get_children():
            valor = dict(zip(panel.tabla_out['columns'], panel.tabla_out.item(fila, 'values')))[col]
            if fuente.measure(str(valor)) + 12 > ancho:
                (apretadas if col in ('hoja', 'grupo') else estrechas)\
                    .append(f'{col}: «{valor}» no cabe en {ancho} px')
    assert not estrechas, 'columnas que cortan el texto: ' + '; '.join(estrechas[:3])
    print('las columnas de cifras y motivos caben' +
          (f'; nombres largos apretados: {len(apretadas)}' if apretadas else ''))
    print(f'por grupo: {len(marcados)} marcados, con su z en la tabla; '
          f'umbral z «{panel.z_grupo.get()}» se lee como {panel._numero(panel.z_grupo)}')

    # con un mínimo que ningún grupo alcanza, lo dice y no marca
    panel.min_grupo.set(9)
    panel.calcular()
    root.update_idletasks()
    assert any('mínimo de réplicas' in a for a in panel.avisos), f'avisos: {panel.avisos}'
    assert any('sin criterio por grupo' in a for a in panel.avisos), f'avisos: {panel.avisos}'
    filas = [panel.tabla_out.item(f, 'values')[0] for f in panel.tabla_out.get_children()]
    assert filas == ['ninguno marcado'], filas
    print(f'grupos pequeños: {[a for a in panel.avisos if "réplicas" in a][0]}')

    # el campo de agrupar como grupo: junta preparaciones y da otra cosa
    panel.min_grupo.set(4)
    panel.grupo_de.set('el campo de agrupar')
    panel.calcular()
    root.update_idletasks()
    otros = {panel.tabla_out.item(f, 'values')[0] for f in panel.tabla_out.get_children()}
    print(f'con el campo de agrupar: {len(otros)} marcados (por preparación eran {len(marcados)})')
    panel.grupo_de.set('la preparación')
    panel.usar_gdist.set(False)
    panel.usar_gcorr.set(False)
    panel.usar_t2.set(True)
    panel.usar_q.set(True)
    panel.calcular()
    root.update_idletasks()

    # ---- tres dimensiones: caja, giro y vuelta ----
    panel.dims.set('3D')
    panel.calcular()
    root.update_idletasks()
    r = panel.resultado
    assert r['puntos'].shape[1] == 3, f'la proyección trajo {r["puntos"].shape[1]} columnas'
    assert len(r['ejes']) == 3 and r['ejes'][2].startswith('PC3'), f'ejes {r["ejes"]}'
    assert '3D' in panel.titulo.cget('text'), 'el título no dice que está en 3D'

    def dibujo():
        """Los cuadritos de la leyenda también tienen cuatro coordenadas: hay que mirar el tipo."""
        ovalos, aristas = [], []
        for i in panel.lienzo.find_all():
            tipo = panel.lienzo.type(i)
            if tipo == 'oval':
                ovalos.append(panel.lienzo.coords(i))
            elif tipo == 'line':
                aristas.append(panel.lienzo.coords(i))
        return ovalos, aristas

    ovalos, aristas = dibujo()
    assert len(ovalos) == 16, f'{len(ovalos)} puntos en 3D'
    assert len(aristas) == 12, f'{len(aristas)} aristas: la caja tiene 12'
    # los puntos, dentro del lienzo
    ancho, alto = panel.lienzo.winfo_width(), panel.lienzo.winfo_height()
    for x0, y0, x1, y1 in ovalos:
        assert -2 <= x0 and x1 <= ancho + 2 and -2 <= y0 and y1 <= alto + 2, \
            f'punto fuera del lienzo: {(x0, y0, x1, y1)} en {ancho}x{alto}'

    raton = lambda **kw: type('E', (), kw)()
    panel.plano._pulsar(raton(x=60, y=60))
    panel.plano._arrastrar(raton(x=160, y=90))
    root.update_idletasks()
    assert [round(a, 1) for a in panel.angulos] != list(grafico.ANGULO_INICIAL), 'no giró'
    girados, _ = dibujo()
    assert girados != ovalos, 'el dibujo no cambió al girar'
    panel.plano._rueda(raton(delta=120))
    assert panel.zoom > 1.0, 'la rueda no acerca'
    panel.plano.inicio()
    root.update_idletasks()
    assert panel.angulos == list(grafico.ANGULO_INICIAL) and panel.zoom == 1.0, 'el doble clic no repone'
    assert 'Arrastra para girar' in panel.aviso.cget('text'), 'no dice cómo se gira'
    assert 'no se dibujan las elipses' in panel.aviso.cget('text'), 'no avisa de las elipses'
    assert 'no da lo mismo que en 2D' in panel.aviso.cget('text'), \
        'no avisa de que la separación se mide sobre tres componentes'
    print(f'3D: {len(ovalos)} puntos y la caja de 12 aristas; gira, acerca y vuelve a la vista inicial')

    # con menos de cuatro espectros no hay tres ejes que enseñar, y se dice
    panel.amin.set('0.3665')          # deja los 3 espectros de mayor absorbancia
    panel.calcular()
    root.update_idletasks()
    assert panel.resultado is None, 'debería haber abortado'
    assert 'tres dimensiones' in panel.aviso.cget('text'), f'aviso raro: {panel.aviso.cget("text")}'
    assert panel.titulo.cget('text') == '', 'el título debería quedar vacío al no haber resultado'
    print(f'pocos espectros en 3D: {panel.aviso.cget("text")[:76]}…')
    panel.amin.set('')
    panel.dims.set('2D')
    panel.calcular()
    root.update_idletasks()

    # ---- las cifras se escriben como las escribe el usuario: coma decimal ----
    for tabla, nombre in ((panel.tabla, 'separación'), (panel.tabla_out, 'atípicos')):
        for fila in tabla.get_children():
            for celda in tabla.item(fila, 'values'):
                assert not _re.search(r'\d\.\d', str(celda)), \
                    f'punto decimal en la tabla de {nombre}: {celda!r}'
    assert not _re.search(r'\d\.\d', panel.aviso.cget('text')), 'punto decimal en el aviso'
    print('cifras con coma decimal en las dos tablas y en el aviso')

    # ---- UMAP, solo si está y ya compilado: en frío son más de dos minutos ----
    from FTIR_Motor import motor
    hay_umap, estado_umap = motor.umap_listo()
    if hay_umap and estado_umap == 'listo':
        panel.vista.set('umap')
        panel.calcular()
        root.update_idletasks()
        r = panel.resultado
        assert r is not None and r['ejes'][0].startswith('UMAP'), f'ejes {r["ejes"] if r else None}'
        assert 'umap-js' in r['nota'], 'falta el aviso de que no es el UMAP del dashboard'
        n_puntos, _ = puntos_y_elipses(panel.lienzo)
        assert n_puntos == 16, f'{n_puntos} puntos en UMAP'
        print(f'UMAP: {n_puntos} puntos. Nota: {r["nota"][:58]}…')
    else:
        print(f'UMAP: sin probar ({estado_umap}; la primera compilación tarda ~2 min)')
    panel.vista.set('pca')

    # ---- dos portaobjetos a la vez: la app tiene que avisar ----
    cargar(app, '2711_E_N.xlsx')
    root.update()
    panel.archivos.selection_set(0, 'end')
    panel.calcular()
    root.update_idletasks()
    assert any('portaobjetos' in a for a in panel.avisos), f'no avisó de la mezcla: {panel.avisos}'
    print(f'aviso con los dos portaobjetos: {panel.avisos[0]}')

    root.destroy()
    print('OK')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
