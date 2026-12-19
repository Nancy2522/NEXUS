const canvas = document.getElementById("canvas");
const svg = document.getElementById("connections");

const emptyMessage = document.getElementById("emptyMessage");
const propertyContent = document.getElementById("propertyContent");

let nodes = [];
let connections = [];
let selectedNode = null;
let connectingFrom = null;
let nextId = 1;

const nodeTypes = {
    trigger: {
        title: "Trigger",
        icon: "⚡",
        color: "#a855f7",
        description: "Starts the workflow"
    },
    ai: {
        title: "AI Assistant",
        icon: "✧",
        color: "#20d9e8",
        description: "AI processing node"
    },
    condition: {
        title: "Condition",
        icon: "◇",
        color: "#ff9b45",
        description: "Checks a condition"
    },
    action: {
        title: "Action",
        icon: "↗",
        color: "#f044a7",
        description: "Performs an action"
    },
    approval: {
        title: "Approval",
        icon: "✓",
        color: "#26d99b",
        description: "Human approval"
    }
};

// THEME
const themeToggle = document.getElementById("themeToggle");

function applyTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    localStorage.setItem("nexus-theme", theme);
    themeToggle.textContent = theme === "dark" ? "☀ Light" : "☾ Dark";
}

applyTheme(localStorage.getItem("nexus-theme") || "dark");

themeToggle.addEventListener("click", () => {
    const current = document.documentElement.getAttribute("data-theme");
    applyTheme(current === "dark" ? "light" : "dark");
});

// DRAG FROM LIBRARY
document.querySelectorAll(".node-option").forEach(option => {
    option.addEventListener("dragstart", event => {
        event.dataTransfer.setData("node-type", option.dataset.type);
    });
});

canvas.addEventListener("dragover", event => {
    event.preventDefault();
});

canvas.addEventListener("drop", event => {
    event.preventDefault();

    const type = event.dataTransfer.getData("node-type");
    if (!nodeTypes[type]) return;

    const rect = canvas.getBoundingClientRect();

    addNode(
        type,
        Math.max(10, event.clientX - rect.left - 85 + canvas.scrollLeft),
        Math.max(10, event.clientY - rect.top - 30 + canvas.scrollTop)
    );
});

// ADD NODE
function addNode(type, x, y, data = {}) {
    const info = nodeTypes[type];
    const id = data.id || nextId++;

    nextId = Math.max(nextId, Number(id) + 1);

    const node = {
        id,
        type,
        x,
        y,
        name: data.name || info.title,
        details: data.details || ""
    };

    nodes.push(node);
    renderNode(node);
    selectNode(id);
    updateCounts();

    return node;
}

function renderNode(node) {
    const info = nodeTypes[node.type];

    const element = document.createElement("div");
    element.className = "workflow-node";
    element.dataset.id = node.id;

    element.style.left = node.x + "px";
    element.style.top = node.y + "px";
    element.style.setProperty("--node-color", info.color);

    element.innerHTML = `
        <div class="node-top">
            <div class="node-icon">${info.icon}</div>
            <div>
                <strong></strong>
                <small>${info.description}</small>
            </div>
        </div>
        <div class="node-port" title="Connect to another node"></div>
    `;

    element.querySelector("strong").textContent = node.name;

    canvas.appendChild(element);

    element.addEventListener("click", event => {
        if (event.target.classList.contains("node-port")) return;
        selectNode(node.id);
    });

    element.querySelector(".node-port").addEventListener("click", event => {
        event.stopPropagation();
        handleConnection(node.id);
    });

    makeDraggable(element, node);
}

// MOVE NODES
function makeDraggable(element, node) {
    let startX, startY, originalX, originalY;

    element.addEventListener("pointerdown", event => {
        if (event.target.classList.contains("node-port")) return;

        if (event.button !== 0) return;

        event.stopPropagation();

        startX = event.clientX;
        startY = event.clientY;

        originalX = node.x;
        originalY = node.y;

        element.setPointerCapture(event.pointerId);

        const move = moveEvent => {
            node.x = Math.max(
                0,
                originalX + moveEvent.clientX - startX
            );

            node.y = Math.max(
                0,
                originalY + moveEvent.clientY - startY
            );

            element.style.left = node.x + "px";
            element.style.top = node.y + "px";

            drawConnections();
        };

        const up = () => {
            element.removeEventListener("pointermove", move);
            element.removeEventListener("pointerup", up);
            element.removeEventListener("pointercancel", up);
        };

        element.addEventListener("pointermove", move);
        element.addEventListener("pointerup", up);
        element.addEventListener("pointercancel", up);
    });
}

