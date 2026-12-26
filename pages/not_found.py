"""The page for a wrong address, and the two small files for search engines."""

from audit.paths import SITE

from .shell import MENU, MORE, URL, page


def main():
    links = "".join(f'<li><div><h3><a href="{href}">{name}</a></h3></div></li>' for name, href in MENU + MORE)
    body = f"""
<section class="pagehead"><div class="wrap"><h1>This page does not exist</h1><p class="lead">The address may have a typing mistake, or the page got another name. Here is everything that exists.</p></div></section>
<section class="tight"><div class="wrap"><ul class="list" style="max-width:640px">{links}</ul></div></section>
"""
    page("404", "Page not found: Every Line Checked", "This address does not exist. Here is a list of all pages.", body)
    (SITE / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {URL}/sitemap.xml\n")
    urls = "".join(f"<url><loc>{URL}{'' if href == '/' else href}</loc></url>" for _, href in MENU + MORE)
    (SITE / "sitemap.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>\n')


if __name__ == "__main__":
    main()
