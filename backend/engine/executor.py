from collections import deque
from datetime import datetime, timezone


class WorkflowExecutionError(Exception):
    pass


def execute_workflow(nodes, connections):
    """Execute a connected workflow using built-in operations."""

    if not nodes:
        raise WorkflowExecutionError("Workflow has no nodes.")

    node_map = {str(node["id"]): node for node in nodes}

    if len(node_map) != len(nodes):
        raise WorkflowExecutionError("Duplicate node IDs found.")

    triggers = [
        node for node in nodes
        if node.get("type") == "trigger"
    ]

    if len(triggers) != 1:
        raise WorkflowExecutionError(
            "Workflow must contain exactly one Trigger node."
        )

    graph = {node_id: [] for node_id in node_map}

    for connection in connections:
        source = str(connection.get("from", ""))
        target = str(connection.get("to", ""))

        if source not in node_map or target not in node_map:
            raise WorkflowExecutionError(
                "Connection refers to a missing node."
            )

        graph[source].append(target)

    start_id = str(triggers[0]["id"])

    # Find nodes reachable from the trigger.
    reachable = set()
    queue = deque([start_id])

    while queue:
        current = queue.popleft()

        if current in reachable:
            continue

        reachable.add(current)
        queue.extend(graph[current])

    # Topological ordering detects cycles.
    indegree = {node_id: 0 for node_id in reachable}

    for source in reachable:
        for target in graph[source]:
            if target in reachable:
                indegree[target] += 1

    queue = deque(
        node_id for node_id in reachable
        if indegree[node_id] == 0
    )

    order = []

    while queue:
        current = queue.popleft()
        order.append(current)

        for target in graph[current]:
            if target not in reachable:
                continue

            indegree[target] -= 1

            if indegree[target] == 0:
                queue.append(target)

    if len(order) != len(reachable):
        raise WorkflowExecutionError(
            "Workflow contains a connection cycle."
        )

    context = {"text": ""}
    logs = []
    results = []

    for node_id in order:
        node = node_map[node_id]
        node_type = node.get("type")
        instruction = str(node.get("instruction", "")).strip()

        try:
            if node_type == "trigger":
                message = "Workflow trigger started."

            elif node_type == "ai":
                raise WorkflowExecutionError(
                    "AI processing requires an AI provider configuration."
                )

            elif node_type == "condition":
                command, _, expected = instruction.partition(":")
                command = command.strip().lower()
                expected = expected.strip()

                value = str(context.get("text", ""))

                if command == "contains":
                    passed = expected in value
                elif command == "equals":
                    passed = value == expected
                elif command == "not_empty":
                    passed = bool(value.strip())
                else:
                    raise WorkflowExecutionError(
                        "Condition instruction must use contains:value, "
                        "equals:value or not_empty."
                    )

                context["condition"] = passed
                message = f"Condition evaluated: {passed}"

            elif node_type == "action":
                command, _, argument = instruction.partition(":")
                command = command.strip().lower()
                argument = argument.strip()

                value = str(context.get("text", ""))

                if command == "uppercase":
                    context["text"] = value.upper()
                elif command == "lowercase":
                    context["text"] = value.lower()
                elif command == "trim":
                    context["text"] = value.strip()
                elif command == "append":
                    context["text"] = value + argument
                elif command == "set":
                    context["text"] = argument
                else:
                    raise WorkflowExecutionError(
                        "Action must use uppercase, lowercase, "
                        "trim, append:text or set:text."
                    )

                message = "Action executed successfully."

            elif node_type == "approval":
                raise WorkflowExecutionError(
                    "Approval requires a human review interface."
                )

            else:
                raise WorkflowExecutionError(
                    f"Unsupported node type: {node_type}"
                )

            logs.append({
                "time": datetime.now(timezone.utc).isoformat(),
                "nodeId": node_id,
                "nodeName": node.get("title", node_type),
                "status": "completed",
                "message": message
            })

            results.append({
                "nodeId": node_id,
                "status": "completed"
            })

        except WorkflowExecutionError as error:
            logs.append({
                "time": datetime.now(timezone.utc).isoformat(),
                "nodeId": node_id,
                "nodeName": node.get("title", node_type),
                "status": "failed",
                "message": str(error)
            })

            return {
                "status": "failed",
                "logs": logs,
                "results": results,
                "output": context
            }

    return {
        "status": "completed",
        "logs": logs,
        "results": results,
        "output": context
    }