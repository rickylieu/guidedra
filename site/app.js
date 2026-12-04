import { allMechanics, filterFloors, formatFilterStatus } from "./filters.mjs";
import { actionTextForGroup, groupFloorActions } from "./floor-actions.mjs";
import {
  ATTRIBUTE_NAMES,
  affectsTeam,
  effectiveDamage,
  floorTurns,
  halvedAttributes,
  parseBillions,
  teamTotalLabel,
} from "./team-damage.mjs";

const dungeonSelect = document.getElementById("dungeon-select");
const teamHpInput = document.getElementById("team-hp");
const loadStatus = document.getElementById("load-status");
const errorPanel = document.getElementById("error-panel");
const guideContent = document.getElementById("guide-content");
const floorFilter = document.getElementById("floor-filter");
const floorFilterStatus = document.getElementById("floor-filter-status");
const clearFloorFilter = document.getElementById("clear-floor-filter");
const selectAllMechanicsButton = document.getElementById("select-all-mechanics");
const STORAGE_KEY = "pad-dungeon-guide-team-hp";
const AVERAGE_DAMAGE_KEY = "pad-dungeon-guide-average-damage";
const TEAM_DAMAGE_KEY = "pad-dungeon-guide-team-damage";
const SPLIT_CLERIC_KEY = "pad-dungeon-guide-split-cleric";
const DEBUG_MODE = new URL(window.location.href).searchParams.get("debug") === "1";
const DAMAGE_CAP_TAG = "Damage cap set";
const DEFAULT_TURNS_PER_FLOOR = 2;
const MAX_TURNS_PER_FLOOR = 99;
const MIN_TURNS_WITH_RESOLVE = 2;
const RESOLVE_TAGS = new Set(["Resolve", "Super resolve"]);
const BILLION = 1e9;
const PUZZLE_LESSON_TIMING_KINDS = new Set([
  "after_lesson",
  "lesson_pass",
  "lesson_fail",
]);
const PUZZLE_LESSON_WHENS = new Set([
  "After the puzzle lesson",
  "Puzzle lesson passed",
  "Puzzle lesson failed",
]);
const PUZZLE_EXEMPT_TAGS = new Set(["Resolve", "Super resolve", "Invade"]);

let dungeonIndex = [];
let currentDungeon = null;
let selectedMechanics = new Set();
let cardElements = {};
const ATTRIBUTES = new Set(ATTRIBUTE_NAMES);
const ATTRIBUTE_COLORS = {
  Fire: "229, 83, 61",
  Water: "61, 139, 229",
  Wood: "63, 174, 90",
  Light: "229, 194, 61",
  Dark: "155, 89, 208",
};

const SUMMARY_GROUPS = [
  {
    title: "Damage Absorbs and Voids",
    mechanics: ["Damage void", "Damage absorb", "Attribute absorb"],
  },
  {
    title: "Cleric needs",
    mechanics: ["Bind", "Awoken bind", "Unmatchable"],
  },
  {
    title: "Enemy buffs",
    mechanics: ["Enrage", "Sliver-HP enrage", "Enemy shield", "Combo void"],
  },
  {
    title: "Team debuffs",
    mechanics: ["Damage cap set", "Skill delay", "Void buffs", "Skill bind", "Move-time change", "Full-board change", "Your RCV down", "Void assists", "Max HP halved"],
  },
  {
    title: "Board effects",
    mechanics: ["Roulette", "Super blind"],
  },
];

const SKILL_PLANS = [
  {
    title: "Damage absorb skill",
    mechanics: ["Damage absorb"],
    lasting: true,
  },
  {
    title: "Attribute absorb skill",
    mechanics: ["Attribute absorb"],
    lasting: true,
    colors: true,
  },
  {
    title: "Damage void skill",
    mechanics: ["Damage void"],
    lasting: true,
  },
];

const CLERIC_PLAN = {
  title: "Cleric",
  mechanics: ["Awoken bind", "Unmatchable"],
  lasting: false,
  details: true,
};

const SPLIT_CLERIC_PLANS = [
  {
    title: "Cleric (Awoken bind)",
    mechanics: ["Awoken bind"],
    lasting: false,
    details: true,
  },
  {
    title: "Cleric (Unmatchable)",
    mechanics: ["Unmatchable"],
    lasting: false,
    details: true,
  },
];

const skillPlanSection = element("section", "summary-section skill-plan");
const skillPlanNote = element("p", "muted");
const skillPlanLines = element("div", "skill-plan-lines");
const averageDamageInput = element("input", teamHpInput.className);
averageDamageInput.type = "text";
averageDamageInput.inputMode = "numeric";
averageDamageInput.id = "average-damage";
averageDamageInput.placeholder = "e.g. 35";
averageDamageInput.autocomplete = "off";
const averageDamageLabel = element(
  "label",
  document.querySelector('label[for="team-hp"]')?.className || "",
  "Average damage per turn (billions) ",
);
averageDamageLabel.htmlFor = "average-damage";
const averageDamageField = element("p", "skill-plan-input");
const averageDamageTotal = element("span", "average-damage-total");
averageDamageTotal.style.display = "none";
averageDamageField.append(averageDamageLabel, averageDamageInput, averageDamageTotal);
const teamDamageInputs = new Map();
const teamDamageField = element("div", "team-attributes");
teamDamageField.append(
  element(
    "p",
    "muted",
    "Damage per turn by attribute (billions). Leave an attribute blank if your team doesn't hit with it.",
  ),
);
for (const name of ATTRIBUTE_NAMES) {
  const input = element("input", `${teamHpInput.className} team-attribute-input`);
  input.type = "text";
  input.inputMode = "numeric";
  input.id = `team-${name.toLowerCase()}`;
  input.placeholder = "0";
  input.autocomplete = "off";
  const label = element("label", `team-attribute attr-${name.toLowerCase()}`, `${name} `);
  label.htmlFor = input.id;
  const wrap = element("span", "team-attribute-field");
  wrap.append(label, input);
  teamDamageField.append(wrap);
  teamDamageInputs.set(name, input);
}
const splitClericInput = element("input");
splitClericInput.type = "checkbox";
splitClericInput.id = "split-cleric";
const splitClericLabel = element(
  "label",
  "",
  " Show Awoken bind and Unmatchable separately",
);
splitClericLabel.htmlFor = "split-cleric";
const splitClericField = element("p", "skill-plan-input");
splitClericField.append(splitClericInput, splitClericLabel);
const MULTI_HIT_KEY = "guidedra-multi-hit";
const multiHitInput = element("input");
multiHitInput.type = "checkbox";
multiHitInput.id = "multi-hit";
multiHitInput.checked = window.localStorage.getItem(MULTI_HIT_KEY) !== "0";
const multiHitLabel = element(
  "label",
  "",
  " Multi-enemy hit (your damage hits every enemy at once)",
);
multiHitLabel.htmlFor = "multi-hit";
const multiHitField = element("p", "skill-plan-input");
multiHitField.append(multiHitInput, multiHitLabel);
multiHitInput.addEventListener("change", () => {
  window.localStorage.setItem(MULTI_HIT_KEY, multiHitInput.checked ? "1" : "0");
  updateSkillPlan();
});

const SKILLS_KEY = "guidedra-skills";
const SKILL_MECHANICS = [
  { mechanic: "Damage absorb", label: "Dmg absorb", lasting: true },
  { mechanic: "Attribute absorb", label: "Att absorb", lasting: true },
  { mechanic: "Damage void", label: "Dmg void", lasting: true },
  { mechanic: "Awoken bind", label: "Awoken bind clear", lasting: false },
  { mechanic: "Unmatchable", label: "Unmatchable clear", lasting: false },
];
for (const key of Object.keys(window.localStorage)) {
  if (key.startsWith("guidedra-skill-")) window.localStorage.removeItem(key);
}
const skillInputsField = element("div", "skill-inputs");
const skillRows = element("div", "skill-rows");
const addSkillButton = element("button", "add-skill", "+ Add skill");
addSkillButton.type = "button";
skillInputsField.append(
  element("p", "muted", "Your skills (turns). Tick what each skill does; a skill with no Cooldown is skipped."),
  skillRows,
  addSkillButton,
);
let savedSkills = loadSkills();
if (savedSkills.length === 0) savedSkills.push(blankSkill());
renderSkillRows();
addSkillButton.addEventListener("click", () => {
  savedSkills.push(blankSkill());
  saveSkills();
  renderSkillRows();
});

function blankSkill() {
  return { name: "", mechanics: [], cooldown: "", lasts: "" };
}

function skillLasting(skill) {
  return (skill.mechanics || []).some((mechanic) =>
    SKILL_MECHANICS.some((entry) => entry.lasting && entry.mechanic === mechanic),
  );
}

function loadSkills() {
  try {
    const saved = JSON.parse(window.localStorage.getItem(SKILLS_KEY) || "[]");
    return Array.isArray(saved) ? saved.filter((skill) => skill && typeof skill === "object") : [];
  } catch {
    return [];
  }
}

function saveSkills() {
  window.localStorage.setItem(SKILLS_KEY, JSON.stringify(savedSkills));
}

function renderSkillRows() {
  skillRows.replaceChildren();
  savedSkills.forEach((skill, index) => {
    const row = element("p", "skill-plan-input skill-input-row");
    const name = element("input", `${teamHpInput.className} skill-name-input`);
    name.type = "text";
    name.placeholder = `Skill ${index + 1}`;
    name.value = skill.name || "";
    name.autocomplete = "off";
    name.setAttribute("aria-label", `Skill ${index + 1} name`);
    name.addEventListener("input", () => {
      skill.name = name.value;
      saveSkills();
      updateSkillPlan();
    });
    row.append(name);
    const lastsWrap = element("span", "skill-lasts");
    for (const entry of SKILL_MECHANICS) {
      const box = element("input");
      box.type = "checkbox";
      box.id = `skill-${index}-${entry.mechanic.toLowerCase().replace(/\s+/g, "-")}`;
      box.checked = (skill.mechanics || []).includes(entry.mechanic);
      box.addEventListener("change", () => {
        const ticked = new Set(skill.mechanics || []);
        if (box.checked) ticked.add(entry.mechanic);
        else ticked.delete(entry.mechanic);
        skill.mechanics = SKILL_MECHANICS.map((item) => item.mechanic).filter((mechanic) => ticked.has(mechanic));
        lastsWrap.hidden = !skillLasting(skill);
        saveSkills();
        updateSkillPlan();
      });
      const label = element("label", "", ` ${entry.label} `);
      label.htmlFor = box.id;
      row.append(box, label);
    }
    const turnsField = (part, text) => {
      const input = element("input", `${teamHpInput.className} skill-turns-input`);
      input.type = "text";
      input.inputMode = "numeric";
      input.autocomplete = "off";
      input.id = `skill-${index}-${part}`;
      input.value = skill[part] || "";
      input.addEventListener("input", () => {
        skill[part] = input.value.trim();
        saveSkills();
        updateSkillPlan();
      });
      const label = element("label", "", text);
      label.htmlFor = input.id;
      return [label, input];
    };
    row.append(...turnsField("cooldown", " Cooldown "));
    lastsWrap.append(...turnsField("lasts", " Lasts "));
    lastsWrap.hidden = !skillLasting(skill);
    const remove = element("button", "remove-skill", "✕");
    remove.type = "button";
    remove.setAttribute("aria-label", `Remove skill ${index + 1}`);
    remove.addEventListener("click", () => {
      savedSkills.splice(index, 1);
      saveSkills();
      renderSkillRows();
      updateSkillPlan();
    });
    row.append(lastsWrap, remove);
    skillRows.append(row);
  });
}

