const socket = io();
const wsDot  = document.getElementById('ws-indicator');

socket.on('connect', () => {
  wsDot.classList.replace('disconnected', 'connected');
  socket.emit('request_analytics');
});
socket.on('disconnect', () => {
  wsDot.classList.replace('connected', 'disconnected');
});

/* Live events – refresh list + analytics */
socket.on('task_added',   () => loadTasks());
socket.on('task_updated', () => loadTasks());
socket.on('task_deleted', () => loadTasks());
socket.on('analytics_update', data => renderAnalytics(data));


function renderAnalytics(d) {
  setText('stat-total',     d.total);
  setText('stat-completed', d.completed);
  setText('stat-pending',   d.pending);
  setText('stat-inprogress',d.in_progress);
  setText('stat-pct',       d.completion_percentage + '%');
  document.getElementById('progress-fill').style.width = d.completion_percentage + '%';
}

function setText(id, val) {
  const el = document.getElementById(id);
  if (el) el.textContent = val;
}


async function loadTasks() {
  const status   = document.getElementById('filter-status').value;
  const priority = document.getElementById('filter-priority').value;
  const params   = new URLSearchParams();
  if (status)   params.set('status',   status);
  if (priority) params.set('priority', priority);

  const res   = await fetch('/api/tasks?' + params.toString());
  const tasks = await res.json();
  renderTasks(tasks);
}


function renderTasks(tasks) {
  const list = document.getElementById('task-list');
  if (!tasks.length) {
    list.innerHTML = '<div class="empty-state">🎉 No tasks here. Add one!</div>';
    return;
  }
  list.innerHTML = tasks.map(t => `
    <div class="task-item" id="task-${t.id}">
      <div class="task-left">
        <div class="task-title">${esc(t.title)}</div>
        ${t.description ? `<div class="task-desc">${esc(t.description)}</div>` : ''}
        <div class="task-meta">
          <span class="badge badge-${t.priority}">${capitalize(t.priority)}</span>
          <span class="badge badge-${t.status}">${fmtStatus(t.status)}</span>
          <span class="task-date">${fmtDate(t.created_at)}</span>
        </div>
      </div>
      <div class="task-actions">
        <button class="btn-icon btn-edit"   onclick="openEdit(${t.id},'${esc(t.title)}','${esc(t.description||'')}','${t.priority}','${t.status}')">✏️</button>
        <button class="btn-icon btn-delete" onclick="deleteTask(${t.id})">🗑️</button>
      </div>
    </div>
  `).join('');
}


async function addTask() {
  const title    = document.getElementById('new-title').value.trim();
  const desc     = document.getElementById('new-desc').value.trim();
  const priority = document.getElementById('new-priority').value;
  const status   = document.getElementById('new-status').value;
  const errEl    = document.getElementById('add-error');
  errEl.classList.add('hidden');

  if (!title) {
    errEl.textContent = 'Title is required.';
    errEl.classList.remove('hidden');
    return;
  }

  const res = await fetch('/api/tasks', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ title, description: desc, priority, status })
  });

  if (res.ok) {
    document.getElementById('new-title').value = '';
    document.getElementById('new-desc').value  = '';
    document.getElementById('new-priority').value = 'medium';
    document.getElementById('new-status').value   = 'pending';
    toast('Task added!', 'success');
  } else {
    const d = await res.json();
    errEl.textContent = d.error;
    errEl.classList.remove('hidden');
  }
}


async function deleteTask(id) {
  if (!confirm('Delete this task?')) return;
  const res = await fetch(`/api/tasks/${id}`, { method: 'DELETE' });
  if (res.ok) toast('Task deleted.', 'error');
}


function openEdit(id, title, desc, priority, status) {
  document.getElementById('edit-id').value       = id;
  document.getElementById('edit-title').value    = title;
  document.getElementById('edit-desc').value     = desc;
  document.getElementById('edit-priority').value = priority;
  document.getElementById('edit-status').value   = status;
  document.getElementById('edit-modal').classList.remove('hidden');
}

function closeModal() {
  document.getElementById('edit-modal').classList.add('hidden');
}

async function saveEdit() {
  const id       = document.getElementById('edit-id').value;
  const title    = document.getElementById('edit-title').value.trim();
  const desc     = document.getElementById('edit-desc').value.trim();
  const priority = document.getElementById('edit-priority').value;
  const status   = document.getElementById('edit-status').value;

  const res = await fetch(`/api/tasks/${id}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ title, description: desc, priority, status })
  });

  if (res.ok) {
    closeModal();
    toast('Task updated!', 'info');
  }
}

document.getElementById('edit-modal').addEventListener('click', e => {
  if (e.target === e.currentTarget) closeModal();
});


async function doLogout() {
  await fetch('/api/auth/logout', { method: 'POST' });
  window.location.href = '/login';
}


let toastTimer;
function toast(msg, type = 'info') {
  const el = document.getElementById('toast');
  el.textContent = msg;
  el.className   = `toast toast-${type}`;
  el.classList.remove('hidden');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.add('hidden'), 3000);
}


function esc(str) {
  return String(str)
    .replace(/&/g,'&amp;')
    .replace(/</g,'&lt;')
    .replace(/>/g,'&gt;')
    .replace(/"/g,'&quot;')
    .replace(/'/g,'&#39;');
}

function capitalize(s) {
  return s.charAt(0).toUpperCase() + s.slice(1);
}

function fmtStatus(s) {
  return { pending: 'Pending', in_progress: 'In Progress', completed: 'Completed' }[s] || s;
}

function fmtDate(iso) {
  if (!iso) return '';
  const d = new Date(iso);
  return d.toLocaleDateString('en-IN', { day:'2-digit', month:'short', year:'numeric' });
}

loadTasks();
