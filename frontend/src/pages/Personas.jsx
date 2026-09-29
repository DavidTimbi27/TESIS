import { useCallback, useState } from 'react';
import { solicitud } from '../api/http';
import { useAuth } from '../auth/AuthContext';
import { Cargando, ErrorPanel, Vacio } from '../components/Estados';
import { useCarga } from '../hooks/useCarga';

/** Consulta personas y permite crear registros docentes u operativos. */
export function Personas() {
  const { usuario } = useAuth();
  const puedeCrear = ['admin', 'operador'].includes(usuario?.rol);
  const [pagina, setPagina] = useState(1);
  const [mensaje, setMensaje] = useState('');
  const cargar = useCallback(() => solicitud(`/api/v1/personas?pagina=${pagina}&tamano=50`), [pagina]);
  const { datos, cargando, error, recargar } = useCarga(cargar);
  async function crear(evento) {
    evento.preventDefault(); setMensaje('');
    const campos = Object.fromEntries(new FormData(evento.currentTarget));
    try { await solicitud('/api/v1/personas', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(campos) }); evento.currentTarget.reset(); await recargar(); }
    catch (fallo) { setMensaje(fallo.message); }
  }
  return <section aria-labelledby="titulo-personas"><div className="titulo-modulo"><div><p className="sobrelinea">DIRECTORIO INSTITUCIONAL</p><h2 id="titulo-personas">Personas</h2><p className="texto-secundario">Docentes y personal vinculados a la identidad biométrica.</p></div></div>
    {puedeCrear && <form className="panel formulario-grid" onSubmit={crear}><h3 className="ancho-completo">Registrar persona</h3><label>Nombres<input name="nombres" required maxLength="100" /></label><label>Apellidos<input name="apellidos" maxLength="100" /></label><label>Código institucional<input name="codigo_institucional" maxLength="40" /></label><label>Rol<select name="rol"><option value="profesor">Profesor/a</option><option value="administrativo">Administrativo/a</option><option value="estudiante">Estudiante</option></select></label>{mensaje && <p className="mensaje-error" role="alert">{mensaje}</p>}<button className="boton boton-principal">Guardar persona</button></form>}
    <section className="panel">{cargando ? <Cargando /> : error ? <ErrorPanel mensaje={error} reintentar={recargar} /> : !datos?.items.length ? <Vacio texto="No se encontraron personas." /> : <><div className="envoltura-tabla"><table><caption>Directorio de personas, página {pagina}</caption><thead><tr><th>Nombre</th><th>Código institucional</th><th>Rol</th><th>Estado</th></tr></thead><tbody>{datos.items.map(p => <tr key={p.id}><td>{p.nombres} {p.apellidos}</td><td>{p.codigo_institucional || '—'}</td><td>{p.rol}</td><td>{p.activo ? 'Activo' : 'Inactivo'}</td></tr>)}</tbody></table></div><div className="paginacion"><button className="boton boton-secundario" disabled={pagina <= 1} onClick={() => setPagina(p => p - 1)}>Anterior</button><span>Página {pagina}</span><button className="boton boton-secundario" disabled={datos.items.length < 50} onClick={() => setPagina(p => p + 1)}>Siguiente</button></div></>}</section>
  </section>;
}
