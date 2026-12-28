"""Arma el paquete que se entrega: la app con su propio Python, como GRADIAN.

Qué hace: copia el núcleo de un Python «embeddable» de Windows (el mismo que usa GRADIAN: python312.zip,
las DLL, tkinter y tcl, 33 MB), instala encima las dependencias que la app necesita, poda lo que solo
sirve para desarrollar y comprueba que arranca sin tocar el .venv del proyecto.

    ..\\.venv\\Scripts\\python -B empaquetar.py                 # arma runtime\\ aquí
    ..\\.venv\\Scripts\\python -B empaquetar.py --con-umap      # añade UMAP (+150 MB por numba)
    ..\\.venv\\Scripts\\python -B empaquetar.py --datos         # copia también las planillas a datos\\
    ..\\.venv\\Scripts\\python -B empaquetar.py --zip           # deja el ZIP listo para enviar

El núcleo se busca en el runtime de GRADIAN, que ya está en este computador. Con --base se le puede dar
otra carpeta, por ejemplo la del ZIP «Windows embeddable package» de python.org, que es lo que habría
que usar en una máquina donde GRADIAN no esté.
"""

import argparse
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile

AQUI = Path(__file__).resolve().parent
PAQUETES = ['numpy', 'scipy', 'openpyxl', 'scikit-learn']
PAQUETES_UMAP = ['umap-learn']
BASES = [
    Path.home()/'Documents'/'GRADIAN'/'GRADIAN_Unificado_Windows_x64_v3_20261215'/'GRADIAN'/'runtime',
]
# Lo que no viaja: la app nunca lo importa y son cientos de megas.
PODA_CARPETAS = ['tests', 'test', '__pycache__', 'benchmarks', '_pyinstaller']
PODA_EXTENSIONES = ['.pyi', '.pyx', '.pxd', '.c', '.h', '.cpp', '.f', '.pyc']


def tamano(ruta):
    total = sum(f.stat().st_size for f in Path(ruta).rglob('*') if f.is_file())
    return total/1024/1024


def buscar_base(dado):
    if dado:
        base = Path(dado)
        if (base/'python.exe').is_file():
            return base
        raise SystemExit(f'En {base} no hay python.exe.')
    for b in BASES:
        if (b/'python.exe').is_file():
            return b
    raise SystemExit('No encuentro un Python embeddable. Pásalo con --base, bajándolo de python.org '
                     '(«Windows embeddable package (64-bit)», la misma versión 3.12).')


def copiar_nucleo(base, destino):
    """El intérprete y la biblioteca estándar, sin los paquetes de nadie más."""
    if destino.exists():
        shutil.rmtree(destino)
    destino.mkdir(parents=True)
    for elemento in sorted(base.iterdir()):
        if elemento.name == 'Lib':
            continue
        if elemento.is_dir():
            shutil.copytree(elemento, destino/elemento.name)
        else:
            shutil.copy2(elemento, destino/elemento.name)
    for sub in ('tkinter',):                       # de Lib solo tkinter; site-packages se arma aparte
        origen = base/'Lib'/sub
        if origen.is_dir():
            shutil.copytree(origen, destino/'Lib'/sub)
    (destino/'Lib'/'site-packages').mkdir(parents=True, exist_ok=True)
    pth = next(destino.glob('python3*._pth'), None)
    if pth is not None:
        lineas = pth.read_text(encoding='utf-8').splitlines()
        for necesaria in ('Lib', 'Lib/site-packages', '..'):
            if necesaria not in lineas:
                lineas.insert(lineas.index('.') + 1 if '.' in lineas else 0, necesaria)
        if 'import site' not in lineas:
            lineas.append('import site')
        pth.write_text('\n'.join(lineas) + '\n', encoding='utf-8')
    return destino


def instalar(destino, paquetes):
    objetivo = destino/'Lib'/'site-packages'
    orden = ['uv', 'pip', 'install', '--python-version', '3.12', '--only-binary=:all:',
             '--target', str(objetivo), *paquetes]
    print(f'   instalando: {", ".join(paquetes)}')
    r = subprocess.run(orden, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout[-2000:])
        print(r.stderr[-2000:])
        raise SystemExit('Falló la instalación de las dependencias.')


def podar(destino):
    objetivo = destino/'Lib'/'site-packages'
    quitados = 0
    for carpeta in PODA_CARPETAS:
        for d in list(objetivo.rglob(carpeta)):
            if d.is_dir():
                quitados += sum(1 for _ in d.rglob('*'))
                shutil.rmtree(d, ignore_errors=True)
    for f in list(objetivo.rglob('*')):
        if f.is_file() and f.suffix in PODA_EXTENSIONES:
            f.unlink(missing_ok=True)
            quitados += 1
    return quitados


