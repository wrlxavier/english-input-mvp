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

  function initBundleGenerator() {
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
        const objectUrl = URL.createObjectURL(blob);
        const link = document.createElement("a");
        link.href = objectUrl;
        link.download = filename;
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
        window.setTimeout(() => URL.revokeObjectURL(objectUrl), 1000);

        showFeedback(
          feedback,
          "success",
          "Bundle ready",
          `Downloaded ${filename} with audio.mp3, 01_dictation_cloze.pdf, 02_full_text_slash_reading.pdf, and preserved workflow assets under artifacts/.`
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

  document.addEventListener("DOMContentLoaded", () => {
    initStepTabs();
    initPromptBuilder();
    initBundleGenerator();
  });
})();
