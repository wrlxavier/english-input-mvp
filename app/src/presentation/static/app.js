"use strict";

(() => {
  function escapeHtml(text) {
    const div = document.createElement("div");
    div.textContent = text;
    return div.innerHTML;
  }

  function showFeedback(el, kind, title, detail, items) {
    if (!el) return;
    el.hidden = false;
    el.className = `feedback feedback-${kind}`;

    let html = `<p class="feedback-title">${escapeHtml(title)}</p>`;
    if (detail) {
      html += `<p class="feedback-detail">${escapeHtml(detail)}</p>`;
    }
    if (Array.isArray(items) && items.length > 0) {
      html += '<ul class="feedback-list">';
      for (const item of items) {
        html += `<li>${escapeHtml(item)}</li>`;
      }
      html += "</ul>";
    }
    el.innerHTML = html;
  }

  function readJsonScript(elementId) {
    const el = document.getElementById(elementId);
    if (!el) return null;
    try {
      return JSON.parse(el.textContent || "null");
    } catch (_err) {
      return null;
    }
  }

  function replaceAllTokens(template, replacements) {
    let output = template;
    for (const [token, value] of Object.entries(replacements)) {
      output = output.split(token).join(value);
    }
    return output;
  }

  const VOICE_SLOT_DESCRIPTIONS = [
    "voice_slot_A (male, young adult, aged 20-30)",
    "voice_slot_B (female, young adult, aged 20-30)",
    "voice_slot_C (male, mature adult, 40s-50s+)",
    "voice_slot_D (female, mature adult, 40s-50s+)",
  ];

  function formatSpeakerSlots(speakersCount) {
    const count = Math.min(Math.max(speakersCount, 1), 4);
    const catalog = VOICE_SLOT_DESCRIPTIONS.join("; ");
    if (count === 1) {
      return (
        "1 speaker (monologue) - choose the single best-fitting voice slot " +
        `from: ${catalog}.`
      );
    }
    return (
      `${count} speakers - choose exactly ${count} distinct ` +
      `voice slots matching each character's gender and age from: ${catalog}.`
    );
  }

  function collectPromptArtifacts() {
    const topicInput = document.getElementById("pb-topic");
    const levelInput = document.getElementById("pb-target-level");
    const speakersInput = document.getElementById("pb-speakers-count");
    const turnsInput = document.getElementById("pb-turns-count");
    const noticingInput = document.getElementById("pb-noticing-focus");
    const expressiveInput = document.getElementById("pb-expressive-audio");
    const historyInput = document.getElementById("pb-use-exposure-history");
    const extraInput = document.getElementById("pb-extra-instructions");
    const preview = document.getElementById("pb-preview");

    const rawSpeakers = Number.parseInt((speakersInput && speakersInput.value) || "2", 10);
    const rawTurns = Number.parseInt((turnsInput && turnsInput.value) || "8", 10);

    return {
      options: {
        topic: topicInput ? topicInput.value.trim() : "",
        target_level: (levelInput && levelInput.value) || "B2",
        speakers_count: Math.min(Math.max(rawSpeakers || 2, 1), 4),
        turns_count: Math.max(rawTurns || 8, 1),
        noticing_focus: noticingInput && noticingInput.value.trim() ? noticingInput.value.trim() : null,
        expressive_audio: expressiveInput ? Boolean(expressiveInput.checked) : true,
        use_exposure_history: historyInput ? Boolean(historyInput.checked) : false,
        extra_instructions: extraInput && extraInput.value.trim() ? extraInput.value.trim() : null,
      },
      generatedPrompt: preview ? preview.value : "",
    };
  }

  async function copyTextToClipboard(text) {
    if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
      await navigator.clipboard.writeText(text);
      return true;
    }
    const helper = document.createElement("textarea");
    helper.value = text;
    helper.setAttribute("readonly", "");
    helper.style.position = "fixed";
    helper.style.opacity = "0";
    document.body.appendChild(helper);
    helper.select();
    let copied = false;
    try {
      copied = document.execCommand("copy");
    } finally {
      document.body.removeChild(helper);
    }
    return copied;
  }

  const EXPOSURE_DB_NAME = "english_input_exposure_history";
  const EXPOSURE_DB_VERSION = 1;
  const EXPOSURE_STORE_NAME = "records";
  const EXPOSURE_ZIP_ENTRY = "artifacts/exposure.json";

  function openExposureDb() {
    return new Promise((resolve, reject) => {
      if (!window.indexedDB) {
        reject(new Error("IndexedDB is not available in this browser."));
        return;
      }
      const request = window.indexedDB.open(EXPOSURE_DB_NAME, EXPOSURE_DB_VERSION);
      request.onupgradeneeded = () => {
        const db = request.result;
        if (!db.objectStoreNames.contains(EXPOSURE_STORE_NAME)) {
          db.createObjectStore(EXPOSURE_STORE_NAME, { keyPath: "session_id" });
        }
      };
      request.onsuccess = () => resolve(request.result);
      request.onerror = () =>
        reject(request.error || new Error("Could not open exposure history storage."));
    });
  }

  async function saveExposureRecord(record) {
    const db = await openExposureDb();
    try {
      await new Promise((resolve, reject) => {
        const tx = db.transaction(EXPOSURE_STORE_NAME, "readwrite");
        tx.objectStore(EXPOSURE_STORE_NAME).put(record);
        tx.oncomplete = () => resolve();
        tx.onerror = () =>
          reject(tx.error || new Error("Failed to save exposure record."));
      });
    } finally {
      db.close();
    }
  }

  async function getAllExposureRecords() {
    const db = await openExposureDb();
    try {
      return await new Promise((resolve, reject) => {
        const tx = db.transaction(EXPOSURE_STORE_NAME, "readonly");
        const req = tx.objectStore(EXPOSURE_STORE_NAME).getAll();
        req.onsuccess = () => resolve(Array.isArray(req.result) ? req.result : []);
        req.onerror = () =>
          reject(req.error || new Error("Failed to load exposure history."));
      });
    } finally {
      db.close();
    }
  }

  async function deleteExposureRecord(sessionId) {
    const db = await openExposureDb();
    try {
      await new Promise((resolve, reject) => {
        const tx = db.transaction(EXPOSURE_STORE_NAME, "readwrite");
        tx.objectStore(EXPOSURE_STORE_NAME).delete(sessionId);
        tx.oncomplete = () => resolve();
        tx.onerror = () =>
          reject(tx.error || new Error("Failed to delete exposure record."));
      });
    } finally {
      db.close();
    }
  }

  async function extractExposureJsonFromZip(zipBlob) {
    const buffer = await zipBlob.arrayBuffer();
    const bytes = new Uint8Array(buffer);
    const view = new DataView(buffer);
    const decoder = new TextDecoder("utf-8");

    const minEocdOffset = Math.max(0, bytes.length - 65557);
    let eocdOffset = -1;
    for (let i = bytes.length - 22; i >= minEocdOffset; i -= 1) {
      if (view.getUint32(i, true) === 0x06054b50) {
        eocdOffset = i;
        break;
      }
    }
    if (eocdOffset === -1) {
      throw new Error("ZIP end-of-central-directory header not found.");
    }

    const totalEntries = view.getUint16(eocdOffset + 10, true);
    let offset = view.getUint32(eocdOffset + 16, true);

    for (let i = 0; i < totalEntries; i += 1) {
      if (view.getUint32(offset, true) !== 0x02014b50) {
        throw new Error("Corrupt ZIP central directory entry.");
      }
      const compressionMethod = view.getUint16(offset + 10, true);
      const compressedSize = view.getUint32(offset + 20, true);
      const fileNameLen = view.getUint16(offset + 28, true);
      const extraLen = view.getUint16(offset + 30, true);
      const commentLen = view.getUint16(offset + 32, true);
      const localHeaderOffset = view.getUint32(offset + 42, true);
      const entryName = decoder.decode(
        bytes.subarray(offset + 46, offset + 46 + fileNameLen)
      );

      if (entryName === EXPOSURE_ZIP_ENTRY) {
        if (view.getUint32(localHeaderOffset, true) !== 0x04034b50) {
          throw new Error("Corrupt ZIP local file header.");
        }
        const localNameLen = view.getUint16(localHeaderOffset + 26, true);
        const localExtraLen = view.getUint16(localHeaderOffset + 28, true);
        const dataStart = localHeaderOffset + 30 + localNameLen + localExtraLen;
        const compressedBytes = bytes.subarray(dataStart, dataStart + compressedSize);

        let textPayload;
        if (compressionMethod === 0) {
          textPayload = decoder.decode(compressedBytes);
        } else if (compressionMethod === 8) {
          if (typeof DecompressionStream !== "function") {
            throw new Error(
              "Browser lacks DecompressionStream support for reading ZIP artifacts."
            );
          }
          const decompressedStream = new Blob([compressedBytes])
            .stream()
            .pipeThrough(new DecompressionStream("deflate-raw"));
          textPayload = await new Response(decompressedStream).text();
        } else {
          throw new Error(`Unsupported ZIP compression method: ${compressionMethod}.`);
        }
        return JSON.parse(textPayload);
      }

      offset += 46 + fileNameLen + extraLen + commentLen;
    }

    return null;
  }

  function isValidExposureRecord(candidate) {
    if (!candidate || typeof candidate !== "object" || Array.isArray(candidate)) {
      return false;
    }
    const statusOk =
      candidate.exposure_status === "generated" ||
      candidate.exposure_status === "exposed";
    const formatOk =
      candidate.format === "monologue" || candidate.format === "dialogue";
    return (
      typeof candidate.session_id === "string" &&
      candidate.session_id.trim().length > 0 &&
      typeof candidate.date === "string" &&
      candidate.date.trim().length > 0 &&
      typeof candidate.created_at === "string" &&
      candidate.created_at.trim().length > 0 &&
      typeof candidate.topic === "string" &&
      candidate.topic.trim().length > 0 &&
      typeof candidate.target_level === "string" &&
      candidate.target_level.trim().length > 0 &&
      statusOk &&
      formatOk &&
      Number.isInteger(candidate.speakers_count) &&
      candidate.speakers_count >= 1 &&
      Number.isInteger(candidate.turns_count) &&
      candidate.turns_count >= 1
    );
  }

  function triggerBlobDownload(blob, filename) {
    const objectUrl = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = objectUrl;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    window.setTimeout(() => URL.revokeObjectURL(objectUrl), 1000);
  }

  function extractDownloadFilename(contentDisposition, fallback) {
    if (!contentDisposition) return fallback;
    const match = /filename="([^"]+)"/i.exec(contentDisposition);
    if (match && match[1]) return match[1];
    const unquoted = /filename=([^;\s]+)/i.exec(contentDisposition);
    return unquoted && unquoted[1] ? unquoted[1] : fallback;
  }

  function initStepTabs() {
    const tabs = Array.from(document.querySelectorAll("[data-step-tab]"));
    if (tabs.length === 0) return () => {};

    function activateTab(tabName) {
      for (const tab of tabs) {
        const isSelected = tab.getAttribute("data-step-tab") === tabName;
        tab.classList.toggle("is-active", isSelected);
        tab.setAttribute("aria-selected", isSelected ? "true" : "false");
        const panelId = tab.getAttribute("aria-controls");
        const panel = panelId ? document.getElementById(panelId) : null;
        if (panel) panel.hidden = !isSelected;
      }
    }

    for (const tab of tabs) {
      tab.addEventListener("click", () => {
        const name = tab.getAttribute("data-step-tab");
        if (name) activateTab(name);
      });
    }

    const nextBtn = document.getElementById("go-to-generate-btn");
    if (nextBtn) {
      nextBtn.addEventListener("click", () => {
        activateTab("generate");
        const jsonInput = document.getElementById("payload_json");
        if (jsonInput) jsonInput.focus();
      });
    }

    const backBtn = document.getElementById("back-to-prompt-btn");
    if (backBtn) {
      backBtn.addEventListener("click", () => {
        activateTab("prompt");
        const topicInput = document.getElementById("pb-topic");
        if (topicInput) topicInput.focus();
      });
    }

    return activateTab;
  }

  function initPromptBuilder() {
    const data = readJsonScript("prompt-builder-data");
    if (!data || typeof data.template !== "string") return;

    const topicInput = document.getElementById("pb-topic");
    const levelInput = document.getElementById("pb-target-level");
    const speakersInput = document.getElementById("pb-speakers-count");
    const turnsInput = document.getElementById("pb-turns-count");
    const noticingInput = document.getElementById("pb-noticing-focus");
    const expressiveInput = document.getElementById("pb-expressive-audio");
    const historyInput = document.getElementById("pb-use-exposure-history");
    const extraInput = document.getElementById("pb-extra-instructions");
    const preview = document.getElementById("pb-preview");
    const copyBtn = document.getElementById("pb-copy-btn");

    function assemblePrompt() {
      if (!preview) return;
      const topic =
        (topicInput && topicInput.value.trim()) || "[Enter your target topic]";
      const level = (levelInput && levelInput.value) || "B2";
      const speakersCount = Math.min(
        Math.max(
          Number.parseInt(
            (speakersInput && speakersInput.value) ||
              String(data.default_speakers_count || 2),
            10
          ) || 2,
          1
        ),
        4
      );
      const turnsCount = Math.max(
        1,
        Number.parseInt(
          (turnsInput && turnsInput.value) ||
            String(data.default_turns_count || 8),
          10
        ) || 8
      );
      const noticingFocus =
        (noticingInput && noticingInput.value.trim()) ||
        "Choose a high-value feature for this topic and level.";
      const expressiveAudio = expressiveInput
        ? Boolean(expressiveInput.checked)
        : Boolean(data.default_expressive_audio !== false);
      const audioDirection = expressiveAudio
        ? String(data.audio_direction_enabled || "")
        : String(data.audio_direction_disabled || "");
      const useExposureHistory = historyInput
        ? Boolean(historyInput.checked)
        : Boolean(data.default_use_exposure_history);
      const historyGuidance =
        useExposureHistory && data.history_guidance_enabled
          ? `${String(data.history_guidance_enabled)}\n\n`
          : "";
      const extraInstructions =
        (extraInput && extraInput.value.trim()) || "None.";

      preview.value = replaceAllTokens(data.template, {
        "{{TARGET_TOPIC}}": topic,
        "{{TARGET_LEVEL}}": level,
        "{{SPEAKER_COUNT}}": String(speakersCount),
        "{{TURN_COUNT}}": String(turnsCount),
        "{{NOTICING_FOCUS}}": noticingFocus,
        "{{SPEAKER_SLOTS}}": formatSpeakerSlots(speakersCount),
        "{{AUDIO_DIRECTION}}": audioDirection,
        "{{HISTORY_GUIDANCE}}": historyGuidance,
        "{{EXTRA_INSTRUCTIONS}}": extraInstructions,
      });
    }

    for (const control of [
      topicInput,
      levelInput,
      speakersInput,
      turnsInput,
      noticingInput,
      expressiveInput,
      historyInput,
      extraInput,
    ]) {
      if (!control) continue;
      control.addEventListener("input", assemblePrompt);
      control.addEventListener("change", assemblePrompt);
    }

    if (copyBtn && preview) {
      copyBtn.addEventListener("click", async () => {
        const defaultLabel = "Copy Prompt";
        try {
          await copyTextToClipboard(preview.value);
          copyBtn.textContent = "Copied!";
        } catch (_err) {
          copyBtn.textContent = "Copy failed";
        }
        window.setTimeout(() => {
          copyBtn.textContent = defaultLabel;
        }, 1800);
      });
    }

    assemblePrompt();
  }

  function initBundleGenerator(onRecordSaved) {
    const form = document.getElementById("generate-bundle-form");
    if (!form) return;

    const textarea = document.getElementById("payload_json");
    const feedback = document.getElementById("generate-feedback");
    const submitBtn = document.getElementById("generate-submit-btn");
    const btnLabel = document.getElementById("generate-btn-label");
    const spinner = document.getElementById("generate-spinner");

    function setLoading(isLoading) {
      if (submitBtn) submitBtn.disabled = isLoading;
      if (spinner) spinner.hidden = !isLoading;
      if (btnLabel) {
        btnLabel.textContent = isLoading
          ? "Generating audio & PDFs..."
          : "Generate & Download Bundle (.zip)";
      }
    }

    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (!textarea) return;

      const rawJson = textarea.value.trim();
      if (!rawJson) {
        showFeedback(
          feedback,
          "error",
          "Missing study material JSON",
          "Paste the JSON returned by your AI chatbot before generating the bundle."
        );
        textarea.focus();
        return;
      }

      const formData = new FormData();
      formData.append("payload_json", textarea.value);
      const promptArtifacts = collectPromptArtifacts();
      formData.append(
        "prompt_options_json",
        JSON.stringify(promptArtifacts.options)
      );
      if (promptArtifacts.generatedPrompt.trim()) {
        formData.append("generated_prompt", promptArtifacts.generatedPrompt);
      }

      setLoading(true);
      if (feedback) feedback.hidden = true;

      try {
        const response = await fetch("/api/v1/materials/generate", {
          method: "POST",
          body: formData,
        });

        if (!response.ok) {
          const data = await response.json().catch(() => ({}));
          const items = Array.isArray(data.errors)
            ? data.errors.map((err) =>
                err.field ? `${err.field}: ${err.message}` : err.message
              )
            : [];
          showFeedback(
            feedback,
            "error",
            "Bundle generation failed",
            data.detail || "Check the JSON payload and .env configuration, then try again.",
            items
          );
          return;
        }

        const blob = await response.blob();
        const filename = extractDownloadFilename(
          response.headers.get("Content-Disposition"),
          "study-material.zip"
        );
        triggerBlobDownload(blob, filename);

        let historyNote = "";
        try {
          const exposureRecord = await extractExposureJsonFromZip(blob);
          if (exposureRecord && isValidExposureRecord(exposureRecord)) {
            await saveExposureRecord(exposureRecord);
            if (typeof onRecordSaved === "function") {
              await onRecordSaved();
            }
            historyNote = " Exposure record saved locally in Exposure History.";
          }
        } catch (_historyErr) {
          historyNote =
            " Note: could not auto-save to browser storage; you can import artifacts/exposure.json from the ZIP in the Exposure History tab.";
        }

        showFeedback(
          feedback,
          "success",
          "Bundle ready",
          `Downloaded ${filename} with audio.mp3, 01_dictation_cloze.pdf, 02_full_text_slash_reading.pdf, and preserved workflow assets under artifacts/.${historyNote}`
        );
      } catch (_err) {
        showFeedback(
          feedback,
          "error",
          "Network error",
          "Could not reach the local server. Verify that it is running and try again."
        );
      } finally {
        setLoading(false);
      }
    });
  }

  async function initExposureHistory() {
    const summaryEl = document.getElementById("history-summary");
    const listEl = document.getElementById("history-list");
    const feedbackEl = document.getElementById("history-feedback");
    const searchInput = document.getElementById("history-search");
    const statusFilter = document.getElementById("history-status-filter");
    const levelFilter = document.getElementById("history-level-filter");
    const importBtn = document.getElementById("history-import-btn");
    const importInput = document.getElementById("history-import-input");
    const exportMdBtn = document.getElementById("history-export-md-btn");

    if (!summaryEl || !listEl) return async () => {};

    let allRecords = [];

    function sortRecords(records) {
      return [...records].sort((a, b) => {
        const keyA = `${a.date || ""}|${a.created_at || ""}|${a.session_id || ""}`;
        const keyB = `${b.date || ""}|${b.created_at || ""}|${b.session_id || ""}`;
        return keyB.localeCompare(keyA);
      });
    }

    function countUnique(records, fieldName) {
      const seen = new Set();
      for (const rec of records) {
        const items = Array.isArray(rec[fieldName]) ? rec[fieldName] : [];
        for (const item of items) {
          if (typeof item === "string" && item.trim()) {
            seen.add(item.trim().toLowerCase());
          }
        }
      }
      return seen.size;
    }

    function recordMatchesFilters(rec) {
      const query = searchInput ? searchInput.value.trim().toLowerCase() : "";
      const wantedStatus = statusFilter ? statusFilter.value : "";
      const wantedLevel = levelFilter ? levelFilter.value : "";

      if (wantedStatus && rec.exposure_status !== wantedStatus) return false;
      if (wantedLevel && String(rec.target_level).toUpperCase() !== wantedLevel) {
        return false;
      }
      if (!query) return true;

      const haystack = [
        rec.topic,
        rec.noticing_focus,
        rec.pedagogical_notes,
        ...(Array.isArray(rec.keywords) ? rec.keywords : []),
        ...(Array.isArray(rec.tags) ? rec.tags : []),
        ...(Array.isArray(rec.structures) ? rec.structures : []),
        ...(Array.isArray(rec.vocabulary) ? rec.vocabulary : []),
      ]
        .filter((part) => typeof part === "string" && part.length > 0)
        .join(" ")
        .toLowerCase();

      return haystack.includes(query);
    }

    function renderSummary(records) {
      const exposed = records.filter((r) => r.exposure_status === "exposed").length;
      const generated = records.filter((r) => r.exposure_status === "generated").length;
      const structures = countUnique(records, "structures");
      const vocab = countUnique(records, "vocabulary");

      summaryEl.innerHTML = [
        `<span class="stat-pill"><strong>${records.length}</strong> total</span>`,
        `<span class="stat-pill"><strong>${exposed}</strong> exposed</span>`,
        `<span class="stat-pill"><strong>${generated}</strong> generated</span>`,
        `<span class="stat-pill"><strong>${structures}</strong> structures</span>`,
        `<span class="stat-pill"><strong>${vocab}</strong> vocabulary</span>`,
      ].join("");

      if (exportMdBtn) {
        exportMdBtn.disabled = records.length === 0;
        exportMdBtn.textContent =
          records.length > 0
            ? `Export History (.md) · ${records.length}`
            : "Export History (.md)";
      }
    }

    function formatListRow(label, items) {
      if (!Array.isArray(items) || items.length === 0) return "";
      const joined = items.map((item) => escapeHtml(String(item))).join(", ");
      return `<p class="history-detail-row"><span class="history-detail-label">${escapeHtml(label)}:</span> ${joined}</p>`;
    }

    function renderList() {
      renderSummary(allRecords);
      const filtered = sortRecords(allRecords.filter(recordMatchesFilters));

      if (allRecords.length === 0) {
        listEl.innerHTML =
          '<p class="empty-state field-hint">No exposure records saved yet. Generate a ZIP bundle in Step 2 or import existing <code>exposure.json</code> files.</p>';
        return;
      }
      if (filtered.length === 0) {
        listEl.innerHTML =
          '<p class="empty-state field-hint">No records match the current search or filters.</p>';
        return;
      }

      listEl.innerHTML = filtered
        .map((rec) => {
          const isExposed = rec.exposure_status === "exposed";
          const statusClass = isExposed
            ? "history-status-exposed"
            : "history-status-generated";
          const nextStatusLabel = isExposed ? "Mark as generated" : "Mark as exposed";
          const shortId = escapeHtml(String(rec.session_id).slice(0, 8));
          const notesRow = rec.pedagogical_notes
            ? `<p class="history-detail-row"><span class="history-detail-label">Notes:</span> ${escapeHtml(String(rec.pedagogical_notes))}</p>`
            : "";

          return `
            <article class="history-card" data-session-id="${escapeHtml(String(rec.session_id))}">
              <div class="history-card-header">
                <div>
                  <h3 class="history-card-title">${escapeHtml(String(rec.topic))}</h3>
                  <p class="history-card-meta">${escapeHtml(String(rec.date))} &middot; ${escapeHtml(String(rec.target_level))} &middot; ${escapeHtml(String(rec.format))} (${Number(rec.turns_count)} turns) &middot; <code>${shortId}</code></p>
                </div>
                <div class="history-badges">
                  <span class="history-status ${statusClass}">${escapeHtml(String(rec.exposure_status))}</span>
                </div>
              </div>
              ${formatListRow("Keywords", rec.keywords)}
              ${formatListRow("Tags", rec.tags)}
              ${formatListRow("Structures", rec.structures)}
              ${formatListRow("Vocabulary", rec.vocabulary)}
              ${notesRow}
              <div class="history-card-actions">
                <button type="button" class="btn btn-secondary btn-sm" data-history-action="toggle-status" data-session-id="${escapeHtml(String(rec.session_id))}">${nextStatusLabel}</button>
                <button type="button" class="btn btn-secondary btn-sm" data-history-action="export-json" data-session-id="${escapeHtml(String(rec.session_id))}">Export JSON</button>
                <button type="button" class="btn btn-danger btn-sm" data-history-action="delete" data-session-id="${escapeHtml(String(rec.session_id))}">Delete</button>
              </div>
            </article>
          `;
        })
        .join("");
    }

    async function refresh() {
      try {
        allRecords = await getAllExposureRecords();
        renderList();
      } catch (err) {
        allRecords = [];
        renderList();
        showFeedback(
          feedbackEl,
          "error",
          "Browser storage unavailable",
          err instanceof Error
            ? err.message
            : "Could not read exposure history from IndexedDB."
        );
      }
    }

    for (const control of [searchInput, statusFilter, levelFilter]) {
      if (!control) continue;
      control.addEventListener("input", renderList);
      control.addEventListener("change", renderList);
    }

    listEl.addEventListener("click", async (event) => {
      const btn = event.target.closest("[data-history-action]");
      if (!btn) return;
      const action = btn.getAttribute("data-history-action");
      const sessionId = btn.getAttribute("data-session-id");
      const record = allRecords.find((r) => r.session_id === sessionId);
      if (!record) return;

      if (action === "toggle-status") {
        const nextStatus =
          record.exposure_status === "exposed" ? "generated" : "exposed";
        const updated = { ...record, exposure_status: nextStatus };
        try {
          await saveExposureRecord(updated);
          if (feedbackEl) feedbackEl.hidden = true;
          await refresh();
        } catch (err) {
          showFeedback(
            feedbackEl,
            "error",
            "Could not update status",
            err instanceof Error ? err.message : "Failed to update record."
          );
        }
      } else if (action === "export-json") {
        const shortId = String(record.session_id).slice(0, 8);
        const filename = `${record.date}_${shortId}.json`;
        const blob = new Blob([`${JSON.stringify(record, null, 2)}\n`], {
          type: "application/json",
        });
        triggerBlobDownload(blob, filename);
      } else if (action === "delete") {
        try {
          await deleteExposureRecord(record.session_id);
          if (feedbackEl) feedbackEl.hidden = true;
          await refresh();
        } catch (err) {
          showFeedback(
            feedbackEl,
            "error",
            "Could not delete record",
            err instanceof Error ? err.message : "Failed to delete record."
          );
        }
      }
    });

    if (importBtn && importInput) {
      importBtn.addEventListener("click", () => importInput.click());
      importInput.addEventListener("change", async () => {
        const files = Array.from(importInput.files || []);
        if (files.length === 0) return;

        let importedCount = 0;
        let skippedCount = 0;

        for (const file of files) {
          try {
            const parsed = JSON.parse(await file.text());
            const items = Array.isArray(parsed) ? parsed : [parsed];
            for (const item of items) {
              if (isValidExposureRecord(item)) {
                await saveExposureRecord(item);
                importedCount += 1;
              } else {
                skippedCount += 1;
              }
            }
          } catch (_err) {
            skippedCount += 1;
          }
        }

        importInput.value = "";
        await refresh();

        if (importedCount > 0) {
          showFeedback(
            feedbackEl,
            "success",
            "Import complete",
            `Imported ${importedCount} exposure record(s)${skippedCount > 0 ? ` (${skippedCount} skipped as invalid)` : ""}.`
          );
        } else {
          showFeedback(
            feedbackEl,
            "error",
            "No valid records imported",
            "Select one or more valid exposure.json files exported from bundles or this tab."
          );
        }
      });
    }

    if (exportMdBtn) {
      exportMdBtn.addEventListener("click", async () => {
        if (allRecords.length === 0) return;
        exportMdBtn.disabled = true;
        if (feedbackEl) feedbackEl.hidden = true;

        try {
          const response = await fetch("/api/v1/history/compile", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ records: allRecords }),
          });
          if (!response.ok) {
            const data = await response.json().catch(() => ({}));
            showFeedback(
              feedbackEl,
              "error",
              "Markdown export failed",
              data.detail || "Could not compile stored exposure records."
            );
            return;
          }
          const blob = await response.blob();
          const filename = extractDownloadFilename(
            response.headers.get("Content-Disposition"),
            "exposure_history.md"
          );
          triggerBlobDownload(blob, filename);
          showFeedback(
            feedbackEl,
            "success",
            "History exported",
            `Downloaded ${filename} compiled from ${allRecords.length} exposure record(s). Attach it manually when using the i + 1 history checkbox in Step 1.`
          );
        } catch (_err) {
          showFeedback(
            feedbackEl,
            "error",
            "Network error",
            "Could not reach the local server to compile exposure_history.md."
          );
        } finally {
          exportMdBtn.disabled = allRecords.length === 0;
        }
      });
    }

    await refresh();
    return refresh;
  }

  document.addEventListener("DOMContentLoaded", async () => {
    initStepTabs();
    initPromptBuilder();
    const refreshHistory = await initExposureHistory();
    initBundleGenerator(refreshHistory);
  });
})();
