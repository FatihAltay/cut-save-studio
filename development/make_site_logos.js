// Render Simple Icons (CC0) brand glyphs to white-on-transparent PNG masks.
// Usage: node make_site_logos.js <node_modules dir with simple-icons and @resvg/resvg-js> <out dir> <slug>...
// Prints one JSON line per slug: {"slug", "title", "hex"}. The app colours the
// mask at run time (brand colour, or text colour where the brand colour would
// vanish on the theme background).
const path = require('path');
const fs = require('fs');
const modules = process.argv[2];
const out = process.argv[3];
const si = require(path.join(modules, 'simple-icons'));
const { Resvg } = require(path.join(modules, '@resvg', 'resvg-js'));
const bySlug = {};
for (const key of Object.keys(si)) { const icon = si[key]; if (icon && icon.slug) bySlug[icon.slug] = icon; }
const SIZE = 128;
for (const slug of process.argv.slice(4)) {
  const icon = bySlug[slug];
  if (!icon) { console.log(JSON.stringify({ slug, missing: true })); continue; }
  const svg = icon.svg.replace('<svg ', '<svg fill="#FFFFFF" ');
  const png = new Resvg(svg, { fitTo: { mode: 'width', value: SIZE } }).render().asPng();
  fs.writeFileSync(path.join(out, slug + '.png'), png);
  console.log(JSON.stringify({ slug, title: icon.title, hex: icon.hex }));
}