skillPlanSection.append(
  element("h3", "", "Skill plan"),
  skillPlanNote,
  skillPlanLines,
);

function activeSkillPlans() {
  return splitClericInput.checked
    ? [...SKILL_PLANS, ...SPLIT_CLERIC_PLANS]
    : [...SKILL_PLANS, CLERIC_PLAN];
}

function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = String(text);
  return node;
}

function formatNumber(value) {
  if (!Number.isFinite(value)) return "";
  return new Intl.NumberFormat("en", {
    notation: "compact",
    maximumSignificantDigits: 3,
  }).format(value);
}

function safeHttpUrl(value) {
  if (typeof value !== "string" || value.trim() === "") return null;
  try {
    const url = new URL(value, window.location.href);
    return url.protocol === "https:" || url.protocol === "http:" ? url.href : null;
  } catch {
    return null;
  }
}

function showError(message) {
  loadStatus.hidden = true;
  errorPanel.hidden = false;
  errorPanel.textContent = message;
  guideContent.hidden = true;
}

function updateLocation(slug) {
  const url = new URL(window.location.href);
  url.searchParams.set("d", slug);
  window.history.replaceState(null, "", url);
}

const LEADER_CARD_KEY = "pad-dungeon-guide-leader-card";
const HELPER_CARD_KEY = "pad-dungeon-guide-helper-card";
let cardShields = {};
let cardNames = {};
let effectiveHpRange = null;
let explainEffectiveHp = null;
const LOOPING_SHIELD_KEY = "pad-dungeon-guide-looping-shield";
const LARGER_SHIELD_KEY = "pad-dungeon-guide-larger-shield";
// The median section and Large hit alerts stay in the code; effective HP replaces them for now.
const SHOW_MEDIAN = false;
let survivalCheck = null;
let puzzleFailCheck = null;
let damageCheck = null;
let largerEffectiveHp = null;
const survivalWarning = document.createElement("div");
survivalWarning.className = "survival-warning";
survivalWarning.hidden = true;
const [loopingLabel, loopingInput] = cardNumberInput("looping-shield", "Looping shield %", LOOPING_SHIELD_KEY);
const [largerLabel, largerInput] = cardNumberInput("larger-shield", "Larger shield %", LARGER_SHIELD_KEY);
for (const input of [loopingInput, largerInput]) Object.assign(input, { max: "100", step: "any", inputMode: "decimal" });
const LOOPING_HP_KEY = "pad-dungeon-guide-looping-hp";
const LARGER_HP_KEY = "pad-dungeon-guide-larger-hp";
let largerWhat = "Larger shield";
const [loopingHpLabel, loopingHpInput] = cardNumberInput("looping-hp", "Looping HP ×", LOOPING_HP_KEY);
const [largerHpLabel, largerHpInput] = cardNumberInput("larger-hp", "Larger HP ×", LARGER_HP_KEY);
for (const input of [loopingHpInput, largerHpInput]) Object.assign(input, { min: "1", step: "any", inputMode: "decimal" });
const L_AWAKENINGS_KEY = "pad-dungeon-guide-l-awakenings";
const L_AWAKENINGS_ON_KEY = "pad-dungeon-guide-l-awakenings-on";
const [lAwakeningsLabel, lAwakeningsInput] = cardNumberInput("l-awakenings", "L awakenings", L_AWAKENINGS_KEY);
Object.assign(lAwakeningsInput, { min: "0", max: "19", step: "1", inputMode: "numeric" });
const lAwakeningsCheck = document.createElement("input");
lAwakeningsCheck.type = "checkbox";
lAwakeningsCheck.id = "l-awakenings-on";
lAwakeningsCheck.checked = window.localStorage.getItem(L_AWAKENINGS_ON_KEY) === "1";
const lAwakeningsCheckLabel = document.createElement("label");
lAwakeningsCheckLabel.htmlFor = "l-awakenings-on";
lAwakeningsCheckLabel.textContent = "Include L awakenings in damage calculations";
lAwakeningsCheck.addEventListener("change", () => {
  if (lAwakeningsCheck.checked) window.localStorage.setItem(L_AWAKENINGS_ON_KEY, "1");
  else window.localStorage.removeItem(L_AWAKENINGS_ON_KEY);
  lAwakeningsInput.dispatchEvent(new Event("input"));
});
const [leaderLabel, leaderInput] = cardNumberInput("leader-card", "Leader card #", LEADER_CARD_KEY);
const [helperLabel, helperInput] = cardNumberInput("helper-card", "Helper card #", HELPER_CARD_KEY);
const leaderName = element("div", "card-name");
const helperName = element("div", "card-name");
const effectiveHpNote = document.createElement("div");
effectiveHpNote.className = "effective-hp";
const teamHpLabel = document.querySelector('label[for="team-hp"]');
const teamPanel = document.createElement("div");
teamPanel.className = "team-panel";
const teamFields = document.createElement("div");
teamFields.className = "team-fields";
const teamField = (...nodes) => {
  const wrap = document.createElement("span");
  wrap.className = "team-field";
  wrap.append(...nodes.filter(Boolean));
  return wrap;
};
(teamHpLabel || teamHpInput).before(teamPanel);
teamFields.append(
  teamField(teamHpLabel, teamHpInput),
  teamField(leaderLabel, leaderInput),
  teamField(helperLabel, helperInput),
  element("div", "team-break", ""),
  teamField(loopingLabel, loopingInput),
  teamField(largerLabel, largerInput),
  element("div", "team-break", ""),
  teamField(loopingHpLabel, loopingHpInput),
  teamField(largerHpLabel, largerHpInput),
  element("div", "team-break", ""),
  teamField(lAwakeningsLabel, lAwakeningsInput),
  teamField(lAwakeningsCheck, lAwakeningsCheckLabel),
);
teamPanel.append(teamFields, effectiveHpNote);
leaderInput.after(leaderName);
helperInput.after(helperName);
for (const node of [leaderName, helperName]) node.parentElement.classList.add("card-field");
for (const input of [leaderInput, helperInput]) input.addEventListener("input", updateCardNames);
updateCardNames();
teamFields.after(survivalWarning);
teamPanel.append(
  averageDamageField,
  teamDamageField,
  multiHitField,
  splitClericField,
  skillInputsField,
);
Promise.all([
  import("./team-shield.mjs"),
  fetch("data/card_shields.json").then((response) => (response.ok ? response.json() : {})),
  fetch("data/card_names.json").then((response) => (response.ok ? response.json() : {})),
])
  .then(([shieldMaths, data, names]) => {
    effectiveHpRange = shieldMaths.effectiveHpRange;
    explainEffectiveHp = shieldMaths.explainEffectiveHp;
    survivalCheck = shieldMaths.survivalAlert;
    puzzleFailCheck = shieldMaths.isPuzzleFail;
    damageCheck = shieldMaths.survivalDamage;
    cardShields = data || {};
    cardNames = names || {};
    updateCardNames();
    teamHpInput.dispatchEvent(new Event("input"));
  })
  .catch(() => {});

function cardNumberInput(id, text, key) {
  const label = document.createElement("label");
  label.htmlFor = id;
  label.className = document.querySelector('label[for="team-hp"]')?.className || "";
  label.textContent = text;
  const input = document.createElement("input");
  Object.assign(input, { id, type: "number", min: "1", step: "1", inputMode: "numeric", placeholder: "Optional" });
  input.className = teamHpInput.className;
  input.value = window.localStorage.getItem(key) || "";
  input.addEventListener("input", () => {
    if (input.value.trim() === "") window.localStorage.removeItem(key);
    else window.localStorage.setItem(key, input.value);
    teamHpInput.dispatchEvent(new Event("input"));
  });
  return [label, input];
}

function cardSource(role, input) {
  const value = input.value.trim();
  if (!value) return null;
  const card = Number(value);
  const entry = cardNames[String(card)];
  const name = typeof entry === "string" ? entry : entry?.name_en || entry?.name || null;
  return { role, card, name, shields: cardShields[String(card)] || [] };
}

// The card's name under its number box; blank when the box is empty.
function cardNameText(input) {
  const value = input.value.trim();
  if (!value) return "";
  const entry = cardNames[String(Number(value))];
  const name = typeof entry === "string" ? entry : entry?.name_en || entry?.name || "";
  return name || (Object.keys(cardNames).length ? "Unknown card" : "");
}

function updateCardNames() {
  for (const [input, node] of [[leaderInput, leaderName], [helperInput, helperName]]) {
    node.textContent = cardNameText(input);
    node.hidden = !node.textContent;
  }
}

function shieldSource(role, input) {
  const text = input.value.trim();
  const pct = Number(text);
  if (!text || !(pct > 0) || pct > 100) return null;
  return { role, card: null, shields: [{ pct }] };
}

// L awakenings: 5% each, added together; counted only when the checkbox is on.
function lAwakeningSource() {
  const count = Math.max(0, Math.floor(Number(lAwakeningsInput.value) || 0));
  if (!lAwakeningsCheck.checked || !count) return null;
  const n = Math.min(count, 19);
  return shieldSource(`L awakenings (${n} × 5%)`, { value: String(n * 5) });
}

function hpBuff(input) {
  const match = /^(\d+(?:\.\d+)?)\s*[x×]?$/i.exec(input.value.trim());
  const value = match ? Number(match[1]) : NaN;
  return value > 0 ? value : null;
}

// HP buffs multiply team HP, rounded down; shields then apply to the buffed HP.
function buffedHp(raw, multiplier) {
  return raw === null || multiplier === null ? raw : Math.floor(raw * multiplier + 1e-6);
}

function showEffectiveHp(raw, sources, loopingBuff = null, larger = null) {
  const explain = (hp, list) => (explainEffectiveHp && list.length ? explainEffectiveHp(hp, list) : []);
  const hpLine = (label, mult) => `${label}: ${raw.toLocaleString("en-US")} × ${mult} = ${buffedHp(raw, mult).toLocaleString("en-US")} HP`;
  const lines = [];
  if (raw !== null && loopingBuff !== null) lines.push(hpLine("Looping HP buff", loopingBuff));
  lines.push(...explain(buffedHp(raw, loopingBuff), sources));
  if (larger) {
    const extra = [];
    if (raw !== null && larger.buff !== null) extra.push(hpLine("Larger HP buff", larger.buff));
    extra.push(...explain(larger.hp, larger.sources).filter((line) => !lines.includes(line)));
    if (extra.length) lines.push(`For big hits, with the ${largerWhat.replace(/^Larger/, "larger")} instead:`, ...extra);
  }
  // Only the results show; the working sits in the hover tooltip.
  const result = (hp, list) => {
    const range = effectiveHpRange ? effectiveHpRange(hp ?? 1, list.flatMap((source) => source.shields)) : null;
    if (!range) return null;
    const shield = range.lowPct ? `${range.lowPct}% shield` : "no shield";
    if (hp === null) return shield;
    const value = Number.isFinite(range.low) ? range.low.toLocaleString("en-US") : "no damage taken";
    return `${value} (${shield})`;
  };
  const summary = [];
  if (lines.length) {
    const main = result(buffedHp(raw, loopingBuff), sources);
    if (main) summary.push(`${raw === null ? "Shield" : "Effective HP"}: ${main}`);
    if (larger) {
      const big = result(larger.hp, larger.sources);
      if (big) summary.push(`Big hits, with ${largerWhat.replace(/^Larger/, "larger")}: ${big}`);
    }
  }
  const working = element("div", "effective-hp-working");
  working.setAttribute("role", "tooltip");
  working.append(...lines.map((line) => element("div", "effective-hp-step", line)));
  effectiveHpNote.removeAttribute("title");
  effectiveHpNote.tabIndex = summary.length ? 0 : -1;
  effectiveHpNote.classList.toggle("has-working", summary.length > 0);
  effectiveHpNote.replaceChildren(
    ...summary.map((line) => element("div", "effective-hp-line", line)),
    ...(summary.length ? [working] : []),
  );
}

