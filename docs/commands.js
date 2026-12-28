const menu = document.querySelector('nav button');
menu.hidden = false;
menu.addEventListener('click', () => {
  menu.setAttribute('aria-expanded', String(menu.getAttribute('aria-expanded') !== 'true'));
});
document.querySelector('nav').addEventListener('click', event => {
  if (event.target.closest('a')) menu.setAttribute('aria-expanded', 'false');
});
document.addEventListener('keydown', event => {
  if (event.key === 'Escape' && menu.getAttribute('aria-expanded') === 'true') {
    menu.setAttribute('aria-expanded', 'false');
    menu.focus();
  }
});

// Chrome can restore the top on reload if the previous page had no #demo yet.
if (performance.getEntriesByType('navigation')[0]?.type === 'reload') {
  globalThis.addEventListener('pageshow', () => {
    requestAnimationFrame(() => {
      if (location.hash === '#demo' && scrollY === 0) document.getElementById('demo').scrollIntoView();
    });
  }, { once: true });
}

// Keep the page usable without JavaScript or clipboard permission.
for (const code of document.querySelectorAll('.command code')) {
  const button = document.createElement('button');
  button.type = 'button';
  button.textContent = 'Copy';
  button.setAttribute('aria-label', 'Copy ' + code.textContent);
  const feedback = document.createElement('span');
  feedback.className = 'feedback';
  feedback.setAttribute('role', 'status');
  let reset;
  button.addEventListener('click', async () => {
    clearTimeout(reset);
    try {
      await navigator.clipboard.writeText(code.textContent);
      button.textContent = 'Copied';
      button.classList.add('done');
      feedback.classList.add('visually-hidden');
      feedback.textContent = 'Command copied';
    } catch {
      feedback.classList.remove('visually-hidden');
      const range = document.createRange();
      range.selectNodeContents(code);
      const selection = globalThis.getSelection();
      selection.removeAllRanges();
      selection.addRange(range);
      feedback.textContent = 'Command selected. Use your device’s Copy action.';
    }
    reset = setTimeout(() => {
      button.textContent = 'Copy';
      button.classList.remove('done');
      feedback.textContent = '';
    }, 3000);
  });
  code.after(button);
  code.parentElement.after(feedback);
}
