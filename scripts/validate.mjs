#!/usr/bin/env node
/**
 * Validates the game-audio plugin structure:
 * - plugin.json / marketplace.json parse and carry required fields
 * - every skill has SKILL.md with name + description frontmatter
 * - every command/agent has description (and name for agents) frontmatter
 * - marketplace lists the plugin with source "./"
 * Exits non-zero and prints every problem found.
 */
import { readFileSync, readdirSync, existsSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const problems = [];

function readJson(rel) {
  const path = join(root, rel);
  if (!existsSync(path)) {
    problems.push(`missing ${rel}`);
    return null;
  }
  try {
    return JSON.parse(readFileSync(path, "utf8"));
  } catch (err) {
    problems.push(`${rel} is not valid JSON: ${err.message}`);
    return null;
  }
}

function frontmatter(rel) {
  const path = join(root, rel);
  if (!existsSync(path)) {
    problems.push(`missing ${rel}`);
    return null;
  }
  const text = readFileSync(path, "utf8");
  const match = text.match(/^---\n([\s\S]*?)\n---\n/);
  if (!match) {
    problems.push(`${rel} has no YAML frontmatter block`);
    return null;
  }
  const fields = {};
  for (const line of match[1].split("\n")) {
    const kv = line.match(/^([\w-]+):\s*(.*)$/);
    if (kv) fields[kv[1]] = kv[2].trim();
  }
  return fields;
}

function requireFields(rel, fields, required) {
  if (!fields) return;
  for (const field of required) {
    if (!fields[field]) problems.push(`${rel} frontmatter is missing "${field}"`);
  }
}

// --- Manifests -------------------------------------------------------------
const plugin = readJson(".claude-plugin/plugin.json");
if (plugin) {
  for (const field of ["name", "version", "description", "license"]) {
    if (!plugin[field]) problems.push(`plugin.json is missing "${field}"`);
  }
  if (plugin.name !== "game-audio") {
    problems.push(`plugin.json name must be "game-audio", got "${plugin.name}"`);
  }
  if (!plugin.author?.name) problems.push("plugin.json is missing author.name");
}

const marketplace = readJson(".claude-plugin/marketplace.json");
if (marketplace) {
  if (!marketplace.name) problems.push("marketplace.json is missing name");
  if (!marketplace.owner?.name) problems.push("marketplace.json is missing owner.name");
  const entry = (marketplace.plugins ?? []).find((p) => p.name === "game-audio");
  if (!entry) {
    problems.push('marketplace.json does not list plugin "game-audio"');
  } else if (entry.source !== "./") {
    problems.push(`marketplace plugin source must be "./", got "${entry.source}"`);
  }
}

// --- Version sync ----------------------------------------------------------
// plugin.json, marketplace metadata + entry, and README must agree.
if (plugin && marketplace) {
  const versions = {
    "plugin.json": plugin.version,
    "marketplace metadata": marketplace.metadata?.version,
    "marketplace entry": (marketplace.plugins ?? [])
      .find((p) => p.name === "game-audio")?.version,
  };
  const distinct = new Set(Object.values(versions));
  if (distinct.size !== 1) {
    problems.push(`version mismatch: ${JSON.stringify(versions)}`);
  } else if (existsSync(join(root, "README.md"))) {
    const readme = readFileSync(join(root, "README.md"), "utf8");
    if (!readme.includes(`v${plugin.version}`)) {
      problems.push(`README.md does not mention v${plugin.version}`);
    }
    const changelog = readFileSync(join(root, "CHANGELOG.md"), "utf8");
    if (!changelog.includes(`## ${plugin.version}`)) {
      problems.push(`CHANGELOG.md has no ## ${plugin.version} entry`);
    }
  }
}

// --- Skills ----------------------------------------------------------------
const expectedSkills = [
  "game-sfx-synthesis",
  "game-music-composition",
  "roblox-audio",
  "audio-mixing-mastering",
  "adaptive-music-system",
  "first-principles-generation",
  "dsp-from-scratch",
  "sfx-identity",
  "leitmotif-biome-themes",
  "creature-vocalizations",
  "phoenix-soundlab",
];
for (const skill of expectedSkills) {
  const rel = `skills/${skill}/SKILL.md`;
  const fields = frontmatter(rel);
  requireFields(rel, fields, ["name", "description"]);
  if (fields && fields.name !== skill) {
    problems.push(`${rel} frontmatter name "${fields.name}" != folder "${skill}"`);
  }
}

// --- Commands --------------------------------------------------------------
for (const file of readdirSync(join(root, "commands"))) {
  if (!file.endsWith(".md")) continue;
  const rel = `commands/${file}`;
  requireFields(rel, frontmatter(rel), ["description", "argument-hint"]);
}

// --- Agents ----------------------------------------------------------------
for (const file of readdirSync(join(root, "agents"))) {
  if (!file.endsWith(".md")) continue;
  const rel = `agents/${file}`;
  const fields = frontmatter(rel);
  requireFields(rel, fields, ["name", "description"]);
  if (fields && fields.name !== file.replace(/\.md$/, "")) {
    problems.push(`${rel} frontmatter name "${fields.name}" != filename`);
  }
}

// --- Required docs ---------------------------------------------------------
for (const rel of [
  "README.md", "LICENSE", "CHANGELOG.md", "CONTRIBUTING.md",
  "examples/sfx_pack.py", "examples/midi_loop.py",
  "examples/chiptune_loop.py", "examples/MusicCrossfade.luau",
  "examples/dsp_lab.py",
  "examples/adaptive_music.py",
  "examples/mastering.py",
  "examples/listen.html",
  "skills/sfx-identity/SKILL.md",
  "commands/adaptive.md",
  "examples/biome_themes.py",
  "examples/creature_vocals.py",
  "examples/RobloxMixing.luau", "examples/band_gate.py",
  "skills/leitmotif-biome-themes/SKILL.md",
  "skills/creature-vocalizations/SKILL.md",
]) {
  if (!existsSync(join(root, rel))) problems.push(`missing ${rel}`);
}

// --- Roblox mixing example: claimed systems must be present ---------------
if (existsSync(join(root, "examples/RobloxMixing.luau"))) {
  const luau = readFileSync(join(root, "examples/RobloxMixing.luau"), "utf8");
  for (const token of [
    "SoundGroup", "CompressorSoundEffect", "EqualizerSoundEffect",
    "RollOffMode", "RollOffMaxDistance", "GLOBAL_VOICE_CAP",
    "DuckMusic", "DuckAmbience", "PreloadAsync",
    "PROTECTED_PRIORITY", "airAbsorption", "sliderFractions",
    "PlayCriticalCue", "SetOcclusion",
  ]) {
    if (!luau.includes(token)) {
      problems.push(`examples/RobloxMixing.luau is missing ${token}`);
    }
  }
}

// --- Medium-effort robustness ---------------------------------------------
// Every entry point must open with the execution contract (filled
// defaults + numbered checklist + anti-skip + gate + evidence table),
// README must carry effort guidance. Contract must sit near the top
// (right after frontmatter/title), not buried where medium effort
// would never reach it.
{
  const markers = [
    "Execution contract (medium-effort proof)",
    "Default parameters",
    "Numbered checklist",
    "Anti-skip rules",
    "GATE:",
    "Step | PASS/FAIL/N-A | Evidence",
    "Unverified:",
    "must actually run and pass",
  ];
  const entryPoints = [
    ...readdirSync(join(root, "commands")).filter((f) => f.endsWith(".md")).map((f) => `commands/${f}`),
    ...readdirSync(join(root, "agents")).filter((f) => f.endsWith(".md")).map((f) => `agents/${f}`),
    ...readdirSync(join(root, "skills")).map((d) => `skills/${d}/SKILL.md`),
  ];
  for (const rel of entryPoints) {
    if (!existsSync(join(root, rel))) { problems.push(`missing ${rel}`); continue; }
    const text = readFileSync(join(root, rel), "utf8");
    for (const marker of markers) {
      if (!text.includes(marker)) {
        problems.push(`${rel} missing execution-contract marker "${marker}"`);
      }
    }
    const head = text.split("\n").slice(0, 15).join("\n");
    if (!head.includes("Execution contract (medium-effort proof)")) {
      problems.push(`${rel} execution contract is not near the top (first 15 lines)`);
    }
    if (!/\| Parameter \| Default \|/.test(text)) {
      problems.push(`${rel} default-parameter table is not filled in`);
    }
    if (!/1\. \[ \]/.test(text)) {
      problems.push(`${rel} numbered checklist has no checkbox steps`);
    }
  }
  const readme = readFileSync(join(root, "README.md"), "utf8");
  for (const marker of ["Effort guidance", "Medium", "High", "Max", "execution contract"]) {
    if (!readme.includes(marker)) {
      problems.push(`README.md missing effort-guidance marker "${marker}"`);
    }
  }
}

// --- Sound identity systems (v1.7.0) --------------------------------------
// Claimed identity QA must exist in code, not just in prose: temporal
// fingerprint + RMS staging + blind separation in the generators,
// stingers/flux in adaptive music, equal-power/quantized/stems in
// the Luau crossfade, and the matching skill sections.
{
  const codeTokens = {
    "examples/sfx_pack.py": [
      "stage_rms", "trim_head", "TEMPORAL_CRITERIA", "separation_report",
      "flatness", "centr_early", "RMS_TARGETS", "toggleBlind",
      // v1.8.0 mix balance + hygiene + game-critical cues
      "mix_balance_report", "MIX_SCENES", "CUE_CHECKS", "de_rumble",
      "player_death", "land_thud", "pickup_item", "chest_open",
      "door_open", "checkpoint", "low_health_warning",
      "victory_fanfare", "infra", "ultra",
      // v1.9.0 VFX-synced spells + spectral shape + blind quiz
      "sakura_cast", "sakura_burst", "time_stop", "time_resume",
      "time_rewind", "spell_charge", "spell_release",
      "time_slow_loop", "VFX_SYNC", "vfx_sync_report", "rolloff85",
      "bandwidth", "zcr", "startQuiz", "answerQuiz",
      // v2.0.0 degraded blind + entropy/flux + distance sim + new sounds
      "blind_degradation_report", "roblox_distance_report", "entropy",
      "flux", "grapple_hook", "parry_clang", "crate_break",
      "dive_splash", "electric_zap", "earth_rumble", "boss_warning",
      "revive", "toggleQuizHard", "quizMisses",
    ],
    "examples/creature_vocals.py": [
      "RMS_TARGETS", "separation_report", "TEMPORAL_CRITERIA",
    ],
    "examples/adaptive_music.py": [
      "stinger_combat", "stinger_victory", "flux_energy", "stage_stereo",
      "transition_sim_report", "HYSTERESIS", "MIN_DWELL_BARS",
      "stinger_danger", "intensity_smoothing_report", "ATTACK_TAU",
      "RELEASE_TAU",
    ],
    "examples/mastering.py": [
      "true_peak", "true_peak_trim_db", "loudness_range_db",
    ],
    "examples/MusicCrossfade.luau": [
      "equalPowerFade", "PlayQuantized", "LoadStems", "SetIntensity",
      "PlayStinger", "SetIntensitySmoothed", "smoothedIntensity",
      "MIN_DWELL_BARS",
    ],
    "examples/RobloxMixing.luau": [
      "PlayCriticalCue", "SetOcclusion", "Occlusion",
    ],
  };
  for (const [rel, tokens] of Object.entries(codeTokens)) {
    if (!existsSync(join(root, rel))) { problems.push(`missing ${rel}`); continue; }
    const text = readFileSync(join(root, rel), "utf8");
    for (const token of tokens) {
      if (!text.includes(token)) problems.push(`${rel} is missing ${token}`);
    }
  }
  const commandTokens = {
    "commands/sfx.md": ["VFX-synced", "sync", "Degraded blind"],
    "commands/adaptive.md": ["Transition stability", "hysteresis", "Intensity smoothing"],
  };
  for (const [rel, tokens] of Object.entries(commandTokens)) {
    const text = readFileSync(join(root, rel), "utf8").toLowerCase();
    for (const token of tokens) {
      if (!text.includes(token.toLowerCase())) {
        problems.push(`${rel} is missing "${token}" section`);
      }
    }
  }
  const skillTokens = {
    "skills/sfx-identity/SKILL.md": ["Temporal fingerprint", "separation matrix", "blind", "Game-critical cues", "masking", "Spectral hygiene", "VFX-synced", "sakura", "rolloff85", "Degraded blind", "entropy"],
    "skills/creature-vocalizations/SKILL.md": ["Size loudness", "pure-vs-harsh"],
    "skills/adaptive-music-system/SKILL.md": ["Intensity identity", "stinger", "Transition simulation", "dwell", "Intensity smoothing", "danger"],
    "skills/roblox-audio/SKILL.md": ["Identity-preserving mix", "air absorption", "PlayCriticalCue", "occlusion", "distance identity"],
    "skills/audio-mixing-mastering/SKILL.md": ["Concurrent mix balance", "Cue-masking SNR", "headroom", "True peak", "Cue-first"],
  };
  for (const [rel, tokens] of Object.entries(skillTokens)) {
    const text = readFileSync(join(root, rel), "utf8").toLowerCase();
    for (const token of tokens) {
      if (!text.includes(token.toLowerCase())) {
        problems.push(`${rel} is missing "${token}" section`);
      }
    }
  }
}


// --- PhoenixSuite soundlab (v2.1.0) ---------------------------------------
// Astra AUDIO.md + soundlab.py. Not auditioned; removing markers/code or
// shipping clipped/DC/seam-broken metrics must break validation.
{
  const markers = [
    ["skills/phoenix-soundlab/SKILL.md",
      ["Cue sheet", "integrated phase", "soundlab.py", "Not",
       "auditioned", "blind", "LUFS", "full.wav"]],
    ["skills/phoenix-soundlab/references/AUDIO.md",
      ["communicate an event", "Phoenix minimum", "BS.1770",
       "Never play it alongside"]],
    ["examples/soundlab.py",
      ["SR=48000", "def burst", "def noise", "def effect", "audio.json"]],
  ];
  for (const [rel, needles] of markers) {
    if (!existsSync(join(root, rel))) { problems.push(`missing ${rel}`); continue; }
    const text = readFileSync(join(root, rel), "utf8");
    for (const needle of needles)
      if (!text.includes(needle)) problems.push(`${rel} missing "${needle}"`);
  }
  const report = readJson("examples/phoenix_audio/audio.json");
  if (report) {
    if (report.rate !== 48000) problems.push("phoenix audio rate must be 48000");
    const names = Object.keys(report.metrics ?? {});
    for (const need of ["roar","hit","click","explosion","magic","bed","pulse","motif","full"])
      if (!names.includes(need)) problems.push(`phoenix audio missing ${need}`);
    for (const [name, m] of Object.entries(report.metrics ?? {})) {
      if (!(m.peak_dbfs <= 0 && m.peak_dbfs > -30))
        problems.push(`phoenix ${name} peak out of range ${m.peak_dbfs}`);
      if (!(Math.abs(m.dc) < 0.001)) problems.push(`phoenix ${name} DC ${m.dc}`);
      if (!(m.seam_step < 0.005)) problems.push(`phoenix ${name} seam ${m.seam_step}`);
      if (!existsSync(join(root, `examples/phoenix_audio/${name}.wav`)))
        problems.push(`missing examples/phoenix_audio/${name}.wav`);
    }
    for (const stem of ["bed","pulse","motif","full"])
      if (report.metrics?.[stem]?.samples !== 384000)
        problems.push(`phoenix stem ${stem} must be 384000 samples`);
    // click fixture gate from AUDIO.md: >50% power at 1-4k (band index 3)
    if (!(report.metrics?.click?.band_percent?.[3] > 50))
      problems.push("phoenix click 1-4k power must exceed 50%");
  }
}

// --- Report ----------------------------------------------------------------
if (problems.length > 0) {
  console.error(`✗ ${problems.length} problem(s):`);
  for (const problem of problems) console.error(`  - ${problem}`);
  process.exit(1);
}
console.log(
  `✓ game-audio plugin valid: manifests OK, ${expectedSkills.length} skills, ` +
    `${readdirSync(join(root, "commands")).filter((f) => f.endsWith(".md")).length} commands, ` +
    `${readdirSync(join(root, "agents")).filter((f) => f.endsWith(".md")).length} agents, frontmatter complete.`,
);
