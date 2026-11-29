const $ = (sel) => document.querySelector(sel);

const state = {
  skills: [],
  selected: new Set(),
  activeSkill: null,
};

async function api(path, options) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || res.statusText);
  return data;
}

function renderFlow(graph) {
  const flow = $("#flow");
  flow.innerHTML = "";
  (graph.nodes || []).forEach((node) => {
    const li = document.createElement("li");
    li.innerHTML = `
      <div class="node-id">${node.id}</div>
      <strong>${node.title}</strong>
      <p>${node.role}</p>
    `;
    flow.appendChild(li);
  });
}

function renderSkills() {
  const list = $("#skillList");
  list.innerHTML = "";
  state.skills.forEach((skill) => {
    const li = document.createElement("li");
    if (state.activeSkill === skill.name) li.classList.add("active");
    li.innerHTML = `
      <input type="checkbox" ${state.selected.has(skill.name) ? "checked" : ""} data-name="${skill.name}" />
      <div>
        <div class="name">${skill.name}</div>
        <p class="desc">${skill.description}</p>
      </div>
    `;
    li.querySelector("input").addEventListener("click", (e) => e.stopPropagation());
    li.querySelector("input").addEventListener("change", (e) => {
      if (e.target.checked) state.selected.add(skill.name);
      else state.selected.delete(skill.name);
    });
    li.addEventListener("click", () => showSkill(skill.name));
    list.appendChild(li);
  });
}

async function showSkill(name) {
  state.activeSkill = name;
  renderSkills();
  const detail = $("#skillDetail");
  detail.hidden = false;
  detail.innerHTML = `<p class="section-copy">Loading ${name}…</p>`;
  const skill = await api(`/api/skills/${encodeURIComponent(name)}`);
  const constraints = (skill.constraints || []).map((c) => `<li>${c}</li>`).join("") || "<li>None</li>";
  const criteria = (skill.success_criteria || []).map((c) => `<li>${c}</li>`).join("") || "<li>None</li>";
  detail.innerHTML = `
    <h3>${skill.name}</h3>
    <p>${skill.description}</p>
    <strong>Constraints</strong>
    <ul>${constraints}</ul>
    <strong>Success criteria</strong>
    <ul>${criteria}</ul>
    <strong>Instructions</strong>
    <pre>${escapeHtml(skill.instructions || "")}</pre>
  `;
}

function escapeHtml(text) {
  return text
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;");
}

function renderTrace(trace) {
  const ol = $("#trace");
  ol.innerHTML = "";
  (trace || []).forEach((event) => {
    const li = document.createElement("li");
    li.innerHTML = `
      <div class="node">${event.node}</div>
      <div>${escapeHtml(event.summary || "")}</div>
    `;
    ol.appendChild(li);
  });
}

async function runAgent() {
  const goal = $("#goal").value.trim();
  const hint = $("#runHint");
  const answer = $("#answer");
  const btn = $("#runBtn");
  answer.hidden = true;
  if (!goal) {
    hint.textContent = "Enter a goal first.";
    return;
  }
  if (state.selected.size === 0) {
    hint.textContent = "Select at least one skill.";
    return;
  }

  btn.disabled = true;
  hint.textContent = "Building agent and running the loop…";
  renderTrace([]);

  try {
    const payload = {
      goal,
      name: $("#agentName").value.trim() || "demo-agent",
      skills: [...state.selected],
      max_iterations: Number($("#maxIter").value) || 6,
    };
    const data = await api("/api/run", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    renderTrace(data.result.trace || []);
    answer.hidden = false;
    if (data.result.phase === "done") {
      answer.classList.remove("error");
      answer.textContent = data.result.final_answer || "Done.";
      hint.textContent = `Completed in ${data.result.iteration || "?"} orchestrator cycles · skill=${data.result.selected_skill || "—"}`;
    } else {
      answer.classList.add("error");
      answer.textContent = data.result.error || "Run failed.";
      hint.textContent = "Run ended in a failed phase.";
    }
  } catch (err) {
    hint.textContent = err.message || "Request failed";
  } finally {
    btn.disabled = false;
  }
}

async function boot() {
  const [health, graph, skills] = await Promise.all([
    api("/api/health"),
    api("/api/graph"),
    api("/api/skills"),
  ]);
  $("#llmMode").textContent = health.llm_mode === "openai" ? "LLM: OpenAI" : "LLM: mock (no API key)";
  renderFlow(graph);
  state.skills = skills.skills || [];
  state.skills.forEach((s) => state.selected.add(s.name));
  renderSkills();
  if (state.skills[0]) showSkill(state.skills[0].name);
  $("#goal").value =
    "Research the benefits of standardized agent architectures and summarize three practical takeaways.";
  $("#runBtn").addEventListener("click", runAgent);
}

boot().catch((err) => {
  $("#llmMode").textContent = "offline";
  $("#runHint").textContent = err.message || "Failed to load factory console";
});
