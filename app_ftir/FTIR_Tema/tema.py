"""Tema visual compartido del app FTIR.

Dos paletas (Campo cálido y Oscuro), los estilos ttk que las usan y un ícono
sol/luna para alternarlas. La elección se guarda en una carpeta de trabajo.
"""

import json
import math
import os
from pathlib import Path
import tkinter as tk
from tkinter import ttk
import traceback


CALIDO, OSCURO = 'calido', 'oscuro'
NOMBRES = {CALIDO: 'Campo cálido', OSCURO: 'Oscuro'}
FUENTE = 'Segoe UI'

PALETAS = {
    CALIDO: {
        'fondo': '#F7F4EE', 'superficie': '#FFFDF9', 'tinta': '#2B2A28', 'tenue': '#615B52',
        'linea': '#D6CDBB', 'rejilla': '#EDE7DB', 'hover': '#EDE7DA',
        'acento': '#3A4F9A', 'acento_hover': '#2D3E7B', 'sobre_acento': '#FFFFFF',
        'seleccion': '#DCE2F5', 'asa': '#CFC6B4', 'asa_hover': '#B9AF9B',
        'desactivado_fg': '#8A8377', 'desactivado_bg': '#ECE7DC',
        'serie_d': '#0E7C86', 'serie_e': '#3B5BDB',
        'serie_a': '#B45F06', 'serie_b': '#1B7F5C', 'serie_c': '#8E2A9B',
        't_serie_a': '#7A4504', 't_serie_b': '#0E5640', 't_serie_c': '#5E1A68',
        'categorias': ('#1B7F5C', '#B45F06', '#3B5BDB', '#8E2A9B', '#586C82', '#0E7C86'),
    },
    OSCURO: {
        'fondo': '#0F1A22', 'superficie': '#16232D', 'tinta': '#E6EDF2', 'tenue': '#9FB1BE',
        'linea': '#2D4152', 'rejilla': '#1F2E3A', 'hover': '#1E2F3B',
        'acento': '#2E9AA6', 'acento_hover': '#3CC4CF', 'sobre_acento': '#04161C',
        'seleccion': '#1F4F5C', 'asa': '#38505F', 'asa_hover': '#4B6779',
        'desactivado_fg': '#6F8493', 'desactivado_bg': '#142029',
        'serie_d': '#3CC4CF', 'serie_e': '#8BA3FF',
        'serie_a': '#F0A23A', 'serie_b': '#3FC58F', 'serie_c': '#C98BE0',
        't_serie_a': '#FFD08A', 't_serie_b': '#9BE5C4', 't_serie_c': '#E6C4F2',
        'categorias': ('#3FC58F', '#F0A23A', '#8BA3FF', '#C98BE0', '#9FB1BE', '#3CC4CF'),
    },
}

_estado = {'nombre': CALIDO, 'ruta': None}
_observadores = []


def configurar(ruta=None):
    """Define dónde se guarda la preferencia y la carga."""
    base = os.getenv('LOCALAPPDATA') or Path.home()
    _estado['ruta'] = Path(ruta) if ruta else Path(base)/'FTIR'/'App'/'tema.json'
    try:
        nombre = json.loads(_estado['ruta'].read_text(encoding='utf-8')).get('tema')
    except (OSError, ValueError, AttributeError):
        nombre = None
    _estado['nombre'] = nombre if nombre in PALETAS else CALIDO


def guardar():
    ruta = _estado['ruta']
    if ruta is None:
        return
    try:
        ruta.parent.mkdir(parents=True, exist_ok=True)
        temporal = ruta.with_suffix('.tmp')
        temporal.write_text(json.dumps({'tema': _estado['nombre']}), encoding='utf-8')
        temporal.replace(ruta)
    except OSError:
        pass


def nombre():
    return _estado['nombre']


def colores():
    return PALETAS[_estado['nombre']]


def observar(funcion):
    """Registra una función que recibe la paleta cada vez que cambia el tema."""
    _observadores.append(funcion)


def asegurar(root):
    """Aplica el tema guardado si la ventana aún no lo tiene."""
    if not getattr(root, '_ftir_tema', False):
        if _estado['ruta'] is None:
            configurar()
        aplicar(root)


