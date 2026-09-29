import { useCallback, useEffect, useRef, useState } from 'react';
import { solicitud, obtenerToken } from '../api/http';
import { useAuth } from '../auth/AuthContext';
import { ErrorPanel, Cargando, Vacio } from '../components/Estados';
import { useCarga } from '../hooks/useCarga';

/** Ocupación por aula, con escucha WebSocket y sondeo de recuperación. */
export function Dashboard() {
  const cargar = useCallback(() => solicitud('/api/v1/ocupacion'), []);
  const { datos: aulas, cargando, error, recargar } = useCarga(cargar);
  const [estadoConexion, setEstadoConexion] = useState('conectando');
  const [limpiando, setLimpiando] = useState(null);
  const [errorLimpieza, setErrorLimpieza] = useState('');
  const [busqueda, setBusqueda] = useState('');
  const [filtroEstado, setFiltroEstado] = useState('todas');
  const { usuario } = useAuth();
  const puedeGestionarLimpieza = ['admin', 'operador'].includes(usuario?.rol);
  const socketRef = useRef(null);

  async function cambiarLimpieza(aula) {
    const accion = aula.estado === 'en_limpieza' ? 'finalizar' : 'iniciar';
    setLimpiando(aula.id); setErrorLimpieza('');
    try { await solicitud(`/api/v1/aulas/${aula.id}/limpieza/${accion}`, { method: 'POST' }); await recargar(); }
    catch (fallo) { setErrorLimpieza(fallo.message); }
    finally { setLimpiando(null); }
  }

  useEffect(() => {
    let desmontado = false;
    let temporizador;
    let demora = 1000;
    function conectar() {
      if (desmontado) return;
      const token = obtenerToken();
      if (!token) { temporizador = setTimeout(conectar, 500); return; }
      const protocolo = location.protocol === 'https:' ? 'wss' : 'ws';
      const socket = new WebSocket(`${protocolo}://${location.host}/api/v1/ws/eventos`, ['bearer', token]);
      socketRef.current = socket;
      socket.onopen = () => { demora = 1000; setEstadoConexion('en línea'); recargar(); };
      socket.onmessage = () => recargar();
      socket.onerror = () => setEstadoConexion('reconectando');
      socket.onclose = () => {
        setEstadoConexion('reconectando');
        if (!desmontado) { temporizador = setTimeout(conectar, demora); demora = Math.min(demora * 2, 15000); }
      };
    }
    conectar();
    // El WebSocket informa marcaciones/alertas; el sondeo recoge cambios silenciosos de terminal.
    const sondeo = setInterval(() => recargar(), 15000);
    return () => { desmontado = true; clearTimeout(temporizador); clearInterval(sondeo); socketRef.current?.close(); };
  }, [recargar]);

  const ocupadas = aulas?.filter(aula => aula.estado === 'ocupada').length || 0;
  const terminales = aulas?.reduce((total, aula) => total + aula.terminales_total, 0) || 0;
  const conectados = aulas?.reduce((total, aula) => total + aula.terminales_en_linea, 0) || 0;
  const aulasFiltradas = aulas?.filter(aula => `${aula.nombre} ${aula.facultad} ${aula.ocupante || ''}`.toLocaleLowerCase().includes(busqueda.toLocaleLowerCase()) && (filtroEstado === 'todas' || aula.estado === filtroEstado));
  return <section aria-labelledby="titulo-dashboard">
    <div className="titulo-modulo"><div><p className="sobrelinea">MONITOREO EN TIEMPO REAL</p><h2 id="titulo-dashboard">Ocupación de aulas</h2><p className="texto-secundario">Estado y actividad de los espacios académicos.</p></div><span className={`estado-live ${estadoConexion === 'en línea' ? 'conectado' : ''}`}><i />{estadoConexion}</span></div>
    {aulas && <div className="rejilla-metricas"><article className="metrica"><span>Aulas registradas</span><strong>{aulas.length}</strong></article><article className="metrica"><span>Aulas ocupadas</span><strong>{ocupadas}</strong></article><article className="metrica"><span>Terminales en línea</span><strong>{conectados}<small> / {terminales}</small></strong></article><article className="metrica"><span>Espacios disponibles</span><strong>{aulas.filter(aula => aula.estado === 'disponible').length}</strong></article></div>}
    <section className="panel"><div className="cabecera-panel"><div><h3>Estado por aula</h3><p className="texto-secundario">La conexión se actualiza automáticamente.</p></div><button className="boton boton-secundario" onClick={recargar}>Actualizar</button></div>
      <div className="filtros-dashboard"><label>Buscar aula<input type="search" value={busqueda} onChange={evento => setBusqueda(evento.target.value)} placeholder="Nombre, facultad o docente" /></label><label>Estado<select value={filtroEstado} onChange={evento => setFiltroEstado(evento.target.value)}><option value="todas">Todos los estados</option><option value="disponible">Disponible</option><option value="ocupada">Ocupada</option><option value="en_limpieza">En limpieza</option></select></label></div>
      {errorLimpieza && <ErrorPanel mensaje={errorLimpieza} />}
      {cargando && !aulas ? <Cargando texto="Cargando ocupación…" /> : error ? <ErrorPanel mensaje={error} reintentar={recargar} /> : !aulas?.length ? <Vacio texto="Todavía no hay aulas registradas." /> : !aulasFiltradas.length ? <Vacio texto="No hay aulas que coincidan con la búsqueda." /> : <div className="rejilla-aulas">{aulasFiltradas.map(aula => <article className={`tarjeta-aula tarjeta-estado-${aula.estado}`} key={aula.id}><div className="aula-cabecera"><div><h4>{aula.nombre}</h4><p>{aula.facultad} · {aula.piso}</p></div><span className={`insignia estado-${aula.estado}`}>{aula.estado.replace('_', ' ')}</span></div><div className={`ocupacion-aula estado-${aula.estado}`}><span>Ocupante actual</span><strong>{aula.ocupante || (aula.estado === 'ocupada' ? 'Sin identificar' : 'Sin ocupante')}</strong></div><div className="datos-aula"><span>Terminales <b>{aula.terminales_en_linea}/{aula.terminales_total} en línea</b></span><span>Capacidad <b>{aula.capacidad} personas</b></span></div>{puedeGestionarLimpieza && aula.estado !== 'ocupada' && <div className="acciones-aula"><button className="boton boton-secundario" disabled={limpiando === aula.id} onClick={() => cambiarLimpieza(aula)}>{limpiando === aula.id ? 'Guardando…' : aula.estado === 'en_limpieza' ? 'Finalizar limpieza' : 'Iniciar limpieza'}</button></div>}</article>)}</div>}
    </section>
  </section>;
}
