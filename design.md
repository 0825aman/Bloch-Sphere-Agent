# IBM Quantum Platform — Front-End Design Reference

> **Purpose:** A practical design reference for recreating the visual language and information architecture of the publicly accessible IBM Quantum Platform website.
>
> **Reference URL:** https://quantum.cloud.ibm.com/
>
> **Scope note:** This document is based on the publicly accessible, unauthenticated landing page and its visible navigation/content structure. Authenticated workspace screens, responsive breakpoints, exact computed CSS values, and interaction states may differ and have not been independently inspected. Treat numeric design tokens below as implementation recommendations inspired by the observed design language, not as measured IBM source values.
>
> **Usage:** Reproduce the general design principles and interaction patterns; do not copy IBM logos, proprietary illustrations, or protected brand assets unless separately licensed.

---

## 1. Design direction

The platform presents itself as a **professional developer and research workspace** rather than a marketing-heavy consumer product.

Core characteristics:

- Information-dense but orderly.
- Navigation-led, with clear separation between platform workspaces and learning resources.
- Neutral, high-contrast surfaces with restrained accent color.
- Strong typographic hierarchy and compact labels.
- Content grouped into clearly named domains and resource cards.
- Technical credibility: the interface prioritizes tasks, documentation, tutorials, compute access, and research content.

**Design keywords:** technical, precise, modular, accessible, calm, research-oriented, developer-first.

## 2. Information architecture

### Global header

The public page exposes these primary navigation destinations:

- Home
- Instances
- Workloads
- Compute resources
- Functions (Beta)

A secondary resource navigation group contains:

- Documentation
- Tutorials
- API references

A learning/product group contains:

- Learning
- Composer

The header also includes:

- IBM Quantum Platform identity
- Resource search entry point
- Sign-in action

### Main page structure

The landing page follows this hierarchy:

1. Global navigation/header
2. Product title and short value proposition
3. Resource search
4. Domain/category selector (QIS, Opt, Sim, ML)
5. Quantum Information Science introduction
6. Learning entry point
7. Research highlights
8. Basic and advanced tutorial/documentation resources
9. Developer quickstart
10. Quantum-computer access call to action
11. Featured resources
12. Footer with legal, support, accessibility, language, and appearance controls

### Product navigation intent

| Destination | Expected user intent |
|---|---|
| Home | Overview and discovery |
| Instances | Manage or select platform instances |
| Workloads | View quantum workloads and jobs |
| Compute resources | Discover available compute resources |
| Functions | Explore hosted quantum functions |
| Documentation | Find technical reference material |
| Tutorials | Learn through guided examples |
| API references | Integrate programmatically |
| Learning | Structured education |
| Composer | Visually construct quantum circuits |

## 3. Visual system

### Overall composition

Use a wide desktop canvas with a centered content region and consistent horizontal gutters.

- Header is a distinct horizontal band.
- Main content is vertically stacked into clearly separated sections.
- Use a grid for resource cards and research highlights.
- Keep section headings visually prominent and descriptive.
- Avoid unnecessary decorative panels; content itself should establish hierarchy.
- Maintain generous whitespace between major sections and tighter spacing within cards.

### Recommended layout tokens

These values are proposed starting points for an implementation and are not claimed to be IBM's measured CSS values.

| Token | Value |
|---|---:|
| `--content-max-width` | `1280px` |
| `--page-gutter` | `32px` |
| `--page-gutter-mobile` | `20px` |
| `--header-height` | `64px` |
| `--section-space-y` | `64px` |
| `--section-space-y-mobile` | `40px` |
| `--grid-gap` | `24px` |
| `--card-padding` | `24px` |
| `--card-radius` | `4px` |
| `--control-height` | `40px` |

### Grid guidance

- Desktop: 12-column conceptual grid.
- Resource groups: 2–3 columns depending on content width.
- Tablet: 2 columns for cards.
- Mobile: single-column stack.
- Keep text measure comfortable; avoid long full-width paragraphs.

## 4. Color tokens

The observed page uses a restrained, enterprise-oriented neutral palette. Use the following suggested tokens as a starting point; tune them against a visual screenshot before shipping.

```css
:root {
  /* Core surfaces */
  --color-page: #ffffff;
  --color-surface: #f4f4f4;
  --color-surface-raised: #ffffff;
  --color-surface-subtle: #e8e8e8;

  /* Text */
  --color-text-primary: #161616;
  --color-text-secondary: #525252;
  --color-text-muted: #6f6f6f;
  --color-text-inverse: #ffffff;

  /* Borders and dividers */
  --color-border: #e0e0e0;
  --color-border-strong: #8d8d8d;

  /* Interactive accent */
  --color-accent: #0f62fe;
  --color-accent-hover: #0043ce;
  --color-accent-active: #002d9c;
  --color-focus: #0f62fe;

  /* Status */
  --color-success: #24a148;
  --color-warning: #f1c21b;
  --color-danger: #da1e28;

  /* Dark theme foundations */
  --color-dark-page: #161616;
  --color-dark-surface: #262626;
  --color-dark-surface-raised: #393939;
  --color-dark-text-primary: #f4f4f4;
  --color-dark-text-secondary: #c6c6c6;
  --color-dark-border: #525252;
}
```

