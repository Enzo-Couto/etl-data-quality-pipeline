from __future__ import annotations

import queue
import shutil
import subprocess
import threading
from datetime import datetime
from urllib.parse import urlparse

import numpy as np
import streamlit as st
from faster_whisper import WhisperModel

SAMPLE_RATE = 16_000
YOUTUBE_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be", "www.youtube-nocookie.com"}


def is_youtube_url(value: str) -> bool:
    parsed = urlparse(value.strip())
    return (
        parsed.scheme == "https"
        and parsed.hostname is not None
        and parsed.hostname.lower() in YOUTUBE_HOSTS
        and parsed.username is None
        and parsed.password is None
    )


BLOCK_BYTES = SAMPLE_RATE * 2  # one second of mono, 16-bit PCM
MIN_TAIL_BYTES = BLOCK_BYTES // 2  # ignore trailing fragments shorter than half a second


def pcm_to_float32(audio: bytes) -> np.ndarray:
    """Convert 16-bit little-endian PCM into the float32 samples Whisper expects."""
    return np.frombuffer(audio, dtype="<i2").astype(np.float32) / 32768.0


def transcribe_live(
    url: str,
    model_name: str,
    language: str | None,
    chunk_seconds: int,
    stop_event: threading.Event,
    messages: queue.Queue[tuple[str, str]],
) -> None:
    downloader = None
    decoder = None
    try:
        messages.put(("status", f"Carregando modelo {model_name}…"))
        model = WhisperModel(model_name, device="auto", compute_type="int8")
        messages.put(("status", "Conectando ao áudio do YouTube…"))

        downloader = subprocess.Popen(
            ["yt-dlp", "--quiet", "--no-warnings", "--no-playlist", "-f", "bestaudio/best", "-o", "-", url],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )
        decoder = subprocess.Popen(
            [
                "ffmpeg", "-hide_banner", "-loglevel", "error", "-i", "pipe:0",
                "-vn", "-ac", "1", "-ar", str(SAMPLE_RATE), "-f", "s16le", "pipe:1",
            ],
            stdin=downloader.stdout,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )
        if downloader.stdout:
            downloader.stdout.close()
        if decoder.stdout is None:
            raise RuntimeError("Não foi possível iniciar a leitura do áudio.")

        messages.put(("status", "Transcrição ao vivo iniciada."))
        segment = bytearray()
        target_bytes = chunk_seconds * SAMPLE_RATE * 2

        def transcribe_segment() -> None:
            audio = pcm_to_float32(bytes(segment))
            segment.clear()
            segments, _ = model.transcribe(
                audio,
                language=language,
                vad_filter=True,
                beam_size=1,
            )
            for part in segments:
                text = part.text.strip()
                if text:
                    timestamp = datetime.now().strftime("%H:%M:%S")
                    messages.put(("line", f"[{timestamp}] {text}"))

        while not stop_event.is_set():
            # read() blocks until data arrives; an empty result means FFmpeg closed its output.
            block = decoder.stdout.read(BLOCK_BYTES)
            if not block:
                break
            segment.extend(block)
            if len(segment) >= target_bytes:
                transcribe_segment()

        if stop_event.is_set():
            messages.put(("status", "Transcrição interrompida."))
            return

        # Transcribe the tail of the audio instead of discarding the last partial block.
        if len(segment) >= MIN_TAIL_BYTES:
            transcribe_segment()
        if downloader.wait() != 0 or decoder.wait() != 0:
            raise RuntimeError("O YouTube encerrou o fluxo ou o áudio não pôde ser decodificado.")
        messages.put(("status", "Fim do áudio: transcrição concluída."))
    except FileNotFoundError as exc:
        missing = exc.filename or "executável"
        messages.put(("error", f"Não encontrei {missing}. Instale FFmpeg e yt-dlp e tente novamente."))
    except Exception as exc:
        messages.put(("error", f"{type(exc).__name__}: {exc}"))
    finally:
        for process in (decoder, downloader):
            if process and process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    process.kill()


