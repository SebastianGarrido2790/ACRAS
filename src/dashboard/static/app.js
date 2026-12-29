"use strict";

// JS tooltip mode: viewport-fixed popup instead of the CSS ::after bubble,
// so scrollable containers (table wrappers) cannot clip it.
document.documentElement.classList.add("js-tips");

// Display preferences (Phase 8 A1): browser-local only. Applied early
// (deferred script in <head>) to avoid a theme flash; never sent upstream.
const PREFS_KEY = "acras.ui.prefs.v1";
const PREF_DEFAULTS = { theme: "light", font: "standard", density: "comfortable", numbers: "decimal" };

function loadPrefs() {
  try {
    return { ...PREF_DEFAULTS, ...JSON.parse(localStorage.getItem(PREFS_KEY) || "{}") };
  } catch (error) {
    return { ...PREF_DEFAULTS };
  }
}

let currentPrefs = loadPrefs();

function formatNumbers(mode) {
  document.querySelectorAll("[data-decimal]").forEach((el) => {
    if (!el.dataset.original) {
      el.dataset.original = el.textContent;
    }
    const value = parseFloat(el.dataset.decimal);
    el.textContent = mode === "percent" && !Number.isNaN(value)
      ? `${(value * 100).toFixed(2)}%`
      : el.dataset.original;
  });
  document.querySelectorAll("[data-decimals]").forEach((el) => {
    if (!el.dataset.original) {
      el.dataset.original = el.textContent;
    }
    const values = (el.dataset.decimals || "").split(/\s+/).map(Number);
    el.textContent = mode === "percent" && values.every((v) => !Number.isNaN(v))
      ? values.map((v) => `${(v * 100).toFixed(2)}%`).join(" / ")
      : el.dataset.original;
  });
}

function applyPrefs(prefs) {
  currentPrefs = prefs;
  const root = document.documentElement;
  root.dataset.theme = prefs.theme;
  root.dataset.font = prefs.font;
  root.dataset.density = prefs.density;
  root.dataset.numbers = prefs.numbers;
  formatNumbers(prefs.numbers);
}

applyPrefs(currentPrefs);

function wirePrefs() {
  const toggle = element("prefs-toggle");
  const panel = element("display-prefs");
  if (!toggle || !panel) {
    return;
  }
  const selects = {
    theme: element("pref-theme"),
    font: element("pref-font"),
    density: element("pref-density"),
    numbers: element("pref-numbers"),
  };
  for (const [key, select] of Object.entries(selects)) {
    if (select) {
      select.value = currentPrefs[key];
      select.addEventListener("change", () => {
        const next = { ...currentPrefs, [key]: select.value };
        try {
          localStorage.setItem(PREFS_KEY, JSON.stringify(next));
        } catch (error) {
          // Storage unavailable (private mode): prefs apply for this page only.
        }
        applyPrefs(next);
      });
    }
  }
  toggle.addEventListener("click", () => {
    panel.hidden = !panel.hidden;
    toggle.setAttribute("aria-expanded", String(!panel.hidden));
    if (!panel.hidden) {
      // Keep the panel inside the viewport (header may wrap to the left).
      const rect = panel.getBoundingClientRect();
      let shift = 0;
      if (rect.left < 8) {
        shift = 8 - rect.left;
      } else if (rect.right > window.innerWidth - 8) {
        shift = window.innerWidth - 8 - rect.right;
      }
      panel.style.transform = shift ? `translateX(${shift}px)` : "";
    }
  });
  document.addEventListener("click", (event) => {
    if (!panel.hidden && !event.target.closest(".prefs-wrap")) {
      panel.hidden = true;
      toggle.setAttribute("aria-expanded", "false");
    }
  });
}

function hideTip() {
  const popup = element("tip-popup");
  if (popup) {
    popup.hidden = true;
  }
}

function showTip(term) {
  const popup = element("tip-popup");
  if (!popup || !term.dataset.tip) {
    return;
  }
  popup.textContent = term.dataset.tip;
  popup.hidden = false;
  const rect = term.getBoundingClientRect();
  const pw = popup.offsetWidth;
  const ph = popup.offsetHeight;
  let left = Math.max(8, Math.min(rect.left, window.innerWidth - pw - 8));
  let top = rect.top - ph - 8;
  if (top < 8) {
    top = rect.bottom + 8;
  }
  top = Math.max(8, Math.min(top, window.innerHeight - ph - 8));
  popup.style.left = `${left}px`;
  popup.style.top = `${top}px`;
}

