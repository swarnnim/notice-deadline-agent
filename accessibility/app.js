/* AccessDeadline — accessibility layer over the Notice-to-Deadline Agent.
 *
 * Built 17 Dec 2026 during Hack4Service: AcessHack (event-period work).
 * The extraction engine below is a port of the base agent's tested JS demo
 * (github.com/swarnnim/notice-deadline-agent, index.html); everything
 * in this file marked NEW is the accessibility layer added for AcessHack:
 * plain-language summaries, screen-reader announcements, display
 * settings (text size / high contrast / reduced motion), keyboard flow,
 * and WCAG contrast helpers. Runs fully offline in the browser.
 *
 * Pure functions are exported for node tests; DOM wiring only runs when
 * `document` exists.
 */
'use strict';

const MONTHS = { jan: 0, feb: 1, mar: 2, apr: 3, may: 4, jun: 5, jul: 6, aug: 7, sep: 8, oct: 9, nov: 10, dec: 11 };
const DOCS = ["id card", "identity", "aadhaar", "passport", "resume", "cv", "transcript", "certificate", "photo", "photograph", "marksheet", "bonafide", "pan card", "bank", "portfolio", "github", "video", "deck", "presentation", "abstract", "proposal"];
const ELIG = ["student", "diploma", "b.tech", "btech", "bachelor", "undergraduate", "postgraduate", "graduate", "age", "majority", "team of", "solo", "india", "citizen", "college", "university", "enrolled"];
const VERBS = { apply: "Apply / register", register: "Apply / register", submit: "Submit entry", upload: "Upload documents", pay: "Pay fee", fill: "Fill form", attend: "Attend session", verify: "Verify identity/details", download: "Download document" };

/* ---- date helpers (ported from the base agent) ---- */
function sentences(t) {
  return t.split(/(?<=[.!?])\s+|\n+/).map(s => s.trim().replace(/^[-*•\s]+/, "")).filter(s => s.length > 12);
}

