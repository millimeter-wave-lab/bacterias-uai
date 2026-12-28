"""Comprueba lo que rodea al gráfico: filtros por categoría, las pestañas de salida y la memoria.

Cada pestaña se abre antes de medirla, porque Tkinter no le da tamaño a lo que no está a la vista y
sin tamaño no se dibuja nada.
"""

import csv
import json
import shutil
import sys
import tempfile
import tkinter as tk
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding='utf-8')

from FTIR_Centro.app import Centro                    # noqa: E402
from FTIR_Centro import sesion                        # noqa: E402
from FTIR_Clusters.filtros import HOJA                # noqa: E402
from FTIR_Datos import planillas                      # noqa: E402
from FTIR_Tema import tema                            # noqa: E402


def tipos(lienzo, tipo):
    return [i for i in lienzo.find_all() if lienzo.type(i) == tipo]


def abrir_todas(panel, root):
    for i in range(panel.salidas.index('end')):
        panel.salidas.select(i)
        root.update()


def main():
    trabajo = Path(tempfile.mkdtemp(prefix='ftir_paneles_'))
    root = tk.Tk()
    root.attributes('-alpha', 0.0)
    app = Centro(root, trabajo)
    lista, _carpeta = planillas.listar()
    abiertas = []
    for nombre in ('2711_E_M.xlsx', '1811.xlsx'):
        p = next((q for q in lista if q.ruta.name == nombre), None)
        if p is None:
            print(f'SIN COMPROBAR: falta {nombre}')
            return 0
        app.almacen.poner(p.nombre, planillas.abrir(p))
        abiertas.append(p.nombre)
    app.tabs.select(1)
    root.update()
    panel = app.clusters
    panel.calcular()
    abrir_todas(panel, root)
    total = len(panel.resultado['claves'])
    print(f'{" y ".join(abiertas)}: {total} espectros')

    # ---- filtros por categoría ----
    campos = sorted({c for c, _v in panel.filtros.vars})
    for esperado in ('archivo', 'fecha', 'tipo', 'portaobjetos'):
        assert esperado in campos, f'falta el filtro de {esperado}; hay {campos}'
    por_tipo = {}
    for clave in app.almacen.datos:
        t = app.almacen.valor(clave, 'tipo')
        por_tipo[t] = por_tipo.get(t, 0) + 1
    blancos = por_tipo.get('Blanco', 0)
    assert blancos, f'esperaba blancos en estas planillas: {por_tipo}'
    for (campo, valor), var in panel.filtros.vars.items():
        if campo == 'tipo' and valor == 'Blanco':
            var.set(False)
    panel.filtros._cambio()
    panel.calcular()
    root.update()
    assert len(panel.resultado['claves']) == total - blancos, \
        f'{len(panel.resultado["claves"])} tras quitar {blancos} blancos de {total}'
    assert 'Blanco' not in panel.resultado['grupos'], 'siguen los blancos'
    assert 'fuera Blanco' in panel.filtros.resumen(), panel.filtros.resumen()
    assert any('fuera Blanco' in a for a in panel.avisos), panel.avisos
    print(f'filtros: {campos}; quitar «Blanco» deja {len(panel.resultado["claves"])} de {total} '
          f'y el gráfico lo dice')
    panel.filtros.restaurar({})
    panel.calcular()
    root.update()
    assert len(panel.resultado['claves']) == total, 'no volvieron los blancos'

    # ---- filtrar espectro a espectro, que es lo único que hay sin inventario ----
    hojas = sorted({k[1] for k in app.almacen.datos})
    assert HOJA in panel.filtros._valores(), 'no se ofrece elegir espectro por espectro'
    for h in hojas[:4]:
        panel.filtros.vars[(HOJA, h)].set(False)
    panel.filtros._cambio()
    panel.calcular()
    root.update()
    assert len(panel.resultado['claves']) == total - 4, len(panel.resultado['claves'])
    assert 'espectros elegidos a mano fuera' in panel.filtros.resumen(), panel.filtros.resumen()
    panel.filtros.restaurar({})
    panel.calcular()
    root.update()
    assert len(panel.resultado['claves']) == total
    print(f'filtro por espectro: apagar 4 de {len(hojas)} deja {total - 4}')

    # ---- los lienzos siguen al tema; en oscuro no pueden quedarse en blanco ----
    lienzos = {'gráfico': panel.lienzo, 'espectros': panel.v_espectros.lienzo,
               'scree': panel.v_pca.scree, 'cargas': panel.v_pca.cargas,
               'atípicos': panel.out_lienzo, 'histograma': panel.hist,
               'datos': app.datos.lienzo}
    for modo in ('oscuro', 'calido'):
        tema.aplicar(root, modo)
        root.update()
        esperado = tema.colores()['superficie']
        malos = {n: w.cget('background') for n, w in lienzos.items()
                 if str(w.cget('background')).lower() != esperado.lower()}
        assert not malos, f'con el tema {modo} ({esperado}) quedaron en otro color: {malos}'
    print('los 7 lienzos toman el color del tema, en oscuro y en claro')

    # ---- pestaña Espectros: todos y media por grupo ----
    panel.salidas.select(1)
    root.update()
    curvas = len(tipos(panel.v_espectros.lienzo, 'line'))
    panel.v_espectros.modo.set('media por grupo')
    panel.v_espectros.dibujar()
    root.update()
    medias = len(tipos(panel.v_espectros.lienzo, 'line'))
    assert curvas > medias, f'«todos» dibuja {curvas} y «media» {medias}: deberían ser menos'
    assert medias >= len(set(panel.resultado['grupos'])), 'faltan curvas medias'
    panel.v_espectros.modo.set('todos')
    panel.v_espectros.dibujar()
    print(f'espectros: {curvas} curvas con todos, {medias} con la media por grupo')

    # ---- pestaña PCA ----
    panel.salidas.select(2)
    root.update()
    assert len(tipos(panel.v_pca.scree, 'rectangle')) > 5, 'el scree no tiene barras'
    assert len(tipos(panel.v_pca.cargas, 'line')) >= 2, 'no hay curva de cargas'
    componentes = list(panel.v_pca.cual.cget('values'))
    assert componentes[0] == 'PC1' and len(componentes) > 2, componentes
    panel.v_pca.cual.set(componentes[2])
    panel.v_pca._cargas()
    root.update()
    assert any('PC3' in panel.v_pca.cargas.itemcget(i, 'text')
               for i in tipos(panel.v_pca.cargas, 'text')), 'el eje no dice de qué componente son'
    panel.vista.set('tsne')
    panel.calcular()
    root.update()
    assert 'PCA de los mismos espectros' in panel.v_pca.aviso.cget('text'), \
        panel.v_pca.aviso.cget('text')
    panel.vista.set('pca')
    panel.calcular()
    root.update()
    assert panel.v_pca.aviso.cget('text') == '', 'con PCA no hace falta aclarar nada'
    print(f'PCA: scree con barras, cargas de {len(componentes)} componentes y aviso cuando es t-SNE')

    # ---- pestaña Diagnóstico ----
    panel.salidas.select(4)
    root.update()
    filas = [panel.v_diag.tabla.item(f, 'values') for f in panel.v_diag.tabla.get_children()]
    assert len(filas) >= 2, f'diagnóstico con {len(filas)} filas'
    variables = [f[0] for f in filas]
    assert 'fecha' in variables or 'archivo' in variables, \
        f'el diagnóstico debería incluir la fecha o el archivo: {variables}'
    valores = [float(f[1].replace(',', '.')) for f in filas]
    assert valores == sorted(valores, reverse=True), 'las variables no están de mayor a menor'
    assert all(-1.001 <= v <= 1.001 for v in valores), valores
    assert 'espectros' in panel.v_diag.pie.cget('text')
    print(f'diagnóstico: {len(filas)} variables, la que más agrupa es «{variables[0]}» '
          f'({filas[0][1]})')

    # ---- pestaña Tabla y exportar ----
    panel.salidas.select(5)
    root.update()
    assert len(panel.v_tabla.tabla.get_children()) == len(panel.resultado['claves'])
    assert 'hoja' in panel.v_tabla.columnas and 'grupo' in panel.v_tabla.columnas
    assert any(c.startswith('PC') for c in panel.v_tabla.columnas), panel.v_tabla.columnas
    destino = trabajo/'tabla.csv'
    n = panel.v_tabla.exportar(destino)
    with open(destino, encoding='utf-8-sig', newline='') as f:
        leidas = list(csv.reader(f, delimiter=';'))
    assert n == len(panel.resultado['claves']) and len(leidas) == n + 1, f'{n} filas, {len(leidas)}'
    assert leidas[0] == panel.v_tabla.columnas, 'la cabecera del CSV no son las columnas'
    print(f'tabla: {n} filas y {len(panel.v_tabla.columnas)} columnas, y el CSV sale igual')

    # ---- atípicos: previsualizar y criterios de calidad ----
    panel.usar_t2.set(False)
    panel.usar_q.set(False)
    panel.usar_amax.set(True)
    panel.t_amax.set('0,2')
    panel.previsualizar()
    root.update()
    assert panel.salidas.index(panel.salidas.select()) == 3, 'previsualizar no abre los atípicos'
    marcados = panel.resultado['marcas']
    assert marcados, 'con A máx > 0,2 debería marcar algo en estas planillas'
    assert all('A máx' in v for v in marcados.values()), marcados
    assert len(tipos(panel.out_lienzo, 'oval')) == len(panel.resultado['claves']), \
        'el gráfico T² contra Q no tiene un punto por espectro'
    panel.usar_amax.set(False)
    panel.usar_t2.set(True)
    panel.usar_q.set(True)
    panel.k_auto.set(True)
    panel.calcular()
    root.update()
    print(f'atípicos: previsualizar marcó {len(marcados)} por A máx; con k automático y T²/Q marca '
          f'{len(panel.resultado["marcas"])}')

    # ---- descartar y repetir ----
    panel.accion.set('descartar')
    panel.calcular()
    root.update()
    assert any('descartado' in a for a in panel.avisos), panel.avisos
    assert len(panel.resultado['claves']) < total, 'no descartó nada'
    panel.accion.set('no descartar')
    panel.calcular()
    root.update()
    assert panel.resultado['marcas'] == {}, 'con «no descartar» no debería marcar'
    assert len(panel.resultado['claves']) == total, 'no volvieron los descartados'
    panel.accion.set('marcar')
    print('la acción «descartar» quita y recalcula, y «no descartar» deja todo dentro')

    # ---- metadatos por CSV ----
    clave = sorted(app.almacen.datos)[0]
    meta = trabajo/'meta.csv'
    meta.write_text('archivo;hoja;tratamiento\n'
                    f'{clave[0]};{clave[1]};lavado\n'
                    'noexiste;tampoco;x\n', encoding='utf-8')
    aplicadas, avisos = app.almacen.cargar_metadatos(meta)
    assert aplicadas == 1 and app.almacen.valor(clave, 'tratamiento') == 'lavado'
    assert avisos and 'no está cargado' in avisos[0], avisos
    print(f'metadatos: 1 fila aplicada y avisa de la que no calza ({avisos[0]})')

    # ---- ajustes: guardar y volver a cargar ----
    panel.vista.set('umap')
    panel.eje_y.set('PC4')
    panel.forma_por.set('portaobjetos')
    panel.opacidad.set(0.4)
    panel.min_dist.set('0,25')
    panel.usar_ruido.set(True)
    ajustes = trabajo/'ajustes.json'
    ajustes.write_text(json.dumps(panel.estado(), ensure_ascii=False), encoding='utf-8')
    panel.vista.set('pca')
    panel.eje_y.set('PC2')
    panel.forma_por.set('(ninguno)')
    panel.opacidad.set(0.9)
    panel.min_dist.set('0,1')
    panel.usar_ruido.set(False)
    panel.restaurar(json.loads(ajustes.read_text(encoding='utf-8')))
    root.update()
    assert (panel.vista.get(), panel.eje_y.get(), panel.forma_por.get()) == \
        ('umap', 'PC4', 'portaobjetos'), (panel.vista.get(), panel.eje_y.get(), panel.forma_por.get())
    assert abs(panel.opacidad.get() - 0.4) < 1e-6 and panel.usar_ruido.get()
    assert panel._numero(panel.min_dist) == 0.25, panel.min_dist.get()
    fichas, cfg = sesion.leer(ajustes)
    assert fichas == [] and cfg.get('method') == 'umap', 'unos ajustes no traen espectros'
    print('los ajustes se guardan y se reponen, y se abren como «ajustes» y no como sesión')

    # ---- lo que estaba abierto vuelve al entrar ----
    panel.vista.set('tsne')
    app.cerrar()
    guardado = json.loads((trabajo/'ultima_sesion.json').read_text(encoding='utf-8'))
    assert guardado['kind'] == 'ftir-auto' and sorted(guardado['planillas']) == sorted(abiertas)
    peso = (trabajo/'ultima_sesion.json').stat().st_size
    assert peso < 200_000, f'la memoria pesa {peso} bytes: no debería traer los espectros'

    root2 = tk.Tk()
    root2.attributes('-alpha', 0.0)
    app2 = Centro(root2, trabajo)
    cuantas = app2.recuperar()
    root2.update()
    assert cuantas == len(abiertas), f'recuperó {cuantas} de {len(abiertas)}'
    assert len(app2.almacen.datos) == len(app.almacen.datos) if app.almacen.datos else True
    assert app2.clusters.vista.get() == 'tsne', app2.clusters.vista.get()
    assert 'Recuperado de la última vez' in app2.datos.estado.cget('text')
    print(f'al volver a entrar: {cuantas} planillas, {len(app2.almacen.datos)} espectros y los '
          f'ajustes de antes ({peso} bytes guardados)')
    app2.recordar.set(False)
    root2.destroy()
    try:
        root.destroy()
    except tk.TclError:
        pass
    shutil.rmtree(trabajo, ignore_errors=True)
    print('OK')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
