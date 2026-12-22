import os
import pymysql
from dotenv import load_dotenv

load_dotenv()

ROLE_CREDENTIALS = {
    "guest": (os.getenv("ROLE_GUEST_USER", "role_guest"), os.getenv("ROLE_GUEST_PASSWORD", "")),
    "sales": (os.getenv("ROLE_SALES_USER", "role_sales"), os.getenv("ROLE_SALES_PASSWORD", "")),
    "finance": (os.getenv("ROLE_FINANCE_USER", "role_finance"), os.getenv("ROLE_FINANCE_PASSWORD", "")),
    "admin": (os.getenv("ROLE_ADMIN_USER", "role_admin"), os.getenv("ROLE_ADMIN_PASSWORD", "")),
}

READ_PREFIXES = ("SELECT", "SHOW", "DESCRIBE", "WITH")


def get_connection(role: str):
    """Return a PyMySQL DictCursor connection for the given RBAC role."""
    if role not in ROLE_CREDENTIALS:
        raise ValueError(f"Invalid role: {role}")

    user, password = ROLE_CREDENTIALS[role]
    return pymysql.connect(
        host=os.getenv("MYSQL_HOST", "localhost"),
        port=int(os.getenv("MYSQL_PORT", "3306")),
        user=user,
        password=password,
        database=os.getenv("MYSQL_DATABASE", "agent_test_db"),
        cursorclass=pymysql.cursors.DictCursor,
    )


def get_schema_ddl(role: str) -> str:
    """Query information_schema.columns so MySQL returns only tables accessible to the role."""
    db_name = os.getenv("MYSQL_DATABASE", "agent_test_db")
    query = """
        SELECT TABLE_NAME, COLUMN_NAME, COLUMN_TYPE, IS_NULLABLE, COLUMN_KEY, COLUMN_DEFAULT, EXTRA
        FROM information_schema.columns
        WHERE TABLE_SCHEMA = %s
        ORDER BY TABLE_NAME, ORDINAL_POSITION
    """
    with get_connection(role) as conn:
        with conn.cursor() as cursor:
            cursor.execute(query, (db_name,))
            cols = cursor.fetchall()

    tables: dict[str, list[str]] = {}
    for col in cols:
        tbl = col["TABLE_NAME"]
        parts = [col["COLUMN_NAME"], col["COLUMN_TYPE"]]
        if col["IS_NULLABLE"] == "NO":
            parts.append("NOT NULL")
        if col["COLUMN_KEY"] == "PRI":
            parts.append("PRIMARY KEY")
        if col["COLUMN_DEFAULT"] is not None:
            parts.append(f"DEFAULT {col['COLUMN_DEFAULT']}")
        if col["EXTRA"]:
            parts.append(col["EXTRA"])
        tables.setdefault(tbl, []).append("  " + " ".join(parts))

    ddl_blocks = [f"CREATE TABLE {tbl} (\n" + ",\n".join(lines) + "\n);" for tbl, lines in tables.items()]
    return "\n\n".join(ddl_blocks)


def run_query(sql: str, role: str) -> dict:
    """Execute SQL as the given role; return rows for reads or affected_rows for writes."""
    first_word = sql.lstrip().split(maxsplit=1)[0].upper() if sql.strip() else ""
    with get_connection(role) as conn:
        with conn.cursor() as cursor:
            cursor.execute(sql)
            if first_word in READ_PREFIXES:
                return {"rows": cursor.fetchall(), "affected_rows": 0}
            conn.commit()
            return {"rows": None, "affected_rows": cursor.rowcount}
