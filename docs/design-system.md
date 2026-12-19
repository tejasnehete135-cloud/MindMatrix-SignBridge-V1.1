# SignBridge design system

## Foundations

`frontend/css/design-tokens.css` defines the shared dark and light palettes, typography, spacing, radii, shadows and transitions. All website pages load it. `design-system.css` applies common visual treatments after page styles.

Use semantic tokens for surfaces and text. Use the primary violet action for the main action on each surface. Reserve blue for accents and use the status colors for success, warning and error messages.

## Typography and spacing

Use the heading and body font tokens with system fallbacks. The spacing scale runs from 4px to 48px. Prefer the shared spacing and radius tokens when adding layouts.

## Components

- Buttons use `btn-primary`, `btn-secondary`, `btn-outline`, `btn-ghost` or `btn-danger`.
- Cards use `card` or `ui-card`.
- Form fields use `field` or `ui-input`.
- Icons use inline SVG with `ds-icon` and current color.
- `ds-stack` and `ds-cluster` provide consistent spacing for new layouts.
- Visible keyboard focus, reduced motion and high contrast preferences should remain available.

## Maintenance

Keep page-specific layout rules in their page stylesheets. Add reusable visual values to the token file and shared component styling to the design system or components stylesheet.
