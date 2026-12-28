"""Prueba de humo sin mirar la pantalla: abre una planilla, dibuja y comprueba lo que quedó en el lienzo.

Uso (desde app_ftir):  ..\\.venv\\Scripts\\python -B pruebas\\prueba_humo.py [planilla.xlsx]
Falla con AssertionError si algo no calza. No escribe nada.
"""

import sys
import time
import tkinter as tk
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from FTIR_Centro.app import Centro
from FTIR_Datos import planillas


def esperar(root, condicion, segundos=180):
    limite = time.time() + segundos
    while time.time() < limite:
        root.update()
        if condicion():
            return True
        time.sleep(0.05)
    return False


def main():
    pedida = sys.argv[1] if len(sys.argv) > 1 else '2711_E_M.xlsx'
    root = tk.Tk()
    # Invisible pero con geometría real: con withdraw(), Tk deja los lienzos en 1x1 y no dibuja nada.
    root.attributes('-alpha', 0.0)
    app = Centro(root, Path(__file__).resolve().parent/'.trabajo')
    panel = app.datos

    assert panel.lista, 'no se encontró ninguna planilla'
    elegida = next((p for p in panel.lista if p.ruta.name == pedida), panel.lista[0])
    print(f'planilla: {elegida.ruta.name}')

    panel.tabla.selection_set(elegida.nombre)
    panel.elegir_planilla()
    assert esperar(root, lambda: not panel.busy), 'la lectura no terminó a tiempo'
    assert panel.espectros, 'la planilla no devolvió espectros'
    print(f'espectros: {len(panel.espectros)}; hojas sin datos: {elegida.vacias}')

    ejes = {len(x) for x, _ in panel.espectros.values()}
    assert ejes == {planillas.EJE_N}, f'eje inesperado: {ejes}'
    assert planillas.mismo_eje(panel.espectros), 'las hojas no comparten eje'

    # El lienzo necesita tamaño real para dibujar; la ventana es invisible, no está retirada.
    panel.lienzo.configure(width=900, height=360)
    root.update()
    panel.hojas.selection_clear(0, 'end')
    panel.hojas.selection_set(0, min(2, len(elegida.hojas) - 1))
    panel.dibujar()
    root.update_idletasks()

    lineas = [i for i in panel.lienzo.find_all() if panel.lienzo.type(i) == 'line']
    textos = [i for i in panel.lienzo.find_all() if panel.lienzo.type(i) == 'text']
    curvas = [i for i in lineas if len(panel.lienzo.coords(i)) > 200]
    assert len(curvas) == len(panel.seleccion()), f'{len(curvas)} curvas para {len(panel.seleccion())} espectros'
    assert len(textos) >= 6, f'faltan rótulos en los ejes: {len(textos)}'
    for i in curvas:
        assert len(panel.lienzo.coords(i)) == 2*planillas.EJE_N, 'una curva no trae todos los puntos'
    print(f'lienzo: {len(curvas)} curvas de {planillas.EJE_N} puntos, {len(textos)} rótulos')

    assert 'un solo espectro' in panel.ficha.cget('text'), 'con varios elegidos debería pedir uno solo'

    panel.hojas.selection_clear(0, 'end')
    panel.hojas.selection_set(0)
    panel.dibujar()
    root.update_idletasks()
    ficha = panel.ficha.cget('text')
    assert elegida.hojas[0] in ficha, f'ficha inesperada: {ficha!r}'
    print(f'ficha: {ficha.splitlines()[0][:90]}')

    panel.hojas.selection_clear(0, 'end')
    panel.dibujar()
    root.update_idletasks()
    assert not [i for i in panel.lienzo.find_all() if len(panel.lienzo.coords(i)) > 200], 'quedaron curvas dibujadas'

    root.destroy()
    print('OK')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
