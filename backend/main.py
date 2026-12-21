from datetime import datetime, timezone
from typing import Any
import uuid
import sqlite3
import re

import jwt

from fastapi import (
    FastAPI,
    HTTPException,
    Query,
    Depends,
    status,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field, field_validator

try:
    from .engine.executor import execute_workflow, WorkflowExecutionError
    from .database import connection as database
    from . import auth
except ImportError:
    from engine.executor import execute_workflow, WorkflowExecutionError
    from database import connection as database
    import auth


# --------------------------------------------------
# APPLICATION
# --------------------------------------------------

app = FastAPI(
    title="NEXUS API",
    description="NEXUS Workflow Intelligence Platform",
    version="6.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


def now():
    return datetime.now(timezone.utc).isoformat()


def new_id():
    return str(uuid.uuid4())


database.init_database()

security = HTTPBearer(auto_error=False)


# --------------------------------------------------
# AUTHENTICATION SCHEMAS
# --------------------------------------------------

class SignupInput(BaseModel):
    email: str = Field(min_length=5, max_length=254)
    password: str = Field(min_length=8, max_length=128)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value):
        value = value.strip().lower()

        if not re.fullmatch(
            r"[^@\s]+@[^@\s]+\.[^@\s]+",
            value
        ):
            raise ValueError("Enter a valid email address.")

        return value


class LoginInput(BaseModel):
    email: str = Field(min_length=5, max_length=254)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value):
        return value.strip().lower()


# --------------------------------------------------
# WORKFLOW SCHEMAS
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
    def validate_nodes(cls, value):
        if len(value) > 200:
            raise ValueError("Maximum 200 nodes allowed.")
        return value

    @field_validator("connections")
    @classmethod
    def validate_connections(cls, value):
        if len(value) > 500:
            raise ValueError("Maximum 500 connections allowed.")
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
# AUTHENTICATION HELPERS
# --------------------------------------------------

def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id = auth.verify_access_token(credentials.credentials)

    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = database.get_user_by_id(user_id)

    if user is None or not user["is_active"]:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is unavailable.",
        )

    return user


def public_user(user):
    return {
        "id": user["id"],
        "email": user["email"],
        "createdAt": user["created_at"],
    }


# --------------------------------------------------
# AUTHENTICATION ROUTES
# --------------------------------------------------

@app.post("/api/v1/auth/signup", status_code=201)
def signup(payload: SignupInput):
    existing_user = database.get_user_by_email(payload.email)

    if existing_user:
        raise HTTPException(
            status_code=409,
            detail="An account with this email already exists."
        )

    user_id = new_id()
    password_digest = auth.hash_password(payload.password)

    try:
        database.create_user(
            user_id,
            payload.email,
            password_digest,
            now()
        )
    except sqlite3.IntegrityError as error:
        raise HTTPException(
            status_code=409,
            detail="An account with this email already exists."
        ) from error

    user = database.get_user_by_id(user_id)

    return {
        "message": "Account created successfully.",
        "user": public_user(user)
    }


@app.post("/api/v1/auth/login")
def login(payload: LoginInput):
    user = database.get_user_by_email(payload.email)

    if (
        user is None
        or not user["is_active"]
        or not auth.verify_password(
            payload.password,
            user["password_hash"]
        )
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password."
        )

    access_token = auth.create_access_token(user["id"])

    return {
        "message": "Login successful.",
        "access_token": access_token,
        "token_type": "bearer",
        "expires_in": auth.TOKEN_EXPIRE_MINUTES * 60,
        "user": public_user(user)
    }


@app.get("/api/v1/auth/me")
def get_my_profile(
    current_user: dict = Depends(get_current_user)
):
    return {
        "authenticated": True,
        "user": public_user(current_user)
    }


