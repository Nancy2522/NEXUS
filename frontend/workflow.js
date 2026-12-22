/* =========================================
   NEXUS — ADVANCED WORKFLOW STUDIO
   ========================================= */

const API = "http://127.0.0.1:8000/api/v1";

const $ = id => document.getElementById(id);

const canvas = $("canvas");
const svg = $("connections");
const emptyMessage = $("emptyMessage");
const propertyContent = $("propertyContent");

const nodeTypes = {
    trigger: {
        icon: "⚡",
        title: "Trigger",
        color: "#f5a623",
        description: "Starts the workflow"
    },
    ai: {
        icon: "✧",
        title: "AI Assistant",
        color: "#a78bfa",
        description: "Processes information"
    },
    condition: {
        icon: "◇",
        title: "Condition",
        color: "#38bdf8",
        description: "Checks a condition"
    },
    action: {
        icon: "↗",
        title: "Action",
        color: "#2dd4bf",
        description: "Performs an action"
    },
    approval: {
        icon: "✓",
        title: "Approval",
        color: "#f472b6",
        description: "Requests human review"
    }
};

let nodes = [];
let connections = [];
let selectedNode = null;
let connectingFrom = null;
let nextId = 1;
let activeWorkflowId = null;
let history = [];
let future = [];
let dragData = null;
let autosaveTimer = null;
let backendSyncTimer = null;
let backendSyncPromise = null;

const uid = () =>
    "wf_" + Date.now().toString(36) +
    Math.random().toString(36).slice(2, 8);

function escapeHTML(value) {
    return String(value ?? "").replace(/[&<>"']/g, char => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#039;"
    })[char]);
}

function getWorkflows() {
    try {
        return JSON.parse(localStorage.getItem("nexus-workflows")) || [];
    } catch {
        return [];
    }
}

function storeWorkflows(list) {
    localStorage.setItem("nexus-workflows", JSON.stringify(list));
}

function snapshot() {
    return JSON.stringify({
        nodes,
        connections,
        nextId
    });
}

function saveHistory() {
    history.push(snapshot());
    if (history.length > 50) history.shift();
    future = [];
}

function restoreSnapshot(data) {
    const state = JSON.parse(data);
    nodes = state.nodes || [];
    connections = state.connections || [];
    nextId = state.nextId || 1;
    selectedNode = null;
    connectingFrom = null;
    renderAll();
}

function undo() {
    if (!history.length) return;
    future.push(snapshot());
    restoreSnapshot(history.pop());
    markChanged();
}

function redo() {
    if (!future.length) return;
    history.push(snapshot());
    restoreSnapshot(future.pop());
    markChanged();
}

/* THEME */

function applyTheme() {
    const theme = localStorage.getItem("nexus-theme") || "dark";
    document.documentElement.dataset.theme = theme;

    const button = $("themeToggle");
    if (button) {
        button.textContent =
            theme === "dark" ? "☀ Light Mode" : "☾ Dark Mode";
    }
}

$("themeToggle")?.addEventListener("click", () => {
    const current = localStorage.getItem("nexus-theme") || "dark";
    localStorage.setItem(
        "nexus-theme",
        current === "dark" ? "light" : "dark"
    );
    applyTheme();
});

/* NODE CREATION */

function addNode(type, x, y) {
    if (!nodeTypes[type]) return;

    saveHistory();

    const node = {
        id: nextId++,
        type,
        x: Math.max(10, x),
        y: Math.max(10, y),
        title: nodeTypes[type].title,
        description: nodeTypes[type].description,
        instruction: ""
    };

    nodes.push(node);
    selectedNode = node.id;

    renderAll();
    markChanged();
}

document.querySelectorAll(".node-option").forEach(option => {
    option.addEventListener("dragstart", event => {
        event.dataTransfer.setData(
            "node-type",
            option.dataset.type
        );
    });

    option.addEventListener("click", () => {
        const rect = canvas.getBoundingClientRect();
        addNode(
            option.dataset.type,
            canvas.scrollLeft + rect.width / 2 - 100,
            canvas.scrollTop + 100 + nodes.length * 15
        );
    });
});

