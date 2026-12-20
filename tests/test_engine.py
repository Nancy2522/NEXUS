import pytest

from backend.engine.executor import (
    execute_workflow,
    WorkflowExecutionError
)


def test_basic_workflow_execution():
    nodes = [
        {
            "id": "1",
            "type": "trigger",
            "title": "Start"
        },
        {
            "id": "2",
            "type": "action",
            "title": "Set Text",
            "instruction": "set:Hello NEXUS"
        }
    ]

    connections = [
        {"from": "1", "to": "2"}
    ]

    result = execute_workflow(nodes, connections)

    assert result["status"] == "completed"
    assert result["output"]["text"] == "Hello NEXUS"


def test_workflow_without_nodes():
    with pytest.raises(WorkflowExecutionError):
        execute_workflow([], [])


def test_workflow_without_trigger():
    nodes = [
        {
            "id": "1",
            "type": "action",
            "instruction": "set:Hello"
        }
    ]

    with pytest.raises(WorkflowExecutionError):
        execute_workflow(nodes, [])


def test_duplicate_node_ids():
    nodes = [
        {"id": "1", "type": "trigger"},
        {"id": "1", "type": "action"}
    ]

    with pytest.raises(WorkflowExecutionError):
        execute_workflow(nodes, [])