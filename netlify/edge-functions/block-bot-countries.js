// Turns away requests from countries this business does not serve.
//
// Bot traffic from Singapore, China and Hong Kong was showing up in GA4 as
// "Direct" sessions with almost no engagement and no leads, which buried the
// real numbers. To change the list, edit BLOCKED_COUNTRIES (two-letter ISO
// country codes, as Netlify reports them in context.geo).
//
// Search and ads crawlers are always let through. Google and Bing publish the
// IP ranges their crawlers use, and some of those ranges are located in
// Singapore, Hong Kong or China, so a request from a blocked country is
// checked against those lists before it is turned away. The lists are only
// fetched for blocked-country requests, cached for six hours, and if they
// cannot be fetched the request is let through rather than risk blocking a
// crawler. A crawler's user agent is never trusted on its own: anyone can fake it.

const BLOCKED_COUNTRIES = new Set(["SG", "CN", "HK"]);

export const CRAWLER_RANGE_URLS = [
  // Googlebot and the other common Google crawlers
  "https://developers.google.com/static/crawling/ipranges/common-crawlers.json",
  // AdsBot and other special-case crawlers (Google Ads landing page checks)
  "https://developers.google.com/static/crawling/ipranges/special-crawlers.json",
  // Fetches a person asked for (Search Console URL inspection, site verification, feeds)
  "https://developers.google.com/static/crawling/ipranges/user-triggered-fetchers.json",
  "https://developers.google.com/static/crawling/ipranges/user-triggered-fetchers-google.json",
  // Bingbot
  "https://www.bing.com/toolbox/bingbot.json",
];

const RANGES_TTL_MS = 6 * 60 * 60 * 1000;
const RETRY_AFTER_FAILURE_MS = 5 * 60 * 1000;
const FETCH_TIMEOUT_MS = 2000;

// The parts of Netlify's edge Context this function uses, declared here so the
// repo needs no @netlify/edge-functions dependency.
/**
 * @typedef {{ geo?: { country?: { code?: string } }, ip?: string, next: () => Promise<Response> }} GeoContext
 */

// ---------- IP address parsing ----------

function parseV4(text) {
  const parts = text.split(".");
  if (parts.length !== 4) return null;
  let value = 0n;
  for (const part of parts) {
    if (!/^\d{1,3}$/.test(part)) return null;
    const n = Number(part);
    if (n > 255) return null;
    value = (value << 8n) | BigInt(n);
  }
  return value;
}

function parseV6(text) {
  let address = text.toLowerCase();
  const zone = address.indexOf("%");
  if (zone !== -1) address = address.slice(0, zone);
  // A trailing dotted IPv4 part (::ffff:1.2.3.4) becomes two hex groups.
  const lastColon = address.lastIndexOf(":");
  if (address.includes(".", lastColon)) {
    const v4 = parseV4(address.slice(lastColon + 1));
    if (v4 === null) return null;
    address = `${address.slice(0, lastColon + 1)}${(v4 >> 16n).toString(16)}:${(v4 & 0xffffn).toString(16)}`;
  }
  const halves = address.split("::");
  if (halves.length > 2) return null;
  const head = halves[0] ? halves[0].split(":") : [];
  const tail = halves.length === 2 && halves[1] ? halves[1].split(":") : [];
  const missing = 8 - head.length - tail.length;
  if (halves.length === 1 ? missing !== 0 : missing < 1) return null;
  const groups = [...head, ...Array(halves.length === 2 ? missing : 0).fill("0"), ...tail];
  let value = 0n;
  for (const group of groups) {
    if (!/^[0-9a-f]{1,4}$/.test(group)) return null;
    value = (value << 16n) | BigInt(parseInt(group, 16));
  }
  return value;
}

export function parseIp(text) {
  if (!text) return null;
  if (text.includes(":")) {
    const value = parseV6(text);
    if (value === null) return null;
    // IPv4-mapped IPv6 (::ffff:a.b.c.d) is really an IPv4 address.
    if (value >> 32n === 0xffffn) return { v6: false, value: value & 0xffffffffn };
    return { v6: true, value };
  }
  const value = parseV4(text);
  return value === null ? null : { v6: false, value };
}

