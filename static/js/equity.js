/* ACADEX platform expansion — UI helpers for equity/demand modules.
   No external libraries. Vanilla JS only. */

/* --- Tab switching --- */
function showTab(group, idx) {
  const tabs = document.querySelectorAll(`[data-tab-group="${group}"]`);
  const panels = document.querySelectorAll(`[data-tab-panel="${group}"]`);
  tabs.forEach((t, i) => t.classList.toggle('active', i === idx));
  panels.forEach((p, i) => p.classList.toggle('active', i === idx));
}

/* --- Multi-select for disparity comparison --- */
function toggleSchoolCompare(id) {
  const hidden = document.getElementById('compare-ids');
  if (!hidden) return;
  let ids = hidden.value.split(',').map(s => s.trim()).filter(Boolean);
  if (ids.includes(String(id))) {
    ids = ids.filter(i => i !== String(id));
  } else {
    ids.push(String(id));
  }
  hidden.value = ids.join(',');
  document.querySelectorAll(`[data-compare-cb="${id}"]`).forEach(cb => {
    cb.checked = ids.includes(String(id));
  });
  const count = document.getElementById('compare-count');
  if (count) count.textContent = ids.length;
}

/* --- Map dot click: open school profile --- */
function mapSchoolClick(id) {
  if (id && window.acadexSchoolProfileUrl) {
    window.location.href = window.acadexSchoolProfileUrl.replace('__ID__', id);
  }
}

/* --- CSV export of a table --- */
function exportTableToCSV(tableId, filename) {
  const table = document.getElementById(tableId);
  if (!table) return;
  const rows = [];
  table.querySelectorAll('tr').forEach(tr => {
    const cells = [];
    tr.querySelectorAll('th,td').forEach(td => {
      let v = td.textContent.replace(/\s+/g, ' ').trim();
      if (v.includes(',') || v.includes('"')) v = '"' + v.replace(/"/g, '""') + '"';
      cells.push(v);
    });
    if (cells.length) rows.push(cells.join(','));
  });
  const csv = rows.join('\n');
  const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}

/* --- Confirm shortage/recommendation status change before submit --- */
function confirmStatusChange(form) {
  const status = form.querySelector('[name="status"]');
  if (!status) return true;
  const terminal = ['Completed', 'Rejected', 'Released'];
  if (terminal.includes(status.value)) {
    return confirm(`Change status to "${status.value}"? This will be logged in the audit trail.`);
  }
  return true;
}

/* --- Print report --- */
function printReport() {
  window.print();
}
