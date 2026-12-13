"""Offline tests: SQL safety + the self-correction loop with a scripted fake LLM."""
import pytest
from langchain_core.language_models.fake_chat_models import FakeListChatModel
from langchain_core.runnables import RunnableLambda

from app import db
from app.graph import Insight, SQLQuery, build_graph
from app.seed_db import seed


@pytest.fixture(scope="module")
def db_path(tmp_path_factory):
    path = str(tmp_path_factory.mktemp("db") / "test.db")
    seed(path, n_customers=20, n_orders=100)
    return path


@pytest.mark.parametrize("sql", [
    "DROP TABLE customers",
    "SELECT 1; DELETE FROM orders",
    "UPDATE products SET price = 0",
    "PRAGMA table_info(orders)",
])
def test_dangerous_sql_is_blocked(sql):
    ok, _ = db.validate_sql(sql)
    assert not ok


def test_valid_select_passes_and_strips_markdown():
    ok, clean = db.validate_sql("```sql\nSELECT * FROM orders; -- comment\n```")
    assert ok and clean == "SELECT * FROM orders"


def test_readonly_connection_refuses_writes(db_path):
    with pytest.raises(Exception):
        db._connect_readonly(db_path).execute("DELETE FROM orders")


class ScriptedLLM(FakeListChatModel):
    outputs: list = []

    def with_structured_output(self, schema, **kwargs):
        return RunnableLambda(lambda _: self.outputs.pop(0))


def test_agent_self_corrects_a_bad_query(db_path):
    llm = ScriptedLLM(responses=["unused"])
    llm.outputs = [
        SQLQuery(reasoning="first try", sql="SELECT country, COUNT(*) AS n FROM customer GROUP BY country"),  # typo
        SQLQuery(reasoning="fixed", sql="SELECT country, COUNT(*) AS n FROM customers GROUP BY country ORDER BY n DESC"),
        Insight(answer="Customers by country.", chart_type="bar", x="country", y="n"),
    ]
    out = build_graph(llm=llm, db_path=db_path).invoke({"question": "Customers per country?"})
    assert out["attempts"] == 2
    assert out["row_count"] > 0
    assert out["chart"] == {"type": "bar", "x": "country", "y": "n"}
