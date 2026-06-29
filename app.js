const STORAGE_KEY = 'marcanotas.v1';
const $ = (id) => document.getElementById(id);
const nowIso = () => new Date().toISOString();
const uid = () => crypto.randomUUID ? crypto.randomUUID() : `id-${Date.now()}-${Math.random()}`;

const sampleMarkdown = `# Bem-vindo ao MarcaNotas

Editor Markdown com **prévia em tempo real**, organização, busca e exportação.

## Markdown completo

| Recurso | Status |
| --- | --- |
| Tabelas | OK |
| Código | OK |
| LaTeX | OK |

\`\`\`js
function ola(nome) {
  return \`Olá, \${nome}!\`;
}
\`\`\`

Equação inline: $E = mc^2$

Bloco:

$$
\int_0^1 x^2 dx = \frac{1}{3}
$$

> Use Ctrl+S para salvar, Ctrl+N para nova nota, Ctrl+K para buscar.
`;

const defaultState = () => ({
  selectedNoteId: null,
  selectedCategoryId: 'cat-root',
  ui: { theme: 'dark', highlight: 'github-dark', preview: true, library: true },
  categories: [
    { id: 'cat-root', name: 'Todas', parentId: null },
    { id: 'cat-work', name: 'Trabalho', parentId: 'cat-root' },
    { id: 'cat-ideas', name: 'Ideias', parentId: 'cat-root' }
  ],
  notes: [{
    id: uid(), title: 'Guia inicial', content: sampleMarkdown, categoryId: 'cat-ideas',
    tags: ['markdown', 'demo'], favorite: true, createdAt: nowIso(), updatedAt: nowIso(), versions: []
  }]
});

let state = loadState();
if (!state.selectedNoteId && state.notes[0]) state.selectedNoteId = state.notes[0].id;
let saveTimer = null;
let versionTimer = null;

marked.setOptions({
  gfm: true, breaks: true,
  highlight(code, lang) {
    const language = hljs.getLanguage(lang) ? lang : 'plaintext';
    return hljs.highlight(code, { language }).value;
  }
});

function loadState() {
  try { return JSON.parse(localStorage.getItem(STORAGE_KEY)) || defaultState(); }
  catch { return defaultState(); }
}
function persist() {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
  $('storageState').textContent = `Salvo ${new Date().toLocaleTimeString()}`;
}
function currentNote() { return state.notes.find(n => n.id === state.selectedNoteId) || state.notes[0]; }
function debouncePersist() { clearTimeout(saveTimer); saveTimer = setTimeout(() => { snapshotVersion(); persist(); renderLists(); }, 450); }
function snapshotVersion(force = false) {
  const note = currentNote(); if (!note) return;
  clearTimeout(versionTimer);
  const make = () => {
    const last = note.versions?.[0];
    if (!force && last && last.content === note.content && last.title === note.title) return;
    note.versions = note.versions || [];
    note.versions.unshift({ at: nowIso(), title: note.title, content: note.content });
    note.versions = note.versions.slice(0, 40);
  };
  force ? make() : versionTimer = setTimeout(make, 9000);
}

