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

