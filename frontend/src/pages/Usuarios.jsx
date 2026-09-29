import { useCallback, useState } from 'react';
import { solicitud } from '../api/http';
import { Cargando, ErrorPanel, Vacio } from '../components/Estados';
import { useCarga } from '../hooks/useCarga';

/** Administración de cuentas y asignación de roles del sistema. */
export function Usuarios() {
  const cargar = useCallback(() => solicitud('/api/v1/usuarios'), []);
  const { datos, cargando, error, recargar } = useCarga(cargar);
  const [mensaje, setMensaje] = useState('');
  const [abierto, setAbierto] = useState(false);
  async function crear(evento) {
    evento.preventDefault(); setMensaje('');
    const valores = Object.fromEntries(new FormData(evento.currentTarget));
    try { await solicitud('/api/v1/usuarios', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(valores) }); evento.currentTarget.reset(); setAbierto(false); await recargar(); }
    catch (fallo) { setMensaje(fallo.message); }
  }
  return <section aria-labelledby="titulo-usuarios"><div className="titulo-modulo"><div><p className="sobrelinea">ACCESO A LA PLATAFORMA</p><h2 id="titulo-usuarios">Usuarios</h2><p className="texto-secundario">Administra cuentas y roles institucionales.</p></div><button className="boton boton-principal" onClick={() => { setAbierto(previo => !previo); setMensaje(''); }}>{abierto ? 'Cerrar formulario' : 'Nuevo usuario'}</button></div>
    {mensaje && !abierto && <p className="mensaje-error" role="alert">{mensaje}</p>}
    {abierto && <form className="panel formulario-grid" onSubmit={crear}><h3 className="ancho-completo">Crear cuenta</h3><label>Nombre completo<input name="nombre_completo" required minLength="3" maxLength="160" /></label><label>Nombre de usuario<input name="nombre_usuario" autoComplete="username" required minLength="3" maxLength="120" /></label><label>Contraseña inicial<input name="contrasena" type="password" autoComplete="new-password" required minLength="12" maxLength="72" /></label><label>Rol<select name="rol"><option value="operador">Operador</option><option value="consulta">Consulta</option><option value="admin">Administrador</option></select></label>{mensaje && <p className="mensaje-error" role="alert">{mensaje}</p>}<div className="grupo-botones"><button className="boton boton-principal">Crear cuenta</button><button type="button" className="boton boton-secundario" onClick={() => setAbierto(false)}>Cancelar</button></div></form>}
    <section className="panel">{cargando ? <Cargando texto="Cargando usuarios…" /> : error ? <ErrorPanel mensaje={error} reintentar={recargar} /> : !datos?.length ? <Vacio texto="No hay cuentas registradas." /> : <div className="envoltura-tabla"><table><caption>Cuentas de acceso</caption><thead><tr><th>Nombre</th><th>Usuario</th><th>Rol</th><th>Estado</th></tr></thead><tbody>{datos.map(cuenta => <tr key={cuenta.id}><td>{cuenta.nombre}</td><td>{cuenta.nombre_usuario}</td><td><span className="insignia estado-ocupada">{cuenta.rol}</span></td><td>{cuenta.activo ? 'Activa' : 'Desactivada'}</td></tr>)}</tbody></table></div>}</section>
  </section>;
}
