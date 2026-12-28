"""Pestaña «Guía»: qué hay en cada planilla, y si lo que tienes abierto cuadra con eso.

Las cifras no están escritas en ningún sitio: se cuentan del inventario cada vez que se abre la
pestaña. Así la ficha no puede desmentir al inventario, que es lo que le pasaría a una tabla copiada
a mano el día que entre una planilla nueva. Los textos en palabras sí son fijos: están en textos.py.

A la izquierda, un índice: las tres secciones generales y luego una línea por planilla, con una marca
que dice si está abierta, si está en la carpeta o si solo la conoce el inventario. A la derecha, la
ficha: cabecera, descripción, tabla de condiciones y avisos.
"""

import collections
import tkinter as tk
from tkinter import ttk

from FTIR_Datos import planillas
from FTIR_Guia import textos


SECCIONES = (('como', 'Cómo leer los nombres', textos.COMO_LEER),
             ('reglas', 'Reglas de comparación', textos.REGLAS),
             ('conc', 'Qué significa la concentración', textos.CONCENTRACION))


def fecha_es(iso):
    """2026-11-24 → 24/11/2026. Lo que no tenga esa forma se deja como está."""
    partes = str(iso or '').split('-')
    if len(partes) == 3 and len(partes[0]) == 4:
        return f'{partes[2][:2]}/{partes[1]}/{partes[0]}'
    return str(iso or '')


ARRIBA = str.maketrans('0123456789-', '⁰¹²³⁴⁵⁶⁷⁸⁹⁻')


def exponente(conc):
    """4 → 10⁴ y «2-3» → 10²⁻³, que es como la planilla escribe las dos concentraciones de una mezcla."""
    c = str(conc or '').strip()
    if not c:
        return '—'
    try:
        c = str(int(float(c)))
    except ValueError:
        if not all(p.strip().lstrip('-').isdigit() for p in c.split('-') if p.strip()):
            return c
    return '10' + c.translate(ARRIBA)


def orden_conc(conc):
    """10² antes que 10⁴ y que «10E2-3»: por el número, no por el texto."""
    try:
        return (0, float(str(conc).split('-')[0]))
    except ValueError:
        return (1, 0.0)


def comparable(nombre):
    """«0810_» y «0810.xlsx» son la misma planilla; el inventario usa el primero."""
    return str(nombre or '').lower().removesuffix('.xlsx').rstrip('_').strip()