def copiar_planillas(destino):
    from FTIR_Datos import planillas
    lista, carpeta = planillas.listar()
    if not lista:
        print('   no encontré planillas que copiar')
        return 0
    destino.mkdir(parents=True, exist_ok=True)
    n = 0
    ya_estaban = 0
    en_uso = []
    for p in lista:
        if p.ruta.parent.resolve() == destino.resolve():   # ya es la carpeta del paquete
            ya_estaban += 1
            continue
        try:
            shutil.copy2(p.ruta, destino/p.ruta.name)   # copia: la original nunca se toca
            n += 1
        except PermissionError:                         # abierta en Excel: ni se toca ni se fuerza
            en_uso.append(p.ruta.name)
    if ya_estaban:
        print(f'   {ya_estaban} planillas ya estaban en el paquete; {n} copiadas')
    else:
        print(f'   {n} planillas copiadas desde {carpeta}')
    if en_uso:
        print(f'   sin copiar, en uso por otro programa: {", ".join(en_uso)}')
    # Sin el inventario, el paquete pierde las fichas y el «agrupar por»: queda a medias.
    repo = AQUI.parent/'microorganismos-uai'/'inventario_datos'
    for nombre in planillas.INVENTARIOS:
        if (repo/nombre).is_file():
            shutil.copy2(repo/nombre, destino/nombre)
            print(f'   {nombre} copiado desde {repo}')
    if not (destino/'inventario_espectros_FTIR.csv').is_file():
        print('   OJO: no encontré el inventario. El paquete irá sin fichas ni «agrupar por».')
    return n


def comprobar(destino):
    """Arranca la app con el runtime nuevo, aislado del .venv y de cualquier PYTHONPATH."""
    import os

    # El entorno del usuario menos lo que podría colar el .venv por la puerta de atrás.
    entorno = {k: v for k, v in os.environ.items()
               if not k.startswith('PYTHON') and k not in ('VIRTUAL_ENV', 'PYTHONHOME')}
    entorno['PATH'] = str(destino)
    entorno['PYTHONIOENCODING'] = 'utf-8'
    entorno['TCL_LIBRARY'] = str(destino/'tcl'/'tcl8.6')
    entorno['TK_LIBRARY'] = str(destino/'tcl'/'tk8.6')
    r = subprocess.run([str(destino/'python.exe'), '-B', '-m', 'FTIR_Centro.app', '--comprobar'],
                       cwd=str(AQUI), capture_output=True, text=True, env=entorno)
    return r.returncode == 0, (r.stdout + r.stderr).strip()


def hacer_zip(nombre):
    salida = AQUI.parent/nombre
    if salida.exists():
        salida.unlink()
    raiz = AQUI
    with zipfile.ZipFile(salida, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for f in raiz.rglob('*'):
            if not f.is_file():
                continue
            rel = f.relative_to(raiz)
            if rel.parts[0] in ('pruebas', '__pycache__') or '__pycache__' in rel.parts:
                continue
            z.write(f, Path('FTIR')/rel)
    return salida


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--base', help='carpeta de un Python embeddable de Windows')
    p.add_argument('--con-umap', action='store_true', help='incluye UMAP (+150 MB)')
    p.add_argument('--datos', action='store_true', help='copia las planillas a datos\\')
    p.add_argument('--zip', action='store_true', help='deja un ZIP junto a app_ftir')
    args = p.parse_args()

    base = buscar_base(args.base)
    destino = AQUI/'runtime'
    print(f'1. núcleo del intérprete desde {base}')
    copiar_nucleo(base, destino)
    print(f'   {tamano(destino):.0f} MB')

    print('2. dependencias')
    instalar(destino, PAQUETES + (PAQUETES_UMAP if args.con_umap else []))
    print(f'   {tamano(destino):.0f} MB')

    print('3. poda')
    print(f'   {podar(destino)} archivos fuera · {tamano(destino):.0f} MB')

    if args.datos:
        print('4. planillas')
        copiar_planillas(AQUI/'datos')

    print('5. comprobación con el runtime nuevo, sin el .venv')
    ok, salida = comprobar(destino)
    print('   ' + (salida.splitlines() or [''])[-1][:160])
    if not ok:
        raise SystemExit('El paquete no arranca. No lo entregues así.')

    if args.zip:
        print('6. ZIP')
        z = hacer_zip('FTIR_Windows_x64.zip')
        print(f'   {z} · {z.stat().st_size/1024/1024:.0f} MB')

    total = tamano(AQUI)
    print(f'\nListo. La carpeta app_ftir ocupa {total:.0f} MB y se abre con INICIAR.bat.')
    if not args.con_umap:
        print('Sin UMAP: la pestaña Clusters lo dirá si alguien lo elige. Para incluirlo, --con-umap.')
    return 0


if __name__ == '__main__':
    sys.path.insert(0, str(AQUI))
    raise SystemExit(main())
