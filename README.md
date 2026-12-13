# NoiseASR (SpeechLab)

Proyecto final de **Teoría de la Información y Sistemas de Comunicación** (2025994, grupo 01, 2026-II).
Universidad Nacional de Colombia, sede Bogotá, Facultad de Ingeniería. Docente: Oswaldo Rojas Camacho.

Autores:

- Juan David Ardila Pacheco ([juardilap@unal.edu.co](mailto:juardilap@unal.edu.co))
- Juan Diego Mendoza Torres ([jmendozat@unal.edu.co](mailto:jmendozat@unal.edu.co))

NoiseASR es un laboratorio local de diarización y reconocimiento de voz continua en inglés con ruido.
La misma grabación pasa por tres ramas de mejora y después por la misma cadena de detección de voz,
agrupamiento de hablantes y reconocimiento **Kaldi GMM-HMM**. Así se mide qué aporta cada rama.

Pregunta de investigación: ¿mejora un autoencoder convolucional de eliminación de ruido la diarización y
el reconocimiento frente al filtrado clásico, bajo ruido y degradación digital controlados, y con qué costo
de cómputo y de tasa de transmisión?

## Estado actual

**El sistema funciona de punta a punta en el perfil smoke: los tres modelos están entrenados y E0, E1, E3
y E5 tienen cifras medidas. Es un perfil pequeño, con 2 hablantes de prueba.** Estado al 30 de noviembre
de 2026:

| Parte | Estado |
|---|---|
| Pruebas | 51 unitarias pasan en WSL (Python 3.11.18); la de integración pasa con los modelos |
| Datos smoke | Listos: 2608 enunciados de Mini LibriSpeech, 30 conversaciones y ruido generado |
| Kaldi | Compilado en el commit fijado ([decisión 15](docs/DECISIONS.md)) |
| Modelos en `artifacts/smoke/` | `dae`, `speaker` y `asr` entrenados en el clon de WSL; fuera de Git |
| Validación | `scripts.validate_models` pasó y escribió `artifacts/smoke/validated.json` |
| Experimentos | E0 con 10 conversaciones (30 nov); E1 y E3 con las mismas 10 por condición y turnos predichos (6 dic); E5 |
| Paquete `speechlab/data/` | Reescrito el 29 de noviembre ([decisión 14](docs/DECISIONS.md)) |
| Respaldo | Modelos y resultados empaquetados el 5 de diciembre, fuera de Git |
| Pruebas | El 5 de diciembre: ruff, 51 unitarias, integración, salud y la API de punta a punta con WAV, WebM, MP3 y el simulador, sin fallas; desde el 6, una segunda prueba de integración recorre la API web con WAV y WebM ([verificación](docs/VERIFICATION.md)) |
| Póster | A1 vertical: V1 en `docs/Poster_NoiseASR_A1_v1.pptx` y V2, con la identidad visual de la UNAL, en `docs/Poster_NoiseASR_A1_v2.pptx` |
| Presentación | 11 diapositivas 16:9 con notas en `docs/Presentacion_NoiseASR.pptx` |
| Falta | Demostración con micrófono por los autores (entrega: 7 de diciembre) |

WER con turnos predichos, perfil smoke:

| Prueba | Sin mejora | Clásica | Autoencoder |
|---|---|---|---|
| E0, voz limpia | 20,6 % | 29,8 % | 22,2 % |
| E1, ruido (21 condiciones sumadas) | 65,6 % | 70,4 % | 59,1 % |
| E3, 16 kHz y 16 bits, sin ruido | 20,6 % | 29,8 % | 22,2 % |
| E3, 8 kHz y 8 bits, sin ruido | 56,7 % | 52,7 % | 52,9 % |

En E0, la diferencia entre la señal sin mejora y el autoencoder no es concluyente. Un audio de 290 s pasó
por las tres ramas en 975 s, pero el sistema contó 1 hablante donde había 2. Los modelos no están en Git:
hay que entrenarlos con el procedimiento smoke o copiarlos de `artifacts/smoke/`.

