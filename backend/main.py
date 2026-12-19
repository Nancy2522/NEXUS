from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import json
import uuid

app = FastAPI(
    title="NEXUS API",
    description="AI Powered Workflow Intelligence Platform",
    version="2.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

DATA_DIR = Path(__file__).resolve().parent / "data"
WORKFLOWS_FILE = DATA_DIR / "workflows.json"
EXECUTIONS_FILE = DATA_DIR / "executions.json"

DATA_DIR.mkdir(parents=True, exist_ok=True)


def read_data(path: Path) -> list:
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except (json.JSONDecodeError, OSError):
        return []


def write_data(path: Path, data: list):
    path.write_text(
        json.dumps(data, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )


class WorkflowInput(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    description: str = Field(default="", max_length=500)
    nodes: list[dict[str, Any]] = Field(default_factory=list)
    connections: list[dict[str, Any]] = Field(default_factory=list)


class AIRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=5000)


def find_workflow(workflow_id: str):
    workflows = read_data(WORKFLOWS_FILE)
    for workflow in workflows:
        if workflow.get("id") == workflow_id:
            return workflows, workflow
    raise HTTPException(status_code=404, detail="Workflow not found")


@app.get("/")
def home():
    return {
        "project": "NEXUS",
        "message": "Welcome to NEXUS",
        "status": "Running",
        "version": "2.0.0"
    }


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "timestamp": datetime.now(timezone.utc).isoformat()
    }


@app.get("/api/v1/info")
def project_info():
    return {
        "name": "NEXUS",
        "version": "2.0.0",
        "features": [
            "Visual Workflow Builder",
            "Workflow Management",
            "Workflow Validation",
            "Execution Monitoring",
            "Execution History",
            "JSON Import and Export",
            "AI Integration Structure"
        ]
    }


# WORKFLOW MANAGEMENT

@app.get("/api/v1/workflows")
def get_workflows():
    return read_data(WORKFLOWS_FILE)


@app.post("/api/v1/workflows", status_code=201)
def create_workflow(payload: WorkflowInput):
    workflows = read_data(WORKFLOWS_FILE)
    now = datetime.now(timezone.utc).isoformat()

    workflow = {
        "id": str(uuid.uuid4()),
        "name": payload.name.strip(),
        "description": payload.description,
        "nodes": payload.nodes,
        "connections": payload.connections,
        "createdAt": now,
        "updatedAt": now
    }

    workflows.append(workflow)
    write_data(WORKFLOWS_FILE, workflows)
    return workflow


@app.get("/api/v1/workflows/{workflow_id}")
def get_workflow(workflow_id: str):
    _, workflow = find_workflow(workflow_id)
    return workflow


@app.put("/api/v1/workflows/{workflow_id}")
def update_workflow(workflow_id: str, payload: WorkflowInput):
    workflows, workflow = find_workflow(workflow_id)

    workflow.update({
        "name": payload.name.strip(),
        "description": payload.description,
        "nodes": payload.nodes,
        "connections": payload.connections,
        "updatedAt": datetime.now(timezone.utc).isoformat()
    })

    write_data(WORKFLOWS_FILE, workflows)
    return workflow


@app.delete("/api/v1/workflows/{workflow_id}")
def delete_workflow(workflow_id: str):
    workflows, workflow = find_workflow(workflow_id)
    workflows.remove(workflow)
    write_data(WORKFLOWS_FILE, workflows)
    return {"success": True, "deletedId": workflow_id}


# VALIDATION

@app.post("/api/v1/workflows/validate")
def validate_workflow(payload: WorkflowInput):
    errors = []
    nodes = payload.nodes
    connections = payload.connections

    if not nodes:
        errors.append("Add at least one node.")

    node_ids = {
        str(node.get("id"))
        for node in nodes
        if node.get("id") is not None
    }

    if len(node_ids) != len(nodes):
        errors.append("Every node must have a unique ID.")

    for connection in connections:
        source = str(connection.get("from", connection.get("source", "")))
        target = str(connection.get("to", connection.get("target", "")))

        if source not in node_ids or target not in node_ids:
            errors.append("A connection refers to a missing node.")

        if source == target:
            errors.append("A node cannot connect to itself.")

    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "nodeCount": len(nodes),
        "connectionCount": len(connections)
    }


# EXECUTION MONITORING
# Current execution is a simulation, not real third-party AI processing.

@app.post("/api/v1/workflows/{workflow_id}/run")
def run_workflow(workflow_id: str):
    _, workflow = find_workflow(workflow_id)

    nodes = workflow.get("nodes", [])
    connections = workflow.get("connections", [])

    if not nodes:
        raise HTTPException(
            status_code=400,
            detail="Cannot run an empty workflow."
        )

    execution = {
        "id": str(uuid.uuid4()),
        "workflowId": workflow_id,
        "workflowName": workflow["name"],
        "status": "completed",
        "mode": "simulation",
        "nodeCount": len(nodes),
        "connectionCount": len(connections),
        "logs": [
            {
                "time": datetime.now(timezone.utc).isoformat(),
                "message": f"Simulation completed for {len(nodes)} nodes."
            }
        ],
        "startedAt": datetime.now(timezone.utc).isoformat(),
        "finishedAt": datetime.now(timezone.utc).isoformat()
    }

    executions = read_data(EXECUTIONS_FILE)
    executions.insert(0, execution)
    write_data(EXECUTIONS_FILE, executions)

    return execution


@app.get("/api/v1/executions")
def get_executions():
    return read_data(EXECUTIONS_FILE)


@app.get("/api/v1/analytics")
def get_analytics():
    workflows = read_data(WORKFLOWS_FILE)
    executions = read_data(EXECUTIONS_FILE)

    successful = sum(
        1 for item in executions
        if item.get("status") == "completed"
    )
    failed = sum(
        1 for item in executions
        if item.get("status") == "failed"
    )

    return {
        "totalWorkflows": len(workflows),
        "totalExecutions": len(executions),
        "successfulRuns": successful,
        "failedRuns": failed
    }


# AI INTEGRATION PLACEHOLDER

@app.post("/api/v1/ai/generate")
def generate_with_ai(payload: AIRequest):
    raise HTTPException(
        status_code=503,
        detail=(
            "AI provider is not configured yet. "
            "Configure an API provider and environment key to enable AI generation."
        )
    )