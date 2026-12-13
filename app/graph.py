"""Text-to-SQL analyst agent with a self-correction loop.

    START -> load_schema -> generate_sql -> execute --ok--> analyze -> END
                                ^             |
                                └──error──────┘ (up to MAX_ATTEMPTS, then explain_failure)
"""
from __future__ import annotations

from typing import Literal, Optional, TypedDict

from langchain_core.prompts import ChatPromptTemplate
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field

from app import config, db


class SQLState(TypedDict, total=False):
    question: str
    schema: str
    sql: str
    error: str
    attempts: int
    columns: list[str]
    rows: list[dict]
    row_count: int
    answer: str
    chart: Optional[dict]


class SQLQuery(BaseModel):
    reasoning: str = Field(description="Brief plan: which tables, joins, filters and aggregations")
    sql: str = Field(description="A single SQLite SELECT query")


class Insight(BaseModel):
    answer: str = Field(description="Direct answer to the question in 1-4 sentences with key numbers, "
                                    "then 1-2 business insights if relevant")
    chart_type: Literal["bar", "line", "none"] = Field(description="line for time series, bar for category comparisons, none otherwise")
    x: Optional[str] = Field(default=None, description="Column for the x-axis")
    y: Optional[str] = Field(default=None, description="Numeric column for the y-axis")


SQL_PROMPT = ChatPromptTemplate.from_messages([
    ("system",
     "You are an expert data analyst who writes SQLite queries.\n"
     "Rules:\n- Use only tables/columns in the schema.\n- Read-only: a single SELECT (CTEs allowed).\n"
     "- Revenue = SUM(order_items.quantity * order_items.unit_price); exclude cancelled orders unless asked.\n"
     "- Use strftime('%Y-%m', order_date) for monthly grouping.\n"
     "- Give columns readable aliases and round money to 2 decimals.\n"
     "- Add ORDER BY for rankings; LIMIT 20 for top-N style questions.\n\nSchema:\n{schema}"),
    ("human", "Question: {question}{error_block}"),
])

ANALYZE_PROMPT = ChatPromptTemplate.from_messages([
    ("system", "You are a senior business analyst. Answer the user's question from the query result. "
               "Never invent numbers that are not in the result."),
    ("human", "Question: {question}\nSQL:\n{sql}\n\nResult ({row_count} rows, first 50 shown, CSV):\n{data}"),
])


def build_graph(llm=None, db_path: str = config.DB_PATH):
    llm = llm or config.get_llm()

    def load_schema(state: SQLState):
        return {"schema": db.get_schema(db_path), "attempts": 0, "error": ""}

    def generate_sql(state: SQLState):
        error_block = ""
        if state.get("error"):
            error_block = (f"\n\nYour previous query failed.\nQuery:\n{state['sql']}\nError: {state['error']}\n"
                           "Fix the query.")
        out = (SQL_PROMPT | llm.with_structured_output(SQLQuery)).invoke({
            "schema": state["schema"], "question": state["question"], "error_block": error_block,
        })
        return {"sql": out.sql, "attempts": state.get("attempts", 0) + 1}

    def execute(state: SQLState):
        ok, result = db.validate_sql(state["sql"])
        if not ok:
            return {"error": result}
        try:
            df = db.run_query(result, db_path)
        except Exception as e:
            return {"error": str(e), "sql": result}
        return {"error": "", "sql": result, "columns": list(df.columns),
                "rows": df.head(200).to_dict(orient="records"), "row_count": len(df)}

    def route(state: SQLState):
        if not state.get("error"):
            return "analyze"
        return "generate_sql" if state["attempts"] < config.MAX_ATTEMPTS else "explain_failure"

    def analyze(state: SQLState):
        import pandas as pd

        data = pd.DataFrame(state["rows"]).head(50).to_csv(index=False) if state["rows"] else "(no rows)"
        ins = (ANALYZE_PROMPT | llm.with_structured_output(Insight)).invoke({
            "question": state["question"], "sql": state["sql"], "row_count": state["row_count"], "data": data,
        })
        chart = None
        if ins.chart_type != "none" and ins.x in state["columns"] and ins.y in state["columns"]:
            chart = {"type": ins.chart_type, "x": ins.x, "y": ins.y}
        return {"answer": ins.answer, "chart": chart}

    def explain_failure(state: SQLState):
        return {"answer": f"Sorry, I couldn't build a working query after {state['attempts']} attempts. "
                          f"Last error: {state['error']}. Try rephrasing the question.", "chart": None,
                "rows": [], "columns": [], "row_count": 0}

    g = StateGraph(SQLState)
    for name, fn in [("load_schema", load_schema), ("generate_sql", generate_sql), ("execute", execute),
                     ("analyze", analyze), ("explain_failure", explain_failure)]:
        g.add_node(name, fn)
    g.add_edge(START, "load_schema")
    g.add_edge("load_schema", "generate_sql")
    g.add_edge("generate_sql", "execute")
    g.add_conditional_edges("execute", route, ["analyze", "generate_sql", "explain_failure"])
    g.add_edge("analyze", END)
    g.add_edge("explain_failure", END)
    return g.compile()
