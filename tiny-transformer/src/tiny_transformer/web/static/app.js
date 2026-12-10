"use strict";

/* Tiny Transformer page.
 *
 * Every number shown here comes from the API. The page only draws: it never runs
 * model maths. (Lengths of rows and colour scales are for display only.)
 *
 * Blocks and heads are numbered from 1 everywhere, as in the API.
 * To add a view: write one renderer, add it to VIEWS and VIEW_TITLES.
 * The guided tour lives in tour.js, which reads `state` and hooks into render().
 */

const GENERATE_STEP_MS = 400;

const state = {
  info: null, // from /api/info
  run: null, // the latest /api/run answer, or null while there is none
  error: null, // {message, unknown_words} of the latest failed request
  view: "tokens", // a key of VIEWS
  block: 1, // the block that the qkv, attention and feed_forward views show
  token: null, // index of the selected word, or null for the last one
  switches: { heads_off: [], blocks_off: [] }, // what is switched off, 1-based
  prompt: "",
  temperature: 1.0,
  seed: 0,
  generation: null, // see startGenerate
  picker: "likeliest",
  words: null, // how many words to generate, null for all the room left
};

let latestRequest = 0;
let revealTimer = null;

/* ---------- small helpers ---------- */

function $(id) {
  return document.getElementById(id);
}

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function clear(node) {
  node.replaceChildren();
}

function percent(probability) {
  return (probability * 100).toFixed(1) + "%";
}

function norm(row) {
  return Math.sqrt(row.reduce((sum, value) => sum + value * value, 0));
}

function maxAbs(...arrays) {
  return Math.max(0, ...arrays.flat(Infinity).map(Math.abs));
}

/* Blue for below zero, white for zero, orange for above zero. */
const BLUE = [33, 102, 172];
const ORANGE = [224, 130, 20];

function mix(from, to, amount) {
  const rgb = from.map((part, i) => Math.round(part + (to[i] - part) * amount));
  return `rgb(${rgb.join(",")})`;
}

function divergingColor(value, max) {
  if (max === 0) return "rgb(255,255,255)";
  const t = Math.max(-1, Math.min(1, value / max));
  return mix([255, 255, 255], t >= 0 ? ORANGE : BLUE, Math.abs(t));
}

function heatColor(share) {
  return mix([255, 255, 255], BLUE, Math.max(0, Math.min(1, share)));
}

function isHeadOff(block, head) {
  return state.switches.heads_off.some(([b, h]) => b === block && h === head);
}

function isBlockOff(block) {
  return state.switches.blocks_off.includes(block);
}

function selectedToken() {
  const last = state.run.words.length - 1;
  return state.token === null || state.token > last ? last : state.token;
}

function roomLeft() {
  return state.info.sizes.context - state.run.words.length;
}

/* ---------- talking to the server ---------- */

class ApiError extends Error {
  constructor(message, unknownWords) {
    super(message);
    this.unknownWords = unknownWords;
  }
}

async function post(url, body) {
  let response;
  try {
    response = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
  } catch (error) {
    throw new ApiError("Could not reach the server. Is `tiny serve` still running?", []);
  }
  let data;
  try {
    data = await response.json();
  } catch (error) {
    throw new ApiError(`The server had an error (HTTP ${response.status}).`, []);
  }
  if (!response.ok) throw new ApiError(data.message, data.unknown_words || []);
  return data;
}

function runBody() {
  return {
    prompt: state.prompt,
    heads_off: state.switches.heads_off,
    blocks_off: state.switches.blocks_off,
    temperature: state.temperature,
    seed: state.seed,
  };
}

function readControls() {
  state.prompt = $("prompt").value;
  state.temperature = Number($("temperature").value);
  state.seed = Number($("seed").value);
}

/* Read the controls, run the model, draw everything again. */
async function refresh() {
  const ticket = ++latestRequest;
  cancelGeneration();
  readControls();
  try {
    const run = await post("/api/run", runBody());
    if (ticket !== latestRequest) return;
    state.run = run;
    state.error = null;
  } catch (error) {
    if (ticket !== latestRequest) return;
    state.run = null;
    state.error = { message: error.message, unknown_words: error.unknownWords || [] };
  }
  render();
}

