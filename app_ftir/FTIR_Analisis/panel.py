"""Pestaña Análisis: ¿esta comparación se sostiene, o no hay con qué verla?

Esto es lo que el dashboard no hace. Allí se ve si dos nubes se separan; aquí se responde si esa
separación aguanta permutar las etiquetas entre preparaciones, y antes de eso, si el escenario tiene
siquiera potencia para mostrar algo. Con un blanco contra cinco preparaciones el p más bajo posible es
0,17: aunque la separación fuera perfecta, nunca saldría significativa, y decirlo es el resultado.

Las reglas del proyecto están metidas en la interfaz, no en una nota al pie: hay que elegir un
portaobjetos y un medio, no existe la opción de mezclarlos, y la cadena se fija antes de calcular.
"""

import csv
import tkinter as tk
from tkinter import filedialog, ttk

import numpy as np

from FTIR_Clusters.cadena import PREAJUSTES
from FTIR_Motor import estadistica as est
from FTIR_Motor import motor
from FTIR_Tema import grafico


class Panel:
    def __init__(self, root, parent, almacen):
        self.root = root
        self.almacen = almacen
        self.resultado = None
        self.filas_csv = []

        parent.columnconfigure(1, weight=1)
        parent.rowconfigure(0, weight=1)

        izq = ttk.Frame(parent, padding=(0, 8, 12, 8))
        izq.grid(row=0, column=0, sticky='ns')
        izq.columnconfigure(0, weight=1)

        marco = ttk.LabelFrame(izq, text='Comparación', padding=(8, 6, 8, 8))
        marco.grid(row=0, column=0, sticky='ew')
        marco.columnconfigure(1, weight=1)
        self.clase_a = tk.StringVar()
        self.clase_b = tk.StringVar()
        self.portaobjetos = tk.StringVar()
        self.medio = tk.StringVar()
        self.fecha = tk.StringVar(value='(cada fecha por separado)')
        self.combos = {}
        filas = (('Clase', self.clase_a), ('Contra', self.clase_b),
                 ('Portaobjetos', self.portaobjetos), ('Medio', self.medio), ('Fecha', self.fecha))
        for i, (etiqueta, var) in enumerate(filas):
            ttk.Label(marco, text=etiqueta).grid(row=i, column=0, sticky='w', pady=2)
            c = ttk.Combobox(marco, textvariable=var, state='readonly', width=22)
            c.grid(row=i, column=1, sticky='ew', pady=2)
            self.combos[etiqueta] = c

        cadena = ttk.LabelFrame(izq, text='Cadena, fijada de antemano', padding=(8, 6, 8, 8))
        cadena.grid(row=1, column=0, sticky='ew', pady=(8, 0))
        cadena.columnconfigure(0, weight=1)
        self.preajuste = tk.StringVar(value=list(PREAJUSTES)[0])
        ttk.Combobox(cadena, textvariable=self.preajuste, state='readonly',
                     values=list(PREAJUSTES), width=24).grid(row=0, column=0, sticky='ew')
        ttk.Label(cadena, text='La D es la de referencia del proyecto. Elegirla después de ver los '
                               'resultados convierte el p en un número sin valor.',
                  style='Sub.TLabel', wraplength=230, justify='left')\
            .grid(row=1, column=0, sticky='w', pady=(6, 0))

        self.boton = ttk.Button(izq, text='Analizar', style='Accent.TButton', command=self.analizar)
        self.boton.grid(row=2, column=0, sticky='ew', pady=(10, 0))
        self.boton_csv = ttk.Button(izq, text='Guardar tabla (.csv)', command=self.guardar,
                                    state='disabled')
        self.boton_csv.grid(row=3, column=0, sticky='ew', pady=(6, 0))

        der = ttk.Frame(parent, padding=(0, 8, 0, 8))
        der.grid(row=0, column=1, sticky='nsew')
        der.columnconfigure(0, weight=1)
        der.rowconfigure(1, weight=2)
        der.rowconfigure(3, weight=1)

        self.veredicto = ttk.Label(der, text='', style='Summary.TLabel', wraplength=820, justify='left')
        self.veredicto.grid(row=0, column=0, sticky='ew')
        self.informe = tk.Text(der, height=12, wrap='word', relief='flat', highlightthickness=1,
                               padx=10, pady=8)
        self.informe.grid(row=1, column=0, sticky='nsew', pady=(6, 0))
        self.informe.configure(state='disabled')

        ttk.Label(der, text='Preparaciones (la unidad independiente)', style='Heading.TLabel')\
            .grid(row=2, column=0, sticky='w', pady=(10, 2))
        self.tabla = ttk.Treeview(der, columns=('prep', 'clase', 'conc', 'n', 'amax'),
                                  show='headings', height=6)
        for col, texto, ancho in (('prep', 'Preparación', 330), ('clase', 'Clase', 160),
                                  ('conc', 'Concentración', 110), ('n', 'Espectros', 80),
                                  ('amax', 'A máx mediana', 110)):
            self.tabla.heading(col, text=texto)
            self.tabla.column(col, width=ancho, anchor='w' if col in ('prep', 'clase') else 'e')
        self.tabla.grid(row=3, column=0, sticky='nsew')

        self.almacen.observar(self.refrescar)
        self.refrescar()

    # ---------- estado ----------

    def _valores(self, campo):
        vistos = sorted({(self.almacen.ficha(k).get(campo) or '').strip()
                         for k in self.almacen.datos} - {''})
        return vistos

    def refrescar(self):
        tipos = self._valores('tipo')
        self.combos['Clase'].configure(values=tipos)
        self.combos['Contra'].configure(values=tipos)
        if self.clase_a.get() not in tipos:
            self.clase_a.set(tipos[0] if tipos else '')
        if self.clase_b.get() not in tipos or self.clase_b.get() == self.clase_a.get():
            otros = [t for t in tipos if t != self.clase_a.get()]
            self.clase_b.set(otros[0] if otros else '')
        for etiqueta, campo in (('Portaobjetos', 'portaobjetos'), ('Medio', 'medio')):
            vals = self._valores(campo)
            self.combos[etiqueta].configure(values=vals)        # sin «todos»: no se mezclan
            var = self.portaobjetos if campo == 'portaobjetos' else self.medio
            if var.get() not in vals:
                var.set(vals[0] if vals else '')
        fechas = sorted({(self.almacen.ficha(k).get('fecha') or '')[:10] for k in self.almacen.datos} - {''})
        self.combos['Fecha'].configure(values=['(cada fecha por separado)'] + fechas)
        if self.fecha.get() not in ['(cada fecha por separado)'] + fechas:
            self.fecha.set('(cada fecha por separado)')
        if not self.almacen.datos:
            self._escribir('Abre una planilla en la pestaña Datos.\n\nAquí se responde si una '
                           'comparación se sostiene: cuántas preparaciones hay por clase, cuál es el '
                           'p más bajo que ese diseño permite alcanzar, y qué p sale al permutar las '
                           'etiquetas entre preparaciones.')
            self.veredicto.configure(text='')

    def estado(self):
        return {'clase_a': self.clase_a.get(), 'clase_b': self.clase_b.get(),
                'portaobjetos': self.portaobjetos.get(), 'medio': self.medio.get(),
                'fecha': self.fecha.get(), 'preajuste': self.preajuste.get()}

    def restaurar(self, d):
        d = d or {}
        self.refrescar()                         # primero las listas, si no los valores no entran
        for clave, var in (('clase_a', self.clase_a), ('clase_b', self.clase_b),
                           ('portaobjetos', self.portaobjetos), ('medio', self.medio),
                           ('fecha', self.fecha)):
            if d.get(clave):
                var.set(d[clave])
        if d.get('preajuste') in PREAJUSTES:
            self.preajuste.set(d['preajuste'])
        self.resultado = None
        self.filas_csv = []
        self.boton_csv.configure(state='disabled')
        self.veredicto.configure(text='')
        self._escribir('Sesión abierta: pulsa Analizar.')

    def _escribir(self, texto):
        self.informe.configure(state='normal')
        self.informe.delete('1.0', 'end')
        self.informe.insert('1.0', texto)
        self.informe.configure(state='disabled')

    # ---------- análisis ----------

    def seleccion(self, fecha=None):
        """Las claves que cumplen el escenario, con su ficha."""
        salida = []
        for clave in sorted(self.almacen.datos):
            f = self.almacen.ficha(clave)
            tipo = (f.get('tipo') or '').strip()
            if tipo not in (self.clase_a.get(), self.clase_b.get()):
                continue
            if (f.get('portaobjetos') or '').strip() != self.portaobjetos.get():
                continue
            if (f.get('medio') or '').strip() != self.medio.get():
                continue
            if fecha and (f.get('fecha') or '')[:10] != fecha:
                continue
            salida.append((clave, f))
        return salida

    def analizar(self):
        self.boton.configure(text='Analizando…', state='disabled')
        self.root.update_idletasks()
        try:
            self._analizar()
        finally:
            self.boton.configure(text='Analizar', state='normal')

    def _analizar(self):
        self.tabla.delete(*self.tabla.get_children())
        self.filas_csv = []
        self.boton_csv.configure(state='disabled')
        self.resultado = None
        if self.clase_a.get() == self.clase_b.get() or not self.clase_a.get():
            self.veredicto.configure(text='Elige dos clases distintas.')
            self._escribir('')
            return

        if self.fecha.get().startswith('('):
            fechas = sorted({f.get('fecha', '')[:10] for _c, f in self.seleccion()} - {''})
        else:
            fechas = [self.fecha.get()]
        if not fechas:
            self.veredicto.configure(text='Ningún espectro cumple ese escenario.')
            self._escribir('No hay espectros con ese portaobjetos y ese medio entre los abiertos.')
            return

        partes = []
        veredictos = []
        for fecha in fechas:
            texto, cabecera = self._una_fecha(fecha)
            partes.append(texto)
            if cabecera:
                veredictos.append(cabecera)
        self.veredicto.configure(text='   '.join(veredictos) if veredictos else 'Sin resultados.')
        self._escribir('\n\n'.join(partes))
        if self.filas_csv:
            self.boton_csv.configure(state='normal')

    def _una_fecha(self, fecha):
        datos = self.seleccion(fecha)
        clases = {}
        for clave, f in datos:
            clases.setdefault((f.get('tipo') or '').strip(), []).append((clave, f))
        if len(clases) < 2:
            return (f'{fecha}: solo hay una de las dos clases con ese portaobjetos y medio '
                    f'({", ".join(clases) or "ninguna"}). No hay comparación que hacer.'), ''

        claves = [c for c, _f in datos]
        fichas = [f for _c, f in datos]
        try:
            x, Y = self.almacen.matriz(claves)
        except ValueError as e:
            return f'{fecha}: {e}', ''

        pasos = [dict(b, params=dict(b['params'])) for b in PREAJUSTES[self.preajuste.get()]]
        try:
            _xr, X = motor.aplicar(x, Y, pasos=pasos)
        except Exception as e:
            return f'{fecha}: no se pudo aplicar la cadena ({e}).', ''

        grupos = [(f.get('tipo') or '').strip() for f in fichas]
        preps = [est.preparacion(f) for f in fichas]
        try:
            r = est.analizar(X.astype(np.float32), grupos, preps)
        except ValueError as e:
            return f'{fecha}: {e}', ''

        amax, _ruido = motor.calidad_cruda(x, Y)
        self._llenar_tabla(fecha, claves, fichas, preps, grupos, amax)

        por_clase = ' y '.join(f'{n} de {c}' for c, n in r['preparaciones_por_clase'].items())
        cabeza = f'{fecha}: '
        lineas = [f'{fecha} · {self.portaobjetos.get()} · {self.medio.get()} · '
                  f'{self.clase_a.get()} contra {self.clase_b.get()}',
                  f'{r["n_espectros"]} espectros en {len(r["preparaciones"])} preparaciones '
                  f'({por_clase}). La unidad es la preparación: las réplicas son espectros del mismo '
                  f'tubo y no cuentan como muestras distintas.']

        concs = {}
        for f, g in zip(fichas, grupos):
            concs.setdefault(g, set()).add((f.get('conc_log10_nominal') or '—').strip() or '—')
        lineas.append('Concentraciones: ' + ' · '.join(f'{c}: {", ".join(sorted(v))}'
                                                       for c, v in concs.items()))

        if not r['evaluable']:
            cabeza += f'no es evaluable (el p más bajo posible es {grafico.num(r["p_min"])})'
            lineas.append(f'NO ES EVALUABLE. Con {len(r["preparaciones"])} preparaciones repartidas '
                          f'así, solo hay {r["n_asignaciones_posibles"]:.0f} formas distintas de '
                          f'asignar las clases, de modo que el p más bajo alcanzable es '
                          f'{grafico.num(r["p_min"], 3)}: por encima de 0,05. Aunque la separación fuera perfecta, '
                          f'no podría salir significativa. No informo ningún p. Esto no se arregla '
                          f'midiendo más réplicas del mismo tubo: hacen falta más preparaciones '
                          f'independientes.')
            lineas.append(f'Solo como descripción, la silueta observada es {grafico.num(r["silueta"], 3)}.')
        else:
            tipo_p = (f'exacto sobre las {r["n_usadas"]} asignaciones posibles' if r['p_exacto']
                      else f'por muestreo de {r["n_usadas"]} asignaciones')
            veredicto = ('se separan más de lo que explica el azar' if r['p'] <= 0.05
                         else 'no se separan de forma demostrable')
            cabeza += f'{veredicto} (p = {grafico.num(r["p"], 3)})'
            lineas.append(f'Silueta {grafico.num(r["silueta"], 3)} con la cadena «{self.preajuste.get()}», '
                          f'p = {grafico.num(r["p"], 4)} ({tipo_p}, permutando las etiquetas entre preparaciones). '
                          f'El p más bajo que permitía este diseño era {grafico.num(r["p_min"], 3)}.')
            if r['p'] > 0.05:
                lineas.append('«No se separan de forma demostrable» no es «son iguales»: significa que '
                              'con estas preparaciones no se distingue de lo que hace el azar.')
            cl = est.clasificar(r['Z'], r['yi'], r['uidx'], r['ul'])
            if cl['posible']:
                lineas.append(f'Dejando fuera una preparación entera y clasificando el resto: '
                              f'exactitud balanceada {grafico.num(cl["ba"], 3)} (el azar da {grafico.num(cl["azar"])}).')
                if cl['ba'] < cl['azar'] - 0.15:
                    lineas.append('Ese acierto está bastante por debajo del azar, y eso no es ruido: '
                                  'quiere decir que cada preparación se parece más a las de la otra '
                                  'clase que a las de la suya. Lo que ordena los espectros es algo '
                                  'que acompaña a la preparación, no la especie.')
            else:
                lineas.append(f'Sin clasificación: {cl["motivo"]}.')

        self.filas_csv.append(dict(
            fecha=fecha, portaobjetos=self.portaobjetos.get(), medio=self.medio.get(),
            clase_a=self.clase_a.get(), clase_b=self.clase_b.get(), cadena=self.preajuste.get(),
            n_espectros=r['n_espectros'], n_preparaciones=len(r['preparaciones']),
            preparaciones_por_clase=por_clase, asignaciones_posibles=round(r['n_asignaciones_posibles']),
            p_min=round(r['p_min'], 6), evaluable='sí' if r['evaluable'] else 'no',
            silueta=round(r['silueta'], 6),
            p='' if not r['evaluable'] else round(r['p'], 6),
            tipo_de_p='' if not r['evaluable'] else ('exacto' if r['p_exacto'] else 'muestreo')))
        self.resultado = r
        return '\n'.join(lineas), cabeza

    def _llenar_tabla(self, fecha, claves, fichas, preps, grupos, amax):
        for prep in sorted(set(preps)):
            idx = [i for i, p in enumerate(preps) if p == prep]
            f = fichas[idx[0]]
            self.tabla.insert('', 'end', values=(
                prep, grupos[idx[0]], (f.get('conc_log10_nominal') or '—').strip() or '—',
                len(idx), grafico.num(float(np.median(amax[idx])), 4)))

    def guardar(self):
        if not self.filas_csv:
            return
        ruta = filedialog.asksaveasfilename(
            title='Guardar la tabla del análisis', defaultextension='.csv',
            initialfile=f'analisis_{self.clase_a.get()[:4]}_{self.clase_b.get()[:4]}.csv'.replace(' ', '_'),
            filetypes=[('CSV', '*.csv')])
        if not ruta:
            return
        with open(ruta, 'w', encoding='utf-8-sig', newline='') as f:
            w = csv.DictWriter(f, fieldnames=list(self.filas_csv[0]))
            w.writeheader()
            w.writerows(self.filas_csv)
        self.veredicto.configure(text=f'Tabla guardada en {ruta}')
