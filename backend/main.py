from datetime import datetime, timezone
from pathlib import Path
from threading import RLock
from typing import Any
import json
import os
import tempfile
import uuid

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, field_validator

try:
    from .engine.executor import execute_workflow, WorkflowExecutionError
except ImportError:
    from engine.executor import execute_workflow, WorkflowExecutionError


# --------------------------------------------------
# APPLICATION
# --------------------------------------------------

app = FastAPI(
    title="NEXUS API",
    description="NEXUS Workflow Intelligence Platform",
    version="4.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"

WORKFLOWS_FILE = DATA_DIR / "workflows.json"
EXECUTIONS_FILE = DATA_DIR / "executions.json"

DATA_DIR.mkdir(parents=True, exist_ok=True)

storage_lock = RLock()
MAX_EXECUTIONS = 500


# --------------------------------------------------
# UTILITIES
# --------------------------------------------------

def now():
    return datetime.now(timezone.utc).isoformat()


def new_id():
    return str(uuid.uuid4())


def read_data(path: Path) -> list:
    with storage_lock:
        if not path.exists():
            return []

        try:
            data = json.loads(path.read_text(encoding="utf-8"))

            if not isinstance(data, list):
                raise ValueError("Stored JSON must contain a list.")

            return data

        except (json.JSONDecodeError, OSError, ValueError) as error:
            raise HTTPException(
                status_code=500,
                detail=f"Storage read error in {path.name}. "
                       "Existing data was not modified."
            ) from error


def write_data(path: Path, data: list):
    with storage_lock:
        temporary_path = None

        try:
            path.parent.mkdir(parents=True, exist_ok=True)

            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=path.parent,
                suffix=".tmp",
                delete=False
            ) as temporary_file:

                json.dump(
                    data,
                    temporary_file,
                    indent=2,
                    ensure_ascii=False
                )

                temporary_file.flush()
                os.fsync(temporary_file.fileno())
                temporary_path = Path(temporary_file.name)

            temporary_path.replace(path)

        except (OSError, TypeError, ValueError) as error:
            if temporary_path and temporary_path.exists():
                temporary_path.unlink(missing_ok=True)

            raise HTTPException(
                status_code=500,
                detail="Unable to safely save application data."
            ) from error


def save_execution(execution: dict):
    executions = read_data(EXECUTIONS_FILE)
    executions.insert(0, execution)
    write_data(EXECUTIONS_FILE, executions[:MAX_EXECUTIONS])


# --------------------------------------------------
# SCHEMAS
# --------------------------------------------------

class WorkflowInput(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    description: str = Field(default="", max_length=500)
    nodes: list[dict[str, Any]] = Field(default_factory=list)
    connections: list[dict[str, Any]] = Field(default_factory=list)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value):
        value = value.strip()

        if not value:
            raise ValueError("Workflow name cannot be empty.")

        return value

    @field_validator("nodes")
    @classmethod
    def validate_nodes_format(cls, value):
        if len(value) > 200:
            raise ValueError("A workflow cannot contain more than 200 nodes.")

        return value

    @field_validator("connections")
    @classmethod
    def validate_connections_format(cls, value):
        if len(value) > 500:
            raise ValueError(
                "A workflow cannot contain more than 500 connections."
            )

        return value


class AIRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=5000)

    @field_validator("prompt")
    @classmethod
    def validate_prompt(cls, value):
        value = value.strip()

        if not value:
            raise ValueError("Prompt cannot be empty.")

        return value


# --------------------------------------------------
# WORKFLOW HELPERS
# --------------------------------------------------

def find_workflow(workflow_id: str):
    workflows = read_data(WORKFLOWS_FILE)

    for workflow in workflows:
        if str(workflow.get("id")) == workflow_id:
            return workflows, workflow

    raise HTTPException(
        status_code=404,
        detail="Workflow not found."
    )


def validate_workflow_data(nodes, connections):
    errors = []

    if not nodes:
        return ["Add at least one node."]

    node_ids = []

    for index, node in enumerate(nodes):
        if not isinstance(node, dict):
            errors.append(f"Node {index + 1} must be an object.")
            continue

        node_id = node.get("id")
        node_type = node.get("type")

        if node_id is None or str(node_id).strip() == "":
            errors.append(f"Node {index + 1} is missing an ID.")
            continue

        node_ids.append(str(node_id))

        if node_type not in {
            "trigger", "ai", "condition", "action", "approval"
        }:
            errors.append(
                f"Node {node_id} has an unsupported node type."
            )

    if len(node_ids) != len(set(node_ids)):
        errors.append("Every node must have a unique ID.")

    if len(node_ids) == len(nodes):
        trigger_count = sum(
            1 for node in nodes if node.get("type") == "trigger"
        )

        if trigger_count != 1:
            errors.append(
                "A workflow must contain exactly one trigger."
            )

    known_ids = set(node_ids)
    edges = set()

    for index, connection in enumerate(connections):
        if not isinstance(connection, dict):
            errors.append(
                f"Connection {index + 1} must be an object."
            )
            continue

        source = str(
            connection.get("from", connection.get("source", ""))
        )
        target = str(
            connection.get("to", connection.get("target", ""))
        )

        if source not in known_ids or target not in known_ids:
            errors.append(
                f"Connection {index + 1} references a missing node."
            )
            continue

        if source == target:
            errors.append(
                f"Connection {index + 1} cannot connect a node to itself."
            )

        edge = (source, target)

        if edge in edges:
            errors.append(
                f"Duplicate connection from {source} to {target}."
            )

        edges.add(edge)

    return errors