function renderAll() { applyTheme(); renderFilters(); renderCategories(); renderLists(); renderEditor(); renderPreview(); }
function applyTheme() {
  document.documentElement.dataset.theme = state.ui.theme;
  $('themeSelect').value = state.ui.theme;
  $('highlightTheme').value = state.ui.highlight;
  $('hljs-theme').href = `https://cdn.jsdelivr.net/npm/highlight.js@11.9.0/styles/${state.ui.highlight}.min.css`;
  $('splitPane').classList.toggle('preview-hidden', !state.ui.preview);
  $('library').classList.toggle('collapsed', !state.ui.library);
}
function renderFilters() {
  const catOptions = state.categories.map(c => `<option value="${c.id}">${indent(c)}${escapeHtml(c.name)}</option>`).join('');
  $('categoryFilter').innerHTML = `<option value="all">Todas categorias</option>${catOptions}`;
  $('noteCategory').innerHTML = catOptions;
  $('categoryFilter').value = state.selectedCategoryId || 'all';
  const tags = [...new Set(state.notes.flatMap(n => n.tags || []))].sort();
  $('tagFilter').innerHTML = `<option value="all">Todas tags</option>${tags.map(t => `<option>${escapeHtml(t)}</option>`).join('')}`;
}
function indent(cat) { let depth = 0, p = cat.parentId; while (p) { depth++; p = state.categories.find(c => c.id === p)?.parentId; } return '— '.repeat(Math.max(0, depth - 1)); }
function childCategories(id) { return state.categories.filter(c => c.parentId === id); }
function renderCategories() {
  const walk = (parentId, depth = 0) => childCategories(parentId).map(cat => `
    <div class="category-item" style="padding-left:${depth * 14}px">
      <button class="${state.selectedCategoryId === cat.id ? 'active' : ''}" data-cat="${cat.id}">${escapeHtml(cat.name)}</button>
    </div>${walk(cat.id, depth + 1)}`).join('');
  $('categoryTree').innerHTML = `<button data-cat="all" class="${state.selectedCategoryId === 'all' ? 'active' : ''}">Todas</button>${walk(null)}`;
}
function renderLists() {
  const q = $('searchInput').value.toLowerCase().trim();
  const cat = $('categoryFilter').value;
  const tag = $('tagFilter').value;
  const fav = $('favoriteFilter').checked;
  const idsInCat = cat === 'all' ? null : new Set([cat, ...descendantIds(cat)]);
  const notes = state.notes.filter(n => {
    const hay = `${n.title} ${n.content} ${(n.tags || []).join(' ')} ${categoryName(n.categoryId)}`.toLowerCase();
    return (!q || hay.includes(q) || (q === 'fav' && n.favorite)) && (!idsInCat || idsInCat.has(n.categoryId)) && (tag === 'all' || n.tags?.includes(tag)) && (!fav || n.favorite);
  }).sort((a,b) => Number(b.favorite)-Number(a.favorite) || b.updatedAt.localeCompare(a.updatedAt));
  $('noteCount').textContent = `(${notes.length})`;
  $('notesList').innerHTML = notes.map(n => `<button class="note-card ${n.id === state.selectedNoteId ? 'active' : ''}" data-note="${n.id}">
    <span class="note-title"><span>${escapeHtml(n.title || 'Sem título')}</span><span>${n.favorite ? '★' : ''}</span></span>
    <span class="note-excerpt">${escapeHtml(stripMarkdown(n.content).slice(0, 120))}</span>
    <span>${(n.tags || []).map(t => `<span class="tag">#${escapeHtml(t)}</span>`).join('')}</span>
  </button>`).join('') || '<p class="muted">Nada encontrado.</p>';
}
function descendantIds(id) { return childCategories(id).flatMap(c => [c.id, ...descendantIds(c.id)]); }
function categoryName(id) { return state.categories.find(c => c.id === id)?.name || ''; }
function renderEditor() {
  const note = currentNote(); if (!note) return;
  $('noteTitle').value = note.title;
  $('editor').value = note.content;
  $('noteCategory').value = note.categoryId;
  $('noteTags').value = (note.tags || []).join(', ');
  $('favoriteBtn').textContent = note.favorite ? '★' : '☆';
}
function renderPreview() {
  const note = currentNote(); if (!note) return;
  let html = marked.parse(note.content || '');
  html = renderLatex(html);
  $('preview').innerHTML = DOMPurify.sanitize(html, { ADD_TAGS: ['span'], ADD_ATTR: ['class'] });
  document.querySelectorAll('pre code').forEach(el => hljs.highlightElement(el));
}
function renderLatex(html) {
  return html
    .replace(/\$\$([\s\S]+?)\$\$/g, (_, expr) => safeKatex(expr, true))
    .replace(/\$([^$\n]+?)\$/g, (_, expr) => safeKatex(expr, false));
}
function safeKatex(expr, displayMode) { try { return katex.renderToString(expr, { displayMode, throwOnError: false }); } catch { return expr; } }

function updateNote(patch) {
  const note = currentNote(); if (!note) return;
  Object.assign(note, patch, { updatedAt: nowIso() });
  debouncePersist(); renderPreview();
}
function createNote() {
  const note = { id: uid(), title: 'Nova nota', content: '# Nova nota\n', categoryId: state.selectedCategoryId === 'all' ? 'cat-root' : state.selectedCategoryId, tags: [], favorite: false, createdAt: nowIso(), updatedAt: nowIso(), versions: [] };
  state.notes.unshift(note); state.selectedNoteId = note.id; persist(); renderAll(); $('noteTitle').focus(); $('noteTitle').select();
}
function createCategory() {
  const name = prompt('Nome da categoria:'); if (!name) return;
  const parentId = state.selectedCategoryId && state.selectedCategoryId !== 'all' ? state.selectedCategoryId : 'cat-root';
  state.categories.push({ id: uid(), name, parentId }); persist(); renderAll();
}
function exportBlob(name, type, content) {
  const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([content], { type })); a.download = name; a.click(); URL.revokeObjectURL(a.href);
}
function exportCurrent(format) {
  const n = currentNote(); if (!n) return; const safe = (n.title || 'nota').replace(/[^\w\-]+/g, '_');
  if (format === 'md') exportBlob(`${safe}.md`, 'text/markdown', n.content);
  if (format === 'html') exportBlob(`${safe}.html`, 'text/html', `<!doctype html><meta charset="utf-8"><title>${escapeHtml(n.title)}</title><article>${$('preview').innerHTML}</article>`);
  if (format === 'pdf') { const w = open('', '_blank'); w.document.write(`<title>${escapeHtml(n.title)}</title><style>body{font:16px system-ui;line-height:1.6;max-width:900px;margin:40px auto} table{border-collapse:collapse}td,th{border:1px solid #999;padding:6px}</style>${$('preview').innerHTML}`); w.document.close(); w.print(); }
}
function showHistory() {
  const note = currentNote();
  $('historyList').innerHTML = (note.versions || []).map((v, i) => `<button data-version="${i}"><b>${new Date(v.at).toLocaleString()}</b><br>${escapeHtml(v.title)}<br><span class="muted">${escapeHtml(stripMarkdown(v.content).slice(0, 140))}</span></button>`).join('') || '<p class="muted">Sem versões ainda.</p>';
  $('historyDialog').showModal();
}
function restoreVersion(i) {
  const note = currentNote(); const v = note.versions[i]; if (!v) return;
  snapshotVersion(true); note.title = v.title; note.content = v.content; note.updatedAt = nowIso(); persist(); renderAll(); $('historyDialog').close();
}
function applyToolbar(btn) {
  const editor = $('editor'), start = editor.selectionStart, end = editor.selectionEnd, val = editor.value, sel = val.slice(start, end);
  let next, cursor;
  if (btn.dataset.wrap) { const w = btn.dataset.wrap; next = val.slice(0,start) + w + sel + w + val.slice(end); cursor = start + w.length + sel.length; }
  else if (btn.dataset.prefix) { const p = btn.dataset.prefix; next = val.slice(0,start) + p + sel + val.slice(end); cursor = start + p.length + sel.length; }
  else { const b = btn.dataset.block; next = val.slice(0,start) + b + val.slice(end); cursor = start + b.length; }
  editor.value = next; editor.focus(); editor.setSelectionRange(cursor, cursor); updateNote({ content: next });
}
function escapeHtml(s='') { return s.replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c])); }
function stripMarkdown(s='') { return s.replace(/```[\s\S]*?```/g, '').replace(/[#>*_`\-[\]()|]/g, ' ').replace(/\s+/g, ' ').trim(); }

document.addEventListener('click', (e) => {
  const noteBtn = e.target.closest('[data-note]'); if (noteBtn) { state.selectedNoteId = noteBtn.dataset.note; persist(); renderAll(); }
  const catBtn = e.target.closest('[data-cat]'); if (catBtn) { state.selectedCategoryId = catBtn.dataset.cat; $('categoryFilter').value = state.selectedCategoryId; renderCategories(); renderLists(); }
  const tool = e.target.closest('.editor-toolbar button'); if (tool) applyToolbar(tool);
  const ver = e.target.closest('[data-version]'); if (ver) restoreVersion(Number(ver.dataset.version));
});
$('editor').addEventListener('input', e => updateNote({ content: e.target.value }));
$('noteTitle').addEventListener('input', e => updateNote({ title: e.target.value }));
$('noteCategory').addEventListener('change', e => updateNote({ categoryId: e.target.value }));
$('noteTags').addEventListener('change', e => updateNote({ tags: e.target.value.split(',').map(t => t.trim()).filter(Boolean) }));
['searchInput','categoryFilter','tagFilter','favoriteFilter'].forEach(id => $(id).addEventListener('input', renderLists));
$('themeSelect').addEventListener('change', e => { state.ui.theme = e.target.value; persist(); applyTheme(); });
$('highlightTheme').addEventListener('change', e => { state.ui.highlight = e.target.value; persist(); applyTheme(); renderPreview(); });
$('favoriteBtn').onclick = () => updateNote({ favorite: !currentNote().favorite }) || renderEditor();
$('togglePreview').onclick = () => { state.ui.preview = !state.ui.preview; persist(); applyTheme(); };
$('toggleLibrary').onclick = () => { state.ui.library = !state.ui.library; persist(); applyTheme(); };
$('newNoteBtn').onclick = createNote; $('newCategoryBtn').onclick = createCategory; $('historyBtn').onclick = showHistory;
$('exportMdBtn').onclick = () => exportCurrent('md'); $('exportHtmlBtn').onclick = () => exportCurrent('html'); $('exportPdfBtn').onclick = () => exportCurrent('pdf');
$('exportBackupBtn').onclick = () => exportBlob(`marcanotas-backup-${Date.now()}.json`, 'application/json', JSON.stringify(state, null, 2));
$('importBtn').onclick = () => $('importFile').click();
$('importFile').addEventListener('change', async e => { const file = e.target.files[0]; if (!file) return; state = JSON.parse(await file.text()); persist(); renderAll(); });
document.addEventListener('keydown', e => {
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 's') { e.preventDefault(); snapshotVersion(true); persist(); }
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'n') { e.preventDefault(); createNote(); }
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); $('searchInput').focus(); }
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'p') { e.preventDefault(); $('togglePreview').click(); }
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'b' && document.activeElement.id === 'editor') { e.preventDefault(); applyToolbar(document.querySelector('[data-wrap="**"]')); }
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'i' && document.activeElement.id === 'editor') { e.preventDefault(); applyToolbar(document.querySelector('[data-wrap="*"]')); }
  if ((e.ctrlKey || e.metaKey) && e.shiftKey && e.key.toLowerCase() === 'f') { e.preventDefault(); $('favoriteBtn').click(); }
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'b' && document.activeElement.id !== 'editor') { e.preventDefault(); $('toggleLibrary').click(); }
});

renderAll();
