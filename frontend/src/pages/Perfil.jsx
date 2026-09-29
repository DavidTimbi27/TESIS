import { useAuth } from '../auth/AuthContext';

/** Presenta datos de sesión sin exponer secretos o credenciales. */
export function Perfil() {
  const { usuario } = useAuth();
  return <section aria-labelledby="titulo-perfil"><div className="titulo-modulo"><div><p className="sobrelinea">CUENTA PERSONAL</p><h2 id="titulo-perfil">Mi perfil</h2><p className="texto-secundario">Información de su cuenta activa.</p></div></div><section className="panel perfil"><span className="avatar avatar-grande" aria-hidden="true">{usuario?.nombre?.slice(0, 1)?.toUpperCase()}</span><h3>{usuario?.nombre}</h3><p>Universidad de Cuenca</p><dl><div><dt>Rol</dt><dd>{usuario?.rol}</dd></div><div><dt>Nombre de usuario</dt><dd>{usuario?.nombre_usuario}</dd></div><div><dt>Estado</dt><dd>{usuario?.activo ? 'Cuenta activa' : 'Cuenta desactivada'}</dd></div></dl></section></section>;
}
