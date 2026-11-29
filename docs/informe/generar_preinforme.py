"""Construye el preinforme Word del proyecto final NoiseASR con la plantilla UNAL.

Sigue el método de los talleres de la asignatura: plantilla UNAL, Arial 12,
ecuaciones nativas de Word (MathML -> OMML con MML2OMML.XSL de Office),
pies SEQ, índice TOC y referencias IEEE numeradas por orden de aparición.

Requisitos: python-docx, lxml, Microsoft Word de escritorio (por la hoja XSL) y
haber ejecutado antes docs/informe/generar_figuras_preinforme.py.

Uso, desde la raíz del repositorio:
  python docs/informe/generar_preinforme.py --sobrescribir
  powershell -File docs/informe/revisar_word.ps1 -Pdf
"""
from __future__ import annotations

import argparse
import json
import os
from datetime import datetime
from html import escape
from pathlib import Path

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.opc.constants import RELATIONSHIP_TYPE
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from lxml import etree

RAIZ = Path(__file__).resolve().parents[2]
INFORME = RAIZ / "docs" / "informe"
RECURSOS = INFORME / "recursos"
FIG = RAIZ / "results" / "preinforme" / "figuras"
SALIDA = RAIZ / "docs" / "Preinforme_Proyecto_Final_NoiseASR.docx"
PLANTILLA = RECURSOS / "plantilla_unal.docx"
ESCUDO = RECURSOS / "escudo.png"
AUTORES = [("Juan David Ardila Pacheco", "juardilap@unal.edu.co"),
           ("Juan Diego Mendoza Torres", "jmendozat@unal.edu.co")]
ASIGNATURA = "Teoría de la Información y Sistemas de Comunicación"
TITULO = "NoiseASR: diarización y reconocimiento de voz en inglés con ruido"
MATHML = "http://www.w3.org/1998/Math/MathML"

REFERENCIAS = {
    "spec": ("Proyecto NoiseASR, «Noise-robust multi-speaker diarization and automatic speech recognition: implementation specification», NOISE_ROBUST_ASR_PROJECT_SPEC.md, repositorio NoiseASR, 2026.", "https://github.com/JuanDiegoMT/NoiseASR"),
    "lathi": ("B. P. Lathi y Z. Ding, Modern Digital and Analog Communication Systems, 4.ª ed. Nueva York, NY, EE. UU.: Oxford University Press, 2009.", ""),
    "shannon": ("C. E. Shannon, «A mathematical theory of communication», Bell Syst. Tech. J., vol. 27, n.º 3, pp. 379–423, jul. 1948.", "https://doi.org/10.1002/j.1538-7305.1948.tb01338.x"),
    "oppenheim": ("A. V. Oppenheim y R. W. Schafer, Discrete-Time Signal Processing, 3.ª ed. Upper Saddle River, NJ, EE. UU.: Pearson, 2010.", ""),
    "scipy": ("P. Virtanen et al., «SciPy 1.0: fundamental algorithms for scientific computing in Python», Nature Methods, vol. 17, pp. 261–272, 2020.", "https://doi.org/10.1038/s41592-019-0686-2"),
    "cover": ("T. M. Cover y J. A. Thomas, Elements of Information Theory, 2.ª ed. Hoboken, NJ, EE. UU.: Wiley, 2006.", "https://doi.org/10.1002/047174882X"),
    "adam": ("D. P. Kingma y J. Ba, «Adam: a method for stochastic optimization», en Proc. Int. Conf. Learning Representations (ICLR), 2015.", "https://arxiv.org/abs/1412.6980"),
    "webrtc": ("J. Wiseman, «py-webrtcvad: Python interface to the WebRTC voice activity detector», repositorio de software.", "https://github.com/wiseman/py-webrtcvad"),
    "xvector": ("D. Snyder, D. Garcia-Romero, G. Sell, D. Povey y S. Khudanpur, «X-vectors: robust DNN embeddings for speaker recognition», en Proc. IEEE ICASSP, 2018, pp. 5329–5333.", "https://doi.org/10.1109/ICASSP.2018.8461375"),
    "rabiner": ("L. R. Rabiner, «A tutorial on hidden Markov models and selected applications in speech recognition», Proc. IEEE, vol. 77, n.º 2, pp. 257–286, feb. 1989.", "https://doi.org/10.1109/5.18626"),
    "kaldi": ("D. Povey et al., «The Kaldi speech recognition toolkit», en Proc. IEEE Workshop on Automatic Speech Recognition and Understanding (ASRU), 2011.", "https://kaldi-asr.org/"),
    "kaldifeat": ("Kaldi, «Feature extraction», documentación del proyecto Kaldi. Consulta: 28 nov. 2026.", "https://kaldi-asr.org/doc/feat.html"),
    "pyannote": ("H. Bredin, «pyannote.metrics: a toolkit for reproducible evaluation, diagnostic, and error analysis of speaker diarization systems», en Proc. Interspeech, 2017, pp. 3587–3591.", "https://doi.org/10.21437/Interspeech.2017-411"),
    "librispeech": ("V. Panayotov, G. Chen, D. Povey y S. Khudanpur, «Librispeech: an ASR corpus based on public domain audio books», en Proc. IEEE ICASSP, 2015, pp. 5206–5210.", "https://doi.org/10.1109/ICASSP.2015.7178964"),
    "musan": ("D. Snyder, G. Chen y D. Povey, «MUSAN: a music, speech, and noise corpus», arXiv:1510.08484, 2015.", "https://arxiv.org/abs/1510.08484"),
    "ami": ("J. Carletta et al., «The AMI meeting corpus: a pre-announcement», en Machine Learning for Multimodal Interaction (MLMI 2005), LNCS 3869, 2006, pp. 28–39.", "https://doi.org/10.1007/11677482_3"),
    "leroux": ("J. Le Roux, S. Wisdom, H. Erdogan y J. R. Hershey, «SDR – half-baked or well done?», en Proc. IEEE ICASSP, 2019, pp. 626–630.", "https://doi.org/10.1109/ICASSP.2019.8683855"),
    "griffin": ("D. W. Griffin y J. S. Lim, «Signal estimation from modified short-time Fourier transform», IEEE Trans. Acoust., Speech, Signal Process., vol. 32, n.º 2, pp. 236–243, abr. 1984.", "https://doi.org/10.1109/TASSP.1984.1164317"),
    "shannon49": ("C. E. Shannon, «Communication in the presence of noise», Proc. IRE, vol. 37, n.º 1, pp. 10–21, ene. 1949.", "https://doi.org/10.1109/JRPROC.1949.232969"),
    "vincent": ("P. Vincent, H. Larochelle, Y. Bengio y P.-A. Manzagol, «Extracting and composing robust features with denoising autoencoders», en Proc. 25th Int. Conf. Machine Learning (ICML), 2008, pp. 1096–1103.", "https://doi.org/10.1145/1390156.1390294"),
    "davis": ("S. B. Davis y P. Mermelstein, «Comparison of parametric representations for monosyllabic word recognition in continuously spoken sentences», IEEE Trans. Acoust., Speech, Signal Process., vol. 28, n.º 4, pp. 357–366, ago. 1980.", "https://doi.org/10.1109/TASSP.1980.1163420"),
    "mohri": ("M. Mohri, F. Pereira y M. Riley, «Weighted finite-state transducers in speech recognition», Computer Speech & Language, vol. 16, n.º 1, pp. 69–88, 2002.", "https://doi.org/10.1006/csla.2001.0184"),
    "watanabe": ("S. Watanabe et al., «CHiME-6 challenge: tackling multispeaker speech recognition for unsegmented recordings», en Proc. 6th Int. Workshop on Speech Processing in Everyday Environments (CHiME 2020), 2020.", "https://arxiv.org/abs/2004.09249"),
    "kuhn": ("H. W. Kuhn, «The Hungarian method for the assignment problem», Naval Research Logistics Quarterly, vol. 2, n.º 1–2, pp. 83–97, 1955.", "https://doi.org/10.1002/nav.3800020109"),
}


# ------------------------------------------------------------------ utilidades Word
def elemento(tag, **attrs):
    node = OxmlElement(tag)
    for clave, valor in attrs.items():
        node.set(qn("w:" + clave), str(valor))
    return node


def estilo(doc, nombre, tam=12, negrita=False, fuente="Arial"):
    if nombre not in doc.styles:
        doc.styles.add_style(nombre, WD_STYLE_TYPE.PARAGRAPH)
    s = doc.styles[nombre]
    if nombre != "Normal":
        s.base_style = doc.styles["Normal"]
    s.font.name, s.font.size, s.font.bold = fuente, Pt(tam), negrita
    s.font.color.rgb = RGBColor(0, 0, 0)
    s.font.italic = False
    rpr = s.element.get_or_add_rPr()
    size_cs = rpr.find(qn("w:szCs"))
    if size_cs is None:
        rpr.append(elemento("w:szCs", val=int(tam * 2)))
    else:
        size_cs.set(qn("w:val"), str(int(tam * 2)))
    for old in rpr.findall(qn("w:lang")):
        rpr.remove(old)
    rpr.append(elemento("w:lang", val="es-CO"))
    fonts = rpr.rFonts
    fonts.attrib.clear()
    for k in ("ascii", "hAnsi", "eastAsia", "cs"):
        fonts.set(qn("w:" + k), fuente)
    pf = s.paragraph_format
    pf.space_before, pf.space_after = Pt(0), Pt(7)
    pf.line_spacing = 1.12
    pf.widow_control = True
    pf.left_indent = pf.right_indent = pf.first_line_indent = Pt(0)
    pf.keep_with_next = pf.keep_together = pf.page_break_before = False
    for old in s.element.xpath("./w:pPr/w:pBdr | ./w:pPr/w:numPr"):
        old.getparent().remove(old)
    return pf


def campo(par, instruccion, valor):
    par.add_run()._r.append(elemento("w:fldChar", fldCharType="begin"))
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " " + instruccion + " "
    par.add_run()._r.append(instr)
    par.add_run()._r.append(elemento("w:fldChar", fldCharType="separate"))
    par.add_run(valor)
    par.add_run()._r.append(elemento("w:fldChar", fldCharType="end"))


def enlace(par, texto, *, ancla=None, url=None):
    link = OxmlElement("w:hyperlink")
    if ancla:
        link.set(qn("w:anchor"), ancla)
    else:
        rel = par.part.relate_to(url, RELATIONSHIP_TYPE.HYPERLINK, is_external=True)
        link.set(qn("r:id"), rel)
    run = par.add_run(texto)
    run.underline = True
    link.append(run._r)
    par._p.append(link)


def num(v, dec):
    return f"{v:,.{dec}f}".replace(",", "\u202f").replace(".", ",")


# ------------------------------------------------------------------ MathML
def terminar(tag, *contenido):
    return f"<{tag}>" + "".join(contenido) + f"</{tag}>"


def token(tag, texto):
    return terminar(tag, escape(str(texto)))


def i(t): return token("mi", t)
def n(t): return token("mn", t)
def o(t): return token("mo", t)
def tx(t): return token("mtext", t.replace("  ", "\u00a0\u00a0"))
def row(*xs): return terminar("mrow", *xs)
def sub(a, b): return terminar("msub", a, b)
def sup(a, b): return terminar("msup", a, b)
def subsup(a, b, c): return terminar("msubsup", a, b, c)
def frac(a, b): return terminar("mfrac", a, b)
def raiz(*xs): return terminar("msqrt", *xs)
def paren(*xs): return row(o("("), *xs, o(")"))
def corch(*xs): return row(o("["), *xs, o("]"))
def gorro(x): return f'<mover accent="true">{x}<mo>^</mo></mover>'
def bajo(a, b): return terminar("munder", a, b)
def log(base, x): return row(sub(i("log"), n(base)), paren(x))
def suma(indice, x): return row(bajo(o("∑"), indice), x)
def xn(nombre="x", idx="n"): return row(i(nombre), corch(i(idx)))
def idx(nombre, *k): return row(i(nombre), corch(*k))
def sumlim(a, b, x): return row(terminar("munderover", o("∑"), a, b), x)
def prodlim(a, b, x): return row(terminar("munderover", o("∏"), a, b), x)
def integral(a, b): return terminar("msubsup", o("∫"), a, b)
def absv(*x): return row(o("|"), *x, o("|"))
def norma(*x): return row(o("‖"), *x, o("‖"))
def tilde(x): return f'<mover accent="true">{x}<mo>~</mo></mover>'
def ln(*x): return row(i("ln"), paren(*x))
def fn(nombre, *x): return row(tx(nombre), paren(*x))
def zinv(k): return sup(i("z"), row(o("−"), n(k)))


