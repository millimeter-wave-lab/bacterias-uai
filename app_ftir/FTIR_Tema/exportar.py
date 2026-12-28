"""Guardar lo que hay en un Canvas como SVG, para llevar la figura a un documento.

El dashboard descarga PNG porque Plotly lo trae hecho. Aquí se recorren los elementos del Canvas y se
escriben como SVG: no hace falta ninguna biblioteca de imágenes, el archivo es pequeño y no se pixela
al ampliarlo. Lo que no se copia son las fuentes: el SVG pide la misma familia y, si falta, el visor
usa otra parecida.
"""

import xml.sax.saxutils as sx


def _color(v):
    return 'none' if not v else v


def _texto_svg(lienzo, item, c):
    x, y = lienzo.coords(item)
    texto = lienzo.itemcget(item, 'text')
    anclaje = lienzo.itemcget(item, 'anchor') or 'center'
    angulo = float(lienzo.itemcget(item, 'angle') or 0)
    fuente = lienzo.itemcget(item, 'font')
    tam = 10
    partes = str(fuente).replace('{', '').replace('}', '').split()
    for p in partes:
        if p.lstrip('-').isdigit():
            tam = abs(int(p))
            break
    ancla = {'w': 'start', 'e': 'end', 'center': 'middle', 'n': 'middle', 's': 'middle',
             'nw': 'start', 'ne': 'end', 'sw': 'start', 'se': 'end'}.get(anclaje, 'middle')
    dy = {'n': '1em', 'nw': '1em', 'ne': '1em', 's': '0', 'sw': '0', 'se': '0'}.get(anclaje, '0.35em')
    giro = f' transform="rotate({-angulo} {x} {y})"' if angulo else ''
    return (f'<text x="{x:.1f}" y="{y:.1f}" dy="{dy}" text-anchor="{ancla}" '
            f'font-family="Segoe UI, Arial, sans-serif" font-size="{tam}" '
            f'fill="{_color(c)}"{giro}>{sx.escape(texto)}</text>')


def a_svg(lienzo, ruta, fondo='#FFFFFF'):
    """Escribe el contenido del Canvas en `ruta`. Devuelve cuántos elementos copió."""
    ancho = max(lienzo.winfo_width(), 1)
    alto = max(lienzo.winfo_height(), 1)
    piezas = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{ancho}" height="{alto}" '
              f'viewBox="0 0 {ancho} {alto}">',
              f'<rect width="{ancho}" height="{alto}" fill="{fondo}"/>']
    n = 0
    for item in lienzo.find_all():
        tipo = lienzo.type(item)
        coords = lienzo.coords(item)
        relleno = lienzo.itemcget(item, 'fill')
        try:
            borde = lienzo.itemcget(item, 'outline')
        except Exception:
            borde = ''
        try:
            grosor = float(lienzo.itemcget(item, 'width') or 1)
        except (ValueError, Exception):
            grosor = 1.0
        try:                                   # el texto y algunos elementos no tienen «dash»
            guion = str(lienzo.itemcget(item, 'dash') or '').replace('{', '').replace('}', '').strip()
        except Exception:
            guion = ''
        trazo = f' stroke-dasharray="{guion.replace(" ", ",")}"' if guion else ''
        if tipo == 'line' and len(coords) >= 4:
            puntos = ' '.join(f'{coords[i]:.1f},{coords[i + 1]:.1f}'
                              for i in range(0, len(coords) - 1, 2))
            piezas.append(f'<polyline points="{puntos}" fill="none" stroke="{_color(relleno)}" '
                          f'stroke-width="{grosor:.1f}"{trazo}/>')
        elif tipo == 'oval' and len(coords) == 4:
            x0, y0, x1, y1 = coords
            piezas.append(f'<ellipse cx="{(x0 + x1)/2:.1f}" cy="{(y0 + y1)/2:.1f}" '
                          f'rx="{abs(x1 - x0)/2:.1f}" ry="{abs(y1 - y0)/2:.1f}" '
                          f'fill="{_color(relleno)}" stroke="{_color(borde)}" '
                          f'stroke-width="{grosor:.1f}"/>')
        elif tipo == 'rectangle' and len(coords) == 4:
            x0, y0, x1, y1 = coords
            piezas.append(f'<rect x="{min(x0, x1):.1f}" y="{min(y0, y1):.1f}" '
                          f'width="{abs(x1 - x0):.1f}" height="{abs(y1 - y0):.1f}" '
                          f'fill="{_color(relleno)}" stroke="{_color(borde)}" '
                          f'stroke-width="{grosor:.1f}"/>')
        elif tipo == 'polygon' and len(coords) >= 6:
            puntos = ' '.join(f'{coords[i]:.1f},{coords[i + 1]:.1f}'
                              for i in range(0, len(coords) - 1, 2))
            piezas.append(f'<polygon points="{puntos}" fill="{_color(relleno)}" '
                          f'stroke="{_color(borde)}" stroke-width="{grosor:.1f}"/>')
        elif tipo == 'text':
            piezas.append(_texto_svg(lienzo, item, relleno))
        else:
            continue
        n += 1
    piezas.append('</svg>')
    with open(ruta, 'w', encoding='utf-8') as f:
        f.write('\n'.join(piezas))
    return n