/* ---------- drawing the page ---------- */

function render() {
  const focused = document.activeElement && document.activeElement.dataset.key;
  renderDiagram();
  renderMessages();
  renderTokenBar();
  renderPanel();
  if (focused) {
    const again = document.querySelector(`[data-key="${focused}"]`);
    if (again) again.focus();
  }
  if (typeof tourAfterRender === "function") tourAfterRender(); // tour.js
}

function selectView(view, block) {
  state.view = view;
  if (block !== undefined) state.block = block;
  render();
}

/* The left diagram, top to bottom. */

function stageButton(label, view) {
  const button = el("button", "entry", label);
  button.type = "button";
  button.dataset.key = `entry-${view}`;
  if (state.view === view) button.classList.add("selected");
  button.addEventListener("click", () => selectView(view));
  return button;
}

function blockEntry(label, view, block, off) {
  const button = el("button", "entry", label);
  button.type = "button";
  button.dataset.key = `entry-${view}-${block}`;
  if (state.view === view && state.block === block) button.classList.add("selected");
  if (off) button.classList.add("off");
  button.addEventListener("click", () => selectView(view, block));
  return button;
}

function switchBox(label, key, checked, onChange) {
  const box = el("label", checked ? "is-off" : "");
  const input = document.createElement("input");
  input.type = "checkbox";
  input.checked = checked;
  input.dataset.key = key;
  input.addEventListener("change", () => onChange(input.checked));
  box.append(input, label);
  return box;
}

function setHeadOff(block, head, off) {
  const others = state.switches.heads_off.filter(([b, h]) => b !== block || h !== head);
  state.switches.heads_off = off ? [...others, [block, head]] : others;
  refresh();
}

function setBlockOff(block, off) {
  const others = state.switches.blocks_off.filter((b) => b !== block);
  state.switches.blocks_off = off ? [...others, block] : others;
  refresh();
}

function blockBox(block) {
  const { heads } = state.info.sizes;
  const skipped = isBlockOff(block);
  const headsAllOff = Array.from({ length: heads }, (_, i) => i + 1).every((head) =>
    isHeadOff(block, head),
  );
  const box = el("div", "block");
  box.append(el("p", "block-title", `Block ${block}`));
  box.append(blockEntry("Q·K·V", "qkv", block, false));
  box.append(blockEntry("Attention", "attention", block, skipped || headsAllOff));
  box.append(blockEntry("Feed-forward", "feed_forward", block, skipped));
  const switches = el("div", "switches");
  switches.append(el("span", "", "switch off:"));
  for (let head = 1; head <= heads; head++) {
    switches.append(
      switchBox(`head ${head}`, `head-${block}-${head}`, isHeadOff(block, head), (off) =>
        setHeadOff(block, head, off),
      ),
    );
  }
  switches.append(
    switchBox("skip block", `skip-${block}`, skipped, (off) => setBlockOff(block, off)),
  );
  box.append(switches);
  return box;
}

function arrow() {
  return el("div", "arrow", "↓");
}

function renderDiagram() {
  const diagram = $("diagram");
  clear(diagram);
  const stage = (label, view) => {
    const box = el("div", "stage");
    box.append(stageButton(label, view));
    return box;
  };
  diagram.append(stage("Tokens", "tokens"), arrow(), stage("Embeddings", "embeddings"));
  for (let block = 1; block <= state.info.sizes.blocks; block++) {
    diagram.append(arrow(), blockBox(block));
  }
  diagram.append(arrow(), stage("Guess per block", "guesses"));
  diagram.append(arrow(), stage("Scores → pick", "pick"));
  diagram.append(arrow(), stage("Generate + cache", "generate"));
}

/* Warning and error notes. */

function wordList(words) {
  const list = el("ul", "word-list");
  for (const word of words) list.append(el("li", "", word));
  return list;
}

function promptEcho(prompt, unknown) {
  const unknownSet = new Set(unknown);
  const echo = el("p", "echo");
  echo.append("Your prompt: ");
  for (const part of prompt.split(/(\s+)/)) {
    const bad = unknownSet.has(part.toLowerCase());
    echo.append(bad ? el("span", "unknown", part) : part);
  }
  return echo;
}

