/* Live steps of the current request, for the activity rail: what is being
   searched, read or generated right now, how long it has taken and when the
   last sign of life arrived — so a slow answer never looks frozen. Every
   step comes from the server ("request.step"); tokens are counted from the
   streamed answer itself. Nothing here is sent anywhere. */
"use strict";

const StepLog = (() => {
  const { h, t } = UI;
  const MAX_ROWS = 80;
  let run = null;           // { id, started, last, steps: Map, order: [], tokens, thoughts, firstToken, done }
  let timer = null;
  let box = null;

  function begin(requestId) {
    run = { id: requestId, started: Date.now(), last: Date.now(), steps: new Map(), order: [],
      tokens: 0, thoughts: 0, firstToken: null, done: null };
    startTimer();
  }

  function onEvent(event) {
    const p = event.payload || {};
    if (!run || p.request_id !== run.id) return false;
    run.last = Date.now();
    if (event.type === "request.step") {
      const prev = run.steps.get(p.id);
      const row = { ...(prev || { seen: Date.now() }), ...p };
      if (!prev) run.order.push(p.id);
      run.steps.set(p.id, row);
      while (run.order.length > MAX_ROWS) run.steps.delete(run.order.shift());
    } else if (event.type === "chat.delta") {
      run.tokens += 1;
      if (!run.firstToken) run.firstToken = Date.now();
    } else if (event.type === "chat.thinking") {
      run.thoughts += 1;
    } else if (event.type === "chat.done") {
      run.done = p.status || "completed";
      stopTimer();
    } else {
      return false;
    }
    return true;
  }

  function startTimer() {
    stopTimer();
    timer = setInterval(() => { if (box && box.isConnected) renderInto(box); }, 1000);
  }
  function stopTimer() { if (timer) clearInterval(timer); timer = null; }

  function clock(ms) {
    const s = Math.max(0, Math.round(ms / 1000));
    return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
  }

  function fill(text, row) {
    return String(text).replace(/\{(\w+)\}/g, (_, k) => (row[k] ?? "") === "" ? "" : String(row[k]));
  }

  /* A step's title and detail line from its key and fields. */
  const SOURCES = { wikipedia: "Wikipedia", openalex: "OpenAlex", europepmc: "Europe PMC",
    pubmed: "PubMed", web: "SearXNG" };

  function describe(row) {
    const key = row.key || "";
    if (row.source) row = { ...row, source: SOURCES[row.source] || row.source };
    let title = fill(t(`steps.${key.replace(".", "_")}`, key), row);
    const bits = [];
    if (key === "model.call") {
      title = fill(t(row.helper ? "steps.model_helper" : "steps.model_call"), row);
      if (row.status === "running") {
        bits.push(t(`steps.phase_${row.phase || "waiting"}`));
        if (row.chunks) bits.push(t("steps.chunks").replace("{n}", row.chunks));
      } else {
        if (row.tokens) bits.push(t("steps.tokens").replace("{n}", row.tokens));
        if (row.tok_s) bits.push(`${row.tok_s} tok/s`);
        if (row.load_ms > 1500) bits.push(t("steps.loaded").replace("{s}", (row.load_ms / 1000).toFixed(1)));
      }
      if (row.num_ctx && !row.helper) bits.push(`ctx ${row.num_ctx}`);
    } else if (key === "web.source") {
      if (row.found !== undefined) bits.push(t("steps.found").replace("{n}", row.found));
      if (row.dropped) bits.push(t("steps.dropped").replace("{n}", row.dropped));
      if (row.error) bits.push(row.error);
    } else if (key === "web.read") {
      if (row.passages !== undefined) bits.push(t("steps.passages").replace("{n}", row.passages));
      if (row.engine === "js") bits.push(t("steps.withJs"));
      if (row.status_word || (row.status && !["running", "completed", "failed", "skipped"].includes(row.status))) bits.push(row.status);
      if (row.error) bits.push(row.error);
    } else if (key === "lce.retrieve" && row.passages !== undefined) {
      bits.push(t("steps.passages").replace("{n}", row.passages));
    } else if (key === "species.query" && row.found !== undefined) {
      bits.push(t("steps.found").replace("{n}", row.found));
      if (row.records) bits.push(t("chat.colRecords") + ": " + row.records);
    } else if (key === "species.check" && row.found !== undefined) {
      bits.push(t("steps.speciesFound").replace("{n}", row.found).replace("{m}", row.names));
    }
    return { title, detail: bits.filter(Boolean).join(" · ") };
  }

  function rowEl(row, now) {
    const { title, detail } = describe(row);
    const running = row.status === "running";
    const ms = running ? now - (row.seen || now) : row.elapsed_ms;
    return h(`li.step.${row.status || "running"}`,
      h("span.step-dot", { "aria-hidden": "true" }),
      h("div.step-body",
        h("div.step-head", h("span.step-title", title),
          ms !== undefined && ms !== null ? h("span.step-time", UI.fmtMs(ms)) : null),
        detail ? h("div.step-detail", detail) : null));
  }

  function pulse(now) {
    const running = !run.done;
    const elapsed = clock(now - run.started);
    const quiet = Math.round((now - run.last) / 1000);
    const parts = [h("span.pulse-dot", { class: running ? "on" : run.done === "failed" ? "bad" : "off" }),
      h("strong", running ? t("steps.working") : t(`steps.end_${run.done}`, t("steps.end_completed"))),
      h("span.pulse-time", elapsed)];
    const lines = [h("div.pulse-main", parts)];
    const facts = [];
    if (running) facts.push(t("steps.lastSign").replace("{n}", quiet));
    if (run.tokens) {
      const gen = run.firstToken ? Math.max(1, (now - run.firstToken) / 1000) : 1;
      facts.push(t("steps.streamed").replace("{n}", run.tokens) + (running ? ` · ${(run.tokens / gen).toFixed(1)}/s` : ""));
    }
    if (run.thoughts) facts.push(t("steps.reasoned").replace("{n}", run.thoughts));
    if (facts.length) lines.push(h("div.pulse-facts", facts.join(" · ")));
    if (running && quiet >= 20) {
      const waitingModel = [...run.steps.values()].some((r) => r.key === "model.call" && r.status === "running"
        && (!r.phase || r.phase === "waiting"));
      lines.push(h("p.pulse-note", t(quiet >= 120 ? "steps.longQuiet"
        : waitingModel ? "steps.modelLoading" : "steps.quiet")));
    }
    return h("div.pulse", { role: "status" }, lines);
  }

  function renderInto(el) {
    box = el;
    const now = Date.now();
    const list = h("ol.steplog");
    if (run) for (const id of run.order) list.appendChild(rowEl(run.steps.get(id), now));
    el.replaceChildren(...(run ? [pulse(now), run.order.length ? list : h("p.muted.small", t("steps.none"))] : []));
  }

  return { begin, onEvent, renderInto };
})();
