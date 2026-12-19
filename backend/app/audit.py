from sqlalchemy.orm import Session

from .models import AuditLog, User


def audit(db: Session, user: User | None, entity: str, entity_id: int, action: str,
          old: dict | None = None, new: dict | None = None):
    db.add(AuditLog(entity=entity, entity_id=entity_id, action=action,
                    user_id=user.id if user else None, old=old, new=new))