class Informe:
    def __init__(self, traza):
        self.t = traza
        self.doc = Document(PLANTILLA)
        self.num = {"Figura": 0, "Tabla": 0, "Ecuacion": 0}
        self.marcadores = 0
        self.orden_citas: list[str] = []
        xsl = Path(os.environ.get("MML2OMML_XSL", r"C:\Program Files\Microsoft Office\root\Office16\MML2OMML.XSL"))
        self.convertir = etree.XSLT(etree.parse(str(xsl)))
        self.preparar()

    # ---------------------------------------------------------- formato
    def preparar(self):
        d = self.doc
        d.element.body.clear_content()
        sec = d.sections[0]
        for old in sec._sectPr.xpath("./w:headerReference | ./w:footerReference"):
            old.getparent().remove(old)
        for rel in list(d.part.rels.values()):
            if rel.reltype in (RELATIONSHIP_TYPE.HEADER, RELATIONSHIP_TYPE.FOOTER, RELATIONSHIP_TYPE.IMAGE):
                d.part.drop_rel(rel.rId)
        sec.page_width, sec.page_height = Cm(21), Cm(29.7)
        sec.top_margin = sec.bottom_margin = sec.left_margin = Cm(2.54)
        sec.right_margin = Cm(1.7179)
        sec.header_distance, sec.footer_distance = Cm(1), Cm(1.15)
        sec.different_first_page_header_footer = True
        if d.settings.element.find(qn("w:doNotAutoCompressPictures")) is None:
            d.settings.element.append(elemento("w:doNotAutoCompressPictures"))
        normal = next(s for s in d.styles if s.style_id == "Normal")
        normal.name = "Normal"
        for tam in d.styles.element.xpath("./w:docDefaults/w:rPrDefault/w:rPr/w:sz | ./w:docDefaults/w:rPrDefault/w:rPr/w:szCs"):
            tam.set(qn("w:val"), "24")
        estilo(d, "Normal").alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        for nombre in ("Title", "Heading 1", "Heading 2", "Heading 3", "Contenido título"):
            pf = estilo(d, nombre, negrita=True)
            pf.space_before = Pt(12)
            pf.keep_with_next = pf.keep_together = True
            pf.alignment = WD_ALIGN_PARAGRAPH.LEFT
        for nombre in ("Pie de figura", "Figura imagen", "Portada", "Pie académico", "Tabla celda"):
            pf = estilo(d, nombre)
            pf.alignment = WD_ALIGN_PARAGRAPH.CENTER
            pf.keep_together = True
        d.styles["Pie de figura"].paragraph_format.space_after = Pt(11)
        pf = d.styles["Figura imagen"].paragraph_format
        pf.space_after = Pt(3)
        pf.keep_with_next = True
        pf = estilo(d, "Tabla celda", tam=10.5)
        pf.alignment = WD_ALIGN_PARAGRAPH.CENTER
        pf.space_before = pf.space_after = Pt(2)
        pf.line_spacing = 1.0
        pf = estilo(d, "Código", tam=10, fuente="Consolas")
        pf.alignment, pf.line_spacing = WD_ALIGN_PARAGRAPH.LEFT, Pt(13)
        pf.space_after = Pt(0)
        pf.keep_together = True
        pf = estilo(d, "Bibliografía IEEE", tam=10.5)
        pf.alignment = WD_ALIGN_PARAGRAPH.LEFT
        pf.left_indent, pf.first_line_indent = Cm(0.8), Cm(-0.8)
        pf = estilo(d, "Ecuación", fuente="Cambria Math")
        pf.alignment = WD_ALIGN_PARAGRAPH.LEFT
        pf.keep_together = True
        pf.space_before, pf.space_after = Pt(1), Pt(7)
        pf.tab_stops.add_tab_stop(Cm(8.0), WD_TAB_ALIGNMENT.CENTER)
        pf.tab_stops.add_tab_stop(Cm(16.70), WD_TAB_ALIGNMENT.RIGHT)
        enc = sec.header.paragraphs[0]
        enc.style = d.styles["Pie académico"]
        enc.paragraph_format.space_after = Pt(0)
        enc.add_run().add_picture(str(ESCUDO), height=Cm(1.05))
        pie = sec.footer.paragraphs[0]
        pie.style = d.styles["Pie académico"]
        pie.paragraph_format.space_after = Pt(0)
        pie.alignment = WD_ALIGN_PARAGRAPH.LEFT
        pie.paragraph_format.tab_stops.add_tab_stop(Cm(16.70), WD_TAB_ALIGNMENT.RIGHT)
        pie.add_run(ASIGNATURA + "\t")
        campo(pie, "PAGE", "2")
        props = d.core_properties
        props.author = props.last_modified_by = " y ".join(a for a, _ in AUTORES)
        props.title = "Preinforme " + TITULO
        props.subject = ASIGNATURA
        props.keywords = "diarización, reconocimiento de voz, ruido, PCM, Shannon, Kaldi"
        props.comments = ""
        props.language = "es-CO"
        props.created = props.modified = datetime(2026, 11, 28)

    # ---------------------------------------------------------- bloques
    def p(self, texto="", estilo_nombre="Normal"):
        return self.doc.add_paragraph(texto, style=estilo_nombre)

    def h(self, texto, nivel=1, clave=None, salto=False):
        par = self.doc.add_heading(texto, level=nivel)
        par.paragraph_format.page_break_before = salto
        if clave:
            self.marcar(par, clave)
        return par

    def marcar(self, par, nombre):
        self.marcadores += 1
        par._p.insert(1 if par._p.pPr is not None else 0,
                      elemento("w:bookmarkStart", id=self.marcadores, name=nombre))
        par._p.append(elemento("w:bookmarkEnd", id=self.marcadores))

    def ref(self, clave):
        if clave not in REFERENCIAS:
            raise KeyError(clave)
        if clave not in self.orden_citas:
            self.orden_citas.append(clave)
        return self.orden_citas.index(clave) + 1

    def citar(self, texto, *claves, final="."):
        par = self.p(texto)
        par.add_run(" ")
        for k, clave in enumerate(claves):
            if k:
                par.add_run(", ")
            numero = self.ref(clave)
            enlace(par, f"[{numero}]", ancla=f"ref_{numero}")
        par.add_run(final)
        return par

    def lista(self, textos, numerada=False):
        numbering = self.doc.part.numbering_part.element
        ids = {int(x.get(qn("w:abstractNumId"))) for x in numbering.findall(qn("w:abstractNum"))}
        aid = max(ids, default=-1) + 1
        nivel = elemento("w:lvl", ilvl=0)
        nivel.extend([elemento("w:start", val=1), elemento("w:numFmt", val="decimal" if numerada else "bullet"),
                      elemento("w:lvlText", val="%1." if numerada else "•"), elemento("w:lvlJc", val="left")])
        formato = OxmlElement("w:pPr")
        formato.append(elemento("w:ind", left=400, hanging=290))
        nivel.append(formato)
        abstracto = elemento("w:abstractNum", abstractNumId=aid)
        abstracto.append(nivel)
        primero = numbering.find(qn("w:num"))
        if primero is None:
            numbering.append(abstracto)
        else:
            primero.addprevious(abstracto)
        numid = numbering.add_num(aid).numId
        for texto in textos:
            par = self.p(texto)
            par.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
            par.paragraph_format.space_after = Pt(4)
            pr = par._p.get_or_add_pPr().get_or_add_numPr()
            pr.get_or_add_ilvl().val = 0
            pr.get_or_add_numId().val = numid

    def secuencia(self, par, tipo):
        self.num[tipo] += 1
        campo(par, f"SEQ {tipo} \\* ARABIC", str(self.num[tipo]))

    def eq(self, *fragmentos):
        par = self.p(estilo_nombre="Ecuación")
        par.add_run("\t")
        mml = f'<math xmlns="{MATHML}">{row(*fragmentos)}</math>'
        par._p.append(self.convertir(etree.fromstring(mml.encode("utf-8"))).getroot())
        r = par.add_run("\t(")
        r.font.name = "Arial"
        self.secuencia(par, "Ecuacion")
        par.add_run(")").font.name = "Arial"

    def figura(self, archivo, pie, alt, ancho=15.9):
        par = self.p(estilo_nombre="Figura imagen")
        shape = par.add_run().add_picture(str(FIG / (archivo + ".png")), width=Cm(ancho))
        shape._inline.docPr.set("descr", alt)
        leyenda = self.p("Figura ", "Pie de figura")
        self.secuencia(leyenda, "Figura")
        leyenda.add_run(". " + pie)

    def tabla(self, titulo, cabecera, filas, anchos):
        cap = self.p("Tabla ", "Pie de figura")
        cap.paragraph_format.keep_with_next = True
        cap.paragraph_format.space_after = Pt(4)
        self.secuencia(cap, "Tabla")
        cap.add_run(". " + titulo)
        t = self.doc.add_table(rows=0, cols=len(cabecera))
        t.alignment, t.autofit = WD_TABLE_ALIGNMENT.CENTER, False
        for col, ancho in zip(t.columns, anchos):
            col.width = Cm(ancho)
        bordes = OxmlElement("w:tblBorders")
        for lado in ("top", "left", "bottom", "right", "insideH", "insideV"):
            bordes.append(elemento("w:" + lado, val="single", sz=4, color="C8C8C8"))
        t._tbl.tblPr.append(bordes)
        for index, fila in enumerate([cabecera, *filas]):
            r = t.add_row()
            trpr = r._tr.get_or_add_trPr()
            trpr.append(elemento("w:cantSplit"))
            if index == 0:
                trpr.append(elemento("w:tblHeader"))
            for j, (c, texto) in enumerate(zip(r.cells, fila)):
                c.width = Cm(anchos[j])
                c.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
                par = c.paragraphs[0]
                par.style = "Tabla celda"
                if j == 0:
                    par.alignment = WD_ALIGN_PARAGRAPH.LEFT
                par.paragraph_format.keep_with_next = index < len(filas)
                par.add_run(str(texto)).bold = index == 0
                if index == 0:
                    c._tc.get_or_add_tcPr().append(elemento("w:shd", fill="E7E6E6"))
        self.p().paragraph_format.space_after = Pt(2)

    def codigo(self, lineas):
        for k, linea in enumerate(lineas):
            par = self.p(linea, "Código")
            par.paragraph_format.keep_with_next = k < len(lineas) - 1

    # ---------------------------------------------------------- portada
    def portada(self):
        p = self.p(estilo_nombre="Portada")
        p.paragraph_format.space_before = Pt(10)
        p.add_run().add_picture(str(ESCUDO), height=Cm(3.2))
        filas = [("Proyecto final", "Title", 30), (TITULO, "Title", 3),
                 ("Preinforme de avance", "Title", 14)]
        for nombre, correo in AUTORES:
            filas += [(nombre, "Portada", 26 if nombre == AUTORES[0][0] else 10), (correo, "Portada", 0)]
        filas += [(ASIGNATURA, "Portada", 28), ("Asignatura 2025994 · Grupo 01 · 2026-II", "Portada", 0),
                  ("Docente Oswaldo Rojas Camacho", "Portada", 14),
                  ("Universidad Nacional de Colombia", "Portada", 30),
                  ("Facultad de Ingeniería · Sede Bogotá", "Portada", 0),
                  ("Bogotá D. C., 30 de noviembre de 2026", "Portada", 14),
                  ("Versión preliminar del 28 de noviembre de 2026", "Portada", 0)]
        for texto, estilo_nombre, espacio in filas:
            par = self.p(texto, estilo_nombre)
            par.alignment = WD_ALIGN_PARAGRAPH.CENTER
            par.paragraph_format.space_before = Pt(espacio)
            par.paragraph_format.space_after = Pt(4)
        par = self.p("Contenido", "Contenido título")
        par.paragraph_format.page_break_before = True
        campo(self.p(), 'TOC \\o "1-2" \\h \\z', "Actualizar tabla de contenido en Word")

    # ---------------------------------------------------------- 1-2
    def introduccion(self):
        self.h("Resumen preliminar", salto=True)
        self.p("Este preinforme documenta el estado de NoiseASR, un sistema local que compara tres ramas de "
               "procesamiento antes de la diarización y el reconocimiento de voz en inglés: la señal sin mejora, "
               "un filtro clásico y un autoencoder convolucional de eliminación de ruido. Se presentan el marco "
               "teórico, la planeación, la metodología y los controles de procesamiento de señales que ya pueden "
               "comprobarse con señales sintéticas. Los controles confirman que la mezcla alcanza la SNR "
               f"objetivo con un error máximo de {num(self.t['stft_y_snr']['error_max_snr_realizada_dB'], 7)} dB, "
               "que la cuantización PCM sigue la ley de 6,02 dB por bit y que una tasa PCM de 256 kbit/s supera la "
               "capacidad ideal de un enlace de 8 kHz con 20 dB. Aún no hay modelos entrenados, de modo que no se "
               "reportan tasas de error de palabras ni de diarización. Esa es la principal limitación de esta versión.")

        self.h("1. Introducción", salto=True)
        self.citar("El ruido de fondo, el zumbido eléctrico y la digitalización con pocos bits alteran la forma de "
                   "onda y el espectro de la voz. Un reconocedor automático puede confundir palabras y un sistema "
                   "de diarización puede asignar turnos al hablante equivocado. NoiseASR estudia ese problema en "
                   "voz continua en inglés, con uno a seis hablantes que hablan por turnos y sin solapamiento "
                   "importante", "spec")
        self.p("El sistema aplica la misma grabación a tres ramas de mejora y entrega cada salida a la misma "
               "cadena de detección de voz, agrupamiento de hablantes y reconocimiento. La comparación permite "
               "aislar el efecto de la mejora. La pregunta de investigación es la siguiente: ¿mejora la reducción "
               "de ruido con un autoencoder convolucional la diarización y el reconocimiento frente al filtrado "
               "clásico, bajo ruido y degradación digital controlados, y cuál es su costo en cómputo y en tasa "
               "de transmisión?")
        self.citar("El proyecto conecta los temas de la asignatura con bloques concretos del código: señales y "
                   "potencia, sistemas lineales, transformada de Fourier, muestreo, PCM, entropía y capacidad de "
                   "canal", "lathi", "shannon", final=". La Tabla 2 resume esa relación.")

        self.h("2. Objetivos")
        self.h("2.1 Objetivo general", 2)
        self.p("Evaluar el efecto del filtrado clásico y de la reducción de ruido mediante un autoencoder "
               "convolucional sobre la diarización y el reconocimiento de voz en inglés, usando grabaciones de "
               "prueba compartidas entre métodos y condiciones controladas de ruido y digitalización.")
        self.h("2.2 Objetivos específicos", 2)
        self.lista([
            "Modelar ruido y degradación PCM y comprobar su efecto mediante potencia, SNR, espectros y tasa binaria.",
            "Comparar la señal sin mejora, el filtrado clásico y el autoencoder usando la misma entrada por condición.",
            "Medir el error de transcripción, el error de diarización y el costo computacional con referencias y configuraciones documentadas.",
            "Analizar qué condiciones favorecen a cada método y qué casos quedan fuera del alcance demostrado.",
        ], numerada=True)
        self.tabla("Objetivos específicos, evidencia esperada y estado en esta versión.",
                   ["Objetivo", "Evidencia esperada", "Estado"], [
                       ["1. Ruido y PCM", "SNR realizada, espectros, SQNR, entropía, tasa R", "Controles sintéticos hechos"],
                       ["2. Tres ramas", "Mismo archivo por rama, figuras de espectrograma", "Código listo; sin voz evaluada"],
                       ["3. WER, DER y RTF", "per_recording.csv y aggregate.csv con S, D, I, N", "Pendiente: sin modelos"],
                       ["4. Análisis", "Casos favorables y desfavorables con cifras", "Parcial: casos DSP"],
                   ], [3.6, 7.2, 5.1])

    # ---------------------------------------------------------- 3
    def marco(self):
        self.h("3. Marco teórico", salto=True)
        self.p("Este capítulo reúne los modelos que usa cada bloque de NoiseASR. Cada subsección define las "
               "variables y sus unidades, enuncia los supuestos y termina en el parámetro del código que aplica "
               "la teoría. La Tabla 2 relaciona los temas de la asignatura con los módulos del repositorio.")
        self.tabla("Temas de la asignatura y bloque del sistema que los usa.", ["Tema", "Uso en NoiseASR", "Módulo"], [
            ["2.2 Magnitud de una señal", "Energía, potencia y SNR", "audio/information.py, noise.py"],
            ["2.4 Impulso unitario, 2.9 LTI", "Canal por respuesta al impulso", "audio/channel.py"],
            ["2.6–2.8, 2.11 Fourier y DFT", "Espectros y STFT del autoencoder", "audio/stft.py"],
            ["2.10 Filtros ideales y prácticos", "Máscara FFT, Butterworth y notch", "audio/filters.py"],
            ["3.1 Muestreo", "Remuestreo a 4, 8 y 16 kHz", "audio/channel.py"],
            ["3.2 PCM", "Cuantización de 4, 8 y 16 bits", "audio/pcm.py"],
            ["4.2 Medida de la información", "Entropía de índices PCM", "audio/information.py"],
            ["4.6–4.7 Capacidad de canal", "Shannon-Hartley frente a tasa PCM", "audio/information.py"],
            ["5.9 Algoritmo de Viterbi", "Decodificación GMM-HMM", "Kaldi, experiments/algorithms"],
        ], [5.4, 5.6, 4.9])

        self.m_canal()
        self.m_fourier()
        self.m_filtros()
        self.m_muestreo()
        self.m_informacion()
        self.m_capacidad()
        self.m_cdae()
        self.m_diarizacion()
        self.m_asr()
        self.m_metricas()

    # 3.1 ---------------------------------------------------------------
    def m_canal(self):
        def P(x): return sub(i("P"), i(x))
        def W(x): return row(i(x), paren(sup(i("e"), row(i("j"), i("ω")))))
        self.h("3.1 Modelo de canal LTI, energía, potencia y SNR", 2)
        self.citar("La señal de referencia s[n] es voz muestreada a 16 kHz con amplitud en [−1, 1). El canal "
                   "acústico la modifica con un sistema lineal e invariante en el tiempo (LTI) de respuesta al "
                   "impulso h[n] y le suma un ruido v[n] escalado por un factor α ≥ 0", "spec", final=":")
        self.eq(xn("x"), o("="), paren(i("h"), o("*"), i("s")), corch(i("n")), o("+"), i("α"), xn("v"))
        self.citar("Para una respuesta finita de Lₕ coeficientes, la convolución discreta es", "oppenheim", final=":")
        self.eq(paren(i("h"), o("*"), i("s")), corch(i("n")), o("="),
                sumlim(row(i("k"), o("="), n(0)), row(sub(i("L"), i("h")), o("−"), n(1)),
                       row(xn("h", "k"), idx("s", i("n"), o("−"), i("k")))))
        self.p("Linealidad significa que la respuesta a a·s₁ + b·s₂ es a·y₁ + b·y₂. Invariancia significa que "
               "retrasar la entrada retrasa la salida en la misma cantidad. Con h[n] = δ[n] solo sobrevive el "
               "término k = 0 y la señal pasa intacta; ese es el caso de los experimentos solo con ruido. En "
               "channel.py el canal acepta hasta 4096 coeficientes finitos, convoluciona con fftconvolve y "
               "recorta la salida a la longitud original para conservar la alineación con la referencia. Por el "
               "teorema de convolución, en frecuencia el canal multiplica espectros:")
        self.eq(W("Y"), o("="), W("H"), W("S"))
        self.p("Un archivo de N muestras tiene energía finita E. Para comparar señales de distinta duración se usa "
               "la potencia media sobre un conjunto de muestras ℳ. Por defecto ℳ contiene todas las muestras; "
               "mix_noise admite una máscara de actividad para que los silencios no rebajen la potencia de la voz:")
        self.eq(i("E"), o("="), suma(i("n"), sup(xn("s"), n(2))), o(","), tx("   "), P("s"), o("="),
                frac(n(1), absv(i("ℳ"))), suma(row(i("n"), o("∈"), i("ℳ")), sup(xn("s"), n(2))))
        self.p("La relación señal a ruido compara la potencia de la voz con la del ruido ya escalado, ambas "
               "medidas sobre la misma región:")
        self.eq(sub(tx("SNR"), tx("dB")), o("="), n(10), log(10, frac(P("s"), row(sup(i("α"), n(2)), P("v")))))
        self.p("Para lograr una SNR objetivo de r dB se iguala la expresión a r y se despeja α. Antes, mix_noise "
               "resta la media del ruido y lo repite desde un desfase aleatorio con semilla fija, de modo que la "
               "mezcla es reproducible:")
        self.eq(i("α"), o("="), raiz(frac(P("s"), row(P("v"), sup(n(10), row(i("r"), o("/"), n(10)))))))
        self.p("Si la mezcla sale de la escala digital, se aplica una misma ganancia g a la voz, al ruido y a la "
               "mezcla. Como g aparece en el numerador y en el denominador, la SNR no cambia:")
        self.eq(i("g"), o("="), fn("mín", n(1), o(","), frac(n("0,99"), row(bajo(tx("máx"), i("n")),
                paren(absv(xn("x")), o(","), absv(xn("s")))))))
        self.eq(n(10), log(10, frac(row(sup(i("g"), n(2)), P("s")), row(sup(i("g"), n(2)), sup(i("α"), n(2)), P("v")))),
                o("="), n(10), log(10, frac(P("s"), row(sup(i("α"), n(2)), P("v")))))
        self.p("Por eso la SNR realizada coincide con la objetivo salvo redondeo (sección 6.2). Normalizar x, s y "
               "v por separado rompería esta relación. Cuando existe una referencia limpia alineada, la SNR de "
               "salida de una rama con salida y[n] cuenta como error todo el residuo s − y, que incluye el ruido "
               "que queda y la distorsión de la voz:")
        self.eq(sub(tx("SNR"), tx("sal")), o("="), n(10), log(10, frac(suma(i("n"), sup(xn("s"), n(2))),
                suma(i("n"), sup(paren(xn("s"), o("−"), xn("y")), n(2))))))
        self.citar("Esta SNR castiga cualquier cambio de escala: si una rama devuelve y = c·s con c ≠ 1, el residuo "
                   "(1 − c)s cuenta como error aunque la forma de la voz sea perfecta. La SI-SDR evita ese efecto. "
                   "Resta la media de ambas señales, proyecta la salida sobre la referencia y mide solo lo que no "
                   "es paralelo a ella", "leroux", final=":")
        st, yt = tilde(i("s")), tilde(i("y"))
        sobj = sub(i("s"), tx("obj"))
        self.eq(sobj, o("="), frac(row(o("⟨"), yt, o(","), st, o("⟩")), sup(norma(st), n(2))), st, o(","), tx("   "),
                i("e"), o("="), yt, o("−"), sobj)
        self.eq(tx("SI-SDR"), o("="), n(10), log(10, frac(sup(norma(sobj), n(2)), sup(norma(i("e")), n(2)))))
        self.p("Aquí s̃ y ỹ son las señales sin media. Ambas métricas exigen que s y y tengan la misma longitud y "
               "estén alineadas muestra a muestra (snr y si_sdr en metrics.py). En grabaciones reales no hay "
               "referencia limpia y el sistema las reporta como «sin referencia» en lugar de estimarlas.")

    # 3.2 ---------------------------------------------------------------
    def m_fourier(self):
        mk = (i("m"), o(","), i("k"))
        def expo(signo): return sup(i("e"), row(*([o("−")] if signo < 0 else []), i("j"), n(2), i("π"), i("k"), i("n"), o("/"), i("N")))
        self.h("3.2 Análisis espectral: DFT, STFT y reconstrucción", 2)
        self.citar("La transformada discreta de Fourier (DFT) de N puntos y su inversa representan una señal finita "
                   "como suma de exponenciales complejas", "oppenheim", final=":")
        self.eq(idx("X", i("k")), o("="), sumlim(row(i("n"), o("="), n(0)), row(i("N"), o("−"), n(1)), row(xn("x"), expo(-1))))
        self.eq(xn("x"), o("="), frac(n(1), i("N")), sumlim(row(i("k"), o("="), n(0)), row(i("N"), o("−"), n(1)),
                row(idx("X", i("k")), expo(1))))
        self.p("El índice k corresponde a la frecuencia fₖ = k·fs/N. Con N = 512 y fs = 16 kHz, la separación "
               "entre bins es Δf = 31,25 Hz. Para una señal real se cumple la simetría hermítica, así que bastan "
               "los bins k = 0, …, N/2: 257 valores no redundantes.")
        self.eq(sub(i("f"), i("k")), o("="), frac(row(i("k"), sub(i("f"), i("s"))), i("N")), o(","), tx("   "),
                idx("X", i("N"), o("−"), i("k")), o("="), sup(i("X"), o("∗")), corch(i("k")))
        self.p("La voz solo es casi estacionaria en tramos de 20 a 30 ms. La transformada de Fourier de tiempo "
               "corto (STFT) aplica la DFT a tramas multiplicadas por una ventana w[n] y desplazadas H muestras:")
        self.eq(idx("X", *mk), o("="), sumlim(row(i("n"), o("="), n(0)), row(i("N"), o("−"), n(1)),
                row(idx("x", i("m"), i("H"), o("+"), i("n")), xn("w"), expo(-1))))
        self.eq(xn("w"), o("="), n("0,5"), corch(n(1), o("−"), fn("cos", frac(row(n(2), i("π"), i("n")), i("N")))), o(","),
                tx("   "), i("n"), o("="), n(0), o(","), o("…"), o(","), i("N"), o("−"), n(1))
        self.p("En stft.py, N = 512 (32 ms), H = 128 (8 ms, traslape de 75 %) y las tramas se centran rellenando "
               "con ceros. La ventana Hann reduce la fuga espectral: su primer lóbulo lateral queda unos 31 dB "
               "bajo el principal, frente a 13 dB de la ventana rectangular, a cambio de un lóbulo principal dos "
               "veces más ancho. Una ventana más larga mejora Δf y empeora la resolución en el tiempo; 32 ms "
               "separa los armónicos de una voz de 100 Hz sin borrar las transiciones entre fonemas.")
        self.p("El autoencoder no recibe |X| sino su compresión logarítmica. La función vale 0 cuando |X| = 0, se "
               "comporta como |X| para magnitudes pequeñas y como ln|X| para las grandes; así reduce el rango "
               "dinámico y evita el logaritmo de cero:")
        self.eq(idx("L", *mk), o("="), ln(n(1), o("+"), absv(idx("X", *mk))))
        self.citar("La transformada inversa (ISTFT) calcula la IDFT de cada trama y suma las tramas solapadas con la "
                   "misma ventana. Dividir por la suma de las ventanas al cuadrado da la estimación de mínimos "
                   "cuadrados de Griffin y Lim", "griffin", final=":")
        mh = (i("n"), o("−"), i("m"), i("H"))
        self.eq(row(gorro(i("s")), corch(i("n"))), o("="),
                frac(suma(i("m"), row(idx("w", *mh), sub(gorro(i("s")), i("m")), corch(*mh))),
                     suma(i("m"), row(sup(i("w"), n(2)), corch(*mh)))))
        self.p("Con una ventana Hann periódica y H = N/4 el denominador es constante (1,5), de modo que una STFT "
               "sin modificar se invierte exactamente. El autoencoder solo estima la magnitud M̂. La salida "
               "combina esa magnitud con la fase de la señal ruidosa:")
        self.eq(row(gorro(i("S")), corch(*mk)), o("="), row(gorro(i("M")), corch(*mk)),
                sup(i("e"), row(i("j"), o("∠"), idx("X", *mk))))
        self.p("Aunque M̂ fuera perfecta, el error de fase permanece. A SNR baja la fase ruidosa domina en los "
               "bins débiles y deja aspereza audible; es un límite del método, no del entrenamiento.")
        self.p("Los archivos largos se procesan en bloques de C = 32 768 muestras (2,048 s) con 50 % de traslape "
               "(enhancement.py). Cada bloque yc se pondera con wc y la salida es Σ wc·yc / Σ wc:")
        self.eq(row(sub(i("w"), i("c")), corch(i("n"))), o("="), sup(tx("sin"), n(2)),
                paren(frac(row(i("π"), paren(i("n"), o("+"), n("0,5"))), i("C"))))
        self.p("Dos bloques desplazados C/2 tienen pesos sin² y cos², que suman 1 en el interior. El desfase de "
               "media muestra evita pesos nulos en los extremos del archivo, donde solo hay un bloque, y la "
               "división por Σ wc mantiene la ganancia unitaria también allí.")

    # 3.3 ---------------------------------------------------------------
    def m_filtros(self):
        f1, f2 = sub(i("f"), n(1)), sub(i("f"), n(2))
        w0 = sub(i("ω"), n(0))
        def Hw(x="H"): return row(i(x), paren(sup(i("e"), row(i("j"), i("ω")))))
        self.h("3.3 Filtros ideales y prácticos", 2)
        self.citar("Un pasa-banda ideal entre f₁ y f₂ tiene ganancia 1 en la banda y 0 fuera de ella. Su respuesta "
                   "al impulso es la diferencia de dos funciones sinc", "lathi", final=":")
        self.eq(sub(i("H"), tx("ideal")), paren(i("f")), o("="), n(1), tx("  si  "), f1, o("≤"), absv(i("f")), o("≤"), f2,
                tx(" ;   "), n(0), tx("  en otro caso"))
        self.eq(i("h"), paren(i("t")), o("="), n(2), f2, fn("sinc", n(2), f2, i("t")), o("−"), n(2), f1,
                fn("sinc", n(2), f1, i("t")), o(","), tx("   "), fn("sinc", i("u")), o("="),
                frac(fn("sin", i("π"), i("u")), row(i("π"), i("u"))))
        self.p("h(t) dura infinito y es distinta de cero para t < 0, así que el filtro es no causal y no se puede "
               "realizar en tiempo real. Sus colas decaen como 1/t y producen oscilaciones antes y después de cada "
               "transitorio (ringing). apply_classical lo aproxima con una máscara sobre la rFFT del archivo "
               "completo; la Figura 3 muestra esas colas.")
        self.citar("Los filtros prácticos de la rama clásica son Butterworth de orden N = 4, diseñados con SciPy. "
                   "Su prototipo pasa-bajos de corte fc cumple", "scipy", final=":")
        self.eq(sup(absv(i("H"), paren(i("f"))), n(2)), o("="),
                frac(n(1), row(n(1), o("+"), sup(paren(i("f"), o("/"), sub(i("f"), i("c"))), row(n(2), i("N"))))))
        self.p("En f = fc la ganancia es 10 log₁₀(1/2) = −3,01 dB. Las primeras 2N − 1 derivadas de |H|² son nulas "
               "en f = 0, por eso se llama máximamente plano. Lejos del corte la magnitud cae 20N dB por década: "
               "80 dB por década con N = 4. SciPy obtiene el filtro digital con la transformación bilineal y, para "
               "el pasa-banda, transforma el prototipo en un filtro de orden 2N = 8 con dos flancos de 80 dB por "
               "década. El resultado se guarda como una cascada de K secciones de segundo orden (SOS):")
        def c(letra, k): return sub(i(letra), row(n(k), i("k")))
        self.eq(i("H"), paren(i("z")), o("="), prodlim(row(i("k"), o("="), n(1)), i("K"),
                frac(row(c("b", 0), o("+"), c("b", 1), zinv(1), o("+"), c("b", 2), zinv(2)),
                     row(n(1), o("+"), c("a", 1), zinv(1), o("+"), c("a", 2), zinv(2)))))
        self.p("Con orden 8, los polos de la forma directa son muy sensibles al redondeo de los coeficientes. En "
               "la cascada cada sección tiene solo un par de polos y sigue siendo estable.")
        self.p("El notch de iirnotch tiene dos ceros sobre el círculo unidad en ±ω₀ y dos polos un poco adentro:")
        self.eq(i("H"), paren(i("z")), o("="), i("g"), frac(row(n(1), o("−"), n(2), fn("cos", w0), zinv(1), o("+"), zinv(2)),
                row(n(1), o("−"), n(2), i("g"), fn("cos", w0), zinv(1), o("+"), paren(n(2), i("g"), o("−"), n(1)), zinv(2))))
        self.eq(w0, o("="), frac(row(n(2), i("π"), sub(i("f"), n(0))), sub(i("f"), i("s"))), o(","), tx("   "),
                i("g"), o("="), frac(n(1), row(n(1), o("+"), fn("tan", frac(row(i("π"), i("Δ"), i("f")), sub(i("f"), i("s")))))))
        self.p("Con f₀ = 60 Hz y Q = f₀/Δf = 30, el ancho a −3 dB es Δf = 2 Hz y g ≈ 0,99961. Los ceros anulan "
               "exactamente 60 Hz; la ganancia de unos −224 dB de la sección 6.3 es el límite numérico de esa "
               "anulación. El zumbido de noise.py tiene cinco armónicos de 60 Hz con amplitudes 1/h. Un notch solo "
               "en el fundamental quita la fracción ρ₁ de la potencia del zumbido, de modo que la mejora de SNR "
               "queda acotada:")
        self.eq(sub(i("ρ"), n(1)), o("="), frac(n(1), sumlim(row(i("h"), o("="), n(1)), n(5), sup(i("h"), row(o("−"), n(2))))),
                o("≈"), n("0,683"), o(","), tx("   "), sub(tx("ΔSNR"), tx("máx")), o("="), o("−"), n(10),
                log(10, row(n(1), o("−"), sub(i("ρ"), n(1)))), o("≈"), n("5,0"), tx("  dB"))
        self.p("Este límite explica la mejora de 4,9 dB medida en la sección 6.4. Por último, sosfiltfilt filtra "
               "hacia adelante, invierte la señal en el tiempo, vuelve a filtrar y la invierte de nuevo. En "
               "frecuencia equivale a:")
        self.eq(Hw("Y"), o("="), sup(absv(Hw()), n(2)), Hw("X"))
        self.p("La fase total es cero, así que no hay retardo de grupo ni desalineación con la referencia. A cambio, "
               "la atenuación en dB se duplica: el corte queda en −6,02 dB y cada flanco cae 160 dB por década. "
               "El método usa muestras futuras y solo sirve fuera de línea; para señales muy cortas el código usa "
               "sosfilt causal y lo registra en los metadatos.")

    # 3.4 ---------------------------------------------------------------
    def m_muestreo(self):
        fs = sub(i("f"), i("s"))
        self.h("3.4 Muestreo y modulación por codificación de pulsos", 2)
        self.citar("El muestreo ideal con periodo T = 1/fs multiplica la señal por un tren de impulsos. En "
                   "frecuencia, el espectro se repite cada fs", "shannon49", "lathi", final=":")
        self.eq(sub(i("X"), i("s")), paren(i("f")), o("="), fs,
                sumlim(row(i("k"), o("="), o("−"), o("∞")), o("∞"), row(i("X"), paren(i("f"), o("−"), i("k"), fs))))
        self.p("Si X(f) = 0 para |f| > fₘₐₓ y fs > 2·fₘₐₓ, las réplicas no se solapan y un pasa-bajos ideal "
               "recupera la señal. La frecuencia de Nyquist es la mitad de fs. Si la condición falla, una "
               "componente de frecuencia f₀ aparece en una frecuencia alias fₐ:")
        self.eq(sub(i("f"), i("N")), o("="), frac(fs, n(2)), o(","), tx("   "), sub(i("f"), i("a")), o("="),
                absv(sub(i("f"), n(0)), o("−"), i("k"), fs), o(","), tx("   "), i("k"), o("="),
                fn("redondeo", frac(sub(i("f"), n(0)), fs)))
        self.p("Con f₀ = 5 kHz y fs = 8 kHz se obtiene k = 1 y fₐ = 3 kHz, el valor medido en la sección 6.5. "
               "channel.py reduce fs con resample_poly, que sube la tasa por L, aplica un pasa-bajos FIR y la baja "
               "por M. De 16 a 8 kHz (L = 1, M = 2) el corte queda en 4 kHz. Al volver a 16 kHz para los modelos, la "
               "banda sobre la antigua frecuencia de Nyquist queda vacía: remuestrear no recupera lo perdido.")
        self.p("El cuantizador uniforme de pcm.py tiene L = 2ᵇ niveles en [−1, 1). El paso, el índice q y la "
               "muestra reconstruida son:")
        self.eq(i("Δ"), o("="), frac(n(2), i("L")), o("="), sup(n(2), row(n(1), o("−"), i("b"))), o(","), tx("   "),
                i("q"), o("="), tx("clip"), paren(row(o("⌊"), frac(row(i("x"), o("+"), n(1)), i("Δ")), o("⌋")), o(","),
                n(0), o(","), i("L"), o("−"), n(1)))
        self.eq(gorro(i("x")), o("="), o("−"), n(1), o("+"), paren(i("q"), o("+"), frac(n(1), n(2))), i("Δ"))
        self.p("Es un cuantizador de tipo mid-rise: los niveles están en ±Δ/2, ±3Δ/2, … y no hay nivel en cero, "
               "así que una entrada nula sale como ±Δ/2. Para |x| < 1 el error está en la zona granular, con "
               "|e| ≤ Δ/2. Las muestras con x ≥ 1 o x < −1 se recortan al nivel extremo y se cuentan como recortes. "
               "Si la señal recorre muchos niveles, el error e = x̂ − x se modela como ruido uniforme en "
               "[−Δ/2, Δ/2] e independiente de la señal. Su potencia es:")
        self.eq(subsup(i("σ"), i("q"), n(2)), o("="), frac(n(1), i("Δ")),
                row(integral(row(o("−"), i("Δ"), o("/"), n(2)), row(i("Δ"), o("/"), n(2))), sup(i("e"), n(2)), tx(" d"), i("e")),
                o("="), frac(sup(i("Δ"), n(2)), n(12)))
        self.p("Para un seno de amplitud A ≤ 1 la potencia es A²/2. Al sustituir Δ = 2¹⁻ᵇ se obtiene la relación "
               "señal a ruido de cuantización (SQNR):")
        self.eq(tx("SQNR"), o("="), frac(row(sup(i("A"), n(2)), o("/"), n(2)), row(sup(i("Δ"), n(2)), o("/"), n(12))),
                o("="), frac(n(3), n(2)), sup(i("A"), n(2)), sup(n(2), row(n(2), i("b"))))
        self.eq(sub(tx("SQNR"), tx("dB")), o("="), n(10), log(10, frac(n(3), n(2))), o("+"), n(20), i("b"), log(10, n(2)),
                o("+"), n(20), log(10, i("A")), o("≈"), n("1,76"), o("+"), n("6,02"), i("b"), o("+"), n(20), log(10, i("A")))
        self.p("Cada bit adicional suma 6,02 dB. Con 4 bits el error ya no es tan uniforme ni independiente y la "
               "fórmula pierde exactitud (sección 6.5). serialize escribe cada índice con b bits, primero el más "
               "significativo, y la tasa bruta de un canal mono, sin cabeceras ni empaquetado, es el producto de "
               "fs por b. Con 16 kHz y 16 bits, R = 256 kbit/s.")
        self.eq(i("q"), o("="), sumlim(row(i("i"), o("="), n(0)), row(i("b"), o("−"), n(1)),
                row(sub(i("c"), i("i")), sup(n(2), row(i("b"), o("−"), n(1), o("−"), i("i"))))), o(","), tx("   "),
                i("R"), o("="), fs, i("b"), tx("  bit/s"))

    # 3.5 ---------------------------------------------------------------
    def m_informacion(self):
        pi = sub(i("p"), i("i"))
        self.h("3.5 Medida de la información y entropía", 2)
        self.citar("La información propia de un índice mide su sorpresa: un índice raro aporta más información que "
                   "uno frecuente. La entropía es su valor esperado", "shannon", "cover", final=":")
        self.eq(i("I"), paren(sub(i("q"), i("i"))), o("="), o("−"), log(2, pi), tx("  bits"), o(","), tx("   "),
                i("H"), paren(i("Q")), o("="), o("−"), suma(i("i"), row(pi, log(2, pi))), tx("  bits/muestra"))
        self.p("entropy de information.py estima pᵢ con las frecuencias relativas nᵢ/N de los índices observados. "
               "Por la desigualdad de Gibbs, H(Q) es máxima cuando los L índices son equiprobables y vale cero "
               "cuando la secuencia es constante. La diferencia con b es la redundancia de PCM:")
        self.eq(n(0), o("≤"), i("H"), paren(i("Q")), o("≤"), log(2, i("L")), o("="), i("b"), o(","), tx("   "),
                i("ρ"), o("="), i("b"), o("−"), i("H"), paren(i("Q")))
        self.p("Con N muestras hay como mucho N índices distintos, así que la estimación cumple además "
               "H ≤ log₂ N. El seno de 1 s de la sección 6.5 tiene 16 000 muestras y H ≤ 13,97 bits; por eso con "
               "16 bits la entropía medida queda lejos de 16.")
        self.p("El primer teorema de Shannon fija el límite de la compresión sin pérdida. Ningún código prefijo "
               "que asigna una palabra a cada símbolo tiene longitud media L̄ menor que H(Q), y el código de "
               "Huffman, estudiado en el Taller 5, alcanza:")
        self.eq(i("H"), paren(i("Q")), o("≤"), f'<mover accent="true">{i("L")}<mo>¯</mo></mover>', o("<"),
                i("H"), paren(i("Q")), o("+"), n(1))
        self.p("Codificando bloques de k símbolos, la longitud por símbolo se acerca a H. PCM usa siempre b bits por "
               "muestra y no aprovecha la redundancia. NoiseASR no implementa ese codificador: calcular H solo "
               "mide cuánto se podría comprimir. Además, H(Q) es la entropía marginal, que trata cada muestra como "
               "independiente. La voz está muy correlacionada y su tasa de entropía es menor:")
        self.eq(sub(i("H"), o("∞")), o("="), bajo(tx("lím"), row(i("n"), o("→"), o("∞"))), frac(n(1), i("n")),
                i("H"), paren(sub(i("Q"), n(1)), o(","), o("…"), o(","), sub(i("Q"), i("n"))), o("≤"), i("H"), paren(i("Q")))
        self.p("Un codificador predictivo puede bajar de H(Q) por esa razón. La entropía tampoco mide significado "
               "ni inteligibilidad.")

    # 3.6 ---------------------------------------------------------------
    def m_capacidad(self):
        eta = frac(i("C"), i("B"))
        self.h("3.6 Capacidad del canal: teorema de Shannon-Hartley", 2)
        self.citar("El modelo es un canal continuo de banda B, con entrada de potencia media S y ruido blanco "
                   "gaussiano aditivo Z de densidad espectral bilateral N₀/2. La potencia de ruido en la banda es "
                   "N = N₀·B y la capacidad del canal es", "shannon49", final=":")
        self.eq(i("Y"), o("="), i("X"), o("+"), i("Z"), o(","), tx("   "), i("C"), o("="), i("B"),
                log(2, row(n(1), o("+"), frac(i("S"), row(sub(i("N"), n(0)), i("B"))))), tx("  bit/s"))
        self.eq(frac(i("S"), i("N")), o("="), sup(n(10), row(sub(tx("SNR"), tx("enlace")), o("/"), n(10))))
        self.citar("El segundo teorema de Shannon le da sentido operativo. Para toda tasa R < C existen códigos de "
                   "canal cuya probabilidad de error tiende a cero al crecer la longitud del bloque; para R > C no "
                   "puede hacerse arbitrariamente pequeña. C es un límite de existencia y no dice qué modulación lo "
                   "alcanza", "cover", final=". La eficiencia espectral ideal es:")
        self.eq(eta, o("="), log(2, row(n(1), o("+"), frac(i("S"), i("N")))), tx("  bit/s/Hz"))
        self.p("Con SNR alta, C/B se acerca a la SNR en dB dividida por 3,01: cada 3 dB añaden cerca de 1 bit/s/Hz. Con 20 dB, C/B = log₂ 101 = "
               "6,66 bit/s/Hz, y con B = 8 kHz la capacidad es 53,27 kbit/s. Si la potencia se escribe como energía "
               "por bit por tasa, S = Eb·R, y se transmite a R = C, resulta:")
        ebn0 = frac(sub(i("E"), i("b")), sub(i("N"), n(0)))
        self.eq(eta, o("="), log(2, row(n(1), o("+"), ebn0, eta)), tx("   ⇒   "), ebn0, o("="),
                frac(row(sup(n(2), row(i("C"), o("/"), i("B"))), o("−"), n(1)), row(i("C"), o("/"), i("B"))))
        self.p("Cuando C/B tiende a cero, el cociente tiende a ln 2, es decir −1,59 dB. Es el límite de Shannon: "
               "ningún enlace confiable opera con menos energía por bit respecto al ruido.")
        self.p("La SNR del enlace describe el medio de transmisión digital. Es distinta de la SNR acústica, que "
               "describe el ruido de la sala que entra al reconocedor. Shannon no predice cuántas palabras se "
               "reconocen. Solo indica si una tasa PCM R cabe, en principio, en el enlace: R ≤ C. channel.py "
               "calcula ese cociente R/C solo cuando se declaran B y la SNR del enlace.")

    # 3.7 ---------------------------------------------------------------
    def m_cdae(self):
        yh = gorro(i("Y"))
        def t1(x): return sub(i(x), row(i("t"), o("−"), n(1)))
        self.h("3.7 Mejora con un autoencoder convolucional", 2)
        self.citar("Un autoencoder de eliminación de ruido aprende a reconstruir la entrada limpia a partir de una "
                   "versión corrupta", "vincent", final=". Sea X la STFT de la mezcla y S la de la voz limpia. La red "
                   "f, con parámetros θ, recibe ln(1 + |X|) y estima directamente el log-espectro limpio:")
        self.eq(yh, o("="), sub(i("f"), i("θ")), paren(ln(n(1), o("+"), absv(i("X")))), o("≈"), ln(n(1), o("+"), absv(i("S"))))
        self.eq(gorro(i("M")), o("="), sup(i("e"), fn("mín", yh, o(","), n(12))), o("−"), n(1), o(","), tx("   "),
                gorro(i("s")), o("="), fn("ISTFT", gorro(i("M")), sup(i("e"), row(i("j"), o("∠"), i("X")))))
        self.p("El recorte en 12 evita desbordes al exponenciar. La Tabla 3 resume la red de dae.py. El espectro de "
               "257 × 257 se rellena a 264 × 264 para que tres divisiones por 2 den números enteros.")
        self.tabla("Arquitectura del autoencoder convolucional (dae.py).", ["Capa", "Núcleo / paso", "Salida", "Activación"], [
            ["Entrada", "—", "1 × 264 × 264", "—"],
            ["Conv2d 1→16", "3 / 2", "16 × 132 × 132", "GroupNorm(4), ReLU"],
            ["Conv2d 16→32", "3 / 2", "32 × 66 × 66", "GroupNorm(8), ReLU"],
            ["Conv2d 32→64", "3 / 2", "64 × 33 × 33", "GroupNorm(8), ReLU"],
            ["Conv2d 64→16 (cuello)", "3 / 1", "16 × 33 × 33", "GroupNorm(4), ReLU"],
            ["ConvTranspose2d 16→32", "4 / 2", "32 × 66 × 66", "GroupNorm(8), ReLU"],
            ["ConvTranspose2d 32→16", "4 / 2", "16 × 132 × 132", "GroupNorm(4), ReLU"],
            ["ConvTranspose2d 16→8", "4 / 2", "8 × 264 × 264", "GroupNorm(4), ReLU"],
            ["Conv2d 8→1 y recorte", "3 / 1", "1 × 257 × 257", "Softplus"],
        ], [4.9, 2.9, 3.9, 4.2])
        self.p("Con relleno p = 1, el tamaño de salida de una convolución y de una convolución transpuesta de "
               "núcleo k y paso s es:")
        hin = sub(i("H"), tx("ent"))
        self.eq(sub(i("H"), tx("sal")), o("="), row(o("⌊"), frac(row(hin, o("+"), n(2), i("p"), o("−"), i("k")), i("s")), o("⌋")),
                o("+"), n(1), o(","), tx("   "), sub(i("H"), tx("sal")), o("="), paren(hin, o("−"), n(1)), i("s"), o("−"),
                n(2), i("p"), o("+"), i("k"))
        self.p("Por ejemplo, ⌊(264 + 2 − 3)/2⌋ + 1 = 132 y (33 − 1)·2 − 2 + 4 = 66. El cuello de botella tiene "
               "16·33·33 = 17 424 valores frente a 69 696 de la entrada: una reducción de dimensión de 4:1, no un "
               "código binario comprimido. GroupNorm normaliza grupos de canales y no depende del tamaño del lote. "
               "Softplus, ln(1 + eᶻ), garantiza una salida positiva, coherente con ln(1 + |S|) ≥ 0.")
        self.p("La pérdida es el error absoluto medio sobre los bins válidos. La máscara M[m,k] vale 0 en tramas "
               "cuyo centro cae fuera del audio real; el relleno hasta 264 se quita antes de comparar "
               "(masked_magnitude_loss):")
        mk = (i("m"), o(","), i("k"))
        self.eq(sub(i("ℒ"), tx("mag")), o("="),
                frac(suma(row(i("m"), o(","), i("k")), row(idx("M", *mk), absv(row(yh, corch(*mk)), o("−"),
                     ln(n(1), o("+"), absv(idx("S", *mk)))))),
                     fn("máx", n(1), o(","), suma(row(i("m"), o(","), i("k")), idx("M", *mk)))))
        self.citar("Adam actualiza los parámetros θ con promedios móviles del gradiente gₜ y de su cuadrado, "
                   "corrige el sesgo inicial hacia cero y escala el paso de cada parámetro", "adam", final=":")
        self.eq(sub(i("m"), i("t")), o("="), sub(i("β"), n(1)), t1("m"), o("+"), paren(n(1), o("−"), sub(i("β"), n(1))),
                sub(i("g"), i("t")), o(","), tx("   "), sub(i("v"), i("t")), o("="), sub(i("β"), n(2)), t1("v"), o("+"),
                paren(n(1), o("−"), sub(i("β"), n(2))), subsup(i("g"), i("t"), n(2)))
        self.eq(sub(gorro(i("m")), i("t")), o("="), frac(sub(i("m"), i("t")), row(n(1), o("−"), subsup(i("β"), n(1), i("t")))),
                o(","), tx("   "), sub(gorro(i("v")), i("t")), o("="),
                frac(sub(i("v"), i("t")), row(n(1), o("−"), subsup(i("β"), n(2), i("t")))))
        self.eq(sub(i("θ"), i("t")), o("="), t1("θ"), o("−"), i("η"),
                frac(sub(gorro(i("m")), i("t")), row(raiz(sub(gorro(i("v")), i("t"))), o("+"), i("ε"))))
        self.p("adam_for usa η = 0,001, β₁ = 0,9, β₂ = 0,999 y ε = 10⁻⁸. common.py recorta la norma del gradiente "
               "a 5 y reduce η a la mitad si la pérdida de validación no mejora en 3 épocas (ReduceLROnPlateau). "
               "El autoencoder usa lotes de 16 y hasta 40 épocas con paciencia de 7. Son decisiones iniciales, no "
               "óptimos medidos.")

    # 3.8 ---------------------------------------------------------------
    def m_diarizacion(self):
        e = lambda k: sub(i("e"), i(k))
        self.h("3.8 Detección de voz y diarización", 2)
        self.citar("WebRTC VAD trabaja con PCM de 16 bits en tramas de 30 ms (480 muestras). Calcula la energía en "
                   "seis subbandas entre 80 Hz y 4 kHz y compara modelos gaussianos de voz y de ruido; el modo 2 es "
                   "un nivel intermedio de exigencia en una escala de 0 a 3", "webrtc",
                   final=". detect_speech suaviza las decisiones con una mediana de 5 tramas (150 ms), une silencios "
                   "de hasta 150 ms, descarta segmentos más cortos que 150 ms y añade 60 ms a cada lado.")
        self.p("Cada ventana de voz de 1,5 s, con salto de 0,5 s, se describe con 40 energías log-mel. El espectro "
               "de potencia usa tramas Hann de 25 ms (400 muestras), salto de 10 ms y N = 512. La escala mel imita "
               "la resolución del oído, casi lineal hasta 1 kHz y logarítmica por encima:")
        self.eq(i("m"), paren(i("f")), o("="), n(2595), log(10, row(n(1), o("+"), frac(i("f"), n(700)))))
        self.p("log_mel reparte 42 puntos equiespaciados en mel entre 20 y 7600 Hz; cada trío de puntos vecinos "
               "define el filtro triangular de una banda b. La característica de la banda b en la trama t es:")
        self.eq(idx("F", i("b"), o(","), i("t")), o("="), ln(fn("máx", suma(i("k"), row(sub(i("H"), i("b")), paren(sub(i("f"), i("k"))),
                sup(absv(idx("X", i("t"), o(","), i("k"))), n(2)))), o(","), sup(n(10), row(o("−"), n(6))))))
        self.citar("Después se resta la media y se divide por la desviación de cada banda sobre las tramas válidas de "
                   "la ventana. SpeakerEncoder aplica tres convoluciones 1D con núcleos 5, 3 y 3 y dilataciones 1, 2 "
                   "y 3, como una red de retardo temporal (TDNN); su campo receptivo es 1 + 4 + 2·2 + 2·3 = 15 "
                   "tramas, unos 150 ms. Para resumir una ventana de duración variable usa agrupamiento estadístico "
                   "de los 256 canales, como los x-vectors", "xvector", final=":")
        ht = sub(i("h"), i("t"))
        self.eq(i("μ"), o("="), frac(n(1), i("T")), suma(i("t"), ht), o(","), tx("   "), i("σ"), o("="),
                raiz(frac(n(1), i("T")), suma(i("t"), sup(paren(ht, o("−"), i("μ")), n(2)))))
        self.eq(i("z"), o("="), fn("ReLU", i("W"), corch(i("μ"), o(";"), i("σ")), o("+"), i("c")), o(","), tx("   "),
                i("e"), o("="), frac(i("z"), sub(norma(i("z")), n(2))), o("∈"), sup(tx("ℝ"), n(128)))
        self.p("El entrenamiento usa entropía cruzada sobre los hablantes de entrenamiento y Adam; la capa de "
               "clasificación se descarta en inferencia. Como ‖e‖ = 1, la distancia coseno equivale a media "
               "distancia euclídea al cuadrado:")
        self.eq(sub(i("d"), row(i("i"), i("j"))), o("="), n(1), o("−"), e("i"), o("·"), e("j"), o("="), frac(n(1), n(2)),
                sup(norma(e("i"), o("−"), e("j")), n(2)))
        self.p("cluster_embeddings agrupa las ventanas por enlace promedio. Parte de un grupo por ventana y une los "
               "dos grupos A y B más cercanos según la distancia media entre sus miembros, mientras esa distancia "
               "sea menor que el umbral τ = 0,35:")
        self.eq(i("D"), paren(i("A"), o(","), i("B")), o("="), frac(n(1), row(absv(i("A")), absv(i("B")))),
                suma(row(i("i"), o("∈"), i("A")), suma(row(i("j"), o("∈"), i("B")), sub(i("d"), row(i("i"), i("j"))))))
        self.p("El número de hablantes es el número de grupos al final; no se fija de antemano. Para formar turnos, "
               "cada intervalo de voz se divide en celdas de 0,1 s. Cada ventana vota por su grupo con un peso "
               "igual a su traslape con la celda por un factor de centralidad, máx(0,01; 1 − d/(W/2)), donde d es "
               "la distancia entre los centros de la celda y de la ventana y W la duración de la ventana. Ese "
               "factor favorece a las ventanas centradas en la celda. Un voto de mayoría sobre 3 "
               "celdas (0,3 s) suaviza las etiquetas, y las celdas contiguas del mismo grupo se unen. Las etiquetas "
               "SPEAKER_01, SPEAKER_02, … se asignan por orden de aparición y son anónimas: valen solo dentro de "
               "cada grabación.")

    # 3.9 ---------------------------------------------------------------
    def m_asr(self):
        def dt(t): return sub(i("δ"), t)
        tm1 = row(i("t"), o("−"), n(1))
        aij = sub(i("a"), row(i("i"), i("j")))
        bj = lambda t: row(ln(sub(i("b"), i("j")), paren(sub(i("o"), t))))
        self.h("3.9 Reconocimiento con MFCC, GMM-HMM y Viterbi", 2)
        self.citar("El reconocedor busca la frase W más probable dada la secuencia de vectores acústicos O. Por la "
                   "regla de Bayes, P(W|O) es proporcional a p(O|W)·P(W)", "rabiner", final=":")
        self.eq(sup(i("W"), o("∗")), o("="), bajo(tx("arg máx"), i("W")),
                corch(ln(i("p"), paren(i("O"), o("|"), i("W"))), o("+"), i("λ"), ln(i("P"), paren(i("W"))),
                      o("−"), sub(i("p"), tx("ins")), absv(i("W"))))
        self.p("p(O|W) es el modelo acústico y P(W) el modelo de lenguaje. λ = 10 es su peso, equivalente a una "
               "escala acústica de 0,1, y pᵢₙₛ es la penalización por palabra, 0 por defecto. Estos valores aún no "
               "se ajustaron con datos de desarrollo.")
        self.citar("Kaldi calcula los MFCC con tramas de 25 ms y salto de 10 ms: preénfasis, ventana, espectro de "
                   "potencia, banco mel, logaritmo y transformada coseno discreta (DCT) de las B energías del "
                   "banco", "davis", "kaldifeat", final=":")
        self.eq(sub(i("c"), i("n")), o("="), sumlim(row(i("b"), o("="), n(1)), i("B"), row(ln(sub(i("E"), i("b"))),
                fn("cos", frac(row(i("π"), i("n"), paren(i("b"), o("−"), frac(n(1), n(2)))), i("B"))))), o(","), tx("   "),
                i("n"), o("="), n(0), o(","), o("…"), o(","), n(12))
        self.p("La DCT decorrela las energías vecinas, lo que permite usar covarianzas diagonales. La normalización "
               "cepstral se deduce del modelo LTI de la sección 3.1. Un canal fijo multiplica el espectro por "
               "H(f); en escala logarítmica el producto se vuelve suma, ln|Y| = ln|H| + ln|S|, y la DCT convierte "
               "ln|H| en un desplazamiento constante del cepstro. Restar la media por hablante lo elimina:")
        self.eq(sub(gorro(i("c")), i("t")), o("="), sub(i("c"), i("t")), o("−"), frac(n(1), sub(i("T"), tx("h"))),
                suma(i("τ"), sub(i("c"), i("τ"))))
        self.p("apply-cmvn se ejecuta con --norm-vars=false: normaliza la media y no la varianza. Los grupos son los "
               "hablantes predichos de la misma grabación. add-deltas agrega derivadas de primer y segundo orden "
               "con ventana de 2 tramas, para 13 × 3 = 39 dimensiones:")
        th = i("θ")
        self.eq(sub(row(tx("Δ"), i("c")), i("t")), o("="),
                frac(sumlim(row(th, o("="), n(1)), n(2), row(th, paren(sub(i("c"), row(i("t"), o("+"), th)), o("−"),
                     sub(i("c"), row(i("t"), o("−"), th))))),
                     row(n(2), sumlim(row(th, o("="), n(1)), n(2), sup(th, n(2))))))
        self.p("Cada estado j del modelo oculto de Markov (HMM) da la probabilidad de un vector o ∈ ℝᴰ con una "
               "mezcla de gaussianas de covarianza diagonal:")
        self.eq(sub(i("b"), i("j")), paren(i("o")), o("="), suma(i("m"), row(sub(i("w"), row(i("j"), i("m"))),
                tx(" 𝒩"), paren(i("o"), o(";"), sub(i("μ"), row(i("j"), i("m"))), o(","), sub(i("Σ"), row(i("j"), i("m")))))))
        self.eq(ln(tx("𝒩"), paren(i("o"), o(";"), i("μ"), o(","), sup(i("σ"), n(2)))), o("="), o("−"), frac(n(1), n(2)),
                suma(i("d"), corch(ln(n(2), i("π"), subsup(i("σ"), i("d"), n(2))), o("+"),
                     frac(sup(paren(sub(i("o"), i("d")), o("−"), sub(i("μ"), i("d"))), n(2)), subsup(i("σ"), i("d"), n(2))))))
        self.p("diagonal_gmm_loglikelihood de experiments/algorithms/gmm.py calcula esta expresión y suma las "
               "componentes con log-sum-exp para no salir del rango numérico. El HMM λ = (π, A, B) añade "
               "probabilidades iniciales πⱼ y transiciones aᵢⱼ = P(qₜ = j | qₜ₋₁ = i). En Kaldi cada fonema es un "
               "HMM de izquierda a derecha con autolazos, y la receta pasa de monofonos a trifonos agrupados con "
               "un árbol de decisión. El entrenamiento alterna alineamiento forzado de Viterbi y re-estimación de "
               "máxima verosimilitud de pesos, medias y varianzas: es un método estadístico de tipo EM, no un "
               "descenso de gradiente con Adam. El modelo de lenguaje trigrama aproxima P(W) así:")
        self.eq(i("P"), paren(i("W")), o("≈"), bajo(o("∏"), i("i")),
                i("P"), paren(sub(i("w"), i("i")), o("|"), sub(i("w"), row(i("i"), o("−"), n(2))), o(","), sub(i("w"), row(i("i"), o("−"), n(1)))))
        self.citar("Kaldi compila todo el conocimiento en un transductor de estados finitos ponderado. G es el "
                   "trigrama, L el léxico que convierte palabras en fonemas, C el contexto que pasa de fonemas a "
                   "trifonos y H los HMM de cada trifono", "kaldi", "mohri", final=":")
        self.eq(tx("HCLG"), o("="), i("H"), o("∘"), i("C"), o("∘"), i("L"), o("∘"), i("G"))
        self.p("La búsqueda recorre HCLG.fst con poda: gmm-latgen-faster usa un haz de 13, hasta 7000 estados activos "
               "y un haz de retícula de 6. El algoritmo de Viterbi encuentra la secuencia de estados más probable "
               "por programación dinámica. En espacio logarítmico, para S estados y T tramas:")
        self.eq(dt(n(1)), paren(i("j")), o("="), ln(sub(i("π"), i("j"))), o("+"), bj(n(1)))
        self.eq(dt(i("t")), paren(i("j")), o("="), bajo(tx("máx"), i("i")), corch(dt(tm1), paren(i("i")), o("+"), ln(aij)),
                o("+"), bj(i("t")), o(","), tx("   "), sub(i("ψ"), i("t")), paren(i("j")), o("="), bajo(tx("arg máx"), i("i")),
                corch(dt(tm1), paren(i("i")), o("+"), ln(aij)))
        self.eq(subsup(i("q"), i("T"), o("∗")), o("="), bajo(tx("arg máx"), i("j")), dt(i("T")), paren(i("j")), o(","), tx("   "),
                subsup(i("q"), i("t"), o("∗")), o("="), sub(i("ψ"), row(i("t"), o("+"), n(1))),
                paren(subsup(i("q"), row(i("t"), o("+"), n(1)), o("∗"))))
        self.p("El costo es de orden T·S², frente a Sᵀ de probar todas las secuencias. Los logaritmos convierten "
               "productos en sumas: el producto de cientos de probabilidades menores que 1 se saldría del rango de "
               "coma flotante. viterbi.py sigue estos tres pasos: inicio, recursión con puntero de retroceso ψ y "
               "recorrido hacia atrás. El mismo algoritmo decodifica códigos convolucionales en canales digitales, "
               "pero allí recorre el enrejado del codificador y no estados acústicos.")

    # 3.10 --------------------------------------------------------------
    def m_metricas(self):
        cij = sub(i("C"), row(i("i"), i("j")))
        self.h("3.10 Métricas de evaluación", 2)
        self.p("La tasa de error de palabras (WER) cuenta sustituciones S, borrados D e inserciones I frente a N "
               "palabras de referencia. Los tres conteos salen del alineamiento de Levenshtein de mínimo costo "
               "entre la referencia normalizada y la hipótesis. La normalización pasa a minúsculas, quita la "
               "puntuación salvo el apóstrofo y no expande números:")
        self.eq(tx("WER"), o("="), frac(row(i("S"), o("+"), i("D"), o("+"), i("I")), i("N")))
        self.p("La WER puede superar 100 % por las inserciones; con N = 0 queda nula. Para la WER por hablante "
               "(cpWER) se concatena en orden temporal el texto de cada hablante, en la referencia (Rᵢ) y en la "
               "hipótesis (Hⱼ). Si los conteos difieren, se agregan flujos vacíos hasta el mayor de los dos. Con "
               "el costo Cᵢⱼ = S + D + I entre Rᵢ y Hⱼ se busca la asignación de hablantes de menor costo:")
        self.eq(sup(i("π"), o("∗")), o("="), bajo(tx("arg mín"), i("π")), suma(i("i"), sub(i("C"), row(i("i"), o(","), i("π"), paren(i("i"))))),
                o(","), tx("   "), tx("cpWER"), o("="), frac(suma(i("i"), sub(i("C"), row(i("i"), o(","), sup(i("π"), o("∗")), paren(i("i"))))),
                suma(i("i"), sub(i("N"), i("i")))))
        par = self.citar("cpWER se propuso para la transcripción de reuniones con varios hablantes", "watanabe")
        par.add_run(" metrics.py resuelve la asignación con linear_sum_assignment de SciPy, un algoritmo de la "
                    "familia del método húngaro que la encuentra en tiempo polinómico ")
        k = self.ref("kuhn")
        enlace(par, f"[{k}]", ancla=f"ref_{k}")
        par.add_run(".")
        self.citar("El error de diarización (DER) suma los tiempos de voz omitida, falsa alarma y confusión de "
                   "hablante frente al tiempo de voz de referencia, con la correspondencia de etiquetas que minimiza "
                   "el error. La evaluación principal ignora 0,25 s alrededor de cada frontera de referencia y "
                   "excluye el habla solapada", "pyannote", final=":")
        self.eq(tx("DER"), o("="), frac(row(sub(i("T"), tx("omit")), o("+"), sub(i("T"), tx("fa")), o("+"),
                sub(i("T"), tx("conf"))), sub(i("T"), tx("ref"))), o(","), tx("   "),
                sub(tx("E"), tx("conteo")), o("="), absv(gorro(i("K")), o("−"), i("K")))
        self.p("El costo computacional se mide con el factor de tiempo real (RTF). pipeline.py descuenta el tiempo de "
               "carga de los modelos; RTF < 1 significa que la rama procesa más rápido que la duración del audio. "
               "Es la medida de costo del objetivo 3 y se informa por rama.")
        self.eq(tx("RTF"), o("="), frac(row(sub(i("T"), tx("total")), o("−"), sub(i("T"), tx("carga"))), sub(i("T"), tx("audio"))))

    # ---------------------------------------------------------- 4
    def planeacion(self):
        self.h("4. Planeación", salto=True)
        self.h("4.1 Alcance e hipótesis", 2)
        self.p("El alcance incluye voz continua en inglés, mono, de 1 a 300 s, con uno a seis hablantes por turnos. "
               "Quedan fuera la separación de voces solapadas, la identificación de personas reales, el español y "
               "la transmisión en vivo. Las hipótesis se prueban, no se suponen:")
        self.lista([
            "Al bajar la SNR aumentan la WER y la DER.",
            "Un filtro clásico puede superar al autoencoder ante interferencias de banda estrecha, como el zumbido.",
            "Una mejor SNR de señal no garantiza menor WER ni menor DER.",
            "Reducir fs y b baja la tasa PCM, pero puede dañar el reconocimiento.",
            "Con hablantes y ruidos no vistos el desempeño será distinto al de entrenamiento.",
        ])
        self.h("4.2 Etapas, estado y evidencia", 2)
        self.tabla("Etapas del proyecto y estado registrado al 28 de noviembre de 2026.",
                   ["Etapa", "Trabajo", "Estado"], [
                       ["P0", "Entorno, configuración, Kaldi fijado", "Dependencias Python instaladas; Kaldi sin terminar"],
                       ["P1", "Datos, manifiestos, DSP y PCM", "Particiones auditadas en otro equipo; falta speechlab/data"],
                       ["P2", "Receta Kaldi y decodificador", "Código escrito; sin modelo entrenado"],
                       ["P3", "Autoencoder CDAE con Adam", "Pruebas de gradiente; sin entrenamiento con corpus"],
                       ["P4", "VAD, TDNN y agrupamiento", "Pruebas unitarias; sin entrenamiento real"],
                       ["P5", "Tubería de tres ramas", "Código escrito; falta prueba de extremo a extremo"],
                       ["P6", "API y página local", "En validación; falta prueba con micrófono"],
                       ["P7", "Benchmark y reportes", "Código escrito; sin corridas con voz"],
                       ["P8", "Extensiones (GMM y Viterbi didácticos)", "GMM y Viterbi hechos; Huffman y códigos de canal diferidos"],
                   ], [1.6, 6.3, 8.0])
        self.p("El estado proviene de docs/STATUS.md y docs/VERIFICATION.md. El registro de 40 pruebas aprobadas y "
               "una prueba de integración omitida corresponde al equipo donde se desarrolló el código; no se repitió "
               "en esta copia.")
        self.h("4.3 Cronograma hasta la entrega", 2)
        self.tabla("Cronograma de trabajo.", ["Fecha", "Actividad", "Evidencia de cierre"], [
            ["24–25 nov.", "Código base, datos smoke y pruebas unitarias", "STATUS.md y VERIFICATION.md"],
            ["28 nov.", "README, preinforme y controles DSP sintéticos", "Este documento y trazabilidad.json"],
            ["28–29 nov.", "Recuperar speechlab/data y verificar el entorno WSL", "Pruebas unitarias y scripts.health"],
            ["29 nov.", "Compilar Kaldi y entrenar el perfil smoke", "Bundles en artifacts/smoke"],
            ["29–30 nov.", "E0 con una grabación, luego E0, E1, E3 y E5", "results/<run_id>/aggregate.csv"],
            ["30 nov.", "Informe final y presentación", "Word, PDF y diapositivas"],
        ], [2.6, 7.4, 5.9])
        self.h("4.4 Riesgos y criterios de cierre", 2)
        self.tabla("Riesgos identificados y respuesta prevista.", ["Riesgo", "Efecto", "Respuesta"], [
            ["Falta speechlab/data en Git", "No arrancan app, benchmark ni entrenamiento", "Recuperar la copia original"],
            ["Compilación de Kaldi", "Sin ASR no hay WER", "Seguir setup_kaldi.sh con LAPACKE"],
            ["Memoria y tiempo", "Entrenamiento smoke incompleto", "Limitar a smoke y reportar alcance"],
            ["MUSAN de unos 11 GB", "Sin ruido ambiental real", "Usar ruido generado y declararlo"],
        ], [4.4, 5.4, 6.1])
        self.p("El proyecto pasa a revisión final cuando otra persona puede repetir la corrida documentada, ubicar "
               "la fuente de cada cifra y comparar el informe con la presentación. Si una etapa de entrenamiento "
               "queda pendiente, el informe declara el alcance que sí quedó demostrado.")

    # ---------------------------------------------------------- 5
    def metodologia(self):
        self.h("5. Desarrollo y metodología", salto=True)
        self.h("5.1 Arquitectura", 2)
        self.p("La Figura 1 muestra el flujo. La misma señal degradada entra a las tres ramas. Cada salida pasa por "
               "la misma detección de voz, el mismo agrupamiento de hablantes y el mismo decodificador Kaldi.")
        self.figura("fig_01_flujo_sistema", "Flujo de NoiseASR desde la entrada hasta las métricas.",
                    "Diagrama de bloques: entrada, canal simulado, tres ramas, VAD, embeddings, Kaldi y métricas.", 11.5)
        self.h("5.2 Ramas de mejora", 2)
        self.tabla("Perfiles de la rama clásica.", ["Perfil", "Parámetros", "Condición prevista"], [
            ["none", "Identidad", "Control sin mejora"],
            ["highpass", "Butterworth orden 4, 80 Hz", "Ruido de baja frecuencia"],
            ["bandpass", "Butterworth orden 4, 100–3800 Hz", "Ruido fuera de banda"],
            ["notch", "60 Hz, Q = 30", "Zumbido eléctrico"],
            ["ideal", "Máscara FFT 100–3800 Hz", "Comparación didáctica, no causal"],
        ], [3.0, 6.4, 6.5])
        self.p("La rama dae aplica el autoencoder en ventanas de 2,048 s con 50 % de traslape y conserva la "
               "duración exacta. La rama raw no modifica la señal.")
        self.h("5.3 Datos y particiones", 2)
        self.citar("El perfil smoke usa Mini LibriSpeech, que deriva de LibriSpeech", "librispeech",
                   final=". Los hablantes de prueba no aparecen en entrenamiento ni en desarrollo.")
        self.citar("El ruido ambiental previsto proviene de MUSAN y las reuniones reales de AMI", "musan", "ami",
                   final=". Para smoke solo se generó ruido sintético (generated_noise_v2).")
        self.tabla("Conteos de preparación registrados en el equipo original (25 nov. 2026).",
                   ["Partición", "Enunciados", "Hablantes", "Conversaciones"], [
                       ["train", "1427", "26", "10"], ["dev", "1089", "26", "10"], ["test", "92", "2", "10"],
                   ], [3.6, 4.1, 4.1, 4.1])
        self.p("Estas cifras se copian de docs/VERIFICATION.md. No se reprodujeron en esta copia porque faltan el "
               "paquete speechlab/data y los corpus.")
        self.h("5.4 Matriz experimental", 2)
        self.tabla("Experimentos previstos.", ["ID", "Condición", "Salidas", "Prioridad"], [
            ["E0", "Voz limpia, 16 kHz, 16 bits", "WER, DER, conteo", "Primera"],
            ["E1", "Ruido blanco, zumbido y ambiental; −10 a 30 dB", "WER, DER, ΔSNR, RTF", "Primera"],
            ["E2", "Ruido y hablantes no vistos", "Generalización", "Después"],
            ["E3", "fs 4, 8, 16 kHz × b 4, 8, 16", "Tasa, entropía, WER", "Primera"],
            ["E4", "Distorsión LTI selectiva", "Respuesta, WER, DER", "Después"],
            ["E5", "Barrido teórico B y SNR del enlace", "C frente a R", "Primera"],
            ["E6", "Reuniones AMI", "WER, DER, cpWER", "Si hay tiempo"],
            ["E8", "Solapamiento y turnos cortos", "Límites", "Si hay tiempo"],
        ], [1.4, 6.8, 4.6, 3.1])
        self.h("5.5 Métricas y referencia necesaria", 2)
        self.tabla("Métricas y dato de referencia que requieren.", ["Métrica", "Necesita", "Sin ese dato"], [
            ["WER", "Texto de referencia", "Sin referencia"],
            ["DER y conteo", "Turnos con tiempos", "Sin referencia"],
            ["cpWER", "Texto por hablante", "Sin referencia"],
            ["SNR y SI-SDR de salida", "Señal limpia alineada", "Sin referencia"],
            ["R, H(Q), C, RTF", "Solo la señal y la configuración", "Siempre calculable"],
        ], [4.3, 6.0, 5.6])
        self.p("Las comparaciones entre ramas usan las mismas grabaciones, semillas y versiones de modelo. Los "
               "intervalos de confianza remuestrean los identificadores de grabación con 1000 réplicas y semilla "
               "fija. Los parámetros se ajustan con desarrollo y se congelan antes de evaluar prueba.")
        self.h("5.6 Procedimiento de los controles de este preinforme", 2)
        self.p("Los controles de la sección 6 se generaron con docs/informe/generar_figuras_preinforme.py. El "
               "programa llama a generate_noise, mix_noise, apply_classical, filter_sos, quantize, serialize, "
               "entropy y capacity del paquete speechlab.audio. Usa una señal armónica sintética de 2 s con "
               "f0 = 150 Hz y 20 armónicos, que no es voz. Cada cifra queda registrada en docs/informe/"
               "trazabilidad.json junto al commit y las versiones de Python, NumPy y SciPy.")

    # ---------------------------------------------------------- 6
    def resultados(self):
        t = self.t
        self.h("6. Resultados preliminares", salto=True)
        self.h("6.1 Protocolo y tipo de evidencia", 2)
        self.tabla("Tipo de evidencia de cada resultado.", ["Resultado", "Tipo", "Grabaciones de voz"], [
            ["SNR objetivo frente a realizada", "Control sintético", "0"],
            ["Espectros de ruido", "Control sintético", "0"],
            ["Respuesta de filtros y SNR de salida", "Control sintético", "0"],
            ["SQNR, entropía y tasa PCM", "Control sintético y cálculo", "0"],
            ["Capacidad frente a tasa PCM (E5)", "Cálculo teórico", "0"],
            ["WER, DER, cpWER y conteo", "Medición con voz", "Pendiente"],
        ], [6.6, 5.2, 4.1])

        self.h("6.2 Mezcla de ruido y SNR realizada", 2)
        s = t["stft_y_snr"]
        self.p(f"Se mezclaron cuatro tipos de ruido con cinco SNR objetivo (−5, 0, 5, 10 y 20 dB), en total "
               f"{s['pares_snr_probados']} pares. La mayor diferencia entre la SNR objetivo y la realizada fue "
               f"{num(s['error_max_snr_realizada_dB'], 7)} dB. La ganancia común fue 1 en todos los casos, porque "
               "no hubo riesgo de recorte. La Figura 2 muestra la densidad espectral de potencia de cada ruido.")
        r = t["ruidos"]["datos"]
        self.figura("fig_02_espectros_ruido", "Densidad espectral de potencia de los ruidos generados, con potencia unitaria.",
                    "Cuatro paneles: ruido blanco plano, rosa decreciente, zumbido con picos en 60 Hz y armónicos, e impulsivo plano.")
        self.p(f"Entre 100 Hz y 4 kHz, la pendiente del ruido rosa fue {num(r['pink']['pendiente_dB_por_decada_100_4000Hz'], 2)} "
               f"dB por década, cerca de los −10 dB por década de un espectro 1/f. El blanco ({num(r['white']['pendiente_dB_por_decada_100_4000Hz'], 2)}) "
               f"y el impulsivo ({num(r['impulsive']['pendiente_dB_por_decada_100_4000Hz'], 2)}) son planos. El zumbido "
               f"concentra su potencia en el bin de {num(r['hum']['pico_Hz'], 1)} Hz, el más cercano a 60 Hz con 3,9 Hz de resolución.")

        self.h("6.3 Filtros clásicos", 2)
        g = t["filtros"]["ganancia_dB"]
        self.figura("fig_03_filtros", "Magnitud de los filtros clásicos (arriba) y respuesta al impulso del pasa-banda frente a la máscara ideal (abajo).",
                    "La máscara ideal tiene un corte abrupto y oscilaciones largas; el Butterworth tiene una caída suave y una respuesta corta.")
        self.tabla("Ganancia de los filtros en frecuencias de control, en dB.",
                   ["Filtro", "50 Hz", "60 Hz", "100 Hz", "1 kHz", "3,8 kHz", "6 kHz"],
                   [[nombre, *[num(g[k][f], 2) if g[k][f] > -100 else "< −100" for f in ("50", "60", "100", "1000", "3800", "6000")]]
                    for nombre, k in (("Pasa-altos 80 Hz", "highpass"), ("Pasa-banda", "bandpass"), ("Notch 60 Hz", "notch"))],
                   [3.7, 2.0, 2.0, 2.0, 2.0, 2.1, 2.1])
        e = t["filtros"]["energia_fuera_de_5ms_pct"]
        self.p("Las ganancias son las de un solo paso de sosfreqz. Con sosfiltfilt la señal pasa dos veces, así "
               "que la atenuación en dB se duplica. Los bordes del pasa-banda quedan en −3,01 dB, como corresponde "
               f"a un Butterworth. En la respuesta al impulso, la máscara ideal deja {num(e['ideal'], 3)} % de su "
               f"energía a más de 5 ms del impulso, frente a {num(e['bandpass_filtfilt'], 3)} % del Butterworth. "
               "Esa diferencia es el «ringing» del filtro ideal no causal.")

        self.h("6.4 Espectrogramas y SNR de salida con señal sintética", 2)
        c = s["casos"]
        self.figura("fig_04_stft_limpia_ruido_filtro", "STFT de la señal sintética limpia, con zumbido a 0 dB y tras el notch de 60 Hz, con la misma escala de color.",
                    "El notch quita la línea de 60 Hz, pero las líneas de 120, 180, 240 y 300 Hz siguen presentes.")
        self.tabla("SNR de entrada y de salida de la rama clásica con la señal sintética.",
                   ["Ruido", "Filtro", "SNR entrada (dB)", "SNR salida (dB)", "Cambio (dB)"],
                   [[nombre, filtro, num(c[k]["snr_entrada_dB"], 2), num(c[k]["snr_salida_dB"], 2),
                     num(c[k]["snr_salida_dB"] - c[k]["snr_entrada_dB"], 2)]
                    for nombre, filtro, k in (("Zumbido", "Notch 60 Hz", "hum_0dB_notch"),
                                              ("Zumbido", "Pasa-altos 80 Hz", "hum_0dB_highpass"),
                                              ("Blanco", "Pasa-banda", "white_5dB_bandpass"),
                                              ("Rosa", "Pasa-banda", "pink_5dB_bandpass"))],
                   [2.6, 3.6, 3.3, 3.3, 3.1])
        self.p("El notch mejora unos 4,9 dB y no más. El zumbido generado tiene cinco armónicos con amplitud 1/h, "
               "y el de 60 Hz lleva el 68 % de su potencia. Quitar solo ese armónico deja el 32 % restante, lo que "
               "limita la mejora a unos 5 dB. Es un caso desfavorable para el perfil notch por defecto. Con ruido "
               "blanco, el pasa-banda solo quita la parte fuera de 100–3800 Hz; con ruido rosa gana más porque ese "
               "ruido tiene más potencia en bajas frecuencias. Estas cifras son de una señal sintética y no "
               "predicen la WER.")

        self.h("6.5 Muestreo, PCM y entropía", 2)
        pc = t["pcm"]
        tasas = pc["tasas_bps"]
        self.tabla("Tasa PCM mono R = fs·b, en kbit/s, y frecuencia de Nyquist.",
                   ["fs", "Nyquist", "b = 4", "b = 8", "b = 16"],
                   [[f"{fs} kHz", f"{fs / 2:g} kHz".replace(".", ","), *[num(tasas[f"{fs}k_{b}b"] / 1000, 0) for b in (4, 8, 16)]]
                    for fs in (4, 8, 16)], [3.0, 3.0, 3.3, 3.3, 3.3])
        fil = pc["filas"]
        self.p("La tasa se comprobó contando bits: la señal sintética de 2 s a 16 kHz produjo "
               f"{num(fil[0]['bits_serializados_2s'], 0)}, {num(fil[1]['bits_serializados_2s'], 0)} y "
               f"{num(fil[2]['bits_serializados_2s'], 0)} bits con 4, 8 y 16 bits por muestra, es decir "
               "32 000 muestras × b. La deserialización recuperó los índices exactos.")
        self.figura("fig_05_pcm_sqnr_entropia", "SQNR de un seno de amplitud 0,9 (izquierda) y entropía de los índices cuantizados (derecha).",
                    "La SQNR medida sigue la recta teórica. La entropía crece con b y queda bajo la cota H = b.")
        self.tabla("SQNR y entropía de los índices PCM.",
                   ["b", "Niveles", "SQNR medida (dB)", "SQNR teórica (dB)", "H seno", "H armónica"],
                   [[r["bits"], num(r["niveles"], 0), num(r["sqnr_seno_dB"], 2), num(r["sqnr_teorica_dB"], 2),
                     num(r["entropia_seno"], 3), num(r["entropia_armonica"], 3)] for r in fil],
                   [1.4, 2.4, 3.2, 3.2, 2.8, 2.9])
        a = pc["aliasing_5kHz_a_8kHz"]
        self.p("La SQNR medida queda a menos de 0,5 dB de la fórmula. La entropía de la señal armónica es menor "
               "que la del seno porque sus tramos de silencio repiten el mismo índice. Con 16 bits la entropía es "
               "mucho menor que b: el seno tiene 16 000 muestras y la señal armónica 32 000, menos que los 65 536 "
               "niveles, así que H no puede pasar de log₂ N (13,97 y 14,97 bits). Además, un seno de "
               f"5 kHz llevado a 8 kHz sin filtro aparece en {num(a['pico_sin_filtro_Hz'], 0)} Hz por aliasing; "
               f"con resample_poly su potencia baja {num(-a['atenuacion_con_resample_poly_dB'], 1)} dB.")

        self.h("6.6 Capacidad frente a tasa PCM (E5)", 2)
        cap = t["capacidad"]
        self.figura("fig_06_capacidad_shannon", "Capacidad de Shannon-Hartley frente a la SNR del enlace para tres anchos de banda, con dos tasas PCM de referencia.",
                    "Las curvas crecen con la SNR; la línea de 256 kbit/s queda por encima de la curva de 8 kHz.")
        self.tabla("Comparación entre tasa PCM y capacidad ideal.",
                   ["B", "SNR enlace", "R (kbit/s)", "C (kbit/s)", "R/C", "¿Cabe?"],
                   [[f"{x['B_Hz'] // 1000} kHz", f"{x['snr_enlace_dB']} dB", num(x["R_bps"] / 1000, 0),
                     num(x["C_bps"] / 1000, 2), num(x["R_sobre_C"], 3), "Sí" if x["factible_en_principio"] else "No"]
                    for x in cap["casos"]], [2.3, 2.6, 2.7, 2.7, 2.6, 2.0])
        self.p(f"Con B = 8 kHz y 20 dB, capacity() devuelve {num(cap['C_8kHz_20dB_bps'], 2)} bit/s. La fórmula "
               f"directa B·log₂(101) da el mismo valor con una diferencia de {cap['diferencia_bps']:.1e} bit/s. "
               "Un PCM de 16 kHz y 16 bits necesita 4,8 veces esa capacidad. Solo el PCM de 8 bits a 8 kHz cabe en "
               "el enlace de 16 kHz y 30 dB. Este resultado es teórico y no dice nada sobre la WER.")

        self.h("6.7 Resultados con voz", 2)
        self.tabla("Resultados de reconocimiento y diarización.", ["Experimento", "WER", "DER", "Conteo", "Estado"], [
            ["E0 limpio", "—", "—", "—", "Pendiente: sin modelos"],
            ["E1 ruido", "—", "—", "—", "Pendiente: sin modelos"],
            ["E3 PCM", "—", "—", "—", "Pendiente: sin modelos"],
        ], [3.2, 2.0, 2.0, 2.2, 6.5])
        self.p("No hay modelos ASR, DAE ni de hablante entrenados en artifacts/. Por eso estas celdas quedan vacías. "
               "Se completarán solo con salidas reales del benchmark.")

    # ---------------------------------------------------------- 7-8
    def cierre(self):
        self.h("7. Discusión preliminar", salto=True)
        self.p("Los controles confirman que los bloques de señal hacen lo que dice la teoría: la mezcla fija la SNR "
               "pedida, los filtros tienen la respuesta esperada, la cuantización sigue 6,02 dB por bit y la tasa "
               "PCM se puede contar en bits. Esto da confianza en las entradas de los experimentos con voz, pero no "
               "responde la pregunta de investigación.")
        self.p("El caso del notch muestra un riesgo para la comparación de ramas. Un filtro elegido para el "
               "fundamental de 60 Hz deja los armónicos y mejora solo unos 5 dB. El autoencoder podría aprender a "
               "quitar todos los armónicos, o podría borrar también componentes graves de la voz. Por eso la "
               "evaluación debe medir la WER y no solo la SNR.")
        self.p("También hay que separar dos ruidos distintos. La SNR acústica describe lo que oye el reconocedor. "
               "La SNR del enlace describe el medio digital y solo entra en la capacidad de Shannon. Un PCM que cabe "
               "en el enlace puede llevar voz muy ruidosa, y una voz limpia puede necesitar más tasa que la "
               "disponible.")
        self.p("Limitaciones de esta versión: no hay modelos entrenados; falta el paquete speechlab/data en Git; "
               "las pruebas unitarias no se repitieron en esta copia; los controles usan una señal sintética y un "
               "entorno Windows distinto del fijado en requirements.lock; y no hay ruido ambiental de MUSAN.")

        self.h("8. Conclusiones preliminares")
        self.lista([
            f"La mezcla de ruido alcanza la SNR objetivo con un error menor que {num(1e-6, 6)} dB en 20 pares (objetivo 1).",
            "La SQNR medida sigue 6,02b + 1,76 + 20 log A con menos de 0,5 dB de diferencia para 4, 8 y 16 bits (objetivo 1).",
            "Un PCM de 256 kbit/s no cabe en un enlace ideal de 8 kHz y 20 dB, cuya capacidad es 53,27 kbit/s (objetivo 1, E5).",
            "El notch de 60 Hz mejora la SNR de la señal sintética solo 4,9 dB porque los armónicos del zumbido siguen presentes (objetivo 4).",
            "Los objetivos 2 y 3 siguen abiertos: requieren modelos entrenados y grabaciones de prueba con referencia.",
        ])

        self.h("Referencias", salto=True)
        for idx, clave in enumerate(self.orden_citas, 1):
            texto, url = REFERENCIAS[clave]
            par = self.p(f"[{idx}]\t{texto}", "Bibliografía IEEE")
            self.marcar(par, f"ref_{idx}")
            if url:
                par.add_run(" ")
                enlace(par, "Disponible en línea", url=url)

    # ---------------------------------------------------------- anexos
    def anexos(self):
        self.h("Anexo A. Guía de ejecución desde un clon limpio", salto=True)
        self.p("El entorno del proyecto es Ubuntu o WSL2 con Python 3.11. El README del repositorio tiene la guía "
               "completa. Orden mínimo para el perfil smoke:")
        self.codigo(["git clone https://github.com/JuanDiegoMT/NoiseASR.git", "cd NoiseASR",
                     "python3.11 -m venv .venv && source .venv/bin/activate",
                     "python -m pip install -r requirements.lock", "python -m pip install --no-deps -e .",
                     "python -m scripts.health", "bash scripts/setup_kaldi.sh",
                     "python -m scripts.download_data --profile smoke --datasets librispeech musan lm",
                     "python -m scripts.prepare_data --profile smoke",
                     "python -m scripts.generate_conversations --profile smoke",
                     "bash scripts/train_asr.sh --profile smoke --jobs 2",
                     "python -m speechlab.training.train_dae --config configs/smoke.yaml --device auto",
                     "python -m speechlab.training.train_speaker --config configs/smoke.yaml --device auto",
                     "python -m scripts.tune_diarization --config configs/smoke.yaml",
                     "python -m scripts.validate_models --profile smoke",
                     "python -m speechlab.evaluation.benchmark --config configs/smoke.yaml --experiments E0 --limit 1"])
        self.p("Para regenerar las figuras y este documento, en Windows con Word:")
        self.codigo(["python docs/informe/generar_figuras_preinforme.py",
                     "python docs/informe/generar_preinforme.py --sobrescribir",
                     "powershell -File docs/informe/revisar_word.ps1 -Pdf"])

        self.h("Anexo B. Mapa del código")
        self.tabla("Carpetas principales del repositorio.", ["Carpeta", "Contenido"], [
            ["app/", "API FastAPI, cola SQLite y página local de grabación"],
            ["speechlab/audio/", "E/S, ruido, filtros, STFT, PCM, información y canal"],
            ["speechlab/models/", "Autoencoder, TDNN de hablante, VAD y adaptador Kaldi"],
            ["speechlab/inference/", "Diarización y tubería de tres ramas"],
            ["speechlab/training/", "Entrenamiento con Adam del autoencoder y del modelo de hablante"],
            ["speechlab/evaluation/", "Métricas, benchmark y reportes"],
            ["speechlab/data/", "Manifiestos y corpus (falta en Git)"],
            ["scripts/", "Descarga, preparación, Kaldi, validación y demostración"],
            ["configs/", "Perfiles smoke y final en YAML"],
            ["experiments/algorithms/", "GMM y Viterbi didácticos"],
            ["tests/", "Pruebas unitarias y de integración"],
            ["docs/", "Estado, verificación, decisiones, datos y este informe"],
        ], [5.0, 10.9])

        self.h("Anexo C. Trazabilidad de las cifras")
        e = self.t["entorno"]
        self.tabla("Origen de las cifras de la sección 6.", ["Cifra", "Función", "Clave en trazabilidad.json"], [
            ["SNR realizada", "noise.mix_noise", "stft_y_snr"],
            ["Espectros de ruido", "noise.generate_noise", "ruidos"],
            ["Ganancias de filtros", "filters.filter_sos", "filtros"],
            ["SNR de salida", "filters.apply_classical", "stft_y_snr.casos"],
            ["SQNR, bits, entropía", "pcm.quantize, pcm.serialize, information.entropy", "pcm"],
            ["Capacidad", "information.capacity", "capacidad"],
        ], [3.8, 7.0, 5.1])
        self.p(f"Corrida del {self.t['generado'].replace('T', ' a las ')} sobre el commit {e['commit']}, con Python "
               f"{e['python']}, NumPy {e['numpy']}, SciPy {e['scipy']} y Matplotlib {e['matplotlib']} en Windows. "
               "Las STFT de la Figura 4 usan scipy.signal.stft con los mismos parámetros de speechlab/audio/stft.py, "
               "porque PyTorch no está instalado en ese entorno.")



def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--salida", type=Path, default=SALIDA)
    cli.add_argument("--sobrescribir", action="store_true")
    args = cli.parse_args()
    if args.salida.exists() and not args.sobrescribir:
        cli.error("El Word ya existe. Usar --sobrescribir para regenerarlo.")
    traza = json.loads((INFORME / "trazabilidad.json").read_text(encoding="utf-8"))
    informe = Informe(traza)
    informe.portada()
    informe.introduccion()
    informe.marco()
    informe.planeacion()
    informe.metodologia()
    informe.resultados()
    informe.cierre()
    informe.anexos()
    informe.doc.save(args.salida)
    print(f"{args.salida} {informe.num} referencias={len(informe.orden_citas)}")


if __name__ == "__main__":
    main()
