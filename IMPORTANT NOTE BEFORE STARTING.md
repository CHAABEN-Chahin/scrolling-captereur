# IMPORTANT NOTE BEFORE STARTING

## GPU (CUDA) PyTorch Installation

The `requirements.txt` lists PyTorch, but `pip install -r requirements.txt` will install the **CPU-only** version by default.

To get **GPU acceleration** (required for fast Whisper transcription and EasyOCR), you must install PyTorch with CUDA support manually:

```bash
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu121
```

> Run this **before** `pip install -r requirements.txt`, or the CPU version will already be installed.
> If you already installed the CPU version, uninstall first:
> ```bash
> pip uninstall torch torchvision torchaudio -y
> pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu121
> ```

### CUDA version check

Make sure your NVIDIA driver supports CUDA 12.1+. Verify with:

```bash
nvidia-smi
```

If your GPU only supports CUDA 11.8, use this instead:

```bash
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu118
```
