// Follow the OS colour scheme until the reader picks a theme with the toggle.
//
// sphinx_rtd_dark_mode keeps the chosen theme in localStorage['theme'] and only
// supports a fixed default. This script runs before its loader and writes the
// system theme there, remembering what it wrote in localStorage['theme-auto'].
// If 'theme' no longer matches 'theme-auto', the reader used the toggle, so
// their choice wins. Toggling back to the system theme resumes following it.
(() => {
  const media = window.matchMedia('(prefers-color-scheme: dark)');
  const systemTheme = () => (media.matches ? 'dark' : 'light');

  const followingSystem = () => {
    const theme = localStorage.getItem('theme');
    return theme === null || theme === localStorage.getItem('theme-auto');
  };

  const apply = (theme) => {
    localStorage.setItem('theme', theme);
    localStorage.setItem('theme-auto', theme);
    document.documentElement.setAttribute('data-theme', theme);
  };

  if (followingSystem()) apply(systemTheme());

  media.addEventListener('change', () => {
    if (!followingSystem()) return;
    const theme = systemTheme();
    apply(theme);
    // Keep the toggle's sun/moon icon in step with the new theme.
    const moon = document.getElementById('themeMoon');
    const sun = document.getElementById('themeSun');
    if (moon && sun) {
      moon.style.display = theme === 'dark' ? 'none' : '';
      sun.style.display = theme === 'dark' ? '' : 'none';
    }
  });
})();
