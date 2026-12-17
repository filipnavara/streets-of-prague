// A file the build doesn't have answers 404, and the _headers rule for /assets/* would
// let browsers keep that answer for a year. Right after a deploy, before every Cloudflare
// location serves the new files, a page can ask for one of them and get that 404: the
// game would then stay on "Loading…" until the player clears the cache. Only missing files
// reach the Worker (the rest are served from the assets directly), so this costs nothing
// on a normal load.
export async function fromAssets(request, env) {
  const response = await env.ASSETS.fetch(request);
  if (response.status !== 404) return response;
  const headers = new Headers(response.headers);
  headers.set('Cache-Control', 'no-store');
  return new Response(response.body, { status: 404, statusText: response.statusText, headers });
}
