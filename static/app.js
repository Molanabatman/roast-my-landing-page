"use strict";

const $ = (id) => document.getElementById(id);

const form = $("auditForm");
const urlInput = $("urlInput");
const submitBtn = $("submitBtn");
const errorBox = $("errorBox");
const loading = $("loading");
const loadingText = $("loadingText");
const results = $("results");

// Show which engine is live (local Ollama vs cloud Groq).
fetch("/api/health")
  .then((r) => r.json())
  .then((d) => { $("engineBadge").textContent = d.engine || "ready"; })
  .catch(() => { $("engineBadge").textContent = "offline"; });

// Example chips fill the input and submit.
document.querySelectorAll(".chip").forEach((chip) => {
  chip.addEventListener("click", () => {
    urlInput.value = chip.dataset.url;
    form.requestSubmit();
  });
});

$("againBtn").addEventListener("click", () => {
  results.hidden = true;
  urlInput.value = "";
  urlInput.focus();
  window.scrollTo({ top: 0, behavior: "smooth" });
});

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  const url = urlInput.value.trim();
  if (!url) return;

  errorBox.hidden = true;
  results.hidden = true;
  loading.hidden = false;
  submitBtn.disabled = true;
  loadingText.textContent = "Fetching the page…";

  // Swap the loading message partway through so the wait feels alive.
  const phase = setTimeout(() => {
    loadingText.textContent = "AI is roasting it…";
  }, 1800);

  try {
    const resp = await fetch("/api/analyze", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url }),
    });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.error || "Something went wrong.");
    render(data);
  } catch (err) {
    errorBox.textContent = err.message;
    errorBox.hidden = false;
  } finally {
    clearTimeout(phase);
    loading.hidden = true;
    submitBtn.disabled = false;
  }
});

function scoreColor(score) {
  if (score >= 75) return getCss("--good");
  if (score >= 45) return getCss("--warning");
  return getCss("--critical");
}
function getCss(varName) {
  return getComputedStyle(document.documentElement).getPropertyValue(varName).trim();
}

function render(data) {
  // Score ring
  const ring = $("ringFg");
  const circumference = 327;
  const offset = circumference - (circumference * data.score) / 100;
  ring.style.stroke = scoreColor(data.score);
  ring.style.strokeDashoffset = circumference; // reset for animation
  $("resultUrl").textContent = data.url;
  $("verdict").textContent = data.verdict;

  // Animate the number counting up.
  animateNumber($("scoreNum"), data.score);
  requestAnimationFrame(() => { ring.style.strokeDashoffset = offset; });

  // Stats
  const s = data.stats || {};
  $("stats").innerHTML = [
    statPill("Words", s.word_count),
    statPill("CTAs found", s.ctas_found),
    statPill("Forms", s.forms),
    statPill("Trust signals", s.trust_signals),
  ].join("");

  // Rewrites
  const rw = data.rewrites || {};
  const rewriteGrid = $("rewriteGrid");
  const rewriteItems = [];
  if (rw.headline) rewriteItems.push(rewriteItem("Headline", rw.headline));
  if (rw.subheadline) rewriteItems.push(rewriteItem("Subheadline", rw.subheadline));
  if (rw.cta) rewriteItems.push(rewriteItem("Primary CTA", rw.cta));
  rewriteGrid.innerHTML = rewriteItems.join("");
  $("rewritesCard").hidden = rewriteItems.length === 0;

  // Quick wins
  const qw = data.quick_wins || [];
  $("quickWins").innerHTML = qw.map((q) => `<li>${escapeHtml(q)}</li>`).join("");
  $("quickWinsCard").hidden = qw.length === 0;

  // Findings
  $("findings").innerHTML = (data.findings || []).map(findingCard).join("");

  results.hidden = false;
  results.scrollIntoView({ behavior: "smooth", block: "start" });
}

function animateNumber(el, target) {
  let current = 0;
  const step = Math.max(1, Math.round(target / 30));
  const tick = () => {
    current = Math.min(target, current + step);
    el.textContent = current;
    if (current < target) requestAnimationFrame(tick);
  };
  tick();
}

function statPill(label, value) {
  return `<span><b>${value ?? 0}</b> ${escapeHtml(label)}</span>`;
}
function rewriteItem(label, value) {
  return `<div class="rewrite-item">
    <div class="label">${escapeHtml(label)}</div>
    <div class="value">${escapeHtml(value)}</div>
  </div>`;
}
function findingCard(f) {
  const sev = ["critical", "warning", "good"].includes(f.severity) ? f.severity : "warning";
  return `<div class="finding ${sev}">
    <div class="finding-top">
      <span class="sev-tag ${sev}">${sev}</span>
      <span class="finding-cat">${escapeHtml(f.category)}</span>
    </div>
    <div class="finding-issue">${escapeHtml(f.issue)}</div>
    ${f.fix ? `<div class="finding-fix"><b>Fix:</b> ${escapeHtml(f.fix)}</div>` : ""}
  </div>`;
}

function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}
