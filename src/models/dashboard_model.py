"""Read-only aggregate queries for the dashboard (Panel)."""
from src.database.query_helper import QueryHelper


class DashboardModel:

    @staticmethod
    def get_summary() -> dict:
        row = QueryHelper.fetch_one(
            """
            SELECT
              (SELECT COUNT(*) FROM production_requests WHERE status = 'SUBMITTED' AND is_active) AS pending,
              (SELECT COUNT(*) FROM supplier_receipts
                 WHERE receipt_timestamp >= NOW() - INTERVAL '7 days')                           AS receipts_7d,
              (SELECT COUNT(*) FROM supplier_receipts)                                           AS receipts_total,
              (SELECT COUNT(*) FROM materials)                                                   AS materials,
              (SELECT COUNT(*) FROM suppliers WHERE is_active)                                   AS suppliers_active,
              (SELECT COUNT(*) FROM suppliers)                                                   AS suppliers_total,
              (SELECT COUNT(*) FROM production_lines WHERE is_active)                            AS lines_active,
              (SELECT COUNT(*) FROM production_lines)                                            AS lines_total
            """
        ) or {}
        return {k: int(v or 0) for k, v in row.items()}

    @staticmethod
    def get_pending_count() -> int:
        row = QueryHelper.fetch_one(
            "SELECT COUNT(*) AS n FROM production_requests WHERE status = 'SUBMITTED' AND is_active"
        )
        return int(row["n"]) if row else 0

    @staticmethod
    def get_status_counts() -> dict[str, int]:
        rows = QueryHelper.fetch_all(
            "SELECT status, COUNT(*) AS n FROM production_requests WHERE is_active GROUP BY status"
        )
        return {r["status"]: int(r["n"]) for r in rows}

    @staticmethod
    def get_requests_per_line() -> list[dict]:
        return QueryHelper.fetch_all(
            """
            SELECT l.line_name, COUNT(p.request_id) AS n
            FROM production_lines l
            LEFT JOIN production_requests p ON p.line_id = l.line_id AND p.is_active
            GROUP BY l.line_id, l.line_name
            ORDER BY l.line_name
            """
        )

    @staticmethod
    def get_pending_requests(limit: int = 6) -> list[dict]:
        return QueryHelper.fetch_all(
            """
            SELECT p.request_id, l.line_name,
                   COALESCE(u.full_name, u.username, '—') AS requested_by,
                   TO_CHAR(p.requested_at, 'DD/MM/YYYY') AS requested_at,
                   (SELECT COUNT(*) FROM production_request_items i WHERE i.request_id = p.request_id) AS items
            FROM production_requests p
            JOIN production_lines l ON l.line_id = p.line_id
            LEFT JOIN users u ON u.user_id = p.requested_by
            WHERE p.status = 'SUBMITTED' AND p.is_active
            ORDER BY p.requested_at DESC
            LIMIT :limit
            """,
            {"limit": limit},
        )

    @staticmethod
    def get_recent_receipts(limit: int = 5) -> list[dict]:
        return QueryHelper.fetch_all(
            """
            SELECT r.receipt_id, m.material_name, m.unit_of_measure, s.supplier_name,
                   r.quantity_received,
                   r.receipt_timestamp AS received_at,
                   COALESCE(u.username, '—') AS created_by
            FROM supplier_receipts r
            JOIN materials m ON m.material_id = r.material_id
            JOIN suppliers s ON s.supplier_id = r.supplier_id
            LEFT JOIN users u ON u.user_id = r.created_by
            ORDER BY r.receipt_timestamp DESC, r.receipt_id DESC
            LIMIT :limit
            """,
            {"limit": limit},
        )
