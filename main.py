import re
from typing import TypedDict, Optional, Literal
from dotenv import load_dotenv
from langgraph.graph import StateGraph, START, END
from langchain_google_genai import ChatGoogleGenerativeAI
from db import get_schema_ddl, run_query, run_write_query

load_dotenv()
llm = ChatGoogleGenerativeAI(model="gemini-3.5-flash-lite")
MAX_RETRIES = 2

class AgentState(TypedDict):
    question: str
    schema: str
    sql: Optional[str]
    error: Optional[str]
    retries: int
    rows: Optional[list[dict]]

def get_schema_node(state: AgentState) -> dict:
    return {"schema": get_schema_ddl()}

def generate_sql_node(state: AgentState) -> dict:
    system_prompt = (
        "You are a strict MySQL query generator. Your ONLY job is to write ONE SELECT, INSERT, or UPDATE query "
        "using ONLY the tables and columns in the schema below.\n\n"
        "Interpret natural language flexibly:\n"
        "- Words like 'show', 'list', 'find', 'how many', 'get' -> SELECT\n"
        "- Words like 'add', 'create', 'insert', 'record', 'log', 'new' -> INSERT\n"
        "- Words like 'update', 'change', 'set', 'mark', 'edit', 'modify' -> UPDATE\n\n"
        "Rules:\n"
        "1. If the user's question is NOT related to the database (e.g., general knowledge, weather, coding, trivia), "
        "reply ONLY with:\nERROR: This question is not related to the database.\n"
        "2. If the user's question asks to delete, remove, drop, or truncate data/tables, "
        "reply ONLY with:\nERROR: Only SELECT, INSERT, and UPDATE queries are allowed.\n"
        "3. If the user's question asks for tables, columns, or data that DO NOT exist in the schema below, "
        "reply ONLY with:\nERROR: Requested data is not present in the database.\n"
        "4. For UPDATE queries, ALWAYS include a real WHERE condition from the user's request. NEVER use dummy conditions like WHERE 1=1 or WHERE TRUE—if the user asks to update all rows without a filter, reply ONLY with:\n"
        "ERROR: UPDATE queries must specify which rows to update (WHERE condition required).\n"
        "5. For INSERT queries, ONLY check NOT NULL columns that do NOT have a DEFAULT value (if a column has DEFAULT ..., it is NOT required—omit it from INSERT). "
        "If any are missing from the user's request AND cannot be inferred from the user's words (for example, 'paid' implies payment_status = 'PAID'), "
        "do NOT guess or invent values—reply ONLY with:\n"
        "ERROR: Missing required fields: <col1>, <col2>. Please provide them.\n"
        "6. For INSERT queries, omit AUTO_INCREMENT and DEFAULT/timestamp columns unless the user explicitly gives a value for them (let MySQL apply the default).\n"
        "7. Infer ENUM values from natural language (e.g., 'paid' / 'i have paid' -> 'PAID', 'failed' -> 'FAILED', 'refunded' -> 'REFUNDED').\n"
        "8. Otherwise, return ONLY raw MySQL SQL—no markdown fences, no explanations.\n\n"
        "Examples:\n"
        "- Question: What is the capital of India?\n"
        "  Output: ERROR: This question is not related to the database.\n"
        "- Question: Delete all customers from India.\n"
        "  Output: ERROR: Only SELECT, INSERT, and UPDATE queries are allowed.\n"
        "- Question: Show me all employee salaries.\n"
        "  Output: ERROR: Requested data is not present in the database.\n"
        "- Question: How many customers are in each country?\n"
        "  Output: SELECT country, COUNT(*) AS customer_count FROM customers GROUP BY country;\n"
        "- Question: Add a new customer named Alice from India.\n"
        "  Output: INSERT INTO customers (name, country) VALUES ('Alice', 'India');\n"
        "- Question: Update Alice's country to USA.\n"
        "  Output: UPDATE customers SET country = 'USA' WHERE name = 'Alice';\n\n"
        "- Question: add payment entry where amount is 2300, paid using CARD\n"
        "  Output: INSERT INTO payments (amount_cents, payment_method, payment_status) VALUES (2300, 'CARD', 'PAID');\n\n"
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
    if state.get("error"):
        return {"rows": None}
    sql = state["sql"]

    forbidden = ("DROP", "DELETE", "TRUNCATE", "ALTER", "CREATE", "REPLACE")
    tokens = sql.upper().split()
    
    if any(word in tokens for word in forbidden):
        return {"rows": None, "error": "Blocked unsafe SQL: only SELECT, INSERT, and UPDATE queries are allowed."}

    is_write = tokens and tokens[0] in ("INSERT", "UPDATE")
    if tokens and tokens[0] == "UPDATE":
        upper_sql = sql.upper()
        if "WHERE" not in tokens or re.search(r"\bWHERE\s+(1\s*=\s*1|TRUE)\b", upper_sql):
            return {"rows": None, "error": "Blocked unsafe SQL: UPDATE queries must include a real WHERE condition."}

    try:
        if is_write:
            rows = run_write_query(sql)
            return {"rows": rows, "error": None}
        rows = run_query(sql)
        return {"rows": rows, "error": None}
    except Exception as e:
        return {"rows": None, "error": str(e)}

def route_after_execution(state: AgentState) -> Literal["generate_sql", "__end__"]:
    if not state.get("error"):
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

if __name__ == "__main__":
    question = input("Ask a question: ").strip()
    if not question:
        print("No question entered.")
    else:
        result = agent_graph.invoke({"question": question, "retries": 0})
        print("SQL:", result.get("sql"))
        print("Error:", result.get("error"))
        print("Rows:", result.get("rows"))