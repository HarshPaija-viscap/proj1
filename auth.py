import os
import pymysql
from dotenv import load_dotenv
from pwdlib import PasswordHash

load_dotenv()

password_hasher = PasswordHash.recommended()


def _get_auth_connection():
    """Connect to MySQL using the read-only role_auth account for login verification."""
    return pymysql.connect(
        host=os.getenv("MYSQL_HOST", "localhost"),
        port=int(os.getenv("MYSQL_PORT", "3306")),
        user=os.getenv("ROLE_AUTH_USER", "role_auth"),
        password=os.getenv("ROLE_AUTH_PASSWORD", ""),
        database=os.getenv("MYSQL_DATABASE", "agent_test_db"),
        cursorclass=pymysql.cursors.DictCursor,
    )


def authenticate_user(username: str, password: str) -> dict | None:
    """Verify username and password against app_users; return {'username', 'role'} or None."""
    if not username or not password:
        return None

    with _get_auth_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT username, password_hash, role FROM app_users WHERE username = %s",
                (username,),
            )
            row = cursor.fetchone()

    if not row:
        return None

    if password_hasher.verify(password, row["password_hash"]):
        return {"username": row["username"], "role": row["role"]}
    return None


def seed_users() -> None:
    """One-time seeding script to populate app_users with 4 default RBAC test accounts."""
    seed_accounts = [
        ("guest", "guest@123", "guest"),
        ("sales", "sales@123", "sales"),
        ("finance", "finance@123", "finance"),
        ("admin", "admin@123", "admin"),
    ]

    conn = pymysql.connect(
        host=os.getenv("MYSQL_HOST", "localhost"),
        port=int(os.getenv("MYSQL_PORT", "3306")),
        user=os.getenv("SEED_MYSQL_USER", "root"),
        password=os.getenv("SEED_MYSQL_PASSWORD", ""),
        database=os.getenv("MYSQL_DATABASE", "agent_test_db"),
        cursorclass=pymysql.cursors.DictCursor,
    )
    try:
        with conn.cursor() as cursor:
            for username, raw_password, role in seed_accounts:
                hashed = password_hasher.hash(raw_password)
                cursor.execute(
                    "INSERT IGNORE INTO app_users (username, password_hash, role) VALUES (%s, %s, %s)",
                    (username, hashed, role),
                )
        conn.commit()
        print("Seeded default users into app_users.")
    finally:
        conn.close()


if __name__ == "__main__":
    seed_users()