// SELECT NODE
function selectNode(id) {
    selectedNode = id;

    document.querySelectorAll(".workflow-node").forEach(element => {
        element.classList.toggle(
            "selected",
            Number(element.dataset.id) === Number(id)
        );
    });

    const node = nodes.find(item => item.id === id);
    if (!node) return;

    propertyContent.innerHTML = `
        <label>Node Type</label>
        <input value="${nodeTypes[node.type].title}" disabled>

        <label>Node Name</label>
        <input id="nodeName" maxlength="50">

        <label>Instructions / Details</label>
        <textarea id="nodeDetails" maxlength="1000"></textarea>

        <button class="delete-node" id="deleteNode">
            Delete Node
        </button>
    `;

    const nameInput = document.getElementById("nodeName");
    const detailsInput = document.getElementById("nodeDetails");

    nameInput.value = node.name;
    detailsInput.value = node.details;

    nameInput.addEventListener("input", () => {
        node.name = nameInput.value;

        const element = document.querySelector(
            `.workflow-node[data-id="${node.id}"]`
        );

        element.querySelector("strong").textContent = node.name;
    });

    detailsInput.addEventListener("input", () => {
        node.details = detailsInput.value;
    });

    document.getElementById("deleteNode").addEventListener("click", () => {
        deleteNode(node.id);
    });
}

// CONNECT NODES
function handleConnection(id) {
    if (connectingFrom === null) {
        connectingFrom = id;
        selectNode(id);
        document.getElementById("status").textContent = "● Select destination";
        return;
    }

    if (connectingFrom === id) {
        connectingFrom = null;
        document.getElementById("status").textContent = "● Draft";
        return;
    }

    const exists = connections.some(
        c => c.from === connectingFrom && c.to === id
    );

    if (!exists) {
        connections.push({
            from: connectingFrom,
            to: id
        });
    }

    connectingFrom = null;
    drawConnections();
    updateCounts();

    document.getElementById("status").textContent = "● Draft";
}

// DRAW CONNECTIONS + DELETE CONNECTION ON CLICK
function drawConnections() {
    svg.innerHTML = "";

    connections.forEach((connection, index) => {
        const from = nodes.find(n => n.id === connection.from);
        const to = nodes.find(n => n.id === connection.to);

        if (!from || !to) return;

        const x1 = from.x + 175;
        const y1 = from.y + 39;
        const x2 = to.x;
        const y2 = to.y + 39;

        const curve = Math.max(40, Math.abs(x2 - x1) / 2);

        const pathData =
            `M ${x1} ${y1} C ${x1 + curve} ${y1}, ${x2 - curve} ${y2}, ${x2} ${y2}`;

        // Invisible wide path for easy clicking
        const hitPath = document.createElementNS(
            "http://www.w3.org/2000/svg",
            "path"
        );

        hitPath.setAttribute("d", pathData);
        hitPath.setAttribute("stroke", "transparent");
        hitPath.setAttribute("stroke-width", "18");
        hitPath.setAttribute("fill", "none");
        hitPath.style.pointerEvents = "stroke";
        hitPath.style.cursor = "pointer";

        hitPath.addEventListener("click", event => {
            event.stopPropagation();

            if (!confirm("Delete this connection?")) return;

            connections.splice(index, 1);
            drawConnections();
            updateCounts();

            document.getElementById("status").textContent =
                "● Connection removed";
        });

        svg.appendChild(hitPath);

        // Visible colourful connection
        const path = document.createElementNS(
            "http://www.w3.org/2000/svg",
            "path"
        );

        path.setAttribute("d", pathData);
        path.setAttribute("stroke", "#a855f7");
        path.setAttribute("stroke-width", "3");
        path.setAttribute("fill", "none");
        path.setAttribute("stroke-linecap", "round");
        path.style.pointerEvents = "none";

        svg.appendChild(path);

        const dot = document.createElementNS(
            "http://www.w3.org/2000/svg",
            "circle"
        );

        dot.setAttribute("cx", x2);
        dot.setAttribute("cy", y2);
        dot.setAttribute("r", "5");
        dot.setAttribute("fill", "#20d9e8");
        dot.style.pointerEvents = "none";

        svg.appendChild(dot);
    });
}

