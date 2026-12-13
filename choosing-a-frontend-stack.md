---
description: Compare Hyvä and Luma for a Mage-OS 4 storefront, covering technology, installer support, licensing, extension compatibility and checkout.
keywords: Mage-OS frontend, Hyvä, Luma, Alpine.js, Tailwind CSS, RequireJS, KnockoutJS, compatibility modules, checkout, bin/magento install
---

# Choosing a frontend stack

[TOC]

A Mage-OS 4 storefront runs on one of two frontend stacks: **Luma**, which ships with Mage-OS, or **Hyvä**, a
separate theme that the `bin/magento install` wizard recommends. Both use the same theme, layout XML, block and
template system. They differ in the CSS and JavaScript they use, so templates and extensions written for one stack
don't automatically work on the other. Decide before you build the theme: switching later means rebuilding it. A
headless storefront that uses the [GraphQL API](/docs/{{version}}/graphql-apis) is a third option, which these pages
don't cover.

## What each stack is built on

| | Luma | Hyvä |
| --- | --- | --- |
| Theme | `Magento/luma`, a child of `Magento/blank`, installed with Mage-OS | `Hyva/default` from `hyva-themes/magento2-default-theme`, plus the `Hyva_Theme` module |
| CSS | LESS, compiled server-side by Mage-OS | [Tailwind CSS 4](https://docs.hyva.io/hyva-themes/working-with-tailwindcss/updating-to-tailwind-4.html) since Hyvä 1.4, compiled with npm in the theme's `web/tailwind` directory |
| JavaScript | RequireJS, jQuery and jQuery UI widgets, KnockoutJS, UI components | Alpine.js 3, mostly inline in `.phtml` templates. No RequireJS, jQuery or KnockoutJS |
| Build tools | `bin/magento` for server-side compilation | Node.js 22 or newer for [Hyvä 1.5.7](https://github.com/hyva-themes/magento2-default-theme/blob/1.5.7/web/tailwind/package.json) |

To compare page load times and transfer sizes on the same catalog, see
[Compare Luma and Hyvä](/docs/{{version}}/performance-testing#content-compare-luma-and-hyvä).

Hyvä also publishes a variant for stores that must run under a strict Content Security Policy,
`hyva-themes/magento2-default-theme-csp` with the theme `Hyva/default-csp`. Its Alpine.js components are written
without inline expressions, and yours must be too; see
[Alpine.js components in Hyvä](/docs/{{version}}/hyva-alpine-components).

The Hyvä default theme is not based on Luma. It is a separate theme with its own templates, so Luma template
overrides and LESS customizations don't carry over to it. You can still run Luma and Hyvä themes on different store
views of the same installation.

## What the installer offers

The `bin/magento install` wizard asks **Install a theme?** and offers two themes: **Hyvä**, preselected and labeled
as recommended, for which it asks for your Hyvä project key and API token, and **Luma**, which is already installed. If
you answer **no**, or if the Composer step for Hyvä fails and you continue without it, the store uses Luma. What the
wizard does for Hyvä, and its known problem with the credentials, is on
[Getting started with Hyvä](/docs/{{version}}/hyva-getting-started#content-with-the-install-wizard). The other
questions are on the [Installation guide](/docs/{{version}}/installation-guide).

## Licensing and package access

- **Luma** is part of Mage-OS, licensed under OSL-3.0 and AFL-3.0, and installed from `https://repo.mage-os.org/`
  with the rest of Mage-OS.
- **The Hyvä theme** has been free and open source since November 10, 2025: the default theme is licensed under
  OSL-3.0 and AFL-3.0, the `Hyva_Theme` module under OSL-3.0. You install it from Hyvä's Packagist repository with a
  free key from your account at [hyva.io](https://www.hyva.io/), or from the GitHub
  repositories listed in the
  [default theme's README](https://github.com/hyva-themes/magento2-default-theme). The
  Packagist key also gives you the compatibility modules that Hyvä hosts.
- **Hyvä Checkout, Hyvä Commerce and Hyvä UI** are separate commercial products. The theme doesn't need any of them.

## Extension compatibility

On **Luma**, extensions built for the standard Mage-OS / Magento Open Source frontend work as their vendors ship them.

On **Hyvä**, pages don't load RequireJS, jQuery or KnockoutJS, and a module's LESS files are not part of the
Tailwind build. The storefront part of a module that relies on them needs Hyvä support, either built into the module
or added by a separate compatibility module. Modules without storefront output (admin pages, cron jobs, APIs) are not
affected. Before you choose Hyvä, check every storefront extension the project needs; see
[Hyvä compatibility modules](/docs/{{version}}/hyva-module-compatibility) for how to check and where to find
existing compatibility modules.

These checks used Mage-OS 4.1.0 and a child of `Hyva/default` 1.5.7. The guest return and sign-in pages were
also checked on `Hyva/default-csp` 1.5.7 with
[strict CSP](/docs/{{version}}/hyva-getting-started#content-test-against-a-strict-csp).

| Module | What to check when switching from Luma |
| --- | --- |
| [`MageOS_RMA`](/docs/{{version}}/mage-os-module-rma#content-luma-and-hyvä-support) | The guest return form listed both eligible items on the regular theme. Under strict CSP it listed none. |
| [`MageOS_PasskeyAuth`](/docs/{{version}}/mage-os-module-passkey-auth#content-luma-and-hyvä-support) | The sign-in button loaded on both themes. Include the module in the CSS build and test your sign-in flow. |
| [`MageOS_ThemeOptimization`](/docs/{{version}}/mage-os-module-theme-optimization#content-luma-and-hyvä) | The product page kept the speculation rules. Hyvä handles the mini cart when a page is restored. |
| [`MageOS_Seo`](/docs/{{version}}/mage-os-module-seo#content-luma-and-hyvä) | With structured data enabled, the product page contained product JSON-LD. Check for duplicate markup from other extensions. |
| [`MageOS_Faq`](/docs/{{version}}/mage-os-module-faq#content-luma-and-hyvä) | The questions opened and closed. Add the styling in the theme because Hyvä doesn't compile the module's LESS. |
| `Magento_InventoryStockVisualizer` | The enabled panel was absent on the simple product page. Its interactive modes use Knockout and `text/x-magento-init`. Plan a Hyvä implementation if you need them. |

> **Warning**
> In Mage-OS 4.0.0 and 4.1.0, `MageOS_PasskeyAuth` doesn't register itself for the Tailwind build
> ([module-passkey-auth#24](https://github.com/mage-os/module-passkey-auth/issues/24)).
> [Hyvä compatibility modules](/docs/{{version}}/hyva-module-compatibility) shows how to include it in the theme.

### Page Builder and widgets

Publish a representative page before committing to a theme. Check the content on the storefront at mobile and
desktop widths, including sliders, tabs and custom content types. The test page rendered a Page Builder text row,
a static block, a page link, a product grid and an FAQ. See
[Widgets in Luma and Hyvä](/docs/{{version}}/widgets#content-widgets-in-luma-and-hyvä).

## Checkout options with Hyvä

On Luma, the storefront uses the standard Mage-OS checkout (`Magento_Checkout`, built with KnockoutJS and UI
components). [Customize the Luma checkout](/docs/{{version}}/customize-the-luma-checkout) shows how to change it.

The Hyvä default theme doesn't provide a checkout of its own; Hyvä calls itself a "bring your own checkout" theme.
Without a checkout solution, the checkout page only shows the notice "No Checkout module installed". The options
are:

- **The Luma checkout through the theme fallback.** The free `hyva-themes/magento2-luma-checkout` module installs
  `hyva-themes/magento2-theme-fallback` and configures it to render the checkout (`checkout/index`) and the PayPal and
  login requests it uses (`paypal/express/review`, `paypal/express/saveShippingMethod`, `paypal/transparent/redirect`,
  `paypal/transparent/response` and `customer/ajax/login`) with a Luma-based theme, `frontend/Magento/luma` by
  default. The fallback is active as soon as the module is installed. These pages load RequireJS, KnockoutJS,
  jQuery and Luma's CSS instead of Tailwind CSS and Alpine.js, so they need their own styling to match the Hyvä
  storefront. Hyvä lists third-party Luma checkouts that work through the same fallback, such as OneStepCheckout,
  `Amasty_Checkout` and `Mageplaza_Osc`, in its
  [Luma checkout FAQ](https://docs.hyva.io/hyva-checkout/faq/luma-checkout-faq.html).
- **Hyvä Checkout**, a commercial product from Hyvä, built on Magewire. It can be enabled per store view.
- **Third-party checkouts** with Hyvä support, listed in Hyvä's
  [compatibility module tracker](https://gitlab.hyva.io/hyva-public/module-tracker/-/boards).

The theme fallback is not limited to the checkout: it can serve any route or URL path with a Luma theme, which lets
you move an existing Luma store to Hyvä page by page. See
[Luma theme fallback](https://docs.hyva.io/hyva-themes/building-your-theme/luma-theme-fallback.html) in the Hyvä docs.

## Which stack a project uses

Check this before you write a template or JavaScript for an existing project. If `composer show 'hyva-themes/*'`
lists packages, Hyvä is installed. Which theme each scope uses is in `design/theme/theme_id`:

```bash
vendor/bin/n98-magerun2 db:query "SELECT c.scope, c.scope_id, t.theme_path FROM core_config_data c JOIN theme t ON t.theme_id = c.value WHERE c.path = 'design/theme/theme_id'"
```

A Hyvä theme has a `theme_path` starting with `Hyva/` or a `<parent>` chain leading to `Hyva/default` or
`Hyva/default-csp`. To switch a store view to the other stack, apply a theme of that stack to it, as described in
[Theme development](/docs/{{version}}/theme-development#content-register-apply-and-deploy-the-theme).

## Before you decide

- List the storefront extensions the project needs and check Hyvä support for each one.
- Pick the checkout: the standard checkout (Luma, or through the fallback on Hyvä), Hyvä Checkout or a third-party
  checkout.
- Plan the build: a Hyvä theme's `styles.css` is generated with `npm run build` before
  `bin/magento setup:static-content:deploy` runs, so your build needs Node.js. Luma's CSS is generated by
  `bin/magento setup:static-content:deploy` alone.

## Related pages

For both stacks:

- [Theme development](/docs/{{version}}/theme-development)
- [Layouts, blocks and templates](/docs/{{version}}/layouts-blocks-and-templates)
- [Layout XML](/docs/{{version}}/layout_xml) and [view.xml reference](/docs/{{version}}/view_xml)
- [Widgets](/docs/{{version}}/widgets)

For Luma:

- [Styling Luma themes with LESS](/docs/{{version}}/styling-luma-themes-with-less)
- [JavaScript in Luma themes](/docs/{{version}}/javascript-in-luma-themes)
- [UI components in Luma](/docs/{{version}}/ui-components)

For Hyvä:

- [Getting started with Hyvä](/docs/{{version}}/hyva-getting-started)
- [Alpine.js components in Hyvä](/docs/{{version}}/hyva-alpine-components)
- [Hyvä compatibility modules](/docs/{{version}}/hyva-module-compatibility)
- The [Hyvä documentation](https://docs.hyva.io/hyva-themes/getting-started/index.html) for everything beyond these
  pages
