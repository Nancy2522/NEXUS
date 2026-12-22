# NEXUS — Workflow Intelligence

A visual workflow automation platform built with Python, FastAPI and a drag-and-drop workflow editor.

## Overview

NEXUS allows users to design, save, manage and execute workflows through a visual interface. It connects a browser-based workflow builder with a Python execution engine and REST API.

## Key Features

- Visual drag-and-drop workflow builder
- Node connections and property editing
- Workflow creation, editing, duplication and deletion
- Workflow autosave and backend synchronization
- Workflow execution engine
- Execution history and monitoring
- Analytics API
- Dark and light themes
- JSON-based local storage
- Automated backend tests

## Node Types

| Node | Purpose |
|------|---------|
| Trigger | Starts a workflow |
| AI Assistant | Supports AI-oriented processing |
| Condition | Evaluates conditions |
| Action | Performs supported operations |
| Approval | Represents human review |

## Technology Stack

**Frontend**
- HTML5
- CSS3
- JavaScript
- Browser LocalStorage

**Backend**
- Python
- FastAPI
- Uvicorn
- Pydantic

**Testing and Storage**
- Pytest
- JSON files

## Project Structure

```text
NEXUS/
├── backend/
│   ├── engine/
│   │   └── executor.py
│   ├── data/
│   └── main.py
├── frontend/
│   ├── workflow.html
│   ├── workflow.css
│   └── workflow.js
├── database/
├── documentation/
├── tests/
├── requirements.txt
└── README.md
```

## Getting Started

### 1. Clone the repository

```powershell
git clone https://github.com/Nancy2522/NEXUS.git
cd NEXUS
git switch production-readiness
```

### 2. Create a virtual environment

```powershell
python -m venv .venv
```

### 3. Install dependencies

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 4. Start the backend

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload
```

### 5. Open the frontend

Open `frontend/workflow.html` using the VS Code Live Server extension.

The backend should be running at:

http://127.0.0.1:8000

### 6. Open API documentation

http://127.0.0.1:8000/docs

## API Endpoints

| Method | Endpoint | Purpose |
|--------|----------|---------|
| GET | /health | Backend health check |
| GET | /api/v1/info | Project information |
| GET | /api/v1/workflows | List workflows |
| POST | /api/v1/workflows | Create workflow |
| PUT | /api/v1/workflows/{id} | Update workflow |
| DELETE | /api/v1/workflows/{id} | Delete workflow |
| POST | /api/v1/workflows/{id}/run | Execute workflow |
| GET | /api/v1/executions | Execution history |
| GET | /api/v1/analytics | Analytics statistics |

## Automated Testing

Run the test suite:

```powershell
.\.venv\Scripts\python.exe -m pytest tests -v
```

Latest verified result: 12 tests passed.

## Current Implementation and Limitations

- Trigger and supported Action operations execute locally.
- AI provider integration is not yet configured.
- Human approval requires a dedicated review interface.
- Conditional evaluation is implemented, but conditional branching is not yet supported.
- External application integrations are not currently configured.
- JSON storage is intended for local development and demonstration.

## Future Improvements

- Real AI provider integration
- Conditional workflow branching
- Human approval interface
- Database-backed persistence
- Advanced analytics and reporting
- External application integrations
- Authentication and role-based access
- Containerized deployment

## Project Goal

NEXUS aims to simplify workflow automation through a visual editor and a structured backend execution engine.

Built with Python, FastAPI, HTML, CSS and JavaScript.