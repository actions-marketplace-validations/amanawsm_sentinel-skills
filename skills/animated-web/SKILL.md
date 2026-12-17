---
name: animated-web
description: >-
  Build fast, accessible, animated websites and product landing pages. Use when
  the user asks for a landing page, promo site, portfolio, "make it look
  premium", scroll animations, micro-interactions or SEO for a static site.
  Covers GPU-only 60fps motion, IntersectionObserver reveals, reduced-motion
  support, interactive hero mockups, responsive layout and SEO/Open Graph metadata.
---

# Animated Web & Promo Pages

## 1. Motion that stays at 60fps

- Animate only `transform`, `opacity` and `clip-path`. Never animate `width`, `height`,
  `top`, `left` or `box-shadow` size.
- Scroll reveals: one `IntersectionObserver` (`threshold: 0.12`) that adds `.is-visible`
  once and then unobserves. No scroll listeners.
- Durations 150–400 ms for UI, up to 800 ms for hero entrances; ease-out curves.
- Respect `@media (prefers-reduced-motion: reduce)`: stop loops, parallax and auto-play.

## 2. A hero people can touch

Put one live, interactive widget in the hero (tab switcher, theme toggle, filter preview,
live counter) so visitors feel the product in the first five seconds.

## 3. Layout, accessibility and SEO checklist

1. CSS Grid/Flex, fluid type with `clamp()`, breakpoints around 900 px and 600 px.
2. Colour contrast ≥ 4.5:1, visible focus styles, real `<button>`/`<a>`, alt text.
3. `<title>`, meta description, canonical link, Open Graph + Twitter Card image,
   `application/ld+json` (Organization/Product/SoftwareApplication).
4. When adding a page, update navigation, `sitemap.xml` and redirects together.
5. Performance: `loading="lazy"` below the fold, width/height on images, modern formats
   (AVIF/WebP), `defer` scripts, no layout shift. Aim for Lighthouse ≥ 90.
6. Before shipping, run `security-guard` (it flags `innerHTML` and cleartext `http://` links).