def alternar(root):
    aplicar(root, OSCURO if _estado['nombre'] == CALIDO else CALIDO)
    guardar()


def aplicar(root, elegido=None):
    if elegido in PALETAS:
        _estado['nombre'] = elegido
    c = colores()
    estilo = ttk.Style(root)
    if 'clam' in estilo.theme_names():
        estilo.theme_use('clam')
    root.configure(background=c['fondo'])
    root._ftir_tema = True
    _estilos(estilo, c)
    _opciones(root, c)
    _recolorear(root, c)
    for funcion in list(_observadores):
        try:
            funcion(c)
        except tk.TclError:
            pass
        except Exception:
            traceback.print_exc()


def _estilos(e, c):
    fondo, sup, tinta, tenue, linea = c['fondo'], c['superficie'], c['tinta'], c['tenue'], c['linea']
    off_fg, off_bg = c['desactivado_fg'], c['desactivado_bg']
    e.configure('.', background=fondo, foreground=tinta, fieldbackground=sup, troughcolor=c['rejilla'],
                bordercolor=linea, lightcolor=linea, darkcolor=linea, focuscolor=tenue,
                selectbackground=c['seleccion'], selectforeground=tinta, insertcolor=tinta)
    e.map('.', foreground=[('disabled', off_fg)])

    e.configure('TFrame', background=fondo)
    e.configure('TLabel', background=fondo, foreground=tinta)
    e.configure('TLabelframe', background=fondo, bordercolor=linea, lightcolor=linea, darkcolor=linea)
    e.configure('TLabelframe.Label', background=fondo, foreground=tinta)
    e.configure('TSeparator', background=linea)
    e.configure('Title.TLabel', font=(FUENTE, 21, 'bold'), foreground=tinta)
    e.configure('Heading.TLabel', font=(FUENTE, 19, 'bold'), foreground=tinta)
    e.configure('Heading3.TLabel', font=(FUENTE, 10, 'bold'), foreground=tinta)
    # Un título que además pliega su lista: con aspecto de texto, no de botón.
    e.configure('Enlace.TButton', font=(FUENTE, 10, 'bold'), foreground=tinta,
                background=c['fondo'], borderwidth=0, focusthickness=0, padding=(0, 0))
    e.map('Enlace.TButton', background=[('active', c['fondo'])],
          foreground=[('active', c['acento'])])
    e.configure('Summary.TLabel', foreground=tenue)
    e.configure('Sub.TLabel', foreground=tenue)

    e.configure('TButton', background=sup, foreground=tinta, bordercolor=linea, lightcolor=sup,
                darkcolor=sup, padding=(12, 5))
    e.map('TButton', background=[('disabled', off_bg), ('pressed', c['asa']), ('active', c['hover'])],
          bordercolor=[('disabled', linea)], foreground=[('disabled', off_fg)])
    e.configure('Accent.TButton', background=c['acento'], foreground=c['sobre_acento'],
                bordercolor=c['acento'], lightcolor=c['acento'], darkcolor=c['acento'],
                font=(FUENTE, 10, 'bold'), padding=(12, 5))
    e.map('Accent.TButton', background=[('disabled', off_bg), ('pressed', c['acento_hover']),
                                        ('active', c['acento_hover'])],
          bordercolor=[('disabled', linea)], foreground=[('disabled', off_fg)])

    for nombre_campo in ('TEntry', 'TCombobox', 'TSpinbox'):
        e.configure(nombre_campo, fieldbackground=sup, foreground=tinta, bordercolor=linea,
                    lightcolor=sup, darkcolor=sup, insertcolor=tinta, arrowcolor=tinta,
                    background=sup, padding=4)
        e.map(nombre_campo, fieldbackground=[('disabled', off_bg), ('readonly', sup)],
              foreground=[('disabled', off_fg)], bordercolor=[('focus', c['acento'])],
              lightcolor=[('focus', c['acento'])], background=[('active', c['hover']), ('readonly', sup)],
              selectbackground=[('readonly', '!focus', sup), ('readonly', 'focus', c['seleccion'])],
              selectforeground=[('readonly', tinta)], arrowcolor=[('disabled', off_fg)])

    e.configure('TNotebook', background=fondo, bordercolor=linea, lightcolor=linea, darkcolor=linea,
                tabmargins=(2, 5, 2, 0))
    e.configure('TNotebook.Tab', background=c['hover'], foreground=tenue, bordercolor=linea,
                lightcolor=linea, darkcolor=linea, padding=(14, 6))
    e.map('TNotebook.Tab', background=[('selected', fondo)], foreground=[('selected', tinta)],
          lightcolor=[('selected', c['acento'])], expand=[('selected', (1, 2, 1, 0))])

    e.configure('Treeview', background=sup, fieldbackground=sup, foreground=tinta, bordercolor=linea,
                lightcolor=sup, darkcolor=sup, rowheight=25, font=(FUENTE, 9))
    e.map('Treeview', background=[('selected', c['seleccion'])], foreground=[('selected', tinta)])
    e.configure('Treeview.Heading', background=c['hover'], foreground=tinta, bordercolor=linea,
                lightcolor=c['hover'], darkcolor=c['hover'], relief='flat', padding=(6, 4),
                font=(FUENTE, 9, 'bold'))
    e.map('Treeview.Heading', background=[('active', c['asa'])])

    e.configure('TScrollbar', background=c['asa'], troughcolor=fondo, bordercolor=fondo,
                lightcolor=c['asa'], darkcolor=c['asa'], arrowcolor=tenue)
    e.map('TScrollbar', background=[('active', c['asa_hover']), ('pressed', c['asa_hover'])])
    e.configure('TProgressbar', background=c['acento'], troughcolor=c['rejilla'], bordercolor=linea,
                lightcolor=c['acento'], darkcolor=c['acento'])
    e.configure('TScale', background=c['acento'], troughcolor=c['rejilla'], bordercolor=linea,
                lightcolor=linea, darkcolor=linea)
    e.map('TScale', background=[('active', c['acento_hover'])])
    for nombre_marca in ('TCheckbutton', 'TRadiobutton'):
        e.configure(nombre_marca, background=fondo, foreground=tinta, indicatorbackground=sup,
                    indicatorforeground=tinta, upperbordercolor=linea, lowerbordercolor=linea)
        e.map(nombre_marca, background=[('active', fondo)],
              indicatorbackground=[('disabled', off_bg), ('pressed', c['hover'])])