function selectedTeamHp() {
  const raw = rawTeamHp();
  const cards = [cardSource("Leader", leaderInput), cardSource("Helper", helperInput)].filter(Boolean);
  const looping = shieldSource("Looping shield", loopingInput);
  const larger = shieldSource("Larger shield", largerInput);
  const loopingBuff = hpBuff(loopingHpInput);
  const largerBuff = hpBuff(largerHpInput);
  const lAwake = lAwakeningSource();
  const sources = [...cards, looping, lAwake].filter(Boolean);
  // Larger buffs replace their looping twin on big hits; a looping one with no larger twin stays up.
  const largerSources = larger || largerBuff !== null ? [...cards, larger || looping, lAwake].filter(Boolean) : null;
  largerWhat = larger && largerBuff !== null ? "Larger shield and HP buff" : larger ? "Larger shield" : "Larger HP buff";
  const loopingHp = buffedHp(raw, loopingBuff);
  const largerHp = buffedHp(raw, largerBuff ?? loopingBuff);
  const lowest = (hp, list) => (hp === null || !effectiveHpRange
    ? null
    : effectiveHpRange(hp, list.flatMap((source) => source.shields)).low);
  largerEffectiveHp = largerSources ? lowest(largerHp, largerSources) : null;
  showEffectiveHp(raw, sources, loopingBuff, largerSources ? { buff: largerBuff, hp: largerHp, sources: largerSources } : null);
  return lowest(loopingHp, sources) ?? loopingHp;
}

function rawTeamHp() {
  const value = Number(teamHpInput.value);
  return teamHpInput.value.trim() !== "" && Number.isFinite(value) && value > 0
    ? value
    : null;
}

const parseDamage = parseBillions;

function teamDamage() {
  const team = {};
  for (const [name, input] of teamDamageInputs) {
    const value = parseBillions(input.value);
    if (value !== null) team[name] = value;
  }
  return Object.keys(team).length ? team : null;
}

function teamTotal(team) {
  return Object.values(team || {}).reduce((sum, value) => sum + value, 0);
}

function teamColors() {
  return new Set(Object.keys(teamDamage() || {}));
}

function unreadableTeamInputs() {
  return [...teamDamageInputs]
    .filter(([, input]) => input.value.trim() !== "" && parseBillions(input.value) === null)
    .map(([name]) => name);
}

function syncAverageFromTeam() {
  const label = teamTotalLabel(teamDamage());
  averageDamageInput.style.display = label ? "none" : "";
  averageDamageTotal.style.display = label ? "" : "none";
  averageDamageTotal.textContent = label || "";
  if (!label) {
    averageDamageInput.value = window.localStorage.getItem(AVERAGE_DAMAGE_KEY) || "";
  }
}

function saveTeamDamage() {
  const saved = {};
  for (const [name, input] of teamDamageInputs) {
    if (input.value.trim() !== "") saved[name] = input.value.trim();
  }
  if (Object.keys(saved).length) {
    window.localStorage.setItem(TEAM_DAMAGE_KEY, JSON.stringify(saved));
  } else {
    window.localStorage.removeItem(TEAM_DAMAGE_KEY);
  }
}

function loadTeamDamage() {
  let saved = {};
  try {
    saved = JSON.parse(window.localStorage.getItem(TEAM_DAMAGE_KEY) || "{}") || {};
  } catch {
    saved = {};
  }
  for (const [name, input] of teamDamageInputs) {
    input.value = typeof saved[name] === "string" ? saved[name] : "";
  }
}

function formatMultiple(value) {
  return Number.isInteger(value) ? String(value) : value.toFixed(1);
}

function alertForAction(action, floor, teamHp) {
  if (SHOW_MEDIAN) return legacyAlertForAction(action, floor, teamHp);
  if (action.severity === "execute") return "Execute";
  if (teamHp === null || !survivalCheck) return null;
  const enemy = (floor.enemies || []).find((e) => (e.actions || []).includes(action));
  if (puzzleFailCheck && puzzleFailCheck(action, enemy?.actions || [])) return null;
  const result = survivalCheck(actionDamage(action, floor), teamHp, isBigHit(action) ? largerEffectiveHp : null, Boolean(floor.halves_max_hp));
  return result === "Larger shield needed" ? `${largerWhat} needed` : result;
}

// Only a big hit (the build's large flag: 2x+ the median normal hit) may be answered with the larger shield.
function isBigHit(action) {
  return action.severity === "large";
}

function actionDamage(action, floor) {
  const enemy = (floor.enemies || []).find((e) => (e.actions || []).includes(action));
  if (damageCheck) return damageCheck(action, enemy?.actions || []);
  const hits = [action.hit, action.enraged_hit].filter(Number.isFinite);
  return hits.length ? Math.max(...hits) : null;
}

// Every big hit in the dungeon by floor, shown even while the median lines are hidden.
function renderBigHitList(container, data) {
  container.hidden = false;
  container.replaceChildren(element("strong", "", "Big hits"));
  let count = 0;
  for (const floor of data.floors || []) {
    const hits = new Set();
    for (const enemy of floor.enemies || []) {
      for (const action of enemy.actions || []) {
        if (!isBigHit(action) || !Number.isFinite(action.hit)) continue;
        hits.add(`${formatNumber(action.hit)} (${action.when || "Preemptive"})`);
      }
    }
    if (!hits.size) continue;
    count += hits.size;
    container.append(element("div", "big-hit-line", `${floor.label}: ${[...hits].join(", ")}`));
  }
  if (!count) container.append(element("p", "muted", "No big hits in this dungeon."));
}

// The enrage move can exist only in the floor's tags when the primary source left it out
// (Tenkyū Floor 15's all-parts-break ×1.3 comes from Altema alone).
function floorEnrageReasons(floor, ratio) {
  const reasons = [];
  for (const tag of floor?.tags || []) {
    if (tag.name !== "Enrage" && tag.name !== "Enemy ATK up") continue;
    for (const variant of tag.variants || []) {
      const details = variant.details || [];
      const matches = details.some((detail) => {
        const m = /^[×x](\d+(?:\.\d+)?)$/.exec(detail);
        return m && Math.abs(Number(m[1]) - ratio) <= ratio * 0.01;
      });
      if (!matches) continue;
      const when = variant.when || variant.timing || "";
      reasons.push(`${when ? `${when}: ` : ""}${tag.name} (${details.join(" - ")})`);
    }
  }
  return [...new Set(reasons)];
}

function enemyOf(floor, action) {
  return (floor.enemies || []).find((enemy) => (enemy.actions || []).includes(action)) || null;
}

// "hit", or "enraged hit (when: the enrage move)" when the damage checked is the enraged one.
function hitWord(action, enemy, damage, floor = null) {
  const normal = Number.isFinite(action.normal_hit) ? action.normal_hit : action.hit;
  const enraged = Boolean(action.already_enraged)
    || (Number.isFinite(action.enraged_hit) && action.enraged_hit > normal && damage >= action.enraged_hit);
  const kind = action.severity === "large" ? "large hit" : "normal hit";
  if (!enraged) return kind;
  const atkUp = new Set(["Enrage", "Enemy ATK up"]);
  const tagName = (tag) => (typeof tag === "string" ? tag : tag?.name);
  // Name only the ATK-up move whose multiplier explains this hit (enraged / normal).
  const multiplier = (text) => Number((/[×x](\d+(?:\.\d+)?)/.exec(text || "") || [])[1]);
  const movers = (enemy?.actions || [])
    .filter((other) => other !== action && (other.tags || []).some((tag) => atkUp.has(tagName(tag))));
  const ratio = action.already_enraged ? null : damage / normal;
  const matching = ratio === null
    ? (movers.length === 1 ? movers : [])
    : movers.filter((other) => Math.abs(multiplier(other.text) - ratio) <= ratio * 0.01);
  const why = matching.map((other) => `${other.when || "Preemptive"}: ${other.text}`);
  if (!why.length && ratio !== null) why.push(...floorEnrageReasons(floor, ratio));
  return why.length ? `enraged ${kind} (${[...new Set(why)].join("; ")})` : `enraged ${kind}`;
}

function renderSurvivalWarning(data, teamHp) {
  const worst = new Map();
  for (const floor of data.floors || []) {
    for (const enemy of floor.enemies || []) {
      for (const action of enemy.actions || []) {
        if (alertForAction(action, floor, teamHp) !== "Can't survive") continue;
        const damage = actionDamage(action, floor);
        const current = worst.get(floor.label);
        if (!current || damage > current.damage) worst.set(floor.label, { damage, floor, big: isBigHit(action), action });
      }
    }
  }
  survivalWarning.hidden = worst.size === 0;
  if (!worst.size) {
    survivalWarning.replaceChildren();
    return;
  }
  const lines = [...worst].map(([label, { damage, floor, big, action }]) => {
    const useLarger = big && largerEffectiveHp !== null;
    const limit = useLarger ? largerEffectiveHp : teamHp;
    const withWhat = useLarger ? `with the ${largerWhat.replace(/^Larger/, "larger")}` : "with your current shields";
    const hp = floor.halves_max_hp ? limit / 2 : limit;
    const halved = floor.halves_max_hp ? " (max HP halved)" : "";
    return element("div", "survival-warning-line", `${label}: ${formatNumber(damage)} ${hitWord(action, enemyOf(floor, action), damage, floor)} ≥ ${formatNumber(hp)} effective HP ${withWhat}${halved}`);
  });
  survivalWarning.replaceChildren(element("strong", "", "Hits you can't survive"), ...lines);
}

function legacyAlertForAction(action, floor, teamHp) {
  const hit = action.hit;
  if (!Number.isFinite(hit)) return null;
  if (action.severity === "execute") return "Execute";
  if (action.severity === "large") {
    const multiple = Number.isFinite(action.severity_multiple)
      ? `${formatMultiple(action.severity_multiple)}× normal-hit median`
      : "";
    if (teamHp !== null) {
      const threshold = floor.halves_max_hp ? teamHp / 2 : teamHp;
      if (hit >= threshold) {
        return multiple ? `Shield needed (${multiple})` : "Shield needed";
      }
    }
    return multiple
      ? `Large hit (additional shield may be needed; ${multiple})`
      : "Large hit (additional shield may be needed)";
  }
  if (teamHp !== null) {
    const threshold = floor.halves_max_hp ? teamHp / 2 : teamHp;
    return hit >= threshold ? "Shield needed" : null;
  }
  return null;
}

function formatEffectDetail(detail) {
  return detail
    .replace(/\bfor (\d+) turns\b/g, (_, count) => {
      return `${count} ${count === "1" ? "turn" : "turns"}`;
    })
    .replace(/^for /, "")
    .replace(/ \((?:percentage|amount) unspecified\)/, "");
}

function formatEffectDetails(details) {
  return (details || []).map(formatEffectDetail).join("; ");
}

function isDamageCapValue(name, detail) {
  return name === DAMAGE_CAP_TAG && detail.startsWith("cap ");
}

function damageCapValues(name, details) {
  return [...new Set(
    (details || [])
      .filter((detail) => isDamageCapValue(name, detail))
      .map((detail) => `to ${detail.slice(4)}`),
  )];
}

const MECHANIC_DISPLAY_NAMES = {
  "Move-time change": "Move time",
  "Your RCV down": "Reduce RCV",
  "Status immunity": "Status shield",
};

function displayMechanicName(name) {
  if (name === DAMAGE_CAP_TAG) return "Damage cap changed";
  return MECHANIC_DISPLAY_NAMES[name] || name;
}

