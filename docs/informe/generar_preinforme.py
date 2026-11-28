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

        self.h("3.1 Modelo de canal, potencia y SNR", 2)
        self.citar("La señal de referencia s[n] pasa por un sistema lineal e invariante h[n] y se le suma un ruido "
                   "v[n] escalado por α. Si no se elige un canal, h es el impulso unitario", "spec")
        self.eq(xn("x"), o("="), paren(i("h"), o("*"), i("s")), corch(i("n")), o("+"), i("α"), xn("v"))
        self.p("La energía y la potencia media de una señal discreta de N muestras son:")
        self.eq(i("E"), o("="), suma(i("n"), sup(xn("s"), n(2))), o(","), tx("   "), i("P"), o("="), frac(i("E"), i("N")))
        self.p("La relación señal a ruido compara potencias medidas sobre la misma región. Para lograr una SNR "
               "objetivo r en dB, el código calcula el factor α y luego mide la SNR realizada:")
        self.eq(sub(tx("SNR"), tx("dB")), o("="), n(10), log(10, frac(sub(i("P"), i("s")), sub(i("P"), i("v")))))
        self.eq(i("α"), o("="), raiz(frac(sub(i("P"), i("s")), row(sub(i("P"), i("v")), sup(n(10), row(i("r"), o("/"), n(10)))))))
        self.p("Cuando existe una referencia limpia alineada, la SNR de salida de una rama con salida y[n] incluye "
               "el ruido que queda y la distorsión de la voz:")
        self.eq(sub(tx("SNR"), tx("sal")), o("="), n(10), log(10, frac(suma(i("n"), sup(xn("s"), n(2))),
                suma(i("n"), sup(paren(xn("s"), o("−"), xn("y")), n(2))))))
        self.p("En grabaciones reales sin referencia no se puede calcular esta SNR. El sistema la reporta como "
               "«sin referencia» en lugar de estimarla.")

        self.h("3.2 Transformada discreta de Fourier y STFT", 2)
        self.citar("La DFT de N puntos representa una señal finita como suma de exponenciales complejas", "oppenheim")
        self.eq(row(i("X"), corch(i("k"))), o("="),
                terminar("munderover", o("∑"), row(i("n"), o("="), n(0)), row(i("N"), o("−"), n(1))),
                xn("x"), sup(i("e"), row(o("−"), i("j"), n(2), i("π"), i("k"), i("n"), o("/"), i("N"))))
        self.p("La voz no es estacionaria. Por eso se usa la transformada de Fourier de tiempo corto: ventanas "
               "Hann de 512 muestras (32 ms a 16 kHz) con salto de 128 muestras (8 ms). Cada trama tiene 257 "
               "frecuencias no redundantes, con separación de 16 000/512 = 31,25 Hz. El autoencoder trabaja sobre "
               "log(1 + |X|) y reutiliza la fase de la señal ruidosa para volver al tiempo.")

        self.h("3.3 Filtros ideales y prácticos", 2)
        self.citar("Un filtro ideal deja pasar una banda con ganancia uno y anula el resto. Su respuesta al impulso "
                   "es infinita y no causal, por lo que solo puede aproximarse. La rama clásica implementa ese caso "
                   "como máscara sobre la FFT completa del archivo. Los filtros prácticos son Butterworth de orden 4 "
                   "y un notch de segundo orden, diseñados con SciPy en secciones de segundo orden", "scipy")
        self.eq(sup(row(o("|"), i("H"), paren(i("f")), o("|")), n(2)), o("="),
                frac(n(1), row(n(1), o("+"), sup(paren(i("f"), o("/"), sub(i("f"), i("c"))), row(n(2), i("N"))))))
        self.p("La ecuación corresponde al prototipo pasa-bajos de orden N y corte fc. La respuesta es plana en la "
               "banda de paso y cae 20N dB por década fuera de ella. El filtrado fuera de línea usa sosfiltfilt: "
               "filtra hacia adelante y hacia atrás, de modo que la fase total es cero y la voz no se desplaza.")

        self.h("3.4 Muestreo y modulación por codificación de pulsos", 2)
        self.citar("El teorema de muestreo permite reconstruir una señal limitada en banda si fs supera dos veces su "
                   "frecuencia máxima. La frecuencia de Nyquist es fs/2. Antes de reducir fs se aplica un filtro "
                   "anti-aliasing", "lathi")
        self.eq(sub(i("f"), i("N")), o("="), frac(sub(i("f"), i("s")), n(2)))
        self.p("El cuantizador uniforme de b bits tiene L = 2^b niveles en [−1, 1). El índice q y la muestra "
               "reconstruida son:")
        self.eq(i("Δ"), o("="), frac(n(2), i("L")), o(","), tx("   "), i("q"), o("="), tx("clip"),
                paren(row(o("⌊"), frac(row(i("x"), o("+"), n(1)), i("Δ")), o("⌋")), o(","), n(0), o(","), i("L"), o("−"), n(1)))
        self.eq(gorro(i("x")), o("="), o("−"), n(1), o("+"), paren(i("q"), o("+"), frac(n(1), n(2))), i("Δ"))
        self.p("La tasa de un canal PCM mono, sin cabeceras, es el producto de la frecuencia de muestreo por los "
               "bits por muestra. Para un seno de amplitud A, el error de cuantización da la relación SQNR:")
        self.eq(i("R"), o("="), sub(i("f"), i("s")), i("b"), tx("  bit/s"))
        self.eq(tx("SQNR"), o("≈"), n("6,02"), i("b"), o("+"), n("1,76"), o("+"), n(20), log(10, i("A")), tx("  dB"))

        self.h("3.5 Entropía de los índices cuantizados", 2)
        self.citar("La entropía empírica mide el promedio de información por muestra a partir de la frecuencia de "
                   "cada índice", "shannon", "cover")
        self.eq(i("H"), paren(i("Q")), o("="), o("−"), suma(i("i"), row(sub(i("p"), i("i")), log(2, sub(i("p"), i("i"))))),
                tx("  bits/muestra"))
        self.p("Cumple 0 ≤ H(Q) ≤ b. Es la entropía marginal: no tiene en cuenta la correlación entre muestras de "
               "voz ni el significado. Calcularla no comprime nada; para hablar de compresión hay que codificar "
               "los índices, por ejemplo con Huffman como en el Taller 5, y contar los bits reales.")

        self.h("3.6 Capacidad del canal: Shannon-Hartley", 2)
        self.citar("Para un enlace de ancho de banda B con ruido blanco gaussiano aditivo y SNR del enlace "
                   "lineal, la capacidad es el límite de tasa con error arbitrariamente pequeño", "shannon")
        self.eq(i("C"), o("="), i("B"), log(2, row(n(1), o("+"), sup(n(10), row(sub(tx("SNR"), tx("enlace")), o("/"), n(10))))), tx("  bit/s"))
        self.p("La SNR del enlace describe el medio de transmisión digital. Es distinta de la SNR acústica, que "
               "describe el ruido de la sala que entra al reconocedor. Shannon no predice cuántas palabras se "
               "reconocen. Solo indica si una tasa PCM R cabe, en principio, en el enlace: R ≤ C.")

        self.h("3.7 Mejora con un autoencoder convolucional", 2)
        self.citar("El autoencoder recibe el log-espectro ruidoso de 2,048 s, lo reduce a un cuello de botella 4:1 y "
                   "estima el log-espectro limpio. Se entrena con Adam, que adapta el paso de cada parámetro con "
                   "promedios del gradiente g y de su cuadrado", "adam")
        self.eq(sub(i("ℒ"), tx("mag")), o("="), tx("media"), paren(o("|"), tx("log1p"), row(o("|"), i("S"), o("|")), o("−"),
                tx("log1p"), gorro(i("M")), o("|")))
        self.eq(sub(i("m"), i("t")), o("="), sub(i("β"), n(1)), sub(i("m"), row(i("t"), o("−"), n(1))), o("+"),
                paren(n(1), o("−"), sub(i("β"), n(1))), sub(i("g"), i("t")), o(","), tx("   "),
                sub(i("θ"), i("t")), o("="), sub(i("θ"), row(i("t"), o("−"), n(1))), o("−"),
                i("η"), frac(sub(gorro(i("m")), i("t")), row(raiz(sub(gorro(i("v")), i("t"))), o("+"), i("ε"))))
        self.p("La configuración de partida es η = 0,001, β₁ = 0,9, β₂ = 0,999, lotes de 16 y hasta 40 épocas con "
               "parada temprana. Estos valores son decisiones iniciales, no óptimos medidos.")

        self.h("3.8 Detección de voz y diarización", 2)
        self.citar("WebRTC VAD clasifica tramas de 30 ms como voz o silencio", "webrtc",
                   final=". Sobre cada intervalo de voz se extraen ventanas de 1,5 s con salto de 0,5 s.")
        self.citar("Una red TDNN entrenada con Adam convierte cada ventana de 40 bandas mel en un vector unitario "
                   "de 128 dimensiones, con una idea cercana a los x-vectors", "xvector",
                   final=". Las ventanas se agrupan por enlace promedio con la distancia coseno:")
        self.eq(sub(i("d"), row(i("i"), i("j"))), o("="), n(1), o("−"), sub(i("e"), i("i")), o("·"), sub(i("e"), i("j")))
        self.p("El umbral inicial de 0,35 se ajusta con datos de desarrollo. Las etiquetas SPEAKER_01, SPEAKER_02, "
               "etc. son anónimas y valen solo dentro de cada grabación.")

        self.h("3.9 Reconocimiento con GMM-HMM y Viterbi", 2)
        self.citar("Cada estado oculto j de un HMM modela los vectores acústicos o con una mezcla de gaussianas, y "
                   "las transiciones a_ij describen el paso entre estados", "rabiner")
        self.eq(sub(i("b"), i("j")), paren(i("o")), o("="), suma(i("m"), row(sub(i("w"), row(i("j"), i("m"))),
                tx(" 𝒩"), paren(i("o"), o(";"), sub(i("μ"), row(i("j"), i("m"))), o(","), sub(i("Σ"), row(i("j"), i("m")))))))
        self.p("El modelo de lenguaje trigrama aproxima la probabilidad de una frase W y el algoritmo de Viterbi "
               "busca la secuencia de estados más probable:")
        self.eq(i("P"), paren(i("W")), o("≈"), bajo(o("∏"), i("i")),
                i("P"), paren(sub(i("w"), i("i")), o("|"), sub(i("w"), row(i("i"), o("−"), n(2))), o(","), sub(i("w"), row(i("i"), o("−"), n(1)))))
        self.eq(sub(i("δ"), i("t")), paren(i("j")), o("="), bajo(tx("max"), i("i")), corch(sub(i("δ"), row(i("t"), o("−"), n(1))),
                paren(i("i")), sub(i("a"), row(i("i"), i("j")))), sub(i("b"), i("j")), paren(sub(i("o"), i("t"))))
        self.citar("Kaldi entrena el modelo con alineamiento forzado y re-estimación de máxima verosimilitud, no con "
                   "Adam. Las características son 13 MFCC con tramas de 25 ms y salto de 10 ms, normalización de "
                   "media por hablante y deltas de primer y segundo orden, para 39 dimensiones", "kaldi", "kaldifeat")

        self.h("3.10 Métricas de evaluación", 2)
        self.citar("La tasa de error de palabras cuenta sustituciones S, borrados D e inserciones I frente a N "
                   "palabras de referencia. El error de diarización suma los tiempos de voz omitida, falsa alarma y "
                   "confusión de hablante frente al tiempo de referencia", "pyannote")
        self.eq(tx("WER"), o("="), frac(row(i("S"), o("+"), i("D"), o("+"), i("I")), i("N")), o(","), tx("   "),
                tx("DER"), o("="), frac(row(sub(i("T"), tx("omit")), o("+"), sub(i("T"), tx("fa")), o("+"),
                sub(i("T"), tx("conf"))), sub(i("T"), tx("ref"))))
        self.p("La WER puede superar 100 % por las inserciones. La DER principal usa un margen de 0,25 s y excluye "
               "el solapamiento. cpWER asigna hablantes por permutación óptima y exige texto por hablante.")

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
               "mucho menor que b: los 32 000 índices no alcanzan a llenar 65 536 niveles. Además, un seno de "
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

        self.h("Anexo D. Declaración de uso de IA")
        self.p("Se usó un asistente de IA (Kiro) para redactar el README, organizar este preinforme y escribir los "
               "programas de figuras y de documento. Las cifras provienen de ejecutar esos programas sobre las "
               "funciones del repositorio. Los autores revisan el contenido antes de la entrega.")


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
