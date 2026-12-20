#!/usr/bin/env node
/**
 * Mutation self-test for scripts/validate.mjs: copy the plugin to a
 * temp dir, break one contract at a time, and require the validator
 * to FAIL. A validator that passes broken code manufactures
 * confidence. Run: node scripts/selftest.mjs
 * Copies are hardlinked when possible (fast, no 39 MB WAV copies);
 * mutated files are unlinked before writing so the real tree is
 * never modified through a hardlink.
 */
import { cpSync, mkdtempSync, readFileSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { spawnSync } from "node:child_process";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const firstSkill = readdirSync(join(root, "skills")).sort()[0];
const cases = [
  [".claude-plugin/plugin.json",
    (s) => s.replace(/"version":\s*"[^"]+"/, '"version": "0.0.0"'),
    "version mismatch vs marketplace/README/CHANGELOG"],
  [`skills/${firstSkill}/SKILL.md`,
    (s) => s.replace(/^description:.*$/m, ""),
    "skill missing description frontmatter"],
  [".claude-plugin/marketplace.json",
    (s) => s.replace(/"version":\s*"[^"]+"/, '"version": "0.0.0"'),
    "marketplace version mismatch"],
];

function copyTree(dir) {
  const link = spawnSync("cp", ["-al", root + "/.", dir], { encoding: "utf8" });
  if (link.status !== 0) cpSync(root, dir, { recursive: true, filter: (s) => !s.includes("/.git") });
}
function runValidator(dir) {
  return spawnSync("node", [join(dir, "scripts", "validate.mjs"), "--quick"], { encoding: "utf8" });
}

let failures = 0;
// Positive control: the clean tree must pass, or "mutations caught"
// would be meaningless (a validator that always fails catches all).
{
  const dir = mkdtempSync(join(tmpdir(), "game-audio-selftest-clean-"));
  try {
    copyTree(dir);
    if (runValidator(dir).status === 0) console.log("✓ positive control: clean tree passes");
    else { failures += 1; console.error("✗ positive control FAILED: clean tree does not pass"); }
  } finally { rmSync(dir, { recursive: true, force: true }); }
}
for (const [rel, mutate, label] of cases) {
  const dir = mkdtempSync(join(tmpdir(), "game-audio-selftest-"));
  try {
    copyTree(dir);
    const path = join(dir, rel);
    const mutated = mutate(readFileSync(path, "utf8"));
    rmSync(path); // break any hardlink before writing
    writeFileSync(path, mutated);
    if (runValidator(dir).status === 0) {
      failures += 1;
      console.error(`✗ mutation NOT caught: ${label} (${rel})`);
    } else console.log(`✓ mutation caught: ${label}`);
  } finally { rmSync(dir, { recursive: true, force: true }); }
}
if (failures) { console.error(`✗ self-test failed (${failures})`); process.exit(1); }
console.log("✓ validator self-test passed (mutations caught, clean tree passes).");
