"use strict";

/* The guided tour.
 *
 * Loaded after app.js and uses its `state`, `el`, `$`, `refresh` and `selectView`.
 * app.js calls initTour() once the model's details are loaded, and tourAfterRender()
 * after every render, so the notes can hide or show as the prompt or switches change.
 *
 * The steps come from /api/info (`tour`). A step's caption is true for any prompt.
 * Its notes are facts about one prompt, marked "about the Poland prompt" and shown
 * only while the run on screen is that prompt with the switches (and, for some,
 * the temperature) that the note needs.
 *
 * Blocks and heads are numbered from 1, as in the API.
 */

const POLAND_PROMPT = "the capital of poland is";
const START_LABEL = "Start tour";
const RESTART_LABEL = "Restart tour";

const tour = {
  active: false,
  index: 0,
  box: null, // the caption box, while the tour is open
  notes: null, // the part of the box that holds the notes
};

/* ---------- when does a note apply? ---------- */

function normalisePrompt(text) {
  return text.trim().toLowerCase().replace(/\s+/g, " ");
}

/* [[2, 1], [1, 2]] -> "1,2|2,1": the same set gives the same text, in any order. */
function headSetKey(pairs) {
  return pairs.map(([block, head]) => `${block},${head}`).sort().join("|");
}

function blockSetKey(blocks) {
  return [...blocks].sort((a, b) => a - b).join("|");
}

/* What the run on screen really had switched off, read from its own answer. */
function runHeadsOff(run) {
  return run.blocks.flatMap((block) => block.heads_off.map((head) => [block.number, head]));
}

function runBlocksOff(run) {
  return run.blocks.filter((block) => block.skipped).map((block) => block.number);
}

/* A note is about the numbers on screen, so it is checked against the run that
 * drew them (state.run), not against the controls, which may already have changed
 * while the next run is on its way. */
function noteApplies(note) {
  const run = state.run;
  if (!run) return false; // no run on screen, so no numbers to talk about
  if (normalisePrompt(run.prompt) !== POLAND_PROMPT) return false;
  const { requires } = note;
  if (headSetKey(runHeadsOff(run)) !== headSetKey(requires.heads_off)) return false;
  if (blockSetKey(runBlocksOff(run)) !== blockSetKey(requires.blocks_off)) return false;
  if (requires.temperature !== undefined && run.final.temperature !== requires.temperature) {
    return false;
  }
  return true;
}

/* ---------- the caption box ---------- */

function currentStep() {
  return state.info.tour[tour.index];
}

function describeSwitches(action) {
  const parts = [
    ...action.heads_off.map(([block, head]) => `block ${block} head ${head}`),
    ...action.blocks_off.map((block) => `block ${block}`),
  ];
  return parts.length === 0 ? "Turns every switch on." : `Switches off ${parts.join(", ")}.`;
}

function tourButton(label, key, onClick) {
  const button = el("button", "tour-nav", label);
  button.type = "button";
  button.dataset.key = key;
  button.addEventListener("click", onClick);
  return button;
}

function tryStep() {
  const { action } = currentStep();
  state.switches = {
    heads_off: action.heads_off.map(([block, head]) => [block, head]),
    blocks_off: [...action.blocks_off],
  };
  refresh();
}

function buildTourBox() {
  const steps = state.info.tour;
  const step = currentStep();
  const box = el("section", "tour-box");
  box.setAttribute("aria-label", "Guided tour");
  box.append(el("p", "tour-count", `Step ${tour.index + 1} of ${steps.length}`));
  box.append(el("h2", "tour-title", step.title));
  box.append(el("p", "tour-caption", step.caption));
  tour.notes = el("div", "tour-notes");
  box.append(tour.notes);
  const buttons = el("div", "tour-actions");
  if (step.action) {
    buttons.append(tourButton("Try it", "tour-try", tryStep));
    buttons.append(el("span", "tour-try-hint", describeSwitches(step.action)));
  }
  const back = tourButton("Back", "tour-back", () => goToStep(tour.index - 1));
  back.disabled = tour.index === 0;
  const next = tourButton("Next", "tour-next", () => goToStep(tour.index + 1));
  next.disabled = tour.index === steps.length - 1;
  buttons.append(back, next, tourButton("End tour", "tour-end", endTour));
  box.append(buttons);
  return box;
}

function showTourBox() {
  const focused = document.activeElement && document.activeElement.dataset.key;
  if (tour.box) tour.box.remove();
  tour.box = buildTourBox();
  $("panel").before(tour.box);
  const again = focused && tour.box.querySelector(`[data-key="${focused}"]`);
  if (again && !again.disabled) again.focus();
}

/* Show the notes that apply now, hide the others. */
function updateNotes() {
  clear(tour.notes);
  for (const note of currentStep().notes) {
    if (!noteApplies(note)) continue;
    const node = el("div", "note tour-note");
    node.append(el("strong", "tour-note-label", "about the Poland prompt"), " ", note.text);
    tour.notes.append(node);
  }
}

/* Mark the diagram box that the step is about. */
function highlightStep() {
  for (const old of document.querySelectorAll(".tour-focus")) old.classList.remove("tour-focus");
  const step = currentStep();
  const key = step.block === null ? `entry-${step.view}` : `entry-${step.view}-${step.block}`;
  const target = document.querySelector(`[data-key="${key}"]`);
  if (target) target.classList.add("tour-focus");
}

/* ---------- moving through the tour ---------- */

function goToStep(index) {
  tour.index = index;
  const step = currentStep();
  showTourBox();
  selectView(step.view, step.block === null ? undefined : step.block); // renders
}

function startTour() {
  // A tour always starts from the model as trained: default prompt, temperature 1.
  state.switches = { heads_off: [], blocks_off: [] };
  state.token = null;
  state.prompt = state.info.default_prompt;
  $("prompt").value = state.info.default_prompt;
  state.temperature = 1.0;
  $("temperature").value = "1.0";
  tour.active = true;
  $("tour-button").textContent = RESTART_LABEL;
  refresh();
  goToStep(0);
}

function endTour() {
  tour.active = false;
  if (tour.box) tour.box.remove();
  tour.box = null;
  tour.notes = null;
  $("tour-button").textContent = START_LABEL;
  for (const old of document.querySelectorAll(".tour-focus")) old.classList.remove("tour-focus");
}

/* ---------- hooks for app.js ---------- */

function tourAfterRender() {
  if (!tour.active) return;
  highlightStep();
  updateNotes();
}

function initTour() {
  const button = $("tour-button");
  button.textContent = START_LABEL;
  button.disabled = false;
  button.addEventListener("click", startTour);
}
