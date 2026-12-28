"""Convierte un resumen HTML de esta carpeta en .docx CON las figuras dentro, para subirlo a Drive como Google Doc.

Uso, desde la raíz:  uv run --no-project --with python-docx resumenes/html_a_docx.py resumenes/lavados_2212.html
Admite h1, h2, p, ol/li, b, i e img (ruta relativa al HTML). Deja el .docx al lado e imprime su sha256 y las palabras.
"""
import hashlib, pathlib, re, sys
from html.parser import HTMLParser
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

src = pathlib.Path(sys.argv[1]).resolve(); doc = Document(); sec = doc.sections[0]
sec.page_width, sec.page_height = Inches(8.27), Inches(11.69)
for m in ('left_margin', 'right_margin', 'top_margin', 'bottom_margin'): setattr(sec, m, Inches(.9))
ANCHO = 8.27 - 1.8
for n, t, a, d in (('Normal', 11, 0, 8), ('Heading 1', 20, 0, 4), ('Heading 2', 15, 16, 6), ('List Number', 11, 0, 6)):
    st = doc.styles[n]; st.font.name, st.font.size = 'Arial', Pt(t); st.font.color.rgb = RGBColor(0, 0, 0)
    f = st.element.get_or_add_rPr().get_or_add_rFonts(); [f.set(qn(k), 'Arial') for k in ('w:ascii', 'w:hAnsi', 'w:cs', 'w:eastAsia')]
    [f.attrib.pop(qn(k), None) for k in ('w:asciiTheme', 'w:hAnsiTheme', 'w:cstheme', 'w:eastAsiaTheme')]
    st.paragraph_format.space_before, st.paragraph_format.space_after, st.paragraph_format.line_spacing = Pt(a), Pt(d), 1.15

class P(HTMLParser):
    p = None; b = i = False; num = None; palabras = 0; ultimo = None
    def handle_starttag(s, t, at):
        at = dict(at)
        if t in ('h1', 'h2'): s.p = doc.add_heading('', int(t[1]))
        elif t == 'p': s.p = doc.add_paragraph()
        elif t == 'ol':   # numeración nueva para cada lista
            nb = doc.part.numbering_part.numbering_definitions._numbering
            ab = nb.num_having_numId(doc.styles['List Number'].element.pPr.numPr.numId.val).abstractNumId.val
            n = nb.add_num(ab); n.add_lvlOverride(ilvl=0).add_startOverride(1); s.num = n.numId
        elif t == 'li': s.p = doc.add_paragraph(style='List Number'); pr = s.p._p.get_or_add_pPr().get_or_add_numPr(); pr.get_or_add_ilvl().val = 0; pr.get_or_add_numId().val = s.num
        elif t in 'bi': setattr(s, t, True)
        elif t == 'img':
            if s.ultimo is not None: s.ultimo.paragraph_format.keep_with_next = True   # rótulo pegado a su figura
            q = doc.add_paragraph(); q.alignment = WD_ALIGN_PARAGRAPH.CENTER; r = q.add_run().add_picture(str((src.parent / at['src']).resolve()), width=Inches(ANCHO)); r._inline.docPr.set('descr', at.get('alt', ''))
    def handle_endtag(s, t):
        if t in ('h1', 'h2', 'p', 'li'): s.ultimo, s.p = s.p, None
        elif t in ('b', 'i'): setattr(s, t, False)
    def handle_data(s, d):
        if s.p is None: return
        d = re.sub(r'\s+', ' ', d); r = s.p.add_run(d); r.bold = s.b or None; r.italic = s.i or None; s.palabras += len(d.split())
q = P(); q.feed(src.read_text(encoding='utf-8')); out = src.with_suffix('.docx'); doc.save(out)
print(out.as_posix(), hashlib.sha256(out.read_bytes()).hexdigest(), f'{out.stat().st_size/1e3:.0f} kB', q.palabras, 'palabras')
