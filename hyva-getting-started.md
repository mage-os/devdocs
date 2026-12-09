---
description: Install the Hyvä theme on Mage-OS 4 with the install wizard or Composer, create a child theme of Hyva/default, build its CSS and apply it.
keywords: Hyvä, Mage-OS, install Hyvä, child theme, Hyva/default, Tailwind CSS, npm run build, hyva.config.json, theme.xml
---

# Getting started with Hyvä

[TOC]

This page takes a Mage-OS 4 project to a working Hyvä child theme: install the Hyvä packages, create a child theme of
`Hyva/default`, build its CSS and apply it. If you haven't decided between Hyvä and Luma yet, read
[Choosing a frontend stack](/docs/{{version}}/choosing-a-frontend-stack) first. The
[Hyvä documentation](https://docs.hyva.io/hyva-themes/getting-started/index.html) is the reference for everything
beyond these basics.

## Requirements

- **PHP**: Hyvä's system requirements list PHP 8.1 to 8.4. Mage-OS 4 also supports PHP 8.5, so check
  [Hyvä's requirements](https://docs.hyva.io/hyva-themes/getting-started/index.html) before you combine the two.
- **Node.js** on the machine that builds the theme CSS. The current default theme requires Node.js 22 or newer (see
  `engines` in `web/tailwind/package.json` and the `.nvmrc` file next to it). Hyvä recommends building the CSS on a
  development or build machine, not on the production server.
- **A Hyvä Packagist key**, free from your account at [hyva.io](https://www.hyva.io/), unless you install from
  GitHub.

## Install Hyvä

### With the install wizard

Run `bin/magento install`, choose **Hyvä** and enter your Hyvä project key and API token. The wizard adds the Hyvä
repository and credentials, installs `hyva-themes/magento2-default-theme` before it installs Mage-OS, and activates
the theme at the end. Continue with [After the installation](#content-after-the-installation).

> **Warning**
> In Mage-OS 4.0.0 and 4.1.0, the wizard stores the project key as the user name of the `http-basic` entry in
> `auth.json` ([mageos-magento2#436](https://github.com/mage-os/mageos-magento2/issues/436)); Hyvä's own
> instructions use the user name `token`. If Composer can't authenticate against `hyva-themes.repo.packagist.com`
> later, set the credentials as shown in the next section.

### With Composer

On an installed Mage-OS project, run these commands from the project root. Replace `<packagist-key>` with your Hyvä
Packagist key and `<project-name>` with the project name shown in your hyva.io account:

```bash
composer config --auth http-basic.hyva-themes.repo.packagist.com token <packagist-key>
composer config repositories.private-packagist composer https://hyva-themes.repo.packagist.com/<project-name>/
composer require hyva-themes/magento2-default-theme
bin/magento setup:upgrade
```

The first command writes the key to `auth.json` in the project root; keep that file out of version control. If the
install wizard's Hyvä step ran before, `composer.json` already has a repository named `private-packagist` and
`auth.json` an entry for the host; these commands replace both. Without
a key, run the `composer config repositories.<name> git <url>` commands from the "Installation from GitHub" section
of the [default theme's README](https://github.com/hyva-themes/magento2-default-theme) instead (one Git repository
per Hyvä package), then the same `composer require` and `setup:upgrade`.

`hyva-themes/magento2-default-theme` installs the `Hyva/default` theme and the modules it depends on. After
`setup:upgrade`, these modules are enabled: `Hyva_Theme`, `Hyva_BaseLayoutReset`, `Hyva_CompatModuleFallback`,
`Hyva_Email`, `Hyva_OrderCancellationWebapi`, `Hyva_MollieThemeBundle`, and the Mollie payment modules
`Mollie_Payment` and `Mollie_HyvaCompatibility`, which `Hyva_Theme` requires through
`hyva-themes/magento2-mollie-theme-bundle`.

> **Note**
> For a store that must run under a strict Content Security Policy, Hyvä also publishes a CSP-compatible variant:
> `hyva-themes/magento2-default-theme-csp`, theme `Hyva/default-csp`. Its templates work with the Alpine.js CSP
> build, which Hyvä loads whenever the storefront policy doesn't allow `unsafe-eval`. See
> [Installing Hyvä CSP Default Theme](https://docs.hyva.io/hyva-themes/writing-code/csp/hyva-default-theme-csp-installation.html).

## After the installation

Hyvä recommends these settings for store views that use a Hyvä theme:

```bash
bin/magento config:set customer/captcha/enable 0
bin/magento config:set dev/template/minify_html 0
bin/magento config:set dev/js/merge_files 0
bin/magento config:set dev/js/enable_js_bundling 0
bin/magento config:set dev/js/minify_files 0
bin/magento config:set dev/js/move_script_to_bottom 0
bin/magento config:set dev/css/merge_css_files 0
bin/magento config:set dev/css/minify_files 0
```

- Hyvä doesn't support the legacy Mage-OS captcha. Use Google reCAPTCHA (v3 invisible, v2 invisible or v2 "I'm not
  a robot") instead.
- Built-in minification, merging and bundling don't help on Hyvä pages. If other store views still use Luma, keep
  these settings enabled for them.
- Hyvä uses parts of the GraphQL API. A fresh install has all GraphQL modules enabled; keep them enabled (Hyvä lists
  the required `*GraphQl` modules in its
  [installation guide](https://docs.hyva.io/hyva-themes/getting-started/index.html)).

## Create a child theme

Don't change files in `vendor/hyva-themes/`. Put your changes in a child theme of `Hyva/default` in
`app/design/frontend/<Vendor>/<theme>`. The examples use `Vendor/theme`.

`app/design/frontend/Vendor/theme/registration.php`:

```php
<?php

declare(strict_types=1);

use Magento\Framework\Component\ComponentRegistrar;

ComponentRegistrar::register(ComponentRegistrar::THEME, 'frontend/Vendor/theme', __DIR__);
```

`app/design/frontend/Vendor/theme/theme.xml`:

```xml
<?xml version="1.0"?>
<theme xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
       xsi:noNamespaceSchemaLocation="urn:magento:framework:Config/etc/theme.xsd">
    <title>Vendor Storefront</title>
    <parent>Hyva/default</parent>
</theme>
```

Use `Hyva/default-csp` as the parent if you installed the CSP-compatible variant.

Copy the Tailwind build files of the parent theme into the child theme:

```bash
mkdir -p app/design/frontend/Vendor/theme/web
cp -r vendor/hyva-themes/magento2-default-theme/web/* app/design/frontend/Vendor/theme/web/
```

Tailwind only generates the classes it finds in the files it scans. The child theme's own templates and layout files
are scanned through the `@source` rules in `web/tailwind/tailwind-source.css`. Add the parent theme in
`web/tailwind/hyva.config.json`, so the classes used in its templates are generated as well. Change the `tailwind`
key of the copied file to this and keep the other keys, such as `tokens`:

```json
{
    "tailwind": {
        "include": [
            { "src": "vendor/hyva-themes/magento2-default-theme" }
        ],
        "exclude": []
    }
}
```

For a `Hyva/default-csp` child theme, use `vendor/hyva-themes/magento2-default-theme-csp` as `src`. Modules with Hyvä
templates are added to the build automatically; see
[Hyvä compatibility modules](/docs/{{version}}/hyva-module-compatibility#content-add-your-templates-to-the-tailwind-build).

Override templates and extend layouts the same way as in any Mage-OS theme, for example
`app/design/frontend/Vendor/theme/Magento_Catalog/templates/product/view/product-info.phtml`. See
[Theme development](/docs/{{version}}/theme-development) for the fallback rules. Templates you copy from
`Hyva/default` start from Hyvä's version of the file, not Luma's.

## Build the CSS

Install the npm packages once, then build:

```bash
cd app/design/frontend/Vendor/theme/web/tailwind
npm ci --ignore-scripts
npm run build
```

`npm run build` first generates the files in `web/tailwind/generated/` (module sources, design tokens and fonts),
then writes the minified stylesheet to `web/css/styles.css`. Run it again after every template change that adds
Tailwind classes, and before every deployment.

To run npm without changing directories, pass the path with `--prefix`:

```bash
npm --prefix app/design/frontend/Vendor/theme/web/tailwind run build
```

## Apply the theme

Register the new theme and check that Mage-OS knows it:

```bash
bin/magento setup:upgrade
bin/magento theme:registration:status
```

`theme:registration:status` lists themes that exist on disk but are not registered yet. In developer mode, opening
any admin page also registers new themes.

Then assign the theme in the Admin under **Content > Design > Configuration**: edit the scope (global, website or
store view) and select **Vendor Storefront**. If you set it on a store view only, also set a theme on the website
level; Hyvä reports storefront issues when the website is left at "No Theme".

To assign it from the command line instead, look up the theme ID in the `theme` table and set the theme for the
default scope. This is what the install wizard does for `Hyva/default`:

```bash
vendor/bin/n98-magerun2 db:query "SELECT theme_id, theme_path FROM theme WHERE area = 'frontend'"
bin/magento config:set design/theme/theme_id <theme-id>
bin/magento cache:clean config layout full_page
```

In the Admin, the ID is in the hidden **ID** column of **Content > Design > Themes**.

In developer mode the theme shows up right away. In production mode run `npm run build` and then
`bin/magento setup:static-content:deploy`, which copies `web/css/styles.css` to `pub/static`;
[Deploying to production](/docs/{{version}}/production-deployment#content-build) shows where the build fits.

The checkout page shows "No Checkout module installed" until you add a checkout, because the Hyvä default theme
doesn't include one.
[Checkout options with Hyvä](/docs/{{version}}/choosing-a-frontend-stack#content-checkout-options-with-hyvä) lists
the choices, such as `hyva-themes/magento2-luma-checkout`.

## Developer-mode tips

- Keep `npm run watch` (or its alias `npm start`) running while you edit templates. It regenerates `styles.css`
  whenever you save a file. For automatic browser reloads, run
  `npm run browser-sync -- --proxy https://your-store.test --https` with your store URL and open
  `https://localhost:3000`. `npx` downloads browser-sync the first time; it isn't in `package.json`.
- After layout XML or template changes, clean the caches that store rendered output:
  `bin/magento cache:clean layout block_html full_page`.
- `bin/magento dev:template-hints:enable` shows which template renders each block. Disable it again with
  `bin/magento dev:template-hints:disable`.
- Keep the browser console open. Hyvä pages don't load RequireJS, so an error such as `require is not defined` points
  to a module that needs Hyvä support; see [Hyvä compatibility modules](/docs/{{version}}/hyva-module-compatibility).
- `app/etc/hyva-themes.json` lists the modules whose templates are added to the Tailwind build. `setup:install` and
  `setup:upgrade` regenerate it. To regenerate it by hand, for example after `module:enable` or `module:disable`,
  run `bin/magento cache:clean` and then `bin/magento hyva:config:generate`.

### Test against a strict CSP

By default the storefront CSP only reports violations, and `script-src` allows `unsafe-inline` and `unsafe-eval`. To
check your own Alpine.js code against a strict policy on a development instance, enforce the policy and remove both
keywords. `bin/magento config:set` rejects these paths, so write them to `app/etc/env.php`, for example with
magerun2, which ships with Mage-OS 4:

```bash
vendor/bin/n98-magerun2 config:env:set system/default/csp/mode/storefront/report_only 0
vendor/bin/n98-magerun2 config:env:set system/default/csp/policies/storefront/scripts/inline 0
vendor/bin/n98-magerun2 config:env:set system/default/csp/policies/storefront/scripts/eval 0
bin/magento app:config:import
bin/magento cache:flush
```

Without `unsafe-eval`, Hyvä loads the Alpine.js CSP build automatically. The regular `Hyva/default` theme isn't
CSP-compatible: its own components (header, price box, reviews) then fail and fill the console with errors. Test on
`Hyva/default-csp` or a child of it, or filter the console for your own components. To go back to the default
policy, remove the three settings with `vendor/bin/n98-magerun2 config:env:delete <path>` and run
`bin/magento app:config:import` again. See
[Configuring CSP in Magento](https://docs.hyva.io/hyva-themes/writing-code/csp/csp-magento-configuration.html).

## Related pages

- [Alpine.js components in Hyvä](/docs/{{version}}/hyva-alpine-components): write interactive templates.
- [Hyvä compatibility modules](/docs/{{version}}/hyva-module-compatibility): make modules render on Hyvä.
- Hyvä docs: [Working with Tailwind CSS](https://docs.hyva.io/hyva-themes/working-with-tailwindcss/index.html),
  [Generating CSS](https://docs.hyva.io/hyva-themes/working-with-tailwindcss/generating-css.html) and
  [Upgrading](https://docs.hyva.io/hyva-themes/upgrading/index.html).
