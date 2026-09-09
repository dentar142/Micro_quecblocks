// Evaluate real builder factories without booting the browser UI.
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const html = fs.readFileSync(path.join(__dirname, '../builder/easy_api_main_builder_microblocks.html'), 'utf8');
const script = [...html.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/gi)].map(m => m[1]).find(s => s.includes('const MODULE_CATEGORIES'));
const context = vm.createContext({console, window: {}, document: {getElementById() { return {value:'2'}; }}});
vm.runInContext(script.slice(0, script.indexOf('document.addEventListener(')), context);
const result = vm.runInContext(`(() => {
  const rows = PARAM_API_PRESETS.map(p => {
    const block = defaultBlock('paramapi', {paramApiKey:p.key});
    return {kind:'parameter', key:p.key, code:paramApiLine(block)};
  });
  API_CATEGORIES.forEach(cat => cat.apis.forEach(name => {
    const param = API_TO_PARAM_PRESET[name];
    if (param) rows.push({kind:'interface', key:name, preset:param,
      code:paramApiLine(defaultBlock('paramapi', {paramApiKey:param}))});
    else if (ZERO_ARG_APIS.includes(name)) rows.push({kind:'interface', key:name,
      code:apiCallLine(defaultBlock('api', {apiName:name}))});
    else rows.push({kind:'disabled', key:name});
  }));
  return rows;
})()`, context);
if (process.argv.includes('--test-uart')) {
  const assert = require('node:assert/strict');
  const codes = vm.runInContext(`[
    contentExpr(false, 'hello\\\\r\\\\n'),
    paramApiLine(defaultBlock('paramapi', {paramApiKey:'uart_send', paramA:'hello\\\\r\\\\n'})),
    apiCallLine({apiKey:'senduart', paramA:'hello\\\\r\\\\n'})
  ]`, context);
  assert.equal(codes[1], 'api.senduart(' + codes[0] + ')');
  assert.equal(codes[2], codes[1]);
  console.log('PASS: common, parameter and API-list UART text generation agree');
  process.exit(0);
}
if (process.argv.includes('--json')) console.log(JSON.stringify(result));
else result.forEach(row => console.log(row.kind, row.key, row.code || 'dedicated block required'));