function wireTips() {
  document.querySelectorAll(".tip").forEach((term) => {
    term.addEventListener("mouseenter", () => showTip(term));
    term.addEventListener("mouseleave", hideTip);
    term.addEventListener("focus", () => showTip(term));
    term.addEventListener("blur", hideTip);
  });
  window.addEventListener("scroll", hideTip, { capture: true, passive: true });
  window.addEventListener("resize", hideTip);
}

function element(id) {
  return document.getElementById(id);
}

let flashTimer = null;

function showFlash(message, timeoutSeconds) {
  const flash = element("flash");
  if (!flash) {
    return;
  }
  const text = element("flash-text") || flash;
  text.textContent = message;
  flash.hidden = false;
  if (flashTimer) {
    clearTimeout(flashTimer);
  }
  if (timeoutSeconds) {
    flashTimer = setTimeout(() => {
      if ((element("flash-text") || flash).textContent === message) {
        clearFlash();
      }
    }, timeoutSeconds * 1000);
  }
}

function clearFlash() {
  const flash = element("flash");
  if (flashTimer) {
    clearTimeout(flashTimer);
    flashTimer = null;
  }
  if (flash) {
    flash.hidden = true;
    const text = element("flash-text");
    if (text) {
      text.textContent = "";
    }
  }
}

function currentProfile() {
  const select = element("preset-select");
  if (!select || !select.value) {
    return null;
  }
  const option = select.options[select.selectedIndex];
  const raw = option.getAttribute("data-profile");
  return raw ? JSON.parse(raw) : null;
}

function fillForm(profile) {
  if (!profile) {
    return;
  }
  const company = element("company-id");
  if (company) {
    company.value = profile.company_id || "";
  }
  document.querySelectorAll(".accounting-field").forEach((input) => {
    const value = (profile.accounting_profile || {})[input.dataset.key];
    input.value = value === undefined || value === null ? "" : String(value);
  });
  const flags = (profile.covenant_flags || []).join(", ");
  if (element("covenant-flags")) {
    element("covenant-flags").value = flags;
  }
  if (element("revenue-growth-rate")) {
    element("revenue-growth-rate").value =
      profile.revenue_growth_rate === null ||
      profile.revenue_growth_rate === undefined
        ? ""
        : String(profile.revenue_growth_rate);
  }
  if (element("pipeline-value-estimate")) {
    element("pipeline-value-estimate").value =
      profile.pipeline_value_estimate === null ||
      profile.pipeline_value_estimate === undefined
        ? ""
        : String(profile.pipeline_value_estimate);
  }
  if (element("concentration-flag")) {
    element("concentration-flag").value =
      profile.concentration_flag === null ||
      profile.concentration_flag === undefined
        ? ""
        : String(profile.concentration_flag);
  }
  element("json-payload").value = "";
}

function updateExecutionMode(announce) {
  const mode = element("execution-mode");
  const locked = mode && mode.value === "offline_replay";
  document.querySelectorAll("#company-id, .accounting-field, #covenant-flags, #revenue-growth-rate, #pipeline-value-estimate, #concentration-flag, #json-payload").forEach((input) => {
    input.disabled = Boolean(locked);
  });
  const notice = element("replay-lock");
  if (notice) {
    notice.hidden = !locked;
  }
  const help = element("mode-help");
  if (help) {
    help.textContent = locked
      ? "Runs a checked-in example without live LLM inference. Inputs are locked to the selected preset."
      : "Runs the assessment with live LLM providers. You can edit the company and financial details below.";
  }
  const profileFieldset = element("profile-fieldset");
  if (profileFieldset) {
    profileFieldset.disabled = Boolean(locked);
  }
  const button = element("submit-assessment");
  if (button) {
    button.textContent = locked ? "Run sample replay" : "Run live assessment";
  }
  if (announce && locked) {
    showFlash("Offline replay accepts only unmodified checked-in sample presets.", 6);
  } else if (announce && !locked) {
    clearFlash();
  }
}

