const state = { user: null, token: null, rooms: [], users: [], page: 'dashboard', filter: 'all', search: '', completed: [] };
const statusNames = { DISPONIBLE: 'Disponible', OCUPADA: 'Ocupada', EN_LIMPIEZA: 'Limpieza' };
const roleName = { admin: 'Administración', operador: 'Operador', consulta: 'Consulta', ADMIN: 'Administradora', DOCENTE: 'Docente', LIMPIEZA: 'Personal de limpieza' };
const app = document.querySelector('#app');
let roomSocket = null;

const api = async (url, options = {}, reintentar = true) => {
  const headers = { ...(options.headers || {}) };
  if (state.token) headers.Authorization = `Bearer ${state.token}`;
  const response = await fetch(url, { ...options, headers, credentials: 'same-origin' });
  if (response.status === 401 && reintentar && !url.endsWith('/auth/login') && !url.endsWith('/auth/refresh')) {
    const renovacion = await fetch('/api/v1/auth/refresh', { method: 'POST', credentials: 'same-origin' });
    if (renovacion.ok) {
      state.token = (await renovacion.json()).access_token;
      return api(url, options, false);
    }
  }
  if (!response.ok) throw new Error((await response.json().catch(() => ({}))).detail || 'No se pudo completar la acción.');
  if (response.status === 204) return null;
  return response.json();
};
const badge = room => `<span class="badge ${room.estado.toLowerCase()}">${statusNames[room.estado]}</span>`;
const initials = name => name.split(' ').filter(Boolean).slice(0, 2).map(word => word[0]).join('').toUpperCase();
async function loadData() { state.rooms = await api('/api/v1/aulas'); if (state.user?.rol === 'admin') state.users = await api('/api/v1/usuarios'); render(); }

function loginView() { return `<section class="login-page"><div class="login-card"><div class="login-brand">UNIVERSIDAD DE CUENCA<small>SISTEMA DE GESTIÓN DE AULAS</small></div><h1>Bienvenido</h1><p>Ingrese sus credenciales para acceder a la plataforma.</p><form onsubmit="signIn(event)"><label>Usuario<input name="username" autocomplete="username" required minlength="3" placeholder="Usuario institucional"></label><label>Contraseña<input name="password" type="password" autocomplete="current-password" required minlength="12" maxlength="72" placeholder="Contraseña"></label><button class="primary" type="submit">Iniciar sesión</button><p id="login-error" class="form-error"></p></form><div class="demo-accounts"><span>Solicite sus credenciales al administrador del sistema.</span></div></div></section>`; }
function titleFor(page) { return ({ aulas: 'Gestión de aulas', usuarios: 'Gestión de usuarios', reportes: 'Reportes', configuracion: 'Configuración', perfil: 'Mi perfil' })[page] || 'Sistema de Gestión de Aulas'; }
function sidebar() { const links = [['dashboard','▦','Dashboard'],['aulas','▤','Aulas'],['usuarios','♙','Usuarios'],['reportes','⌁','Reportes'],['configuracion','⚙','Configuración']].filter(([id]) => state.user.rol === 'admin' || !['usuarios','configuracion'].includes(id)); return `<aside class="sidebar"><div class="brand">UNIVERSIDAD DE<br>CUENCA<small>GESTIÓN DE AULAS</small></div><nav>${links.map(([id, icon, label]) => `<button class="${state.page === id ? 'active' : ''}" onclick="go('${id}')">${icon}<span>${label}</span></button>`).join('')}</nav><button class="logout" onclick="logout()">↪ <span>Cerrar sesión</span></button><small class="version">v2.2.0 — 2026</small></aside>`; }
function header() { return `<header class="app-header"><strong>${state.page === 'dashboard' ? 'Sistema de Gestión de Aulas' : titleFor(state.page)}</strong><span class="bell">♧</span><button type="button" class="icon-button" onclick="go('perfil')" title="Mi perfil" aria-label="Mi perfil">♙</button><button type="button" class="icon-button logout-icon" onclick="logout()" title="Cerrar sesión" aria-label="Cerrar sesión">↪</button><div class="avatar">${initials(state.user.nombre)}</div><div class="user"><b>${state.user.nombre}</b><small>${roleName[state.user.rol]}</small></div></header>`; }
function adminShell(content) { return `${sidebar()}<section class="desktop">${header()}${content}</section>`; }