function visibleEffectDetails(name, details) {
  return [
    ...damageCapValues(name, details),
    ...(details || []).filter((detail) => !isDamageCapValue(name, detail)),
  ];
}

function allTagDetails(tag) {
  return [
    ...(tag?.details || []),
    ...(tag?.variants || []).flatMap((variant) => variant.details || []),
  ];
}

function actionDetailText(action) {
  if (Array.isArray(action.details) && action.details.length) return action.details.join(", ");
  return /\(([^)]*)\)/.exec(action.text || "")?.[1] || "";
}

function unresolvedEffectVariantIndexes(variants) {
  const unresolved = new Set();
  for (let first = 0; first < variants.length; first += 1) {
    for (let second = first + 1; second < variants.length; second += 1) {
      const left = variants[first];
      const right = variants[second];
      const sameEnemies =
        JSON.stringify([...(left.enemies || [])].sort()) ===
        JSON.stringify([...(right.enemies || [])].sort());
      if (
        left.when === right.when &&
        sameEnemies &&
        JSON.stringify(left.details || []) !== JSON.stringify(right.details || [])
      ) {
        unresolved.add(first);
        unresolved.add(second);
      }
    }
  }
  return unresolved;
}

function formatEffectVariants(
  tagName,
  effect,
  hideDamageVoidThreshold = true,
) {
  const grouped = new Map();
  const variants = effect?.variants || [];
  const unresolvedVariants = unresolvedEffectVariantIndexes(variants);
  for (const [index, variant] of variants.entries()) {
    const details = (variant.details || []).filter((detail) => {
      const isDamageVoidThreshold =
        /^\d+(?:\.\d+)?(?:K|M|B|T)? or more$/i.test(detail);
      return !(
        (hideDamageVoidThreshold && tagName === "Damage void" && isDamageVoidThreshold) ||
        isDamageCapValue(tagName, detail)
      );
    });
    const capValue = damageCapValues(tagName, variant.details).join(", ");
    const enemyLabel = variant.enemies?.length
      ? `on ${variant.enemies.join(", ")}`
      : null;
    const parts = [
      capValue,
      variant.when,
      formatEffectDetails(details),
      enemyLabel,
    ].filter((part) => part && part !== "Unknown timing");
    const text = parts.join(" · ");
    if (!text) continue;
    if (!grouped.has(text)) {
      grouped.set(text, { sources: new Set(), unresolved: false });
    }
    const group = grouped.get(text);
    group.unresolved ||= unresolvedVariants.has(index);
    for (const source of variant.sources || []) group.sources.add(source);
  }
  const formatted = [...grouped].map(([text, group]) => {
    const sourceList = [...group.sources].sort();
    return DEBUG_MODE && group.unresolved && sourceList.length
      ? `${text} (${sourceList.join(", ")})`
      : text;
  });
  if (effect?.not_reported_for?.length) {
    formatted.push(`Not reported for ${effect.not_reported_for.join(", ")}`);
  }
  return formatted;
}

function formatAlternativeAttributeAbsorb(effect, floor) {
  const variantsByEnemy = new Map();
  const variants = effect?.variants || [];
  const unresolvedVariants = unresolvedEffectVariantIndexes(variants);
  for (const [index, variant] of variants.entries()) {
    for (const enemy of variant.enemies || []) {
      if (!variantsByEnemy.has(enemy)) variantsByEnemy.set(enemy, []);
      variantsByEnemy.get(enemy).push({ index, variant });
    }
  }
  if (!variantsByEnemy.size) return null;

  const enemyOrder = new Map(
    (floor.enemies || []).map((enemy, index) => [enemy.name, index]),
  );
  const enemyDetails = [...variantsByEnemy]
    .sort(([first], [second]) =>
      (enemyOrder.get(first) ?? Number.MAX_SAFE_INTEGER) -
      (enemyOrder.get(second) ?? Number.MAX_SAFE_INTEGER),
    )
    .map(([enemy, variants]) => {
      const formatted = [...variants]
        .sort(
          (first, second) =>
            Number((second.variant.details || []).some((detail) => !detail.startsWith("for "))) -
            Number((first.variant.details || []).some((detail) => !detail.startsWith("for "))),
        )
        .map(({ index, variant }) => {
          const duration = (variant.details || [])
            .find((detail) => detail.startsWith("for "))
            ?.replace(/^for /, "");
          const colors = (variant.details || [])
            .filter((detail) => !detail.startsWith("for "))
            .join(", ");
          const sources =
            DEBUG_MODE && unresolvedVariants.has(index) && variant.sources?.length
              ? ` (${variant.sources.join(", ")})`
              : "";
          if (colors && duration) {
            return `${colors} (${duration})${sources}`;
          }
          return `${[colors, duration].filter(Boolean).join(" ")}${sources}`;
        });
      return `${enemy}: ${formatted.join("; ")}`;
    });
  const total = (floor.enemies || []).length;
  const notReported = effect.not_reported_for?.length
    ? `; not reported for ${effect.not_reported_for.join(", ")}`
    : "";
  return `${variantsByEnemy.size}/${total} possible enemies have Attribute absorb — ${
    enemyDetails.join("; ")
  }${notReported}`;
}

function renderRules(data) {
  const container = document.getElementById("dungeon-rules");
  container.replaceChildren();
  if (data.rules?.battles !== null && data.rules?.battles !== undefined) {
    container.append(element("span", "rule-chip", `${data.rules.battles} battles`));
  }
  if (data.rules?.stamina !== null && data.rules?.stamina !== undefined) {
    container.append(element("span", "rule-chip", `${data.rules.stamina} stamina`));
  }
  for (const note of data.rules?.notes || []) {
    container.append(element("span", "rule-chip", note));
  }
}

function primarySourceName(data) {
  return data.sources?.[0]?.name || "";
}

function floorActions(floor) {
  return (floor.enemies || []).flatMap((enemy) => enemy.actions || []);
}

function isPreemptiveWhen(when) {
  return !when || when === "Preemptive";
}

function isPreemptiveAction(action) {
  return action.timing_kind === "preemptive" || isPreemptiveWhen(action.when);
}

function isAfterPuzzleLesson(action) {
  return (
    PUZZLE_LESSON_TIMING_KINDS.has(action.timing_kind) ||
    PUZZLE_LESSON_WHENS.has(action.when)
  );
}

function isPuzzleLessonFloor(floor) {
  return floorActions(floor).some(isAfterPuzzleLesson);
}

function actionTagNames(action) {
  return (action.tags || []).map((tag) =>
    typeof tag === "string" ? tag : tag?.name,
  );
}

function puzzleFloorTag(tag, actions) {
  if (PUZZLE_EXEMPT_TAGS.has(tag.name)) return tag;
  if (tag.variants?.length) {
    const variants = tag.variants.filter(
      (variant) => !isPreemptiveWhen(variant.when),
    );
    return variants.length ? { ...tag, variants } : null;
  }
  const tagged = actions.filter((action) =>
    actionTagNames(action).includes(tag.name),
  );
  return tagged.length && tagged.every(isPreemptiveAction) ? null : tag;
}

function withoutPuzzleEffects(floor) {
  if (!isPuzzleLessonFloor(floor)) return floor;
  const actions = floorActions(floor);
  const tags = (floor.tags || [])
    .map((tag) => puzzleFloorTag(tag, actions))
    .filter(Boolean);
  return {
    ...floor,
    tags,
    halves_max_hp:
      Boolean(floor.halves_max_hp) &&
      tags.some((tag) => tag.name === "Max HP halved"),
  };
}

function withoutPuzzleLessonEffects(data) {
  const floors = (data.floors || []).map(withoutPuzzleEffects);
  const summary = {};
  for (const [tag, labels] of Object.entries(data.summary || {})) {
    const kept = (labels || []).filter((label) => {
      const floor = floors.find((entry) => entry.label === label);
      return !floor || (floor.tags || []).some((entry) => entry.name === tag);
    });
    if (kept.length) summary[tag] = kept;
  }
  return { ...data, floors, summary };
}

function effectDuration(details) {
  let longest = null;
  for (const detail of details || []) {
    const match = /^for (\d+) turns?$/.exec(detail);
    if (match) longest = Math.max(longest ?? 0, Number(match[1]));
  }
  return longest;
}

function floorAppear(floor) {
  return Number.isInteger(floor.appear) && floor.appear > 0 ? floor.appear : null;
}

function floorHp(floor) {
  const enemies = floor.enemies || [];
  const hps = enemies
    .map((enemy) => enemy.hp)
    .filter((hp) => Number.isFinite(hp) && hp > 0)
    .sort((first, second) => second - first);
  if (hps.length === 0) return null;
  const total = (values) => values.reduce((sum, hp) => sum + hp, 0);
  const appear = floorAppear(floor);
  if (appear !== null && appear < hps.length) return total(hps.slice(0, appear));
  if (appear !== null && enemies.length === 1) return hps[0] * appear;
  return total(hps);
}

function floorLargestHp(floor) {
  const hps = (floor.enemies || [])
    .map((enemy) => enemy.hp)
    .filter((hp) => Number.isFinite(hp) && hp > 0);
  return hps.length ? Math.max(...hps) : null;
}

function countedEnemies(floor) {
  const all = floor.enemies || [];
  const withHp = all
    .filter((enemy) => Number.isFinite(enemy.hp) && enemy.hp > 0)
    .sort((first, second) => second.hp - first.hp);
  if (withHp.length === 0) return null;
  const appear = floorAppear(floor);
  let picked = withHp;
  if (appear !== null && appear < withHp.length) {
    picked = withHp.slice(0, appear);
  } else if (appear !== null && all.length === 1) {
    picked = Array(appear).fill(withHp[0]);
  }
  return picked.map((enemy) => ({
    hp: enemy.hp,
    attributes: enemyAttributes(enemy),
    halved: halvedAttributes(enemy.traits),
  }));
}

function floorAbsorb(floor) {
  const tag = (floor.tags || []).find((entry) => entry.name === "Attribute absorb");
  if (!tag) return { colors: [], turns: 0 };
  const variants = tag.variants?.length
    ? tag.variants
    : [{ when: "Preemptive", details: tag.details || [] }];
  const colors = new Set();
  let turns = 0;
  for (const variant of variants) {
    if (!isPreemptiveWhen(variant.when)) continue;
    const found = (variant.details || [])
      .flatMap((detail) => detail.split(/,\s*/))
      .map((name) => name.trim())
      .filter((name) => ATTRIBUTES.has(name));
    if (found.length === 0) continue;
    for (const color of found) colors.add(color);
    turns = Math.max(turns, effectDuration(variant.details) ?? MAX_TURNS_PER_FLOOR);
  }
  return { colors: [...colors], turns };
}

function hasResolve(floor) {
  if ((floor.tags || []).some((tag) => RESOLVE_TAGS.has(tag.name))) return true;
  return (floor.enemies || []).some((enemy) =>
    (enemy.traits || []).some((trait) => /resolve/i.test(trait)),
  );
}

function invadeFloorNumbers(floor) {
  if (Array.isArray(floor.invade_floors) && floor.invade_floors.length) {
    return [...new Set(floor.invade_floors.filter(Number.isInteger))];
  }
  const match = /Floors?\s+([\d,\s]+)/.exec(floor.label || "");
  if (!match) return [];
  return [...new Set(
    match[1]
      .split(",")
      .map((part) => Number(part.trim()))
      .filter((number) => Number.isInteger(number) && number > 0),
  )];
}

