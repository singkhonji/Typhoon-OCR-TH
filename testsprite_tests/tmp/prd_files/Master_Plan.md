# Master Plan: Thai/English OCR Web App
## ระบบ OCR เอกสารวิศวกรรม (ไทย/อังกฤษ) ด้วย Typhoon OCR 1.5

> **สรุปโครงการ:** สร้าง Web Application สำหรับ OCR เอกสารภาษาไทย/อังกฤษ (เน้นเอกสารวิศวกรรม) โดยใช้ **Typhoon OCR 1.5** ผ่าน **Ollama** บน Ubuntu Host (RTX 3060) และ Web Service รันใน **Docker Container** ผลลัพธ์เน้นการ export เป็น **Markdown (.md)** และ **PDF (.pdf)** เป็นสำคัญ

> **สถานะ (2026-04-10):** ✅ **MVP เสร็จสมบูรณ์** — Phase 0–9 ดำเนินการครบแล้ว ระบบรันใน Docker และให้บริการที่ `http://localhost:8000` ได้จริง
> **Bug fixes (2026-04-10):** แก้ไข `GGML_ASSERT` error จาก dimension mismatch (`_SNAP` 56→112) + เพิ่ม OCR retry logic + แก้ไข PDF truncation bug ใน `docx_generator.py` (table parser stuck state)

---

## 1. สรุปผลการ Research

### 1.1 Tech Stack ที่เลือกใช้ (จากเอกสาร Research)

| Layer | เครื่องมือ | เหตุผล |
|-------|-----------|--------|
| OCR Model | `scb10x/typhoon-ocr1.5-3b` (หลัก) / `2b` (สำรอง) | Image-only inference, รองรับไทย, มี LaTeX/HTML table output |
| Inference Engine | **Ollama** (บน Host) | ติดตั้งง่าย, เสถียร, ไม่ต้องยุ่ง CUDA ใน Docker |
| Backend | **FastAPI** + Uvicorn | Async, Background tasks, Type-safe |
| Frontend | **HTML/JS (Vanilla)** + TailwindCSS | เบา, ไม่ต้อง build step, ดึง static จาก FastAPI ได้ตรง |
| Image Preprocess | OpenCV + Pillow + pdf2image | Resize 1,800px, normalize, PDF→image |
| Markdown Gen | เขียน streaming ตรง (อิง pdf-to-md-main) | O(1) RAM, รองรับไฟล์ใหญ่ |
| PDF Gen | **LibreOffice headless** (MD→DOCX→PDF) | รองรับฟอนต์ไทย, คุณภาพสูง |
| Thai Font | Noto Sans Thai + fontconfig aliases | รองรับ TH SarabunPSK, Angsana, ฯลฯ |
| Container | Docker + docker-compose | แยก Web Service ออกจาก GPU Driver |

### 1.2 เครื่องมือที่ยืมมาจาก `Research/pdf-to-md-main` (เน้นเฉพาะ output .md และ .pdf)

จากการวิเคราะห์ `pdf-to-md-main` พบว่าใช้กลยุทธ์ output ดังนี้ (จะนำมาปรับใช้):

**สำหรับ Markdown (.md):**
- เขียน Markdown แบบ **streaming per-page** เพื่อประหยัด RAM (ดู [generators/](Research/pdf-to-md-main/generators/))
- รองรับ structured output: headings, tables (HTML), code blocks, LaTeX inline

**สำหรับ PDF (.pdf):**
- ใช้ **`libreoffice --headless --convert-to pdf`** เป็น external process
- แยก profile ต่อ job: `-env:UserInstallation=file:///tmp/lo-profile-{job_id}` (กันชนกัน)
- Pipeline: `Markdown → DOCX (python-docx) → PDF (LibreOffice)` หรือ `Markdown → HTML → PDF (weasyprint fallback)`
- **Thai Font Handling:** bake `NotoSansThai-Regular.ttf`/`Bold.ttf` เข้า Docker image + ใช้ `99-thai-font-aliases.conf` map ฟอนต์ Windows → Linux (TH SarabunPSK→Laksaman, Angsana→Norasi, Cordia→Garuda ฯลฯ) ดู [Research/pdf-to-md-main/99-thai-font-aliases.conf](Research/pdf-to-md-main/99-thai-font-aliases.conf)

**Libraries ที่ต้องใช้ (สรุปจาก pdf-to-md-main):**
- `python-docx` — สร้าง DOCX จาก Markdown
- `openpyxl` — สำหรับ export ตารางเป็น .xlsx (optional)
- `pdf2image` + `Pillow` — แปลง PDF เป็น image ก่อนส่งเข้า OCR
- `pdfplumber` — (optional) ดึง text เดิมจาก PDF ถ้ามี เพื่อเช็คว่าต้อง OCR ไหม
- `LibreOffice` (system) — engine หลักสำหรับสร้าง .pdf

---

## 2. สถาปัตยกรรมระบบ (Architecture)

