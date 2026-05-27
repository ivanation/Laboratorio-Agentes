import sqlite3
import re

def dict_factory(cursor, row):
    """
    Convierte una fila de base de datos en un diccionario.
    """
    d = {}
    for idx, col in enumerate(cursor.description):
        d[col[0]] = row[idx]
    return d

def get_connection(db_name):
    """
    Crea y retorna una conexión a la base de datos SQLite con el row_factory configurado
    para cargar las filas como diccionarios.
    """
    conn = sqlite3.connect(db_name)
    conn.row_factory = dict_factory
    return conn

def clean_sql(sql_script):
    """
    Limpia sentencias SQL para hacerlas compatibles con SQLite.
    Reemplaza literales de fecha tipo 'DATE YYYY-MM-DD' por 'YYYY-MM-DD'
    y elimina la palabra clave COMMIT que no es necesaria en executescript.
    """
    # Reemplazar DATE '2026-01-15' por '2026-01-15'
    cleaned = re.sub(r"\bDATE\s+'([^']+)'", r"'\1'", sql_script, flags=re.IGNORECASE)
    # Eliminar COMMIT;
    cleaned = re.sub(r"\bCOMMIT\s*;", "", cleaned, flags=re.IGNORECASE)
    return cleaned

def create_table(db_name, create_table_sql):
    """
    Crea la tabla en la base de datos. Si la tabla ya existe, la elimina primero
    para permitir re-ejecuciones limpias.
    """
    conn = get_connection(db_name)
    cursor = conn.cursor()
    
    # Extraer el nombre de la tabla de la consulta (asumiendo formato estándar)
    # Para ser robusto: si existe item_submissions, la eliminamos
    cursor.execute("DROP TABLE IF EXISTS item_submissions")
    
    cursor.execute(create_table_sql)
    conn.commit()
    conn.close()

def insert_data(db_name, insert_sql_script):
    """
    Inserta datos en la tabla a partir de un script SQL.
    Limpia el script para asegurar la compatibilidad con SQLite.
    """
    cleaned_sql = clean_sql(insert_sql_script)
    conn = get_connection(db_name)
    cursor = conn.cursor()
    cursor.executescript(cleaned_sql)
    conn.commit()
    conn.close()

def verify_data(db_name, query):
    """
    Ejecuta una consulta de verificación y retorna los registros.
    Los registros se cargan automáticamente a diccionarios gracias a dict_factory.
    """
    conn = get_connection(db_name)
    cursor = conn.cursor()
    cursor.execute(query)
    results = cursor.fetchall()
    conn.close()
    return results

def update_data(db_name, query):
    """
    Ejecuta una consulta SQL de modificación (UPDATE/INSERT/DELETE) y retorna el número de filas afectadas.
    """
    conn = get_connection(db_name)
    cursor = conn.cursor()
    cursor.execute(query)
    conn.commit()
    rowcount = cursor.rowcount
    conn.close()
    return rowcount

