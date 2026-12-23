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

  function readStudyData() {
    const el = document.getElementById("study-session-data");
    if (!el) return null;
    try {
      return JSON.parse(el.textContent || "null");
    } catch (_err) {
      return null;
    }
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

  function initClozeWorkspace(studyData) {
    if (!studyData || !Array.isArray(studyData.turns)) return;
    const checkBtn = document.getElementById("cloze-check-btn");
    const resetBtn = document.getElementById("cloze-reset-btn");
    const summaryEl = document.getElementById("cloze-summary");
    if (!checkBtn || !resetBtn) return;

    const clozePattern = /\{\{c\d+::(.*?)(?:::(.*?))?\}\}/gs;

    function checkAnswers() {
      let totalBlanks = 0;
      let correctBlanks = 0;

      for (const turn of studyData.turns) {
        const inputs = Array.from(
          document.querySelectorAll(
            `.cloze-input[data-turn-order="${turn.order}"]`
          )
        );
        const userValues = [];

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
    }

    checkBtn.addEventListener("click", checkAnswers);
    resetBtn.addEventListener("click", resetAnswers);
  }

  document.addEventListener("DOMContentLoaded", () => {
    initImportForm();
    const studyData = readStudyData();
    if (studyData) {
      initAudioPlayer();
      initStepTabs();
      initClozeWorkspace(studyData);
    }
  });
})();