canvas.addEventListener("dragover", event => {
    event.preventDefault();
});

canvas.addEventListener("drop", event => {
    event.preventDefault();

    const type = event.dataTransfer.getData("node-type");
    if (!type) return;

    const rect = canvas.getBoundingClientRect();

    addNode(
        type,
        event.clientX - rect.left + canvas.scrollLeft - 90,
        event.clientY - rect.top + canvas.scrollTop - 35
    );
});

/* NODE RENDERING */

function renderNodes() {
    canvas.querySelectorAll(".workflow-node").forEach(el => el.remove());

    nodes.forEach(node => {
        const info = nodeTypes[node.type];
        if (!info) return;

        const element = document.createElement("div");
        element.className =
            "workflow-node" +
            (selectedNode === node.id ? " selected" : "");

        element.dataset.id = node.id;

        element.style.left = node.x + "px";
        element.style.top = node.y + "px";
        element.style.setProperty("--node-color", info.color);

        element.innerHTML = `
            <div class="node-header">
                <span>${info.icon}</span>
                <strong>${escapeHTML(node.title)}</strong>
            </div>
            <div class="node-description">
                ${escapeHTML(node.description)}
            </div>
            <button class="node-port input-port"
                data-port="input" title="Input"></button>
            <button class="node-port output-port"
                data-port="output" title="Output"></button>
        `;

        element.addEventListener("mousedown", event => {
            if (event.target.classList.contains("node-port")) return;

            selectedNode = node.id;
            renderProperties();
            renderNodes();

            const rect = element.getBoundingClientRect();

            dragData = {
                node,
                offsetX: event.clientX - rect.left,
                offsetY: event.clientY - rect.top,
                moved: false
            };
        });

        element.addEventListener("click", event => {
            if (event.target.classList.contains("node-port")) return;
            selectedNode = node.id;
            renderProperties();
            renderNodes();
        });

        element.querySelectorAll(".node-port").forEach(port => {
            port.addEventListener("click", event => {
                event.stopPropagation();

                if (port.dataset.port === "output") {
                    connectingFrom = node.id;
                    showStatus("Select another node's input port");
                    return;
                }

                if (port.dataset.port === "input" && connectingFrom !== null) {
                    connectNodes(connectingFrom, node.id);
                }
            });
        });

        canvas.appendChild(element);
    });

    emptyMessage.style.display = nodes.length ? "none" : "flex";
}

document.addEventListener("mousemove", event => {
    if (!dragData) return;

    const rect = canvas.getBoundingClientRect();

    const newX = event.clientX - rect.left +
        canvas.scrollLeft - dragData.offsetX;

    const newY = event.clientY - rect.top +
        canvas.scrollTop - dragData.offsetY;

    if (
        Math.abs(newX - dragData.node.x) > 2 ||
        Math.abs(newY - dragData.node.y) > 2
    ) {
        dragData.moved = true;
    }

    dragData.node.x = Math.max(0, newX);
    dragData.node.y = Math.max(0, newY);

    const element = canvas.querySelector(
        `.workflow-node[data-id="${dragData.node.id}"]`
    );

    if (element) {
        element.style.left = dragData.node.x + "px";
        element.style.top = dragData.node.y + "px";
    }

    renderConnections();
});

document.addEventListener("mouseup", () => {
    if (dragData?.moved) markChanged();
    dragData = null;
});

/* CONNECTIONS */

function connectNodes(from, to) {
    if (from === to) {
        showStatus("A node cannot connect to itself");
        connectingFrom = null;
        return;
    }

    if (connections.some(c => c.from == from && c.to == to)) {
        showStatus("Connection already exists");
        connectingFrom = null;
        return;
    }

    saveHistory();

    connections.push({ from, to });
    connectingFrom = null;

    renderAll();
    markChanged();
    showStatus("Connection created");
}

