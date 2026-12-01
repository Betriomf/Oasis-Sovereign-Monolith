/**
 * Oasis Sovereign Monolith — Cloudflare Worker Edge DOI & RSS Router
 * Redirige rutas cortas (/p42, /p43, /p47, /p48, /p49) a sus DOIs oficiales de Zenodo
 * y sirve feed RSS y sitemap.xml con cabeceras de caché óptimas.
 */

const DOI_ROUTES = {
  "/p40": "https://doi.org/10.5281/zenodo.24605051",
  "/p41": "https://doi.org/10.5281/zenodo.24605536",
  "/p42": "https://doi.org/10.5281/zenodo.24655553",
  "/p43": "https://doi.org/10.5281/zenodo.24657121",
  "/p47": "https://doi.org/10.5281/zenodo.24657855",
  "/p48": "https://doi.org/10.5281/zenodo.24657943",
  "/p50": "https://doi.org/10.5281/zenodo.24663538",
  "/p51": "https://doi.org/10.5281/zenodo.24663856",
  "/p52": "https://doi.org/10.5281/zenodo.24663900",
  "/p53": "https://doi.org/10.5281/zenodo.24664256",
  "/p54": "https://doi.org/10.5281/zenodo.24664544",
  "/master": "https://doi.org/10.5281/zenodo.24664544",
  "/p55": "https://doi.org/10.5281/zenodo.24715540",
  "/p56": "https://doi.org/10.5281/zenodo.24722471",
  "/p57": "https://doi.org/10.5281/zenodo.24723269",
  "/p58": "https://doi.org/10.5281/zenodo.24723329",
  "/p59": "https://doi.org/10.5281/zenodo.24724024",
  "/p60": "https://doi.org/10.5281/zenodo.24724612",
  "/p61": "https://doi.org/10.5281/zenodo.24725233",
  "/p62": "https://doi.org/10.5281/zenodo.24726061",
  "/p63": "https://doi.org/10.5281/zenodo.24729288",
  "/p64": "https://doi.org/10.5281/zenodo.24729903",
  "/compendium": "https://doi.org/10.5281/zenodo.24657943"
};

const GITHUB_PAGES_ORIGIN = "https://betriomf.github.io/Oasis-Sovereign-Monolith";

export default {
  async fetch(request) {
    const url = new URL(request.url);
    const path = url.pathname.replace(/\/+$/, "") || "/";

    if (DOI_ROUTES[path]) {
      return Response.redirect(DOI_ROUTES[path], 302);
    }

    if (path === "/rss" || path === "/feed.xml") {
      const upstream = await fetch(`${GITHUB_PAGES_ORIGIN}/outreach/feed.xml`);
      const body = await upstream.text();
      return new Response(body, {
        status: upstream.status,
        headers: {
          "Content-Type": "application/rss+xml; charset=utf-8",
          "Cache-Control": "public, max-age=300",
          "Access-Control-Allow-Origin": "*"
        }
      });
    }

    if (path === "/sitemap.xml") {
      const upstream = await fetch(`${GITHUB_PAGES_ORIGIN}/outreach/sitemap.xml`);
      const body = await upstream.text();
      return new Response(body, {
        status: upstream.status,
        headers: {
          "Content-Type": "application/xml; charset=utf-8",
          "Cache-Control": "public, max-age=600"
        }
      });
    }

    return Response.redirect(`${GITHUB_PAGES_ORIGIN}/outreach/index.html`, 302);
  }
};
