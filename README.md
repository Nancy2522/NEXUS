NEXUS — Workflow Intelligence

An advanced workflow automation platform designed to create, manage, execute, and monitor workflows through a visual interface.

Overview

NEXUS is a Python-based workflow automation project that combines a visual workflow builder with a FastAPI backend. Users can create workflows using different node types, connect them, save them, and monitor their execution.

Key Features

- Visual Workflow Builder — Create workflows using drag-and-drop nodes.
- Workflow Management — Create, edit, save, duplicate, and delete workflows.
- Workflow Execution Engine — Execute connected workflows.
- Execution Monitoring — View execution status, logs, and results.
- Analytics Dashboard API — Track workflows and execution statistics.
- Dark & Light Mode — Switch between interface themes.
- Local Data Storage — Store workflow and execution records in JSON files.

Node Types

Node| Purpose
Trigger| Starts a workflow
AI Assistant| Designed for AI-powered processing
Condition| Evaluates conditions
Action| Performs text operations
Approval| Designed for human review

Technology Stack

Frontend

- HTML
- CSS
- JavaScript

Backend

- Python
- FastAPI
- Uvicorn
- Pydantic

Storage

- JSON
- Browser LocalStorage

Project Structure

NEXUS/
│
├── backend/
│   ├── engine/
│   │   └── executor.py
│   ├── data/
│   └── main.py
│
├── frontend/
│   ├── workflow.html
│   ├── workflow.css
│   └── workflow.js
│
├── database/
├── documentation/
├── tests/
├── .venv/
└── README.md

Getting Started

1. Clone the repository

git clone YOUR_GITHUB_REPOSITORY_URL
cd NEXUS

2. Install dependencies

pip install fastapi uvicorn

3. Start the backend

python -m uvicorn backend.main:app --reload

4. Open API documentation

Visit:

"http://127.0.0.1:8000/docs"

API Endpoints

Method| Endpoint| Purpose
GET| "/health"| Backend health check
GET| "/api/v1/info"| Project information
GET| "/api/v1/workflows"| List workflows
POST| "/api/v1/workflows"| Create workflow
PUT| "/api/v1/workflows/{id}"| Update workflow
DELETE| "/api/v1/workflows/{id}"| Delete workflow
POST| "/api/v1/workflows/{id}/run"| Execute workflow
GET| "/api/v1/executions"| Execution history
GET| "/api/v1/analytics"| Analytics statistics

Current Implementation & Limitations

- Trigger and supported Action operations can execute locally.
- AI processing requires an AI provider configuration.
- Human approval functionality requires an approval interface.
- Condition evaluation is implemented, but conditional branching is not yet supported.
- External service integrations are not currently configured.

Future Improvements

- AI provider integration.
- Conditional workflow branching.
- Human approval interface.
- More workflow node types.
- Advanced analytics and reporting.
- External application integrations.

Project Goal

NEXUS aims to simplify workflow automation through a visual, user-friendly interface and a structured backend execution engine.

Built with Python, FastAPI, HTML, CSS and JavaScript.