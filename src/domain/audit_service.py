import logging

from src.domain.audit_definitions import AuditDefinition

logger = logging.getLogger(__name__)


class AuditService:
    """La auditoría la registra el servidor en cada operación (tabla almacen.audit_log), con el
    usuario de la sesión: la app ya no escribe en ella. Se conserva la llamada para no tocar los
    presenters; solo deja rastro en el log local."""

    @staticmethod
    def log_action(user_id, action: AuditDefinition, success: bool, entity: str | None = None,
                   entity_id: int | None = None, meta: dict | None = None) -> bool:
        logger.debug("auditoría (servidor): %s user=%s ok=%s %s/%s", action, user_id, success, entity, entity_id)
        return True
