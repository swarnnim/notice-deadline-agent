/* AccessDeadline tests — run with: node --test accessibility/tests/test_access.js
 * Covers the extraction engine port, the plain-language summary, the WCAG
 * contrast of every palette pair actually used, the HTML accessibility
 * structure, and the display-preference logic.
 */
'use strict';
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {
  analyzeNotice, parseDates, plainSummary, dateInWords, daysInWords,
  contrastRatio, PALETTE, prefsToAttrs, prefsFromStorage, prefsFromMedia,
  prefsFromSearch, DEFAULT_PREFS, toICS, toMarkdown
} = require('../app.js');

const DIR = path.join(__dirname, '..');
const TODAY = '2026-12-17';
const ACESSHACK = `Hack4Service: AcessHack
Build a project that promotes accessibility and inclusion. Submissions close on December 18, 2026 at 5:00 PM EST.
Students 13+ worldwide can enter. Registration is free. Submit a public project link, description, 3 screenshots, tech stack and GitHub repository link on Devpost.`;
const SCHOLARSHIP = `Merit Scholarship 2027
Applications close on 15/01/2027. B.Tech students enrolled in a recognised university can apply.
Application fee Rs. 500. Upload your marksheet, bonafide certificate and a recent photograph.
Shortlisted candidates will attend an interview in February 2027.`;

/* ---- extraction engine (ported behaviour, verified against the base) ---- */
test('parseDates finds all four date formats', () => {
  const found = parseDates('Due 11 Dec 2026. Also Dec 12, 2026, 13/12/2026 and 2026-12-14.', TODAY);
  assert.deepEqual(found.map(d => d.date), ['2026-12-11', '2026-12-12', '2026-12-13', '2026-12-14']);
});

test('parseDates marks deadline context and counts days from today', () => {
  const found = parseDates('Submission deadline: December 18, 2026 at 5:00 PM EST.', TODAY);
  assert.equal(found.length, 1);
  assert.equal(found[0].deadline, true);
  assert.equal(found[0].days, 1);
});

test('analyzeNotice: AcessHack sample extracts the real deadline and free fee', () => {
  const p = analyzeNotice(ACESSHACK, 'diploma student', TODAY);
  assert.equal(p.dl.date, '2026-12-18');
  assert.equal(p.dl.days, 1);
  assert.match(p.fee, /^Free/);
  assert.ok(p.acts.some(a => /Submit/.test(a)), 'submit action expected');
  assert.ok(p.docs.includes('github'), 'github doc expected');
  assert.ok(!p.risks.some(r => /diploma/i.test(r)), 'no false diploma risk: notice is open to all students');
});

test('analyzeNotice: scholarship sample finds fee, date and diploma risk', () => {
  const p = analyzeNotice(SCHOLARSHIP, 'diploma student', TODAY);
  assert.equal(p.dl.date, '2027-01-15');
  assert.match(p.fee, /500/);
  assert.ok(p.risks.some(r => /diploma/i.test(r)));
});

test('analyzeNotice: notice with no date flags the missing-date risk', () => {
  const p = analyzeNotice('Join our coding club. We meet every week. Bring your laptop.', '', TODAY);
  assert.equal(p.dl, null);
  assert.ok(p.risks.some(r => /No explicit date/.test(r)));
});

/* ---- plain-language summary ---- */
test('plainSummary is plain: date in words, days in words, fee in words, no jargon', () => {
  const p = analyzeNotice(ACESSHACK, 'diploma student', TODAY);
  const s = plainSummary(p);
  assert.match(s, /18 December 2026/);
  assert.match(s, /tomorrow/);
  assert.match(s, /costs nothing/);
  assert.match(s, /first thing to do/);
  for (const jargon of ['eligibility', 'extraction', 'heuristic', 'confidence', 'deadline context', 'day(s)']) {
    assert.ok(!s.toLowerCase().includes(jargon), 'jargon leaked into summary: ' + jargon);
  }
  assert.match(s, /deadline is tomorrow, so submit a safe version first/);
});

test('dateInWords and daysInWords use everyday words', () => {
  assert.equal(dateInWords('2026-12-18'), 'Friday, 18 December 2026');
  assert.equal(daysInWords(0), 'today');
  assert.equal(daysInWords(1), 'tomorrow');
  assert.equal(daysInWords(5), 'in 5 days');
  assert.match(daysInWords(-2), /has passed/);
});

/* ---- WCAG contrast of the exact palette pairs used in styles.css ---- */
test('contrastRatio sanity: black on white is 21:1', () => {
  assert.ok(Math.abs(contrastRatio('#000000', '#ffffff') - 21) < 0.01);
});

test('default palette meets WCAG AA (4.5:1) for text and AAA (7:1) for body text', () => {
  const d = PALETTE.default;
  assert.ok(contrastRatio(d.text, d.bg) >= 7, 'body text should be AAA, got ' + contrastRatio(d.text, d.bg).toFixed(2));
  assert.ok(contrastRatio(d.muted, d.mutedBg) >= 4.5, 'muted text should be AA, got ' + contrastRatio(d.muted, d.mutedBg).toFixed(2));
  assert.ok(contrastRatio(d.buttonText, d.buttonBg) >= 4.5, 'button text should be AA');
  assert.ok(contrastRatio(d.risk, d.riskBg) >= 4.5, 'risk text should be AA');
  assert.ok(contrastRatio(d.link, d.bg) >= 4.5, 'link text should be AA');
});

