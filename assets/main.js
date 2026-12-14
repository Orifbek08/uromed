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
  // Сертификатлар: айлантириш тугмалари
  var list = document.getElementById('certs-list');
  document.querySelectorAll('.certs__btn').forEach(function (b) {
    b.addEventListener('click', function () {
      if (list) list.scrollBy({ left: Number(b.dataset.dir) * list.clientWidth * 0.8, behavior: 'smooth' });
    });
  });

  // Катталаштириб кўриш ойнаси
  var box = document.getElementById('lightbox');
  if (box && typeof box.showModal === 'function') {
    var img = box.querySelector('img');
    var cap = box.querySelector('figcaption');
    var prev = box.querySelector('[data-lb="prev"]');
    var next = box.querySelector('[data-lb="next"]');
    var group = [], idx = 0;
    var show = function (i) {
      idx = (i + group.length) % group.length;
      var a = group[idx];
      img.src = a.getAttribute('href');
      img.alt = a.dataset.caption || '';
      cap.textContent = a.dataset.caption || '';
      prev.hidden = next.hidden = group.length < 2;
    };
    document.querySelectorAll('[data-lightbox]').forEach(function (a) {
      a.addEventListener('click', function (e) {
        e.preventDefault();
        group = Array.prototype.slice.call(document.querySelectorAll('[data-lightbox="' + a.dataset.lightbox + '"]'));
        show(group.indexOf(a));
        box.showModal();
      });
    });
    prev.addEventListener('click', function () { show(idx - 1); });
    next.addEventListener('click', function () { show(idx + 1); });
    box.querySelector('[data-lb="close"]').addEventListener('click', function () { box.close(); });
    box.addEventListener('click', function (e) { if (e.target === box) box.close(); });
    box.addEventListener('keydown', function (e) {
      if (e.key === 'ArrowLeft') show(idx - 1);
      if (e.key === 'ArrowRight') show(idx + 1);
    });
    box.addEventListener('close', function () { img.removeAttribute('src'); });
  }
})();
