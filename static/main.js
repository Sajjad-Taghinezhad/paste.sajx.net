'use strict';

// ── Copy to clipboard ────────────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', function () {
  const copyBtn = document.getElementById('copy-btn');
  if (copyBtn) {
    copyBtn.addEventListener('click', function () {
      const targetId = copyBtn.dataset.target;
      const el = document.getElementById(targetId);
      if (!el) return;

      const text = el.innerText || el.textContent;
      navigator.clipboard.writeText(text).then(function () {
        const orig = copyBtn.textContent;
        copyBtn.textContent = 'Copied!';
        setTimeout(function () { copyBtn.textContent = orig; }, 1500);
      }).catch(function () {
        // Fallback for older browsers
        const ta = document.createElement('textarea');
        ta.value = text;
        ta.style.position = 'fixed';
        ta.style.opacity = '0';
        document.body.appendChild(ta);
        ta.select();
        document.execCommand('copy');
        document.body.removeChild(ta);
        const orig = copyBtn.textContent;
        copyBtn.textContent = 'Copied!';
        setTimeout(function () { copyBtn.textContent = orig; }, 1500);
      });
    });
  }

  // ── Tab switching ──────────────────────────────────────────────────────────
  const tabBtns = document.querySelectorAll('.tab-btn');
  tabBtns.forEach(function (btn) {
    btn.addEventListener('click', function () {
      const tab = btn.dataset.tab;
      tabBtns.forEach(function (b) { b.classList.remove('active'); });
      btn.classList.add('active');

      document.querySelectorAll('.tab-panel').forEach(function (panel) {
        panel.classList.add('hidden');
      });
      const target = document.getElementById('tab-' + tab);
      if (target) target.classList.remove('hidden');
    });
  });
});
