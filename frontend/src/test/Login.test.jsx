import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { Login } from '../pages/Login';

const mocks = vi.hoisted(() => ({ login: vi.fn(), logout: vi.fn(), usuario: null }));
vi.mock('../auth/AuthContext', () => ({ useAuth: () => ({ usuario: mocks.usuario, login: mocks.login, logout: mocks.logout }) }));

describe('acceso', () => {
  beforeEach(() => { mocks.login.mockReset(); mocks.usuario = null; });
  it('envía usuario y contraseña y comunica error de credenciales', async () => {
    mocks.login.mockRejectedValue(new Error('Usuario o contraseña incorrectos'));
    render(<MemoryRouter><Login /></MemoryRouter>);
    fireEvent.change(screen.getByLabelText('Usuario'), { target: { value: 'operador' } });
    fireEvent.change(screen.getByLabelText('Contraseña'), { target: { value: 'Clave-segura-2026!' } });
    fireEvent.click(screen.getByRole('button', { name: 'Iniciar sesión' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Usuario o contraseña incorrectos');
    expect(mocks.login).toHaveBeenCalledWith('operador', 'Clave-segura-2026!');
  });
});
