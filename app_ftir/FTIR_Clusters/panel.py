"""Pestaña Clusters: PCA, t-SNE o UMAP de lo que haya cargado, con lo mismo que ofrece el dashboard.

Lo que se ve es descriptivo. Por eso, junto al gráfico siempre van la separación entre grupos y su
control —dos mitades del mismo grupo—, que es lo que dice si la distancia entre grupos significa algo.
Una nube separada en el gráfico no es evidencia por sí sola.

La columna izquierda son los ajustes (cadena, puntos, método, vista, atípicos) y la derecha las
salidas: el cluster, los espectros preprocesados, la varianza y las cargas del PCA, los atípicos,
el diagnóstico por variable y la tabla.
"""

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import numpy as np

from FTIR_Clusters.cadena import PREAJUSTES, Editor
from FTIR_Clusters.filtros import Filtros
from FTIR_Clusters import vistas
from FTIR_Datos.almacen import ETIQUETAS
from FTIR_Motor import estadistica as est
from FTIR_Motor import motor
from FTIR_Tema import grafico, tema
from FTIR_Tema.desliz import Desliz
from FTIR_Tema.plano import SIMBOLOS, Plano


SIN_FORMA = '(ninguno)'
MODOS_ELIPSE = {'68 % (± 1 desv.)': 'c68', '95 % (normal)': 'c95', 'todos los puntos': 'todos'}


