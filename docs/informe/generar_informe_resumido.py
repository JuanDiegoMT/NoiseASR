"""Versión resumida del informe final de NoiseASR, para imprimir (unas 16 páginas en vez de 57).

Conserva la estructura del docente (introducción, problema, objetivos, marco teórico, metodología,
resultados, análisis, conclusiones, cierre y bibliografía) y las mismas cifras que el informe completo:
reutiliza la clase Informe de generar_preinforme.py y lee los mismos archivos, trazabilidad.json,
trazabilidad_extra.json y pruebas.json. Deja fuera los anexos, las tablas largas (E1 condición por
condición, E3 completa), los controles sintéticos de DSP y la explicación detallada de cada bloque, que
siguen en el informe completo. El programa se detiene si una frase deja de cuadrar con los datos.

Uso, desde la raíz del repositorio (después de generar_figuras_preinforme.py):
  python docs/informe/generar_informe_resumido.py --sobrescribir
  powershell -File docs/informe/revisar_word.ps1 -Documento docs/Informe_Resumido_NoiseASR.docx -Pdf
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
from generar_preinforme import (  # noqa: E402
    ASIGNATURA, AUTORES, ESCUDO, FECHA_ENTREGA, FECHA_ESTADO, INFORME, RAIZ, RAMA_TEXTO, RAMAS_ES, REFERENCIAS,
    RUIDOS, RUIDOS_E1, TITULO, Informe, absv, bajo, campo, corch, dec, enlace, fecha_corrida, fecha_es, frac, gorro, i, ln,
    log, n, num, o, paren, pct, row, sub, suma, sup, tx, xn,
)

SALIDA = RAIZ / "docs" / "Informe_Resumido_NoiseASR.docx"
PARTES = ["portada", "resumen", "introduccion", "planteamiento", "objetivos", "marco", "metodologia", "resultados",
          "analisis", "conclusiones", "cierre", "bibliografia"]


class InformeResumido(Informe):
    """Mismo formato y mismos datos que el informe completo, con menos texto."""

    # ---------------------------------------------------------- portada y resumen
    def portada(self):
        p = self.p(estilo_nombre="Portada")
        p.paragraph_format.space_before = Pt(6)
        p.add_run().add_picture(str(ESCUDO), height=Cm(3.0))
        filas = [("Proyecto final", "Title", 24), (TITULO, "Title", 3),
                 ("Informe final, versión resumida para impresión", "Title", 12)]
        for nombre, correo in AUTORES:
            filas += [(nombre, "Portada", 24 if nombre == AUTORES[0][0] else 8), (correo, "Portada", 0)]
        filas += [(ASIGNATURA, "Portada", 24), ("Asignatura 2025994 · Grupo 01 · 2026-II", "Portada", 0),
                  ("Docente Oswaldo Rojas Camacho", "Portada", 12),
                  ("Universidad Nacional de Colombia", "Portada", 24),
                  ("Facultad de Ingeniería · Sede Bogotá", "Portada", 0),
                  (f"Bogotá D. C., {FECHA_ENTREGA}", "Portada", 12),
                  (f"Resumen del informe completo del {FECHA_ESTADO}, con las mismas cifras", "Portada", 0)]
        for texto, estilo_nombre, espacio in filas:
            par = self.p(texto, estilo_nombre)
            par.alignment = WD_ALIGN_PARAGRAPH.CENTER
            par.paragraph_format.space_before = Pt(espacio)
            par.paragraph_format.space_after = Pt(4)
        par = self.p("Contenido", "Contenido título")
        par.paragraph_format.page_break_before = True
        campo(self.p(), 'TOC \\o "1-1" \\h \\z', "Actualizar tabla de contenido en Word")

    def resumen(self):
        h = self.hechos()
        e0, tot = h["e0"], h["e1_total"]
        n_e0, n_e1 = self.exp("E0")["grabaciones"], self.exp("E1")["grabaciones"]
        r64 = self.r64()
        mejor64 = min(r64, key=r64.get)
        assert e0["raw"]["wer"] < e0["dae"]["wer"] < e0["classical"]["wer"], "El resumen ordena así las ramas en E0"
        assert tot["dae"] < tot["raw"] < tot["classical"], "El resumen ordena así las ramas en E1"
        self.h("Resumen")
        self.p("NoiseASR transcribe conversaciones en inglés, dice quién habla en cada momento y mide cuánto se dañan "
               "ese texto y esa cuenta de hablantes cuando la voz pasa por ruido, filtros y PCM de pocos bits. Compara "
               "tres receptores con la misma entrada: la señal sin mejora, un filtro clásico y un autoencoder "
               "convolucional que quita ruido. En el perfil smoke, con modelos entrenados solo en CPU, la tasa de "
               f"error de palabras (WER) sin ruido fue de {pct(e0['raw']['wer'])} sin mejora, "
               f"{pct(e0['dae']['wer'])} con el autoencoder y {pct(e0['classical']['wer'])} con el filtro clásico "
               f"({n_e0} conversaciones). Con ruido acústico de −10 a 30 dB ({n_e1} conversaciones por condición), "
               f"el autoencoder bajó la WER total de {pct(tot['raw'])} a {pct(tot['dae'])}, sobre todo con zumbido "
               "y ruido blanco; con un ruido impulsivo que no vio al entrenar no ayudó. A la misma tasa de 64 kbit/s, "
               f"{mejor64 // 1000} kHz con {64000 // mejor64} bits dio la menor WER: la tasa de bits sola no decide "
               "el resultado. El informe completo, con anexos y tablas detalladas, está en el repositorio del "
               "proyecto.")

    def r64(self):
        e3 = self.hechos()["e3"]
        return {fs: e3[(fs, 64000 // fs, None, "raw")]["wer"] for fs in (4000, 8000, 16000)}

    # ---------------------------------------------------------- 1
    def introduccion(self):
        self.h("1. Introducción y contexto")
        self.p("NoiseASR es un sistema local que transcribe voz continua en inglés con varios hablantes y marca "
               "quién habla en cada momento, tarea que se conoce como diarización. Antes de reconocer, compara tres "
               "formas de tratar el audio: dejarlo como llega, limpiarlo con un filtro clásico o limpiarlo con un "
               "autoencoder convolucional entrenado para quitar ruido.")
        self.citar("El tema es actual porque cada vez más reuniones, clases y entrevistas se graban y se "
                   "transcriben de forma automática, y esas grabaciones rara vez son limpias. Las evaluaciones "
                   "públicas de transcripción de reuniones con varios hablantes muestran que ese caso sigue siendo "
                   "difícil", "watanabe")
        self.citar("Con las herramientas de la asignatura, el reconocedor se mira como el receptor de un canal de "
                   "comunicación", "lathi", "shannon",
                   final=f". La {self.nro('tab:analogia')} muestra la correspondencia.")
        self.tabla("Sistema de comunicación frente a NoiseASR.", ["En un sistema de comunicación", "En NoiseASR"], [
            ["Mensaje", "Lo que dice cada hablante"],
            ["Canal con distorsión y ruido", "Sala, micrófono y ruido de fondo: respuesta h[n] y ruido v[n]"],
            ["Digitalización", "Muestreo a fs y PCM de b bits por muestra"],
            ["Receptor", "Detección de voz, diarización y reconocedor Kaldi, con o sin limpieza previa"],
            ["Calidad de la recepción", "WER, DER y número de hablantes acertado"],
        ], [5.6, 10.3], etiqueta="tab:analogia")
        self.a_la_izquierda(1)

    # ---------------------------------------------------------- 4
    def marco(self):
        self.h("4. Marco teórico")
        self.h("4.1 Canal, ruido y SNR", 2)
        self.citar("El canal simulado aplica, en orden, un sistema lineal e invariante con respuesta h[n], ruido "
                   "aditivo v[n] con ganancia g y la cuantización Q_b de b bits", "lathi", "oppenheim", final=":")
        self.eq(xn("y"), o("="), sub(i("Q"), i("b")),
                paren(row(paren(row(i("h"), o("∗"), i("x"))), corch(i("n")), o("+"), i("g"), xn("v"))))
        self.p("La ganancia g se elige para que la relación señal a ruido medida sea la pedida, con P_x y P_v las "
               "potencias medias de la voz y del ruido:")
        self.eq(tx("SNR"), o("="), n("10"), log("10", frac(sub(i("P"), i("x")),
                                                         row(sup(i("g"), n("2")), sub(i("P"), i("v"))))), tx("  dB"))
        self.h("4.2 Muestreo, PCM e información", 2)
        self.p("Con frecuencia de muestreo fs solo se representan componentes por debajo de fs/2 (Nyquist); a "
               "8 kHz se pierde todo lo que pasa de 4 kHz. Cada muestra se guarda con b bits, y el error de redondeo "
               "actúa como ruido. Para un seno a plena escala y para la tasa del PCM:")
        self.eq(tx("SQNR"), o("≈"), n("6,02"), i("b"), o("+"), n("1,76"), tx("  dB,"), tx("    "), i("R"), o("="),
                sub(i("f"), i("s")), o("·"), i("b"))
        self.citar("La entropía de los índices PCM mide la información media por muestra y nunca pasa de b bits; la "
                   "capacidad de Shannon es la tasa máxima de un enlace ideal con ruido gaussiano de ancho de banda B",
                   "shannon", "cover", final=":")
        self.eq(i("H"), paren(i("Q")), o("="), o("−"),
                suma(i("k"), row(sub(i("p"), i("k")), sub(i("log"), n("2")), sub(i("p"), i("k")))), o("≤"), i("b"),
                tx(",    "), i("C"), o("="), i("B"), log("2", row(n("1"), o("+"), tx("SNR"))))
        self.p("La capacidad dice si una tasa PCM cabe en el enlace (R ≤ C). No predice cuántas palabras se "
               "entienden: esa es una medida del receptor, no del enlace.")
        self.h("4.3 Autoencoder de reducción de ruido", 2)
        ft = row(i("f"), o(","), i("t"))
        self.citar("Un autoencoder de reducción de ruido aprende a reconstruir la señal limpia a partir de una versión "
                   "corrupta. Aquí trabaja sobre el logaritmo de la magnitud de la STFT y se entrena con Adam, "
                   "minimizando el error L1 entre su salida Ẑ y la magnitud limpia S solo en la zona válida M del "
                   "espectrograma; la fase se toma de la señal ruidosa", "vincent", "adam", final=":")
        self.eq(i("L"), o("="), frac(n("1"), absv(i("M"))),
                suma(row(ft, o("∈"), i("M")), absv(row(sub(gorro(i("Z")), ft), o("−"),
                                                        ln(row(n("1"), o("+"), absv(sub(i("S"), ft))))))))
        self.h("4.4 Diarización y reconocimiento", 2)
        self.citar("Un detector de actividad de voz marca las tramas de 30 ms con voz. Dentro de ellas, ventanas de "
                   "1,5 s pasan por una red TDNN que da un vector de 128 números por ventana, al estilo de los "
                   "x-vectors, y un agrupamiento jerárquico con distancia coseno y umbral τ decide quién habla",
                   "webrtc", "xvector")
        self.citar("El reconocedor de Kaldi extrae MFCC con normalización por hablante y derivadas, y busca con "
                   "Viterbi la frase W más probable dada la secuencia acústica O, combinando un modelo acústico "
                   "GMM-HMM y un modelo de lenguaje", "kaldi", "rabiner", "davis", final=":")
        self.eq(gorro(i("W")), o("="), bajo(tx("arg máx"), i("W")), i("P"), paren(row(i("O"), o("|"), i("W"))),
                i("P"), paren(i("W")))
        self.h("4.5 Métricas", 2)
        self.citar("La WER cuenta sustituciones S, borrados D e inserciones I frente a N palabras de referencia. La "
                   "DER suma el tiempo de voz omitida, de falsa alarma y de hablante confundido frente al tiempo total "
                   "de voz. El factor de tiempo real (RTF) divide el tiempo de proceso entre la duración del audio",
                   "pyannote", final=":")
        self.eq(tx("WER"), o("="), frac(row(i("S"), o("+"), i("D"), o("+"), i("I")), i("N")), tx(",    "), tx("DER"),
                o("="), frac(row(sub(i("T"), tx("omit")), o("+"), sub(i("T"), tx("FA")), o("+"),
                                 sub(i("T"), tx("conf"))), sub(i("T"), tx("voz"))))

    # ---------------------------------------------------------- 5
    def metodologia(self):
        d, m = self.t["datos_smoke"], self.t["modelos"]
        self.h("5. Metodología y desarrollo")
        self.p("El trabajo avanzó por fases, cada una con una evidencia verificable: entorno y Kaldi, datos y "
               "procesamiento de señal, entrenamiento de los modelos, tubería de tres ramas, API y página local, "
               "benchmark y entrega. Primero se valida todo en el perfil pequeño smoke; el perfil final queda para "
               f"después. La {self.nro('fig:fig_01_flujo_sistema')} muestra el recorrido de un audio.")
        self.figura("fig_01_flujo_sistema", "Recorrido de un audio en NoiseASR: entrada, canal simulado, tres ramas y "
                    "la misma diarización y reconocimiento para las tres.",
                    "Diagrama vertical de bloques del sistema.", ancho=8.2)
        self.h("5.1 Datos", 2)
        part, conv = d["particiones"], d["conversaciones"]
        self.citar("Se usó Mini LibriSpeech, voz leída en inglés con transcripción. Como no tiene diálogos, el "
                   "programa arma conversaciones uniendo enunciados de distintos hablantes por turnos, sin solaparse. "
                   "La prueba aparta hablantes completos y una auditoría de hashes e identificadores confirmó que "
                   f"ningún audio, enunciado ni hablante se repite entre particiones. La {self.nro('tab:datos')} da "
                   "los tamaños", "librispeech", final=".")
        nombres = {"train": "Entrenamiento", "dev": "Desarrollo", "test": "Prueba"}
        self.tabla("Datos del perfil smoke.", ["Partición", "Enunciados", "Horas", "Hablantes", "Conversaciones"],
                   [[nombres[k], num(part[k]["enunciados"], 0), num(part[k]["horas"], 1), part[k]["hablantes"],
                     conv[k]["n"]] for k in ("train", "dev", "test")],
                   [4.3, 2.9, 2.5, 2.9, 3.3], etiqueta="tab:datos")
        r = d["ruido"]
        vistos = sorted(set(r["train"]["categorias"]) | set(r["dev"]["categorias"]))
        if set(r["test"]["categorias"]) & set(vistos):
            raise SystemExit("Hay ruido de prueba visto al entrenar: el texto dice lo contrario")
        self.citar("MUSAN pesa unos 11 GB, así que se generó ruido con semilla: "
                   f"{self.lista_es([RUIDOS[x] for x in vistos])} para entrenar y desarrollo, e "
                   f"{self.lista_es([RUIDOS[x] for x in r['test']['categorias']])} solo para prueba, para medir si "
                   "los modelos generalizan a un ruido no visto", "musan")
        self.h("5.2 Modelos", 2)
        dae, hab, agr, asr = m["dae"], m["speaker"], m["agrupamiento"], m["asr"]
        rejilla = [x[0] for x in agr["rejilla"]]
        defecto, mejor = asr["defecto_dev"], asr["mejor_dev"]
        self.tabla("Entrenamiento de los modelos y su medida en desarrollo.",
                   ["Modelo", "Datos y criterio", "Resultado en desarrollo"], [
                       ["ASR tri1 (Kaldi)", f"{num(part['train']['enunciados'], 0)} enunciados; "
                                            f"{num(asr['hojas'], 0)} estados y {num(asr['gaussianas'], 0)} "
                                            "gaussianas; re-estimación estadística, sin Adam",
                        f"WER de {pct(defecto['wer'])} con λ = {num(asr['decode']['lm_weight'], 0)} "
                        f"({pct(mejor['wer'])} con el mejor peso de la rejilla)"],
                       ["Autoencoder", f"{dae['enunciados']} enunciados con ruido; pérdida L1 y Adam; hasta "
                                       f"{dae['epocas_max']} épocas",
                        f"Mejor época {dae['mejor_epoca']} de {dae['epocas']}; SNR de {num(dae['snr_entrada_db'], 1)} "
                        f"a {num(dae['snr_salida_db'], 1)} dB en 3 mezclas"],
                       ["Hablante (TDNN)", f"{hab['hablantes']} hablantes; entropía cruzada y Adam",
                        f"Mejor época {hab['mejor_epoca']} de {hab['epocas']}; EER de {pct(hab['eer'])}"],
                       ["Agrupamiento", f"Umbral τ de {num(min(rejilla), 2)} a {num(max(rejilla), 2)} en 10 "
                                        "conversaciones",
                        f"τ = {num(agr['umbral'], 2)}; DER de {pct(agr['der_dev'])}"],
                   ], [3.0, 6.4, 6.5], etiqueta="tab:modelos")
        self.a_la_izquierda(1, 2)
        self.p("Todos los modelos se entrenaron solo con CPU y sin mirar la partición de prueba. Los experimentos "
               "usan los pesos congelados y la configuración por defecto del decodificador, no la mejor de la "
               "rejilla.")
        self.h("5.3 Experimentos", 2)
        e0, e1, e3, e5 = (self.exp(x) for x in ("E0", "E1", "E3", "E5"))
        fila = lambda x, e, que: [x, que, e["grabaciones"], num(e["filas"], 0), e["fallas"],  # noqa: E731
                                  fecha_corrida(e["run"], False)]
        self.tabla("Experimentos corridos, con turnos estimados por el propio sistema.",
                   ["Exp.", "Qué varía", "Conversaciones", "Filas", "Fallas", "Fecha"], [
                       fila("E0", e0, "Nada: voz limpia, 16 kHz y 16 bits"),
                       fila("E1", e1, "3 ruidos × 7 SNR, de −10 a 30 dB"),
                       fila("E3", e3, "fs de 4, 8 y 16 kHz × b de 4, 8 y 16, sin ruido y con ruido blanco a 5 dB"),
                       ["E5", "Cálculo teórico: capacidad frente a tasa PCM", "—", "—", "—",
                        fecha_corrida(e5["run"], False) if e5 else "—"],
                   ], [1.3, 5.0, 3.7, 1.5, 1.7, 2.7], etiqueta="tab:experimentos")
        self.a_la_izquierda(1)
        self.p("Cada condición pasa por las tres ramas con los mismos modelos. Las tasas suman errores y "
               "denominadores de todas las conversaciones de la condición, y los intervalos de confianza remuestrean "
               "conversaciones con 1000 réplicas y semilla fija. Herramientas: WSL2 con Ubuntu 24.04 y Python 3.11, "
               "NumPy y SciPy para la señal, PyTorch en CPU, Kaldi y OpenFst, FFmpeg, webrtcvad, scikit-learn, "
               "jiwer y pyannote.metrics, y FastAPI para la página local.")

    # ---------------------------------------------------------- 6
    def resultados(self):
        self.h("6. Resultados y demostración")
        self.verificacion()
        self.e0()
        self.ruido()
        self.pcm()

    def verificacion(self):
        pr = self.pruebas
        integ = pr["integracion"]
        self.h("6.1 Verificación del software y de la aplicación", 2)
        api_web = integ.get("api_web", "")
        self.p(f"El {fecha_es(pr['fecha'])}, sobre el commit {pr['commit'].split()[0]}, ruff no encontró problemas, "
               f"las pruebas unitarias terminaron con «{pr['resumen']}» y la de integración con los modelos "
               f"entrenados, con «{integ['resumen']}»."
               + (f" La prueba de la API web con WAV y WebM terminó con «{api_web.split(': ', 1)[1]}»."
                  if api_web else ""))
        extra = json.loads((INFORME / "trazabilidad_extra.json").read_text(encoding="utf-8"))
        api = extra["prueba_api"]
        if api["fallas"]:
            raise SystemExit("La prueba de la API registró fallas: no se puede presentar como lograda")
        conv = api["conversacion"]
        nombres = {"wav_comparar": "WAV", "webm_microfono": "WebM (micrófono)", "mp3_raw": "MP3, solo sin mejora",
                   "simulador_8k_8bit_blanco10": "Simulador: 8 kHz, 8 bits, ruido blanco 10 dB"}
        filas = []
        for clave, nombre in nombres.items():
            t = api["trabajos"][clave]
            if t["estado"] != "completed":
                raise SystemExit(f"La prueba de la API no terminó {clave}")
            filas.append([nombre, f"{num(t['segundos'], 0)} s",
                          *[pct(t["wer"].get(r)) if r in t["wer"] else "—" for r in RAMAS_ES],
                          " / ".join(str(t["hablantes"][r]) for r in RAMAS_ES if r in t["hablantes"])])
        fecha_api = api["registro"].split("_")[-2]
        self.p(f"El {fecha_corrida(fecha_api)} se probó la aplicación de punta a punta por HTTP, igual que la página: "
               f"la conversación de prueba {conv['id']}, de {num(conv['duracion_s'], 0)} s, con {conv['hablantes']} "
               f"hablantes y {conv['palabras_ref']} palabras. La {self.nro('tab:api')} da el resultado. También "
               f"rechazó bien los {len(api['rechazos'])} casos inválidos probados (formato, nombre, ajustes, origen, "
               "duración y tamaño) y borró los trabajos.")
        self.tabla(f"Prueba de la aplicación con la conversación {conv['id']}.",
                   ["Entrada", "Espera", "WER sin mejora", "WER clásica", "WER autoenc.", "Hablantes"],
                   filas, [4.6, 1.8, 2.0, 2.2, 2.2, 3.1], etiqueta="tab:api")
        self.p("Es una sola conversación: muestra que el sistema funciona, no cuánto acierta en promedio. El "
               "formato WebM, el que graba el micrófono del navegador, dio casi la misma WER que el WAV.")

    def e0(self):
        h = self.hechos()
        a, ref, e0 = h["e0"], h["e0_ref"] or {}, self.exp("E0")
        cp, ng = e0.get("cpwer_medio", {}), e0["grabaciones"]
        self.h("6.2 Voz limpia (E0)", 2)
        self.p(f"La {self.nro('tab:e0')} da los resultados de las {ng} conversaciones de prueba sin ruido.")
        self.tabla("E0, voz limpia: resultados por rama.",
                   ["Rama", "WER", "WER con turnos de ref.", "cpWER", "DER", "Conteo exacto", "RTF"],
                   [[RAMAS_ES[r], pct(a[r]["wer"]), pct((ref.get(r) or {}).get("wer")), pct(cp.get(f"{r}|False")),
                     pct(a[r]["der"]), f"{num(a[r]['conteo_exacto'] * ng, 0)} de {ng}", dec(a[r]["rtf"], 2)]
                    for r in RAMAS_ES], [3.0, 1.9, 2.6, 2.0, 1.9, 2.6, 1.9], etiqueta="tab:e0")
        ic = (e0.get("raw_menos_dae") or {}).get("False", {}).get("wer") or {}
        texto = "Sin ruido, limpiar la señal no mejoró el texto: la menor WER fue la de la rama sin mejora."
        if ic.get("pairs"):
            lo, hi = ic["ci95_pp"]
            lectura = "el intervalo incluye el cero, así que no es concluyente" if lo <= 0 <= hi else \
                "el intervalo no incluye el cero"
            texto += (f" La diferencia pareada sin mejora menos autoencoder fue de {num(ic['mean_difference_pp'], 1)} "
                      f"puntos, con intervalo del 95 % de {num(lo, 1)} a {num(hi, 1)}: {lectura}.")
        conteo = e0.get("conteo", {}).get("classical", {})
        if conteo and all(k.endswith("|1") for k in conteo):
            texto += (f" El autoencoder acertó el número de hablantes en {num(a['dae']['conteo_exacto'] * ng, 0)} de "
                      f"{ng} conversaciones; la rama clásica estimó un solo hablante en todas.")
        texto += (" La cpWER es mucho mayor que la WER porque cada palabra asignada al hablante equivocado cuenta dos "
                  "veces.")
        if all(a[r]["rtf"] < 1 for r in RAMAS_ES):
            texto += " Las tres ramas procesaron más rápido que el tiempo real (RTF < 1)."
        self.p(texto)

    def ruido(self):
        h = self.hechos()
        tabla, tot = h["e1"], h["e1_total"]
        alto, bajo_snr = h["e1_snr"]
        n1 = self.exp("E1")["grabaciones"]
        self.h("6.3 Ruido acústico (E1)", 2)
        self.p(f"La {self.nro('fig:fig_09_ruido_e1')} muestra la WER y la DER de E1 con ruido blanco, zumbido de 60 Hz "
               f"y ruido impulsivo de prueba, de {num(bajo_snr, 0)} a {num(alto, 0)} dB, con {n1} conversaciones por "
               "condición.")
        self.figura("fig_09_ruido_e1", "E1: WER (arriba) y DER (abajo) frente a la SNR acústica, por ruido y rama. "
                    f"Las bandas son intervalos del 95 % por remuestreo de las {n1} conversaciones.",
                    "Seis paneles con tres curvas cada uno, de −10 a 30 dB, con bandas de confianza.")
        w = lambda ruido, snr, r: tabla[(ruido, snr)][r]["wer"]  # noqa: E731
        imp = {r: self.sumada([c.get(r) for (ruido, _), c in tabla.items() if ruido == "environment"])
               for r in RAMAS_ES}
        assert w("hum", bajo_snr, "dae") < w("hum", bajo_snr, "raw"), "El texto dice que el DAE gana con zumbido"
        assert w("white", 20.0, "dae") < w("white", 20.0, "raw"), "El texto dice que el DAE gana con blanco a 20 dB"
        assert imp["dae"] >= imp["raw"], "El texto dice que el DAE no ayuda con el ruido impulsivo"
        partes = []
        for ruido, nombre in RUIDOS_E1.items():
            g = h["e1_gana"].get(ruido, {})
            n_snr = len({s for (r, s) in tabla if r == ruido})
            if g:
                partes.append(f"con {nombre}, " + self.lista_es(
                    [f"{RAMA_TEXTO[r]} en {k}" for r, k in sorted(g.items(), key=lambda x: -x[1])]) + f" de {n_snr}")
        self.p(f"Sumando las {len(tabla)} condiciones, la WER fue de {pct(tot['raw'])} sin mejora, "
               f"{pct(tot['classical'])} con la rama clásica y {pct(tot['dae'])} con el autoencoder. El autoencoder "
               f"ganó con zumbido ({pct(w('hum', bajo_snr, 'dae'))} frente a {pct(w('hum', bajo_snr, 'raw'))} sin "
               f"mejora a {num(bajo_snr, 0)} dB) y con ruido blanco moderado ({pct(w('white', 20.0, 'dae'))} frente a "
               f"{pct(w('white', 20.0, 'raw'))} a 20 dB), ruidos que vio al entrenar. Con el ruido impulsivo, que no "
               f"vio, no ayudó: {pct(imp['dae'])} frente a {pct(imp['raw'])} sumando sus SNR. Rama con menor WER por "
               "nivel de SNR: " + "; ".join(partes) + ". La tabla condición por condición está en el informe "
               "completo.")
        self.p("La DER cambia poco con la SNR porque los errores de hablante dominan en todas las condiciones; con "
               f"solo {n1} conversaciones y los mismos 2 hablantes de prueba, las bandas son una guía y no un "
               "intervalo preciso.")

    def pcm(self):
        h = self.hechos()
        e3 = h["e3"]
        r64 = self.r64()
        mejor = min(r64, key=r64.get)
        limpio = h["e3_limpio"]["raw"]
        cuatro = [e3[(fs, 4, None, "raw")]["wer"] for fs in (4000, 8000, 16000)]
        self.h("6.4 Muestreo y cuantización (E3)", 2)
        self.p(f"La {self.nro('fig:fig_10_e3_tasa_wer')} dibuja la WER frente a la tasa R = fs·b, sin ruido y con "
               f"ruido blanco a 5 dB, con {self.exp('E3')['grabaciones']} conversaciones por condición.")
        self.figura("fig_10_e3_tasa_wer", "E3: WER frente a la tasa PCM, por frecuencia de muestreo y rama, sin ruido "
                    "(arriba) y con ruido blanco a 5 dB (abajo).",
                    "Seis paneles con tres curvas cada uno frente a la tasa en escala logarítmica.")
        self.p(f"Sin ruido y sin mejora, la WER fue de {pct(limpio[0])} a 256 kbit/s (16 kHz y 16 bits), "
               f"{pct(limpio[1])} a 64 kbit/s (8 kHz y 8 bits) y {pct(limpio[2])} a 16 kbit/s (4 kHz y 4 bits). A la "
               "misma tasa de 64 kbit/s, " + self.lista_es(
                   [f"{fs // 1000} kHz con {64000 // fs} bits dio {pct(r64[fs])}" for fs in (4000, 8000, 16000)])
               + f": repartir los bits como {mejor // 1000} kHz y {64000 // mejor} bits fue lo mejor, así que la tasa "
               f"sola no decide la WER. Con 4 bits la WER nunca bajó de {pct(min(cuatro))}: el error de cuantización "
               "tapa la voz.")
        rtf = {x: self.exp(x)["rtf_ramas"] for x in ("E0", "E1", "E3")}
        self.p("El RTF medio con turnos estimados fue de " + self.lista_es(
            [f"{dec(min(v.values()), 2)} a {dec(max(v.values()), 2)} en {x}" for x, v in rtf.items()])
            + f". {self.carriles()}, así que esos tiempos incluyen la competencia por la CPU.")

    def a_la_izquierda(self, *columnas):
        """Alinea a la izquierda las columnas de texto de la última tabla (las cifras siguen centradas)."""
        tabla = self.doc.tables[-1]
        for fila in tabla.rows[1:]:
            for j in columnas:
                for par in fila.cells[j].paragraphs:
                    par.alignment = WD_ALIGN_PARAGRAPH.LEFT

    # ---------------------------------------------------------- 7
    def analisis(self):
        h = self.hechos()
        e0, tot = h["e0"], h["e1_total"]
        self.h("7. Análisis y discusión")
        self.h("7.1 Interpretación", 2)
        self.p(f"Sin ruido, la señal sin mejora dio la menor WER ({pct(e0['raw']['wer'])}): no hay nada que quitar y "
               "cualquier procesamiento cambia rasgos que el reconocedor vio al entrenar. El filtro clásico es el caso "
               "extremo: su pasa-banda de 100 a 3800 Hz quita la banda de 3,8 a 8 kHz, que entra en los MFCC del ASR y "
               "en las bandas mel del modelo de hablante; una causa probable de su mayor WER y de que contara un solo "
               f"hablante. Con ruido, el autoencoder redujo la WER total ({pct(tot['dae'])} frente a "
               f"{pct(tot['raw'])}), pero solo con los ruidos que conoce: generaliza mal a uno nuevo. Las diferencias "
               "de pocos puntos pueden deberse al azar, porque la prueba tiene solo 2 hablantes. La "
               f"{self.nro('tab:hipotesis')} contrasta las hipótesis con lo medido.")
        self.tabla("Hipótesis del planteamiento y evidencia medida.", ["Hipótesis", "Evidencia", "Prueba"], [
            ["H1. Con menos SNR suben la WER y la DER", self.evidencia("H1"), "E1"],
            ["H2. Un filtro clásico puede superar al autoencoder ante el zumbido", self.evidencia("H2"),
             "E1 con zumbido"],
            ["H3. Mejor SNR no garantiza menor WER ni menor DER", self.evidencia("H3"), "E1"],
            ["H4. Menos fs y b bajan la tasa y pueden dañar el reconocimiento", self.evidencia("H4"), "E3"],
            ["H5. Con hablantes y ruidos no vistos el desempeño cambia", self.evidencia("H5"), "E1"],
        ], [4.4, 9.4, 2.1], etiqueta="tab:hipotesis")
        self.a_la_izquierda(1)
        self.limitaciones()  # va antes de la tabla de dificultades: la lista sí se puede partir entre páginas
        self.h("7.3 Dificultades y cómo se superaron", 2)
        self.tabla("Dificultades principales y solución.", ["Dificultad", "Cómo se superó"], [
            ["La carpeta speechlab/data no estaba en Git: una regla data/ del .gitignore también la excluía",
             "Se reescribió con sus pruebas y la regla se ancló a /data/; los conteos coinciden con el equipo original"],
            ["Kaldi no compilaba con las cabeceras de LAPACK 3.12 de Ubuntu 24.04",
             "Copia de lapack.h con un ajuste apagado, sin tocar Kaldi; compiló con 2 hilos"],
            ["La receta del ASR no encontraba fstcompile ni arpa2fst", "path.sh con tools/openfst/bin"],
            ["El benchmark guardaba sus resultados solo al final",
             "Cada fila se guarda al terminar y un script arma el reporte de una corrida detenida"],
            ["MUSAN pesa unos 11 GB", "Ruido generado con semilla; la categoría impulsiva solo en prueba"],
            ["Poca memoria y solo CPU", "Corridas nocturnas en dos carriles con un hilo cada uno"],
        ], [7.4, 8.5], etiqueta="tab:dificultades")
        self.a_la_izquierda(1)

    def limitaciones(self):
        self.h("7.2 Limitaciones", 2)
        train = self.t["datos_smoke"]["particiones"]["train"]
        n_prueba = self.exp("E0")["grabaciones"]
        self.lista([
            f"Perfil smoke: unas {num(train['horas'], 0)} h de voz leída para entrenar y modelos solo en CPU.",
            f"Las {n_prueba} conversaciones de prueba tienen los mismos 2 hablantes, y no tienen solapamientos.",
            "E1 y E3 usan solo turnos estimados, así que no separan el error del ASR del de la diarización.",
            "El ruido es generado, no ambiental real.",
            f"Los tiempos (RTF) no son el costo de una rama sola: {self.carriles()}.",
        ])

    # ---------------------------------------------------------- 8
    def conclusiones(self):
        k = self.cifras_clave()
        h = self.hechos()
        self.h("8. Conclusiones y recomendaciones")
        self.h("8.1 Respuesta a los objetivos", 2)
        self.lista([
            f"Objetivo 1, cumplido. La SNR realizada difiere de la pedida a lo sumo {k['error_conv']} dB en 30 "
            f"conversaciones con voz real (meta: 0,01 dB), la SQNR medida queda a {k['sqnr']} dB de la fórmula y los "
            "bits contados son exactamente fs·b.",
            *[x.replace(" (Anexo C)", " del clon de trabajo") for x in self.conclusiones_voz(k)],
        ], numerada=True)
        t = h["e1_total"]
        comparacion = "menor" if t["dae"] < t["classical"] else "mayor"
        self.p(f"Respuesta a la pregunta de investigación: en el perfil smoke, el autoencoder tuvo una WER total {comparacion} "
               f"que el filtro clásico en E1 ({pct(t['dae'])} frente a {pct(t['classical'])}; sin mejora, "
               f"{pct(t['raw'])}), con un RTF de {dec(h['e0']['dae']['rtf'], 2)} frente a "
               f"{dec(h['e0']['classical']['rtf'], 2)} en E0. Es una respuesta para este perfil pequeño; el perfil "
               f"final debe confirmarla. Por el lado del enlace, un PCM de 256 kbit/s no cabe en un canal ideal de "
               f"8 kHz y 20 dB, cuya capacidad es {k['capacidad']} kbit/s.")
        self.h("8.2 Recomendaciones", 2)
        m = self.t["modelos"]
        asr, agr = m["asr"], m["agrupamiento"]
        self.lista([
            *([f"Decodificar con λ = {asr['mejor_dev']['peso_lm']}: en desarrollo bajó la WER de "
               f"{pct(asr['defecto_dev']['wer'])} a {pct(asr['mejor_dev']['wer'])}."]
              if asr["mejor_dev"]["wer"] < asr["defecto_dev"]["wer"] else []),
            *([f"Probar umbrales τ mayores que {num(agr['umbral'], 2)}, el borde de la rejilla."]
              if agr["umbral"] >= max(x[0] for x in agr["rejilla"]) - 1e-9 else []),
            "Entrenar el autoencoder con ruido real (MUSAN) y más horas de voz, para que generalice a ruidos nuevos.",
            "Usar el perfil final con test-clean, que tiene 40 hablantes, para medir el conteo de 3 a 6 hablantes.",
            "Correr E1 y E3 también con turnos de referencia, y los experimentos pendientes E2, E4, E6 y E8.",
            "Hacer una versión en español, con datos, diccionario y modelo de lenguaje propios.",
        ])

    # ---------------------------------------------------------- 9-10
    def cierre(self):
        self.h("9. Cierre y preguntas")
        self.p("Agradecemos al profesor Oswaldo Rojas Camacho por la orientación en la asignatura, y a los autores de "
               "LibriSpeech, Kaldi, SciPy y PyTorch, cuyos datos y programas abiertos permiten repetir este trabajo. "
               "Quedamos atentos a las preguntas del jurado.")
        self.p("Contacto: " + "; ".join(f"{nombre}, {correo}" for nombre, correo in AUTORES) + ".", izquierda=True)
        par = self.p("El código, los datos de cada corrida, el informe completo con sus anexos y esta versión están en "
                     "el repositorio ", izquierda=True)
        enlace(par, "github.com/JuanDiegoMT/NoiseASR", url="https://github.com/JuanDiegoMT/NoiseASR")
        par.add_run(". El README explica cómo repetir cada cifra.")

    def bibliografia(self):
        self.h("10. Bibliografía")
        for idx, clave in enumerate(self.orden_citas, 1):
            texto, url = REFERENCIAS[clave]
            par = self.p(f"[{idx}]\t{texto}", "Bibliografía IEEE")
            self.marcar(par, f"ref_{idx}")
            if url:
                par.add_run(" ")
                enlace(par, "Disponible en línea", url=url)


def construir(traza, pruebas, etiquetas=None):
    informe = InformeResumido(traza, pruebas, etiquetas)
    props = informe.doc.core_properties
    props.title = "Informe final resumido " + TITULO
    props.created = props.modified = datetime(2026, 12, 7)
    for parte in PARTES:
        getattr(informe, parte)()
    return informe


def main():
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument("--salida", type=Path, default=SALIDA)
    cli.add_argument("--sobrescribir", action="store_true")
    args = cli.parse_args()
    if args.salida.exists() and not args.sobrescribir:
        cli.error("El Word ya existe. Usar --sobrescribir para regenerarlo.")
    traza = json.loads((INFORME / "trazabilidad.json").read_text(encoding="utf-8"))
    pruebas = json.loads((INFORME / "pruebas.json").read_text(encoding="utf-8"))
    borrador = construir(traza, pruebas)
    informe = construir(traza, pruebas, borrador.vistas)
    if informe.faltantes or informe.vistas != borrador.vistas:
        raise SystemExit(f"Referencias cruzadas sin destino: {sorted(informe.faltantes)}")
    informe.doc.save(args.salida)
    print(f"{args.salida} {informe.num} referencias={len(informe.orden_citas)} etiquetas={len(informe.vistas)}")


if __name__ == "__main__":
    main()