function parseDates(t, todayISO) {
  const today = todayISO || new Date().toISOString().slice(0, 10);
  const out = [];
  const push = (y, m, d, raw, idx) => {
    const dt = new Date(Date.UTC(y, m, d));
    if (isNaN(dt)) return;
    const ctx = t.slice(Math.max(0, idx - 90), idx + raw.length + 90);
    out.push({
      date: dt.toISOString().slice(0, 10),
      raw,
      deadline: /(deadline|last date|submit|submission|close|closing|apply by|register by|due|ends?)/i.test(ctx),
      days: Math.round((dt - new Date(today)) / 864e5)
    });
  };
  let m;
  const r1 = /\b(\d{1,2})\s+(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+(\d{4})\b/gi; while (m = r1.exec(t)) push(+m[3], MONTHS[m[2].toLowerCase()], +m[1], m[0], m.index);
  const r2 = /\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+(\d{1,2}),?\s+(\d{4})\b/gi; while (m = r2.exec(t)) push(+m[3], MONTHS[m[1].toLowerCase()], +m[2], m[0], m.index);
  const r3 = /\b(\d{1,2})[/-](\d{1,2})[/-](\d{4})\b/g; while (m = r3.exec(t)) push(+m[3], +m[2] - 1, +m[1], m[0], m.index);
  const r4 = /\b(\d{4})-(\d{1,2})-(\d{1,2})\b/g; while (m = r4.exec(t)) push(+m[1], +m[2] - 1, +m[3], m[0], m.index);
  return out.sort((a, b) => a.date.localeCompare(b.date));
}

/* ---- analysis (ported from the base agent, same behaviour) ---- */
function analyzeNotice(text, profile, todayISO) {
  const prof = (profile || "").toLowerCase();
  const low = text.toLowerCase();
  const ss = sentences(text);
  const dates = parseDates(text, todayISO);
  const fut = dates.filter(d => d.days >= 0);
  const dl = (fut.filter(d => d.deadline).pop() || fut.pop() || null);
  const fees = [...text.matchAll(/(?:₹|rs\.?|inr|\$|usd)\s*([\d,]+(?:\.\d+)?)/gi)].map(x => x[1]);
  const fee = (/\b(free|no fee|no cost)\b/i.test(text) && !fees.some(f => parseFloat(f.replace(/,/g, "")) > 0))
    ? "Free (stated in notice)"
    : (fees.length ? [...new Set(fees)].join(" / ") + " (currency as stated)" : "not stated");
  const elig = ss.filter(s => ELIG.some(k => s.toLowerCase().includes(k))).slice(0, 5);
  const docs = DOCS.filter(k => low.includes(k));
  const acts = [];
  for (const s of ss) {
    for (const v in VERBS) {
      if (new RegExp("\\b" + v + "\\b", "i").test(s)) { acts.push(VERBS[v] + ": " + s.slice(0, 140)); break; }
    }
  }
  const risks = [];
  if (!dates.length) risks.push("No explicit date found — confirm the deadline on the official page before starting work.");
  if (dl && dl.days <= 2 && dl.days >= 0) risks.push("Urgent: primary deadline is in " + dl.days + " day(s). Submit a safe version first, then improve.");
  if (dl && dl.days < 0) risks.push("The stated date has passed — check whether the notice was extended.");
  if (fees.some(f => parseFloat(f.replace(/,/g, "")) > 0)) risks.push("A fee is mentioned. Verify it on the official payment page; never pay via a link in an unsolicited message.");
  if (prof.includes("diploma") && (/b\.tech|btech|bachelor/.test(low)) && !low.includes("diploma")) risks.push("Eligibility risk: notice mentions B.Tech/Bachelor's but not diploma — confirm diploma eligibility with the organizer before investing time.");
  if (!docs.length) risks.push("No required documents were detected — re-check the official form for uploads.");
  const title = (text.split("\n").find(x => x.trim()) || "Untitled notice").slice(0, 110);
  return { title, dl, fee, elig, docs, acts: acts.slice(0, 8), risks, dates };
}

/* ---- NEW (AcessHack): plain-language summary ---- */
function dateInWords(isoDate) {
  const d = new Date(isoDate + "T00:00:00Z");
  return d.toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });
}

function daysInWords(days) {
  if (days === 0) return "today";
  if (days === 1) return "tomorrow";
  if (days > 1) return "in " + days + " days";
  if (days === -1) return "yesterday (this date has passed)";
  return Math.abs(days) + " days ago (this date has passed)";
}

function feeInWords(fee) {
  if (/^free/i.test(fee)) return "nothing — the notice says it is free";
  if (fee === "not stated") return "the notice does not say if there is a fee, so check the official page";
  return fee.replace(" (currency as stated)", "") + " (as stated in the notice)";
}

function firstActionInWords(acts) {
  if (!acts.length) return "read the full notice and check how to apply";
  const step = acts[0].split(": ").slice(1).join(": ") || acts[0];
  return step.charAt(0).toLowerCase() + step.slice(1).replace(/[.!?]+$/, "");
}

function plainSummary(plan) {
  const parts = ["This notice is about " + plan.title + "."];
  if (plan.dl) {
    parts.push("The most important date is " + dateInWords(plan.dl.date) + " — that is " + daysInWords(plan.dl.days) + ".");
  } else {
    parts.push("No date was found in this notice, so check the official page for the date.");
  }
  parts.push("It costs " + feeInWords(plan.fee) + ".");
  parts.push("The first thing to do is to " + firstActionInWords(plan.acts) + ".");
  if (plan.dl && plan.dl.days >= 0 && plan.dl.days <= 2) {
    parts.push("One thing to check: the deadline is " + daysInWords(plan.dl.days) + ", so submit a safe version first, then improve.");
  } else if (plan.risks.length) {
    parts.push("One thing to check: " + plan.risks[0].replace(/^(Urgent|Eligibility risk):\s*/i, ""));
  }
  return parts.join(" ");
}

