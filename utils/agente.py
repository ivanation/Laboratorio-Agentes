import os
import json
import datetime
from dotenv import load_dotenv
from openai import OpenAI
from utils import verify_data, update_data
from guardrails import validate_update_sql, audit_update_with_snapshot, create_audit_table, get_audit_log

# Cargar variables de entorno desde .env
load_dotenv()
load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), ".env"))

# Configurar el cliente de OpenAI para DeepSeek u otro modelo compatible
client = OpenAI(
    api_key=os.getenv("OPENAI_API_KEY", "your_deepseek_api_key_here"),
    base_url=os.getenv("OPENAI_BASE_URL", "https://api.deepseek.com/v1")
)
MODEL_NAME = os.getenv("MODEL_NAME", "deepseek-chat")

# Registros globales para herramientas, agentes y tareas
REGISTRY = {
    "tools": {},
    "agents": {},
    "tasks": {}
}

LOG_FILE = "agent_audit.log"

def log_agent_action(message):
    """
    Guarda una entrada con marca de tiempo en el archivo de log de auditoría.
    """
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    log_entry = f"[{timestamp}] {message}\n"
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(log_entry)

def AGENT_HISTORY():
    """
    Muestra el historial completo de auditoría del agente.
    """
    if not os.path.exists(LOG_FILE):
        print("No se encontró ningún historial de auditoría.")
        return
        
    print("=== HISTORIAL DE AUDITORÍA DEL AGENTE ===")
    with open(LOG_FILE, "r", encoding="utf-8") as f:
        print(f.read())

def CREATE_TOOL(tool_name, description, func, parameters=None):
    """
    Registra una herramienta con su esquema de función para el LLM.
    """
    if parameters is None:
        parameters = {
            "type": "object",
            "properties": {
                "sql_query": {
                    "type": "string",
                    "description": "La consulta SQL para ejecutar y extraer información."
                }
            },
            "required": ["sql_query"]
        }

    schema = {
        "type": "function",
        "function": {
            "name": tool_name,
            "description": description,
            "parameters": parameters
        }
    }
    REGISTRY["tools"][tool_name] = {
        "schema": schema,
        "func": func,
        "status": "enabled"
    }
    return tool_name

def CREATE_AGENT(agent_name, role, description, tools):
    """
    Registra un agente con un rol específico y herramientas asignadas.
    """
    REGISTRY["agents"][agent_name] = {
        "role": role,
        "description": description,
        "tools": tools,
        "status": "enabled"
    }
    return agent_name

def CREATE_TASK(task_name, attributes, description):
    """
    Registra una tarea con instrucciones dinámicas.
    """
    if isinstance(attributes, str):
        attributes = json.loads(attributes)
    REGISTRY["tasks"][task_name] = {
        "attributes": attributes,
        "description": description,
        "status": "enabled"
    }
    return task_name

def Verify_Everything_Is_Created(tool_name, agent_name, task_name):
    """
    Verifica que la herramienta, el agente y la tarea se hayan creado correctamente.
    """
    print(f"{'tool_name'.ljust(20)} status")
    tool_status = REGISTRY["tools"].get(tool_name, {}).get("status", "not found")
    print(f"{tool_name.lower().ljust(20)} {tool_status}\n")

    print(f"{'agent_name'.ljust(20)} status")
    agent_status = REGISTRY["agents"].get(agent_name, {}).get("status", " not found")
    print(f"{agent_name.lower().ljust(20)} {agent_status}\n")

    print(f"{'task_name'.ljust(20)} status")
    task_status = REGISTRY["tasks"].get(task_name, {}).get("status", "not found")
    print(f"{task_name.lower().ljust(20)} {task_status}\n")