function optionalNumber(id) {
  const input = element(id);
  if (!input || input.value.trim() === "") {
    return null;
  }
  const parsed = Number(input.value);
  return Number.isFinite(parsed) ? parsed : null;
}

function buildFromFields(profile) {
  const payload = JSON.parse(JSON.stringify(profile));
  payload.company_id = element("company-id").value.trim();
  payload.execution_mode = element("execution-mode").value;

  const accounting = {};
  document.querySelectorAll(".accounting-field").forEach((input) => {
    accounting[input.dataset.key] = Number(input.value);
  });
  payload.accounting_profile = accounting;

  const provenance = Object.assign({}, payload.provenance || {});
  const assumptions = Object.assign({}, payload.synthetic_assumptions || {});

  const flagsText = element("covenant-flags").value.trim();
  payload.covenant_flags = flagsText
    ? flagsText.split(",").map((flag) => flag.trim()).filter(Boolean)
    : [];
  const growth = optionalNumber("revenue-growth-rate");
  const pipeline = optionalNumber("pipeline-value-estimate");
  const concentrationValue = element("concentration-flag").value;

  payload.revenue_growth_rate = growth;
  payload.pipeline_value_estimate = pipeline;
  payload.concentration_flag =
    concentrationValue === "" ? null : concentrationValue === "true";

  const supplied = {
    covenant_flags: payload.covenant_flags.length > 0,
    revenue_growth_rate: growth !== null,
    pipeline_value_estimate: pipeline !== null,
    concentration_flag: concentrationValue !== "",
  };

  Object.entries(supplied).forEach(([key, isSupplied]) => {
    if (isSupplied) {
      provenance[key] = "observed";
      delete assumptions[key];
    } else {
      provenance[key] = "synthetic";
      if (!assumptions[key]) {
        assumptions[key] = "Not supplied; treated as unavailable for this run.";
      }
    }
  });

  payload.provenance = provenance;
  payload.synthetic_assumptions = assumptions;
  return payload;
}

function submitAssessment(event) {
  event.preventDefault();
  clearFlash();
  if (element("execution-mode") && element("execution-mode").value === "offline_replay") {
    showFlash("Offline replay accepts only unmodified checked-in sample presets.", 6);
  }

  let payload;
  try {
    const raw = element("json-payload").value.trim();
    if (raw) {
      payload = JSON.parse(raw);
      payload.execution_mode = element("execution-mode").value;
    } else if (element("execution-mode").value === "offline_replay") {
      // Submit the checked-in preset verbatim: the backend requires an exact
      // match (ReplayLibrary.preset_id_for). Rebuilding from form fields
      // would alter provenance/tags and be rejected with 422.
      const profile = currentProfile();
      if (!profile) {
        showFlash("Select a sample preset or paste a full JSON payload.");
        return;
      }
      payload = Object.assign({}, profile, { execution_mode: "offline_replay" });
    } else {
      const profile = currentProfile();
      if (!profile) {
        showFlash("Select a sample preset or paste a full JSON payload.");
        return;
      }
      payload = buildFromFields(profile);
      const thresholdSelect = element("threshold-profile");
      const presetSelect = element("model-preset");
      if (element("execution-mode").value === "live_gateway") {
        if (thresholdSelect && thresholdSelect.value !== thresholdSelect.dataset.default) {
          payload.threshold_profile = thresholdSelect.value;
        }
        if (presetSelect && presetSelect.value !== presetSelect.dataset.default) {
          payload.model_preset = presetSelect.value;
        }
      }
    }
  } catch (error) {
    showFlash("Invalid JSON payload: " + error.message);
    return;
  }

  const wantsStream = element("execution-mode").value === "live_gateway";
  fetch(wantsStream ? "/api/v1/assessments?stream=true" : "/api/v1/assessments", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  })
    .then(async (response) => {
      const body = await response.json().catch(() => ({}));
      if (wantsStream && response.status === 202 && body.stream_id) {
        return watchLive(body.stream_id);
      }
      if (!response.ok) {
        const detail =
          body && body.detail
            ? typeof body.detail === "string"
              ? body.detail
              : JSON.stringify(body.detail)
            : "Assessment failed.";
        throw new Error(detail);
      }
      return body;
    })
    .then((body) => {
      if (body && body.run_id) {
        window.location.assign("/runs/" + encodeURIComponent(body.run_id));
      }
    })
    .catch((error) => {
      showFlash(error.message);
    });
}