Si falta un modelo, el análisis de voz responde `MODEL_NOT_READY` en lugar de inventar texto. El detalle está en
[estado por etapas](docs/STATUS.md), [registro de verificación](docs/VERIFICATION.md),
[decisiones](docs/DECISIONS.md) y [plan por fases](docs/PLAN_FASES.md). La
[especificación técnica](NOISE_ROBUST_ASR_PROJECT_SPEC.md) completa se conserva.

El paquete `speechlab/data/` faltaba en Git: la regla `data/` de [.gitignore](.gitignore), pensada para la
carpeta de corpus, también lo excluía. Se reescribió a partir de lo que esperan sus consumidores y la regla
quedó anclada a `/data/`. Con él, el perfil smoke da los mismos conteos que el equipo original.

## Flujo del sistema

```text
grabación o archivo -> FFmpeg (mono, 16 kHz) -> canal simulado (LTI + ruido + PCM)
    -> raw | classical | dae
    -> VAD WebRTC -> embeddings TDNN + agrupamiento coseno -> Kaldi GMM-HMM
    -> transcripción por hablante (JSON, TXT, RTTM, CSV) -> métricas (WER, DER, cpWER, SNR, RTF)
```

| Rama | Qué hace |
|---|---|
| `raw` | No modifica la señal |
| `classical` | Butterworth pasa-altos 80 Hz, pasa-banda 100–3800 Hz, notch 60 Hz o máscara FFT ideal |
| `dae` | Autoencoder convolucional sobre log-STFT (Hann 512, salto 128), entrenado con Adam |

## Temas de la asignatura en el código

| Tema | Uso | Módulo |
|---|---|---|
| Energía, potencia y SNR | Mezcla con SNR objetivo y SNR realizada | `speechlab/audio/noise.py`, `information.py` |
| Sistemas LTI y convolución | Canal por respuesta al impulso | `speechlab/audio/channel.py` |
| Fourier, DFT y STFT | Espectrogramas y entrada del autoencoder | `speechlab/audio/stft.py` |
| Filtros ideales y prácticos | Máscara FFT, Butterworth y notch | `speechlab/audio/filters.py` |
| Muestreo | 4, 8 y 16 kHz con anti-aliasing | `speechlab/audio/channel.py` |
| PCM | Cuantización de 4, 8 y 16 bits y serialización | `speechlab/audio/pcm.py` |
| Entropía | Entropía empírica de los índices PCM | `speechlab/audio/information.py` |
| Capacidad de Shannon | C = B log2(1 + SNR) frente a R = fs·b | `speechlab/audio/information.py` |
| Viterbi y GMM-HMM | Decodificación Kaldi y ejemplos didácticos | `speechlab/models/kaldi_adapter.py`, `experiments/algorithms/` |

## Entorno

Usar Ubuntu o WSL2, Python 3.11, un navegador local y un solo worker de Uvicorn. Funciona en CPU y no
necesita claves de API. Las versiones probadas están en `requirements.lock` y el commit de Kaldi en
`artifacts/kaldi_version.txt`. El Python de Windows no es el Python del proyecto.

```bash
sudo apt-get update
sudo apt-get install -y build-essential git cmake ffmpeg sox libsox-fmt-all \
  libsndfile1 libopenblas-dev liblapacke-dev pkg-config gfortran zlib1g-dev automake autoconf libtool wget unzip python3-venv
# Con Python 3.11 instalado:
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.lock
python -m pip install --no-deps -e .
python -m scripts.health
bash scripts/setup_kaldi.sh
```

`requirements.lock` registra versiones instaladas para CPython 3.11 en Linux con PyTorch CPU. Las
dependencias opcionales de Transformers/LLM no se incluyen y el resumen opcional está desactivado.

Si el repositorio está en un disco de Windows montado en WSL, una caché Linux evita lecturas lentas de NTFS:

```bash
bash scripts/bootstrap_linux_runtime.sh
source "$HOME/.cache/speechlab-runtime/.venv/bin/activate"
export SPEECHLAB_KALDI_ROOT="$HOME/.cache/speechlab-runtime/kaldi"
bash scripts/setup_kaldi.sh
```