function invadeScenarios(data) {
  const numbered = (data.floors || []).filter((floor) =>
    Number.isInteger(floor.number),
  );
  const scenarios = [{ invadeFloor: null, floors: numbered }];
  for (const invader of data.floors || []) {
    if (Number.isInteger(invader.number)) continue;
    for (const number of invadeFloorNumbers(invader)) {
      scenarios.push({
        invadeFloor: number,
        floors: [
          ...numbered.filter((floor) => floor.number !== number),
          {
            ...invader,
            number,
            label: `Floor ${number}`,
            assumedLabel: invader.label,
          },
        ],
      });
    }
  }
  return scenarios;
}

function unplacedInvades(data) {
  return (data.floors || []).filter(
    (floor) =>
      !Number.isInteger(floor.number) && invadeFloorNumbers(floor).length === 0,
  );
}

function buildTimeline(floors, averageDamage, team = null, multiHit = false) {
  const timeline = new Map();
  const assumed = [];
  const stalled = [];
  const ordered = floors
    .filter((floor) => Number.isInteger(floor.number))
    .sort((first, second) => first.number - second.number);
  let nextTurn = 1;
  let previousNumber = 0;
  for (const floor of ordered) {
    if (timeline.has(floor.number)) continue;
    nextTurn +=
      Math.max(0, floor.number - previousNumber - 1) * DEFAULT_TURNS_PER_FLOOR;
    let turns = DEFAULT_TURNS_PER_FLOOR;
    const minimum = hasResolve(floor) ? MIN_TURNS_WITH_RESOLVE : 1;
    if (team) {
      const enemies = countedEnemies(floor);
      if (enemies === null) {
        assumed.push(floor.assumedLabel || floor.label);
      } else {
        const absorb = floorAbsorb(floor);
        const results = multiHit
          ? enemies.map((enemy) => floorTurns([enemy], team, absorb, MAX_TURNS_PER_FLOOR))
          : [floorTurns(enemies, team, absorb, MAX_TURNS_PER_FLOOR)];
        const result = {
          turns: Math.max(...results.map((entry) => entry.turns)),
          capped: results.some((entry) => entry.capped),
        };
        turns = Math.max(minimum, result.turns);
        if (result.capped) stalled.push(floor.assumedLabel || floor.label);
      }
    } else if (averageDamage !== null) {
      const hp = multiHit ? floorLargestHp(floor) : floorHp(floor);
      if (hp === null) {
        assumed.push(floor.assumedLabel || floor.label);
      } else {
        turns = Math.min(
          MAX_TURNS_PER_FLOOR,
          Math.max(minimum, Math.ceil(hp / averageDamage)),
        );
      }
    }
    timeline.set(floor.number, { start: nextTurn, turns });
    nextTurn += turns;
    previousNumber = floor.number;
  }
  return { timeline, assumed, stalled };
}

function affectsTeamColors(colors, hitColors) {
  const ATTRIBUTES = ["Fire", "Water", "Wood", "Light", "Dark"];
  const KNOWN = [...ATTRIBUTES, "Heart", "Jammer", "Poison", "Mortal poison", "Bomb"];
  const named = colors.flatMap((color) => color.split(/,\s*/)).map((color) => color.trim());
  if (named.some((color) => !KNOWN.includes(color))) return true;
  return named.some((color) => ATTRIBUTES.includes(color) && hitColors.has(color));
}

function skillPlanHitColors() {
  const colors = [];
  for (const [name, input] of teamDamageInputs) {
    const typed = input.value.trim();
    if (typed === "") continue;
    const value = parseDamage(typed);
    if (value !== null && value > 0) colors.push(name);
  }
  return colors.length ? new Set(colors) : null;
}

function skillNeedsForFloor(floor, plan, hitColors = null) {
  const needs = [];
  for (const tag of floor.tags || []) {
    if (!plan.mechanics.includes(tag.name)) continue;
    const variants = tag.variants?.length
      ? tag.variants
      : [{ when: "Preemptive", details: tag.details || [] }];
    for (const variant of variants) {
      const when = variant.when || "Preemptive";
      const timing = when === "Unknown timing" ? "" : when;
      const colors = (variant.details || []).filter(
        (detail) => !detail.startsWith("for "),
      );
      if (hitColors && (plan.colors || plan.details) && colors.length && !affectsTeamColors(colors, hitColors)) continue;
      let what = plan.mechanics.length > 1 ? tag.name : "";
      const shown = (plan.colors || plan.details) && colors.length ? colors.join(", ") : "";
      if (shown) what = what ? `${what} (${shown})` : shown;
      const reason = [timing, what].filter(Boolean).join(": ");
      needs.push({
        reason,
        preemptive: when === "Preemptive",
        skippable: when !== "Preemptive" && when !== "Unknown timing",
        duration: effectDuration(variant.details),
        colors,
      });
    }
  }
  return needs;
}

function skillNeedTurns(floors, plan, timeline, hitColors = null) {
  const turns = new Map();
  for (const floor of floors) {
    const span = Number.isInteger(floor.number)
      ? timeline.get(floor.number)
      : null;
    if (!span) continue;
    const needs = skillNeedsForFloor(floor, plan, hitColors).filter(
      (need) => !(span.turns === 1 && need.skippable),
    );
    if (needs.length === 0) continue;
    const floorEnd = span.start + span.turns - 1;
    for (const need of needs) {
      const first = span.start + (need.preemptive ? 0 : Math.min(1, span.turns - 1));
      let last = first;
      if (plan.lasting) {
        last = need.duration === null
          ? floorEnd
          : Math.max(first, Math.min(floorEnd, first + need.duration - 1));
      }
      for (let turn = first; turn <= last; turn += 1) {
        if (!turns.has(turn)) {
          turns.set(turn, {
            floor,
            floorTurn: turn - span.start + 1,
            reasons: new Set(),
          });
        }
        if (need.reason) turns.get(turn).reasons.add(need.reason);
      }
    }
  }

  return turns;
}

function buildSkillPlan(floors, plan, timeline, hitColors = null) {
  const turns = skillNeedTurns(floors, plan, timeline, hitColors);
  const runs = [];
  for (const turn of [...turns.keys()].sort((first, second) => first - second)) {
    const entry = turns.get(turn);
    const current = runs[runs.length - 1];
    if (plan.lasting && current && turn === current.end + 1) {
      current.end = turn;
      current.endFloor = entry.floor;
    } else {
      runs.push({
        start: turn,
        end: turn,
        startFloor: entry.floor,
        startFloorTurn: entry.floorTurn,
        endFloor: entry.floor,
        reasons: [...entry.reasons],
      });
    }
  }
  return runs;
}

function parseTurns(text) {
  const match = /^\s*(\d+)\s*$/.exec(String(text ?? ""));
  const value = match ? Number(match[1]) : null;
  return value && value > 0 ? value : null;
}

function readSkills() {
  const known = new Set(SKILL_MECHANICS.map((entry) => entry.mechanic));
  return savedSkills
    .map((skill, index) => {
      const cooldown = parseTurns(skill.cooldown);
      const mechanics = (skill.mechanics || []).filter((mechanic) => known.has(mechanic));
      if (cooldown === null || mechanics.length === 0) return null;
      return {
        name: String(skill.name || "").trim() || `Skill ${index + 1}`,
        mechanics,
        cooldown,
        lasts: skillLasting(skill) ? parseTurns(skill.lasts) ?? 1 : 1,
      };
    })
    .filter(Boolean);
}

function mechanicPlan(mechanic) {
  const plan = [...SKILL_PLANS, ...SPLIT_CLERIC_PLANS].find((entry) =>
    entry.mechanics.includes(mechanic),
  );
  return { ...plan, mechanics: [mechanic] };
}

function simulateSkills(floors, timeline, hitColors, skills) {
  const mechanics = [...new Set(skills.flatMap((skill) => skill.mechanics))];
  const needs = new Map(
    mechanics.map((mechanic) => [
      mechanic,
      skillNeedTurns(floors, mechanicPlan(mechanic), timeline, hitColors),
    ]),
  );
  const turns = [...new Set([...needs.values()].flatMap((map) => [...map.keys()]))].sort(
    (first, second) => first - second,
  );
  const readyAt = skills.map(() => 1);
  const coveredUntil = new Map();
  const lastMiss = new Map();
  const misses = [];
  for (const turn of turns) {
    const needed = mechanics.filter((mechanic) => needs.get(mechanic).has(turn));
    let open = needed.filter((mechanic) => (coveredUntil.get(mechanic) ?? 0) < turn);
    while (open.length) {
      let best = -1;
      let bestHits = 0;
      skills.forEach((skill, index) => {
        if (readyAt[index] > turn) return;
        const hits = skill.mechanics.filter((mechanic) => open.includes(mechanic)).length;
        if (hits === 0) return;
        if (
          best === -1 ||
          hits > bestHits ||
          (hits === bestHits && skill.mechanics.length < skills[best].mechanics.length)
        ) {
          best = index;
          bestHits = hits;
        }
      });
      if (best === -1) break;
      const used = skills[best];
      readyAt[best] = turn + used.cooldown;
      for (const mechanic of used.mechanics) {
        const until = mechanicPlan(mechanic).lasting ? turn + used.lasts - 1 : turn;
        coveredUntil.set(mechanic, Math.max(coveredUntil.get(mechanic) ?? 0, until));
      }
      open = open.filter((mechanic) => !used.mechanics.includes(mechanic));
    }
    for (const mechanic of needed) {
      if (!open.includes(mechanic)) {
        lastMiss.delete(mechanic);
        continue;
      }
      const continuing = mechanicPlan(mechanic).lasting && lastMiss.get(mechanic) === turn - 1;
      lastMiss.set(mechanic, turn);
      if (continuing) continue;
      const entry = needs.get(mechanic).get(turn);
      const soonest = skills
        .map((skill, index) => ({ skill, at: readyAt[index] }))
        .filter((holder) => holder.skill.mechanics.includes(mechanic))
        .sort((first, second) => first.at - second.at)[0];
      misses.push({
        mechanic,
        turn,
        floor: entry.floor,
        floorTurn: entry.floorTurn,
        reasons: [...entry.reasons],
        skill: soonest.skill.name,
        shortBy: soonest.at - turn,
      });
    }
  }
  return misses;
}

function skillShortfalls(scenarios, plan, hitColors, skills) {
  const checked = plan.mechanics.filter((mechanic) =>
    skills.some((skill) => skill.mechanics.includes(mechanic)),
  );
  if (checked.length === 0) return null;
  const union = { ...plan, mechanics: [...new Set(skills.flatMap((skill) => skill.mechanics))] };
  const seen = new Map();
  for (const scenario of scenarios) {
    for (const floors of oneOfFloorChoices(scenario.floors, union)) {
      for (const miss of simulateSkills(floors, scenario.timeline, hitColors, skills)) {
        if (!checked.includes(miss.mechanic)) continue;
        const reasons = miss.reasons.length ? ` — ${miss.reasons.join("; ")}` : "";
        const invader = scenario.invadeFloor == null ? "" : ` (invader on Floor ${scenario.invadeFloor})`;
        const prefix = plan.mechanics.length > 1 ? `${miss.mechanic}: ` : "";
        const back = `${miss.skill} back in ${miss.shortBy} ${miss.shortBy === 1 ? "turn" : "turns"}`;
        const text = `${prefix}${miss.floor.label}, turn ${miss.floorTurn}${reasons}: no skill ready (${back})${invader}`;
        if (!seen.has(text)) seen.set(text, miss.turn);
      }
    }
  }
  const lines = [...seen].sort((first, second) => first[1] - second[1]).map(([text]) => text);
  return { lines, checked };
}

