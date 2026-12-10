"use strict";

const form = document.querySelector("#sign-in-form");
const grantInput = document.querySelector("#access-grant");
const feedback = document.querySelector("#sign-in-error");
const button = form.querySelector("button");

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (button.disabled) return;
  button.disabled = true;
  feedback.hidden = true;
  try {
    const response = await fetch("/api/v1/session", {
      method: "POST",
      headers: { Authorization: "Bearer " + grantInput.value.trim() },
      credentials: "same-origin",
      redirect: "error"
    });
    grantInput.value = "";
    if (!response.ok) {
      feedback.textContent = response.status === 401
        ? "This grant is invalid or expired."
        : "Sign-in is temporarily unavailable.";
      feedback.hidden = false;
      return;
    }
    window.location.replace("/console/cases");
  } catch {
    grantInput.value = "";
    feedback.textContent = "Could not reach the application. Try again.";
    feedback.hidden = false;
  } finally {
    button.disabled = false;
  }
});