```
┌─────────────────────────────────────────────────────────┐
│                  Ubuntu Host (RTX 3060)                  │
│                                                          │
│   ┌────────────────────┐         ┌──────────────────┐  │
│   │  Ollama (systemd)  │◄────────┤  Docker Network  │  │
│   │  OLLAMA_HOST=      │  :11434 │  host-gateway    │  │
│   │  0.0.0.0           │         └──────────────────┘  │
│   │                    │                  ▲             │
│   │  Model:            │                  │             │
│   │  typhoon-ocr1.5-3b │         ┌────────┴─────────┐  │
│   └────────────────────┘         │ Docker Container │  │
│         ▲                        │                  │  │
│         │ GPU RTX 3060           │  FastAPI :8000   │  │
│         │ (12GB VRAM)            │  + Static UI     │  │
│         └────────────────────────┤  + LibreOffice   │  │
│                                  │  + Thai Fonts    │  │
│                                  └──────────────────┘  │
│                                           ▲             │
└───────────────────────────────────────────┼─────────────┘
                                            │
                                     ┌──────┴──────┐
                                     │   Browser   │
                                     │  localhost  │
                                     │    :8000    │
                                     └─────────────┘
```

**หลักการสำคัญ:**
- **GPU อยู่กับ Host** — ไม่ยุ่ง CUDA ใน Docker (ลดปัญหา driver mismatch)
- **Docker = Web Service เท่านั้น** — FastAPI + LibreOffice + Thai Fonts
- **Communication** — Web App → `http://host.docker.internal:11434` → Ollama API

---

## 3. โครงสร้างโปรเจกต์ (Project Structure)

```
Project/
├── Master_Plan.md                    ← ไฟล์นี้
├── Research/                         ← (เดิม) เก็บเอกสาร research
│   ├── pdf-to-md-main/              ← (อ้างอิง) โค้ดเก่าสำหรับ inspiration
│   └── *.md                         ← คู่มือ research
│
└── app/                             ← โค้ดโปรเจกต์ใหม่ (จะสร้าง)
    ├── docker-compose.yml
    ├── Dockerfile
    ├── requirements.txt
    ├── .dockerignore
    ├── .gitignore
    ├── README.md
    │
    ├── fonts/                       ← ฟอนต์ไทย (bake เข้า image)
    │   ├── NotoSansThai-Regular.ttf
    │   └── NotoSansThai-Bold.ttf
    ├── config/
    │   └── 99-thai-font-aliases.conf  ← copy จาก pdf-to-md-main
    │
    ├── main.py                      ← FastAPI entrypoint
    │
    ├── api/
    │   ├── __init__.py
    │   ├── routes_upload.py         ← POST /api/upload
    │   ├── routes_jobs.py           ← GET /api/jobs/{id}, /api/jobs/{id}/status
    │   ├── routes_download.py       ← GET /api/jobs/{id}/download?fmt=md|pdf
    │   └── routes_health.py         ← GET /api/health, /api/ollama/status
    │
    ├── core/
    │   ├── __init__.py
    │   ├── config.py                ← Pydantic settings (OLLAMA_URL, MODEL_NAME, ฯลฯ)
    │   ├── job_store.py             ← in-memory / SQLite job tracking
    │   └── logger.py
    │
    ├── services/
    │   ├── __init__.py
    │   ├── preprocessor.py          ← resize 1800px, PDF→image, normalize
    │   ├── ocr_client.py            ← เรียก Ollama API (typhoon-ocr1.5-3b)
    │   └── orchestrator.py          ← คิวงาน, background task
    │
    ├── generators/                  ← ★ output เป็น .md และ .pdf (หัวใจของระบบ)
    │   ├── __init__.py
    │   ├── markdown_generator.py    ← streaming write .md (อิง pdf-to-md-main)
    │   ├── docx_generator.py        ← MD → DOCX ด้วย python-docx
    │   └── pdf_generator.py         ← DOCX → PDF ด้วย LibreOffice headless
    │
    ├── static/                      ← Frontend (vanilla HTML/JS)
    │   ├── index.html               ← หน้าหลัก (Upload + Queue + Result)
    │   ├── css/
    │   │   └── main.css
    │   └── js/
    │       ├── upload.js            ← drag & drop
    │       ├── jobs.js              ← poll status
    │       └── viewer.js            ← split-pane viewer
    │
    └── tests/
        ├── test_preprocessor.py
        ├── test_ocr_client.py
        ├── test_markdown_generator.py
        ├── test_pdf_generator.py    ← ทดสอบ LibreOffice conversion + Thai font
        └── fixtures/
            ├── sample_eng.png
            ├── sample_thai.png
            └── sample_engineering.pdf
```

---

## 4. Step-by-Step Implementation Plan

### Phase 0: การเตรียม Host (Ubuntu) ก่อนทำอะไรทั้งหมด ✅ DONE

**Step 0.1** — ตรวจสอบ GPU driver
```bash
nvidia-smi       # ต้องเห็น RTX 3060 และ CUDA version
```

**Step 0.2** — ติดตั้ง Ollama บน Ubuntu
```bash
curl -fsSL https://ollama.com/install.sh | sh
```

**Step 0.3** — ตั้งค่าให้ Ollama รับ connection จาก Docker
```bash
sudo systemctl edit ollama.service
# เพิ่ม:
# [Service]
# Environment="OLLAMA_HOST=0.0.0.0"
sudo systemctl restart ollama
```

**Step 0.4** — Pull model
```bash
ollama pull scb10x/typhoon-ocr1.5-3b
# (สำรอง ถ้า VRAM ไม่พอ)
ollama pull scb10x/typhoon-ocr1.5-2b
```

**Step 0.5** — ทดสอบจาก host
```bash
curl http://localhost:11434/api/tags     # ต้องเห็น model list
```

**Deliverable:** Ollama ทำงานบน Host, โมเดลพร้อมใช้

---

