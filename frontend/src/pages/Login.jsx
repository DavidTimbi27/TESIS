import { useState } from 'react';
import { Navigate, useLocation, useNavigate } from 'react-router-dom';
import { useAuth } from '../auth/AuthContext';

/** Formulario de acceso con errores asociados y sin almacenar credenciales. */
export function Login() {
  const { usuario, login } = useAuth();
  const [error, setError] = useState('');
  const [enviando, setEnviando] = useState(false);
  const navegar = useNavigate();
  const ubicacion = useLocation();
  if (usuario) return <Navigate to="/" replace />;
  async function enviar(evento) {
    evento.preventDefault(); setError(''); setEnviando(true);
    const datos = new FormData(evento.currentTarget);
    try { await login(datos.get('username'), datos.get('password')); navegar(ubicacion.state?.desde || '/', { replace: true }); }
    catch (fallo) { setError(fallo.message); }
    finally { setEnviando(false); }
  }
  return <main className="pagina-login"><section className="tarjeta-login" aria-labelledby="titulo-login">
    <div className="marca-login">
      <img src="/assets/ucuenca-logo-horizontal.png" alt="Universidad de Cuenca" />
    </div>
    {ubicacion.state?.aviso && <p className="mensaje-info" role="status">{ubicacion.state.aviso}</p>}
    <h1 id="titulo-login">Bienvenido</h1><p>Ingrese sus credenciales institucionales para continuar.</p>
    <form onSubmit={enviar}>
      <label htmlFor="username">Usuario</label><input id="username" name="username" autoComplete="username" required minLength="3" />
      <label htmlFor="password">Contraseña</label><input id="password" name="password" type="password" autoComplete="current-password" required minLength="12" />
      {error && <p className="mensaje-error" role="alert">{error}</p>}
      <button className="boton boton-principal boton-ancho" disabled={enviando}>{enviando ? 'Ingresando…' : 'Iniciar sesión'}</button>
    </form>
  </section></main>;
}
