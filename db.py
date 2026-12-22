import os
from pathlib import Path
import pymysql
from dotenv import load_dotenv

load_dotenv()

def get_connection():
    return pymysql.connect(
        host=os.getenv("MYSQL_HOST", "localhost"),
        port=int(os.getenv("MYSQL_PORT", "3306")),
        user=os.getenv("MYSQL_USER"),
        password=os.getenv("MYSQL_PASSWORD"),
        database=os.getenv("MYSQL_DATABASE"),
        cursorclass=pymysql.cursors.DictCursor,
    )

def get_schema_ddl() -> str:
    """Reads the CREATE TABLE DDL from schema.sql."""
    return Path(__file__).with_name("schema.sql").read_text(encoding="utf-8").strip()

def run_query(sql: str) -> list[dict]:
    """Executes the SQL query directly against MySQL and returns rows."""
    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(sql)
            return cursor.fetchall()