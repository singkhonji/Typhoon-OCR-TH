/**
 * upload.js — drag-and-drop + click-to-browse file upload
 * POSTs to /api/upload and hands the new job_id to jobs.js
 */

(function () {
  const dropZone   = document.getElementById('drop-zone');
  const fileInput  = document.getElementById('file-input');
  const errBanner  = document.getElementById('upload-error');

  // ── Click to open file picker ──────────────────────────────────────────────
  dropZone.addEventListener('click', () => fileInput.click());

  fileInput.addEventListener('change', () => {
    if (fileInput.files.length) uploadFiles(fileInput.files);
    fileInput.value = '';       // reset so same file can be re-selected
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
    if (e.dataTransfer.files.length) uploadFiles(e.dataTransfer.files);
  });

  // ── Upload helper ──────────────────────────────────────────────────────────
  async function uploadFiles(files) {
    hideError();
    for (const file of files) {
      await uploadOne(file);
    }
  }

  async function uploadOne(file) {
    const form = new FormData();
    form.append('file', file);

    try {
      const res  = await fetch('/api/upload', { method: 'POST', body: form });
      const data = await res.json();

      if (!res.ok) {
        showError(data.detail ?? `Upload failed (${res.status})`);
        return;
      }

      // Register job for polling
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
