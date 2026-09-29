"""Crea modelos del dominio académico, dispositivos y cuentas de acceso."""
from alembic import op
from gateway.base_datos import Base
import models  # noqa: F401 - importa metadatos completos.

revision = "0001_esquema_inicial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Crea las tablas e índices declarados en el modelo inicial."""
    Base.metadata.create_all(bind=op.get_bind())
    op.bulk_insert(
        models.Rol.__table__,
        [
            {"nombre": "admin", "descripcion": "Administración total"},
            {"nombre": "operador", "descripcion": "Operación de terminales y horarios"},
            {"nombre": "consulta", "descripcion": "Consulta de datos y reportes"},
        ],
    )


def downgrade() -> None:
    """Elimina el esquema inicial completo de esta aplicación."""
    Base.metadata.drop_all(bind=op.get_bind())
