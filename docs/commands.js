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

// A reload can restore the top if Chrome cached a page without this section.
function visitSection() {
  const target = document.getElementById(location.hash.slice(1));
  if (!target) return;
  menu.setAttribute('aria-expanded', String(target.id === 'sections'));
  target.tabIndex = -1;
  target.focus({ preventScroll: true });
  target.scrollIntoView();
}
globalThis.addEventListener('pageshow', () => requestAnimationFrame(visitSection));
globalThis.addEventListener('hashchange', visitSection);

function clearFeedback(button, feedback) {
  button.textContent = 'Copy';
  button.classList.remove('done');
  feedback.classList.remove('visually-hidden');
  feedback.textContent = '';
}

// Commands share the page selection. Only the latest click may update it.
let latestAttempt = 0;
let fallback;
function clearFallback() {
  if (!fallback) return;
  fallback.feedback.textContent = '';
  const selection = globalThis.getSelection();
  if (selection.rangeCount && selection.getRangeAt(0) === fallback.range) {
    selection.removeAllRanges();
  }
  fallback = undefined;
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
    const attempt = ++latestAttempt;
    clearFallback();
    clearTimeout(reset);
    clearFeedback(button, feedback);
    try {
      await navigator.clipboard.writeText(code.textContent);
      if (attempt !== latestAttempt) return;
      button.textContent = 'Copied';
      button.classList.add('done');
      feedback.classList.add('visually-hidden');
      feedback.textContent = 'Command copied';
    } catch {
      if (attempt !== latestAttempt) return;
      const range = document.createRange();
      range.selectNodeContents(code);
      const selection = globalThis.getSelection();
      selection.removeAllRanges();
      selection.addRange(range);
      fallback = { feedback, range };
      feedback.textContent = 'Command selected. Use your device’s Copy action.';
    }
    reset = setTimeout(clearFeedback, 3000, button, feedback);
  });
  code.after(button);
  code.parentElement.after(feedback);
}