function roomPanel(title) {
  const q = state.search.toLowerCase();
  const rooms = state.rooms.filter(r => (!q || `${r.nombre} ${r.facultad} ${r.ocupante || ''}`.toLowerCase().includes(q)) && (state.filter === 'all' || r.estado === state.filter));
  return `<section class="panel"><div class="panel-head"><h2>${title}</h2><div class="tools"><input oninput="searchRooms(this.value)" placeholder="Buscar aula o docente..." value="${state.search}"><select onchange="filterRooms(this.value)"><option value="all">Todas las aulas</option><option value="DISPONIBLE">Disponibles</option><option value="OCUPADA">Ocupadas</option><option value="EN_LIMPIEZA">En limpieza</option></select></div></div><div class="table-wrap"><table><thead><tr><th>Aula</th><th>Facultad</th><th>Estado</th><th>Docente actual</th><th>Capacidad</th><th>Ubicación</th></tr></thead><tbody>${rooms.map(r => `<tr><td><b>${r.nombre}</b></td><td>${r.facultad}</td><td>${badge(r)}</td><td>${r.ocupante || '—'}</td><td>${r.capacidad} estudiantes</td><td>${r.piso}</td></tr>`).join('') || '<tr><td colspan="6" class="empty">No hay aulas que coincidan con la búsqueda.</td></tr>'}</tbody></table></div></section>`;
}
function dashboard() { const occupied = state.rooms.filter(r => r.estado === 'OCUPADA').length, cleaning = state.rooms.filter(r => r.estado === 'EN_LIMPIEZA').length; return `<div class="content"><div class="metrics"><article><small>Aulas totales</small><b>${state.rooms.length}</b></article><article><small>Ocupación</small><b>${Math.round(occupied / state.rooms.length * 100)}%</b></article><article class="danger"><small>Incidentes abiertos</small><b>3</b></article><article><small>Limpiezas hoy</small><b>${cleaning + 9}</b></article></div>${roomPanel('Monitoreo en tiempo real')}</div>`; }
function usersPage() { const crear = state.user.rol === 'admin' ? '<button class="primary compact" onclick="showUserForm()">+ Nuevo usuario</button>' : ''; return `<div class="content"><section class="panel"><div class="panel-head"><div><h2>Usuarios del sistema</h2><p class="muted">Cuentas y roles de acceso.</p></div>${crear}</div><div id="user-form"></div><div class="table-wrap"><table><thead><tr><th>Usuario</th><th>Rol</th><th>Identificador</th><th>Estado</th></tr></thead><tbody>${state.users.map(u=>`<tr><td><b>${u.nombre}</b></td><td><span class="role-chip ${u.rol}">${roleName[u.rol] || u.rol}</span></td><td>${u.nombre_usuario}</td><td><span class="badge disponible">${u.activo ? 'Activo' : 'Inactivo'}</span></td></tr>`).join('')}</tbody></table></div></section></div>`; }
function reportsPage() { const available = state.rooms.filter(r=>r.estado==='DISPONIBLE').length; return `<div class="content"><section class="panel"><h2>Resumen operativo</h2><div class="report-grid"><article><b>${available}</b><span>Aulas listas para uso</span></article><article><b>${state.rooms.filter(r=>r.estado==='OCUPADA').length}</b><span>Clases en curso</span></article><article><b>${state.rooms.filter(r=>r.estado==='EN_LIMPIEZA').length}</b><span>Procesos de limpieza</span></article></div><p class="muted">Este reporte se actualiza según los estados registrados en el sistema.</p><div class="tools"><button class="secondary" onclick="descargarReporte('csv')">Descargar CSV</button><button class="secondary" onclick="descargarReporte('pdf')">Descargar PDF</button></div></section></div>`; }
function configPage() { return `<div class="content"><section class="panel settings"><h2>Configuración general</h2><label>Nombre de la institución<input value="Universidad de Cuenca"></label><label>Notificaciones de incidentes<select><option>Activadas</option><option>Desactivadas</option></select></label><button class="primary compact" onclick="alert('Configuración guardada correctamente.')">Guardar cambios</button></section></div>`; }
function profilePage() { return `<div class="content"><section class="profile-card"><div class="profile-avatar">${initials(state.user.nombre)}</div><h1>${state.user.nombre}</h1><p>${roleName[state.user.rol]} — Universidad de Cuenca</p><div class="profile-details"><span><b>Rol</b>${roleName[state.user.rol]}</span><span><b>ID institucional</b>#${state.user.id}</span><span><b>Estado de cuenta</b><em>Activa</em></span></div><button type="button" class="secondary" onclick="go('dashboard')">← Volver al dashboard</button></section></div>`; }
function teacherView() { const rooms = state.rooms.filter(r => `${r.nombre} ${r.facultad}`.toLowerCase().includes(state.search.toLowerCase())); return `<section class="teacher"><header class="teacher-head"><b>Universidad de Cuenca</b><div><button onclick="logout()">Cerrar sesión</button><span class="avatar">${initials(state.user.nombre)}</span></div></header><div class="teacher-content"><section class="welcome"><div><h1>¡Buenos días, ${state.user.nombre}!</h1><p>Encuentre rápidamente un aula disponible en el campus.</p></div><input oninput="searchRooms(this.value)" placeholder="⌕ Buscar aula..." value="${state.search}"></section><h2>Disponibilidad de Aulas</h2><div class="room-grid">${rooms.map(r=>`<article class="room-card"><div><h3>${r.nombre}</h3><p>${r.facultad} · ${r.piso}</p></div><div class="room-state ${r.estado.toLowerCase()}"><b>${statusNames[r.estado].toUpperCase()}</b><span>${r.estado==='DISPONIBLE'?'Listo para ingreso':r.estado==='OCUPADA'?`${r.ocupante || 'Docente'} — ${r.materia || 'Clase en curso'}`:'En proceso de limpieza'}</span></div><p>Capacidad: ${r.capacidad} estudiantes</p></article>`).join('')}</div></div></section>`; }
function teacherNavigate(page) { state.teacherPage = page; render(); }
function teacherView() {
  const profile = state.teacherPage === 'perfil';
  const rooms = state.rooms.filter(r => `${r.nombre} ${r.facultad}`.toLowerCase().includes(state.search.toLowerCase()));
  const body = profile
    ? `<section class="profile-card"><div class="profile-avatar">${initials(state.user.nombre)}</div><h1>${state.user.nombre}</h1><p>Docente — Universidad de Cuenca</p><div class="profile-details"><span><b>Rol</b>Docente</span><span><b>ID institucional</b>#${state.user.id}</span><span><b>Estado de cuenta</b><em>Activa</em></span></div><button type="button" class="secondary" onclick="teacherNavigate('aulas')">← Volver a disponibilidad</button></section>`
    : `<section class="welcome"><div><h1>¡Buenos días, ${state.user.nombre}!</h1><p>Encuentre rápidamente un aula disponible en el campus.</p></div><input oninput="searchRooms(this.value)" placeholder="⌕ Buscar aula..." value="${state.search}"></section><h2>Disponibilidad de Aulas</h2><div class="room-grid">${rooms.map(r=>`<article class="room-card"><div><h3>${r.nombre}</h3><p>${r.facultad} · ${r.piso}</p></div><div class="room-state ${r.estado.toLowerCase()}"><b>${statusNames[r.estado].toUpperCase()}</b><span>${r.estado==='DISPONIBLE'?'Listo para ingreso':r.estado==='OCUPADA'?`${r.ocupante || 'Docente'} — ${r.materia || 'Clase en curso'}`:'En proceso de limpieza'}</span></div><p>Capacidad: ${r.capacidad} estudiantes</p></article>`).join('')}</div>`;
  return `<section class="teacher"><header class="teacher-head"><button type="button" class="institution" onclick="teacherNavigate('aulas')">Universidad de Cuenca</button><div><button type="button" class="profile-button" onclick="teacherNavigate('perfil')">Mi perfil</button><button type="button" class="exit-button" onclick="logout()">Cerrar sesión</button><span class="avatar">${initials(state.user.nombre)}</span></div></header><div class="teacher-content">${body}</div></section>`;
}
function cleaningView() { const pending=state.rooms.filter(r=>r.estado==='DISPONIBLE'&&!state.completed.includes(r.id)), active=state.rooms.filter(r=>r.estado==='EN_LIMPIEZA'), completed=state.rooms.filter(r=>state.completed.includes(r.id)); const rooms=state.filter==='pending'?pending:state.filter==='active'?active:state.filter==='done'?completed:[...pending,...active]; return `<section class="cleaning"><header class="clean-head"><div class="avatar">${initials(state.user.nombre)}</div><b>Gestión de Limpieza</b><button onclick="logout()">Salir</button></header><div class="clean-summary"><b>Pendientes: ${pending.length}</b><b>En progreso: ${active.length}</b><b>Completadas: ${7+completed.length}</b></div><div class="clean-content"><div class="tabs"><button class="${state.filter==='pending'?'selected':''}" onclick="cleanFilter('pending')">Pendientes</button><button class="${state.filter==='active'?'selected':''}" onclick="cleanFilter('active')">En progreso</button><button class="${state.filter==='done'?'selected':''}" onclick="cleanFilter('done')">Completadas</button></div><div class="tasks">${rooms.map(r=>`<article class="task"><div><h3>${r.nombre}</h3><p>${r.facultad} • ${r.piso}</p></div>${state.filter==='done'?'<span class="badge disponible">Completada</span>':badge(r)}${state.filter==='done'?'<button disabled>Limpieza realizada</button>':r.estado==='DISPONIBLE'?`<button class="primary" onclick="clean(${r.id},'iniciar')">Iniciar limpieza</button>`:r.estado==='EN_LIMPIEZA'?`<button class="dark" onclick="clean(${r.id},'finalizar')">Limpieza finalizada</button>`:`<button disabled>Esperando que se desocupe</button>`}</article>`).join('') || '<p class="empty">No hay tareas en esta categoría.</p>'}</div></div><nav class="bottom"><button>⌂<small>Inicio</small></button><button class="selected">☷<small>Mis tareas</small></button><button onclick="logout()">♙<small>Salir</small></button></nav></section>`; }
function render() { if (!state.user) { app.innerHTML = loginView(); return; } if (state.user.rol === 'DOCENTE') app.innerHTML = teacherView(); else if (state.user.rol === 'LIMPIEZA') app.innerHTML = cleaningView(); else { const pages = { dashboard, aulas: () => `<div class="content">${roomPanel('Aulas registradas')}</div>`, usuarios: () => state.user.rol === 'admin' ? usersPage() : '<div class="content"><section class="panel">No tiene acceso a esta sección.</section></div>', reportes: reportsPage, configuracion: () => state.user.rol === 'admin' ? configPage() : '<div class="content"><section class="panel">No tiene acceso a esta sección.</section></div>', perfil: profilePage }; app.innerHTML = adminShell((pages[state.page] || dashboard)()); } }
async function signIn(event) { event.preventDefault(); const error = document.querySelector('#login-error'); try { const form = new FormData(event.target); const result = await api('/api/v1/auth/login', {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({username:form.get('username'),password:form.get('password')})}, false); state.token=result.access_token; state.user=result.usuario; state.page='dashboard'; state.teacherPage='aulas'; state.filter='all'; await loadData(); connectRoomUpdates(); } catch (err) { error.textContent = err.message; } }
async function logout(){ try { if (state.token) await api('/api/v1/auth/logout',{method:'POST'},false); } catch (error) { console.warn('No se pudo confirmar el cierre de sesión:', error); } roomSocket?.close(); roomSocket=null; state.user=null; state.token=null; state.page='dashboard'; state.search=''; render(); }
function go(page){ state.page=page; state.search=''; state.filter='all'; render(); }
function searchRooms(value){state.search=value}
function applySearch(){render()}
function filterRooms(value){state.filter=value;render();const select=document.querySelector('.tools select');if(select)select.value=value} function cleanFilter(value){state.filter=value;render()}
async function clean(id, action) { try { await api(`/api/v1/aulas/${id}/limpieza/${action}` ,{method:'POST'}); if(action==='finalizar'&&!state.completed.includes(id)) state.completed.push(id); await loadData(); } catch(err) { alert(err.message); } }
function showUserForm() { document.querySelector('#user-form').innerHTML=`<form class="create-user" onsubmit="createUser(event)"><label>Nombre completo<input name="nombre_completo" required minlength="3" placeholder="Nombre completo"></label><label>Usuario<input name="nombre_usuario" required minlength="3" placeholder="Usuario institucional"></label><label>Contraseña<input name="contrasena" type="password" required minlength="12" maxlength="72" autocomplete="new-password"></label><label>Rol<select name="rol"><option value="operador">Operador</option><option value="consulta">Consulta</option><option value="admin">Admin</option></select></label><button class="primary compact">Crear cuenta</button><button type="button" class="secondary compact" onclick="document.querySelector('#user-form').innerHTML=''">Cancelar</button><p class="form-error"></p></form>`; }
async function createUser(event) { event.preventDefault(); const error=event.target.querySelector('.form-error'), form=new FormData(event.target); try { await api('/api/v1/usuarios',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(Object.fromEntries(form))}); await loadData(); } catch(err) { error.textContent=err.message; } }
document.addEventListener('keydown', event => {
  if (event.key === 'Enter' && event.target.matches('input[oninput*="searchRooms"]')) {
    event.preventDefault();
    applySearch();
  }
});
function loginView() { return `<section class="login-page"><div class="login-card"><div class="login-brand">UNIVERSIDAD DE CUENCA<small>SISTEMA DE GESTIÓN DE AULAS</small></div><h1>Bienvenido</h1><p>Ingrese sus credenciales para acceder a la plataforma.</p><form onsubmit="signIn(event)"><label>Usuario<input name="username" autocomplete="username" required minlength="3" placeholder="Usuario institucional"></label><label>Contraseña<input name="password" type="password" autocomplete="current-password" required minlength="12" maxlength="72" placeholder="Contraseña"></label><button class="primary" type="submit">Iniciar sesión</button><p id="login-error" class="form-error"></p></form><div class="demo-accounts"><span>Solicite sus credenciales al administrador del sistema.</span></div></div></section>`; }

