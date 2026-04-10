FROM python:3.11-slim

# ── System dependencies ────────────────────────────────────────────────────────
RUN apt-get update && apt-get install -y --no-install-recommends \
      libreoffice \
      libreoffice-writer \
      poppler-utils \
      fontconfig \
      fonts-noto \
      fonts-noto-cjk \
      libglib2.0-0 \
      libsm6 \
      libxext6 \
      libxrender-dev \
    && rm -rf /var/lib/apt/lists/*

# ── Thai font aliases ──────────────────────────────────────────────────────────
COPY config/99-thai-font-aliases.conf /etc/fonts/conf.d/99-thai-font-aliases.conf
RUN fc-cache -fv

# ── Python dependencies ────────────────────────────────────────────────────────
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# ── Application code ───────────────────────────────────────────────────────────
COPY . .

# Runtime directories (also created at startup by settings.ensure_dirs())
RUN mkdir -p /app/uploads /app/outputs

EXPOSE 8000
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
