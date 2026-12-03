from src.models.base_model import BaseModel
from src.database.query_helper import QueryHelper, DatabaseError
from src.common.error_messages import ErrorMessages


class ProductionRequestModel(BaseModel):
    """
    Model class for managing production requests in the database.
    """

    ENTITY_NAME = "production request"

    _REQUEST_COLUMNS = """
        pr.request_id,
        pr.line_id,
        pl.line_name,
        pr.status,
        pr.requested_at,
        pr.requested_by,
        u_req.username AS requested_by_name,
        pr.approved_by,
        u_app.username AS approved_by_name,
        pr.approved_at,
        pr.is_active
    """

    _REQUEST_FROM = """
        FROM production_requests pr
        JOIN production_lines pl ON pl.line_id = pr.line_id
        JOIN users u_req ON u_req.user_id = pr.requested_by
        LEFT JOIN users u_app ON u_app.user_id = pr.approved_by
    """

    @staticmethod
    def _map_row(row: dict) -> tuple:
        return (
            row["request_id"],
            row["line_id"],
            row["line_name"],
            row["status"],
            row["requested_at"],
            row["requested_by"],
            row["requested_by_name"],
            row["approved_by"],
            row["approved_by_name"],
            row["approved_at"],
            row["is_active"],
        )

    @staticmethod
    def create_request(
        line_id: int,
        requested_by: int,
        status: str,
        items: list[dict],
    ) -> tuple[bool, str | None, int | None]:
        """
        Creates a new production request in the database.
        Args:
            line_id (int): The ID of the production line.
            requested_by (int): The ID of the user making the request.
            status (str): The status of the production request.
            items (list[dict]): A list of items to be produced, each represented as a dictionary.
        Returns:
            tuple[bool, str | None, int | None]: A tuple containing a boolean indicating success,
            an optional error message, and the ID of the created production request if successful.
        """
        try:
            QueryHelper.begin_transaction()

            result = QueryHelper.execute(
                """
                INSERT INTO production_requests(line_id, requested_by, status, requested_at, approved_by, approved_at, is_active)
                VALUES(:line_id, :requested_by, :status, NOW(), NULL, NULL, TRUE)
                RETURNING request_id
                """,
                {"line_id": line_id, "requested_by": requested_by, "status": status},
            )

            request_id = result.get("last_insert_id")
            if not request_id:
                raise DatabaseError("Failed to retrieve the new request ID.")

            for item in items:
                QueryHelper.execute(
                    """
                    INSERT INTO production_request_items(request_id, material_id, quantity, unit)
                    VALUES(:request_id, :material_id, :quantity, :unit)
                    """,
                    {
                        "request_id": request_id,
                        "material_id": item["material_id"],
                        "quantity": item["quantity"],
                        "unit": item["unit"],
                    },
                )

            QueryHelper.commit()
            return True, None, request_id

        except DatabaseError as e:
            QueryHelper.rollback()
            return False, ErrorMessages.log_and_mask_error(
                error=e,
                context="creating production request",
                user_message=ErrorMessages.SAVE_FAILED,
            ), None

        except Exception as e:
            QueryHelper.rollback()
            return False, ErrorMessages.log_and_mask_error(
                error=e,
                context="creating production request (unexpected error)",
                user_message=ErrorMessages.GENERIC_ERROR,
            ), None

    @staticmethod
    def update_status_request(
        request_id: int,
        status: str,
        approved_by: int | None = None,
    ) -> tuple[bool, str | None]:
        """
        Updates the status of an existing production request.
        Args:
            request_id (int): The ID of the production request to update.
            status (str): The new status of the production request.
            approved_by (int | None): The ID of the user approving the request, if applicable.
        Returns:
            tuple[bool, str | None]: A tuple containing a boolean indicating success and an optional error message.
        """
        def operation():
            QueryHelper.execute(
                """
                UPDATE production_requests
                SET status = :status,
                    approved_by = :approved_by,
                    approved_at = CASE
                        WHEN :approved_by IS NOT NULL THEN NOW()
                        ELSE NULL
                    END
                WHERE request_id = :request_id
                """,
                {"status": status, "approved_by": approved_by, "request_id": request_id},
            )
            return True

        result, error = BaseModel._execute_with_error_handling(
            operation=operation,
            context="updating production request status",
            default_return=False,
            entity_name=ProductionRequestModel.ENTITY_NAME,
        )
        return result, error

    @staticmethod
    def deactivate_request(request_id: int) -> tuple[bool, str | None]:
        """
        Deactivates a production request in the database.
        Args:
            request_id (int): The ID of the production request to deactivate.
        Returns:
            tuple[bool, str | None]: A tuple containing a boolean indicating success and an optional error message.
        """
        def operation():
            QueryHelper.execute(
                """
                UPDATE production_requests
                SET is_active = FALSE
                WHERE request_id = :request_id
                """,
                {"request_id": request_id},
            )
            return True

        result, error = BaseModel._execute_with_error_handling(
            operation=operation,
            context="deactivating production request",
            default_return=False,
            entity_name=ProductionRequestModel.ENTITY_NAME,
        )
        return result, error

    @staticmethod
    def get_all_requests() -> list[tuple]:
        """
        Retrieves all production requests from the database.
        Returns:
            list[tuple]: A list of tuples representing the production requests.
        """
        rows = BaseModel._fetch_all_safe(
            sql=f"""
                SELECT {ProductionRequestModel._REQUEST_COLUMNS}
                {ProductionRequestModel._REQUEST_FROM}
                ORDER BY pr.request_id DESC
                """,
            params=None,
            context="retrieving all production requests",
        )
        return [ProductionRequestModel._map_row(row) for row in rows]

    @staticmethod
    def get_request_by_id(request_id: int) -> list[tuple]:
        """
        Retrieves a production request by its ID.
        Args:
            request_id (int): The ID of the production request to retrieve.
        Returns:
            list[tuple]: A list containing the production request tuple if found, empty list otherwise.
        """
        row = BaseModel._fetch_one_safe(
            sql=f"""
                SELECT {ProductionRequestModel._REQUEST_COLUMNS}
                {ProductionRequestModel._REQUEST_FROM}
                WHERE pr.request_id = :request_id
                """,
            params={"request_id": request_id},
            context=f"retrieving production request by ID {request_id}",
        )
        return [ProductionRequestModel._map_row(row)] if row else []

    # ── Queries used by the production requests screen ─────────────────────

    @staticmethod
    def list_requests(status: str | None = None, line_id: int | None = None,
                      search: str | None = None) -> list[dict]:
        """Active requests with line, requester/resolver names and item count."""
        where = ["pr.is_active"]
        params: dict = {}
        if status:
            where.append("pr.status = :status")
            params["status"] = status
        if line_id:
            where.append("pr.line_id = :line_id")
            params["line_id"] = line_id
        if search:
            where.append(
                "(CAST(pr.request_id AS TEXT) LIKE :search OR pl.line_name ILIKE :search"
                " OR u_req.full_name ILIKE :search OR u_req.username ILIKE :search)"
            )
            params["search"] = f"%{search.strip().upper().removeprefix('SP-')}%"
        return BaseModel._fetch_all_safe(
            sql=f"""
                SELECT pr.request_id, pr.line_id, pl.line_name, pl.is_active AS line_active,
                       pr.status, pr.requested_at, pr.requested_by,
                       COALESCE(u_req.full_name, u_req.username) AS requested_by_name,
                       pr.approved_by,
                       COALESCE(u_app.full_name, u_app.username) AS approved_by_name,
                       pr.approved_at,
                       (SELECT COUNT(*) FROM production_request_items i
                         WHERE i.request_id = pr.request_id) AS item_count
                FROM production_requests pr
                JOIN production_lines pl ON pl.line_id = pr.line_id
                LEFT JOIN users u_req ON u_req.user_id = pr.requested_by
                LEFT JOIN users u_app ON u_app.user_id = pr.approved_by
                WHERE {' AND '.join(where)}
                ORDER BY pr.requested_at DESC, pr.request_id DESC
                """,
            params=params or None,
            context="listing production requests",
        ) or []

    @staticmethod
    def get_status_counts() -> dict[str, int]:
        rows = BaseModel._fetch_all_safe(
            sql="SELECT status, COUNT(*) AS n FROM production_requests WHERE is_active GROUP BY status",
            params=None,
            context="counting production requests by status",
        ) or []
        return {r["status"]: int(r["n"]) for r in rows}

    @staticmethod
    def get_items(request_id: int) -> list[dict]:
        return BaseModel._fetch_all_safe(
            sql="""
                SELECT i.item_id, i.material_id, m.material_name, i.quantity, i.unit, m.stock_quantity
                FROM production_request_items i
                JOIN materials m ON m.material_id = i.material_id
                WHERE i.request_id = :request_id
                ORDER BY i.item_id
                """,
            params={"request_id": request_id},
            context=f"retrieving items of production request {request_id}",
        ) or []

    @staticmethod
    def get_lines(active_only: bool = True) -> list[dict]:
        sql = "SELECT line_id, line_name, is_active FROM production_lines"
        if active_only:
            sql += " WHERE is_active"
        return BaseModel._fetch_all_safe(
            sql=sql + " ORDER BY line_name", params=None, context="retrieving production lines"
        ) or []

    @staticmethod
    def update_draft(request_id: int, line_id: int, items: list[dict]) -> tuple[bool, str | None]:
        """Replace line and items of a request that is still a DRAFT."""
        try:
            QueryHelper.begin_transaction()
            result = QueryHelper.execute(
                """
                UPDATE production_requests SET line_id = :line_id
                WHERE request_id = :request_id AND status = 'DRAFT' AND is_active
                """,
                {"line_id": line_id, "request_id": request_id},
            )
            if result.get("rows_affected", 0) != 1:
                raise DatabaseError("Request is no longer an editable draft.")
            QueryHelper.execute(
                "DELETE FROM production_request_items WHERE request_id = :request_id",
                {"request_id": request_id},
            )
            for item in items:
                QueryHelper.execute(
                    """
                    INSERT INTO production_request_items(request_id, material_id, quantity, unit)
                    VALUES(:request_id, :material_id, :quantity, :unit)
                    """,
                    {"request_id": request_id, "material_id": item["material_id"],
                     "quantity": item["quantity"], "unit": item["unit"]},
                )
            QueryHelper.commit()
            return True, None
        except Exception as e:
            QueryHelper.rollback()
            return False, ErrorMessages.log_and_mask_error(
                error=e, context=f"updating draft production request {request_id}",
                user_message=ErrorMessages.SAVE_FAILED,
            )

    # Allowed transitions: new status -> required current status
    _TRANSITIONS = {
        "SUBMITTED": "DRAFT",
        "CANCELLED": "DRAFT",
        "APPROVED": "SUBMITTED",
        "REJECTED": "SUBMITTED",
    }

    @staticmethod
    def change_status(request_id: int, new_status: str, resolved_by: int | None = None) -> tuple[bool, str | None]:
        """
        Move a request through its workflow. The UPDATE only applies when the
        request is in the expected previous status, so stale screens can't
        approve something that was already resolved.
        """
        expected = ProductionRequestModel._TRANSITIONS.get(new_status)
        if expected is None:
            return False, ErrorMessages.VALIDATION_ERROR

        def operation():
            if new_status in ("APPROVED", "REJECTED"):
                sql = """
                    UPDATE production_requests
                    SET status = :status, approved_by = :resolved_by, approved_at = NOW()
                    WHERE request_id = :request_id AND status = :expected AND is_active
                    """
                params = {"status": new_status, "resolved_by": resolved_by,
                          "request_id": request_id, "expected": expected}
            else:
                sql = """
                    UPDATE production_requests SET status = :status
                    WHERE request_id = :request_id AND status = :expected AND is_active
                    """
                params = {"status": new_status, "request_id": request_id, "expected": expected}
            result = QueryHelper.execute(sql, params)
            if result.get("rows_affected", 0) != 1:
                raise DatabaseError(f"Request {request_id} is not in status {expected}.")
            return True

        return BaseModel._execute_with_error_handling(
            operation=operation,
            context=f"changing production request {request_id} to {new_status}",
            default_return=False,
            entity_name=ProductionRequestModel.ENTITY_NAME,
        )

    # ── Stock consumption on approval ─────────────────────────────────────

    @staticmethod
    def get_stock_shortages(request_id: int) -> list[dict]:
        """Items whose requested quantity exceeds the material's current stock."""
        return BaseModel._fetch_all_safe(
            sql="""
                SELECT m.material_name, m.unit_of_measure, m.stock_quantity, SUM(i.quantity) AS requested
                FROM production_request_items i
                JOIN materials m ON m.material_id = i.material_id
                WHERE i.request_id = :request_id
                GROUP BY m.material_id, m.material_name, m.unit_of_measure, m.stock_quantity
                HAVING SUM(i.quantity) > m.stock_quantity
                ORDER BY m.material_name
                """,
            params={"request_id": request_id},
            context=f"checking stock for production request {request_id}",
        ) or []

    @staticmethod
    def approve_request(request_id: int, approved_by: int) -> tuple[bool, str | None, list[dict]]:
        """
        Approve a SUBMITTED request and deduct its items from material stock,
        atomically. Materials are locked (FOR UPDATE) so two approvals can't
        consume the same stock. Returns (ok, error, shortages).
        """
        try:
            QueryHelper.begin_transaction()
            QueryHelper.fetch_all(
                """
                SELECT m.material_id FROM materials m
                WHERE m.material_id IN (SELECT material_id FROM production_request_items WHERE request_id = :request_id)
                FOR UPDATE
                """,
                {"request_id": request_id},
            )
            shortages = ProductionRequestModel.get_stock_shortages(request_id)
            if shortages:
                QueryHelper.rollback()
                return False, None, shortages

            result = QueryHelper.execute(
                """
                UPDATE production_requests
                SET status = 'APPROVED', approved_by = :approved_by, approved_at = NOW()
                WHERE request_id = :request_id AND status = 'SUBMITTED' AND is_active
                """,
                {"approved_by": approved_by, "request_id": request_id},
            )
            if result.get("rows_affected", 0) != 1:
                raise DatabaseError(f"Request {request_id} is not in status SUBMITTED.")

            QueryHelper.execute(
                """
                UPDATE materials m
                SET stock_quantity = m.stock_quantity - x.qty
                FROM (SELECT material_id, SUM(quantity) AS qty
                      FROM production_request_items WHERE request_id = :request_id
                      GROUP BY material_id) x
                WHERE m.material_id = x.material_id
                """,
                {"request_id": request_id},
            )
            QueryHelper.commit()
            return True, None, []
        except Exception as e:
            QueryHelper.rollback()
            return False, ErrorMessages.log_and_mask_error(
                error=e, context=f"approving production request {request_id}",
                user_message=ErrorMessages.UPDATE_FAILED,
            ), []

    @staticmethod
    def get_material_stock(material_id: int) -> float | None:
        row = BaseModel._fetch_one_safe(
            sql="SELECT stock_quantity FROM materials WHERE material_id = :material_id",
            params={"material_id": material_id},
            context=f"reading stock of material {material_id}",
        )
        return float(row["stock_quantity"]) if row else None
