from pydantic_settings import BaseSettings
from pathlib import Path


class Settings(BaseSettings):
    # Ollama
    ollama_url: str = "http://host.docker.internal:11434"
    ollama_model: str = "scb10x/typhoon-ocr1.5-3b"

    # OCR parameters
    image_target_width: int = 1120      # 28×40 — fits RTX 3060 12GB VRAM (1800 causes OOM)
    ocr_temperature: float = 0.0        # deterministic output
    ocr_max_tokens: int = 8192          # reduced from 16384 to lower KV-cache VRAM usage

    # File storage
    upload_dir: Path = Path("/app/uploads")
    output_dir: Path = Path("/app/outputs")
    max_file_size_mb: int = 100

    # Server
    host: str = "0.0.0.0"
    port: int = 8000

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}

    def ensure_dirs(self):
        self.upload_dir.mkdir(parents=True, exist_ok=True)
        self.output_dir.mkdir(parents=True, exist_ok=True)


settings = Settings()