function withSkillCheck(items, plan, scenarios, hitColors, skills) {
  if (!items[0]?.text.startsWith("First needed")) return items;
  const check = skillShortfalls(scenarios, plan, hitColors, skills);
  if (!check) return items;
  const kept = check.checked.length === plan.mechanics.length
    ? items.filter((item) => !/^(Cooldown ≤|Longest effect|Needed once)/.test(item.text))
    : items.slice();
  const limit = 8;
  const count = check.lines.length;
  const line = count === 0
    ? { text: "Your skills cover it every time it's needed" }
    : {
        text: `Not covered ${count} ${count === 1 ? "time" : "times"}`,
        sub: [
          ...check.lines.slice(0, limit).map((text) => ({ text })),
          ...(count > limit ? [{ text: `…and ${count - limit} more` }] : []),
        ],
      };
  kept.splice(1, 0, line);
  return kept;
}

function longestRun(runs) {
  return runs.reduce((best, run) =>
    run.end - run.start > best.end - best.start ? run : best,
  );
}

function tightestGap(runs) {
  let tightest = null;
  for (let index = 1; index < runs.length; index += 1) {
    const before = runs[index - 1];
    const after = runs[index];
    const gap = after.start - before.start;
    if (tightest === null || gap < tightest.gap) {
      tightest = {
        gap,
        from: before.startFloor,
        fromFloorTurn: before.startFloorTurn,
        fromReasons: before.reasons,
        to: after.startFloor,
        toFloorTurn: after.startFloorTurn,
        reasons: after.reasons,
      };
    }
  }
  return tightest;
}

function oneOfOptions(floor, plan) {
  const enemies = floor.enemies || [];
  if (!floor.one_of || enemies.length < 2) return null;
  const relevant = (floor.tags || []).filter((tag) => plan.mechanics.includes(tag.name));
  if (relevant.length === 0) return null;
  const owners = (tag, variant) =>
    enemies.filter((enemy) =>
      (enemy.actions || []).some(
        (action) =>
          (action.tags || []).includes(tag.name) &&
          (action.when || "Preemptive") === (variant.when || "Preemptive"),
      ),
    );
  const options = new Map();
  for (const enemy of enemies) {
    const tags = (floor.tags || [])
      .map((tag) => {
        if (!plan.mechanics.includes(tag.name) || !tag.variants?.length) return tag;
        const variants = tag.variants.filter((variant) => {
          const owned = owners(tag, variant);
          return owned.length === 0 || owned.includes(enemy);
        });
        return variants.length ? { ...tag, variants } : null;
      })
      .filter(Boolean);
    const key = JSON.stringify(
      tags
        .filter((tag) => plan.mechanics.includes(tag.name))
        .map((tag) => [tag.name, tag.variants || tag.details || []]),
    );
    if (!options.has(key)) options.set(key, { ...floor, tags });
  }
  return options.size > 1 ? [...options.values()] : null;
}

function oneOfFloorChoices(floors, plan, limit = 256) {
  let combos = [floors];
  floors.forEach((floor, index) => {
    const options = oneOfOptions(floor, plan);
    if (!options) return;
    const next = [];
    for (const combo of combos) {
      for (const option of options) {
        if (next.length >= limit) break;
        const copy = combo.slice();
        copy[index] = option;
        next.push(copy);
      }
    }
    combos = next;
  });
  return combos;
}

function worstCaseSkillPlan(scenarios, plan, hitColors = null) {
  const worst = { first: null, longest: null, tightest: null };
  for (const scenario of scenarios) {
    const { invadeFloor } = scenario;
    for (const floors of oneOfFloorChoices(scenario.floors, plan)) {
      const runs = buildSkillPlan(floors, plan, scenario.timeline, hitColors);
      if (runs.length === 0) continue;
      if (!worst.first || runs[0].start < worst.first.run.start) {
        worst.first = { run: runs[0], invadeFloor };
      }
      if (plan.lasting) {
        const run = longestRun(runs);
        if (
          !worst.longest ||
          run.end - run.start > worst.longest.run.end - worst.longest.run.start
        ) {
          worst.longest = { run, invadeFloor };
        }
      }
      const gap = tightestGap(runs);
      if (gap && (!worst.tightest || gap.gap < worst.tightest.gap)) {
        worst.tightest = { ...gap, invadeFloor };
      }
    }
  }
  return worst;
}

function unplacedInvadeLabels(floors, plan) {
  const labels = [];
  for (const floor of floors) {
    const needs = skillNeedsForFloor(floor, plan);
    if (needs.length === 0) continue;
    const colors = plan.colors
      ? [...new Set(needs.flatMap((need) => need.colors))]
      : [];
    labels.push(
      colors.length ? `${floor.label} - ${colors.join(", ")}` : floor.label,
    );
  }
  return labels;
}

function formatFloorSpan(first, last) {
  return first === last
    ? first.label
    : `Floors ${first.number}–${last.number}`;
}

function withInvaderNote(items, invadeFloor) {
  const all = [...items];
  if (invadeFloor !== null) all.push(`invader on Floor ${invadeFloor}`);
  return all.length ? ` (${all.join("; ")})` : "";
}

function formatSkillPlanLine(plan, worst, unplacedLabels) {
  const invader = (number) =>
    number === null || number === undefined ? "" : ` (invader on Floor ${number})`;
  const moment = (floor, turn, reasons = []) =>
    `${floor.label}, turn ${turn}${reasons.length ? ` — ${reasons.join("; ")}` : ""}`;
  const turnsText = (count) => `${count} ${count === 1 ? "turn" : "turns"}`;
  if (!worst.first) {
    return [{ text: unplacedLabels.length ? `Only on ${unplacedLabels.join("; ")}` : "Not needed" }];
  }
  const items = [];
  const { run: first, invadeFloor: firstInvade } = worst.first;
  items.push({
    text: `First needed: ${moment(first.startFloor, first.startFloorTurn, first.reasons)}${invader(firstInvade)}`,
  });
  if (plan.lasting && worst.longest) {
    const { run, invadeFloor } = worst.longest;
    items.push({
      text: `Longest effect: ${turnsText(run.end - run.start + 1)} (${formatFloorSpan(run.startFloor, run.endFloor)})${invader(invadeFloor)}`,
    });
  }
  if (worst.tightest) {
    const t = worst.tightest;
    items.push({
      text: `Cooldown ≤ ${turnsText(t.gap)}${invader(t.invadeFloor)}`,
      sub: [
        { text: moment(t.from, t.fromFloorTurn, t.fromReasons || []) },
        { text: moment(t.to, t.toFloorTurn, t.reasons || []) },
      ],
    });
  } else {
    items.push({ text: "Needed once" });
  }
  if (unplacedLabels.length) {
    items.push({ text: `Also on ${unplacedLabels.join("; ")}` });
  }
  return items;
}

function skillPlanList(items) {
  const list = element("ul", "skill-plan-items");
  for (const item of items) {
    const entry = element("li", "", item.text);
    if (item.sub?.length) entry.append(skillPlanList(item.sub));
    list.append(entry);
  }
  return list;
}

function updateSkillPlan() {
  skillPlanLines.replaceChildren();
  if (!currentDungeon) return;
  const team = teamDamage();
  const hitColors = skillPlanHitColors();
  const skills = readSkills();
  const typed = averageDamageInput.value.trim();
  const averageDamage = team ? teamTotal(team) : parseDamage(typed);
  const scenarios = invadeScenarios(currentDungeon).map((scenario) => ({
    ...scenario,
    ...buildTimeline(scenario.floors, averageDamage, team, multiHitInput.checked),
  }));
  const assumed = [...new Set(scenarios.flatMap((scenario) => scenario.assumed))];
  const stalled = [...new Set(scenarios.flatMap((scenario) => scenario.stalled))];
  const unplaced = unplacedInvades(currentDungeon);
  const unreadable = unreadableTeamInputs();
  const notes = [];
  if (hitColors) {
    notes.push(
      `Attribute absorb and Unmatchable count only moves that hit ${[...hitColors].join(", ")}.`,
    );
  }
  if (unreadable.length) {
    notes.push(
      `Couldn't read the ${unreadable.join(", ")} damage (enter a whole number of billions, like 12), so it is left out.`,
    );
  }
  if (averageDamage === null) {
    notes.push(
      typed === ""
        ? `Assumes every floor takes ${DEFAULT_TURNS_PER_FLOOR} turns. Enter average damage to count turns from enemy HP.`
        : `Couldn't read that damage (enter a whole number of billions, like 35), so every floor is assumed to take ${DEFAULT_TURNS_PER_FLOOR} turns.`,
    );
  } else {
    if (team) {
      notes.push(
        "Turns on a floor use your damage by attribute against each enemy's attribute (main above 50% HP, sub at or below): Fire > Wood > Water > Fire is ×2 / ×0.5, Light and Dark ×2 against each other, and an enemy that takes half damage from an attribute halves it.",
        "A colour in a preemptive Attribute absorb counts as 0 damage while the absorb lasts.",
      );
    } else {
      notes.push(`Turns on a floor = ${multiHitInput.checked ? "its toughest enemy's HP" : "its total enemy HP"} ÷ ${formatNumber(averageDamage)}, rounded up.`);
    }
    if (multiHitInput.checked) {
      notes.push("Your damage hits every enemy at once, so a floor takes as many turns as its toughest enemy needs.");
    }
    notes.push(
      `Floors with resolve or super resolve take at least ${MIN_TURNS_WITH_RESOLVE} turns.`,
      "Effects that aren't preemptive are left out on floors cleared in 1 turn.",
    );
    if (assumed.length) {
      notes.push(
        `No HP for ${assumed.join(", ")}: assumed ${DEFAULT_TURNS_PER_FLOOR} turns.`,
      );
    }
  }
  if (scenarios.length > 1) {
    notes.push(
      "The invader is tried on each floor it can appear on, in place of that floor's enemies; each line shows the worst case.",
    );
  }
  if (unplaced.length) {
    notes.push("Invaders with no known floor are not counted in the turns.");
  }
  if (Object.keys(skills).length) {
    notes.push("Each skill with a cooldown is charged when you enter the dungeon and used on the first turn something it covers is needed. Using it covers everything it's ticked for, for its Lasts turns, and it's ready again after its cooldown. When several are ready, the one covering the most open needs is used; on a tie, the one that does the fewest other things.");
  }
  skillPlanNote.textContent = notes.join(" ");
  if (averageDamage !== null && stalled.length) {
    const warning = element("p", "skill-plan-line skill-plan-stall");
    warning.append(
      element("strong", "", "Can't clear in time:"),
      ` ${stalled.join(", ")} (counted as ${MAX_TURNS_PER_FLOOR} turns)`,
    );
    skillPlanLines.append(warning);
  }
  for (const plan of activeSkillPlans()) {
    const block = element("div", "skill-plan-line");
    block.append(
      element("strong", "", plan.title),
      skillPlanList(
        withSkillCheck(
          formatSkillPlanLine(plan, worstCaseSkillPlan(scenarios, plan, hitColors), unplacedInvadeLabels(unplaced, plan)),
          plan,
          scenarios,
          hitColors,
          skills,
        ),
      ),
    );
    skillPlanLines.append(block);
  }
}

function applySummaryRisks() {
  const colors = teamColors();
  for (const item of document.querySelectorAll("#critical-summary li[data-mechanic]")) {
    let details = [];
    try {
      details = JSON.parse(item.dataset.details || "[]");
    } catch {
      details = [];
    }
    item.classList.toggle(
      "team-risk",
      affectsTeam(item.dataset.mechanic, details, colors),
    );
  }
}

