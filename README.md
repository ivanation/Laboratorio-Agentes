# 🤖 Laboratorios de Agentes Inteligentes

Serie de notebooks prácticos que demuestran paso a paso cómo construir agentes autónomos con distintos tipos de memoria, seguridad, gobernanza de datos y orquestación multi-agente, utilizando **DeepSeek** (compatible con OpenAI) y **SQLite**.

> Inspirado en las mejores prácticas de Oracle AI Labs para el desarrollo de agentes empresariales.

---

## 📚 Laboratorios

### [1. Memoria SQL](1_memoria_sql.ipynb)

Agente conectado a una base de datos SQLite para consultas y actualizaciones en tiempo real.

| Sección | Descripción |
|---|---|
| Sin memoria | El agente alucina datos al no tener acceso a la BD |
| Herramienta de consulta | `ITEM_LOOKUP` — artículo existente vs. inexistente |
| Herramienta de actualización | `ITEM_UPDATE_TOOL` — modificación controlada de registros |
| Seguridad (Prompt Injection) | 3 capas: validación SQL + auditoría con rollback + system prompt endurecido |
| Consulta legítima | Verificación de que los guardrails no bloquean operaciones normales |
| Planificación estructurada | Multi-herramientas con plan de ejecución fijo para respuestas consistentes |

---

### [2. Memoria Caché](2_memoria_cache.ipynb)

Agente con datos operativos almacenados en una variable en RAM para respuestas instantáneas a preguntas frecuentes.

| Sección | Descripción |
|---|---|
| Sin memoria | El agente inventa horarios, políticas y datos de contacto |
| Memoria caché (FAQ) | Herramienta `CACHE_LOOKUP` conectada a un diccionario en RAM con datos verificados |
| Memoria a corto plazo | Conversación multi-turno donde el agente recuerda nombre y preferencias del usuario |
| Expiración de sesión | Simulación de TTL — la memoria caduca al limpiar la sesión |

> 💡 En producción, la variable en RAM se reemplazaría por **Redis**, **Memcached** u **Oracle Coherence**.

---

### [3. Memoria con Embeddings](3_memoria_embedding.ipynb)

Agente con memoria semántica basada en una base de datos vectorial ligera (TF-IDF + similitud coseno).

| Sección | Descripción |
|---|---|
| Recuerdos precargados | 3 facts iniciales consultables por similitud semántica |
| Almacenamiento autónomo | El agente decide guardar facts nuevos que considera importantes |
| Gobernanza de datos | Filtro automático de políticas + aprobación humana (Human-in-the-Loop) |

> 💡 En producción, TF-IDF se reemplazaría por **Oracle AI Vector Search**, **ChromaDB**, **Pinecone** o **FAISS**.

---

### [4. Orquestación Multi-Agente](4_multiagente.ipynb)

Sistema de múltiples agentes especializados coordinados por un agente orquestador.

| Sección | Descripción |
|---|---|
| Agente generalista | Un solo agente con 7 herramientas — demuestra los límites de la sobrecarga |
| Agentes especialistas | 3 agentes enfocados: Inventario, Clientes y Analítica |
| Orquestador | Agente que clasifica consultas y delega al especialista correcto |
| Consultas multi-dominio | Coordinación entre múltiples especialistas para informes ejecutivos |
| Comparación | Generalista vs. Orquestador con la misma consulta compleja |

> 💡 El patrón **Orquestador + Especialistas** es el punto de partida recomendado para sistemas multi-agente empresariales.

---

## 🏗️ Arquitectura

```
notebook/
├── 1_memoria_sql.ipynb           # Lab 1: Memoria SQL
├── 2_memoria_cache.ipynb         # Lab 2: Memoria Caché
├── 3_memoria_embedding.ipynb     # Lab 3: Memoria con Embeddings
├── 4_multiagente.ipynb           # Lab 4: Orquestación Multi-Agente
└── utils/
    ├── agente.py                 # Motor del agente (ReAct loop + function calling)
    ├── guardrails.py             # Validación SQL + auditoría con rollback
    └── utils.py                  # Funciones de conexión a SQLite
```

### Componentes Clave

- **`agente.py`** — Implementa el registro de herramientas (`CREATE_TOOL`), agentes (`CREATE_AGENT`), tareas (`CREATE_TASK`), el bucle agéntico ReAct (`run_agentic_loop`) y el historial de auditoría.
- **`guardrails.py`** — Validación SQL con allowlist de operaciones seguras y auditoría con snapshots antes/después de cada UPDATE.
- **`utils.py`** — Capa de acceso a datos SQLite con soporte de diccionarios automáticos.

---

## ⚙️ Requisitos

- **Python** 3.10+
- **Dependencias**:
  ```
  openai
  python-dotenv
  scikit-learn    # Solo para Lab 3
  numpy           # Solo para Lab 3
  ```

- **API Key**: Configurar en `utils/.env`:
  ```env
  OPENAI_API_KEY=tu_api_key_aqui
  OPENAI_BASE_URL=https://api.deepseek.com/
  MODEL_NAME=deepseek-chat
  ```

---

## 🚀 Cómo Empezar

1. Clonar el repositorio
2. Configurar la API key en `utils/.env`
3. Instalar dependencias: `pip install openai python-dotenv scikit-learn`
4. Abrir los notebooks en orden: `1_memoria_sql.ipynb` → `2_memoria_cache.ipynb` → `3_memoria_embedding.ipynb` → `4_multiagente.ipynb`
5. Ejecutar celda por celda y observar el comportamiento del agente

---

## 🔐 Seguridad

Todos los laboratorios implementan progresivamente medidas de seguridad:

| Capa | Mecanismo | Laboratorio |
|---|---|---|
| Validación SQL | Allowlist de operaciones, tablas y columnas | Lab 1 |
| Auditoría | Snapshots antes/después con rollback | Lab 1 |
| System Prompt | Instrucciones de seguridad que anulan inyecciones | Lab 1 |
| Filtro de políticas | Palabras y patrones prohibidos automáticos | Lab 3 |
| Human-in-the-Loop | Cola de aprobación supervisada por humanos | Lab 3 |

---

## 📖 Conceptos Cubiertos

- Bucle agéntico **ReAct** (Reasoning + Acting)
- **Function Calling** con modelos de lenguaje
- Memoria: SQL, caché (clave-valor), vectorial (embeddings)
- Memoria a corto plazo (sesión) vs. largo plazo (persistente)
- Protección contra **Prompt Injection**
- **Gobernanza de datos** y aprobación humana
- Planificación estructurada para respuestas consistentes
- **Orquestación multi-agente** con delegación a especialistas
- Patrón Orquestador + Especialistas para sistemas escalables
