/**
 * upload.js — drag-and-drop + click-to-browse file upload
 * Shows a format picker after file selection, then POSTs to /api/upload.
 */

(function () {
  const dropZone  = document.getElementById('drop-zone');
  const fileInput = document.getElementById('file-input');
  const errBanner = document.getElementById('upload-error');

  // ── Inject format picker panel (hidden by default) ─────────────────────────
  const pickerEl = document.createElement('div');
  pickerEl.id = 'format-picker';
  pickerEl.className = 'hidden mt-4 bg-blue-50 border border-blue-200 rounded-lg p-4';
  pickerEl.innerHTML = `
    <p class="text-sm font-semibold text-gray-700 mb-3">เลือก Output Format:</p>
    <div class="flex flex-wrap gap-4 mb-4">
      <label class="flex items-center gap-2 cursor-pointer select-none">
        <input type="checkbox" class="fmt-check w-4 h-4 accent-blue-600" value="md" checked>
        <span class="text-sm text-gray-700">📄 Markdown <span class="text-gray-400">(.md)</span></span>
      </label>
      <label class="flex items-center gap-2 cursor-pointer select-none">
        <input type="checkbox" class="fmt-check w-4 h-4 accent-blue-600" value="docx">
        <span class="text-sm text-gray-700">📝 DOCX <span class="text-gray-400">(.docx)</span></span>
      </label>
      <label class="flex items-center gap-2 cursor-pointer select-none">
        <input type="checkbox" class="fmt-check w-4 h-4 accent-blue-600" value="pdf" checked>
        <span class="text-sm text-gray-700">📑 PDF <span class="text-gray-400">(.pdf)</span></span>
      </label>
    </div>
    <div class="flex items-center gap-3">
      <button id="start-ocr-btn"
              class="bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium px-5 py-2 rounded-lg transition">
        ▶ เริ่ม OCR
      </button>
      <button id="cancel-pick-btn"
              class="text-sm text-gray-500 hover:text-gray-700 underline">
        ยกเลิก
      </button>
      <span id="picker-filenames" class="text-xs text-gray-400 truncate"></span>
    </div>
  `;
  // Insert after drop-zone, before error banner
  dropZone.parentNode.insertBefore(pickerEl, errBanner);

  // Pending files waiting for format selection
  let pendingFiles = null;

  // ── Click to open file picker ──────────────────────────────────────────────
  dropZone.addEventListener('click', () => fileInput.click());

  fileInput.addEventListener('change', () => {
    if (fileInput.files.length) showPicker(fileInput.files);
    fileInput.value = '';
  });

  // ── Drag-and-drop ──────────────────────────────────────────────────────────
  dropZone.addEventListener('dragover', (e) => {
    e.preventDefault();
    dropZone.classList.add('drag-over');
  });

  ['dragleave', 'dragend'].forEach((evt) =>
    dropZone.addEventListener(evt, () => dropZone.classList.remove('drag-over'))
  );

  dropZone.addEventListener('drop', (e) => {
    e.preventDefault();
    dropZone.classList.remove('drag-over');
    if (e.dataTransfer.files.length) showPicker(e.dataTransfer.files);
  });

  // ── Format picker logic ────────────────────────────────────────────────────
  function showPicker(files) {
    // Copy into a plain Array so File objects remain valid after the
    // drag event ends (DataTransfer.files may be cleared asynchronously).
    pendingFiles = Array.from(files);
    hideError();

    // Show filenames in picker
    const names = [...files].map((f) => f.name).join(', ');
    pickerEl.querySelector('#picker-filenames').textContent =
      files.length === 1 ? names : `${files.length} ไฟล์`;

    pickerEl.classList.remove('hidden');
    dropZone.classList.add('opacity-50', 'pointer-events-none');
  }

  function hidePicker() {
    pickerEl.classList.add('hidden');
    dropZone.classList.remove('opacity-50', 'pointer-events-none');
    pendingFiles = null;
  }

  pickerEl.querySelector('#cancel-pick-btn').addEventListener('click', hidePicker);

  pickerEl.querySelector('#start-ocr-btn').addEventListener('click', async () => {
    if (!pendingFiles) return;

    const checked = [...pickerEl.querySelectorAll('.fmt-check:checked')].map((cb) => cb.value);
    const formats = checked.length ? checked : ['md', 'pdf'];

    const files = pendingFiles;
    hidePicker();

    hideError();
    for (const file of files) {
      await uploadOne(file, formats);
    }
  });

  // ── Upload helper ──────────────────────────────────────────────────────────
  async function uploadOne(file, formats) {
    const form = new FormData();
    form.append('file', file);
    form.append('output_formats', formats.join(','));

    try {
      const res  = await fetch('/api/upload', { method: 'POST', body: form });
      const data = await res.json();

      if (!res.ok) {
        showError(data.detail ?? `Upload failed (${res.status})`);
        return;
      }

      if (typeof addJob === 'function') addJob(data);

    } catch (err) {
      showError(`Network error: ${err.message}`);
    }
  }

  function showError(msg) {
    errBanner.textContent = msg;
    errBanner.classList.remove('hidden');
  }

  function hideError() {
    errBanner.classList.add('hidden');
  }
})();
