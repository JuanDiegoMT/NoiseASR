"""Construye el preinforme Word del proyecto final NoiseASR con la plantilla UNAL.

Sigue el método de los talleres de la asignatura: plantilla UNAL, Arial 12,
ecuaciones nativas de Word (MathML -> OMML con MML2OMML.XSL de Office),
pies SEQ, índice TOC y referencias IEEE numeradas por orden de aparición.

Requisitos: python-docx, lxml, Microsoft Word de escritorio (por la hoja XSL),
docs/informe/pruebas.json con la última corrida de pytest y haber ejecutado antes
docs/informe/generar_figuras_preinforme.py con --datos (datos smoke reales).

Arma el documento dos veces: la primera pasada numera figuras y tablas, y la
segunda escribe esos números en las referencias del texto.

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
SALIDA = RAIZ / "docs" / "Informe_Proyecto_Final_NoiseASR.docx"  # el preinforme del 30 nov queda en Git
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
    texto = f"{v:,.{dec}f}"
    if texto.startswith("-") and not texto.strip("-0.,"):
        texto = texto[1:]  # sin «−0,00»
    return texto.replace(",", "\u202f").replace(".", ",").replace("-", "−")


MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre",
         "octubre", "noviembre", "diciembre")


def fecha_es(iso):
    dia = datetime.strptime(iso[:10], "%Y-%m-%d")
    return f"{dia.day} de {MESES[dia.month - 1]} de {dia.year}"


def fecha_corrida(run, con_anio=True):
    """Id de corrida «20261206_003353_dbd9b4» -> «6 de diciembre de 2026» (o «6 de diciembre»)."""
    texto = fecha_es(f"{run[:4]}-{run[4:6]}-{run[6:8]}")
    return texto if con_anio else texto.rsplit(" de ", 1)[0]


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


def cientifico(valor, cifras=1):
    mantisa, exponente = f"{valor:.{cifras}e}".split("e")
    superindice = str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹")
    return f"{mantisa.replace('.', ',')} × 10{str(int(exponente)).translate(superindice)}"


def rango(valores, dec=1):
    return f"{num(valores[0], dec)}–{num(valores[1], dec)}"


# Conteos registrados el 25 de noviembre en el equipo original (docs/VERIFICATION.md).
ORIGINAL = {"train": (1427, 26), "dev": (1089, 26), "test": (92, 2), "ruido": (6, 6, 2)}
PARTICIONES = [("train", "Entrenamiento (train)"), ("dev", "Desarrollo (dev)"), ("test", "Prueba (test)")]
RUIDOS = {"white": "blanco", "pink": "rosa", "hum": "zumbido", "impulsive": "impulsivo"}
RAMAS_ES = {"raw": "Sin mejora", "classical": "Clásica", "dae": "Autoencoder"}
RAMA_TEXTO = {"raw": "la rama sin mejora", "classical": "la rama clásica", "dae": "la rama del autoencoder"}
RUIDOS_E1 = {"white": "ruido blanco", "hum": "zumbido", "environment": "ruido impulsivo de prueba"}
FECHA_MEDICION = "30 de noviembre de 2026"  # entrenamiento de los modelos (la fecha de cada corrida sale de su id)
FECHA_ESTADO = "6 de diciembre de 2026"  # estado revisado para esta versión (E1 y E3 rehechos con 10 grabaciones)
FECHA_ENTREGA = "7 de diciembre de 2026"


def pct(v, dec=1):
    return "—" if v is None else f"{num(100 * v, dec)} %"


def dec(v, d=2):
    return "—" if v is None else num(v, d)


class Informe:
    def __init__(self, traza, pruebas, etiquetas=None):
        self.t = traza
        self.pruebas = pruebas
        self.etiquetas = etiquetas or {}
        self.vistas: dict[str, int] = {}
        self.faltantes: set[str] = set()
        self._hechos = None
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
        props.title = "Informe final " + TITULO
        props.subject = ASIGNATURA
        props.keywords = "diarización, reconocimiento de voz, ruido, PCM, Shannon, Kaldi"
        props.comments = ""
        props.language = "es-CO"
        props.created = props.modified = datetime(2026, 12, 5)

    # ---------------------------------------------------------- bloques
    def p(self, texto="", estilo_nombre="Normal", izquierda=False):
        par = self.doc.add_paragraph(texto, style=estilo_nombre)
        if izquierda:  # rutas largas: justificado dejaría huecos grandes
            par.alignment = WD_ALIGN_PARAGRAPH.LEFT
        return par

    def h(self, texto, nivel=1, clave=None, salto=False):
        anterior = self.doc.element.body[-2] if len(self.doc.element.body) > 1 else None
        if salto and anterior is not None and anterior.tag == qn("w:p") and not "".join(anterior.itertext()).strip() \
                and anterior.getprevious() is not None and anterior.getprevious().tag == qn("w:tbl"):
            anterior.getparent().remove(anterior)  # el espacio tras una tabla podía dejar una página en blanco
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

    def nro(self, etiqueta):
        """«Figura N» o «Tabla N» de una etiqueta, con los números de la pasada anterior."""
        tipo = "Figura" if etiqueta.startswith("fig:") else "Tabla"
        if self.etiquetas and etiqueta not in self.etiquetas:
            self.faltantes.add(etiqueta)
        return f"{tipo} {self.etiquetas.get(etiqueta, '?')}"

    def figura(self, archivo, pie, alt, ancho=15.9):
        par = self.p(estilo_nombre="Figura imagen")
        shape = par.add_run().add_picture(str(FIG / (archivo + ".png")), width=Cm(ancho))
        shape._inline.docPr.set("descr", alt)
        leyenda = self.p("Figura ", "Pie de figura")
        self.secuencia(leyenda, "Figura")
        self.vistas["fig:" + archivo] = self.num["Figura"]
        leyenda.add_run(". " + pie)

    def tabla(self, titulo, cabecera, filas, anchos, etiqueta=None):
        cap = self.p("Tabla ", "Pie de figura")
        cap.paragraph_format.keep_with_next = True
        cap.paragraph_format.space_after = Pt(4)
        self.secuencia(cap, "Tabla")
        if etiqueta:
            self.vistas[etiqueta] = self.num["Tabla"]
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
                # Una tabla corta va entera en una página. Una larga solo ata la cabecera y dos filas al
                # título: atarla entera dejaba el título solo en una página (Tabla 22, página 39).
                par.paragraph_format.keep_with_next = index < (len(filas) if len(filas) <= 12 else 2)
                par.add_run(str(texto)).bold = index == 0
                if index == 0:
                    c._tc.get_or_add_tcPr().append(elemento("w:shd", fill="E7E6E6"))
        self.p().paragraph_format.space_after = Pt(2)

    def codigo(self, lineas):
        for k, linea in enumerate(lineas):
            par = self.p(linea, "Código")
            par.paragraph_format.keep_with_next = k < len(lineas) - 1
        par.paragraph_format.space_after = Pt(7)

    # ---------------------------------------------------------- portada
    def portada(self):
        p = self.p(estilo_nombre="Portada")
        p.paragraph_format.space_before = Pt(10)
        p.add_run().add_picture(str(ESCUDO), height=Cm(3.2))
        filas = [("Proyecto final", "Title", 30), (TITULO, "Title", 3),
                 ("Informe final", "Title", 14)]
        for nombre, correo in AUTORES:
            filas += [(nombre, "Portada", 26 if nombre == AUTORES[0][0] else 10), (correo, "Portada", 0)]
        filas += [(ASIGNATURA, "Portada", 28), ("Asignatura 2025994 · Grupo 01 · 2026-II", "Portada", 0),
                  ("Docente Oswaldo Rojas Camacho", "Portada", 14),
                  ("Universidad Nacional de Colombia", "Portada", 30),
                  ("Facultad de Ingeniería · Sede Bogotá", "Portada", 0),
                  (f"Bogotá D. C., {FECHA_ENTREGA}", "Portada", 14),
                  (f"Versión del {FECHA_ESTADO}", "Portada", 0)]
        for texto, estilo_nombre, espacio in filas:
            par = self.p(texto, estilo_nombre)
            par.alignment = WD_ALIGN_PARAGRAPH.CENTER
            par.paragraph_format.space_before = Pt(espacio)
            par.paragraph_format.space_after = Pt(4)
        par = self.p("Contenido", "Contenido título")
        par.paragraph_format.page_break_before = True
        campo(self.p(), 'TOC \\o "1-2" \\h \\z', "Actualizar tabla de contenido en Word")

    # ---------------------------------------------------------- 1-3
    def introduccion(self):
        d = self.t["datos_smoke"]
        total = sum(p["enunciados"] for p in d["particiones"].values())
        self.h("1. Introducción y contexto", salto=True)
        self.p("NoiseASR es un sistema local que transcribe voz continua en inglés con varios hablantes y marca "
               "quién habla en cada momento, tarea que se conoce como diarización. Antes de reconocer, compara tres "
               "formas de tratar el audio: dejarlo como llega, limpiarlo con filtros clásicos o limpiarlo con un "
               "autoencoder convolucional entrenado para quitar ruido.")
        self.citar("El tema es actual porque cada vez más reuniones, clases y entrevistas se graban y se "
                   "transcriben de forma automática, y esas grabaciones rara vez son limpias: tienen ruido de fondo, "
                   "zumbido eléctrico de la red y compresión digital. Las evaluaciones públicas de transcripción de "
                   "reuniones con varios hablantes muestran que ese caso sigue siendo difícil", "watanabe")
        self.p("La voz, además, viaja por enlaces digitales de capacidad limitada. Por eso el proyecto estudia dos "
               "límites a la vez: cuánto ruido acústico tolera el reconocimiento y cuántos bits por segundo exige "
               "la voz digitalizada frente a la capacidad de Shannon del enlace.")
        self.citar("El proyecto conecta los temas de la asignatura con bloques concretos del código: señales y "
                   "potencia, sistemas lineales, transformada de Fourier, muestreo, PCM, entropía y capacidad de "
                   "canal", "lathi", "shannon",
                   final=f". La {self.nro('tab:temas')}, en la sección 4, resume esa relación.")
        hechos = [x for x in ("E0", "E1", "E3") if self.exp(x)]
        if hechos:
            estado = ("Los tres modelos ya están entrenados en el perfil smoke, y la sección 6 trae las primeras tasas "
                      f"de error de palabras (WER) y de diarización (DER) medidas con voz en {self.lista_es(hechos)}.")
        elif self.t.get("modelos"):
            estado = ("Los modelos ya están entrenados, pero todavía no hay tasas de error de palabras ni de "
                      "diarización medidas con voz.")
        else:
            estado = "El entrenamiento de los modelos está pendiente, así que no hay tasas de error medidas con voz."
        self.p("Este informe sigue la estructura dada para el informe del proyecto final y describe el estado del "
               f"{FECHA_ESTADO}. El código y los datos de voz están listos y verificados ({num(total, 0)} "
               "enunciados de LibriSpeech y 30 conversaciones de prueba, desarrollo y entrenamiento). " + estado)

    def planteamiento(self):
        self.h("2. Planteamiento del problema")
        self.p("El ruido de fondo, el zumbido eléctrico y la digitalización con pocos bits alteran la forma de onda "
               "y el espectro de la voz. Un reconocedor automático puede confundir palabras y un sistema de "
               "diarización puede asignar turnos al hablante equivocado. Limpiar el audio parece la solución, pero "
               "un filtro o una red neuronal también pueden borrar rasgos de la voz: una señal con mejor SNR no "
               "garantiza una mejor transcripción.")
        self.p("La necesidad es una comparación justa: la misma grabación degradada, los mismos modelos de "
               "reconocimiento y diarización, y las mismas métricas para las tres ramas. Sin ella no se puede saber "
               "si la mejora ayuda, no cambia nada o empeora el resultado, ni a qué costo de cómputo.")
        par = self.p()
        par.add_run("Pregunta de investigación. ").bold = True
        par.add_run("¿Mejora la reducción de ruido con un autoencoder convolucional la diarización y el "
                    "reconocimiento frente al filtrado clásico, bajo ruido y degradación digital controlados, y cuál "
                    "es su costo en cómputo y en tasa de transmisión?")
        self.p("Hipótesis que se prueban, no se suponen:")
        self.lista([
            "H1. Al bajar la SNR aumentan la WER y la DER.",
            "H2. Un filtro clásico puede superar al autoencoder ante interferencias de banda estrecha, como el "
            "zumbido.",
            "H3. Una mejor SNR de señal no garantiza menor WER ni menor DER.",
            "H4. Reducir fs y b baja la tasa PCM, pero puede dañar el reconocimiento.",
            "H5. Con hablantes y ruidos no vistos el desempeño será distinto al de entrenamiento.",
        ])
        self.citar("Alcance: voz continua en inglés, mono, de 1 a 300 s, con uno a seis hablantes que hablan por "
                   "turnos. Quedan fuera la separación de voces solapadas, la identificación de personas reales, el "
                   "español y la transmisión en vivo. Las etiquetas de hablante son anónimas y valen solo dentro de "
                   "cada grabación. En grabaciones reales sin referencia, la WER, la DER y la SNR se reportan como "
                   "«sin referencia»", "spec")

    def objetivos(self):
        self.h("3. Objetivos")
        self.h("3.1 Objetivo general", 2)
        self.p("Evaluar el efecto del filtrado clásico y de la reducción de ruido mediante un autoencoder "
               "convolucional sobre la diarización y el reconocimiento de voz en inglés, usando grabaciones de "
               "prueba compartidas entre métodos y condiciones controladas de ruido y digitalización.")
        self.h("3.2 Objetivos específicos", 2)
        self.lista([
            "Modelar ruido y degradación PCM y comprobar su efecto: SNR realizada a menos de 0,01 dB de la "
            "objetivo, SQNR a menos de 1 dB de 6,02b + 1,76 + 20 log A y tasa medida igual a fs·b.",
            "Comparar la señal sin mejora, el filtrado clásico y el autoencoder con la misma entrada por "
            "condición, sobre 10 conversaciones de prueba con hablantes no vistos y sin fuga entre particiones.",
            "Medir WER, DER, cpWER, error de conteo y RTF de cada rama en E0, E1 y E3, guardando numeradores, "
            "denominadores y configuración.",
            "Analizar qué condiciones favorecen a cada método, con al menos un caso favorable y uno desfavorable "
            "por rama, cada uno con su cifra.",
        ], numerada=True)
        s = self.t["stft_y_snr"]
        conv = self.t["datos_smoke"]["conversaciones"]
        error = cientifico(max([s["error_max_snr_realizada_dB"]] + [c["error_max_snr_db"] for c in conv.values()]))
        o2, o3, o4 = self.estado_objetivos()
        self.tabla(f"Objetivos específicos, indicador y estado al {FECHA_ESTADO}.",
                   ["Objetivo", "Indicador", "Estado"], [
                       ["1. Ruido y PCM", "Error de SNR, SQNR y tasa R",
                        f"Cumplido con señales sintéticas y voz real; error de SNR ≤ {error} dB"],
                       ["2. Misma entrada", "10 conversaciones de prueba y auditoría sin fugas", o2],
                       ["3. Métricas", "WER, DER, cpWER, conteo y RTF", o3],
                       ["4. Casos", "Un caso favorable y uno desfavorable por rama", o4],
                   ], [3.4, 5.6, 6.9], etiqueta="tab:objetivos")

    @staticmethod
    def lista_es(cosas):
        cosas = list(cosas)
        return cosas[0] if len(cosas) == 1 else ", ".join(cosas[:-1]) + " y " + cosas[-1]

    def estado_objetivos(self):
        """Estado de los objetivos 2 a 4, leído de los experimentos que sí corrieron."""
        hechos = [x for x in ("E0", "E1", "E3") if self.exp(x)]
        e0 = self.exp("E0")
        if e0:
            o2 = f"Cumplido: las tres ramas procesaron las mismas {e0['grabaciones']} conversaciones de prueba en E0"
        else:
            o2 = "Datos listos; ramas aún sin evaluar"
        if len(hechos) == 3:
            o3 = "Cumplido en el perfil smoke: medido en E0, E1 y E3"
        elif hechos:
            o3 = f"Parcial: medido en {self.lista_es(hechos)}"
        else:
            o3 = "Pendiente: sin corridas del benchmark" if self.t.get("modelos") else "Pendiente: modelos sin entrenar"
        casos = self.hechos().get("obj4", {})
        if len(casos) == len(RAMAS_ES):
            o4 = "Cumplido en E1: un caso favorable y uno desfavorable por rama (sección 8.1)"
        else:
            o4 = f"Parcial: notch con {self.cifras_clave()['notch']} dB"
        return o2, o3, o4

    # ---------------------------------------------------------- 3
    def marco(self):
        self.h("4. Marco teórico", salto=True)
        self.p("Este capítulo reúne los conceptos, las tecnologías y los trabajos previos que usa cada bloque de "
               "NoiseASR. Cada subsección define las variables y sus unidades, enuncia los supuestos y termina en el "
               f"parámetro del código que aplica la teoría. La {self.nro('tab:temas')} relaciona los temas de la "
               "asignatura con los módulos del repositorio.")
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
        ], [5.4, 5.6, 4.9], etiqueta="tab:temas")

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
        self.h("4.1 Modelo de canal LTI, energía, potencia y SNR", 2)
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
        self.p("Por eso la SNR realizada coincide con la objetivo salvo redondeo (sección 6.4). Normalizar x, s y "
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
        self.h("4.2 Análisis espectral: DFT, STFT y reconstrucción", 2)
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
        self.h("4.3 Filtros ideales y prácticos", 2)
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
               f"completo; la {self.nro('fig:fig_03_filtros')} muestra esas colas.")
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
               "exactamente 60 Hz; la ganancia de unos −224 dB de la sección 6.5 es el límite numérico de esa "
               "anulación. El zumbido de noise.py tiene cinco armónicos de 60 Hz con amplitudes 1/h. Un notch solo "
               "en el fundamental quita la fracción ρ₁ de la potencia del zumbido, de modo que la mejora de SNR "
               "queda acotada:")
        self.eq(sub(i("ρ"), n(1)), o("="), frac(n(1), sumlim(row(i("h"), o("="), n(1)), n(5), sup(i("h"), row(o("−"), n(2))))),
                o("≈"), n("0,683"), o(","), tx("   "), sub(tx("ΔSNR"), tx("máx")), o("="), o("−"), n(10),
                log(10, row(n(1), o("−"), sub(i("ρ"), n(1)))), o("≈"), n("5,0"), tx("  dB"))
        self.p("Este límite explica la mejora de 4,9 dB medida en la sección 6.6. Por último, sosfiltfilt filtra "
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
        self.h("4.4 Muestreo y modulación por codificación de pulsos", 2)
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
        self.p("Con f₀ = 5 kHz y fs = 8 kHz se obtiene k = 1 y fₐ = 3 kHz, el valor medido en la sección 6.7. "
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
               "fórmula pierde exactitud (sección 6.7). serialize escribe cada índice con b bits, primero el más "
               "significativo, y la tasa bruta de un canal mono, sin cabeceras ni empaquetado, es el producto de "
               "fs por b. Con 16 kHz y 16 bits, R = 256 kbit/s.")
        self.eq(i("q"), o("="), sumlim(row(i("i"), o("="), n(0)), row(i("b"), o("−"), n(1)),
                row(sub(i("c"), i("i")), sup(n(2), row(i("b"), o("−"), n(1), o("−"), i("i"))))), o(","), tx("   "),
                i("R"), o("="), fs, i("b"), tx("  bit/s"))

    # 3.5 ---------------------------------------------------------------
    def m_informacion(self):
        pi = sub(i("p"), i("i"))
        self.h("4.5 Medida de la información y entropía", 2)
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
               "H ≤ log₂ N. El seno de 1 s de la sección 6.7 tiene 16 000 muestras y H ≤ 13,97 bits; por eso con "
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
        self.h("4.6 Capacidad del canal: teorema de Shannon-Hartley", 2)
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
        self.h("4.7 Mejora con un autoencoder convolucional", 2)
        self.citar("Un autoencoder de eliminación de ruido aprende a reconstruir la entrada limpia a partir de una "
                   "versión corrupta", "vincent", final=". Sea X la STFT de la mezcla y S la de la voz limpia. La red "
                   "f, con parámetros θ, recibe ln(1 + |X|) y estima directamente el log-espectro limpio:")
        self.eq(yh, o("="), sub(i("f"), i("θ")), paren(ln(n(1), o("+"), absv(i("X")))), o("≈"), ln(n(1), o("+"), absv(i("S"))))
        self.eq(gorro(i("M")), o("="), sup(i("e"), fn("mín", yh, o(","), n(12))), o("−"), n(1), o(","), tx("   "),
                gorro(i("s")), o("="), fn("ISTFT", gorro(i("M")), sup(i("e"), row(i("j"), o("∠"), i("X")))))
        self.p(f"El recorte en 12 evita desbordes al exponenciar. La {self.nro('tab:cdae')} resume la red de "
               "dae.py. El espectro de "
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
        ], [4.9, 2.9, 3.9, 4.2], etiqueta="tab:cdae")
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
        self.h("4.8 Detección de voz y diarización", 2)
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
        agr = self.t.get("modelos", {}).get("agrupamiento")
        umbral = f" Las corridas usan τ = {num(agr['umbral'], 2)}, calibrado en desarrollo." if agr else ""
        self.p("cluster_embeddings une por enlace promedio los grupos cuya distancia media es menor que τ. "
               f"Sin calibración, la configuración usa τ = 0,35.{umbral} La ecuación expresa esa distancia.")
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
        self.h("4.9 Reconocimiento con MFCC, GMM-HMM y Viterbi", 2)
        self.citar("El reconocedor busca la frase W más probable dada la secuencia de vectores acústicos O. Por la "
                   "regla de Bayes, P(W|O) es proporcional a p(O|W)·P(W)", "rabiner", final=":")
        self.eq(sup(i("W"), o("∗")), o("="), bajo(tx("arg máx"), i("W")),
                corch(ln(i("p"), paren(i("O"), o("|"), i("W"))), o("+"), i("λ"), ln(i("P"), paren(i("W"))),
                      o("−"), sub(i("p"), tx("ins")), absv(i("W"))))
        self.p("p(O|W) es el modelo acústico y P(W) el modelo de lenguaje. λ = 10 es su peso, equivalente a una "
               "escala acústica de 0,1, y pᵢₙₛ es la penalización por palabra, 0 por defecto. Las corridas "
               "mantuvieron estos valores. La sección 6.9 informa la búsqueda en desarrollo.")
        self.citar("Kaldi calcula los MFCC con tramas de 25 ms y salto de 10 ms: preénfasis, ventana, espectro de "
                   "potencia, banco mel, logaritmo y transformada coseno discreta (DCT) de las B energías del "
                   "banco", "davis", "kaldifeat", final=":")
        self.eq(sub(i("c"), i("n")), o("="), sumlim(row(i("b"), o("="), n(1)), i("B"), row(ln(sub(i("E"), i("b"))),
                fn("cos", frac(row(i("π"), i("n"), paren(i("b"), o("−"), frac(n(1), n(2)))), i("B"))))), o(","), tx("   "),
                i("n"), o("="), n(0), o(","), o("…"), o(","), n(12))
        self.p("La DCT decorrela las energías vecinas, lo que permite usar covarianzas diagonales. La normalización "
               "cepstral se deduce del modelo LTI de la sección 4.1. Un canal fijo multiplica el espectro por "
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
        self.h("4.10 Métricas de evaluación", 2)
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

    # ---------------------------------------------------------- 5
    def metodologia(self):
        d = self.t["datos_smoke"]
        self.h("5. Metodología y desarrollo", salto=True)
        self.p("El proyecto avanza por fases. Cada fase deja una evidencia verificable antes de pasar a la "
               "siguiente, y el perfil pequeño smoke se valida antes de escalar al perfil final.")
        self.h("5.1 Fases y estado", 2)
        m = self.t.get("modelos", {})
        hechos = [x for x in ("E0", "E1", "E3", "E5") if self.exp(x)]
        p0 = "WSL Ubuntu 24.04 con Python 3.11.18 y los 67 paquetes de requirements.lock; Kaldi en el commit fijado"
        p0 += ", compilado el 30 de noviembre" if "asr" in m else ", compilación iniciada"
        p2 = (f"Kaldi compilado; modelo tri1 entrenado (WER de desarrollo de {pct(m['asr']['defecto_dev']['wer'])})"
              if m.get("asr", {}).get("defecto_dev") else "Código escrito; compilación y entrenamiento pendientes")
        p3 = (f"Entrenado: {m['dae']['epocas']} épocas con Adam" if "dae" in m
              else "Pruebas de gradiente y de Adam pasan; entrenamiento pendiente")
        p4 = (f"Entrenados: modelo de hablante ({m['speaker']['epocas']} épocas) y umbral τ = "
              f"{num(m['agrupamiento']['umbral'], 2)}" if "speaker" in m else "Pruebas pasan; entrenamiento pendiente")
        p5 = ("Probada con modelos: validación y prueba de integración" if "validacion" in m
              else "Pruebas de la API pasan; falta la prueba con modelos")
        p7 = (f"Corridos en smoke: {self.lista_es(hechos)}" if hechos else "Código listo; corridas pendientes")
        self.tabla(f"Fases del proyecto y estado verificado al {FECHA_ESTADO}.",
                   ["Fase", "Trabajo", "Estado y evidencia"], [
                       ["P0", "Entorno y configuración", p0],
                       ["P1", "Datos, manifiestos, DSP y PCM",
                        "Listo en smoke: descargas con MD5, particiones auditadas y 30 conversaciones; "
                        "speechlab/data reescrito"],
                       ["P2", "Receta Kaldi y decodificador", p2],
                       ["P3", "Autoencoder con Adam", p3],
                       ["P4", "VAD, modelo de hablante y agrupamiento", p4],
                       ["P5", "Tubería de tres ramas", p5],
                       ["P6", "API y página local", "Pruebas pasan, también de punta a punta con los modelos, en WAV "
                                                    "y en WebM; falta la demostración con micrófono"],
                       ["P7", "Benchmark y reportes", p7],
                       ["P8", "Extensiones", "GMM y Viterbi didácticos hechos; Huffman y códigos de canal diferidos"],
                   ], [1.4, 4.9, 9.6], etiqueta="tab:fases")
        self.p("El estado sale de las pruebas y registros de esta copia, anotados en docs/VERIFICATION.md entre el 29 "
               f"de noviembre y el {FECHA_ESTADO}, y de docs/STATUS.md para el trabajo hecho antes en el equipo "
               "original.", izquierda=True)

        self.h("5.2 Herramientas y materiales", 2)
        self.tabla("Herramientas y materiales usados.", ["Elemento", "Detalle"], [
            ["Equipo", "Windows 10 con 8 núcleos lógicos y 15,9 GB de RAM; WSL2 con 7,7 GiB; PyTorch para CPU, "
                       "sin aceleración por GPU"],
            ["Cálculo", "Python 3.11.18, NumPy 2.4.6, SciPy 1.17.1, PyTorch 2.15.0 y scikit-learn 1.9.1"],
            ["Audio y voz", "FFmpeg, SoX, WebRTC VAD y Kaldi (commit e02e35f) con OpenFst 1.8.4"],
            ["Evaluación", "jiwer 4.0.0, pyannote.metrics 4.2.0, pandas 3.1.1 y Matplotlib 3.11.2"],
            ["Aplicación", "FastAPI 0.165.0, Uvicorn 0.54.0, SQLite y una página HTML y JavaScript local"],
            ["Datos", "Mini LibriSpeech (SLR31), recursos de lenguaje (SLR11) y ruido generado; MUSAN y AMI "
                      "previstos"],
            ["Documentación", "Microsoft Word, python-docx y la plantilla UNAL de la asignatura"],
            ["Versiones", "Git y GitHub; cada cambio de código va en su rama y entra a main por PR"],
        ], [3.4, 12.5], etiqueta="tab:herramientas")

        self.h("5.3 Arquitectura", 2)
        self.p(f"La {self.nro('fig:fig_01_flujo_sistema')} muestra el flujo. La misma señal degradada entra a las "
               "tres ramas. Cada salida pasa por la misma detección de voz, el mismo agrupamiento de hablantes y el "
               "mismo decodificador Kaldi.")
        self.figura("fig_01_flujo_sistema", "Flujo de NoiseASR desde la entrada hasta las métricas.",
                    "Diagrama de bloques: entrada, canal simulado, tres ramas, VAD, embeddings, Kaldi y métricas.", 11.5)

        self.h("5.4 Ramas de mejora", 2)
        self.tabla("Perfiles de la rama clásica.", ["Perfil", "Parámetros", "Condición prevista"], [
            ["none", "Identidad", "Control sin mejora"],
            ["highpass", "Butterworth orden 4, 80 Hz", "Ruido de baja frecuencia"],
            ["bandpass", "Butterworth orden 4, 100–3800 Hz", "Ruido fuera de banda"],
            ["notch", "60 Hz, Q = 30", "Zumbido eléctrico"],
            ["ideal", "Máscara FFT 100–3800 Hz", "Comparación didáctica, no causal"],
        ], [3.0, 6.4, 6.5], etiqueta="tab:perfiles")
        self.p("La rama dae aplica el autoencoder en ventanas de 2,048 s con 50 % de traslape y conserva la "
               "duración exacta. La rama raw no modifica la señal.")

        self.h("5.5 Datos y particiones", 2)
        des = d["descargas"]
        self.citar("El perfil smoke usa Mini LibriSpeech, un subconjunto de LibriSpeech con voz leída en inglés a "
                   "16 kHz, transcripciones e identificador de hablante", "librispeech",
                   final=f". Se bajaron train-clean-5 ({num(des['train-clean-5.tar.gz']['bytes'] / 1e6, 1)} MB) y "
                         f"dev-clean-2 ({num(des['dev-clean-2.tar.gz']['bytes'] / 1e6, 1)} MB), y ambos pasaron la "
                         "verificación MD5 publicada por OpenSLR. El vocabulario, el léxico y el trigrama podado no "
                         "tienen suma publicada; se guardó su SHA-256 local.")
        self.p("La partición de prueba aparta, con semilla 42, dos hablantes completos de train-clean-5. "
               "dev-clean-2 queda para ajustar parámetros y el resto es entrenamiento. Ningún hablante, enunciado, "
               "capítulo ni archivo de audio aparece en dos particiones.")
        part = d["particiones"]
        self.tabla("Particiones de voz del perfil smoke (datos reales).",
                   ["Partición", "Enunciados", "Hablantes", "Horas", "Duración media (s)"],
                   [[nombre, num(part[k]["enunciados"], 0), part[k]["hablantes"], num(part[k]["horas"], 2),
                     num(part[k]["media_s"], 1)] for k, nombre in PARTICIONES],
                   [4.4, 2.9, 2.7, 2.4, 3.5], etiqueta="tab:particiones")
        r = d["ruido"]
        self.citar("El ruido ambiental previsto proviene de MUSAN y las reuniones reales de AMI", "musan", "ami",
                   final=". MUSAN pesa unos 11 GB, así que el perfil smoke usa ruido generado con semilla: blanco, "
                         f"rosa y zumbido para entrenamiento y desarrollo ({r['train']['archivos']} y "
                         f"{r['dev']['archivos']} archivos de 10 s) e impulsivo solo para prueba "
                         f"({r['test']['archivos']} archivos). Así la categoría de ruido de prueba no se ve al entrenar.")
        igual = all((part[k]["enunciados"], part[k]["hablantes"]) == ORIGINAL[k] for k, _ in PARTICIONES) and (
            r["train"]["archivos"], r["dev"]["archivos"], r["test"]["archivos"]) == ORIGINAL["ruido"]
        if igual:
            self.p("Los conteos coinciden con los registrados el 25 de noviembre en el equipo donde se escribió el "
                   "código (1427, 1089 y 92 enunciados; 26, 26 y 2 hablantes; 6, 6 y 2 archivos de ruido), aunque "
                   "el paquete speechlab/data se reescribió desde cero. Es una evidencia de que la regla de "
                   "partición se reprodujo.")
        else:
            self.p("Los conteos difieren de los registrados el 25 de noviembre en el equipo original; la diferencia "
                   "se explica en docs/VERIFICATION.md.")

        self.h("5.6 Conversaciones sintéticas", 2)
        self.p("Cada conversación une enunciados completos, para no cortar el texto, de uno a seis hablantes de la "
               "misma partición. Tiene de 3 a 20 turnos, pausas de 0,15 a 0,9 s y dura entre 15 y 120 s. Cada "
               "hablante elegido aparece al menos una vez y no hay solapamiento. Después se suma una sola pista de "
               "ruido de la misma partición, a una SNR elegida al azar entre 0 y 20 dB y medida sobre los turnos de "
               "voz. La referencia guarda el texto, el hablante y las muestras exactas de inicio y fin de cada "
               "turno, además de un archivo RTTM.")
        conv = d["conversaciones"]
        self.tabla("Conversaciones generadas por partición (datos reales).",
                   ["Partición", "N", "Hablantes", "Turnos", "Duración (s)", "SNR (dB)", "Ruido"],
                   [[nombre, conv[k]["n"], f"{min(conv[k]['hablantes'])}–{max(conv[k]['hablantes'])}",
                     f"{conv[k]['turnos'][0]}–{conv[k]['turnos'][1]}", rango(conv[k]["duracion_s"]),
                     rango(conv[k]["snr_db"]), ", ".join(RUIDOS.get(x, x) for x in conv[k]["ruido"])]
                    for k, nombre in PARTICIONES],
                   [3.2, 0.9, 2.4, 1.9, 2.4, 2.1, 3.0], etiqueta="tab:conversaciones")
        error = max(c["error_max_snr_db"] for c in conv.values())
        self.p(f"En prueba solo hay {part['test']['hablantes']} hablantes, así que sus conversaciones tienen uno o "
               "dos. El conteo de tres a seis hablantes solo existe en desarrollo, que sirve para ajustar el umbral, "
               f"no para la evaluación final. La SNR realizada difiere de la pedida a lo sumo {cientifico(error)} dB "
               "en las 30 conversaciones.")

        self.h("5.7 Matriz experimental", 2)
        self.tabla("Experimentos previstos.", ["ID", "Condición", "Salidas", "Prioridad"], [
            ["E0", "Voz limpia, 16 kHz, 16 bits", "WER, DER, conteo", "Primera"],
            ["E1", "Ruido blanco, zumbido y ambiental; −10 a 30 dB", "WER, DER, ΔSNR, RTF", "Primera"],
            ["E2", "Ruido y hablantes no vistos", "Generalización", "Después"],
            ["E3", "fs 4, 8, 16 kHz × b 4, 8, 16", "Tasa, entropía, WER", "Primera"],
            ["E4", "Distorsión LTI selectiva", "Respuesta, WER, DER", "Después"],
            ["E5", "Barrido teórico B y SNR del enlace", "C frente a R", "Primera"],
            ["E6", "Reuniones AMI", "WER, DER, cpWER", "Si hay tiempo"],
            ["E8", "Solapamiento y turnos cortos", "Límites", "Si hay tiempo"],
        ], [1.4, 6.8, 4.6, 3.1], etiqueta="tab:matriz")
        n13 = {x: (self.exp(x) or {}).get("grabaciones") for x in ("E1", "E3")}
        e0n = (self.exp("E0") or {}).get("grabaciones")
        if n13["E1"] and n13["E1"] == n13["E3"]:
            cuantas = (f"con las mismas {n13['E1']} grabaciones" if n13["E1"] == e0n
                       else f"con {n13['E1']} grabaciones")
        else:
            cuantas = "con las grabaciones que permitió el tiempo de CPU"
        self.p("E1 tiene 21 condiciones y E3 tiene 18, y cada condición corre las tres ramas. Por eso se empieza "
               "con un piloto de E0 sobre una grabación para medir el tiempo real; después se corren E0 y E5 "
               f"completos, y E1 y E3 {cuantas} y turnos predichos. Todo recorte se declara junto a sus "
               "resultados. En el perfil smoke, la condición «ambiental» de E1 usa el ruido impulsivo generado de "
               "prueba.")

        self.h("5.8 Métricas y referencia necesaria", 2)
        self.tabla("Métricas y dato de referencia que requieren.", ["Métrica", "Necesita", "Sin ese dato"], [
            ["WER", "Texto de referencia", "Sin referencia"],
            ["DER y conteo", "Turnos con tiempos", "Sin referencia"],
            ["cpWER", "Texto por hablante", "Sin referencia"],
            ["SNR y SI-SDR de salida", "Señal limpia alineada", "Sin referencia"],
            ["R, H(Q), C, RTF", "Solo la señal y la configuración", "Siempre calculable"],
        ], [4.3, 6.0, 5.6], etiqueta="tab:metricas")
        self.p("Las comparaciones entre ramas usan las mismas grabaciones, semillas y versiones de modelo. Los "
               "intervalos de confianza remuestrean los identificadores de grabación con 1000 réplicas y semilla "
               "fija. Los parámetros se ajustan con desarrollo y se congelan antes de evaluar prueba.")

        self.h("5.9 Cronograma y riesgos", 2)
        self.tabla("Cronograma de trabajo.", ["Fecha", "Actividad", "Evidencia de cierre"], [
            ["24–25 nov.", "Código base, primeros datos smoke y pruebas (equipo original)", "STATUS.md y VERIFICATION.md"],
            ["28 nov.", "README en español, preinforme y controles DSP sintéticos", "trazabilidad.json"],
            ["29 nov.", "speechlab/data reescrito, 48 pruebas, datos smoke y el preinforme",
             "VERIFICATION.md y audit.json"],
            ["30 nov., noche", "Autoencoder, modelo de hablante y umbral entrenados; Kaldi falló con LAPACK 3.12",
             "artifacts/smoke y decisión 15"],
            ["30 nov., día", "Kaldi compilado, ASR entrenado, validación y experimentos "
                             + (self.lista_es([x for x in ("E0", "E1", "E3", "E5") if self.exp(x)])
                                if any(self.exp(x) for x in ("E0", "E1", "E3", "E5")) else "en curso"),
             "results/ y docs/VERIFICATION.md"],
            ["5 dic.", "PR #1 fusionado en main, respaldo de modelos y resultados, informe final y pruebas de la "
                       "API de punta a punta", "Commit 66cb629 y docs/VERIFICATION.md"],
            *([[f"{fecha_corrida(self.exp('E1')['run'], False).replace(' de diciembre', ' dic.')}, madrugada",
                f"E1 y E3 rehechos con {self.exp('E1')['grabaciones']} grabaciones, en dos carriles; esta versión",
                f"results/{self.exp('E1')['run']} y results/{self.exp('E3')['run']}"]]
              if self.exp("E1") and self.exp("E3") and self.exp("E1")["run"][:8] == self.exp("E3")["run"][:8]
              and self.exp("E1")["run"][:8] > "20261205" else []),
            ["7 dic.", "Entrega: informe final, póster y presentación", "Word, PDF, póster y diapositivas"],
        ], [2.6, 7.6, 5.7], etiqueta="tab:cronograma")
        self.tabla("Riesgos identificados y respuesta prevista.", ["Riesgo", "Efecto", "Respuesta"], [
            ["Poca memoria libre en el equipo", "Compilación y entrenamiento lentos o detenidos",
             "Correr sin otros programas abiertos, con 2 hilos"],
            ["Entrenamiento solo en CPU", "Puede no terminar antes de la entrega",
             "Dos carriles en paralelo; todo recorte con --max-steps se declara"],
            ["Solo 2 hablantes de prueba", "No se mide en prueba el conteo de 3 a 6",
             "Declararlo; usar test-clean en el perfil final"],
            ["Sin MUSAN", "Sin ruido ambiental real", "Ruido generado, declarado como tal"],
            ["Validación estricta", "Puede fallar con un modelo débil", "Medir igual y reportar el fallo"],
        ], [4.2, 5.3, 6.4], etiqueta="tab:riesgos")
        self.p("El proyecto pasa a revisión final cuando otra persona puede repetir la corrida documentada, ubicar "
               "la fuente de cada cifra y comparar el informe con la presentación. Si una etapa de entrenamiento "
               "queda pendiente, el informe declara el alcance que sí quedó demostrado.")

        self.h("5.10 Procedimiento de los controles", 2)
        self.p("Los controles de la sección 6 se generaron con docs/informe/generar_figuras_preinforme.py. El "
               "programa llama a generate_noise, mix_noise, apply_classical, filter_sos, quantize, serialize, "
               "entropy y capacity del paquete speechlab.audio sobre una señal armónica sintética de 2 s con "
               "f0 = 150 Hz y 20 armónicos, que no es voz. El mismo programa lee los manifiestos reales del perfil "
               f"smoke y dibuja la {self.nro('fig:fig_07_conversacion_prueba')}. Cada cifra queda en "
               "docs/informe/trazabilidad.json con el commit y las versiones usadas.", izquierda=True)

    # ---------------------------------------------------------- 6
    def resultados(self):
        t = self.t
        d = t["datos_smoke"]
        conv = d["conversaciones"]
        part = d["particiones"]
        total = sum(p["enunciados"] for p in part.values())
        self.h("6. Resultados y demostración", salto=True)
        self.p("Esta sección reúne lo que ya se midió. Cada cifra sale de un programa del repositorio y queda "
               "registrada en docs/informe/trazabilidad.json o en docs/informe/pruebas.json (Anexo C). "
               + ("Las cifras de reconocimiento y diarización salen de las corridas del benchmark que lista el "
                  "Anexo C." if any(self.exp(x) for x in ("E0", "E1", "E3"))
                  else "Todavía no hay cifras de reconocimiento ni de diarización."), izquierda=True)
        self.h("6.1 Protocolo y tipo de evidencia", 2)
        self.tabla("Tipo de evidencia de cada resultado.", ["Resultado", "Tipo", "Voz real", "Sección"], [
            ["Pruebas automáticas del código", "Ejecución de pytest y ruff", "No", "6.2"],
            ["Particiones, auditoría y conversaciones", "Medición con datos reales",
             f"Sí, {num(total, 0)} enunciados", "6.3"],
            ["SNR objetivo frente a realizada", "Control sintético y datos reales", "Sí, 30 conversaciones", "6.4"],
            ["Respuesta de los filtros", "Control sintético", "No", "6.5"],
            ["Espectrogramas y SNR de salida", "Control sintético", "No", "6.6"],
            ["SQNR, entropía y tasa PCM", "Control sintético y cálculo", "No", "6.7"],
            ["Capacidad frente a tasa PCM (E5)", "Cálculo teórico", "No", "6.8"],
            ["Entrenamiento de los modelos", "Medición en desarrollo",
             "Sí, desarrollo" if self.t.get("modelos") else "Pendiente", "6.9"],
            ["WER, DER, cpWER y conteo", "Medición con voz",
             f"Sí, {self.exp('E0')['grabaciones']} conversaciones" if self.exp("E0") else "Pendiente", "6.10"],
        ] + ([["Audio largo de 290 s", "Prueba de la tubería", "Sí", "6.11"]] if self.t.get("audio_largo") else []),
            [5.6, 4.7, 3.8, 1.8], etiqueta="tab:evidencia")
        self.p("Un control sintético usa una señal armónica de 2 s con f0 = 150 Hz, 20 armónicos y tres tramos "
               "activos separados por silencios. No es voz: comprueba que cada bloque cumple la teoría del "
               "capítulo 4, pero no predice la WER.")

        self.h("6.2 Verificación del software", 2)
        pr = self.pruebas
        filas = [[archivo.removeprefix("tests/unit/"), cuenta, texto] for archivo, cuenta, texto in pr["por_archivo"]]
        total_pruebas = sum(f[1] for f in filas)
        if total_pruebas != int(pr["resumen"].split()[0]):
            raise ValueError("pruebas.json: la suma por archivo no coincide con el resumen de pytest")
        self.p(f"La suite se corrió el {fecha_es(pr['fecha'])} en el entorno fijado por requirements.lock (WSL con "
               f"Ubuntu 24.04, Python 3.11.18 y PyTorch 2.15.0 para CPU), sobre el commit "
               f"{pr['commit'].split()[0]}. El comando {pr['comando']} terminó con «{pr['resumen']}». La "
               f"{self.nro('tab:pruebas')} resume qué comprueba cada archivo.")
        self.tabla("Pruebas unitarias por archivo.", ["Archivo", "Pruebas", "Qué comprueban"],
                   filas + [["Total", total_pruebas, "Todas pasan; se excluye 1 prueba de integración"]],
                   [3.9, 2.1, 9.9], etiqueta="tab:pruebas")
        integracion = pr.get("integracion")
        self.p("La prueba excluida, tests/integration/test_real_models.py, necesita modelos entrenados y el corpus. "
               + (f"Con los modelos ya entrenados se corrió aparte, el {fecha_es(integracion['fecha'])}, con "
                  f"{integracion['comando']}, y terminó con «{integracion['resumen']}». " if integracion
                  else "Se correrá después del entrenamiento. ")
               + (f"Una segunda prueba de integración, {integracion['api_web'].split(' (')[0]}, sube una "
                  "conversación de prueba en WAV y en WebM (el formato del micrófono del navegador) a la misma API "
                  "que usa la página y revisa las tres ramas, las exportaciones, la puntuación contra la referencia "
                  f"y el borrado: {integracion['api_web'].split(': ', 1)[1]}. "
                  if integracion and integracion.get("api_web") else "")
               + "ruff no encontró problemas («All checks passed!»). "
               + pr.get("health_texto", "scripts.health terminó con código 0, aunque reporta como faltantes los "
                                        "modelos y los binarios de Kaldi, que todavía no existen.")
               + " Las pruebas comprueban el código, no la calidad de un modelo entrenado.", izquierda=True)

        self.h("6.3 Datos de voz preparados", 2)
        a = d["audit"]
        if any(a[k]["duplicate_audio"] or a["noise"][k]["duplicate_audio"] for k in ("train", "dev", "test")):
            raise ValueError("audit.json registra audio duplicado; revisar el texto de la sección 6.3")
        ajenas = set(d["ruido"]["test"]["categorias"]) & set(d["ruido"]["train"]["categorias"] + d["ruido"]["dev"]["categorias"])
        if ajenas:
            raise ValueError(f"Categorías de ruido de prueba vistas al entrenar: {sorted(ajenas)}")
        horas = sum(p["horas"] for p in part.values())
        self.p(f"El perfil smoke quedó preparado con voz real en un clon nativo de WSL, con el commit {d['commit']}. "
               f"Las tres particiones suman {num(total, 0)} enunciados y {num(horas, 2)} h de voz "
               f"({self.nro('tab:particiones')}), y cada una tiene 10 conversaciones sintéticas "
               f"({self.nro('tab:conversaciones')}).")
        self.p("La auditoría de particiones (audit.json) compara el hash SHA-256 del audio y los identificadores de "
               "enunciado, hablante y grabación. El programa se detiene si un mismo valor aparece en dos "
               "particiones, y terminó sin detenerse. Tampoco hay audio repetido dentro de una partición: 0 "
               "duplicados en las tres. El ruido impulsivo, la categoría de prueba, no aparece en entrenamiento ni "
               "en desarrollo.")
        cf = d["conversacion_figura"]
        hablantes = list(dict.fromkeys(f.split("-")[0] for f in cf["fuentes"]))
        self.p(f"La {self.nro('fig:fig_07_conversacion_prueba')} es la demostración con datos reales. Muestra la "
               f"conversación {cf['recording_id']}, que el programa elige como la conversación de prueba de dos "
               f"hablantes con más turnos. Une {cf['turnos']} enunciados de los hablantes {hablantes[0]} y "
               f"{hablantes[1]} de LibriSpeech, dura {num(cf['duracion_s'], 2)} s y lleva ruido impulsivo generado "
               f"a {num(cf['snr_db'], 2)} dB.")
        self.figura("fig_07_conversacion_prueba",
                    f"Conversación de prueba {cf['recording_id']} con voz real: turnos de referencia, señal limpia, "
                    "señal con ruido impulsivo y STFT de la señal con ruido.",
                    "Cuatro paneles: turnos alternados de dos hablantes, envolvente limpia, envolvente con impulsos "
                    "y espectrograma con líneas verticales de banda ancha.", 13)
        self.p(f"Los impulsos tienen picos altos: sin corrección, el pico de la mezcla habría sido "
               f"{num(0.99 / cf['ganancia'], 2)}, fuera del intervalo [−1, 1). El generador aplicó la ganancia común "
               f"g = {num(cf['ganancia'], 3)} a la voz, al ruido y a la mezcla, y la SNR realizada "
               f"({num(cf['snr_realizada_db'], 4)} dB) difiere de la pedida en menos de "
               f"{cientifico(conv['test']['error_max_snr_db'])} dB, como predice la sección 4.1. En la STFT los "
               "impulsos son líneas verticales que cubren de 0 a 8 kHz, y la voz deja franjas horizontales de "
               "armónicos por debajo de 1 kHz durante los turnos. Entre turnos solo queda el ruido.")

        self.h("6.4 Mezcla de ruido y SNR realizada", 2)
        s = t["stft_y_snr"]
        bajas = s["pares_con_ganancia_menor_que_1"]
        ganancia = (f"La ganancia común fue 1 en los {s['pares_snr_probados']} pares." if not bajas else
                    f"En {bajas} de los {s['pares_snr_probados']} pares la mezcla salía de la escala digital y se "
                    f"aplicó una ganancia común menor que 1, con un mínimo de {num(s['ganancia_comun_min'], 3)}.")
        error_conv = max(c["error_max_snr_db"] for c in conv.values())
        self.p(f"Con la señal sintética se mezclaron cuatro tipos de ruido con cinco SNR objetivo (−5, 0, 5, 10 y "
               f"20 dB), en total {s['pares_snr_probados']} pares. {ganancia} La mayor diferencia entre la SNR "
               f"objetivo y la realizada fue {cientifico(s['error_max_snr_realizada_dB'])} dB. Con voz real, en las "
               f"30 conversaciones de la sección 6.3, fue {cientifico(error_conv)} dB. Ambas diferencias son del "
               "orden del redondeo numérico y quedan muy por debajo de la meta de 0,01 dB del objetivo 1.")
        self.p(f"La {self.nro('fig:fig_02_espectros_ruido')} muestra la densidad espectral de potencia de cada ruido "
               "generado.")
        r = t["ruidos"]["datos"]
        self.figura("fig_02_espectros_ruido", "Densidad espectral de potencia de los ruidos generados, con potencia unitaria.",
                    "Cuatro paneles: ruido blanco plano, rosa decreciente, zumbido con picos en 60 Hz y armónicos, e impulsivo plano.")
        self.p(f"Entre 100 Hz y 4 kHz, la pendiente del ruido rosa fue {num(r['pink']['pendiente_dB_por_decada_100_4000Hz'], 2)} "
               f"dB por década, cerca de los −10 dB por década de un espectro 1/f. El blanco ({num(r['white']['pendiente_dB_por_decada_100_4000Hz'], 2)}) "
               f"y el impulsivo ({num(r['impulsive']['pendiente_dB_por_decada_100_4000Hz'], 2)}) son planos. El zumbido "
               f"concentra su potencia en el bin de {num(r['hum']['pico_Hz'], 1)} Hz, el más cercano a 60 Hz con 3,9 Hz de resolución.")

        self.h("6.5 Filtros clásicos", 2)
        g = t["filtros"]["ganancia_dB"]
        self.p(f"La {self.nro('fig:fig_03_filtros')} muestra la magnitud de los filtros clásicos y la respuesta al "
               f"impulso del pasa-banda frente a la máscara ideal. La {self.nro('tab:ganancias')} da la ganancia en "
               "frecuencias de control.")
        self.figura("fig_03_filtros", "Magnitud de los filtros clásicos (arriba) y respuesta al impulso del pasa-banda frente a la máscara ideal (abajo).",
                    "La máscara ideal tiene un corte abrupto y oscilaciones largas; el Butterworth tiene una caída suave y una respuesta corta.")
        self.tabla("Ganancia de los filtros en frecuencias de control, en dB.",
                   ["Filtro", "50 Hz", "60 Hz", "100 Hz", "1 kHz", "3,8 kHz", "6 kHz"],
                   [[nombre, *[num(g[k][f], 2) if g[k][f] > -100 else "< −100" for f in ("50", "60", "100", "1000", "3800", "6000")]]
                    for nombre, k in (("Pasa-altos 80 Hz", "highpass"), ("Pasa-banda", "bandpass"), ("Notch 60 Hz", "notch"))],
                   [3.7, 2.0, 2.0, 2.0, 2.0, 2.1, 2.1], etiqueta="tab:ganancias")
        e = t["filtros"]["energia_fuera_de_5ms_pct"]
        self.p("Las ganancias son las de un solo paso de sosfreqz. Con sosfiltfilt la señal pasa dos veces, así "
               "que la atenuación en dB se duplica. Los bordes del pasa-banda quedan en −3,01 dB, como corresponde "
               f"a un Butterworth. En 60 Hz el notch da {num(g['notch']['60'], 1)} dB, que la tabla muestra como "
               "«< −100»: los ceros sobre el círculo unidad anulan esa frecuencia y la cifra es el límite numérico "
               f"del cálculo. En la respuesta al impulso, la máscara ideal deja {num(e['ideal'], 3)} % de su energía "
               f"a más de 5 ms del impulso, frente a {num(e['bandpass_filtfilt'], 3)} % del Butterworth. Esa "
               "diferencia es el «ringing» del filtro ideal no causal.")

        self.h("6.6 Espectrogramas y SNR de salida con señal sintética", 2)
        c = s["casos"]
        cambio = {k: v["snr_salida_dB"] - v["snr_entrada_dB"] for k, v in c.items()}
        self.p(f"La {self.nro('fig:fig_04_stft_limpia_ruido_filtro')} muestra la STFT de la señal sintética limpia, "
               "con zumbido a 0 dB y después del notch. La "
               f"{self.nro('tab:snr_salida')} da la SNR antes y después de cada filtro.")
        self.figura("fig_04_stft_limpia_ruido_filtro", "STFT de la señal sintética limpia, con zumbido a 0 dB y tras el notch de 60 Hz, con la misma escala de color.",
                    "El notch quita la línea de 60 Hz, pero las líneas de 120, 180, 240 y 300 Hz siguen presentes.")
        self.tabla("SNR de entrada y de salida de la rama clásica con la señal sintética.",
                   ["Ruido", "Filtro", "SNR entrada (dB)", "SNR salida (dB)", "Cambio (dB)"],
                   [[nombre, filtro, num(c[k]["snr_entrada_dB"], 2), num(c[k]["snr_salida_dB"], 2),
                     num(cambio[k], 2)]
                    for nombre, filtro, k in (("Zumbido", "Notch 60 Hz", "hum_0dB_notch"),
                                              ("Zumbido", "Pasa-altos 80 Hz", "hum_0dB_highpass"),
                                              ("Blanco", "Pasa-banda", "white_5dB_bandpass"),
                                              ("Rosa", "Pasa-banda", "pink_5dB_bandpass"))],
                   [2.6, 3.6, 3.3, 3.3, 3.1], etiqueta="tab:snr_salida")
        self.p(f"El notch mejora {num(cambio['hum_0dB_notch'], 1)} dB y no más. El zumbido generado tiene cinco "
               "armónicos con amplitud 1/h, y el de 60 Hz lleva el 68 % de su potencia. Quitar solo ese armónico "
               "deja el 32 % restante, lo que limita la mejora a unos 5 dB (sección 4.3). Es un caso desfavorable "
               "para el perfil notch por defecto. El pasa-altos de 80 Hz queda en el mismo orden "
               f"({num(cambio['hum_0dB_highpass'], 1)} dB). Con ruido blanco, el pasa-banda solo quita la parte "
               f"fuera de 100–3800 Hz y gana {num(cambio['white_5dB_bandpass'], 1)} dB; con ruido rosa gana "
               f"{num(cambio['pink_5dB_bandpass'], 1)} dB porque ese ruido tiene más potencia en bajas frecuencias. "
               "Estas cifras son de una señal sintética y no predicen la WER.")

        self.h("6.7 Muestreo, PCM y entropía", 2)
        pc = t["pcm"]
        tasas = pc["tasas_bps"]
        fil = pc["filas"]
        if any(r["bits_serializados_2s"] != 32000 * r["bits"] for r in fil):
            raise ValueError("Los bits serializados no son 32 000 × b")
        self.p(f"La {self.nro('tab:tasas')} da la tasa bruta de cada combinación de fs y b.")
        self.tabla("Tasa PCM mono R = fs·b, en kbit/s, y frecuencia de Nyquist.",
                   ["fs", "Nyquist", "b = 4", "b = 8", "b = 16"],
                   [[f"{fs} kHz", f"{fs / 2:g} kHz".replace(".", ","), *[num(tasas[f"{fs}k_{b}b"] / 1000, 0) for b in (4, 8, 16)]]
                    for fs in (4, 8, 16)], [3.0, 3.0, 3.3, 3.3, 3.3], etiqueta="tab:tasas")
        self.p("La tasa se comprobó contando bits: la señal sintética de 2 s a 16 kHz produjo "
               f"{num(fil[0]['bits_serializados_2s'], 0)}, {num(fil[1]['bits_serializados_2s'], 0)} y "
               f"{num(fil[2]['bits_serializados_2s'], 0)} bits con 4, 8 y 16 bits por muestra, es decir "
               "32 000 muestras × b. La deserialización recuperó los índices exactos. La "
               f"{self.nro('fig:fig_05_pcm_sqnr_entropia')} y la {self.nro('tab:sqnr')} comparan la SQNR medida con "
               "la teórica y dan la entropía de los índices.")
        self.figura("fig_05_pcm_sqnr_entropia", "SQNR de un seno de amplitud 0,9 (izquierda) y entropía de los índices cuantizados (derecha).",
                    "La SQNR medida sigue la recta teórica. La entropía crece con b y queda bajo la cota H = b.")
        self.tabla("SQNR y entropía de los índices PCM.",
                   ["b", "Niveles", "SQNR medida (dB)", "SQNR teórica (dB)", "H seno", "H armónica"],
                   [[r["bits"], num(r["niveles"], 0), num(r["sqnr_seno_dB"], 2), num(r["sqnr_teorica_dB"], 2),
                     num(r["entropia_seno"], 3), num(r["entropia_armonica"], 3)] for r in fil],
                   [1.4, 2.4, 3.2, 3.2, 2.8, 2.9], etiqueta="tab:sqnr")
        a = pc["aliasing_5kHz_a_8kHz"]
        lejos = max(fil, key=lambda r: abs(r["sqnr_teorica_dB"] - r["sqnr_seno_dB"]))
        dif = abs(lejos["sqnr_teorica_dB"] - lejos["sqnr_seno_dB"])
        lado = "por debajo de" if all(r["sqnr_seno_dB"] <= r["sqnr_teorica_dB"] for r in fil) else "de"
        motivo = ", donde el error ya no es tan uniforme" if lejos["bits"] == 4 else ""
        self.p(f"La SQNR medida queda a lo sumo {num(dif, 2)} dB {lado} la fórmula; la mayor diferencia es con "
               f"{lejos['bits']} bits{motivo}. La entropía de la señal armónica es menor que la "
               "del seno porque sus tramos de silencio repiten el mismo índice y su pico de 0,5 recorre menos "
               "niveles. Con 16 bits la entropía es mucho menor que b: el seno tiene 16 000 muestras y la señal "
               "armónica 32 000, menos que los 65 536 niveles, así que H no puede pasar de log₂ N (13,97 y 14,97 "
               f"bits). Además, un seno de 5 kHz llevado a 8 kHz sin filtro aparece en "
               f"{num(a['pico_sin_filtro_Hz'], 0)} Hz por aliasing; con resample_poly su potencia baja "
               f"{num(-a['atenuacion_con_resample_poly_dB'], 1)} dB.")

        self.h("6.8 Capacidad frente a tasa PCM (E5)", 2)
        cap = t["capacidad"]
        peor = next(x for x in cap["casos"] if (x["B_Hz"], x["snr_enlace_dB"], x["R_bps"]) == (8000, 20, 256000))
        caben = [x for x in cap["casos"] if x["factible_en_principio"]]
        self.p(f"La {self.nro('fig:fig_06_capacidad_shannon')} dibuja la capacidad de Shannon-Hartley frente a la "
               f"SNR del enlace, y la {self.nro('tab:capacidad')} compara cinco casos de tasa y enlace.")
        self.figura("fig_06_capacidad_shannon", "Capacidad de Shannon-Hartley frente a la SNR del enlace para tres anchos de banda, con dos tasas PCM de referencia.",
                    "Las curvas crecen con la SNR; la línea de 256 kbit/s queda por encima de la curva de 8 kHz.")
        self.tabla("Comparación entre tasa PCM y capacidad ideal.",
                   ["B", "SNR enlace", "R (kbit/s)", "C (kbit/s)", "R/C", "¿Cabe?"],
                   [[f"{x['B_Hz'] // 1000} kHz", f"{x['snr_enlace_dB']} dB", num(x["R_bps"] / 1000, 0),
                     num(x["C_bps"] / 1000, 2), num(x["R_sobre_C"], 3), "Sí" if x["factible_en_principio"] else "No"]
                    for x in cap["casos"]], [2.3, 2.6, 2.7, 2.7, 2.6, 2.0], etiqueta="tab:capacidad")
        cabe = "; ".join(f"{num(x['R_bps'] / 1000, 0)} kbit/s en el enlace de {x['B_Hz'] // 1000} kHz y "
                         f"{x['snr_enlace_dB']} dB, con R/C = {num(x['R_sobre_C'], 3)}" for x in caben)
        cabe = f"solo cabe la tasa de {cabe}" if len(caben) == 1 else f"caben las tasas de {cabe}"
        self.p(f"Con B = 8 kHz y 20 dB, capacity() devuelve {num(cap['C_8kHz_20dB_bps'], 2)} bit/s. La fórmula "
               f"directa B·log₂(101) da el mismo valor con una diferencia de {cientifico(cap['diferencia_bps'])} "
               f"bit/s. Un PCM de 16 kHz y 16 bits necesita {num(peor['R_sobre_C'], 1)} veces esa capacidad. De los "
               f"{len(cap['casos'])} casos, {cabe}. Este resultado es teórico y no dice nada sobre la WER.")

        self.entrenamiento()
        self.voz()
        self.largo()

    # ---------------------------------------------------------- datos de modelos y experimentos
    def exp(self, nombre):
        return self.t.get("experimentos", {}).get(nombre)

    def agregado(self, nombre, **filtro):
        return [a for a in (self.exp(nombre) or {}).get("agregado", [])
                if all(a.get(k) == v for k, v in filtro.items())]

    def celda(self, nombre, rama, **filtro):
        filas = self.agregado(nombre, rama=rama, **filtro)
        return filas[0] if len(filas) == 1 else None

    @staticmethod
    def sumada(filas, metrica="wer", peso="palabras"):
        """Tasa con errores y denominadores sumados sobre varias condiciones (WER por palabras, DER por segundos)."""
        validas = [a for a in filas if a and a[metrica] is not None and a[peso]]
        total = sum(a[peso] for a in validas)
        return sum(a[metrica] * a[peso] for a in validas) / total if total else None

    def e1(self):
        """{(ruido, snr): {rama: fila}} de E1 con turnos predichos."""
        tabla = {}
        for a in self.agregado("E1", referencia=False):
            tabla.setdefault((a["ruido"], a["snr_db"]), {})[a["rama"]] = a
        return tabla

    def hechos(self):
        """Cifras de los experimentos con voz para el análisis, las conclusiones y el cierre."""
        if self._hechos is not None:
            return self._hechos
        h = {}
        e0 = {r: self.celda("E0", r, referencia=False) for r in RAMAS_ES}
        if all(e0.values()):
            h["e0"] = e0
            ref = {r: self.celda("E0", r, referencia=True) for r in RAMAS_ES}
            h["e0_ref"] = ref if all(ref.values()) else None
        tabla = self.e1()
        if tabla:
            h["e1"] = tabla
            h["e1_total"] = {r: self.sumada([c.get(r) for c in tabla.values()]) for r in RAMAS_ES}
            snrs = sorted({s for _, s in tabla})
            h["e1_snr"] = (snrs[-1], snrs[0])
            h["e1_extremos"] = {r: tuple(self.sumada([c.get(r) for (_, s), c in tabla.items() if s == x])
                                         for x in (snrs[-1], snrs[0])) for r in RAMAS_ES}
            h["e1_extremos_der"] = {r: tuple(self.sumada([c.get(r) for (_, s), c in tabla.items() if s == x],
                                                         "der", "segundos_ref")
                                             for x in (snrs[-1], snrs[0])) for r in RAMAS_ES}
            gana = {}
            for (ruido, _), c in tabla.items():
                w = {r: a["wer"] for r, a in c.items() if a["wer"] is not None}
                if len(w) == len(RAMAS_ES):
                    lideres = [r for r, v in w.items() if v == min(w.values())]
                    if len(lideres) == 1:
                        gana.setdefault(ruido, {}).setdefault(lideres[0], 0)
                        gana[ruido][lideres[0]] += 1
            h["e1_gana"] = gana
            zum = [c for (ruido, _), c in tabla.items() if ruido == "hum" and "classical" in c and "dae" in c
                   and None not in (c["classical"]["wer"], c["dae"]["wer"])]
            h["h2"] = (sum(c["classical"]["wer"] < c["dae"]["wer"] for c in zum),
                       sum(c["dae"]["wer"] < c["classical"]["wer"] for c in zum), len(zum))
            casos, total, ejemplo = 0, 0, None
            for (ruido, s), c in sorted(tabla.items()):
                base = c.get("raw")
                for r in ("classical", "dae"):
                    a = c.get(r)
                    if not a or not base or None in (a["wer"], base["wer"], a["snr_salida_db"], base["snr_salida_db"]):
                        continue
                    total += 1
                    if a["snr_salida_db"] > base["snr_salida_db"] and a["wer"] > base["wer"]:
                        casos += 1
                        if ejemplo is None or a["wer"] - base["wer"] > ejemplo[-1]:
                            ejemplo = (r, ruido, s, base["snr_salida_db"], a["snr_salida_db"], base["wer"], a["wer"],
                                       a["wer"] - base["wer"])
            h["h3"] = (casos, total, ejemplo)
            ganancia = {}
            for (ruido, _), c in tabla.items():
                a, base = c.get("dae"), c.get("raw")
                if a and base and None not in (a["snr_salida_db"], base["snr_salida_db"]):
                    ganancia.setdefault(ruido, []).append(a["snr_salida_db"] - base["snr_salida_db"])
            h["dae_ganancia_snr"] = {k: sum(v) / len(v) for k, v in ganancia.items()}
            casos4 = {}
            for r in RAMAS_ES:
                margenes = []
                for (ruido, s), c in tabla.items():
                    otras = [c[x]["wer"] for x in RAMAS_ES if x != r and x in c and c[x]["wer"] is not None]
                    if r in c and c[r]["wer"] is not None and len(otras) == len(RAMAS_ES) - 1:
                        margenes.append((sum(otras) / len(otras) - c[r]["wer"], ruido, s, c[r]["wer"],
                                         sum(otras) / len(otras)))
                if margenes:
                    casos4[r] = (max(margenes), min(margenes))
            h["obj4"] = casos4
        e3 = {}
        for a in self.agregado("E3", referencia=False):
            e3[(a["fs"], a["bits"], a["snr_db"], a["rama"])] = a
        if e3:
            h["e3"] = e3
            h["e3_limpio"] = {r: [(e3.get((fs, b, None, r)) or {}).get("wer") for fs, b in
                                  ((16000, 16), (8000, 8), (4000, 4))] for r in RAMAS_ES}
        self._hechos = h
        return h

    # ---------------------------------------------------------- 6.9-6.11
    def entrenamiento(self):
        m = self.t.get("modelos")
        if not m:
            return
        dae, hab, agr, asr = m["dae"], m["speaker"], m["agrupamiento"], m.get("asr")
        self.h("6.9 Entrenamiento de los modelos", 2)
        limite = "sin límite de pasos" if dae["max_steps"] is None and hab["max_steps"] is None else \
            "con un límite de pasos declarado en su manifiesto"
        self.p(f"Los modelos se entrenaron el {FECHA_MEDICION} en el clon de WSL, solo con CPU y {limite}. Las cifras "
               "de selección salen de la partición de desarrollo; ninguna usa prueba. La "
               f"{self.nro('tab:entrenamiento')} las resume y la {self.nro('fig:fig_08_entrenamiento')} muestra su "
               "evolución.")
        rejilla = [x[0] for x in agr["rejilla"]]
        filas = [
            ["Autoencoder", f"{dae['enunciados']} enunciados con ruido; pérdida L1 y Adam; hasta "
                            f"{dae['epocas_max']} épocas",
             f"Mejor época {dae['mejor_epoca']} de {dae['epocas']}; SNR de {num(dae['snr_entrada_db'], 1)} a "
             f"{num(dae['snr_salida_db'], 1)} dB en 3 mezclas"],
            ["Hablante", f"{hab['hablantes']} hablantes; entropía cruzada y Adam; paciencia de {hab['paciencia']} "
                         "épocas",
             f"Mejor época {hab['mejor_epoca']} de {hab['epocas']}; EER de {pct(hab['eer'])} en 128 pares"],
            ["Agrupamiento", f"Umbral τ de {num(min(rejilla), 2)} a {num(max(rejilla), 2)} en 10 conversaciones",
             f"τ = {num(agr['umbral'], 2)}; DER de {pct(agr['der_dev'])}; error de conteo de "
             f"{num(agr['error_conteo_dev'], 1)}"],
        ]
        if asr:
            defecto, mejor = asr.get("defecto_dev"), asr.get("mejor_dev")
            resultado = f"WER de {pct(defecto['wer'])} con λ = {num(asr['decode']['lm_weight'], 0)}" if defecto else "—"
            if mejor and defecto and mejor["archivo"] != defecto["archivo"]:
                resultado += f" ({pct(mejor['wer'])} con el mejor peso de la rejilla de Kaldi)"
            filas.append(["ASR tri1 (Kaldi)", f"{num(self.t['datos_smoke']['particiones']['train']['enunciados'], 0)} "
                                              f"enunciados; {num(asr['hojas'], 0)} estados y "
                                              f"{num(asr['gaussianas'], 0)} gaussianas; trigrama podado", resultado])
        self.tabla(f"Entrenamiento de los modelos y su medida en desarrollo ({FECHA_MEDICION}).",
                   ["Modelo", "Datos y criterio", "Resultado en desarrollo"], filas, [3.0, 6.4, 6.5],
                   etiqueta="tab:entrenamiento")
        self.figura("fig_08_entrenamiento", "Entrenamiento: pérdida y SNR del autoencoder, EER del modelo de "
                    "hablante y rejilla del umbral de agrupamiento, todo en desarrollo.",
                    "Cuatro paneles: pérdidas decrecientes, SNR que salta sobre la entrada hacia la época 22, EER "
                    "irregular y DER que baja al subir el umbral.")
        por_epoca = dae.get("snr_salida_por_epoca") or []
        primera = next((k + 1 for k, v in enumerate(por_epoca) if v > dae["snr_entrada_db"]), None)
        if primera and primera > 1:
            self.p(f"Durante las primeras {primera - 1} épocas la SNR de salida del autoencoder quedó por debajo de "
                   f"la de entrada ({num(min(por_epoca[:primera - 1]), 1)} a {num(max(por_epoca[:primera - 1]), 1)} "
                   f"dB frente a {num(dae['snr_entrada_db'], 1)} dB): la red aún dañaba la señal. Desde la época "
                   f"{primera} la superó. Estas SNR son de 3 mezclas fijas de 2 s a 5 dB, así que solo sirven para "
                   "seguir el entrenamiento, no para comparar ramas.")
        self.p("La EER se calcula con hablantes de desarrollo no vistos: 64 pares de enunciados del mismo hablante "
               "y 64 de hablantes distintos. Cada par mal ordenado mueve la cifra cerca de 0,8 puntos, y por eso la "
               "curva sube y baja.")
        if agr["umbral"] >= max(rejilla) - 1e-9:
            self.p(f"El umbral elegido, τ = {num(agr['umbral'], 2)}, es el último valor de la rejilla. El mejor "
                   "umbral podría estar por encima, así que conviene ampliar la búsqueda.")
        if asr and asr.get("defecto_dev"):
            d = asr["defecto_dev"]
            self.p(f"La WER de {pct(d['wer'])} en dev-clean-2 ({num(d['palabras'], 0)} palabras) es una referencia de "
                   "desarrollo con voz leída limpia y segmentación de referencia. Las pruebas de conversaciones "
                   "incluyen detección de voz y diarización. Los experimentos usan los valores por defecto "
                   f"λ = {num(asr['decode']['lm_weight'], 0)} y penalización de inserción "
                   f"{num(asr['decode']['word_insertion_penalty'], 0)}.")
        v = m.get("validacion")
        if v:
            self.p(f"scripts.validate_models procesó la conversación {v['grabacion']} con las tres ramas y escribió "
                   "artifacts/smoke/validated.json, la marca que exige el perfil final.", izquierda=True)

    def voz(self):
        h = self.hechos()
        self.h("6.10 Reconocimiento y diarización con voz", 2)
        if not any(self.exp(x) for x in ("E0", "E1", "E3")):
            self.p("Todavía no hay resultados del benchmark: las celdas de WER y DER se llenarán solo con sus "
                   "salidas reales.")
            return
        self.p("Los experimentos usan conversaciones de hablantes reservados para prueba. El ruido impulsivo "
               "también se reservó para prueba. "
               "Cada condición pasa por las tres ramas con los mismos modelos congelados. La WER compara el texto "
               "de toda la conversación en orden temporal, sin mirar el hablante; la DER usa un collar de 0,25 s. "
               "Las tasas suman errores y denominadores de todas las grabaciones de la condición.")
        e0 = self.exp("E0")
        if "e0" in h:
            a, ref, cp = h["e0"], h["e0_ref"] or {}, e0.get("cpwer_medio", {})
            self.p(f"La {self.nro('tab:e0')} da los resultados con voz limpia (E0): {e0['grabaciones']} "
                   f"conversaciones y {num(a['raw']['palabras'], 0)} palabras de referencia por rama.")
            self.tabla("E0, voz limpia: resultados por rama.",
                       ["Rama", "WER", "WER con turnos de ref.", "cpWER medio", "DER", "Error de conteo",
                        "Conteo exacto", "RTF"],
                       [[RAMAS_ES[r], pct(a[r]["wer"]), pct((ref.get(r) or {}).get("wer")), pct(cp.get(f"{r}|False")),
                         pct(a[r]["der"]), dec(a[r]["error_conteo"], 1), pct(a[r]["conteo_exacto"], 0),
                         dec(a[r]["rtf"], 2)] for r in RAMAS_ES],
                       [2.6, 1.7, 2.3, 1.9, 1.6, 1.9, 1.9, 1.5], etiqueta="tab:e0")
            orden = sorted(RAMAS_ES, key=lambda r: (a[r]["wer"] is None, a[r]["wer"]))
            texto = (f"Con turnos predichos, la menor WER fue la de {RAMA_TEXTO[orden[0]]} "
                     f"({pct(a[orden[0]]['wer'])}) y la mayor, la de {RAMA_TEXTO[orden[-1]]} "
                     f"({pct(a[orden[-1]]['wer'])}).")
            if h["e0_ref"]:
                texto += (" Con los turnos de referencia la WER sin mejora fue "
                          f"{pct(ref['raw']['wer'])}: la diferencia con {pct(a['raw']['wer'])} es el error que suman "
                          "la detección de voz y la diarización.")
            self.p(texto)
            ic = (e0.get("raw_menos_dae") or {}).get("False", {}).get("wer") or {}
            if ic.get("pairs"):
                bajo, alto = ic["ci95_pp"]
                lectura = ("el intervalo incluye el cero, así que la diferencia no es concluyente"
                           if bajo <= 0 <= alto else "el autoencoder redujo la WER" if bajo > 0
                           else "el autoencoder aumentó la WER")
                self.p(f"La diferencia pareada de WER, sin mejora menos autoencoder, fue de {num(ic['mean_difference_pp'], 1)} "
                       f"puntos, con un intervalo de confianza del 95 % de {num(bajo, 1)} a {num(alto, 1)} puntos "
                       f"({ic['pairs']} pares, remuestreo con {ic['replicates']} réplicas): {lectura}.")
            if None not in (a["raw"]["wer"], a["classical"]["wer"]) and a["classical"]["wer"] > a["raw"]["wer"]:
                self.p("La rama clásica sube la WER con voz limpia. Una causa probable es su pasa-banda de 100 a "
                       "3800 Hz: quita la banda de 3,8 a 8 kHz, que el ASR sí vio al entrenar con LibriSpeech a "
                       "16 kHz y que entra en sus MFCC.")
            aciertos = self.lista_es([num(a[r]["conteo_exacto"] * e0["grabaciones"], 0) for r in RAMAS_ES
                                      if a[r]["conteo_exacto"] is not None])
            self.p(f"La DER con turnos predichos fue de {pct(a['raw']['der'])} sin mejora, {pct(a['classical']['der'])} "
                   f"con la rama clásica y {pct(a['dae']['der'])} con el autoencoder, y el número de hablantes fue "
                   f"exacto en {aciertos} de {e0['grabaciones']} conversaciones, en el mismo orden. La cpWER es mucho "
                   "mayor que la WER porque cada palabra atribuida al hablante equivocado cuenta dos veces: como "
                   "borrado en el texto de un hablante y como inserción en el de otro. El factor de tiempo real "
                   f"medio fue {dec(a['raw']['rtf'], 2)}, {dec(a['classical']['rtf'], 2)} y {dec(a['dae']['rtf'], 2)}"
                   + (": las tres ramas procesan más rápido que la duración del audio."
                      if all(a[r]["rtf"] is not None and a[r]["rtf"] < 1 for r in RAMAS_ES) else "."))
        if "e1" in h:
            tabla = h["e1"]
            alto, bajo = h["e1_snr"]
            self.p(f"La {self.nro('fig:fig_09_ruido_e1')} muestra E1: ruido blanco, zumbido e impulsivo de prueba de "
                   f"{num(bajo, 0)} a {num(alto, 0)} dB, con {self.exp('E1')['grabaciones']} conversaciones por "
                   f"condición y turnos predichos. La rama clásica usa el pasabanda de 100 a 3800 Hz. "
                   f"El notch de 60 Hz se evalúa como control sintético. La {self.nro('tab:e1')} da los valores.")
            n1 = self.exp("E1")["grabaciones"]
            bandas = (f" Las bandas son intervalos de confianza del 95 % por remuestreo de las {n1} grabaciones "
                      "(1000 réplicas, semilla 42)." if self.exp("E1").get("ic95") else "")
            self.figura("fig_09_ruido_e1", "E1: WER (arriba) y DER (abajo) frente a la SNR acústica, por tipo de "
                        "ruido y rama, con turnos predichos." + bandas,
                        "Seis paneles con tres curvas cada uno, una por rama, de −10 a 30 dB, con bandas de "
                        "confianza.")
            if bandas:
                self.p(f"Con solo {n1} grabaciones, un remuestreo tiene pocas combinaciones distintas, así que las "
                       "bandas son una guía y no un intervalo preciso. En la DER son anchas porque una sola "
                       "conversación con muchos errores de hablante cambia mucho la suma.")
            filas = []
            for ruido in RUIDOS_E1:
                for snr in sorted({s for (r, s) in tabla if r == ruido}):
                    c = tabla[(ruido, snr)]
                    filas.append([RUIDOS_E1[ruido].capitalize(), num(snr, 0),
                                  *[pct((c.get(r) or {}).get("wer")) for r in RAMAS_ES],
                                  *[pct((c.get(r) or {}).get("der")) for r in RAMAS_ES]])
            self.tabla("E1: WER y DER por ruido, SNR acústica y rama (turnos predichos).",
                       ["Ruido", "SNR (dB)", "WER sin mejora", "WER clásica", "WER autoenc.", "DER sin mejora",
                        "DER clásica", "DER autoenc."], filas, [2.9, 1.4, 1.9, 1.9, 1.9, 1.9, 1.9, 1.9],
                       etiqueta="tab:e1")
            tot, ext = h["e1_total"], h["e1_extremos"]
            self.p(f"Sumando las {len(tabla)} condiciones, la WER fue de {pct(tot['raw'])} sin mejora, "
                   f"{pct(tot['classical'])} con la rama clásica y {pct(tot['dae'])} con el autoencoder. Sin mejora, "
                   f"la WER pasó de {pct(ext['raw'][0])} a {num(alto, 0)} dB a {pct(ext['raw'][1])} a "
                   f"{num(bajo, 0)} dB.")
            partes = []
            for ruido, nombre in RUIDOS_E1.items():
                g = h["e1_gana"].get(ruido, {})
                n_snr = len({s for (r, s) in tabla if r == ruido})
                if g:
                    partes.append(f"con {nombre}, " + self.lista_es(
                        [f"{RAMA_TEXTO[r]} en {k}" for r, k in sorted(g.items(), key=lambda x: -x[1])])
                        + f" de {n_snr}")
            if partes:
                self.p("Rama con menor WER por nivel de SNR, sin contar empates: " + "; ".join(partes) + ".")
            self.der_e1(tabla, bajo)
        e3 = h.get("e3")
        if e3:
            self.p(f"La {self.nro('tab:e3')} da E3: la señal se lleva a fs y b antes de volver a 16 kHz, sin ruido "
                   f"y con ruido blanco a 5 dB, con {self.exp('E3')['grabaciones']} conversaciones por condición.")
            filas = [[f"{fs // 1000} kHz", b, num(fs * b / 1000, 0),
                      *[pct((e3.get((fs, b, None, r)) or {}).get("wer")) for r in RAMAS_ES],
                      *[pct((e3.get((fs, b, 5.0, r)) or {}).get("wer")) for r in RAMAS_ES]]
                     for fs in (4000, 8000, 16000) for b in (4, 8, 16)]
            self.tabla("E3: WER por frecuencia de muestreo, bits por muestra y rama (turnos predichos).",
                       ["fs", "b", "R (kbit/s)", "Sin mejora", "Clásica", "Autoenc.", "Sin mejora 5 dB",
                        "Clásica 5 dB", "Autoenc. 5 dB"], filas, [1.6, 0.9, 1.6, 1.8, 1.7, 1.7, 2.2, 2.2, 2.2],
                       etiqueta="tab:e3")
            limpio = h["e3_limpio"]["raw"]
            if None not in limpio:
                self.p(f"Sin ruido y sin mejora, la WER fue de {pct(limpio[0])} con 16 kHz y 16 bits (256 kbit/s), "
                       f"{pct(limpio[1])} con 8 kHz y 8 bits (64 kbit/s) y {pct(limpio[2])} con 4 kHz y 4 bits "
                       "(16 kbit/s).")
            self.e3_tasa(e3)
        self.conteo_rtf()
        fallas = []
        for x in ("E0", "E1", "E3"):
            e = self.exp(x)
            if not e:
                continue
            texto = f"{x}: {e['completas']} de {e['filas']} resultados de rama completos"
            if e["fallas"]:
                texto += " y " + ", ".join(f"{k} fallas de tipo {c}" for c, k in e["codigos_falla"].items())
            if e["parcial"]:
                texto += "; la corrida se detuvo antes de terminar y estas cifras usan las filas guardadas"
            fallas.append(texto)
        self.p("Estado de las corridas (Anexo C): " + "; ".join(fallas) + ".")

    def e3_tasa(self, e3):
        """Figura 10: WER frente a la tasa PCM; cómo repartir los mismos bits por segundo."""
        if not (FIG / "fig_10_e3_tasa_wer.png").exists():
            return
        self.p(f"La {self.nro('fig:fig_10_e3_tasa_wer')} dibuja la misma tabla como WER frente a la tasa R = fs·b, "
               "con una curva por frecuencia de muestreo.")
        self.figura("fig_10_e3_tasa_wer", "E3: WER frente a la tasa PCM, por frecuencia de muestreo y rama, sin ruido "
                    "(arriba) y con ruido blanco a 5 dB (abajo), con turnos predichos.",
                    "Seis paneles; cada uno tiene tres curvas, una por frecuencia de muestreo, frente a la tasa en "
                    "escala logarítmica.")
        mismas = sorted(((fs, b) for fs in (4000, 8000, 16000) for b in (4, 8, 16) if fs * b == 64000),
                        key=lambda x: x[0])
        w = {(fs, b): (e3.get((fs, b, None, "raw")) or {}).get("wer") for fs, b in mismas}
        if len(mismas) > 1 and None not in w.values():
            mejor = min(w, key=w.get)
            self.p("A la misma tasa de 64 kbit/s, sin ruido y sin mejora, la WER fue de "
                   + self.lista_es([f"{pct(w[(fs, b)])} con {fs // 1000} kHz y {b} bits" for fs, b in mismas])
                   + f". Repartir los bits como {mejor[0] // 1000} kHz y {mejor[1]} bits fue lo mejor: la tasa sola "
                   "no decide la WER.")
        cuatro = [(e3.get((fs, 4, None, "raw")) or {}).get("wer") for fs in (4000, 8000, 16000)]
        ruido = [(e3.get((fs, b, 5.0, "raw")) or {}).get("wer") for fs in (4000, 8000, 16000) for b in (4, 8, 16)]
        if None not in cuatro and None not in ruido:
            self.p(f"Con 4 bits por muestra la WER sin mejora y sin ruido no bajó de {pct(min(cuatro))} en ninguna "
                   f"frecuencia: el error de cuantización tapa la voz. Con ruido blanco a 5 dB, la WER sin mejora "
                   f"quedó entre {pct(min(ruido))} y {pct(max(ruido))} en las nueve combinaciones: ahí el ruido "
                   "acústico pesa más que la tasa.")

    def conteo_rtf(self):
        """Figura 11: matriz de conteo de hablantes (E0) y RTF medio por rama y experimento."""
        e0 = self.exp("E0") or {}
        conteo = e0.get("conteo")
        if not conteo or not (FIG / "fig_11_conteo_rtf.png").exists():
            return
        self.p(f"La {self.nro('fig:fig_11_conteo_rtf')} cruza el número real de hablantes con el estimado en E0, y "
               "compara el factor de tiempo real medio de cada rama en E0, E1 y E3.")
        self.figura("fig_11_conteo_rtf", "Arriba: hablantes reales frente a estimados en las conversaciones de E0, "
                    "por rama. Abajo: RTF medio por rama y experimento, con turnos predichos.",
                    "Tres matrices de dos por dos con conteos y un gráfico de barras agrupadas con una línea en RTF "
                    "igual a 1.")
        partes = []
        for r in RAMAS_ES:
            c = conteo.get(r, {})
            pares = [(tuple(map(int, k.split("|"))), n) for k, n in c.items()]
            de_mas = sum(n for (ref, pred), n in pares if pred > ref)
            de_menos = sum(n for (ref, pred), n in pares if pred < ref)
            partes.append(f"{RAMA_TEXTO[r]} contó de más en {de_mas} y de menos en {de_menos}")
        texto = "En E0, " + self.lista_es(partes) + f" de las {e0['grabaciones']} conversaciones."
        clasica = conteo.get("classical", {})
        if clasica and all(k.endswith("|1") for k in clasica):
            texto += (" La rama clásica estimó un solo hablante en todas. Una causa probable es su pasa-banda: quita "
                      "la banda de 3,8 a 7,6 kHz, que entra en las 40 bandas mel del modelo de hablante, y las "
                      "ventanas de las dos personas quedan en un solo grupo.")
        self.p(texto)
        rtf = {x: (self.exp(x) or {}).get("rtf_ramas") for x in ("E0", "E1", "E3")}
        rtf = {x: v for x, v in rtf.items() if v}
        if rtf:
            maximo = max(max(v.values()) for v in rtf.values())
            crece = len(rtf) == 3 and all(rtf["E0"].get(r, 0) < rtf["E1"].get(r, 0) < rtf["E3"].get(r, 0)
                                          for r in RAMAS_ES)
            self.p((f"El RTF medio creció de E0 a E1 y a E3 en las tres ramas, hasta {dec(maximo, 2)}." if crece
                    else f"El RTF medio llegó como máximo a {dec(maximo, 2)}.") + " " + self.carriles()
                   + ", en la misma CPU de 8 núcleos y con un hilo por corrida, así que estos tiempos incluyen esa "
                   "competencia y no son el costo de una rama sola.")

    def limite(self, x):
        """« --limit n» si la corrida usó menos grabaciones que E0; vacío si usó todas."""
        n, todas = (self.exp(x) or {}).get("grabaciones"), (self.exp("E0") or {}).get("grabaciones")
        return f" --limit {n}" if n and todas and n < todas else ""

    def carriles(self):
        """Qué corridas compartieron la CPU, según la fecha de cada una."""
        runs = {x: (self.exp(x) or {}).get("run") for x in ("E0", "E1", "E3")}
        if all(runs.values()) and runs["E1"][:8] == runs["E3"][:8] != runs["E0"][:8]:
            return (f"E0 corrió el {fecha_corrida(runs['E0'], False)} a la vez que una primera corrida de E1, y E1 y "
                    f"E3 corrieron juntos el {fecha_corrida(runs['E1'], False)}")
        return "E0 y E3 corrieron a la vez que E1"

    def der_e1(self, tabla, bajo):
        """Por qué la DER de E1 cambia poco con la SNR: cobertura de voz, falsa alarma y confusión."""
        partes = (self.exp("E1") or {}).get("der_partes") or {}
        base = tabla.get(("white", bajo), {}).get("raw")
        p = partes.get(f"{base['condicion']}|raw") if base else None
        if not p or not p["voz_s"] or not p["audio_s"]:
            return
        texto = (f"La DER cambia poco con la SNR. En las {self.exp('E1')['grabaciones']} conversaciones de E1 la voz de "
                 f"referencia cubre {num(p['voz_s'], 0)} de {num(p['audio_s'], 0)} s ({pct(p['voz_s'] / p['audio_s'], 0)}), "
                 "así que marcar casi todo como voz suma poca falsa alarma: "
                 f"{pct(p['falsa_alarma'] / p['voz_s'])} con ruido blanco a {num(bajo, 0)} dB sin mejora. Ahí la DER la "
                 f"domina la confusión de hablantes ({pct(p['confusion'] / p['voz_s'])}): el sistema predijo "
                 f"{num(p['hablantes_pred'], 0)} hablantes en total frente a {num(p['hablantes_ref'], 0)} de la referencia.")
        pico = max(((k, v) for k, v in partes.items() if v["voz_s"]),
                   key=lambda kv: (kv[1]["omitida"] + kv[1]["falsa_alarma"] + kv[1]["confusion"]) / kv[1]["voz_s"])
        condicion, rama = pico[0].split("|")
        ruido, snr = condicion.rsplit("_", 1)
        v = pico[1]
        texto += (f" El mayor valor de DER fue {pct((v['omitida'] + v['falsa_alarma'] + v['confusion']) / v['voz_s'])}, "
                  f"de {RAMA_TEXTO[rama]} con {RUIDOS_E1.get(ruido, ruido)} a {snr.removesuffix('dB')} dB, donde predijo "
                  f"{num(v['hablantes_pred'], 0)} hablantes frente a {num(v['hablantes_ref'], 0)}.")
        self.p(texto)

    def largo(self):
        a = self.t.get("audio_largo")
        if not a:
            return
        self.h("6.11 Audio largo", 2)
        dur = a.get("duracion_s")
        self.p("Para revisar el problema de los audios grandes se unieron las conversaciones de prueba con ruido y "
               f"se recortó el resultado a {num(dur, 0) if dur else '290'} s, dentro del límite de 300 s. El audio "
               "pasó por scripts.run_demo con las tres ramas.")
        ramas = a.get("ramas") or {}
        if a["estado"] == "completed" and ramas:
            lenta = max(ramas, key=lambda r: ramas[r]["segundos"] or 0)
            self.p(f"Terminó en las tres ramas, en {num(a['segundos_totales'], 0)} s en total. El factor de tiempo "
                   "real fue " + self.lista_es([f"{dec(ramas[r]['rtf'], 2)} en {RAMA_TEXTO[r]}"
                                                for r in RAMAS_ES if r in ramas]) + ". La más lenta, "
                   f"{RAMA_TEXTO[lenta]}, tardó {num(ramas[lenta]['segundos'], 0)} s contando todos sus pasos.")
        else:
            errores = ", ".join(f"{RAMAS_ES.get(r, r).lower()}: {b['error']}" for r, b in ramas.items() if b["error"])
            self.p(f"No terminó completo: estado {a['estado']}" + (f" ({errores})" if errores else "") + ".")
        self.p("Antes, gmm-latgen-faster tenía un límite fijo de 180 s para todos los turnos de una grabación. "
               "Ahora el límite es 180 s más 4 s por segundo de audio (speechlab/models/kaldi_adapter.py), para que "
               "un audio largo o ruidoso dentro del rango permitido no se corte.", izquierda=True)

    # ---------------------------------------------------------- 7
    def cifras_clave(self):
        """Cifras que repiten el análisis, las conclusiones y el cierre."""
        t = self.t
        s, conv = t["stft_y_snr"], t["datos_smoke"]["conversaciones"]
        c = s["casos"]
        fil = t["pcm"]["filas"]
        return {
            "error_sint": cientifico(s["error_max_snr_realizada_dB"]),
            "pares": s["pares_snr_probados"],
            "error_conv": cientifico(max(x["error_max_snr_db"] for x in conv.values())),
            "sqnr": num(max(abs(r["sqnr_teorica_dB"] - r["sqnr_seno_dB"]) for r in fil), 2),
            "notch": num(c["hum_0dB_notch"]["snr_salida_dB"] - c["hum_0dB_notch"]["snr_entrada_dB"], 1),
            "rosa": num(c["pink_5dB_bandpass"]["snr_salida_dB"] - c["pink_5dB_bandpass"]["snr_entrada_dB"], 1),
            "capacidad": num(t["capacidad"]["C_8kHz_20dB_bps"] / 1000, 2),
        }

    def evidencia(self, cual):
        """Evidencia de cada hipótesis, escrita solo con lo que midieron los experimentos."""
        h, k = self.hechos(), self.cifras_clave()
        if cual == "H1":
            if "e1" not in h:
                return "Ninguna con voz todavía"
            alto, bajo = h["e1_snr"]
            w, d = h["e1_extremos"], h["e1_extremos_der"]
            sube_w = sum(None not in w[r] and w[r][1] > w[r][0] for r in RAMAS_ES)
            sube_d = sum(None not in d[r] and d[r][1] > d[r][0] for r in RAMAS_ES)
            return (f"Sin mejora, la WER pasó de {pct(w['raw'][0])} a {num(alto, 0)} dB a {pct(w['raw'][1])} a "
                    f"{num(bajo, 0)} dB, y la DER de {pct(d['raw'][0])} a {pct(d['raw'][1])}. Entre esos extremos la "
                    f"WER sube en {sube_w} de 3 ramas y la DER en {sube_d} de 3")
        if cual == "H2":
            base = f"Control sintético: el notch quita 60 Hz pero deja los armónicos ({k['notch']} dB)"
            if not h.get("h2") or not h["h2"][2]:
                return base
            clas, dae, n = h["h2"]
            return (f"Con zumbido, la rama clásica tuvo menor WER que el autoencoder en {clas} de {n} SNR, y el "
                    f"autoencoder en {dae}. {base}")
        if cual == "H3":
            if not h.get("h3") or not h["h3"][1]:
                return "Ninguna con voz todavía"
            casos, total, ej = h["h3"]
            if not casos:
                return f"En los {total} casos de E1, ninguna rama subió a la vez la SNR de salida y la WER"
            r, ruido, s, snr0, snr1, w0, w1, _ = ej
            return (f"En {casos} de {total} casos de E1 una rama subió la SNR de salida y también la WER. Ejemplo: "
                    f"{RAMA_TEXTO[r]} con {RUIDOS_E1[ruido]} a {num(s, 0)} dB: SNR de {num(snr0, 1)} a "
                    f"{num(snr1, 1)} dB y WER de {pct(w0)} a {pct(w1)}")
        if cual == "H4":
            base = "Tasa verificada: los bits contados son fs·b"
            limpio = h.get("e3_limpio", {}).get("raw")
            if not limpio or None in limpio:
                return base
            return (f"{base}. Sin mejora y sin ruido, la WER fue de {pct(limpio[0])} a 256 kbit/s, {pct(limpio[1])} "
                    f"a 64 kbit/s y {pct(limpio[2])} a 16 kbit/s")
        g = h.get("dae_ganancia_snr")
        if not g:
            return "Datos listos: hablantes y ruido de prueba no vistos al entrenar"
        vistos = [f"{num(g[x], 1)} dB con {RUIDOS_E1[x]}" for x in ("white", "hum") if x in g]
        texto = ("En promedio sobre las SNR de E1, el autoencoder cambió la SNR de salida en " + self.lista_es(vistos)
                 + ", categorías vistas al entrenar")
        if "environment" in g:
            texto += f", y en {num(g['environment'], 1)} dB con el ruido impulsivo, no visto"
        return texto + ". E2 está pendiente"

    def analisis(self):
        k = self.cifras_clave()
        d = self.t["datos_smoke"]
        self.h("7. Análisis y discusión", salto=True)
        self.h("7.1 Interpretación de los resultados", 2)
        h = self.hechos()
        self.p("Los controles confirman que los bloques de señal cumplen la teoría: la mezcla fija la SNR pedida, "
               "los filtros tienen la respuesta esperada, la cuantización sigue 6,02 dB por bit y la tasa PCM se "
               "puede contar en bits. Esto da confianza en las entradas de los experimentos con voz"
               + (". Las mediciones de la sección 6.10 dan una primera respuesta a la pregunta de investigación, "
                  "con los límites del perfil smoke." if "e0" in h or "e1" in h
                  else ", pero no responde la pregunta de investigación."))
        if "e0" in h or "e1" in h:
            partes = []
            if "e0" in h:
                a = h["e0"]
                partes.append(f"con voz limpia (E0) la WER fue de {pct(a['raw']['wer'])} sin mejora, "
                              f"{pct(a['classical']['wer'])} con la rama clásica y {pct(a['dae']['wer'])} con el "
                              "autoencoder")
            if "e1" in h:
                t = h["e1_total"]
                partes.append(f"sumando las condiciones con ruido (E1) fue de {pct(t['raw'])}, "
                              f"{pct(t['classical'])} y {pct(t['dae'])}")
            texto = "En el perfil smoke, " + "; ".join(partes) + "."
            if "e1" in h and None not in h["e1_total"].values():
                t = h["e1_total"]
                bajan = [r for r in ("dae", "classical") if t[r] < t["raw"]]
                no_bajan = [r for r in ("dae", "classical") if r not in bajan]
                frases = []
                if bajan:
                    verbo = "redujo" if len(bajan) == 1 else "redujeron"
                    frases.append(f"{self.lista_es([RAMA_TEXTO[r] for r in bajan])} {verbo} la WER frente a la "
                                  "señal sin mejora")
                if no_bajan:
                    verbo = "no la redujo" if len(no_bajan) == 1 else "no la redujeron"
                    if not bajan:
                        verbo = verbo.replace("la redujo", "redujo la WER").replace("la redujeron", "redujeron la WER")
                        verbo += " frente a la señal sin mejora"
                    frases.append(f"{self.lista_es([RAMA_TEXTO[r] for r in no_bajan])} {verbo}")
                texto += " En el total de E1, " + " y ".join(frases) + "."
            texto += (" Con pocas conversaciones por condición y los mismos 2 hablantes de prueba, las diferencias "
                      "de pocos puntos pueden deberse al azar.")
            self.p(texto)
        self.p("Los datos reales añaden dos evidencias. El paquete speechlab/data se reescribió desde cero y "
               "reproduce los conteos del equipo original: el mismo número de enunciados, hablantes y archivos de "
               "ruido por partición. Además, la SNR pedida se cumple con voz real incluso cuando la ganancia común es menor "
               "que 1. Los conteos iguales indican, pero no prueban, que se eligieron los mismos enunciados: los "
               "manifiestos originales no están disponibles para compararlos uno a uno.")
        self.p("El caso del notch muestra un riesgo para la comparación de ramas. Un filtro elegido para el "
               f"fundamental de 60 Hz deja los armónicos y mejora solo {k['notch']} dB. El autoencoder podría "
               "aprender a quitar todos los armónicos, o podría borrar también componentes graves de la voz. Por "
               "eso la evaluación debe medir la WER y no solo la SNR.")
        self.p("También hay que separar dos ruidos distintos. La SNR acústica describe lo que oye el reconocedor. "
               "La SNR del enlace describe el medio digital y solo entra en la capacidad de Shannon. Un PCM que cabe "
               "en el enlace puede llevar voz muy ruidosa, y una voz limpia puede necesitar más tasa que la "
               f"disponible. La {self.nro('tab:hipotesis')} resume qué evidencia hay hoy para cada hipótesis.")
        self.tabla("Estado de las hipótesis del planteamiento.", ["Hipótesis", "Evidencia actual", "Prueba"], [
            ["H1. Con menos SNR suben la WER y la DER", self.evidencia("H1"), "E1"],
            ["H2. Un filtro clásico puede superar al autoencoder ante el zumbido", self.evidencia("H2"),
             "E1 con zumbido"],
            ["H3. Mejor SNR no garantiza menor WER ni menor DER", self.evidencia("H3"), "E1"],
            ["H4. Menos fs y b bajan la tasa y pueden dañar el reconocimiento", self.evidencia("H4"), "E3"],
            ["H5. Con hablantes y ruidos no vistos el desempeño cambia", self.evidencia("H5"), "E1 y E2"],
        ], [5.4, 7.4, 3.1], etiqueta="tab:hipotesis")

        self.h("7.2 Dificultades y cómo se superaron", 2)
        des = d["descargas"]
        voz = (des["train-clean-5.tar.gz"]["bytes"] + des["dev-clean-2.tar.gz"]["bytes"]) / 1e6
        self.p(f"La {self.nro('tab:dificultades')} resume los problemas que aparecieron al preparar esta versión y "
               "la solución aplicada a cada uno.")
        self.tabla("Dificultades encontradas y solución aplicada.", ["Dificultad", "Efecto", "Cómo se superó"], [
            ["El paquete speechlab/data no estaba en Git: la regla data/ de .gitignore también excluía esa carpeta",
             "Ningún script de datos corría en un clon limpio",
             "Se reescribió desde los contratos de sus consumidores y la regla se ancló a /data/. Los conteos "
             "coinciden con el equipo original (decisión 14 de docs/DECISIONS.md)"],
            ["Poca memoria libre: entre 0,3 y 1,9 GB de 15,9 GB con el equipo en uso",
             "Compilar Kaldi competía con el trabajo diario",
             "Se detuvo la compilación. Kaldi y el entrenamiento pasaron a corridas sin uso del equipo, con 2 hilos "
             "y dos carriles en paralelo"],
            ["Espejos de descarga lentos: 0,07 y 0,5 MB/s", f"Horas para bajar {num(voz, 0)} MB de voz",
             "Descarga desde www.openslr.org a unos 1,15 MB/s; scripts.download_data verificó igual el MD5 "
             "publicado"],
            ["Disco de Windows lento desde WSL", "Preparación y compilación lentas en /mnt/c",
             "Clon nativo en el disco de WSL"],
            ["MUSAN pesa unos 11 GB", "Sin ruido ambiental real en smoke",
             "Ruido generado con semilla y declarado; la categoría impulsiva queda solo para prueba"],
            ["WSL se apaga cuando no hay ventanas abiertas", "Cortaría la corrida nocturna",
             "Dejar abierta una ventana de Ubuntu durante la corrida"],
            ["Solo 2 hablantes en la partición de prueba de smoke",
             "No se mide en prueba el conteo de 3 a 6 hablantes",
             "Se declara; el perfil final usará test-clean, con 40 hablantes"],
            ["Kaldi no compilaba con las cabeceras LAPACK 3.12 de Ubuntu 24.04", "Sin ASR después de la noche",
             "Copia de lapack.h con LAPACK_FORTRAN_STRLEN_END apagado, sin tocar Kaldi (decisión 15)"
             + ("; compiló en 43 min con 2 hilos" if "asr" in self.t.get("modelos", {}) else "")],
            ["La receta del ASR no encontraba fstcompile ni arpa2fst", "El entrenamiento del ASR se detuvo a los 20 s",
             "path.sh con tools/openfst/bin, como la receta original, y lmbin en la compilación"],
            ["El benchmark escribía sus resultados solo al final", "Una corrida detenida no dejaba cifras",
             "Cada fila se guarda al terminar; scripts/rebuild_report.py arma el reporte de una corrida parcial"],
            ["Límite fijo de 180 s para decodificar una grabación", "Un audio largo o ruidoso podía fallar con "
                                                                  "PROCESS_TIMEOUT",
             "180 s más 4 s por segundo de audio"
             + ("; el audio de 290 s terminó" if (self.t.get("audio_largo") or {}).get("estado") == "completed"
                else "")],
        ], [5.4, 4.3, 6.2], etiqueta="tab:dificultades")

        self.h("7.3 Limitaciones", 2)
        e0, e1, e3 = self.exp("E0"), self.exp("E1"), self.exp("E3")
        if not self.t.get("modelos"):
            primera = ["Todavía no hay modelos entrenados, así que no hay WER, DER, cpWER ni RTF."]
        elif not (e0 or e1 or e3):
            primera = ["Los modelos están entrenados, pero faltan las corridas del benchmark."]
        else:
            partes = ([f"{e0['grabaciones']} conversaciones en E0"] if e0 else []) + \
                     [f"{e['grabaciones']} por condición en {x}" for x, e in (("E1", e1), ("E3", e3)) if e]
            primera = [f"Los resultados con voz son del perfil smoke: {self.lista_es(partes)}, todas con los mismos 2 "
                       "hablantes de prueba. Con tan pocos datos, las diferencias pequeñas entre ramas no son "
                       "concluyentes.",
                       *(["E1 y E3 usan solo turnos predichos, así que no separan el error del ASR del de la "
                          "diarización."] if (e1 or e3) and not any(
                           a["referencia"] for e in (e1, e3) if e for a in e["agregado"]) else []),
                       "Los modelos se entrenaron con pocos datos, unas 5 h de voz para el ASR y como máximo 1 h "
                       "para el autoencoder, y solo con CPU."]
        if e0 or e1 or e3:
            primera.append("Los tiempos (RTF) se midieron con dos corridas a la vez en la misma CPU, así que no son el "
                           "costo de una rama sola.")
        self.lista(primera + [
            "Los controles de DSP usan una señal sintética que no es voz.",
            f"Las figuras y los controles se generaron en Windows con Python {self.t['entorno']['python']}, distinto "
            "del entorno fijado; las pruebas del código sí se corrieron en el entorno fijado.",
            "El ruido es generado, no ambiental, y la partición de prueba de smoke tiene solo 2 hablantes.",
            "speechlab/data es una reescritura validada con pruebas y conteos, no la versión original.",
        ])

    # ---------------------------------------------------------- 8
    def conclusiones_voz(self, k):
        """Conclusiones de los objetivos 2 a 4 con lo que midieron los experimentos."""
        h = self.hechos()
        e0, e1, e3 = self.exp("E0"), self.exp("E1"), self.exp("E3")
        if e0:
            otros = [f"{e['grabaciones']} por condición en {x}" for x, e in (("E1", e1), ("E3", e3)) if e]
            o2 = (f"Objetivo 2, cumplido. Las tres ramas procesaron la misma entrada por condición: {e0['grabaciones']} "
                  "conversaciones de prueba en E0" + (", " + self.lista_es(otros) if otros else "")
                  + ", con 2 hablantes no vistos y sin fugas entre particiones.")
        else:
            o2 = ("Objetivo 2, condición de datos cumplida. Hay 10 conversaciones de prueba con 2 hablantes no vistos "
                  "y la auditoría no encontró fugas entre particiones. Falta pasar esas conversaciones por las tres "
                  "ramas.")
        hechos = [x for x in ("E0", "E1", "E3") if self.exp(x)]
        if hechos:
            alcance = "cumplido en el perfil smoke" if len(hechos) == 3 else "parcial"
            o3 = (f"Objetivo 3, {alcance}. WER, DER, error de conteo y RTF se midieron en {self.lista_es(hechos)}, y "
                  "la cpWER por grabación en cada corrida. Los numeradores, denominadores y la configuración quedan en "
                  "results/ (Anexo C).")
        else:
            o3 = ("Objetivo 3, pendiente. El código de WER, cpWER y DER pasa sus pruebas, pero todavía no hay "
                  "corridas con los modelos.")
        sintetico = (f"En el control sintético, el notch de 60 Hz mejora solo {k['notch']} dB porque deja los "
                     f"armónicos del zumbido, y el pasa-banda gana {k['rosa']} dB con ruido rosa.")
        casos = h.get("obj4", {})
        if len(casos) == len(RAMAS_ES):
            partes = []
            for r, (mejor, peor) in casos.items():
                partes.append(f"{RAMA_TEXTO[r]}, mejor caso con {RUIDOS_E1[mejor[1]]} a "
                              f"{num(mejor[2], 0)} dB (WER de {pct(mejor[3])} frente a {pct(mejor[4])} de las otras dos) "
                              f"y peor caso con {RUIDOS_E1[peor[1]]} a {num(peor[2], 0)} dB ({pct(peor[3])} frente a "
                              f"{pct(peor[4])})")
            o4 = "Objetivo 4, cumplido en E1: " + "; ".join(partes) + ". " + sintetico
        else:
            o4 = ("Objetivo 4, parcial. " + sintetico + " Faltan los casos del autoencoder y de la señal sin mejora.")
        return [o2, o3, o4]

    def conclusiones(self):
        k = self.cifras_clave()
        self.h("8. Conclusiones y recomendaciones")
        self.h("8.1 Respuesta a los objetivos", 2)
        self.lista([
            f"Objetivo 1, cumplido con señales sintéticas y con voz real. La SNR realizada difiere de la objetivo a "
            f"lo sumo {k['error_sint']} dB en {k['pares']} pares sintéticos y {k['error_conv']} dB en 30 "
            f"conversaciones, frente a la meta de 0,01 dB. La SQNR medida queda a {k['sqnr']} dB de la fórmula "
            "(meta: 1 dB) y los bits contados son exactamente fs·b.",
            *self.conclusiones_voz(k),
        ], numerada=True)
        h = self.hechos()
        respuesta = ("La pregunta de investigación sigue abierta: responderla exige la WER y la DER de las tres "
                     "ramas.")
        if "e1" in h and None not in h["e1_total"].values():
            t = h["e1_total"]
            comparacion = "menor" if t["dae"] < t["classical"] else "mayor" if t["dae"] > t["classical"] else "igual"
            respuesta = (f"En el perfil smoke, el autoencoder tuvo una WER total "
                         f"{comparacion} que la del filtrado clásico en E1 ({pct(t['dae'])} frente a "
                         f"{pct(t['classical'])}, con {pct(t['raw'])} en la rama sin mejora)")
            rtf = (self.exp("E1") or {}).get("rtf_ramas", {})
            if all(rtf.get(r) is not None for r in RAMAS_ES):
                respuesta += (f". En E1, los RTF medios fueron {dec(rtf['raw'], 2)} sin mejora, "
                              f"{dec(rtf['classical'], 2)} con el filtro clásico y {dec(rtf['dae'], 2)} con el "
                              "autoencoder. E1 y E3 se ejecutaron en paralelo")
            respuesta += ". El resultado corresponde al perfil smoke, con 2 hablantes de prueba."
        self.p("Además, el cálculo de E5 muestra que un PCM de 256 kbit/s no cabe en un enlace ideal de 8 kHz y "
               f"20 dB, cuya capacidad es {k['capacidad']} kbit/s. " + respuesta)
        self.h("8.2 Recomendaciones y trabajo futuro", 2)
        agr = self.t.get("modelos", {}).get("agrupamiento")
        e1 = self.exp("E1")
        self.lista([
            *([] if self.exp("E0") else ["Completar las corridas: compilar Kaldi, entrenar el ASR, validar los "
                                         "modelos y correr E0, E1 y E3."]),
            *([f"Ampliar la rejilla del umbral τ por encima de {num(agr['umbral'], 2)}, donde quedó el mejor valor."]
              if agr and agr["umbral"] >= max(x[0] for x in agr["rejilla"]) - 1e-9 else []),
            *([f"Correr E1 y E3 con las 10 conversaciones, no solo {e1['grabaciones']}, y también con turnos de "
               "referencia."] if e1 and e1["grabaciones"] < 10 else []),
            "Ajustar λ, pᵢₙₛ y el umbral τ con desarrollo y congelarlos antes de evaluar prueba.",
            "Usar MUSAN para el ruido ambiental y el perfil final con test-clean, que tiene 40 hablantes, para "
            "medir el conteo de hablantes en prueba.",
            "Entrenar con GPU o con más pasos, para que la calidad de los modelos no domine la comparación de "
            "ramas.",
            "Correr E2 (generalización), E4 (distorsión LTI), E6 (reuniones AMI) y E8 (solapamiento y turnos "
            "cortos).",
            "Codificar los índices PCM con Huffman, como en el Taller 5, y comparar la longitud media con H(Q).",
            "Probar códigos de canal, Hamming y convolucional con Viterbi, en un canal binario simétrico: es el "
            "experimento opcional E7 de la especificación.",
            "Comparar los manifiestos del paquete speechlab/data reescrito con los de la versión original, si esa "
            "copia aparece.",
        ])

    # ---------------------------------------------------------- 9-10
    def cierre(self):
        k = self.cifras_clave()
        self.h("9. Cierre y preguntas", salto=True)
        self.p("Agradecemos al profesor Oswaldo Rojas Camacho por la orientación en la asignatura y por la "
               "estructura propuesta para este informe. También a los autores de LibriSpeech, Kaldi, SciPy y "
               "PyTorch, cuyos datos y programas abiertos permiten repetir este trabajo.")
        self.tabla("Contacto de los autores.", ["Autor", "Correo institucional"],
                   [list(autor) for autor in AUTORES], [8.0, 7.9], etiqueta="tab:contacto")
        par = self.p("El código, la configuración y este informe están en el repositorio ", izquierda=True)
        enlace(par, "github.com/JuanDiegoMT/NoiseASR", url="https://github.com/JuanDiegoMT/NoiseASR")
        par.add_run(". El README explica cómo instalar el entorno, preparar los datos y repetir cada cifra.")
        self.h("9.1 Preguntas previstas del jurado", 2)
        self.p(f"La {self.nro('tab:preguntas')} reúne las preguntas que esperamos y una respuesta breve con la "
               "sección donde se amplía.")
        self.tabla("Preguntas previstas y respuesta breve.", ["Pregunta", "Respuesta breve"], [
            ["¿Por qué no basta con medir la SNR de salida?",
             "Una SNR mejor no garantiza menos errores de palabras: un filtro o la red pueden borrar rasgos de la "
             "voz (hipótesis H3, sección 2)."],
            [f"¿Por qué el notch mejora solo {k['notch']} dB?",
             "Quita el armónico de 60 Hz, que lleva el 68 % de la potencia del zumbido; los otros cuatro "
             "armónicos quedan (sección 6.6)."],
            ["¿Qué aporta Shannon si no predice la WER?",
             f"Dice si una tasa PCM cabe en el enlace, R ≤ C: 256 kbit/s no caben en {k['capacidad']} kbit/s "
             "con 8 kHz y 20 dB (sección 6.8)."],
            ["¿Por qué Kaldi no usa Adam?",
             "El GMM-HMM se entrena por re-estimación estadística con alineamiento de Viterbi. Adam entrena las "
             "redes: el autoencoder y el modelo de hablante (secciones 4.7 a 4.9)."],
            ["¿Cómo se evita la fuga de datos?",
             "La prueba aparta hablantes completos, y una auditoría revisa hash, enunciado, hablante y grabación "
             "y se detiene ante cualquier repetición (sección 6.3)."],
            ["¿Por qué ruido generado y no MUSAN?",
             "MUSAN pesa unos 11 GB. El ruido generado se declara como tal y la categoría impulsiva se reserva "
             "para prueba (sección 5.5)."],
            *self.preguntas_voz(),
        ], [5.6, 10.3], etiqueta="tab:preguntas")

    def preguntas_voz(self):
        h = self.hechos()
        if "e1" not in h or None in h["e1_total"].values():
            return [["¿Qué pasa si los modelos no terminan de entrenar?",
                     "El informe declara el alcance demostrado y deja las celdas sin cifra; no se inventan métricas "
                     "(sección 6.10)."]]
        t = h["e1_total"]
        filas = [["¿Sirve el autoencoder?",
                  f"En el total de E1 su WER fue de {pct(t['dae'])}, frente a {pct(t['raw'])} sin mejora y "
                  f"{pct(t['classical'])} con filtro clásico (sección 6.10). Con 2 hablantes de prueba, falta "
                  "confirmarlo en el perfil final."]]
        asr = self.t.get("modelos", {}).get("asr", {}).get("defecto_dev")
        if "e0" in h and h["e0"]["raw"]["wer"] is not None and h["e0"]["raw"]["wer"] > 0.3 and asr:
            filas.append(["¿Por qué la WER es alta incluso con voz limpia?",
                          f"El ASR se entrenó con unas 5 h de voz leída y un trigrama podado. Por enunciado, en "
                          f"desarrollo, ya tenía {pct(asr['wer'])} de WER (sección 6.9); en las conversaciones se "
                          "suman la detección de voz y la diarización."])
        filas.append(["¿Qué pasa si una corrida no termina?",
                      "Cada fila se guarda al terminar y scripts/rebuild_report.py arma un reporte marcado como "
                      "parcial; no se inventan métricas (sección 7.2)."])
        return filas

    def bibliografia(self):
        self.h("10. Bibliografía", salto=True)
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
        self.p("El entorno del proyecto es Ubuntu o WSL2 con Python 3.11. En WSL conviene clonar en el disco de "
               "Linux y no en /mnt/c, que es lento. El README del repositorio tiene la guía completa. Orden mínimo "
               "para el perfil smoke con ruido generado, como se preparó este informe:")
        self.codigo(["git clone https://github.com/JuanDiegoMT/NoiseASR.git", "cd NoiseASR",
                     "python3.11 -m venv .venv && source .venv/bin/activate",
                     "python -m pip install -r requirements.lock", "python -m pip install --no-deps -e .",
                     "python -m scripts.health", "bash scripts/setup_kaldi.sh",
                     "python -m scripts.download_data --profile smoke --datasets librispeech lm",
                     "python -m scripts.prepare_data --profile smoke --noise-source generated",
                     "python -m scripts.generate_conversations --profile smoke",
                     "python -m pytest -q -m \"not integration\"",
                     "bash scripts/train_asr.sh --profile smoke --jobs 2",
                     "python -m speechlab.training.train_dae --config configs/smoke.yaml --device auto",
                     "python -m speechlab.training.train_speaker --config configs/smoke.yaml --device auto",
                     "python -m scripts.tune_diarization --config configs/smoke.yaml",
                     "python -m scripts.validate_models --profile smoke",
                     "python -m pytest -q -m integration",
                     "python -m speechlab.evaluation.benchmark --config configs/smoke.yaml \\",
                     "    --experiments E0 --limit 1",
                     "python -m speechlab.evaluation.benchmark --config configs/smoke.yaml \\",
                     "    --experiments E0 E5",
                     "python -m speechlab.evaluation.benchmark --config configs/smoke.yaml \\",
                     f"    --experiments E1{self.limite('E1')} --turns predicted",
                     "python -m speechlab.evaluation.benchmark --config configs/smoke.yaml \\",
                     f"    --experiments E3{self.limite('E3')} --turns predicted"])
        self.p("Los pasos de entrenamiento y los experimentos tardan horas en CPU"
               + (f"; en esta versión {self.carriles()}, en dos carriles con un hilo cada uno"
                  if self.exp("E1") and self.exp("E0") else "") + ". Si una corrida se detiene, "
               "python -m scripts.rebuild_report results/<corrida> arma su reporte con las filas guardadas. Para "
               "regenerar las figuras y este documento, en Windows con Word, se indica la carpeta data/ del clon que "
               "preparó los datos y su commit; artifacts/, results/ y logs/ se leen del mismo clon:", izquierda=True)
        self.codigo(["python docs/informe/generar_figuras_preinforme.py `",
                     "    --datos <carpeta data/ del clon> --commit-datos <commit>",
                     "python docs/informe/generar_preinforme.py --sobrescribir",
                     "powershell -File docs/informe/revisar_word.ps1 -Pdf"])
        self.p(f"Los datos históricos se prepararon en el clon WSL con el commit "
               f"{self.t['datos_smoke']['commit']}. La tabla de la aplicación se consulta en trazabilidad_extra.json. "
               "Regenerar esa tabla a partir de una corrida requiere un registro logs/prueba_api_*.json sin fallas. "
               "El historial identifica el registro y la prueba HTTP que lo produjo (docs/VERIFICATION.md).")

        self.h("Anexo B. Mapa del código")
        self.tabla("Carpetas principales del repositorio.", ["Carpeta", "Contenido"], [
            ["app/", "API FastAPI, cola SQLite y página local de grabación"],
            ["speechlab/audio/", "E/S, ruido, filtros, STFT, PCM, información y canal"],
            ["speechlab/models/", "Autoencoder, TDNN de hablante, VAD y adaptador Kaldi"],
            ["speechlab/inference/", "Diarización y tubería de tres ramas"],
            ["speechlab/training/", "Entrenamiento con Adam del autoencoder y del modelo de hablante"],
            ["speechlab/evaluation/", "Métricas, benchmark y reportes"],
            ["speechlab/data/", "Manifiestos, LibriSpeech, ruido, conversaciones y AMI (reescrito el 29 de "
                                "noviembre)"],
            ["scripts/", "Descarga, preparación, Kaldi, validación y demostración"],
            ["configs/", "Perfiles smoke y final en YAML"],
            ["experiments/algorithms/", "GMM y Viterbi didácticos"],
            ["tests/", "Pruebas unitarias y de integración"],
            ["docs/", "Estado, verificación, decisiones, plan por fases, datos y este informe"],
        ], [5.0, 10.9], etiqueta="tab:codigo")

        self.h("Anexo C. Trazabilidad de las cifras")
        e = self.t["entorno"]
        self.tabla("Origen de las cifras de la sección 6.", ["Cifra", "Fuente", "Clave"], [
            ["Pruebas del software", "pytest, ruff y scripts.health en WSL", "pruebas.json"],
            ["Particiones, auditoría y descargas", "Manifiestos smoke, audit.json y download_manifest.json",
             "datos_smoke"],
            ["Conversaciones y figura de prueba", "conversations_*.jsonl y sus WAV",
             "datos_smoke.conversaciones y conversacion_figura"],
            ["SNR realizada", "noise.mix_noise", "stft_y_snr"],
            ["Espectros de ruido", "noise.generate_noise", "ruidos"],
            ["Ganancias de filtros", "filters.filter_sos", "filtros"],
            ["SNR de salida", "filters.apply_classical", "stft_y_snr.casos"],
            ["SQNR, bits, entropía", "pcm.quantize, pcm.serialize, information.entropy", "pcm"],
            ["Capacidad", "information.capacity", "capacidad"],
            *([["Entrenamiento de los modelos", "artifacts/smoke/*/history.csv, calibration.json y la puntuación "
                                                "de Kaldi en desarrollo", "modelos"]] if self.t.get("modelos") else []),
            *([["E0, E1 y E3", "results/<corrida>/aggregate.csv, per_recording.csv y failures.json",
                "experimentos"]] if self.t.get("experimentos") else []),
            *([["Audio largo", "logs/tarde_largo_290s.log y su result.json", "audio_largo"]]
              if self.t.get("audio_largo") else []),
        ], [4.2, 6.6, 5.1], etiqueta="tab:trazabilidad")
        corridas = [f"{x}: {e['run']}" + (" (parcial)" if e.get("parcial") else "")
                    for x, e in self.t.get("experimentos", {}).items()]
        if corridas:
            self.p("Corridas del benchmark usadas, en results/ del clon de WSL (fuera de Git): " + "; ".join(corridas)
                   + ".", izquierda=True)
        generado = self.t["generado"]
        self.p("Salvo pruebas.json, las claves son de docs/informe/trazabilidad.json. Ambos archivos están en Git. "
               f"La corrida de figuras fue el {fecha_es(generado)} a las {generado[11:16]}, sobre el commit "
               f"{e['commit']}, con Python {e['python']}, NumPy {e['numpy']}, SciPy {e['scipy']} y Matplotlib "
               f"{e['matplotlib']} en Windows. Los datos smoke se leyeron del clon de WSL, preparados con el commit "
               f"{self.t['datos_smoke']['commit']}. Las STFT de la {self.nro('fig:fig_07_conversacion_prueba')} "
               f"y de la {self.nro('fig:fig_04_stft_limpia_ruido_filtro')} usan scipy.signal.stft con los mismos "
               "parámetros de speechlab/audio/stft.py, porque PyTorch no está instalado en ese entorno.", izquierda=True)


PARTES = ("portada", "introduccion", "planteamiento", "objetivos", "marco", "metodologia", "resultados",
          "analisis", "conclusiones", "cierre", "bibliografia", "anexos")


def construir(traza, pruebas, etiquetas=None):
    informe = Informe(traza, pruebas, etiquetas)
    for parte in PARTES:
        getattr(informe, parte)()
    return informe


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--salida", type=Path, default=SALIDA)
    cli.add_argument("--sobrescribir", action="store_true")
    args = cli.parse_args()
    if args.salida.exists() and not args.sobrescribir:
        cli.error("El Word ya existe. Usar --sobrescribir para regenerarlo.")
    traza = json.loads((INFORME / "trazabilidad.json").read_text(encoding="utf-8"))
    if "datos_smoke" not in traza:
        cli.error("trazabilidad.json no tiene datos_smoke: correr antes generar_figuras_preinforme.py con --datos.")
    pruebas = json.loads((INFORME / "pruebas.json").read_text(encoding="utf-8"))
    # Dos pasadas: la primera numera figuras y tablas; la segunda escribe esos números en el texto.
    borrador = construir(traza, pruebas)
    informe = construir(traza, pruebas, borrador.vistas)
    if informe.faltantes or informe.vistas != borrador.vistas:
        raise SystemExit(f"Referencias cruzadas sin destino: {sorted(informe.faltantes)}")
    informe.doc.save(args.salida)
    print(f"{args.salida} {informe.num} referencias={len(informe.orden_citas)} etiquetas={len(informe.vistas)}")


if __name__ == "__main__":
    main()