/* ---- NEW (AcessHack): WCAG contrast ratio ---- */
function luminance(hex) {
  const rgb = [1, 3, 5].map(i => parseInt(hex.substr(i, 2), 16) / 255)
    .map(c => c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4));
  return 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2];
}
function contrastRatio(fg, bg) {
  const l1 = luminance(fg), l2 = luminance(bg);
  const hi = Math.max(l1, l2), lo = Math.min(l1, l2);
  return (hi + 0.05) / (lo + 0.05);
}
/* Palette actually used in styles.css — tests assert the WCAG ratios. */
const PALETTE = {
  default: { text: "#e2e8f0", bg: "#0f172a", muted: "#cbd5e1", mutedBg: "#1e293b", buttonText: "#082f49", buttonBg: "#38bdf8", risk: "#fecaca", riskBg: "#0b1220", link: "#7dd3fc" },
  highContrast: { text: "#ffffff", bg: "#000000", muted: "#ffffff", mutedBg: "#000000", buttonText: "#000000", buttonBg: "#ffff00", risk: "#ffffff", riskBg: "#000000", link: "#ffff00" }
};

/* ---- NEW (AcessHack): display preferences (pure mapping, DOM-free) ---- */
const DEFAULT_PREFS = { textSize: "normal", highContrast: false, reduceMotion: false };
function prefsToAttrs(prefs) {
  return {
    "data-textsize": prefs.textSize || "normal",
    "data-contrast": prefs.highContrast ? "high" : "normal",
    "data-motion": prefs.reduceMotion ? "reduced" : "full"
  };
}
function prefsFromStorage(storage) {
  try {
    const raw = storage.getItem("accessdeadline:prefs");
    if (!raw) return { ...DEFAULT_PREFS };
    const p = JSON.parse(raw);
    return {
      textSize: ["normal", "large", "xlarge"].includes(p.textSize) ? p.textSize : "normal",
      highContrast: !!p.highContrast,
      reduceMotion: !!p.reduceMotion
    };
  } catch (e) { return { ...DEFAULT_PREFS }; }
}
function prefsFromMedia(matchMediaFn) {
  const p = { ...DEFAULT_PREFS };
  if (typeof matchMediaFn === "function") {
    if (matchMediaFn("(prefers-contrast: more)").matches) p.highContrast = true;
    if (matchMediaFn("(prefers-reduced-motion: reduce)").matches) p.reduceMotion = true;
  }
  return p;
}
/* NEW (AcessHack): shareable preview links, e.g. ?run=1&contrast=high&textsize=large.
 * Overrides apply for this visit only and are never saved to storage. */
function prefsFromSearch(search, base) {
  const qs = new URLSearchParams(search);
  const p = { ...base };
  if (["normal", "large", "xlarge"].includes(qs.get("textsize"))) p.textSize = qs.get("textsize");
  if (qs.get("contrast") === "high") p.highContrast = true;
  if (qs.get("contrast") === "normal") p.highContrast = false;
  if (qs.get("motion") === "reduced") p.reduceMotion = true;
  if (qs.get("motion") === "full") p.reduceMotion = false;
  return { prefs: p, run: qs.get("run") === "1" };
}

/* ---- calendar + markdown export (ported from the base agent) ---- */
function toICS(plan) {
  if (!plan.dl) return null;
  const d = plan.dl.date.replace(/-/g, "");
  return "BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//AccessDeadline//EN\r\nBEGIN:VEVENT\r\nUID:" + d + "@access-deadline\r\nDTSTART;VALUE=DATE:" + d + "\r\nSUMMARY:Deadline - " + plan.title.slice(0, 70) + "\r\nBEGIN:VALARM\r\nTRIGGER:-P1D\r\nACTION:DISPLAY\r\nEND:VALARM\r\nEND:VEVENT\r\nEND:VCALENDAR";
}
function toMarkdown(plan) {
  const L = ["# Action plan: " + plan.title, ""];
  L.push("**Plain-language summary:** " + plainSummary(plan), "");
  if (plan.dl) L.push("**Primary deadline:** " + plan.dl.date + " (" + plan.dl.days + " days left)", "");
  L.push("**Fee:** " + plan.fee, "", "## Next actions");
  L.push(...plan.acts.map((a, i) => (i + 1) + ". " + a));
  L.push("", "## Risks & checks");
  L.push(...plan.risks.map(r => "- " + r));
  L.push("", "_Generated offline by AccessDeadline. Always verify dates and fees on the official page._");
  return L.join("\n");
}