function errorNote(error) {
  const note = el("div", "note error");
  note.setAttribute("role", "alert");
  const hasUnknown = error.unknown_words.length > 0;
  // The word list is drawn below, so the sentence's copy of it is left out.
  const message = hasUnknown ? error.message.replace(/\s*Known words:.*$/s, "") : error.message;
  note.append(el("p", "", message));
  if (hasUnknown) {
    note.append(promptEcho(state.prompt, error.unknown_words));
    note.append(el("p", "", "The words I know:"));
    note.append(wordList(state.info.words));
  }
  return note;
}

function renderMessages() {
  const messages = $("messages");
  clear(messages);
  if (state.error) messages.append(errorNote(state.error));
  if (state.run && state.run.warning) {
    messages.append(el("div", "note warning", state.run.warning));
  }
}

function renderTokenBar() {
  const bar = $("token-bar");
  clear(bar);
  if (!state.run) return;
  bar.append(el("span", "label", "Selected word (click one):"));
  const selected = selectedToken();
  state.run.words.forEach((word, index) => {
    const button = el("button", "token-button", word);
    button.type = "button";
    button.dataset.key = `token-${index}`;
    if (index === selected) button.classList.add("selected");
    button.addEventListener("click", () => {
      state.token = index;
      render();
    });
    bar.append(button);
  });
}

/* The right panel. */

const VIEW_TITLES = {
  tokens: "Tokens: words become ids",
  embeddings: "Embeddings: word row + place row",
  qkv: "Query, key and value",
  attention: "Attention: who looks at whom",
  feed_forward: "Feed-forward: patterns and what they add",
  guesses: "Guesses, block by block",
  pick: "Scores become a pick",
  generate: "Generate, one word at a time",
};

const BLOCK_VIEWS = new Set(["qkv", "attention", "feed_forward"]);

const VIEWS = {
  tokens: renderTokens,
  embeddings: renderEmbeddings,
  qkv: renderQkv,
  attention: renderAttention,
  feed_forward: renderFeedForward,
  guesses: renderGuesses,
  pick: renderPick,
  generate: renderGenerate,
};

function blockTabs() {
  const tabs = el("div", "tabs");
  for (let block = 1; block <= state.info.sizes.blocks; block++) {
    const tab = el("button", "tab", `Block ${block}`);
    tab.type = "button";
    tab.dataset.key = `tab-${block}`;
    if (block === state.block) tab.classList.add("selected");
    tab.addEventListener("click", () => selectView(state.view, block));
    tabs.append(tab);
  }
  return tabs;
}

function renderPanel() {
  const panel = $("panel");
  clear(panel);
  if (!state.run) {
    panel.append(el("p", "empty", "Fix the problem above to see the model's numbers."));
    return;
  }
  const head = el("div", "panel-head");
  head.append(el("h2", "", VIEW_TITLES[state.view]));
  if (BLOCK_VIEWS.has(state.view)) head.append(blockTabs());
  panel.append(head, VIEWS[state.view](state.run));
}

/* Building blocks for the views. */

function strip(values, max) {
  const node = el("div", "strip");
  node.style.gridTemplateColumns = `repeat(${values.length}, 1fr)`;
  values.forEach((value, index) => {
    const cell = el("div", "cell");
    cell.style.background = divergingColor(value, max);
    cell.title = `${index + 1}: ${value}`;
    node.append(cell);
  });
  return node;
}

function scaleLegend(max) {
  const legend = el("div", "scale");
  const ramp = el("div", "ramp");
  ramp.style.background = `linear-gradient(to right, ${divergingColor(-1, 1)}, ${divergingColor(0, 1)}, ${divergingColor(1, 1)})`;
  const parts = ["Colour scale, one cell per number:", `-${max.toFixed(2)}`, ramp, `+${max.toFixed(2)}`];
  legend.append(...parts.map((part) => (typeof part === "string" ? el("span", "", part) : part)));
  legend.append(el("span", "", "(hover a cell for its number)"));
  return legend;
}

