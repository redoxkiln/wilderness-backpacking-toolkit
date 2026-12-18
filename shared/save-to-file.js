/* SaveToFile: keeps a tool's data in a file on your own computer.
   Shared by the food and gear planners (copied into each page so each stays one file).
   Edit it here, then run `python shared/sync.py` to copy it into the pages.

   In Chrome and Edge on a computer, "Save to file" asks once where to put the file, then keeps
   that same file up to date after every change. The page remembers the file (in this browser)
   and asks to reconnect to it the next time you open the page.
   Other browsers (Firefox, Safari, phones) download a copy each time you press Save to file. */
var SaveToFile = (function () {
  'use strict';
  var DB = 'save-to-file', STORE = 'handles';
  var canPick = typeof window !== 'undefined' && typeof window.showSaveFilePicker === 'function' && typeof indexedDB !== 'undefined';

  function idb(mode, fn) {
    return new Promise(function (ok, bad) {
      var rq;
      try { rq = indexedDB.open(DB, 1); } catch (e) { bad(e); return; }
      rq.onupgradeneeded = function () { rq.result.createObjectStore(STORE); };
      rq.onerror = function () { bad(rq.error); };
      rq.onsuccess = function () {
        var tx = rq.result.transaction(STORE, mode), r = fn(tx.objectStore(STORE));
        tx.oncomplete = function () { rq.result.close(); ok(r && r.result); };
        tx.onerror = function () { rq.result.close(); bad(tx.error); };
      };
    });
  }
  var getHandle = function (k) { return idb('readonly', function (s) { return s.get(k); }).catch(function () { return null; }); };
  var putHandle = function (k, h) { return idb('readwrite', function (s) { return s.put(h, k); }).catch(function () {}); };
  var delHandle = function (k) { return idb('readwrite', function (s) { return s.delete(k); }).catch(function () {}); };

  function download(name, text) {
    var a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([text], { type: 'application/json' })); a.download = name;
    document.body.appendChild(a); a.click(); setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
  }
  function clock(d) { return d ? d.toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' }) : ''; }

  // Ask the browser not to clear this page's saved data during cleanup (best effort, silent).
  try { if (navigator.storage && navigator.storage.persist) navigator.storage.persist(); } catch (e) { /* ignore */ }

  /* opts: key (which remembered file), name() suggested file name, text() file contents,
     onChange(state) called whenever the status changes. */
  function create(opts) {
    var st = { canPick: canPick, file: '', linked: false, needsOk: false, dirty: false, savedAt: null, writing: false, error: '' };
    var handle = null, timer = null, key = opts.key;
    function tell() { if (opts.onChange) opts.onChange(st); }

    function bind(k) {
      key = k; handle = null; clearTimeout(timer);
      st.file = ''; st.linked = false; st.needsOk = false; st.dirty = false; st.savedAt = null; st.error = '';
      if (!canPick) return Promise.resolve().then(tell);
      return getHandle(key).then(function (h) {
        if (key !== k) return;
        if (h) { handle = h; st.file = h.name; st.linked = true; return checkOk(false); }
      }).then(tell);
    }
    function checkOk(ask) {
      if (!handle || !handle.queryPermission) return Promise.resolve(false);
      var o = { mode: 'readwrite' };
      return handle.queryPermission(o).then(function (p) {
        if (p === 'granted') return true;
        return ask ? handle.requestPermission(o).then(function (q) { return q === 'granted'; }) : false;
      }).catch(function () { return false; }).then(function (ok) { st.needsOk = !ok; return ok; });
    }
    function write() {
      if (!handle) return Promise.resolve(false);
      st.writing = true; tell();
      return handle.createWritable().then(function (w) {
        return w.write(opts.text()).then(function () { return w.close(); });
      }).then(function () {
        st.writing = false; st.dirty = false; st.savedAt = new Date(); st.error = ''; tell(); return true;
      }, function (e) {
        st.writing = false; st.error = 'Could not write to ' + st.file + '. Press Save to file to pick it again.'; tell(); return false;
      });
    }
    function saveAs() {
      if (!canPick) { download(opts.name(), opts.text()); st.dirty = false; st.savedAt = new Date(); tell(); return Promise.resolve(true); }
      return window.showSaveFilePicker({ suggestedName: opts.name(), types: [{ description: 'Data file', accept: { 'application/json': ['.json'] } }] })
        .then(function (h) { handle = h; st.file = h.name; st.linked = true; st.needsOk = false; putHandle(key, h); return write(); },
          function (e) {
            if (e && e.name === 'AbortError') return false;          // they pressed Cancel
            canPick = st.canPick = false; return saveAs();             // picker blocked here: download instead
          });
    }
    // Save button / Ctrl+S: write to the linked file if there is one, else ask where to save.
    function save() {
      if (handle) return checkOk(true).then(function (ok) { tell(); return ok ? write() : saveAs(); });
      return saveAs();
    }
    // Call after every change. Writes the linked file a moment later if allowed.
    function changed() {
      st.dirty = true; tell();
      if (handle && !st.needsOk) { clearTimeout(timer); timer = setTimeout(write, 700); }
    }
    function reconnect() { return checkOk(true).then(function (ok) { tell(); if (ok && st.dirty) write(); return ok; }); }
    function forget() { handle = null; st.file = ''; st.linked = false; st.needsOk = false; tell(); return delHandle(key); }
    // Open a file. In Chrome/Edge the opened file becomes the linked file. cb(text, fileName, link)
    // link() keeps the opened file as this data's file (call it once the text was read without error).
    function open(accept, cb) {
      if (canPick && window.showOpenFilePicker) {
        return window.showOpenFilePicker({ types: [{ description: 'Data file', accept: { 'application/json': accept || ['.json'] } }] }).then(function (hs) {
          var h = hs[0];
          return h.getFile().then(function (f) { return f.text(); }).then(function (txt) {
            cb(txt, h.name, function (k) { if (k) key = k; handle = h; st.file = h.name; st.linked = true; st.dirty = false; st.savedAt = null; putHandle(key, h); checkOk(false).then(tell); });
          });
        }, function () { /* cancelled */ });
      }
      var inp = document.createElement('input'); inp.type = 'file'; inp.accept = (accept || ['.json']).join(',') + ',application/json'; inp.style.display = 'none';
      inp.onchange = function () {
        var f = inp.files && inp.files[0]; if (!f) return;
        var r = new FileReader(); r.onload = function () { cb(String(r.result), f.name, function () {}); inp.remove(); }; r.readAsText(f);
      };
      document.body.appendChild(inp); inp.click();
      return Promise.resolve();
    }
    // A short sentence for the status strip.
    function describe() {
      if (st.error) return { text: st.error, bad: true };
      if (st.linked && st.needsOk) return { text: 'Your file ' + st.file + ' needs your OK before it can be updated again.', ask: 'Keep saving to ' + st.file, bad: true };
      if (st.linked) return { text: st.writing ? 'Saving to ' + st.file + '…' : (st.dirty ? 'Changes not yet in ' + st.file : 'Also saved to your file ' + st.file + (st.savedAt ? ' at ' + clock(st.savedAt) : '')) };
      if (st.savedAt) return { text: st.dirty ? 'Changed since your last file at ' + clock(st.savedAt) + '. Press Save to file for a fresh copy.' : 'File downloaded at ' + clock(st.savedAt) + '.' };
      return { text: 'Not saved to a file yet. Press Save to file to keep a copy on your computer.', hint: true };
    }
    bind(key);
    return { state: st, bind: bind, save: save, saveAs: saveAs, changed: changed, reconnect: reconnect, forget: forget, open: open, describe: describe };
  }
  return { create: create, canPick: function () { return canPick; }, download: download, clock: clock };
})();
