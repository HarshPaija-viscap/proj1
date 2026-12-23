from typing import TypedDict, Optional, Literal
from dotenv import load_dotenv
from langgraph.graph import StateGraph, START, END
from langchain_google_genai import ChatGoogleGenerativeAI
from db import get_schema_ddl, run_query

load_dotenv()
llm = ChatGoogleGenerativeAI(model="gemini-3.5-flash-lite")
MAX_RETRIES = 2


class AgentState(TypedDict):
    question: str
    role: str
    schema: str
    sql: Optional[str]
    error: Optional[str]
    retries: int
    rows: Optional[list[dict]]
    affected_rows: int


def get_schema_node(state: AgentState) -> dict:
    """Fetch only the schema tables visible to the current role."""
    return {"schema": get_schema_ddl(state["role"])}


def generate_sql_node(state: AgentState) -> dict:
    """Generate a single MySQL query tailored to the user's role and visible schema."""
    role = state["role"]
    if role == "guest":
        mode_rule = (
            "Your ONLY job is to write ONE strictly read-only SELECT query "
            "using ONLY the tables and columns in the schema below.\n"
            "If the user asks to modify, insert, update, delete, drop, alter, or truncate data/tables, "
            "reply ONLY with:\nERROR: Guest role is read-only. Only SELECT queries are allowed.\n"
        )
    else:
        mode_rule = (
            "Your ONLY job is to write ONE MySQL SELECT, INSERT, UPDATE, or DELETE query "
            "using ONLY the tables and columns in the schema below.\n"
            "If the user asks to drop, alter, or truncate tables, "
            "reply ONLY with:\nERROR: DDL statements (DROP, ALTER, TRUNCATE) are not allowed.\n"
        )

    system_prompt = (
        f"You are a strict MySQL query generator for role '{role}'. {mode_rule}\n"
        "Rules:\n"
        "1. If the user's question is NOT related to the database (e.g., general knowledge, weather, coding, trivia), "
        "reply ONLY with:\nERROR: This question is not related to the database.\n"
        "2. If the user's question asks for tables, columns, or data that DO NOT exist in the schema below, "
        "reply ONLY with:\nERROR: Requested data is not present in the database.\n"
        "3. Return ONLY raw MySQL SQL—no markdown fences, no explanations.\n\n"
        f"Schema:\n{state['schema']}"
    )

    messages = [
        ("system", system_prompt),
        ("user", state["question"]),
    ]

    if state.get("error"):
        messages.append(
            (
                "user",
                f"Previous SQL failed:\n{state['sql']}\nError: {state['error']}\nFix it.",
            )
        )

    response = llm.invoke(messages)
    sql = response.text.strip()
    if sql.startswith("ERROR:"):
        return {
            "sql": None,
            "retries": MAX_RETRIES,
            "error": sql.removeprefix("ERROR:").strip(),
        }

    return {
        "sql": sql,
        "retries": state.get("retries", 0) + (1 if state.get("error") else 0),
        "error": None,
    }


def execute_mysql_node(state: AgentState) -> dict:
    """Execute the generated SQL as the user's role."""
    if state.get("error"):
        return {"rows": None, "affected_rows": 0}

    sql = state["sql"]
    forbidden = ("DROP", "TRUNCATE", "ALTER", "CREATE", "REPLACE")
    tokens = sql.upper().split()
    if any(word in tokens for word in forbidden):
        return {
            "rows": None,
            "affected_rows": 0,
            "error": "Blocked unsafe SQL: DDL statements are not allowed.",
        }

    try:
        result = run_query(sql, state["role"])
        return {
            "rows": result["rows"],
            "affected_rows": result["affected_rows"],
            "error": None,
        }
    except Exception as e:
        return {"rows": None, "affected_rows": 0, "error": str(e)}


def route_after_execution(state: AgentState) -> Literal["generate_sql", "__end__"]:
    """Stop immediately on permission errors; otherwise retry up to MAX_RETRIES."""
    error = state.get("error")
    if not error:
        return END
    if "command denied" in error.lower():
        return END
    if state.get("retries", 0) < MAX_RETRIES:
        return "generate_sql"
    return END


builder = StateGraph(AgentState)
builder.add_node("get_schema", get_schema_node)
builder.add_node("generate_sql", generate_sql_node)
builder.add_node("execute_mysql", execute_mysql_node)

builder.add_edge(START, "get_schema")
builder.add_edge("get_schema", "generate_sql") 
builder.add_edge("generate_sql", "execute_mysql")
builder.add_conditional_edges("execute_mysql", route_after_execution)

agent_graph = builder.compile() 