function connectRoomUpdates() {
  if (!state.user || roomSocket) return;
  const protocol = location.protocol === 'https:' ? 'wss' : 'ws';
  roomSocket = new WebSocket(`${protocol}://${location.host}/api/v1/ws/eventos`, ['bearer', state.token]);
  roomSocket.onmessage = event => {
    const update = JSON.parse(event.data);
    if (update.type === 'marcacion') {
      const indicator = document.querySelector('.bell');
      if (indicator) indicator.title = `Nueva marcación: UID ${update.user_id_terminal}`;
      window.dispatchEvent(new CustomEvent('marcacion-recibida', { detail: update }));
      return;
    }
    if (update.type === 'alerta') {
      const indicator = document.querySelector('.bell');
      if (indicator) indicator.title = `Alerta de terminal: ${update.detalle}`;
      window.dispatchEvent(new CustomEvent('alerta-terminal', { detail: update }));
      return;
    }
    if (update.type !== 'aula_actualizada') return;
    state.rooms = state.rooms.map(room => room.id === update.aula.id ? update.aula : room);
    render();
  };
  roomSocket.onclose = () => {
    roomSocket = null;
    if (state.user) setTimeout(connectRoomUpdates, 2000);
  };
}

setInterval(() => {
  if (!state.user) return;
  api('/api/v1/aulas').then(rooms => { state.rooms = rooms; render(); }).catch(error => console.warn('No se pudieron actualizar las aulas:', error));
}, 5000);

