"""Ollama OCR client — uses OpenAI-compatible /v1/chat/completions endpoint.

Typhoon OCR 1.5 REQUIRES the OpenAI chat completions API format (not /api/generate).
Reference: https://github.com/scb-10x/typhoon-ocr
"""

import base64
from typing import Optional

import httpx
from openai import AsyncOpenAI

from core.config import settings
from core.logger import get_logger

logger = get_logger(__name__)

# Official Typhoon OCR 1.5 prompt — must not be modified per model docs
OCR_PROMPT = """Extract all text from the image.

Instructions:
- Only return the clean Markdown.
- Do not include any explanation or extra text.
- You must include all information on the page.

Formatting Rules:
- Tables: Render tables using <table>...</table> in clean HTML format.
- Equations: Render equations using LaTeX syntax with inline ($...$) and block ($$...$$).
- Images/Charts/Diagrams: Wrap any clearly defined visual areas (e.g. charts, diagrams, pictures) in:

<figure>
Describe the image's main elements (people, objects, text), note any contextual clues (place, event, culture), mention visible text and its meaning, provide deeper analysis when relevant (especially for financial charts, graphs, or documents), comment on style or architecture if relevant, then give a concise overall summary. Describe in Thai.
</figure>

- Page Numbers: Wrap page numbers in <page_number>...</page_number> (e.g., <page_number>14</page_number>).
- Checkboxes: Use ☐ for unchecked and ☑ for checked boxes."""


class OllamaOCRClient:
    def __init__(
        self,
        url: Optional[str] = None,
        model: Optional[str] = None,
        timeout: float = 300.0,
    ):
        self.ollama_url = (url or settings.ollama_url).rstrip("/")
        self.model = model or settings.ollama_model
        self.timeout = timeout

    def _client(self) -> AsyncOpenAI:
        """Return an AsyncOpenAI client pointed at the Ollama /v1 endpoint."""
        return AsyncOpenAI(
            base_url=f"{self.ollama_url}/v1",
            api_key="ollama",      # Ollama ignores the key but SDK requires non-empty
            timeout=self.timeout,
        )

    async def check_health(self) -> dict:
        """Return Ollama tag list (verifies connectivity)."""
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(f"{self.ollama_url}/api/tags")
            resp.raise_for_status()
            return resp.json()

    async def ocr_image(self, image_bytes: bytes, mime: str = "image/jpeg") -> str:
        """Send a preprocessed image to Ollama via OpenAI chat completions."""
        b64 = base64.b64encode(image_bytes).decode("utf-8")
        data_url = f"data:{mime};base64,{b64}"

        messages = [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": OCR_PROMPT},
                    {"type": "image_url", "image_url": {"url": data_url}},
                ],
            }
        ]

        response = await self._client().chat.completions.create(
            model=self.model,
            messages=messages,
            max_tokens=settings.ocr_max_tokens,
            extra_body={
                "temperature": 0.1,
                "top_p": 0.6,
                "repetition_penalty": 1.1,
            },
        )

        text = (response.choices[0].message.content or "").strip()
        logger.debug(f"OCR response: {len(text)} chars")
        return text


# Module-level singleton — re-used across requests
ocr_client = OllamaOCRClient()
