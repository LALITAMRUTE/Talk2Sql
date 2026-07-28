# Talk2SQL — Todo Edition

Manage a MySQL-backed todo list entirely in plain English. No SQL, ever.

```
User → Gemini → JSON intent → Flask → SQLAlchemy → MySQL
```

Gemini classifies every message into `CREATE`, `READ`, `UPDATE`, or `DELETE`,
extracts the relevant fields as structured JSON, and Flask executes that
JSON through SQLAlchemy's ORM. The LLM never sees or writes raw SQL, and
the app never executes anything the LLM outputs directly as SQL — this
keeps the system safe from prompt-injected SQL and classic SQL injection.

## Project layout

```
todo/
├── app.py            # Flask routes: /, /query, /health
├── db.py             # SQLAlchemy engine + session
├── models.py         # Todo ORM model
├── llm_agent.py       # Gemini prompt + JSON intent parsing/validation
├── crud.py           # Maps validated intents to SQLAlchemy operations
├── config.py         # Loads .env
├── requirements.txt
├── .env.example      # Copy to .env and fill in real values
├── templates/
│   └── index.html    # Chat UI
├── static/
│   ├── style.css
│   └── script.js
└── README.md
```

## Setup

1. **Create a MySQL database**

   ```sql
   CREATE DATABASE talk2sql_todo;
   ```

   Tables are created automatically on first run (`init_db()` in `app.py`).

2. **Install dependencies**

   ```bash
   Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
   python -m venv venv
   .\venv\Scripts\Activate.ps1    # venv\Scripts\activate on Windows
   pip install -r requirements.txt
   ```

3. **Configure environment**

   ```bash
   cp .env.example .env
   ```

   Fill in `DB_HOST`, `DB_USER`, `DB_PASSWORD`, `DB_NAME`, and `GEMINI_API_KEY`
   (get a key at https://aistudio.google.com/apikey).

4. **Run the app**

   ```bash
   python app.py
   ```

   Visit `http://localhost:5000`.

## Example commands

- "Add a task to call the dentist tomorrow, high priority"
- "Show everything that's still pending"
- "Find tasks in the Work category"
- "Mark the dentist task completed"
- "Update the dentist task's priority to low"
- "Delete the dentist task"
- "Remove every completed task"

## Supported columns

`task_name`, `description`, `category`, `priority`, `status`, `due_date`

The LLM is restricted to these columns only — anything else it tries to
reference is stripped out before it ever reaches the database layer.

## Security notes

- The LLM only ever returns JSON; `crud.py` is the sole place that talks
  to the database, exclusively through SQLAlchemy's ORM.
- Every column name from the LLM is checked against an allow-list
  (`Todo.ALLOWED_COLUMNS`) before use.
- Credentials live in `.env`, which is not committed to version control.

## Extending to a different table

Swap out `models.py` for your own table's columns, update
`Todo.ALLOWED_COLUMNS`, adjust the field list in `llm_agent.py`'s system
instructions, and the rest of the pipeline (Flask routes, CRUD execution,
frontend) works unchanged.