### Color usage rules

- Use near-black for primary text on light surfaces.
- Use neutral grays for secondary content, borders, and subdued surfaces.
- Reserve blue for links, primary actions, selected states, and focus indicators.
- Do not use accent blue as a large decorative background by default.
- Ensure status colors are paired with text or icons; never rely on color alone.

## 5. Typography

Use a clean sans-serif system with a technical, enterprise feel. IBM Plex Sans is a suitable implementation choice where licensing and font delivery permit; otherwise use a high-quality system sans-serif fallback.

```css
:root {
  --font-sans: "IBM Plex Sans", "Helvetica Neue", Arial, sans-serif;
  --font-mono: "IBM Plex Mono", "SFMono-Regular", Consolas, monospace;

  --font-size-xs: 0.75rem;    /* 12px */
  --font-size-sm: 0.875rem;   /* 14px */
  --font-size-md: 1rem;       /* 16px */
  --font-size-lg: 1.25rem;    /* 20px */
  --font-size-xl: 1.75rem;    /* 28px */
  --font-size-2xl: 2.25rem;   /* 36px */
  --font-size-3xl: 3rem;      /* 48px */

  --line-height-tight: 1.2;
  --line-height-heading: 1.3;
  --line-height-body: 1.5;
  --line-height-relaxed: 1.65;
}
```

### Type hierarchy

| Element | Suggested style |
|---|---|
| Page title | 36–48px, regular/medium |
| Section heading | 28–32px, regular/medium |
| Card title | 20–24px, medium |
| Body copy | 16px, regular |
| Supporting copy | 14px, regular |
| Eyebrow/category label | 12px, medium, optional uppercase |
| Navigation | 14–16px, medium |
| Code and technical identifiers | Monospace |

Use sentence case for headings and labels. Keep paragraphs short and scannable.

## 6. Spacing scale

Use a consistent 4px-based spacing system.

```css
:root {
  --space-1: 4px;
  --space-2: 8px;
  --space-3: 12px;
  --space-4: 16px;
  --space-5: 24px;
  --space-6: 32px;
  --space-7: 40px;
  --space-8: 48px;
  --space-9: 64px;
  --space-10: 80px;
}
```

Guidelines:

- 8–12px between compact inline elements.
- 16px between related text elements.
- 24px card padding and card-grid gaps.
- 32px between a section heading and its content when appropriate.
- 64–80px between major desktop sections.

## 7. Borders, shadows, and elevation

Prefer borders and surface contrast over prominent shadows.

```css
:root {
  --border-width: 1px;
  --border-style: solid;
  --radius-none: 0;
  --radius-sm: 2px;
  --radius-md: 4px;
  --radius-lg: 8px;

  --shadow-none: none;
  --shadow-card: 0 1px 2px rgb(0 0 0 / 8%);
  --shadow-popover: 0 4px 12px rgb(0 0 0 / 16%);
  --shadow-dialog: 0 8px 24px rgb(0 0 0 / 20%);
}
```

Use subtle borders for cards and separators. Reserve shadows for overlays, menus, dialogs, and elements that must appear above the page.

## 8. Component specifications

### Header / global navigation

- Full-width horizontal header.
- Product identity at the left.
- Primary navigation grouped by platform activity.
- Secondary navigation grouped by learning and documentation.
- Search and sign-in controls toward the right.
- On narrow screens, collapse navigation into an accessible menu.
- Clearly distinguish current route and hover/focus states.

### Search

- Prominent search field near the top of the content.
- Include a descriptive placeholder such as “Search for resources”.
- Support keyboard focus, clear action, and accessible label.
- Search should feel like a resource discovery tool, not a decorative input.

### Category selector

The visible category labels are QIS, Opt, Sim, and ML.

- Present as a compact horizontal selector or tab group.
- Selected state must be obvious without relying only on color.
- Preserve keyboard navigation and visible focus.
- On mobile, allow horizontal scrolling or a compact overflow pattern.

### Resource cards

Used for tutorials, documentation, research, and featured resources.

Recommended anatomy:

1. Optional category/type label
2. Title
3. One- or two-sentence description
4. Optional metadata
5. Clear link/action

Card behavior:

- Whole-card click target only if it does not conflict with nested controls.
- Subtle border or surface change on hover.
- Visible keyboard focus.
- Consistent internal padding and alignment.
- Titles should wrap naturally; cards in a row should align cleanly.

### Research highlights

- Article title should be the primary visual element.
- Supporting metadata should be subdued.
- Use clear external-link affordance where relevant.
- Avoid oversized imagery when the title and summary carry the content.

### Primary and secondary actions

