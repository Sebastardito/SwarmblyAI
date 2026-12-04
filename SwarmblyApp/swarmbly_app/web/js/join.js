/* First-run guide for a volunteer who received an invitation (0.9.0).
   Three steps only: is there a model, join the circle, and send one
   content-free test message to the owner. Failures name the same reasons as
   the connectivity panel; nothing is downloaded or installed here. */
"use strict";

const JoinGuide = (() => {
  const { h, clear, t, button, chip } = UI;
  const STEPS = ["model", "join", "test"];
  let index = 0;
  let overlay;
  let body;
  let nav;
  let pollTimer = null;
  let circleId = "";
  let circleName = "";
  let invitationCode = "";
  let models = null;
  let modelError = "";
  let joinStatus = "";
  let probe = null;
  let busy = false;

  function urlCode() {
    try {
      const params = new URLSearchParams(location.search);
      let value = params.get("invite") || params.get("join") || "";
      if (!value && location.hash.startsWith("#join=")) {
        value = decodeURIComponent(location.hash.slice(6));
      }
      return value.trim();
    } catch (_) { return ""; }
  }

  function forgetUrlCode() {
    try {
      const target = new URL(location.href);
      target.searchParams.delete("invite");
      target.searchParams.delete("join");
      if (target.hash.startsWith("#join=")) target.hash = "";
      history.replaceState(null, "", target.pathname + target.search + target.hash);
    } catch (_) { /* a file:// or odd origin still works in memory */ }
  }

  async function maybeStart() {
    if (overlay) return;
    const code = urlCode();
    if (!code) return;
    if (!App.state.config?.setup_completed) return;   // the wizard comes first
    let listed = null;
    try { listed = await Api.get("/api/circles"); } catch (_) { /* offline */ }
    if ((listed?.circles || []).length) return;        // already has a circle
    forgetUrlCode();
    start(code);
  }

  function start(code = "", knownCircle = "") {
    invitationCode = String(code || urlCode() || "").trim();
    circleId = String(knownCircle || "");
    if (overlay) overlay.remove();
    clearTimeout(pollTimer);
    pollTimer = null;
    index = 0;
    joinStatus = "";
    probe = null;
    busy = false;
    body = h("div.wizard-body");
    nav = h("div.wizard-nav");
    overlay = h("div#join-guide.wizard", {
      role: "dialog", "aria-modal": "true",
      "aria-label": t("join.title") },
      h("div.wizard-card",
        h("div.wizard-brand", UI.mark(40), h("span.brand-name", "Swarmbly")),
        h("h1", t("join.title")),
        h("p.lead", t("join.lede")),
        h("ol.wizard-steps", { "aria-hidden": "true" }),
        body, nav));
    document.body.appendChild(overlay);
    forgetUrlCode();
    render();
  }

  function close() {
    clearTimeout(pollTimer);
    pollTimer = null;
    overlay?.remove();
    overlay = null;
  }

  function render() {
    const steps = overlay.querySelector(".wizard-steps");
    clear(steps);
    STEPS.forEach((step, i) => steps.appendChild(
      h(`li${i === index ? ".current" : i < index ? ".done" : ""}`,
        t(`join.step.${step}`))));
    clear(body);
    clear(nav);
    ({ model, join, test })[STEPS[index]]();
    if (index > 0) nav.appendChild(button(t("wizard.back"),
      () => { index -= 1; render(); }, "ghost"));
    nav.appendChild(h("span.spacer"));
    nav.appendChild(button(t("join.close"), close, "ghost"));
    if (index < STEPS.length - 1) {
      nav.appendChild(button(t("wizard.next"),
        () => { index += 1; render(); }, "primary"));
    } else {
      nav.appendChild(button(t("join.finish"), close, "primary"));
    }
    body.querySelector("h2")?.setAttribute("tabindex", "-1");
    body.querySelector("h2")?.focus();
  }

  async function loadModels() {
    models = null;
    modelError = "";
    try { models = await Api.get("/api/models"); }
    catch (e) { modelError = e.message; }
  }

  function model() {
    body.appendChild(h("h2", t("join.modelTitle")));
    body.appendChild(h("p", t("join.modelBody")));
    const slot = h("div", h("p.muted", t("settings.analyzing")));
    body.appendChild(slot);
    loadModels().then(() => {
      if (!overlay) return;
      clear(slot);
      if (modelError) {
        slot.appendChild(h("p.error", t("join.modelUnknown").replace(
          "{why}", modelError)));
        return;
      }
      const configured = models?.configured || {};
      const backends = models?.backends || [];
      const names = backends.flatMap((b) => b.models || []);
      const available = backends.filter((b) => b.available !== false);
      slot.appendChild(h("dl.node-facts",
        h("dt", t("join.modelConfigured")),
        h("dd", configured.model || t("join.modelNone")),
        h("dt", t("join.modelBackend")),
        h("dd", configured.backend || "—", available.length
          ? chip(t("join.modelBackendOk"), "ok")
          : chip(t("join.modelBackendDown"), "warn")),
        h("dt", t("join.modelInstalled")),
        h("dd", String(names.length))));
      if (!names.length) {
        slot.appendChild(h("p.warn", t("join.modelMissing")));
        slot.appendChild(h("div.form-actions",
          button(t("join.openSettings"), () => {
            close();
            App.navigate("settings");
          }, "ghost small")));
      } else {
        slot.appendChild(h("p.ok", t("join.modelReady")));
      }
      slot.appendChild(h("p.muted", t("join.modelLater")));
    });
  }

  async function refreshCircles() {
    try {
      const listed = await Api.get("/api/circles");
      const items = listed?.circles || [];
      const mine = items.find((c) => c.circle_id === circleId)
        || (items.length === 1 ? items[0] : null);
      if (mine) {
        circleId = mine.circle_id;
        circleName = mine.name;
        joinStatus = "member";
        if (overlay && STEPS[index] === "join") render();
      } else {
        const pending = listed?.outgoing_joins || [];
        if (pending.some((j) => j.circle_id === circleId)) {
          joinStatus = "pending";
        }
      }
      return { items, mine };
    } catch (_) { return { items: [], mine: null }; }
  }

  function join() {
    body.appendChild(h("h2", t("join.joinTitle")));
    body.appendChild(h("p", t("join.joinBody")));
    if (joinStatus === "member") {
      body.appendChild(h("p.ok", t("join.joinReady")
        .replace("{circle}", circleName || t("circle.title"))));
      body.appendChild(button(t("join.openCircles"), () => {
        close();
        App.navigate("swarm");
      }, "ghost small"));
      return;
    }
    const code = h("textarea", { rows: 3,
      placeholder: t("circle.codePlaceholder") });
    code.value = invitationCode;
    const name = h("input", { type: "text", maxlength: 64 });
    const status = h("p.muted", "");
    const joinButton = button(t("join.joinNow"), async () => {
      invitationCode = code.value.trim();
      if (!invitationCode) {
        UI.toast(t("circle.code"), "error");
        return;
      }
      busy = true;
      joinButton.disabled = true;
      try {
        const result = await Api.post("/api/circles/accept", {
          code: invitationCode, name: name.value.trim() || undefined });
        circleId = result.circle_id || circleId;
        joinStatus = result.status === "already_member" ? "member" : "pending";
        status.textContent = result.status === "already_member"
          ? t("join.joinReady").replace("{circle}", circleName || circleId)
          : result.status === "sent" ? t("join.joinWaiting")
          : t("join.joinQueued");
        if (joinStatus === "member") {
          clearTimeout(pollTimer);
          render();
        } else {
          pollTimer = setTimeout(async () => {
            if (!overlay) return;
            await refreshCircles();
            if (overlay && STEPS[index] === "join") render();
          }, 3000);
        }
      } catch (e) {
        status.textContent = e.message;
      } finally {
        busy = false;
        joinButton.disabled = false;
      }
    }, "primary small");
    body.appendChild(h("label.field", h("span", t("circle.code")), code));
    body.appendChild(h("label.field", h("span", t("circle.name")), name));
    body.appendChild(h("p.muted", t("circle.codeHelp")));
    body.appendChild(h("div.form-actions", joinButton));
    body.appendChild(status);
    if (circleId) {
      body.appendChild(h("p.muted", t("join.joinCheck")
        .replace("{circle}", circleName || circleId)));
      body.appendChild(button(t("join.checkAgain"), async () => {
        const got = await refreshCircles();
        if (got.mine) { joinStatus = "member"; render(); }
        else UI.toast(t("join.stillWaiting"), "");
      }, "ghost small"));
    }
    if (joinStatus === "pending") {
      body.appendChild(h("p.warn", t("join.joinWaiting")));
    }
    refreshCircles().then((got) => {
      if (overlay && got.mine && joinStatus !== "member") {
        joinStatus = "member";
        render();
      }
    });
  }

  function reasonLabel(code) {
    if (!code) return "—";
    return t(`circle.reason.${code}`, code);
  }

  function test() {
    body.appendChild(h("h2", t("join.testTitle")));
    body.appendChild(h("p", t("join.testBody")));
    const slot = h("div", probe ? probeView(probe) : h("p.muted",
      t("join.testHelp")));
    const run = button(t("join.runTest"), async () => {
      if (!circleId) {
        UI.toast(t("join.noCircle"), "error");
        return;
      }
      busy = true;
      run.disabled = true;
      clear(slot).appendChild(h("p.muted", t("join.testing")));
      try {
        probe = await Api.post(
          `/api/circles/${encodeURIComponent(circleId)}/probe`, {});
      } catch (e) {
        probe = { ok: false, reason: "", detail: e.message };
      } finally {
        busy = false;
        run.disabled = false;
      }
      if (!overlay) return;
      clear(slot).appendChild(probeView(probe));
      if (probe.ok) UI.toast(t("join.testOkToast"), "ok");
    }, "primary small");
    body.appendChild(h("div.form-actions", run));
    if (!circleId) body.appendChild(h("p.warn", t("join.noCircle")));
    body.appendChild(slot);
    if (!circleId) return;
    // A member who is already approved can run the test right away.
    if (joinStatus === "member" && !probe) run.click();
  }

  function probeView(result) {
    const box = h("div");
    if (result.ok) {
      box.appendChild(h("p.ok", t("join.testOk").replace("{ms}",
        result.rtt_ms == null ? "—" : Math.round(result.rtt_ms))));
      box.appendChild(h("p.muted", t("join.testOkDetail").replace("{how}",
        t(`circle.reach.${result.transport}`, result.transport || "—"))));
      return box;
    }
    box.appendChild(h("p.error", t("join.testFailed").replace("{why}",
      reasonLabel(result.reason))));
    if (result.detail) box.appendChild(h("p.muted", result.detail));
    box.appendChild(h("p.muted", t("join.testPanelHint")));
    box.appendChild(h("div.form-actions", button(t("join.openPanel"), () => {
      close();
      App.navigate("swarm");
      setTimeout(() => {
        UI.$("#circle-connectivity")?.scrollIntoView({ behavior: "smooth",
          block: "start" });
      }, 300);
    }, "ghost small")));
    return box;
  }

  return { start, maybeStart, close };
})();
