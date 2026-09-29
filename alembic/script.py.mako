"""Plantilla de revisión Alembic para el esquema del gateway."""
from __future__ import annotations
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
${imports if imports else ""}

revision: str = ${repr(up_revision)}
down_revision: Union[str, None] = ${repr(down_revision)}
branch_labels: Union[str, Sequence[str], None] = ${repr(branch_labels)}
depends_on: Union[str, Sequence[str], None] = ${repr(depends_on)}


def upgrade() -> None:
    """Aplica cambios de esquema de esta revisión."""
    ${"pass" if not upgrades else upgrades}


def downgrade() -> None:
    """Revierte los cambios de esta revisión."""
    ${"pass" if not downgrades else downgrades}
