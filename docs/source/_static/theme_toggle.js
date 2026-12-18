// Light/dark theme for the docs.
//
// The reader's preference ('auto', 'light' or 'dark') is kept in
// localStorage. 'auto' follows the OS colour scheme, live. The resolved theme
// goes on <html data-theme="...">, which dark.css and pygments_dark.css key
// off. This file loads in <head>, so the theme is set before the first paint.
(() => {
  const KEY = 'rich-rst-theme';
  const root = document.documentElement;
  const media = window.matchMedia('(prefers-color-scheme: dark)');

  const ICONS = { auto: 'fa-adjust', light: 'fa-sun-o', dark: 'fa-moon-o' };
  const LABELS = { auto: 'Auto', light: 'Light', dark: 'Dark' };

  const readPref = () => {
    try {
      const pref = localStorage.getItem(KEY);
      return pref in ICONS ? pref : 'auto';
    } catch {
      return 'auto'; // Storage blocked: follow the OS.
    }
  };

  const writePref = (pref) => {
    try {
      if (pref === 'auto') localStorage.removeItem(KEY);
      else localStorage.setItem(KEY, pref);
    } catch {
      // Storage blocked: the choice lasts for this page only.
    }
  };

  let pref = readPref();

  const resolved = () => (pref === 'auto' ? (media.matches ? 'dark' : 'light') : pref);

  // Each click changes what is on screen: from auto, go to the opposite of
  // the OS theme first, then the OS theme, then back to auto.
  const next = () => {
    const order = media.matches ? ['auto', 'light', 'dark'] : ['auto', 'dark', 'light'];
    return order[(order.indexOf(pref) + 1) % order.length];
  };

  const render = () => {
    root.dataset.theme = resolved();
    const button = document.getElementById('theme-toggle');
    if (!button) return;
    const label = `Theme: ${LABELS[pref]}${pref === 'auto' ? ` (${resolved()})` : ''}. Switch to ${LABELS[next()].toLowerCase()}.`;
    button.title = label;
    button.setAttribute('aria-label', label);
    button.querySelector('.fa').className = `fa ${ICONS[pref]}`;
  };

  render();
  media.addEventListener('change', render);

  document.addEventListener('DOMContentLoaded', () => {
    const button = document.getElementById('theme-toggle');
    if (!button) return;
    button.addEventListener('click', () => {
      pref = next();
      writePref(pref);
      render();
    });
    render();
  });

  // Another tab changed the preference.
  window.addEventListener('storage', (event) => {
    if (event.key !== KEY) return;
    pref = readPref();
    render();
  });
})();
