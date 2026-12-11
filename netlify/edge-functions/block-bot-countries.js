// Answers 403 to requests from Singapore, China and Hong Kong, and passes
// every other request through untouched.
//
// This is a local US business with no customers in those countries. In GA4
// their visits show up as "Direct" sessions with ~0% engagement and no key
// events (bots), which inflates traffic and drags down conversion rates; the
// Netlify request logs confirm the requests are real hits on the site.
// Googlebot and the Google Ads crawlers come from the US, so search and ads
// are unaffected.
//
// The country list is the one constant below (ISO 3166-1 alpha-2 codes).
// Static assets are excluded from the route so normal page views don't pay an
// extra edge invocation per file; blocking the page is enough to stop GA4.
export const BLOCKED_COUNTRIES = new Set(['SG', 'CN', 'HK']);

export default async function blockBotCountries(request, context) {
  if (BLOCKED_COUNTRIES.has(context.geo?.country?.code ?? '')) {
    return new Response('Not available in your region.', {
      status: 403,
      headers: {'content-type': 'text/plain; charset=utf-8', 'cache-control': 'no-store'},
    });
  }
  return context.next();
}

export const config = {
  path: '/*',
  excludedPath: ['/*.css', '/*.js', '/*.map', '/*.png', '/*.jpg', '/*.jpeg', '/*.webp', '/*.avif', '/*.gif', '/*.svg', '/*.ico', '/*.woff', '/*.woff2'],
};
