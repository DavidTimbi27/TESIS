import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { Estructura } from '../components/Estructura';
import { Login } from '../pages/Login';

const mocks = vi.hoisted(() => ({ login: vi.fn(), logout: vi.fn(), usuario: { nombre: 'Admin', rol: 'admin' } }));
vi.mock('../auth/AuthContext', () => ({
  useAuth: () => ({ usuario: mocks.usuario, login: mocks.login, logout: mocks.logout }),
}));

describe('cierre de sesión', () => {
  beforeEach(() => {
    mocks.login.mockReset();
    mocks.logout.mockReset();
    mocks.usuario = { nombre: 'Admin', rol: 'admin' };
  });

  it('redirige al login y avisa si el servidor no confirma el cierre', async () => {
    mocks.logout.mockImplementation(async () => {
      mocks.usuario = null;
      throw new Error('Servidor no disponible');
    });
    render(
      <MemoryRouter initialEntries={['/privado']}>
        <Routes>
          <Route element={<Estructura />}>
            <Route path="/privado" element={<p>Contenido privado</p>} />
          </Route>
          <Route path="/login" element={<Login />} />
        </Routes>
      </MemoryRouter>,
    );

    fireEvent.click(screen.getByRole('button', { name: 'Cerrar sesión' }));

    expect(await screen.findByRole('heading', { name: 'Bienvenido' })).toBeInTheDocument();
    expect(await screen.findByRole('status')).toHaveTextContent(
      'La sesión se cerró en este navegador, pero el servidor no confirmó el cierre: Servidor no disponible',
    );
  });
});