function sizeBars(rows, words, selected, off) {
  const sizes = rows.map(norm);
  const largest = Math.max(0, ...sizes);
  const bars = el("div", off ? "size-bars off" : "size-bars");
  sizes.forEach((size, index) => {
    const row = el("div", "size-row");
    const word = el("span", index === selected ? "selected-word" : "", words[index]);
    const track = el("div", "track");
    const fill = el("div", "fill");
    fill.style.width = largest === 0 ? "0%" : `${(size / largest) * 100}%`;
    track.append(fill);
    row.append(word, track, el("span", "value", size.toFixed(2)));
    bars.append(row);
  });
  return bars;
}

function topList(items) {
  const list = el("ul", "guess-list");
  for (const item of items) {
    const row = el("li", "guess");
    const track = el("div", "track");
    const fill = el("div", "fill");
    fill.style.width = `${item.probability * 100}%`;
    track.append(fill);
    row.append(el("span", "word", item.word), track, el("span", "value", percent(item.probability)));
    list.append(row);
  }
  return list;
}

function hint(text) {
  return el("p", "hint", text);
}

/* One renderer per view. Each returns a node for the panel. */

function renderTokens(run) {
  const view = el("div");
  view.append(hint("Each word the model knows has one id. These are the ids of your prompt."));
  const chips = el("div", "chips");
  run.words.forEach((word, index) => {
    const chip = el("div", "token-chip");
    chip.append(el("span", "id", String(run.ids[index])), el("span", "word", word));
    chips.append(chip);
  });
  view.append(chips);
  return view;
}

function renderEmbeddings(run) {
  const { token_rows, position_rows, summed } = run.embedding;
  const max = maxAbs(token_rows, position_rows, summed);
  const view = el("div");
  view.append(hint("Word row + place row = the row that goes into block 1."));
  view.append(scaleLegend(max));
  const header = el("div", "strip-row embed header");
  header.append(el("span"), el("span", "", "word row"), el("span"));
  header.append(el("span", "", "place row"), el("span"), el("span", "", "sum"));
  view.append(header);
  run.words.forEach((word, index) => {
    const row = el("div", "strip-row embed");
    row.append(el("span", "name", word), strip(token_rows[index], max));
    row.append(el("span", "op", "+"), strip(position_rows[index], max));
    row.append(el("span", "op", "="), strip(summed[index], max));
    view.append(row);
  });
  return view;
}

function renderQkv(run) {
  const block = run.blocks[state.block - 1];
  const max = maxAbs(block.query, block.key, block.value);
  const view = el("div");
  view.append(hint(`Block ${block.number}. Each token makes a query, a key and a value, per head.`));
  view.append(scaleLegend(max));
  block.query.forEach((_, head) => {
    const box = el("div", "head-box");
    box.append(el("h3", "", `Head ${head + 1}`));
    const header = el("div", "strip-row qkv header");
    header.append(el("span"), el("span", "", "query"), el("span", "", "key"), el("span", "", "value"));
    box.append(header);
    run.words.forEach((word, index) => {
      const row = el("div", "strip-row qkv");
      row.append(el("span", "name", word));
      row.append(strip(block.query[head][index], max));
      row.append(strip(block.key[head][index], max));
      row.append(strip(block.value[head][index], max));
      box.append(row);
    });
    view.append(box);
  });
  return view;
}

function heatmap(rows, words) {
  const grid = el("div", "heat");
  grid.style.gridTemplateColumns = `auto repeat(${words.length}, 1fr)`;
  grid.append(el("span"));
  for (const word of words) grid.append(el("span", "axis column", word));
  rows.forEach((row, looker) => {
    grid.append(el("span", "axis row", words[looker]));
    row.forEach((share, looked) => {
      const cell = el("div", "cell");
      cell.style.background = heatColor(share);
      cell.title = `${words[looker]} looks at ${words[looked]}: ${percent(share)}`;
      grid.append(cell);
    });
  });
  return grid;
}

