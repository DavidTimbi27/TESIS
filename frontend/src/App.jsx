import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { ProveedorAuth, useAuth } from './auth/AuthContext';
import { RutaProtegida } from './auth/RutaProtegida';
import { AccesoDenegado, Estructura } from './components/Estructura';
import { Cargando, ErrorPanel } from './components/Estados';
import { Dashboard } from './pages/Dashboard';
import { Perfil } from './pages/Perfil';
import { Reportes } from './pages/Reportes';
import { Usuarios } from './pages/Usuarios';
import { Horarios } from './pages/Horarios';
import { Login } from './pages/Login';
import { Marcaciones } from './pages/Marcaciones';
import { Personas } from './pages/Personas';
import { Sesiones } from './pages/Sesiones';
import { Terminales } from './pages/Terminales';
import './estilos.css';

function Aplicacion() {
  const { cargando, errorInicial } = useAuth();
  if (cargando) return <Cargando texto="Preparando el sistema…" />;
  return <>
    {errorInicial && <ErrorPanel mensaje={`No se pudo restaurar la sesión: ${errorInicial}`} />}
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route element={<RutaProtegida />}>
        <Route element={<Estructura />}>
          <Route index element={<Dashboard />} />
          <Route path="marcaciones" element={<Marcaciones />} />
          <Route path="sesiones" element={<Sesiones />} />
          <Route element={<RutaProtegida roles={['admin', 'operador']} />}>
            <Route path="horarios" element={<Horarios />} />
            <Route path="personas" element={<Personas />} />
            <Route path="terminales" element={<Terminales />} />
          </Route>
          <Route element={<RutaProtegida roles={['admin']} />}><Route path="usuarios" element={<Usuarios />} /></Route>
          <Route path="reportes" element={<Reportes />} />
          <Route path="perfil" element={<Perfil />} />
          <Route path="sin-acceso" element={<AccesoDenegado />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Route>
    </Routes>
  </>;
}

export default function App() {
  return <BrowserRouter><ProveedorAuth><Aplicacion /></ProveedorAuth></BrowserRouter>;
}
