---
description: Compare Hyvä, Luma and a headless Daffodil storefront for Mage-OS 4. Check extension compatibility, deployment and checkout before you choose.
keywords: Mage-OS frontend, Hyvä, Luma, Daffodil, Angular, headless, GraphQL, Alpine.js, Tailwind CSS, RequireJS, KnockoutJS, compatibility modules, checkout, bin/magento install
---

# Choosing a frontend stack

[TOC]

First decide which application renders the storefront. With **Luma** or **Hyvä**, Mage-OS builds the page from
layout XML, blocks and PHP templates. With a headless storefront such as **Daffodil**, a separate application
renders the page using data from the [GraphQL API](/docs/{{version}}/graphql-apis).

| Project requirement | Start with |
| --- | --- |
| Keep existing LESS, RequireJS widgets and the standard checkout | [Luma](/docs/{{version}}/theme-development), which ships with Mage-OS |
| Build a PHP theme with Tailwind CSS and Alpine.js | [Hyvä](/docs/{{version}}/hyva-getting-started), which the install wizard recommends |
| Build and deploy an Angular storefront independently of the PHP application | [Daffodil](/docs/{{version}}/daffodil-getting-started) with the Magento GraphQL drivers |

## What each stack is built on

Luma and Hyvä share the theme system. Their CSS and JavaScript differ, so check which templates and
extensions you can reuse before switching themes.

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

### A headless storefront with Daffodil

[Daffodil](https://github.com/graycoreio/daffodil) provides Angular components and drivers that connect features
such as products and navigation to Mage-OS. You can try it against a development store without switching the
theme in the Admin.

The [starter application](/docs/{{version}}/daffodil-getting-started#content-what-the-starter-includes)
provides a catalog example. Plan for category pages, cart, checkout and account flows. Decide how to serve
storefront URLs, media and GraphQL on the deployed site.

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
- **Daffodil** publishes its Angular packages on npm under the
  [MIT license](https://github.com/graycoreio/daffodil/blob/v0.95.1/LICENSE).

## Extension compatibility

On **Daffodil**, check which features reach the application through GraphQL. A PHP block added by a module
won't appear in Angular. [Module compatibility with Daffodil](/docs/{{version}}/daffodil-module-compatibility)
shows how to get a field from the store into a component.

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
| [`MageOS_PasskeyAuth`](/docs/{{version}}/mage-os-module-passkey-auth#content-luma-and-hyvä-support) | The sign-in button loaded on both themes. Install version 1.1.0 and test your sign-in flow. |
| [`MageOS_ThemeOptimization`](/docs/{{version}}/mage-os-module-theme-optimization#content-luma-and-hyvä) | The product page kept the speculation rules. Hyvä handles the mini cart when a page is restored. |
| [`MageOS_Seo`](/docs/{{version}}/mage-os-module-seo#content-luma-and-hyvä) | With structured data enabled, the product page contained product JSON-LD. Check for duplicate markup from other extensions. |
| [`MageOS_Faq`](/docs/{{version}}/mage-os-module-faq#content-luma-and-hyvä) | The questions opened and closed. Add the styling in the theme because Hyvä doesn't compile the module's LESS. |
| `Magento_InventoryStockVisualizer` | The enabled panel was absent on the simple product page. Its interactive modes use Knockout and `text/x-magento-init`. Plan a Hyvä implementation if you need them. |

> **Warning**
> Mage-OS 4.0.0 to 4.2.0 ship `MageOS_PasskeyAuth` 1.0.2. On Hyvä, this version can delete the wrong passkey when a
> customer has several, and it doesn't register itself for the Tailwind build
> ([module-passkey-auth#24](https://github.com/mage-os/module-passkey-auth/issues/24)).
> [Install version 1.1.0](/docs/{{version}}/mage-os-module-passkey-auth#content-install-version-110), which fixes both.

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

First check which application serves the public URLs. For a Daffodil project, look for `@daffodil/` packages
in the Angular application's `package.json` and the driver configuration in `src/app/app.config.ts`. The theme
assigned in the Admin only identifies what Mage-OS renders on requests that reach its theme system.

For theme pages, check whether `composer show 'hyva-themes/*'` lists Hyvä packages. Look up the theme assigned
to each scope in `design/theme/theme_id`.

```bash
vendor/bin/n98-magerun2 db:query "SELECT c.scope, c.scope_id, t.theme_path FROM core_config_data c JOIN theme t ON t.theme_id = c.value WHERE c.path = 'design/theme/theme_id'"
```

A Hyvä theme has a `theme_path` starting with `Hyva/` or a `<parent>` chain leading to `Hyva/default` or
`Hyva/default-csp`. To switch a store view between Luma and Hyvä, apply the new theme as described in
[Theme development](/docs/{{version}}/theme-development#content-register-apply-and-deploy-the-theme).

## Before you decide

- List the storefront extensions the project needs. Check theme support or try the API operations the Angular
  application will need.
- Pick the checkout and test the payment and shipping methods. For a headless checkout, follow a
  [cart through order placement](/docs/{{version}}/graphql-apis#content-carts-and-checkout).
- Plan the build. A Hyvä theme's `styles.css` is generated with `npm run build` before
  `bin/magento setup:static-content:deploy` runs, so your build needs Node.js. Luma's CSS is generated by
  `bin/magento setup:static-content:deploy` alone. Build and deploy the Daffodil application separately.

## Related pages

**Both themes**

- [Theme development](/docs/{{version}}/theme-development)
- [Layouts, blocks and templates](/docs/{{version}}/layouts-blocks-and-templates)
- [Layout XML](/docs/{{version}}/layout_xml) and [view.xml reference](/docs/{{version}}/view_xml)
- [Widgets](/docs/{{version}}/widgets)

**Luma**

- [Styling Luma themes with LESS](/docs/{{version}}/styling-luma-themes-with-less)
- [JavaScript in Luma themes](/docs/{{version}}/javascript-in-luma-themes)
- [UI components in Luma](/docs/{{version}}/ui-components)

**Hyvä**

- [Getting started with Hyvä](/docs/{{version}}/hyva-getting-started)
- [Alpine.js components in Hyvä](/docs/{{version}}/hyva-alpine-components)
- [Hyvä compatibility modules](/docs/{{version}}/hyva-module-compatibility)
- The [Hyvä documentation](https://docs.hyva.io/hyva-themes/getting-started/index.html) for everything beyond these
  pages

**Daffodil**

- [Getting started with Daffodil](/docs/{{version}}/daffodil-getting-started)
- [Angular components in Daffodil](/docs/{{version}}/daffodil-angular-components)
- [Module compatibility with Daffodil](/docs/{{version}}/daffodil-module-compatibility)
