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

  document.addEventListener("DOMContentLoaded", () => {
    initImportForm();
  });
})();