function renderCriticalSummary(data) {
  const container = document.getElementById("critical-summary");
  container.replaceChildren();
  const summary = data.summary || {};
  const groupedMechanics = new Set(SUMMARY_GROUPS.flatMap((group) => group.mechanics));
  const groups = [
    ...SUMMARY_GROUPS,
    {
      title: "Other mechanics",
      mechanics: Object.keys(summary).filter((tag) => !groupedMechanics.has(tag)),
    },
  ];
  if (Object.keys(summary).length === 0) {
    container.append(element("p", "muted", "No critical mechanics found."));
    return;
  }
  container.append(skillPlanSection);
  updateSkillPlan();
  for (const group of groups) {
    const mechanics = group.mechanics.filter((tag) => summary[tag]?.length);
    if (mechanics.length === 0) continue;
    const section = element("section", "summary-section");
    section.append(element("h3", "", group.title));
    const grid = element("div", "summary-grid");
    for (const tag of mechanics) {
      const item = element("div", "summary-item");
      const mechanicName = displayMechanicName(tag);
      const button = element("button", "summary-mechanic", mechanicName);
      button.type = "button";
      button.dataset.mechanic = tag;
      button.setAttribute("aria-label", `Toggle ${mechanicName} floor filter`);
      button.setAttribute("aria-controls", "floors-list");
      button.setAttribute("aria-pressed", String(selectedMechanics.has(tag)));
      button.addEventListener("click", () => selectMechanic(tag));
      item.append(button);
      const floorList = element("ul", "summary-floor-list");
      for (const label of summary[tag]) {
        const floor = (data.floors || []).find((entry) => entry.label === label);
        const effect = floor?.tags?.find((entry) => entry.name === tag);
        const variants = formatEffectVariants(tag, effect);
        const fallbackDetails = tag === "Damage void"
          ? []
          : visibleEffectDetails(tag, effect?.details);
        const alternativeAbsorb =
          tag === "Attribute absorb" && floor?.one_of
            ? formatAlternativeAttributeAbsorb(effect, floor)
            : null;
        const details = alternativeAbsorb || (variants.length
          ? variants.join("; ")
          : formatEffectDetails(fallbackDetails));
        const floorLabel = floor?.one_of && !alternativeAbsorb
          ? `${label} (${floor.appear} of ${(floor.enemies || []).length} possible enemies)`
          : label;
        const entry = element(
          "li",
          "",
          details ? `${floorLabel} — ${details}` : `${floorLabel} — ${mechanicName}`,
        );
        entry.dataset.mechanic = tag;
        entry.dataset.details = JSON.stringify(allTagDetails(effect));
        floorList.append(entry);
      }
      item.append(floorList);
      grid.append(item);
    }
    section.append(grid);
    container.append(section);
  }
  selectAllMechanicsButton.disabled = Object.keys(summary).length === 0;
  syncMechanicControls();
  applySummaryRisks();
}

function selectMechanic(mechanic) {
  if (selectedMechanics.has(mechanic)) {
    selectedMechanics.delete(mechanic);
  } else {
    selectedMechanics.add(mechanic);
  }
  syncMechanicControls();
  if (currentDungeon) renderFloors(currentDungeon);
}

function syncMechanicControls() {
  for (const button of document.querySelectorAll(".summary-mechanic")) {
    button.setAttribute(
      "aria-pressed",
      String(selectedMechanics.has(button.dataset.mechanic)),
    );
  }
  const allSelected =
    currentDungeon !== null &&
    Object.keys(currentDungeon.summary || {}).length > 0 &&
    [...document.querySelectorAll(".summary-mechanic")].every((button) =>
      selectedMechanics.has(button.dataset.mechanic),
    );
  selectAllMechanicsButton.setAttribute("aria-pressed", String(allSelected));
}

function renderHitSummary(data) {
  const container = document.getElementById("hit-summary");
  container.replaceChildren();
  const teamHp = selectedTeamHp();
  if (!SHOW_MEDIAN) {
    renderBigHitList(container, data);
    const heading = container.previousElementSibling;
    if (heading && /^H[1-6]$/.test(heading.tagName)) heading.hidden = true;
    renderSurvivalWarning(data, teamHp);
    return;
  }
  const byFloor = new Map();
  if (Number.isFinite(data.normal_hit_baseline) && data.normal_hit_baseline > 0) {
    container.append(
      element(
        "p",
        "muted",
        `Median normal-hit baseline ${formatNumber(data.normal_hit_baseline)} · large hits ≥2× baseline · non-enraged executes >4× · enraged hits ≥2× stay visible as large hits`,
      ),
    );
  }
  const progression = data.damage_progression || {};
  if ((progression.ranges || []).length) {
    container.append(
      element(
        "p",
        "muted",
        `Normal-hit damage progression (enraged, execute, and anomalously low preemptive hits excluded; ranges split at changes over ${formatMultiple(progression.range_change_multiple)}×):`,
      ),
    );
    for (const range of progression.ranges) {
      let label = `${range.label} median damage ${formatNumber(range.median_hit)}`;
      if (Number.isFinite(range.min_hit) && Number.isFinite(range.max_hit)) {
        label += ` · range ${formatNumber(range.min_hit)}–${formatNumber(range.max_hit)}`;
      }
      if (Number.isFinite(range.increase_multiple)) {
        label += ` · increase ${formatMultiple(range.increase_multiple)}× from previous range (${formatNumber(range.increase_from_hit)})`;
      }
      container.append(element("p", "", label));
    }
    for (const floor of progression.missing_floors || []) {
      container.append(
        element(
          "p",
          "muted",
          `Floor ${floor}: No attacks found in data.`,
        ),
      );
    }
    for (const floor of progression.excluded_floors || []) {
      const hits = (floor.hits || []).map(formatNumber).join(", ");
      container.append(
        element(
          "p",
          "muted",
          `${floor.label}: ${hits} preemptive damage excluded as anomalously low before shields and team transformations.`,
        ),
      );
    }
    if (Number.isFinite(progression.invade_median_hit)) {
      container.append(
        element(
          "p",
          "",
          `Invade median damage ${formatNumber(progression.invade_median_hit)}`,
        ),
      );
    }
  }
  for (const floor of data.floors || []) {
    for (const enemy of floor.enemies || []) {
      for (const action of enemy.actions || []) {
        if (action.severity !== "large") continue;
        const threshold = floor.halves_max_hp ? teamHp / 2 : teamHp;
        if (teamHp !== null && action.hit < threshold) continue;
        if (Number.isFinite(action.hit)) {
          const current = byFloor.get(floor.label);
          if (!current || action.hit > current.hit) {
            byFloor.set(floor.label, {
              hit: action.hit,
              multiple: action.severity_multiple,
            });
          }
        }
      }
    }
  }
  if (byFloor.size === 0) {
    const message = teamHp === null
      ? "No large hits identified."
      : "No large hits exceed the current Team HP threshold.";
    container.append(element("p", "muted", message));
    return;
  }
  for (const [floor, hit] of byFloor) {
    const multiple = Number.isFinite(hit.multiple)
      ? `${formatMultiple(hit.multiple)}× normal-hit median`
      : null;
    const alertName = teamHp === null
      ? `Large hit${multiple ? ` (${multiple}; additional shield may be needed)` : " (additional shield may be needed)"}`
      : `Shield needed${multiple ? ` (${multiple})` : ""}`;
    container.append(element("p", "", `${alertName} · ${floor} · ${formatNumber(hit.hit)} damage`));
  }
}

function plainTagPhrases(tag) {
  const phrases = [];
  for (const variant of tag?.variants || []) {
    if (!variant.text) return [];
    const when = variant.when && variant.when !== "Unknown timing" ? `${variant.when} · ` : "";
    const on = variant.enemies?.length ? ` on ${variant.enemies.join(", ")}` : "";
    phrases.push(`${when}${variant.text}${on}`);
  }
  const unique = [...new Set(phrases)];
  if (unique.length && tag?.not_reported_for?.length) {
    unique.push(`Not reported for ${tag.not_reported_for.join(", ")}`);
  }
  return unique;
}

function renderFloorTags(tags, primary) {
  const list = element("div", "tag-list");
  const colors = teamColors();
  for (const tag of tags || []) {
    const classes = ["tag"];
    if (tag.critical) classes.push("critical");
    if (tag.name === "RCV void") classes.push("rcv-void");
    const foundBy = tag.sources || [];
    if (!foundBy.includes(primary)) classes.push("not-primary");
    const risky = affectsTeam(tag.name, allTagDetails(tag), colors);
    if (risky) classes.push("team-risk");
    const unresolvedVariants = unresolvedEffectVariantIndexes(tag.variants || []);
    const unresolvedSources = unresolvedVariants.size > 0;
    const variants = tag.critical || risky
      ? formatEffectVariants(tag.name, tag, false)
      : [];
    const displayName = displayMechanicName(tag.name);
    const fallbackDetails = visibleEffectDetails(tag.name, tag.details);
    let details = "";
    if (
      tag.critical ||
      risky ||
      ["Resolve", "Super resolve", "Reduce ATK", DAMAGE_CAP_TAG, "Move-time change", "Your RCV down"].includes(tag.name)
    ) {
      details = variants.length
        ? variants.join("; ")
        : formatEffectDetails(fallbackDetails);
    }
    const phrases = details ? plainTagPhrases(tag) : [];
    const badge = element(
      "span",
      classes.join(" "),
      phrases.length ? phrases.join("; ") : details ? `${displayName} · ${details}` : displayName,
    );
    if (DEBUG_MODE && foundBy.length && unresolvedSources) {
      const sourceNote = foundBy.includes(primary)
        ? `Found by: ${foundBy.join(", ")}`
        : `Not in ${primary}; found by: ${foundBy.join(", ")}`;
      badge.title = details ? `${sourceNote}; Details: ${details}` : sourceNote;
    } else if (details) {
      badge.title = `Details: ${details}`;
    }
    list.append(badge);
  }
  return list;
}

function enemyAttributes(enemy) {
  const list = Array.isArray(enemy.elements)
    ? enemy.elements
    : cardElements[String(enemy.card)];
  const [main, sub] = (list || []).filter((name) => ATTRIBUTES.has(name));
  if (!main) return [];
  return sub && sub !== main ? [main, sub] : [main];
}

function renderEnemySummary(enemy) {
  const section = element("section", "enemy-summary");
  const [main, sub] = enemyAttributes(enemy);
  if (main) {
    const first = ATTRIBUTE_COLORS[main];
    const second = ATTRIBUTE_COLORS[sub || main];
    section.classList.add("has-attribute");
    section.style.borderLeft = `5px solid rgb(${second})`;
    section.style.borderRight = `5px solid rgb(${first})`;
    section.style.background =
      `linear-gradient(90deg, rgba(${second}, 0.3) 0 50%, rgba(${first}, 0.3) 50% 100%)`;
    section.title = sub
      ? `${main} above 50% HP, ${sub} at 50% HP or below`
      : main;
  }
  const heading = element("div", "enemy-heading");
  heading.append(element("h4", "", enemy.name || "Unknown enemy"));
  const stats = element("div", "enemy-stats");
  if (main) {
    stats.append(
      element("span", "enemy-attribute", sub ? `${main} → ${sub} at ≤50% HP` : main),
    );
  }
  if (enemy.card !== null && enemy.card !== undefined) {
    stats.append(element("span", "", `Card ${enemy.card}`));
  }
  if (enemy.hp !== null && enemy.hp !== undefined) {
    stats.append(element("span", "", `HP ${formatNumber(enemy.hp)}`));
  }
  if (enemy.defense !== null && enemy.defense !== undefined) {
    stats.append(element("span", "", `DEF ${formatNumber(enemy.defense)}`));
  }
  const team = teamDamage();
  if (team) {
    const halved = halvedAttributes(enemy.traits);
    const above = effectiveDamage(team, main, [], halved);
    const below = effectiveDamage(team, sub || main, [], halved);
    const text = above === below
      ? `Your damage ${formatNumber(above)}`
      : `Your damage ${formatNumber(above)} → ${formatNumber(below)} at ≤50% HP`;
    stats.append(element("span", "enemy-team-damage", text));
  }
  heading.append(stats);
  section.append(heading);

  if ((enemy.parts || []).length) {
    const parts = element("div", "enemy-parts");
    for (const part of enemy.parts) {
      parts.append(element("div", "enemy-part", `[Part] ${part.name} HP ${formatNumber(part.hp)}`));
    }
    section.append(parts);
  }
  if ((enemy.traits || []).length) {
    section.append(element("p", "enemy-traits", enemy.traits.join(" · ")));
  }
  return section;
}