function renderConnections() {
    svg.innerHTML = "";

    connections.forEach((connection, index) => {
        const from = nodes.find(n => n.id == connection.from);
        const to = nodes.find(n => n.id == connection.to);

        if (!from || !to) return;

        const x1 = from.x + 180;
        const y1 = from.y + 48;
        const x2 = to.x;
        const y2 = to.y + 48;

        const curve = Math.max(50, Math.abs(x2 - x1) / 2);

        const path = document.createElementNS(
            "http://www.w3.org/2000/svg",
            "path"
        );

        path.setAttribute(
            "d",
            `M ${x1} ${y1} C ${x1 + curve} ${y1},
             ${x2 - curve} ${y2}, ${x2} ${y2}`
        );

        path.setAttribute("class", "connection-path");
        path.setAttribute("fill", "none");
        path.setAttribute("stroke", "#8b7cf6");
        path.setAttribute("stroke-width", "2.5");
        path.style.pointerEvents = "stroke";
        path.style.cursor = "pointer";

        path.addEventListener("click", () => {
            saveHistory();
            connections.splice(index, 1);
            renderAll();
            markChanged();
        });

        svg.appendChild(path);
    });

    svg.style.width = canvas.scrollWidth + "px";
    svg.style.height = canvas.scrollHeight + "px";
}

function renderAll() {
    renderNodes();
    renderConnections();
    renderProperties();
    updateCounts();
}

/* PROPERTIES */

function renderProperties() {
    const node = nodes.find(n => n.id === selectedNode);

    if (!node) {
        propertyContent.innerHTML = `
            <div class="property-empty">
                <span>◇</span>
                <p>Select a node to view its properties.</p>
            </div>`;
        return;
    }

    propertyContent.innerHTML = `
        <div class="property-form">
            <label>Node Type</label>
            <input value="${escapeHTML(nodeTypes[node.type].title)}"
                disabled>

            <label>Node Name</label>
            <input id="editTitle"
                value="${escapeHTML(node.title)}"
                maxlength="60">

            <label>Description</label>
            <textarea id="editDescription"
                rows="3">${escapeHTML(node.description)}</textarea>

            <label>Instructions / Configuration</label>
            <textarea id="editInstruction"
                rows="5"
                placeholder="Describe what this node should do...">${escapeHTML(node.instruction || "")}</textarea>

            <button id="deleteNodeBtn" class="manager-delete">
                Delete Node
            </button>
        </div>
    `;

    $("editTitle").addEventListener("input", event => {
        node.title = event.target.value;
        const heading = canvas.querySelector(
            `.workflow-node[data-id="${node.id}"] strong`
        );
        if (heading) heading.textContent = node.title;
        markChanged();
    });

    $("editDescription").addEventListener("input", event => {
        node.description = event.target.value;
        const description = canvas.querySelector(
            `.workflow-node[data-id="${node.id}"] .node-description`
        );
        if (description) description.textContent = node.description;
        markChanged();
    });

    $("editInstruction").addEventListener("input", event => {
        node.instruction = event.target.value;
        markChanged();
    });

    ["editTitle", "editDescription", "editInstruction"].forEach(id => {
        $(id).addEventListener("focus", () => {
            if (!propertyContent.dataset.historySaved) {
                saveHistory();
                propertyContent.dataset.historySaved = "yes";
            }
        });

        $(id).addEventListener("blur", () => {
            propertyContent.dataset.historySaved = "";
        });
    });

    $("deleteNodeBtn").addEventListener("click", deleteSelectedNode);
}

function deleteSelectedNode() {
    if (selectedNode === null) return;

    saveHistory();

    nodes = nodes.filter(n => n.id !== selectedNode);
    connections = connections.filter(
        c => c.from != selectedNode && c.to != selectedNode
    );

    selectedNode = null;
    renderAll();
    markChanged();
}

/* COUNTS */

function updateCounts() {
    $("nodeCount").textContent =
        `${nodes.length} Nodes`;

    $("connectionCount").textContent =
        `${connections.length} Connections`;
}

function showStatus(message) {
    $("status").textContent = "● " + message;
}

