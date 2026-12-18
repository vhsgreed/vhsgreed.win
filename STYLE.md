# Styling vhsgreed.win

**`css/site.css` is the single source of truth for how the site looks.** Every
page links it and no other local stylesheet. `python3 build.py --audit` fails
if a page links anything else.

## The look

The studio style from the home page, with the old imageboard parts kept as
components:

- Cool paper ground (`--bg`), dark navy ink (`--ink`), one orange accent
  (`--accent`) for the main button, the logo tape and markers. Links are blue
  (`--link`).
- Headings and the logo in a book serif (`--book`), body in Arial (`--sans`).
- Main buttons are `.cta`: orange, dark border, hard 4px shadow.
- Light and dark follow the visitor's system setting through the variables at
  the top of `site.css`. No toggle, no JS.
- Imageboard parts that stay: `.post` cards (subject line, name, `No.`
  number, `.post-foot`), `.post.alt`, `.greentext`, `.entry` video rows.

## Where things go

| You want to change | Edit |
| --- | --- |
| Colours, fonts, spacing, any shared component | `css/site.css` |
| The header (logo + nav) | `_partials/head.html`, `_partials/nav.html` |
| The footer links | `_partials/footer.html` |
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
