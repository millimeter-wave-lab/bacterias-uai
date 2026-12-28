"""Las pestañas de salida que acompañan al cluster: espectros, PCA, diagnóstico y tabla.

Son las mismas del dashboard (p2, p3, p4, p5). Cada una recibe el resultado del último cálculo y se
dibuja sola; ninguna recalcula nada, así que lo que muestran es siempre lo que se está viendo arriba.
"""

import csv
import tkinter as tk
from tkinter import ttk

import numpy as np

from FTIR_Datos.almacen import CAMPOS, ETIQUETAS
from FTIR_Motor import estadistica as est
from FTIR_Motor import motor
from FTIR_Tema import grafico, plano, tema


class Espectros:
    """Los espectros ya preprocesados, todos o la media de cada grupo."""

    def __init__(self, parent):
        self.datos = None
        parent.columnconfigure(0, weight=1)
        parent.rowconfigure(1, weight=1)

        barra = ttk.Frame(parent)
        barra.grid(row=0, column=0, sticky='ew', pady=(4, 4))
        ttk.Label(barra, text='Mostrar', style='Sub.TLabel').pack(side='left', padx=(4, 4))
        self.modo = tk.StringVar(value='todos')
        caja = ttk.Combobox(barra, textvariable=self.modo, state='readonly', width=18,
                            values=['todos', 'media por grupo'])
        caja.pack(side='left')
        caja.bind('<<ComboboxSelected>>', lambda _e: self.dibujar())
        self.nota = ttk.Label(barra, text='', style='Sub.TLabel')
        self.nota.pack(side='left', padx=(10, 0))

        self.lienzo = tk.Canvas(parent, highlightthickness=1, height=240,
                                  background=tema.colores()['superficie'])
        self.lienzo.grid(row=1, column=0, sticky='nsew')
        self.lienzo.bind('<Configure>', lambda _e: self.dibujar())
        tema.observar(lambda _c: self.dibujar())

    def poner(self, x, X, grupos, colores, resumen=''):
        self.datos = (np.asarray(x, float), np.asarray(X, float), list(grupos), dict(colores))
        self.nota.configure(text=resumen)
        self.dibujar()

    def vaciar(self):
        self.datos = None
        self.nota.configure(text='')
        grafico.vacio(self.lienzo, 'Calcula para ver los espectros preprocesados')

    def dibujar(self):
        if not self.datos:
            self.vaciar()
            return
        x, X, grupos, colores = self.datos
        c = tema.colores()
        self.lienzo.delete('all')
        media = self.modo.get() == 'media por grupo'
        series = []
        if media:
            for g in sorted(set(grupos)):
                idx = [i for i, v in enumerate(grupos) if v == g]
                series.append((X[idx].mean(0), colores.get(g, c['acento']), 1.8))
        else:
            for i, g in enumerate(grupos):
                series.append((X[i], colores.get(g, c['acento']), 1.0))
        todo = np.vstack([s[0] for s in series])
        pad = (todo.max() - todo.min())*0.06 or 1e-9
        ejes = grafico.ejes(self.lienzo, (float(x.min()), float(x.max()),
                                          float(todo.min()) - pad, float(todo.max()) + pad),
                            titulo_x='número de onda (cm⁻¹)', titulo_y='señal preprocesada',
                            invertir_x=True)
        if ejes is None:
            return
        px, py, caja = ejes
        xs = [px(v) for v in x]
        for curva, color, ancho in series:
            if not media:
                color = plano.mezclar(color, c['superficie'], 0.55)
            puntos = [v for par in zip(xs, (py(v) for v in curva)) for v in par]
            self.lienzo.create_line(*puntos, fill=color, width=ancho)
        grafico.leyenda(self.lienzo, caja,
                        [(g, colores.get(g, c['acento'])) for g in sorted(set(grupos))])


