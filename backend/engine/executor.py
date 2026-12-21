from collections import defaultdict, deque
from datetime import datetime, timezone

from ..ai.provider import get_ai_provider


class WorkflowExecutionError(Exception):
    pass


def execute_workflow(nodes, connections):
    """Validate and execute a workflow using supported local operations."""

    if not isinstance(nodes, list) or not nodes:
        raise WorkflowExecutionError(
            "Workflow must contain at least one node."
        )

    if not isinstance(connections, list):
        raise WorkflowExecutionError(
            "Connections must be a list."
        )

    node_map = {}

    for node in nodes:
        if not isinstance(node, dict) or not node.get("id"):
            raise WorkflowExecutionError(
                "Every node must have an ID."
            )

        node_id = str(node["id"])

        if node_id in node_map:
            raise WorkflowExecutionError(
                f"Duplicate node ID: {node_id}"
            )

        node_map[node_id] = node

    triggers = [
        node_id
        for node_id, node in node_map.items()
        if node.get("type") == "trigger"
    ]

    if len(triggers) != 1:
        raise WorkflowExecutionError(
            "A workflow must contain exactly one trigger."
        )

    graph = defaultdict(list)
    indegree = {node_id: 0 for node_id in node_map}

    for connection in connections:
        if not isinstance(connection, dict):
            raise WorkflowExecutionError(
                "Invalid connection format."
            )

        source = str(connection.get("from", ""))
        target = str(connection.get("to", ""))

        if source not in node_map or target not in node_map:
            raise WorkflowExecutionError(
                "A connection references a missing node."
            )

        if source == target:
            raise WorkflowExecutionError(
                "A node cannot connect to itself."
            )

        graph[source].append(target)
        indegree[target] += 1

    # Topological ordering
    queue = deque(
        node_id
        for node_id, degree in indegree.items()
        if degree == 0
    )

    order = []

    while queue:
        current = queue.popleft()
        order.append(current)

        for neighbour in graph[current]:
            indegree[neighbour] -= 1

            if indegree[neighbour] == 0:
                queue.append(neighbour)

    if len(order) != len(node_map):
        raise WorkflowExecutionError(
            "Workflow contains a cycle."
        )

    # Ensure every node is reachable from the trigger.
    reachable = set()
    queue = deque([triggers[0]])

    while queue:
        current = queue.popleft()

        if current in reachable:
            continue

        reachable.add(current)
        queue.extend(graph[current])

    if len(reachable) != len(node_map):
        raise WorkflowExecutionError(
            "Every node must be connected to the trigger."
        )

    context = {"value": ""}
    logs = []
    results = []

    for node_id in order:
        node = node_map[node_id]
        node_type = node.get("type")
        title = node.get("title") or node_type or "Unknown node"

        config = node.get("config", {})

        if not isinstance(config, dict):
            config = {}

        instruction = str(
            config.get("instruction")
            or node.get("instruction")
            or node.get("description")
            or ""
        )

        try:
            if node_type == "trigger":
                message = "Workflow triggered."

            elif node_type == "action":
                operation = str(
                    config.get("operation")
                    or config.get("action")
                    or instruction
                    or "trim"
                ).strip()

                value = str(context.get("value", ""))

                if operation == "uppercase":
                    context["value"] = value.upper()

                elif operation == "lowercase":
                    context["value"] = value.lower()

                elif operation == "trim":
                    context["value"] = value.strip()

                elif operation.startswith("append:"):
                    context["value"] = value + operation[7:]

                elif operation.startswith("set:"):
                    context["value"] = operation[4:]

                else:
                    raise WorkflowExecutionError(
                        f"Unsupported action: {operation}"
                    )

                message = f"Action completed: {operation}"

            elif node_type == "condition":
                condition = str(
                    config.get("condition")
                    or instruction
                    or "not_empty"
                ).strip()

                value = str(context.get("value", ""))

                if condition == "not_empty":
                    passed = bool(value.strip())

                elif condition.startswith("contains:"):
                    passed = condition[9:] in value

                elif condition.startswith("equals:"):
                    passed = value == condition[7:]

                else:
                    raise WorkflowExecutionError(
                        f"Unsupported condition: {condition}"
                    )

                context["condition_passed"] = passed
                message = f"Condition evaluated: {passed}"

            elif node_type == "ai":
                # Prefer an explicit prompt; otherwise use
                # the output from the previous node.
                prompt = str(
                    config.get("prompt")
                    or node.get("prompt")
                    or context.get("value", "")
                ).strip()

                if not prompt:
                    raise WorkflowExecutionError(
                        "AI prompt is empty. Set a prompt "
                        "or provide input from a previous node."
                    )

                provider = get_ai_provider()

                try:
                    response = provider.generate(
                        prompt=prompt,
                        instruction=instruction
                    )
                except ValueError as error:
                    raise WorkflowExecutionError(
                        str(error)
                    ) from error

                context["value"] = response.output
                context["ai_provider"] = response.provider
                context["ai_model"] = response.model

                message = (
                    f"AI completed using {response.provider} "
                    f"({response.model})."
                )

            elif node_type == "approval":
                raise WorkflowExecutionError(
                    "Approval requires a human review interface."
                )

            else:
                raise WorkflowExecutionError(
                    f"Unsupported node type: {node_type}"
                )

            logs.append({
                "node_id": node_id,
                "node": title,
                "status": "completed",
                "message": message
            })

            results.append({
                "node_id": node_id,
                "type": node_type,
                "output": context.get("value", ""),
                "condition_passed": context.get(
                    "condition_passed"
                )
            })

        except WorkflowExecutionError as error:
            logs.append({
                "node_id": node_id,
                "node": title,
                "status": "failed",
                "message": str(error)
            })

            return {
                "status": "failed",
                "logs": logs,
                "results": results,
                "output": context.get("value", ""),
                "error": str(error)
            }

    return {
        "status": "completed",
        "logs": logs,
        "results": results,
        "output": {
            "text": context.get("value", ""),
            "condition_passed": context.get(
                "condition_passed"
            )
        },
        "completed_at": datetime.now(
            timezone.utc
        ).isoformat()
    }