class Panel:
    def __init__(self, root, parent, almacen):
        self.root = root
        self.almacen = almacen
        self.resultado = None
        self.avisos = []
        self.fuera = []
        self.excluidos = set()               # claves apartadas a mano sobre el gráfico
        self._campos = ['archivo']
        self.out_valores = None

        parent.columnconfigure(1, weight=1)
        parent.rowconfigure(0, weight=1)

        izq = ttk.Frame(parent, padding=(0, 8, 12, 8))
        izq.grid(row=0, column=0, sticky='ns')
        izq.rowconfigure(3, weight=1)

        ttk.Label(izq, text='Archivos', style='Heading.TLabel').grid(row=0, column=0, sticky='w')
        self.archivos = tk.Listbox(izq, selectmode='extended', height=5, exportselection=False,
                                   activestyle='none', highlightthickness=1, width=30)
        self.archivos.grid(row=1, column=0, sticky='ew', pady=(4, 8))

        # El botón va arriba, antes de las pestañas: al final de la columna se queda fuera de la
        # pantalla en un portátil con la barra de tareas y el escalado al 125 %.
        self.boton = ttk.Button(izq, text='Calcular', style='Accent.TButton', command=self.calcular)
        self.boton.grid(row=2, column=0, sticky='ew', pady=(0, 10))

        self.libreta = ttk.Notebook(izq)
        self.libreta.grid(row=3, column=0, sticky='nsew')
        p_cadena = ttk.Frame(self.libreta, padding=8)
        p_cadena.columnconfigure(0, weight=1)
        p_cadena.rowconfigure(0, weight=1)
        self.libreta.add(p_cadena, text='Cadena')
        self.editor = Editor(p_cadena)
        self.editor.grid(row=0, column=0, sticky='nsew')

        deslices = []
        for titulo, armar in (('Puntos', self._puntos), ('Método', self._metodo),
                              ('Vista', self._vista), ('Atípicos', self._atipicos)):
            desliz = Desliz(self.libreta)
            self.libreta.add(desliz, text=titulo)
            armar(desliz.dentro)
            deslices.append(desliz)

        der = ttk.Frame(parent, padding=(0, 8, 0, 8))
        der.grid(row=0, column=1, sticky='nsew')
        der.rowconfigure(1, weight=1)
        der.columnconfigure(0, weight=1)

        self.titulo = ttk.Label(der, text='', style='Summary.TLabel')
        self.titulo.grid(row=0, column=0, sticky='w', pady=(0, 4))

        self.salidas = ttk.Notebook(der)
        self.salidas.grid(row=1, column=0, sticky='nsew')
        paneles = {}
        for clave, titulo in (('cluster', 'Clusters'), ('espectros', 'Espectros'),
                              ('pca', 'PCA: varianza y cargas'), ('atipicos', 'Atípicos'),
                              ('diag', 'Diagnóstico'), ('tabla', 'Tabla')):
            marco = ttk.Frame(self.salidas, padding=(4, 2))
            self.salidas.add(marco, text=titulo)
            paneles[clave] = marco

        self._pestana_cluster(paneles['cluster'])
        self.v_espectros = vistas.Espectros(paneles['espectros'])
        self.v_pca = vistas.Pca(paneles['pca'])
        self.v_diag = vistas.Diagnostico(paneles['diag'])
        self.v_tabla = vistas.Tabla(paneles['tabla'], self._exportar_csv)
        self._pestana_atipicos(paneles['atipicos'])

        self.aviso.bind('<Configure>',
                        lambda e: self.aviso.configure(wraplength=max(400, e.width - 8)))
        self.almacen.observar(self.refrescar)
        self.refrescar()
        for desliz in deslices:
            desliz.hijos_con_rueda()

    # ---------- las pestañas de salida con controles propios ----------

    def _pestana_cluster(self, marco):
        marco.columnconfigure(0, weight=1)
        marco.rowconfigure(1, weight=1)

        barra = ttk.Frame(marco)
        barra.grid(row=0, column=0, sticky='ew', pady=(4, 2))
        self.b_excluir = ttk.Button(barra, text='Excluir selección', state='disabled',
                                    command=self._excluir_seleccion)
        self.b_solo = ttk.Button(barra, text='Dejar solo la selección', state='disabled',
                                 command=self._solo_seleccion)
        self.b_quitar = ttk.Button(barra, text='Quitar selección', state='disabled',
                                   command=self._quitar_seleccion)
        self.b_devolver = ttk.Button(barra, text='Devolver los apartados', state='disabled',
                                     command=self._devolver_excluidos)
        for b in (self.b_excluir, self.b_solo, self.b_quitar, self.b_devolver):
            b.pack(side='left', padx=(0, 6))
        self.recalcular_solo = tk.BooleanVar(value=False)
        ttk.Checkbutton(barra, text='recalcular solo', variable=self.recalcular_solo)\
            .pack(side='left', padx=(6, 0))
        self.sel_info = ttk.Label(barra, text='Nada elegido.', style='Sub.TLabel')
        self.sel_info.pack(side='left', padx=(10, 0))

        # Una división que se arrastra: el gráfico y la tabla se reparten el alto como quiera quien
        # mire, que es lo que el navegador resuelve solo con el desplazamiento de la página.
        division = ttk.PanedWindow(marco, orient='vertical')
        division.grid(row=1, column=0, sticky='nsew')
        arriba = ttk.Frame(division)
        abajo = ttk.Frame(division)
        division.add(arriba, weight=4)
        division.add(abajo, weight=2)
        arriba.columnconfigure(0, weight=1)
        arriba.rowconfigure(0, weight=1)
        abajo.columnconfigure(0, weight=1)
        abajo.rowconfigure(3, weight=1)
        self.division = division

        self.plano = Plano(arriba, al_seleccionar=self._al_seleccionar, alto=240)
        self.plano.marco.grid(row=0, column=0, sticky='nsew')
        self.lienzo = self.plano.lienzo           # el resto del código y las pruebas lo usan así

        fila_vieja = ttk.Frame(abajo)
        fila_vieja.grid(row=0, column=0, sticky='w')
        self.viejo = ttk.Label(fila_vieja, text='', style='Sub.TLabel')
        self.viejo.pack(side='left')
        self.b_recalcular = ttk.Button(fila_vieja, text='Recalcular', command=self.calcular)
        self.aviso = ttk.Label(abajo, text='', style='Sub.TLabel', justify='left', anchor='w',
                               wraplength=820)
        self.aviso.grid(row=1, column=0, sticky='ew', pady=(4, 4))

        t_sep = ttk.Frame(abajo)
        t_sep.grid(row=3, column=0, sticky='nsew')
        t_sep.columnconfigure(0, weight=1)
        t_sep.rowconfigure(1, weight=1)
        ttk.Label(t_sep, text='Separación entre grupos', style='Heading3.TLabel')\
            .grid(row=0, column=0, sticky='w')
        self.tabla = ttk.Treeview(t_sep, columns=('a', 'b', 'sep', 'ctrl', 'lectura'),
                                  show='headings', height=4)
        for col, texto, ancho in (('a', 'Grupo', 150), ('b', 'Contra', 150), ('sep', 'Separación', 85),
                                  ('ctrl', 'Control: mitades', 110), ('lectura', 'Qué dice', 260)):
            self.tabla.heading(col, text=texto)
            self.tabla.column(col, width=ancho, anchor='w' if col in ('a', 'b', 'lectura') else 'e')
        self.tabla.grid(row=1, column=0, sticky='nsew')

    def _pestana_atipicos(self, marco):
        marco.columnconfigure(0, weight=1)
        marco.rowconfigure(2, weight=1)
        self.out_resumen = ttk.Label(marco, text='Calcula para ver los atípicos.', style='Sub.TLabel',
                                     wraplength=900, justify='left')
        self.out_resumen.grid(row=0, column=0, sticky='ew', pady=(6, 4))
        self.out_lienzo = tk.Canvas(marco, highlightthickness=1, height=210,
                                      background=tema.colores()['superficie'])
        self.out_lienzo.grid(row=1, column=0, sticky='nsew')
        self.out_lienzo.bind('<Configure>', lambda _e: self._dibujar_atipicos())
        tema.observar(lambda _c: self._dibujar_atipicos())
        tablero = ttk.Frame(marco)
        tablero.grid(row=2, column=0, sticky='nsew', pady=(6, 0))
        tablero.columnconfigure(0, weight=1)
        tablero.rowconfigure(0, weight=1)
        self.tabla_out = ttk.Treeview(tablero, columns=('hoja', 'grupo', 't2', 'q', 'lof', 'gd', 'gc',
                                                        'ruido', 'amax', 'por'),
                                      show='headings', height=8)
        for col, texto, ancho in (('hoja', 'Espectro', 240), ('grupo', 'Grupo', 150), ('t2', 'T²', 55),
                                  ('q', 'Q', 60), ('lof', 'LOF', 55), ('gd', 'z dist.', 55),
                                  ('gc', 'z corr.', 55), ('ruido', 'z ruido', 55),
                                  ('amax', 'A máx', 60), ('por', 'Marcado por', 250)):
            self.tabla_out.heading(col, text=texto)
            self.tabla_out.column(col, width=ancho,
                                  anchor='w' if col in ('hoja', 'grupo', 'por') else 'e')
        vert = ttk.Scrollbar(tablero, orient='vertical', command=self.tabla_out.yview)
        self.tabla_out.configure(yscrollcommand=vert.set)
        self.tabla_out.grid(row=0, column=0, sticky='nsew')
        vert.grid(row=0, column=1, sticky='ns')

    # ---------- controles: puntos ----------

    def _puntos(self, marco):
        marco.columnconfigure(1, weight=1)
        self.agrupar = tk.StringVar(value='tipo')
        ttk.Label(marco, text='Agrupar por (color)').grid(row=0, column=0, sticky='w', pady=2)
        self.combo_agrupar = ttk.Combobox(marco, textvariable=self.agrupar, state='readonly', width=14)
        self.combo_agrupar.grid(row=0, column=1, sticky='ew', pady=2)

        self.combinar = tk.StringVar(value=SIN_FORMA)
        ttk.Label(marco, text='× combinar con').grid(row=1, column=0, sticky='w', pady=2)
        self.combo_combinar = ttk.Combobox(marco, textvariable=self.combinar, state='readonly',
                                           width=14)
        self.combo_combinar.grid(row=1, column=1, sticky='ew', pady=2)

        self.sin_blancos = tk.BooleanVar(value=False)
        ttk.Checkbutton(marco, text='Dejar fuera los blancos', variable=self.sin_blancos)\
            .grid(row=2, column=0, columnspan=2, sticky='w', pady=(8, 2))

        ttk.Label(marco, text='Umbral de absorbancia (A máx 1800–900)', style='Heading3.TLabel')\
            .grid(row=3, column=0, columnspan=2, sticky='w', pady=(10, 2))
        self.amin = tk.StringVar(value='')
        self.amax = tk.StringVar(value='')
        for fila, (etiqueta, var) in enumerate((('mínimo', self.amin), ('máximo', self.amax)), start=4):
            ttk.Label(marco, text=etiqueta).grid(row=fila, column=0, sticky='w', pady=2)
            ttk.Entry(marco, textvariable=var, width=14).grid(row=fila, column=1, sticky='ew', pady=2)
        self.amin_blancos = tk.BooleanVar(value=True)
        ttk.Checkbutton(marco, text='No aplicar los límites a los blancos',
                        variable=self.amin_blancos).grid(row=6, column=0, columnspan=2, sticky='w',
                                                         pady=2)
        ttk.Label(marco, text='En blanco, sin umbral. Los blancos de BPW tienen A máx alta de por sí: '
                              'un tope los deja fuera, y por eso la casilla viene puesta.',
                  style='Sub.TLabel', wraplength=210, justify='left')\
            .grid(row=7, column=0, columnspan=2, sticky='w', pady=(2, 0))
        self.hist = tk.Canvas(marco, height=92, highlightthickness=1,
                               background=tema.colores()['superficie'])
        self.hist.grid(row=8, column=0, columnspan=2, sticky='ew', pady=(8, 2))
        self.hist.bind('<Configure>', lambda _e: self._dibujar_histograma())
        self.hist.bind('<Button-1>', self._clic_histograma)
        tema.observar(lambda _c: self._dibujar_histograma())
        self.hist_que = tk.StringVar(value='mínimo')
        ttk.Label(marco, text='Un clic fija el').grid(row=9, column=0, sticky='w')
        ttk.Combobox(marco, textvariable=self.hist_que, state='readonly', width=10,
                     values=['mínimo', 'máximo']).grid(row=9, column=1, sticky='ew', pady=2)

        ttk.Label(marco, text='Filtros por categoría', style='Heading3.TLabel')\
            .grid(row=10, column=0, columnspan=2, sticky='w', pady=(12, 2))
        self.filtros = Filtros(marco, self.almacen, al_cambiar=self._filtros_cambiaron)
        self.filtros.grid(row=11, column=0, columnspan=2, sticky='nsew')
        marco.rowconfigure(11, weight=1)

    # ---------- controles: método ----------

    def _metodo(self, marco):
        marco.columnconfigure(1, weight=1)
        self.vista = tk.StringVar(value='pca')
        ttk.Label(marco, text='Técnica').grid(row=0, column=0, sticky='w', pady=2)
        caja = ttk.Combobox(marco, textvariable=self.vista, state='readonly', width=14,
                            values=['pca', 'tsne', 'umap'])
        caja.grid(row=0, column=1, sticky='ew', pady=2)
        caja.bind('<<ComboboxSelected>>', lambda _e: self._mostrar_parametros())

        self.dims = tk.StringVar(value='2D')
        ttk.Label(marco, text='Dimensiones').grid(row=1, column=0, sticky='w', pady=2)
        ttk.Combobox(marco, textvariable=self.dims, state='readonly', width=14,
                     values=['2D', '3D']).grid(row=1, column=1, sticky='ew', pady=2)
        self.semilla = tk.IntVar(value=0)
        ttk.Label(marco, text='Semilla').grid(row=2, column=0, sticky='w', pady=2)
        ttk.Spinbox(marco, from_=0, to=9999, textvariable=self.semilla, width=12)\
            .grid(row=2, column=1, sticky='ew', pady=2)

        self.autoescalar = tk.BooleanVar(value=False)
        ttk.Checkbutton(marco, text='PCA: autoescalar variables', variable=self.autoescalar)\
            .grid(row=3, column=0, columnspan=2, sticky='w', pady=(8, 2))

        self.k_entrada_auto = tk.BooleanVar(value=True)
        self.k_entrada = tk.IntVar(value=30)
        ttk.Label(marco, text='Componentes de\nentrada (t-SNE/UMAP)', justify='left')\
            .grid(row=4, column=0, sticky='w', pady=2)
        fila = ttk.Frame(marco)
        fila.grid(row=4, column=1, sticky='ew', pady=2)
        ttk.Checkbutton(fila, text='auto', variable=self.k_entrada_auto).pack(side='left')
        ttk.Spinbox(fila, from_=2, to=200, textvariable=self.k_entrada, width=5).pack(side='left',
                                                                                      padx=3)

        self.caja_tsne = ttk.Frame(marco)
        self.caja_tsne.grid(row=5, column=0, columnspan=2, sticky='ew')
        self.caja_tsne.columnconfigure(1, weight=1)
        self.perp_auto = tk.BooleanVar(value=True)
        self.perplejidad = tk.StringVar(value='30')
        self.iters_auto = tk.BooleanVar(value=True)
        self.iteraciones = tk.IntVar(value=1000)
        self.lr_auto = tk.BooleanVar(value=True)
        self.lr = tk.StringVar(value='200')
        self.exageracion = tk.StringVar(value='12')
        self.inicio_tsne = tk.StringVar(value='pca')
        ttk.Label(self.caja_tsne, text='t-SNE', style='Heading3.TLabel')\
            .grid(row=0, column=0, columnspan=2, sticky='w', pady=(10, 2))
        self._con_auto(self.caja_tsne, 1, 'perplexity', self.perplejidad, self.perp_auto)
        self._con_auto(self.caja_tsne, 2, 'iteraciones', self.iteraciones, self.iters_auto)
        self._con_auto(self.caja_tsne, 3, 'learning rate', self.lr, self.lr_auto)
        ttk.Label(self.caja_tsne, text='exageración').grid(row=4, column=0, sticky='w', pady=2)
        ttk.Entry(self.caja_tsne, textvariable=self.exageracion, width=8)\
            .grid(row=4, column=1, sticky='ew', pady=2)
        ttk.Label(self.caja_tsne, text='inicialización').grid(row=5, column=0, sticky='w', pady=2)
        ttk.Combobox(self.caja_tsne, textvariable=self.inicio_tsne, state='readonly', width=8,
                     values=['pca', 'random']).grid(row=5, column=1, sticky='ew', pady=2)

        self.caja_umap = ttk.Frame(marco)
        self.caja_umap.grid(row=6, column=0, columnspan=2, sticky='ew')
        self.caja_umap.columnconfigure(1, weight=1)
        self.nn_auto = tk.BooleanVar(value=True)
        self.vecinos = tk.IntVar(value=15)
        self.min_dist = tk.StringVar(value='0,1')
        self.metrica = tk.StringVar(value='euclídea')
        self.epocas = tk.IntVar(value=0)
        ttk.Label(self.caja_umap, text='UMAP', style='Heading3.TLabel')\
            .grid(row=0, column=0, columnspan=2, sticky='w', pady=(10, 2))
        self._con_auto(self.caja_umap, 1, 'n_neighbors', self.vecinos, self.nn_auto)
        ttk.Label(self.caja_umap, text='min_dist').grid(row=2, column=0, sticky='w', pady=2)
        ttk.Entry(self.caja_umap, textvariable=self.min_dist, width=8)\
            .grid(row=2, column=1, sticky='ew', pady=2)
        ttk.Label(self.caja_umap, text='métrica').grid(row=3, column=0, sticky='w', pady=2)
        ttk.Combobox(self.caja_umap, textvariable=self.metrica, state='readonly', width=11,
                     values=['euclídea', 'coseno', 'correlación'])\
            .grid(row=3, column=1, sticky='ew', pady=2)
        ttk.Label(self.caja_umap, text='épocas (0 = auto)').grid(row=4, column=0, sticky='w', pady=2)
        ttk.Spinbox(self.caja_umap, from_=0, to=5000, textvariable=self.epocas, width=7)\
            .grid(row=4, column=1, sticky='ew', pady=2)

        self.nota_auto = ttk.Label(marco, text='', style='Sub.TLabel', wraplength=210, justify='left')
        self.nota_auto.grid(row=7, column=0, columnspan=2, sticky='w', pady=(8, 0))
        self._mostrar_parametros()

    def _con_auto(self, marco, fila, etiqueta, var, var_auto):
        ttk.Label(marco, text=etiqueta).grid(row=fila, column=0, sticky='w', pady=2)
        caja = ttk.Frame(marco)
        caja.grid(row=fila, column=1, sticky='ew', pady=2)
        ttk.Checkbutton(caja, text='auto', variable=var_auto).pack(side='left')
        ttk.Entry(caja, textvariable=var, width=6).pack(side='left', padx=3)

    def _mostrar_parametros(self):
        """Cada técnica enseña solo lo suyo, como hace el dashboard al cambiar el selector."""
        for caja, cual in ((self.caja_tsne, 'tsne'), (self.caja_umap, 'umap')):
            if self.vista.get() == cual:
                caja.grid()
            else:
                caja.grid_remove()
        n = max(len(self.almacen.datos), 2)
        a = motor.auto_parametros(n)
        self.nota_auto.configure(
            text=f'Con {n} espectros, «auto» usa {a["k_entrada"]} componentes de entrada, '
                 f'perplexity {grafico.num(a["perplejidad"], 1)}, {a["iteraciones"]} iteraciones, '
                 f'learning rate {grafico.num(a["lr"], 0)} y {a["vecinos"]} vecinos.')

    # ---------- controles: vista ----------

    def _vista(self, marco):
        marco.columnconfigure(1, weight=1)
        ttk.Label(marco, text='Ejes (PCA)', style='Heading3.TLabel')\
            .grid(row=0, column=0, columnspan=2, sticky='w', pady=(2, 2))
        self.eje_x = tk.StringVar(value='PC1')
        self.eje_y = tk.StringVar(value='PC2')
        self.eje_z = tk.StringVar(value='PC3')
        for fila, (etiqueta, var) in enumerate((('eje X', self.eje_x), ('eje Y', self.eje_y),
                                                ('eje Z (3D)', self.eje_z)), start=1):
            ttk.Label(marco, text=etiqueta).grid(row=fila, column=0, sticky='w', pady=2)
            ttk.Combobox(marco, textvariable=var, state='readonly', width=8,
                         values=[f'PC{i}' for i in range(1, 11)])\
                .grid(row=fila, column=1, sticky='ew', pady=2)
        ttk.Label(marco, text='Solo para PCA: t-SNE y UMAP devuelven las dimensiones que se les piden.',
                  style='Sub.TLabel', wraplength=210, justify='left')\
            .grid(row=4, column=0, columnspan=2, sticky='w', pady=(0, 6))

        ttk.Label(marco, text='Puntos', style='Heading3.TLabel')\
            .grid(row=5, column=0, columnspan=2, sticky='w', pady=(8, 2))
        self.forma_por = tk.StringVar(value=SIN_FORMA)
        ttk.Label(marco, text='Forma por').grid(row=6, column=0, sticky='w', pady=2)
        self.combo_forma = ttk.Combobox(marco, textvariable=self.forma_por, state='readonly', width=12)
        self.combo_forma.grid(row=6, column=1, sticky='ew', pady=2)
        self.combo_forma.bind('<<ComboboxSelected>>', lambda _e: self.dibujar())
        self.tam_punto = tk.IntVar(value=8)
        ttk.Label(marco, text='Tamaño').grid(row=7, column=0, sticky='w', pady=2)
        ttk.Scale(marco, from_=3, to=16, variable=self.tam_punto, orient='horizontal',
                  command=lambda _v: self.dibujar()).grid(row=7, column=1, sticky='ew', pady=2)
        self.opacidad = tk.DoubleVar(value=0.85)
        ttk.Label(marco, text='Opacidad').grid(row=8, column=0, sticky='w', pady=2)
        ttk.Scale(marco, from_=0.2, to=1.0, variable=self.opacidad, orient='horizontal',
                  command=lambda _v: self.dibujar()).grid(row=8, column=1, sticky='ew', pady=2)

        ttk.Label(marco, text='Elipses', style='Heading3.TLabel')\
            .grid(row=9, column=0, columnspan=2, sticky='w', pady=(10, 2))
        self.con_elipses = tk.BooleanVar(value=True)
        ttk.Checkbutton(marco, text='Una por grupo de color', variable=self.con_elipses,
                        command=self.dibujar).grid(row=10, column=0, columnspan=2, sticky='w')
        self.modo_elipse = tk.StringVar(value='95 % (normal)')
        ttk.Label(marco, text='Cubre').grid(row=11, column=0, sticky='w', pady=2)
        caja = ttk.Combobox(marco, textvariable=self.modo_elipse, state='readonly', width=14,
                            values=list(MODOS_ELIPSE))
        caja.grid(row=11, column=1, sticky='ew', pady=2)
        caja.bind('<<ComboboxSelected>>', lambda _e: self.dibujar())
        self.relleno = tk.DoubleVar(value=0.14)
        ttk.Label(marco, text='Relleno').grid(row=12, column=0, sticky='w', pady=2)
        ttk.Scale(marco, from_=0.0, to=0.4, variable=self.relleno, orient='horizontal',
                  command=lambda _v: self.dibujar()).grid(row=12, column=1, sticky='ew', pady=2)
        ttk.Label(marco, text='La elipse describe la nube de cada grupo; no es prueba de nada y con '
                              'pocos puntos exagera. En 3D no se dibuja.',
                  style='Sub.TLabel', wraplength=210, justify='left')\
            .grid(row=13, column=0, columnspan=2, sticky='w', pady=(4, 0))

    # ---------- controles: atípicos ----------

    def _atipicos(self, marco):
        marco.columnconfigure(1, weight=1)
        self.accion = tk.StringVar(value='marcar')
        ttk.Label(marco, text='Acción').grid(row=0, column=0, sticky='w', pady=2)
        ttk.Combobox(marco, textvariable=self.accion, state='readonly', width=12,
                     values=['no descartar', 'marcar', 'descartar'])\
            .grid(row=0, column=1, sticky='ew', pady=2)
        self.repetir = tk.IntVar(value=2)
        ttk.Label(marco, text='Repetir al descartar').grid(row=1, column=0, sticky='w', pady=2)
        ttk.Spinbox(marco, from_=1, to=5, textvariable=self.repetir, width=5)\
            .grid(row=1, column=1, sticky='ew', pady=2)

        ttk.Label(marco, text='Sobre toda la nube', style='Heading3.TLabel')\
            .grid(row=2, column=0, columnspan=2, sticky='w', pady=(10, 2))
        self.usar_t2 = tk.BooleanVar(value=True)
        self.usar_q = tk.BooleanVar(value=True)
        self.usar_lof = tk.BooleanVar(value=False)
        ttk.Checkbutton(marco, text='T² de Hotelling', variable=self.usar_t2)\
            .grid(row=3, column=0, columnspan=2, sticky='w')
        ttk.Checkbutton(marco, text='Q (residuo)', variable=self.usar_q)\
            .grid(row=4, column=0, columnspan=2, sticky='w')
        ttk.Checkbutton(marco, text='LOF', variable=self.usar_lof)\
            .grid(row=5, column=0, columnspan=2, sticky='w')

        self.alpha = tk.StringVar(value='0,05')
        self.k_auto = tk.BooleanVar(value=False)
        self.k_comp = tk.IntVar(value=3)
        self.k_lof = tk.IntVar(value=5)
        self.t_lof = tk.StringVar(value='1,5')
        ttk.Label(marco, text='α (T² y Q)').grid(row=6, column=0, sticky='w', pady=2)
        ttk.Entry(marco, textvariable=self.alpha, width=14).grid(row=6, column=1, sticky='ew', pady=2)
        ttk.Label(marco, text='Componentes').grid(row=7, column=0, sticky='w', pady=2)
        fila = ttk.Frame(marco)
        fila.grid(row=7, column=1, sticky='ew', pady=2)
        ttk.Checkbutton(fila, text='auto 95 %', variable=self.k_auto).pack(side='left')
        ttk.Spinbox(fila, from_=1, to=30, textvariable=self.k_comp, width=4).pack(side='left', padx=3)
        for fila_n, (etiqueta, var) in enumerate((('Vecinos del LOF', self.k_lof),
                                                  ('Umbral del LOF', self.t_lof)), start=8):
            ttk.Label(marco, text=etiqueta).grid(row=fila_n, column=0, sticky='w', pady=2)
            ttk.Entry(marco, textvariable=var, width=14).grid(row=fila_n, column=1, sticky='ew', pady=2)

        ttk.Label(marco, text='Dentro de cada grupo', style='Heading3.TLabel')\
            .grid(row=10, column=0, columnspan=2, sticky='w', pady=(10, 2))
        self.usar_gdist = tk.BooleanVar(value=False)
        self.usar_gcorr = tk.BooleanVar(value=False)
        ttk.Checkbutton(marco, text='Distancia a la mediana del grupo', variable=self.usar_gdist)\
            .grid(row=11, column=0, columnspan=2, sticky='w')
        ttk.Checkbutton(marco, text='Correlación con el espectro mediano', variable=self.usar_gcorr)\
            .grid(row=12, column=0, columnspan=2, sticky='w')
        self.grupo_de = tk.StringVar(value='la preparación')
        self.z_grupo = tk.StringVar(value='3,5')
        self.min_grupo = tk.IntVar(value=5)
        ttk.Label(marco, text='Grupo definido por').grid(row=13, column=0, sticky='w', pady=2)
        ttk.Combobox(marco, textvariable=self.grupo_de, state='readonly', width=14,
                     values=['la preparación', 'el campo de agrupar'])\
            .grid(row=13, column=1, sticky='ew', pady=2)
        for fila_n, (etiqueta, var) in enumerate((('Umbral z', self.z_grupo),
                                                  ('Mínimo por grupo', self.min_grupo)), start=14):
            ttk.Label(marco, text=etiqueta).grid(row=fila_n, column=0, sticky='w', pady=2)
            ttk.Entry(marco, textvariable=var, width=14).grid(row=fila_n, column=1, sticky='ew', pady=2)
        ttk.Label(marco, text='Compara cada espectro con las réplicas de su condición. T², Q y LOF '
                              'miran toda la nube y, con varias clases, marcan la clase y no el '
                              'espectro malo.', style='Sub.TLabel', wraplength=210, justify='left')\
            .grid(row=16, column=0, columnspan=2, sticky='w', pady=(4, 0))

        ttk.Label(marco, text='Calidad del espectro crudo', style='Heading3.TLabel')\
            .grid(row=17, column=0, columnspan=2, sticky='w', pady=(10, 2))
        self.usar_amax = tk.BooleanVar(value=False)
        self.t_amax = tk.StringVar(value='1,2')
        self.usar_ruido = tk.BooleanVar(value=False)
        self.z_ruido = tk.StringVar(value='3,5')
        ttk.Checkbutton(marco, text='A máx (1800–900) mayor que', variable=self.usar_amax)\
            .grid(row=18, column=0, columnspan=2, sticky='w')
        ttk.Entry(marco, textvariable=self.t_amax, width=14).grid(row=19, column=1, sticky='ew', pady=2)
        ttk.Checkbutton(marco, text='Ruido (2000–2200), z mayor que', variable=self.usar_ruido)\
            .grid(row=20, column=0, columnspan=2, sticky='w', pady=(6, 0))
        ttk.Entry(marco, textvariable=self.z_ruido, width=14).grid(row=21, column=1, sticky='ew',
                                                                   pady=2)
        ttk.Button(marco, text='Previsualizar', command=self.previsualizar)\
            .grid(row=22, column=0, columnspan=2, sticky='ew', pady=(10, 2))
        # Se conserva para las sesiones viejas, donde «excluir» era la casilla de descartar.
        self.excluir = tk.BooleanVar(value=False)
        ttk.Label(marco, text='Descartar después de ver el resultado invalida la comparación. Si lo '
                              'haces, fíjalo antes y dilo al informar.', style='Sub.TLabel',
                  wraplength=210, justify='left')\
            .grid(row=23, column=0, columnspan=2, sticky='w', pady=(6, 0))

    def previsualizar(self):
        """Solo los atípicos, sin rehacer la proyección: es el «Previsualizar» del dashboard."""
        if not self.resultado:
            self.calcular()
            return
        self.avisos = []
        claves = self.resultado['claves']
        try:
            x, Y = self.almacen.matriz(claves)
        except ValueError as e:
            messagebox.showinfo('Atípicos', str(e))
            return
        amax, ruido = motor.calidad_cruda(x, Y)
        marcas, valores = self._detectar(x, Y, claves, self.resultado['grupos'], amax, ruido)
        self.resultado['marcas'] = marcas
        self.tabla_out.delete(*self.tabla_out.get_children())
        self.llenar_atipicos(valores, marcas)
        self.dibujar()
        self.salidas.select(3)

    # ---------- estado ----------

    def refrescar(self):
        actuales = self.almacen.archivos()
        if set(self.archivos.get(0, 'end')) != set(actuales):
            elegidos = {self.archivos.get(i) for i in self.archivos.curselection()}
            self.archivos.delete(0, 'end')
            for a in actuales:
                self.archivos.insert('end', a)
            for i, a in enumerate(actuales):
                if a in elegidos:
                    self.archivos.selection_set(i)
        self._campos = self.almacen.campos_utiles()
        etiquetas = [ETIQUETAS.get(c, c) for c in self._campos]
        self.combo_agrupar.configure(values=etiquetas)
        if self.agrupar.get() not in etiquetas:
            self.agrupar.set(etiquetas[0] if etiquetas else 'archivo')
        for combo, var in ((self.combo_combinar, self.combinar), (self.combo_forma, self.forma_por)):
            combo.configure(values=[SIN_FORMA] + etiquetas)
            if var.get() not in [SIN_FORMA] + etiquetas:
                var.set(SIN_FORMA)
        self.filtros.refrescar()
        self._mostrar_parametros()
        self._dibujar_histograma()
        self.b_devolver.configure(state='normal' if self.excluidos else 'disabled')

    def estado(self):
        """La configuración, en las claves del dashboard donde las hay y en las propias donde no."""
        bloques = [dict(b, enabled=True) for b in self.editor.cadena()]
        return {'method': self.vista.get(), 'seed': int(self.semilla.get()),
                'dims': '3' if self.dims.get() == '3D' else '2',
                'colorBy': self.campo_agrupacion(), '__blocks': bloques,
                'autoscale': bool(self.autoescalar.get()), 'ell': bool(self.con_elipses.get()),
                'msize': int(self.tam_punto.get()), 'mop': round(float(self.opacidad.get()), 3),
                'nn': int(self.vecinos.get()), 'md': self._numero(self.min_dist, 0.1),
                'perp': self._numero(self.perplejidad, 30), 'iters': int(self.iteraciones.get()),
                'lr': self._numero(self.lr, 200), 'exag': self._numero(self.exageracion, 12),
                'init': self.inicio_tsne.get(), 'epochs': int(self.epocas.get()),
                'kpcs': int(self.k_entrada.get()), 'kpcsA': bool(self.k_entrada_auto.get()),
                '__app_clusters': {
                    'preajuste': self.editor.preajuste.get(),
                    'agrupar': self.agrupar.get(), 'combinar': self.combinar.get(),
                    'forma': self.forma_por.get(),
                    'sin_blancos': bool(self.sin_blancos.get()),
                    'amin': self.amin.get(), 'amax': self.amax.get(),
                    'amin_blancos': bool(self.amin_blancos.get()),
                    'ejes': [self.eje_x.get(), self.eje_y.get(), self.eje_z.get()],
                    'modo_elipse': self.modo_elipse.get(),
                    'relleno': round(float(self.relleno.get()), 3),
                    'nombres': bool(self.plano.nombres.get()),
                    'accion': self.accion.get(), 'repetir': int(self.repetir.get()),
                    't2': bool(self.usar_t2.get()), 'q': bool(self.usar_q.get()),
                    'lof': bool(self.usar_lof.get()), 'gdist': bool(self.usar_gdist.get()),
                    'gcorr': bool(self.usar_gcorr.get()), 'grupo_de': self.grupo_de.get(),
                    'z_grupo': self.z_grupo.get(), 'min_grupo': int(self.min_grupo.get()),
                    'alpha': self.alpha.get(), 'k_auto': bool(self.k_auto.get()),
                    'k_comp': int(self.k_comp.get()), 'k_lof': int(self.k_lof.get()),
                    't_lof': self.t_lof.get(), 'excluir': bool(self.excluir.get()),
                    'amax_out': bool(self.usar_amax.get()), 't_amax': self.t_amax.get(),
                    'ruido': bool(self.usar_ruido.get()), 'z_ruido': self.z_ruido.get(),
                    'perp_auto': bool(self.perp_auto.get()),
                    'iters_auto': bool(self.iters_auto.get()), 'lr_auto': bool(self.lr_auto.get()),
                    'nn_auto': bool(self.nn_auto.get()), 'metrica': self.metrica.get(),
                    'filtros': self.filtros.estado(),
                    'excluidos': [list(k) for k in sorted(self.excluidos)],
                    'angulos': list(self.angulos), 'zoom': float(self.zoom)}}

    def restaurar(self, cfg):
        cfg = cfg or {}
        bloques = cfg.get('__blocks')
        if bloques:
            pasos = [dict(type=b['type'], params=dict(b.get('params') or {}))
                     for b in bloques if b.get('enabled', True)]
            if pasos:
                self.editor.pasos = pasos
                self.editor.preajuste.set('a mano')
                self.editor.refrescar(0)
        if cfg.get('method') in ('pca', 'tsne', 'umap'):
            self.vista.set(cfg['method'])
        if str(cfg.get('dims', '')).strip() in ('2', '3'):
            self.dims.set(f'{str(cfg["dims"]).strip()}D')
        for clave, var in (('seed', self.semilla), ('nn', self.vecinos), ('iters', self.iteraciones),
                           ('epochs', self.epocas), ('kpcs', self.k_entrada),
                           ('msize', self.tam_punto)):
            try:
                var.set(int(cfg[clave]))
            except (KeyError, TypeError, ValueError):
                pass
        for clave, var in (('perp', self.perplejidad), ('md', self.min_dist), ('lr', self.lr),
                           ('exag', self.exageracion)):
            try:
                var.set(_corto(float(cfg[clave])))
            except (KeyError, TypeError, ValueError):
                pass
        if cfg.get('init') in ('pca', 'random'):
            self.inicio_tsne.set(cfg['init'])
        for clave, var in (('autoscale', self.autoescalar), ('ell', self.con_elipses),
                           ('kpcsA', self.k_entrada_auto)):
            if clave in cfg:
                var.set(bool(cfg[clave]))
        try:
            self.opacidad.set(float(cfg['mop']))
        except (KeyError, TypeError, ValueError):
            pass

        self.refrescar()
        campo = cfg.get('colorBy')
        if campo in getattr(self, '_campos', []):
            self.agrupar.set(ETIQUETAS.get(campo, campo))
        propio = cfg.get('__app_clusters') or {}
        if propio.get('preajuste') in [*PREAJUSTES, 'a mano']:
            self.editor.preajuste.set(propio['preajuste'])
        for clave, var, validos in (('grupo_de', self.grupo_de,
                                     ('la preparación', 'el campo de agrupar')),
                                    ('modo_elipse', self.modo_elipse, tuple(MODOS_ELIPSE)),
                                    ('accion', self.accion, ('no descartar', 'marcar', 'descartar')),
                                    ('metrica', self.metrica,
                                     ('euclídea', 'coseno', 'correlación'))):
            if propio.get(clave) in validos:
                var.set(propio[clave])
        for clave, var in (('agrupar', self.agrupar), ('combinar', self.combinar),
                           ('forma', self.forma_por)):
            if propio.get(clave) in list(getattr(self, 'combo_combinar').cget('values')) + \
                    list(self.combo_agrupar.cget('values')):
                var.set(propio[clave])
        for clave, var in (('sin_blancos', self.sin_blancos), ('t2', self.usar_t2),
                           ('q', self.usar_q), ('lof', self.usar_lof), ('excluir', self.excluir),
                           ('gdist', self.usar_gdist), ('gcorr', self.usar_gcorr),
                           ('amin_blancos', self.amin_blancos), ('k_auto', self.k_auto),
                           ('amax_out', self.usar_amax), ('ruido', self.usar_ruido),
                           ('nombres', self.plano.nombres), ('perp_auto', self.perp_auto),
                           ('iters_auto', self.iters_auto), ('lr_auto', self.lr_auto),
                           ('nn_auto', self.nn_auto)):
            if clave in propio:
                var.set(bool(propio[clave]))
        for clave, var in (('amin', self.amin), ('amax', self.amax), ('alpha', self.alpha),
                           ('t_lof', self.t_lof), ('z_grupo', self.z_grupo),
                           ('t_amax', self.t_amax), ('z_ruido', self.z_ruido)):
            if clave in propio:
                var.set(str(propio[clave]))
        for clave, var in (('k_comp', self.k_comp), ('k_lof', self.k_lof),
                           ('min_grupo', self.min_grupo), ('repetir', self.repetir)):
            if clave in propio:
                try:
                    var.set(int(propio[clave]))
                except (TypeError, ValueError):
                    pass
        try:
            self.relleno.set(float(propio['relleno']))
        except (KeyError, TypeError, ValueError):
            pass
        for var, valor in zip((self.eje_x, self.eje_y, self.eje_z), propio.get('ejes') or []):
            if isinstance(valor, str) and valor.startswith('PC'):
                var.set(valor)
        self.filtros.restaurar(propio.get('filtros'))
        self.excluidos = {tuple(k) for k in propio.get('excluidos') or [] if len(k) == 2}
        if isinstance(propio.get('angulos'), list) and len(propio['angulos']) == 2:
            try:
                self.angulos = [float(propio['angulos'][0]), float(propio['angulos'][1])]
            except (TypeError, ValueError):
                pass
        try:
            self.zoom = max(0.4, min(3.0, float(propio.get('zoom', self.zoom))))
        except (TypeError, ValueError):
            pass
        self.resultado = None
        self._mostrar_parametros()
        self.b_devolver.configure(state='normal' if self.excluidos else 'disabled')
        self.plano.vaciar('Sesión abierta: pulsa Calcular')

    def campo_agrupacion(self):
        return self._campo_de(self.agrupar.get())

    def _campo_de(self, etiqueta):
        for campo in getattr(self, '_campos', ['archivo']):
            if ETIQUETAS.get(campo, campo) == etiqueta:
                return campo
        return 'archivo'

    def _fallo(self, mensaje, en_lienzo=None):
        """Deja el panel sin resultado y sin un título viejo que ya no corresponde."""
        self.resultado = None
        self.out_valores = None
        self.titulo.configure(text='')
        self.plano.vaciar(en_lienzo or mensaje)
        self.aviso.configure(text=mensaje)
        for vista in (self.v_espectros, self.v_pca, self.v_tabla, self.v_diag):
            vista.vaciar()
        self._dibujar_atipicos()

    def _numero(self, var, por_defecto=None):
        bruto = str(var.get()).strip().replace(',', '.')
        if not bruto:
            return por_defecto
        try:
            return float(bruto)
        except ValueError:
            return por_defecto

    # ---------- selección sobre el gráfico ----------

    def _al_seleccionar(self, indices):
        hay = bool(indices)
        for boton in (self.b_excluir, self.b_solo, self.b_quitar):
            boton.configure(state='normal' if hay else 'disabled')
        self.sel_info.configure(
            text=f'{len(indices)} punto{"s" if len(indices) != 1 else ""} seleccionado'
                 f'{"s" if len(indices) != 1 else ""}.' if hay else 'Nada elegido.')

    def _claves_seleccionadas(self):
        if not self.resultado:
            return []
        return [self.resultado['claves'][i] for i in sorted(self.plano.seleccion)
                if i < len(self.resultado['claves'])]

    def _excluir_seleccion(self):
        self.excluidos |= set(self._claves_seleccionadas())
        self._tras_excluir()

    def _solo_seleccion(self):
        elegidas = set(self._claves_seleccionadas())
        if not elegidas or not self.resultado:
            return
        self.excluidos |= {k for k in self.resultado['claves'] if k not in elegidas}
        self._tras_excluir()

    def _quitar_seleccion(self):
        self.plano.quitar_seleccion()
        self._al_seleccionar([])

    def _devolver_excluidos(self):
        self.excluidos = set()
        self._tras_excluir()

    def _tras_excluir(self):
        self.plano.quitar_seleccion()
        self._al_seleccionar([])
        self.b_devolver.configure(state='normal' if self.excluidos else 'disabled')
        if self.recalcular_solo.get():
            self.calcular()
        else:
            self._marcar_viejo()

    def _filtros_cambiaron(self):
        self._dibujar_histograma()
        if self.recalcular_solo.get():
            self.calcular()
        else:
            self._marcar_viejo()

    def _marcar_viejo(self):
        if not self.resultado:
            self.viejo.configure(text='')
            return
        partes = []
        if self.excluidos:
            partes.append(f'{len(self.excluidos)} espectro'
                          f'{"s" if len(self.excluidos) != 1 else ""} apartado'
                          f'{"s" if len(self.excluidos) != 1 else ""} a mano')
        if self.filtros.activos():
            partes.append('filtros por categoría puestos')
        self.viejo.configure(
            text=('⟳ ' + ' y '.join(partes) + ': el gráfico es del cálculo anterior.')
            if partes else '')
        if partes:
            self.b_recalcular.pack(side='left', padx=(8, 0))
        else:
            self.b_recalcular.pack_forget()

    # ---------- cálculo ----------

    def calcular(self):
        """UMAP puede tardar minutos la primera vez, así que el botón dice que está trabajando."""
        if self.vista.get() == 'umap':
            hay, estado = motor.umap_listo()
            if hay and estado == 'sin compilar':
                self.aviso.configure(
                    text='UMAP se está compilando: la primera vez en este computador tarda unos dos '
                         'minutos y medio. Las siguientes son inmediatas, porque queda guardado.')
                self.root.update_idletasks()
        self.boton.configure(text='Calculando…', state='disabled')
        self.root.update_idletasks()
        try:
            self._calcular()
        finally:
            self.boton.configure(text='Calcular', state='normal')

    def _grupo_de(self, clave):
        """La etiqueta de color: un campo, o dos combinados como hace «× combinar con»."""
        valor = self.almacen.valor(clave, self.campo_agrupacion())
        if self.combinar.get() != SIN_FORMA:
            valor += ' × ' + self.almacen.valor(clave, self._campo_de(self.combinar.get()))
        return valor

    def _calcular(self):
        self.tabla.delete(*self.tabla.get_children())
        self.tabla_out.delete(*self.tabla_out.get_children())
        self.avisos = []
        self.fuera = []
        if not self.almacen.datos:
            self.aviso.configure(text='No hay espectros cargados.')
            return
        elegidos = [self.archivos.get(i) for i in self.archivos.curselection()]
        claves = []
        for clave in sorted(self.almacen.datos):
            if elegidos and clave[0] not in elegidos:
                continue
            if self.sin_blancos.get() and self.almacen.valor(clave, 'tipo').lower().startswith('blanco'):
                continue
            if clave in self.excluidos or not self.filtros.pasa(clave):
                continue
            claves.append(clave)
        claves.sort(key=lambda k: (self._grupo_de(k), k))
        grupos = [self._grupo_de(k) for k in claves]
        if not claves:
            self._fallo('Ningún espectro pasa los filtros.', 'Ningún espectro pasa los filtros')
            return
        try:
            x, Y = self.almacen.matriz(claves)
        except ValueError as e:
            self._fallo(f'No se pudo calcular: {e}', str(e))
            return

        amax_crudo, ruido_crudo = motor.calidad_cruda(x, Y)
        lo, hi = self._numero(self.amin), self._numero(self.amax)
        pasa = np.ones(len(claves), bool)
        if lo is not None:
            pasa &= amax_crudo >= lo
        if hi is not None:
            pasa &= amax_crudo <= hi
        if self.amin_blancos.get():
            pasa |= np.array([self.almacen.valor(k, 'tipo').lower().startswith('blanco')
                              for k in claves])
        if not pasa.all():
            quitados = int((~pasa).sum())
            self.avisos.append(f'el umbral de absorbancia deja fuera {quitados} espectro'
                               f'{"s" if quitados != 1 else ""}')
            self.fuera += [(claves[i], grupos[i], 'umbral de absorbancia', amax_crudo[i])
                           for i in np.where(~pasa)[0]]
            claves = [k for k, p in zip(claves, pasa) if p]
            grupos = [g for g, p in zip(grupos, pasa) if p]
            Y = Y[pasa]
            amax_crudo = amax_crudo[pasa]
            ruido_crudo = ruido_crudo[pasa]

        if len(claves) < 3:
            self._fallo(f'Queda{"n" if len(claves) != 1 else ""} {len(claves)} '
                        f'espectro{"s" if len(claves) != 1 else ""} tras los filtros, y hacen falta tres.',
                        'Hacen falta al menos tres espectros')
            return

        try:
            marcas, extra = self._detectar(x, Y, claves, grupos, amax_crudo, ruido_crudo)
        except ValueError as e:
            self._fallo(f'No se pudo calcular: {e}', str(e))
            return

        descartar = self.accion.get() == 'descartar' or self.excluir.get()
        if descartar and marcas:
            for _vuelta in range(max(1, int(self.repetir.get()))):
                if not marcas:
                    break
                marcados = set(marcas)
                quedan = [i for i in range(len(claves)) if claves[i] not in marcados]
                if len(quedan) < 3:
                    self.avisos.append('no se descartaron: quedarían menos de tres espectros')
                    break
                self.fuera += [(claves[i], grupos[i], marcas[claves[i]], amax_crudo[i])
                               for i in range(len(claves)) if claves[i] in marcados]
                claves = [claves[i] for i in quedan]
                grupos = [grupos[i] for i in quedan]
                Y = Y[quedan]
                amax_crudo = amax_crudo[quedan]
                ruido_crudo = ruido_crudo[quedan]
                self.avisos.append(f'{len(marcados)} espectro{"s" if len(marcados) != 1 else ""} '
                                   f'descartado{"s" if len(marcados) != 1 else ""} y recalculado')
                marcas, extra = self._detectar(x, Y, claves, grupos, amax_crudo, ruido_crudo)
        if self.accion.get() == 'no descartar':
            marcas = {}

        try:
            xr, X = motor.aplicar(x, Y, pasos=self.editor.cadena())
            puntos, ejes, nota = motor.proyeccion(X, self.vista.get(), **self._opciones(len(X)))
        except Exception as e:                       # cadena imposible, o t-SNE/UMAP con pocos puntos
            self._fallo(f'No se pudo calcular: {e}', str(e))
            return

        self.resultado = dict(claves=claves, grupos=grupos, puntos=np.asarray(puntos, float),
                              ejes=ejes, nota=nota, n_puntos=len(xr), marcas=marcas)
        self.avisos = motor.mezcla_prohibida([self.almacen.ficha(k) for k in claves]) + self.avisos
        if self.filtros.resumen():
            self.avisos.append(self.filtros.resumen())
        if self.excluidos:
            self.avisos.append(f'{len(self.excluidos)} espectro'
                               f'{"s" if len(self.excluidos) != 1 else ""} apartado'
                               f'{"s" if len(self.excluidos) != 1 else ""} a mano sobre el gráfico')
        if nota:
            self.avisos.append(nota)
        campo = self.campo_agrupacion()
        etiqueta = ETIQUETAS.get(campo, campo)
        if self.combinar.get() != SIN_FORMA:
            etiqueta += f' × {self.combinar.get()}'
        self.titulo.configure(
            text=f'{len(claves)} espectros · {len(set(grupos))} grupos por {etiqueta} · '
                 f'{len(xr)} puntos · {self.vista.get().upper()} en {self.dims.get()} · '
                 f'{self.editor.resumen()}')
        self.viejo.configure(text='')
        self.b_recalcular.pack_forget()
        self.llenar_tabla()
        self.llenar_atipicos(extra, marcas)
        self._llenar_vistas(xr, X, claves, grupos, marcas)
        self.dibujar()

    def _opciones(self, n):
        """Los parámetros del método, con «auto» resuelto como lo hace el dashboard."""
        a = motor.auto_parametros(n)
        metricas = {'euclídea': 'euclidean', 'coseno': 'cosine', 'correlación': 'correlation'}
        ejes = []
        for var in (self.eje_x, self.eje_y, self.eje_z):
            try:
                ejes.append(max(0, int(var.get().replace('PC', '')) - 1))
            except ValueError:
                ejes.append(len(ejes))
        dims = 3 if self.dims.get() == '3D' else 2
        return dict(
            semilla=int(self.semilla.get()), dims=dims, ejes=ejes[:dims],
            autoescalar=bool(self.autoescalar.get()),
            k_entrada=a['k_entrada'] if self.k_entrada_auto.get() else int(self.k_entrada.get()),
            perplejidad=a['perplejidad'] if self.perp_auto.get()
            else (self._numero(self.perplejidad, 30) or 30),
            iteraciones=a['iteraciones'] if self.iters_auto.get() else int(self.iteraciones.get()),
            lr=a['lr'] if self.lr_auto.get() else (self._numero(self.lr, 200) or 200),
            exageracion=self._numero(self.exageracion, 12) or 12,
            inicio=self.inicio_tsne.get(),
            vecinos=a['vecinos'] if self.nn_auto.get() else int(self.vecinos.get()),
            min_dist=self._numero(self.min_dist, 0.1) or 0.0,
            metrica=metricas.get(self.metrica.get(), 'euclidean'),
            epocas=int(self.epocas.get()))

    def _llenar_vistas(self, xr, X, claves, grupos, marcas):
        colores = self._colores(grupos)
        self.v_espectros.poner(xr, X, grupos, colores, self.editor.resumen())
        k = int(min(15, len(X) - 1, X.shape[1]))
        self.v_pca.poner(xr, motor.pca(X, k=max(2, k)), self.vista.get())
        self.v_diag.poner(X, claves, self.almacen,
                          pie=f'{len(claves)} espectros · {self.editor.resumen()}')
        self.v_tabla.poner(claves, grupos, self.resultado['puntos'], self.almacen, marcas,
                           self.resultado['ejes'])

    @staticmethod
    def _colores(grupos):
        paleta = tema.colores()['categorias']
        return {g: paleta[i % len(paleta)] for i, g in enumerate(sorted(set(grupos)))}

    def _detectar(self, x, Y, claves, grupos, amax_crudo, ruido_crudo=None):
        """Marca atípicos sobre la cadena actual. Devuelve ({clave: por qué}, datos para la tabla)."""
        if ruido_crudo is None:
            ruido_crudo = np.full(len(claves), np.nan)
        _xr, X = motor.aplicar(x, Y, pasos=self.editor.cadena())
        alpha = self._numero(self.alpha, 0.05) or 0.05
        k = self._componentes_auto(X) if self.k_auto.get() else max(1, int(self.k_comp.get()))
        st = motor.estadisticos_outliers(X, k=k, alpha=alpha)
        valores = dict(t2=st['t2'], q=st['q'], amax=amax_crudo, ruido=np.full(len(claves), np.nan),
                       lof=np.full(len(claves), np.nan), t2lim=st['t2lim'], qlim=st['qlim'],
                       gdist=np.full(len(claves), np.nan), gcorr=np.full(len(claves), np.nan))
        marcas = {}

        def marcar(i, por):
            marcas.setdefault(claves[i], [])
            if por not in marcas[claves[i]]:
                marcas[claves[i]].append(por)

        if self.usar_t2.get() and np.isfinite(st['t2lim']):
            for i in np.where(st['t2'] > st['t2lim'])[0]:
                marcar(i, f'T² > {grafico.num(st["t2lim"])}')
        if self.usar_q.get() and np.isfinite(st['qlim']):
            for i in np.where(st['q'] > st['qlim'])[0]:
                marcar(i, 'Q > ' + f'{st["qlim"]:.3g}'.replace('.', ','))
        if self.usar_lof.get():
            if len(X) > 5:
                comp = min(3, len(X) - 1)
                p = motor.pca(X, k=comp)
                valores['lof'] = motor.lof(p.scores[:, :comp], k=min(int(self.k_lof.get()), len(X) - 1))
                umbral = self._numero(self.t_lof, 1.5) or 1.5
                for i in np.where(valores['lof'] > umbral)[0]:
                    marcar(i, 'LOF > ' + f'{umbral:g}'.replace('.', ','))
            else:
                self.avisos.append('el LOF necesita más de 5 espectros')

        if self.usar_gdist.get() or self.usar_gcorr.get():
            etiquetas = self._grupos_atipicos(claves, grupos)
            comp = min(3, max(1, len(X) - 1))
            p = motor.pca(X, k=comp)
            minimo = max(2, int(self.min_grupo.get()))
            zd, zc, saltados = motor.atipicos_por_grupo(p.scores[:, :comp], X, etiquetas, minimo)
            valores['gdist'], valores['gcorr'] = zd, zc
            umbral = self._numero(self.z_grupo, 3.5) or 3.5
            # El número a coma, pero solo el número: un replace sobre toda la frase deja «z dist,».
            u = f'{umbral:g}'.replace('.', ',')
            if self.usar_gdist.get():
                for i in np.where(np.nan_to_num(zd, nan=-np.inf) > umbral)[0]:
                    marcar(i, f'z dist. > {u}')
            if self.usar_gcorr.get():
                for i in np.where(np.nan_to_num(zc, nan=-np.inf) > umbral)[0]:
                    marcar(i, f'z corr. > {u}')
            if saltados:
                self.avisos.append(f'{saltados} grupo{"s" if saltados != 1 else ""} con menos de '
                                   f'{minimo} réplicas: sin criterio por grupo')
            if not int(np.isfinite(zd).sum()):
                self.avisos.append('ningún grupo llega al mínimo de réplicas: el criterio por grupo '
                                   'no marcó nada')

        if self.usar_amax.get():
            umbral = self._numero(self.t_amax, 1.2) or 1.2
            for i in np.where(np.nan_to_num(amax_crudo, nan=-np.inf) > umbral)[0]:
                marcar(i, 'A máx > ' + f'{umbral:g}'.replace('.', ','))
        if self.usar_ruido.get():
            z = motor.z_modificado(np.asarray(ruido_crudo, float))
            valores['ruido'] = z
            umbral = self._numero(self.z_ruido, 3.5) or 3.5
            for i in np.where(np.nan_to_num(z, nan=-np.inf) > umbral)[0]:
                marcar(i, 'ruido z > ' + f'{umbral:g}'.replace('.', ','))
        return {c: ', '.join(v) for c, v in marcas.items()}, valores

    @staticmethod
    def _componentes_auto(X):
        """Las que hacen falta para el 95 % de la varianza, entre 2 y 15 como el dashboard."""
        k = int(min(15, len(X) - 1, X.shape[1]))
        if k < 2:
            return 1
        acum = np.cumsum(motor.pca(X, k=k).varianza)
        return int(max(2, min(k, int(np.searchsorted(acum, 0.95)) + 1)))

    def _grupos_atipicos(self, claves, grupos):
        """«El grupo» son las réplicas de una condición, que es la preparación del proyecto.

        Con «el campo de agrupar» se usa lo que haya en el gráfico, que puede juntar preparaciones
        distintas: útil para mirar, pero entonces la mediana ya no es la del tubo.
        """
        if self.grupo_de.get() == 'el campo de agrupar':
            return list(grupos)
        return [est.preparacion(self.almacen.ficha(c)) for c in claves]

    # ---------- tablas ----------

    def llenar_tabla(self):
        r = self.resultado
        if not r:
            return
        puntos, grupos = r['puntos'], r['grupos']
        nombres = sorted(set(grupos))
        if len(nombres) < 2:
            self.tabla.insert('', 'end', values=('—', '—', '', '',
                                                 'con un solo grupo no hay nada que comparar'))
            return
        for i, a in enumerate(nombres):
            for b in nombres[i + 1:]:
                ia = [k for k, g in enumerate(grupos) if g == a]
                ib = [k for k, g in enumerate(grupos) if g == b]
                sep = motor.separacion(puntos[ia], puntos[ib])
                ctrl = max(self._control(puntos[ia]), self._control(puntos[ib]))
                self.tabla.insert('', 'end', values=(a, b, grafico.num(sep), grafico.num(ctrl),
                                                     self._lectura(sep, ctrl)))

    @staticmethod
    def _control(P):
        """Lo que separan dos mitades del mismo grupo: la vara con la que leer la separación real."""
        if len(P) < 4:
            return float('nan')
        mitad = len(P)//2
        return motor.separacion(P[:mitad], P[mitad:])

    @staticmethod
    def _lectura(sep, ctrl):
        if not np.isfinite(sep):
            return 'faltan espectros para medirlo'
        if not np.isfinite(ctrl):
            return 'sin control: menos de 4 espectros en el grupo'
        if sep <= ctrl:
            return 'no separa más que dos mitades del mismo grupo'
        if sep < 1.5*ctrl:
            return 'separa poco más que el control'
        return 'separa bastante más que el control'

    def llenar_atipicos(self, valores, marcas):
        r = self.resultado
        if not r:
            return
        for clave, grupo, por, amax in self.fuera:
            self.tabla_out.insert('', 'end', values=(clave[1], grupo, '', '', '', '', '', '',
                                                     grafico.num(amax, 4) if np.isfinite(amax) else '',
                                                     f'fuera: {por}'))
        for i, clave in enumerate(r['claves']):
            if clave not in marcas:
                continue

            def cifra(campo, decimales=2, fila=i):
                v = valores.get(campo)
                return '' if v is None or not np.isfinite(v[fila]) \
                    else grafico.num(float(v[fila]), decimales)

            self.tabla_out.insert('', 'end', values=(
                clave[1], r['grupos'][i], grafico.num(valores['t2'][i]),
                f'{valores["q"][i]:.3g}'.replace('.', ','), cifra('lof'),
                cifra('gdist', 1), cifra('gcorr', 1), cifra('ruido', 1),
                grafico.num(valores['amax'][i], 4), marcas[clave]))
        if not self.tabla_out.get_children():
            self.tabla_out.insert('', 'end', values=('ninguno marcado', '', '', '', '', '', '', '', '',
                                                     f'límites: T² {grafico.num(valores["t2lim"])}, '
                                                     f'Q {valores["qlim"]:.3g}'.replace('.', ',')))
        self.out_valores = valores
        self.out_resumen.configure(
            text=f'{len(marcas)} marcado{"s" if len(marcas) != 1 else ""} de {len(r["claves"])} '
                 f'espectros · acción: {self.accion.get()} · límites T² '
                 f'{grafico.num(valores["t2lim"])} y Q ' + f'{valores["qlim"]:.3g}'.replace('.', ',') +
                 '. Los criterios activos se suman: basta uno para marcar.')
        self._dibujar_atipicos()

    def _dibujar_atipicos(self):
        """T² contra Q, que es como el dashboard enseña quién se sale y por dónde."""
        valores, r = self.out_valores, self.resultado
        if not valores or not r:
            grafico.vacio(self.out_lienzo, 'Calcula para ver T² contra Q')
            return
        c = tema.colores()
        self.out_lienzo.delete('all')
        t2, q = np.asarray(valores['t2'], float), np.asarray(valores['q'], float)
        padx = (t2.max() - t2.min())*0.08 or 1e-9
        pady = (q.max() - q.min())*0.08 or 1e-9
        ejes = grafico.ejes(self.out_lienzo, (t2.min() - padx, t2.max() + padx,
                                              q.min() - pady, q.max() + pady),
                            titulo_x='T² de Hotelling', titulo_y='Q (residuo)')
        if ejes is None:
            return
        px, py, caja = ejes
        if np.isfinite(valores['t2lim']) and t2.min() <= valores['t2lim'] <= t2.max():
            x = px(valores['t2lim'])
            self.out_lienzo.create_line(x, caja[1], x, caja[3], fill=c['categorias'][1], dash=(4, 3))
        if np.isfinite(valores['qlim']) and q.min() <= valores['qlim'] <= q.max():
            y = py(valores['qlim'])
            self.out_lienzo.create_line(caja[0], y, caja[2], y, fill=c['categorias'][1], dash=(4, 3))
        marcas = r.get('marcas', {})
        for i, clave in enumerate(r['claves']):
            x, y = px(t2[i]), py(q[i])
            if clave in marcas:
                self.out_lienzo.create_oval(x - 5, y - 5, x + 5, y + 5,
                                            outline=c['categorias'][1], width=2)
            else:
                self.out_lienzo.create_oval(x - 3, y - 3, x + 3, y + 3,
                                            fill=c['categorias'][0], outline='')
        grafico.leyenda(self.out_lienzo, caja, [('dentro', c['categorias'][0]),
                                                ('marcado', c['categorias'][1])])

    # ---------- histograma de absorbancia ----------

    def _dibujar_histograma(self):
        c = tema.colores()
        self.hist.delete('all')
        if not self.almacen.datos:
            grafico.vacio(self.hist, 'A máx de los espectros cargados')
            return
        claves = [k for k in sorted(self.almacen.datos) if self.filtros.pasa(k)]
        try:
            x, Y = self.almacen.matriz(claves) if claves else (None, None)
        except ValueError:
            grafico.vacio(self.hist, 'los espectros no comparten eje')
            return
        if x is None:
            grafico.vacio(self.hist, 'ningún espectro pasa los filtros')
            return
        amax, _ruido = motor.calidad_cruda(x, Y)
        ancho, alto = self.hist.winfo_width(), self.hist.winfo_height()
        if ancho < 40 or alto < 30:
            return
        self._hist_bordes = np.linspace(0, max(1.2, float(np.nanmax(amax))), 25)
        cuenta, _ = np.histogram(amax, bins=self._hist_bordes)
        pico = max(int(cuenta.max()), 1)
        lo, hi = self._numero(self.amin), self._numero(self.amax)
        self._hist_caja = (4, 14, ancho - 4, alto - 12)
        x0, y0, x1, y1 = self._hist_caja
        for i, n in enumerate(cuenta):
            bx0 = x0 + (x1 - x0)*i/len(cuenta)
            bx1 = x0 + (x1 - x0)*(i + 1)/len(cuenta)
            centro = (self._hist_bordes[i] + self._hist_bordes[i + 1])/2
            dentro = (lo is None or centro >= lo) and (hi is None or centro <= hi)
            altura = (y1 - y0)*n/pico
            self.hist.create_rectangle(bx0, y1 - altura, max(bx0 + 1, bx1 - 1), y1,
                                       fill=c['categorias'][0] if dentro else c['rejilla'],
                                       outline='')
        ancho_total = max(self._hist_bordes[-1] - self._hist_bordes[0], 1e-9)
        for valor in (lo, hi):
            if valor is None:
                continue
            t = (valor - self._hist_bordes[0])/ancho_total
            if 0 <= t <= 1:
                x = x0 + (x1 - x0)*t
                self.hist.create_line(x, y0, x, y1, fill=c['categorias'][1], width=2)
        self.hist.create_text(x0, y1 + 2, text=grafico.num(float(self._hist_bordes[0]), 1),
                              anchor='nw', fill=c['tenue'], font=(tema.FUENTE, 7))
        self.hist.create_text(x1, y1 + 2, text=grafico.num(float(self._hist_bordes[-1]), 1),
                              anchor='ne', fill=c['tenue'], font=(tema.FUENTE, 7))
        self.hist.create_text((x0 + x1)/2, 2, text=f'A máx de {len(amax)} espectros', anchor='n',
                              fill=c['tenue'], font=(tema.FUENTE, 7))

    def _clic_histograma(self, evento):
        """Como en el dashboard: la barra pulsada se conserva, el límite va a su borde de fuera."""
        bordes = getattr(self, '_hist_bordes', None)
        caja = getattr(self, '_hist_caja', None)
        if bordes is None or caja is None:
            return
        x0, _y0, x1, _y1 = caja
        t = (evento.x - x0)/max(x1 - x0, 1e-9)
        if not 0 <= t <= 1:
            return
        i = min(int(t*(len(bordes) - 1)), len(bordes) - 2)
        if self.hist_que.get() == 'mínimo':
            self.amin.set(grafico.num(float(bordes[i]), 3))
        else:
            self.amax.set(grafico.num(float(bordes[i + 1]), 3))
        self._dibujar_histograma()
        self._marcar_viejo()

    # ---------- dibujo ----------

    @property
    def angulos(self):
        return self.plano.angulos

    @angulos.setter
    def angulos(self, valor):
        self.plano.angulos = list(valor)

    @property
    def zoom(self):
        return self.plano.zoom3d

    @zoom.setter
    def zoom(self, valor):
        self.plano.zoom3d = float(valor)

    def dibujar(self):
        r = self.resultado
        if not r:
            self.plano.vaciar()
            return
        simbolos, formas = self._formas(r['claves'])
        self.plano.tam_punto = int(self.tam_punto.get())
        self.plano.opacidad = float(self.opacidad.get())
        self.plano.con_elipses = bool(self.con_elipses.get())
        self.plano.modo_elipse = MODOS_ELIPSE.get(self.modo_elipse.get(), 'c95')
        self.plano.relleno = float(self.relleno.get())
        self.plano.poner(r['puntos'], r['grupos'], [k[1] for k in r['claves']],
                         self._colores(r['grupos']), r['ejes'],
                         marcados={k[1] for k in r['marcas']}, simbolos=simbolos, formas=formas)
        self.plano.dibujar()
        self.aviso.configure(text=self._texto_aviso())

    def _formas(self, claves):
        if self.forma_por.get() == SIN_FORMA:
            return [], []
        campo = self._campo_de(self.forma_por.get())
        valores = sorted({self.almacen.valor(k, campo) for k in claves})
        cual = {v: SIMBOLOS[i % len(SIMBOLOS)] for i, v in enumerate(valores)}
        return [cual[self.almacen.valor(k, campo)] for k in claves], list(cual.items())

    def _texto_aviso(self):
        base = ('La distancia en el gráfico es descriptiva. Léela contra la columna «control: mitades», '
                'que es lo que separan dos mitades del mismo grupo: si el control es mayor, dentro del '
                'grupo hay más variación que entre grupos.')
        if self.plano.en_3d():
            base += (' Arrastra para girar la caja, rueda para acercar, doble clic para volver a la '
                     'vista inicial. En tres dimensiones no se dibujan las elipses: una silueta de '
                     'elipsoide se lee como separación y no lo es. La separación de la tabla se mide '
                     'sobre las tres componentes, así que no da lo mismo que en 2D.')
        else:
            base += (' Con el cursor en «Lazo» o «Caja» se eligen puntos sobre el gráfico; un clic en '
                     'una entrada de la leyenda esconde ese grupo.')
        if self.resultado and self.resultado.get('marcas'):
            n = len(self.resultado['marcas'])
            base += (' El espectro con anillo hueco está marcado como atípico y sigue dentro del '
                     'cálculo.' if n == 1 else
                     f' Los {n} espectros con anillo hueco están marcados como atípicos y siguen '
                     'dentro del cálculo.')
        if not self.avisos:
            return base
        return ' · '.join(f'⚠ {a}' for a in self.avisos) + '\n' + base

    def _exportar_csv(self):
        if not self.v_tabla.filas:
            messagebox.showinfo('Exportar', 'Calcula antes: todavía no hay tabla que guardar.')
            return
        ruta = filedialog.asksaveasfilename(
            title='Guardar la tabla', defaultextension='.csv',
            initialfile='ftir_tabla.csv', filetypes=[('CSV', '*.csv')])
        if not ruta:
            return
        n = self.v_tabla.exportar(ruta)
        messagebox.showinfo('Exportar', f'{n} filas guardadas en\n{ruta}')


def _corto(v):
    """Un número para una caja de texto: con coma y sin ceros de relleno."""
    return grafico.num(float(v), 3).rstrip('0').rstrip(',')
