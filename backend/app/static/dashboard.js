const apiKeyInput = document.querySelector("#apiKey");
const saveKeyButton = document.querySelector("#saveKey");
const connectionBadge = document.querySelector("#connectionBadge");
const logStream = document.querySelector("#logStream");
const taskRows = document.querySelector("#taskRows");
const taskCountBadge = document.querySelector("#taskCountBadge");
const queueDepthBadge = document.querySelector("#queueDepthBadge");

const metricEls = {
  tasks_created: document.querySelector("#tasksCreated"),
  tasks_completed: document.querySelector("#tasksCompleted"),
  tasks_failed: document.querySelector("#tasksFailed"),
  tasks_dead_letter: document.querySelector("#tasksDeadLetter"),
};

apiKeyInput.value = localStorage.getItem("notifyflow.apiKey") || "dev-api-key";

saveKeyButton.addEventListener("click", () => {
  localStorage.setItem("notifyflow.apiKey", apiKeyInput.value);
  appendLog("INFO", "api key saved");
  refresh();
});

function headers() {
  return { "X-API-Key": apiKeyInput.value };
}

function setBadge(el, text, tone) {
  el.textContent = text;
  el.className = `badge badge-${tone}`;
}

function appendLog(level, message) {
  const line = document.createElement("p");
  const time = new Date().toLocaleTimeString();
  const levelClass = {
    INFO: "level-info",
    OK: "level-ok",
    WARN: "level-warn",
    ERROR: "level-error",
  }[level] || "level-info";

  line.innerHTML = `<span class="log-time">${time}</span> <span class="${levelClass}">${level}</span> ${message}`;
  logStream.appendChild(line);
  while (logStream.children.length > 120) {
    logStream.removeChild(logStream.firstElementChild);
  }
  logStream.scrollTop = logStream.scrollHeight;
}

function statusTone(status) {
  if (status === "COMPLETED") return "green";
  if (status === "FAILED" || status === "RETRYING") return "amber";
  if (status === "DEAD_LETTER" || status === "CANCELLED") return "red";
  return "blue";
}

function shortId(id) {
  return `${id.slice(0, 8)}...${id.slice(-4)}`;
}

function renderTasks(tasks) {
  taskCountBadge.textContent = `${tasks.length} rows`;
  if (!tasks.length) {
    taskRows.innerHTML = '<tr><td colspan="5" class="empty">waiting for tasks...</td></tr>';
    return;
  }

  taskRows.innerHTML = tasks
    .map((task) => {
      const created = new Date(task.created_at).toLocaleString();
      const tone = statusTone(task.status);
      return `<tr>
        <td class="task-id" title="${task.task_id}">${shortId(task.task_id)}</td>
        <td>${task.task_type}</td>
        <td><span class="badge badge-${tone}">${task.status}</span></td>
        <td>${task.retry_count}/${task.max_retries}</td>
        <td>${created}</td>
      </tr>`;
    })
    .join("");
}

async function getJson(path) {
  const response = await fetch(path, { headers: headers() });
  if (!response.ok) {
    throw new Error(`${path} returned ${response.status}`);
  }
  return response.json();
}

async function refresh() {
  try {
    const [metrics, tasks] = await Promise.all([
      getJson("/api/v1/metrics"),
      getJson("/api/v1/tasks"),
    ]);

    Object.entries(metricEls).forEach(([key, el]) => {
      el.textContent = metrics[key] ?? 0;
    });

    setBadge(connectionBadge, "online", "green");
    setBadge(queueDepthBadge, `queue ${metrics.queue_depth}`, metrics.queue_depth > 0 ? "amber" : "green");
    renderTasks(tasks);
    appendLog("OK", `refreshed ${tasks.length} tasks`);
  } catch (error) {
    setBadge(connectionBadge, "offline", "red");
    appendLog("ERROR", error.message);
  }
}

refresh();
setInterval(refresh, 3000);