function renderAttention(run) {
  const block = run.blocks[state.block - 1];
  const view = el("div");
  view.append(hint("Row: who looks. Column: who is looked at. Hover a cell for its percent."));
  const heads = el("div", "heads");
  block.attention.forEach((pattern, head) => {
    const off = block.skipped || block.heads_off.includes(head + 1);
    const box = el("div", off ? "head-box off" : "head-box");
    const title = el("h3", "", `Head ${head + 1}`);
    if (off) title.append(el("span", "tag-off", "off: not added"));
    box.append(title, heatmap(pattern, run.words));
    heads.append(box);
  });
  view.append(heads);
  const allOff = block.skipped;
  view.append(el("h3", "", "Size of what attention added to each token"));
  view.append(sizeBars(block.attention_added, run.words, selectedToken(), allOff));
  if (allOff) view.append(hint("This block is skipped: nothing was added."));
  return view;
}

function renderFeedForward(run) {
  const block = run.blocks[state.block - 1];
  const token = selectedToken();
  const word = run.words[token];
  const strengths = block.pattern_strengths[token];
  const max = maxAbs(strengths);
  const view = el("div");
  view.append(hint(`Block ${block.number}. How strongly "${word}" matches each learned pattern.`));
  if (block.skipped) {
    const note = hint("This block is skipped: the patterns still match, but nothing they recall is added. ");
    note.append(el("span", "tag-off", "off: not added"));
    view.append(note);
  }
  const bars = el("div", block.skipped ? "bar-strip off" : "bar-strip");
  bars.style.gridTemplateColumns = `repeat(${strengths.length}, 1fr)`;
  strengths.forEach((value, index) => {
    const bar = el("div", "bar");
    bar.style.height = max === 0 ? "1px" : `${(Math.abs(value) / max) * 100}%`;
    // Orange above zero, blue below, as in the rest of the page. A skipped block's
    // bars are left to the stylesheet, which greys them.
    if (!block.skipped) {
      bar.style.background = value >= 0 ? `rgb(${ORANGE.join(",")})` : `rgb(${BLUE.join(",")})`;
    }
    bar.title = `pattern ${index + 1}: ${value}`;
    bars.append(bar);
  });
  view.append(bars);
  view.append(el("h3", "", "Size of what feed-forward added to each token"));
  view.append(sizeBars(block.feed_forward_added, run.words, token, block.skipped));
  if (block.skipped) view.append(hint("This block is skipped: nothing was added."));
  view.append(
    hint(`Top 5 guesses for the word after "${word}", just before and just after feed-forward (temperature 1).`),
  );
  const columns = el("div", "columns");
  const before = el("div");
  before.append(el("h3", "", "before feed-forward"), topList(block.guesses_after_attention[token]));
  const after = el("div");
  after.append(el("h3", "", "after feed-forward"), topList(block.guesses_after_block[token]));
  columns.append(before, after);
  view.append(columns);
  return view;
}

function renderGuesses(run) {
  const token = selectedToken();
  const view = el("div");
  view.append(hint(`Top 5 guesses for the word after "${run.words[token]}", read out at each stage (temperature 1; the temperature box only changes the Pick view).`));
  const columns = el("div", "columns");
  for (const block of run.blocks) {
    const column = el("div");
    const note = block.skipped ? " (skipped)" : "";
    column.append(el("h3", "", `After block ${block.number}'s attention${note}`));
    column.append(topList(block.guesses_after_attention[token]));
    column.append(el("h3", "", `After block ${block.number}${note}`));
    column.append(topList(block.guesses_after_block[token]));
    columns.append(column);
  }
  view.append(columns);
  return view;
}

function renderPick(run) {
  const { final } = run;
  const view = el("div");
  view.append(hint(`Top 5 words at temperature ${final.temperature}.`));
  view.append(topList(final.top));
  const picks = el("div", "picks");
  const likeliest = el("div", "pick-box");
  likeliest.append(el("div", "", "Likeliest word"), el("div", "big", final.likeliest));
  const random = el("div", "pick-box");
  random.append(el("div", "", `Random pick (seed ${final.seed})`), el("div", "big", final.random_pick));
  picks.append(likeliest, random);
  view.append(picks);
  return view;
}

