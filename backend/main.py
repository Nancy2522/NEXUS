from fastapi import FastAPI
from datetime import datetime, timezone

app = FastAPI(
    title="NEXUS API",
    description="AI Powered Workflow Intelligence Platform",
    version="1.0.0"
)

@app.get("/")
def home():
    return {
        "project": "NEXUS",
        "message": "Welcome to NEXUS",
        "status": "Running"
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
        "version": "1.0.0",
        "features": [
            "Visual Workflow Builder",
            "AI Workflow Generator",
            "Execution Monitoring",
            "Workflow Analytics"
        ]
    }