// УроМед: мобил меню, ёзилиш формаси (Bitrix24), сертификатлар.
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

  // Ёзилиш формаси: заявка Bitrix24 га (api/lead.php орқали) юборилади.
  // Сервер жавоб бермаса — WhatsApp учун тайёр хабар таклиф қилинади.
  var form = document.getElementById('book-form');
  if (form) {
    var openedAt = Date.now();
    var utm = {};
    try {
      var q = new URLSearchParams(location.search);
      ['utm_source', 'utm_medium', 'utm_campaign', 'utm_content', 'utm_term'].forEach(function (k) {
        if (q.get(k)) utm[k] = q.get(k).slice(0, 100);
      });
      if (Object.keys(utm).length) sessionStorage.setItem('uromed_utm', JSON.stringify(utm));
      else utm = JSON.parse(sessionStorage.getItem('uromed_utm') || '{}');
    } catch (err) { /* браузер хотираси ёпиқ бўлиши мумкин */ }

    var fields = form.querySelector('.form__fields');
    var done = form.querySelector('.form__done');
    var fail = form.querySelector('.form__fail');
    var errBox = form.querySelector('.form__error');
    var btn = form.querySelector('.form__submit');
    var btnLabel = btn.querySelector('span');
    var btnText = btnLabel.textContent;

    var waUrl = function (v) {
      var msg = form.dataset.msg.replace('{name}', v.name).replace('{phone}', v.phone).replace('{dir}', v.dir);
      if (v.doctor) msg += '\n' + form.dataset.doctorLabel + ': ' + v.doctor;
      if (v.comment) msg += '\n' + v.comment;
      return 'https://wa.me/' + form.dataset.wa + '?text=' + encodeURIComponent(msg);
    };
    var busy = function (on) {
      btn.disabled = on;
      btnLabel.textContent = on ? form.dataset.sending : btnText;
    };

    form.addEventListener('submit', function (e) {
      e.preventDefault();
      var v = {
        name: form.elements.name.value.trim(),
        phone: form.elements.phone.value.trim(),
        dir: form.elements.dir.value,
        comment: form.elements.comment.value.trim(),
        doctor: form.dataset.doctor || '',
        service: form.dataset.service || ''
      };
      if (v.name.length < 2 || v.phone.replace(/\D/g, '').length < 9) {
        errBox.textContent = form.dataset.error;
        errBox.hidden = false;
        (v.name.length < 2 ? form.elements.name : form.elements.phone).focus();
        return;
      }
      errBox.hidden = true;
      fail.hidden = true;
      busy(true);

      var payload = {
        name: v.name, phone: v.phone, dir: v.dir, comment: v.comment, doctor: v.doctor, service: v.service,
        lang: document.documentElement.lang, page: location.href.split('#')[0], title: document.title,
        referrer: document.referrer, website: form.elements.website.value, elapsed: Date.now() - openedAt, utm: utm
      };
      var ctrl = typeof AbortController === 'function' ? new AbortController() : null;
      var timer = setTimeout(function () { if (ctrl) ctrl.abort(); }, 15000);

      fetch(form.dataset.endpoint, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'Accept': 'application/json' },
        body: JSON.stringify(payload),
        signal: ctrl ? ctrl.signal : undefined
      }).then(function (r) {
        return r.json().catch(function () { return {}; }).then(function (j) { return r.ok && j.ok; });
      }).catch(function () { return false; }).then(function (ok) {
        clearTimeout(timer);
        busy(false);
        if (ok) {
          fields.hidden = true;
          done.hidden = false;
          done.focus();
          if (window.dataLayer) window.dataLayer.push({ event: 'generate_lead', form: 'book' });
        } else {
          fail.querySelector('a').href = waUrl(v);
          fail.hidden = false;
        }
      });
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
