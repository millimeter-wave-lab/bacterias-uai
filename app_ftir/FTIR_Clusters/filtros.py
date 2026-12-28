"""Elegir qué espectros entran al cálculo, por categoría: tipo, portaobjetos, medio, concentración…

Es la sección «2 · Selección de puntos» del dashboard. Cada campo del inventario con más de un valor
se ofrece con una casilla por valor y el número de espectros que hay de cada uno. Un campo con todas
sus casillas puestas no filtra nada, así que no se guarda ni se nombra en los avisos.

Al final va siempre «espectro», una casilla por hoja. Es el único filtro que sirve cuando la planilla
no está en el inventario, que es cuando todos los demás campos valen «(sin dato)» y no distinguen
nada: sin él la sección aparecería vacía justo cuando más falta hace.
"""

import tkinter as tk
from tkinter import ttk

from FTIR_Datos.almacen import CAMPOS, ETIQUETAS
from FTIR_Tema import tema


HOJA = 'hoja'                               # campo que no viene del inventario: el nombre del espectro
NOMBRE_HOJA = 'espectro'                    # cómo se llama en la pantalla
PLEGAR = 12                                 # a partir de aquí la lista nace plegada


class Filtros(ttk.Frame):
    def __init__(self, parent, almacen, al_cambiar=None):
        super().__init__(parent)
        self.almacen = almacen
        self.al_cambiar = al_cambiar
        self.vars = {}                      # (campo, valor) -> BooleanVar
        self.apagados = {}                  # campo -> set de valores apagados, sobrevive a refrescar
        self.abierto = {}                   # campo -> si su lista está desplegada
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

        self.lienzo = tk.Canvas(self, highlightthickness=0, width=230)
        self.lienzo._tema_propio = True   # su fondo es el del marco, no el de un gráfico
        barra = ttk.Scrollbar(self, orient='vertical', command=self.lienzo.yview)
        self.dentro = ttk.Frame(self.lienzo)
        self.ventana = self.lienzo.create_window((0, 0), window=self.dentro, anchor='nw')
        self.lienzo.configure(yscrollcommand=barra.set)
        self.lienzo.grid(row=0, column=0, sticky='nsew')
        barra.grid(row=0, column=1, sticky='ns')
        self.dentro.bind('<Configure>',
                         lambda _e: self.lienzo.configure(scrollregion=self.lienzo.bbox('all')))
        self.lienzo.bind('<Configure>',
                         lambda e: self.lienzo.itemconfigure(self.ventana, width=e.width))
        self.lienzo.bind('<MouseWheel>',
                         lambda e: self.lienzo.yview_scroll(-1 if e.delta > 0 else 1, 'units'))
        tema.observar(lambda c: self.lienzo.configure(background=c['fondo']))
        self.lienzo.configure(background=tema.colores()['fondo'])
        self.refrescar()

    # ---------- contenido ----------

    def _de(self, clave, campo):
        return clave[1] if campo == HOJA else self.almacen.valor(clave, campo)

    def _valores(self):
        """{campo: {valor: cuántos espectros}} de lo que hay cargado, solo campos que distinguen algo."""
        salida = {}
        for campo in (*CAMPOS, HOJA):
            cuenta = {}
            for clave in self.almacen.datos:
                cuenta[self._de(clave, campo)] = cuenta.get(self._de(clave, campo), 0) + 1
            if len(cuenta) > 1:
                salida[campo] = dict(sorted(cuenta.items()))
        return salida

    def refrescar(self):
        for hijo in self.dentro.winfo_children():
            hijo.destroy()
        self.vars = {}
        datos = self._valores()
        if not datos:
            texto = ('Carga espectros para filtrarlos por categoría.' if not self.almacen.datos else
                     f'Los {len(self.almacen.datos)} espectros cargados no se distinguen por ningún '
                     f'campo: hay un solo espectro, o la planilla no está en el inventario.')
            ttk.Label(self.dentro, text=texto, style='Sub.TLabel', wraplength=210,
                      justify='left').grid(sticky='w')
            return
        fila = 0
        del_inventario = [c for c in datos if c != HOJA]
        if not del_inventario:
            ttk.Label(self.dentro, wraplength=210, justify='left', style='Sub.TLabel',
                      text='Esta planilla no está en el inventario: sus espectros no traen tipo, '
                           'portaobjetos ni medio, así que solo se pueden elegir uno a uno. Con '
                           'Archivo → «Cargar metadatos (CSV)…» se les añaden campos propios.')\
                .grid(row=fila, column=0, sticky='ew', pady=(0, 8))
            fila += 1
        for campo, cuenta in datos.items():
            caja = ttk.Frame(self.dentro)
            caja.grid(row=fila, column=0, sticky='ew', pady=(0, 6))
            caja.columnconfigure(0, weight=1)
            cabecera = ttk.Frame(caja)
            cabecera.grid(row=0, column=0, sticky='ew')
            # Si «espectro» es lo único que hay, nace abierto: plegarlo dejaría la sección vacía.
            abierto = self.abierto.setdefault(campo, len(cuenta) <= PLEGAR or not del_inventario)
            titulo = (NOMBRE_HOJA if campo == HOJA else ETIQUETAS.get(campo, campo)).capitalize()
            if len(cuenta) > PLEGAR:
                ttk.Button(cabecera, text=f'{"▾" if abierto else "▸"} {titulo} ({len(cuenta)})',
                           style='Enlace.TButton',
                           command=lambda c=campo: self._plegar(c)).pack(side='left')
            else:
                ttk.Label(cabecera, text=titulo, style='Heading3.TLabel').pack(side='left')
            ttk.Button(cabecera, text='todos', width=6,
                       command=lambda c=campo: self._todos(c, True)).pack(side='right')
            ttk.Button(cabecera, text='ninguno', width=8,
                       command=lambda c=campo: self._todos(c, False)).pack(side='right', padx=2)
            for i, (valor, n) in enumerate(cuenta.items(), start=1):
                var = tk.BooleanVar(value=valor not in self.apagados.get(campo, set()))
                self.vars[(campo, valor)] = var
                if not abierto:
                    continue                      # la casilla sigue contando aunque no se vea
                etiqueta = f'{valor}  ({n})' if campo != HOJA else str(valor)
                ttk.Checkbutton(caja, text=etiqueta, variable=var,
                                command=self._cambio).grid(row=i, column=0, sticky='w', padx=(8, 0))
            if not abierto:
                fuera = len(self.apagados.get(campo, set()))
                ttk.Label(caja, style='Sub.TLabel', padding=(8, 0),
                          text=f'{len(cuenta) - fuera} de {len(cuenta)} dentro')\
                    .grid(row=1, column=0, sticky='w')
            fila += 1

    def _plegar(self, campo):
        self.abierto[campo] = not self.abierto.get(campo, True)
        self.refrescar()

    def _todos(self, campo, encendido):
        for (c, _v), var in self.vars.items():
            if c == campo:
                var.set(encendido)
        self._cambio()

    def _cambio(self):
        self.apagados = {}
        for (campo, valor), var in self.vars.items():
            if not var.get():
                self.apagados.setdefault(campo, set()).add(valor)
        if self.al_cambiar:
            self.al_cambiar()

    # ---------- uso ----------

    def activos(self):
        """{campo: set de valores apagados}, solo de los campos donde se apagó algo."""
        return {c: set(v) for c, v in self.apagados.items() if v}

    def pasa(self, clave):
        for campo, fuera in self.apagados.items():
            if fuera and self._de(clave, campo) in fuera:
                return False
        return True

    def resumen(self):
        """Cómo contarlo en el aviso del gráfico; vacío si no se está filtrando nada."""
        partes = []
        for campo, fuera in sorted(self.activos().items()):
            if campo == HOJA and len(fuera) > 3:
                partes.append(f'{len(fuera)} espectros elegidos a mano fuera')
            else:
                nombre = NOMBRE_HOJA if campo == HOJA else ETIQUETAS.get(campo, campo)
                partes.append(f'{nombre}: fuera {", ".join(sorted(fuera))}')
        return ' · '.join(partes)

    # ---------- sesión ----------

    def estado(self):
        return {c: sorted(v) for c, v in self.activos().items()}

    def restaurar(self, guardado):
        self.apagados = {c: set(v) for c, v in (guardado or {}).items() if v}
        self.refrescar()
