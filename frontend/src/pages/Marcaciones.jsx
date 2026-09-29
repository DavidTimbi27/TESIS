import { useCallback, useMemo, useState } from 'react';
import { solicitud } from '../api/http';
import { Cargando, ErrorPanel, Vacio } from '../components/Estados';
import { Paginacion } from '../components/Paginacion';
import { useCarga } from '../hooks/useCarga';

/** Filtros, paginación y exportación del registro biométrico. */
export function Marcaciones() {
  const [filtros, setFiltros] = useState({ desde: '', hasta: '', aula_id: '', persona_id: '', materia_id: '' });
  const [pagina, setPagina] = useState(1);
  const query = useMemo(() => {
    const params = new URLSearchParams({ pagina: String(pagina), tamano: '25' });
    Object.entries(filtros).forEach(([clave, valor]) => { if (valor) params.set(clave, clave === 'desde' || clave === 'hasta' ? new Date(valor).toISOString() : valor); });
    return params.toString();
  }, [filtros, pagina]);
  const cargar = useCallback(() => solicitud(`/api/v1/marcaciones?${query}`), [query]);
  const { datos, cargando, error, recargar } = useCarga(cargar);
  const listas = useCarga(() => Promise.all([solicitud('/api/v1/aulas'), solicitud('/api/v1/personas?tamano=200'), solicitud('/api/v1/materias')]).then(([aulas, personas, materias]) => ({ aulas, personas: personas.items, materias })), []);
  function cambiar(clave, valor) { setPagina(1); setFiltros(previos => ({ ...previos, [clave]: valor })); }
  async function exportar(formato) {
    try {
      const params = new URLSearchParams();
      if (filtros.desde) params.set('desde', new Date(filtros.desde).toISOString());
      if (filtros.hasta) params.set('hasta', new Date(filtros.hasta).toISOString());
      for (const clave of ['aula_id', 'persona_id', 'materia_id']) if (filtros[clave]) params.set(clave, filtros[clave]);
      const respuesta = await solicitud(`/api/v1/reportes/marcaciones.${formato}?${params}`);
      const enlace = document.createElement('a'); enlace.href = URL.createObjectURL(await respuesta.blob()); enlace.download = `marcaciones.${formato}`; enlace.click(); URL.revokeObjectURL(enlace.href);
    } catch (fallo) { window.alert(fallo.message); }
  }
  const aulas = listas.datos?.aulas || [];
  const personas = listas.datos?.personas || [];
  const materias = listas.datos?.materias || [];
  const nombrePersona = id => { const persona = personas.find(fila => fila.id === id); return persona ? `${persona.nombres} ${persona.apellidos}` : `UID ${id}`; };
  return <section aria-labelledby="titulo-marcaciones"><div className="titulo-modulo"><div><p className="sobrelinea">REGISTRO BIOMÉTRICO</p><h2 id="titulo-marcaciones">Marcaciones</h2><p className="texto-secundario">Consulta, filtra y exporta las entradas y salidas.</p></div><div className="grupo-botones"><button className="boton boton-secundario" onClick={() => exportar('csv')}>Exportar CSV</button><button className="boton boton-principal" onClick={() => exportar('pdf')}>Exportar PDF</button></div></div>
    <section className="panel"><div className="filtros" aria-label="Filtros de marcaciones"><label>Desde<input type="datetime-local" value={filtros.desde} onChange={e => cambiar('desde', e.target.value)} /></label><label>Hasta<input type="datetime-local" value={filtros.hasta} onChange={e => cambiar('hasta', e.target.value)} /></label><label>Aula<select value={filtros.aula_id} onChange={e => cambiar('aula_id', e.target.value)}><option value="">Todas las aulas</option>{aulas.map(aula => <option key={aula.id} value={aula.id}>{aula.nombre}</option>)}</select></label><label>Persona<select value={filtros.persona_id} onChange={e => cambiar('persona_id', e.target.value)}><option value="">Todas las personas</option>{personas.map(persona => <option key={persona.id} value={persona.id}>{persona.nombres} {persona.apellidos}</option>)}</select></label><label>Materia<select value={filtros.materia_id} onChange={e => cambiar('materia_id', e.target.value)}><option value="">Todas las materias</option>{materias.map(materia => <option key={materia.id} value={materia.id}>{materia.nombre}</option>)}</select></label></div>
      {listas.error && <ErrorPanel mensaje={`No se pudieron cargar los catálogos de filtro: ${listas.error}`} reintentar={listas.recargar} />}
      {cargando ? <Cargando texto="Consultando marcaciones…" /> : error ? <ErrorPanel mensaje={error} reintentar={recargar} /> : !datos?.items?.length ? <Vacio texto="No se encontraron marcaciones para estos filtros." /> : <><div className="envoltura-tabla"><table><caption>Marcaciones biométricas, página {pagina}</caption><thead><tr><th>Fecha y hora</th><th>Aula</th><th>Persona</th><th>Tipo</th><th>Verificación</th><th>Procesada</th></tr></thead><tbody>{datos.items.map(m => <tr key={m.id}><td>{new Date(m.fecha_hora).toLocaleString('es-EC')}</td><td>{aulas.find(a => a.id === m.aula_id)?.nombre || `Aula ${m.aula_id}`}</td><td>{m.persona_id ? nombrePersona(m.persona_id) : `UID ${m.user_id_terminal}`}</td><td><span className={`insignia estado-${m.tipo}`}>{m.tipo}</span></td><td>{m.metodo_verificacion || '—'}</td><td>{m.procesada ? 'Sí' : 'Pendiente'}</td></tr>)}</tbody></table></div><Paginacion pagina={pagina} anterior={() => setPagina(p => Math.max(1, p - 1))} siguiente={() => setPagina(p => p + 1)} hayMas={datos.items.length === 25} /></>}
    </section></section>;
}