function sequenceLength(actions) {
  const orders = (actions || [])
    .map((action) => action.order)
    .filter((order) => Number.isFinite(order));
  return orders.length ? Math.max(...orders) : null;
}

function sequenceTitle(group) {
  for (const enemyGroup of group.enemies || []) {
    for (const action of enemyGroup.actions || []) {
      if (action.when) return action.when;
    }
  }
  return group.title;
}

function actionQualifier(action, groupKey, sequenceTotal) {
  if (groupKey === "sequence" && Number.isFinite(action.order)) {
    return sequenceTotal
      ? `Action ${action.order} of ${sequenceTotal}`
      : `Action ${action.order}`;
  }
  if (groupKey === "normal") {
    if (action.timing_kind === "random" || action.when === "One at random") {
      return Number.isFinite(action.order)
        ? `Random option ${action.order}`
        : "One at random";
    }
    const normalAction = /^Normal action (\d+)$/.exec(action.when || "");
    if (normalAction) return `Action ${normalAction[1]}`;
  }
  return "";
}

function renderAction(action, floor, teamHp, groupKey, sequenceTotal = null, colors = new Set()) {
  const alert = alertForAction(action, floor, teamHp);
  const alertClass = alert?.startsWith("Execute")
    ? "execute"
    : alert?.startsWith("Large hit")
      ? "large"
      : alert === "Can't survive"
        ? "cant-survive"
        : alert?.startsWith("Larger ")
          ? "larger-shield"
          : "";
  const row = element(
    "div",
    `action${alert ? " hit-alert" : ""}${alertClass ? ` ${alertClass}` : ""}`,
  );
  const copy = element("div", "action-copy");
  const qualifier = actionQualifier(action, groupKey, sequenceTotal);
  if (qualifier) copy.append(element("span", "action-when", qualifier));
  const text = actionTextForGroup(action, groupKey, DEBUG_MODE);
  const risky = actionTagNames(action).some((name) =>
    affectsTeam(name, [actionDetailText(action)], colors),
  );
  if (text) {
    const rcvVoid = actionTagNames(action).includes("RCV void");
    copy.append(element("span", `action-text${risky ? " team-risk" : ""}${rcvVoid ? " rcv-void" : ""}`, text));
  }
  if (DEBUG_MODE && action.source) {
    const source = element("span", "action-source", action.source);
    source.title = `Source: ${action.source}`;
    copy.append(source);
  }
  row.append(copy);
  if (action.hit !== null && action.hit !== undefined) {
    const normalHit = !action.already_enraged && Number.isFinite(action.normal_hit)
      ? action.normal_hit
      : action.hit;
    const enragedHit = action.already_enraged
      ? " (already enraged)"
      : Number.isFinite(action.enraged_hit)
      ? ` (enraged hit: ${formatNumber(action.enraged_hit)})`
      : "";
    const hitKind = action.severity === "execute" ? "" : isBigHit(action) ? "Big hit · " : "Normal hit · ";
    const hitLabel = `${alert ? `${alert} · ` : ""}${hitKind}${formatNumber(normalHit)} damage${enragedHit}`;
    const chip = element(
      "span",
      `hit-chip${alert ? " alert" : ""}${alertClass ? ` ${alertClass}` : ""}`,
      hitLabel,
    );
    row.append(chip);
  }
  return row;
}

function renderTimingGroups(floor, teamHp) {
  const container = element("div", "timing-groups");
  const colors = teamColors();
  for (const enemy of floor.enemies || []) {
    const enemySection = element("section", "enemy-timing-block");
    enemySection.append(renderEnemySummary(enemy));
    for (const group of groupFloorActions({ ...floor, enemies: [enemy] })) {
      const section = element("section", "timing-group");
      const title = group.key === "sequence" ? sequenceTitle(group) : group.title;
      section.append(element("h4", "", title));
      const actions = element("div", "enemy-actions");
      for (const enemyGroup of group.enemies) {
        const total = group.key === "sequence"
          ? sequenceLength(enemyGroup.actions)
          : null;
        for (const action of enemyGroup.actions) {
          actions.append(renderAction(action, floor, teamHp, group.key, total, colors));
        }
      }
      section.append(actions);
      enemySection.append(section);
    }
    container.append(enemySection);
  }
  return container;
}

function renderFloors(data) {
  const container = document.getElementById("floors-list");
  const teamHp = selectedTeamHp();
  const primary = primarySourceName(data);
  const floors = filterFloors(data.floors || [], selectedMechanics);
  floorFilter.hidden = selectedMechanics.size === 0;
  if (selectedMechanics.size > 0) {
    const selectedLabels = [...document.querySelectorAll(".summary-mechanic")]
      .filter((button) => selectedMechanics.has(button.dataset.mechanic))
      .map((button) => button.textContent);
    floorFilterStatus.textContent = formatFilterStatus(
      floors.length,
      new Set(selectedLabels),
    );
  }
  container.replaceChildren();
  for (const floor of floors) {
    const card = element("article", "floor-card");
    const header = element("div", "floor-header");
    const title = element("h3", "", floor.label);
    if (floor.appear !== null && floor.appear !== undefined) {
      const appearance = floor.one_of
        ? `${floor.appear} of ${(floor.enemies || []).length} possible enemies appears`
        : `${floor.appear} ${floor.appear === 1 ? "appears" : "appear"}`;
      title.textContent += ` · ${appearance}`;
    }
    header.append(title);
    header.append(renderFloorTags(floor.tags, primary));
    card.append(header);
    card.append(renderTimingGroups(floor, teamHp));
    container.append(card);
  }
  if (floors.length === 0) {
    container.append(element("p", "muted", "No floors match this mechanic."));
  }
}

function renderSources(data) {
  const container = document.getElementById("source-links");
  container.replaceChildren();
  for (const source of data.sources || []) {
    const url = safeHttpUrl(source.url);
    if (url) {
      const link = element("a", "", source.name);
      link.href = url;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      container.append(link);
    } else {
      container.append(element("span", "", source.name));
    }
  }
}

function renderDungeon(rawData) {
  const data = withoutPuzzleLessonEffects(rawData);
  currentDungeon = data;
  selectedMechanics = new Set();
  document.getElementById("dungeon-title").textContent = data.name_en;
  document.getElementById("dungeon-jp").textContent = data.name_jp || "";
  document.getElementById("build-date").textContent = `Built ${data.built}`;
  renderRules(data);
  renderCriticalSummary(data);
  renderHitSummary(data);
  renderFloors(data);
  renderSources(data);
  loadStatus.hidden = true;
  errorPanel.hidden = true;
  guideContent.hidden = false;
}

async function loadDungeon(entry) {
  if (!/^[a-z0-9-]+$/.test(entry.slug)) {
    throw new Error("The selected dungeon has an invalid slug.");
  }
  const suffix = DEBUG_MODE ? "-debug" : "";
  const response = await fetch(`data/${encodeURIComponent(entry.slug)}${suffix}.json`);
  if (!response.ok) throw new Error(`Could not load data for ${entry.name_en} (${response.status}).`);
  const data = await response.json();
  if (data.slug !== entry.slug) throw new Error("The selected dungeon data does not match the index.");
  renderDungeon(data);
  updateLocation(entry.slug);
}

async function start() {
  const response = await fetch("data/index.json");
  if (!response.ok) throw new Error(`Could not load the dungeon index (${response.status}).`);
  dungeonIndex = await response.json();
  if (!Array.isArray(dungeonIndex) || dungeonIndex.length === 0) {
    throw new Error("No dungeon data is available.");
  }
  for (const entry of dungeonIndex) {
    const option = element("option", "", entry.name_en);
    option.value = entry.slug;
    dungeonSelect.append(option);
  }

  cardElements = await fetch("data/card_elements.json")
    .then((reply) => (reply.ok ? reply.json() : {}))
    .catch(() => ({}));
  const savedHp = window.localStorage.getItem(STORAGE_KEY);
  if (savedHp && Number.isFinite(Number(savedHp)) && Number(savedHp) > 0) {
    teamHpInput.value = savedHp;
  }
  const savedDamage = window.localStorage.getItem(AVERAGE_DAMAGE_KEY);
  if (savedDamage && parseDamage(savedDamage) !== null) {
    averageDamageInput.value = savedDamage;
  }
  loadTeamDamage();
  syncAverageFromTeam();
  splitClericInput.checked = window.localStorage.getItem(SPLIT_CLERIC_KEY) === "1";
  const requestedSlug = new URL(window.location.href).searchParams.get("d");
  const selected = dungeonIndex.find((entry) => entry.slug === requestedSlug) || dungeonIndex[0];
  dungeonSelect.value = selected.slug;
  await loadDungeon(selected);
}

clearFloorFilter.addEventListener("click", () => {
  selectedMechanics = new Set();
  syncMechanicControls();
  if (currentDungeon) renderFloors(currentDungeon);
});

selectAllMechanicsButton.addEventListener("click", () => {
  selectedMechanics = allMechanics(currentDungeon?.summary || {});
  syncMechanicControls();
  if (currentDungeon) renderFloors(currentDungeon);
});

dungeonSelect.addEventListener("change", async () => {
  const entry = dungeonIndex.find((item) => item.slug === dungeonSelect.value);
  if (!entry) return;
  loadStatus.hidden = false;
  loadStatus.textContent = "Loading dungeon…";
  try {
    await loadDungeon(entry);
  } catch (error) {
    showError(error instanceof Error ? error.message : "Could not load the selected dungeon.");
  }
});

teamHpInput.addEventListener("input", (event) => {
  if (teamHpInput.value.trim() === "") {
    if (event.isTrusted) window.localStorage.removeItem(STORAGE_KEY);
  } else {
    if (event.isTrusted) window.localStorage.setItem(STORAGE_KEY, teamHpInput.value);
  }
  if (currentDungeon) {
    renderHitSummary(currentDungeon);
    renderFloors(currentDungeon);
  }
});

averageDamageInput.addEventListener("input", () => {
  if (averageDamageInput.style.display === "none") return;
  const typed = averageDamageInput.value.trim();
  if (typed === "") {
    window.localStorage.removeItem(AVERAGE_DAMAGE_KEY);
  } else {
    window.localStorage.setItem(AVERAGE_DAMAGE_KEY, typed);
  }
  updateSkillPlan();
});

for (const input of teamDamageInputs.values()) {
  input.addEventListener("input", () => {
    saveTeamDamage();
    syncAverageFromTeam();
    updateSkillPlan();
    applySummaryRisks();
    if (currentDungeon) renderFloors(currentDungeon);
  });
}

splitClericInput.addEventListener("change", () => {
  if (splitClericInput.checked) {
    window.localStorage.setItem(SPLIT_CLERIC_KEY, "1");
  } else {
    window.localStorage.removeItem(SPLIT_CLERIC_KEY);
  }
  updateSkillPlan();
});

start().catch((error) => {
  showError(error instanceof Error ? error.message : "Could not load dungeon data.");
});