/* Generate: one request, then the steps appear one by one. */

function cancelGeneration() {
  clearTimeout(revealTimer);
  state.generation = null;
}

function clampedWords() {
  const room = roomLeft();
  const wanted = state.words === null ? room : state.words;
  return Math.max(1, Math.min(room, Math.round(wanted) || room));
}

async function startGenerate() {
  clearTimeout(revealTimer);
  const generation = { status: "loading", steps: [], shown: 0, text: "", message: "" };
  state.generation = generation;
  renderPanel();
  try {
    const body = { ...runBody(), words: clampedWords(), picker: state.picker };
    const result = await post("/api/generate", body);
    if (state.generation !== generation) return;
    generation.steps = result.steps;
    generation.text = result.text;
    generation.status = "revealing";
    revealNext(generation);
  } catch (error) {
    if (state.generation !== generation) return;
    generation.status = "error";
    generation.message = error.message;
    renderPanel();
  }
}

function revealNext(generation) {
  if (state.generation !== generation) return;
  generation.shown += 1;
  if (generation.shown >= generation.steps.length) generation.status = "done";
  renderPanel();
  if (generation.status === "revealing") {
    revealTimer = setTimeout(() => revealNext(generation), GENERATE_STEP_MS);
  }
}

function generateControls(room) {
  const controls = el("div", "generate-controls");
  for (const picker of ["likeliest", "random"]) {
    const label = el("label");
    const radio = document.createElement("input");
    radio.type = "radio";
    radio.name = "picker";
    radio.checked = state.picker === picker;
    radio.addEventListener("change", () => {
      state.picker = picker;
    });
    label.append(radio, picker);
    controls.append(label);
  }
  const wordsLabel = el("label");
  const words = document.createElement("input");
  words.type = "number";
  words.min = "1";
  words.max = String(Math.max(room, 1));
  words.value = String(clampedWords());
  words.disabled = room < 1;
  words.addEventListener("input", () => {
    state.words = words.value === "" ? null : Number(words.value);
  });
  wordsLabel.append("words (up to ", String(room), ") ", words);
  const button = el("button", "panel-button", "Generate");
  button.type = "button";
  button.disabled = room < 1 || (state.generation && state.generation.status !== "done" && state.generation.status !== "error");
  button.addEventListener("click", startGenerate);
  controls.append(wordsLabel, button);
  return controls;
}

function stepRow(step, index) {
  const row = el("li", "step");
  row.append(el("span", "number", String(index + 1)), el("span", "word", step.word));
  row.append(el("span", "probability", percent(step.probability)));
  row.append(el("span", "cache", `${step.cached_tokens} tokens · ${step.cache_bytes} bytes`));
  return row;
}

function renderGenerate(run) {
  const room = roomLeft();
  const view = el("div");
  view.append(hint("Likeliest always uses temperature 1.0. Random uses the temperature and seed above."));
  view.append(generateControls(room));
  if (room < 1) {
    view.append(hint("The context window is full: there is no room for another word."));
  }
  const generation = state.generation;
  if (!generation) return view;
  if (generation.status === "loading") view.append(hint("Running the model..."));
  if (generation.status === "error") view.append(el("div", "note error", generation.message));
  const steps = el("ol", "steps");
  generation.steps.slice(0, generation.shown).forEach((step, index) => {
    steps.append(stepRow(step, index));
  });
  view.append(steps);
  if (generation.status === "done") {
    view.append(el("div", "final-text", generation.text));
  }
  return view;
}

/* ---------- start ---------- */

function wireControls() {
  $("controls").addEventListener("submit", (event) => {
    event.preventDefault();
    state.token = null;
    refresh();
  });
  $("temperature").addEventListener("change", refresh);
  $("seed").addEventListener("change", refresh);
}

async function start() {
  wireControls();
  try {
    const response = await fetch("/api/info");
    state.info = await response.json();
  } catch (error) {
    $("panel").textContent = "Could not load the model's details. Is `tiny serve` running?";
    return;
  }
  $("prompt").value = state.info.default_prompt;
  if (typeof initTour === "function") initTour(); // tour.js
  refresh();
}

start();
