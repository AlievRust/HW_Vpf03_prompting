/* global htmx */

document.addEventListener("DOMContentLoaded", () => {
  const templateSelect = document.getElementById("template_id");
  const questionField = document.getElementById("question");
  const catalogData = JSON.parse(document.getElementById("prompt-catalog-data").textContent);
  const answerFormatData = JSON.parse(document.getElementById("answer-format-data").textContent);

  const autoFieldIds = ["role", "context", "format", "test_input"];
  const generateButtons = Array.from(document.querySelectorAll(".generate-field-btn"));

  function getField(id) {
    return document.getElementById(id);
  }

  function getCheckbox(fieldId) {
    return document.querySelector(`input[type="checkbox"][name="include_${fieldId}"]`);
  }

  function setFieldValue(fieldId, value, generated = false) {
    const field = getField(fieldId);
    field.value = value || "";
    field.dataset.generated = generated ? "true" : "false";
    field.dataset.userEdited = "false";
  }

  function markAsEdited(event) {
    const field = event.target;
    field.dataset.userEdited = "true";
    field.dataset.generated = "false";
  }

  function syncGenerateButtonState(fieldId) {
    const button = document.querySelector(`.generate-field-btn[data-field="${fieldId}"]`);
    const checkbox = getCheckbox(fieldId);
    if (!button || !checkbox) {
      return;
    }

    button.disabled = !checkbox.checked;
  }

  function syncAllGenerateButtonStates() {
    generateButtons.forEach((button) => {
      syncGenerateButtonState(button.dataset.field);
    });
  }

  function fillCustomFields(forceAll = false) {
    if (templateSelect.value !== "custom") {
      return;
    }

    const question = questionField.value.trim();
    const preview = question.length > 120 ? `${question.slice(0, 117).trimEnd()}...` : question;
    const defaults = {
      role: "Ты - полезный помощник, который отвечает ясно, структурно и по делу.",
      context: preview
        ? `Пользователь сформулировал собственный вопрос. Вопрос: ${preview}`
        : "Пользователь сформулировал собственный вопрос.",
      format: JSON.stringify(answerFormatData, null, 2),
      test_input: preview ? `Проверочный ввод: ${preview}` : "Собственный запрос пользователя.",
    };

    autoFieldIds.forEach((fieldId) => {
      const field = getField(fieldId);
      const shouldUpdate = forceAll || field.dataset.generated === "true" || !field.value.trim();
      if (shouldUpdate) {
        setFieldValue(fieldId, defaults[fieldId], true);
      }
    });
  }

  function applyTemplate(templateId) {
    if (templateId === "custom") {
      questionField.value = "";
      fillCustomFields(true);
      return;
    }

    const template = catalogData.find((item) => String(item.id) === String(templateId));
    if (!template) {
      return;
    }

    questionField.value = template.question || "";
    setFieldValue("role", template.role, true);
    setFieldValue("context", template.context, true);
    setFieldValue("format", template.format, true);
    setFieldValue("test_input", template.test_input, true);
  }

  function setAllCheckboxes(checked) {
    document.querySelectorAll('input[type="checkbox"][name^="include_"]').forEach((checkbox) => {
      checkbox.checked = checked;
    });
    syncAllGenerateButtonStates();
  }

  function collectFieldPayload(fieldId) {
    const form = templateSelect.closest("form");
    const formData = new FormData(form);
    formData.append("field_name", fieldId);
    return formData;
  }

  async function generateField(fieldId, button) {
    if (button.disabled) {
      return;
    }

    const originalLabel = button.textContent.trim();
    button.disabled = true;
    button.textContent = "Генерация...";

    try {
      const response = await fetch("/generate-field", {
        method: "POST",
        body: collectFieldPayload(fieldId),
      });
      const payload = await response.json();

      if (!response.ok) {
        throw new Error(payload.error || "Не удалось сгенерировать поле.");
      }

      setFieldValue(fieldId, payload.value, true);
      getField(fieldId).focus();
    } catch (error) {
      window.alert(error.message);
    } finally {
      button.textContent = originalLabel;
      syncGenerateButtonState(fieldId);
    }
  }

  function resetPromptBuilder() {
    const form = templateSelect.closest("form");
    form.reset();
    templateSelect.value = "custom";
    getField("role").value = "";
    getField("context").value = "";
    getField("format").value = "";
    getField("test_input").value = "";
    [questionField, ...autoFieldIds.map((fieldId) => getField(fieldId))].forEach((field) => {
      delete field.dataset.generated;
      delete field.dataset.userEdited;
    });
    setAllCheckboxes(true);
    fillCustomFields(true);
    const resultPanel = document.getElementById("result-panel");
    resultPanel.innerHTML =
      '<article class="result-card result-card-empty"><h3>Пока пусто</h3><p>Здесь появится ответ модели после генерации. Можно начать со своего вопроса или выбрать готовый шаблон.</p></article>';
  }

  templateSelect.addEventListener("change", (event) => {
    applyTemplate(event.target.value);
    if (event.target.value === "custom") {
      fillCustomFields(true);
    } else {
      setAllCheckboxes(true);
    }
  });

  questionField.addEventListener("input", () => {
    if (templateSelect.value === "custom") {
      fillCustomFields(false);
    }
  });

  autoFieldIds.forEach((fieldId) => {
    getField(fieldId).addEventListener("input", markAsEdited);
  });

  generateButtons.forEach((button) => {
    button.addEventListener("click", () => {
      generateField(button.dataset.field, button);
    });
  });

  document.querySelectorAll('input[type="checkbox"][name^="include_"]').forEach((checkbox) => {
    checkbox.addEventListener("change", () => {
      const fieldId = checkbox.name.replace("include_", "");
      syncGenerateButtonState(fieldId);
    });
  });

  applyTemplate("custom");
  setAllCheckboxes(true);
  syncAllGenerateButtonStates();

  window.resetPromptBuilder = resetPromptBuilder;
});