export function parseCidr(cidr) {
  const [address, bitsText] = cidr.split("/");
  const ip = parseIp(address);
  if (!ip) return null;
  const width = ip.v6 ? 128 : 32;
  const bits = bitsText === undefined ? width : Number(bitsText);
  if (!Number.isInteger(bits) || bits < 0 || bits > width) return null;
  const hostBits = BigInt(width - bits);
  const start = (ip.value >> hostBits) << hostBits;
  return { v6: ip.v6, start, end: start + (1n << hostBits) - 1n };
}

export function inRanges(ipText, ranges) {
  const ip = parseIp(ipText);
  if (!ip) return false;
  return ranges.some(r => r.v6 === ip.v6 && ip.value >= r.start && ip.value <= r.end);
}

// ---------- Crawler range lists ----------

const cache = { ranges: null, expires: 0, loading: null };

async function fetchRanges(fetcher) {
  try {
    const lists = await Promise.all(
      CRAWLER_RANGE_URLS.map(async url => {
        const response = await fetcher(url, { signal: AbortSignal.timeout(FETCH_TIMEOUT_MS) });
        if (!response.ok) throw new Error(`${url} answered ${response.status}`);
        const body = await response.json();
        return body.prefixes ?? [];
      }),
    );
    const ranges = [];
    for (const prefixes of lists) {
      for (const prefix of prefixes) {
        const range = parseCidr(prefix.ipv4Prefix ?? prefix.ipv6Prefix ?? "");
        if (range) ranges.push(range);
      }
    }
    return ranges.length > 0 ? ranges : null;
  } catch {
    return null;
  }
}

// Returns the crawler ranges, or null when they could not be loaded.
export async function crawlerRanges(now = Date.now(), fetcher = fetch) {
  if (cache.ranges && now < cache.expires) return cache.ranges;
  if (!cache.ranges && now < cache.expires) return null; // a recent load failed; retry later
  if (!cache.loading) {
    cache.loading = fetchRanges(fetcher).then(ranges => {
      if (ranges) {
        cache.ranges = ranges;
        cache.expires = now + RANGES_TTL_MS;
      } else if (!cache.ranges) {
        cache.expires = now + RETRY_AFTER_FAILURE_MS;
      } else {
        cache.expires = now + RETRY_AFTER_FAILURE_MS; // keep serving the older list meanwhile
      }
      cache.loading = null;
      return cache.ranges;
    });
  }
  return cache.loading;
}

export function resetCrawlerRangeCache() {
  cache.ranges = null;
  cache.expires = 0;
  cache.loading = null;
}

// ---------- The edge function ----------

export default async function blockBotCountries(_request, context) {
  const country = context.geo?.country?.code?.toUpperCase() ?? "";
  if (!BLOCKED_COUNTRIES.has(country)) return context.next();

  const ranges = await crawlerRanges();
  // Could not load the crawler lists: let the request through rather than risk blocking a crawler.
  if (!ranges) return context.next();
  if (context.ip && inRanges(context.ip, ranges)) return context.next();

  return new Response("Not available in your region.", {
    status: 403,
    headers: { "content-type": "text/plain; charset=utf-8", "cache-control": "no-store" },
  });
}

// Static files skip the function: they never reach GA4, and skipping them keeps
// edge-function invocations down. robots.txt, sitemaps and /.well-known/ files
// are skipped too, so no crawler is ever refused them.
export const config = {
  path: "/*",
  excludedPath: [
    "/_next/static/*",
    "/.well-known/*",
    "/robots.txt",
    "/*.xml",
    "/*.txt",
    "/*.webmanifest",
    "/*.css",
    "/*.js",
    "/*.map",
    "/*.png",
    "/*.jpg",
    "/*.jpeg",
    "/*.webp",
    "/*.avif",
    "/*.gif",
    "/*.svg",
    "/*.ico",
    "/*.woff",
    "/*.woff2",
  ],
};