class Panel:
    def __init__(self, root, parent, almacen):
        self.root = root
        self.almacen = almacen
        self.fichas = {}

        parent.columnconfigure(1, weight=1)
        parent.rowconfigure(0, weight=1)

        izq = ttk.Frame(parent, padding=(0, 8, 12, 8))
        izq.grid(row=0, column=0, sticky='ns')
        izq.rowconfigure(1, weight=1)
        ttk.Label(izq, text='Índice', style='Heading.TLabel').grid(row=0, column=0, sticky='w')
        self.indice = tk.Listbox(izq, height=14, exportselection=False, activestyle='none', width=34,
                                 highlightthickness=1)
        self.indice.grid(row=1, column=0, sticky='nsew', pady=(4, 6))
        self.indice.bind('<<ListboxSelect>>', lambda _e: self.mostrar())
        self.resumen = ttk.Label(izq, text='', style='Sub.TLabel', wraplength=240, justify='left')
        self.resumen.grid(row=2, column=0, sticky='w')
        ttk.Label(izq, text='●  abierta     ○  en carpeta     ·  solo inventario',
                  style='Sub.TLabel', wraplength=240, justify='left')\
            .grid(row=3, column=0, sticky='w', pady=(4, 0))

        der = ttk.Frame(parent, padding=(0, 8, 0, 8))
        der.grid(row=0, column=1, sticky='nsew')
        der.columnconfigure(0, weight=1)
        # El texto se queda con su alto y la tabla crece: es la que suele tener más filas de las
        # que caben, y una ficha que esconde dos condiciones sin avisar engaña.
        der.rowconfigure(3, weight=1)
        self.titulo = ttk.Label(der, text='', style='Heading.TLabel')
        self.titulo.grid(row=0, column=0, sticky='w')
        self.cabecera = ttk.Label(der, text='', style='Sub.TLabel', wraplength=820, justify='left')
        self.cabecera.grid(row=1, column=0, sticky='ew', pady=(2, 6))

        cuerpo = ttk.Frame(der)
        cuerpo.grid(row=2, column=0, sticky='nsew')
        cuerpo.columnconfigure(0, weight=1)
        cuerpo.rowconfigure(0, weight=1)
        self.texto = tk.Text(cuerpo, wrap='word', height=9, relief='flat', borderwidth=0,
                             highlightthickness=0, padx=2, pady=2)
        self.texto.grid(row=0, column=0, sticky='nsew')
        barra = ttk.Scrollbar(cuerpo, orient='vertical', command=self.texto.yview)
        barra.grid(row=0, column=1, sticky='ns')
        self.texto.configure(yscrollcommand=barra.set, state='disabled')

        marco_tabla = ttk.Frame(der)
        marco_tabla.grid(row=3, column=0, sticky='nsew', pady=(8, 0))
        marco_tabla.columnconfigure(0, weight=1)
        marco_tabla.rowconfigure(0, weight=1)
        self.tabla = ttk.Treeview(marco_tabla, columns=('tipo', 'medio', 'slide', 'conc', 'rep', 'n'),
                                  show='headings', height=6)
        for col, titulo, ancho in (('tipo', 'Tipo', 190), ('medio', 'Medio', 70),
                                   ('slide', 'Portaobjetos', 100), ('conc', 'Concentración', 230),
                                   ('rep', 'Réplicas', 80), ('n', 'Espectros', 80)):
            self.tabla.heading(col, text=titulo)
            self.tabla.column(col, width=ancho, anchor='w' if col in ('tipo', 'conc') else 'center')
        self.tabla.grid(row=0, column=0, sticky='nsew')
        barra_tabla = ttk.Scrollbar(marco_tabla, orient='vertical', command=self.tabla.yview)
        barra_tabla.grid(row=0, column=1, sticky='ns')
        self.tabla.configure(yscrollcommand=barra_tabla.set)

        almacen.observar(self.refrescar)
        self.refrescar()

    # ---------- datos ----------

    def _reunir(self):
        """{archivo: ficha} desde el inventario, más las planillas de la carpeta que no estén en él."""
        inv = planillas.inventario()
        fichas = {}
        for (archivo, hoja), fila in inv.items():
            f = fichas.setdefault(archivo, dict(archivo=archivo, filas=[], fechas=set(),
                                                acum=set(), hojas=[], notas=collections.Counter(),
                                                inventariada=True, en_carpeta=False, abiertos=0,
                                                nombre_real=''))
            f['filas'].append(fila)
            f['fechas'].add(fila.get('fecha', ''))
            f['acum'].add(str(fila.get('acumulaciones', '')).strip())
            f['hojas'].append(hoja)
            for bandera in str(fila.get('nota') or '').split(';'):
                bandera = bandera.strip()
                if bandera:
                    f['notas'][bandera] += 1

        try:
            lista, _carpeta = planillas.listar()
        except OSError:
            lista = []
        presentes = {comparable(p.ruta.name): p for p in lista}
        for archivo, f in fichas.items():
            p = presentes.get(comparable(archivo))
            f['en_carpeta'] = p is not None
            f['nombre_real'] = p.nombre if p is not None else ''
        for clave, p in presentes.items():
            if any(comparable(a) == clave for a in fichas):
                continue
            fichas[p.nombre] = dict(archivo=p.nombre, filas=[], fechas=set(), acum=set(), hojas=[],
                                    notas=collections.Counter(), inventariada=False,
                                    en_carpeta=True, abiertos=0, nombre_real=p.nombre)

        abiertos = collections.Counter(comparable(archivo) for archivo, _hoja in self.almacen.datos)
        for f in fichas.values():
            f['abiertos'] = abiertos.get(comparable(f['archivo']), 0)
        return dict(sorted(fichas.items(), key=lambda kv: comparable(kv[0])))

    def refrescar(self):
        seleccion = self.clave_elegida()
        self.fichas = self._reunir()
        self.indice.delete(0, 'end')
        self.claves = []
        for clave, nombre, _ in SECCIONES:
            self.indice.insert('end', nombre)
            self.claves.append(clave)
        self.indice.insert('end', '─── planillas ───')
        self.claves.append(None)
        for archivo, f in self.fichas.items():
            if f['abiertos']:
                marca = '●'                      # abierta ahora mismo
            elif f['en_carpeta']:
                marca = '○'                      # está en la carpeta, sin abrir
            else:
                marca = '·'                      # solo la conoce el inventario
            n = len(f['filas'])
            self.indice.insert('end', f'{marca} {archivo}' + (f'  ({n})' if n else ''))
            self.claves.append(archivo)

        inventariadas = [f for f in self.fichas.values() if f['inventariada']]
        total = sum(len(f['filas']) for f in inventariadas)
        sin_inv = [f for f in self.fichas.values() if not f['inventariada']]
        abiertas = [f for f in self.fichas.values() if f['abiertos']]
        self.resumen.configure(
            text=f'{len(inventariadas)} planillas en el inventario, {total} espectros.'
                 + (f' {len(sin_inv)} en la carpeta sin inventariar.' if sin_inv else '')
                 + (f' {len(abiertas)} abierta{"s" if len(abiertas) != 1 else ""} ahora.'
                    if abiertas else ' Ninguna abierta ahora.'))

        if seleccion in self.claves:
            self.indice.selection_set(self.claves.index(seleccion))
        else:
            self.indice.selection_set(0)
        self.mostrar()

    def clave_elegida(self):
        sel = self.indice.curselection()
        claves = getattr(self, 'claves', [])
        return claves[sel[0]] if sel and sel[0] < len(claves) else None

    # ---------- ficha ----------

    def _escribir(self, texto):
        self.texto.configure(state='normal')
        self.texto.delete('1.0', 'end')
        self.texto.insert('1.0', texto)
        self.texto.configure(state='disabled')

    def mostrar(self):
        clave = self.clave_elegida()
        self.tabla.delete(*self.tabla.get_children())
        if clave is None:
            self.titulo.configure(text='')
            self.cabecera.configure(text='')
            self._escribir('Elige una planilla o una sección del índice.')
            return
        for nombre_clave, nombre, cuerpo in SECCIONES:
            if clave == nombre_clave:
                self.titulo.configure(text=nombre)
                self.cabecera.configure(text='')
                self._escribir(cuerpo)
                return
        self._ficha(self.fichas[clave])

    def _ficha(self, f):
        self.titulo.configure(text=f['archivo'])
        n = len(f['filas'])
        partes = []
        fechas = sorted(x for x in f['fechas'] if x)
        if fechas:
            partes.append(fecha_es(fechas[0]) + (f' (y {fecha_es(fechas[1])})' if len(fechas) > 1 else ''))
        if n:
            partes.append(f'{n} espectros en el inventario')
        acum = sorted(x for x in f['acum'] if x)
        if acum:
            partes.append('/'.join(acum) + ' acumulaciones')
        if f['abiertos']:
            partes.append(f'{f["abiertos"]} abiertos ahora' +
                          ('' if not n or f['abiertos'] == n else f' de {n}'))
        elif f['en_carpeta']:
            partes.append('en la carpeta, sin abrir')
        else:
            partes.append('no está en la carpeta de datos')
        if not f['inventariada']:
            partes.append('sin inventario: los metadatos saldrían del nombre de cada hoja')
        self.cabecera.configure(text=' · '.join(partes))

        if f['nombre_real'] and f['nombre_real'] != f['archivo']:
            self.cabecera.configure(text=self.cabecera.cget('text') +
                                    f' · la planilla se llama {f["nombre_real"]}.xlsx')
        cuerpo = textos.DESCRIPCIONES.get(f['archivo'])
        if cuerpo is None:
            cuerpo = ('Esta planilla no tiene ficha escrita. Lo que se vea de ella sale del nombre '
                      'de cada hoja.')
        avisos = []
        for bandera, veces in sorted(f['notas'].items()):
            frase = textos.NOTAS.get(bandera)
            if frase:
                avisos.append('· ' + frase(veces))
            elif bandera not in textos.NOTAS:
                avisos.append(f'· {bandera} ({veces})')
        if avisos:
            cuerpo += '\n\nAvisos del inventario:\n' + '\n'.join(avisos)
        if f['inventariada'] and f['abiertos'] and f['abiertos'] != len(f['filas']):
            cuerpo += (f'\n\nTienes {f["abiertos"]} espectros abiertos de esta planilla y el '
                       f'inventario cuenta {len(f["filas"])}.')
        # Una hoja por tipo: tres blancos seguidos no enseñan cómo se nombra lo demás.
        por_tipo, ejemplos = {}, []
        for fila in f['filas']:
            por_tipo.setdefault(fila.get('tipo', ''), fila.get('hoja', ''))
        ejemplos = [h for _t, h in sorted(por_tipo.items()) if h][:3] or sorted(f['hojas'])[:3]
        if ejemplos:
            cuerpo += '\n\nHojas de ejemplo: ' + ' … '.join(ejemplos)
        self._escribir(cuerpo)

        grupos = {}
        for fila in f['filas']:
            clave = (fila.get('tipo', ''), fila.get('medio', '') or '—',
                     fila.get('portaobjetos', '') or '—')
            conc = str(fila.get('conc_log10_nominal') or '').strip()
            grupos.setdefault(clave, collections.Counter())[conc] += 1
        for (tipo, medio, slide), concs in sorted(grupos.items()):
            veces = list(concs.values())
            lo, hi = min(veces), max(veces)
            self.tabla.insert('', 'end', values=(
                tipo, medio, slide, ' · '.join(exponente(c) for c in sorted(concs, key=orden_conc)),
                f'{lo}' if lo == hi else f'{lo}–{hi}', sum(veces)))
