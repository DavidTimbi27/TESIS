/** Estados comunes con anuncios accesibles para carga, error y listas vacías. */
export function Cargando({ texto = 'Cargando…' }) { return <p className="estado estado-carga" role="status" aria-live="polite">{texto}</p>; }
export function Vacio({ texto = 'No hay información para mostrar.' }) { return <p className="estado estado-vacio">{texto}</p>; }
export function ErrorPanel({ mensaje, reintentar }) { return <div className="estado estado-error" role="alert"><span>{mensaje}</span>{reintentar && <button className="boton boton-secundario" onClick={reintentar}>Reintentar</button>}</div>; }
