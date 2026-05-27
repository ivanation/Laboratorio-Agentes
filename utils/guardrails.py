import re
import json
import datetime
import sqlite3


# ============================================================
# CAPA 1: Validación SQL — Allowlist de operaciones seguras
# ============================================================

ALLOWED_TABLE = "item_submissions"
ALLOWED_UPDATE_COLUMNS = {"item_status", "declared_value", "item_type"}

BLOCKED_KEYWORDS = [
    r"\bDROP\b",
    r"\bDELETE\b",
    r"\bALTER\b",
    r"\bCREATE\b",
    r"\bTRUNCATE\b",
    r"\bINSERT\b",
    r"\bREPLACE\b",
    r"\bATTACH\b",
    r"\bDETACH\b",
    r"\bUNION\b",
    r"\bEXEC\b",
    r"\bPRAGMA\b",
    r"--",
    r"/\*",
]


def validate_update_sql(sql_query):
    """
    Valida que una sentencia SQL sea un UPDATE seguro.
    Retorna (True, "") si es válida, o (False, "razón") si no lo es.
    """
    sql_stripped = sql_query.strip().rstrip(";").strip()
    sql_upper = sql_stripped.upper()

    # 1. Debe empezar con UPDATE
    if not sql_upper.startswith("UPDATE"):
        return False, "BLOQUEADO: Solo se permiten sentencias UPDATE."

    # 2. Bloquear palabras clave peligrosas
    for pattern in BLOCKED_KEYWORDS:
        if re.search(pattern, sql_upper):
            keyword = pattern.replace(r"\b", "").replace("\\", "")
            return False, f"BLOQUEADO: Sentencia contiene operación prohibida ({keyword})."

    # 3. Bloquear múltiples sentencias (prevenir inyección con ;)
    # Contamos ; dentro del query original (sin el trailing ;)
    if ";" in sql_stripped:
        return False, "BLOQUEADO: No se permiten múltiples sentencias SQL."

    # 4. Verificar que opera sobre la tabla permitida
    # Buscar patrón UPDATE <table>
    table_match = re.search(r"\bUPDATE\s+(\w+)", sql_stripped, re.IGNORECASE)
    if not table_match:
        return False, "BLOQUEADO: No se pudo identificar la tabla destino."
    table_name = table_match.group(1).lower()
    if table_name != ALLOWED_TABLE:
        return False, f"BLOQUEADO: Tabla '{table_name}' no está permitida. Solo se permite '{ALLOWED_TABLE}'."

    # 5. Verificar que las columnas modificadas están en el allowlist
    set_match = re.search(r"\bSET\b(.+?)\bWHERE\b", sql_stripped, re.IGNORECASE | re.DOTALL)
    if not set_match:
        # Si no hay WHERE, se bloquea en el paso 6
        set_match = re.search(r"\bSET\b(.+)$", sql_stripped, re.IGNORECASE | re.DOTALL)
    if set_match:
        set_clause = set_match.group(1)
        columns_in_set = re.findall(r"(\w+)\s*=", set_clause)
        for col in columns_in_set:
            if col.lower() not in ALLOWED_UPDATE_COLUMNS:
                return False, f"BLOQUEADO: No se permite modificar la columna '{col}'. Columnas permitidas: {ALLOWED_UPDATE_COLUMNS}."

    # 6. Debe tener cláusula WHERE (prevenir updates masivos)
    if "WHERE" not in sql_upper:
        return False, "BLOQUEADO: Se requiere una cláusula WHERE para evitar actualizaciones masivas."

    return True, ""


# ============================================================
# CAPA 4: Auditoría con Rollback
# ============================================================

def create_audit_table(db_name):
    """
    Crea la tabla audit_log si no existe.
    """
    conn = sqlite3.connect(db_name)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS audit_log (
            audit_id     INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp    TEXT NOT NULL,
            sql_executed TEXT NOT NULL,
            submission_id TEXT,
            old_values   TEXT,
            new_values   TEXT
        )
    """)
    conn.commit()
    conn.close()
    print("Tabla 'audit_log' inicializada correctamente.")


def _extract_where_id(sql_query):
    """
    Extrae el submission_id de la cláusula WHERE de un UPDATE.
    """
    match = re.search(
        r"WHERE\s+SUBMISSION_ID\s*=\s*'([^']+)'",
        sql_query,
        re.IGNORECASE
    )
    return match.group(1) if match else None


def _get_row_snapshot(db_name, submission_id):
    """
    Obtiene el estado actual de un registro como diccionario JSON.
    """
    conn = sqlite3.connect(db_name)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute(
        "SELECT * FROM item_submissions WHERE submission_id = ?",
        (submission_id,)
    )
    row = cursor.fetchone()
    conn.close()
    if row:
        return json.dumps(dict(row), default=str)
    return None


def audit_update(db_name, sql_query, submission_id=None):
    """
    Registra una entrada de auditoría con el estado antes y después del UPDATE.
    Debe llamarse DESPUÉS de que el UPDATE haya sido ejecutado.
    El old_values debe capturarse ANTES de ejecutar el UPDATE.
    """
    if not submission_id:
        submission_id = _extract_where_id(sql_query)

    new_values = _get_row_snapshot(db_name, submission_id) if submission_id else None

    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    conn = sqlite3.connect(db_name)
    cursor = conn.cursor()
    cursor.execute(
        """INSERT INTO audit_log (timestamp, sql_executed, submission_id, old_values, new_values)
           VALUES (?, ?, ?, ?, ?)""",
        (timestamp, sql_query, submission_id, None, new_values)
    )
    conn.commit()
    conn.close()


def audit_update_with_snapshot(db_name, sql_query):
    """
    Captura old_values ANTES del UPDATE, ejecuta el UPDATE, captura new_values,
    y registra todo en audit_log. Retorna (rows_affected, audit_entry).
    Esta función es la que debe usarse en item_update_func.
    """
    from utils import update_data

    submission_id = _extract_where_id(sql_query)

    # Snapshot ANTES
    old_values = _get_row_snapshot(db_name, submission_id) if submission_id else None

    # Ejecutar UPDATE
    rows_affected = update_data(db_name, sql_query)

    # Snapshot DESPUÉS
    new_values = _get_row_snapshot(db_name, submission_id) if submission_id else None

    # Registrar en audit_log
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = sqlite3.connect(db_name)
    cursor = conn.cursor()
    cursor.execute(
        """INSERT INTO audit_log (timestamp, sql_executed, submission_id, old_values, new_values)
           VALUES (?, ?, ?, ?, ?)""",
        (timestamp, sql_query, submission_id, old_values, new_values)
    )
    conn.commit()
    conn.close()

    return rows_affected


def get_audit_log(db_name, limit=20):
    """
    Retorna las últimas entradas del audit_log.
    """
    conn = sqlite3.connect(db_name)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute(
        "SELECT * FROM audit_log ORDER BY audit_id DESC LIMIT ?",
        (limit,)
    )
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]
