import {test} from 'node:test';
import assert from 'node:assert/strict';
import blockBotCountries, {BLOCKED_COUNTRIES, config} from '../netlify/edge-functions/block-bot-countries.js';

function run(geo) {
  let calls = 0;
  const next = async () => {
    calls += 1;
    return new Response('<html>page</html>', {status: 200});
  };
  const response = blockBotCountries(new Request('https://example.com/contact'), {geo, next});
  return {response, calls: () => calls};
}

test('SG, CN and HK get a 403 and never reach the site', async () => {
  for (const code of ['SG', 'CN', 'HK']) {
    const {response, calls} = run({country: {code}});
    const res = await response;
    assert.equal(res.status, 403, code);
    assert.equal(res.headers.get('cache-control'), 'no-store', code);
    assert.equal(await res.text(), 'Not available in your region.', code);
    assert.equal(calls(), 0, code);
  }
});

test('other countries and requests without geo data pass through', async () => {
  for (const [label, geo] of [['US', {country: {code: 'US'}}], ['CA', {country: {code: 'CA'}}], ['no geo', undefined], ['geo without a country', {}], ['country without a code', {country: {}}]]) {
    const {response, calls} = run(geo);
    const res = await response;
    assert.equal(calls(), 1, label);
    assert.equal(res.status, 200, label);
    assert.equal(await res.text(), '<html>page</html>', label);
  }
});

test('blocks exactly SG, CN and HK', () => {
  assert.deepEqual([...BLOCKED_COUNTRIES].sort(), ['CN', 'HK', 'SG']);
});

test('runs on every page and API route, skipping only static asset files', () => {
  assert.equal(config.path, '/*');
  for (const pattern of config.excludedPath) {
    assert.match(pattern, /^\/\*\.(css|js|map|png|jpe?g|webp|avif|gif|svg|ico|woff2?)$/);
  }
});