# --------------------------------------------------
# WORKFLOW VALIDATION
# --------------------------------------------------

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
        "version": "6.0.0"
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
        "version": "6.0.0",
        "features": [
            "Visual Workflow Builder",
            "Workflow Management",
            "Workflow Validation",
            "Node Execution Engine",
            "Execution Monitoring",
            "Execution History",
            "Workflow Analytics",
            "JSON Import and Export",
            "SQLite Database",
            "Automatic JSON Migration",
            "User Signup and Login",
            "Argon2 Password Hashing",
            "JWT Authentication",
            "Protected User Profile",
            "AI Integration Structure"
        ]
    }


# --------------------------------------------------
# WORKFLOW MANAGEMENT
# --------------------------------------------------

@app.get("/api/v1/workflows")
def get_workflows():
    return database.get_workflows()


@app.post("/api/v1/workflows", status_code=201)
def create_workflow(payload: WorkflowInput):
    timestamp = now()

    workflow = {
        "id": new_id(),
        "name": payload.name,
        "description": payload.description,
        "nodes": payload.nodes,
        "connections": payload.connections,
        "createdAt": timestamp,
        "updatedAt": timestamp
    }

    try:
        database.create_workflow(workflow)
    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail="Unable to create workflow."
        ) from error

    return workflow


@app.get("/api/v1/workflows/{workflow_id}")
def get_workflow(workflow_id: str):
    workflow = database.get_workflow(workflow_id)

    if workflow is None:
        raise HTTPException(
            status_code=404,
            detail="Workflow not found."
        )

    return workflow


@app.put("/api/v1/workflows/{workflow_id}")
def update_workflow(workflow_id: str, payload: WorkflowInput):
    workflow = database.get_workflow(workflow_id)

    if workflow is None:
        raise HTTPException(
            status_code=404,
            detail="Workflow not found."
        )

    workflow.update({
        "name": payload.name,
        "description": payload.description,
        "nodes": payload.nodes,
        "connections": payload.connections,
        "updatedAt": now()
    })

    try:
        database.update_workflow(workflow_id, workflow)
    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail="Unable to update workflow."
        ) from error

    return workflow


@app.delete("/api/v1/workflows/{workflow_id}")
def delete_workflow(workflow_id: str):
    deleted = database.delete_workflow(workflow_id)

    if not deleted:
        raise HTTPException(
            status_code=404,
            detail="Workflow not found."
        )

    return {
        "success": True,
        "deletedId": workflow_id
    }


# --------------------------------------------------
# VALIDATION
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
# EXECUTION
# --------------------------------------------------

@app.post("/api/v1/workflows/{workflow_id}/run")
def run_workflow(workflow_id: str):
    workflow = database.get_workflow(workflow_id)

    if workflow is None:
        raise HTTPException(
            status_code=404,
            detail="Workflow not found."
        )

    nodes = workflow.get("nodes", [])
    connections = workflow.get("connections", [])

    if not nodes:
        raise HTTPException(
            status_code=400,
            detail="Cannot run an empty workflow."
        )

    errors = validate_workflow_data(nodes, connections)

    if errors:
        raise HTTPException(status_code=400, detail=errors)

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

    try:
        database.save_execution(execution)
    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail="Execution finished but could not be saved."
        ) from error

    return execution


# --------------------------------------------------
# EXECUTION HISTORY
# --------------------------------------------------

@app.get("/api/v1/executions")
def get_executions(
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0)
):
    return database.get_executions(limit, offset)


@app.get("/api/v1/executions/{execution_id}")
def get_execution(execution_id: str):
    execution = database.get_execution(execution_id)

    if execution is None:
        raise HTTPException(
            status_code=404,
            detail="Execution not found."
        )

    return execution


# --------------------------------------------------
# ANALYTICS
# --------------------------------------------------

@app.get("/api/v1/analytics")
def get_analytics():
    workflows = database.get_workflows()
    executions = database.get_executions(limit=500, offset=0)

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
        "successRate": round(successful / total * 100, 2) if total else 0,
        "failureRate": round(failed / total * 100, 2) if total else 0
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