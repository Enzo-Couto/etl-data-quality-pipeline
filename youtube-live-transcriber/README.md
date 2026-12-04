# YouTube Live Transcriber

Transcrição local, em blocos, do áudio de um vídeo ou transmissão ao vivo acessível no YouTube. A interface Streamlit atualiza as legendas continuamente e permite baixar o texto capturado.

## Requisitos

- Python 3.10 ou mais recente
- FFmpeg instalado e disponível no `PATH`
- Acesso à internet para abrir o vídeo e baixar o modelo Whisper na primeira execução
- O vídeo deve estar publicamente acessível ou disponível sem autenticação adicional

## Instalação

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
streamlit run app.py
```

Depois, cole a URL do YouTube, escolha o idioma e o tamanho do bloco e pressione **Iniciar transcrição**. Modelos maiores podem reconhecer melhor a fala, mas exigem mais memória e processamento. O modelo escolhido é baixado na primeira utilização.

## Como funciona

`yt-dlp` lê o fluxo de áudio, FFmpeg converte os dados em áudio mono de 16 kHz e Faster Whisper transcreve blocos de 5 a 30 segundos. O atraso depende da duração dos blocos, do hardware e da rede; isto é uma transcrição contínua com pequenos blocos, não uma transcrição instantânea palavra por palavra.

O protótipo não contorna login, paywall, DRM ou restrições de acesso. Use somente conteúdo que você tem autorização para acessar e processar. A transcrição pode conter erros e deve ser revisada antes de uso oficial.
