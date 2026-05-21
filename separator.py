import os
import uuid
import tempfile
from pathlib import Path
from typing import Dict

import torch
import torchaudio
import soundfile as sf
from demucs.pretrained import get_model
from demucs.apply import apply_model

STEMS = ["drums", "bass", "other", "vocals"]
OUTPUT_BASE = Path(tempfile.gettempdir()) / "stem_outputs"
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"

_model = None


def _get_model():
    global _model
    if _model is None:
        _model = get_model("mdx_extra")
        _model.to(DEVICE)
        _model.eval()
    return _model


def separate(input_path: str) -> Dict[str, str]:
    job_id = str(uuid.uuid4())
    out_dir = OUTPUT_BASE / job_id
    out_dir.mkdir(parents=True, exist_ok=True)

    wav, sr = torchaudio.load(input_path)

    # モノラルをステレオに変換
    if wav.shape[0] == 1:
        wav = wav.repeat(2, 1)

    model = _get_model()

    # モデルが要求するサンプルレートにリサンプル
    if sr != model.samplerate:
        resampler = torchaudio.transforms.Resample(sr, model.samplerate)
        wav = resampler(wav)

    # (1, channels, samples) に整形して GPU へ
    wav = wav.unsqueeze(0).to(DEVICE)

    with torch.no_grad():
        sources = apply_model(model, wav, device=DEVICE, progress=False)

    # sources shape: (1, num_stems, channels, samples)
    sources = sources.squeeze(0).cpu()

    output_paths = {}
    for idx, stem in enumerate(model.sources):
        stem_wav = sources[idx]  # (channels, samples)
        out_path = str(out_dir / f"{stem}.wav")
        sf.write(out_path, stem_wav.numpy().T, model.samplerate)
        output_paths[stem] = out_path

    return output_paths
