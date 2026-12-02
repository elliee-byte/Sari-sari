document.addEventListener('DOMContentLoaded', () => {
  const photoInput = document.querySelector('input[name="photos"]');
  const photoCount = document.getElementById('photo-count');
  if (photoInput && photoCount) {
    photoInput.addEventListener('change', () => {
      const count = photoInput.files.length;
      photoCount.textContent = count ? `${count} photo(s) selected.` : 'No photos selected.';
      if (count > 5) {
        photoCount.textContent = 'Please select no more than five photos.';
        photoInput.value = '';
      }
    });
  }
});


  // Account menu: toggle on click and close on outside click or Escape.
  const accountDropdown = document.getElementById('accountDropdown');
  if (accountDropdown) {
    const trigger = accountDropdown.querySelector('.account-trigger');
    const menu = accountDropdown.querySelector('.account-menu');
    const closeAccountMenu = () => {
      menu.hidden = true;
      trigger.setAttribute('aria-expanded', 'false');
    };
    trigger.addEventListener('click', (event) => {
      event.stopPropagation();
      const willOpen = menu.hidden;
      menu.hidden = !willOpen;
      trigger.setAttribute('aria-expanded', String(willOpen));
    });
    document.addEventListener('click', (event) => {
      if (!accountDropdown.contains(event.target)) closeAccountMenu();
    });
    document.addEventListener('keydown', (event) => {
      if (event.key === 'Escape') {
        closeAccountMenu();
        trigger.focus();
      }
    });
  }


/* Appearance selector: stored locally on this browser. */
document.addEventListener('DOMContentLoaded', () => {
  const root = document.documentElement;
  const picker = document.getElementById('customAccent');
  const choices = document.querySelectorAll('[data-theme-choice]');
  const applyTheme = (theme) => {
    document.body.dataset.theme = theme;
    localStorage.setItem('sari-theme', theme);
    choices.forEach(button => button.classList.toggle('active', button.dataset.themeChoice === theme));
  };
  const savedTheme = localStorage.getItem('sari-theme') || 'default';
  applyTheme(savedTheme);
  choices.forEach(button => button.addEventListener('click', () => applyTheme(button.dataset.themeChoice)));
  if (picker) {
    const savedColor = localStorage.getItem('sari-custom-accent');
    if (savedColor) picker.value = savedColor;
    root.style.setProperty('--red', picker.value);
    picker.addEventListener('input', () => {
      root.style.setProperty('--red', picker.value);
      root.style.setProperty('--red-dark', picker.value);
      localStorage.setItem('sari-custom-accent', picker.value);
      applyTheme('custom');
    });
  }
  const customColor = localStorage.getItem('sari-custom-accent');
  if (customColor) {
    root.style.setProperty('--red', customColor);
    root.style.setProperty('--red-dark', customColor);
  }
});
