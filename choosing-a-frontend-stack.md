---
description: Compare Hyvä and Luma for a Mage-OS 4 storefront, covering technology, installer support, licensing, extension compatibility and checkout.
keywords: Mage-OS frontend, Hyvä, Luma, Alpine.js, Tailwind CSS, RequireJS, KnockoutJS, compatibility modules, checkout, bin/magento install
---

# Choosing a frontend stack

[TOC]

A Mage-OS 4 storefront runs on one of two frontend stacks: **Luma**, which ships with Mage-OS, or **Hyvä**, a
separate theme that the `bin/magento install` wizard recommends. Both use the same theme, layout XML, block and
template system. They differ in the CSS and JavaScript they use, so templates and extensions written for one stack
don't automatically work on the other. Decide before you build the theme: switching later means rebuilding it.

## What each stack is built on

| | Luma | Hyvä |
| --- | --- | --- |
| Theme | `Magento/luma`, a child of `Magento/blank`, installed with Mage-OS | `Hyva/default` from `hyva-themes/magento2-default-theme`, plus the `Hyva_Theme` module |
| CSS | LESS, compiled server-side by Mage-OS | Tailwind CSS 4 (Hyvä 1.4 and later), compiled with npm in the theme's `web/tailwind` directory |
| JavaScript | RequireJS, jQuery and jQuery UI widgets, KnockoutJS, UI components | Alpine.js 3, mostly inline in `.phtml` templates. No RequireJS, jQuery or KnockoutJS |
| Build tools | `bin/magento` only | Node.js on the machine that builds the CSS (the current default theme requires Node.js 22 or newer) |

The Hyvä default theme is not based on Luma. It is a separate theme with its own templates, so Luma template
overrides and LESS customizations don't carry over to it. You can still run Luma and Hyvä themes on different store
views of the same installation.

## What the installer offers

The `bin/magento install` wizard asks **Install a theme?** and then offers two themes:

- **Hyvä**, preselected and labeled as recommended. The wizard asks for your Hyvä project key and API token, then,
  before Mage-OS itself is installed:
  - adds the credentials to `auth.json` (an `http-basic` entry for `hyva-themes.repo.packagist.com`),
  - adds the repository `https://hyva-themes.repo.packagist.com/<project-key>/` to `composer.json` under the name
    `private-packagist`,
  - runs `composer require hyva-themes/magento2-default-theme`.

  After the installation it sets `design/theme/theme_id` to the Hyvä theme at the default scope and cleans the
  `config`, `layout` and `full_page` caches.
- **Luma**, which is already installed. The wizard changes nothing.

> **Warning**
> In Mage-OS 4.0.0 and 4.1.0, the wizard writes the Hyvä project key as the Composer user name in `auth.json`, while
> Hyvä's instructions use `token` ([mageos-magento2#436](https://github.com/mage-os/mageos-magento2/issues/436)). The
> Composer step can fail because of it.

If you answer **no** to "Install a theme?", the wizard also keeps Luma. If the Composer step for Hyvä fails, the wizard
asks whether to continue without Hyvä; if you continue, the store uses Luma and you can install Hyvä later as
described in [Getting started with Hyvä](/docs/{{version}}/hyva-getting-started).

## Licensing and package access

- **Luma** is part of Mage-OS, licensed under OSL-3.0 and AFL-3.0, and installed from `https://repo.mage-os.org/`
  with the rest of Mage-OS.
- **The Hyvä theme** has been free and open source since November 10, 2025: the default theme is licensed under
  OSL-3.0 and AFL-3.0, the `Hyva_Theme` module under OSL-3.0. You install it from Hyvä's Packagist repository with a
  free key from your account at [hyva.io](https://www.hyva.io/) (up to five keys per account), or from the GitHub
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

Some of Mage-OS 4's own storefront modules support both stacks: `MageOS_RMA` and `MageOS_PasskeyAuth`, for example,
ship `hyva_*` layout files and Hyvä templates next to their Luma files.

## Checkout options with Hyvä

On Luma, the storefront uses the standard Mage-OS checkout (`Magento_Checkout`, built with KnockoutJS and UI
components).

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

## Before you decide

- List the storefront extensions the project needs and check Hyvä support for each one.
- Pick the checkout: the standard checkout (Luma, or through the fallback on Hyvä), Hyvä Checkout or a third-party
  checkout.
- Plan the build: a Hyvä theme's `styles.css` is generated with `npm run build` before
  `bin/magento setup:static-content:deploy` runs, so your build needs Node.js. Luma's CSS is generated by
  `bin/magento setup:static-content:deploy` alone.

## What to read next

For both stacks:

- [Theme development](/docs/{{version}}/theme-development)
- [Layouts, blocks, and templates](/docs/{{version}}/layouts-blocks-and-templates)
- [Layout XML reference](/docs/{{version}}/layout_xml) and [view.xml reference](/docs/{{version}}/view_xml)
- [Widgets](/docs/{{version}}/widgets)

For Luma:

- [Styling Luma themes with LESS](/docs/{{version}}/styling-luma-themes-with-less)
- [JavaScript in Luma themes](/docs/{{version}}/javascript-in-luma-themes)
- [UI components and Knockout](/docs/{{version}}/ui-components)

For Hyvä:

- [Getting started with Hyvä](/docs/{{version}}/hyva-getting-started)
- [Alpine.js components in Hyvä](/docs/{{version}}/hyva-alpine-components)
- [Hyvä compatibility modules](/docs/{{version}}/hyva-module-compatibility)
- The [Hyvä documentation](https://docs.hyva.io/hyva-themes/getting-started/index.html) for everything beyond these
  pages
