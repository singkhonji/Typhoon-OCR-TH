/**
 * viewer.js — Markdown preview panel
 * Exposes showPreview(jobId, filename) used by jobs.js
 */

(function () {
  const section = document.getElementById('viewer-section');
  const title   = document.getElementById('viewer-title');
  const content = document.getElementById('viewer-content');
  const closeBtn= document.getElementById('viewer-close');

  closeBtn.addEventListener('click', () => section.classList.add('hidden'));

  window.showPreview = async function (jobId, filename) {
    section.classList.remove('hidden');
    title.textContent  = `ผลลัพธ์ — ${filename}`;
    content.innerHTML  = '<p class="text-gray-400 animate-pulse">กำลังโหลด…</p>';
    section.scrollIntoView({ behavior: 'smooth', block: 'start' });

    try {
      const res = await fetch(`/api/jobs/${jobId}/preview`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const md = await res.text();

      // Render Markdown → HTML
      const html = marked.parse(md, { gfm: true, breaks: false });
      content.innerHTML = html;

      // Render KaTeX math if library is ready
      renderMath(content);

    } catch (err) {
      content.innerHTML = `<p class="text-red-500">ไม่สามารถโหลดผลลัพธ์: ${err.message}</p>`;
    }
  };

  function renderMath(el) {
    if (typeof renderMathInElement === 'function') {
      renderMathInElement(el, {
        delimiters: [
          { left: '$$', right: '$$', display: true  },
          { left: '$',  right: '$',  display: false },
        ],
        throwOnError: false,
      });
    } else {
      // KaTeX not yet loaded — retry once after a short delay
      setTimeout(() => {
        if (typeof renderMathInElement === 'function') renderMath(el);
      }, 500);
    }
  }
})();
