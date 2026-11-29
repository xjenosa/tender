(function(){
  "use strict";

  var menu = null, menuRow = null, awayBound = false;

  function closeMenu(){
    if(menu){ menu.remove(); menu = null; }
    if(menuRow){ menuRow.classList.remove('menu-target'); menuRow = null; }
    if(awayBound){ document.removeEventListener('mousedown', onAway, true); awayBound = false; }
  }
  function onAway(e){ if(menu && !menu.contains(e.target)) closeMenu(); }

  function menuItems(tr, handlers){
    if(handlers.items){
      return handlers.items.map(function(it){ return [it.label, function(){ it.run(tr); }, it.danger ? 'danger' : null]; });
    }
    var items = [];
    if(handlers.insert){
      items.push(['Insert row above', function(){ handlers.insert(tr, 'above'); }]);
      items.push(['Insert row below', function(){ handlers.insert(tr, 'below'); }]);
    }
    if(handlers.del) items.push(['Delete row', function(){ handlers.del(tr); }, 'danger']);
    return items;
  }

  function openMenu(tr, x, y, handlers){
    closeMenu();
    menuRow = tr; tr.classList.add('menu-target');
    menu = document.createElement('div'); menu.className = 'row-menu';
    menuItems(tr, handlers).forEach(function(o){
      var b = document.createElement('button'); b.type = 'button'; b.textContent = o[0];
      if(o[2]) b.className = o[2];
      b.addEventListener('click', function(){ closeMenu(); o[1](); });
      menu.appendChild(b);
    });
    document.body.appendChild(menu);
    menu.style.left = Math.min(x, window.innerWidth  - menu.offsetWidth  - 8) + 'px';
    menu.style.top  = Math.min(y, window.innerHeight - menu.offsetHeight - 8) + 'px';
    setTimeout(function(){ document.addEventListener('mousedown', onAway, true); awayBound = true; }, 0);
  }
  document.addEventListener('keydown', function(e){ if(e.key === 'Escape') closeMenu(); });

  function attachMenu(container, rowSel, handlers){
    if(!container) return;
    container.addEventListener('contextmenu', function(e){
      var tr = e.target.closest(rowSel);
      if(!tr || !container.contains(tr)) return;
      e.preventDefault(); openMenu(tr, e.clientX, e.clientY, handlers);
    });
  }

  function enableDrag(body, rowSel, onCommit){
    if(!body) return;
    var row = null, grabY = 0, lastY = 0, rowHeight = 0, originIdx = 0, sibs = [], before = null;
    function rowsArr(){ return Array.prototype.slice.call(body.querySelectorAll(rowSel)); }

    function onDown(e){
      if(e.button) return;
      var grip = e.target.closest('.rowgrip'); if(!grip) return;
      row = grip.closest(rowSel); if(!row || row.parentElement !== body) return;
      e.preventDefault();
      var all = rowsArr(); originIdx = all.indexOf(row);
      rowHeight = row.getBoundingClientRect().height; grabY = lastY = e.clientY; before = row.nextElementSibling;
      sibs = all.filter(function(x){ return x !== row; }).map(function(x){
        var rc = x.getBoundingClientRect(); return {el:x, idx:all.indexOf(x), top:rc.top, bottom:rc.bottom}; });
      row.classList.add('rdragging'); document.body.classList.add('row-dragging');
      window.addEventListener('pointermove', onMove, {passive:false});
      window.addEventListener('pointerup', onUp);
    }
    function onMove(e){
      if(!row) return; e.preventDefault();
      var y = e.clientY, down = y >= lastY; lastY = y;
      row.style.transform = 'translateY(' + (y - grabY) + 'px)';
      var insPos = sibs.length; before = null;
      for(var i = 0; i < sibs.length; i++){ if(y < (down ? sibs[i].top : sibs[i].bottom)){ insPos = i; before = sibs[i].el; break; } }
      sibs.forEach(function(s, j){
        s.el.style.transform = (s.idx > originIdx && j < insPos) ? 'translateY(-' + rowHeight + 'px)'
                             : (s.idx < originIdx && j >= insPos) ? 'translateY(' + rowHeight + 'px)' : '';
      });
    }
    function onUp(){
      window.removeEventListener('pointermove', onMove);
      window.removeEventListener('pointerup', onUp);
      document.body.classList.remove('row-dragging');
      if(row){
        document.body.classList.add('row-drop');
        sibs.forEach(function(s){ s.el.style.transform = ''; });
        row.classList.remove('rdragging'); row.style.transform = '';
        body.insertBefore(row, before);
        if(onCommit) onCommit();
        requestAnimationFrame(function(){ document.body.classList.remove('row-drop'); });
      }
      row = null; sibs = [];
    }
    body.addEventListener('pointerdown', onDown);
  }

  window.RowGrid = { enableDrag: enableDrag, attachMenu: attachMenu, closeMenu: closeMenu };
})();
