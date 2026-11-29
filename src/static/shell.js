(function(){
  "use strict";

  var MENUS = { gearMenu: 'gearBtn', bellMenu: 'bellBtn' };

  function closeMenus(){
    Object.keys(MENUS).forEach(function(id){
      var pop = document.getElementById(id); if(pop) pop.hidden = true;
      var btn = document.getElementById(MENUS[id]); if(btn) btn.setAttribute('aria-expanded', 'false');
    });
  }
  function toggleMenu(popId){
    var pop = document.getElementById(popId), btn = document.getElementById(MENUS[popId]);
    if(!pop) return;
    var willOpen = pop.hidden;
    closeMenus();
    if(willOpen){ pop.hidden = false; if(btn) btn.setAttribute('aria-expanded', 'true'); }
  }
  Object.keys(MENUS).forEach(function(popId){
    var btn = document.getElementById(MENUS[popId]); if(!btn) return;
    btn.addEventListener('click', function(e){ e.stopPropagation(); toggleMenu(popId); });
  });
  document.addEventListener('click', closeMenus);

  var bellBtn = document.getElementById('bellBtn'),
      bellDot = document.getElementById('bellDot'),
      bellList = document.getElementById('bellList');
  function renderReminders(items){
    if(!items || !items.length){ bellList.innerHTML = '<div class="bell-empty">Nothing due soon.</div>'; return; }
    bellList.innerHTML = '';
    items.forEach(function(it){
      var a = document.createElement('a');
      a.href = it.href;
      a.className = 'bell-item' + (it.overdue ? ' overdue' : (it.urgent ? ' urgent' : ''));
      a.innerHTML = '<span class="bi-top"><span class="bi-title"></span><span class="bi-when"></span></span><span class="bi-sub"></span>';
      a.querySelector('.bi-title').textContent = it.title;
      a.querySelector('.bi-when').textContent = it.word;
      a.querySelector('.bi-sub').textContent = it.label + (it.customer ? (' · ' + it.customer) : '');
      bellList.appendChild(a);
    });
  }
  function loadReminders(){
    fetch('/tender/reminders').then(function(r){ return r.json(); }).then(function(d){
      if(bellDot) bellDot.hidden = !(d && d.count);
      renderReminders(d && d.items);
    }).catch(function(){});
  }
  if(bellBtn && bellList){
    loadReminders();
    bellBtn.addEventListener('click', loadReminders);
  }

  var modal = document.getElementById('appModal'),
      frame = document.getElementById('appModalFrame'),
      modalTitle = document.getElementById('appModalTitle');
  function openModal(url, label){
    if(!modal) return;
    frame.src = url + (url.indexOf('?') < 0 ? '?' : '&') + 'embed=1';
    modalTitle.textContent = label || '';
    modal.hidden = false;
    document.body.classList.add('modal-open');
  }
  function closeModal(){
    if(!modal || modal.hidden) return;
    modal.hidden = true;
    frame.src = 'about:blank';
    document.body.classList.remove('modal-open');
  }
  window.ShellModal = { open: openModal, close: closeModal };

  var closeBtn = document.getElementById('appModalClose');
  if(closeBtn) closeBtn.addEventListener('click', closeModal);
  if(modal) modal.addEventListener('click', function(e){ if(e.target === modal) closeModal(); });

  document.addEventListener('click', function(e){
    var link = e.target.closest('[data-modal]'); if(!link) return;
    e.preventDefault();
    closeMenus();
    openModal(link.getAttribute('href'), link.getAttribute('data-modal'));
  });

  var railToggle = document.getElementById('railToggle');
  var NARROW = window.matchMedia('(max-width: 720px)');
  function railIsOpen(){
    return NARROW.matches ? document.body.classList.contains('rail-open')
                          : !document.body.classList.contains('rail-collapsed');
  }
  function reflectToggle(){
    if(!railToggle) return;
    var open = railIsOpen();
    railToggle.classList.toggle('on', open);
    railToggle.setAttribute('aria-pressed', open ? 'true' : 'false');
  }
  if(railToggle){
    reflectToggle();
    railToggle.addEventListener('click', function(e){
      e.stopPropagation();
      document.body.classList.toggle(NARROW.matches ? 'rail-open' : 'rail-collapsed');
      reflectToggle();
    });
    NARROW.addEventListener('change', reflectToggle);
  }

  document.addEventListener('keydown', function(e){
    if(e.key !== 'Escape') return;
    closeMenus(); closeModal();
    document.body.classList.remove('rail-open');
    reflectToggle();
  });
})();
