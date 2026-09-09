// Executable scheduling regression tests for the actual inline builder source.
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const html = fs.readFileSync(path.join(__dirname, '../builder/easy_api_main_builder_microblocks.html'), 'utf8');
for (const match of html.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/gi)) {
  new vm.Script(match[1]);
}
const start = html.indexOf('let pendingGenerationTimer = null;');
const end = html.indexOf('function addReadsTo(', start);
assert.ok(start >= 0 && end > start);
const timers = new Map();
let timerId = 0, generations = 0, state = 'initial';
const node = {};
const context = vm.createContext({
  window: {
    setTimeout(fn) { timers.set(++timerId, fn); return timerId; },
    clearTimeout(id) { timers.delete(id); },
  },
  generateMainCode() { generations++; return state; },
  validateBuilder() { return { errors: [{ message: 'test error' }], warnings: [] }; },
  byId() { return node; },
  refreshVariableSuggestions() {}, renderDiagnostics() {}, applyDiagnosticHighlights() {},
  scheduleHistoryCommit() {}, commitCurrentState() {}, historyReady: true, restoringHistory: false,
});
vm.runInContext('let lastGeneratedCode = ""; let latestDiagnostics = {};\n' + html.slice(start, end), context);
const run = code => vm.runInContext(code, context);
for (let i = 0; i < 100; i++) run('generateAndRender({deferHistory:true})');
assert.equal(generations, 0);
assert.equal(timers.size, 1);
state = 'latest edited code';
run('flushPendingGeneration()');
assert.equal(generations, 1);
assert.equal(timers.size, 0);
assert.equal(run('lastGeneratedCode'), state);
assert.equal(run('latestDiagnostics.errors.length'), 1);
run('generateAndRender({deferHistory:true})');
state = 'next edit';
const callback = [...timers.values()][0];
timers.clear();
callback();
assert.equal(run('lastGeneratedCode'), state);
assert.equal(generations, 2);
run('generateAndRender({deferHistory:true}); generateAndRender()');
assert.equal(timers.size, 0);
for (const marker of ['async function copyCode()', 'function downloadCode()']) {
  const body = html.slice(html.indexOf(marker), html.indexOf(marker) + 250);
  assert.ok(body.indexOf('flushPendingGeneration();') < body.indexOf('const code ='));
  assert.ok(body.includes('flushPendingGeneration();'));
}
console.log('PASS: inline JavaScript syntax; 100 edits coalesced to 1 generation; export flush; repeated edits; diagnostics retained.');
