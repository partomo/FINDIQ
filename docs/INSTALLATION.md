# Run Fındıq locally on Windows

Clone the repository, create the Python 3.11 environment and install the dependencies as shown in the [Quick Start](../README.md#quick-start). Install [Ollama for Windows](https://docs.ollama.com/windows) and use a microphone and speakers or headphones. Initial setup needs internet access for the Python packages, speech assets and language model. The local pipeline can run offline afterward.

## Prepare models and start the local pipeline

Start Ollama. If its desktop service is inactive, run `ollama serve` in a separate terminal. Open PowerShell at the repository root for the following commands.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m backend.main --prepare
ollama pull gemma3:4b
.\.venv\Scripts\python.exe -X utf8 -m backend.main
```

Wait for “Fındıq is ready”, then say “Hey, tell me a joke.” Press `Ctrl+C` to exit. For later runs, start the Ollama service and repeat the final command.

`--prepare` places speech assets under `.local/models/`. The default setup downloads the language detector, transcription models and local voices. Use the same profile, STT model and Piper voice when preparing assets and starting the agent. Whisper can run on a CPU. See [audio and model options](CONFIGURATION.md#audio-and-model-options) for CUDA and custom voices.

## Run a portable Ollama service

If you already placed the Windows Ollama distribution under `.local/ollama/`, use the following commands in PowerShell from the repository root. This keeps models in the project-local model directory and disables Ollama cloud features for the service.

```powershell
$env:OLLAMA_HOST = '127.0.0.1:11434'
$env:OLLAMA_MODELS = "$PWD\.local\models\ollama"
$env:OLLAMA_NO_CLOUD = '1'
.\.local\ollama\ollama.exe serve
```

In another terminal, pull the default model once and start Fındıq.

```powershell
.\.local\ollama\ollama.exe pull gemma3:4b
.\.venv\Scripts\python.exe -X utf8 -m backend.main
```

For later runs, start the Ollama service and repeat the final command. Use [local model options](CONFIGURATION.md#ollama) to switch models or ports. Follow [provider setup](CONFIGURATION.md) to use Gemini or ElevenLabs.