/* AUTOSAVE */

function currentData() {
    return {
        name: $("workflowName").value.trim() || "Untitled Workflow",
        description: "",
        nodes,
        connections
    };
}

function markChanged() {
    updateCounts();
    showStatus("● Unsaved Changes");

    $("autosaveStatus").textContent = "Saving...";

    clearTimeout(autosaveTimer);

    autosaveTimer = setTimeout(() => {
        const data = currentData();

        if (activeWorkflowId) {
            const list = getWorkflows();
            const index = list.findIndex(w => w.id === activeWorkflowId);

            if (index !== -1) {
                list[index] = {
                    ...list[index],
                    ...data,
                    updatedAt: new Date().toISOString()
                };

                storeWorkflows(list);
                scheduleBackendSync(list[index]);
            }
        } else {
            localStorage.setItem(
                "nexus-autosave-draft",
                JSON.stringify(data)
            );
        }

        $("autosaveStatus").textContent = "Autosaved locally";
        showStatus("● Draft");
    }, 700);
}

$("workflowName").addEventListener("input", markChanged);

/* BACKEND SYNC */

async function syncToBackend(workflow) {
    if (!workflow) return;

    if (backendSyncPromise) {
        await backendSyncPromise;
    }

    backendSyncPromise = (async () => {
        try {
            const isUpdate = Boolean(workflow.backendId);

            const response = await fetch(
                isUpdate
                    ? `${API}/workflows/${workflow.backendId}`
                    : `${API}/workflows`,
                {
                    method: isUpdate ? "PUT" : "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                        name: workflow.name,
                        description: workflow.description || "",
                        nodes: workflow.nodes,
                        connections: workflow.connections
                    })
                }
            );

            if (!response.ok) throw new Error("Backend sync failed");

            const result = await response.json();

            const list = getWorkflows();
            const index = list.findIndex(w => w.id === workflow.id);

            if (index !== -1) {
                list[index].backendId = result.id || workflow.backendId;
                storeWorkflows(list);
            }
            return true;
        } catch (error) {
            console.warn("NEXUS backend sync:", error.message);
            return false
        } finally {
            backendSyncPromise = null;
        }
    })();

    return await backendSyncPromise;
}

function scheduleBackendSync(workflow) {
    clearTimeout(backendSyncTimer);
    backendSyncTimer = setTimeout(
        () => syncToBackend(workflow),
        1200
    );
}

/* SAVE WORKFLOW */

async function saveWorkflow() {
    const name = $("workflowName").value.trim();

    if (!name) {
        alert("Please enter a workflow name.");
        return;
    }

    if (!nodes.length) {
        alert("Add at least one node before saving.");
        return;
    }

    const list = getWorkflows();
    const existingIndex = list.findIndex(
        w => w.id === activeWorkflowId
    );

    const now = new Date().toISOString();

    const workflow = {
        id: activeWorkflowId || uid(),
        name,
        description: "",
        nodes: JSON.parse(JSON.stringify(nodes)),
        connections: JSON.parse(JSON.stringify(connections)),
        createdAt: existingIndex >= 0
            ? list[existingIndex].createdAt
            : now,
        updatedAt: now,
        backendId: existingIndex >= 0
            ? list[existingIndex].backendId
            : null
    };

    if (existingIndex >= 0) {
        list[existingIndex] = workflow;
    } else {
        list.unshift(workflow);
    }

    activeWorkflowId = workflow.id;
    storeWorkflows(list);

    localStorage.removeItem("nexus-autosave-draft");
    localStorage.setItem("nexus-open-workflow", workflow.id);

    $("autosaveStatus").textContent = "Saved locally";
    showStatus("● Saved");

    refreshWorkflowManager();

    await syncToBackend(workflow);

    const synced = getWorkflows().find(
        w => w.id === workflow.id
    );

    return synced?.backendId ? synced : null;

    showStatus("● Saved");
}

$("saveBtn").addEventListener("click", saveWorkflow);

/* WORKFLOW MANAGER */

let managerPanel = null;

