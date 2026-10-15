#!/usr/bin/env node
// Offline checks: no provider calls, installs or application side effects.
import assert from 'node:assert/strict';
import { existsSync, readdirSync, readFileSync, statSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const errors = [];
function checkLocalLink(file, raw) {
  let target = raw.trim().replace(/^<|>$/g, '');
  if (/^(?:[a-z][a-z0-9+.-]*:|#|\/\/)/i.test(target)) return;
  target = target.split(/[?#]/, 1)[0];
  if (!target) return;
  try { target = decodeURIComponent(target); } catch { errors.push(`${file}: malformed URL ${raw}`); return; }
  const resolved = path.resolve(path.dirname(file), target);
  if (path.relative(root, resolved).startsWith('..') || !existsSync(resolved)) {
    errors.push(`${path.relative(root, file)}: missing local link ${raw}`);
  }
}
function visit(directory) {
  for (const item of readdirSync(directory, { withFileTypes: true })) {
    if (['.git', 'node_modules', 'dist', '__pycache__'].includes(item.name)) continue;
    const absolute = path.join(directory, item.name);
    if (item.isDirectory()) visit(absolute);
    else if (item.name.endsWith('.md')) {
      // Ignore fenced examples: they can intentionally demonstrate placeholder links.
      const markdown = readFileSync(absolute, 'utf8').replace(/```[\s\S]*?```/g, '');
      for (const match of markdown.matchAll(/!?\[[^\]]*\]\((<[^>]+>|[^\s)]+)(?:\s+"[^"]*")?\)/g)) {
        checkLocalLink(absolute, match[1]);
      }
    }
  }
}
// Positive/negative controls ensure missing paths are actually rejected.
checkLocalLink(path.join(root, 'README.md'), '__missing_documentation_link_control__');
assert.equal(errors.length, 1, 'missing-link control failed');
errors.length = 0;
checkLocalLink(path.join(root, 'README.md'), 'frontend/package.json');
assert.equal(errors.length, 0, 'existing-link control failed');
visit(root);

const moves = JSON.parse(readFileSync(path.join(root, 'docs/reference/file-moves.json'), 'utf8'));
for (const [previous, current] of Object.entries(moves)) {
  assert.ok(existsSync(path.join(root, current)), `moved destination absent: ${current}`);
  if (previous !== 'README_DEPLOY.md') assert.ok(!existsSync(path.join(root, previous)), `obsolete path remains: ${previous}`);
}
assert.ok(statSync(path.join(root, 'models/qwen_dbp_v3/adapter')).isDirectory());
for (const file of ['scripts/datasets/build_dbp_dataset.py', 'scripts/datasets/scrape_dbp.py']) {
  assert.ok(existsSync(path.join(root, file)), `dataset sibling missing: ${file}`);
}
const vercel = JSON.parse(readFileSync(path.join(root, 'vercel.json'), 'utf8'));
assert.equal(vercel.outputDirectory, 'frontend/dist');
for (const entry of Object.keys(vercel.functions)) assert.ok(existsSync(path.join(root, entry)), `Vercel entry absent: ${entry}`);
const docker = readFileSync(path.join(root, 'Dockerfile'), 'utf8');
assert.match(docker, /COPY app \/app/);
assert.ok(existsSync(path.join(root, 'app/api/main.py')));
// Follow the actual JS retrieval import; do not merely assert that app/ exists.
const retrieval = readFileSync(path.join(root, 'api/_lib/retrieval.js'), 'utf8');
const sample = retrieval.match(/from "([^"]+malay_qa\.json)"/);
assert.ok(sample, 'sample-data import could not be located');
assert.ok(existsSync(path.resolve(root, 'api/_lib', sample[1])), 'JavaScript sample-data dependency missing');
if (errors.length) throw new Error(errors.join('\n'));
console.log('Repository documentation, migration and deployment references verified');