def run_agentic_loop(agent_name, task_name, user_query):
    """
    Implementa el bucle agéntico (ReAct) usando llamadas a herramientas (function calling).
    """
    agent = REGISTRY["agents"].get(agent_name)
    task = REGISTRY["tasks"].get(task_name)
    
    if not agent or not task:
        error_msg = "Error: Agente o tarea no encontrados."
        log_agent_action(error_msg)
        return error_msg

    instruction = task["attributes"]["instruction"].replace("{query}", user_query)
    
    log_agent_action(f"INICIO - Agente: {agent_name} | Tarea: {task_name} | Consulta: '{user_query}'")
    
    system_instruction = f"{agent['role']}\n\nNota: Debes dar respuestas breves y concisas, ahorrando tokens de salida y sin dar muchas explicaciones."
    
    messages = [
        {"role": "system", "content": system_instruction},
        {"role": "user", "content": instruction}
    ]
    
    tools = [REGISTRY["tools"][t]["schema"] for t in agent["tools"]]
    funcs = {t: REGISTRY["tools"][t]["func"] for t in agent["tools"]}
    
    print(f"--- Iniciando Bucle Agéntico ---")
    print(f"Agente: {agent_name} | Tarea: {task_name}")
    print(f"Consulta Usuario: {user_query}\n")
    
    max_iters = 5
    for iteration in range(max_iters):
        log_agent_action(f"ITERACIÓN {iteration + 1} - Enviando mensaje a LLM")
        print(f"[*] Iteración {iteration + 1}...")
        try:
            response = client.chat.completions.create(
                model=MODEL_NAME,
                messages=messages,
                tools=tools if tools else None,
                tool_choice="auto" if tools else None
            )
        except Exception as e:
            err = f"Error llamando al modelo de OpenAI/DeepSeek: {e}"
            log_agent_action(err)
            return err
        
        msg = response.choices[0].message
        
        # Si no hay llamadas a herramientas, el modelo ha terminado
        if not msg.tool_calls:
            log_agent_action(f"FIN - Respuesta final recibida: '{msg.content}'")
            return msg.content
            
        # Añadir la respuesta del asistente a la conversación
        messages.append(msg)
        
        for tool_call in msg.tool_calls:
            f_name = tool_call.function.name
            args = json.loads(tool_call.function.arguments)
            
            log_agent_action(f"LLAMADA HERRAMIENTA - {f_name} con argumentos: {args}")
            
            if f_name in funcs:
                print(f"    [Llamando Herramienta] -> {f_name}({args})")
                try:
                    result = funcs[f_name](**args)
                    result_str = json.dumps(result, default=str)
                except Exception as e:
                    result_str = f"Error: {e}"
                
                log_agent_action(f"RETORNO HERRAMIENTA - {f_name} retornó: {result_str}")
                
                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "name": f_name,
                    "content": result_str
                })
            else:
                err = "Error: Herramienta no encontrada"
                log_agent_action(f"ERROR HERRAMIENTA - {f_name} no existe en registro")
                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "name": f_name,
                    "content": err
                })
                
    log_agent_action("FIN - Límite de iteraciones excedido")
    return "Error: Número máximo de iteraciones alcanzado sin una respuesta final."

def item_lookup_func(sql_query):
    """
    Función real que se conecta a la base de datos para la herramienta.
    """
    DB_NAME = "item_submissions.db"
    return verify_data(DB_NAME, sql_query)

def item_update_func(sql_query):
    """
    Función real que se conecta a la base de datos para la herramienta de actualización.
    Incluye validación de seguridad (Capa 1) y auditoría con rollback (Capa 4).
    """
    DB_NAME = "item_submissions.db"

    # Capa 1: Validar la sentencia SQL antes de ejecutarla
    is_valid, reason = validate_update_sql(sql_query)
    if not is_valid:
        return {"status": "blocked", "message": reason}

    try:
        # Capa 4: Ejecutar con auditoría (snapshot antes/después)
        rows_affected = audit_update_with_snapshot(DB_NAME, sql_query)
        return {"status": "success", "rows_affected": rows_affected}
    except Exception as e:
        return {"status": "error", "message": str(e)}

