"""Comprueba la pestaña Análisis: que mida bien y que se niegue a informar lo que no puede.

Las dos cosas que tienen que salir bien son distintas. Con 2511 (4 preparaciones por clase) el
escenario es evaluable y la cifra tiene que ser la publicada. Con 0810 (1 blanco contra 5) no lo es,
y entonces lo correcto es NO dar un p, por bonita que sea la separación.

Uso (desde app_ftir):  ..\\.venv\\Scripts\\python -B pruebas\\prueba_analisis.py
"""

from pathlib import Path
import sys
import tkinter as tk

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from FTIR_Centro.app import Centro
from FTIR_Datos import planillas


def cargar(app, nombre):
    lista, _ = planillas.listar()
    p = next(x for x in lista if x.ruta.name == nombre)
    app.almacen.poner(p.nombre, planillas.abrir(p))


def texto(panel):
    return panel.informe.get('1.0', 'end')


def main():
    root = tk.Tk()
    root.attributes('-alpha', 0.0)
    app = Centro(root, Path(__file__).resolve().parent/'.trabajo')
    panel = app.analisis
    app.tabs.select(2)
    root.update()

    cargar(app, '2511.xlsx')
    root.update()
    print(f'almacén: {len(app.almacen)} espectros')

    # ---- escenario evaluable: ST contra EC, MirrIR, BPW, 25-11 ----
    panel.clase_a.set('Salmonella (ST)')
    panel.clase_b.set('E. coli (EC)')
    panel.portaobjetos.set('MIRRIR')
    panel.medio.set('BPW')
    panel.fecha.set('2026-11-25')
    panel.analizar()
    root.update_idletasks()
    r = panel.resultado
    assert r is not None, 'no analizó'
    print(f'veredicto: {panel.veredicto.cget("text")}')
    assert r['n_espectros'] == 80, f'{r["n_espectros"]} espectros'
    assert len(r['preparaciones']) == 8, f'{len(r["preparaciones"])} preparaciones'
    assert abs(r['silueta'] - 0.0020293123759574034) < 1e-6, f'silueta {r["silueta"]}'
    assert abs(r['p_min'] - 0.02857142857142856) < 1e-6, f'p mínimo {r["p_min"]}'
    assert r['evaluable'] and r['p_exacto']
    print(f'  silueta {r["silueta"]:.6f} (publicada 0,002029) · p {r["p"]:.3f} exacto sobre '
          f'{r["n_usadas"]} asignaciones · p mínimo {r["p_min"]:.4f}')
    cuerpo = texto(panel)
    for trozo in ('80 espectros en 8 preparaciones', 'permutando las etiquetas entre preparaciones',
                  'Dejando fuera una preparación entera'):
        assert trozo in cuerpo, f'falta «{trozo}» en el informe'
    assert 'no se separan de forma demostrable' in panel.veredicto.cget('text')
    assert 'no es «son iguales»' in cuerpo, 'falta la salvedad de que no probar no es igualar'
    filas = panel.tabla.get_children()
    assert len(filas) == 8, f'{len(filas)} filas de preparaciones'
    print(f'  tabla: {len(filas)} preparaciones; la primera es {panel.tabla.item(filas[0], "values")[0]}')
    assert len(panel.filas_csv) == 1 and panel.filas_csv[0]['evaluable'] == 'sí'

    # ---- no evaluable: 1 blanco contra 5 preparaciones de ST ----
    cargar(app, '0810.xlsx')
    root.update()
    panel.clase_a.set('Blanco')
    panel.clase_b.set('Salmonella (ST)')
    panel.portaobjetos.set('MIRRIR')
    panel.medio.set('SF')
    panel.fecha.set('2026-10-08')
    panel.analizar()
    root.update_idletasks()
    r = panel.resultado
    cuerpo = texto(panel)
    print(f'veredicto: {panel.veredicto.cget("text")}')
    assert r is not None and not r['evaluable'], 'debería declararse no evaluable'
    assert abs(r['p_min'] - 1/6) < 1e-6, f'p mínimo {r["p_min"]}'
    assert 'NO ES EVALUABLE' in cuerpo
    assert 'No informo ningún p' in cuerpo
    assert panel.filas_csv[0]['p'] == '', 'no debe haber p en el CSV de un escenario no evaluable'
    assert 'más preparaciones' in cuerpo, 'debería decir qué haría falta'
    print(f'  p mínimo {r["p_min"]:.3f}; silueta solo descriptiva {r["silueta"]:.3f}; sin p en el CSV')

    # ---- las reglas: no se puede pedir mezclar portaobjetos ----
    valores = panel.combos['Portaobjetos'].cget('values')
    assert all('todo' not in str(v).lower() for v in valores), f'ofrece mezclar portaobjetos: {valores}'
    assert all('todo' not in str(v).lower() for v in panel.combos['Medio'].cget('values'))
    print(f'portaobjetos que ofrece: {list(valores)} (ninguna opción de mezclarlos)')

    # ---- cada fecha por separado ----
    panel.fecha.set('(cada fecha por separado)')
    panel.clase_a.set('Salmonella (ST)')
    panel.clase_b.set('E. coli (EC)')
    panel.medio.set('BPW')
    panel.analizar()
    root.update_idletasks()
    print(f'por fecha: {len(panel.filas_csv)} fila(s) en la tabla · {panel.veredicto.cget("text")[:70]}')
    assert len(panel.filas_csv) >= 1

    import re as _re
    cuerpo_final = panel.informe.get('1.0', 'end')
    assert not _re.search(r'\d\.\d', cuerpo_final), 'punto decimal en el informe'
    for fila in panel.tabla.get_children():
        for celda in panel.tabla.item(fila, 'values'):
            assert not _re.search(r'\d\.\d', str(celda)), f'punto decimal en la tabla: {celda!r}'
    print('cifras con coma decimal en el informe y en la tabla')

    root.destroy()
    print('OK')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
