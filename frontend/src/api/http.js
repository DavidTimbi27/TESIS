/** Cliente HTTP único: agrega JWT, renueva una vez y evita carreras de refresh. */
let accessToken = null;
let renovarEnCurso = null;

export function configurarToken(token) { accessToken = token; }
export function obtenerToken() { return accessToken; }

async function renovarToken() {
  if (!renovarEnCurso) {
    renovarEnCurso = fetch('/api/v1/auth/refresh', { method: 'POST', credentials: 'same-origin' })
      .then(async respuesta => {
        if (!respuesta.ok) throw new Error('La sesión expiró. Inicie sesión nuevamente.');
        const datos = await respuesta.json();
        accessToken = datos.access_token;
        return datos;
      })
      .finally(() => { renovarEnCurso = null; });
  }
  return renovarEnCurso;
}

export async function solicitud(ruta, opciones = {}, permitirRenovacion = true) {
  const encabezados = new Headers(opciones.headers || {});
  if (accessToken) encabezados.set('Authorization', `Bearer ${accessToken}`);
  const respuesta = await fetch(ruta, { ...opciones, headers: encabezados, credentials: 'same-origin' });
  if (respuesta.status === 401 && permitirRenovacion && !ruta.endsWith('/auth/refresh') && !ruta.endsWith('/auth/login')) {
    try { await renovarToken(); return solicitud(ruta, opciones, false); }
    catch (error) {
      accessToken = null;
      if (typeof window !== 'undefined') window.dispatchEvent(new Event('auth:expirada'));
      throw error;
    }
  }
  if (!respuesta.ok) {
    let detalle = `Error ${respuesta.status}`;
    try { detalle = (await respuesta.json()).detail || detalle; } catch { /* respuesta no JSON */ }
    throw new Error(detalle);
  }
  if (respuesta.status === 204) return null;
  const tipo = respuesta.headers.get('content-type') || '';
  return tipo.includes('application/json') ? respuesta.json() : respuesta;
}

export async function iniciarSesion(username, password) {
  const resultado = await solicitud('/api/v1/auth/login', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ username, password }),
  }, false);
  accessToken = resultado.access_token;
  return resultado.usuario;
}

export async function cerrarSesion() {
  try { await solicitud('/api/v1/auth/logout', { method: 'POST' }, false); }
  finally { accessToken = null; }
}

export async function restaurarSesion() {
  const datos = await renovarToken();
  return datos.usuario;
}
