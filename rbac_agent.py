import re
from typing import TypedDict, Optional
from langgraph.graph import StateGraph, START, END
from db import get_schema_ddl
from main import generate_sql_node, execute_mysql_node, route_after_execution

ROLE_PERMISSIONS: dict[str, list[str]] = {
    "sales": ["customers", "orders", "products"], 
    "hr": ["payments"],
    "admin": ["*"],  # "*" grants access to all tables
}


class AgentState(TypedDict): 
    question: str
    role: str
    schema: str
    sql: Optional[str]
    error: Optional[str]
    retries: int
    rows: Optional[list[dict]]


def rbac_get_schema_node(state: AgentState) -> dict:
    """Return only the DDL blocks for tables the user's role is allowed to access."""
    allowed = ROLE_PERMISSIONS.get(state["role"], [])
    full_ddl = get_schema_ddl()

    if "*" in allowed:
        return {"schema": full_ddl}

    allowed_lower = {t.lower() for t in allowed}
    blocks = re.split(r"(?=CREATE\s+TABLE\s+)", full_ddl, flags=re.IGNORECASE)
    filtered = []
    for block in blocks:
        match = re.match(r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?`?(\w+)`?", block.strip(), re.IGNORECASE)
        if match and match.group(1).lower() in allowed_lower:
            filtered.append(block.strip())

    return {"schema": "\n\n".join(filtered)}


def rbac_execute_mysql_node(state: AgentState) -> dict:
    """Verify the SQL only references tables allowed for the role, then execute."""
    if state.get("error"):
        return {"rows": None}

    allowed = ROLE_PERMISSIONS.get(state["role"], [])
    if "*" not in allowed:
        allowed_lower = {t.lower() for t in allowed}
        sql = state.get("sql") or ""
        referenced = re.findall(r"(?:FROM|JOIN)\s+`?(\w+)`?", sql, re.IGNORECASE)
        unauthorized = [t for t in referenced if t.lower() not in allowed_lower]
        if unauthorized:
            return {
                "rows": None,
                "error": f"Access denied: role '{state['role']}' cannot access table(s): {', '.join(unauthorized)}.",
            }

    return execute_mysql_node(state)


builder = StateGraph(AgentState)
builder.add_node("get_schema", rbac_get_schema_node)
builder.add_node("generate_sql", generate_sql_node)
builder.add_node("execute_mysql", rbac_execute_mysql_node)

builder.add_edge(START, "get_schema")
builder.add_edge("get_schema", "generate_sql")
builder.add_edge("generate_sql", "execute_mysql")
builder.add_conditional_edges("execute_mysql", route_after_execution)

agent_graph = builder.compile()

if __name__ == "__main__":
    role = input(f"Enter role ({', '.join(ROLE_PERMISSIONS)}): ").strip().lower()
    question = input("Ask a question: ").strip()
    if not question:
        print("No question entered.")
    else:
        result = agent_graph.invoke({"question": question, "role": role, "retries": 0})
        print("SQL:", result.get("sql"))
        print("Error:", result.get("error"))
        print("Rows:", result.get("rows"))
