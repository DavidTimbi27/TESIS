import { render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';
import { RutaProtegida } from '../auth/RutaProtegida';

const mocks = vi.hoisted(() => ({ usuario: null, cargando: false }));
vi.mock('../auth/AuthContext', () => ({ useAuth: () => ({ usuario: mocks.usuario, cargando: mocks.cargando }) }));

describe('rutas protegidas', () => {
  it('redirige a login cuando no hay cuenta autenticada', () => {
    mocks.usuario = null;
    render(<MemoryRouter initialEntries={['/privado']}><Routes><Route element={<RutaProtegida />}><Route path="/privado" element={<p>Contenido privado</p>} /></Route><Route path="/login" element={<p>Pantalla de acceso</p>} /></Routes></MemoryRouter>);
    expect(screen.getByText('Pantalla de acceso')).toBeInTheDocument();
  });
  it('bloquea un rol que no figura en los permisos de la ruta', () => {
    mocks.usuario = { rol: 'consulta' };
    render(<MemoryRouter initialEntries={['/privado']}><Routes><Route element={<RutaProtegida roles={['admin']} />}><Route path="/privado" element={<p>Contenido privado</p>} /></Route><Route path="/sin-acceso" element={<p>Acceso restringido</p>} /></Routes></MemoryRouter>);
    expect(screen.getByText('Acceso restringido')).toBeInTheDocument();
  });
});
