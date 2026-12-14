// УроМед: мобил меню ва WhatsApp орқали ёзилиш формаси.
(function () {
  var burger = document.querySelector('.burger');
  var nav = document.getElementById('nav');
  if (burger && nav) {
    var setOpen = function (open) {
      nav.classList.toggle('is-open', open);
      burger.setAttribute('aria-expanded', open ? 'true' : 'false');
    };
    burger.addEventListener('click', function () {
      setOpen(burger.getAttribute('aria-expanded') !== 'true');
    });
    nav.addEventListener('click', function (e) {
      if (e.target.closest('a')) setOpen(false);
    });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') setOpen(false);
    });
  }

  var form = document.getElementById('book-form');
  if (form) {
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      var name = form.elements.name.value.trim();
      var phone = form.elements.phone.value.trim();
      var dir = form.elements.dir.value;
      var comment = form.elements.comment.value.trim();
      var err = form.querySelector('.form__error');
      if (!name || phone.replace(/\D/g, '').length < 6) {
        err.textContent = form.dataset.error;
        err.hidden = false;
        (name ? form.elements.phone : form.elements.name).focus();
        return;
      }
      err.hidden = true;
      var msg = form.dataset.msg
        .replace('{name}', name)
        .replace('{phone}', phone)
        .replace('{dir}', dir);
      if (comment) msg += '\n' + comment;
      var url = 'https://wa.me/' + form.dataset.wa + '?text=' + encodeURIComponent(msg);
      window.open(url, '_blank', 'noopener');
    });
  }
})();
