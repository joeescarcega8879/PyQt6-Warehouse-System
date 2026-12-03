"""QueryHelper.execute must only call lastInsertId() after INSERT statements."""
from unittest.mock import MagicMock, patch

from src.database.query_helper import QueryHelper


def _fake_query():
    q = MagicMock()
    q.exec.return_value = True
    q.numRowsAffected.return_value = 1
    q.lastInsertId.return_value = 7
    return q


def test_insert_returns_last_insert_id():
    q = _fake_query()
    with patch.object(QueryHelper, "_prepare_query", return_value=q):
        result = QueryHelper.execute("INSERT INTO t(a) VALUES(:a)", {"a": 1})
    assert result["last_insert_id"] == 7
    q.lastInsertId.assert_called_once()


def test_update_does_not_call_last_insert_id():
    # On QPSQL lastInsertId() runs an extra query that breaks the next
    # prepared statement inside a transaction.
    q = _fake_query()
    with patch.object(QueryHelper, "_prepare_query", return_value=q):
        result = QueryHelper.execute("  UPDATE t SET a = :a", {"a": 1})
    assert result["last_insert_id"] is None
    assert result["rows_affected"] == 1
    q.lastInsertId.assert_not_called()
