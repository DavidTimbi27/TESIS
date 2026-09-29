import { useCallback, useState } from 'react';
import { solicitud } from '../api/http';
import { useAuth } from '../auth/AuthContext';
import { Cargando, ErrorPanel, Vacio } from '../components/Estados';
import { useCarga } from '../hooks/useCarga';

/** Catálogo de terminales y alta de equipos con asociación a aula. */
export function Terminales() {
  const { usuario } = useAuth();
  const puedeCrear = usuario?.rol === 'admin';
  const [mensaje, setMensaje] = useState('');
  const cargar = useCallback(() => Promise.all([solicitud('/api/v1/terminales'), solicitud('/api/v1/aulas')]).then(([terminales, aulas]) => ({ terminales, aulas })), []);
  const { datos, cargando, error, recargar } = useCarga(cargar);
  async function crear(evento) {
    evento.preventDefault(); setMensaje('');
    const valores = Object.fromEntries(new FormData(evento.currentTarget));
    const cuerpo = { ...valores, puerto: Number(valores.puerto), aula_id: valores.aula_id ? Number(valores.aula_id) : null };
    try { await solicitud('/api/v1/terminales', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(cuerpo) }); evento.currentTarget.reset(); await recargar(); }
    catch (fallo) { setMensaje(fallo.message); }
  }
  const nombreAula = id => datos?.aulas.find(a => a.id === id)?.nombre || 'Sin aula';
  return <section aria-labelledby="titulo-terminales"><div className="titulo-modulo"><div><p className="sobrelinea">DISPOSITIVOS</p><h2 id="titulo-terminales">Terminales</h2><p className="texto-secundario">Estado de conexión y ubicación de los lectores biométricos.</p></div></div>
    {puedeCrear && <form className="panel formulario-grid" onSubmit={crear}><h3 className="ancho-completo">Agregar terminal</h3><label>Nombre<input name="nombre" required minLength="2" /></label><label>Dirección IP<input name="ip" required /></label><label>Puerto<input name="puerto" type="number" min="1" max="65535" defaultValue="4370" /></label><label>Aula<select name="aula_id"><option value="">Sin asignar</option>{datos?.aulas.map(a => <option key={a.id} value={a.id}>{a.nombre}</option>)}</select></label><label>Modo<select name="modo"><option value="simulado">Simulado</option><option value="real">Real</option></select></label>{mensaje && <p className="mensaje-error" role="alert">{mensaje}</p>}<button className="boton boton-principal">Guardar terminal</button></form>}
    <section className="panel">{cargando ? <Cargando /> : error ? <ErrorPanel mensaje={error} reintentar={recargar} /> : !datos?.terminales.length ? <Vacio texto="No hay terminales configurados." /> : <div className="envoltura-tabla"><table><caption>Terminales biométricos</caption><thead><tr><th>Terminal</th><th>Ubicación</th><th>Dirección</th><th>Modo</th><th>Estado</th><th>Última conexión</th></tr></thead><tbody>{datos.terminales.map(t => <tr key={t.id}><td>{t.nombre}</td><td>{nombreAula(t.aula_id)}</td><td>{t.ip}:{t.puerto}</td><td>{t.modo}</td><td><span className={`insignia estado-${t.estado === 'conectado' ? 'disponible' : 'alerta'}`}>{t.estado}</span></td><td>{t.ultima_conexion ? new Date(t.ultima_conexion).toLocaleString('es-EC') : 'Sin conexión registrada'}</td></tr>)}</tbody></table></div>}</section>
  </section>;
}
