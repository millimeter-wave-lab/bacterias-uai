"""Una sola ventana para las herramientas FTIR del proyecto de Salmonella (UAI).

Sigue el patrón de GRADIAN: un Notebook donde cada módulo es una clase que recibe su frame, un tema
compartido con dos paletas y la preferencia guardada por PC, y --comprobar para arrancar sin ventana.
"""

import argparse
import os
from pathlib import Path
import sys
import tkinter as tk
from tkinter import messagebox, ttk

from FTIR_Analisis.panel import Panel as Analisis
from FTIR_Clusters.panel import Panel as Clusters
from FTIR_Datos import planillas
from FTIR_Datos.almacen import Almacen
from FTIR_Datos.panel import Panel as Datos
from FTIR_Guia.panel import Panel as Guia
from FTIR_Tema import tema


VERSION = '0.10.3'
RAIZ = Path(sys._MEIPASS) if getattr(sys, 'frozen', False) else Path(__file__).resolve().parent.parent


class Centro:
    def __init__(self, root, datos):
        self.root = root
        root.title(f'FTIR · análisis de espectros  v{VERSION}')
        # Cabe en la pantalla: con 1200x800 fijos, en un portátil escalado al 125 % el botón Calcular
        # queda debajo de la barra de tareas.
        ancho = min(1200, max(1000, root.winfo_screenwidth() - 80))
        alto = min(800, max(620, root.winfo_screenheight() - 160))
        root.geometry(f'{ancho}x{alto}')
        root.minsize(1000, 620)
        root.option_add('*Font', ('Segoe UI', 10))
        tema.configurar(datos/'tema.json')
        tema.aplicar(root)

        page = ttk.Frame(root, padding=(12, 12, 12, 10))
        page.pack(fill='both', expand=True)
        self.tabs = ttk.Notebook(page)
        self.tabs.pack(fill='both', expand=True)
        self.selector = tema.Selector(page, root)
        self.selector.place(in_=self.tabs, relx=1.0, x=-4, y=1, anchor='ne')

        pestanas = [ttk.Frame(self.tabs, padding=(12, 8)) for _ in range(4)]
        pestana_datos, pestana_clusters, pestana_analisis, pestana_guia = pestanas
        for frame, nombre in zip(pestanas, ('Datos', 'Clusters', 'Análisis', 'Guía')):
            self.tabs.add(frame, text=f'  {nombre}  ')

        self.almacen = Almacen()
        self.trabajo = Path(datos)
        self.recordar = tk.BooleanVar(value=True)
        self.datos = Datos(root, pestana_datos, self.almacen)
        self.clusters = Clusters(root, pestana_clusters, self.almacen)
        self.analisis = Analisis(root, pestana_analisis, self.almacen)
        self.guia = Guia(root, pestana_guia, self.almacen)
        self._menu(root)
        root.protocol('WM_DELETE_WINDOW', self.cerrar)

    version = VERSION

    def _menu(self, root):
        barra = tk.Menu(root)
        archivo = tk.Menu(barra, tearoff=0)
        archivo.add_command(label='Abrir sesión…   (Ctrl+O)', command=self.abrir_sesion)
        archivo.add_command(label='Guardar sesión…   (Ctrl+S)', command=self.guardar_sesion)
        archivo.add_separator()
        archivo.add_command(label='Guardar ajustes…', command=self.guardar_ajustes)
        archivo.add_command(label='Cargar ajustes…', command=self.abrir_sesion)
        archivo.add_command(label='Cargar metadatos (CSV)…', command=self.cargar_metadatos)
        archivo.add_separator()
        archivo.add_command(label='Vaciar los espectros', command=self.vaciar)
        archivo.add_separator()
        archivo.add_checkbutton(label='Recuperar lo abierto al volver a entrar',
                                variable=self.recordar)
        archivo.add_separator()
        archivo.add_command(label='Salir', command=self.cerrar)
        barra.add_cascade(label='Archivo', menu=archivo)
        root.configure(menu=barra)
        root.bind('<Control-s>', lambda _e: self.guardar_sesion())
        root.bind('<Control-o>', lambda _e: self.abrir_sesion())

    def guardar_sesion(self):
        from tkinter import filedialog

        from FTIR_Centro import sesion

        if not self.almacen.datos:
            messagebox.showinfo('FTIR', 'No hay espectros abiertos que guardar.', parent=self.root)
            return
        ruta = filedialog.asksaveasfilename(parent=self.root, title='Guardar la sesión',
                                            defaultextension='.json', initialfile='ftir_sesion.json',
                                            filetypes=[('Sesión FTIR', '*.json')])
        if not ruta:
            return
        try:
            n = sesion.guardar(self, ruta)
        except (OSError, ValueError) as e:
            messagebox.showerror('FTIR', f'No se pudo guardar: {e}', parent=self.root)
            return
        messagebox.showinfo('FTIR', f'Sesión guardada: {n} espectros.\n\nEste mismo archivo se abre '
                                    f'en el dashboard del navegador.', parent=self.root)

    def abrir_sesion(self):
        from tkinter import filedialog

        from FTIR_Centro import sesion

        ruta = filedialog.askopenfilename(parent=self.root, title='Abrir una sesión o unos ajustes',
                                          filetypes=[('Sesión o ajustes (.json)', '*.json')])
        if not ruta:
            return
        try:
            n, avisos = sesion.abrir(self, ruta)
        except (OSError, ValueError, KeyError) as e:
            messagebox.showerror('FTIR', f'No se pudo abrir: {e}', parent=self.root)
            return
        texto = f'Sesión abierta: {n} espectros.' if n else 'Ajustes cargados.'
        if avisos:
            texto += '\n\n' + '\n'.join(f'· {a}' for a in avisos)
        messagebox.showinfo('FTIR', texto, parent=self.root)

    def guardar_ajustes(self):
        """Solo la configuración, sin espectros: es el «Guardar ajustes» del dashboard."""
        import json
        from tkinter import filedialog

        ruta = filedialog.asksaveasfilename(parent=self.root, title='Guardar los ajustes',
                                            defaultextension='.json',
                                            initialfile='ftir_ajustes.json',
                                            filetypes=[('Ajustes FTIR', '*.json')])
        if not ruta:
            return
        try:
            with open(ruta, 'w', encoding='utf-8') as f:
                json.dump(self.clusters.estado(), f, ensure_ascii=False, indent=1)
        except OSError as e:
            messagebox.showerror('FTIR', f'No se pudo guardar: {e}', parent=self.root)
            return
        messagebox.showinfo('FTIR', 'Ajustes guardados. Se abren con «Cargar ajustes» y también '
                                    'valen para el dashboard.', parent=self.root)

    def cargar_metadatos(self):
        from tkinter import filedialog

        if not self.almacen.datos:
            messagebox.showinfo('FTIR', 'Abre antes las planillas: los metadatos se unen por '
                                        'archivo y hoja.', parent=self.root)
            return
        ruta = filedialog.askopenfilename(parent=self.root, title='Metadatos (CSV)',
                                          filetypes=[('CSV', '*.csv *.txt')])
        if not ruta:
            return
        try:
            n, avisos = self.almacen.cargar_metadatos(ruta)
        except (OSError, ValueError, UnicodeDecodeError) as e:
            messagebox.showerror('FTIR', f'No se pudo leer: {e}', parent=self.root)
            return
        texto = f'{n} espectro{"s" if n != 1 else ""} con metadatos nuevos.'
        if avisos:
            texto += '\n\nFilas que no calzan:\n' + '\n'.join(f'· {a}' for a in avisos)
        messagebox.showinfo('FTIR', texto, parent=self.root)

    def vaciar(self):
        if not self.almacen.datos:
            return
        if not messagebox.askyesno('FTIR', f'¿Quitar los {len(self.almacen.datos)} espectros '
                                           f'abiertos? Las planillas no se tocan.', parent=self.root):
            return
        self.almacen.limpiar()
        self.clusters.resultado = None
        self.clusters.excluidos = set()
        self.clusters.plano.vaciar('Sin espectros: abre una planilla en la pestaña Datos')

    def recuperar(self):
        """Lo que estaba abierto la última vez, como hace el dashboard al recargar la página."""
        from FTIR_Centro import sesion

        abiertas, espectros, avisos = sesion.recuperar(self, self.trabajo)
        if abiertas:
            self.datos.estado.configure(
                text=f'Recuperado de la última vez: {abiertas} planilla'
                     f'{"s" if abiertas != 1 else ""} y {espectros} espectros. '
                     f'Pulsa Calcular en Clusters.')
        for aviso in avisos:
            print(f'al recuperar: {aviso}')
        return abiertas

    def cerrar(self):
        if self.datos.busy:
            messagebox.showinfo('FTIR', 'Espera a que termine de leer la planilla.', parent=self.root)
            return
        from FTIR_Centro import sesion

        if self.recordar.get():
            sesion.guardar_auto(self, self.trabajo)
        self.root.destroy()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--comprobar', action='store_true', help='Arranca sin mostrar la ventana y revisa todo')
    parser.add_argument('--datos', type=Path, help='Carpeta de trabajo local')
    args = parser.parse_args()
    trabajo = args.datos or Path(os.getenv('LOCALAPPDATA') or Path.home())/'FTIR'/'App'
    root = tk.Tk()
    if args.comprobar:
        root.withdraw()
    app = Centro(root, trabajo)
    if args.comprobar:
        lista, carpeta = planillas.listar()
        inv = planillas.inventario()
        original = tema.nombre()
        for nombre in tema.NOMBRES:
            tema.aplicar(root, nombre)
            root.update_idletasks()
        tema.aplicar(root, original)
        root.update_idletasks()
        print(f'COMPROBADO: {len(app.tabs.tabs())} pestañas; {len(lista)} planillas en {carpeta}; '
              f'inventario con {len(inv)} espectros; {len(tema.NOMBRES)} temas.')
        root.destroy()
    else:
        root.after(60, app.recuperar)
        root.mainloop()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
