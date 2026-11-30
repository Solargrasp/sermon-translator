"""Local Whisper on Apple Silicon via MLX (uses the Mac's GPU / unified memory)."""
from __future__ import annotations

import numpy as np

from ..filters import AsrResult
from .base import StatusCallback, merge_segments

MLX_REPOS = {
    "large-v3-turbo": "mlx-community/whisper-large-v3-turbo",
    "large-v3": "mlx-community/whisper-large-v3-mlx",
    "medium": "mlx-community/whisper-medium-mlx",
    "small": "mlx-community/whisper-small-mlx",
}


class MlxWhisperAsr:
    def __init__(self, model: str = "large-v3-turbo", language: str = "ko"):
        self.repo = MLX_REPOS.get(model, model)
        self.language = language
        self.name = f"mlx-whisper {model} (Apple GPU)"

    def load(self, status: StatusCallback) -> None:
        from huggingface_hub import snapshot_download

        status(f"Downloading/loading speech model {self.repo} (first run downloads ~1.5 GB)…")
        snapshot_download(self.repo)
        # Warm-up compiles kernels and loads weights into memory.
        self.transcribe(np.zeros(16000, dtype=np.float32), prompt="")

    def transcribe(self, audio: np.ndarray, prompt: str) -> AsrResult:
        import mlx_whisper

        result = mlx_whisper.transcribe(
            audio,
            path_or_hf_repo=self.repo,
            language=self.language,
            task="transcribe",
            initial_prompt=prompt or None,
            condition_on_previous_text=False,
            temperature=(0.0, 0.2, 0.4),
            verbose=None,
        )
        return merge_segments(result.get("segments") or [{"text": result.get("text", "")}])
