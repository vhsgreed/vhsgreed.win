# Styling vhsgreed.win

**`css/site.css` is the single source of truth for how the site looks.** Every
page links it and no other local stylesheet. `python3 build.py --audit` fails
if a page links anything else.

## The look

The same look as bolagsdatabas.se: a 2005-2010 reference page, with the
imageboard parts kept as components.

- One fixed white column (max 880px) on a pale blue-grey ground, thin grey
  frame. Header bar with the site name in bold text and a one-line tagline,
  then a nav bar, then the page, then a footer bar.
- Verdana at 12.5px everywhere, bold headings in dark blue, h2 with a thin rule
  under it. No web fonts, no logo graphic, no animation, light only.
- Links are blue and underlined, visited links purple.
- One pale yellow `.note` callout per page at most, for the one thing a reader
  must not miss.
- Tables: thin grey cells, shaded header, striped rows.
- Buttons (`.cta`, `.btn`, `button`) are plain grey bevelled buttons.
- The footer never repeats the nav: legal pages, contact, the business line.
- Imageboard parts that stay: `.post` cards (subject line, name, `No.`
  number, `.post-foot`), `.post.alt`, `.greentext`, `.entry` video rows.
- Page order follows bolagsdatabas.se: "On this page" links, h1, a short
  `.lede`, the `.note`, then h2 sections. No FAQ section: the text answers the
  questions itself.

## Where things go

| You want to change | Edit |
| --- | --- |
| Colours, fonts, spacing, any shared component | `css/site.css` |
| The header (logo + nav) | `_partials/head.html`, `_partials/nav.html` |
| The footer links | `_partials/footer.html` |
| The Shorts grids on `/` and `/youtube/shorts/` | `python3 refresh.py` (or `--from-page`, offline) |
| One page's own embed or demo layout | a short `<style>` block in that page |

After editing a partial, run `python3 build.py` to copy it into every page,
then `python3 build.py --audit`. Never hand-edit the text between
`<!--#head-->`, `<!--#nav-->` or `<!--#footer-->` markers in a page: the
build overwrites it.

A page `<style>` block may lay out something that exists only on that page
(the Twitch player, the overlay demo frames). It must not set colours, fonts,
tables, article parts or anything a second page could use: add those to
`site.css` and use the variables (`var(--border)`, `var(--muted)`...).

## A new page

Copy the skeleton of an existing page of the same kind:

- article or guide: `blog/capture-desktop-webcam-audio-separately/index.html`
  (`<main class="wrap article">`)
- plain text page: `about/index.html` (`<main class="wrap copy">`)
- list of posts or videos: `blog/index.html`, `youtube/index.html`
  (`<main class="wrap">` with `.post` / `.entry`)

Keep the `<!--#head-->` and `<!--#footer-->` markers, link
`/css/site.css`, add the page to `sitemap.xml`, and run the build and the
audit.

## Not skinned on purpose

`blog/obs-overlay-from-scratch/demo/*` are OBS overlay demos that render at
canvas size. They keep their own styles and are skipped by the audit.
