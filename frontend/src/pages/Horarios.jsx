import { useCallback, useMemo, useState } from 'react';
import { solicitud } from '../api/http';
import { useAuth } from '../auth/AuthContext';
import { Cargando, ErrorPanel, Vacio } from '../components/Estados';
import { useCarga } from '../hooks/useCarga';

const dias = ['Lunes', 'Martes', 'Miércoles', 'Jueves', 'Viernes', 'Sábado', 'Domingo'];
const horarioVacio = { aula_id: '', profesor_id: '', materia_id: '', dia_semana: '0', hora_inicio: '', hora_fin: '', periodo_id: '' };

/** Gestión CRUD de horarios y carga CSV transaccional. */
export function Horarios() {
  const { usuario } = useAuth();
  const puedeEditar = ['admin', 'operador'].includes(usuario?.rol);
  const cargar = useCallback(() => Promise.all(['/api/v1/horarios', '/api/v1/aulas', '/api/v1/personas?tamano=200', '/api/v1/materias', '/api/v1/periodos'].map(solicitud)).then(([horarios, aulas, personas, materias, periodos]) => ({ horarios, aulas, personas: personas.items, materias, periodos })), []);
  const { datos, cargando, error, recargar } = useCarga(cargar);
  const [formulario, setFormulario] = useState(null);
  const [guardando, setGuardando] = useState(false);
  const [mensaje, setMensaje] = useState('');
  const personas = useMemo(() => datos?.personas.filter(persona => ['docente', 'profesor'].includes(persona.rol.toLowerCase())) || [], [datos]);
  function editar(horario = horarioVacio) { setMensaje(''); setFormulario({ ...horario }); }
  async function guardar(evento) {
    evento.preventDefault(); setGuardando(true); setMensaje('');
    const cuerpo = { ...formulario, aula_id: Number(formulario.aula_id), profesor_id: Number(formulario.profesor_id), materia_id: Number(formulario.materia_id), dia_semana: Number(formulario.dia_semana), periodo_id: Number(formulario.periodo_id) };
    try {
      await solicitud(formulario.id ? `/api/v1/horarios/${formulario.id}` : '/api/v1/horarios', { method: formulario.id ? 'PUT' : 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(cuerpo) });
      setFormulario(null); await recargar();
    } catch (fallo) { setMensaje(fallo.message); }
    finally { setGuardando(false); }
  }
  async function eliminar(horario) {
    if (!window.confirm(`¿Eliminar el horario #${horario.id}?`)) return;
    try { await solicitud(`/api/v1/horarios/${horario.id}`, { method: 'DELETE' }); await recargar(); }
    catch (fallo) { setMensaje(fallo.message); }
  }
  async function importar(evento) {
    const archivo = evento.target.files?.[0]; if (!archivo) return;
    const datosFormulario = new FormData(); datosFormulario.append('archivo', archivo);
    try { const resultado = await solicitud('/api/v1/horarios/importar', { method: 'POST', body: datosFormulario }); setMensaje(`Se importaron ${resultado.importados} horarios.`); await recargar(); }
    catch (fallo) { setMensaje(fallo.message); }
    evento.target.value = '';
  }
  const nombre = (coleccion, id, campo = 'nombre') => coleccion?.find(fila => fila.id === id)?.[campo] || `#${id}`;
  return <section aria-labelledby="titulo-horarios"><div className="titulo-modulo"><div><p className="sobrelinea">PLANIFICACIÓN ACADÉMICA</p><h2 id="titulo-horarios">Horarios</h2><p className="texto-secundario">Administra los bloques semanales por materia, docente y aula.</p></div>{puedeEditar && <div className="grupo-botones"><label className="boton boton-secundario boton-archivo">Cargar CSV<input aria-label="Cargar archivo CSV" type="file" accept=".csv" onChange={importar} /></label><button className="boton boton-principal" onClick={() => editar()}>Nuevo horario</button></div>}</div>
    {mensaje && <p className="mensaje-info" role="status">{mensaje}</p>}
    {formulario && <section className="panel panel-formulario"><div className="cabecera-panel"><h3>{formulario.id ? 'Editar horario' : 'Crear horario'}</h3><button className="boton boton-secundario" onClick={() => setFormulario(null)}>Cerrar</button></div><form className="formulario-grid" onSubmit={guardar}>
      <label>Aula<select required value={formulario.aula_id} onChange={e => setFormulario({ ...formulario, aula_id: e.target.value })}><option value="">Seleccione…</option>{datos?.aulas.map(a => <option key={a.id} value={a.id}>{a.nombre}</option>)}</select></label>
      <label>Docente<select required value={formulario.profesor_id} onChange={e => setFormulario({ ...formulario, profesor_id: e.target.value })}><option value="">Seleccione…</option>{personas.map(p => <option key={p.id} value={p.id}>{p.nombres} {p.apellidos}</option>)}</select></label>
      <label>Materia<select required value={formulario.materia_id} onChange={e => setFormulario({ ...formulario, materia_id: e.target.value })}><option value="">Seleccione…</option>{datos?.materias.map(m => <option key={m.id} value={m.id}>{m.nombre}</option>)}</select></label>
      <label>Periodo<select required value={formulario.periodo_id} onChange={e => setFormulario({ ...formulario, periodo_id: e.target.value })}><option value="">Seleccione…</option>{datos?.periodos.map(p => <option key={p.id} value={p.id}>{p.nombre}</option>)}</select></label>
      <label>Día<select value={formulario.dia_semana} onChange={e => setFormulario({ ...formulario, dia_semana: e.target.value })}>{dias.map((dia, indice) => <option key={dia} value={indice}>{dia}</option>)}</select></label>
      <label>Hora de inicio<input type="time" required value={formulario.hora_inicio} onChange={e => setFormulario({ ...formulario, hora_inicio: e.target.value })} /></label>
      <label>Hora de fin<input type="time" required value={formulario.hora_fin} onChange={e => setFormulario({ ...formulario, hora_fin: e.target.value })} /></label>
      {mensaje && <p className="mensaje-error" role="alert">{mensaje}</p>}<button className="boton boton-principal" disabled={guardando}>{guardando ? 'Guardando…' : 'Guardar horario'}</button>
    </form><p className="texto-secundario">CSV: encabezados `aula_id,profesor_id,materia_id,dia_semana,hora_inicio,hora_fin,periodo_id`.</p></section>}
    <section className="panel">{cargando ? <Cargando texto="Cargando horarios…" /> : error ? <ErrorPanel mensaje={error} reintentar={recargar} /> : !datos?.horarios.length ? <Vacio texto="Todavía no hay horarios registrados." /> : <div className="envoltura-tabla"><table><caption>Horarios académicos</caption><thead><tr><th>Día</th><th>Hora</th><th>Materia</th><th>Docente</th><th>Aula</th><th>Periodo</th>{puedeEditar && <th>Acciones</th>}</tr></thead><tbody>{datos.horarios.map(h => <tr key={h.id}><td>{dias[h.dia_semana]}</td><td>{h.hora_inicio}–{h.hora_fin}</td><td>{nombre(datos.materias, h.materia_id)}</td><td>{nombre(datos.personas, h.profesor_id, 'nombres')}</td><td>{nombre(datos.aulas, h.aula_id)}</td><td>{nombre(datos.periodos, h.periodo_id)}</td>{puedeEditar && <td><div className="acciones-tabla"><button className="boton boton-secundario" onClick={() => editar(h)}>Editar</button><button className="boton boton-peligro" onClick={() => eliminar(h)}>Eliminar</button></div></td>}</tr>)}</tbody></table></div>}</section>
  </section>;
}