function watchLive(streamId) {
  return new Promise((resolve, reject) => {
    const source = new EventSource(`/api/v1/live/${encodeURIComponent(streamId)}`);
    const lines = [];
    const render = () => {
      showFlash(`Live run in progress — ${lines.join(" · ")}`);
    };
    source.onmessage = (event) => {
      let data = {};
      try {
        data = JSON.parse(event.data);
      } catch (error) {
        return;
      }
      if (data.type === "persisted") {
        source.close();
        resolve({ run_id: data.run_id });
      } else if (data.type === "failed") {
        source.close();
        reject(new Error("Live assessment failed."));
      } else {
        lines.push(String(data.type));
        render();
      }
    };
    source.onerror = () => {
      // EventSource auto-reconnects; only reject if closed prematurely is
      // handled by the server stream ending without a persisted event.
    };
  });
}

function verifyReconstruction(event) {
  const button = event.currentTarget;
  const runId = button.getAttribute("data-run-id");
  const result = element("verify-result");
  if (!result) {
    return;
  }
  result.textContent = "Verifying…";
  fetch("/api/v1/runs/" + encodeURIComponent(runId) + "/reconstruct")
    .then(async (response) => {
      const body = await response.json().catch(() => ({}));
      if (!response.ok) {
        throw new Error(
          body && body.detail ? String(body.detail) : "Reconstruction failed."
        );
      }
      return body;
    })
    .then((body) => {
      if (body.report === null) {
        result.textContent = "No report exists for this incomplete run.";
        return;
      }
      result.textContent = body.verified
        ? "Verified: reconstructed report matches the stored SHA-256."
        : "Integrity failure: reconstruction did not verify.";
    })
    .catch((error) => {
      result.textContent = "Integrity failure: " + error.message;
    });
}

function copyRawMarkdown() {
  const pre = element("raw-markdown");
  const button = element("copy-markdown");
  if (!pre) {
    return;
  }
  const text = pre.textContent || "";
  const done = () => {
    if (!button) {
      return;
    }
    const original = "Copy raw Markdown";
    button.textContent = "Copied!";
    setTimeout(() => {
      button.textContent = original;
    }, 2000);
  };
  const fallbackCopy = () => {
    const area = document.createElement("textarea");
    area.value = text;
    document.body.appendChild(area);
    area.select();
    let ok = false;
    try {
      ok = document.execCommand("copy");
    } catch (error) {
      ok = false;
    }
    area.remove();
    if (ok) {
      done();
    } else if (button) {
      const original = "Copy raw Markdown";
      button.textContent = "Copy failed";
      setTimeout(() => {
        button.textContent = original;
      }, 2500);
    }
  };
  if (navigator.clipboard && navigator.clipboard.writeText) {
    const write = navigator.clipboard.writeText(text);
    const timeout = new Promise((_, reject) =>
      setTimeout(() => reject(new Error("clipboard timeout")), 1500)
    );
    Promise.race([write, timeout]).then(done, fallbackCopy);
  } else {
    fallbackCopy();
  }
}