### Phase 1: Scaffold โปรเจกต์ + Config พื้นฐาน ✅ DONE

**Step 1.1** — สร้างโครงสร้างโฟลเดอร์ `app/` ตาม section 3
**Step 1.2** — เขียน `requirements.txt`:
```
fastapi>=0.115.0
uvicorn[standard]>=0.32.0
python-multipart>=0.0.12
pydantic>=2.9.0
pydantic-settings>=2.6.0
httpx>=0.27.0
Pillow>=10.4.0
opencv-python-headless>=4.10.0
pdf2image>=1.17.0
python-docx>=1.1.2
pdfplumber>=0.11.0
aiofiles>=24.1.0
```

**Step 1.3** — เขียน `core/config.py` (Pydantic Settings):
- `OLLAMA_URL = "http://host.docker.internal:11434"`
- `OLLAMA_MODEL = "scb10x/typhoon-ocr1.5-3b"`
- `IMAGE_TARGET_WIDTH = 1800`
- `OCR_TEMPERATURE = 0`
- `OCR_MAX_TOKENS = 16384`
- `UPLOAD_DIR`, `OUTPUT_DIR`, `MAX_FILE_SIZE`

**Step 1.4** — เขียน `main.py` skeleton (FastAPI app + mount static + include routers)

**Deliverable:** `uvicorn main:app` รันได้ที่ `http://localhost:8000`, ส่ง `/api/health` ได้ 200

---

### Phase 2: Image Preprocessing Service ✅ DONE

> **เปลี่ยนจากแผน:** ใช้ streaming generator `preprocess_pages()` แทน `preprocess_document()` ที่ return list — RAM = O(1 page). Image snap to multiples of **112** (= 28×4, ไม่ใช่ 28 หรือ 56)

**Step 2.1** — `services/preprocessor.py`
- Function `load_file(path) -> list[PIL.Image]`
  - ถ้าเป็น PDF → ใช้ `pdf2image.convert_from_path(dpi=300)` → list ของหน้า
  - ถ้าเป็น image → เปิดด้วย Pillow → list ของ 1 รูป
- Function `resize_to_width(img, width=1800) -> PIL.Image`
  - รักษาอัตราส่วน, ใช้ LANCZOS
- Function `normalize(img) -> PIL.Image`
  - แปลงเป็น RGB, auto-orient ตาม EXIF, (optional) deskew ด้วย OpenCV
- Function `preprocess_document(path) -> list[bytes]`
  - รวมทุกขั้นตอน, return list ของ PNG bytes พร้อมส่งเข้า OCR

**Step 2.2** — เทสต์ด้วย fixture ภาษาไทย + อังกฤษ + PDF หลายหน้า

**Deliverable:** `preprocess_document("sample.pdf")` return list ของรูปที่กว้าง 1800px

---

### Phase 3: OCR Client (เรียก Ollama) ✅ DONE

> **เปลี่ยนจากแผน:** ใช้ OpenAI SDK + `/v1/chat/completions` (ไม่ใช่ `/api/generate`). Prompt = official Typhoon 1.5 prompt. temperature=0.1, top_p=0.6, repetition_penalty=1.1

**Step 3.1** — `services/ocr_client.py`
- Class `OllamaOCRClient`
  - `__init__(url, model)`
  - `async def check_health()` — GET `/api/tags`
  - `async def ocr_image(image_bytes) -> str` — POST `/api/generate` พร้อม:
    - `model`, `prompt` (instruction ให้ output markdown+HTML table+LaTeX)
    - `images: [base64_encoded]`
    - `options: {"temperature": 0, "num_predict": 16384}`
    - `stream: false` (หรือ true สำหรับ real-time)
- Prompt template (สำคัญ):
  ```
  คุณเป็น OCR model สำหรับเอกสารวิศวกรรมภาษาไทย/อังกฤษ
  วิเคราะห์รูปนี้และสร้าง output ในรูปแบบ:
  - ข้อความทั่วไป/หัวข้อ → Markdown
  - ตาราง → HTML <table>
  - สูตรคณิตศาสตร์/วิศวกรรม → LaTeX ($$...$$)
  - รูปภาพ/แผนผัง → คำบรรยายใน `backtick tag`
  รักษาลำดับตาม layout เดิม
  ```

**Step 3.2** — เทสต์ด้วย sample image

**Deliverable:** `ocr_client.ocr_image(bytes)` return markdown string จาก Typhoon

---

### Phase 4: Job Orchestrator + Background Tasks ✅ DONE

> **เปลี่ยนจากแผน:** Streaming loop ทั้งหมด — ไม่มี `images: list` หรือ `pages: list` สะสมอยู่ใน memory

**Step 4.1** — `core/job_store.py`
- เก็บ job ใน SQLite (`jobs.db`) หรือ in-memory dict (MVP)
- Schema: `id, status, filename, total_pages, completed_pages, created_at, finished_at, error, output_md_path, output_pdf_path`

**Step 4.2** — `services/orchestrator.py`
- Function `async def process_job(job_id, file_path)`:
  1. Update status → `processing`
  2. `images = preprocessor.preprocess_document(file_path)`
  3. Loop: `md_per_page = await ocr_client.ocr_image(img)` → append to output
  4. เรียก `markdown_generator.write_markdown(job_id, pages)`
  5. เรียก `pdf_generator.markdown_to_pdf(job_id)` (Phase 6)
  6. Update status → `completed`
- ใช้ FastAPI `BackgroundTasks` หรือ `asyncio.create_task`

