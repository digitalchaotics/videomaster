# VideoMaster - AI Video Generation & Storyboarding Platform

A comprehensive AI video generation application with local GPU support (RTX 4090), 
fal.ai cloud integration, and professional storyboarding tools.

## Setup

### Prerequisites
- Python 3.11+
- NVIDIA RTX 4090 (or compatible GPU with 24GB VRAM)
- CUDA 12.1+ with cuDNN
- Ollama (for local LLM prompt enhancement)

### Installation

```powershell
# Activate the virtual environment
.\venv\Scripts\Activate.ps1

# Install dependencies
pip install -r backend/requirements.txt

# Start the backend server
python backend/app.py
```

### Running
Open http://localhost:8000 in your browser after starting the server.

## Features

- **5+ Local Video Generators**: Wan 2.1/2.2, LTXVideo, HunyuanVideo, CogVideoX, Mochi 1
- **fal.ai Integration**: Access Veo 3, Kling 2.0, MiniMax, Luma Dream Machine, and more
- **Ollama Prompt Enhancement**: Use local LLMs to improve generation prompts
- **Storyboarding**: Full scene/shot/character management with visual timeline
- **AI Storyteller**: Auto-generate scripts with self-criticism and human feedback
- **Batch Generation**: Generate variants across multiple generators and settings
- **Artifact Management**: Track all generated content with full metadata for recreation

## Project Structure

```
videomaster/
├── backend/           # FastAPI Python backend
│   ├── generators/    # Video generation engines
│   ├── storyboard/    # Storyboard data models
│   ├── storyteller/   # AI story generation
│   └── artifacts/     # Artifact storage management
├── frontend/          # Web UI
│   ├── css/          # Styles
│   └── js/           # Application logic
├── data/             # User data (gitignored)
│   ├── artifacts/    # Generated videos/images
│   ├── storyboards/  # Saved storyboards
│   └── models/       # Cached model weights
└── venv/             # Python virtual environment
```
