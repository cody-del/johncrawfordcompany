import {afterEach, beforeEach, test} from 'node:test';
import assert from 'node:assert/strict';
import blockBotCountries, {
  CRAWLER_RANGE_URLS,
  config,
  resetCrawlerRangeCache,
} from '../netlify/edge-functions/block-bot-countries.js';

// A tiny stand-in for the published Google and Bing crawler IP lists, returned
// for every list URL, so the tests never use the network: one Googlebot range
// located in Singapore and one IPv6 crawler range.
const CRAWLER_LIST = {
  prefixes: [{ipv4Prefix: '34.126.178.96/28'}, {ipv6Prefix: '2404:f340:10:4000::/64'}],
};

const realFetch = globalThis.fetch;
let fetchCalls = 0;

function stubFetch(impl) {
  globalThis.fetch = async (...args) => {
    fetchCalls += 1;
    return impl(...args);
  };
}

const listsLoad = async () =>
  new Response(JSON.stringify(CRAWLER_LIST), {status: 200, headers: {'content-type': 'application/json'}});

beforeEach(() => {
  resetCrawlerRangeCache();
  fetchCalls = 0;
  stubFetch(listsLoad);
});

afterEach(() => {
  globalThis.fetch = realFetch;
});

function run(geo, ip) {
  let calls = 0;
  const next = async () => {
    calls += 1;
    return new Response('<html>page</html>', {status: 200});
  };
  const response = blockBotCountries(new Request('https://example.com/contact'), {geo, ip, next});
  return {response, calls: () => calls};
}

async function assertBlocked(geo, ip, label) {
  const {response, calls} = run(geo, ip);
  const res = await response;
  assert.equal(res.status, 403, label);
  assert.equal(res.headers.get('cache-control'), 'no-store', label);
  assert.equal(await res.text(), 'Not available in your region.', label);
  assert.equal(calls(), 0, label);
}

async function assertPassedThrough(geo, ip, label) {
  const {response, calls} = run(geo, ip);
  const res = await response;
  assert.equal(calls(), 1, label);
  assert.equal(res.status, 200, label);
  assert.equal(await res.text(), '<html>page</html>', label);
}

test('SG, CN and HK get a 403 and never reach the site', async () => {
  for (const code of ['SG', 'CN', 'HK']) {
    await assertBlocked({country: {code}}, undefined, code);
  }
});

test('an SG address that is not on the crawler lists gets a 403', async () => {
  await assertBlocked({country: {code: 'SG'}}, '8.219.10.10', 'IPv4');
  await assertBlocked({country: {code: 'SG'}}, '2404:f340:10:4001::1', 'IPv6');
});

test('published crawler addresses in a blocked country pass through', async () => {
  for (const [code, ip] of [['SG', '34.126.178.97'], ['HK', '34.126.178.111'], ['CN', '2404:f340:10:4000::1'], ['SG', '::ffff:34.126.178.100']]) {
    await assertPassedThrough({country: {code}}, ip, `${code} ${ip}`);
  }
});

test('other countries and requests without geo data pass through without loading the crawler lists', async () => {
  for (const [label, geo] of [['US', {country: {code: 'US'}}], ['CA', {country: {code: 'CA'}}], ['no geo', undefined], ['geo without a country', {}], ['country without a code', {country: {}}]]) {
    await assertPassedThrough(geo, '8.219.10.10', label);
  }
  assert.equal(fetchCalls, 0);
});

test('blocks exactly SG, CN and HK', async () => {
  const blocked = [];
  for (const code of ['SG', 'CN', 'HK', 'US', 'CA', 'GB', 'PH', 'IN', 'JP', 'TW', 'MO', 'MY']) {
    const res = await run({country: {code}}).response;
    if (res.status === 403) blocked.push(code);
  }
  assert.deepEqual(blocked.sort(), ['CN', 'HK', 'SG']);
});

test('each crawler list is loaded once and reused', async () => {
  await assertBlocked({country: {code: 'SG'}}, '8.219.10.10', 'first');
  await assertPassedThrough({country: {code: 'HK'}}, '34.126.178.97', 'second');
  assert.equal(fetchCalls, CRAWLER_RANGE_URLS.length);
});

test('blocked-country requests pass through when the lists cannot be fetched', async () => {
  stubFetch(async () => {
    throw new Error('network down');
  });
  await assertPassedThrough({country: {code: 'SG'}}, '8.219.10.10', 'fetch rejects');
});

test('blocked-country requests pass through when a list answers 503', async () => {
  stubFetch(async () => new Response('unavailable', {status: 503}));
  await assertPassedThrough({country: {code: 'CN'}}, '8.219.10.10', '503');
});

test('never runs on robots.txt, sitemaps, /.well-known/ files or static assets', () => {
  assert.equal(config.path, '/*');
  for (const path of ['/robots.txt', '/*.xml', '/.well-known/*']) {
    assert.ok(config.excludedPath.includes(path), path);
  }
  for (const pattern of config.excludedPath) {
    assert.match(pattern, /^\/(_next\/static\/\*|\.well-known\/\*|robots\.txt|\*\.(xml|txt|webmanifest|css|js|map|png|jpe?g|webp|avif|gif|svg|ico|woff2?))$/);
  }
});
