import mysql.connector
from mysql.connector.abstracts import MySQLConnectionAbstract
from mysql.connector.pooling import PooledMySQLConnection

from config import Settings

DBConnection = MySQLConnectionAbstract | PooledMySQLConnection


def create_db_connection(settings: Settings) -> DBConnection:
    """Create a TLS-verified MySQL/TiDB connection from runtime settings."""
    return mysql.connector.connect(
        host=settings.db_host,
        port=settings.db_port,
        user=settings.db_user,
        password=settings.db_password,
        database=settings.db_name,
        ssl_ca=settings.db_ssl_ca,
        ssl_verify_cert=True,
        ssl_verify_identity=True,
    )


def ensure_connection(conn: DBConnection) -> None:
    """Verify the database connection is alive, reconnecting if dropped."""
    conn.ping(reconnect=True, attempts=3, delay=1)
