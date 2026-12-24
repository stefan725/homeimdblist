// Stable entry point: fetch the installed version without using browser cache.
(async () => {
  const base = '/homeimdblist/';
  try {
    const response = await fetch(base + 'version.json', {cache: 'no-store'});
    if (!response.ok) throw new Error('Unable to read Home IMDb List version');
    const {version} = await response.json();
    if (!/^\d+\.\d+\.\d+$/.test(version)) throw new Error('Invalid version');
    await import(base + 'cards.js?v=' + encodeURIComponent(version));
  } catch (error) {
    console.error('Home IMDb List failed to load', error);
  }
})();