if (typeof module !== "undefined" && module.exports) {
  module.exports = { analyzeNotice, parseDates, plainSummary, dateInWords, daysInWords, feeInWords, contrastRatio, luminance, PALETTE, prefsToAttrs, prefsFromStorage, prefsFromMedia, prefsFromSearch, DEFAULT_PREFS, toICS, toMarkdown };
}

/* ---- DOM wiring (browser only) ---- */
if (typeof document !== "undefined") {
  const $ = id => document.getElementById(id);
  const esc = s => s.replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  let prefs = prefsFromStorage(window.localStorage);
  const mediaPrefs = prefsFromMedia(window.matchMedia.bind(window));
  if (!window.localStorage.getItem("accessdeadline:prefs")) prefs = mediaPrefs;
  let lastPlan = null, speaking = false;

  function applyPrefs(persist) {
    const attrs = prefsToAttrs(prefs);
    Object.entries(attrs).forEach(([k, v]) => document.documentElement.setAttribute(k, v));
    document.querySelectorAll('input[name="textsize"]').forEach(r => { r.checked = (r.value === prefs.textSize); });
    $("contrast-toggle").checked = prefs.highContrast;
    $("motion-toggle").checked = prefs.reduceMotion;
    if (persist === false) return;
    try { window.localStorage.setItem("accessdeadline:prefs", JSON.stringify(prefs)); } catch (e) { /* storage unavailable: settings apply for this visit only */ }
  }
  function announce(msg) { $("status").textContent = msg; }

  function render(plan) {
    const summary = plainSummary(plan);
    const badge = plan.dl
      ? "Deadline: " + dateInWords(plan.dl.date) + " (" + daysInWords(plan.dl.days) + ")"
      : "No deadline found";
    $("plan").innerHTML =
      '<p><span class="badge">' + esc(badge) + '</span> <span class="badge">Fee: ' + esc(plan.fee) + '</span></p>'
      + '<h3>Dates found</h3><ul>' + (plan.dates.map(d => '<li>' + d.date + ' — &ldquo;' + esc(d.raw) + '&rdquo;' + (d.deadline ? " (deadline context)" : "") + '</li>').join("") || "<li>none</li>") + '</ul>'
      + '<h3>Who can join</h3><ul>' + (plan.elig.map(s => '<li>' + esc(s) + '</li>').join("") || "<li>none detected</li>") + '</ul>'
      + '<h3>Documents mentioned</h3><ul>' + (plan.docs.map(d => '<li>' + esc(d) + '</li>').join("") || "<li>none detected</li>") + '</ul>'
      + '<h3>Next actions</h3><ol>' + (plan.acts.map(a => '<li>' + esc(a) + '</li>').join("") || "<li>Read the full notice and confirm the submission route</li>") + '</ol>'
      + '<h3>Things to check</h3><ul>' + (plan.risks.map(r => '<li><span class="warn">Warning:</span> ' + esc(r) + '</li>').join("") || "<li>None flagged</li>") + '</ul>';
    $("plain-summary").textContent = summary;
    $("out").hidden = false;
    $("results-heading").focus();
    announce(plan.dl
      ? "Action plan ready. Deadline " + dateInWords(plan.dl.date) + ", " + daysInWords(plan.dl.days) + ". " + (plan.risks.length === 1 ? "1 thing to check." : plan.risks.length + " things to check.")
      : "Action plan ready. No deadline was found in this notice.");
  }

  function runAnalysis() {
    const text = $("notice").value;
    if (!text.trim()) { announce("Paste a notice first, then choose Build my action plan."); $("notice").focus(); return; }
    lastPlan = analyzeNotice(text, $("profile").value);
    render(lastPlan);
  }

  function clearResults() {
    lastPlan = null;
    $("out").hidden = true;
    $("plan").innerHTML = "";
    $("plain-summary").textContent = "";
    announce("Results cleared.");
    $("notice").focus();
  }

  $("run").addEventListener("click", runAnalysis);
  $("clear").addEventListener("click", clearResults);
  $("notice").addEventListener("keydown", e => {
    if ((e.ctrlKey || e.metaKey) && e.key === "Enter") { e.preventDefault(); runAnalysis(); }
  });
  document.addEventListener("keydown", e => {
    if (e.key === "Escape" && !$("out").hidden) { e.preventDefault(); clearResults(); }
  });
  document.querySelectorAll('input[name="textsize"]').forEach(r => r.addEventListener("change", () => { prefs.textSize = r.value; applyPrefs(); }));
  $("contrast-toggle").addEventListener("change", e => { prefs.highContrast = e.target.checked; applyPrefs(); });
  $("motion-toggle").addEventListener("change", e => { prefs.reduceMotion = e.target.checked; applyPrefs(); });
  $("reset-prefs").addEventListener("click", () => { prefs = { ...DEFAULT_PREFS }; applyPrefs(); announce("Display settings reset to defaults."); });

  $("sample-scholarship").addEventListener("click", () => {
    $("notice").value = "Merit Scholarship 2027\nApplications close on 15/01/2027. B.Tech students enrolled in a recognised university can apply.\nApplication fee Rs. 500. Upload your marksheet, bonafide certificate and a recent photograph.\nShortlisted candidates will attend an interview in February 2027.";
    runAnalysis();
  });
  $("sample-hackathon").addEventListener("click", () => {
    $("notice").value = "Hack4Service: AcessHack\nBuild a project that promotes accessibility and inclusion. Submissions close on December 18, 2026 at 5:00 PM EST.\nStudents 13+ worldwide can enter. Registration is free. Submit a public project link, description, 3 screenshots, tech stack and GitHub repository link on Devpost.";
    runAnalysis();
  });
  $("dl").addEventListener("click", () => {
    if (!lastPlan || !lastPlan.dl) { announce("Run the agent on a notice with a date first."); return; }
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([toICS(lastPlan)], { type: "text/calendar" }));
    a.download = "deadline.ics"; a.click();
    announce("Calendar file downloaded.");
  });
  $("cp").addEventListener("click", () => {
    if (!lastPlan) return;
    navigator.clipboard.writeText(toMarkdown(lastPlan)).then(
      () => announce("Plan copied as Markdown."),
      () => announce("Copy did not work in this browser. Select the plan text to copy it by hand."));
  });
  const listenBtn = $("listen");
  if ("speechSynthesis" in window) {
    listenBtn.addEventListener("click", () => {
      if (speaking) { window.speechSynthesis.cancel(); speaking = false; listenBtn.textContent = "Listen to the summary"; listenBtn.setAttribute("aria-pressed", "false"); return; }
      const u = new SpeechSynthesisUtterance($("plain-summary").textContent);
      u.onend = () => { speaking = false; listenBtn.textContent = "Listen to the summary"; listenBtn.setAttribute("aria-pressed", "false"); };
      speaking = true; listenBtn.textContent = "Stop reading"; listenBtn.setAttribute("aria-pressed", "true");
      window.speechSynthesis.speak(u);
    });
  } else {
    listenBtn.hidden = true;
  }

  applyPrefs();
  const preview = prefsFromSearch(window.location.search, prefs);
  if (preview.prefs !== prefs) { prefs = preview.prefs; applyPrefs(false); }
  if (preview.run) runAnalysis();
  if (!$("notice").value.trim()) {
    $("notice").value = "Hack4Service: AcessHack\nBuild a project that promotes accessibility and inclusion. Submissions close on December 18, 2026 at 5:00 PM EST.\nStudents 13+ worldwide can enter. Registration is free. Submit a public project link, description, 3 screenshots, tech stack and GitHub repository link on Devpost.";
  }
}
