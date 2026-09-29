import { NavLink, Outlet, useNavigate } from 'react-router-dom';
import { useAuth } from '../auth/AuthContext';

const modulos = [
  { ruta: '/', etiqueta: 'Ocupación', roles: ['admin', 'operador', 'consulta'] },
  { ruta: '/marcaciones', etiqueta: 'Marcaciones', roles: ['admin', 'operador', 'consulta'] },
  { ruta: '/sesiones', etiqueta: 'Sesiones y alertas', roles: ['admin', 'operador', 'consulta'] },
  { ruta: '/horarios', etiqueta: 'Horarios', roles: ['admin', 'operador', 'consulta'] },
  { ruta: '/personas', etiqueta: 'Personas', roles: ['admin', 'operador', 'consulta'] },
  { ruta: '/terminales', etiqueta: 'Terminales', roles: ['admin', 'operador', 'consulta'] },
  { ruta: '/usuarios', etiqueta: 'Usuarios', roles: ['admin'] },
  { ruta: '/reportes', etiqueta: 'Reportes', roles: ['admin', 'operador', 'consulta'] },
];

/** Navegación común con controles disponibles según el rol efectivo. */
export function Estructura() {
  const { usuario, logout } = useAuth();
  const navegar = useNavigate();
  async function salir() { await logout(); navegar('/login', { replace: true }); }
  return <div className="aplicacion">
    <aside className="barra-lateral" aria-label="Navegación principal">
      <a className="marca" href="/" aria-label="Universidad de Cuenca, inicio"><span className="marca-sello">UC</span><span>UNIVERSIDAD DE CUENCA<small>GESTIÓN DE AULAS</small></span></a>
      <nav>{modulos.filter(modulo => modulo.roles.includes(usuario?.rol)).map(modulo => <NavLink end={modulo.ruta === '/'} key={modulo.ruta} to={modulo.ruta}>{modulo.etiqueta}</NavLink>)}</nav>
      <button className="salir" onClick={salir}>Cerrar sesión</button>
    </aside>
    <main className="zona-principal">
      <header className="encabezado"><div><span className="marca-movil">UCuenca</span><h1>Sistema de gestión de aulas</h1></div><div className="identidad"><span className="avatar" aria-hidden="true">{usuario?.nombre?.slice(0, 1)?.toUpperCase() || 'U'}</span><span>{usuario?.nombre}<small>{usuario?.rol}</small></span><NavLink className="boton boton-secundario" to="/perfil">Mi perfil</NavLink><button className="boton boton-secundario boton-salir-movil" onClick={salir}>Salir</button></div></header>
      <div className="contenido"><Outlet /></div>
    </main>
  </div>;
}

export function AccesoDenegado() { return <section className="panel"><h2>Acceso restringido</h2><p>Su rol no tiene permiso para este módulo.</p><NavLink to="/">Volver a ocupación</NavLink></section>; }
