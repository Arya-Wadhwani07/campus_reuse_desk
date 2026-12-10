"use strict";

const equipment = document.querySelector("#equipment-rows");
const addEquipment = document.querySelector("#add-equipment");
const equipmentTemplate = document.querySelector("#equipment-template");

if (equipment && addEquipment && equipmentTemplate) {
  const updateEquipmentControls = () => {
    const rows = equipment.querySelectorAll("[data-equipment]");
    const removeButtons = equipment.querySelectorAll("[data-remove-equipment]");
    addEquipment.disabled = rows.length >= 24;
    removeButtons.forEach((button) => {
      button.disabled = rows.length === 1;
    });
  };

  addEquipment.addEventListener("click", () => {
    if (equipment.children.length >= 24) return;
    const row = equipmentTemplate.content.cloneNode(true);
    const category = row.querySelector("select");
    equipment.append(row);
    updateEquipmentControls();
    category.focus();
  });

  equipment.addEventListener("click", (event) => {
    const button = event.target.closest("[data-remove-equipment]");
    if (!button || equipment.children.length <= 1) return;
    button.closest("[data-equipment]").remove();
    updateEquipmentControls();
    addEquipment.focus();
  });

  updateEquipmentControls();
}

const connection = document.querySelector("#connection-message");

document.body.addEventListener("click", (event) => {
  const link = event.target.closest("a[href^='#evidence-']");
  if (!link) return;
  const evidence = document.getElementById(link.hash.slice(1));
  if (evidence) evidence.open = true;
});

document.body.addEventListener("submit", (event) => {
  const form = event.target;
  if (!form.matches("[data-single-submit]")) return;
  if (form.dataset.submitting) {
    event.preventDefault();
    return;
  }
  form.dataset.submitting = "true";
  setTimeout(() => {
    form.querySelectorAll("button").forEach((button) => { button.disabled = true; });
  }, 0);
});

window.addEventListener("pageshow", (event) => {
  if (!event.persisted) return;
  document.querySelectorAll("[data-single-submit][data-submitting]").forEach((form) => {
    delete form.dataset.submitting;
    form.querySelectorAll("button").forEach((button) => { button.disabled = false; });
  });
});

if (connection) {
  const updateConnection = (event, connected) => {
    const source = event.detail.requestConfig?.elt ?? event.detail.elt;
    if (source?.id !== "timeline-poll") return;
    connection.hidden = connected;
    connection.textContent = connected ? "" : "Updates unavailable. Reconnecting…";
  };

  document.body.addEventListener("htmx:afterRequest", (event) => {
    updateConnection(event, event.detail.successful);
  });

  document.body.addEventListener("htmx:sendError", (event) => {
    updateConnection(event, false);
  });

  document.body.addEventListener("htmx:oobBeforeSwap", (event) => {
    const { target, fragment } = event.detail;
    if (target.dataset.cursor) {
      const incoming = fragment.firstElementChild;
      if (incoming?.dataset.cursor && Number(incoming.dataset.cursor) <= Number(target.dataset.cursor)) {
        event.detail.shouldSwap = false;
        return;
      }
      target.querySelectorAll("details[id][open]").forEach((opened) => {
        const copy = fragment.querySelector(`#${CSS.escape(opened.id)}`);
        if (copy) copy.open = true;
      });
    }
    if (target.id !== "timeline-events") return;
    for (const entry of fragment.querySelectorAll("li[id]")) {
      if (document.getElementById(entry.id)) entry.remove();
    }
  });
}
