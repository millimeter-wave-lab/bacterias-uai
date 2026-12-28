"""Un marco con barra de desplazamiento vertical, para columnas de controles que no caben.

El dashboard deja crecer su panel izquierdo y el navegador lo desplaza solo. En Tkinter hay que
armarlo: un Canvas con un Frame dentro. `Desliz(parent).dentro` es donde van los controles.
"""

import tkinter as tk
from tkinter import ttk

from FTIR_Tema import tema


class Desliz(ttk.Frame):
    def __init__(self, parent, ancho=240):
        super().__init__(parent)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)
        self.lienzo = tk.Canvas(self, highlightthickness=0, width=ancho)
        self.lienzo._tema_propio = True   # su fondo es el del marco, no el de un gráfico
        barra = ttk.Scrollbar(self, orient='vertical', command=self.lienzo.yview)
        self.dentro = ttk.Frame(self.lienzo, padding=(2, 2, 8, 2))
        self._ventana = self.lienzo.create_window((0, 0), window=self.dentro, anchor='nw')
        self.lienzo.configure(yscrollcommand=barra.set)
        self.lienzo.grid(row=0, column=0, sticky='nsew')
        barra.grid(row=0, column=1, sticky='ns')
        self.dentro.bind('<Configure>', self._medir)
        self.lienzo.bind('<Configure>',
                         lambda e: self.lienzo.itemconfigure(self._ventana, width=e.width))
        for widget in (self.lienzo, self.dentro):
            widget.bind('<MouseWheel>', self._rueda)
        self._pintar(tema.colores())
        tema.observar(self._pintar)

    def _pintar(self, c):
        self.lienzo.configure(background=c['fondo'])

    def _medir(self, _evento=None):
        self.lienzo.configure(scrollregion=self.lienzo.bbox('all'))

    def _rueda(self, evento):
        caja = self.lienzo.bbox('all')
        if caja and caja[3] > self.lienzo.winfo_height():
            self.lienzo.yview_scroll(-1 if evento.delta > 0 else 1, 'units')

    def hijos_con_rueda(self):
        """La rueda del ratón sobre un control hijo también desplaza la columna."""
        pendientes = [self.dentro]
        while pendientes:
            w = pendientes.pop()
            pendientes += list(w.winfo_children())
            if not isinstance(w, (ttk.Combobox, ttk.Spinbox)):
                w.bind('<MouseWheel>', self._rueda)
