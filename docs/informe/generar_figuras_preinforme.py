"""Controles DSP sintéticos, resumen de los datos smoke y figuras del preinforme de NoiseASR.

Usa las funciones del repositorio (speechlab.audio.noise, pcm, filters e
information) sobre señales generadas. Con --datos lee además los manifiestos
reales del perfil smoke (LibriSpeech y conversaciones) y dibuja una conversación
de prueba. No usa modelos: ninguna cifra de este script es un resultado de
reconocimiento o diarización.

Salidas:
  results/preinforme/figuras/*.png|svg   (ignorado por Git)
  docs/informe/trazabilidad.json         (cifras, funciones y entorno)

Uso, desde la raíz del repositorio:
  python docs/informe/generar_figuras_preinforme.py --datos <carpeta data/ del clon> --commit-datos <commit>
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import matplotlib
import numpy as np
import scipy
import soundfile as sf
from scipy import signal

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))

from speechlab.audio.filters import apply_classical, filter_sos  # noqa: E402
from speechlab.audio.information import capacity, entropy, signal_statistics  # noqa: E402
from speechlab.audio.io import AudioRecord  # noqa: E402
from speechlab.audio.noise import generate_noise, mix_noise  # noqa: E402
from speechlab.audio.pcm import deserialize, quantize, serialize  # noqa: E402

FIG = RAIZ / "results" / "preinforme" / "figuras"
TRAZA = RAIZ / "docs" / "informe" / "trazabilidad.json"
FS = 16000
N_FFT, HOP = 512, 128  # mismos valores que speechlab/audio/stft.py
AZUL, VERDE, ROJO, GRIS, NARANJA = "#3366bf", "#409959", "#cc4033", "#7f7f7f", "#d9822b"
plt.rcParams.update({"font.family": "Arial", "font.size": 11, "svg.fonttype": "none"})


def guardar(fig, nombre):
    FIG.mkdir(parents=True, exist_ok=True)
    for ext in ("png", "svg"):
        fig.savefig(FIG / f"{nombre}.{ext}", dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def snr_salida(s, y):
    """SNR respecto a la referencia limpia alineada: 10 log10(sum s^2 / sum (s-y)^2)."""
    s, y = np.asarray(s, np.float64), np.asarray(y, np.float64)
    return float(10 * np.log10(np.sum(s * s) / np.sum((s - y) ** 2)))


def senal_armonica(segundos=2.0, f0=150.0, seed=7):
    """Señal armónica sintética con tres tramos activos. No es voz."""
    t = np.arange(int(segundos * FS)) / FS
    fase = 2 * np.pi * np.cumsum(f0 * (1 + 0.03 * np.sin(2 * np.pi * 3 * t))) / FS
    rng = np.random.default_rng(seed)
    x = sum(np.sin(h * fase + rng.uniform(0, 2 * np.pi)) / h for h in range(1, 21))
    envolvente = np.zeros_like(t)
    for a, b in [(0.15, 0.6), (0.8, 1.25), (1.45, 1.85)]:
        m = (t >= a) & (t < b)
        envolvente[m] = np.sin(np.pi * (t[m] - a) / (b - a)) ** 0.5
    x = x * envolvente
    return (0.5 * x / np.max(np.abs(x))).astype(np.float32)


# ------------------------------------------------------------------ figura 1
def flujo_sistema():
    fig, ax = plt.subplots(figsize=(6.6, 7.4))
    ax.set_xlim(0, 10)
    ax.set_ylim(-0.3, 13)
    ax.axis("off")
    cajas = [
        (5, 12.2, "Grabación o archivo\n(navegador)", "#ebebeb"),
        (5, 10.8, "Decodificación FFmpeg\nmono, 16 kHz", "#ebebeb"),
        (5, 9.4, "Canal simulado\nLTI + ruido + PCM", "#fde9d9"),
        (1.8, 7.7, "raw\nsin mejora", "#dbeedb"),
        (5, 7.7, "classical\nfiltro IIR o FFT", "#dbeedb"),
        (8.2, 7.7, "dae\nautoencoder CDAE", "#dbeedb"),
        (5, 6.0, "VAD WebRTC\n30 ms, modo 2", "#dde7f5"),
        (5, 4.6, "Embeddings TDNN\n+ agrupamiento coseno", "#dde7f5"),
        (5, 3.2, "Kaldi GMM-HMM\nMFCC + CMVN + deltas", "#dde7f5"),
        (5, 1.8, "Transcripción por hablante\nJSON, TXT, RTTM, CSV", "#ebebeb"),
        (5, 0.5, "Métricas: WER, DER,\ncpWER, SNR, RTF", "#fff4c2"),
    ]
    pos = {}
    for x, y, txt, fc in cajas:
        w = 2.7 if x != 5 or y in (7.7,) else 4.2
        ax.add_patch(FancyBboxPatch((x - w / 2, y - 0.5), w, 1.0, boxstyle="round,pad=0.05",
                                    fc=fc, ec="#4d4d4d", lw=1))
        ax.text(x, y, txt, ha="center", va="center", fontsize=10)
        pos[txt.split("\n")[0]] = (x, y)

    def flecha(a, b):
        (x1, y1), (x2, y2) = pos[a], pos[b]
        ax.add_patch(FancyArrowPatch((x1, y1 - 0.55), (x2, y2 + 0.55), arrowstyle="-|>",
                                     mutation_scale=12, color="#595959", lw=1.1))

    orden = ["Grabación o archivo", "Decodificación FFmpeg", "Canal simulado"]
    for a, b in zip(orden, orden[1:]):
        flecha(a, b)
    for rama in ("raw", "classical", "dae"):
        flecha("Canal simulado", rama)
        flecha(rama, "VAD WebRTC")
    resto = ["VAD WebRTC", "Embeddings TDNN", "Kaldi GMM-HMM", "Transcripción por hablante",
             "Métricas: WER, DER,"]
    for a, b in zip(resto, resto[1:]):
        flecha(a, b)
    guardar(fig, "fig_01_flujo_sistema")


# ------------------------------------------------------------------ figura 2
def espectros_ruido(traza):
    n = 2 ** 16
    fig, ejes = plt.subplots(2, 2, figsize=(6.6, 4.8), sharex=True, sharey=True)
    nombres = {"white": "Blanco", "pink": "Rosa", "hum": "Zumbido 60 Hz", "impulsive": "Impulsivo"}
    datos = {}
    for ax, (kind, titulo) in zip(ejes.ravel(), nombres.items()):
        v = generate_noise(kind, n, FS, seed=42).astype(np.float64)
        v /= np.sqrt(np.mean(v * v))
        f, pxx = signal.welch(v, FS, nperseg=4096)
        ax.semilogx(f[1:], 10 * np.log10(pxx[1:]), color=AZUL, lw=1)
        ax.set_title(titulo, fontsize=11)
        ax.grid(alpha=0.35, which="both")
        ax.set_xlim(20, FS / 2)
        pend = np.polyfit(np.log10(f[(f > 100) & (f < 4000)]),
                          10 * np.log10(pxx[(f > 100) & (f < 4000)]), 1)[0]
        datos[kind] = {"pendiente_dB_por_decada_100_4000Hz": round(float(pend), 2),
                       "pico_Hz": float(f[np.argmax(pxx)])}
    for ax in ejes[1]:
        ax.set_xlabel("Frecuencia [Hz]")
    for ax in ejes[:, 0]:
        ax.set_ylabel("DEP [dB/Hz]")
    fig.tight_layout()
    guardar(fig, "fig_02_espectros_ruido")
    traza["ruidos"] = {"funcion": "speechlab.audio.noise.generate_noise", "muestras": n,
                       "normalizacion": "potencia unitaria", "welch_nperseg": 4096, "datos": datos}


# ------------------------------------------------------------------ figura 3
def filtros(traza):
    f = np.logspace(np.log10(10), np.log10(7990), 4000)
    perfiles = [("highpass", "Butterworth pasa-altos 80 Hz", AZUL),
                ("bandpass", "Butterworth pasa-banda 100–3800 Hz", VERDE),
                ("notch", "Notch 60 Hz, Q = 30", ROJO)]
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(6.6, 6.2))
    tabla = {}
    for perfil, etiqueta, color in perfiles:
        sos = filter_sos(perfil, FS)
        _, h = signal.sosfreqz(sos, worN=f, fs=FS)
        mag = 20 * np.log10(np.maximum(np.abs(h), 1e-12))
        ax1.semilogx(f, mag, color=color, lw=1.4, label=etiqueta)
        puntos = [50, 60, 80, 100, 1000, 3800, 6000]
        _, hp = signal.sosfreqz(sos, worN=puntos, fs=FS)
        tabla[perfil] = {str(p): round(float(20 * np.log10(abs(v))), 2) for p, v in zip(puntos, hp)}
    ideal = np.where((f >= 100) & (f <= 3800), 0.0, -80.0)
    ax1.semilogx(f, ideal, color=GRIS, lw=1.2, ls="--", label="Máscara ideal 100–3800 Hz")
    ax1.set_ylim(-60, 5)
    ax1.set_xlim(10, 8000)
    ax1.set_xlabel("Frecuencia [Hz]")
    ax1.set_ylabel("|H(f)| [dB]")
    ax1.grid(alpha=0.35, which="both")
    ax1.legend(loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=2, frameon=False, fontsize=10)

    # Respuesta a un impulso centrado: filtfilt (cero fase) frente a máscara FFT ideal.
    n = 4096
    d = np.zeros(n, np.float32)
    d[n // 2] = 1.0
    y_bp = apply_classical(AudioRecord(d, FS), "bandpass").samples
    y_id = apply_classical(AudioRecord(d, FS), "ideal").samples
    t = (np.arange(n) - n // 2) / FS * 1000
    ax2.plot(t, y_id, color=GRIS, lw=1.1, label="Máscara FFT ideal (no causal)")
    ax2.plot(t, y_bp, color=VERDE, lw=1.3, label="Butterworth pasa-banda, filtfilt")
    ax2.set_xlim(-12, 12)
    ax2.set_xlabel("Tiempo respecto al impulso [ms]")
    ax2.set_ylabel("Amplitud")
    ax2.grid(alpha=0.35)
    ax2.legend(loc="upper center", bbox_to_anchor=(0.5, -0.22), ncol=2, frameon=False, fontsize=10)
    fig.tight_layout(h_pad=2.2)
    guardar(fig, "fig_03_filtros")

    lejos = np.abs(t) > 5
    traza["filtros"] = {
        "funciones": ["speechlab.audio.filters.filter_sos", "speechlab.audio.filters.apply_classical"],
        "ganancia_dB": tabla,
        "energia_fuera_de_5ms_pct": {
            "ideal": round(float(100 * np.sum(y_id[lejos] ** 2) / np.sum(y_id ** 2)), 3),
            "bandpass_filtfilt": round(float(100 * np.sum(y_bp[lejos] ** 2) / np.sum(y_bp ** 2)), 3),
        },
    }


# ------------------------------------------------------------------ figura 4
def stft_triplete(traza):
    s = senal_armonica()
    casos = {}
    for kind, snr_obj, perfil in [("hum", 0, "notch"), ("hum", 0, "highpass"),
                                  ("white", 5, "bandpass"), ("pink", 5, "bandpass")]:
        v = generate_noise(kind, len(s), FS, seed=42)
        mezcla = mix_noise(AudioRecord(s, FS), v, snr_obj, seed=42)
        y = apply_classical(mezcla.mixture, perfil).samples
        casos[f"{kind}_{snr_obj}dB_{perfil}"] = {
            "snr_objetivo_dB": snr_obj,
            "snr_realizada_dB": round(mezcla.realized_snr_db, 6),
            "snr_entrada_dB": round(snr_salida(mezcla.clean.samples, mezcla.mixture.samples), 4),
            "snr_salida_dB": round(snr_salida(mezcla.clean.samples, y), 4),
            "ganancia_comun": round(mezcla.gain, 6),
        }
        if kind == "hum" and perfil == "notch":
            panel = (mezcla.clean.samples, mezcla.mixture.samples, y)

    titulos = ["Señal sintética limpia", "Con zumbido de 60 Hz a 0 dB", "Tras el filtro notch de 60 Hz"]
    especs = []
    for x in panel:
        f, t, z = signal.stft(x, FS, window="hann", nperseg=N_FFT, noverlap=N_FFT - HOP,
                              boundary="zeros", padded=True)
        especs.append((f, t, 20 * np.log10(np.abs(z) + 1e-8)))
    vmax = max(e[2].max() for e in especs)
    fig, ejes = plt.subplots(3, 1, figsize=(6.6, 7.2), sharex=True)
    for ax, (f, t, db), titulo in zip(ejes, especs, titulos):
        im = ax.pcolormesh(t, f, db, vmin=vmax - 80, vmax=vmax, cmap="magma", shading="auto")
        ax.set_ylim(0, 1200)
        ax.set_ylabel("Frecuencia [Hz]")
        ax.set_title(titulo, fontsize=11)
    ejes[-1].set_xlabel("Tiempo [s]")
    fig.tight_layout()
    fig.colorbar(im, ax=ejes, location="right", shrink=0.9, label="Magnitud [dB]")
    guardar(fig, "fig_04_stft_limpia_ruido_filtro")

    pruebas, ganancias = [], []
    for kind in ("white", "pink", "hum", "impulsive"):
        for obj in (-5, 0, 5, 10, 20):
            m = mix_noise(AudioRecord(s, FS), generate_noise(kind, len(s), FS, seed=3), obj, seed=3)
            pruebas.append(abs(m.realized_snr_db - obj))
            ganancias.append(m.gain)
    traza["stft_y_snr"] = {
        "funciones": ["speechlab.audio.noise.mix_noise", "speechlab.audio.filters.apply_classical",
                      "scipy.signal.stft (Hann 512, salto 128; mismos parámetros que stft.py)"],
        "senal": "armónica sintética f0 = 150 Hz, 20 armónicos, 2 s, pico 0,5 (no es voz)",
        "casos": casos,
        "error_max_snr_realizada_dB": float(max(pruebas)),
        "pares_snr_probados": len(pruebas),
        "ganancia_comun_min": round(float(min(ganancias)), 6),
        "pares_con_ganancia_menor_que_1": sum(g < 1 for g in ganancias),
    }


# ------------------------------------------------------------------ figura 5
def pcm(traza):
    t = np.arange(FS) / FS
    seno = (0.9 * np.sin(2 * np.pi * 441 * t)).astype(np.float32)
    armonica = senal_armonica()
    filas = []
    for b in (4, 8, 16):
        q, xh, recortes = quantize(seno, b)
        sqnr = 10 * np.log10(np.mean(seno.astype(np.float64) ** 2) /
                             np.mean((seno.astype(np.float64) - xh) ** 2))
        teorica = 6.02 * b + 1.76 + 20 * np.log10(0.9)
        qa, _, _ = quantize(armonica, b)
        bits = serialize(qa, b)
        assert np.array_equal(deserialize(bits, b), qa)
        filas.append({"bits": b, "niveles": 2 ** b, "sqnr_seno_dB": round(float(sqnr), 3),
                      "sqnr_teorica_dB": round(float(teorica), 3), "recortes": recortes,
                      "entropia_seno": round(entropy(q), 4), "entropia_armonica": round(entropy(qa), 4),
                      "bits_serializados_2s": int(len(bits))})
    b = [r["bits"] for r in filas]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(6.6, 3.2))
    ax1.plot(b, [r["sqnr_teorica_dB"] for r in filas], "--", color=GRIS, label="6,02b + 1,76 + 20 log A")
    ax1.plot(b, [r["sqnr_seno_dB"] for r in filas], "o", color=AZUL, label="Medida (seno)")
    ax1.set_xlabel("Bits por muestra b")
    ax1.set_ylabel("SQNR [dB]")
    ax1.set_xticks(b)
    ax1.grid(alpha=0.35)
    ax1.legend(loc="upper center", bbox_to_anchor=(0.5, -0.25), frameon=False, fontsize=9.5)
    ax2.plot(b, b, "--", color=GRIS, label="Cota H = b")
    ax2.plot(b, [r["entropia_seno"] for r in filas], "o-", color=AZUL, label="Seno")
    ax2.plot(b, [r["entropia_armonica"] for r in filas], "s-", color=VERDE, label="Armónica")
    ax2.set_xlabel("Bits por muestra b")
    ax2.set_ylabel("H(Q) [bits/muestra]")
    ax2.set_xticks(b)
    ax2.grid(alpha=0.35)
    ax2.legend(loc="upper center", bbox_to_anchor=(0.5, -0.25), ncol=3, frameon=False, fontsize=9.5)
    fig.tight_layout(w_pad=2)
    guardar(fig, "fig_05_pcm_sqnr_entropia")

    tasas = {f"{fs // 1000}k_{bb}b": fs * bb for fs in (4000, 8000, 16000) for bb in (4, 8, 16)}
    # Aliasing: seno de 5 kHz llevado a 8 kHz sin y con filtro anti-aliasing.
    x5 = np.sin(2 * np.pi * 5000 * t)
    directo = x5[::2]
    filtrado = signal.resample_poly(x5, 1, 2)
    f8 = np.fft.rfftfreq(len(directo), 1 / 8000)
    pico = float(f8[np.argmax(np.abs(np.fft.rfft(directo)))])
    atenuacion = 10 * np.log10(np.mean(filtrado[200:-200] ** 2) / np.mean(directo ** 2))
    traza["pcm"] = {"funciones": ["speechlab.audio.pcm.quantize", "speechlab.audio.pcm.serialize",
                                  "speechlab.audio.information.entropy"],
                    "filas": filas, "tasas_bps": tasas,
                    "aliasing_5kHz_a_8kHz": {"pico_sin_filtro_Hz": pico,
                                            "atenuacion_con_resample_poly_dB": round(float(atenuacion), 2)}}


# ------------------------------------------------------------------ figura 6
def capacidad_fig(traza):
    snr = np.linspace(-10, 40, 501)
    fig, ax = plt.subplots(figsize=(6.6, 3.8))
    for B, color in ((4000, NARANJA), (8000, AZUL), (16000, VERDE)):
        ax.semilogy(snr, [capacity(B, s) / 1000 for s in snr], color=color, lw=1.6,
                    label=f"C con B = {B // 1000} kHz")
    for R, txt in ((256000, "PCM 16 kHz × 16 b"), (64000, "PCM 8 kHz × 8 b")):
        ax.axhline(R / 1000, color=GRIS, ls="--", lw=1)
        ax.text(-9.5, R / 1000 * 1.08, txt, fontsize=9.5, color="#404040")
    c_ej = capacity(8000, 20)
    ax.plot([20], [c_ej / 1000], "o", color=ROJO,
            label=f"B = 8 kHz, 20 dB: {c_ej / 1000:.1f} kbit/s".replace(".", ","))
    ax.set_ylim(top=900)
    ax.set_xlabel("SNR del enlace [dB]")
    ax.set_ylabel("Capacidad [kbit/s]")
    ax.grid(alpha=0.35, which="both")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.18), ncol=2, frameon=False, fontsize=10)
    guardar(fig, "fig_06_capacidad_shannon")

    directa = 8000 * np.log2(1 + 10 ** (20 / 10))
    casos = []
    for B, s, R in [(8000, 20, 256000), (8000, 20, 64000), (16000, 30, 256000), (16000, 30, 64000),
                    (4000, 10, 32000)]:
        C = capacity(B, s)
        casos.append({"B_Hz": B, "snr_enlace_dB": s, "R_bps": R, "C_bps": round(C, 3),
                      "R_sobre_C": round(R / C, 4), "factible_en_principio": bool(R <= C)})
    traza["capacidad"] = {"funcion": "speechlab.audio.information.capacity",
                          "C_8kHz_20dB_bps": c_ej, "C_formula_directa_bps": float(directa),
                          "diferencia_bps": abs(c_ej - float(directa)), "casos": casos}


# ------------------------------------------------------- datos reales y figura 7
NOMBRES_RUIDO = {"white": "blanco", "pink": "rosa", "hum": "zumbido", "impulsive": "impulsivo"}


def leer_jsonl(path):
    return [json.loads(linea) for linea in Path(path).read_text(encoding="utf-8").splitlines() if linea.strip()]


def mapear(ruta, datos):
    """Ruta Linux guardada en un manifiesto -> la misma ruta bajo la carpeta de datos accesible aquí."""
    ruta = str(ruta)
    return Path(datos) / ruta.split("/data/", 1)[1] if "/data/" in ruta else Path(ruta)


def datos_reales(traza, datos, commit_datos):
    """Resume los manifiestos smoke reales (LibriSpeech) y dibuja una conversación de prueba."""
    base = Path(datos) / "manifests" / "smoke"
    resumen = {"origen": str(datos), "commit": commit_datos,
               "audit": json.loads((base / "audit.json").read_text(encoding="utf-8")),
               "particiones": {}, "conversaciones": {}, "ruido": {}}
    for split in ("train", "dev", "test"):
        filas = leer_jsonl(base / f"{split}.jsonl")
        duraciones = [f["duration_s"] for f in filas]
        resumen["particiones"][split] = {
            "enunciados": len(filas), "hablantes": len({f["speaker_id"] for f in filas}),
            "horas": round(sum(duraciones) / 3600, 3), "media_s": round(float(np.mean(duraciones)), 2)}
        conv = leer_jsonl(base / f"conversations_{split}.jsonl")
        largos = [c["duration_s"] for c in conv]
        turnos = [len(c["segments"]) for c in conv]
        snrs = [c["snr_db"] for c in conv]
        resumen["conversaciones"][split] = {
            "n": len(conv), "hablantes": sorted(c["speaker_count"] for c in conv),
            "turnos": [min(turnos), max(turnos)],
            "duracion_s": [round(min(largos), 1), round(max(largos), 1)],
            "duracion_media_s": round(float(np.mean(largos)), 1),
            "snr_db": [round(min(snrs), 1), round(max(snrs), 1)],
            "error_max_snr_db": float(max(abs(c["realized_snr_db"] - c["snr_db"]) for c in conv)),
            "ruido": sorted({c["noise_category"] for c in conv})}
        ruido = leer_jsonl(base / f"noise_{split}.jsonl")
        resumen["ruido"][split] = {"archivos": len(ruido), "categorias": sorted({r["category"] for r in ruido})}
    descargas = json.loads((Path(datos) / "download_manifest.json").read_text(encoding="utf-8"))
    resumen["descargas"] = {nombre: {"bytes": d.get("bytes"), "estado": d.get("status"),
                                     "md5_publicador": d.get("publisher_checksum_verified")}
                            for nombre, d in descargas.items()}

    # Conversación de prueba con dos hablantes y más turnos (desempate por identificador).
    prueba = leer_jsonl(base / "conversations_test.jsonl")
    elegida = max((c for c in prueba if c["speaker_count"] == 2),
                  key=lambda c: (len(c["segments"]), c["recording_id"]))
    limpio, fs = sf.read(str(mapear(elegida["clean_path"], datos)), dtype="float32")
    ruidoso, _ = sf.read(str(mapear(elegida["noisy_path"], datos)), dtype="float32")
    orden = list(dict.fromkeys(s["speaker_id"] for s in elegida["segments"]))
    colores = [AZUL, VERDE, NARANJA, ROJO, "#7a4fbf", GRIS]
    ruido_es = NOMBRES_RUIDO.get(elegida["noise_category"], elegida["noise_category"])
    fig, ejes = plt.subplots(4, 1, figsize=(6.6, 8.4), sharex=True, layout="constrained",
                             gridspec_kw={"height_ratios": [0.55, 1, 1, 1.5]})
    for s in elegida["segments"]:
        k = orden.index(s["speaker_id"])
        ejes[0].barh(k, s["end_s"] - s["start_s"], left=s["start_s"], height=0.6, color=colores[k])
    ejes[0].set_yticks(range(len(orden)), [f"Hablante {k + 1}" for k in range(len(orden))])
    ejes[0].invert_yaxis()
    ejes[0].set_title("Turnos de referencia", fontsize=11)
    tope = 1.05 * float(max(np.max(np.abs(limpio)), np.max(np.abs(ruidoso))))
    paso = fs // 100  # envolvente mínima y máxima cada 10 ms
    for ax, x, titulo in ((ejes[1], limpio, "Señal limpia"),
                          (ejes[2], ruidoso, f"Con ruido {ruido_es} a {elegida['snr_db']:.1f} dB".replace(".", ","))):
        bloques = x[: len(x) // paso * paso].reshape(-1, paso)
        t = (np.arange(len(bloques)) + 0.5) * paso / fs
        for s in elegida["segments"]:
            ax.axvspan(s["start_s"], s["end_s"], color=colores[orden.index(s["speaker_id"])], alpha=0.15, lw=0)
        ax.fill_between(t, bloques.min(1), bloques.max(1), color="#404040", lw=0)
        ax.set_ylim(-tope, tope)
        ax.set_ylabel("Amplitud")
        ax.set_title(titulo, fontsize=11)
    f, t, z = signal.stft(ruidoso, fs, window="hann", nperseg=N_FFT, noverlap=N_FFT - HOP)
    db = 20 * np.log10(np.abs(z) + 1e-8)
    imagen = ejes[3].pcolormesh(t, f / 1000, db, vmin=db.max() - 80, vmax=db.max(), cmap="magma",
                                shading="auto", rasterized=True)
    ejes[3].set_ylabel("Frecuencia [kHz]")
    ejes[3].set_xlabel("Tiempo [s]")
    ejes[3].set_title("STFT de la señal con ruido (Hann 512, salto 128)", fontsize=11)
    fig.colorbar(imagen, ax=ejes, location="bottom", shrink=0.6, label="Magnitud [dB]")
    guardar(fig, "fig_07_conversacion_prueba")
    resumen["conversacion_figura"] = {
        "recording_id": elegida["recording_id"], "hablantes": elegida["speaker_count"],
        "turnos": len(elegida["segments"]), "duracion_s": round(elegida["duration_s"], 2),
        "snr_db": round(elegida["snr_db"], 3), "snr_realizada_db": round(elegida["realized_snr_db"], 6),
        "ruido": elegida["noise_category"], "noise_id": elegida["noise_id"], "ganancia": elegida["gain"],
        "fuentes": [s["source_utt_id"] for s in elegida["segments"]]}
    traza["datos_smoke"] = resumen


# ------------------------------------------- modelos entrenados, experimentos y figuras 8-9
RAMAS = {"raw": "Sin mejora", "classical": "Clásica", "dae": "Autoencoder"}
COLOR_RAMA = {"raw": GRIS, "classical": NARANJA, "dae": AZUL}
RUIDOS_E1 = {"white": "Ruido blanco", "hum": "Zumbido de 60 Hz", "environment": "Impulsivo (prueba)"}


def leer_csv(path):
    import csv

    path = Path(path)
    if not path.exists() or not path.read_text(encoding="utf-8").strip().strip('"'):
        return []
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def numero(valor):
    """Celda de CSV -> float, o None si está vacía o no es un número."""
    try:
        x = float(valor)
    except (TypeError, ValueError):
        return None
    return None if np.isnan(x) else x


def verdad(valor):
    return str(valor).strip().lower() in ("true", "1")


def a_clon(ruta, clon):
    """Ruta Linux del clon de WSL (absoluta o relativa a su raíz) -> la misma ruta vista desde aquí."""
    ruta = str(ruta)
    if "/NoiseASR/" in ruta:
        return Path(clon) / ruta.split("/NoiseASR/", 1)[1]
    return Path(ruta) if ruta.startswith("/") else Path(clon) / ruta  # run_demo imprime rutas relativas


def wer_kaldi(texto):
    """Línea de Kaldi «%WER 18,7 [ 3776 / 20138, 412 ins, 538 del, 2826 sub ] .../wer_14_0.0»."""
    import re

    m = re.match(r"%WER\s+([\d.]+)\s+\[\s*(\d+)\s*/\s*(\d+),\s*(\d+)\s+ins,\s*(\d+)\s+del,\s*(\d+)\s+sub\s*\]\s*(\S*)",
                 texto.strip())
    if not m:
        return None
    fila = {"wer": float(m[1]) / 100, "errores": int(m[2]), "palabras": int(m[3]), "ins": int(m[4]),
            "del": int(m[5]), "sub": int(m[6]), "archivo": m[7]}
    escala = re.search(r"wer_(\d+)_([\d.]+)$", m[7])
    if escala:
        fila.update(peso_lm=int(escala[1]), penalizacion=float(escala[2]))
    return fila


def entrenamiento(traza, clon):
    art = Path(clon) / "artifacts" / "smoke"
    leer = lambda p: json.loads(p.read_text(encoding="utf-8"))  # noqa: E731
    dae, hab = leer_csv(art / "dae" / "history.csv"), leer_csv(art / "speaker" / "history.csv")
    if not dae or not hab:
        print("Sin historiales de entrenamiento en", art)
        return
    cal = leer(art / "speaker" / "calibration.json")
    mejor_dae = min(dae, key=lambda f: float(f["selection_score"]))
    mejor_hab = min(hab, key=lambda f: float(f["selection_score"]))
    man_dae, man_hab = leer(art / "dae" / "training_manifest.json"), leer(art / "speaker" / "training_manifest.json")
    elegido = next(s for s in cal["scores"] if abs(s["threshold"] - cal["threshold"]) < 1e-9)
    modelos = {
        "dae": {"epocas": len(dae), "epocas_max": man_dae["config"]["dae"]["epochs"],
                "mejor_epoca": int(mejor_dae["epoch"]) + 1, "val_loss": float(mejor_dae["val_loss"]),
                "snr_entrada_db": numero(mejor_dae["validation_snr_input_db"]),
                "snr_salida_db": numero(mejor_dae["validation_snr_output_db"]),
                "segundos_por_epoca": round(float(np.mean([float(f["wall_s"]) for f in dae])), 1),
                "snr_salida_por_epoca": [round(numero(f["validation_snr_output_db"]), 3) for f in dae],
                "max_steps": man_dae.get("max_steps"), "enunciados": len(man_dae["training_source_ids"])},
        "speaker": {"epocas": len(hab), "epocas_max": man_hab["config"]["speaker"]["epochs"],
                    "paciencia": man_hab["config"]["speaker"]["patience"],
                    "mejor_epoca": int(mejor_hab["epoch"]) + 1, "eer": float(mejor_hab["selection_score"]),
                    "max_steps": man_hab.get("max_steps"), "hablantes": len(man_hab.get("classes") or [])},
        "agrupamiento": {"umbral": round(cal["threshold"], 3), "der_dev": elegido["der"],
                         "error_conteo_dev": elegido["count_mae"], "seleccion": cal["selection"],
                         "rejilla": [[round(s["threshold"], 3), s["der"], s["count_mae"]] for s in cal["scores"]],
                         "ajustado_con_prueba": cal.get("test_tuned")},
    }
    decode = Path(clon) / "runtime" / "kaldi" / "smoke" / "exp" / "tri1" / "decode_dev"
    if (art / "asr" / "metadata.json").exists():
        meta = leer(art / "asr" / "metadata.json")
        asr = {"kaldi_commit": meta["kaldi_commit"], "decode": meta["decode"], "hojas": 2000, "gaussianas": 10000}
        def leer_wer(archivo):
            linea = next((x for x in archivo.read_text(encoding="utf-8").splitlines() if x.startswith("%WER")), "")
            return wer_kaldi(f"{linea} {archivo.name}") if linea else None

        mejor = decode / "scoring_kaldi" / "best_wer"
        if mejor.exists():
            asr["mejor_dev"] = wer_kaldi(mejor.read_text(encoding="utf-8"))
        else:  # local/score.sh de mini_librispeech deja un wer_<peso LM>_<penalización> por combinación
            filas = [f for f in map(leer_wer, sorted(decode.glob("wer_*_*"))) if f]
            if filas:
                asr["mejor_dev"] = min(filas, key=lambda f: f["wer"])
                asr["rejilla_dev"] = len(filas)
        defecto = decode / f"wer_{int(meta['decode']['lm_weight'])}_{meta['decode']['word_insertion_penalty']:.1f}"
        if defecto.exists():
            asr["defecto_dev"] = leer_wer(defecto)
        modelos["asr"] = asr
    if (art / "validated.json").exists():
        val = leer(art / "validated.json")
        modelos["validacion"] = {"grabacion": val.get("reference_provenance"),
                                 "ramas": {k: {m: v.get(m) for m in ("wer", "der", "count_error")}
                                           for k, v in val["scores"].items()}}
    traza["modelos"] = modelos

    fig, ejes = plt.subplots(2, 2, figsize=(6.8, 5.6), layout="constrained")
    ep = [int(f["epoch"]) + 1 for f in dae]
    ax = ejes[0, 0]
    ax.plot(ep, [float(f["train_loss"]) for f in dae], color=AZUL, label="Entrenamiento")
    ax.plot(ep, [float(f["val_loss"]) for f in dae], color=VERDE, label="Desarrollo")
    ax.set(title="Autoencoder: pérdida L1", xlabel="Época", ylabel="Pérdida")
    ax.legend(fontsize=9, frameon=False)
    ax = ejes[0, 1]
    ax.plot(ep, [numero(f["validation_snr_output_db"]) for f in dae], "o-", ms=3, color=AZUL, label="Salida")
    ax.axhline(numero(dae[0]["validation_snr_input_db"]), color=GRIS, ls="--", label="Entrada")
    ax.set(title="Autoencoder: SNR en desarrollo", xlabel="Época", ylabel="SNR [dB]")
    ax.legend(fontsize=9, frameon=False)
    ax = ejes[1, 0]
    ax.plot([int(f["epoch"]) + 1 for f in hab], [100 * float(f["selection_score"]) for f in hab], "o-", ms=3,
            color=NARANJA)
    ax.set(title="Hablante: EER en desarrollo", xlabel="Época", ylabel="EER [%]")
    ax = ejes[1, 1]
    um = [s[0] for s in modelos["agrupamiento"]["rejilla"]]
    ax.plot(um, [100 * s[1] for s in modelos["agrupamiento"]["rejilla"]], "o-", ms=3, color=ROJO, label="DER")
    ax.axvline(modelos["agrupamiento"]["umbral"], color=GRIS, ls=":")
    ax.set(title="Umbral de agrupamiento", xlabel="Umbral τ", ylabel="DER [%]")
    ax2 = ax.twinx()
    ax2.plot(um, [s[2] for s in modelos["agrupamiento"]["rejilla"]], "s--", ms=3, color=VERDE, label="Error de conteo")
    ax2.set_ylabel("Error de conteo")
    ax.legend(handles=ax.get_lines()[:1] + ax2.get_lines(), fontsize=9, frameon=False, loc="upper right")
    guardar(fig, "fig_08_entrenamiento")


def corridas(clon):
    """Corridas del benchmark con reporte escrito (completas, o rehechas como parciales)."""
    base = Path(clon) / "results"
    salida = []
    for run in sorted(p for p in base.iterdir() if p.is_dir()) if base.exists() else []:
        if not (run / "aggregate.csv").exists():
            continue
        salida.append({"run": run.name, "ruta": run, "agregado": leer_csv(run / "aggregate.csv"),
                       "filas": leer_csv(run / "per_recording.csv"),
                       "fallas": json.loads((run / "failures.json").read_text(encoding="utf-8")),
                       "parcial": (run / "PARTIAL").exists(), "e5": (run / "theoretical_capacity.csv").exists()})
    return salida


def experimentos(traza, clon):
    runs = corridas(clon)
    resumen = {}
    for exp in ("E0", "E1", "E3"):
        candidatas = [r for r in runs if any(f.get("experiment_id") == exp for f in r["filas"])]
        if not candidatas:
            continue
        # La corrida con más filas del experimento; a igualdad, la completa y luego la más reciente.
        r = max(candidatas, key=lambda r: (sum(f.get("experiment_id") == exp for f in r["filas"]),
                                           not r["parcial"], r["run"]))
        filas = [f for f in r["filas"] if f.get("experiment_id") == exp]
        fallas = [x for x in r["fallas"] if x.get("experiment_id") == exp]
        codigos = {}
        for x in fallas:
            e = x.get("error")
            codigo = e.get("code") if isinstance(e, dict) else str(e).split(":")[0]
            codigos[codigo] = codigos.get(codigo, 0) + 1
        agregado = []
        for a in r["agregado"]:
            if a.get("experiment_id") != exp:
                continue
            fila = {"condicion": a["condition"], "referencia": verdad(a["oracle_turns"]), "rama": a["branch"],
                    "grabaciones": int(float(a["recordings"])), "wer": numero(a["wer"]), "der": numero(a["der"]),
                    "palabras": numero(a["wer_N"]), "segundos_ref": numero(a["der_ref_seconds"]),
                    "error_conteo": numero(a["count_mae"]), "conteo_exacto": numero(a["count_exact"]),
                    "rtf": numero(a["mean_rtf"]), "snr_salida_db": numero(a["mean_snr_out"])}
            if exp == "E1":
                ruido, snr = a["condition"].rsplit("_", 1)
                fila.update(ruido=ruido, snr_db=float(snr.removesuffix("dB")))
            if exp == "E3":
                fs, bits, ruido = a["condition"].split("_")
                fila.update(fs=int(fs.removesuffix("Hz")), bits=int(bits.removesuffix("bit")),
                            snr_db=None if ruido == "None" else float(ruido))
            agregado.append(fila)
        resumen[exp] = {"run": r["run"], "parcial": r["parcial"], "filas": len(filas),
                        "grabaciones": len({f["recording_id"] for f in filas}),
                        "completas": sum(f.get("status") == "completed" for f in filas),
                        "fallas": len(fallas), "codigos_falla": codigos, "agregado": agregado}
        predichas = [f for f in filas if f.get("status") == "completed" and not verdad(f["oracle_turns"])]
        # RTF medio por rama con turnos predichos (cada fila es una grabación en una condición).
        resumen[exp]["rtf_ramas"] = {
            rama: float(np.mean(v)) for rama in RAMAS
            if (v := [numero(f["rtf"]) for f in predichas if f["branch"] == rama and numero(f["rtf"]) is not None])}
        if exp == "E1":
            grupos = {}
            for f in predichas:
                grupos.setdefault(f"{f['condition']}|{f['branch']}", []).append(f)
            resumen[exp]["ic95"] = {
                clave: {"wer": ic_bootstrap(g, ("wer_S", "wer_D", "wer_I"), "wer_N"),
                        "der": ic_bootstrap(g, ("der_miss", "der_fa", "der_conf"), "der_ref_seconds")}
                for clave, g in grupos.items()}
        if exp == "E0":
            conteo = {}
            for f in predichas:
                ref, pred = numero(f.get("ref_speaker_count")), numero(f.get("pred_speaker_count"))
                if ref is not None and pred is not None:
                    clave = f"{int(ref)}|{int(pred)}"
                    conteo.setdefault(f["branch"], {}).setdefault(clave, 0)
                    conteo[f["branch"]][clave] += 1
            resumen[exp]["conteo"] = conteo
        if exp in ("E1", "E3"):
            # Partes de la DER y conteo de hablantes por condición y rama (turnos predichos).
            partes = {}
            for f in filas:
                if f.get("status") != "completed" or verdad(f["oracle_turns"]):
                    continue
                p = partes.setdefault(f"{f['condition']}|{f['branch']}", dict.fromkeys(
                    ("omitida", "falsa_alarma", "confusion", "voz_s", "audio_s", "hablantes_pred", "hablantes_ref"),
                    0.0))
                for clave, campo in (("omitida", "der_miss"), ("falsa_alarma", "der_fa"), ("confusion", "der_conf"),
                                     ("voz_s", "der_ref_seconds"), ("audio_s", "duration"),
                                     ("hablantes_pred", "pred_speaker_count"), ("hablantes_ref", "ref_speaker_count")):
                    p[clave] += numero(f.get(campo)) or 0.0
            resumen[exp]["der_partes"] = {k: {c: round(v, 3) for c, v in p.items()} for k, p in partes.items()}
        if exp == "E0":
            # cpWER no está en aggregate.csv: promedio por grabación desde per_recording.csv.
            cp = {}
            for f in filas:
                if f.get("status") == "completed" and numero(f.get("cpwer")) is not None:
                    cp.setdefault(f"{f['branch']}|{verdad(f['oracle_turns'])}", []).append(numero(f["cpwer"]))
            resumen[exp]["cpwer_medio"] = {k: float(np.mean(v)) for k, v in cp.items()}
            ic = r["ruta"] / "paired_confidence_intervals.json"
            if ic.exists():
                intervalos = json.loads(ic.read_text(encoding="utf-8"))
                # Claves como "('E0', 'clean', False)" (o np.False_ con NumPy 2).
                resumen[exp]["raw_menos_dae"] = {
                    str("True" in clave): valor for clave, valor in intervalos.items()
                    if "'E0'" in clave and "'clean'" in clave}
    e5 = [r["run"] for r in runs if r["e5"]]
    if e5:
        resumen["E5"] = {"run": e5[-1]}
    traza["experimentos"] = resumen
    if "E1" in resumen:
        figura_e1(resumen["E1"])
    if "E3" in resumen:
        figura_e3(resumen["E3"])
    if "E0" in resumen and resumen["E0"].get("conteo"):
        figura_conteo_rtf(resumen)


def ic_bootstrap(filas, errores, total, replicas=1000, semilla=42):
    """IC del 95 % de una tasa sumada (errores / total), remuestreando grabaciones con reemplazo.

    Mismas réplicas y semilla que benchmark.bootstrap_replicates y seed de configs/smoke.yaml.
    """
    e = np.array([sum(numero(f.get(c)) or 0.0 for c in errores) for f in filas])
    n = np.array([numero(f.get(total)) or 0.0 for f in filas])
    if len(e) < 2 or n.sum() <= 0:
        return None
    idx = np.random.default_rng(semilla).integers(0, len(e), (replicas, len(e)))
    den = n[idx].sum(axis=1)
    valores = e[idx].sum(axis=1)[den > 0] / den[den > 0]
    return [float(x) for x in np.quantile(valores, [0.025, 0.975])]


def figura_e3(e3):
    pred = [a for a in e3["agregado"] if not a["referencia"] and a["wer"] is not None]
    colores = {4000: NARANJA, 8000: VERDE, 16000: AZUL}
    fig, ejes = plt.subplots(2, 3, figsize=(7.2, 5.0), sharex=True, sharey=True, layout="constrained")
    for fila_ax, (snr, titulo_fila) in enumerate(((None, "sin ruido"), (5.0, "ruido blanco a 5 dB"))):
        for col, (rama, etiqueta) in enumerate(RAMAS.items()):
            ax = ejes[fila_ax, col]
            for fs, color in colores.items():
                puntos = sorted((fs * a["bits"] / 1000, 100 * a["wer"]) for a in pred
                                if a["rama"] == rama and a["fs"] == fs and a["snr_db"] == snr)
                if puntos:
                    ax.plot(*zip(*puntos), "o-", lw=2, ms=4.5, color=color, label=f"fs = {fs // 1000} kHz")
            ax.set_xscale("log", base=2)
            ax.set_xticks([16, 32, 64, 128, 256], ["16", "32", "64", "128", "256"])
            ax.set_ylim(0, 100)
            ax.grid(alpha=0.35)
            ax.set_title(f"{etiqueta}, {titulo_fila}", fontsize=9.5)
            if col == 0:
                ax.set_ylabel("WER [%]")
            if fila_ax == 1:
                ax.set_xlabel("Tasa PCM R [kbit/s]")
    ejes[0, 0].legend(fontsize=8.5, frameon=False, loc="lower left")
    guardar(fig, "fig_10_e3_tasa_wer")


def figura_conteo_rtf(resumen):
    conteo = resumen["E0"]["conteo"]
    pares = [tuple(map(int, k.split("|"))) for c in conteo.values() for k in c]
    reales = sorted({r for r, _ in pares})
    predichos = list(range(1, max(p for _, p in pares) + 1))
    fig, ejes = plt.subplot_mosaic([["raw", "classical", "dae"], ["rtf", "rtf", "rtf"]], figsize=(7.2, 5.6),
                                   layout="constrained", height_ratios=[1, 1.15])
    for rama, etiqueta in RAMAS.items():
        ax = ejes[rama]
        m = np.array([[conteo.get(rama, {}).get(f"{r}|{p}", 0) for p in predichos] for r in reales])
        ax.imshow(m, cmap="Blues", vmin=0, vmax=max(1, m.max()))
        for i in range(len(reales)):
            for j in range(len(predichos)):
                ax.text(j, i, str(m[i, j]), ha="center", va="center", fontsize=11,
                        color="white" if m[i, j] > m.max() / 2 else "#202020")
        ax.set_xticks(range(len(predichos)), predichos)
        ax.set_yticks(range(len(reales)), reales)
        ax.set_xlabel("Hablantes estimados")
        if rama == "raw":
            ax.set_ylabel("Hablantes reales")
        exactas = sum(m[i, j] for i, r in enumerate(reales) for j, p in enumerate(predichos) if r == p)
        ax.set_title(f"{etiqueta}: {exactas} de {m.sum()}", fontsize=10)
    ax = ejes["rtf"]
    exps = [x for x in ("E0", "E1", "E3") if resumen.get(x, {}).get("rtf_ramas")]
    ancho = 0.26
    for k, (rama, etiqueta) in enumerate(RAMAS.items()):
        valores = [resumen[x]["rtf_ramas"].get(rama, np.nan) for x in exps]
        barras = ax.bar(np.arange(len(exps)) + (k - 1) * ancho, valores, ancho, color=COLOR_RAMA[rama], label=etiqueta)
        ax.bar_label(barras, fontsize=8.5, padding=2, labels=[f"{v:.2f}".replace(".", ",") for v in valores])
    ax.axhline(1, color=ROJO, ls="--", lw=1.5, label="Tiempo real (RTF = 1)")
    ax.set_xticks(range(len(exps)), [f"{x} (turnos predichos)" for x in exps])
    ax.set_ylabel("RTF medio")
    ax.set_ylim(0, 1.3 * max(1.0, max(max(resumen[x]["rtf_ramas"].values()) for x in exps)))  # sitio para la leyenda
    ax.grid(alpha=0.35, axis="y")
    ax.legend(fontsize=8.5, frameon=False, ncol=4, loc="upper left")
    guardar(fig, "fig_11_conteo_rtf")


def figura_e1(e1):
    pred = [a for a in e1["agregado"] if not a["referencia"]]
    ic = e1.get("ic95") or {}
    fig, ejes = plt.subplots(2, 3, figsize=(7.2, 5.2), sharex=True, sharey="row", layout="constrained")
    for col, (ruido, titulo) in enumerate(RUIDOS_E1.items()):
        for fila_ax, (metrica, nombre) in enumerate((("wer", "WER [%]"), ("der", "DER [%]"))):
            ax = ejes[fila_ax, col]
            for rama, etiqueta in RAMAS.items():
                filas = sorted((a for a in pred if a["ruido"] == ruido and a["rama"] == rama and a[metrica] is not None),
                               key=lambda a: a["snr_db"])
                if not filas:
                    continue
                x = [a["snr_db"] for a in filas]
                ax.plot(x, [100 * a[metrica] for a in filas], "o-", lw=2, ms=3.5, color=COLOR_RAMA[rama],
                        label=etiqueta)
                bandas = [(ic.get(f"{a['condicion']}|{rama}") or {}).get(metrica) for a in filas]
                if all(bandas):
                    ax.fill_between(x, [100 * b[0] for b in bandas], [100 * b[1] for b in bandas],
                                    color=COLOR_RAMA[rama], alpha=0.12, lw=0)
            ax.grid(alpha=0.35)
            if fila_ax == 0:
                ax.set_title(titulo, fontsize=10.5)
            if col == 0:
                ax.set_ylabel(nombre)
            if fila_ax == 1:
                ax.set_xlabel("SNR acústica [dB]")
                ax.set_xticks([-10, 0, 10, 20, 30])
    ejes[0, 0].legend(fontsize=8.5, frameon=False)
    guardar(fig, "fig_09_ruido_e1")


def audio_largo(traza, clon):
    log = Path(clon) / "logs" / "tarde_largo_290s.log"
    if not log.exists():
        return
    texto = log.read_text(encoding="utf-8", errors="replace")
    import re

    ruta = re.search(r"Actual result: (\S+) \((\w+)\)", texto)
    segundos = re.search(r"segundos=(\d+)", texto)
    info = {"estado": ruta[2] if ruta else "sin resultado", "segundos_totales": int(segundos[1]) if segundos else None}
    if ruta and a_clon(ruta[1], clon).exists():
        res = json.loads(a_clon(ruta[1], clon).read_text(encoding="utf-8"))
        info["duracion_s"] = res["input"]["duration_s"]
        info["ramas"] = {k: {"estado": b["status"], "segundos": b["metrics"].get("processing_s"),
                             "rtf": b["metrics"].get("rtf"), "hablantes": b.get("speaker_count"),
                             "error": (b.get("error") or {}).get("code")} for k, b in res["branches"].items()}
    traza["audio_largo"] = info


def modelos_y_resultados(traza, clon):
    entrenamiento(traza, clon)
    experimentos(traza, clon)
    audio_largo(traza, clon)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--datos", default=os.environ.get("NOISEASR_DATOS"),
                     help="Carpeta data/ del clon que preparó el perfil smoke (p. ej. \\\\wsl.localhost\\...)")
    cli.add_argument("--commit-datos", default=None, help="Commit con el que se prepararon esos datos")
    cli.add_argument("--clon", default=None,
                     help="Raíz del clon con artifacts/, results/ y logs/; por defecto, la carpeta que contiene --datos")
    args = cli.parse_args()
    traza = {"generado": datetime.now().isoformat(timespec="seconds")}
    commit = subprocess.run(["git", "-C", str(RAIZ), "rev-parse", "--short", "HEAD"],
                            capture_output=True, text=True).stdout.strip()
    traza["entorno"] = {"commit": commit, "python": platform.python_version(),
                        "sistema": platform.platform(), "numpy": np.__version__,
                        "scipy": scipy.__version__, "matplotlib": matplotlib.__version__,
                        "nota": "Entorno Windows de documentación, no el entorno fijado en requirements.lock."}
    flujo_sistema()
    espectros_ruido(traza)
    filtros(traza)
    stft_triplete(traza)
    pcm(traza)
    capacidad_fig(traza)
    if args.datos:
        datos_reales(traza, args.datos, args.commit_datos)
    else:
        print("Sin --datos: no se resume ni dibuja la voz real del perfil smoke")
    clon = args.clon or (str(Path(args.datos).parent) if args.datos else None)
    if clon:
        modelos_y_resultados(traza, clon)
    s = senal_armonica()
    traza["senal_armonica_estadisticas"] = {k: round(v, 6) for k, v in signal_statistics(s).items()}
    TRAZA.parent.mkdir(parents=True, exist_ok=True)
    TRAZA.write_text(json.dumps(traza, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Figuras en {FIG}; trazabilidad en {TRAZA}")


if __name__ == "__main__":
    main()
