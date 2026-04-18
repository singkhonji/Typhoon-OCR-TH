/**
 * jobs.js — job queue management and status polling
 * Exposes addJob() used by upload.js
 */

(function () {
  const jobsSection  = document.getElementById('jobs-section');
  const jobsList     = document.getElementById('jobs-list');
  const clearBtn     = document.getElementById('clear-done-btn');

  // Map of job_id → interval ID (for polling)
  const polling = {};

  // ── Public API ─────────────────────────────────────────────────────────────
  window.addJob = function (jobData) {
    // Show section on first job
    jobsSection.classList.remove('hidden');

    const card = createCard(jobData);
    jobsList.prepend(card);

    if (['pending', 'processing'].includes(jobData.status)) {
      startPolling(jobData.job_id);
    }
  };

  // ── Clear completed / failed ───────────────────────────────────────────────
  clearBtn.addEventListener('click', () => {
    [...jobsList.querySelectorAll('[data-job-id]')].forEach((card) => {
      const status = card.dataset.status;
      if (['completed', 'failed'].includes(status)) card.remove();
    });
    if (!jobsList.children.length) jobsSection.classList.add('hidden');
  });

  // ── Card builder ───────────────────────────────────────────────────────────
  function createCard(job) {
    const card = document.createElement('div');
    card.className = 'job-card flex flex-col gap-2 rounded-lg border border-gray-200 p-4 text-sm';
    card.dataset.jobId = job.job_id;
    card.dataset.status = job.status;
    renderCard(card, job);
    return card;
  }

  function renderCard(card, job) {
    const total    = job.total_pages    || 0;
    const done     = job.completed_pages || 0;
    const pct      = total > 0 ? Math.round((done / total) * 100) : 0;
    const isBusy   = ['pending', 'processing'].includes(job.status);
    const isOk     = job.status === 'completed';
    const fmts     = Array.isArray(job.output_formats) ? job.output_formats : ['md', 'pdf'];
    card.dataset.status = job.status;

    const statusLabel = {
      pending:    '⏳ รอคิว',
      processing: `🔄 กำลังประมวลผล (${done}/${total || '?'} หน้า)`,
      completed:  '✅ เสร็จสิ้น',
      failed:     '❌ ล้มเหลว',
    }[job.status] ?? job.status;

    const badgeColor = {
      pending:    'bg-yellow-100 text-yellow-700',
      processing: 'bg-blue-100 text-blue-700',
      completed:  'bg-green-100 text-green-700',
      failed:     'bg-red-100 text-red-700',
    }[job.status] ?? 'bg-gray-100 text-gray-700';

    card.innerHTML = `
      <div class="flex items-start justify-between gap-2">
        <div class="min-w-0">
          <p class="font-medium text-gray-800 truncate">${escHtml(job.filename)}</p>
          <p class="text-xs text-gray-400 mt-0.5">${job.job_id}</p>
        </div>
        <span class="shrink-0 text-xs font-medium px-2 py-0.5 rounded-full ${badgeColor}">${statusLabel}</span>
      </div>
      ${isBusy
        ? `<div class="w-full bg-gray-200 rounded-full h-1.5">
             <div class="bg-blue-500 h-1.5 rounded-full progress-animate"
                  style="width: ${pct || 5}%"></div>
           </div>`
        : ''}
      ${isOk
        ? `<div class="flex gap-2 flex-wrap">
             <button data-action="preview"
                     class="text-xs bg-indigo-50 hover:bg-indigo-100 text-indigo-700 px-3 py-1 rounded-full transition">
               👁 Preview
             </button>
             ${fmts.includes('md') ? `
             <a href="/api/jobs/${job.job_id}/download?fmt=md"
                download class="text-xs bg-gray-100 hover:bg-gray-200 text-gray-700 px-3 py-1 rounded-full transition">
               ⬇ ดาวน์โหลด .md
             </a>` : ''}
             ${fmts.includes('docx') ? `
             <a href="/api/jobs/${job.job_id}/download?fmt=docx"
                download class="text-xs bg-blue-100 hover:bg-blue-200 text-blue-700 px-3 py-1 rounded-full transition">
               ⬇ ดาวน์โหลด .docx
             </a>` : ''}
             ${fmts.includes('pdf') ? `
             <a href="/api/jobs/${job.job_id}/download?fmt=pdf"
                download class="text-xs bg-gray-100 hover:bg-gray-200 text-gray-700 px-3 py-1 rounded-full transition">
               ⬇ ดาวน์โหลด .pdf
             </a>` : ''}
             ${fmts.includes('md') ? `
             <a href="/api/jobs/${job.job_id}/download?fmt=zip"
                download class="text-xs bg-emerald-100 hover:bg-emerald-200 text-emerald-700 px-3 py-1 rounded-full transition font-medium">
               📦 ดาวน์โหลด .zip (md + รูป)
             </a>` : ''}
           </div>`
        : ''}
      ${job.status === 'failed' && job.error
        ? `<p class="text-xs text-red-500 bg-red-50 rounded p-2 break-words">${escHtml(job.error)}</p>`
        : ''}
    `;

    // Preview button handler
    card.querySelector('[data-action="preview"]')?.addEventListener('click', () => {
      if (typeof showPreview === 'function') showPreview(job.job_id, job.filename);
    });
  }

  // ── Polling ────────────────────────────────────────────────────────────────
  function startPolling(jobId) {
    if (polling[jobId]) return;
    polling[jobId] = setInterval(() => pollJob(jobId), 2000);
  }

  async function pollJob(jobId) {
    try {
      const res  = await fetch(`/api/jobs/${jobId}/status`);
      const data = await res.json();

      const card = jobsList.querySelector(`[data-job-id="${jobId}"]`);
      if (!card) {
        clearInterval(polling[jobId]);
        delete polling[jobId];
        return;
      }

      renderCard(card, { ...data, job_id: jobId, filename: card.querySelector('p.font-medium')?.textContent ?? '' });

      if (['completed', 'failed'].includes(data.status)) {
        clearInterval(polling[jobId]);
        delete polling[jobId];
      }
    } catch (_) { /* silently ignore network blips */ }
  }

  // ── Utils ──────────────────────────────────────────────────────────────────
  function escHtml(str) {
    return String(str)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }
})();
