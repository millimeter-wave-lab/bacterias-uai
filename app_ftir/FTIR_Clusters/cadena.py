"""Editor de la cadena de preprocesamiento: los bloques, en el orden que se quiera.

Mismos bloques y mismo orden que el dashboard, porque los ejecuta el mismo motor (ftir_chain.py).
El orden importa: el bloque de vapor tiene que ir antes del recorte, porque se aprende en 1900-1300 y
3900-3500 cm⁻¹, y la normalización después de la derivada. El editor avisa cuando el orden no cuadra.
"""

import tkinter as tk
from tkinter import ttk

from FTIR_Motor import motor


PREAJUSTES = {
    'D · SG(11,3) 2ª derivada → SNV, 1900–900': [
        {'type': 'sg', 'params': {'window': 11, 'poly': 3, 'deriv': 2}},
        {'type': 'crop', 'params': {'ranges': '1900-900'}},
        {'type': 'norm', 'params': {'method': 'snv'}}],
    'A · SG(15,3) 1ª derivada → SNV, 1700–1600, con vapor': [
        {'type': 'vapor', 'params': {}},
        {'type': 'sg', 'params': {'window': 15, 'poly': 3, 'deriv': 1}},
        {'type': 'crop', 'params': {'ranges': '1700-1600'}},
        {'type': 'norm', 'params': {'method': 'snv'}}],
    'C · SG(11,3) 2ª derivada → MSC, 1800–900, con vapor': [
        {'type': 'vapor', 'params': {}},
        {'type': 'sg', 'params': {'window': 11, 'poly': 3, 'deriv': 2}},
        {'type': 'crop', 'params': {'ranges': '1800-900'}},
        {'type': 'norm', 'params': {'method': 'msc'}}],
    'F · SG(11,3) 2ª derivada → SNV, 1800–1300': [
        {'type': 'sg', 'params': {'window': 11, 'poly': 3, 'deriv': 2}},
        {'type': 'crop', 'params': {'ranges': '1800-1300'}},
        {'type': 'norm', 'params': {'method': 'snv'}}],
    'Crudo · solo recorte 1800–900': [
        {'type': 'crop', 'params': {'ranges': '1800-900'}}],
}

NUEVOS = {
    'corrección de vapor': {'type': 'vapor', 'params': {}},
    'Savitzky-Golay': {'type': 'sg', 'params': {'window': 11, 'poly': 3, 'deriv': 2}},
    'recorte': {'type': 'crop', 'params': {'ranges': '1800-900', 'mode': 'keep'}},
    'línea base': {'type': 'baseline', 'params': {'method': 'linear', 'order': 3}},
    'normalización': {'type': 'norm', 'params': {'method': 'snv'}},
}

ORDEN = ('vapor', 'sg', 'baseline', 'crop', 'norm')     # el de los preajustes del proyecto

PARAMETROS = {
    'sg': [('window', 'Ventana', [5, 7, 9, 11, 15, 21, 25, 31]),
           ('poly', 'Polinomio', [2, 3, 4, 5]),
           ('deriv', 'Derivada', [0, 1, 2])],
    'crop': [('ranges', 'Tramos', ['1800-900', '1900-900', '1800-1300', '1700-1600', '1200-900',
                                   '3050-2800', '1800-1500,1200-900', '4000-400']),
             ('mode', 'Modo', ['keep', 'drop'])],
    'baseline': [('method', 'Método', ['offset', 'linear', 'rubber', 'modpoly']),
                 ('order', 'Orden', [2, 3, 4, 5, 6])],
    'norm': [('method', 'Método', ['snv', 'l2', 'area', 'msc', 'emsc', 'amide1', 'minmax'])],
}


