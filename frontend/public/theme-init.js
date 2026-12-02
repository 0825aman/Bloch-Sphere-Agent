(function () {
  try {
    var saved = localStorage.getItem('qubitlab.theme') || 'system';
    var prefersDark =
      window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches;
    var resolved =
      saved === 'dark' || (saved === 'system' && prefersDark) ? 'dark' : 'light';
    document.documentElement.dataset.theme = resolved;
    document.documentElement.classList.toggle('dark', resolved === 'dark');
    document.documentElement.style.colorScheme = resolved;
  } catch (e) {}
})();
