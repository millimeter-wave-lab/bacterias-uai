"""Los espectros abiertos en esta sesión, compartidos por todas las pestañas.

Cada espectro se identifica por (archivo, hoja), que es su única identidad real: los nombres de hoja
son inconsistentes entre planillas, así que nunca se normalizan ni se adivinan.
"""

import numpy as np

from FTIR_Datos import planillas


CAMPOS = ('tipo', 'portaobjetos', 'medio', 'conc_log10_nominal', 'fecha', 'replica', 'version',
          'tratamiento', 'muestra', 'filtrado', 'archivo')
ETIQUETAS = {'conc_log10_nominal': 'concentración', 'replica': 'réplica', 'version': 'versión',
             'fecha': 'fecha', 'tipo': 'tipo', 'portaobjetos': 'portaobjetos', 'medio': 'medio',
             'tratamiento': 'tratamiento', 'muestra': 'muestra',
             'filtrado': 'filtrado', 'archivo': 'archivo'}


class Almacen:
    def __init__(self):
        self.datos = {}                       # (archivo, hoja) -> (x, y)
        self.inv = planillas.inventario()
        self.propias = {}                     # fichas de una sesión abierta: mandan sobre el inventario
        self.oyentes = []

    # ---------- contenido ----------

    def poner(self, archivo, espectros):
        for hoja, par in espectros.items():
            self.datos[(archivo, hoja)] = par
        self.avisar()

    def quitar_archivo(self, archivo):
        for clave in [k for k in self.datos if k[0] == archivo]:
            del self.datos[clave]
        self.avisar()

    def limpiar(self):
        self.datos.clear()
        self.propias.clear()
        self.avisar()

    def cargar_metadatos(self, ruta):
        """Un CSV con «archivo» y «hoja» que corrige o amplía las fichas, como el del dashboard.

        Solo toca los espectros que nombra y solo las columnas que trae: lo demás sigue viniendo del
        inventario. Devuelve (cuántas filas se aplicaron, avisos).
        """
        import csv

        avisos = []
        aplicadas = 0
        with open(ruta, encoding='utf-8-sig', newline='') as f:
            muestra = f.read(4096)
            f.seek(0)
            try:
                dialecto = csv.Sniffer().sniff(muestra, delimiters=';,\t')
            except csv.Error:
                dialecto = csv.excel
            lector = csv.DictReader(f, dialect=dialecto)
            campos = [c.strip() for c in (lector.fieldnames or [])]
            if 'archivo' not in campos or 'hoja' not in campos:
                raise ValueError('el CSV necesita las columnas «archivo» y «hoja»')
            for fila in lector:
                fila = {(k or '').strip(): (v or '').strip() for k, v in fila.items()}
                archivo = fila.pop('archivo', '')
                hoja = fila.pop('hoja', '')
                clave = (archivo, hoja)
                if clave not in self.datos:
                    avisos.append(f'{archivo} · {hoja}: no está cargado')
                    continue
                ficha = dict(self.ficha(clave))
                ficha.update({k: v for k, v in fila.items() if v != ''})
                ficha['archivo'], ficha['hoja'] = archivo, hoja
                self.propias[clave] = ficha
                aplicadas += 1
        self.avisar()
        return aplicadas, avisos[:5]

    def poner_fichas(self, fichas):
        """Metadatos que vienen con los espectros (una sesión guardada), no del inventario."""
        self.propias.update(fichas)

    def archivos(self):
        return sorted({a for a, _ in self.datos})

    def __len__(self):
        return len(self.datos)

    # ---------- metadatos ----------

    def ficha(self, clave):
        """La fila del inventario de ese espectro, o un mínimo deducido de la planilla."""
        if clave in self.propias:
            return self.propias[clave]
        archivo, hoja = clave
        fila = planillas.metadatos(self.inv, archivo, hoja)
        if fila is not None:
            return fila
        return {'archivo': archivo, 'hoja': hoja}

    def valor(self, clave, campo):
        v = str(self.ficha(clave).get(campo) or '').strip()
        return v or '(sin dato)'

    def campos_utiles(self):
        """Los campos que distinguen algo en lo que hay cargado, para ofrecerlos como agrupación."""
        utiles = []
        for campo in CAMPOS:
            valores = {self.valor(k, campo) for k in self.datos}
            valores.discard('(sin dato)')
            if len(valores) > 1:
                utiles.append(campo)
        return utiles or ['archivo']

    # ---------- selección ----------

    def seleccion(self, campo, sin_blancos=False, archivos=None):
        """(claves, grupos) ordenadas por grupo. grupos es la lista paralela de etiquetas."""
        claves = []
        for clave in sorted(self.datos):
            if archivos and clave[0] not in archivos:
                continue
            if sin_blancos and self.valor(clave, 'tipo').lower().startswith('blanco'):
                continue
            claves.append(clave)
        claves.sort(key=lambda k: (self.valor(k, campo), k))
        return claves, [self.valor(k, campo) for k in claves]

    def matriz(self, claves):
        """(x, Y) de esas claves. Lanza ValueError si no comparten eje."""
        if not claves:
            raise ValueError('no hay espectros seleccionados')
        x = self.datos[claves[0]][0]
        filas = []
        for clave in claves:
            xi, yi = self.datos[clave]
            if len(xi) != len(x) or not np.allclose(xi, x, atol=planillas.EJE_TOL, rtol=0):
                raise ValueError(f'{clave[0]} · {clave[1]} usa otro eje; no se puede juntar con el resto')
            filas.append(yi)
        return np.asarray(x, float), np.vstack(filas)

    # ---------- avisos ----------

    def observar(self, funcion):
        self.oyentes.append(funcion)

    def avisar(self):
        for f in list(self.oyentes):
            f()