class Editor(ttk.Frame):
    """Lista de bloques con sus parámetros. Llama a `al_cambiar` cada vez que la cadena cambia."""

    def __init__(self, parent, al_cambiar=None):
        super().__init__(parent)
        self.al_cambiar = al_cambiar or (lambda: None)
        self.pasos = [dict(b, params=dict(b['params'])) for b in PREAJUSTES[list(PREAJUSTES)[0]]]
        self.columnconfigure(0, weight=1)

        self.preajuste = tk.StringVar(value=list(PREAJUSTES)[0])
        combo = ttk.Combobox(self, textvariable=self.preajuste, state='readonly',
                             values=[*PREAJUSTES, 'a mano'], width=24)
        combo.grid(row=0, column=0, columnspan=2, sticky='ew', pady=(0, 6))
        combo.bind('<<ComboboxSelected>>', self.cargar_preajuste)

        self.lista = tk.Listbox(self, height=6, exportselection=False, activestyle='none',
                                highlightthickness=1)
        self.lista.grid(row=1, column=0, sticky='nsew')
        self.lista.bind('<<ListboxSelect>>', lambda _e: self.mostrar_parametros())
        self.rowconfigure(1, weight=1)

        botones = ttk.Frame(self)
        botones.grid(row=1, column=1, sticky='ns', padx=(4, 0))
        for i, (texto, accion) in enumerate((('▲', lambda: self.mover(-1)), ('▼', lambda: self.mover(1)),
                                             ('＋', self.anadir), ('－', self.quitar),
                                             ('⦸', self.alternar))):
            ttk.Button(botones, text=texto, width=3, command=accion).grid(row=i, column=0, pady=1)

        self.nuevo = tk.StringVar(value=list(NUEVOS)[1])
        ttk.Combobox(self, textvariable=self.nuevo, state='readonly', values=list(NUEVOS), width=24)\
            .grid(row=2, column=0, columnspan=2, sticky='ew', pady=(6, 0))
        fila = ttk.Frame(self)
        fila.grid(row=5, column=0, columnspan=2, sticky='ew', pady=(6, 0))
        ttk.Button(fila, text='Orden recomendado', command=self.ordenar).pack(side='left')
        ttk.Button(fila, text='Vaciar', command=self.vaciar).pack(side='left', padx=(6, 0))

        self.marco = ttk.LabelFrame(self, text='Parámetros', padding=(8, 4, 8, 8))
        self.marco.grid(row=3, column=0, columnspan=2, sticky='ew', pady=(8, 0))
        self.marco.columnconfigure(1, weight=1)
        self.widgets = []

        self.nota = ttk.Label(self, text='', style='Sub.TLabel', wraplength=230, justify='left')
        self.nota.grid(row=4, column=0, columnspan=2, sticky='ew', pady=(6, 0))

        self.refrescar(0)

    # ---------- la lista ----------

    def refrescar(self, elegido=None):
        if elegido is None:
            sel = self.lista.curselection()
            elegido = sel[0] if sel else 0
        self.lista.delete(0, 'end')
        for i, b in enumerate(self.pasos, start=1):
            marca = '' if b.get('enabled', True) else '⦸ '
            self.lista.insert('end', f'{marca}{i}. {motor.describir(b)}')
        if self.pasos:
            elegido = min(elegido, len(self.pasos) - 1)
            self.lista.selection_set(elegido)
        self.mostrar_parametros()
        self.nota.configure(text=' · '.join(self.avisos()))
        self.al_cambiar()

    def avisos(self):
        tipos = [b['type'] for b in self.pasos]
        fuera = []
        if 'vapor' in tipos and 'crop' in tipos and tipos.index('vapor') > tipos.index('crop'):
            fuera.append('el vapor tiene que ir antes del recorte: se aprende en bandas que el recorte quita')
        if 'norm' in tipos and 'sg' in tipos and tipos.index('norm') < tipos.index('sg'):
            fuera.append('normalizar antes de derivar no es lo que hacen los análisis del proyecto')
        if 'crop' not in tipos:
            fuera.append('sin recorte entran los 1869 puntos, incluido el ruido de 4000-2000')
        return fuera

    def cargar_preajuste(self, _evento=None):
        nombre = self.preajuste.get()
        if nombre in PREAJUSTES:
            self.pasos = [dict(b, params=dict(b['params'])) for b in PREAJUSTES[nombre]]
            self.refrescar(0)

    def a_mano(self):
        self.preajuste.set('a mano')

    def mover(self, paso):
        sel = self.lista.curselection()
        if not sel:
            return
        i = sel[0]
        j = i + paso
        if 0 <= j < len(self.pasos):
            self.pasos[i], self.pasos[j] = self.pasos[j], self.pasos[i]
            self.a_mano()
            self.refrescar(j)

    def anadir(self):
        plantilla = NUEVOS[self.nuevo.get()]
        self.pasos.append(dict(plantilla, params=dict(plantilla['params'])))
        self.a_mano()
        self.refrescar(len(self.pasos) - 1)

    def alternar(self):
        """Apaga o enciende el bloque elegido sin perderlo, como la casilla de cada bloque allá."""
        sel = self.lista.curselection()
        if not sel:
            return
        b = self.pasos[sel[0]]
        b['enabled'] = not b.get('enabled', True)
        self.a_mano()
        self.refrescar(sel[0])

    def ordenar(self):
        """Vapor, derivada, línea base, recorte y normalización: el orden de los preajustes."""
        self.pasos.sort(key=lambda b: ORDEN.index(b['type']) if b['type'] in ORDEN else len(ORDEN))
        self.a_mano()
        self.refrescar(0)

    def vaciar(self):
        """Deja solo el recorte: sin ningún bloque entrarían los 1869 puntos crudos."""
        self.pasos = [dict(NUEVOS['recorte'], params=dict(NUEVOS['recorte']['params']))]
        self.a_mano()
        self.refrescar(0)

    def quitar(self):
        sel = self.lista.curselection()
        if sel and len(self.pasos) > 1:
            self.pasos.pop(sel[0])
            self.a_mano()
            self.refrescar(max(0, sel[0] - 1))

    # ---------- parámetros del bloque elegido ----------

    def mostrar_parametros(self):
        for w in self.widgets:
            w.destroy()
        self.widgets = []
        sel = self.lista.curselection()
        if not sel:
            return
        b = self.pasos[sel[0]]
        campos = PARAMETROS.get(b['type'], [])
        if not campos:
            w = ttk.Label(self.marco, text='Este bloque no tiene parámetros.', style='Sub.TLabel')
            w.grid(row=0, column=0, columnspan=2, sticky='w')
            self.widgets = [w]
            return
        for fila, (clave, etiqueta, valores) in enumerate(campos):
            lab = ttk.Label(self.marco, text=etiqueta)
            lab.grid(row=fila, column=0, sticky='w', pady=2)
            var = tk.StringVar(value=str(b['params'].get(clave, valores[0])))
            combo = ttk.Combobox(self.marco, textvariable=var, values=[str(v) for v in valores], width=14)
            combo.grid(row=fila, column=1, sticky='ew', pady=2)
            combo.bind('<<ComboboxSelected>>', lambda _e, c=clave, v=var, t=valores: self.guardar(c, v, t))
            combo.bind('<Return>', lambda _e, c=clave, v=var, t=valores: self.guardar(c, v, t))
            combo.bind('<FocusOut>', lambda _e, c=clave, v=var, t=valores: self.guardar(c, v, t))
            self.widgets += [lab, combo]

    def guardar(self, clave, var, valores):
        sel = self.lista.curselection()
        if not sel:
            return
        bruto = var.get().strip()
        if isinstance(valores[0], int):
            try:
                valor = int(bruto)
            except ValueError:
                return
        else:
            valor = bruto
        if self.pasos[sel[0]]['params'].get(clave) == valor:
            return
        self.pasos[sel[0]]['params'][clave] = valor
        self.a_mano()
        self.refrescar(sel[0])

    def cadena(self):
        """Solo los bloques encendidos: los apagados siguen en la lista pero no se aplican."""
        return [dict(b, params=dict(b['params'])) for b in self.pasos if b.get('enabled', True)]

    def resumen(self):
        activos = [motor.describir(b) for b in self.pasos if b.get('enabled', True)]
        apagados = sum(1 for b in self.pasos if not b.get('enabled', True))
        texto = ' → '.join(activos) or 'sin preprocesamiento'
        return texto + (f' (+{apagados} apagado{"s" if apagados != 1 else ""})' if apagados else '')