st.set_page_config(page_title="YouTube Live Transcriber", page_icon="🎙️", layout="wide")
st.title("🎙️ Transcrição ao vivo do YouTube")
st.caption("Transforme o áudio de uma transmissão acessível em legendas atualizadas continuamente.")

if "messages" not in st.session_state:
    st.session_state.messages = queue.Queue()
if "transcript" not in st.session_state:
    st.session_state.transcript = []
if "status" not in st.session_state:
    st.session_state.status = "Pronto para iniciar."
if "stop_event" not in st.session_state:
    st.session_state.stop_event = None
if "worker" not in st.session_state:
    st.session_state.worker = None
if "error" not in st.session_state:
    st.session_state.error = None

with st.sidebar:
    st.header("Configuração")
    youtube_url = st.text_input("URL do vídeo ou live", placeholder="https://www.youtube.com/watch?v=…")
    model_name = st.selectbox("Modelo Whisper", ["tiny", "base", "small", "medium"], index=1)
    language_choice = st.selectbox(
        "Idioma falado", ["Detectar automaticamente", "Português", "English", "Español"]
    )
    language_code = {
        "Detectar automaticamente": None,
        "Português": "pt",
        "English": "en",
        "Español": "es",
    }[language_choice]
    chunk_seconds = st.slider("Tamanho dos blocos (segundos)", 5, 30, 10)
    st.caption("Blocos menores reduzem a espera, mas podem diminuir a precisão.")

is_running = st.session_state.worker is not None and st.session_state.worker.is_alive()
start_col, stop_col = st.columns([1, 1])
with start_col:
    if st.button("Iniciar transcrição", type="primary", disabled=is_running):
        if not is_youtube_url(youtube_url):
            st.error("Use uma URL HTTPS de youtube.com, youtu.be ou youtube-nocookie.com.")
        elif not shutil.which("ffmpeg") or not shutil.which("yt-dlp"):
            st.error("Instale FFmpeg e yt-dlp e confirme que estão disponíveis no PATH.")
        else:
            st.session_state.transcript = []
            st.session_state.error = None
            # A fresh queue keeps late messages from a previous run out of this transcript.
            st.session_state.messages = queue.Queue()
            st.session_state.stop_event = threading.Event()
            st.session_state.worker = threading.Thread(
                target=transcribe_live,
                args=(
                    youtube_url,
                    model_name,
                    language_code,
                    chunk_seconds,
                    st.session_state.stop_event,
                    st.session_state.messages,
                ),
                daemon=True,
            )
            st.session_state.worker.start()
with stop_col:
    if st.button("Parar", disabled=not is_running):
        st.session_state.stop_event.set()

@st.fragment(run_every="1s")
def live_transcript() -> None:
    while True:
        try:
            kind, value = st.session_state.messages.get_nowait()
        except queue.Empty:
            break
        if kind == "line":
            st.session_state.transcript.append(value)
        elif kind == "status":
            st.session_state.status = value
        elif kind == "error":
            st.session_state.status = "Erro"
            st.session_state.error = value

    if st.session_state.error:
        st.error(st.session_state.error)
    st.info(st.session_state.status)
    if st.session_state.transcript:
        st.markdown("\n\n".join(f"> {line}" for line in st.session_state.transcript[-100:]))
        st.download_button(
            "Baixar transcrição (.txt)",
            data="\n".join(st.session_state.transcript),
            file_name="transcricao_youtube.txt",
            mime="text/plain",
        )
    else:
        st.write("As legendas aparecerão aqui conforme os blocos de áudio forem processados.")

live_transcript()

st.caption(
    "Atraso depende do tamanho dos blocos, velocidade do modelo e qualidade da conexão. "
    "Use apenas vídeos que você pode acessar e processar."
)