function openManager() {
    if (managerPanel) {
        managerPanel.remove();
        managerPanel = null;
        return;
    }

    managerPanel = document.createElement("div");
    managerPanel.className = "workflow-manager";

    managerPanel.innerHTML = `
        <div class="manager-header">
            <h2>My Workflows</h2>
            <button id="closeManager">✕</button>
        </div>
        <p class="manager-subtitle">
            Manage your saved automation workflows.
        </p>
        <input id="workflowSearch"
            class="workflow-search"
            placeholder="Search workflows...">
        <div id="managerList"></div>
    `;

    document.body.appendChild(managerPanel);

    $("closeManager").onclick = () => {
        managerPanel.remove();
        managerPanel = null;
    };

    $("workflowSearch").addEventListener("input", event => {
        refreshWorkflowManager(event.target.value);
    });

    refreshWorkflowManager();
}

function refreshWorkflowManager(search = "") {
    if (!managerPanel) return;

    const list = getWorkflows().filter(w =>
        w.name.toLowerCase().includes(search.toLowerCase())
    );

    const container = $("managerList");
    if (!container) return;

    if (!list.length) {
        container.innerHTML = `
            <div class="manager-empty">
                No workflows found.
            </div>`;
        return;
    }

    container.innerHTML = list.map(workflow => `
        <div class="saved-workflow-card">
            <div class="saved-workflow-info">
                <strong>${escapeHTML(workflow.name)}</strong>
                <small>
                    ${workflow.nodes.length} nodes ·
                    ${workflow.connections.length} connections
                </small>
            </div>
            <div class="saved-workflow-actions">
                <button data-open="${workflow.id}"
                    title="Open">↗</button>
                <button class="manager-duplicate"
                    data-duplicate="${workflow.id}"
                    title="Duplicate">⧉</button>
                <button class="manager-delete"
                    data-delete="${workflow.id}"
                    title="Delete">×</button>
            </div>
        </div>
    `).join("");

    container.querySelectorAll("[data-open]").forEach(button => {
        button.onclick = () => openWorkflow(button.dataset.open);
    });

    container.querySelectorAll("[data-duplicate]").forEach(button => {
        button.onclick = () => duplicateWorkflow(
            button.dataset.duplicate
        );
    });

    container.querySelectorAll("[data-delete]").forEach(button => {
        button.onclick = () => deleteWorkflow(
            button.dataset.delete
        );
    });
}

$("manageWorkflowsBtn").addEventListener("click", openManager);

function openWorkflow(id) {
    const workflow = getWorkflows().find(w => w.id === id);
    if (!workflow) return;

    saveHistory();

    activeWorkflowId = workflow.id;
    nodes = JSON.parse(JSON.stringify(workflow.nodes || []));
    connections = JSON.parse(JSON.stringify(workflow.connections || []));
    nextId = Math.max(1, ...nodes.map(n => Number(n.id) + 1));

    $("workflowName").value = workflow.name;
    localStorage.setItem("nexus-open-workflow", workflow.id);
    
    renderAll();
    showStatus("● Saved");

    if (managerPanel) {
        managerPanel.remove();
        managerPanel = null;
    }
}

async function duplicateWorkflow(id) {
    const original = getWorkflows().find(w => w.id === id);
    if (!original) return;

    const copy = {
        ...JSON.parse(JSON.stringify(original)),
        id: uid(),
        backendId: null,
        name: original.name + " Copy",
        createdAt: new Date().toISOString(),
        updatedAt: new Date().toISOString()
    };

    const list = getWorkflows();
    list.unshift(copy);
    storeWorkflows(list);

    await syncToBackend(copy);
    refreshWorkflowManager(
        $("workflowSearch")?.value || ""
    );
}