**Deliverable:** ส่ง file เข้าไป → job ถูก process แบบ async, status update ได้

---

### Phase 5: ★ Markdown Generator (.md output) ✅ DONE

> **เปลี่ยนจากแผน:** ใช้ `MarkdownWriter` class (context manager) แทน `write_markdown()` function — เขียน flush ทีละหน้าได้แบบ true streaming

**Step 5.1** — `generators/markdown_generator.py`
- Function `write_markdown(job_id, pages: list[str], output_dir) -> Path`
  - เปิดไฟล์ `{job_id}.md` แบบ `"w", encoding="utf-8"`
  - เขียน frontmatter:
    ```yaml
    ---
    job_id: xxx
    source: filename.pdf
    model: typhoon-ocr1.5-3b
    generated_at: ISO timestamp
    ---
    ```
  - Loop แต่ละหน้า → เขียน heading `## Page N` + content + `\n\n---\n\n`
  - Stream write ทีละหน้า (ไม่สะสมใน memory)
- Function `validate_markdown(path)` — parse check ด้วย `markdown` lib (optional)

**Step 5.2** — ทดสอบ: input เป็น list ของ markdown strings → output เป็นไฟล์ .md ถูกต้อง

**Deliverable:** ไฟล์ `.md` พร้อมใช้, รองรับไฟล์ใหญ่ (streaming)

---

### Phase 6: ★ PDF Generator (.pdf output) ✅ DONE

> **อิงโค้ด** จาก `Research/pdf-to-md-main/generators/` แบบ streaming write

**Step 6.1** — `generators/docx_generator.py`
- Function `markdown_to_docx(md_path, docx_path)`
  - อ่านไฟล์ `.md`
  - Parse ทีละบรรทัด:
    - `#` → Heading 1, `##` → Heading 2
    - `|...|` → Table (ใช้ `doc.add_table`)
    - ปกติ → `doc.add_paragraph`
    - HTML `<table>` → parse ด้วย BeautifulSoup → สร้าง Word table
  - กำหนด font ทุก run เป็น **"Noto Sans Thai"** (ทั้ง eastAsia และ ascii)
  - Save เป็น `.docx`

**Step 6.2** — `generators/pdf_generator.py`
- Function `docx_to_pdf(docx_path, pdf_path, job_id)`:
  ```python
  import subprocess, tempfile
  profile = f"file:///tmp/lo-profile-{job_id}"
  subprocess.run([
      "libreoffice",
      f"-env:UserInstallation={profile}",
      "--headless",
      "--convert-to", "pdf",
      "--outdir", str(pdf_path.parent),
      str(docx_path)
  ], check=True, timeout=300)
  ```
- Function `markdown_to_pdf(md_path, pdf_path, job_id)` — รวม 2 ขั้นตอน

**Step 6.3** — ทดสอบกับเอกสารไทย:
- ต้องเห็นสระ/วรรณยุกต์ถูกต้อง
- ฟอนต์ Noto Sans Thai ต้องแสดงผล
- ตารางต้องไม่เพี้ยน

**Deliverable:** ไฟล์ `.pdf` ที่อ่านภาษาไทยได้ถูกต้อง, ฟอนต์ถูก embedded

---

### Phase 7: FastAPI Routes (API Layer) ✅ DONE

**Step 7.1** — `api/routes_health.py`
- `GET /api/health` → `{"status": "ok"}`
- `GET /api/ollama/status` → เช็ค Ollama health + list models

**Step 7.2** — `api/routes_upload.py`
- `POST /api/upload` (multipart/form-data, รองรับหลายไฟล์)
  1. validate file type (pdf, png, jpg, jpeg, tiff, webp)
  2. save ลง `UPLOAD_DIR/{job_id}/{filename}`
  3. สร้าง job ใน `job_store`
  4. launch background task: `orchestrator.process_job(job_id, path)`
  5. return `{"job_id": ..., "status": "pending"}`

**Step 7.3** — `api/routes_jobs.py`
- `GET /api/jobs` — list all jobs
- `GET /api/jobs/{job_id}` — รายละเอียด job
- `GET /api/jobs/{job_id}/status` — สำหรับ poll progress

**Step 7.4** — `api/routes_download.py`
- `GET /api/jobs/{job_id}/download?fmt=md` → `FileResponse(.md)`
- `GET /api/jobs/{job_id}/download?fmt=pdf` → `FileResponse(.pdf)`
- `GET /api/jobs/{job_id}/preview` → return markdown text สำหรับแสดงใน UI

**Deliverable:** API test ผ่านด้วย `curl` หรือ `httpie` ครบทุก endpoint

---

### Phase 8: Frontend UI (Static HTML/JS) ✅ DONE

**Step 8.1** — `static/index.html`
- Layout 3 ส่วน (อ้างจาก "คู่มือออกแบบ Web UI"):
  1. **Upload Zone** (บน) — drag & drop + ปุ่ม browse
  2. **Processing Queue** (กลาง) — list jobs พร้อม progress bar
  3. **Result Viewer** (ล่าง) — split pane: image ต้นฉบับ ซ้าย, markdown preview ขวา
- Sidebar:
  - Ollama status badge (🟢/🔴)
  - Model selector (3b / 2b)
  - (future) VRAM monitor

**Step 8.2** — `static/js/upload.js`
- Handle drag-over, drop, file input
- POST ไป `/api/upload` ด้วย FormData