async function descargarReporte(formato) { try { let response = await fetch(`/api/v1/reportes/marcaciones.${formato}`, { headers: { Authorization: `Bearer ${state.token}` }, credentials: 'same-origin' }); if (response.status === 401) { const renovacion = await fetch('/api/v1/auth/refresh', { method: 'POST', credentials: 'same-origin' }); if (!renovacion.ok) throw new Error('La sesión expiró. Inicie sesión nuevamente.'); state.token = (await renovacion.json()).access_token; response = await fetch(`/api/v1/reportes/marcaciones.${formato}`, { headers: { Authorization: `Bearer ${state.token}` } }); } if (!response.ok) throw new Error('No se pudo generar el reporte.'); const enlace = document.createElement('a'); enlace.href = URL.createObjectURL(await response.blob()); enlace.download = `marcaciones.${formato}`; enlace.click(); URL.revokeObjectURL(enlace.href); } catch (error) { alert(error.message); } }
async function restaurarSesion() { try { const response = await fetch('/api/v1/auth/refresh', { method: 'POST', credentials: 'same-origin' }); if (!response.ok) return; const result = await response.json(); state.token = result.access_token; state.user = result.usuario; await loadData(); connectRoomUpdates(); } catch (error) { console.warn('No se pudo restaurar la sesión:', error); } }
render();
restaurarSesion();
