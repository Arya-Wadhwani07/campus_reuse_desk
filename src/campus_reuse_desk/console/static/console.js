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
    if (target.id !== "timeline-events") return;
    for (const entry of fragment.querySelectorAll("li[id]")) {
      if (document.getElementById(entry.id)) entry.remove();
    }
  });
}