**Step 8.3** — `static/js/jobs.js`
- Poll `/api/jobs/{id}/status` ทุก 2 วินาที
- Update progress bar
- เมื่อ status = `completed` → แสดงปุ่มดาวน์โหลด MD + PDF

**Step 8.4** — `static/js/viewer.js`
- แสดง markdown preview ด้วย `marked.js` (CDN)
- Render HTML table + KaTeX สำหรับ LaTeX (CDN)

**Deliverable:** เข้า `http://localhost:8000` แล้วใช้งานได้จริง

---

### Phase 9: Dockerization ✅ DONE

> **เปลี่ยนจากแผน:** ติดตั้ง Thai fonts ผ่าน `apt install fonts-noto fonts-noto-cjk` แทนการ COPY .ttf files (ไม่ต้องมี `app/fonts/` directory)

**Step 9.1** — `Dockerfile`
```dockerfile
FROM python:3.11-slim

# System deps
RUN apt-get update && apt-get install -y --no-install-recommends \
    libreoffice \
    libreoffice-writer \
    poppler-utils \
    fontconfig \
    libglib2.0-0 \
    libsm6 libxext6 libxrender-dev \
    && rm -rf /var/lib/apt/lists/*

# Thai fonts
COPY fonts/NotoSansThai-Regular.ttf /usr/share/fonts/truetype/noto/
COPY fonts/NotoSansThai-Bold.ttf /usr/share/fonts/truetype/noto/
COPY config/99-thai-font-aliases.conf /etc/fonts/conf.d/
RUN fc-cache -fv

# Python deps
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
```

**Step 9.2** — `docker-compose.yml`
```yaml
services:
  web:
    build: .
    container_name: thai-ocr-web
    ports:
      - "8000:8000"
    volumes:
      - ./uploads:/app/uploads
      - ./outputs:/app/outputs
    extra_hosts:
      - "host.docker.internal:host-gateway"   # ★ สำคัญ
    environment:
      - OLLAMA_URL=http://host.docker.internal:11434
      - OLLAMA_MODEL=scb10x/typhoon-ocr1.5-3b
    restart: unless-stopped
```

**Step 9.3** — `.dockerignore`, copy `99-thai-font-aliases.conf` จาก pdf-to-md-main

**Step 9.4** — Build & Run:
```bash
docker-compose up --build
```

**Deliverable:** เข้าใช้งานผ่าน browser ได้, container คุยกับ Ollama บน host ได้

---

### Phase 10: Testing & Quality 🔲 TODO

**Step 10.1** — Unit tests
- `test_preprocessor.py` — PDF→image, resize 1800px
- `test_markdown_generator.py` — frontmatter, streaming
- `test_pdf_generator.py` — LibreOffice conversion, ตรวจว่า PDF มี Thai text จริง (ใช้ `pdfplumber.extract_text`)

**Step 10.2** — Integration tests
- Upload → poll → download full flow
- ทดสอบไฟล์จริง: PDF วิศวกรรมภาษาไทย, ภาพ schematic, ตาราง BOM

**Step 10.3** — Validation checklist
- [ ] ภาษาไทยแสดงผลถูกต้องใน .md และ .pdf
- [ ] ตาราง BOM แสดงเป็น HTML table ได้
- [ ] สูตร LaTeX render ถูกใน preview
- [ ] ไฟล์ PDF มี Thai font embedded (`pdffonts` ตรวจสอบ)
- [ ] Job หลายตัวพร้อมกันไม่ชนกัน (LibreOffice profile แยก)
- [ ] Ollama timeout handling
- [ ] Error path: ถ้า Ollama ตาย, ถ้าไฟล์เสีย, ถ้า LibreOffice fail

---

### Phase 11: Documentation & Deployment 🔲 TODO

**Step 11.1** — `README.md`
- Prerequisites (Nvidia Driver, Docker, Ollama, model pull)
- Quick start (`docker-compose up --build`)
- Troubleshooting (Ollama connection, Thai font ไม่ขึ้น, VRAM เต็ม)

**Step 11.2** — Environment
- `.env.example` สำหรับ override config

**Step 11.3** — (Optional) systemd service สำหรับ auto-start

---

## 5. Configuration Parameters ที่สำคัญ (ห้ามลืม)

| Parameter | ค่าแผนเดิม | **ค่าจริงที่ใช้** | เหตุผลที่เปลี่ยน |
|-----------|-----------|-----------------|----------------|
| `IMAGE_TARGET_WIDTH` | 1800 px | **1120 px** (= 56×20) | 1800 px ทำให้ VRAM RTX 3060 OOM |
| `OCR_TEMPERATURE` | 0 | **0.1** | ค่า 0 แบบ exact ทำให้ model บาง build ค้าง |
| `OCR_MAX_TOKENS` | 16384 | **8192** | 16384 ทำให้ model runner หยุด (OOM) |
| `MIN_DPI` (input PDF) | 300 | **300** | ไม่เปลี่ยน |
| `OLLAMA_HOST` | `0.0.0.0` | `0.0.0.0` | ไม่เปลี่ยน |
| `extra_hosts` (docker) | `host.docker.internal:host-gateway` | `host.docker.internal:host-gateway` | ไม่เปลี่ยน |
| LibreOffice profile | `/tmp/lo-profile-{job_id}` | `/tmp/lo-profile-{job_id}` | ไม่เปลี่ยน |
| Default font | Noto Sans Thai | **Noto Sans Thai** (ติดตั้งผ่าน apt) | ใช้ `apt install fonts-noto fonts-noto-cjk` แทน copy .ttf |
| Image snap multiple | 28 | **112** (= 28×4) | Qwen2.5-VL MRope ต้องการ `(H/28) % 4 == 0` และ `(W/28) % 4 == 0` — 56 ไม่เพียงพอ ยังได้ GGML_ASSERT |

