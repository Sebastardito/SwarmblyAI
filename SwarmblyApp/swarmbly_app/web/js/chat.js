/* Chat: conversations, streaming answers, modes, text attachments, stop/retry,
   export, and "Explore processing" — the full record of how an answer was made. */
"use strict";

const Chat = (() => {
  const { h, clear, t, chip, button, select } = UI;
  const ATTACH_TYPES = ".txt,.md,.markdown,.csv,.tsv,.json,.yaml,.yml,.xml,.html,.py,.js,.ts,.r,.sql,.tex,.log";
  const ATTACH_MAX = 200 * 1024;
  let root;
  let active = null;
  let conversations = [];
  let attachments = [];
  let recipe = null;             // 3.3: the recipe picked for the next message
  let skills = [];               // 3.4: the active project's imported skills
  let skill = null;              // the skill the user picked (never automatic)
  let teams = [];                // 3.5, D-019: stored plan templates
  let team = null;               // the team picked for the next message
  let skillOffer = null;         // a suggestion, shown as a chip, not activated
  let skillOfferTimer = null;
  let agentTools = null;         // 3.4, D-011: what the agent may use here
  let projects = { items: [], active: "", default_parent: "", default_parent_warning: "" };
  const pending = {};           // message_id -> {el, partial}
  const early = {};             // message_id -> events that arrived before the element
  const requestOf = {};         // message_id -> request_id
  const els = {};

  function init(el) {
    root = el;
    build();
    App.onEvent(onEvent);
    loadProjects().then(() => loadConversations());
  }

  function build() {
    clear(root);
    els.list = h("ul.conv-list", { "aria-label": t("chat.conversations") });
    els.side = h("div.conv-side",
      h("div.conv-side-head", button(t("chat.new"), newConversation, "primary small")),
      els.list);
    els.title = h("h1.view-title.chat-title");
    // Narrow screens hide the side list; this picker takes its place.
    els.picker = h("select.conv-picker", { "aria-label": t("chat.conversations") });
    els.picker.addEventListener("change", () => {
      if (els.picker.value === "__new") newConversation();
      else if (els.picker.value) open(els.picker.value);
    });
    els.actions = h("div.chat-actions",
      button(t("activity.show"), () => UI.$("#activity-open")?.click(), "ghost small rail-open",
        { title: t("activity.title") }),
      button(t("chat.export"), exportConversation, "ghost small"),
      button(t("chat.delete"), deleteConversation, "ghost small danger"));
    els.thread = h("div.thread", { role: "log", "aria-live": "polite" });
    els.input = h("textarea.composer-input", { rows: 2, placeholder: t("chat.placeholder"),
      "aria-label": t("chat.placeholder") });
    els.input.addEventListener("keydown", (e) => {
      if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); }
    });
    els.input.addEventListener("input", scheduleSkillOffer);
    els.file = h("input", { type: "file", accept: ATTACH_TYPES, multiple: true, hidden: true });
    els.file.addEventListener("change", addFiles);
    els.attachList = h("div.attach-list");
    els.mode = select(modeOptions(), App.state.config?.swarm?.mode || "local", null,
      { "aria-label": t("chat.mode") });
    els.model = h("select", { "aria-label": t("chat.model") });
    els.send = button(t("chat.send"), send, "primary");
    els.stop = button(t("chat.stop"), stop, "danger", { disabled: true });
    els.author = button(t("chat.authorLookup"), () => openAuthorConsent(), "ghost small",
      { title: t("chat.authorLookupHint"), id: "author-lookup" });
    els.hint = h("p.composer-hint");
    els.mode.addEventListener("change", updateHint);
    els.recipeTag = h("div.recipe-tag", { hidden: true });
    els.skillTag = h("div.skill-tag", { hidden: true });
    els.skillOffer = h("div.skill-offer", { hidden: true });
    els.skill = select([{ value: "", label: t("skills.noSkill") }], "",
      (value) => {
        const found = skills.find((s) => s.name === value);
        if (found) selectSkill(found); else clearSkill();
      }, { "aria-label": t("skills.pick") });
    els.team = select([{ value: "", label: t("chat.teamNone") }], "",
      (value) => {
        team = teams.find((item) => item.id === value) || null;
        renderTeamSelector();
      }, { "aria-label": t("chat.team") });
    // Reasoning: auto = the model's default; on/off is sent with each message
    els.think = select([
      { value: "auto", label: t("chat.thinkAuto") },
      { value: "on", label: t("chat.thinkOn") },
      { value: "off", label: t("chat.thinkOff") }], loadThink(),
      (value) => saveThink(value), { "aria-label": t("chat.think") });
    // Supervision: one choice for every question before something leaves
    els.supervision = select([
      { value: "manual", label: t("supervision.manual") },
      { value: "automatic", label: t("supervision.automatic") }], supervisionMode(),
      async (value) => {
        if (value === "automatic" && !(await Supervision.confirm())) {
          els.supervision.value = supervisionMode();
          return;
        }
        try {
          await App.saveConfig({ "privacy.supervision": value }, { quiet: true });
          updateHint();
          UI.toast(t(`supervision.${value}Toast`));
        } catch (e) { UI.toast(e.message, "error"); els.supervision.value = supervisionMode(); }
      }, { "aria-label": t("supervision.label") });
    els.useTools = h("input", { type: "checkbox" });
    els.useToolsRow = h("label.inline.small.tools-toggle",
      els.useTools, h("span", t("chat.useTools")));
    els.useToolsRow.title = t("chat.useToolsHint");
    els.useToolsRow.style.display = "none";
    const composer = h("div.composer",
      els.attachList,
      els.recipeTag,
      els.skillTag,
      els.skillOffer,
      els.input,
      // every option keeps its name above it; the full value shows on hover
      h("div.composer-fields",
        field(t("chat.mode"), els.mode),
        field(t("chat.model"), els.model),
        field(t("chat.think"), els.think),
        field(t("supervision.label"), els.supervision),
        field(t("skills.pick"), els.skill),
        field(t("chat.team"), els.team)),
      h("div.composer-bar",
        button(t("chat.attach"), () => els.file.click(), "ghost small", { title: t("chat.attachHint") }),
        els.file,
        els.author,
        els.useToolsRow,
        h("span.spacer"), els.stop, els.send),
      els.hint);
    els.projectStrip = h("div.project-strip");
    UI.append(root, h("div.chat-layout", els.side,
      h("div.chat-main", els.projectStrip, h("header.chat-head", els.title, els.picker, els.actions),
        els.thread, composer)));
    refreshModels();
    updateHint();
  }

  // ---- projects (3.1) ------------------------------------------------------------
  /* A project is a folder of its own: its documents, its memory and its chats.
     Personal conversations never read a project, and a project reads the
     personal sources only if you allow it. */
  const activeProject = () => projects.items.find((p) => p.id === projects.active) || null;

  async function loadProjects() {
    try { projects = await Api.get("/api/projects"); } catch (_) { /* keep the last list */ }
    renderProjects();
    await loadSkills();
    await loadAgentTools();
    await loadTeams();
  }

  function renderProjects() {
    clear(els.projectStrip);
    const sel = h("select.project-select", { "aria-label": t("project.label") });
    sel.appendChild(h("option", { value: "" }, t("project.personal")));
    for (const p of projects.items) {
      const o = h("option", { value: p.id, disabled: p.available === false },
        p.available === false ? `${p.name} (${t("project.unavailable")})` : p.name);
      if (p.id === projects.active) o.selected = true;
      sel.appendChild(o);
    }
    sel.appendChild(h("option", { value: "__new" }, `+ ${t("project.new")}`));
    sel.appendChild(h("option", { value: "__open" }, t("project.open")));
    sel.appendChild(h("option", { value: "__restore" }, t("project.restore")));
    sel.addEventListener("change", () => onProjectChoice(sel.value));
    const p = activeProject();
    const actions = [];
    if (p) {
      const incl = h("input", { type: "checkbox" });
      incl.checked = !!p.include_personal;
      incl.addEventListener("change", async () => {
        try {
          await Api.request("PATCH", `/api/projects/${encodeURIComponent(p.id)}`, { include_personal: incl.checked });
          await loadProjects();
        } catch (e) { UI.toast(e.message, "error"); }
      });
      actions.push(h("label.inline.small", { title: t("project.includePersonalHint") }, incl,
        h("span", t("project.includePersonal"))));
      actions.push(button(t("project.documents"), showDocuments, "ghost small"));
      actions.push(button(t("skills.manage"), showSkills, "ghost small"));
      actions.push(button(t("project.export"), exportProject, "ghost small"));
      actions.push(button(t("project.close"), closeProject, "ghost small"));
    }
    els.projectStrip.appendChild(h("div.project-row",
      h("label.inline", h("span.project-label", t("project.label")), sel), h("span.spacer"), actions));
    if (p) {
      els.projectStrip.appendChild(h("p.project-path", { title: p.path }, p.path));
      if (p.cloud_warning) els.projectStrip.appendChild(h("p.note.project-warning", t("project.cloudWarning")));
    }
  }

  // ---- skills (3.4): offer, pick, import; never run anything -------------------
  async function loadSkills() {
    if (!projects.active) {
      skills = [];
      if (skill) { skill = null; renderSkillTag(); }
      renderSkillSelector();
      renderSkillOffer();
      return;
    }
    try {
      const data = await Api.get(`/api/skills?project_id=${encodeURIComponent(projects.active)}`);
      skills = data.skills || [];
    } catch (_) { skills = []; }
    if (skill && !skills.some((s) => s.name === skill.name)) {
      skill = null;
      renderSkillTag();
    }
    renderSkillSelector();
    renderSkillOffer();
  }

  function renderSkillSelector() {
    if (!els.skill) return;
    clear(els.skill);
    const first = projects.active
      ? (skills.length ? t("skills.noSkill") : t("skills.noneAvailable"))
      : t("skills.needProject");
    els.skill.appendChild(h("option", { value: "" }, first));
    for (const s of skills) {
      const opt = h("option", { value: s.name }, s.name);
      if (skill && skill.name === s.name) opt.selected = true;
      els.skill.appendChild(opt);
    }
    els.skill.disabled = !projects.active || !skills.length;
  }

  function selectSkill(s) {
    if (!s || !s.name) return;
    skill = { name: s.name, description: s.description || "", sha256: s.sha256 || "" };
    skillOffer = null;
    renderSkillTag();
    renderSkillOffer();
    renderSkillSelector();
  }

  function clearSkill() {
    skill = null;
    renderSkillTag();
    renderSkillOffer();
    renderSkillSelector();
  }

  function renderSkillTag() {
    if (!els.skillTag) return;
    clear(els.skillTag);
    els.skillTag.hidden = !skill;
    if (!skill) return;
    els.skillTag.appendChild(h("span.chip.ok", { title: skill.sha256 ? t("skills.hashTitle").replace("{sha}", skill.sha256) : "" },
      `${t("skills.active")}: ${skill.name}`,
      h("button.chip-x", { type: "button", onclick: clearSkill,
        "aria-label": t("skills.clear") }, "×")));
    els.skillTag.appendChild(h("span.muted.small", t("skills.activeNote")));
  }

  function scheduleSkillOffer() {
    clearTimeout(skillOfferTimer);
    skillOfferTimer = null;
    if (!projects.active || skill) {
      skillOffer = null;
      renderSkillOffer();
      return;
    }
    const text = els.input.value.trim();
    if (text.length < 3) {
      skillOffer = null;
      renderSkillOffer();
      return;
    }
    skillOfferTimer = setTimeout(() => fetchSkillOffer(text), 350);
  }

  async function fetchSkillOffer(text) {
    try {
      const data = await Api.post("/api/skills/match", {
        project_id: projects.active, text });
      if (skill || els.input.value.trim() !== text) return;
      skillOffer = (data.suggestions || [])[0] || null;
    } catch (_) { skillOffer = null; }
    renderSkillOffer();
  }

  function renderSkillOffer() {
    if (!els.skillOffer) return;
    clear(els.skillOffer);
    els.skillOffer.hidden = !skillOffer;
    if (!skillOffer) return;
    els.skillOffer.appendChild(h("div.skill-offer-row",
      h("span", t("skills.offer").replace("{name}", skillOffer.name)),
      h("span.muted.small", skillOffer.description || ""),
      button(t("skills.use"), () => selectSkill(skillOffer), "primary small"),
      h("button.chip-x", { type: "button", onclick: () => { skillOffer = null; renderSkillOffer(); },
        "aria-label": t("skills.dismiss") }, "×")));
  }

  // ---- teams (3.5, D-019): a stored plan template for one message -----------
  async function loadTeams() {
    try {
      const payload = await Api.get("/api/teams");
      teams = payload.teams || [];
    } catch (_) { teams = []; }
    if (team && !teams.some((item) => item.id === team.id)) team = null;
    renderTeamSelector();
  }

  function renderTeamSelector() {
    if (!els.team) return;
    clear(els.team);
    els.team.appendChild(h("option", { value: "" }, t("chat.teamNone")));
    for (const item of teams) {
      const option = h("option", { value: item.id },
        item.builtin ? `${item.name} · ${t("teams.builtin")}` : item.name);
      if (team && team.id === item.id) option.selected = true;
      els.team.appendChild(option);
    }
    els.team.disabled = !teams.length;
  }

  async function useTeam(teamId) {
    await loadTeams();
    team = teams.find((item) => item.id === teamId) || null;
    renderTeamSelector();
    updateHint();
  }

  async function refreshTeams() { await loadTeams(); }

  async function showSkills() {
    if (!projects.active) { UI.toast(t("skills.needProject"), "error"); return; }
    let data;
    try {
      data = await Api.get(`/api/skills?project_id=${encodeURIComponent(projects.active)}`);
    } catch (e) { UI.toast(e.message, "error"); return; }
    const list = h("div.skill-list");
    if (!(data.skills || []).length) list.appendChild(h("p.muted", t("skills.empty")));
    for (const s of data.skills || []) {
      const ignored = s.ignored || [];
      list.appendChild(h("div.skill-row",
        h("div.skill-head", h("strong", s.name), chip(UI.fmtBytes(s.size))),
        h("p.skill-desc", s.description || ""),
        h("p.muted.small", `${t("skills.source")}: ${s.source}`),
        h("p.muted.small", `${t("skills.allowed")}: ${(s.allowed_tools || []).join(", ") || t("skills.none")} — ${t("skills.notGranted")}`),
        s.compatibility ? h("p.muted.small", `${t("skills.compatibility")}: ${s.compatibility}`) : null,
        s.license ? h("p.muted.small", `${t("skills.license")}: ${s.license}`) : null,
        s.warnings && s.warnings.length
          ? h("p.note", `${t("skills.warnings")}: ${s.warnings.join("; ")}`) : null,
        ignored.length
          ? h("details", h("summary", t("skills.ignored").replace("{n}", ignored.length)),
              h("ul", ignored.map((i) => h("li", `${i.path} — ${i.reason}`))))
          : h("p.muted.small", t("skills.nothingIgnored")),
        h("div.inline-form", button(t("skills.use"), () => {
          selectSkill(s);
          UI.toast(t("skills.selected").replace("{name}", s.name), "ok");
        }, "small"))));
    }
    const errors = data.errors || [];
    const path = h("input.text", { type: "text", placeholder: "~/Downloads/my-skill",
      "aria-label": t("skills.folder") });
    const overwrite = h("input", { type: "checkbox" });
    const result = h("div.skill-import-result");
    const importBtn = button(t("skills.import"), async () => {
      if (!path.value.trim()) return;
      importBtn.disabled = true;
      try {
        const res = await Api.post("/api/skills/import", {
          project_id: projects.active, path: path.value.trim(),
          overwrite: overwrite.checked });
        const imported = res.skill || {};
        clear(result);
        result.appendChild(h("p.ok", t("skills.imported").replace("{name}", imported.name || "")));
        result.appendChild(h("p.muted.small", t("skills.copied").replace("{n}", (imported.copied || []).length)));
        if (imported.ignored && imported.ignored.length) {
          result.appendChild(h("details", { open: true },
            h("summary", t("skills.ignored").replace("{n}", imported.ignored.length)),
            h("ul", imported.ignored.map((i) => h("li", `${i.path} — ${i.reason}`)))));
        }
        await loadSkills();
      } catch (e) {
        clear(result);
        result.appendChild(h("p.error", e.message));
      }
      importBtn.disabled = false;
    }, "primary small");
    UI.modal(t("skills.title"), h("div.skill-panel",
      h("h3", t("skills.installed")), list,
      errors.length ? h("details", h("summary", t("skills.errors").replace("{n}", errors.length)),
        h("ul", errors.map((e) => h("li", `${e.path} — ${e.reason}`)))) : null,
      h("section.skill-import",
        h("h3", t("skills.importTitle")),
        h("p.muted", t("skills.importHelp")),
        h("div.inline-form", path, importBtn),
        h("label.inline.small", overwrite, h("span", t("skills.overwrite"))),
        result)), [{ label: t("common.close"), value: null, kind: "primary" }]);
  }

  /* 3.4, D-011: the toggle is offered only when at least one MCP tool is
     approved for this project. Off by default and reset after each message. */
  async function loadAgentTools() {
    try {
      agentTools = await Api.get(`/api/agent/tools?project=${encodeURIComponent(projects.active || "")}`);
    } catch (_) {
      agentTools = { available: false, mcp_approved: false, tools: [] };
    }
    const offered = !!(agentTools.available && agentTools.mcp_approved);
    if (!offered) els.useTools.checked = false;
    els.useToolsRow.style.display = offered ? "" : "none";
    els.useToolsRow.title = agentTools.available
      ? t("chat.useToolsHint")
      : (agentTools.reason || t("chat.useToolsUnavailable"));
  }

  async function onProjectChoice(value) {
    if (value === "__new") return newProject();
    if (value === "__open") return openProject();
    if (value === "__restore") return restoreProject();
    try { await Api.put("/api/projects/active", { id: value }); } catch (e) { UI.toast(e.message, "error"); }
    active = null;
    await loadProjects();
    await loadConversations();
  }

  async function newProject() {
    const name = h("input.text", { type: "text", placeholder: t("project.namePlaceholder"),
      "aria-label": t("project.name") });
    const where = h("input.text", { type: "text", value: projects.default_parent || "",
      "aria-label": t("project.where") });
    const body = h("div.form-stack",
      h("label.stack", h("span", t("project.name")), name),
      h("label.stack", h("span", t("project.where")), where),
      h("p.muted", t("project.newHint")),
      projects.default_parent_warning ? h("p.note", t("project.cloudWarning")) : null);
    setTimeout(() => name.focus(), 50);
    const ok = await UI.modal(t("project.new"), body, [
      { label: t("common.cancel"), value: false, kind: "ghost" },
      { label: t("project.create"), value: true, kind: "primary" }]);
    if (!ok || !name.value.trim()) { renderProjects(); return; }
    try {
      const p = await Api.post("/api/projects", { name: name.value.trim(), parent: where.value.trim() || null });
      UI.toast(t("project.created").replace("{path}", p.path), "ok");
    } catch (e) { UI.toast(e.message, "error"); }
    active = null;
    await loadProjects();
    await loadConversations();
  }

  async function openProject() {
    const path = h("input.text", { type: "text", placeholder: "~/Documents/Swarmbly/…",
      "aria-label": t("project.folder") });
    setTimeout(() => path.focus(), 50);
    const ok = await UI.modal(t("project.open"), h("div.form-stack",
      h("label.stack", h("span", t("project.folder")), path), h("p.muted", t("project.openHint"))), [
      { label: t("common.cancel"), value: false, kind: "ghost" },
      { label: t("project.openAction"), value: true, kind: "primary" }]);
    if (!ok || !path.value.trim()) { renderProjects(); return; }
    try {
      const p = await Api.post("/api/projects/open", { path: path.value.trim() });
      UI.toast(t("project.opened").replace("{n}", p.chats_added || 0), "ok");
    } catch (e) { UI.toast(e.message, "error"); }
    active = null;
    await loadProjects();
    await loadConversations();
  }

  async function rawPost(path, blob) {
    const resp = await fetch(path, { method: "POST", body: blob,
      headers: { "X-Swarmbly-Token": Api.TOKEN, "Content-Type": "application/octet-stream" } });
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) throw new Error(data.detail || resp.statusText);
    return data;
  }

  function restoreProject() {
    const input = h("input", { type: "file", accept: ".swarmbly", hidden: true });
    input.addEventListener("change", async () => {
      const file = input.files[0];
      input.remove();
      if (!file) { renderProjects(); return; }
      let info;
      try { info = await rawPost("/api/projects/inspect", file); } catch (e) {
        UI.toast(`${t("project.badPackage")} ${e.message}`, "error"); renderProjects(); return;
      }
      const ok = await UI.modal(t("project.restore"), h("div.form-stack",
        h("p", h("strong", info.project.name)),
        h("p.muted", t("project.restoreSummary").replace("{files}", info.files)
          .replace("{chats}", info.chats).replace("{sources}", info.sources)),
        h("p.muted", t("project.restoreHint").replace("{path}", projects.default_parent || ""))), [
        { label: t("common.cancel"), value: false, kind: "ghost" },
        { label: t("project.restoreAction"), value: true, kind: "primary" }]);
      if (!ok) { renderProjects(); return; }
      try {
        const p = await rawPost("/api/projects/import", file);
        UI.toast(t(p.restored_as_copy ? "project.restoredCopy" : "project.restored")
          .replace("{path}", p.path).replace("{n}", p.chats_added || 0), "ok");
      } catch (e) { UI.toast(e.message, "error"); }
      active = null;
      await loadProjects();
      await loadConversations();
    });
    document.body.appendChild(input);
    input.click();
  }

  /* What C1 can read in this project: every file, how many passages it gave,
     and why a file gave none (e.g. a PDF without a text layer). */
  async function showDocuments() {
    const p = activeProject();
    if (!p) return;
    let docs = [];
    try { docs = await Api.get(`/api/projects/${encodeURIComponent(p.id)}/sources`); } catch (e) {
      UI.toast(e.message, "error"); return;
    }
    const rows = docs.map((d) => h("li",
      h("span", d.rel || d.name), " ",
      d.glossary ? chip(t("project.docGlossary"))
        : d.unreadable ? chip(`${t("project.docUnreadable")}: ${d.unreadable}`, "warn")
        : chip(t("project.docPassages").replace("{n}", d.passages))));
    await UI.modal(t("project.documents"), h("div.form-stack",
      h("p.muted", t("project.documentsHint").replace("{path}", `${p.path}/sources`)),
      docs.length ? h("ul.sources", rows) : h("p", t("project.noDocuments"))),
      [{ label: t("common.close"), value: null, kind: "primary" }]);
  }

  async function exportProject() {
    const p = activeProject();
    if (!p) return;
    try {
      const out = await Api.post(`/api/projects/${encodeURIComponent(p.id)}/export`, {});
      const name = out.path.split(/[\\/]/).pop();
      UI.toast(t("project.exported").replace("{path}", out.path), "ok");
      await Api.download(`/api/projects/${encodeURIComponent(p.id)}/export/${encodeURIComponent(name)}`, name);
    } catch (e) { UI.toast(e.message, "error"); }
  }

  async function closeProject() {
    const p = activeProject();
    if (!p) return;
    const ok = await UI.modal(t("project.closeTitle"), h("p", t("project.closeBody").replace("{path}", p.path)), [
      { label: t("common.cancel"), value: false, kind: "ghost" },
      { label: t("project.close"), value: true, kind: "danger" }]);
    if (!ok) return;
    try { await Api.del(`/api/projects/${encodeURIComponent(p.id)}`); } catch (e) { UI.toast(e.message, "error"); }
    active = null;
    await loadProjects();
    await loadConversations();
  }

  const projectQuery = () => `?project=${encodeURIComponent(projects.active || "")}`;

  function modeOptions() {
    return ["local", "lan", "auto", "internet"].map((m) => ({
      value: m, label: t(`mode.${m}`), disabled: m === "internet" }));
  }

  function updateHint() {
    if (els.supervision) els.supervision.value = supervisionMode();
    const mode = els.mode.value;
    const cfg = App.state.config || {};
    let key = `chat.hint.${mode}`;
    if (mode === "local" && cfg.model?.multi_model) key = "chat.hint.localMulti";
    if (mode !== "local" && (cfg.privacy?.tier || "LOCAL") === "LOCAL") key = "chat.hint.tierLocal";
    if (team) key = "chat.hint.team";
    els.hint.textContent = t(key);
    if (supervisionMode() === "automatic") {
      els.hint.append(` ${t("supervision.hint")} `,
        button(t("supervision.whenLink"), () => Supervision.show(), "ghost small"));
    }
    updateAuthorButton();
  }

  /* 3.4: the author action exists only when tools.author.enabled is true.
     The API refuses too, so a stale page cannot send a name. */
  const AUTHOR_SERVICES = ["orcid", "openalex", "pubmed"];
  // Same handler as /api/author/lookup: the approval route issues the tokens.
  const AUTHOR_APPROVE = "/api/author/approve";
  const AUTHOR_HOSTS = {
    orcid: "pub.orcid.org",
    openalex: "api.openalex.org",
    pubmed: "eutils.ncbi.nlm.nih.gov",
  };
  function authorEnabled() {
    const cfg = App.state.config || {};
    return !!(cfg.tools?.author?.enabled || cfg["tools.author.enabled"]);
  }
  function updateAuthorButton() {
    if (els.author) els.author.hidden = !authorEnabled();
  }

  async function refreshModels() {
    let data;
    try { data = await Api.get("/api/models"); } catch (_) { data = { backends: [] }; }
    const names = [];
    for (const b of data.backends || []) {
      for (const m of b.models || []) if (m.kind !== "embedding") names.push(m.name);
    }
    const current = App.state.config?.model?.model_name || names[0] || "";
    clear(els.model);
    if (!names.length) els.model.appendChild(h("option", { value: "" }, t("chat.noModel")));
    for (const n of names) {
      const o = h("option", { value: n }, n);
      if (n === current) o.selected = true;
      els.model.appendChild(o);
    }
  }

  // ---- conversations ---------------------------------------------------------
  async function loadConversations(openId) {
    try { conversations = await Api.get(`/api/conversations${projectQuery()}`); } catch (_) { conversations = []; }
    renderList();
    const target = openId || active || conversations[0]?.id;
    if (target && conversations.some((c) => c.id === target)) await open(target);
    else renderEmpty();
  }

  function renderList() {
    clear(els.list);
    clear(els.picker);
    if (!active) els.picker.appendChild(h("option", { value: "" }, t("chat.welcomeTitle")));
    for (const c of conversations) {
      const o = h("option", { value: c.id }, c.title || t("chat.untitled"));
      if (c.id === active) o.selected = true;
      els.picker.appendChild(o);
    }
    els.picker.appendChild(h("option", { value: "__new" }, "+ " + t("chat.new")));
    if (!conversations.length) els.list.appendChild(h("li.conv-empty", t("chat.noConversations")));
    for (const c of conversations) {
      els.list.appendChild(h("li", h("button.conv", {
        type: "button", class: c.id === active ? "active" : "",
        onclick: () => open(c.id), title: c.title },
      h("span.conv-title", c.title || t("chat.untitled")),
      h("span.conv-mode", t(`mode.${c.mode}`, c.mode)))));
    }
  }

  function renderEmpty() {
    active = null;
    els.title.textContent = t("chat.welcomeTitle");
    clear(els.thread).appendChild(h("div.empty-state",
      h("p", t("chat.welcome")), recipeCards()));
  }

  // ---- recipes (3.3): "¿Qué quieres hacer?" ----------------------------------------
  /* A recipe fills the request with a template the user completes and turns on
     what that work needs (the table built by code, the query approved before
     the answer). Writing freely, with no card, works as before. */
  const RECIPES = [
    { id: "documents", available: true },
    { id: "table", available: true },
    { id: "research", available: true },
    { id: "list", available: true },
    { id: "code", available: true },
  ];
  const recipeKey = (id) => id.charAt(0).toUpperCase() + id.slice(1);

  function recipeCards() {
    return h("section.recipes", { "aria-label": t("chat.recipesTitle") },
      h("h2.recipes-title", t("chat.recipesTitle")),
      h("div.recipe-grid", RECIPES.map((r) => {
        const k = recipeKey(r.id);
        const card = h("button.recipe-card", { type: "button", disabled: !r.available,
          title: r.available ? t(`chat.recipe${k}Desc`) : t("chat.recipeSoon") },
          h("strong", t(`chat.recipe${k}`)),
          h("span.muted", r.available ? t(`chat.recipe${k}Desc`) : t("chat.recipeSoon")));
        if (r.available) card.addEventListener("click", () => pickRecipe(r.id));
        return card;
      })),
      h("p.muted.small", t("chat.recipesHint")));
  }

  async function pickRecipe(id) {
    if (id === "list") return openListRecipe();
    if (id === "code") return openCodeRecipe();
    recipe = id;
    const template = t(`chat.recipe${recipeKey(id)}Template`);
    els.input.value = template;
    els.input.focus();
    // the first part to fill in, selected
    const start = template.indexOf("[");
    const end = template.indexOf("]", start);
    if (start >= 0 && end > start) els.input.setSelectionRange(start, end + 1);
    else els.input.setSelectionRange(template.length, template.length);
    showRecipeTag();
  }

  function showRecipeTag() {
    clear(els.recipeTag);
    els.recipeTag.hidden = !recipe;
    if (!recipe) return;
    els.recipeTag.appendChild(h("span.chip.ok", t(`chat.recipe${recipeKey(recipe)}`),
      h("button.chip-x", { type: "button", title: t("chat.recipeClear"), "aria-label": t("chat.recipeClear"),
        onclick: () => { recipe = null; showRecipeTag(); } }, "×")));
    els.recipeTag.appendChild(h("span.muted.small", t(`chat.recipe${recipeKey(recipe)}Note`)));
  }

  /* Recipe 4: a pasted list or a CSV column, the operation, and a preview of
     exactly what would leave before either choice is made. */
  async function openListRecipe() {
    recipe = null;
    showRecipeTag();
    const p = activeProject();
    let sources = [];
    try {
      sources = p ? await Api.get(`/api/projects/${encodeURIComponent(p.id)}/sources`)
                  : await Api.get("/api/lce/sources");
    } catch (_) { sources = []; }
    const csvs = sources.filter((d) => /\.csv$/i.test(String(d.rel || d.name || "")));
    const items = h("textarea.text", { rows: 8, "aria-label": t("chat.listItems") });
    const itemsLabel = h("label.stack", h("span", t("chat.listItems")), items);
    const file = select([{ value: "", label: t("chat.listPaste") },
      ...csvs.map((d) => ({ value: d.rel || d.name, label: d.rel || d.name }))], "",
      null, { "aria-label": t("chat.listCsvFile") });
    const column = h("input.text", { type: "text", placeholder: t("chat.listColumnHint"),
      "aria-label": t("chat.listCsvColumn") });
    const csvBox = h("div.form-stack",
      h("label.stack", h("span", t("chat.listCsvColumn")), column));
    csvBox.style.display = "none";
    file.addEventListener("change", () => {
      csvBox.style.display = file.value ? "" : "none";
      itemsLabel.style.display = file.value ? "none" : "";
    });
    const operation = h("input.text", { type: "text", placeholder: t("chat.listOperationHint"),
      "aria-label": t("chat.listOperation") });
    const ok = await UI.modal(t("chat.recipeList"), h("div.form-stack",
      h("p", t("chat.listIntro")),
      itemsLabel,
      csvs.length ? h("label.stack", h("span", t("chat.listOrCsv")), file) : null,
      csvBox,
      h("label.stack", h("span", t("chat.listOperation")), operation),
      h("p.muted", t("chat.listPreviewHint"))), [
      { label: t("common.cancel"), value: false, kind: "ghost" },
      { label: t("chat.listPreview"), value: true, kind: "primary" }]);
    if (!ok) return;
    const op = operation.value.trim();
    if (!op) { UI.toast(t("chat.listOperationEmpty"), "error"); return; }
    const source = file.value ? { kind: "csv", file: file.value, column: column.value.trim() }
      : { kind: "pasted" };
    if (source.kind === "csv" && !source.column) {
      UI.toast(t("chat.listColumnEmpty"), "error"); return;
    }
    if (source.kind === "pasted" && !items.value.trim()) {
      UI.toast(t("chat.listItemsEmpty"), "error"); return;
    }
    let preview;
    try {
      preview = await Api.post("/api/recipes/list/preview", {
        items: source.kind === "pasted" ? items.value : "", operation: op,
        where: "local", source, project_id: projects.active || "" });
    } catch (e) { UI.toast(e.message, "error"); return; }
    return showListPreview(preview, { source });
  }

  async function showListPreview(preview, base) {
    const swarm = h("input", { type: "radio", name: "list-where", value: "swarm" });
    const local = h("input", { type: "radio", name: "list-where", value: "local" });
    if (preview.default_where === "swarm") swarm.checked = true; else local.checked = true;
    if (!preview.nodes_available) swarm.disabled = true;
    const shown = preview.items.slice(0, 50);
    const box = h("div.form-stack",
      h("p", t("chat.listWhatLeaves")),
      h("p", h("strong", preview.operation)),
      h("p.muted", t("chat.listCount").replace("{n}", preview.count)
        .replace("{d}", preview.duplicates)),
      h("ul.sources", shown.map((item, i) => h("li", h("span.muted", `${i + 1}. `), item))),
      preview.items.length > shown.length
        ? h("p.muted", t("chat.listMore").replace("{n}", preview.items.length - shown.length)) : null,
      h("p.muted", t("chat.listNodes").replace("{n}", preview.nodes_available)),
      preview.local_only_reason ? h("p.note", preview.local_only_reason) : null,
      h("div.form-stack",
        h("label.inline", swarm, h("span", t("chat.listWhereSwarm"))),
        h("label.inline", local, h("span", t("chat.listWhereLocal")))));
    const ok = await UI.modal(t("chat.listPreviewTitle"), box, [
      { label: t("common.cancel"), value: false, kind: "ghost" },
      { label: t("chat.listSend"), value: true, kind: "primary" }]);
    if (!ok) return;
    const where = swarm.checked ? "swarm" : "local";
    return sendListJob({ items: preview.items, operation: preview.operation,
      where, source: base.source });
  }

  async function sendListJob(job) {
    const mode = job.where === "swarm" ? "lan" : "local";
    if (!active) {
      const conv = await Api.post("/api/conversations", {
        mode, model: els.model.value, project_id: projects.active || "" });
      active = conv.id;
    }
    let res;
    try {
      res = await Api.post(`/api/conversations/${encodeURIComponent(active)}/messages`, {
        text: job.operation, mode, model: els.model.value, recipe: "list",
        list_job: job, think: thinkValue() });
    } catch (err) { UI.toast(err.message, "error"); return; }
    els.thread.querySelector(".empty-state")?.remove();
    track(res);
    conversations = await Api.get(`/api/conversations${projectQuery()}`);
    renderList();
    els.title.textContent = conversations.find((c) => c.id === active)?.title || "";
  }

  /* Recipe 5: the model writes a short script for the selected table/file.
     Nothing runs until the user approves the script; approval is the only
     endpoint that issues the broker's one-time token. */
  async function codeStatus() {
    try { return await Api.get("/api/recipes/code/status"); }
    catch (_) { return { available: false, reason: t("chat.codeUnavailable") }; }
  }

  async function openCodeRecipe(opts = {}) {
    recipe = null;
    showRecipeTag();
    const status = await codeStatus();
    if (!status.available) {
      const prep = status.preparation?.status;
      const notPrepared = prep === "missing" || prep === "stale";
      const titleKey = prep === "preparing" ? "chat.codePreparing"
        : prep === "refused" ? "chat.codeLowMemory"
        : prep === "failed" ? "chat.codePrepareFailed"
        : notPrepared ? "chat.codeNotPrepared" : "chat.codeUnavailable";
      const hintKey = prep === "preparing" ? "chat.codePreparingHint"
        : prep === "refused" ? "chat.codeLowMemoryHint"
        : prep === "failed" ? "chat.codePrepareFailedHint"
        : notPrepared ? "chat.codeNotPreparedHint" : "chat.codeUnavailableHint";
      return UI.modal(t("chat.recipeCode"), h("div.form-stack",
        h("p", t(titleKey)),
        h("p.muted", t(hintKey))), [
        { label: t("common.close"), value: null, kind: "ghost" }]);
    }
    if (opts.correctionOf) {
      return proposeCode(opts.question || "", opts.files || [], opts.correctionOf);
    }
    let sources = [];
    try {
      sources = await Api.get(`/api/recipes/code/sources?project_id=${
        encodeURIComponent(projects.active || "")}`);
    } catch (_) { sources = []; }
    if (!sources.length) {
      return UI.modal(t("chat.recipeCode"), h("p", t("chat.codeNoSources")), [
        { label: t("common.close"), value: null, kind: "ghost" }]);
    }
    const boxes = [];
    const list = h("div.form-stack", sources.map((d) => {
      const box = h("input", { type: "checkbox", value: d.rel || d.name || "" });
      boxes.push(box);
      return h("label.inline", box, h("span", d.rel || d.name || ""));
    }));
    const question = h("textarea.text", { rows: 3, "aria-label": t("chat.codeQuestion"),
      placeholder: t("chat.codeQuestionHint") });
    const ok = await UI.modal(t("chat.recipeCode"), h("div.form-stack",
      h("p", t("chat.codeIntro")),
      h("p", h("strong", t("chat.codeFiles"))), list,
      h("label.stack", h("span", t("chat.codeQuestion")), question),
      h("p.muted", t("chat.codeSampleHint"))), [
      { label: t("common.cancel"), value: false, kind: "ghost" },
      { label: t("chat.codePropose"), value: true, kind: "primary" }]);
    if (!ok) return;
    const files = boxes.filter((b) => b.checked).map((b) => b.value);
    if (!files.length) { UI.toast(t("chat.codePickFile"), "error"); return; }
    const q = question.value.trim();
    if (!q) { UI.toast(t("chat.codeQuestionEmpty"), "error"); return; }
    return proposeCode(q, files, "");
  }

  async function proposeCode(question, files, correctionOf) {
    UI.toast(t("chat.codeWriting"), "");
    let proposal;
    try {
      proposal = await Api.post("/api/recipes/code/propose", {
        conversation_id: active || "", project_id: projects.active || "",
        question, files, model: els.model.value,
        correction_of: correctionOf || "" });
    } catch (err) { UI.toast(err.message, "error"); return; }
    return showCodeApproval(proposal);
  }

  async function showCodeApproval(proposal) {
    const pre = h("pre.code-script", { style: "max-height: 20rem; overflow: auto; white-space: pre-wrap;" },
      proposal.script);
    const fileList = h("ul.sources", (proposal.files || []).map((f) =>
      h("li", h("span.muted", "· "), f.name)));
    const limits = proposal.limits || {};
    const limitText = t("chat.codeLimitsText")
      .replace("{time}", limits.deadline_s)
      .replace("{memory}", limits.memory_mib)
      .replace("{output}", limits.output_mib)
      .replace("{disk}", limits.max_out_mib);
    const ok = await UI.modal(t("chat.codeProposalTitle"), h("div.form-stack",
      h("p", t("chat.codeProposalIntro")),
      h("p", h("strong", t("chat.codeFilesWillSee"))), fileList,
      h("p", h("strong", t("chat.codeScript"))), pre,
      h("p.muted", limitText),
      proposal.watchdog_only ? h("p.note", t("chat.codeWatchdog")) : null,
      h("p.muted", t("chat.codeApproveHint"))), [
      { label: t("chat.codeCancel"), value: false, kind: "ghost" },
      { label: t("chat.codeRun"), value: true, kind: "primary" }]);
    if (!ok) {
      try { await Api.post("/api/recipes/code/cancel", { proposal_id: proposal.proposal_id }); }
      catch (_) { /* it already expired */ }
      return;
    }
    UI.toast(t("chat.codeRunning"), "");
    let res;
    try {
      res = await Api.post("/api/recipes/code/approve", { proposal_id: proposal.proposal_id });
    } catch (err) { UI.toast(err.message, "error"); return; }
    active = res.assistant_message.conversation_id;
    await loadConversations(active);
    UI.toast(t("chat.codeDone"), "ok");
  }

  async function correctCode(m) {
    const run = m.meta?.code_run || {};
    if (!run.proposal_id) return;
    return openCodeRecipe({ correctionOf: run.proposal_id, question: run.question || "",
      files: run.file_refs || [] });
  }

  /* Research: the query is proposed before the answer, and nothing is sent
     until the user approves it (and may edit it). The optional author field
     opens the same consent box an author lookup always uses. */
  /* The proposed query and, when there is one, its English version: both are
     searched ("… | …"), and the user sees and may edit both before sending. */
  function withAlt(offer) {
    const q = (offer && offer.query) || "";
    const alt = (offer && offer.query_alt) || "";
    return alt && !q.includes("|") ? `${q} | ${alt}` : q;
  }

  /* One composer option: its name above, the select below at full width. */
  function field(label, control, wide = false) {
    const sync = () => {
      const opt = control.options?.[control.selectedIndex];
      control.title = opt ? opt.textContent : "";
    };
    control.addEventListener("change", sync);
    control.addEventListener("mouseenter", sync);
    control.addEventListener("focus", sync);
    return h("label.cfield", { class: wide ? "wide" : null }, h("span.cfield-label", label), control);
  }

  /* Which pages of an approved search are opened and read: remembered on
     this computer, the setting's value the first time. */
  function loadReadMode() {
    try {
      const v = localStorage.getItem("swarmbly.readPages");
      if (["trusted", "all", "none"].includes(v)) return v;
    } catch (_) { /* private window */ }
    return App.state.config?.web?.read_pages || "trusted";
  }
  function saveReadMode(v) { try { localStorage.setItem("swarmbly.readPages", v); } catch (_) { /* ignore */ } }
  function readModeSelect() {
    return select([
      { value: "trusted", label: t("chat.readTrusted") },
      { value: "all", label: t("chat.readAll") },
      { value: "none", label: t("chat.readNone") }], loadReadMode(), null, { "aria-label": t("chat.readMode") });
  }

  function supervisionMode() {
    return App.state.config?.privacy?.supervision === "automatic" ? "automatic" : "manual";
  }

  async function approveResearch(text) {
    let proposed = "", removed = [], empty = false, personal = true;
    try {
      const offer = await Api.post("/api/recipes/query", { text, project_id: projects.active || "" });
      personal = offer.personal !== false;
      proposed = withAlt(offer);
      removed = offer.removed || [];
      empty = !!offer.empty;
    } catch (e) { proposed = ""; }
    if (supervisionMode() === "automatic" && proposed && !empty && !personal) {
      // The guard already took the private terms out of this query.
      return { query: proposed, read_pages: "", author: "", automatic: true };
    }
    const q = h("input.text", { type: "text", value: proposed, "aria-label": t("chat.webQuery") });
    const author = h("input.text", { type: "text", value: "",
      "aria-label": t("chat.recipeResearchAuthor"),
      placeholder: t("chat.recipeResearchAuthorHint") });
    const authorBox = authorEnabled()
      ? h("label.stack.author-research", h("span", t("chat.recipeResearchAuthor")), author,
          h("span.muted.small", t("chat.recipeResearchAuthorHelp")))
      : null;
    setTimeout(() => q.focus(), 50);
    const removedNote = removed.length
      ? h("p.muted", t("chat.webOfferRemoved").replace("{terms}", removed.join(", ")))
      : null;
    const emptyNote = empty ? h("p.note", t("chat.webOfferEmpty")) : null;
    const readSel = readModeSelect();
    const ok = await UI.modal(t("chat.recipeResearch"), h("div.form-stack",
      h("p", t("chat.recipeResearchAsk")),
      h("label.stack", h("span", t("chat.webQuery")), q),
      removedNote, emptyNote,
      h("label.stack", h("span", t("chat.readMode")), readSel, h("span.muted.small", t("chat.readModeHelp"))),
      authorBox,
      h("p.muted", t("chat.webHint"))), [
      { label: t("common.cancel"), value: false, kind: "ghost" },
      { label: t("chat.recipeResearchSend"), value: true, kind: "primary" }]);
    if (!ok || !q.value.trim()) return null;
    saveReadMode(readSel.value);
    return { query: q.value.trim(), read_pages: readSel.value,
      author: authorBox ? author.value.trim() : "" };
  }

  /* 3.4 author search: the consent box is the only way a lookup starts.
     The name stays exactly as written; services default to all three. */
  async function openAuthorConsent(initialName = "") {
    if (!authorEnabled()) {
      UI.toast(t("chat.authorDisabled"), "error");
      return false;
    }
    const name = h("input.text", { type: "text", value: initialName || "",
      maxlength: "200", "aria-label": t("chat.authorName") });
    const boxes = {};
    const sentence = h("p.note.author-consent-sentence");
    const chosen = () => AUTHOR_SERVICES.filter((service) => boxes[service].checked);
    const refreshSentence = () => {
      const hosts = chosen().map((service) => AUTHOR_HOSTS[service]).join(", ");
      sentence.textContent = t("chat.authorConsent").replace("{hosts}",
        hosts || t("chat.authorNoService"));
    };
    const serviceRows = AUTHOR_SERVICES.map((service) => {
      const box = h("input", { type: "checkbox" });
      box.checked = true;                       // default: all three
      box.addEventListener("change", refreshSentence);
      boxes[service] = box;
      return h("label.author-service", box,
        h("span", t(`chat.authorService.${service}`)),
        h("span.muted", AUTHOR_HOSTS[service]));
    });
    refreshSentence();
    setTimeout(() => name.focus(), 50);
    const ok = await UI.modal(t("chat.authorTitle"), h("div.form-stack",
      h("p", t("chat.authorIntro")),
      h("label.stack", h("span", t("chat.authorName")), name),
      h("fieldset.author-services", h("legend", t("chat.authorServices")), serviceRows),
      sentence,
      h("p.muted.small", t("chat.authorNote"))), [
      { label: t("common.cancel"), value: false, kind: "ghost" },
      { label: t("chat.authorRun"), value: "run", kind: "primary" }]);
    if (ok !== "run") return false;             // Cancel sends nothing at all
    if (!name.value.trim()) {
      UI.toast(t("chat.authorNameEmpty"), "error");
      return false;
    }
    const services = chosen();
    if (!services.length) {
      UI.toast(t("chat.authorChooseService"), "error");
      return false;
    }
    const conversationId = await ensureConversation();
    if (!conversationId) return false;
    let response;
    try {
      response = await Api.post(AUTHOR_APPROVE, {
        conversation_id: conversationId,
        name: name.value,                        // the exact text in the box
        services,
      });
    } catch (err) {
      UI.toast(err.message, "error");
      return false;
    }
    return handleAuthorResponse(response, conversationId, name.value, services);
  }

  async function ensureConversation() {
    if (active) return active;
    try {
      const conv = await Api.post("/api/conversations", { mode: els.mode.value,
        model: els.model.value, project_id: projects.active || "" });
      active = conv.id;
      els.title.textContent = conv.title || t("chat.untitled");
      conversations = await Api.get(`/api/conversations${projectQuery()}`);
      renderList();
      return active;
    } catch (err) {
      UI.toast(err.message, "error");
      return null;
    }
  }

  /* The first ORCID answer had several people: no works were fetched. Ask
     which person, then make a new call with that iD only after the pick. */
  async function pickAuthorCandidate(response, name, services) {
    const radios = [];
    const rows = (response.candidates || []).map((candidate, index) => {
      const radio = h("input", { type: "radio", name: "author-candidate",
        value: candidate.orcid || "" });
      if (index === 0) radio.checked = true;
      radios.push(radio);
      return h("label.author-candidate", radio,
        h("span.author-candidate-name", candidate.name || t("chat.authorNoName")),
        h("code", candidate.orcid || ""),
        candidate.affiliation ? h("span.muted", candidate.affiliation) : null);
    });
    const ok = await UI.modal(t("chat.authorPickTitle"), h("div.form-stack",
      h("p", t("chat.authorPickIntro")),
      h("p.muted", t("chat.authorPickName").replace("{name}", name)),
      h("div.author-candidates", rows.length ? rows : h("p.note", t("chat.authorNoCandidates")))),
      [
        { label: t("common.cancel"), value: false, kind: "ghost" },
        { label: t("chat.authorPick"), value: "pick", kind: "primary" }]);
    if (ok !== "pick") return false;            // no works fetched until a pick
    const radio = radios.find((item) => item.checked);
    if (!radio || !radio.value) {
      UI.toast(t("chat.authorPickOne"), "error");
      return false;
    }
    let picked;
    try {
      picked = await Api.post(AUTHOR_APPROVE, {
        conversation_id: response.conversation_id || active,
        name, services, orcid: radio.value,
        candidates_shown: response.author?.candidates_shown || 0,
      });
    } catch (err) {
      UI.toast(err.message, "error");
      return false;
    }
    return handleAuthorResponse(picked, response.conversation_id || active,
      name, services);
  }

  /* Results are already an assistant message built by the server; append it
     without pretending the model is still writing. */
  async function handleAuthorResponse(response, conversationId, name, services) {
    if (response.ambiguous) {
      return pickAuthorCandidate({ ...response, conversation_id: conversationId },
        name, services);
    }
    els.thread.querySelector(".empty-state")?.remove();
    if (response.user_message) els.thread.appendChild(messageEl(response.user_message));
    if (response.assistant_message) {
      els.thread.appendChild(messageEl(response.assistant_message));
    }
    try {
      conversations = await Api.get(`/api/conversations${projectQuery()}`);
      renderList();
      els.title.textContent = conversations.find((c) => c.id === conversationId)?.title || "";
    } catch (_) { /* the answer is already on screen */ }
    scroll();
    return true;
  }

  async function open(id) {
    active = id;
    renderList();
    const conv = conversations.find((c) => c.id === id);
    els.title.textContent = conv?.title || t("chat.untitled");
    if (conv?.mode && conv.mode !== "internet") els.mode.value = conv.mode;
    updateHint();
    const messages = await Api.get(`/api/conversations/${encodeURIComponent(id)}/messages`);
    clear(els.thread);
    for (const m of messages) els.thread.appendChild(messageEl(m));
    if (!messages.length) els.thread.appendChild(h("div.empty-state", recipeCards()));
    scroll();
  }

  async function newConversation() {
    const conv = await Api.post("/api/conversations", { mode: els.mode.value, model: els.model.value,
      project_id: projects.active || "" });
    await loadConversations(conv.id);
    els.input.focus();
  }

  async function deleteConversation() {
    if (!active) return;
    const ok = await UI.modal(t("chat.deleteTitle"), h("p", t("chat.deleteBody")),
      [{ label: t("common.cancel"), value: false, kind: "ghost" },
       { label: t("chat.delete"), value: true, kind: "danger" }]);
    if (!ok) return;
    await Api.del(`/api/conversations/${encodeURIComponent(active)}`);
    active = null;
    await loadConversations();
  }

  async function exportConversation() {
    if (!active) return;
    const fmt = await UI.modal(t("chat.exportTitle"), h("p", t("chat.exportBody")), [
      { label: "Markdown", value: "markdown", kind: "primary" },
      { label: "JSON", value: "json" }, { label: "HTML", value: "html" },
      { label: t("common.cancel"), value: null, kind: "ghost" }]);
    if (!fmt) return;
    const ext = { markdown: "md", json: "json", html: "html" }[fmt];
    Api.download(`/api/conversations/${encodeURIComponent(active)}/export?format=${fmt}`,
      `swarmbly-${active}.${ext}`).catch((e) => UI.toast(e.message, "error"));
  }

  // ---- attachments (text files, read locally) -----------------------------------
  async function addFiles() {
    for (const file of els.file.files) {
      if (file.size > ATTACH_MAX) {
        UI.toast(t("chat.attachTooBig").replace("{name}", file.name), "error");
        continue;
      }
      attachments.push({ name: file.name, text: await file.text() });
    }
    els.file.value = "";
    renderAttachments();
  }

  function renderAttachments() {
    clear(els.attachList);
    attachments.forEach((a, i) => els.attachList.appendChild(h("span.chip.attach", a.name,
      h("button.chip-x", { type: "button", "aria-label": t("chat.removeAttachment"),
        onclick: () => { attachments.splice(i, 1); renderAttachments(); } }, "×"))));
  }

  function composeText() {
    const question = els.input.value.trim();
    if (!attachments.length) return question;
    const blocks = attachments.map((a) => `Attached file \`${a.name}\`:\n\n\`\`\`\n${a.text}\n\`\`\``);
    return `${blocks.join("\n\n")}\n\n${question}`;
  }

  // ---- sending -------------------------------------------------------------------
  async function send() {
    const text = composeText();
    if (!text) return;
    if (recipe && /\[[^\]\n]{2,60}\]/.test(els.input.value.replace(/\[(?:[A-Z]\d+\s*p\d+|W\d+)\]/g, ""))) {
      // a part of the template still to fill in ("[qué datos]")
      UI.toast(t("chat.recipeFill"), "error");
      return;
    }
    const extra = {};
    if (recipe) extra.recipe = recipe;
    if (skill) extra.skill = skill.name;
    if (team) extra.team_id = team.id;
    if (els.useTools.checked) extra.use_tools = true;
    let researchAuthor = "";
    if (!recipe && EXPLICIT_WEB.test(els.input.value)) {
      // "haz búsquedas en internet": ask before answering, not after (the
      // answer used to come from the documents with a button to search later)
      const approved = await approveResearch(els.input.value.trim());
      if (approved) {
        extra.allow_public = true;
        if (approved.automatic) extra.web_automatic = true;
        extra.web_query = approved.query;
        extra.read_pages = approved.read_pages;
      }
    }
    if (recipe === "research") {
      const approved = await approveResearch(els.input.value.trim());
      if (!approved) return;
      extra.allow_public = true;
      if (approved.automatic) extra.web_automatic = true;
      extra.web_query = approved.query;
      extra.read_pages = approved.read_pages;
      researchAuthor = approved.author || "";
    }
    if (!(await ensureConversation())) return;
    if (researchAuthor) {
      // Optional "Also look up an author": its own consent box, its own
      // approval endpoint. Cancelling it does not cancel the research.
      await openAuthorConsent(researchAuthor);
    }
    els.input.value = "";
    attachments = [];
    renderAttachments();
    recipe = null;
    showRecipeTag();
    els.useTools.checked = false;      // per message: off by default again
    let res;
    try {
      res = await Api.post(`/api/conversations/${encodeURIComponent(active)}/messages`,
        { text, mode: els.mode.value, model: els.model.value, think: thinkValue(), ...extra });
    } catch (err) {
      UI.toast(err.message, "error");
      return;
    }
    els.thread.querySelector(".empty-state")?.remove();
    track(res);
    conversations = await Api.get(`/api/conversations${projectQuery()}`);
    renderList();
    els.title.textContent = conversations.find((c) => c.id === active)?.title || "";
  }

  function track(res) {
    els.thread.appendChild(messageEl(res.user_message));
    const el = messageEl(res.assistant_message, true);
    els.thread.appendChild(el);
    pending[res.assistant_message.id] = { el, partial: "", conv: active, last: Date.now() };
    els.stop.disabled = false;
    const queued = early[res.assistant_message.id];
    delete early[res.assistant_message.id];
    (queued || []).forEach(onEvent);
    scroll();
  }

  async function stop() {
    const ids = Object.keys(pending);
    for (const mid of ids) {
      const rid = requestOf[mid];
      if (rid) await Api.post(`/api/requests/${encodeURIComponent(rid)}/stop`, {});
    }
    if (!ids.some((mid) => requestOf[mid])) await Api.post("/api/requests/_stop_last", {});
  }

  function onEvent(event) {
    const p = event.payload || {};
    if (event.type === "request.started" && p.message_id) requestOf[p.message_id] = p.request_id;
    if (!["chat.delta", "chat.thinking", "chat.done", "chat.notice", "chat.approval", "chat.send_request"].includes(event.type)) return;
    if (event.type === "ws.open") { checkPending(true); return; }
    const entry = pending[p.message_id];
    if (entry) entry.last = Date.now();
    if (!entry) {
      (early[p.message_id] = early[p.message_id] || []).push(event);
      return;
    }
    if (event.type === "chat.thinking") {
      entry.thinking = (entry.thinking || "") + p.delta;
      const box = reasoningBox(entry.el, true);
      box.querySelector("pre").textContent = entry.thinking;
      scroll();
    } else if (event.type === "chat.delta") {
      entry.partial += p.delta;
      entry.el.querySelector(".md").textContent = entry.partial;
      scroll();
    } else if (event.type === "chat.notice") {
      setNote(entry.el, p.note);
    } else if (event.type === "chat.send_request") {
      // The request is still alive: it waits for the person's yes or no.
      const waiting = messageEl({ id: p.message_id, conversation_id: entry.conv,
        role: "assistant", content: "", meta: p.meta });
      entry.el.replaceWith(waiting);
      entry.el = waiting;
      waiting.scrollIntoView({ block: "start" });   // the question before the buttons
    } else if (event.type === "chat.approval") {
      delete pending[p.message_id];
      els.stop.disabled = Object.keys(pending).length === 0;
      refreshMessage(p.message_id, entry.el, p);
    } else {
      delete pending[p.message_id];
      els.stop.disabled = Object.keys(pending).length === 0;
      refreshMessage(p.message_id, entry.el, p);
    }
  }

  /* A swarm request can run for minutes with few events; if the WebSocket
     dropped meanwhile (sleep, network change, a server-side ping timeout),
     the final event is lost and the answer only showed after a reload. Every
     few seconds, a message with no recent event is read from the database
     and shown once it is finished; after a reconnection, at once. */
  async function checkPending(force = false) {
    const now = Date.now();
    for (const [mid, entry] of Object.entries(pending)) {
      if (!force && now - entry.last < 8000) continue;
      entry.last = now;
      let m = null;
      try {
        const messages = await Api.get(`/api/conversations/${encodeURIComponent(entry.conv)}/messages`);
        m = messages.find((x) => x.id === mid);
      } catch (_) { continue; }
      const status = m?.meta?.status;
      if (status === "awaiting_send" && pending[mid] && entry.el.querySelector(".send-request")) continue;
      if (m && status && status !== "running" && pending[mid]) {
        delete pending[mid];
        els.stop.disabled = Object.keys(pending).length === 0;
        if (entry.el.isConnected && entry.conv === active) entry.el.replaceWith(messageEl(m));
        scroll();
      }
    }
  }
  setInterval(() => { if (Object.keys(pending).length) checkPending(); }, 5000);

  /* Re-read the finished message from the DB (it now holds the stage log). */
  async function refreshMessage(mid, el, payload) {
    let m = null;
    try {
      const messages = await Api.get(`/api/conversations/${encodeURIComponent(active)}/messages`);
      m = messages.find((x) => x.id === mid);
    } catch (_) { /* fall back to the event payload */ }
    if (!m) {
      m = { id: mid, role: "assistant",
        content: payload.status === "failed" ? `[Error] ${payload.error || ""}` : payload.content,
        meta: { ...(payload.meta || {}), request_id: payload.request_id, status: payload.status } };
    }
    if (el.isConnected) el.replaceWith(messageEl(m));
    scroll();
  }

  function scroll() { els.thread.scrollTop = els.thread.scrollHeight; }

  // a search verb and the internet in the same sentence ("haz búsquedas en internet")
  const EXPLICIT_WEB = /(busc\w*|b[uú]squedas?|investig\w*|consult\w*|search\w*|look\s+up)[^.?!\n]{0,40}(internet|en\s+l[ií]nea|online|la\s+web|the\s+web)|(internet|en\s+l[ií]nea|online)[^.?!\n]{0,20}(busc\w*|search\w*)/i;

  /* The Reasoning switch: remembered on this computer, sent with every message. */
  function loadThink() {
    try { return localStorage.getItem("swarmbly.think") || "auto"; } catch (_) { return "auto"; }
  }
  function saveThink(value) {
    try { localStorage.setItem("swarmbly.think", value); } catch (_) { /* private mode */ }
  }
  function thinkValue() {
    const v = els.think ? els.think.value : "auto";
    return v === "on" ? true : v === "off" ? false : null;
  }

  /* A thinking model's reasoning: shown while it streams (open), folded once
     the answer is in.  It is never part of the answer text. */
  function reasoningBox(article, live) {
    let box = article.querySelector("details.reasoning");
    if (!box) {
      box = h("details.reasoning", h("summary", t(live ? "chat.reasoningLive" : "chat.reasoning")),
        h("pre"));
      if (live) box.open = true;
      const body = article.querySelector(".md");
      article.insertBefore(box, body);
    }
    return box;
  }

  // ---- rendering -------------------------------------------------------------------
  function messageEl(m, streaming = false) {
    if (m.role === "user") return h("article.msg.user", h("div.msg-body", m.content));
    const meta = m.meta || {};
    const body = h("div.md");
    if (streaming) body.appendChild(h("span.cursor", { "aria-hidden": "true" }));
    else {
      body.innerHTML = Markdown.render(m.content || "");  // Markdown escapes before formatting
      if (window.MermaidRender) MermaidRender.process(body);
    }
    const article = h(`article.msg.assistant${meta.status === "failed" ? ".failed" : ""}`,
      h("div.msg-gutter", { "aria-hidden": "true" }), body);
    if (meta.thinking) reasoningBox(article, false).querySelector("pre").textContent = meta.thinking;
    if (meta.local_reason) setNote(article, meta.local_reason);
    if (!streaming && meta.citations?.unsupported?.length) {
      // after the article is in the page (ranges need laid-out text)
      requestAnimationFrame(() => markUnsupported(body, meta.citations.unsupported));
    }
    if (!streaming) {
      if (meta.web_search?.species_query?.rows?.length) article.appendChild(speciesTable(meta.web_search.species_query));
      if (meta.web_search?.results?.length) article.appendChild(webResults(meta.web_search));
      if (meta.species_check?.length) article.appendChild(speciesBox(meta.species_check));
      else if (meta.web_search) article.appendChild(h("p.note.web-results",
        (meta.web_search.dropped_unrelated
          ? t("chat.webDropped").replace("{n}", meta.web_search.dropped_unrelated)
          : t("chat.webNone")).replace("{q}", meta.web_search.query || "")));
      if (meta.conflicts?.length) article.appendChild(conflictBox(meta.conflicts));
      if (meta.coverage?.missing?.length) article.appendChild(coverageBox(meta.coverage.missing));
      if (meta.verification?.flagged?.length) article.appendChild(verificationBox(meta.verification));
      if (meta.swarm?.final?.unsourced) article.appendChild(h("p.note", t("chat.partsUnsourced")));
      if (meta.swarm?.parts?.length) article.appendChild(partsBox(meta.swarm));
      if (meta.memory_proposals) article.appendChild(memoryCard(m));
      if (meta.code) article.appendChild(codeResult(m));
      if (meta.status === "awaiting_send" && meta.send_request) article.appendChild(sendCard(m));
      if (meta.status === "awaiting_approval" && meta.agent?.pending) {
        article.appendChild(approvalCard(m));
      }
      if (meta.status !== "awaiting_send") article.appendChild(footer(m));
    }
    return article;
  }

  /* Provenance (3.1): sentences with no citation and not under "Fuera de tus
     fuentes:" are underlined. They may be true; they do not come from the
     user's documents or an approved search. CSS Custom Highlights leave the
     rendered Markdown untouched; without them only the chip says it. */
  const unsupportedHL = (window.CSS && CSS.highlights && window.Highlight) ? new Highlight() : null;
  if (unsupportedHL) CSS.highlights.set("unsupported", unsupportedHL);

  function markUnsupported(root, sentences) {
    if (!unsupportedHL || !root || !root.isConnected) return;
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    const map = []; let flat = ""; let prevSpace = true;
    while (walker.nextNode()) {
      const node = walker.currentNode;
      for (let i = 0; i < node.nodeValue.length; i++) {
        const ch = node.nodeValue[i];
        const space = /\s/.test(ch);
        if (space && prevSpace) continue;
        flat += space ? " " : ch; map.push([node, i]); prevSpace = space;
      }
    }
    const plain = (x) => x.replace(/\*\*|__|[*_`]/g, "").replace(/\[([^\]]+)\]\([^)]*\)/g, "$1")
      .replace(/\s+/g, " ").trim();
    for (const sentence of sentences) {
      const target = plain(sentence);
      if (target.length < 12) continue;
      let at = flat.indexOf(target), len = target.length;
      if (at < 0) { at = flat.indexOf(target.slice(0, 40)); len = Math.min(target.length, flat.length - at); }
      if (at < 0 || !map[at] || !map[at + len - 1]) continue;
      const range = document.createRange();
      range.setStart(map[at][0], map[at][1]);
      range.setEnd(map[at + len - 1][0], map[at + len - 1][1] + 1);
      unsupportedHL.add(range);
    }
  }

  /* 3.4, D-011: nothing runs until the user sees the exact call and says yes.
     Run asks the approval endpoint for the one-time token; Skip sends a denial
     back to the model; Stop ends the run with what it has. */
  /* 0.10.0b4: the exact text that would leave, and a yes or a no. No program
     decides here what is personal: the person reads it. */
  function sendCard(m) {
    const card = m.meta.send_request;
    const lookup = card.kind === "lookup";
    if (lookup) Object.assign(card, { destinations: [], parts: [], goal: "" });
    const n = card.destinations.length;
    const block = (text) => h("pre.code-script",
      { style: "max-height: 16rem; overflow: auto; white-space: pre-wrap;", dir: "auto" }, text);
    // 0.11.0: the parts a local model proposed; the person has the last word.
    const split = !lookup && card.proposal?.parts?.length ? partsEditor(card.proposal) : null;
    const answer = async (agreed) => {
      const changes = agreed && split ? split.changes() : null;
      if (changes && !changes.parts.length) { UI.toast(t("chat.sendNoPart"), "error"); return; }
      const buttons = [...cardEl.querySelectorAll("button")];
      buttons.forEach((b) => { b.disabled = true; });
      const article = cardEl.closest("article");
      const live = messageEl({ id: m.id, role: "assistant", content: "" }, true);
      const before = pending[m.id];
      // ready before the answer travels: the first words may come back at once
      pending[m.id] = { el: live, partial: "", conv: m.conversation_id || active, last: Date.now() };
      try {
        await Api.post(
          `/api/conversations/${encodeURIComponent(m.conversation_id || active)}/messages/${encodeURIComponent(m.id)}/send`,
          { id: card.id, agreed, ...(changes ? { changes } : {}) });
        if (article && article.isConnected) article.replaceWith(live);
        els.stop.disabled = false;
        scroll();
      } catch (e) {
        if (before) pending[m.id] = before; else delete pending[m.id];
        UI.toast(e.message, "error");
        buttons.forEach((b) => { b.disabled = false; });
      }
    };
    // The name is whatever that person wrote: the key next to it is not.
    const who = card.destinations.map((d) => h("div", { dir: "auto" },
      d.name ? `${d.name} · ` : "", h("code", d.node), d.circle ? ` (${d.circle})` : ""));
    const facts = lookup ? [] : [h("dt", t("chat.sendTo")), h("dd", who)];
    if (card.avoid?.length) facts.push(h("dt", t("chat.sendAvoid")), h("dd", card.avoid.join(", ")));
    if (card.lookups?.length && !lookup) {
      facts.push(h("dt", t("chat.sendLookups")), h("dd", card.lookups.join(" · ")));
    }
    const list = card.list && card.list.waves > 1
      ? [h("p", h("strong", t("chat.sendWholeList").replace("{n}", card.list.items.length))),
        block(card.list.items.map((x, i) => `${i + 1}. ${x}`).join("\n"))]
      : [];
    const title = t(lookup ? "chat.lookupTitle" : "chat.sendTitle");
    const cardEl = h("section.agent-approval.send-request", { role: "group", "aria-label": title },
      h("h3", title),
      h("p", t(lookup ? "chat.lookupBody" : n === 1 ? "chat.sendBodyOne" : "chat.sendBody").replace("{n}", n)),
      facts.length ? h("dl.facts", facts) : null,
      lookup ? block(card.lookups.join("\n")) : null,
      card.topic ? h("p.muted", t("chat.lookupTopic").replace("{topic}", card.topic)) : null,
      card.goal && !split ? h("p", h("strong", t("chat.sendGoal"))) : null,
      card.goal && !split ? block(card.goal) : null,
      split ? split.el : null,
      ...(split ? [] : card.parts).flatMap((part, i) => [
        h("p", h("strong", t("chat.sendPart").replace("{i}", i + 1).replace("{n}", card.parts.length)),
          part.search ? h("span.muted", ` ${t("chat.sendSearch")}`) : null,
          part.earlier_results ? h("span.muted",
            ` ${t(card.documents ? "chat.sendEarlierDocs" : "chat.sendEarlier")}`) : null),
        block(part.text)]),
      ...list,
      lookup ? null : h("details", h("summary", t("chat.sendExact")),
        split ? h("p.muted", t("chat.sendChangedExact")) : null,
        block(card.parts.map((part) => part.exact).join("\n\n"))),
      h("div.msg-actions",
        button(t(lookup ? "chat.lookupYes" : "chat.sendYes"), () => answer(true), "primary small"),
        button(t(lookup ? "chat.lookupNo" : "chat.sendNo"), () => answer(false), "small")));
    return cardEl;
  }

  /* The files that join a part to the others: written by code, sent with it. */
  function filesLine(proposal, i) {
    const part = proposal.parts[i];
    const reads = part.reads || part.needs.map((n) => proposal.parts[n - 1].gives).filter(Boolean);
    const bits = [];
    if (reads.length) bits.push(t("chat.partReads").replace("{f}", reads.join(", ")));
    if (part.gives) bits.push(t("chat.partGives").replace("{f}", part.gives));
    return bits.length ? h("p.muted", bits.join(" · ")) : null;
  }

  /* One text box per part. `changes()` is null when nothing was touched. */
  function partsEditor(proposal) {
    const area = (text, label) => h("textarea.text", { rows: Math.min(8, 1 + Math.ceil(text.length / 70)),
      dir: "auto", "aria-label": label }, text);
    const shared = area(proposal.shared || "", t("chat.sendShared"));
    const rows = proposal.parts.map((part, i) => {
      const box = area(part.task, t("chat.sendPartEdit").replace("{i}", i + 1));
      const row = { part: i + 1, box, out: false };
      const toggle = button(t("chat.sendPartRemove"), () => {
        row.out = !row.out;
        box.disabled = row.out;
        row.el.style.opacity = row.out ? ".5" : "";
        toggle.textContent = t(row.out ? "chat.sendPartRestore" : "chat.sendPartRemove");
      }, "ghost small");
      row.el = h("div.send-part", h("p", h("strong", t("chat.sendPart").replace("{i}", i + 1)
        .replace("{n}", proposal.parts.length)),
      part.needs.length ? h("span.muted", ` ${t("chat.sendNeeds").replace("{list}", part.needs.join(", "))}`) : null),
      box, filesLine(proposal, i), toggle);
      return row;
    });
    return {
      el: h("div",
        h("p", t("chat.sendParts").replace("{n}", proposal.parts.length)),
        ...(proposal.shared ? [h("p", h("strong", t("chat.sendShared"))), shared] : []),
        ...rows.map((r) => r.el)),
      changes() {
        const parts = rows.filter((r) => !r.out && r.box.value.trim())
          .map((r) => ({ part: r.part, task: r.box.value.trim() }));
        const same = parts.length === rows.length && shared.value === (proposal.shared || "")
          && parts.every((p, i) => p.task === proposal.parts[i].task);
        return same ? null : { parts, shared: shared.value.trim() };
      },
    };
  }

  /* What each computer did, part by part, and how the answer was put together. */
  function partsBox(sw) {
    const who = (p) => (p.here ? t("chat.partsHere")
      : p.member || p.node || t("chat.partsMissing"));
    return h("details.parts-box",
      h("summary", t("chat.partsTitle").replace("{n}", sw.parts.length)),
      sw.final?.by ? h("p.muted", t(sw.final.by === "local_model"
        ? "chat.partsFinalModel" : "chat.partsFinalJoined")) : null,
      sw.shared ? h("p", { dir: "auto" }, h("strong", `${t("chat.sendShared")}: `), sw.shared) : null,
      h("ol", sw.parts.map((p, i) => {
        const body = h("div.md");
        body.innerHTML = Markdown.render(p.text || "");
        return h("li", { dir: "auto" }, h("strong", p.task),
          p.needs.length ? h("span.muted", ` (${t("chat.sendNeeds").replace("{list}", p.needs.join(", "))})`) : null,
          h("p.muted", p.text ? t("chat.partsBy").replace("{who}", who(p)).replace("{model}", p.model || "?")
            : t("chat.partsMissing")),
          filesLine(sw, i),
          p.source ? h("p.muted", `${t("chat.partSource")} `,
            h("a", { href: p.source.url, target: "_blank", rel: "noopener noreferrer" },
              `Wikidata · ${p.source.title}`), " — ",
            p.source.facts.map((f) => `${f.label}: ${f.value}${f.date ? ` (${f.date})` : ""}`).join("; ")) : null,
          p.unlinked?.length ? h("p.warn", t("chat.partUnlinked").replace("{f}", p.unlinked.join(", "))) : null,
          body);
      })));
  }

  function approvalCard(m) {
    const card = m.meta.agent.pending;
    const remember = h("input", { type: "checkbox" });
    const rememberRow = h("label.inline.small", remember,
      h("span", t("chat.agentRemember")));
    rememberRow.style.display = card.can_remember ? "" : "none";
    const decide = async (decision) => {
      const buttons = [...cardEl.querySelectorAll("button")];
      buttons.forEach((b) => { b.disabled = true; });
      try {
        await Api.post(
          `/api/conversations/${encodeURIComponent(m.conversation_id)}/messages/${encodeURIComponent(m.id)}/approve`,
          { decision, remember: remember.checked, args_sha256: card.args_sha256 });
        const messages = await Api.get(
          `/api/conversations/${encodeURIComponent(m.conversation_id)}/messages`);
        const fresh = messages.find((x) => x.id === m.id);
        const article = cardEl.closest("article");
        if (fresh && article) article.replaceWith(messageEl(fresh));
        scroll();
      } catch (e) {
        UI.toast(e.message, "error");
        buttons.forEach((b) => { b.disabled = false; });
      }
    };
    const cardEl = h("section.agent-approval",
      h("h3", t("chat.agentApprovalTitle")),
      h("p.muted", t("chat.agentApprovalBody")),
      h("dl.facts",
        h("dt", t("chat.agentTool")), h("dd", h("code", card.tool)),
        h("dt", t("chat.agentServer")), h("dd", h("code", card.server)),
        h("dt", t("chat.agentWhere")),
        h("dd", card.third_party
          ? h("span", chip(t("chat.agentRemote"), "warn"), ` ${card.host}`)
          : h("span", chip(t("chat.agentLocal")), ` ${t("chat.agentLocalNote")}`))),
      card.why ? h("p.muted", `${t("chat.agentWhy")} ${card.why}`) : null,
      h("p", h("strong", t("chat.agentArguments"))),
      h("pre.code-script", { style: "max-height: 20rem; overflow: auto; white-space: pre-wrap;" },
        card.arguments_json),
      ...(card.format_warnings || []).map((w) => h("p.warn",
        t("chat.agentFormatExpected")
          .replace("{format}", w.format)
          .replace("{property}", w.property)
          .replace("{value}", w.value))),
      rememberRow,
      h("div.msg-actions",
        button(t("chat.agentRun"), () => decide("run"), "primary small"),
        button(t("chat.agentSkip"), () => decide("skip"), "ghost small"),
        button(t("chat.agentStop"), () => decide("stop"), "danger small")));
    return cardEl;
  }

  function setNote(article, note) {
    if (!note) return;
    let n = article.querySelector(".msg-note");
    if (!n) { n = h("p.msg-note"); article.insertBefore(n, article.querySelector(".md")); }
    n.textContent = I18n.reason(note);
  }

  function footer(m) {
    const meta = m.meta || {};
    const sw = meta.swarm || {};
    const chips = [];
    if (meta.status === "stopped") chips.push(chip(t("chat.stopped"), "warn"));
    if (meta.supervision === "automatic"
        && (meta.executed === "distributed" || meta.web_search || meta.receipt?.consentimiento?.otorgado)) {
      chips.push(chip(t("chat.autoChip"), "warn", t("chat.autoChipTitle")));
    }
    if (meta.answer_status === "partial") chips.push(chip(t("chat.partial"), "warn",
      t("chat.partialTitle")));
    if (meta.executed === "distributed") {
      const localOnly = (sw.nodes || []).length && (sw.nodes || []).every((n) => n.role === "local model");
      chips.push(chip(t(localOnly ? "chat.execLocalPool" : "chat.execDistributed"), "net"));
      if (sw.router?.whole_request_replicas) {
        chips.push(chip(t("chat.replicas").replace("{n}", (sw.attempts || []).filter((a) => a.status === "accepted").length)));
      } else if (sw.n_tasks) chips.push(chip(t("chat.fragments").replace("{n}", sw.n_tasks)));
      if (sw.consensus) chips.push(chip(t("chat.agreement").replace("{v}", sw.consensus.mean_agreement),
        "warn", t("chat.agreementTitle")));
    } else if (meta.status && meta.status !== "failed") {
      chips.push(chip(t("chat.execLocal")));
    }
    if (sw.evidence?.used) chips.push(chip(t("chat.evidenceChip").replace("{n}", sw.evidence.used),
      "", t("chat.evidenceTitle").replace("{n}", sw.evidence.used)));
    if (meta.lce?.sources?.length) chips.push(chip(t("chat.lceChip").replace("{n}", meta.lce.sources.length),
      "", t("chat.lceTitle")));
    if (sw.role_sources?.length) chips.push(chip(
      t("chat.roleSourcesChip").replace("{n}", sw.role_sources.length),
      "", t("chat.roleSourcesTitle")));
    // 3.3/3.4: a table built by code, and cells of any table that are in no passage
    if (meta.table && meta.table.by_code !== false) {
      if (meta.list) chips.push(chip(t("chat.listBuilt").replace("{n}", meta.list.count), "ok",
        t("chat.listBuiltTitle").replace("{a}", meta.list.answered)
          .replace("{m}", meta.list.missing).replace("{d}", meta.list.disagreement)));
      else chips.push(chip(t("chat.tableBuilt"), "ok",
        t("chat.tableBuiltTitle").replace("{rows}", meta.table.rows)
          .replace("{docs}", (meta.table.documents || []).length)
          .replace("{empty}", meta.table.empty).replace("{dropped}", (meta.table.dropped || []).length)));
    }
    if (meta.table?.corrections?.length) chips.push(chip(
      t("chat.tableCorrected").replace("{n}", meta.table.corrections.length), "",
      t("chat.tableCorrectedTitle") + " " + meta.table.corrections
        .map((c) => `${c.row}: ${c.old} → ${c.new} [${c.label}]`).join(" · ")));
    if (meta.table_audit?.unsupported?.length) chips.push(chip(
      t("chat.tableUnsupported").replace("{n}", meta.table_audit.unsupported.length), "warn",
      t("chat.tableUnsupportedTitle") + "\n" + meta.table_audit.unsupported
        .map((c) => `${c.row} · ${c.column}: ${c.value}`).join("\n")));
    if (meta.code) {
      chips.push(chip(t(meta.code.trapped ? "chat.codeTrappedChip" : "chat.codeRanChip"),
        meta.code.trapped ? "warn" : "ok",
        t("chat.codeChipTitle").replace("{sha}", (meta.code.script_sha256 || "").slice(0, 12))
          .replace("{t}", meta.code.elapsed_s)));
      if (meta.code.corrections) chips.push(chip(t("chat.codeCorrectedChip")
        .replace("{n}", meta.code.corrections), ""));
    }
    if (meta.author) {
      const counts = meta.author.counts || {};
      const found = Object.values(counts).reduce((sum, n) => sum + (Number(n) || 0), 0);
      chips.push(chip(t("chat.authorChip").replace("{n}", found), "ok",
        t("chat.authorChipTitle")
          .replace("{services}", (meta.author.services || []).join(", "))
          .replace("{candidates}", meta.author.candidates_shown || 0)));
    }
    if (meta.recipe) chips.push(chip(t(`chat.recipe${meta.recipe.charAt(0).toUpperCase()}${meta.recipe.slice(1)}`), "ok",
      t("chat.recipeChipTitle")));
    if (meta.skill?.name) chips.push(chip(
      t("skills.usedChip").replace("{name}", meta.skill.name), "ok",
      t("skills.usedTitle").replace("{sha}", (meta.skill.sha256 || "").slice(0, 16))));
    // 3.3, recipe 3: a comparison between the documents and a public result, by code
    if (meta.comparisons?.length) chips.push(chip(t("chat.compareChip"), "ok",
      t("chat.compareChipTitle") + "\n" + meta.comparisons.map((c) =>
        `${c.a.value} ${c.a.unit} [${c.a.label}] · ${c.b.value} ${c.b.unit} [${c.b.label}] · ${c.difference} ${c.a.unit}`)
        .join("\n")));
    // 3.3, recipe 3: labelled sentences checked against what they cite
    if (meta.verification?.claims) {
      const v = meta.verification;
      chips.push(chip(t("chat.verifyChip").replace("{ok}", v.supported).replace("{n}", v.claims),
        v.flagged?.length ? "warn" : "ok",
        t("chat.verifyChipTitle").replace("{model}", v.model || "").replace("{flagged}", (v.flagged || []).length)
          .replace("{completed}", (v.completed || []).length).replace("{unchecked}", v.unchecked || 0)));
    }
    // 3.3: who wrote this answer, when it was not the conversation's model
    for (const [role, r] of Object.entries(meta.roles || {})) {
      if (role === "search_terms") continue;
      if (r.own) chips.push(chip(t("chat.roleBy").replace("{model}", r.model), r.where ? "warn" : "",
        (r.where ? t("chat.roleWhere").replace("{host}", r.where) : t("chat.roleLocal"))));
      else if (r.note) chips.push(chip(t("chat.roleFallback"), "warn",
        t(r.note.startsWith("missing") ? "chat.roleMissing" : "chat.roleBlocked").replace("{model}", r.asked || "")));
    }
    if (meta.injection?.passages?.length) chips.push(chip(
      t("chat.injection"), "warn",
      t(meta.injection.echoed ? "chat.injectionEchoed" : "chat.injectionTitle")
        .replace("{labels}", meta.injection.passages.join(", "))));
    if (meta.missed_sources?.length) chips.push(chip(
      t("chat.missedSources"), "warn",
      meta.missed_sources.map((x) => t("chat.missedSourcesTitle").replace("{term}", x.term)
        .replace("{found}", x.found)).join("\n")));
    if (meta.term_conflicts?.length) chips.push(chip(
      t("chat.termConflict").replace("{n}", meta.term_conflicts.length), "warn",
      meta.term_conflicts.map((c) => t("chat.termConflictTitle").replace("{concept}", c.concept)
        .replace("{other}", c.traits_of).replace("{traits}", c.traits)).join("\n")));
    if (meta.citations?.unsupported?.length) chips.push(chip(
      t("chat.unsupported").replace("{n}", meta.citations.unsupported.length), "warn",
      t("chat.unsupportedTitle")));
    if (meta.glossary_fixes?.length) chips.push(chip(
      t("chat.glossaryFixed").replace("{n}", meta.glossary_fixes.reduce((a, f) => a + f.count, 0)), "ok",
      meta.glossary_fixes.map((f) => `${f.wrong} → ${f.right}`).join(", ")));
    if (meta.citations?.mismatched?.length) chips.push(chip(
      t("chat.citeMismatch").replace("{n}", meta.citations.mismatched.length), "warn",
      t("chat.citeMismatchTitle").replace("{labels}", meta.citations.mismatched.join(", "))));
    if (meta.citations?.unknown?.length) chips.push(chip(
      t("chat.citeUnknown").replace("{n}", meta.citations.unknown.length), "warn",
      t("chat.citeUnknownTitle").replace("{labels}", meta.citations.unknown.join(", "))));
    if (meta.memory_saved?.path) chips.push(chip(t("chat.memorySaved"), "ok",
      t("chat.memorySavedTitle").replace("{path}", meta.memory_saved.full_path || meta.memory_saved.path)));
    if (meta.agent) {
      chips.push(chip(t("chat.agentChip").replace("{s}", meta.agent.steps)
        .replace("{t}", meta.agent.tool_calls),
        meta.status === "awaiting_approval" ? "warn" : "ok",
        t("chat.agentChipTitle")));
    }
    if (meta.model) chips.push(chip(meta.model));
    const ms = sw.total_ms ?? meta.total_ms;
    if (ms) chips.push(chip(UI.fmtMs(ms)));
    if (meta.completion_tokens) chips.push(chip(t("chat.tokens").replace("{n}", meta.completion_tokens)));
    const actions = [];
    if ((m.stages && m.stages.length) || meta.swarm || meta.lce || meta.author) {
      actions.push(button(t("chat.explore"), () => Explore.open(m), "ghost small"));
    }
    if (meta.status === "failed" || meta.status === "stopped") {
      actions.push(button(t("chat.retry"), () => retry(m.id), "ghost small"));
    }
    if (meta.read_offer && ((meta.read_offer.recommended || []).length || (meta.read_offer.unread || []).length)) {
      const n = (meta.read_offer.recommended || []).length + (meta.read_offer.unread || []).length;
      actions.push(button(t("chat.readSourcesN").replace("{n}", n), () => readSources(m), "small",
        { title: t("chat.readSourcesTitle") }));
    }
    if (meta.web_offer || (meta.web_search && !meta.web_search.results?.length)) {
      actions.push(button(t(meta.web_offer ? "chat.webOffer" : "chat.webAgain"), () => searchOnline(m), "small",
        { title: t("chat.webOfferTitle") }));
    }
    if (meta.public_offer?.entities?.length) {
      // 3.1: nothing public was looked up; your yes is asked for this question only
      const names = meta.public_offer.entities.join(", ")
        + (meta.public_offer.topic ? ` + ${meta.public_offer.topic}` : "");
      actions.push(button(t("chat.publicOffer"), () => retry(m.id, { allow_public: true }), "small",
        { title: t("chat.publicOfferTitle").replace("{names}", names) }));
    }
    return h("footer.msg-foot", h("div.chips", chips), h("div.msg-actions", actions));
  }

  /* 3.1: online search only with the user's yes, the query in view and editable. */
  async function searchOnline(m) {
    const offer = m.meta.web_offer || m.meta.web_search || {};
    const q = h("input.text", { type: "text", value: withAlt(offer),
      "aria-label": t("chat.webQuery") });
    const termsBox = h("div.terms-box");
    const keep = h("input", { type: "checkbox" });
    const keepRow = h("label.inline.small", keep, h("span", t("chat.termsKeep")));
    keepRow.style.display = "none";          // the .inline class overrides [hidden]
    const choices = {};              // word -> chosen concept
    const lang = (App.state.config?.language || "es");
    const rebuild = () => {
      const parts = [];
      for (const w of q.dataset.words ? JSON.parse(q.dataset.words) : q.value.split(/\s+/)) {
        const c = choices[w];
        const add = c ? [c.label_en, c.scientific] : [w];
        for (const x of add) if (x && !parts.some((p) => p.toLowerCase() === x.toLowerCase())) parts.push(x);
      }
      q.value = parts.join(" ");
    };
    const review = button(t("chat.termsReview"), async () => {
      const words = q.value.split(/\s+/).filter((w) => w.length >= 4).slice(0, 6);
      if (!words.length) return;
      q.dataset.words = JSON.stringify(q.value.split(/\s+/).filter(Boolean));
      review.disabled = true;
      clear(termsBox).appendChild(h("p.muted", t("chat.termsLoading")));
      let res;
      try {
        res = await Api.post(`/api/conversations/${encodeURIComponent(active)}/messages/${encodeURIComponent(m.id)}/terms`,
          { words, lang, online: true });
      } catch (e) { clear(termsBox).appendChild(h("p.note", e.message)); review.disabled = false; return; }
      clear(termsBox);
      for (const item of res.terms) {
        const sel = h("select", { "aria-label": item.word });
        sel.appendChild(h("option", { value: "" }, `${item.word} — ${t("chat.termsAsIs")}`));
        item.candidates.forEach((c, i) => sel.appendChild(h("option", { value: String(i) },
          `${c.label_en || c.label}${c.scientific && c.scientific !== c.label_en ? ` (${c.scientific})` : ""}${c.common_en ? ` · ${c.common_en}` : ""} — ${c.description || c.source} [${c.source}]`)));
        sel.addEventListener("change", () => {
          choices[item.word] = sel.value === "" ? null : item.candidates[Number(sel.value)];
          rebuild();
        });
        termsBox.appendChild(h("label.stack", h("span", item.word), sel));
        if (item.errors?.length) termsBox.appendChild(h("p.note", `${t("chat.termsErrors")} ${item.errors.join(", ")}`));
      }
      keepRow.style.display = "";
      if (res.sends?.length) termsBox.appendChild(h("p.muted", t("chat.termsSent").replace("{n}", res.sends.length)));
      review.disabled = false;
    }, "ghost small");
    setTimeout(() => q.focus(), 50);
    const removedNote = (offer.removed || []).length
      ? h("p.muted", t("chat.webOfferRemoved").replace("{terms}", (offer.removed || []).join(", ")))
      : null;
    const emptyNote = offer.empty ? h("p.note", t("chat.webOfferEmpty")) : null;
    const readSel = readModeSelect();
    const ok = await UI.modal(t("chat.webOffer"), h("div.form-stack",
      h("label.stack", h("span", t("chat.webQuery")), q),
      removedNote, emptyNote,
      h("label.stack", h("span", t("chat.readMode")), readSel, h("span.muted.small", t("chat.readModeHelp"))),
      h("div.msg-actions", review, h("span.muted", t("chat.termsHint"))),
      termsBox, keepRow,
      h("p.muted", t("chat.webHint"))), [
      { label: t("common.cancel"), value: false, kind: "ghost" },
      { label: t("chat.webSend"), value: true, kind: "primary" }]);
    if (!ok || !q.value.trim()) return;
    const chosen = Object.entries(choices).filter(([, c]) => c && c.source !== "glossary");
    if (keep.checked && chosen.length) {
      try {
        await Api.post(`/api/conversations/${encodeURIComponent(active)}/messages/${encodeURIComponent(m.id)}/terms/save`,
          { choices: chosen.map(([word, concept]) => ({ word, concept })) });
      } catch (e) { UI.toast(e.message, "error"); }
    }
    saveReadMode(readSel.value);
    retry(m.id, { web_query: q.value.trim(), read_pages: readSel.value });
  }

  /* 3.2 F3a: facts of the user's sources that bear on the request and that the
     text does not mention, with their labels. Nothing is rewritten. */
  function coverageBox(missing) {
    return h("details.coverage",
      h("summary", t("chat.coverageTitle").replace("{n}", missing.length)),
      h("ul.sources", missing.map((f) => h("li", h("strong", `[${f.label}] `), f.text))),
      h("p.muted", t("chat.coverageNote")));
  }

  /* 3.3, recipe 3: labelled sentences that the paragraph they cite does not
     support (a figure that is not there, another subject, a part only), as
     the code and the verifier model found them. Nothing is rewritten. */
  function verificationBox(v) {
    const why = (f) => {
      if (f.why === "figure_not_in_cited") {
        const where = f.elsewhere?.length
          ? ` (${t("chat.verifyElsewhere").replace("{l}", f.elsewhere.map((l) => `[${l}]`).join(" "))})` : "";
        return t("chat.verifyFigure").replace("{f}", (f.figures || []).join(", ")) + where;
      }
      if (f.why === "unrelated_paragraph") return t("chat.verifyUnrelated");
      if (f.why === "unknown_label") return t("chat.verifyUnknown");
      return t(f.why === "partly" ? "chat.verifyPartly" : "chat.verifyNo");
    };
    return h("details.coverage",
      h("summary", t("chat.verifyTitle").replace("{n}", v.flagged.length).replace("{m}", v.claims)),
      h("ul.sources", v.flagged.map((f) => h("li", f.text, h("span.muted", ` — ${why(f)}`)))),
      h("p.muted", t("chat.verifyNote").replace("{model}", v.model || "")));
  }

  /* 3.2: documents that disagree on what was asked, both shown with labels. */
  function conflictBox(found) {
    return h("details.coverage", { open: true },
      h("summary", t("chat.conflictTitle")),
      h("ul.sources", found.flatMap((c) => [c.a, c.b]).map((f) => h("li", h("strong", `[${f.label}] `), f.text))),
      h("p.muted", t("chat.conflictNote")));
  }

  function webResults(found) {
    const readWord = (r) => {
      if (r.gbif_row) return h("span.read-badge.read", { title: t("chat.gbifRowTitle") }, "GBIF");
      if (r.used === false) return h("span.read-badge", { title: t("chat.notUsedTitle") }, t("chat.notUsed"));
      if (r.passages?.length) return h("span.read-badge.read", { title: t("chat.readTitle") },
        t("chat.readN").replace("{n}", r.passages.length));
      if (!r.read) return null;
      return h("span.read-badge", { title: t(`chat.readWhy.${r.read}`, r.read) },
        t(`chat.readShort.${r.read}`, r.read));
    };
    const pages = found.pages_read
      ? ` · ${t("chat.pagesRead").replace("{n}", found.pages_read).replace("{s}", found.read_s ?? "")}` : "";
    return h("div.web-results",
      h("p.muted", t(found.query ? "chat.webResults" : "chat.webPagesOnly").replace("{q}", found.query || "") + pages),
      h("ul.sources", found.results.map((r) => h("li",
        h("strong", `[${r.label}] `),
        h("a", { href: r.read_url || r.url, target: "_blank", rel: "noopener noreferrer" }, r.title),
        h("span.muted", [r.authors, r.year, r.source].filter(Boolean).length
          ? ` — ${[r.authors, r.year, r.source].filter(Boolean).join(" · ")}` : ""),
        " ", readWord(r)))));
  }

  /* The species list asked for, made by the program from GBIF records
     filtered by group, Red List category, place and altitude (8 Dec 2026). */
  function speciesTable(sq) {
    const q = sq.query || {};
    const filters = [q.taxon, (q.categories || []).length ? `UICN ${q.categories.join("/")}` : "",
      (q.countries || []).join(", ") || (q.continent || ""),
      !q.elevation ? "" : q.elevation[1] >= 9000 ? `≥ ${q.elevation[0]} m`
        : q.elevation[0] <= -500 ? `≤ ${q.elevation[1]} m` : `${q.elevation[0]}–${q.elevation[1]} m`]
      .filter(Boolean).join(" · ");
    const iucn = (code) => code ? h("span.iucn", { class: `iucn-${code}`, title: t(`chat.iucn.${code}`, code) }, code) : "";
    const elev = (r) => r.elev_low !== undefined && r.elev_low !== null ? `${r.elev_low}–${r.elev_high}` : "—";
    const rows = sq.rows.map((r, i) => h("tr",
      h("td", r.label ? `[${r.label}]` : String(i + 1)),
      h("td", h("a", { href: r.url, target: "_blank", rel: "noopener noreferrer" }, h("em", r.name))),
      h("td", r.vernacular || "—"), h("td", r.family || "—"), h("td", iucn(r.iucn)),
      h("td", (r.countries || []).join(", ") || "—"), h("td.num", elev(r)), h("td.num", String(r.records ?? ""))));
    return h("div.species-table",
      h("p", h("strong", t("chat.speciesTableTitle").replace("{n}", sq.rows.length)), " ",
        h("span.muted.small", filters)),
      h("div.table-wrap", h("table",
        h("thead", h("tr", ["#", t("chat.colSpecies"), t("chat.colCommon"), t("chat.colFamily"), "UICN",
          t("chat.colCountries"), t("chat.colAltitude"), t("chat.colRecords")].map((x) => h("th", x)))),
        h("tbody", rows))),
      h("p.muted.small", t("chat.speciesTableNote")
        + (sq.omitted_rare ? ` ${t("chat.speciesTableOmitted").replace("{n}", sq.omitted_rare)}` : ""),
        " ", sq.gbif_search ? h("a", { href: sq.gbif_search, target: "_blank", rel: "noopener noreferrer" },
          t("chat.speciesTableLink")) : null));
  }

  /* Scientific names of the answer, as GBIF knows them (only the names were
     sent). Nothing in the answer is changed. */
  function speciesBox(list) {
    const found = list.filter((r) => r.found);
    const missing = list.filter((r) => r.found === false);
    const iucn = (code) => code ? h("span.iucn", { class: `iucn-${code}`, title: t(`chat.iucn.${code}`, code) }, code) : null;
    return h("details.species-check", { open: missing.length ? "" : null },
      h("summary", t("chat.speciesTitle").replace("{n}", found.length).replace("{m}", list.length)
        + (missing.length ? ` · ${t("chat.speciesMissing").replace("{n}", missing.length)}` : "")),
      h("ul.sources", list.map((r) => h("li",
        h("em", r.name), " ",
        r.found ? h("span", iucn(r.iucn), " ",
          r.accepted && r.accepted !== r.name ? h("span.muted", `→ ${r.accepted} `) : null,
          r.url ? h("a.muted", { href: r.url, target: "_blank", rel: "noopener noreferrer" }, "GBIF") : null)
          : h("span.note-inline", r.found === false ? t("chat.speciesNotFound") : t("chat.speciesError"))))),
      h("p.muted.small", t("chat.speciesNote")));
  }

  /* Pages the answer recommends and results that were not opened: the user
     ticks what may be read, and the answer is made again with them. */
  async function readSources(m) {
    const offer = m.meta.read_offer || {};
    const rows = [];
    const boxes = [];
    const add = (item, kind) => {
      const box = h("input", { type: "checkbox" });
      box.checked = !!item.trusted;
      boxes.push({ box, url: item.url });
      rows.push(h("label.read-row", box,
        h("span", h("strong", item.host || item.url), " ",
          h("span.muted.small", item.label ? `[${item.label}] ${item.title || ""}` : t(`chat.readKind.${kind}`)),
          item.trusted ? h("span.read-badge.read", t("chat.trustedSite")) : null)));
    };
    (offer.recommended || []).forEach((r) => add(r, "recommended"));
    (offer.unread || []).forEach((r) => add(r, "unread"));
    if (!rows.length) return;
    const ok = await UI.modal(t("chat.readSources"), h("div.form-stack",
      h("p", t("chat.readSourcesAsk")), h("div.read-list", rows),
      h("p.muted.small", t("chat.readSourcesNote"))), [
      { label: t("common.cancel"), value: false, kind: "ghost" },
      { label: t("chat.readSourcesSend"), value: true, kind: "primary" }]);
    if (!ok) return;
    const urls = boxes.filter((b) => b.box.checked).map((b) => b.url);
    if (!urls.length) return;
    retry(m.id, { read_urls: urls });
  }

  /* Recipe 5: the files the script produced (download through the token-aware
     API) and the one path to a corrected script, which needs a new approval. */
  function codeResult(m) {
    const run = m.meta.code_run || {};
    const box = h("div.code-result");
    if (run.files?.length) {
      box.appendChild(h("p", h("strong", t(run.partial_files
        ? "chat.codeFilesPartial" : "chat.codeFilesProduced"))));
      box.appendChild(h("ul.sources", run.files.map((f) => h("li",
        h("span", ` ${f.name} · ${UI.fmtBytes(f.size)} · `),
        h("code", { title: "sha256" }, (f.sha256 || "").slice(0, 16) + "…"),
        " ",
        h("button.link", { type: "button",
          onclick: () => Api.download(f.url, f.name).catch((e) => UI.toast(e.message, "error")) },
          t("chat.codeDownload"))))));
    }
    const code = m.meta.code || {};
    if (code.trapped && (code.corrections || 0) < (run.max_corrections || 0)) {
      box.appendChild(h("p", button(t("chat.codeCorrect"), () => correctCode(m), "primary small")));
    }
    return box;
  }

  /* 3.1: what the user asked to remember (or defined), proposed for a yes. */
  function memoryCard(m) {
    const prop = m.meta.memory_proposals;
    if (prop.status === "saved") {
      const where = [prop.saved?.notes_path, prop.saved?.glossary_path].filter(Boolean).join(" · ");
      const lines = prop.saved?.glossary || [];
      return h("div.memory-card", { dataset: { mid: m.id } },
        h("p.note.memory-done", `${t("chat.memorySaved")}: ${where}`),
        lines.length ? h("ul.file-list.glossary-list", lines.map((line) => {
          const mark = /\|\s*(?:privad[oa]|private)\b/i.test(line);
          const shown = line.replace(/\s*\|\s*(?:privad[oa]|private)(?:\s*:.*)?\s*$/i, "").trim();
          return h("li", h("code", shown), mark ? chip(t("chat.memoryPrivateChip"), "warn") : null);
        })) : null);
    }
    if (prop.status === "discarded") return h("p.muted.memory-done", t("chat.memoryDiscarded"));
    const rows = [];
    const notes = (prop.notes || []).map((n) => {
      const box = h("input", { type: "checkbox" }); box.checked = true;
      const input = h("input.text", { type: "text", value: n });
      rows.push(h("label.memory-row", box, input));
      return { box, input };
    });
    const terms = (prop.glossary || []).map((g) => {
      const box = h("input", { type: "checkbox" }); box.checked = true;
      const term = h("input.text.memory-term", { type: "text", value: g.term });
      const eq = h("input.text", { type: "text", value: (g.equivalents || []).join(", "),
        placeholder: t("chat.memoryEquivalents") });
      const def = h("input.text", { type: "text", value: g.definition || "",
        placeholder: t("chat.memoryDefinition") });
      const avoid = h("input.text", { type: "text", value: (g.avoid || []).join(", "),
        placeholder: t("chat.memoryAvoid") });
      const priv = h("input", { type: "checkbox" }); priv.checked = !!g.private;
      rows.push(h("div.memory-row", box, h("span.chip", t("chat.memoryGlossary")), term, h("span", "="), eq,
        h("span.muted", t("chat.memoryAvoidLabel")), avoid, def,
        h("label.inline.small", priv, h("span", t("chat.memoryPrivate")))));
      return { box, term, eq, def, avoid, priv };
    });
    const save = async (discard) => {
      const body = discard ? { discard: true } : {
        notes: notes.filter((n) => n.box.checked).map((n) => n.input.value.trim()).filter(Boolean),
        glossary: terms.filter((g) => g.box.checked && g.term.value.trim()).map((g) => ({
          term: g.term.value.trim(),
          equivalents: g.eq.value.split(",").map((x) => x.trim()).filter(Boolean),
          avoid: g.avoid.value.split(",").map((x) => x.trim()).filter(Boolean),
          private: g.priv.checked,
          definition: g.def.value.trim() })) };
      try {
        await Api.post(`/api/conversations/${encodeURIComponent(active)}/messages/${encodeURIComponent(m.id)}/memory`, body);
        const messages = await Api.get(`/api/conversations/${encodeURIComponent(active)}/messages`);
        const fresh = messages.find((x) => x.id === m.id);
        const el = [...els.thread.querySelectorAll(".memory-card")].find((x) => x.dataset.mid === m.id);
        if (fresh && el) el.closest("article").replaceWith(messageEl(fresh));
        if (!discard) UI.toast(t("chat.memorySaved"), "ok");
      } catch (e) { UI.toast(e.message, "error"); }
    };
    return h("div.memory-card", { dataset: { mid: m.id } },
      h("p", h("strong", t(prop.kind === "references" ? "chat.memoryReferences"
        : prop.asked ? "chat.memoryAsked" : "chat.memoryNoticed"))),
      rows,
      h("div.msg-actions", button(t("chat.memorySave"), () => save(false), "primary small"),
        button(t("chat.memoryDiscard"), () => save(true), "ghost small")));
  }

  async function retry(messageId, opts = {}) {
    if (!active) return;
    try {
      track(await Api.post(`/api/conversations/${encodeURIComponent(active)}/messages/${encodeURIComponent(messageId)}/retry`,
        { think: thinkValue(), ...opts }));
    } catch (err) { UI.toast(err.message, "error"); }
  }

  function relabel() { build(); loadProjects().then(() => loadConversations(active)); }
  function show() { refreshModels(); updateHint(); loadAgentTools(); }

  return { init, show, relabel, useTeam, refreshTeams };
})();

/* "Explore processing": everything recorded about one answer. */
const Explore = (() => {
  const { h, t, readout, chip, button } = UI;

  // Where the answer's outside information came from: public evidence sent
  // with the fragments (Wikipedia, attributed) and local LCE passages.
  function sourcesView(evidence, lce) {
    const parts = [];
    if (evidence && evidence.sources?.length) {
      parts.push(h("p.muted", t("explore.evidenceNote")),
        h("ul.sources", evidence.sources.map((s) => h("li",
          h("span", `${s.item}: `),
          h("a", { href: s.url, target: "_blank", rel: "noopener noreferrer" }, s.title)))));
      if (evidence.errors?.length) parts.push(h("p.note", `${t("explore.evidenceErrors")} ${evidence.errors.join(", ")}`));
    } else if (evidence && evidence.skipped) {
      parts.push(h("p.muted", `${t("explore.evidenceSkipped")} ${evidence.skipped}`));
    }
    if (lce && lce.sources?.length) {
      parts.push(h("p.muted", t("explore.lceNote")),
        h("ul.sources", lce.sources.map((s) => h("li", `[${s.label || s.n}] ${s.rel || s.source}`,
          s.cite ? h("code.cite", { title: t("explore.citeTitle") }, ` ${s.cite}`) : null))));
    }
    return parts.length ? h("div", parts) : null;
  }

  function open(m) {
    const meta = m.meta || {};
    const sw = meta.swarm || {};
    const routing = sw.routing || {};
    const sections = [h("div.readouts",
      readout(t("explore.executed"), t(`explore.exec.${meta.executed || "local"}`, meta.executed), "measured"),
      readout(t("explore.tier"), routing.tier, "measured"),
      readout(t("explore.lane"), routing.lane, "measured"),
      readout(t("explore.tasks"), sw.n_tasks, "measured"),
      readout(t("explore.rho"), sw.rho_achieved, "measured"),
      readout(t("explore.total"), UI.fmtMs(sw.total_ms ?? meta.total_ms), "measured"),
      readout(t("explore.coverage"), sw.coverage ? sw.coverage.c_eff : null, "estimated"),
      readout(t("explore.embedder"), sw.embedder, null),
      readout(t("explore.skill"), meta.skill?.name || null, "measured"),
      readout(t("explore.skillSha"), meta.skill?.sha256 ? meta.skill.sha256.slice(0, 16) : null, "measured"))];
    if (meta.local_reason) sections.push(h("p.note", I18n.reason(meta.local_reason)));
    if (sw.role_sources?.length) {
      // WP4b: search/corpus material is third-party material, labelled with
      // the member and circle the requester actually sent the task to.
      sections.push(h("h3", t("explore.roleSources.title")),
        h("ul.sources", sw.role_sources.map((s) => {
          const origin = s.member_name
            ? `${s.member_name} · ${s.circle_name || t("explore.roleSources.local")}`
            : t("explore.roleSources.localPool");
          const label = s.label || s.span || "•";
          const safeUrl = /^https?:\/\//i.test(String(s.url || ""));
          const target = safeUrl
            ? h("a", { href: s.url, target: "_blank", rel: "noopener noreferrer" }, s.title || s.url)
            : (s.title || s.url || "");
          return h("li", `[${label}] `, target,
            h("span.muted", ` — ${origin} · ${t(`explore.roleSources.${s.executor}`, s.executor)}`),
            s.snippet ? h("span.muted", `: ${s.snippet}`) : null);
        })));
    }
    if (meta.passages_withheld) sections.push(h("p.note", meta.passages_withheld));
    if (meta.agent) {
      sections.push(h("h3", t("explore.agent.title")),
        h("div.readouts",
          readout(t("explore.agent.steps"), String(meta.agent.steps || 0), "measured"),
          readout(t("explore.agent.toolCalls"), String(meta.agent.tool_calls || 0), "measured"),
          readout(t("explore.agent.stop"), meta.agent.stop_reason || "—", "measured")),
        (meta.agent.approvals || []).length
          ? h("ul.sources", meta.agent.approvals.map((a) => h("li",
            h("code", a.tool), " · ",
            chip(t(`explore.agent.decision.${a.decision}`, a.decision),
              a.decision === "approved" ? "ok" : a.decision === "skipped" ? "warn" : ""),
            ` ${t("explore.agent.by")} ${t(`explore.agent.byKind.${a.by}`, a.by)} · `,
            h("code", { title: "sha256" }, (a.args_sha256 || "").slice(0, 16) + "…"))))
          : h("p.muted", t("explore.agent.none")));
    }
    if (meta.receipt) sections.push(h("h3", t("explore.receipt.title")), receiptView(meta.receipt));
    if (meta.citations && meta.citations.sentences) sections.push(h("h3", t("explore.anchor.title")),
      h("div.readouts",
        readout(t("explore.anchor.coverage"), `${Math.round((meta.citations.coverage || 0) * 100)} %`, "measured"),
        readout(t("explore.anchor.sentences"), `${meta.citations.anchored}/${meta.citations.sentences}`, "measured"),
        readout(t("explore.anchor.unknown"), String((meta.citations.unknown || []).length), "measured"),
        readout(t("explore.anchor.mismatched"), String((meta.citations.mismatched || []).length), "measured")),
      h("p.muted", t("explore.anchor.note")));
    sections.push(h("h3", t("explore.pipeline")), Helix.render(m.stages || []));
    const sources = sourcesView(sw.evidence, meta.lce);
    if (sources) sections.push(h("h3", t("explore.sources")), sources);
    if (sw.attempts?.length) sections.push(h("h3", t("explore.attempts")), attemptsTable(sw.attempts));
    if (sw.consensus) sections.push(h("h3", t("explore.consensus")), consensusView(sw.consensus));
    if (sw.seams?.length) {
      sections.push(h("h3", t("explore.seams")), h("p.muted", sw.seam_policy || ""),
        h("ul.seams", sw.seams.map((s) => h("li", chip(`${s.left} | ${s.right}`),
          chip(`${t("explore.similarity")} ${s.similarity}`),
          chip(t(`explore.path.${s.path}`, s.path), s.path === "bridge" ? "warn" : "")))));
    }
    sections.push(h("h3", t("explore.caveats")), h("ul.caveats",
      h("li", t("explore.caveat.verification")), h("li", t("explore.caveat.agreement")),
      h("li", t("explore.caveat.thresholds"))));
    const rid = meta.request_id;
    if (rid) {
      sections.push(h("div.report-actions",
        ["markdown", "json", "html"].map((fmt) => button(t(`explore.download.${fmt}`), () =>
          Api.download(`/api/requests/${encodeURIComponent(rid)}/report?format=${fmt}`,
            `swarmbly-report-${rid}.${{ markdown: "md", json: "json", html: "html" }[fmt]}`)
            .catch((e) => UI.toast(e.message, "error")), "ghost small")),
        button(t("explore.save"), async () => {
          try {
            const r = await fetch(`/api/requests/${encodeURIComponent(rid)}/report?format=markdown&save=true`,
              { headers: { "X-Swarmbly-Token": Api.TOKEN } });
            if (!r.ok) throw new Error(String(r.status));
            UI.toast(t("explore.saved").replace("{path}", r.headers.get("X-Saved-To") || ""), "ok");
          } catch (e) { UI.toast(e.message, "error"); }
        }, "small")));
    }
    UI.modal(t("explore.title"), h("div.explore", sections),
      [{ label: t("common.close"), value: null, kind: "primary" }]);
  }

  // What left this computer for this answer, as recorded where it was sent (3.0.1).
  function receiptView(r) {
    const where = r.destino_modelo || {};
    const model = where.clase === "local" ? t("explore.receipt.modelLocal")
      : `${where.host} (${t(`explore.receipt.class.${where.clase}`, where.clase)})`;
    const parts = [h("div.readouts",
      readout(t("explore.receipt.lane"), t(`explore.receipt.lanes.${r.carril}`, r.carril), "measured"),
      readout(t("explore.receipt.model"), model, "measured"),
      readout(t("explore.receipt.sends"), String((r.envios || []).length), "measured"),
      readout(t("explore.receipt.bytes"), UI.fmtBytes ? UI.fmtBytes(r.bytes_salientes || 0) : r.bytes_salientes, "measured"),
      readout(t("explore.receipt.passages"), String(r.pasajes_enviados || 0), "measured"),
      readout(t("explore.receipt.scope"), r.ambito?.tipo === "proyecto"
        ? `${t("explore.receipt.project")} ${r.ambito.nombre || ""}` : t("explore.receipt.personal"), "measured"),
      readout(t("explore.receipt.consent"), r.consentimiento?.requerido
        ? t(r.consentimiento.otorgado ? "explore.receipt.consentYes" : "explore.receipt.consentNo")
        : t("explore.receipt.consentNotNeeded"), "measured"))];
    if (r.consentimiento?.base) parts.push(h("p.muted", `${t("explore.receipt.consentBase")} ${r.consentimiento.base}`));
    if (!(r.envios || []).length) parts.push(h("p.muted", t("explore.receipt.nothing")));
    else parts.push(h("ul.sources", r.envios.map((e) => h("li",
      chip(t(`explore.receipt.class.${e.clase}`, e.clase), e.clase === "terceros" ? "warn" : ""),
      h("span", ` ${e.destino} · ${t(`explore.receipt.kind.${e.tipo}`, e.tipo)}`),
      e.circle_name ? h("span.muted", ` · ${e.circle_name}`) : null,
      e.member_name ? h("span.muted", ` · ${e.member_name}`) : null,
      e.pasajes ? h("span.muted", ` · ${e.pasajes} ${t("explore.receipt.passagesShort")}`) : null,
      ["entidad_publica", "consulta_aprobada", "parte_consulta", "palabra_suelta", "id_resultado"].includes(e.tipo)
        ? h("code", ` ${e.valor}`) : null))));
    if ((r.tools || []).length) {
      parts.push(h("p.muted", t("explore.receipt.tools")));
      parts.push(h("ul.sources", r.tools.map((e) => h("li",
        chip(t(`explore.receipt.class.${e.clase}`, e.clase), e.clase === "terceros" ? "warn" : ""),
        h("span", ` ${e.spec_id} · ${t(`explore.receipt.kind.${e.tipo}`, e.tipo)} · ${e.bytes} B`),
        chip(t(e.allowed ? "explore.receipt.toolAllowed" : "explore.receipt.toolBlocked"),
          e.allowed ? "" : "warn"),
        e.personal_name ? chip(t("explore.receipt.personalName"), "warn") : null,
        e.approved_by
          ? h("span.muted", ` ${t("explore.receipt.toolApprovedBy")} ${t(`explore.receipt.toolBy.${e.approved_by}`, e.approved_by)}`)
          : null))));
    }
    if (r.consentimiento?.alcance) parts.splice(1, 0, h("p.muted",
      `${t("explore.receipt.consentScope")} ${r.consentimiento.alcance}`));
    if ((r.bloqueados || []).length) parts.push(h("p.note",
      `${t("explore.receipt.blocked")} ${r.bloqueados.map((b) => b.destino).join(", ")}`));
    return h("div", parts);
  }

  function attemptsTable(attempts) {
    return h("div.table-wrap", h("table.data",
      h("thead", h("tr", ["task", "attempt", "reason", "node", "family", "status", "time", "code"]
        .map((k) => h("th", { scope: "col" }, t(`explore.col.${k}`))))),
      h("tbody", attempts.map((a) => h("tr",
        h("td", a.task), h("td", String(a.attempt)), h("td", t(`explore.reason.${a.reason}`, a.reason)),
        h("td", h("code", a.node)), h("td", a.family),
        h("td", h(`span.status-word.${a.status === "accepted" ? "completed" : a.status === "failed" ? "failed" : "skipped"}`,
          t(`explore.attempt.${a.status}`, a.status))),
        h("td", UI.fmtMs(a.elapsed_ms)), h("td", a.code || ""))))));
  }

  function consensusView(c) {
    const blocks = Object.entries(c.per_task || {}).map(([task, b]) => h("div.consensus-task",
      h("div.consensus-head", h("strong", task), chip((b.families || []).join(" + ")),
        chip(`${t("explore.meanAgreement")} ${b.mean_agreement}`)),
      h("ol.units", (b.units || []).map((u) => h(`li.unit.${String(u.label).toLowerCase()}`,
        h("span.unit-label", t(`explore.label.${u.label}`, u.label)),
        h("span.unit-score", String(u.agreement)), h("span.unit-text", u.text))))));
    return h("div.consensus", h("p.muted", t("explore.agreementNote")), blocks);
  }

  return { open };
})();

App.register("chat", Chat);
