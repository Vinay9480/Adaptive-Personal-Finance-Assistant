/* FinanceIQ — Main JavaScript
   Handles: sidebar toggle, dark mode, toasts, keyboard shortcuts, global search
*/

// ── Sidebar ──────────────────────────────────────────────────
const sidebar      = document.querySelector('.sidebar');
const mainContent  = document.querySelector('.main-content');
const toggleBtn    = document.getElementById('sidebarToggle');
const mobileOverlay = document.getElementById('mobileOverlay');

if (toggleBtn) {
  toggleBtn.addEventListener('click', () => {
    if (window.innerWidth <= 768) {
      sidebar.classList.toggle('mobile-open');
      mobileOverlay.classList.toggle('active');
    } else {
      sidebar.classList.toggle('collapsed');
      mainContent.classList.toggle('expanded');
      localStorage.setItem('sidebarCollapsed', sidebar.classList.contains('collapsed'));
    }
  });
}

if (mobileOverlay) {
  mobileOverlay.addEventListener('click', () => {
    sidebar.classList.remove('mobile-open');
    mobileOverlay.classList.remove('active');
  });
}

// Restore sidebar state on desktop
if (window.innerWidth > 768 && localStorage.getItem('sidebarCollapsed') === 'true') {
  sidebar?.classList.add('collapsed');
  mainContent?.classList.add('expanded');
}

// ── Dark Mode ─────────────────────────────────────────────────
const darkToggle = document.getElementById('darkModeToggle');
const root       = document.documentElement;

function setDarkMode(on) {
  root.setAttribute('data-theme', on ? 'dark' : 'light');
  localStorage.setItem('darkMode', on ? '1' : '0');
  if (darkToggle) darkToggle.textContent = on ? '☀️' : '🌙';
}

// Init dark mode from preference
const prefersDark = localStorage.getItem('darkMode') === '1' ||
  (localStorage.getItem('darkMode') === null && window.matchMedia('(prefers-color-scheme: dark)').matches);
setDarkMode(prefersDark);

if (darkToggle) {
  darkToggle.addEventListener('click', () => {
    setDarkMode(root.getAttribute('data-theme') !== 'dark');
  });
}

// ── Toast Notifications ───────────────────────────────────────
function showToast(message, type = 'info', title = null) {
  const container = document.querySelector('.toast-container') || createToastContainer();
  const icons = { success: '✅', danger: '⚠️', warning: '🔔', info: 'ℹ️' };
  const titles = { success: 'Success', danger: 'Alert', warning: 'Warning', info: 'Info' };

  const toast = document.createElement('div');
  toast.className = `toast ${type}`;
  toast.innerHTML = `
    <span class="toast-icon">${icons[type] || 'ℹ️'}</span>
    <div class="toast-body">
      <div class="toast-title">${title || titles[type]}</div>
      <div class="toast-message">${message}</div>
    </div>
    <button onclick="this.parentElement.remove()" style="background:none;border:none;cursor:pointer;color:var(--neutral-400);font-size:1.1rem;padding:0 0 0 8px;">×</button>
  `;
  container.appendChild(toast);
  setTimeout(() => toast.remove(), 5000);
}

function createToastContainer() {
  const c = document.createElement('div');
  c.className = 'toast-container';
  document.body.appendChild(c);
  return c;
}

// Convert Flask flash messages to toasts on page load
document.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('.flash-message').forEach(el => {
    const type = el.dataset.category || 'info';
    showToast(el.dataset.message, type);
    el.remove();
  });
});

// Expose globally
window.showToast = showToast;

// ── Keyboard Shortcuts ────────────────────────────────────────
document.addEventListener('keydown', (e) => {
  // Ignore when typing in inputs
  if (['INPUT','TEXTAREA','SELECT'].includes(e.target.tagName)) return;

  if (e.key === 'n' || e.key === 'N') {
    const addLink = document.getElementById('quickAddLink');
    if (addLink) window.location.href = addLink.href;
  }
  if (e.key === 's' || e.key === 'S') {
    const smsLink = document.getElementById('smsImportLink');
    if (smsLink) window.location.href = smsLink.href;
  }
  if (e.key === '/') {
    e.preventDefault();
    document.querySelector('.topbar-search input')?.focus();
  }
});

// ── INR Formatter ─────────────────────────────────────────────
function formatINR(amount) {
  const abs = Math.abs(amount);
  const str = abs.toFixed(2);
  const [int, dec] = str.split('.');
  let formatted = '';
  if (int.length > 3) {
    const last3 = int.slice(-3);
    let rest = int.slice(0, -3);
    const groups = [];
    while (rest.length > 2) { groups.unshift(rest.slice(-2)); rest = rest.slice(0, -2); }
    if (rest) groups.unshift(rest);
    formatted = groups.join(',') + ',' + last3;
  } else {
    formatted = int;
  }
  return (amount < 0 ? '-₹' : '₹') + formatted + '.' + dec;
}
window.formatINR = formatINR;

// ── Confirm Delete ─────────────────────────────────────────────
document.querySelectorAll('[data-confirm]').forEach(el => {
  el.addEventListener('click', (e) => {
    if (!confirm(el.dataset.confirm || 'Are you sure?')) e.preventDefault();
  });
});

// ── Progress Bar Animations ─────────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('.progress-bar[data-width]').forEach(bar => {
    setTimeout(() => { bar.style.width = bar.dataset.width + '%'; }, 100);
  });
});
