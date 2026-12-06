"""Diapositivas 16:9 de NoiseASR para la exposición del 7 de diciembre de 2026 (PPTX editable).

Once diapositivas, una por cada punto de la estructura del docente: portada, introducción,
problema, objetivos, marco teórico, metodología, resultados, análisis, conclusiones, cierre y
bibliografía. Mismo estilo que el póster V2 (estilo_unal.py). Cada cifra sale de
docs/informe/trazabilidad.json o de docs/informe/trazabilidad_extra.json; el programa se detiene
si una frase deja de cuadrar con los datos. Cada diapositiva trae notas para quien presenta.

Uso, desde la raíz del repositorio:
  python docs/informe/generar_diapositivas.py --pdf
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import generar_poster as gp  # noqa: E402
import estilo_unal as eu  # noqa: E402
from generar_preinforme import ASIGNATURA, AUTORES, ESCUDO, REFERENCIAS  # noqa: E402
from pptx import Presentation  # noqa: E402
from pptx.util import Mm  # noqa: E402

Par, caja = gp.Par, gp.caja
FIG = eu.RAIZ / "results" / "diapositivas" / "figuras"
SALIDA = eu.RAIZ / "docs" / "Presentacion_NoiseASR.pptx"
ANCHO, ALTO = 338.667, 190.5
M, ARRIBA, ABAJO = 16.0, 34.0, 176.0
UTIL = ANCHO - 2 * M
TOTAL = 11
BIBLIO = ["shannon", "kaldi", "vincent", "xvector", "librispeech", "lathi", "pyannote", "adam"]
CITA = {k: i for i, k in enumerate(BIBLIO, 1)}


def base(prs, numero, titulo, notas):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    eu.texto_simple(s, M, 10, UTIL, 16, titulo, 32, color=eu.VERDE_OSC, negrita=True)
    eu.rectangulo(s, M, 27, 34, 1.8, eu.VERDE)
    eu.rectangulo(s, 0, ALTO - 9, ANCHO, 9, eu.FONDO)
    eu.texto_simple(s, M, ALTO - 9, UTIL - 30, 9, f"NoiseASR   |   {ASIGNATURA}   |   Universidad Nacional de Colombia",
                    12, color=eu.SUAVE)
    eu.texto_simple(s, ANCHO - M - 30, ALTO - 9, 30, 9, f"{numero} / {TOTAL}", 12, color=eu.SUAVE)
    s.notes_slide.notes_text_frame.text = notas
    return s


def vinetas(s, x, y, w, frases, pt=20, despues=6, vineta="•"):
    pars = [Par(f if isinstance(f, list) else [(f, False)], pt=pt, vineta=vineta, despues=despues, inter=1.15)
            for f in frases]
    pars[-1].despues = 0
    return caja(s, x, y, w, pars)


def subtitulo(s, x, y, w, texto, pt=20):
    return caja(s, x, y, w, [Par([(texto, True)], pt=pt, inter=1.1, color=eu.VERDE_OSC)]) + 2


def imagen(s, ruta, x, y, w, h):
    s.shapes.add_picture(str(ruta), Mm(x), Mm(y), Mm(w), Mm(h))


def caja_destacada(s, x, y, w, pars, relleno=6):
    alto = sum(gp.contar_lineas(p.runs, p.pt, w - 2 * relleno - 1) * p.pt * p.inter * gp.MM_PT
               + (p.despues * gp.MM_PT if i < len(pars) - 1 else 0) for i, p in enumerate(pars))
    eu.rectangulo(s, x, y, w, alto + 2 * relleno, eu.FONDO_VERDE)
    eu.rectangulo(s, x, y, 4, alto + 2 * relleno, eu.VERDE)
    caja(s, x + relleno + 2, y + relleno, w - 2 * relleno - 2, pars)
    return alto + 2 * relleno


def casos_por_rama(c):
    """Por rama, una condición de E1 donde da el menor WER y otra donde da el mayor (objetivo 4)."""
    por_condicion = {}
    for a in c["e1"]:
        por_condicion.setdefault(a["condicion"], {})[a["rama"]] = a["wer"]
    casos = {}
    for rama in eu.RAMAS:
        gana = [k for k, v in por_condicion.items() if len(v) == 3 and v[rama] == min(v.values())]
        pierde = [k for k, v in por_condicion.items() if len(v) == 3 and v[rama] == max(v.values())]
        casos[rama] = (gana, pierde)
    return casos


def construir(traza, extra):
    c = gp.cifras(traza)
    mod, exp = traza["modelos"], traza["experimentos"]
    e0, tot = c["e0"], c["total_e1"]
    eu.estilo(16)
    prs = Presentation()
    prs.slide_width, prs.slide_height = Mm(ANCHO), Mm(ALTO)
    prs.core_properties.title = "NoiseASR: presentación del proyecto final"
    prs.core_properties.author = " y ".join(a for a, _ in AUTORES)
    prs.core_properties.language = "es-CO"

    # 1 ---- portada
    s = prs.slides.add_slide(prs.slide_layouts[6])
    alto_logo = 58.0
    imagen(s, ESCUDO, M + 4, 18, alto_logo * 590 / 757, alto_logo)
    x = M + 4 + alto_logo * 590 / 757 + 14
    caja(s, x, 22, ANCHO - M - x, [
        Par([("NoiseASR", True)], pt=60, inter=1.0, despues=4, color=eu.VERDE_OSC),
        Par([("Diarización y reconocimiento de voz en inglés con ruido", False)], pt=28, inter=1.1, despues=0)])
    eu.rectangulo(s, 0, 92, ANCHO, 13, eu.VERDE)
    banda = f"Proyecto final   |   {ASIGNATURA}"
    if gp.ancho_mm(banda, 20, True) > UTIL - 4:
        raise SystemExit("La franja de la portada no cabe en una línea")
    eu.texto_simple(s, M, 92, UTIL, 13, banda, 20, color=eu.BLANCO, negrita=True, centrado=True)
    caja(s, M + 4, 116, UTIL - 8, [
        Par([(" y ".join(a for a, _ in AUTORES), True)], pt=24, inter=1.15, despues=6),
        Par([("Asignatura 2025994, grupo 01, 2026-II. Docente: Oswaldo Rojas Camacho", False)], pt=20,
            inter=1.15, despues=2),
        Par([("Universidad Nacional de Colombia, Facultad de Ingeniería, Sede Bogotá", False)], pt=20, inter=1.15,
            despues=2),
        Par([("Bogotá D. C., 7 de diciembre de 2026", False)], pt=20, inter=1.15, despues=0, color=eu.SUAVE)])
    s.notes_slide.notes_text_frame.text = (
        "Presentarse. NoiseASR transcribe conversaciones en inglés, dice quién habla y mide cuánto lo daña el "
        "ruido. Es el proyecto final de Teoría de la Información.")

    # 2 ---- introducción y contexto
    s = base(prs, 2, "Introducción y contexto", (
        "Hoy muchas cosas pasan voz a texto. Lo que se ve a la derecha es audio real de la prueba: la misma frase "
        "limpia y con ruido blanco. El ruido tapa casi todo lo que no es voz fuerte."))
    w_txt = 150
    vinetas(s, M, ARRIBA + 4, w_txt, [
        "Asistentes de voz, subtítulos y actas de reuniones pasan voz a texto.",
        "La voz casi nunca llega limpia: hay ruido, el micrófono filtra y el audio se digitaliza con pocos bits.",
        "Con lo visto en la asignatura, el reconocedor es el receptor de un canal de comunicación.",
        "NoiseASR mide ese canal y prueba si limpiar la señal antes ayuda.",
    ], pt=22, despues=9)
    esp = extra["espectrograma"]
    w_fig, h_fig = UTIL - w_txt - 10, ABAJO - ARRIBA - 14
    imagen(s, eu.figura_espectrogramas(extra, FIG, w_fig, h_fig, base=16, variantes=("limpia", "ruido"), vertical=True),
           M + w_txt + 10, ARRIBA, w_fig, h_fig)
    eu.texto_simple(s, M + w_txt + 10, ARRIBA + h_fig + 1, w_fig, 8,
                    f"Grabación de prueba {esp['grabacion']}, primeros {eu.coma(esp['hasta_s'], 0)} s.", 14,
                    color=eu.SUAVE)

    # 3 ---- planteamiento del problema
    s = base(prs, 3, "Planteamiento del problema", (
        "La pregunta del proyecto. Separamos tres daños del canal; dos se midieron con experimentos (E1 y E3). "
        "El filtro del canal existe en el simulador pero no tuvo un experimento propio."))
    y = ARRIBA + 4
    y += caja_destacada(s, M, y, UTIL, [Par([(
        "¿Cuánto se dañan el texto y la cuenta de hablantes cuando la voz pasa por ruido, filtros y PCM de pocos "
        "bits? ¿Sirve limpiarla antes de reconocerla?", True)], pt=24, inter=1.15, color=eu.VERDE_OSC)]) + 8
    y += eu.tabla(s, M, y, [70, 130, UTIL - 200], [
        ["Daño", "En el canal", "Prueba"],
        ["Ruido acústico", "Blanco, zumbido de 60 Hz e impulsos; SNR de −10 a 30 dB", "E1"],
        ["Muestreo y PCM", "4, 8 y 16 kHz con 4, 8 y 16 bit", "E3"],
        ["Filtro del canal", "Respuesta al impulso h[n]", "En el simulador, sin prueba"],
    ], 18, 15, izquierda=(0, 1)) + 6
    caja(s, M, y, UTIL, [Par([("Además hablan dos personas: hay que saber quién dice cada parte (diarización).",
                               False)], pt=20, inter=1.15)])

    # 4 ---- objetivos
    s = base(prs, 4, "Objetivos", (
        "Un objetivo general y cuatro específicos. El estado de la derecha sale de las corridas del 30 de "
        "noviembre; el programa lo calcula, no lo escribimos a mano."))
    y = ARRIBA + 3
    y += caja_destacada(s, M, y, UTIL, [Par([
        ("General: ", True), ("evaluar el efecto del filtro clásico y del autoencoder sobre la diarización y el "
                              "reconocimiento de voz en inglés, con ruido y digitalización controlados.", False)],
        pt=20, inter=1.15, colores={0: eu.VERDE_OSC})]) + 6
    hechos = all(exp.get(k) for k in ("E0", "E1", "E3"))
    casos = casos_por_rama(c)
    obj4 = all(g and p for g, p in casos.values())
    estado = lambda ok: "Cumplido" if ok else "Parcial"  # noqa: E731
    eu.tabla(s, M, y, [14, UTIL - 14 - 60, 60], [
        ["", "Objetivo específico", "Estado"],
        ["1", "Modelar ruido y PCM y comprobar SNR, SQNR y tasa R = fs·b", estado("pcm" in traza)],
        ["2", f"Dar la misma entrada a las tres ramas en {c['e0_n']} conversaciones con hablantes nuevos",
         estado(c["e0_n"] == 10)],
        ["3", "Medir WER, DER, cpWER, conteo y RTF en E0, E1 y E3", estado(hechos)],
        ["4", "Hallar un caso favorable y uno desfavorable por rama", estado(obj4)],
    ], 17, 14.5, {(i, 2) for i in range(1, 5)}, izquierda=(1,))

    # 5 ---- marco teórico
    s = base(prs, 5, "Marco teórico", (
        "Las ecuaciones que usa el sistema. La capacidad de Shannon es un límite ideal del enlace; no dice "
        "cuántas palabras se entienden. WER y DER son las dos medidas de error."))
    w_eq, h_eq = 172, ABAJO - ARRIBA - 6
    imagen(s, eu.figura_ecuaciones(FIG, w_eq, h_eq, base=17), M, ARRIBA + 2, w_eq, h_eq)
    vinetas(s, M + w_eq + 10, ARRIBA + 4, UTIL - w_eq - 10, [
        f"Canal LTI con ruido aditivo y PCM uniforme [{CITA['lathi']}].",
        f"Shannon: límite ideal del enlace, no de lo que se entiende [{CITA['shannon']}].",
        f"DAE: red que aprende a quitar el ruido del espectrograma [{CITA['vincent']}].",
        f"Kaldi: modelos ocultos de Markov con mezclas gaussianas [{CITA['kaldi']}].",
        f"Hablantes: vectores de una red TDNN, como los x-vectors [{CITA['xvector']}].",
        f"WER y DER: palabras y tiempo con error [{CITA['pyannote']}].",
    ], pt=18, despues=5)

    # 6 ---- metodología
    s = base(prs, 6, "Metodología y desarrollo", (
        "El audio pasa por el canal simulado y por tres ramas. Todo lo demás es igual en las tres, así que la "
        "diferencia se debe a cómo se limpia la señal."))
    h_d = 70
    imagen(s, eu.figura_diagrama_horizontal(FIG, UTIL, h_d, base=15), M, ARRIBA + 1, UTIL, h_d)
    y = ARRIBA + h_d + 6
    wc = (UTIL - 20) / 3
    bloques = [
        ("Datos", [f"Mini LibriSpeech: {eu.coma(c['horas'])} h y {c['hablantes_train']} hablantes.",
                   "Prueba con 2 hablantes nuevos.", "Ruido generado, no MUSAN."]),
        ("Modelos", [f"Kaldi GMM-HMM, WER de desarrollo {eu.pct(c['wer_dev'])}.",
                     f"DAE con Adam [{CITA['adam']}], {c['dae_epocas']} épocas.",
                     f"TDNN, EER {eu.pct(c['eer'])}; τ = {eu.coma(c['tau'], 2)}."]),
        ("Pruebas", [f"E0: {c['e0_n']} conversaciones sin ruido.", "E1: 3 ruidos y 7 SNR.",
                     [("E3: 3 f", False), ("s", False, "sub"), (f" y 3 b; E1 y E3 con {c['e1_n']}.", False)]]),
    ]
    for k, (titulo, frases) in enumerate(bloques):
        xk = M + k * (wc + 10)
        dy = subtitulo(s, xk, y, wc, titulo)
        vinetas(s, xk, y + dy, wc, frases, pt=16, despues=3)

    # 7 ---- resultados o demostración
    s = base(prs, 7, "Resultados y demostración", (
        "Sin ruido gana raw en texto y el DAE en hablantes. La aplicación web hizo todo el camino con cuatro "
        "subidas. Abajo, E1: con zumbido y ruido blanco moderado la línea verde (DAE) queda debajo."))
    y = ARRIBA + 1
    w_e0 = 172
    dy = subtitulo(s, M, y, w_e0, f"Sin ruido (E0, {c['e0_n']} conversaciones)", pt=18)
    filas, negritas = eu.filas_e0(c, con_cpwer=True)
    eu.tabla(s, M, y + dy, [30, 28, 28, 30, 30, w_e0 - 146], filas, 16, 8.5, negritas, gp.ancho_mm)
    x_api = M + w_e0 + 12
    dy2 = subtitulo(s, x_api, y, UTIL - w_e0 - 12, "La aplicación web (1 conversación)", pt=18)
    eu.tabla(s, x_api, y + dy2, [36, 26, 30, UTIL - w_e0 - 12 - 92], eu.filas_api(extra), 16, 7.2, (), gp.ancho_mm)
    y_e1 = y + dy + 4 * 8.5 + 6
    dy = subtitulo(s, M, y_e1, UTIL, f"Con ruido (E1, {c['e1_n']} conversaciones)", pt=18)
    h_e1 = ABAJO - (y_e1 + dy)
    imagen(s, eu.figura_e1(c, FIG, UTIL, h_e1, base=15), M, y_e1 + dy, UTIL, h_e1)

    # 8 ---- análisis y discusión
    s = base(prs, 8, "Análisis y discusión", (
        "A igual tasa de bits importa cómo se reparte entre muestreo y bits. Luego, lo que aprendimos de E0 y "
        "E1, y los problemas que tuvimos y cómo los resolvimos."))
    w_f = 150
    dy = subtitulo(s, M, ARRIBA + 1, w_f, "Cuantización PCM (E3, sin ruido, raw)", pt=18)
    h_f = 96
    imagen(s, eu.figura_e3(c, FIG, w_f, h_f, base=15), M, ARRIBA + 1 + dy, w_f, h_f)
    r64 = c["r64"]
    assert r64[8000] < r64[4000] and r64[8000] < r64[16000]
    caja(s, M, ARRIBA + 1 + dy + h_f + 2, w_f, [Par([(
        f"A 64 kbit/s gana 8 kHz con 8 bit ({eu.pct(r64[8000])}). Con 4 bit nunca baja de {eu.pct(c['b4_min'])}.",
        False)], pt=16, inter=1.12)])
    x_d, w_d = M + w_f + 12, UTIL - w_f - 12
    conteo_classical = exp["E0"]["conteo"]["classical"]
    assert all(k.endswith("|1") for k in conteo_classical), "La frase dice que classical siempre contó 1 hablante"
    it = c["impulsivo_total"]
    assert it["dae"] >= it["raw"]
    y = ARRIBA + 1
    y += subtitulo(s, x_d, y, w_d, "Lectura", pt=18)
    y += vinetas(s, x_d, y, w_d, [
        "El DAE gana con ruidos que vio al entrenar: zumbido y ruido blanco.",
        "Con el ruido impulsivo nuevo no ayuda: le faltó variedad de ruido.",
        f"classical contó un solo hablante en las {sum(conteo_classical.values())} conversaciones de E0.",
    ], pt=16, despues=3) + 4
    y += subtitulo(s, x_d, y, w_d, "Dificultades y cómo las resolvimos", pt=18)
    eu.tabla(s, x_d, y, [w_d * 0.47, w_d * 0.53], [
        ["Problema", "Solución"],
        ["Kaldi no compilaba con LAPACK 3.12", "Copia de lapack.h sin el ajuste que fallaba"],
        ["La carpeta speechlab/data no estaba en Git", "Reescrita, con sus pruebas"],
        ["MUSAN pesa 11 GB", "Ruido generado; impulsivo solo en prueba"],
        ["Poco tiempo de CPU", "Perfil smoke; E1 y E3 de noche, en dos carriles"],
    ], 14, 12.5, izquierda=(0, 1))

    # 9 ---- conclusiones y recomendaciones
    s = base(prs, 9, "Conclusiones y recomendaciones", (
        "Cada conclusión responde a un objetivo. Las mejoras son lo que haríamos con más tiempo de cómputo; "
        "la primera ya está medida en desarrollo."))
    w_c = 160
    dy = subtitulo(s, M, ARRIBA + 1, w_c, "Respuesta a los objetivos", pt=18)
    n_dae = round(e0["dae"]["conteo_exacto"] * c["e0_n"])
    vinetas(s, M, ARRIBA + 1 + dy, w_c, [
        "El canal simulado cumple: SNR, SQNR y tasa R medidas como dice la teoría.",
        f"Las tres ramas recibieron la misma entrada en {c['e0_n']} conversaciones nuevas.",
        f"Sin ruido gana raw en texto ({eu.pct(e0['raw']['wer'])}); el DAE cuenta bien {n_dae} de {c['e0_n']}.",
        f"Con ruido gana el DAE: WER de todo E1 {eu.pct(tot['dae'])} frente a {eu.pct(tot['raw'])} de raw.",
    ], pt=17, despues=5, vineta="1.")
    mejor = mod["asr"]["mejor_dev"]
    assert mejor["wer"] < c["wer_dev"]
    rejilla = [u for u, *_ in mod["agrupamiento"]["rejilla"]]
    assert c["tau"] == max(rejilla), "La frase dice que τ quedó en el borde de la rejilla"
    assert traza["datos_smoke"]["particiones"]["test"]["hablantes"] == 2, "La frase dice que la prueba tiene 2 hablantes"
    x_m = M + w_c + 12
    dy = subtitulo(s, x_m, ARRIBA + 1, UTIL - w_c - 12, "Mejoras futuras", pt=18)
    vinetas(s, x_m, ARRIBA + 1 + dy, UTIL - w_c - 12, [
        f"Peso del modelo de lenguaje {mejor['peso_lm']}: WER de desarrollo de {eu.pct(c['wer_dev'])} a "
        f"{eu.pct(mejor['wer'])} (ya medido).",
        (f"E1 y E3 con las {c['e0_n']} conversaciones, para intervalos más estrechos." if c["e1_n"] < c["e0_n"]
         else f"Más conversaciones de prueba: hoy son {c['e0_n']}, con solo 2 hablantes."),
        "DAE con ruido real (MUSAN) y más horas de voz.",
        f"Umbrales de agrupamiento mayores que {eu.coma(c['tau'], 2)}, el borde de la rejilla.",
        "Una versión en español.",
    ], pt=17, despues=5)

    # 10 ---- cierre y preguntas
    s = base(prs, 10, "Cierre y preguntas", "Agradecer y abrir la ronda de preguntas. El QR lleva al repositorio.")
    caja(s, M, ARRIBA + 14, 200, [
        Par([("Gracias", True)], pt=54, inter=1.0, despues=6, color=eu.VERDE_OSC),
        Par([("¿Preguntas?", False)], pt=36, inter=1.1, despues=14),
        Par([("Agradecemos al profesor Oswaldo Rojas Camacho por su guía en la asignatura.", False)], pt=18,
            inter=1.15, despues=10, color=eu.SUAVE),
        Par([("github.com/JuanDiegoMT/NoiseASR", True)], pt=20, inter=1.15, despues=3, color=eu.VERDE_OSC)]
        + [Par([(f"{nombre}: {correo}", False)], pt=18, inter=1.15, despues=2) for nombre, correo in AUTORES])
    lado = 62
    imagen(s, gp.figura_qr(), ANCHO - M - lado - 10, ARRIBA + 18, lado, lado)
    eu.texto_simple(s, ANCHO - M - lado - 20, ARRIBA + 20 + lado, lado + 20, 8, "Código, datos e informe", 14,
                    color=eu.SUAVE, centrado=True)

    # 11 ---- bibliografía
    s = base(prs, 11, "Bibliografía", "Referencias en formato IEEE, en el orden en que se citan.")
    caja(s, M, ARRIBA + 2, UTIL, [Par([(f"[{i}] {REFERENCIAS[k][0]}", False)], pt=14, inter=1.12, despues=4)
                                  for i, k in enumerate(BIBLIO, 1)])
    return prs


def revisar_alturas(prs):
    """Ningún cuadro de texto, tabla o imagen puede pasar el borde inferior del área útil."""
    fallas = []
    for n, s in enumerate(prs.slides, 1):
        for forma in s.shapes:
            fondo = (forma.top + forma.height) / Mm(1)
            if fondo > ALTO - 9 + 0.5 and forma.top / Mm(1) < ALTO - 9:
                fallas.append(f"diapositiva {n}: «{forma.name}» llega a {fondo:.0f} mm")
    if fallas:
        raise SystemExit("No cabe:\n  - " + "\n  - ".join(fallas))


def main():
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument("--salida", type=Path, default=SALIDA)
    cli.add_argument("--clon", default=None, help="raíz del clon de WSL con results/ y logs/")
    cli.add_argument("--pdf", action="store_true", help="exporta el PDF con PowerPoint y lo revisa")
    args = cli.parse_args()
    traza = json.loads(gp.TRAZA.read_text(encoding="utf-8"))
    extra = eu.datos_extra(traza, args.clon)
    if "prueba_api" not in extra or extra["prueba_api"]["fallas"]:
        raise SystemExit("Falta un registro de prueba_api.py sin fallas")
    prs = construir(traza, extra)
    revisar_alturas(prs)
    args.salida = args.salida.resolve()
    prs.save(args.salida)
    print(f"Diapositivas en {args.salida}")
    if args.pdf:
        from revisar_pdf import revisar

        pdf = args.salida.with_suffix(".pdf")
        r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                            str(AQUI / "exportar_pdf.ps1"), "-Archivo", str(args.salida), "-Salida", str(pdf)],
                           capture_output=True, text=True, timeout=600)
        print(r.stdout.strip())
        if r.returncode != 0 or not pdf.exists():
            raise SystemExit(f"PowerPoint no exportó el PDF:\n{r.stderr}")
        fallas = revisar(pdf, 150, 12, ANCHO / 10, ALTO / 10)
        if fallas:
            raise SystemExit("El PDF no cumple:\n  - " + "\n  - ".join(fallas))
        print(f"PDF listo: {pdf}")


if __name__ == "__main__":
    main()
