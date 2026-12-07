from sqlalchemy.orm import Session
from gateway.base_datos import SessionLocal
import models
import auth
import inspect

# Buscar la función de hash dentro del módulo auth.py
hash_func = None
for name, obj in inspect.getmembers(auth):
    if inspect.isfunction(obj) and ('hash' in name or 'password' in name or 'verificar' in name):
        if 'hash' in name:
            hash_func = obj
            break

print(f"Función de encriptación detectada: {hash_func.__name__ if hash_func else 'Ninguna (se guardará sin hash)'}")

# Credenciales de desarrollo
credenciales = [
    {"nombre": "admin_demo", "rol": models.RolSistema.ADMIN, "pass": "c956aaad12d7051f6848f7b2e7db73f29e1e020e6ae76260"},
    {"nombre": "limpieza_demo", "rol": models.RolSistema.LIMPIEZA if hasattr(models.RolSistema, 'LIMPIEZA') else models.RolSistema.OPERADOR, "pass": "f9309a298fc1e0c13a9e7bf8d320a8865f57b7563ed23e8e"},
    {"nombre": "docente_demo", "rol": models.RolSistema.DOCENTE if hasattr(models.RolSistema, 'DOCENTE') else models.RolSistema.CONSULTA, "pass": "f7b431be0bf5b5ea2dea3c036f24b23e8d4f30971f2ce23d"}
]

db: Session = SessionLocal()

try:
    for c in credenciales:
        usuario = db.query(models.Usuario).filter(models.Usuario.nombre == c["nombre"]).first()
        val_pin = hash_func(c["pass"]) if hash_func else c["pass"]
        
        if usuario:
            usuario.pin_biometrico = val_pin
            usuario.rol = c["rol"]
            print(f"✓ Usuario '{c['nombre']}' actualizado.")
        else:
            nuevo_u = models.Usuario(
                nombre=c["nombre"],
                rol=c["rol"],
                pin_biometrico=val_pin
            )
            db.add(nuevo_u)
            print(f"✓ Usuario '{c['nombre']}' creado.")
    
    db.commit()
    print("\nContraseñas generadas correctamente en la base de datos.")
except Exception as e:
    db.rollback()
    print(f"Error al procesar usuarios: {e}")
finally:
    db.close()