---

## 6. Order of Implementation (ลำดับการทำงานที่แนะนำ)

```
Phase 0 (Host setup)           ✅ DONE — Ollama + RTX 3060, model pulled
  ↓
Phase 1 (Scaffold)             ✅ DONE — FastAPI skeleton รันได้
  ↓
Phase 2 (Preprocessor)  ─┐
Phase 3 (OCR client)     ├─→  ✅ DONE (ทั้ง 3 ส่วน)
Phase 5 (MD generator)  ─┘
  ↓
Phase 4 (Orchestrator)         ✅ DONE — streaming pipeline (O(1 page) RAM)
  ↓
Phase 6 (PDF generator)        ✅ DONE — LibreOffice headless, Thai font ผ่าน
  ↓
Phase 7 (API routes)           ✅ DONE
  ↓
Phase 8 (Frontend UI)          ✅ DONE
  ↓
Phase 9 (Dockerization)        ✅ DONE — container ทำงานที่ localhost:8000
  ↓
Phase 10 (Testing)             🔲 TODO
  ↓
Phase 11 (Docs & Deploy)       🔲 TODO
```

---

## 7. Risks & Mitigations

| ความเสี่ยง | ผลกระทบ | วิธีแก้ |
|-----------|--------|--------|
| VRAM RTX 3060 ไม่พอสำหรับ 3B | OOM | Fallback ไป 2B model, เพิ่มตัวเลือกใน config |
| Ollama ตอบช้า/timeout | User รอนาน | ทำ async + progress bar, เพิ่ม retry logic |
| LibreOffice หลาย job ชนกัน | PDF เสีย | **ใช้ profile แยก per-job** (technique จาก pdf-to-md-main) |
| Thai font ไม่ขึ้นใน PDF | ออกมาเป็นกรอบสี่เหลี่ยม | bake font เข้า image + fontconfig aliases + test บน container จริง |
| Docker → host connection fail | ใช้งานไม่ได้ | ตรวจ `OLLAMA_HOST=0.0.0.0` + `extra_hosts` + firewall |
| ตารางวิศวกรรมซับซ้อน OCR ผิด | ข้อมูลเพี้ยน | ใช้ prompt บังคับ output HTML table, verify ด้วย human-in-loop |
| PDF หลายหน้า RAM เต็ม | Crash | Streaming write markdown (อย่าเก็บทั้งเอกสารใน memory) |

---

## 8. Out of Scope (สำหรับ MVP นี้)

สิ่งที่ **จะไม่ทำ** ใน version แรก เพื่อให้ focus:
- User authentication / multi-tenant
- Cloud storage integration (S3, GCS)
- AI translation (มีอยู่แล้วใน pdf-to-md-main — phase 2)
- Searchable PDF (ข้อความซ้อนบน image) — เพิ่มได้ใน phase ถัดไป
- Excel export (.xlsx) — เพิ่มได้ถ้าจำเป็น
- Payment/subscription
- Admin dashboard
- Bug reporting system

---

## 9. Definition of Done (MVP)

โครงการถือว่าเสร็จเมื่อ:

1. ✅ รัน `docker-compose up` แล้วเข้าใช้งานได้ที่ `http://localhost:8000`
2. ✅ Upload PDF/ภาพ ได้ (drag & drop + multiple files)
3. ✅ OCR ผ่าน Typhoon OCR 1.5 (Ollama on host) สำเร็จ
4. ✅ แสดง progress ระหว่างประมวลผล
5. ✅ Download ได้เป็นไฟล์ **.md** (ชื่อไฟล์ = ชื่อ source ไม่ใช่ job_id)
6. ✅ Download ได้เป็นไฟล์ **.pdf** (ภาษาไทยถูกต้อง, Noto Sans Thai)
7. ✅ ตารางวิศวกรรมออกมาเป็น HTML table (ผ่าน Typhoon OCR prompt)
8. ✅ สูตร/สมการออกมาเป็น LaTeX (ผ่าน Typhoon OCR prompt)
9. 🔲 ทดสอบกับเอกสารจริงอย่างน้อย 3 ประเภท (text-heavy, table-heavy, image-heavy)
10. 🔲 README พร้อมใช้งาน

---

## 10. Quick Reference — คำสั่งที่ใช้บ่อย

```bash
# Host (Ubuntu)
nvidia-smi                                         # เช็ค GPU
systemctl status ollama                            # เช็ค Ollama
ollama list                                        # ดู model ที่ pull แล้ว
curl http://localhost:11434/api/tags              # test Ollama API

# Docker
docker-compose up --build                         # run stack
docker-compose logs -f web                        # ดู log
docker exec -it thai-ocr-web bash                 # เข้าไปใน container
docker exec thai-ocr-web fc-list | grep -i thai   # ตรวจ Thai font

# ภายใน container (debug PDF)
libreoffice --headless --convert-to pdf test.docx
pdffonts output.pdf                               # ดู font embedded
```

---

---

## 12. Implementation Notes — สิ่งที่เบี่ยงออกจากแผน (2026-04-10)