test('high-contrast palette meets WCAG AAA (7:1) on every pair', () => {
  const h = PALETTE.highContrast;
  for (const [fg, bg] of [[h.text, h.bg], [h.buttonText, h.buttonBg], [h.link, h.bg], [h.risk, h.riskBg]]) {
    assert.ok(contrastRatio(fg, bg) >= 7, fg + ' on ' + bg + ' should be AAA');
  }
});

/* ---- HTML structure: landmarks, labels, live regions, focus ---- */
test('index.html has skip link, landmarks, labels and live status region', () => {
  const html = fs.readFileSync(path.join(DIR, 'index.html'), 'utf8');
  assert.match(html, /<html lang="en"/);
  assert.match(html, /class="skip-link" href="#main"/);
  assert.match(html, /<header>/);
  assert.match(html, /<main id="main">/);
  assert.match(html, /<footer>/);
  assert.match(html, /<label class="field" for="notice">/);
  assert.match(html, /<label for="profile">/);
  assert.match(html, /role="status" aria-live="polite"/);
  assert.match(html, /id="results-heading" tabindex="-1"/);
  assert.match(html, /<legend>Display settings<\/legend>/);
  assert.match(html, /<label><input type="checkbox" id="contrast-toggle"> High contrast<\/label>/);
  assert.match(html, /<label><input type="checkbox" id="motion-toggle"> Reduce motion<\/label>/);
  assert.ok(!/role="button"/.test(html), 'no fake buttons: use real <button> elements');
});

test('render announcement pluralises "thing to check" (no "thing(s)")', () => {
  const js = fs.readFileSync(path.join(DIR, 'app.js'), 'utf8');
  assert.ok(!/thing\(s\)/.test(js), 'announcement must not contain "thing(s)"');
  assert.match(js, /1 thing to check/);
});

test('styles.css has a visible focus style and no colour-only risk signal', () => {
  const css = fs.readFileSync(path.join(DIR, 'styles.css'), 'utf8');
  assert.match(css, /:focus-visible\s*\{[^}]*outline:/);
  const js = fs.readFileSync(path.join(DIR, 'app.js'), 'utf8');
  assert.match(js, /Warning:/, 'risks carry a text label, not colour alone');
});

/* ---- display preferences ---- */
test('prefsToAttrs maps settings to data attributes', () => {
  assert.deepEqual(prefsToAttrs({ textSize: 'xlarge', highContrast: true, reduceMotion: true }),
    { 'data-textsize': 'xlarge', 'data-contrast': 'high', 'data-motion': 'reduced' });
  assert.deepEqual(prefsToAttrs(DEFAULT_PREFS),
    { 'data-textsize': 'normal', 'data-contrast': 'normal', 'data-motion': 'full' });
});

test('prefsFromStorage falls back to defaults on bad or missing data', () => {
  assert.deepEqual(prefsFromStorage({ getItem: () => null }), DEFAULT_PREFS);
  assert.deepEqual(prefsFromStorage({ getItem: () => '{broken' }), DEFAULT_PREFS);
  assert.deepEqual(prefsFromStorage({ getItem: () => '{"textSize":"large","highContrast":true}' }),
    { textSize: 'large', highContrast: true, reduceMotion: false });
});

test('prefsFromMedia honours prefers-contrast and prefers-reduced-motion', () => {
  const mm = q => ({ matches: q === '(prefers-contrast: more)' });
  assert.deepEqual(prefsFromMedia(mm), { textSize: 'normal', highContrast: true, reduceMotion: false });
});

test('prefsFromSearch applies only valid preview overrides and reports run', () => {
  const r = prefsFromSearch('?run=1&contrast=high&textsize=large&motion=reduced', DEFAULT_PREFS);
  assert.deepEqual(r.prefs, { textSize: 'large', highContrast: true, reduceMotion: true });
  assert.equal(r.run, true);
  const bad = prefsFromSearch('?textsize=huge&contrast=maybe', DEFAULT_PREFS);
  assert.deepEqual(bad.prefs, DEFAULT_PREFS);
  assert.equal(bad.run, false);
});

/* ---- exports ---- */
test('toICS produces a dated event with a 1-day alarm; toMarkdown embeds the plain summary', () => {
  const p = analyzeNotice(ACESSHACK, 'diploma student', TODAY);
  const ics = toICS(p);
  assert.match(ics, /DTSTART;VALUE=DATE:20261218/);
  assert.match(ics, /TRIGGER:-P1D/);
  assert.match(toMarkdown(p), /\*\*Plain-language summary:\*\* This notice is about/);
  assert.equal(toICS(analyzeNotice('No dates here at all, just a club invite.', '', TODAY)), null);
});
