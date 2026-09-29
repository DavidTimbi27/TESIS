/** Controles de paginación compactos y navegables por teclado. */
export function Paginacion({ pagina, siguiente, anterior, hayMas }) {
  return <nav className="paginacion" aria-label="Paginación"><button className="boton boton-secundario" onClick={anterior} disabled={pagina <= 1}>Anterior</button><span>Página {pagina}</span><button className="boton boton-secundario" onClick={siguiente} disabled={!hayMas}>Siguiente</button></nav>;
}