class Pca:
    """Varianza explicada por componente y las cargas de la que se elija."""

    def __init__(self, parent):
        self.datos = None
        parent.columnconfigure(0, weight=1)
        parent.rowconfigure(0, weight=1)
        parent.rowconfigure(2, weight=1)

        self.scree = tk.Canvas(parent, highlightthickness=1, height=170,
                                 background=tema.colores()['superficie'])
        self.scree.grid(row=0, column=0, sticky='nsew', pady=(4, 4))
        barra = ttk.Frame(parent)
        barra.grid(row=1, column=0, sticky='ew')
        ttk.Label(barra, text='Cargas de', style='Sub.TLabel').pack(side='left', padx=(4, 4))
        self.cual = ttk.Combobox(barra, state='readonly', width=8, values=['PC1'])
        self.cual.set('PC1')
        self.cual.pack(side='left')
        self.cual.bind('<<ComboboxSelected>>', lambda _e: self._cargas())
        self.aviso = ttk.Label(barra, text='', style='Sub.TLabel', wraplength=700, justify='left')
        self.aviso.pack(side='left', padx=(10, 0))
        self.cargas = tk.Canvas(parent, highlightthickness=1, height=200,
                                  background=tema.colores()['superficie'])
        self.cargas.grid(row=2, column=0, sticky='nsew', pady=(4, 0))

        for lienzo in (self.scree, self.cargas):
            lienzo.bind('<Configure>', lambda _e: self.dibujar())
        tema.observar(lambda _c: self.dibujar())

    def poner(self, x, p, metodo):
        """`p` es el PCA del espacio preprocesado, calculado siempre aunque se dibuje t-SNE o UMAP."""
        self.datos = (np.asarray(x, float), p)
        n = len(p.varianza)
        self.cual.configure(values=[f'PC{i + 1}' for i in range(n)])
        if self.cual.get() not in self.cual.cget('values'):
            self.cual.set('PC1')
        self.aviso.configure(
            text='' if metodo == 'pca' else
            f'El gráfico de arriba es {metodo.upper()}; esta varianza y estas cargas son del PCA de '
            f'los mismos espectros, que es de donde {metodo.upper()} parte.')
        self.dibujar()

    def vaciar(self):
        self.datos = None
        self.aviso.configure(text='')
        for lienzo, texto in ((self.scree, 'Calcula para ver la varianza explicada'),
                              (self.cargas, 'Calcula para ver las cargas')):
            grafico.vacio(lienzo, texto)

    def dibujar(self):
        if not self.datos:
            self.vaciar()
            return
        self._scree()
        self._cargas()

    def _scree(self):
        _x, p = self.datos
        c = tema.colores()
        self.scree.delete('all')
        n = min(15, len(p.varianza))
        v = np.asarray(p.varianza[:n], float)*100
        acum = np.cumsum(v)
        ejes = grafico.ejes(self.scree, (0.5, n + 0.5, 0, 100), titulo_x='componente',
                            titulo_y='% de varianza', nx=min(n, 8))
        if ejes is None:
            return
        px, py, caja = ejes
        ancho = max(3.0, (px(2) - px(1))*0.5)
        for i in range(n):
            x = px(i + 1)
            self.scree.create_rectangle(x - ancho/2, py(v[i]), x + ancho/2, py(0),
                                        fill=c['categorias'][0], outline='')
            if v[i] >= 3:
                self.scree.create_text(x, py(v[i]) - 7, text=grafico.num(v[i], 1),
                                       fill=c['tenue'], font=(tema.FUENTE, 7))
        linea = [v_ for i in range(n) for v_ in (px(i + 1), py(acum[i]))]
        if n > 1:
            self.scree.create_line(*linea, fill=c['categorias'][1], width=2)
        for i in range(n):
            self.scree.create_oval(px(i + 1) - 2, py(acum[i]) - 2, px(i + 1) + 2, py(acum[i]) + 2,
                                   fill=c['categorias'][1], outline='')
        grafico.leyenda(self.scree, caja, [('varianza de cada una', c['categorias'][0]),
                                           ('acumulada', c['categorias'][1])])

    def _cargas(self):
        if not self.datos:
            return
        x, p = self.datos
        c = tema.colores()
        self.cargas.delete('all')
        try:
            j = int(self.cual.get().replace('PC', '')) - 1
        except ValueError:
            j = 0
        j = max(0, min(j, len(p.cargas) - 1))
        y = np.asarray(p.cargas[j], float)
        pad = (y.max() - y.min())*0.08 or 1e-9
        ejes = grafico.ejes(self.cargas, (float(x.min()), float(x.max()),
                                          float(y.min()) - pad, float(y.max()) + pad),
                            titulo_x='número de onda (cm⁻¹)', titulo_y=f'carga de PC{j + 1}',
                            invertir_x=True)
        if ejes is None:
            return
        px, py, _caja = ejes
        self.cargas.create_line(px(float(x.min())), py(0), px(float(x.max())), py(0),
                                fill=c['linea'], dash=(3, 3))
        puntos = [v for par in zip((px(v) for v in x), (py(v) for v in y)) for v in par]
        self.cargas.create_line(*puntos, fill=c['categorias'][2], width=1.4)