- Primary action: solid accent background with high-contrast text.
- Secondary action: neutral or outlined treatment.
- Tertiary action: text link.
- Provide hover, active, disabled, and focus-visible states.
- Do not use color alone to communicate disabled or selected states.

### Footer

Include grouped links for:

- Documentation and support
- Legal and privacy
- Accessibility and security
- Language selection
- Appearance/theme selection

## 9. Interaction and state behavior

Implement the following states consistently:

- Default
- Hover
- Focus-visible
- Active/pressed
- Selected/current
- Disabled
- Loading
- Empty
- Error

### Theme selection

The public page exposes light, system preference, and dark theme choices.

Recommended behavior:

- Support light, dark, and system modes.
- Use semantic design tokens so components update together.
- Avoid hard-coded colors inside individual components.
- Ensure charts, code blocks, borders, and overlays also respond to theme changes.

### Navigation

- Current route is visibly indicated.
- Menus open and close through keyboard and pointer interaction.
- Escape closes transient menus and dialogs.
- Focus is managed when opening and closing modal navigation.

## 10. Responsive behavior

### Desktop (≥ 1024px)

- Full navigation visible.
- Multi-column resource layouts.
- Wide content container with generous section spacing.

### Tablet (768–1023px)

- Reduce horizontal gutters.
- Allow navigation to wrap or collapse.
- Use two-column resource cards where space permits.

### Mobile (< 768px)

- Collapse global navigation.
- Stack content sections and cards.
- Keep search full width.
- Use 20px page gutters as a starting point.
- Maintain readable type sizes and 44px minimum touch targets.
- Prevent horizontal overflow in code, tables, and long resource titles.

These breakpoints are proposed defaults, not verified source breakpoints.

## 11. Accessibility requirements

- Target WCAG 2.2 AA.
- Use semantic landmarks: `header`, `nav`, `main`, `section`, and `footer`.
- Maintain logical heading order.
- Provide accessible names for icon-only controls.
- Ensure visible focus indicators.
- Maintain adequate text and non-text contrast.
- Support keyboard-only navigation.
- Respect reduced-motion preferences.
- Provide labels and helpful error messages for all form controls.
- Do not communicate status through color alone.

## 12. Suggested CSS foundation

```css
*,
*::before,
*::after {
  box-sizing: border-box;
}

html {
  color-scheme: light;
  font-family: var(--font-sans);
  background: var(--color-page);
  color: var(--color-text-primary);
}

body {
  margin: 0;
  min-width: 320px;
  font-size: var(--font-size-md);
  line-height: var(--line-height-body);
}

.container {
  width: min(
    calc(100% - 2 * var(--page-gutter)),
    var(--content-max-width)
  );
  margin-inline: auto;
}

.section {
  padding-block: var(--section-space-y);
}

.resource-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: var(--grid-gap);
}

.resource-card {
  padding: var(--card-padding);
  border: 1px solid var(--color-border);
  border-radius: var(--card-radius);
  background: var(--color-surface-raised);
}

a {
  color: var(--color-accent);
  text-decoration: underline;
  text-underline-offset: 0.15em;
}

:focus-visible {
  outline: 2px solid var(--color-focus);
  outline-offset: 2px;
}

@media (max-width: 1023px) {
  .resource-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 767px) {
  :root {
    --page-gutter: var(--page-gutter-mobile);
    --section-space-y: var(--section-space-y-mobile);
  }

  .resource-grid {
    grid-template-columns: 1fr;
  }
}

@media (prefers-reduced-motion: reduce) {
  *,
  *::before,
  *::after {
    scroll-behavior: auto !important;
    animation-duration: 0.01ms !important;
    animation-iteration-count: 1 !important;
    transition-duration: 0.01ms !important;
  }
}
```

## 13. Implementation checklist

- [ ] Build semantic page shell and global navigation.
- [ ] Implement responsive header and mobile navigation.
- [ ] Add search field and category selector.
- [ ] Build reusable resource-card component.
- [ ] Add research-highlight and featured-resource sections.
- [ ] Implement light, dark, and system themes.
- [ ] Centralize all colors, typography, spacing, borders, and shadows as tokens.
- [ ] Implement hover, focus, selected, disabled, loading, empty, and error states.
- [ ] Verify keyboard navigation and screen-reader labels.
- [ ] Test desktop, tablet, and mobile layouts.
- [ ] Compare a local screenshot against the live reference and tune visual details.

## 14. Reference and verification notes

Observed public-page content and navigation were reviewed at:

- https://quantum.cloud.ibm.com/

The public page visibly establishes the global navigation, resource-search entry point, QIS/Opt/Sim/ML category labels, research and learning content, developer quickstart, access CTA, featured resources, footer links, and light/system/dark theme choices.

This is a **design-system interpretation**, not a pixel-perfect extraction. Exact font files, CSS variables, spacing measurements, component source, authenticated screens, and responsive behavior require browser-level inspection and screenshot comparison before claiming exact fidelity.