async function deleteWorkflow(id) {
    if (!confirm("Delete this workflow permanently?")) return;

    const list = getWorkflows();
    const workflow = list.find(w => w.id === id);

    if (workflow?.backendId) {
        fetch(`${API}/workflows/${workflow.backendId}`, {
            method: "DELETE"
        }).catch(() => {});
    }

    storeWorkflows(list.filter(w => w.id !== id));

    if (activeWorkflowId === id) {
        activeWorkflowId = null;
        nodes = [];
        connections = [];
        $("workflowName").value = "My First Workflow";
        renderAll();
    }

    refreshWorkflowManager(
        $("workflowSearch")?.value || ""
    );
}

/* CLEAR CANVAS */

$("clearBtn").addEventListener("click", () => {
    if (!nodes.length) return;

    if (!confirm("Clear the complete canvas?")) return;

    saveHistory();

    nodes = [];
    connections = [];
    selectedNode = null;
    connectingFrom = null;

    renderAll();
    markChanged();
});

/* VALIDATION AND EXECUTION */

function validateWorkflow() {
    const errors = [];

    if (!nodes.length) {
        errors.push("Add at least one node.");
    }

    if (!nodes.some(n => n.type === "trigger")) {
        errors.push("Add a Trigger node to start the workflow.");
    }

    connections.forEach(connection => {
        if (
            !nodes.some(n => n.id == connection.from) ||
            !nodes.some(n => n.id == connection.to)
        ) {
            errors.push("A connection refers to a missing node.");
        }
    });

    return errors;
}

function addLog(message, type = "info") {
    const log = document.createElement("p");
    log.className = "log-" + type;

    log.textContent =
        `[${new Date().toLocaleTimeString()}] ${message}`;
        
    $("executionLogs").appendChild(log);
    $("executionLogs").scrollTop =
        $("executionLogs").scrollHeight;
}

async function runWorkflow() {
    const errors = validateWorkflow();

    $("executionLogs").innerHTML = "";

    if (errors.length) {
        errors.forEach(error => addLog(error, "error"));
        $("executionStatus").textContent = "Validation failed";
        showStatus("● Fix workflow errors");
        return;
    }

    const saved = await saveWorkflow();

    if (!saved) {
        addLog("Workflow could not be saved to backend.", "error");
        $("executionStatus").textContent = "Save failed";
        return;
    }
    

    const workflow = getWorkflows().find(
        w => w.id === activeWorkflowId
    );

    if (!workflow?.backendId) {
        addLog(
            "Backend is unavailable. Workflow was not executed.",
            "error"
        );
        $("executionStatus").textContent = "Backend unavailable";
        return;
    }

    $("executionStatus").textContent = "Running...";
    showStatus("● Running");

    addLog("Workflow validation passed.");
    addLog("Sending workflow to NEXUS backend...");

    try {
        const response = await fetch(
            `${API}/workflows/${workflow.backendId}/run`,
            { method: "POST" }
        );

        const result = await response.json();

        if (!response.ok) {
            throw new Error(
                result.detail || "Execution failed"
            );
        }

        (result.logs || []).forEach(log => {
            addLog(
                typeof log === "string"
                    ? log
                    : `${log.nodeName || "Node"}: ${log.message || log.status}`,
                log.status === "failed" ? "error" : "info"
            );
        });

        if (result.output) {
            addLog(
                "Final Output: " +
                JSON.stringify(result.output)
            );
        }

        if (result.status === "completed") {
            $("executionStatus").textContent = "Completed";
            showStatus("● Execution completed");
            addLog("Workflow executed successfully.");
        } else {
            $("executionStatus").textContent = "Execution failed";
            showStatus("● Execution failed");
            addLog("Workflow execution was not completed.", "error");
        }

    } catch (error) {
        addLog(error.message, "error");
        $("executionStatus").textContent = "Execution failed";
        showStatus("● Execution failed");
    }
}
$("runBtn").addEventListener("click", runWorkflow);

/* EXPORT */

