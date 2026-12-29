/* Swarm view: real network state only. Announced ≠ verified: a node counts as
   authenticated after the channel-bound handshake; its capacity counts as
   verified only once it has completed a task. */
"use strict";

const Monitor = (() => {
  const { h, clear, t, readout, chip, button, toggle } = UI;
  let root;
  const els = {};
  let monitor = null;
  let circles = null;
  let connectivity = null;
  let creditsData = null;
  let refreshTimer = null;

  function init(el) {
    root = el;
    build();
    App.onEvent(onEvent);
  }

  function build() {
    clear(root);
    els.controls = h("div.view-actions");
    els.health = h("div.readouts.wide");
    els.roles = h("div.readouts");
    els.graph = h("div.graph-box");
    els.peers = h("div.table-wrap");
    els.cache = h("div.table-wrap");
    els.contribution = h("div.readouts");
    els.circles = h("div");
    els.connectivity = h("div#circle-connectivity");
    els.credits = h("div");
    UI.append(root,
      h("header.view-head", h("h1.view-title", t("monitor.title")), els.controls),
      h("p.view-lede", t("monitor.lede")),
      h("section.panel", h("h2", t("monitor.health")), els.health),
      h("section.panel", h("h2", t("monitor.nodeRoles")),
        h("p.muted", t("monitor.nodeRolesNote")), els.roles),
      h("section.panel.graph-panel", h("h2", t("monitor.graph")), els.graph),
      h("section.panel", h("h2", t("monitor.peers")), els.peers),
      h("section.panel", h("h2", t("circle.title")), h("p.muted", t("circle.lede")),
        els.circles),
      h("section.panel", h("h2", t("circle.connectivityTitle")),
        h("p.muted", t("circle.connectivityLede")), els.connectivity),
      h("section.panel", h("h2", t("credits.title")), h("p.muted", t("credits.lede")),
        els.credits),
      h("section.panel", h("h2", t("monitor.discovery")), h("p.muted", t("monitor.discoveryNote")), els.cache),
      h("section.panel", h("h2", t("monitor.contribution")), h("p.muted", t("monitor.contributionNote")),
        els.contribution));
    SwarmGraph.mount(els.graph);
  }

  function show() { refresh(); }

  async function refresh() {
    try { monitor = await Api.get("/api/monitor"); } catch (_) { monitor = null; }
    try { circles = await Api.get("/api/circles"); } catch (_) { circles = null; }
    try { connectivity = await Api.get("/api/circles/connectivity"); }
    catch (_) { connectivity = null; }
    try { creditsData = await Api.get("/api/credits"); } catch (_) { creditsData = null; }
    render();
  }

  function onEvent(event) {
    if (event.type === "app.swarm" || event.type.startsWith("circle.")
        || event.type.startsWith("credit.")) {
      scheduleRefresh();
      return;
    }
    if (event.type === "swarm.attempt") {
      const p = event.payload || {};
      if (p.event === "dispatched") SwarmGraph.pulse(p.node, "out");
      if (p.event === "accepted") SwarmGraph.pulse(p.node, "in");
    }
  }

  function scheduleRefresh() {
    if (App.state.view !== "swarm") { render(); return; }
    clearTimeout(refreshTimer);
    refreshTimer = setTimeout(refresh, 300);
  }

  function render() {
    const sw = App.state.swarm || {};
    const cfg = App.state.config || {};
    renderControls(sw, cfg);
    renderHealth(sw);
    renderRoles(sw, cfg);
    const selfModels = cfg.model?.multi_model ? (cfg.model.local_models || [])
      : [cfg.model?.model_name].filter(Boolean);
    SwarmGraph.draw({ self: { models: selfModels }, peers: sw.peers || [], discovered: sw.discovered || [] });
    renderPeers(sw.peers || []);
    renderCache(sw.discovered || []);
    renderContribution();
    renderCircles();
    renderConnectivity();
    renderCredits();
  }

  function renderControls(sw, cfg) {
    clear(els.controls);
    const refused = cfg.permissions?.lan_discovery === false;
    els.controls.appendChild(toggle(cfg.swarm?.lan_enabled && !refused, async (on) => {
      if (on && refused) {
        UI.toast(t("monitor.lanRefused"), "error");
        return render();
      }
      await App.saveConfig({ swarm: { lan_enabled: on } }, { quiet: true });
      await App.refreshSwarm();
    }, t("monitor.lan"), { disabled: refused }));
    els.controls.appendChild(toggle(cfg.swarm?.worker_enabled, async (on) => {
      try { await Api.post("/api/swarm/worker", { enabled: on }); } catch (e) { UI.toast(e.message, "error"); }
      await App.reloadConfig();
      await App.refreshSwarm();
    }, t("monitor.workerToggle")));
    if (cfg.swarm?.worker_enabled) {
      els.controls.appendChild(button(t(cfg.swarm.worker_paused ? "monitor.resume" : "monitor.pause"), async () => {
        await App.saveConfig({ swarm: { worker_paused: !cfg.swarm.worker_paused } }, { quiet: true });
        render();
      }, "ghost small"));
    }
    els.controls.appendChild(button(t("monitor.search"), async () => {
      try {
        const r = await Api.post("/api/swarm/rescan", {});
        UI.toast(r.discovery === "off" ? t("monitor.searchOff")
          : t("monitor.searchDone").replace("{n}", r.answered), r.discovery === "off" ? "error" : "ok");
      } catch (e) { UI.toast(e.message, "error"); }
      App.refreshSwarm();
    }, "small", { disabled: !sw.discovery?.enabled }));
    els.controls.appendChild(button(t("monitor.connect"), connectDialog, "ghost small"));
  }

  async function connectDialog() {
    const host = h("input", { type: "text", placeholder: "192.168.1.20", "aria-label": t("monitor.host") });
    const port = h("input", { type: "number", value: 9765, min: 1, max: 65535, "aria-label": t("monitor.port") });
    const ok = await UI.modal(t("monitor.connectTitle"),
      h("div.form", h("p.muted", t("monitor.connectBody")),
        h("label.field", h("span", t("monitor.host")), host),
        h("label.field", h("span", t("monitor.port")), port)),
      [{ label: t("common.cancel"), value: false, kind: "ghost" },
       { label: t("monitor.connect"), value: true, kind: "primary" }]);
    if (!ok || !host.value.trim()) return;
    try {
      await Api.post("/api/swarm/connect", { host: host.value.trim(), port: Number(port.value) });
      UI.toast(t("monitor.connecting"), "ok");
    } catch (e) { UI.toast(e.message, "error"); }
  }

  function renderHealth(sw) {
    clear(els.health);
    const peers = sw.peers || [];
    const connected = peers.filter((p) => p.connected);
    const workers = connected.filter((p) => p.worker);
    const busy = workers.filter((p) => p.tasks_inflight > 0);
    const families = new Set(workers.flatMap((p) => (p.models || []).map((m) => m.family)));
    const health = monitor?.health || {};
    const tasks = monitor?.tasks || {};
    UI.append(els.health,
      readout(t("monitor.discovered"), (sw.discovered || []).length, "measured"),
      readout(t("monitor.connected"), connected.length, "measured"),
      readout(t("monitor.authenticated"), sw.authenticated_count ?? 0, "measured"),
      readout(t("monitor.workersAvailable"), workers.length - busy.length, "measured"),
      readout(t("monitor.workersBusy"), busy.length, "measured"),
      readout(t("monitor.unreachable"), sw.unreachable_count ?? 0, "measured"),
      readout(t("monitor.families"), families.size ? [...families].join(", ") : 0, "measured"),
      readout(t("monitor.latency"), health.latency?.median_rtt_ms !== undefined
        ? `${health.latency.median_rtt_ms} ms` : null, health.latency?.median_rtt_ms !== undefined ? "measured" : "unknown"),
      readout(t("monitor.uptime"), monitor?.swarm ? UI.fmtMs(monitor.swarm.uptime_s * 1000) : null, "measured"),
      readout(t("monitor.distributedRequests"), tasks.distributed_requests ?? 0, "measured"),
      readout(t("monitor.dispatched"), tasks.dispatched ?? 0, "measured"),
      readout(t("monitor.dispatchFailed"), tasks.dispatch_failed ?? 0, "measured"),
      readout(t("monitor.listening"), sw.listening ? `TCP ${sw.port}` : (sw.listen_error || t("common.no")),
        "measured"));
    if (families.size) els.health.appendChild(h("p.caveat", t("monitor.diversityCaveat")));
  }

  function roleLabel(role) {
    if (!role || typeof role !== "object") return "";
    if (role.role === "large_model") {
      return `large_model · ${role.model || "?"}${role.params_b ? ` (${role.params_b}B)` : ""}`;
    }
    if (role.role === "reasoner") return `reasoner · ${role.model || "?"} (think)`;
    if (role.role === "search") return `search · ${(role.engines || []).join(", ") || "?"}`;
    if (role.role === "corpus") return `corpus · ${role.name || "?"} (${role.size || "?"})`;
    return String(role.role || "");
  }

  function roleChips(roles) {
    const list = (roles || []).map(roleLabel).filter(Boolean);
    return list.length ? list.map((label) => chip(label)) : h("span.muted", t("monitor.noRoles"));
  }

  function renderRoles(sw, cfg) {
    clear(els.roles);
    const own = sw.roles || [];
    const settings = sw.node_roles || {};
    const marked = settings.reasoner_models || [];
    UI.append(els.roles,
      readout(t("monitor.ownRoles"),
        own.length ? own.map(roleLabel).join(" · ") : t("monitor.noRoles"), "measured"),
      readout(t("monitor.largeModelMin"),
        `${settings.large_model_min_b ?? "—"} B`, "measured"),
      readout(t("monitor.reasonerModels"),
        marked.length ? marked.join(", ") : t("monitor.noneMarked"), "measured"));
  }

  // Node id plus what the node says about itself (older nodes say nothing).
  function peerTitle(p) {
    const r = p.resources || {};
    const parts = [p.node_id];
    if (r.os) parts.push(`${r.os}${r.machine ? " · " + r.machine : ""}`);
    if (r.app_version) parts.push(`Swarmbly ${r.app_version}${r.app_build ? " (" + r.app_build + ")" : ""}`);
    if (r.ram_mb) parts.push(`RAM ${Math.round(r.ram_mb / 1024)} GB` +
      (r.ram_available_mb ? ` (${Math.round(r.ram_available_mb / 1024)} GB free)` : ""));
    return parts.join("\n");
  }

  function renderPeers(peers) {
    clear(els.peers);
    if (!peers.length) {
      els.peers.appendChild(h("p.empty", t("monitor.noPeers")));
      return;
    }
    els.peers.appendChild(h("table.data",
      h("thead", h("tr", ["node", "address", "link", "state", "role", "roles", "models", "rtt", "inflight", "seen"]
        .map((k) => h("th", { scope: "col" }, t(`monitor.col.${k}`))))),
      h("tbody", peers.map((p) => h("tr",
        h("td", h("code", { title: peerTitle(p) }, p.short_id || UI.shortId(p.node_id))),
        h("td", `${p.address}:${p.port}`),
        h("td", p.transport === "relayed"
          ? chip(t("monitor.relayed"), "", p.relay?.host || "")
          : t("monitor.direct")),
        h("td", h(`span.status-word.${p.connected ? "completed" : "failed"}`,
          t(p.connected ? (p.admitted === false ? "monitor.bootstrap"
            : p.authenticated ? "monitor.authenticatedShort" : "monitor.connectedShort")
            : "monitor.lost"))),
        h("td", t(p.worker ? "monitor.roleWorker" : "monitor.roleClient")),
        h("td", h("div.chips", roleChips(p.roles))),
        h("td", (p.models || []).map((m) => chip(m.version || m.family))),
        h("td", p.rtt_ms !== null && p.rtt_ms !== undefined ? `${Math.round(p.rtt_ms)} ms` : "—"),
        h("td", String(p.tasks_inflight || 0)),
        h("td", UI.fmtAgo(p.last_seen)))))));
  }

  function renderCache(entries) {
    clear(els.cache);
    if (!entries.length) {
      els.cache.appendChild(h("p.empty", t(App.state.swarm?.discovery?.enabled
        ? "monitor.cacheEmpty" : "monitor.discoveryOff")));
      return;
    }
    els.cache.appendChild(h("table.data",
      h("thead", h("tr", ["hint", "addresses", "source", "first", "verified", "expires", "auth"]
        .map((k) => h("th", { scope: "col" }, t(`monitor.cache.${k}`))))),
      h("tbody", entries.map((d) => h("tr",
        h("td", h("code", d.node_hint || "—")),
        h("td", (d.addresses || [d.address]).join(", ") + `:${d.port}`),
        h("td", d.source),
        h("td", UI.fmtAgo(d.discovered_at)),
        h("td", UI.fmtAgo(d.last_seen)),
        h("td", new Date(d.expires_at * 1000).toLocaleTimeString()),
        h("td", t(d.verified ? "common.yes" : "common.no")))))));
  }

  function renderContribution() {
    clear(els.contribution);
    const c = monitor?.contribution;
    if (!c) return;
    UI.append(els.contribution,
      readout(t("monitor.served"), c.tasks_served, "measured"),
      readout(t("monitor.servedTime"), UI.fmtMs(c.processing_time_ms), "measured"),
      readout(t("monitor.servedTokens"), c.tokens_generated, "measured"),
      readout(t("monitor.bytesIn"), UI.fmtBytes(c.bytes_transferred?.in), "measured"),
      readout(t("monitor.bytesOut"), UI.fmtBytes(c.bytes_transferred?.out), "measured"),
      readout(t("monitor.sharedModels"), (App.state.swarm?.worker?.shared_models || []).join(", "), "measured"),
      readout(t("monitor.availability"), null, "unknown"));
  }

  // ---- trusted circles (3.5, D-015) -----------------------------------------
  function renderCircles() {
    clear(els.circles);
    const data = circles || {};
    // 0.10: the simple path first. Two people meet with a short code at the
    // relay; one presses Accept. Invitations stay for larger circles.
    els.circles.appendChild(h("div.pair-intro",
      h("p", t("pair.youAre").replace("{label}", data.node_label || data.node_name || "")),
      h("div.form-actions",
        button(t("pair.connect"), pairHostDialog, "primary small"),
        button(t("pair.haveCode"), pairJoinDialog, "small"))));
    els.circles.appendChild(h("details.pair-advanced",
      h("summary", t("pair.advanced")),
      h("div.form-actions",
        button(t("circle.create"), createCircleDialog, "ghost small"),
        button(t("circle.accept"), acceptInvitationDialog, "ghost small"))));
    if (data.own_devices_notice) {
      els.circles.appendChild(h("div.warnings", { role: "status" },
        h("strong", t("circle.noticeTitle")),
        h("p", t("circle.noticeBody")),
        h("div.form-actions",
          button(t("circle.noticeSwitch"), switchToCircles, "primary small"),
          button(t("circle.noticeKeep"), acknowledgeNotice, "ghost small"))));
    }
    if (data.admission_mode === "own_devices") {
      const ownBox = h("input", { type: "checkbox" });
      ownBox.checked = !!data.own_devices_passages;
      ownBox.addEventListener("change", () => setOwnDevicesPassages(ownBox.checked));
      els.circles.appendChild(h("div.passages-setting",
        h("label.check", ownBox, h("span", t("circle.ownPassages"))),
        h("p.muted", t("circle.ownPassagesHelp"))));
    }
    const items = data.circles || [];
    if (!items.length) {
      els.circles.appendChild(h("p.empty", t("circle.none")));
    }
    for (const circle of items) els.circles.appendChild(circleCard(circle, data));
    const outgoing = data.outgoing_joins || [];
    if (outgoing.length) {
      els.circles.appendChild(h("h4", t("circle.outgoing")));
      els.circles.appendChild(h("table.data",
        h("thead", h("tr", ["circle", "status"].map((k) =>
          h("th", { scope: "col" }, t(`circle.col.${k}`))))),
        h("tbody", outgoing.map((item) => h("tr",
          h("td", h("code", { title: item.circle_id }, UI.shortId(item.circle_id))),
          h("td", item.status))))));
    }
  }

  function circleCard(circle, data) {
    const members = circle.members || [];
    const rows = members.map((member) => h("tr",
      h("td", member.label || member.name,
        member.node_id === data.node_id ? h("span.chip", t("circle.you")) : null),
      h("td", h("code", { title: member.node_id }, UI.shortId(member.node_id))),
      h("td", (member.endpoints || []).join(", ") || "—"),
      h("td", member.node_id === circle.owner ? t("circle.owner") : t("circle.member")),
      h("td", circle.is_owner && member.node_id !== circle.owner
          && member.node_id !== data.node_id
        ? button(t("circle.revoke"), () => revokeMember(circle, member), "danger small")
        : null)));
    const card = h("div.circle-item",
      h("div.circle-head",
        h("h3", circle.name),
        chip(t("circle.version").replace("{v}", circle.version)),
        circle.is_owner ? chip(t("circle.owner")) : null),
      relaySummary(circle),
      h("p.muted", t("circle.expires").replace("{when}",
        new Date(circle.expires_at * 1000).toLocaleDateString())),
      h("h4", t("circle.members")),
      h("table.data",
        h("thead", h("tr", ["name", "node", "endpoints", "role", ""]
          .map((k) => h("th", { scope: "col" }, k ? t(`circle.col.${k}`) : "")))),
        h("tbody", rows)));
    const passagesBox = h("input", { type: "checkbox" });
    passagesBox.checked = !!circle.circle_passages;
    passagesBox.addEventListener("change", () =>
      setCirclePassages(circle, passagesBox.checked));
    card.appendChild(h("div.passages-setting",
      h("label.check", passagesBox, h("span", t("circle.passages"))),
      h("p.muted", t("circle.passagesHelp"))));
    // 3.5, D-018 WP4b: the corpus executor shares ONE local project, and each
    // circle decides whether it may retrieve from it. Only the display name
    // and a size bucket are advertised; every admitted peer sees them.
    const corpus = App.state.swarm?.node_roles?.corpus || {};
    const corpusIds = corpus.circle_ids || [];
    const corpusBox = h("input", { type: "checkbox",
      disabled: !corpus.project_id });
    corpusBox.checked = corpus.project_id && corpusIds.includes(circle.circle_id);
    corpusBox.addEventListener("change", async () => {
      const next = corpusBox.checked
        ? [...new Set([...corpusIds, circle.circle_id])]
        : corpusIds.filter((id) => id !== circle.circle_id);
      await App.saveConfig({ node_roles: { corpus: { circle_ids: next } } },
        { quiet: true });
      await App.refreshSwarm();
    });
    card.appendChild(h("div.passages-setting",
      h("label.check", corpusBox, h("span", t("circle.corpusShare"))),
      h("p.muted", t(corpus.project_id
        ? "circle.corpusShareHelp" : "circle.corpusPickFirst"))));
    if (circle.is_owner) {
      const requests = circle.pending_joins || [];
      card.appendChild(h("h4", t("circle.requests")));
      card.appendChild(requests.length
        ? h("table.data",
          h("thead", h("tr", ["name", "node", "endpoints", ""]
            .map((k) => h("th", { scope: "col" }, k ? t(`circle.col.${k}`) : "")))),
          h("tbody", requests.map((request) => h("tr",
            h("td", request.name),
            h("td", h("code", { title: request.node_id },
              UI.shortId(request.node_id))),
            h("td", (request.endpoints || []).join(", ") || "—"),
            h("td", h("div.form-actions",
              button(t("circle.approve"), () => approveJoin(circle, request),
                "primary small"),
              button(t("circle.reject"), () => rejectJoin(circle, request),
                "ghost small")))))))
        : h("p.empty", t("circle.noRequests")));
    }
    if (circle.is_owner) {
      card.appendChild(h("div.form-actions",
        button(circle.relay ? t("circle.relayChange") : t("circle.relaySet"),
          () => relayDialog(circle), "ghost small"),
        circle.relay
          ? button(t("circle.relayRemove"), () => removeRelay(circle), "ghost small")
          : null,
        button(t("circle.renew"), () => renewCircle(circle), "ghost small")));
    }
    card.appendChild(h("div.form-actions",
      circle.is_owner
        ? button(t("circle.invite"), () => inviteDialog(circle), "small")
        : null,
      button(circle.is_owner ? t("circle.delete") : t("circle.leave"),
        () => leaveCircle(circle), "danger small")));
    return card;
  }

  // ---- reciprocity credits (3.5, D-020) ------------------------------------
  // Local wallet only: no transfer, no export, no market. A receipt belongs
  // to the worker it names, in that circle, and expires. The issuer also
  // shows receipts reported spent twice (detection, not prevention).
  function renderCredits() {
    clear(els.credits);
    const data = creditsData || {};
    const items = data.circles || [];
    UI.append(els.credits,
      readout(t("credits.issued"), data.issued_count ?? 0, "measured"),
      readout(t("credits.unit"), t("credits.unitReceipts"), "measured"),
      readout(t("credits.ttl"), `${data.ttl_days ?? 90} d`, "measured"));
    if (!items.length) {
      els.credits.appendChild(h("p.empty", t("credits.empty")));
    } else {
      els.credits.appendChild(h("table.data",
        h("thead", h("tr", ["name", "balance", "earned", "spent", "expiring"]
          .map((k) => h("th", { scope: "col" }, t(`credits.col.${k}`))))),
        h("tbody", items.map((item) => h("tr",
          h("td", item.name || UI.shortId(item.circle_id)),
          h("td", String(item.balance ?? 0)),
          h("td", String(item.earned ?? 0)),
          h("td", String(item.spent ?? 0)),
          h("td", String(item.expiring_soon ?? 0),
            h("span.muted", ` · ${t("credits.withinDays").replace("{days}",
              data.expiring_soon_days ?? 7)}`)))))));
    }
    els.credits.appendChild(h("h4", t("credits.flagged")));
    els.credits.appendChild(h("p.muted", t("credits.flaggedHelp")));
    const flagged = data.flagged || [];
    els.credits.appendChild(flagged.length
      ? h("table.data",
        h("thead", h("tr", ["receipt", "circle", "worker", "reports", "reason"]
          .map((k) => h("th", { scope: "col" }, t(`credits.col.${k}`))))),
        h("tbody", flagged.map((item) => h("tr",
          h("td", h("code", { title: item.receipt_id },
            UI.shortId(item.receipt_id))),
          h("td", h("code", { title: item.circle_id },
            UI.shortId(item.circle_id))),
          h("td", h("code", { title: item.worker }, item.worker_short)),
          h("td", String(item.reports ?? 0)),
          h("td", item.reason || "—")))))
      : h("p.empty", t("credits.noFlagged")));
  }

  function relaySummary(circle) {
    const relay = circle.relay;
    const status = circle.relay_status || {};
    if (!relay) {
      return h("p.muted", t(circle.is_owner ? "circle.relayNoneOwner"
        : "circle.relayNone"));
    }
    const target = `${relay.host}:${relay.port}`;
    const state = status.security_warning
      ? t("circle.relaySecurity")
      : status.status === "connected" ? t("circle.relayConnected")
      : status.status === "down" ? t("circle.relayDown")
      : status.status === "refused" ? t("circle.relayRefused")
      : status.status === "limited" ? t("circle.relayLimited")
      : t("circle.relayOff");
    const extra = status.last_error
      ? h("span.muted", ` — ${status.last_error}`) : null;
    const push = (status.push || {}).current;
    let pushText = t("circle.relayPushNone");
    let pushHint = "";
    if (push) {
      const acked = Number(push.acknowledged_version || 0);
      const pending = Number(push.pending_version || 0);
      pushText = acked
        ? t("circle.relayPushAck").replace("{v}", String(acked))
        : t("circle.relayPushNone");
      if (pending > acked) {
        pushText += ` · ${t("circle.relayPushPending").replace("{v}",
          String(pending))}`;
      }
      if (push.last_refusal) {
        pushText += ` · ${t("circle.relayPushRefused").replace("{code}",
          push.last_refusal)}`;
        pushHint = pushRefusalHint(push.last_refusal);
      } else if (push.status === "unreachable") {
        pushText += ` · ${t("circle.relayPushUnreachable")}`;
      }
    }
    return h("div.relay-summary",
      h("p.muted", { class: status.security_warning ? "warn" : "" },
        `${t("circle.relay")}: ${target} · ${state}`, extra,
        h("br"), h("span.muted", t("circle.relayPin").replace("{pin}",
          `${String(relay.tls_cert_sha256 || "").slice(0, 16)}…`))),
      h("p.muted", t("circle.relayPush") + ": " + pushText,
        pushHint ? h("span.muted", ` — ${pushHint}`) : null,
        circle.relay_enrolment ? h("span.chip.warn", t("circle.relayCodeStored")) : null),
      h("p.muted.small", t("circle.relayPushSource")));
  }

  async function relayDialog(circle, initial = null) {
    const relay = initial?.relay
      || (initial?.host ? initial : circle.relay)
      || {};
    const link = h("input", { type: "text", value: initial?.link || "",
      placeholder: "relay://relay.example.org:8765#sha256=…&code=…",
      spellcheck: "false", autocomplete: "off" });
    const host = h("input", { type: "text", value: relay.host || "",
      placeholder: "relay.example.org", spellcheck: "false" });
    const port = h("input", { type: "number", min: "1", max: "65535",
      value: String(relay.port || 8765) });
    const pin = h("input", { type: "text", value: relay.tls_cert_sha256 || "",
      placeholder: "64 hex characters", spellcheck: "false" });
    const code = h("input", { type: "text", value: initial?.enrolment_code || "",
      placeholder: t("circle.relayCodePlaceholder"), spellcheck: "false",
      autocomplete: "off" });
    const payload = () => {
      if (link.value.trim()) {
        return { link: link.value.trim(),
                 enrolment_code: code.value.trim() || undefined };
      }
      return { host: host.value.trim(), port: Number(port.value),
               tls_cert_sha256: pin.value.trim(),
               enrolment_code: code.value.trim() || undefined };
    };
    const action = await UI.modal(
      t(circle.relay ? "circle.relayChangeTitle" : "circle.relaySetTitle"),
      h("div.form",
        h("p.muted", t("circle.relayLinkHelp")),
        h("label.field", h("span", t("circle.relayLink")), link),
        h("div.relay-fields",
          h("label.field", h("span", t("circle.relayHost")), host),
          h("label.field", h("span", t("circle.relayPort")), port)),
        h("label.field", h("span", t("circle.relayPinLabel")), pin),
        h("label.field", h("span", t("circle.relayCodeLabel")), code),
        h("p.muted", t("circle.relayCodeHelp")),
        h("p.muted", t("circle.relayHelp"))),
      [{ label: t("common.cancel"), value: false, kind: "ghost" },
       { label: t("circle.relayTest"), value: "test", kind: "ghost" },
       { label: t("circle.relayTestSave"), value: "save", kind: "primary" }]);
    if (!action) return;
    const body = payload();
    if (!body.link && (!body.host || !body.tls_cert_sha256)) {
      UI.toast(t("circle.relayPinRequired"), "error");
      return relayDialog(circle, body);
    }
    let result;
    try {
      result = await Api.post(
        `/api/circles/${encodeURIComponent(circle.circle_id)}/relay/test`, body);
    } catch (e) {
      UI.toast(e.message, "error");
      return relayDialog(circle, body);
    }
    const ok = !!result.ok;
    const lines = [
      h("p", { class: result.tls_ok ? "ok" : "error" },
        t(result.tls_ok ? "circle.relayTlsOk" : "circle.relayTlsFail")),
      h("p", { class: result.registered ? "ok" : "warn" },
        result.registered ? t("circle.relayRegistered")
          : result.needs_bootstrap ? t("circle.relayNeedsBootstrap")
          : t("circle.relayNotRegistered")),
    ];
    if (result.code && !result.bootstrap_pending) {
      lines.push(h("p.muted", `${t("circle.relayTestCode")}: ${result.code}`));
    }
    if (result.enrolment_accepted) {
      lines.push(h("p.muted", t("circle.relayCodeAccepted")));
    }
    if (result.detail) lines.push(h("p.muted", result.detail));
    if (body.enrolment_code || (initial?.enrolment_code)) {
      lines.push(h("p.muted", t("circle.relayCodeNotShown")));
    }
    const decision = await UI.modal(t("circle.relayTestTitle"),
      h("div.form", ...lines),
      ok
        ? [{ label: t("circle.relayBack"), value: "back", kind: "ghost" },
           { label: t("circle.relaySave"), value: "save", kind: "primary" }]
        : [{ label: t("circle.relayBack"), value: "back", kind: "ghost" },
           { label: t("common.close"), value: false, kind: "primary" }]);
    if (decision === "back") return relayDialog(circle, body);
    if (decision !== "save" || !ok) return;
    try {
      await Api.post(`/api/circles/${encodeURIComponent(circle.circle_id)}/relay`,
        body);
      UI.toast(t("circle.relaySaved"), "ok");
      await refresh();
    } catch (e) { UI.toast(e.message, "error"); }
  }

  function reachLabel(code) {
    return t(`circle.reach.${code}`, code || "—");
  }

  function reasonLabel(code) {
    if (!code) return "—";
    return t(`circle.reason.${code}`, code);
  }

  function renderConnectivity() {
    clear(els.connectivity);
    const data = connectivity || {};
    const summary = data.summary || {};
    const selfCount = summary.by_reachability?.self || 0;
    const remoteCount = Math.max(0, (summary.members ?? 0) - selfCount);
    UI.append(els.connectivity,
      readout(t("circle.connectivityReachable"),
        `${summary.reachable ?? 0}/${remoteCount}`, "measured"),
      readout(t("circle.connectivityUnreachable"),
        summary.unreachable ?? 0, "measured"));
    const items = data.circles || [];
    if (!items.length) {
      els.connectivity.appendChild(h("p.empty", t("circle.none")));
      return;
    }
    for (const circle of items) {
      const box = h("div.connectivity-item");
      const amOwner = (circles?.circles || []).find(
        (c) => c.circle_id === circle.circle_id)?.is_owner;
      box.appendChild(h("div.circle-head", h("h3", circle.circle_name),
        chip(t("circle.version").replace("{v}", circle.version))));
      const rows = (circle.members || []).map((member) => h("tr",
        h("td", member.label || member.name,
          member.is_self ? h("span.chip", t("circle.you")) : null,
          member.role === "owner" ? h("span.chip", t("circle.owner")) : null),
        h("td", h("span.chip", {
          class: ["direct_lan", "direct_address", "relay"].includes(
            member.reachability) ? "ok"
            : (member.is_self || member.reachability === "idle") ? "" : "warn",
          title: member.reachability }, reachLabel(member.reachability))),
        h("td", member.last_handshake_at
          ? UI.fmtAgo(member.last_handshake_at) : "—"),
        h("td", member.rtt_ms == null ? "—" : UI.fmtMs(member.rtt_ms)),
        h("td", member.reason
          ? h("span", { class: member.reason === "not_tried" ? "muted" : "warn" },
            reasonLabel(member.reason)) : "—"),
        // 0.10.0b2: any member can be tested, by the owner too.
        h("td", member.is_self ? null
          : button(t("circle.testMember"), () => testMember(circle, member),
            "ghost small"))));
      box.appendChild(h("table.data",
        h("thead", h("tr", ["member", "reach", "handshake", "rtt", "reason", ""]
          .map((k) => h("th", { scope: "col" }, k ? t(`circle.col.${k}`) : "")))),
        h("tbody", rows)));
      if ((circle.departed || []).length) {
        box.appendChild(h("p.muted", t("circle.departed")));
        const goneRows = circle.departed.map((member) => h("tr",
          h("td", member.name),
          h("td", h("span.chip", { class: "warn" },
            reachLabel(member.reachability))),
          h("td", member.last_handshake_at
            ? UI.fmtAgo(member.last_handshake_at) : "—"),
          h("td", "—"),
          h("td", h("span.warn", reasonLabel(member.reason)))));
        box.appendChild(h("table.data",
          h("thead", h("tr", ["member", "reach", "handshake", "rtt", "reason"]
            .map((k) => h("th", { scope: "col" }, t(`circle.col.${k}`))))),
          h("tbody", goneRows)));
      }
      if (!amOwner) {
        box.appendChild(h("div.form-actions",
          button(t("circle.testOwner"), () => testOwner(circle), "ghost small")));
      }
      els.connectivity.appendChild(box);
    }
  }

  async function testMember(circle, member) {
    try {
      const result = await Api.post(
        `/api/circles/${encodeURIComponent(circle.circle_id)}/probe`,
        { node_id: member.node_id });
      if (result.ok) {
        UI.toast(t("circle.probeMemberOk").replace("{name}", member.name)
          .replace("{ms}", result.rtt_ms == null ? "—" : Math.round(result.rtt_ms)), "ok");
      } else {
        UI.toast(t("circle.probeFailed").replace("{why}",
          reasonLabel(result.reason)), "error");
      }
      await refresh();
    } catch (e) { UI.toast(e.message, "error"); }
  }

  async function testOwner(circle) {
    try {
      const result = await Api.post(
        `/api/circles/${encodeURIComponent(circle.circle_id)}/probe`, {});
      if (result.ok) {
        UI.toast(t("circle.probeOk").replace("{ms}",
          result.rtt_ms == null ? "—" : Math.round(result.rtt_ms)), "ok");
      } else {
        UI.toast(t("circle.probeFailed").replace("{why}",
          reasonLabel(result.reason)), "error");
      }
      await refresh();
      return result;
    } catch (e) { UI.toast(e.message, "error"); return null; }
  }

  function pushRefusalHint(code) {
    if (code === "unknown_circle") return t("circle.relayPushUnknownCircle");
    if (code === "rate_limited") return t("circle.relayPushRateLimited");
    if (code === "stale_version") return t("circle.relayPushStale");
    if (code === "not_owner") return t("circle.relayPushNotOwner");
    if (code === "bad_enrolment_code") return t("circle.relayPushBadCode");
    if (code === "enrolment_required") return t("circle.relayPushCodeRequired");
    if (code === "code_rate_limited") return t("circle.relayPushCodeRateLimited");
    return t("circle.relayPushOther");
  }

  async function renewCircle(circle) {
    try {
      await Api.post(`/api/circles/${encodeURIComponent(circle.circle_id)}/renew`, {});
      await refresh();
    } catch (e) { UI.toast(e.message, "error"); }
  }

  async function removeRelay(circle) {
    try {
      await Api.post(`/api/circles/${encodeURIComponent(circle.circle_id)}/relay`,
        { relay: null });
      await refresh();
    } catch (e) { UI.toast(e.message, "error"); }
  }

  async function setCirclePassages(circle, enabled) {
    try {
      await Api.post(`/api/circles/${encodeURIComponent(circle.circle_id)}/passages`,
        { enabled });
      await refresh();
    } catch (e) { UI.toast(e.message, "error"); await refresh(); }
  }

  async function setOwnDevicesPassages(enabled) {
    try {
      await Api.post("/api/circles/own-devices/passages", { enabled });
      await refresh();
    } catch (e) { UI.toast(e.message, "error"); await refresh(); }
  }

  // ---- «Connect with someone» (0.10) -----------------------------------------
  const PAIR_FINAL = ["connected", "declined", "expired", "cancelled", "error"];

  /* The name others see and, if this computer has none yet, the relay.
     Returns the pairing status, or null when the person cancelled. */
  async function pairProfileStep({ needRelay }) {
    let status;
    try { status = await Api.get("/api/pair"); }
    catch (e) { UI.toast(e.message, "error"); return null; }
    const askName = !status.me.name_set;
    const askRelay = needRelay && !status.relay_ready;
    if (!askName && !askRelay) return status;
    const name = h("input", { type: "text", maxlength: 64, value: status.me.name || "" });
    const relay = h("input", { type: "text", placeholder: "relay://host:8765#sha256=…" });
    const ok = await UI.modal(t("pair.profileTitle"),
      h("div.form",
        askName ? h("label.field", h("span", t("pair.yourName")), name) : null,
        askName ? h("p.muted", t("pair.yourNameHelp")) : null,
        askRelay ? h("label.field", h("span", t("pair.relay")), relay) : null,
        askRelay ? h("p.muted", t("pair.relayHelp")) : null),
      [{ label: t("common.cancel"), value: false, kind: "ghost" },
       { label: t("pair.continue"), value: true, kind: "primary" }]);
    if (!ok) return null;
    const body = {};
    if (askName) body.name = name.value.trim();
    if (askRelay) body.relay = relay.value.trim();
    try { return await Api.post("/api/pair/profile", body); }
    catch (e) { UI.toast(e.message, "error"); return null; }
  }

  function pairStatusText(session) {
    const peer = session.peer?.label || "";
    const key = `pair.status.${session.role}.${session.status}`;
    return t(key, t(`pair.status.${session.status}`, session.status))
      .replace("{peer}", peer);
  }

  /* A modal that follows the pairing until it ends (polls the API). */
  async function pairLiveModal(title, buildExtra) {
    const status = h("p.pair-status", { role: "status", "aria-live": "polite" });
    const safety = h("p.pair-safety");
    const extra = h("div");
    const decision = h("div.form-actions");
    const after = h("div");
    let last = null;
    let timer = null;
    const update = async () => {
      let data;
      try { data = await Api.get("/api/pair"); } catch (_) { return; }
      const session = data.session;
      if (!session) return;
      last = session;
      status.textContent = pairStatusText(session);
      status.className = `pair-status ${session.status}`;
      safety.textContent = session.safety
        ? t("pair.safety").replace("{n}", session.safety) : "";
      if (buildExtra) buildExtra(extra, session);
      clear(decision);
      if (session.role === "host" && session.status === "asking") {
        decision.append(
          button(t("pair.accept"), async () => {
            try { await Api.post("/api/pair/answer", { accept: true }); }
            catch (e) { UI.toast(e.message, "error"); }
            update();
          }, "primary"),
          button(t("pair.decline"), async () => {
            try { await Api.post("/api/pair/answer", { accept: false }); }
            catch (e) { UI.toast(e.message, "error"); }
            update();
          }, "ghost"));
      }
      if (session.status === "connected" && session.link_state) {
        const link = session.link_state;
        const key = link.transport === "relayed" ? "pair.link.relayed"
          : link.transport === "unreachable" ? "pair.link.unreachable" : "pair.link.direct";
        const ms = link.rtt_ms == null ? "" : ` (${Math.round(link.rtt_ms)} ms)`;
        status.textContent += " " + t(key).replace(" ({ms} ms)", ms);
      } else if (session.status === "connected") {
        status.textContent += " " + t("pair.link.opening");
      }
      if (session.status === "error" && session.error) {
        status.textContent += " " + pairErrorText(session.error);
      }
      const waitingLink = session.status === "connected" && !session.link_state;
      if (PAIR_FINAL.includes(session.status) && !waitingLink) {
        clearInterval(timer);
        timer = null;
        refresh();
      }
      if (session.status === "connected" && !after.childNodes.length) {
        after.appendChild(pairAfterConnect());
      }
    };
    timer = setInterval(update, 1000);
    const done = UI.modal(title,
      h("div.form", extra, status, safety, decision, after),
      [{ label: t("common.close"), value: true, kind: "ghost" }]);
    update();
    await done;
    if (timer) clearInterval(timer);
    if (last && !PAIR_FINAL.includes(last.status)) {
      try { await Api.post("/api/pair/cancel", {}); } catch (_) {}
    }
    refresh();
  }

  function pairErrorText(error) {
    const text = String(error || "");
    if (text.includes("no_such_code")) return t("pair.err.wrongCode");
    if (text.includes("code_rate_limited")) return t("pair.err.tooMany");
    if (text.includes("relay_too_old")) return t("pair.err.relayOld");
    if (text.startsWith("E_PAIR_RELAY")) return t("pair.err.relay");
    return text;
  }

  /* After connecting: the two switches a person needs to ask each other. */
  function pairAfterConnect() {
    const cfg = App.state.config || {};
    const box = h("div.pair-after",
      h("p", t("pair.afterIntro")));
    const actions = h("div.form-actions");
    if (!cfg.swarm?.worker_enabled) {
      actions.appendChild(button(t("pair.shareNow"), async () => {
        try { await Api.post("/api/swarm/worker", { enabled: true }); }
        catch (e) { UI.toast(e.message, "error"); return; }
        await App.reloadConfig();
        UI.toast(t("settings.saved"), "ok");
      }, "small"));
    }
    if ((cfg.privacy?.tier || "LOCAL") === "LOCAL") {
      actions.appendChild(button(t("pair.allowAsk"), async () => {
        await App.saveConfig({ privacy: { tier: "GLOBAL" } }, { quiet: true });
        UI.toast(t("settings.saved"), "ok");
      }, "small"));
    }
    box.appendChild(actions);
    if ((cfg.privacy?.tier || "LOCAL") === "LOCAL") {
      box.appendChild(h("p.muted", t("pair.allowAskHelp")));
    }
    box.appendChild(h("p.muted", t("pair.afterMode")));
    return box;
  }

  async function pairHostDialog() {
    const status = await pairProfileStep({ needRelay: true });
    if (!status) return;
    try { await Api.post("/api/pair/host", {}); }
    catch (e) { UI.toast(e.message, "error"); return; }
    let shown = false;
    await pairLiveModal(t("pair.hostTitle"), (extra, session) => {
      if (shown || !session.code) return;
      shown = true;
      const line = h("input", { type: "text", readonly: true, value: session.link || "" });
      extra.append(
        h("p.muted", t("pair.hostHelp")),
        h("p.pair-code", session.code),
        h("p.muted", t("pair.expires").replace("{when}",
          new Date(session.expires_at * 1000).toLocaleTimeString())),
        h("label.field", h("span", t("pair.line")), line),
        button(t("pair.copyLine"), async () => {
          try {
            await navigator.clipboard.writeText(line.value);
            UI.toast(t("circle.copied"), "ok");
          } catch (_) { line.select(); }
        }, "ghost small"),
        h("p.muted", t("pair.lineHelp")));
    });
  }

  async function pairJoinDialog() {
    const status = await pairProfileStep({ needRelay: false });
    if (!status) return;
    const code = h("input", { type: "text", maxlength: 600,
      placeholder: "7KQ4-M2XD", autocomplete: "off" });
    const ok = await UI.modal(t("pair.joinTitle"),
      h("div.form",
        h("label.field", h("span", t("pair.code")), code),
        h("p.muted", t(status.relay_ready ? "pair.codeHelp" : "pair.codeHelpLine"))),
      [{ label: t("common.cancel"), value: false, kind: "ghost" },
       { label: t("pair.continue"), value: true, kind: "primary" }]);
    if (!ok || !code.value.trim()) return;
    try { await Api.post("/api/pair/join", { code: code.value.trim() }); }
    catch (e) { UI.toast(pairErrorText(e.message), "error"); return; }
    await pairLiveModal(t("pair.joinTitle"));
  }

  async function createCircleDialog() {
    const name = h("input", { type: "text", maxlength: 64 });
    const ok = await UI.modal(t("circle.createTitle"),
      h("div.form",
        h("label.field", h("span", t("circle.name")), name)),
      [{ label: t("common.cancel"), value: false, kind: "ghost" },
       { label: t("circle.create"), value: true, kind: "primary" }]);
    if (!ok) return;
    if (!name.value.trim()) { UI.toast(t("circle.name"), "error"); return; }
    try {
      await Api.post("/api/circles", { name: name.value.trim() });
      UI.toast(t("settings.saved"), "ok");
      await refresh();
    } catch (e) { UI.toast(e.message, "error"); }
  }

  async function acceptInvitationDialog() {
    const code = h("textarea", { rows: 6, placeholder: t("circle.codePlaceholder") });
    const name = h("input", { type: "text", maxlength: 64 });
    const ok = await UI.modal(t("circle.acceptTitle"),
      h("div.form",
        h("p.muted", t("circle.codeHelp")),
        h("label.field", h("span", t("circle.code")), code),
        h("label.field", h("span", t("circle.name")), name)),
      [{ label: t("common.cancel"), value: false, kind: "ghost" },
       { label: t("circle.accept"), value: true, kind: "primary" }]);
    if (!ok || !code.value.trim()) return;
    const wasEmpty = !((circles || {}).circles || []).length;
    try {
      const result = await Api.post("/api/circles/accept", {
        code: code.value.trim(), name: name.value.trim() || undefined,
      });
      UI.toast(result.status === "already_member" ? t("circle.member")
        : result.status === "sent" ? t("circle.accepted") : t("circle.pending"), "ok");
      await refresh();
      if (wasEmpty && result.circle_id && typeof JoinGuide !== "undefined") {
        JoinGuide.start(code.value.trim(), result.circle_id);
      }
    } catch (e) { UI.toast(e.message, "error"); }
  }

  async function inviteDialog(circle) {
    try {
      const result = await Api.post(
        `/api/circles/${encodeURIComponent(circle.circle_id)}/invite`, {});
      const code = h("textarea", { rows: 6, readonly: true });
      code.value = result.code;
      const copy = button(t("circle.copy"), async () => {
        try {
          await navigator.clipboard.writeText(result.code);
          UI.toast(t("circle.copied"), "ok");
        } catch (_) { code.select(); }
      }, "ghost small");
      const qr = h("img.circle-qr", {
        alt: t("circle.qr"),
        src: "data:image/svg+xml;charset=utf-8," + encodeURIComponent(result.qr_svg),
      });
      // 0.9.0: a link the volunteer can open directly; the App then shows
      // the three-step first-run guide when it has no circle yet.
      const link = h("input", { type: "text", readonly: true });
      try {
        link.value = `${location.origin}/#join=${encodeURIComponent(result.code)}`;
      } catch (_) { link.value = result.code; }
      const copyLink = button(t("circle.copyLink"), async () => {
        try {
          await navigator.clipboard.writeText(link.value);
          UI.toast(t("circle.copiedLink"), "ok");
        } catch (_) { link.select(); }
      }, "ghost small");
      await UI.modal(t("circle.inviteTitle"),
        h("div.form",
          h("p.muted", t("circle.qr")),
          qr,
          h("label.field", h("span", t("circle.code")), code),
          copy,
          h("label.field", h("span", t("circle.inviteLink")), link),
          copyLink,
          h("p.muted", t("circle.expires").replace("{when}",
            new Date(result.expires_at * 1000).toLocaleString()))),
        [{ label: t("common.close"), value: true, kind: "primary" }]);
    } catch (e) { UI.toast(e.message, "error"); }
  }

  async function approveJoin(circle, request) {
    try {
      await Api.post(`/api/circles/${encodeURIComponent(circle.circle_id)}`
        + `/requests/${encodeURIComponent(request.node_id)}/approve`, {});
      await refresh();
    } catch (e) { UI.toast(e.message, "error"); }
  }

  async function rejectJoin(circle, request) {
    try {
      await Api.post(`/api/circles/${encodeURIComponent(circle.circle_id)}`
        + `/requests/${encodeURIComponent(request.node_id)}/reject`, {});
      await refresh();
    } catch (e) { UI.toast(e.message, "error"); }
  }

  async function revokeMember(circle, member) {
    try {
      await Api.post(`/api/circles/${encodeURIComponent(circle.circle_id)}`
        + `/members/${encodeURIComponent(member.node_id)}/revoke`, {});
      await refresh();
    } catch (e) { UI.toast(e.message, "error"); }
  }

  async function leaveCircle(circle) {
    const owner = !!circle.is_owner;
    const ok = await UI.modal(
      owner ? t("circle.delete") : t("circle.leave"),
      h("p", owner ? t("circle.deleteConfirm") : t("circle.leaveConfirm")),
      [{ label: t("common.cancel"), value: false, kind: "ghost" },
       { label: owner ? t("circle.delete") : t("circle.leave"),
         value: true, kind: "danger" }]);
    if (!ok) return;
    try {
      await Api.post(`/api/circles/${encodeURIComponent(circle.circle_id)}/leave`, {});
      await refresh();
    } catch (e) { UI.toast(e.message, "error"); }
  }

  async function acknowledgeNotice() {
    try {
      await Api.post("/api/circles/notice/ack", {});
      await refresh();
    } catch (e) { UI.toast(e.message, "error"); }
  }

  async function switchToCircles() {
    try {
      await App.saveConfig({ circle: { admission_mode: "circle" } }, { quiet: true });
      await Api.post("/api/circles/notice/ack", {});
      await refresh();
    } catch (e) { UI.toast(e.message, "error"); }
  }

  function relabel() { build(); render(); }

  return { init, show, relabel };
})();

App.register("swarm", Monitor);
