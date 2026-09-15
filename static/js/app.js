/* Small UI helpers */

function fillDemoLogin(username, password, role) {
  const u = document.getElementById("username");
  const p = document.getElementById("password");
  const r = document.getElementById("role");
  if (u) u.value = username;
  if (p) p.value = password;
  if (r) r.value = role;
}

function openLogin() {
  const overlay = document.getElementById("login-overlay");
  if (!overlay) return;
  overlay.classList.add("is-open");
  const user = document.getElementById("username");
  if (user) user.focus();
}

function closeLogin() {
  const overlay = document.getElementById("login-overlay");
  if (overlay) overlay.classList.remove("is-open");
}

document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") closeLogin();
});

/* Calculator */
function calcPress(val) {
  const display = document.getElementById("calc-display");
  if (!display) return;
  if (val === "C") {
    display.value = "";
    return;
  }
  if (val === "=") {
    try {
      // Safe-ish eval for basic arithmetic only
      const expr = display.value.replace(/[^0-9+\-*/().]/g, "");
      // eslint-disable-next-line no-new-func
      display.value = String(Function(`"use strict"; return (${expr})`)());
    } catch {
      display.value = "Error";
    }
    return;
  }
  display.value += val;
}

/* Focus timer */
let timerSeconds = 25 * 60;
let timerInterval = null;

function updateTimerDisplay() {
  const el = document.getElementById("timer-display");
  if (!el) return;
  const m = String(Math.floor(timerSeconds / 60)).padStart(2, "0");
  const s = String(timerSeconds % 60).padStart(2, "0");
  el.textContent = `${m}:${s}`;
}

function startTimer() {
  if (timerInterval) return;
  timerInterval = setInterval(() => {
    if (timerSeconds <= 0) {
      clearInterval(timerInterval);
      timerInterval = null;
      return;
    }
    timerSeconds -= 1;
    updateTimerDisplay();
  }, 1000);
}

function pauseTimer() {
  clearInterval(timerInterval);
  timerInterval = null;
}

function resetTimer() {
  pauseTimer();
  timerSeconds = 25 * 60;
  updateTimerDisplay();
}

document.addEventListener("DOMContentLoaded", () => {
  updateTimerDisplay();
});
