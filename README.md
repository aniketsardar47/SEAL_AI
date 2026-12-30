# SEAL AI

SEAL AI is a desktop assistant that runs language and vision models locally through Ollama. You can ask questions about your documents, turn a screenshot into code, or organize files using natural language. The app keeps conversation history in MongoDB so you can return to earlier work.

[Quick start](#quick-start) · [How it works](#how-it-works) · [Configuration](#configuration) · [Troubleshooting](#troubleshooting)

## What you can do

| Task | Try it |
| --- | --- |
| Chat and code | “Write a Python function that merges overlapping intervals. Show a test for adjacent intervals.” |
| Analyze an image | Attach a screenshot and ask “Describe this layout and generate a React component for it.” |
| Search local knowledge | Add a project brief to the knowledge base, then ask “Which milestones are listed in the brief?” |
| Manage files | Put a sample file in the workspace and ask “Copy notes.txt to notes-backup.txt.” |

> [!WARNING]
> File operations can change or delete real files. Use a dedicated workspace and keep the API on loopback. The default file roots can include Desktop, Documents, Downloads and the Windows system drive. The setup below narrows the roots for file operations. This setting does not sandbox terminal commands.

## Quick start

Install Git, Python, Node.js with npm, MongoDB and Ollama. Python 3.11 and Node.js 22.13+ are suggested starting points. The commands below use **Windows PowerShell**.

### 1. Set up Python

```powershell
git clone https://github.com/aniketsardar47/SEAL_AI.git
cd SEAL_AI/SEAL_AI
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

The inner `SEAL_AI` directory contains `run.py`. Run backend commands there so relative paths resolve correctly. On macOS or Linux, use `python3 -m venv .venv` and `source .venv/bin/activate`.

### 2. Prepare the local services

Start MongoDB at `mongodb://localhost:27017` and launch Ollama. If Ollama is not already running, run `ollama serve` in a separate terminal. Download the three models used by the default configuration.

```sh
ollama pull qwen2.5:14b-instruct-q4_K_M
ollama pull qwen2.5-coder:3b
ollama pull qwen2.5vl:3b
ollama list
```

The general assistant and file manager share the 14B model. If you choose a smaller model, set both overrides in [Configuration](#configuration).

### 3. Set local defaults and create a user

In the activated terminal, restrict file operations to the workspace and generate a signing key for this session.

```powershell
$env:SEAL_ALLOWED_ROOTS = Join-Path $PWD.Path 'workspace'
$env:SEAL_JWT_SECRET_KEY = python -c "import secrets; print(secrets.token_urlsafe(48))"
python -m backend.create_user
```

For Bash, the equivalent commands are

```bash
export SEAL_ALLOWED_ROOTS="$PWD/workspace"
export SEAL_JWT_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
python -m backend.create_user
```

Enter a name, email, password and role (`employee` or `admin`). Create the account once. The helper writes directly to the local `seal_ai.SEAL_AUTH` collection, even if you override the backend database settings.

> [!IMPORTANT]
> Startup also creates missing default admin and employee accounts from [auth.py](SEAL_AI/backend/auth.py). Replace the seed credentials or disable seeding before using sensitive data. Creating a personal account leaves the seeded accounts in place. Keep signing keys out of Git. Generating a new key invalidates existing tokens.

### 4. Launch the desktop app

Keep the virtual environment active and run these commands in the same terminal.

```sh
cd Client
npm ci
npm run dev
```

Vite starts on port 5173. Electron checks the API on port 8000 and launches Python if needed. Sign in with the account you created, start a new chat and ask “What is a stack? Give one example.” A reply confirms that sign-in, chat creation and model inference work together.

For subsequent launches, reactivate the environment, restore the session settings and run `npm run dev` from `Client`. Use `npm run desktop` to build the frontend and open it in Electron.

## How it works

```mermaid
flowchart TD
    UI["Electron + React"] --> API["FastAPI"]
    API --> DB["MongoDB accounts and chats"]
    API --> Router["Task router"]
    Router --> Vision["Vision"]
    Vision --> Code["Coding"]
    Router --> Code
    Router --> Files["File operations"]
    Router --> Chat["General chat"]
    KB["Knowledge search"] --> Chat
    Vision --> Models["Ollama"]
    Code --> Models
    Chat --> Models
    Files --> Workspace["Local workspace"]
```

The router uses the prompt, chat history and image availability to choose a task. For screenshot-to-code requests, the vision agent describes the image before the coding agent generates code. For general questions, the knowledge search ranks document chunks by matching terms and passes relevant excerpts to the general model.

The React client uses Tailwind CSS and Vite. FastAPI serves the API through Uvicorn and publishes progress through server-sent events. MongoDB stores users and chats. Uploaded files and knowledge documents live on disk.

## Configuration

Set backend variables in the shell that starts Python or Electron. Client settings belong in `Client/.env`.

| Variable | Default | Purpose |
| --- | --- | --- |
| `SEAL_GENERAL_MODEL` | `qwen2.5:14b-instruct-q4_K_M` | General and knowledge-based replies |
| `SEAL_FILE_MODEL` | `qwen2.5:14b-instruct-q4_K_M` | File operation planning |
| `SEAL_CODING_MODEL` | `qwen2.5-coder:3b` | Code generation |
| `SEAL_VISION_MODEL` | `qwen2.5vl:3b` | Image analysis |
| `SEAL_WORKSPACE` | `workspace` | Working directory, including the upload inbox |
| `SEAL_ALLOWED_ROOTS` | Platform-dependent | Semicolon-separated paths that replace the default roots |
| `SEAL_MONGODB_URI` | `mongodb://localhost:27017` | MongoDB connection |
| `SEAL_MONGODB_DB` | `seal_ai` | Database for accounts and chats |
| `SEAL_JWT_SECRET_KEY` | Built-in fallback | Override with a private signing key |
| `SEAL_PYTHON` | `python` on Windows, `python3` elsewhere | Interpreter Electron launches |
| `VITE_SEAL_API_URL` | `http://127.0.0.1:8000/api` | Client API base URL |

## Backend development

To see server logs directly, run `python run.py` from the inner `SEAL_AI` directory with the virtual environment active. Electron reuses the running backend. Open [interactive API docs](http://127.0.0.1:8000/docs) to inspect request formats.

| Endpoint | Purpose |
| --- | --- |
| `GET /api/health` | Check whether the HTTP server is responding |
| `POST /api/auth/login` | Exchange an email and password for a token |
| `POST /api/chats` | Create a conversation |
| `POST /api/run` | Start a task with a nonempty `task` and an existing `chat_id` |
| `GET /api/run/{sid}` | Check a run by session ID |
| `GET /api/stream` | Follow live events |
| `GET /api/kb/search` | Search the knowledge base |

### Tests

```sh
python -m pip install pytest
python -m pytest tests/test_chat_store.py
```

The included smoke test checks that user-scoped chat functions are callable. It does not exercise database isolation, model inference or the desktop UI.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| Electron cannot start Python | Set `SEAL_PYTHON` to the absolute path of the virtual environment's Python executable. Run `python run.py` directly to inspect startup errors. |
| The API is healthy but login fails | Check MongoDB and the user collection. The [health endpoint](http://127.0.0.1:8000/api/health) only confirms that the server responds. |
| Login instructions mention `--token` | The current launcher does not parse that flag. Use the email and password login screen. Leave `VITE_SEAL_AUTH_TOKEN` unset for normal sign-in. |
| Ollama cannot find a model | Compare `ollama list` with the configured tags. Pull the missing model or change its override and restart the backend. |
| A file is outside the allowed roots | Copy it into the workspace or explicitly allow its directory. Restart the backend after changing environment variables. |

## Source guide

- [Electron launcher](SEAL_AI/Client/electron/main.cjs) checks the API and starts the desktop window.
- [React client](SEAL_AI/Client/src/) contains the login, home, knowledge base and model management screens.
- [API routes](SEAL_AI/backend/routes.py) handle authentication, chats, tasks, files and events.
- [Task orchestration](SEAL_AI/backend/graph.py) coordinates agents and passes results between them.
- [Knowledge retrieval](SEAL_AI/backend/knowledge_base.py) splits documents and ranks matches.
- [Configuration](SEAL_AI/backend/config.py) defines model roles, paths and file types.
