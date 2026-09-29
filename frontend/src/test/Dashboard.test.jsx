import { render, screen } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { Dashboard } from '../pages/Dashboard';

const mocks = vi.hoisted(() => ({ datos: null, recargar: vi.fn() }));
vi.mock('../api/http', () => ({ solicitud: vi.fn(), obtenerToken: () => 'token-prueba' }));
vi.mock('../auth/AuthContext', () => ({ useAuth: () => ({ usuario: { rol: 'admin' } }) }));
vi.mock('../hooks/useCarga', () => ({ useCarga: () => ({ datos: mocks.datos, cargando: false, error: '', recargar: mocks.recargar }) }));

describe('dashboard de ocupación', () => {
  beforeEach(() => {
    mocks.datos = [
      { id: 3, nombre: 'Aula A-101', estado: 'ocupada', ocupante: 'Dra. Elena', facultad: 'Ingeniería', piso: 'Piso 1', capacidad: 35, terminales_total: 2, terminales_en_linea: 1 },
      { id: 4, nombre: 'Aula A-102', estado: 'en_limpieza', ocupante: null, facultad: 'Ingeniería', piso: 'Piso 1', capacidad: 30, terminales_total: 1, terminales_en_linea: 1 },
    ];
    globalThis.WebSocket = class { static OPEN = 1; readyState = 0; close() {} };
  });
  it('muestra ocupación y disponibilidad de lectores', () => {
    render(<Dashboard />);
    expect(screen.getByRole('heading', { name: 'Ocupación de aulas' })).toBeInTheDocument();
    expect(screen.getByText('Aula A-101')).toBeInTheDocument();
    expect(screen.getByText('Dra. Elena')).toBeInTheDocument();
    expect(screen.getByText('1/2 en línea')).toBeInTheDocument();
    expect(screen.getByText('Aula A-101').closest('article')).toHaveClass('tarjeta-estado-ocupada');
    expect(screen.getByText('Aula A-102').closest('article')).toHaveClass('tarjeta-estado-en_limpieza');
  });
});