# --------------------------------------------------
# BASIC ROUTES
# --------------------------------------------------

@app.get("/")
def home():
    return {
        "project": "NEXUS",
        "message": "Welcome to NEXUS",
        "status": "Running",
        "version": "4.0.0"
    }


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "timestamp": now()
    }


@app.get("/api/v1/info")
def project_info():
    return {
        "name": "NEXUS",
        "version": "4.0.0",
        "features": [
            "Visual Workflow Builder",
            "Workflow Management",
            "Workflow Validation",
            "Node Execution Engine",
            "Execution Monitoring",
            "Execution History",
            "Workflow Analytics",
            "JSON Import and Export",
            "Safe Atomic Storage",
            "AI Integration Structure"
        ]
    }


# --------------------------------------------------
# WORKFLOW MANAGEMENT
# --------------------------------------------------

@app.get("/api/v1/workflows")
def get_workflows():
    return read_data(WORKFLOWS_FILE)


@app.post("/api/v1/workflows", status_code=201)
def create_workflow(payload: WorkflowInput):
    workflows = read_data(WORKFLOWS_FILE)

    workflow = {
        "id": new_id(),
        "name": payload.name,
        "description": payload.description,
        "nodes": payload.nodes,
        "connections": payload.connections,
        "createdAt": now(),
        "updatedAt": now()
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
        "name": payload.name,
        "description": payload.description,
        "nodes": payload.nodes,
        "connections": payload.connections,
        "updatedAt": now()
    })

    write_data(WORKFLOWS_FILE, workflows)

    return workflow


@app.delete("/api/v1/workflows/{workflow_id}")
def delete_workflow(workflow_id: str):
    workflows, workflow = find_workflow(workflow_id)

    workflows.remove(workflow)
    write_data(WORKFLOWS_FILE, workflows)

    return {
        "success": True,
        "deletedId": workflow_id
    }


# --------------------------------------------------
# WORKFLOW VALIDATION
# --------------------------------------------------

@app.post("/api/v1/workflows/validate")
def validate_workflow(payload: WorkflowInput):
    errors = validate_workflow_data(
        payload.nodes,
        payload.connections
    )

    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "nodeCount": len(payload.nodes),
        "connectionCount": len(payload.connections)
    }


# --------------------------------------------------
# WORKFLOW EXECUTION
# --------------------------------------------------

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

    validation_errors = validate_workflow_data(
        nodes,
        connections
    )

    if validation_errors:
        raise HTTPException(
            status_code=400,
            detail=validation_errors
        )

    started_at = now()

    try:
        result = execute_workflow(nodes, connections)

    except WorkflowExecutionError as error:
        result = {
            "status": "failed",
            "logs": [{
                "time": now(),
                "status": "failed",
                "message": str(error)
            }],
            "results": [],
            "output": {"text": ""},
            "error": str(error)
        }

    except Exception:
        # Do not expose internal exception details to API clients.
        result = {
            "status": "failed",
            "logs": [{
                "time": now(),
                "status": "failed",
                "message": "An unexpected execution error occurred."
            }],
            "results": [],
            "output": {"text": ""},
            "error": "Unexpected execution error."
        }

    execution = {
        "id": new_id(),
        "workflowId": workflow_id,
        "workflowName": workflow["name"],
        "status": result.get("status", "failed"),
        "mode": "local",
        "nodeCount": len(nodes),
        "connectionCount": len(connections),
        "logs": result.get("logs", []),
        "results": result.get("results", []),
        "output": result.get("output", {}),
        "error": result.get("error"),
        "startedAt": started_at,
        "finishedAt": now()
    }

    save_execution(execution)

    return execution


# --------------------------------------------------
# EXECUTION HISTORY
# --------------------------------------------------

@app.get("/api/v1/executions")
def get_executions(
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0)
):
    executions = read_data(EXECUTIONS_FILE)

    return executions[offset:offset + limit]


@app.get("/api/v1/executions/{execution_id}")
def get_execution(execution_id: str):
    executions = read_data(EXECUTIONS_FILE)

    for execution in executions:
        if execution.get("id") == execution_id:
            return execution

    raise HTTPException(
        status_code=404,
        detail="Execution not found."
    )


# --------------------------------------------------
# ANALYTICS
# --------------------------------------------------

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

    total = len(executions)

    return {
        "totalWorkflows": len(workflows),
        "totalExecutions": total,
        "successfulRuns": successful,
        "failedRuns": failed,
        "successRate": round(
            successful / total * 100, 2
        ) if total else 0,
        "failureRate": round(
            failed / total * 100, 2
        ) if total else 0
    }


# --------------------------------------------------
# AI INTEGRATION
# --------------------------------------------------

@app.post("/api/v1/ai/generate")
def generate_with_ai(payload: AIRequest):
    raise HTTPException(
        status_code=503,
        detail=(
            "AI provider integration is not configured. "
            "Configure a supported provider and API key "
            "before enabling AI generation."
        )
    )