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

  function initImportForm() {
    const form = document.getElementById("import-session-form");
    if (!form) return;

    const textarea = document.getElementById("payload_json");
    const audioInput = document.getElementById("audio_file");
    const feedback = document.getElementById("import-feedback");
    const submitBtn = document.getElementById("import-submit-btn");

    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (!textarea) return;

      const rawJson = textarea.value.trim();
      if (!rawJson) {
        showFeedback(
          feedback,
          "error",
          "Missing session JSON",
          "Paste the JSON object before importing."
        );
        textarea.focus();
        return;
      }

      const formData = new FormData();
      formData.append("payload_json", textarea.value);
      if (audioInput && audioInput.files && audioInput.files.length > 0) {
        formData.append("audio_file", audioInput.files[0]);
      }

      if (submitBtn) {
        submitBtn.disabled = true;
        submitBtn.textContent = "Importing...";
      }
      if (feedback) {
        feedback.hidden = true;
      }

      try {
        const response = await fetch("/api/v1/sessions", {
          method: "POST",
          body: formData,
        });
        const data = await response.json().catch(() => ({}));

        if (!response.ok) {
          const items = Array.isArray(data.errors)
            ? data.errors.map((err) =>
                err.field ? `${err.field}: ${err.message}` : err.message
              )
            : [];
          showFeedback(
            feedback,
            "error",
            "Import failed",
            data.detail || "Please check the JSON payload and try again.",
            items
          );
          return;
        }

        const targetUrl = `/study/${encodeURIComponent(data.session_id)}?imported=1`;
        window.location.assign(targetUrl);
      } catch (_err) {
        showFeedback(
          feedback,
          "error",
          "Network error",
          "Could not reach the local server. Verify that it is running and try again."
        );
      } finally {
        if (submitBtn) {
          submitBtn.disabled = false;
          submitBtn.textContent = "Import Session";
        }
      }
    });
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

  function readStudyData() {
    return readJsonScript("study-session-data");
  }

  function replaceAllTokens(template, replacements) {
    let output = template;
    for (const [token, value] of Object.entries(replacements)) {
      output = output.split(token).join(value);
    }
    return output;
  }

  function parseRecentProgressRows(csvText, maxRows = 10) {
    const lines = csvText
      .replace(/\r\n/g, "\n")
      .replace(/\r/g, "\n")
      .split("\n")
      .filter((line) => line.trim() !== "");
    if (lines.length <= 1) {
      return { text: "None yet — first session.", count: 0 };
    }
    const header = lines[0];
    const dataRows = lines.slice(1).slice(-maxRows);
    return { text: [header, ...dataRows].join("\n"), count: dataRows.length };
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

  function initPromptBuilder() {
    const data = readJsonScript("prompt-builder-data");
    if (!data) return;

    const tabs = Array.from(document.querySelectorAll("[data-prompt-tab]"));
    for (const tab of tabs) {
      tab.addEventListener("click", () => {
        for (const other of tabs) {
          const isSelected = other === tab;
          other.classList.toggle("is-active", isSelected);
          other.setAttribute("aria-selected", isSelected ? "true" : "false");
          const panelId = other.getAttribute("aria-controls");
          const panel = panelId ? document.getElementById(panelId) : null;
          if (panel) panel.hidden = !isSelected;
        }
      });
    }

    const wpTopic = document.getElementById("wp-topic");
    const wpLevel = document.getElementById("wp-target-level");
    const wpTurnCount = document.getElementById("wp-turn-count");
    const wpNoticing = document.getElementById("wp-noticing-focus");
    const wpSpeakers = document.getElementById("wp-speaker-slots");
    const wpProgress = document.getElementById("wp-progress-csv");
    const wpPreview = document.getElementById("wp-preview");
    const loadProgressBtn = document.getElementById("load-progress-csv-btn");
    const progressStatus = document.getElementById("progress-load-status");

    function assembleWeeklyPrompt() {
      if (!wpPreview || typeof data.weekly_session !== "string") return;
      const topic =
        (wpTopic && wpTopic.value.trim()) || "[Enter your target topic]";
      const level = (wpLevel && wpLevel.value) || "B2";
      const turnCount = (wpTurnCount && wpTurnCount.value.trim()) || "8";
      const progressRows =
        (wpProgress && wpProgress.value.trim()) || "None yet — first session.";
      const noticingFocus = wpNoticing ? wpNoticing.value.trim() : "";
      const speakerSlots = wpSpeakers ? wpSpeakers.value.trim() : "";

      let prompt = replaceAllTokens(data.weekly_session, {
        "{{TARGET_TOPIC}}": topic,
        "{{TARGET_LEVEL}}": level,
        "{{TURN_COUNT}}": turnCount,
        "{{PROGRESS_CSV_ROWS}}": progressRows,
      });

      const extras = [];
      if (noticingFocus) {
        extras.push(`- requested_noticing_focus: ${noticingFocus}`);
      }
      if (speakerSlots) {
        extras.push(`- speaker_slots: ${speakerSlots}`);
      }
      if (extras.length > 0) {
        const marker = "### Adaptation Rules";
        const idx = prompt.indexOf(marker);
        const block = `${extras.join("\n")}\n\n`;
        prompt =
          idx !== -1
            ? `${prompt.slice(0, idx)}${block}${prompt.slice(idx)}`
            : `${prompt}\n\n${extras.join("\n")}`;
      }

      wpPreview.value = prompt;
    }

    const apLevel = document.getElementById("ap-target-level");
    const apTopic = document.getElementById("ap-context-topic");
    const apChunks = document.getElementById("ap-target-chunks");
    const apPreview = document.getElementById("ap-preview");

    function assembleAnkiPrompt() {
      if (!apPreview || typeof data.anki_cards !== "string") return;
      const level = (apLevel && apLevel.value) || "B2";
      const topic =
        (apTopic && apTopic.value.trim()) || "Everyday professional English";
      const chunks =
        (apChunks && apChunks.value.trim()) || "[List your target chunks]";

      apPreview.value = replaceAllTokens(data.anki_cards, {
        "{{TARGET_LEVEL}}": level,
        "{{CONTEXT_TOPIC}}": topic,
        "{{TARGET_CHUNKS}}": chunks,
      });
    }

    for (const el of [
      wpTopic,
      wpLevel,
      wpTurnCount,
      wpNoticing,
      wpSpeakers,
      wpProgress,
    ]) {
      if (el) {
        el.addEventListener("input", assembleWeeklyPrompt);
        el.addEventListener("change", assembleWeeklyPrompt);
      }
    }

    for (const el of [apLevel, apTopic, apChunks]) {
      if (el) {
        el.addEventListener("input", assembleAnkiPrompt);
        el.addEventListener("change", assembleAnkiPrompt);
      }
    }

    if (loadProgressBtn && wpProgress) {
      loadProgressBtn.addEventListener("click", async () => {
        loadProgressBtn.disabled = true;
        if (progressStatus) progressStatus.textContent = "Loading progress.csv...";
        try {
          const response = await fetch("/api/v1/export/progress.csv");
          if (!response.ok) {
            throw new Error(`HTTP ${response.status}`);
          }
          const csvText = await response.text();
          const parsed = parseRecentProgressRows(csvText, 10);
          wpProgress.value = parsed.text;
          assembleWeeklyPrompt();
          if (progressStatus) {
            progressStatus.textContent =
              parsed.count > 0
                ? `Loaded header + last ${parsed.count} row(s) from progress.csv.`
                : "No logged rows yet — populated first-session default.";
          }
        } catch (_err) {
          if (progressStatus) {
            progressStatus.textContent =
              "Could not load progress.csv. Verify the local server is running.";
          }
        } finally {
          loadProgressBtn.disabled = false;
        }
      });
    }

    const copyButtons = document.querySelectorAll("[data-copy-target]");
    for (const btn of copyButtons) {
      btn.addEventListener("click", async () => {
        const targetId = btn.getAttribute("data-copy-target");
        const target = targetId ? document.getElementById(targetId) : null;
        if (!target) return;
        const originalLabel = btn.getAttribute("data-original-label") || btn.textContent;
        btn.setAttribute("data-original-label", originalLabel);
        try {
          const ok = await copyTextToClipboard(target.value);
          btn.textContent = ok ? "Copied!" : "Copy failed";
        } catch (_err) {
          btn.textContent = "Copy failed";
        }
        window.setTimeout(() => {
          btn.textContent = originalLabel;
        }, 1800);
      });
    }

    assembleWeeklyPrompt();
    assembleAnkiPrompt();
  }

  function formatTime(seconds) {
    if (!Number.isFinite(seconds) || seconds < 0) return "0:00";
    const total = Math.floor(seconds);
    const mins = Math.floor(total / 60);
    const secs = total % 60;
    return `${mins}:${String(secs).padStart(2, "0")}`;
  }

  function normalizeText(value) {
    return (value || "")
      .toLowerCase()
      .replace(/^[^\p{L}\p{N}]+|[^\p{L}\p{N}]+$/gu, "")
      .replace(/\s+/g, " ")
      .trim();
  }

  function tokenize(text) {
    return (text || "").trim().split(/\s+/).filter(Boolean);
  }

  function diffWords(actualText, expectedText) {
    const actual = tokenize(actualText);
    const expected = tokenize(expectedText);
    const m = actual.length;
    const n = expected.length;

    const dp = Array.from({ length: m + 1 }, () => new Array(n + 1).fill(0));
    for (let i = m - 1; i >= 0; i -= 1) {
      for (let j = n - 1; j >= 0; j -= 1) {
        if (normalizeText(actual[i]) === normalizeText(expected[j])) {
          dp[i][j] = dp[i + 1][j + 1] + 1;
        } else {
          dp[i][j] = Math.max(dp[i + 1][j], dp[i][j + 1]);
        }
      }
    }

    const ops = [];
    let i = 0;
    let j = 0;
    while (i < m && j < n) {
      if (normalizeText(actual[i]) === normalizeText(expected[j])) {
        ops.push({ kind: "eq", word: expected[j] });
        i += 1;
        j += 1;
      } else if (dp[i + 1][j] >= dp[i][j + 1]) {
        ops.push({ kind: "wrong", word: actual[i] });
        i += 1;
      } else {
        ops.push({ kind: "missing", word: expected[j] });
        j += 1;
      }
    }
    while (i < m) {
      ops.push({ kind: "wrong", word: actual[i] });
      i += 1;
    }
    while (j < n) {
      ops.push({ kind: "missing", word: expected[j] });
      j += 1;
    }
    return ops;
  }

  function isEditableElement(target) {
    if (!(target instanceof Element)) return false;
    const tag = target.tagName;
    return (
      tag === "INPUT" ||
      tag === "TEXTAREA" ||
      tag === "SELECT" ||
      Boolean(target.closest("[contenteditable='true']"))
    );
  }

  function initAudioPlayer() {
    const audio = document.getElementById("session-audio");
    if (!audio) return;

    const playBtn = document.getElementById("audio-play-btn");
    const rewindBtn = document.getElementById("audio-rewind-btn");
    const forwardBtn = document.getElementById("audio-forward-btn");
    const seekInput = document.getElementById("audio-seek");
    const currentTimeEl = document.getElementById("audio-current-time");
    const durationEl = document.getElementById("audio-duration");
    const speedSelect = document.getElementById("playback-speed");

    function updatePlayLabel() {
      if (!playBtn) return;
      const isPaused = audio.paused;
      playBtn.textContent = isPaused ? "Play" : "Pause";
      playBtn.setAttribute("aria-label", isPaused ? "Play audio" : "Pause audio");
    }

    function togglePlayback() {
      if (audio.paused) {
        audio.play().catch(() => {});
      } else {
        audio.pause();
      }
    }

    function seekBy(deltaSeconds) {
      const limit = Number.isFinite(audio.duration) ? audio.duration : Infinity;
      audio.currentTime = Math.max(0, Math.min(limit, audio.currentTime + deltaSeconds));
    }

    if (playBtn) {
      playBtn.addEventListener("click", togglePlayback);
    }
    if (rewindBtn) {
      rewindBtn.addEventListener("click", () => seekBy(-3));
    }
    if (forwardBtn) {
      forwardBtn.addEventListener("click", () => seekBy(3));
    }
    if (speedSelect) {
      speedSelect.addEventListener("change", () => {
        const rate = Number(speedSelect.value);
        if (Number.isFinite(rate) && rate > 0) {
          audio.playbackRate = rate;
        }
      });
    }
    if (seekInput) {
      seekInput.addEventListener("input", () => {
        if (!Number.isFinite(audio.duration) || audio.duration <= 0) return;
        const pct = Number(seekInput.value) / 100;
        audio.currentTime = pct * audio.duration;
      });
    }

    audio.addEventListener("play", updatePlayLabel);
    audio.addEventListener("pause", updatePlayLabel);
    audio.addEventListener("ended", updatePlayLabel);
    audio.addEventListener("loadedmetadata", () => {
      if (durationEl) {
        durationEl.textContent = formatTime(audio.duration);
      }
    });
    audio.addEventListener("timeupdate", () => {
      if (currentTimeEl) {
        currentTimeEl.textContent = formatTime(audio.currentTime);
      }
      if (seekInput && Number.isFinite(audio.duration) && audio.duration > 0) {
        seekInput.value = String((audio.currentTime / audio.duration) * 100);
      }
    });

    document.addEventListener("keydown", (event) => {
      if (event.ctrlKey || event.metaKey || event.altKey) return;
      if (
        document.querySelector("dialog[open]") ||
        (event.target instanceof Element && event.target.closest("dialog"))
      ) {
        return;
      }
      if (isEditableElement(event.target)) return;

      if (event.code === "Space" || event.key === " ") {
        if (
          event.target instanceof Element &&
          event.target.closest("button, a, [role='tab']")
        ) {
          return;
        }
        event.preventDefault();
        togglePlayback();
      } else if (event.key === "ArrowLeft") {
        event.preventDefault();
        seekBy(-3);
      } else if (event.key === "ArrowRight") {
        event.preventDefault();
        seekBy(3);
      }
    });
  }

  function initStepTabs() {
    const tabs = Array.from(document.querySelectorAll(".step-tab[role='tab']"));
    if (tabs.length === 0) return;

    function activateTab(activeTab) {
      for (const tab of tabs) {
        const isSelected = tab === activeTab;
        tab.classList.toggle("is-active", isSelected);
        tab.setAttribute("aria-selected", isSelected ? "true" : "false");
        tab.setAttribute("tabindex", isSelected ? "0" : "-1");

        const panelId = tab.getAttribute("aria-controls");
        const panel = panelId ? document.getElementById(panelId) : null;
        if (panel) {
          panel.hidden = !isSelected;
        }
      }
    }

    for (const tab of tabs) {
      tab.addEventListener("click", () => activateTab(tab));
    }
  }

  function buildEvaluationPrompt(studyData, evaluation) {
    const lines = [
      "You are an expert English coach evaluating a learner's active-study session.",
      "Analyze the dictation cloze results (answer key + learner answers) below and generate concise, ready-to-paste entries for the **Finish & Log Session (Close the Loop)** form in `english-input-mvp`.",
      "",
      "### Session Metadata",
      `- topic: ${studyData.topic || "N/A"}`,
      `- target_level: ${studyData.target_level || "N/A"}`,
      `- noticing_focus: ${studyData.noticing_focus || "N/A"}`,
      `- wcf_focus: ${studyData.wcf_focus || "N/A"}`,
      "",
      `### Dictation Cloze Results (${evaluation.correctBlanks} / ${evaluation.totalBlanks} matched — ${evaluation.accuracyPct}%)`,
    ];

    for (const turnResult of evaluation.turns) {
      lines.push("");
      lines.push(
        `#### Turn #${turnResult.order} — ${turnResult.speaker} (${turnResult.tone_emotion})`
      );
      lines.push(`Exact transcript: ${turnResult.text}`);
      if (turnResult.blanks.length === 0) {
        lines.push("- No cloze blanks in this turn.");
      } else {
        for (const blank of turnResult.blanks) {
          const shownAnswer = blank.typed === "" ? "(empty)" : `"${blank.typed}"`;
          const statusLabel =
            blank.status === "correct"
              ? "CORRECT"
              : blank.status === "empty"
                ? "EMPTY"
                : "INCORRECT";
          lines.push(
            `- Blank ${blank.index + 1}: learner=${shownAnswer} | expected="${blank.expected}" [${statusLabel}]`
          );
        }
      }
    }

    const recallEl = document.getElementById("recall-textarea");
    const recallText = recallEl ? recallEl.value.trim() : "";
    if (recallText) {
      lines.push("");
      lines.push("### Learner Free Recall Note (notes.md)");
      lines.push(recallText);
    }

    lines.push("");
    lines.push("### Task");
    lines.push(
      "Return ONLY the suggested values for each field below so the learner can copy and paste them directly into the **Finish & Log Session** form (keep each field concise, plain text, no Markdown fences):"
    );
    lines.push(
      "- **Shadowing %**: Suggested baseline number (0–100) based on diagnostic score, plus a brief note reminding the learner to adjust after Step 5 if needed."
    );
    lines.push(
      "- **Structures seen**: Comma-separated key collocations, phrasal verbs, discourse markers, or grammar patterns from the session/blanks."
    );
    lines.push(
      "- **Listening gaps**: Specific connected-speech features, weak forms, linking, or missed chunks inferred from the INCORRECT/EMPTY blanks."
    );
    lines.push(
      "- **Recurring speaking errors**: Likely pronunciation, rhythm, stress, or connected-speech trouble spots to watch for based on the missed chunks (mark clearly as predicted/to confirm if no audio recording was evaluated)."
    );
    lines.push(
      "- **Recurring writing errors**: Spelling, grammar, article, preposition, or word-choice issues observed in the learner's typed answers (and free recall note, if included)."
    );
    lines.push(
      "- **Session notes**: 1–2 concise, actionable takeaways to guide the next session (mentioning what to re-expose next time)."
    );

    return lines.join("\n");
  }

  function initClozeWorkspace(studyData) {
    if (!studyData || !Array.isArray(studyData.turns)) return;
    const checkBtn = document.getElementById("cloze-check-btn");
    const resetBtn = document.getElementById("cloze-reset-btn");
    const copyEvalBtn = document.getElementById("cloze-copy-eval-btn");
    const summaryEl = document.getElementById("cloze-summary");
    if (!checkBtn || !resetBtn) return;

    const clozePattern = /\{\{c\d+::(.*?)(?:::(.*?))?\}\}/gs;
    let lastEvaluation = null;

    function checkAnswers() {
      let totalBlanks = 0;
      let correctBlanks = 0;
      const turnEvaluations = [];

      for (const turn of studyData.turns) {
        const inputs = Array.from(
          document.querySelectorAll(
            `.cloze-input[data-turn-order="${turn.order}"]`
          )
        );
        const userValues = [];
        const blankEvaluations = [];

        inputs.forEach((input, idx) => {
          const expected = (turn.answers && turn.answers[idx]) || "";
          const typed = input.value.trim();
          const isCorrect =
            normalizeText(typed) !== "" &&
            normalizeText(typed) === normalizeText(expected);

          input.classList.toggle("is-correct", isCorrect);
          input.classList.toggle("is-incorrect", !isCorrect);
          totalBlanks += 1;
          if (isCorrect) correctBlanks += 1;
          userValues.push(typed);
          blankEvaluations.push({
            index: idx,
            typed,
            expected,
            status: isCorrect ? "correct" : typed === "" ? "empty" : "incorrect",
          });
        });

        turnEvaluations.push({
          order: turn.order,
          speaker: turn.speaker,
          tone_emotion: turn.tone_emotion,
          text: turn.text || "",
          blanks: blankEvaluations,
        });

        let blankIdx = 0;
        const reconstructed = (turn.cloze_text || "").replace(
          clozePattern,
          () => {
            const val = userValues[blankIdx] || "";
            blankIdx += 1;
            return val || "[blank]";
          }
        );

        const diffEl = document.getElementById(`cloze-diff-${turn.order}`);
        if (diffEl) {
          const ops = diffWords(reconstructed, turn.text || "");
          const diffHtml = ops
            .map((op) => {
              const cls =
                op.kind === "eq"
                  ? "diff-eq"
                  : op.kind === "missing"
                    ? "diff-missing"
                    : "diff-wrong";
              return `<span class="${cls}">${escapeHtml(op.word)}</span>`;
            })
            .join(" ");

          diffEl.hidden = false;
          diffEl.innerHTML =
            '<p class="diff-label">Word-level diff</p>' +
            `<p class="diff-line">${diffHtml}</p>` +
            `<p class="diff-exact"><strong>Exact:</strong> ${escapeHtml(turn.text || "")}</p>`;
        }
      }

      const accuracyPct =
        totalBlanks > 0 ? Math.round((correctBlanks / totalBlanks) * 100) : 100;
      lastEvaluation = {
        totalBlanks,
        correctBlanks,
        accuracyPct,
        turns: turnEvaluations,
      };
      if (copyEvalBtn) {
        copyEvalBtn.hidden = false;
      }

      if (summaryEl) {
        const kind =
          totalBlanks > 0 && correctBlanks === totalBlanks
            ? "success"
            : "error";
        const detail =
          totalBlanks > 0
            ? `${correctBlanks} / ${totalBlanks} blanks matched. Green words are missing or expected; red struck words differ from the transcript.`
            : "Exact transcript revealed below for comparison.";
        showFeedback(
          summaryEl,
          totalBlanks > 0 ? kind : "success",
          totalBlanks > 0 ? "Answers checked" : "Transcript revealed",
          detail
        );
      }
    }

    function resetAnswers() {
      const inputs = document.querySelectorAll(".cloze-input");
      for (const input of inputs) {
        input.value = "";
        input.classList.remove("is-correct", "is-incorrect");
      }
      const diffs = document.querySelectorAll(".cloze-diff");
      for (const diff of diffs) {
        diff.hidden = true;
        diff.innerHTML = "";
      }
      if (summaryEl) {
        summaryEl.hidden = true;
        summaryEl.innerHTML = "";
      }
      lastEvaluation = null;
      if (copyEvalBtn) {
        copyEvalBtn.hidden = true;
      }
    }

    checkBtn.addEventListener("click", checkAnswers);
    resetBtn.addEventListener("click", resetAnswers);
    if (copyEvalBtn) {
      copyEvalBtn.addEventListener("click", async () => {
        if (!lastEvaluation) return;
        const originalLabel =
          copyEvalBtn.getAttribute("data-original-label") || copyEvalBtn.textContent;
        copyEvalBtn.setAttribute("data-original-label", originalLabel);
        const promptText = buildEvaluationPrompt(studyData, lastEvaluation);
        try {
          const ok = await copyTextToClipboard(promptText);
          copyEvalBtn.textContent = ok ? "Copied!" : "Copy failed";
        } catch (_err) {
          copyEvalBtn.textContent = "Copy failed";
        }
        window.setTimeout(() => {
          copyEvalBtn.textContent = originalLabel;
        }, 1800);
      });
    }
  }

  function initWorkspaceModes() {
    const modeTabs = Array.from(
      document.querySelectorAll(".mode-tab[role='tab']")
    );
    if (modeTabs.length === 0) return;

    function switchMode(targetId) {
      for (const tab of modeTabs) {
        const isSelected = tab.getAttribute("data-mode-target") === targetId;
        tab.classList.toggle("is-active", isSelected);
        tab.setAttribute("aria-selected", isSelected ? "true" : "false");

        const panelId = tab.getAttribute("aria-controls");
        const panel = panelId ? document.getElementById(panelId) : null;
        if (panel) {
          panel.hidden = !isSelected;
        }
      }
    }

    for (const tab of modeTabs) {
      tab.addEventListener("click", () => {
        const targetId = tab.getAttribute("data-mode-target");
        if (targetId) switchMode(targetId);
      });
    }

    const switchButtons = document.querySelectorAll("[data-switch-mode]");
    for (const btn of switchButtons) {
      btn.addEventListener("click", () => {
        const targetId = btn.getAttribute("data-switch-mode");
        if (targetId) {
          switchMode(targetId);
          const targetEl = document.getElementById(targetId);
          if (targetEl) {
            targetEl.scrollIntoView({ behavior: "smooth", block: "start" });
          }
        }
      });
    }
  }

  function initFreeRecall(studyData) {
    if (!studyData || !studyData.session_id) return;

    const layout = document.getElementById("recall-layout");
    const startBtn = document.getElementById("recall-start-btn");
    const saveBtn = document.getElementById("recall-save-btn");
    const editBtn = document.getElementById("recall-edit-btn");
    const originalWrap = document.querySelector(".recall-original-wrap");
    const originalList = document.getElementById("recall-original-list");
    const overlay = document.getElementById("recall-hidden-overlay");
    const editorPane = document.getElementById("recall-editor-pane");
    const textarea = document.getElementById("recall-textarea");
    const feedback = document.getElementById("recall-feedback");

    if (!layout || !startBtn || !saveBtn || !editBtn || !editorPane || !textarea) {
      return;
    }

    function setRecallMode(mode) {
      layout.setAttribute("data-recall-mode", mode);

      const isRecall = mode === "recall";
      const isCompare = mode === "compare";

      if (originalWrap) {
        originalWrap.classList.toggle("is-blurred", isRecall);
      }
      if (originalList) {
        originalList.setAttribute("aria-hidden", isRecall ? "true" : "false");
      }
      if (overlay) {
        overlay.hidden = !isRecall;
      }

      editorPane.hidden = mode === "reading";
      startBtn.hidden = isRecall || isCompare;
      saveBtn.hidden = !isRecall;
      editBtn.hidden = !isCompare;
    }

    startBtn.addEventListener("click", () => {
      setRecallMode("recall");
      if (feedback) feedback.hidden = true;
      textarea.focus();
    });

    editBtn.addEventListener("click", () => {
      setRecallMode("recall");
      textarea.focus();
    });

    saveBtn.addEventListener("click", async () => {
      saveBtn.disabled = true;
      saveBtn.textContent = "Saving...";
      if (feedback) feedback.hidden = true;

      try {
        const endpoint = `/api/v1/sessions/${encodeURIComponent(studyData.session_id)}/recall`;
        const response = await fetch(endpoint, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ content: textarea.value }),
        });
        const data = await response.json().catch(() => ({}));

        if (!response.ok) {
          showFeedback(
            feedback,
            "error",
            "Could not save recall note",
            data.detail || "Please try again."
          );
          return;
        }

        setRecallMode("compare");
        showFeedback(
          feedback,
          "success",
          "Recall note saved to notes.md",
          "Compare your recall alongside the original text below."
        );
      } catch (_err) {
        showFeedback(
          feedback,
          "error",
          "Network error",
          "Could not reach the local server while saving notes.md."
        );
      } finally {
        saveBtn.disabled = false;
        saveBtn.textContent = "Save & Compare";
      }
    });
  }

  function initProgressLogForm(studyData) {
    if (!studyData || !studyData.session_id) return;
    const form = document.getElementById("progress-log-form");
    if (!form) return;

    const scoreInput = document.getElementById("log-shadowing-pct");
    const submitBtn = document.getElementById("log-submit-btn");
    const feedback = document.getElementById("log-feedback");

    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (!scoreInput) return;

      const rawScore = scoreInput.value.trim();
      const score = Number(rawScore);
      if (rawScore === "" || !Number.isFinite(score) || score < 0 || score > 100) {
        showFeedback(
          feedback,
          "error",
          "Invalid shadowing percentage",
          "Enter a number between 0 and 100."
        );
        scoreInput.focus();
        return;
      }

      const payload = {
        shadowing_pct: score,
        structures_seen: form.structures_seen ? form.structures_seen.value.trim() : "",
        listening_gaps: form.listening_gaps ? form.listening_gaps.value.trim() : "",
        speaking_errors: form.speaking_errors ? form.speaking_errors.value.trim() : "",
        writing_errors: form.writing_errors ? form.writing_errors.value.trim() : "",
        notes: form.notes ? form.notes.value.trim() : "",
      };

      if (submitBtn) {
        submitBtn.disabled = true;
        submitBtn.textContent = "Saving...";
      }
      if (feedback) feedback.hidden = true;

      try {
        const endpoint = `/api/v1/sessions/${encodeURIComponent(studyData.session_id)}/log`;
        const response = await fetch(endpoint, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        const data = await response.json().catch(() => ({}));

        if (!response.ok) {
          showFeedback(
            feedback,
            "error",
            "Could not log progress",
            data.detail || "Check the form fields and try again."
          );
          return;
        }

        if (feedback) {
          feedback.hidden = false;
          feedback.className = "feedback feedback-success";
          feedback.innerHTML =
            '<p class="feedback-title">Session logged to progress.csv</p>' +
            `<p class="feedback-detail">${escapeHtml(data.date || "")} · Shadowing: ${escapeHtml(String(data.shadowing_pct))}% · <a href="/api/v1/export/progress.csv">Download progress.csv</a></p>`;
        }
        form.reset();
      } catch (_err) {
        showFeedback(
          feedback,
          "error",
          "Network error",
          "Could not reach the local server while saving progress.csv."
        );
      } finally {
        if (submitBtn) {
          submitBtn.disabled = false;
          submitBtn.textContent = "Save Progress Log";
        }
      }
    });
  }

  function initStudyGuide() {
    const dialog = document.getElementById("study-guide-dialog");
    if (!dialog) return;

    const closeBtn = document.getElementById("study-guide-close-btn");
    const triggers = document.querySelectorAll("[data-help-topic]");
    const jumpButtons = document.querySelectorAll("[data-guide-jump]");
    const sections = Array.from(dialog.querySelectorAll("[data-guide-section]"));

    function focusSection(topic) {
      let targetSection = null;
      for (const section of sections) {
        const isMatch = section.getAttribute("data-guide-section") === topic;
        section.classList.toggle("is-highlighted", isMatch);
        if (isMatch) targetSection = section;
      }
      for (const btn of jumpButtons) {
        const isMatch = btn.getAttribute("data-guide-jump") === topic;
        btn.classList.toggle("is-active", isMatch);
      }
      if (targetSection) {
        targetSection.scrollIntoView({ block: "start", behavior: "auto" });
      }
    }

    function openGuide(topic) {
      const resolvedTopic = topic || "overview";
      if (!dialog.open && typeof dialog.showModal === "function") {
        dialog.showModal();
      } else {
        dialog.setAttribute("open", "");
      }
      focusSection(resolvedTopic);
    }

    function closeGuide() {
      if (dialog.open && typeof dialog.close === "function") {
        dialog.close();
      } else {
        dialog.removeAttribute("open");
      }
    }

    for (const trigger of triggers) {
      trigger.addEventListener("click", () => {
        openGuide(trigger.getAttribute("data-help-topic"));
      });
    }

    for (const btn of jumpButtons) {
      btn.addEventListener("click", () => {
        focusSection(btn.getAttribute("data-guide-jump"));
      });
    }

    if (closeBtn) {
      closeBtn.addEventListener("click", closeGuide);
    }

    dialog.addEventListener("click", (event) => {
      if (event.target === dialog) {
        closeGuide();
      }
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    initImportForm();
    initPromptBuilder();
    initStudyGuide();
    const studyData = readStudyData();
    if (studyData) {
      initWorkspaceModes();
      initAudioPlayer();
      initStepTabs();
      initClozeWorkspace(studyData);
      initFreeRecall(studyData);
      initProgressLogForm(studyData);
    }
  });
})();