// DELETE NODE
function deleteNode(id) {
    nodes = nodes.filter(node => node.id !== id);

    connections = connections.filter(
        connection => connection.from !== id && connection.to !== id
    );

    const element = document.querySelector(
        `.workflow-node[data-id="${id}"]`
    );

    if (element) element.remove();

    selectedNode = null;

    propertyContent.innerHTML = `
        <div class="property-empty">
            <span>◇</span>
            <p>Select a node to view its properties.</p>
        </div>
    `;

    drawConnections();
    updateCounts();
}

// UPDATE COUNTS
function updateCounts() {
    emptyMessage.style.display = nodes.length ? "none" : "block";

    document.getElementById("nodeCount").textContent =
        nodes.length + (nodes.length === 1 ? " Node" : " Nodes");

    document.getElementById("connectionCount").textContent =
        connections.length +
        (connections.length === 1 ? " Connection" : " Connections");
}

// CLEAR CANVAS
document.getElementById("clearBtn").addEventListener("click", () => {
    if (!nodes.length) return;

    if (!confirm("Clear the entire workflow?")) return;

    nodes = [];
    connections = [];
    selectedNode = null;
    connectingFrom = null;

    document.querySelectorAll(".workflow-node").forEach(el => el.remove());

    propertyContent.innerHTML = `
        <div class="property-empty">
            <span>◇</span>
            <p>Select a node to view its properties.</p>
        </div>
    `;

    drawConnections();
    updateCounts();
});

// SAVE WORKFLOW
document.getElementById("saveBtn").addEventListener("click", () => {
    const workflow = {
        nodes,
        connections,
        savedAt: new Date().toISOString()
    };

    localStorage.setItem(
        "nexus-workflow",
        JSON.stringify(workflow)
    );

    document.getElementById("status").textContent = "● Saved";
    alert("Workflow saved successfully!");
});

// LOAD SAVED WORKFLOW
function loadWorkflow() {
    const saved = localStorage.getItem("nexus-workflow");

    if (!saved) return;

    try {
        const workflow = JSON.parse(saved);

        if (
            !workflow ||
            !Array.isArray(workflow.nodes) ||
            !Array.isArray(workflow.connections)
        ) return;

        workflow.nodes.forEach(node => {
            if (!nodeTypes[node.type]) return;
            addNode(node.type, node.x, node.y, node);
        });

        connections = workflow.connections.filter(connection =>
            nodes.some(n => n.id === connection.from) &&
            nodes.some(n => n.id === connection.to)
        );

        drawConnections();
        updateCounts();
        selectedNode = null;

        document.querySelectorAll(".workflow-node").forEach(el => {
            el.classList.remove("selected");
        });

        propertyContent.innerHTML = `
            <div class="property-empty">
                <span>◇</span>
                <p>Select a node to view its properties.</p>
            </div>
        `;
    } catch (error) {
        console.error("Could not load saved workflow:", error);
    }
}

// DEMO RUN
document.getElementById("runBtn").addEventListener("click", () => {
    if (!nodes.length) {
        alert("Add at least one node first!");
        return;
    }

    document.getElementById("status").textContent = "● Demo running";

    const runBtn = document.getElementById("runBtn");
    runBtn.disabled = true;

    let count = 0;

    const timer = setInterval(() => {
        if (count < nodes.length) {
            const node = nodes[count];

            const element = document.querySelector(
                `.workflow-node[data-id="${node.id}"]`
            );

            if (element) {
                element.style.boxShadow =
                    `0 0 25px ${nodeTypes[node.type].color}`;

                setTimeout(() => {
                    element.style.boxShadow = "";
                }, 450);
            }

            count++;
        } else {
            clearInterval(timer);
            runBtn.disabled = false;

            document.getElementById("status").textContent = "● Demo complete";

            alert("Demo execution completed! Real backend execution will be connected later.");
        }
    }, 700);
});

updateCounts();
loadWorkflow();