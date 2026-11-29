(function(){
  "use strict";

  function post(url){ return fetch(url, {method:'POST'}); }
  function reload(){ location.reload(); }

  var modal = document.getElementById('appModal'), reloadOnClose = false;
  if(modal && 'MutationObserver' in window){
    new MutationObserver(function(){
      if(modal.hidden && reloadOnClose){ reloadOnClose = false; reload(); }
    }).observe(modal, {attributes:true, attributeFilter:['hidden']});
  }
  function openCard(id){
    reloadOnClose = true;
    if(window.ShellModal) window.ShellModal.open('/tender/card/' + id, 'Tender');
    else window.location = '/tender/card/' + id;
  }
  function restore(id){ post('/tender/card/' + id + '/restore').then(reload); }
  function dismiss(id){ post('/tender/card/' + id + '/dismiss').then(reload); }
  function del(id){ post('/tender/card/' + id + '/delete').then(reload); }
  function promote(id){ post('/tender/card/' + id + '/promote').then(reload); }
  function notRelevant(id){ post('/tender/card/' + id + '/not-relevant').then(reload); }
  function addTender(stage){
    var fd = new FormData(); fd.append('stage', stage);
    fetch('/tender/add', {method:'POST', body:fd}).then(function(r){ return r.json(); }).then(function(d){
      if(d && d.id) openCard(d.id);
    });
  }

  document.addEventListener('click', function(e){
    var opener = e.target.closest('[data-open-tender]');
    if(opener){ openCard(opener.getAttribute('data-open-tender')); return; }
    var restorer = e.target.closest('[data-restore-tender]');
    if(restorer){ e.preventDefault(); restore(restorer.getAttribute('data-restore-tender')); return; }
    var promoter = e.target.closest('[data-promote]');
    if(promoter){ e.preventDefault(); promote(promoter.getAttribute('data-promote')); return; }
    var dropper = e.target.closest('[data-notrel]');
    if(dropper){ e.preventDefault(); notRelevant(dropper.getAttribute('data-notrel')); return; }
    var feedCard = e.target.closest('.tacard-main');
    if(feedCard){
      var detail = feedCard.parentElement.querySelector('.tacard-detail');
      if(detail){ detail.hidden = !detail.hidden; feedCard.parentElement.classList.toggle('expanded', !detail.hidden); }
    }
  });

  var refreshBtn = document.getElementById('tRefresh');
  if(refreshBtn) refreshBtn.addEventListener('click', function(){
    if(refreshBtn.disabled) return;
    var label = refreshBtn.textContent;
    function idle(text, ms){
      refreshBtn.textContent = text;
      setTimeout(function(){ refreshBtn.textContent = label; refreshBtn.disabled = false; }, ms || 1600);
    }
    refreshBtn.disabled = true; refreshBtn.textContent = 'Refreshing...';
    fetch('/tender/refresh', {method:'POST'}).then(function(r){ return r.json(); }).then(function(d){
      if(d && d.busy){ idle('Refresh already running'); return; }
      var changed = d ? ((d.new || 0) + (d.updated || 0) + (d.promoted || 0)) : 0;
      if(changed){ reload(); return; }
      var failed = d && d.sources && Object.keys(d.sources).some(function(k){ return d.sources[k] === 'error'; });
      idle(failed ? 'Source could not be reached' : 'No new tenders', failed ? 2600 : 1600);
    }).catch(function(){ refreshBtn.textContent = label; refreshBtn.disabled = false; });
  });

  var board = document.getElementById('tboard');
  if(!board) return;

  board.addEventListener('click', function(e){
    var restoreBtn = e.target.closest('.tcard-restore');
    if(restoreBtn){ e.preventDefault(); e.stopPropagation(); restore(restoreBtn.getAttribute('data-restore')); return; }
    var card = e.target.closest('.tcard');
    if(card) openCard(card.getAttribute('data-id'));
  });

  if(window.RowGrid){
    window.RowGrid.attachMenu(board, '.tcard', { items: [
      {label:'Open',    run:function(c){ openCard(c.getAttribute('data-id')); }},
      {label:'Dismiss', run:function(c){ dismiss(c.getAttribute('data-id')); }},
      {label:'Delete',  run:function(c){ del(c.getAttribute('data-id')); }, danger:true},
    ]});
  }

  board.addEventListener('contextmenu', function(e){
    if(e.target.closest('.tcard')) return;
    var zone = e.target.closest('.tcol-cards'); if(!zone) return;
    e.preventDefault();
    if(window.RowGrid) window.RowGrid.closeMenu();
    var menu = document.createElement('div'); menu.className = 'row-menu';
    var addBtn = document.createElement('button'); addBtn.type = 'button'; addBtn.textContent = 'Add tender here';
    addBtn.addEventListener('click', function(){ menu.remove(); addTender(zone.getAttribute('data-stage')); });
    menu.appendChild(addBtn);
    document.body.appendChild(menu);
    menu.style.left = Math.min(e.clientX, window.innerWidth - menu.offsetWidth - 8) + 'px';
    menu.style.top  = Math.min(e.clientY, window.innerHeight - menu.offsetHeight - 8) + 'px';
    var away = function(ev){ if(!menu.contains(ev.target)){ menu.remove(); document.removeEventListener('mousedown', away, true); } };
    setTimeout(function(){ document.addEventListener('mousedown', away, true); }, 0);
  });

  var dragEl = null;
  function zones(){ return board.querySelectorAll('.tcol-cards'); }
  function clearOver(){
    zones().forEach(function(z){
      z.classList.remove('tcol-over');
      var empty = z.querySelector('.tcol-empty'); if(empty) empty.style.display = '';
    });
  }
  function afterElement(zone, y){
    var closest = null, closestOffset = -Infinity;
    zone.querySelectorAll('.tcard:not(.dragging)').forEach(function(el){
      var box = el.getBoundingClientRect();
      var offset = y - box.top - box.height / 2;
      if(offset < 0 && offset > closestOffset){ closestOffset = offset; closest = el; }
    });
    return closest;
  }
  board.addEventListener('dragstart', function(e){
    var card = e.target.closest('.tcard'); if(!card) return;
    dragEl = card;
    setTimeout(function(){ card.classList.add('dragging'); }, 0);
    e.dataTransfer.effectAllowed = 'move';
    try{ e.dataTransfer.setData('text/plain', card.getAttribute('data-id')); }catch(_){}
  });
  board.addEventListener('dragend', function(){
    if(dragEl) dragEl.classList.remove('dragging');
    dragEl = null; clearOver();
  });
  zones().forEach(function(zone){
    zone.addEventListener('dragover', function(e){
      if(!dragEl) return;
      e.preventDefault(); e.dataTransfer.dropEffect = 'move';
      zone.classList.add('tcol-over');
      var empty = zone.querySelector('.tcol-empty'); if(empty) empty.style.display = 'none';
      var after = afterElement(zone, e.clientY);
      if(after == null) zone.appendChild(dragEl); else zone.insertBefore(dragEl, after);
    });
    zone.addEventListener('dragleave', function(e){ if(e.target === zone) zone.classList.remove('tcol-over'); });
    zone.addEventListener('drop', function(e){
      if(!dragEl) return;
      e.preventDefault(); zone.classList.remove('tcol-over');
      var ids = Array.prototype.map.call(zone.querySelectorAll('.tcard'), function(c){ return c.getAttribute('data-id'); });
      var fd = new FormData(); fd.append('stage', zone.getAttribute('data-stage')); fd.append('order', ids.join(','));
      fetch('/tender/card/' + dragEl.getAttribute('data-id') + '/stage', {method:'POST', body:fd}).then(reload);
    });
  });
})();
