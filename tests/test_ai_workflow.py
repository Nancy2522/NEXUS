from backend.engine.executor import execute_workflow


def test_ai_uses_previous_node_output():
    nodes = [
        {"id": "1", "type": "trigger"},
        {
            "id": "2",
            "type": "action",
            "config": {"operation": "set:Hello NEXUS"}
        },
        {"id": "3", "type": "ai"}
    ]

    connections = [
        {"from": "1", "to": "2"},
        {"from": "2", "to": "3"}
    ]

    result = execute_workflow(nodes, connections)

    assert result["status"] == "completed"
    assert result["output"]["text"] == (
        "Mock AI response: Hello NEXUS"
    )


def test_ai_rejects_empty_prompt():
    nodes = [
        {"id": "1", "type": "trigger"},
        {"id": "2", "type": "ai"}
    ]

    connections = [{"from": "1", "to": "2"}]

    result = execute_workflow(nodes, connections)

    assert result["status"] == "failed"
    assert "AI prompt is empty" in result["error"]

def test_ai_output_reaches_next_action():
    nodes = [
        {"id": "1", "type": "trigger"},
        {
            "id": "2",
            "type": "action",
            "config": {"operation": "set:Hello NEXUS"}
        },
        {"id": "3", "type": "ai"},
        {
            "id": "4",
            "type": "action",
            "config": {"operation": "uppercase"}
        }
    ]

    connections = [
        {"from": "1", "to": "2"},
        {"from": "2", "to": "3"},
        {"from": "3", "to": "4"}
    ]

    result = execute_workflow(nodes, connections)

    assert result["status"] == "completed"
    assert result["output"]["text"] == (
        "MOCK AI RESPONSE: HELLO NEXUS"
    )
def test_ai_uses_instruction():
    nodes = [
        {"id": "1", "type": "trigger"},
        {
            "id": "2",
            "type": "action",
            "config": {"operation": "set:Hello from NEXUS"}
        },
        {
            "id": "3",
            "type": "ai",
            "config": {"instruction": "Keep the response short."}
        }
    ]

    connections = [
        {"from": "1", "to": "2"},
        {"from": "2", "to": "3"}
    ]

    result = execute_workflow(nodes, connections)

    assert result["status"] == "completed"
    assert result["output"]["text"] == (
        "Mock AI response: Hello from NEXUS\n"
        "Instruction: Keep the response short."
    )