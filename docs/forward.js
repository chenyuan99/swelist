// Only Pages owns the move. Never forward arbitrary queries, fragments or credentials.
if (location.origin === 'https://yuanchen.io' &&
    ['/swelist', '/swelist/', '/swelist/index.html'].includes(location.pathname)) {
  const destination = new URL('https://www.offerplus.io/swelist');
  const query = new URLSearchParams(location.search);
  const supported = {
    ref: ['readme', 'github', 'pypi'],
    utm_source: ['github', 'pypi', 'readme'],
    utm_medium: ['referral', 'link'],
    utm_campaign: ['swelist', 'demo'],
  };
  for (const [key, values] of Object.entries(supported)) {
    const entries = query.getAll(key);
    if (entries.length === 1 && values.includes(entries[0])) destination.searchParams.set(key, entries[0]);
  }
  const sections = ['top', 'sections', 'demo', 'demo-title', 'run', 'offerplus',
    'apply', 'tracker', 'profile', 'skills', 'resume', 'jobgpt'];
  if (sections.includes(location.hash.slice(1))) destination.hash = location.hash;
  location.replace(destination.href);
}