function exportWorkflow() {
    if (!nodes.length) {
        alert("There is no workflow to export.");
        return;
    }

    const data = {
        format: "NEXUS_WORKFLOW",
        version: 2,
        ...currentData(),
        exportedAt: new Date().toISOString()
    };

    const blob = new Blob(
        [JSON.stringify(data, null, 2)],
        { type: "application/json" }
    );

    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");

    link.href = url;
    link.download =
        (data.name.replace(/[^a-z0-9-_]/gi, "_") || "workflow") +
        ".json";

    link.click();
    URL.revokeObjectURL(url);
}
$("exportBtn").addEventListener("click", exportWorkflow);

/* IMPORT */

$("importBtn").addEventListener("click", () => {
    $("importFile").click();
});

$("importFile").addEventListener("change", event => {
    const file = event.target.files[0];
    if (!file) return;

    const reader = new FileReader();

    reader.onload = () => {
        try {
            const data = JSON.parse(reader.result);

            if (
                !Array.isArray(data.nodes) ||
                !Array.isArray(data.connections)
            ) {
                throw new Error("Invalid NEXUS workflow file.");
            }

            saveHistory();

            nodes = data.nodes;
            connections = data.connections;
            activeWorkflowId = null;

            $("workflowName").value =
                (data.name || "Imported Workflow") + " (Imported)";

            nextId = Math.max(
                1,
                ...nodes.map(n => Number(n.id) + 1)
            );

            renderAll();
            markChanged();

            alert("Workflow imported successfully. Save it to keep it.");

        } catch (error) {
            alert("Import failed: " + error.message);
        }

        event.target.value = "";
    };

    reader.readAsText(file);
});

/* KEYBOARD SHORTCUTS */

document.addEventListener("keydown", event => {
    const tag = document.activeElement?.tagName;
    const editing = ["INPUT", "TEXTAREA", "SELECT"].includes(tag);

    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "s") {
        event.preventDefault();
        saveWorkflow();
    }

    if (
        (event.ctrlKey || event.metaKey) &&
        event.key.toLowerCase() === "z" &&
        !event.shiftKey &&
        !editing
    ) {
        event.preventDefault();
        undo();
    }

    if (
        ((event.ctrlKey || event.metaKey) &&
        event.key.toLowerCase() === "y") ||
        ((event.ctrlKey || event.metaKey) &&
        event.shiftKey &&
        event.key.toLowerCase() === "z")
    ) {
        if (!editing) {
            event.preventDefault();
            redo();
        }
    }

    if (event.key === "Delete" && !editing) {
        deleteSelectedNode();
    }

    if (event.key === "Escape") {
        connectingFrom = null;
        showStatus("● Draft");
    }
});

$("undoBtn").addEventListener("click", undo);
$("redoBtn").addEventListener("click", redo);

/* STARTUP */

function migrateLegacyWorkflow() {
    const legacy = localStorage.getItem("nexus-workflow");
    if (!legacy) return;

    try {
        const old = JSON.parse(legacy);
        const list = getWorkflows();

        if (old.nodes && !list.some(w => w.id === old.id)) {
            list.push({
                ...old,
                id: old.id || uid(),
                name: old.name || "Imported Legacy Workflow",
                connections: old.connections || [],
                createdAt: new Date().toISOString(),
                updatedAt: new Date().toISOString()
            });
            storeWorkflows(list);
        }

        localStorage.removeItem("nexus-workflow");
    } catch (error) {
        console.warn("Legacy migration failed", error);
    }
}

function startup() {
    migrateLegacyWorkflow();
    applyTheme();

    const openId = localStorage.getItem("nexus-open-workflow");
    const workflow = getWorkflows().find(w => w.id === openId);

    if (workflow) {
        openWorkflow(workflow.id);
    } else {
        try {
            const draft = JSON.parse(
                localStorage.getItem("nexus-autosave-draft")
            );

            if (draft) {
                nodes = draft.nodes || [];
                connections = draft.connections || [];
                $("workflowName").value =
                    draft.name || "My First Workflow";
                nextId = Math.max(
                    1,
                    ...nodes.map(n => Number(n.id) + 1)
                );
            }
        } catch {
            nodes = [];
            connections = [];
        }
    }

    renderAll();
    $("executionStatus").textContent = "Ready";
    refreshWorkflowManager();
}

startup();