class Diagnostico:
    """Silueta por variable: qué agrupa de verdad a los espectros, incluida la fecha."""

    TEXTO = ('Silueta de cada variable del inventario, calculada sobre las componentes principales '
             'y no sobre lo que se ve en el gráfico. Va de −1 a 1 y es exploratoria: no hay '
             'validación ni corrección, y las variables están enredadas entre sí (cada fecha trae '
             'sus concentraciones). Si «fecha» o «archivo» puntúan alto, los espectros se ordenan '
             'por el día de medición antes que por la biología.')

    def __init__(self, parent):
        parent.columnconfigure(0, weight=1)
        parent.rowconfigure(1, weight=1)
        ttk.Label(parent, text=self.TEXTO, style='Sub.TLabel', wraplength=900, justify='left')\
            .grid(row=0, column=0, sticky='ew', pady=(6, 6), padx=4)
        self.tabla = ttk.Treeview(parent, columns=('var', 'sil', 'grupos', 'n', 'fuera'),
                                  show='headings', height=8)
        for col, texto, ancho in (('var', 'Variable', 160), ('sil', 'Silueta', 90),
                                  ('grupos', 'Grupos', 80), ('n', 'Espectros', 90),
                                  ('fuera', 'Fuera (grupos de 1)', 150)):
            self.tabla.heading(col, text=texto)
            self.tabla.column(col, width=ancho, anchor='w' if col == 'var' else 'e')
        self.tabla.grid(row=1, column=0, sticky='nsew', padx=4)
        self.pie = ttk.Label(parent, text='', style='Sub.TLabel', wraplength=900, justify='left')
        self.pie.grid(row=2, column=0, sticky='ew', pady=(6, 4), padx=4)

    def vaciar(self):
        self.tabla.delete(*self.tabla.get_children())
        self.pie.configure(text='')

    def poner(self, X, claves, almacen, pie='', k=5):
        self.vaciar()
        Z, _varianza = est.pca_scores(np.asarray(X, float), k=min(k, max(1, len(claves) - 1)))
        D = est.dist_mat(Z)
        filas = []
        for campo in CAMPOS:
            etiquetas = [almacen.valor(c, campo) for c in claves]
            cuenta = {}
            for e in etiquetas:
                cuenta[e] = cuenta.get(e, 0) + 1
            buenos = [i for i, e in enumerate(etiquetas) if cuenta[e] > 1]
            nombres = sorted({etiquetas[i] for i in buenos})
            if len(nombres) < 2:
                continue
            indice = {g: i for i, g in enumerate(nombres)}
            labs = np.array([[indice[etiquetas[i]] for i in buenos]])
            sub = D[np.ix_(buenos, buenos)]
            sil = float(est.silhouette_batch(sub, labs, len(nombres))[0])
            filas.append((ETIQUETAS.get(campo, campo), sil, len(nombres), len(buenos),
                          len(claves) - len(buenos)))
        for nombre, sil, grupos, n, fuera in sorted(filas, key=lambda f: -f[1]):
            self.tabla.insert('', 'end', values=(nombre, grafico.num(sil, 3), grupos, n, fuera))
        if not filas:
            self.tabla.insert('', 'end', values=('ninguna variable con dos grupos', '', '', '', ''))
        self.pie.configure(text=pie)


class Tabla:
    """Una fila por espectro, con sus metadatos y sus coordenadas, y el botón de exportar."""

    def __init__(self, parent, al_exportar):
        self.filas = []
        self.columnas = []
        parent.columnconfigure(0, weight=1)
        parent.rowconfigure(1, weight=1)
        barra = ttk.Frame(parent)
        barra.grid(row=0, column=0, sticky='ew', pady=(4, 4))
        self.cuenta = ttk.Label(barra, text='Sin datos.', style='Sub.TLabel')
        self.cuenta.pack(side='left', padx=(4, 10))
        ttk.Button(barra, text='Exportar CSV', command=al_exportar).pack(side='left')
        marco = ttk.Frame(parent)
        marco.grid(row=1, column=0, sticky='nsew')
        marco.columnconfigure(0, weight=1)
        marco.rowconfigure(0, weight=1)
        self.tabla = ttk.Treeview(marco, show='headings', height=10)
        vert = ttk.Scrollbar(marco, orient='vertical', command=self.tabla.yview)
        hor = ttk.Scrollbar(marco, orient='horizontal', command=self.tabla.xview)
        self.tabla.configure(yscrollcommand=vert.set, xscrollcommand=hor.set)
        self.tabla.grid(row=0, column=0, sticky='nsew')
        vert.grid(row=0, column=1, sticky='ns')
        hor.grid(row=1, column=0, sticky='ew')

    def vaciar(self):
        self.tabla.delete(*self.tabla.get_children())
        self.filas, self.columnas = [], []
        self.cuenta.configure(text='Sin datos.')

    def poner(self, claves, grupos, puntos, almacen, marcas, ejes):
        self.vaciar()
        cols = ['archivo', 'hoja', 'grupo'] + [ETIQUETAS.get(c, c) for c in CAMPOS if c != 'archivo']
        cols += [e.split(' (')[0] for e in ejes] + ['atípico']
        self.columnas = cols
        self.tabla.configure(columns=cols)
        for col in cols:
            self.tabla.heading(col, text=col.capitalize())
            self.tabla.column(col, width=130 if col in ('archivo', 'hoja', 'atípico') else 85,
                              anchor='w')
        for i, clave in enumerate(claves):
            fila = [clave[0], clave[1], grupos[i]]
            fila += [almacen.valor(clave, c) for c in CAMPOS if c != 'archivo']
            fila += [grafico.num(float(v), 3) for v in puntos[i]]
            fila.append(marcas.get(clave, ''))
            self.filas.append(fila)
            self.tabla.insert('', 'end', values=fila)
        self.cuenta.configure(text=f'{len(claves)} espectros · {len(cols)} columnas')

    def exportar(self, ruta):
        with open(ruta, 'w', encoding='utf-8-sig', newline='') as f:
            escritor = csv.writer(f, delimiter=';')
            escritor.writerow(self.columnas)
            escritor.writerows(self.filas)
        return len(self.filas)