### 12.1 API Endpoint (OCR Client)

แผนเดิมระบุ `POST /api/generate` (Ollama native API) แต่ Typhoon OCR 1.5 ต้องใช้
OpenAI-compatible endpoint แทน:

```python
# ❌ แผนเดิม (ไม่ทำงาน)
POST /api/generate  { "model": ..., "images": [...], "prompt": ... }

# ✅ ที่ใช้จริง
OpenAI SDK → base_url="http://host.docker.internal:11434/v1"
POST /v1/chat/completions  { "model": ..., "messages": [{"role":"user", "content": [{"type":"image_url",...},{"type":"text",...}]}] }
```

Prompt ที่ใช้จริง = official Typhoon 1.5 prompt:
```
Read the text in the image and output in markdown format, including tables and LaTeX for formulas.
```
(ไม่ใช้ custom Thai prompt ที่เขียนไว้ในแผน เพราะ Typhoon รองรับไทย/อังกฤษได้เองอยู่แล้ว)

Package เพิ่มเติม: `openai>=1.0.0` ต้องเพิ่มใน `requirements.txt`

### 12.2 Image Preprocessing — Snap to Multiples of 112

Qwen2.5-VL (backbone ของ Typhoon OCR 1.5) แบ่ง image เป็น patches 14×14 px แล้ว merge 2×2 เป็น 28×28 px:

- MRope position encoding ต้องการ: **`(H/28) % 4 == 0` และ `(W/28) % 4 == 0`**
- ⇒ ทั้ง H และ W ต้องหารด้วย **112** (= 28×4) ลงตัว
- ตัวอย่าง failure: H=840 → 840/28=30, 30%4=2 → `GGML_ASSERT(a->ne[2] * 4 == b->ne[0]) failed`
- การ snap ที่ 56 (= 28×2) ไม่เพียงพอ — กรณี H=840 snap เป็น 840 (หารด้วย 56 ลงตัว) แต่ 840/28=30 ไม่หารด้วย 4 ลงตัว
- **แก้ไข:** ใช้ `_SNAP = 112` ใน `services/preprocessor.py` (เปลี่ยนจาก 56)
- `IMAGE_TARGET_WIDTH = 1120` = 112×10 (เป็น multiple ของ 112 พอดี)

### 12.3 VRAM / OOM

| ค่า | ผลลัพธ์ |
|-----|--------|
| `image_target_width=1800`, `max_tokens=16384` | Model runner หยุด (OOM บน RTX 3060 12GB) |
| `image_target_width=1120`, `max_tokens=8192` | ✅ ทำงานได้ปกติ |

### 12.4 Streaming Pipeline — Memory Architecture

แผนเดิมไม่ได้ระบุการจัดการ memory อย่างชัดเจน การ implement จริงพบว่า
ถ้าโหลดทุกหน้าพร้อมกันจะ OOM กับ PDF หลายหน้า จึงออกแบบใหม่เป็น **true streaming**:

```
# ❌ แบบเดิม (batch — O(N pages) RAM)
all_images = preprocess_document(file)   # โหลดทุกหน้าก่อน
for img in all_images:
    pages.append(ocr(img))               # สะสม OCR text ทั้งหมด
write_markdown(pages)                    # เขียนทีเดียว

# ✅ แบบใหม่ (streaming — O(1 page) RAM)
total = count_pages(file)               # pdfinfo subprocess
with MarkdownWriter(...) as writer:
    for img_bytes, mime in preprocess_pages(file):   # generator, 1 หน้าต่อครั้ง
        md = await ocr_image(img_bytes)
        writer.write_page(md, idx)       # flush ทันที
        del img_bytes, md                # release ก่อนหน้าถัดไป
```

classes/functions ที่ใช้จริง:
- `preprocessor.count_pages(path)` — ใช้ `pdfinfo` subprocess
- `preprocessor.preprocess_pages(path)` — generator ที่ render 1 หน้าต่อ iteration
- `generators.markdown_generator.MarkdownWriter` — context manager แทน `write_markdown()` function

### 12.5 Thai Fonts — ติดตั้งผ่าน apt แทน copy .ttf

แผนเดิมระบุให้ `COPY fonts/NotoSansThai-Regular.ttf` เข้า image แต่เพื่อความสะดวก
และลดขนาด repo จึงใช้ `apt install fonts-noto fonts-noto-cjk` แทน
(ไม่ต้องมีโฟลเดอร์ `app/fonts/`)

### 12.6 Output File Naming

แผนเดิมระบุชื่อไฟล์ผลลัพธ์เป็น `{job_id}.md` / `{job_id}.pdf`
แก้ไขเป็น `{source_stem}.md` / `{source_stem}.pdf` เพื่อให้ผู้ใช้รู้ว่าไฟล์ไหนมาจากไฟล์ต้นฉบับไหน

### 12.7 StopIteration ใน asyncio Future (2026-04-10)

**อาการ:** Job ค้างที่ `processing` ทั้งที่ `completed_pages == total_pages` และ `.md` ไฟล์ถูกสร้างครบแล้ว ไม่มี log "Generating PDF" ปรากฏเลย

**สาเหตุ:** Python ห้าม `StopIteration` ออกจาก coroutine/generator ไปสู่ `asyncio.Future` โดยตรง (PEP 479) — เมื่อ `preprocess_pages()` generator หมด, `next(gen)` raise `StopIteration` ภายใน thread pool แต่ Future ปฏิเสธเก็บ exception นี้:

```
TypeError: StopIteration interacts badly with generators and cannot be raised into a Future
```

Future จึงไม่ resolve → `await loop.run_in_executor(None, next, gen)` ค้างตลอดไป → PDF ไม่ถูก generate → status ไม่เป็น `completed`

**แก้ไข:** เพิ่ม `_safe_next()` ที่ wrap `next()` และ catch `StopIteration` แล้ว return sentinel แทน:

```python
_EXHAUSTED = object()

def _safe_next(gen):
    try:
        return next(gen)
    except StopIteration:
        return _EXHAUSTED

# ใน while loop:
result = await loop.run_in_executor(None, _safe_next, gen)
if result is _EXHAUSTED:
    break
img_bytes, mime = result
```

**ไฟล์ที่แก้:** `services/orchestrator.py`

### 12.8 GGML_ASSERT Retry Logic (2026-04-10)

แม้จะแก้ `_SNAP = 112` แล้ว ยังอาจเกิด GGML assertion กับ image บางรูปที่ผ่านขนาดแปลกๆ มาได้ จึงเพิ่ม safety net:

เพิ่ม `_ocr_with_retry()` async helper ใน `services/orchestrator.py`:

```python
async def _ocr_with_retry(img_bytes: bytes, mime: str) -> str:
    """Attempt OCR; on GGML dimension assertion retry once at half resolution."""
    try:
        return await ocr_client.ocr_image(img_bytes, mime=mime)
    except Exception as exc:
        if "GGML_ASSERT" not in str(exc):
            raise
        logger.warning("GGML dimension assertion — retrying at 50% resolution")

        def _shrink() -> bytes:
            img = Image.open(io.BytesIO(img_bytes))
            if img.mode != "RGB":
                img = img.convert("RGB")
            w, h = img.size
            small = img.resize(
                (_round_to_multiple(w // 2), _round_to_multiple(h // 2)),
                Image.LANCZOS,
            )
            return _to_jpeg_bytes(small)

        small_bytes = await asyncio.to_thread(_shrink)
        return await ocr_client.ocr_image(small_bytes, mime=mime)
```

- ตรวจเฉพาะ `"GGML_ASSERT" in str(exc)` (ไม่ใช้ `"500"` เพราะ broad เกินไป)
- `_shrink()` wrapped ใน `asyncio.to_thread` เพื่อไม่บล็อก event loop
- Retry ครั้งเดียว — ถ้า fail อีกให้ raise ตามเดิม

**ไฟล์ที่แก้:** `services/orchestrator.py`

### 12.9 PDF Truncation Bug — DOCX Table Parser Stuck State (2026-04-10)

**อาการ:** `.md` มีเนื้อหา 20 หน้าครบ แต่ PDF ที่ generate ออกมามีแค่ 3 หน้า

**สาเหตุ:** ใน `generators/docx_generator.py` function `markdown_to_docx()` มี state machine สำหรับ parse HTML table:

```python
if re.match(r"<table", stripped, re.IGNORECASE):
    in_html_table = True
    html_buffer = [line]
    i += 1
    continue   # ← ข้าม </table> check สำหรับบรรทัดเดียวกัน!
```

OCR output วางทั้ง table บรรทัดเดียว: `<table>...</table><figure>` — เพราะ `continue` ทำให้ไม่ได้ check `</table>` ในบรรทัดนั้น `in_html_table` จึงค้างเป็น `True` และทุกบรรทัดถัดมา (รวมถึง `## Page 10` ถึง `## Page 20`) ถูก append เข้า `html_buffer` โดยไม่เขียนลง document เลย

ใน job `17473fec` ตัวกระตุ้นอยู่ที่บรรทัด 230 ของ `.md` (หน้า 9) — ทำให้หน้า 10–20 หายไปหมด

**แก้ไข 2 จุดใน `generators/docx_generator.py`:**

1. **Primary fix** — ตรวจ `</table>` ในบรรทัดเดียวกับที่เปิด `<table>`:

```python
if re.match(r"<table", stripped, re.IGNORECASE):
    in_html_table = True
    html_buffer = [line]
    if re.search(r"</table>", stripped, re.IGNORECASE):
        in_html_table = False
        _add_html_table(doc, "\n".join(html_buffer))
        html_buffer = []
    i += 1
    continue
```

1. **Safety net** — ถ้า `in_html_table=True` แล้วเจอ heading ให้ log warning และ reset state:

```python
if in_html_table:
    if re.match(r"^#{1,6}\s+", stripped):
        logger.warning("Unclosed <table> in OCR output — discarding buffer and resuming at heading")
        in_html_table = False
        html_buffer = []
        # fall through to heading handler
    else:
        html_buffer.append(line)
        if re.search(r"</table>", stripped, re.IGNORECASE):
            in_html_table = False
            _add_html_table(doc, "\n".join(html_buffer))
            html_buffer = []
        i += 1
        continue
```

**ไฟล์ที่แก้:** `generators/docx_generator.py`

---

**End of Master Plan**

> สร้างเมื่อ: 2026-04-09
> อัพเดทล่าสุด: 2026-04-10 (Phase 0–9 เสร็จสมบูรณ์ + Bug fixes: GGML_ASSERT, PDF truncation)
> อ้างอิง: `Research/*.md` + `Research/pdf-to-md-main/` (output strategy)
> Next step: Phase 10 (Testing) — ทดสอบกับเอกสารจริง 3 ประเภท