El código sigue en el repositorio; solo cambia dónde se instala y compila. Para entrenamientos largos es
mejor un clon en el disco Linux. Antes de escalar, revisar el espacio real con `df -h / /mnt/c`.

## Datos

| Corpus | Uso | Licencia |
|---|---|---|
| [Mini LibriSpeech (SLR31)](https://openslr.org/31/) | Perfil smoke | CC BY 4.0 |
| [LibriSpeech (SLR12)](https://openslr.org/12/) | Perfil final | CC BY 4.0 |
| [Recursos de lenguaje (SLR11)](https://openslr.org/11/) | Léxico y trigrama | Dominio público |
| [MUSAN (SLR17)](https://openslr.org/17/) | Ruido ambiental (archivo de unos 11 GB) | Ver términos por archivo |
| [AMI](https://groups.inf.ed.ac.uk/ami/download/) | Reuniones reales (E6) | Licencia del corpus |

Los hablantes de prueba no se usan en entrenamiento ni en desarrollo. El ruido se divide por archivo
original y una categoría completa queda fuera para prueba. Los corpus van en `data/` y no se suben a Git.
Detalles en [datos y procedencia](docs/DATA.md).

## Procedimiento smoke

Las etapas van en orden. Escalar al perfil final solo después de pasar smoke.

Sin MUSAN (unos 11 GB), usar `--datasets librispeech lm` al descargar y `--noise-source generated` al
preparar. Así se prepararon los datos del preinforme; el ruido generado se declara como tal en los resultados.

```bash
python -m scripts.download_data --profile smoke --datasets librispeech musan lm
python -m scripts.prepare_data --profile smoke
python -m scripts.generate_conversations --profile smoke
bash scripts/train_asr.sh --profile smoke --jobs 2
python -m speechlab.training.train_dae --config configs/smoke.yaml --device auto
python -m speechlab.training.train_speaker --config configs/smoke.yaml --device auto
python -m scripts.tune_diarization --config configs/smoke.yaml
python -m scripts.validate_models --profile smoke
python -m pytest -q
python -m scripts.run_demo --profile smoke --audio /path/to/actual/held-out.wav
python -m speechlab.evaluation.benchmark --config configs/smoke.yaml --experiments E0 --limit 1
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1
```

Abrir [la página local](http://127.0.0.1:8000). El estado de salud muestra los modelos que faltan. Se
pueden subir archivos sin modelos, pero el análisis de voz falla en vez de devolver texto inventado.

Atajos: `make setup`, `make data-smoke`, `make train-smoke`, `make test`, `make demo AUDIO=/path/file.wav`,
`make benchmark`, `make serve` y `make health`. Para la caché Linux, definir `PYTHON=/path/to/python`.

## Entrenamiento y modelos

Los programas de entrenamiento aceptan `--config`, `--device`, `--seed`, `--resume` (solo `last.pt`
local de confianza) y `--output`. `--max-steps` es un límite de prueba por época, no el entrenamiento
completo. Un entrenamiento nuevo no sobrescribe un bundle existente.

- **Autoencoder (dae):** STFT Hann de 512 puntos, salto 128, recortes de 32 768 muestras, entrada
  264×264, cuello de botella 4:1, pérdida L1 sobre log-magnitud con máscara, fase ruidosa y
  reconstrucción con la duración exacta. Optimizador Adam.
- **Hablante:** TDNN sobre 40 bandas mel, vectores unitarios de 128 dimensiones, selección por EER con
  hablantes no vistos. Optimizador Adam.
- **Kaldi:** monofonos, alineamiento, trifonos con deltas y grafo con trigrama pequeño. Usa
  re-estimación de máxima verosimilitud, no Adam.

Se necesitan `artifacts/<profile>/{dae,speaker}/inference.pt`, `training_manifest.json` y
`artifacts/<profile>/asr/` con `final.mdl`, `tree`, `HCLG.fst`, `words.txt`, `mfcc.conf`, léxico y
`metadata.json`. Ver la [ficha de modelos](docs/MODEL_CARD.md).

## Pruebas y experimentos

```bash
python -m pytest -q -m 'not integration'
python -m pytest -q -m integration
python -m ruff check app speechlab scripts experiments tests
python -m scripts.dsp_demo
```

Las pruebas de integración necesitan modelos entrenados y voz con licencia; sin ellos se omiten.
`tests/integration/test_api_real.py` sube una conversación de prueba en WAV y en WebM (el formato del
micrófono del navegador) a la misma API que usa la página y revisa las tres ramas, las exportaciones, la
puntuación contra la referencia y el borrado. Las pruebas
no descargan corpus. La demostración DSP usa senos sintéticos y no dice nada del reconocimiento.

| ID | Condición | Salidas |
|---|---|---|
| E0 | Voz limpia, 16 kHz, 16 bits | WER, DER, conteo |
| E1 | Ruido blanco, zumbido y ambiental; −10 a 30 dB | WER, DER, ΔSNR, RTF |
| E2 | Ruido y hablantes no vistos | Generalización |
| E3 | fs 4, 8 y 16 kHz × b 4, 8 y 16 | Tasa, entropía, WER |
| E4 | Distorsión LTI selectiva | Respuesta, WER, DER |
| E5 | Barrido teórico de B y SNR del enlace | Capacidad frente a tasa PCM |
| E6 | Reuniones AMI | WER, DER, cpWER |
| E8 | Solapamiento y turnos cortos | Límites |

Primero `E0 --limit 1`, luego 10 grabaciones smoke en E0, E1 y E3. Los resultados se guardan en
`results/<run_id>/` (ignorado por Git) con configuración, versiones, hashes, `per_recording.csv`,
`aggregate.csv`, `failures.json` y figuras. Sin referencia, WER, DER y SNR quedan nulos. Cada fila terminada
se agrega a `rows.jsonl`; si una corrida se detiene, `python -m scripts.rebuild_report results/<run_id>` arma
su reporte con esas filas y lo marca como parcial.
Protocolo completo en [experimentos](docs/EXPERIMENTS.md) y lista para el navegador en [demostración](docs/DEMO.md).

## Informe del proyecto

- [Informe final revisado en PDF](docs/entrega_final/Informe_Proyecto_Final_NoiseASR.pdf): 57 páginas.
- [Presentación extendida en PowerPoint](docs/entrega_final/NoiseASR_Presentacion_Revisada_23min.pptx):
  24 diapositivas con notas para una exposición de unos 23 minutos.
- [Guion oral en Word](docs/entrega_final/NoiseASR_Guion_Oral_Revisado_23min.docx): tiempos, reparto entre
  los dos expositores e indicaciones para presentar las figuras.
- [Video final con demostración de dos hablantes (MP4)](https://github.com/JuanDiegoMT/NoiseASR/releases/download/video-final-2026-12-12/NoiseASR_Proyecto_y_Demo_con_Dos_Hablantes.mp4):
  2 min 36 s, 1080p. Incluye una comparación entre el audio y la transcripción en 1:28, y una prueba
  de diarización con dos voces de Mini LibriSpeech desde 1:49. El video está disponible en la
  [entrega de GitHub](https://github.com/JuanDiegoMT/NoiseASR/releases/tag/video-final-2026-12-12).
- [Informe final en Word](docs/Informe_Proyecto_Final_NoiseASR.docx), versión del 6 de diciembre de 2026
  para la entrega del 7 de diciembre. Sigue la estructura del docente: introducción, problema, objetivos,
  marco teórico, metodología, resultados, análisis, conclusiones, cierre con preguntas y bibliografía.
- [Informe resumido para imprimir](docs/Informe_Resumido_NoiseASR.docx): 15 páginas con la misma estructura y
  las mismas cifras, sin anexos ni tablas largas (`docs/informe/generar_informe_resumido.py --sobrescribir` y
  luego `revisar_word.ps1 -Documento docs/Informe_Resumido_NoiseASR.docx -Pdf`).
- [Preinforme del 30 de noviembre](docs/Preinforme_Proyecto_Final_NoiseASR.docx), como quedó entregado.
- Póster A1 (59,4 × 84,1 cm): [V1](docs/Poster_NoiseASR_A1_v1.pptx) (`generar_poster.py`) y
  [V2](docs/Poster_NoiseASR_A1_v2.pptx) (`generar_poster_v2.py`), con los colores del escudo, la franja
  institucional y el hallazgo principal arriba, junto a espectrogramas del audio real de E1. Con `--pdf`
  exportan el PDF con PowerPoint y lo revisan: 300 ppp, letra de 20 pt o más y fuentes incrustadas.
- [Presentación breve](docs/Presentacion_NoiseASR.pptx): 11 diapositivas, una por punto de la estructura del
  docente, con notas para quien presenta (`generar_diapositivas.py --pdf`).
- `docs/informe/reconstruir_entrega.ps1` rehace figuras, informe, póster V2 y diapositivas después de una
  corrida nueva. Las cifras que no están en `trazabilidad.json` (espectrograma real y prueba web) quedan en
  [trazabilidad_extra.json](docs/informe/trazabilidad_extra.json).
- Para consultar las cifras de la prueba web, usa la traza versionada. Para regenerar su tabla en las
  diapositivas, el generador requiere un `logs/prueba_api_*.json` sin fallas en el clon de WSL.
  El registro histórico `logs/prueba_api_20261205_161600.json` se obtuvo con una prueba HTTP fuera de Git.
  El [registro de verificación](docs/VERIFICATION.md) documenta la grabación, los formatos y los resultados.
- Las figuras y cifras se generan con `docs/informe/generar_figuras_preinforme.py` a partir de
  `speechlab/audio` y, con `--datos`, de los manifiestos reales del perfil smoke. Cada cifra queda en
  [trazabilidad.json](docs/informe/trazabilidad.json); la corrida de pruebas, en
  [pruebas.json](docs/informe/pruebas.json).
- El documento se construye con `docs/informe/generar_preinforme.py` sobre la plantilla UNAL.

```powershell
python docs/informe/generar_figuras_preinforme.py --datos <carpeta data/ del clon> --commit-datos <commit>
python docs/informe/generar_preinforme.py --sobrescribir
powershell -File docs/informe/revisar_word.ps1 -Pdf
```

Esto requiere Windows con Word, `numpy`, `scipy`, `soundfile`, `matplotlib`, `python-docx` y `lxml`.
Desde Windows, la carpeta de un clon en WSL se ve como `\\wsl.localhost\Ubuntu-24.04\home\<usuario>\NoiseASR\data`.
`artifacts/`, `results/` y `logs/` se leen del mismo clon (opción `--clon` para otra carpeta). Los controles
DSP del preinforme usan una señal sintética; la sección 6 trae WER y DER medidas con voz en E0, E1 y E3.

## Organización

| Carpeta | Contenido |
|---|---|
| `app/` | API FastAPI, cola SQLite y página de grabación |
| `speechlab/audio/` | E/S, ruido, filtros, STFT, PCM, información y canal |
| `speechlab/models/` | Autoencoder, modelo de hablante, VAD y adaptador Kaldi |
| `speechlab/inference/` | Diarización y tubería de tres ramas |
| `speechlab/training/` | Entrenamiento con Adam |
| `speechlab/evaluation/` | Métricas, benchmark y reportes |
| `scripts/` | Descarga, preparación, Kaldi, validación y demostración |
| `configs/` | Perfiles `smoke` y `final` |
| `experiments/algorithms/` | GMM y Viterbi didácticos |
| `tests/` | Pruebas unitarias y de integración |
| `docs/` | Estado, verificación, decisiones, datos, privacidad e informe |

## Privacidad

Todo es local; el servidor escucha en `127.0.0.1`. Los trabajos se borran a las 24 horas por defecto.
Las correcciones se guardan como revisiones aparte. Aportar audio al conjunto local requiere una casilla
de permiso separada y revisión humana, y nunca dispara un entrenamiento. No subir grabaciones privadas,
embeddings, corpus, resultados ni checkpoints a Git. Ver [privacidad](docs/PRIVACY.md).
