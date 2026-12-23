"use strict";

// Printable report page: with ?auto=1, open the browser print dialog
// (Save as PDF) shortly after load. The button covers manual reprints.
document.addEventListener("DOMContentLoaded", () => {
  const button = document.getElementById("print-report");
  if (button) {
    button.addEventListener("click", () => window.print());
  }
  if (new URLSearchParams(window.location.search).get("auto") === "1") {
    setTimeout(() => window.print(), 400);
  }
});
