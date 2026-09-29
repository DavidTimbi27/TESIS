import { useCallback } from 'react';
import { solicitud } from '../api/http';
import { Cargando, ErrorPanel } from '../components/Estados';
import { useCarga } from '../hooks/useCarga';

/** Resumen actual de espacios con los reportes institucionales de marcaciones. */
export function Reportes() {
  const cargar = useCallback(() => solicitud('/api/v1/ocupacion'), []);
  const { datos, cargando, error, recargar } = useCarga(cargar);
  async function exportar(formato) {
    try { const respuesta = await solicitud(`/api/v1/reportes/marcaciones.${formato}`); const enlace = document.createElement('a'); enlace.href = URL.createObjectURL(await respuesta.blob()); enlace.download = `marcaciones.${formato}`; enlace.click(); URL.revokeObjectURL(enlace.href); }
    catch (fallo) { window.alert(fallo.message); }
  }
  return <section aria-labelledby="titulo-reportes"><div className="titulo-modulo"><div><p className="sobrelinea">INFORMES</p><h2 id="titulo-reportes">Reportes</h2><p className="texto-secundario">Resumen operativo de espacios y exportación de marcaciones.</p></div></div>
    <section className="panel"><div className="cabecera-panel"><div><h3>Resumen de aulas</h3><p className="texto-secundario">Datos vigentes de la API.</p></div><button className="boton boton-secundario" onClick={recargar}>Actualizar</button></div>{cargando ? <Cargando /> : error ? <ErrorPanel mensaje={error} reintentar={recargar} /> : <div className="rejilla-metricas metricas-reporte"><article className="metrica"><span>Aulas listas para uso</span><strong>{datos.filter(a => a.estado === 'disponible').length}</strong></article><article className="metrica"><span>Clases en curso</span><strong>{datos.filter(a => a.estado === 'ocupada').length}</strong></article><article className="metrica"><span>Procesos de limpieza</span><strong>{datos.filter(a => a.estado === 'en_limpieza').length}</strong></article></div>}</section>
    <section className="panel"><div className="cabecera-panel"><div><h3>Marcaciones biométricas</h3><p className="texto-secundario">Descarga un archivo CSV o un informe PDF.</p></div><div className="grupo-botones"><button className="boton boton-secundario" onClick={() => exportar('csv')}>Descargar CSV</button><button className="boton boton-principal" onClick={() => exportar('pdf')}>Descargar PDF</button></div></div></section>
  </section>;
}
