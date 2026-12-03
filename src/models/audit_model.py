from src.models.base_model import BaseModel
from src.database.query_helper import QueryHelper


class AuditModel(BaseModel):
    """
    Model for handling audit logs in the database.
    Handles secure error logging and provides generic error messages to users.
    """

    @staticmethod
    def insert_log(user_id: int, action: str, success: bool, entity: str | None = None, entity_id: int | None = None, meta: dict | None = None) -> tuple[bool, str | None]:
        """
        Inserts a new audit log entry into the database.
        
        Args:
            user_id (int): The ID of the user performing the action.
            action (str): The action performed by the user.
            success (bool): Whether the action was successful.
            entity (str | None): The type of entity affected by the action (optional).
            entity_id (int | None): The ID of the entity affected by the action (optional).
            meta (dict | None): Additional metadata related to the action (optional).
        
        Returns:
            tuple[bool, str | None]: (success, error_message)
                - success: True if the log entry was added successfully, False otherwise.
                - error_message: None if successful, generic error message if failed.
        """
        meta_json = QueryHelper._to_json_(meta) if meta is not None else None

        ok, error, _ = BaseModel._execute_insert(
            sql="""
                INSERT INTO audit_log (user_id, action, success, entity, entity_id, meta)
                VALUES (:user_id, :action, :success, :entity, :entity_id, :meta)
                """,
            params={
                "user_id": user_id,
                "action": action,
                "success": success,
                "entity": entity,
                "entity_id": entity_id,
                "meta": meta_json,
            },
            entity_name="audit log",
            context=f"inserting audit log for user {user_id}, action: {action}",
        )
        return ok, error

    # ── Queries used by the audit screen ──────────────────────────────────

    @staticmethod
    def list_logs(user_id: int | None = None, entity: str | None = None, success: bool | None = None,
                  days: int | None = 7, limit: int = 500) -> list[dict]:
        where = ["TRUE"]
        params: dict = {"limit": limit}
        if user_id:
            where.append("a.user_id = :user_id")
            params["user_id"] = user_id
        if entity:
            where.append("a.entity = :entity")
            params["entity"] = entity
        if success is not None:
            where.append("a.success = :success")
            params["success"] = success
        if days:
            where.append("a.created_at >= NOW() - make_interval(days => :days)")
            params["days"] = int(days)
        return BaseModel._fetch_all_safe(
            sql=f"""
                SELECT a.audit_id, a.user_id, COALESCE(u.username, '#' || a.user_id) AS username,
                       a.action, COALESCE(a.entity, '') AS entity, a.entity_id, a.success,
                       COALESCE(a.meta::text, '') AS meta, a.created_at
                FROM audit_log a
                LEFT JOIN users u ON u.user_id = a.user_id
                WHERE {' AND '.join(where)}
                ORDER BY a.created_at DESC, a.audit_id DESC
                LIMIT :limit
                """,
            params=params,
            context="listing audit logs",
        ) or []

    @staticmethod
    def get_entities() -> list[str]:
        rows = BaseModel._fetch_all_safe(
            sql="SELECT DISTINCT entity FROM audit_log WHERE entity IS NOT NULL ORDER BY entity",
            params=None, context="listing audit entities",
        ) or []
        return [r["entity"] for r in rows]

    @staticmethod
    def get_users() -> list[dict]:
        return BaseModel._fetch_all_safe(
            sql="SELECT user_id, username FROM users ORDER BY username", params=None,
            context="listing users for audit filter",
        ) or []

    @staticmethod
    def get_today_summary() -> dict:
        row = BaseModel._fetch_one_safe(
            sql="""
                SELECT COUNT(*) AS total, COUNT(*) FILTER (WHERE NOT success) AS failed
                FROM audit_log WHERE created_at >= CURRENT_DATE
                """,
            params=None, context="audit summary for today",
        ) or {}
        return {"total": int(row.get("total") or 0), "failed": int(row.get("failed") or 0)}

    @staticmethod
    def get_recent_login_attempts(limit: int = 6) -> list[dict]:
        return BaseModel._fetch_all_safe(
            sql="""
                SELECT la.username, la.success, la.attempt_time,
                       (u.user_id IS NOT NULL) AS known_user, COALESCE(u.is_active, FALSE) AS user_active
                FROM login_attempts la
                LEFT JOIN users u ON u.username = la.username
                ORDER BY la.attempt_time DESC
                LIMIT :limit
                """,
            params={"limit": limit}, context="recent login attempts",
        ) or []