def _opciones(root, c):
    """Valores por defecto para los widgets clásicos de Tk que se creen después."""
    campos = {'background': c['superficie'], 'foreground': c['tinta'],
              'selectBackground': c['seleccion'], 'selectForeground': c['tinta'],
              'highlightBackground': c['linea'], 'highlightColor': c['acento']}
    for clase in ('Text', 'Listbox'):
        for clave, valor in campos.items():
            root.option_add(f'*{clase}.{clave}', valor)
    root.option_add('*Text.insertBackground', c['tinta'])
    root.option_add('*Listbox.relief', 'flat')
    root.option_add('*Listbox.borderWidth', 0)
    root.option_add('*Listbox.highlightThickness', 1)
    for clave in ('background', 'foreground', 'selectBackground', 'selectForeground'):
        root.option_add(f'*TCombobox*Listbox.{clave}', campos[clave])


def _recolorear(padre, c):
    """Repinta los widgets clásicos que ya existen; los ttk siguen sus estilos."""
    for hijo in padre.winfo_children():
        if not getattr(hijo, '_tema_propio', False):
            try:
                if isinstance(hijo, (tk.Text, tk.Listbox)):
                    hijo.configure(background=c['superficie'], foreground=c['tinta'],
                                   selectbackground=c['seleccion'], selectforeground=c['tinta'],
                                   highlightbackground=c['linea'], highlightcolor=c['acento'])
                    if isinstance(hijo, tk.Text):
                        hijo.configure(insertbackground=c['tinta'])
                elif isinstance(hijo, ttk.Combobox):
                    lista = hijo.tk.eval(f'ttk::combobox::PopdownWindow {hijo}') + '.f.l'
                    hijo.tk.call(lista, 'configure', '-background', c['superficie'],
                                 '-foreground', c['tinta'], '-selectbackground', c['seleccion'],
                                 '-selectforeground', c['tinta'])
                elif isinstance(hijo, tk.Canvas):
                    # Los gráficos se dibujan sobre la superficie; sin esto se quedan en el blanco
                    # que Tk pone por defecto, que en el tema oscuro canta.
                    hijo.configure(background=c['superficie'], highlightbackground=c['linea'])
                elif isinstance(hijo, (tk.Frame, tk.Toplevel)):
                    hijo.configure(background=c['fondo'])
            except tk.TclError:
                pass
        _recolorear(hijo, c)


