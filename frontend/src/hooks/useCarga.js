import { useCallback, useEffect, useRef, useState } from 'react';

/** Encapsula carga, actualización, error y cancelación lógica de una consulta. */
export function useCarga(cargar, dependencias = []) {
  const [datos, setDatos] = useState(null);
  const [cargando, setCargando] = useState(true);
  const [error, setError] = useState('');
  const idActual = useRef(0);
  const recargar = useCallback(async () => {
    const id = ++idActual.current;
    setCargando(true); setError('');
    try { const respuesta = await cargar(); if (id === idActual.current) setDatos(respuesta); }
    catch (fallo) { if (id === idActual.current) setError(fallo.message || 'No se pudo cargar la información.'); }
    finally { if (id === idActual.current) setCargando(false); }
  // La lista se expande intencionalmente: el llamador define dependencias de carga.
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, dependencias);
  useEffect(() => { recargar(); }, [recargar]);
  return { datos, cargando, error, recargar, establecerDatos: setDatos };
}
