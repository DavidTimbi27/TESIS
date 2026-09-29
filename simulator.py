from __future__ import annotations
import time
import json
import logging
from typing import Dict, Any

from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.testclient import TestClient

import models
from auth import generate_jwt, decode_jwt
from hardware_mock import ZKTecoMock

logging.basicConfig(level=logging.INFO, format="%(message)s")
log = logging.getLogger("simulator")

security = HTTPBearer()


def pretty_print(title: str, payload: Any) -> None:
    border = "=" * 60
    log.info(f"\n{border}\n{title}\n{border}")
    if isinstance(payload, (dict, list)):
        log.info(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        log.info(str(payload))


def main() -> None:
    # Preparar DB
    models.create_tables()
    session = models.SessionLocal()

    # Poblar usuarios y aula (no duplicar si ya existen)
    def get_or_create_usuario(uid: int, nombre: str, rol: models.RoleEnum, pin: str) -> models.Usuario:
        u = session.get(models.Usuario, uid)
        if not u:
            u = models.Usuario(id=uid, nombre=nombre, rol=rol, pin_biometrico=pin)
            session.add(u)
            session.commit()
        return u

    def get_or_create_aula(aid: int, nombre: str) -> models.Aula:
        a = session.get(models.Aula, aid)
        if not a:
            a = models.Aula(id=aid, nombre=nombre, estado=models.AulaState.DISPONIBLE)
            session.add(a)
            session.commit()
        return a

    admin = get_or_create_usuario(1, "Ing. Carlos Méndez", models.RoleEnum.ADMIN, "001")
    docente = get_or_create_usuario(1045, "Dr. Roberto Vintimilla", models.RoleEnum.DOCENTE, "1045")
    limpieza = get_or_create_usuario(3002, "Sra. Rosa Guamán", models.RoleEnum.LIMPIEZA, "3002")
    aula = get_or_create_aula(101, "Aula 101")

    # FastAPI app (simulación de endpoint protegido)
    app = FastAPI()

    def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)) -> models.Usuario:
        token = credentials.credentials
        try:
            payload = decode_jwt(token)
        except Exception as e:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(e))
        user_id = int(payload.get("sub"))
        usr = session.get(models.Usuario, user_id)
        if not usr:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Usuario no encontrado")
        return usr

    @app.post("/aulas/{aula_id}/start_cleaning")
    def start_cleaning(aula_id: int, user: models.Usuario = Depends(get_current_user)):
        if user.rol != models.RoleEnum.LIMPIEZA:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Rol no autorizado")
        aula = session.get(models.Aula, aula_id)
        if not aula:
            raise HTTPException(status_code=404, detail="Aula no encontrada")
        aula.estado = models.AulaState.EN_LIMPIEZA
        aula.ocupante_actual_id = None
        session.add(aula)
        session.commit()
        return {"aula": aula.nombre, "estado": aula.estado.value}

    @app.get("/usuarios")
    def list_usuarios():
        usrs = session.query(models.Usuario).all()
        return [{"id": u.id, "nombre": u.nombre, "rol": u.rol.value, "pin_biometrico": u.pin_biometrico} for u in usrs]

    @app.get("/aulas")
    def list_aulas():
        aulas = session.query(models.Aula).all()
        return [
            {"id": a.id, "nombre": a.nombre, "estado": a.estado.value, "ocupante_actual_id": a.ocupante_actual_id}
            for a in aulas
        ]

    @app.get("/marcaciones")
    def list_marcaciones():
        logs = session.query(models.MarcacionesLog).all()
        return [
            {
                "id": registro.id,
                "usuario_id": registro.usuario_id,
                "aula_id": registro.aula_id,
                "tipo_evento": registro.tipo_evento,
                "timestamp": registro.timestamp.isoformat(),
            }
            for registro in logs
        ]

    client = TestClient(app)

    # Handler que responde a eventos del mock hardware
    def hardware_event_handler(payload: Dict[str, Any]) -> None:
        pin = str(payload.get("pin"))
        tipo = str(payload.get("tipo"))
        usr = session.query(models.Usuario).filter_by(pin_biometrico=pin).first()
        timestamp = int(time.time())
        if not usr:
            pretty_print("ALERTA: intentos de acceso no registrado", {"pin": pin, "tipo": tipo, "timestamp": timestamp})
            return
        # Registrar marcación
        log_entry = models.MarcacionesLog(usuario_id=usr.id, aula_id=101, tipo_evento=tipo)
        session.add(log_entry)
        # Lógica simple de ocupación
        aula_local = session.get(models.Aula, 101)
        if tipo.upper() == "ENTRADA":
            aula_local.ocupante_actual_id = usr.id
            aula_local.estado = models.AulaState.OCUPADA
            session.add(aula_local)
            session.commit()
            payload_fw = {
                "evento": "entrada",
                "usuario": usr.nombre,
                "aula": aula_local.nombre,
                "estado": aula_local.estado.value,
            }
            pretty_print("Evento -> Frontend (socket/rest)", payload_fw)
        elif tipo.upper() == "SALIDA":
            # Si sale el ocupante, liberar
            if aula_local.ocupante_actual_id == usr.id:
                aula_local.ocupante_actual_id = None
                aula_local.estado = models.AulaState.DISPONIBLE
                session.add(aula_local)
            session.commit()
            # Imprimir log de BD
            session.commit()
            rows = session.query(models.MarcacionesLog).all()
            pretty_print(
                "Registro de Marcaciones (DB)",
                [
                    {
                        "id": r.id,
                        "usuario_id": r.usuario_id,
                        "aula_id": r.aula_id,
                        "tipo": r.tipo_evento,
                        "timestamp": r.timestamp.isoformat(),
                    }
                    for r in rows
                ],
            )

    # Iniciar mock hardware
    zk = ZKTecoMock(event_handler=hardware_event_handler)

    try:
        # Timeline
        pretty_print(
            "SETUP: Población inicial",
            {
                "usuarios": [admin.nombre, docente.nombre, limpieza.nombre],
                "aula": aula.nombre,
                "estado_inicial": aula.estado.value,
            },
        )

        time.sleep(1)

        # Evento 1: Rosa inicia sesión y obtiene token
        token_rosa = generate_jwt(user_id=3002, role="LIMPIEZA")
        pretty_print("Evento 1: Token de Rosa (Limpieza)", {"token": token_rosa})

        time.sleep(1)

        # Evento 2: Dr. Roberto marca entrada (se inyecta evento al mock)
        pretty_print("Evento 2: Roberto pone su huella (ENTRADA)", {"pin": "1045"})
        zk.inyectar_marcacion("1045", "ENTRADA")
        time.sleep(1.2)

        # Evento 3: Roberto marca salida
        pretty_print("Evento 3: Roberto marca SALIDA", {"pin": "1045"})
        zk.inyectar_marcacion("1045", "SALIDA")
        time.sleep(1)

        # Evento 4: Rosa usa su token para iniciar limpieza via HTTP simulado
        pretty_print("Evento 4: Rosa inicia limpieza (petición HTTP simulada)", {"aula": 101})
        resp = client.post("/aulas/101/start_cleaning", headers={"Authorization": f"Bearer {token_rosa}"})
        pretty_print("Respuesta endpoint start_cleaning", {"status_code": resp.status_code, "json": resp.json()})

        time.sleep(1)

        # Evento 5: Usuario no registrado intenta marcar
        pretty_print("Evento 5: Usuario no registrado intenta marcar", {"pin": "9999"})
        zk.inyectar_marcacion("9999", "ENTRADA")

        time.sleep(1)
    finally:
        zk.stop()
        session.close()


if __name__ == "__main__":
    main()