class Selector(tk.Canvas):
    """Ícono sol/luna que alterna entre el tema cálido y el oscuro."""

    def __init__(self, parent, root, tamano=28):
        super().__init__(parent, width=tamano, height=tamano, highlightthickness=0, borderwidth=0,
                         cursor='hand2', takefocus=True)
        self._tema_propio = True
        self._raiz, self.tamano = root, tamano
        self._sobre = self._enfocado = False
        self._espera = self._ayuda = None
        self.bind('<Enter>', self._entrar)
        self.bind('<Leave>', self._salir)
        self.bind('<FocusIn>', lambda _: self._enfoque(True))
        self.bind('<FocusOut>', lambda _: self._enfoque(False))
        for tecla in ('<Button-1>', '<Return>', '<space>'):
            self.bind(tecla, self._alternar)
        observar(self.pintar)
        self.pintar()

    def texto(self):
        return 'Cambiar a tema oscuro' if nombre() == CALIDO else 'Cambiar a tema cálido'

    def pintar(self, c=None):
        c = c or colores()
        s, mitad = self.tamano, self.tamano/2
        resaltado = self._sobre or self._enfocado
        base = c['hover'] if resaltado else c['fondo']
        self.configure(background=c['fondo'])
        self.delete('all')
        self.create_oval(1, 1, s-1, s-1, fill=base, outline=c['acento'] if self._enfocado else base)
        if nombre() == CALIDO:
            r = s*0.26
            self.create_oval(mitad-r, mitad-r, mitad+r, mitad+r, fill=c['acento'], outline='')
            self.create_oval(mitad-r*0.35, mitad-r*1.15, mitad+r*1.45, mitad+r*0.65, fill=base, outline='')
        else:
            r = s*0.17
            self.create_oval(mitad-r, mitad-r, mitad+r, mitad+r, fill=c['acento'], outline='')
            for paso in range(8):
                angulo = paso*math.pi/4
                self.create_line(mitad+math.cos(angulo)*s*0.28, mitad+math.sin(angulo)*s*0.28,
                                 mitad+math.cos(angulo)*s*0.39, mitad+math.sin(angulo)*s*0.39,
                                 fill=c['acento'], width=2, capstyle='round')

    def _alternar(self, _=None):
        self._ocultar_ayuda()
        alternar(self._raiz)

    def _enfoque(self, valor):
        self._enfocado = valor
        self.pintar()

    def _entrar(self, _):
        self._sobre = True
        self.pintar()
        self._espera = self.after(500, self._mostrar_ayuda)

    def _salir(self, _):
        self._sobre = False
        self._ocultar_ayuda()
        self.pintar()

    def _mostrar_ayuda(self):
        self._ocultar_ayuda()
        c = colores()
        ayuda = tk.Toplevel(self)
        ayuda._tema_propio = True
        ayuda.wm_overrideredirect(True)
        ayuda.configure(background=c['linea'])
        tk.Label(ayuda, text=self.texto(), background=c['superficie'], foreground=c['tinta'],
                 font=(FUENTE, 9), padx=8, pady=3).pack(padx=1, pady=1)
        ayuda.update_idletasks()
        x = self.winfo_rootx() + self.winfo_width() - ayuda.winfo_reqwidth()
        ayuda.wm_geometry(f'+{x}+{self.winfo_rooty() + self.winfo_height() + 6}')
        self._ayuda = ayuda

    def _ocultar_ayuda(self):
        if self._espera is not None:
            self.after_cancel(self._espera)
            self._espera = None
        if self._ayuda is not None:
            self._ayuda.destroy()
            self._ayuda = None