function wireReportView() {
  const buttons = document.querySelectorAll(".lens-btn");
  if (!buttons.length) {
    return;
  }
  const personas = document.querySelectorAll(".persona[data-persona]");
  const applyLens = (lens) => {
    buttons.forEach((btn) =>
      btn.classList.toggle("active", btn.dataset.lens === lens)
    );
    personas.forEach((article) => {
      article.hidden = lens !== "all" && article.dataset.persona !== lens;
    });
    try {
      const prefs = loadPrefs();
      localStorage.setItem(
        PREFS_KEY,
        JSON.stringify({ ...prefs, lens })
      );
    } catch (error) {
      // Storage unavailable: lens applies to this page only.
    }
  };
  buttons.forEach((btn) =>
    btn.addEventListener("click", () => applyLens(btn.dataset.lens))
  );
  const saved = loadPrefs().lens;
  if (saved && saved !== "all") {
    applyLens(saved);
  } else {
    applyLens("all");
  }

  const expandToggle = element("expand-default");
  const rawDetails = document.querySelector(".raw-markdown");
  if (expandToggle && rawDetails) {
    expandToggle.checked = loadPrefs().expandSections === true;
    rawDetails.open = expandToggle.checked;
    expandToggle.addEventListener("change", () => {
      rawDetails.open = expandToggle.checked;
      try {
        localStorage.setItem(
          PREFS_KEY,
          JSON.stringify({ ...loadPrefs(), expandSections: expandToggle.checked })
        );
      } catch (error) {
        // Storage unavailable: applies to this page only.
      }
    });
  }
}

function wireQueueViews() {
  const list = element("saved-views-list");
  const nameInput = element("saved-view-name");
  const saveBtn = element("save-view-btn");
  if (!list) {
    return;
  }
  const VIEWS_KEY = "acras.ui.queueViews.v1";
  const loadViews = () => {
    try {
      const parsed = JSON.parse(localStorage.getItem(VIEWS_KEY) || "[]");
      return Array.isArray(parsed) ? parsed : [];
    } catch (error) {
      return [];
    }
  };
  const persist = (views) => {
    try {
      localStorage.setItem(VIEWS_KEY, JSON.stringify(views));
    } catch (error) {
      // Storage unavailable: views apply to this page only.
    }
  };
  const currentParams = () => {
    // Prefer the live form controls (unsaved edits count); fall back to URL.
    const qInput = element("queue-search");
    const sortInput = element("queue-sort");
    const params = new URLSearchParams(window.location.search);
    return {
      status: params.get("status") || "needs_review",
      q: qInput ? qInput.value : params.get("q") || "",
      sort: sortInput ? sortInput.value : params.get("sort") || "newest",
    };
  };
  const render = () => {
    list.textContent = "";
    loadViews().forEach((view, index) => {
      const wrap = document.createElement("span");
      const apply = document.createElement("button");
      apply.type = "button";
      apply.className = "saved-view-btn";
      apply.textContent = view.name;
      apply.addEventListener("click", () => {
        const params = new URLSearchParams({ status: view.status, sort: view.sort });
        if (view.q) {
          params.set("q", view.q);
        }
        window.location.assign(`/queue?${params.toString()}`);
      });
      const del = document.createElement("button");
      del.type = "button";
      del.className = "saved-view-del";
      del.textContent = "×";
      del.title = `Delete "${view.name}"`;
      del.setAttribute("aria-label", `Delete saved view ${view.name}`);
      del.addEventListener("click", () => {
        const views = loadViews();
        views.splice(index, 1);
        persist(views);
        render();
      });
      wrap.append(apply, del);
      list.appendChild(wrap);
    });
  };
  if (saveBtn && nameInput) {
    saveBtn.addEventListener("click", () => {
      const name = nameInput.value.trim();
      if (!name) {
        return;
      }
      const views = loadViews();
      views.push({ name, ...currentParams() });
      persist(views);
      nameInput.value = "";
      render();
    });
  }
  render();
}

document.addEventListener("DOMContentLoaded", () => {
  wireTips();
  wirePrefs();
  wireReportView();
  wireQueueViews();
  const dismiss = element("flash-dismiss");
  if (dismiss) {
    dismiss.addEventListener("click", clearFlash);
  }
  const select = element("preset-select");
  if (select) {
    select.addEventListener("change", () => fillForm(currentProfile()));
    fillForm(currentProfile());
  }
  const mode = element("execution-mode");
  if (mode) {
    mode.addEventListener("change", () => updateExecutionMode(true));
    updateExecutionMode();
  }
  const form = element("assessment-form");
  if (form) {
    form.addEventListener("submit", submitAssessment);
  }
  const verify = element("verify-button");
  if (verify) {
    verify.addEventListener("click", verifyReconstruction);
  }
  const copyMarkdown = element("copy-markdown");
  if (copyMarkdown) {
    copyMarkdown.addEventListener("click", copyRawMarkdown);
  }
});
