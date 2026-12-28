"""Pestaña Datos: qué planillas hay, qué espectros trae cada una y cómo se ven.

Abrir un .xlsx tarda (openpyxl lee hoja por hoja), así que va en un hilo y la interfaz sigue viva.
El eje se dibuja de mayor a menor número de onda, como es costumbre en infrarrojo.
"""

from queue import Empty, Queue
from threading import Thread
import tkinter as tk
from tkinter import filedialog, ttk

from FTIR_Datos import planillas
from FTIR_Tema import grafico, tema


class Panel:
    def __init__(self, root, parent, almacen):
        self.root = root
        self.almacen = almacen
        self.cola = Queue()
        self.trabajo = None
        self.espectros = {}
        self.planilla = None
        self.inv = almacen.inv
        self.lista, self.carpeta = planillas.listar()

        parent.columnconfigure(1, weight=1)
        parent.rowconfigure(0, weight=1)

        izq = ttk.Frame(parent, padding=(0, 8, 12, 8))
        izq.grid(row=0, column=0, sticky='ns')
        izq.rowconfigure(1, weight=1)
        izq.rowconfigure(4, weight=2)

        ttk.Label(izq, text='Planillas', style='Heading.TLabel').grid(row=0, column=0, sticky='w')
        self.tabla = ttk.Treeview(izq, columns=('n',), show='tree headings', height=9, selectmode='browse')
        self.tabla.heading('#0', text='Archivo')
        self.tabla.heading('n', text='Hojas')
        self.tabla.column('#0', width=190, anchor='w')
        self.tabla.column('n', width=60, anchor='e')
        self.tabla.grid(row=1, column=0, sticky='nsew', pady=(4, 6))
        self.tabla.bind('<<TreeviewSelect>>', self.elegir_planilla)

        barra = ttk.Frame(izq)
        barra.grid(row=2, column=0, sticky='ew')
        ttk.Button(barra, text='Otra carpeta…', command=self.otra_carpeta).pack(side='left')
        ttk.Button(barra, text='Recargar', command=self.recargar).pack(side='left', padx=(6, 0))

        ttk.Label(izq, text='Espectros', style='Heading.TLabel').grid(row=3, column=0, sticky='w', pady=(12, 0))
        self.hojas = tk.Listbox(izq, selectmode='extended', height=14, exportselection=False,
                                activestyle='none', highlightthickness=1)
        self.hojas.grid(row=4, column=0, sticky='nsew', pady=(4, 0))
        self.hojas.bind('<<ListboxSelect>>', lambda _e: self.dibujar())

        der = ttk.Frame(parent, padding=(0, 8, 0, 8))
        der.grid(row=0, column=1, sticky='nsew')
        der.rowconfigure(1, weight=1)
        der.columnconfigure(0, weight=1)

        self.titulo = ttk.Label(der, text='', style='Summary.TLabel')
        self.titulo.grid(row=0, column=0, sticky='w', pady=(0, 4))
        self.lienzo = tk.Canvas(der, highlightthickness=1, height=320,
                                 background=tema.colores()['superficie'])
        self.lienzo.grid(row=1, column=0, sticky='nsew')
        self.lienzo.bind('<Configure>', lambda _e: self.dibujar())
        self.ficha = ttk.Label(der, text='', style='Sub.TLabel', justify='left', anchor='w')
        self.ficha.grid(row=2, column=0, sticky='ew', pady=(8, 0))

        self.estado = ttk.Label(parent, text='', style='Sub.TLabel')
        self.estado.grid(row=1, column=0, columnspan=2, sticky='w', pady=(6, 0))

        tema.observar(self.recolorear)
        self.recolorear(tema.colores())
        self.poblar()

    # ---------- datos ----------

    @property
    def busy(self):
        return self.trabajo is not None

    def poblar(self):
        self.tabla.delete(*self.tabla.get_children())
        for p in self.lista:
            self.tabla.insert('', 'end', iid=p.nombre, text=p.nombre, values=('—',))
        n = len(self.lista)
        self.estado.configure(text=f'{n} planilla{"s" if n != 1 else ""} en {self.carpeta}'
                              if n else f'No hay planillas .xlsx en {self.carpeta}')

    def recargar(self):
        if self.busy:
            return
        self.lista, self.carpeta = planillas.listar(self.carpeta)
        self.espectros = {}
        self.hojas.delete(0, 'end')
        self.lienzo.delete('all')
        self.poblar()

    def otra_carpeta(self):
        if self.busy:
            return
        elegida = filedialog.askdirectory(parent=self.root, title='Carpeta con las planillas JASCO',
                                          initialdir=str(self.carpeta))
        if elegida:
            self.lista, self.carpeta = planillas.listar(elegida)
            self.espectros = {}
            self.hojas.delete(0, 'end')
            self.lienzo.delete('all')
            self.poblar()

    def elegir_planilla(self, _evento=None):
        if self.busy:
            return
        sel = self.tabla.selection()
        if not sel:
            return
        self.planilla = next((p for p in self.lista if p.nombre == sel[0]), None)
        if self.planilla is None:
            return
        self.hojas.delete(0, 'end')
        self.lienzo.delete('all')
        self.ficha.configure(text='')
        self.estado.configure(text=f'Leyendo {self.planilla.ruta.name}…')
        self.trabajo = Thread(target=self._leer, args=(self.planilla,), daemon=True)
        self.trabajo.start()
        self.root.after(80, self._revisar)

    def _leer(self, p):
        try:
            self.cola.put(('ok', p, planillas.abrir(p)))
        except Exception as e:                                  # planilla corrupta o abierta en Excel
            self.cola.put(('error', p, f'{type(e).__name__}: {e}'))

    def _revisar(self):
        try:
            clase, p, carga = self.cola.get_nowait()
        except Empty:
            self.root.after(80, self._revisar)
            return
        self.trabajo = None
        if clase == 'error':
            self.estado.configure(text=f'No se pudo leer {p.ruta.name} · {carga}')
            return
        self.espectros = carga
        self.almacen.poner(p.nombre, carga)
        self.tabla.set(p.nombre, 'n', p.n)
        for hoja in p.hojas:
            self.hojas.insert('end', hoja)
        igual = planillas.mismo_eje(carga)
        partes = [f'{p.ruta.name}: {p.n} espectros']
        if p.vacias:
            partes.append(f'{p.vacias} hoja{"s" if p.vacias != 1 else ""} sin datos')
        if p.aviso:
            partes.append(p.aviso)
        elif not igual:
            partes.append('las hojas no comparten el mismo eje')
        self.estado.configure(text=' · '.join(partes))
        if p.hojas:
            self.hojas.selection_set(0)
            self.dibujar()

    # ---------- dibujo ----------

    def seleccion(self):
        return [self.hojas.get(i) for i in self.hojas.curselection()]

    def recolorear(self, c):
        self.lienzo.configure(background=c['superficie'], highlightbackground=c['linea'])
        self.hojas.configure(background=c['superficie'], foreground=c['tinta'],
                             selectbackground=c['seleccion'], selectforeground=c['tinta'],
                             highlightbackground=c['linea'])
        self.dibujar()

    def dibujar(self):
        c = tema.colores()
        lz = self.lienzo
        lz.delete('all')
        elegidas = [h for h in self.seleccion() if h in self.espectros]
        if not elegidas:
            grafico.vacio(lz, 'Elige uno o más espectros')
            self.titulo.configure(text='')
            self.ficha.configure(text='')
            return

        series = [self.espectros[h] for h in elegidas]
        xmin = min(float(s[0].min()) for s in series)
        xmax = max(float(s[0].max()) for s in series)
        ymin = min(float(s[1].min()) for s in series)
        ymax = max(float(s[1].max()) for s in series)
        if ymax - ymin < 1e-9:
            ymax = ymin + 1e-9
        margen_y = (ymax - ymin)*0.06
        ymin, ymax = ymin - margen_y, ymax + margen_y

        ejes = grafico.ejes(lz, (xmin, xmax, ymin, ymax), titulo_x='Número de onda (cm⁻¹)',
                            titulo_y='Absorbancia', invertir_x=True)
        if ejes is None:
            return
        px, py, _caja = ejes

        paleta = c['categorias']
        for i, (hoja, (xs, ys)) in enumerate(zip(elegidas, series)):
            puntos = []
            for xv, yv in zip(xs, ys):
                puntos += [px(float(xv)), py(float(yv))]
            lz.create_line(*puntos, fill=paleta[i % len(paleta)], width=1.4, smooth=False)

        self.titulo.configure(text=f'{len(elegidas)} espectro{"s" if len(elegidas) != 1 else ""} · '
                                   f'{xmax:,.0f}–{xmin:,.0f} cm⁻¹ · A de {ymin + margen_y:.4f} a '
                                   f'{ymax - margen_y:.4f}'.replace(',', '.'))
        self.ficha.configure(text=self._ficha(elegidas))

    def _ficha(self, elegidas):
        if self.planilla is None or len(elegidas) != 1:
            return 'Selecciona un solo espectro para ver su ficha del inventario.' if len(elegidas) > 1 else ''
        fila = planillas.metadatos(self.inv, self.planilla.nombre, elegidas[0])
        if fila is None:
            return f'{elegidas[0]} · sin ficha en el inventario del proyecto.'
        campos = [('tipo', 'tipo'), ('concentración', 'conc_log10_nominal'), ('portaobjetos', 'portaobjetos'),
                  ('medio', 'medio'), ('código', 'codigo_muestra'), ('hora', 'hora_medicion'),
                  ('réplica', 'replica'), ('acumulaciones', 'acumulaciones'),
                  ('A máx 1800–900', 'A_max_1800_900'), ('SNR amida I', 'SNR_amideI')]
        partes = [f'{etiqueta} {fila[clave]}' for etiqueta, clave in campos if fila.get(clave)]
        nota = fila.get('nota') or ''
        return f'{elegidas[0]} · ' + ' · '.join(partes) + (f'\n{nota}' if nota else '')
