/* ── QuickLink – main.js ───────────────────────────────────────────────────── */

/* ── Dark / light theme toggle ────────────────────────────────────────────── */
(function initTheme() {
  const stored = localStorage.getItem('ql-theme') || 'light';
  document.documentElement.setAttribute('data-bs-theme', stored);
  updateThemeIcon(stored);
})();

function updateThemeIcon(theme) {
  const icon = document.getElementById('themeIcon');
  if (!icon) return;
  icon.className = theme === 'dark' ? 'bi bi-sun-fill' : 'bi bi-moon-stars-fill';
}

document.addEventListener('DOMContentLoaded', function () {
  const btn = document.getElementById('themeToggle');
  if (btn) {
    btn.addEventListener('click', function () {
      const html  = document.documentElement;
      const next  = html.getAttribute('data-bs-theme') === 'dark' ? 'light' : 'dark';
      html.setAttribute('data-bs-theme', next);
      localStorage.setItem('ql-theme', next);
      updateThemeIcon(next);
    });
  }

  // Auto-dismiss alerts after 5 s
  document.querySelectorAll('.alert').forEach(function (el) {
    setTimeout(function () {
      const bsAlert = bootstrap.Alert.getOrCreateInstance(el);
      bsAlert.close();
    }, 5000);
  });
});

/* ── Toast helper ─────────────────────────────────────────────────────────── */
function showToast(message, type) {
  type = type || 'success';
  let container = document.getElementById('toastContainer');
  if (!container) {
    container = document.createElement('div');
    container.id = 'toastContainer';
    document.body.appendChild(container);
  }
  const toast = document.createElement('div');
  toast.className = `ql-toast ${type}`;
  toast.textContent = message;
  container.appendChild(toast);
  setTimeout(function () { toast.remove(); }, 3000);
}

/* ── Copy utilities ────────────────────────────────────────────────────────── */
function copyText(text) {
  navigator.clipboard.writeText(text).then(function () {
    showToast('Copied to clipboard!', 'success');
  }).catch(function () {
    showToast('Copy failed.', 'danger');
  });
}

/* ── Password toggle ──────────────────────────────────────────────────────── */
function togglePwd(inputId, btn) {
  const input = document.getElementById(inputId);
  if (!input) return;
  if (input.type === 'password') {
    input.type = 'text';
    btn.innerHTML = '<i class="bi bi-eye-slash"></i>';
  } else {
    input.type = 'password';
    btn.innerHTML = '<i class="bi bi-eye"></i>';
  }
}

/* ── CSRF token helper for inline forms ───────────────────────────────────── */
// Jinja renders {{ csrf_token_input() }} via a context processor;
// this JS fallback isn't needed but kept for completeness.
