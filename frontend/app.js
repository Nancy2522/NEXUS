const root = document.documentElement;
const API_BASE = "http://127.0.0.1:8000/api/v1";

const themeToggle = document.getElementById("themeToggle");
const themeIcon = document.getElementById("themeIcon");
const themeText = document.getElementById("themeText");

function setTheme(theme) {
    root.setAttribute("data-theme", theme);

    if (themeIcon && themeText) {
        themeIcon.textContent = theme === "dark" ? "☀" : "☾";
        themeText.textContent = theme === "dark" ? "Light mode" : "Dark mode";
    }

    localStorage.setItem("nexus-theme", theme);
}

setTheme(localStorage.getItem("nexus-theme") || "dark");

themeToggle?.addEventListener("click", () => {
    setTheme(
        root.getAttribute("data-theme") === "dark" ? "light" : "dark"
    );
});

const navLinks = document.querySelectorAll(".nav-link");
const pageTitle = document.getElementById("pageTitle");

navLinks.forEach(link => {
    link.addEventListener("click", event => {
        event.preventDefault();

        navLinks.forEach(item => item.classList.remove("active"));
        link.classList.add("active");

        const page = link.dataset.page;
        if (pageTitle) pageTitle.textContent = page;

        const breadcrumb = document.querySelector(".breadcrumb");
        if (breadcrumb) {
            breadcrumb.textContent = `WORKSPACE / ${page.toUpperCase()}`;
        }

        if (page === "Workflows") {
            window.location.href = "workflow.html";
        } else if (page !== "Overview") {
            showSectionMessage(page);
        }
    });
});

function showSectionMessage(page) {
    const existing = document.getElementById("sectionNotice");
    if (existing) existing.remove();

    const notice = document.createElement("div");
    notice.id = "sectionNotice";
    notice.style.cssText = `
        margin: 0 0 20px;
        padding: 18px;
        border-radius: 12px;
        background: var(--surface);
        border: 1px solid var(--border);
        color: var(--text);
        font-size: 13px;
    `;

    notice.textContent = `${page} section is ready for the next module upgrade.`;
    document.querySelector(".main")?.appendChild(notice);
}

document.getElementById("createBtn")?.addEventListener("click", () => {
    window.location.href = "workflow.html";
});

document.getElementById("exploreBtn")?.addEventListener("click", () => {
    window.location.href = "workflow.html";
});

document.getElementById("viewAllBtn")?.addEventListener("click", () => {
    window.location.href = "workflow.html";
});

function getLocalWorkflows() {
    try {
        const data = JSON.parse(localStorage.getItem("nexus-workflows") || "[]");
        return Array.isArray(data) ? data : [];
    } catch {
        return [];
    }
}

function getLegacyWorkflow() {
    try {
        const data = JSON.parse(localStorage.getItem("nexus-workflow") || "null");
        if (!data || !Array.isArray(data.nodes)) return null;

        return {
            id: "legacy-workflow",
            name: data.name || "Imported Workflow",
            nodes: data.nodes,
            connections: data.connections || [],
            updatedAt: data.updatedAt || new Date().toISOString()
        };
    } catch {
        return null;
    }
}

function getAllWorkflows() {
    const workflows = getLocalWorkflows();
    const legacy = getLegacyWorkflow();

    if (
        legacy &&
        !workflows.some(item => item.id === legacy.id)
    ) {
        workflows.unshift(legacy);
    }

    return workflows;
}

function createWorkflowItem(workflow) {
    const item = document.createElement("div");
    item.className = "workflow-item";

    const icon = document.createElement("div");
    icon.className = "workflow-icon purple-bg";
    icon.textContent = "✧";

    const details = document.createElement("div");
    details.className = "workflow-details";

    const name = document.createElement("strong");
    name.textContent = workflow.name || "Untitled Workflow";

    const description = document.createElement("small");
    description.textContent =
        `${(workflow.nodes || []).length} nodes · ${(workflow.connections || []).length} connections`;

    const status = document.createElement("span");
    status.className = "status paused-status";
    status.textContent = "Draft";

    details.append(name, description);
    item.append(icon, details, status);

    item.style.cursor = "pointer";
    item.title = "Open workflow";

    item.addEventListener("click", () => {
        localStorage.setItem("nexus-open-workflow", workflow.id);
        window.location.href = "workflow.html";
    });

    return item;
}

function displayWorkflows() {
    const list = document.getElementById("workflowList");
    if (!list) return;

    const workflows = getAllWorkflows();

    const samples = [
        {
            name: "AI Content Assistant",
            description: "AI Summarizer · Sample workflow",
            icon: "✧",
            color: "purple-bg",
            status: "Sample"
        },
        {
            name: "Customer Query Manager",
            description: "AI Classifier · Sample workflow",
            icon: "◇",
            color: "blue-bg",
            status: "Sample"
        },
        {
            name: "Data Processing Flow",
            description: "Data Automation · Sample workflow",
            icon: "↗",
            color: "orange-bg",
            status: "Sample"
        }
    ];

    list.innerHTML = "";

    if (workflows.length) {
        [...workflows]
            .sort((a, b) =>
                new Date(b.updatedAt || 0) - new Date(a.updatedAt || 0)
            )
            .slice(0, 5)
            .forEach(workflow => list.appendChild(createWorkflowItem(workflow)));
    } else {
        const empty = document.createElement("p");
        empty.textContent = "No saved workflows yet. Create your first workflow!";
        empty.style.cssText = "color:var(--muted);font-size:12px;padding:22px 0;";
        list.appendChild(empty);
    }

    samples.forEach(sample => {
        const item = document.createElement("div");
        item.className = "workflow-item";

        const icon = document.createElement("div");
        icon.className = `workflow-icon ${sample.color}`;
        icon.textContent = sample.icon;

        const details = document.createElement("div");
        details.className = "workflow-details";

        const name = document.createElement("strong");
        name.textContent = sample.name;

        const description = document.createElement("small");
        description.textContent = sample.description;

        const status = document.createElement("span");
        status.className = "status paused-status";
        status.textContent = sample.status;

        details.append(name, description);
        item.append(icon, details, status);
        list.appendChild(item);
    });

    const count = document.getElementById("totalWorkflows");
    if (count) count.textContent = workflows.length;
}

async function syncDashboardAnalytics() {
    try {
        const response = await fetch(`${API_BASE}/analytics`);
        if (!response.ok) throw new Error("Analytics API unavailable");

        const data = await response.json();

        const count = document.getElementById("totalWorkflows");
        if (count) count.textContent = data.totalWorkflows;

        const stats = document.querySelectorAll(".stat-card h2");
        if (stats[1]) stats[1].textContent = data.totalExecutions;
        if (stats[2]) stats[2].textContent = data.successfulRuns;
        if (stats[3]) stats[3].textContent = data.failedRuns;

        const successRate = data.totalExecutions
            ? ((data.successfulRuns / data.totalExecutions) * 100).toFixed(1)
            : "0.0";

        const successDescription = document.querySelector(".teal-card small");
        if (successDescription) {
            successDescription.textContent = `${successRate}% success rate`;
        }
    } catch (error) {
        console.info("Using local dashboard data:", error.message);
    }
}

function refreshDashboard() {
    displayWorkflows();
    syncDashboardAnalytics();
}

refreshDashboard();

window.addEventListener("pageshow", refreshDashboard);

window.addEventListener("storage", event => {
    if (
        event.key === "nexus-workflows" ||
        event.key === "nexus-workflow"
    ) {
        refreshDashboard();
    }
});