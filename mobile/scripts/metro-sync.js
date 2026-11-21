#!/usr/bin/env node
/*
 * Runs Metro from a container-local copy of the project and keeps that copy in sync.
 *
 * Why: on Docker Desktop for Windows the project is bind-mounted over 9p (drvfs), which
 * delivers no file-change events into the container. Metro has no polling mode, so it
 * never noticed edits and kept serving a stale bundle until its cache was wiped.
 *
 * How: copy SOURCE (the bind mount) into WORKSPACE (the container's own disk, where
 * inotify works), poll SOURCE once a second and mirror additions, edits and deletions,
 * then start `expo start` inside WORKSPACE. node_modules is the same named volume,
 * mounted at both places by compose, so it is never copied.
 */
const { spawn } = require('child_process');
const fs = require('fs');
const path = require('path');

const SOURCE = path.resolve(__dirname, '..');
const WORKSPACE = process.env.METRO_WORKSPACE || '/workspace';
const IGNORED = new Set(['node_modules', '.expo', '.git', 'dist', 'android', 'ios']);
const INTERVAL_MS = Number(process.env.METRO_SYNC_INTERVAL_MS || 1000);

const known = new Map();

function list(dir, files = new Map(), relative = '') {
  let entries;
  try {
    entries = fs.readdirSync(path.join(dir, relative), { withFileTypes: true });
  } catch {
    return files;
  }
  for (const entry of entries) {
    if (IGNORED.has(entry.name)) continue;
    const rel = path.join(relative, entry.name);
    if (entry.isDirectory()) list(dir, files, rel);
    else if (entry.isFile()) {
      try {
        const stat = fs.statSync(path.join(dir, rel));
        files.set(rel, `${stat.mtimeMs}:${stat.size}`);
      } catch {
        // File vanished between readdir and stat; the next poll will settle it.
      }
    }
  }
  return files;
}

function copy(rel) {
  const target = path.join(WORKSPACE, rel);
  fs.mkdirSync(path.dirname(target), { recursive: true });
  fs.copyFileSync(path.join(SOURCE, rel), target);
}

function sync(log) {
  const current = list(SOURCE);
  for (const [rel, signature] of current) {
    if (known.get(rel) === signature) continue;
    try {
      copy(rel);
      known.set(rel, signature);
      if (log) console.log(`[metro-sync] updated ${rel}`);
    } catch (error) {
      console.warn(`[metro-sync] could not copy ${rel}: ${error.message}`);
    }
  }
  for (const rel of [...known.keys()]) {
    if (current.has(rel)) continue;
    known.delete(rel);
    fs.rmSync(path.join(WORKSPACE, rel), { force: true });
    if (log) console.log(`[metro-sync] removed ${rel}`);
  }
}

fs.mkdirSync(WORKSPACE, { recursive: true });
sync(false);
console.log(`[metro-sync] mirrored ${known.size} files from ${SOURCE} to ${WORKSPACE}; polling every ${INTERVAL_MS} ms`);
setInterval(() => sync(true), INTERVAL_MS);

const expo = spawn('npx', ['expo', 'start', '--lan', ...process.argv.slice(2)], { cwd: WORKSPACE, stdio: 'inherit' });
expo.on('exit', (code) => process.exit(code ?? 0));
for (const signal of ['SIGINT', 'SIGTERM']) process.on(signal, () => expo.kill(signal));
