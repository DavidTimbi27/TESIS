import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { cerrarSesion as salirApi, iniciarSesion, restaurarSesion } from '../api/http';

const ContextoAuth = createContext(null);

export function ProveedorAuth({ children }) {
  const [usuario, setUsuario] = useState(null);
  const [cargando, setCargando] = useState(true);
  const [errorInicial, setErrorInicial] = useState('');

  useEffect(() => {
    let activo = true;
    const expirar = () => { if (activo) setUsuario(null); };
    window.addEventListener('auth:expirada', expirar);
    restaurarSesion().then(cuenta => { if (activo) setUsuario(cuenta); })
      .catch(error => { if (activo && !error.message.toLowerCase().includes('refresh') && !error.message.toLowerCase().includes('expiró')) setErrorInicial(error.message); })
      .finally(() => { if (activo) setCargando(false); });
    return () => { activo = false; window.removeEventListener('auth:expirada', expirar); };
  }, []);

  const login = useCallback(async (nombre, clave) => {
    const cuenta = await iniciarSesion(nombre, clave);
    setUsuario(cuenta);
  }, []);
  const logout = useCallback(async () => {
    try { await salirApi(); }
    finally { setUsuario(null); }
  }, []);
  const valor = useMemo(() => ({ usuario, cargando, errorInicial, login, logout, establecerUsuario: setUsuario }), [usuario, cargando, errorInicial, login, logout]);
  return <ContextoAuth.Provider value={valor}>{children}</ContextoAuth.Provider>;
}

export function useAuth() {
  const contexto = useContext(ContextoAuth);
  if (!contexto) throw new Error('useAuth debe usarse dentro de ProveedorAuth');
  return contexto;
}
