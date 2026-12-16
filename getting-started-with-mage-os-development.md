---
description: Start developing for Mage-OS with developer mode, the bin/magento commands to run after each change, debugging, and where to build a first module.
keywords: Mage-OS development, getting started, developer mode, bin/magento, cache, setup:upgrade, debugging, first module, first theme
---

# Getting started with Mage-OS development

[TOC]

You customize Mage-OS with your own modules and themes. Never edit files in `vendor/`: your changes would be lost
with the next update. This page assumes an installed store (see the
[Installation guide](/docs/{{version}}/installation-guide)). The
[Architectural overview](/docs/{{version}}/overview-of-the-architectural-components) explains the concepts behind
the steps below.

## Where your code goes

| What | Path | Details |
|------|------|---------|
| Modules: PHP code, configuration, layouts, templates | `app/code/<Vendor>/<Module>/`, or a Composer package | [Module development](/docs/{{version}}/module-development) |
| Themes: the look of the storefront | `app/design/frontend/<Vendor>/<theme>/` | [Theme development](/docs/{{version}}/theme-development) |
| A headless Angular storefront | A separate Angular project | [Getting started with Daffodil](/docs/{{version}}/daffodil-getting-started) |
| Language packs | `app/i18n/<Vendor>/<language>/` | [Component types](/docs/{{version}}/component-types) |

Run every `bin/magento` command from the project root. If your PHP runs in Docker, run them inside the PHP
container.

## Switch to developer mode

```bash
bin/magento deploy:mode:show
bin/magento deploy:mode:set developer
```

In developer mode, Mage-OS:

- shows exceptions with their stack trace in the browser, on the Ignition error page,
- creates static view files (CSS, JavaScript, images) on the first request instead of requiring
  `setup:static-content:deploy`,
- creates generated classes (factories, proxies, plugin interceptors) in `generated/code/` when they're first
  needed,
- writes debug messages to `var/log/debug.log`.

Switching to developer mode deletes `generated/code/`, `generated/metadata/`, `var/cache/`,
`var/view_preprocessed/pub/static/` and `pub/static/`. Don't run `bin/magento setup:di:compile` while you develop: as
long as the compiled configuration is in `generated/metadata/`, Mage-OS uses it and ignores your changes to `di.xml`,
even after `cache:flush`. To undo a compilation, run `rm -rf generated/metadata/*` and `bin/magento cache:flush`.

The caches stay on in developer mode. While you work on layouts and templates, you can turn off the three caches
that hide such changes. Clean the page cache first: while `full_page` is off, `cache:flush` no longer purges Varnish,
so pages that Varnish has already cached keep coming from Varnish:

```bash
bin/magento cache:clean full_page
bin/magento cache:disable layout block_html full_page
```

Turn them on again before you test performance: `bin/magento cache:enable layout block_html full_page`.

> **Note**
> Admin two-factor authentication is on by default. To turn it off on a local machine, see
> [Turn off 2FA on a development machine](/docs/{{version}}/installation-guide#content-turn-off-2fa-on-a-development-machine).

## Commands after a change

| You changed | Run |
|-------------|-----|
| Added a module, or changed `module.xml`, `db_schema.xml`, a data patch or a schema patch | `bin/magento setup:upgrade` |
| XML configuration (`events.xml`, `routes.xml`, `config.xml`, `system.xml`, layout XML, preferences and arguments in `di.xml`), or added a controller | `bin/magento cache:flush` |
| Added, changed or removed a plugin | `rm -rf generated/code/* generated/metadata/*`, then `bin/magento cache:flush` |
| The constructor of a class that has plugins, or the public methods of a class that is injected as a proxy | `rm -rf generated/code/Vendor/Module`, then `bin/magento cache:flush` |
| A template (`.phtml`) | `bin/magento cache:clean block_html full_page`, if these caches are on |
| A translation CSV file | `bin/magento cache:clean translate layout block_html full_page` |
| Hyvä: Tailwind classes in a template or layout file | `npm run build` in the theme's `web/tailwind` directory, or keep `npm run watch` running there |
| Luma: a LESS file | `rm -rf pub/static/frontend/Vendor/theme var/view_preprocessed/pub/static/frontend/Vendor/theme` |
| Luma: a JavaScript file in `view/frontend/web/` | Nothing. Reload with the browser cache disabled |

[Plugins](/docs/{{version}}/plugins) explains why plugins need more than `cache:flush`. The full table, with the
narrower cache types and the frontend builds, is on
[Development workflows](/docs/{{version}}/recommended-development-workflows#content-what-to-run-after-a-change).
The frontend itself is covered in [Getting started with Hyvä](/docs/{{version}}/hyva-getting-started),
[Styling Luma themes with LESS](/docs/{{version}}/styling-luma-themes-with-less) and
[JavaScript in Luma themes](/docs/{{version}}/javascript-in-luma-themes).

Other commands you'll use often:

```bash
bin/magento module:status                # list enabled and disabled modules
bin/magento module:enable Vendor_Module  # enable a module, then run setup:upgrade
bin/magento cache:status                 # show which caches are on
bin/magento indexer:reindex              # rebuild all indexes
bin/magento cron:run                     # run due cron jobs once
bin/magento list                         # show every command
```

Mage-OS also ships n98-magerun2 as `vendor/bin/n98-magerun2`, with commands such as `sys:info`, `dev:console` and
`config:env:set`; see
[Bundled third-party modules](/docs/{{version}}/mage-os-bundled-third-party-modules#content-n98magerun2-dist).
[The project in Git](/docs/{{version}}/recommended-development-workflows#content-the-project-in-git) lists what to
commit and what to leave out.

## Debug

- **Logs** are in `var/log/`: `system.log` gets messages from `info` level up, `exception.log` the logged
  exceptions, and `debug.log` every message including the `debug` level. In developer mode, an uncaught exception
  is shown in the browser but not written to `exception.log`. In default and production mode, the error page shows
  a report number instead; the report is in `var/report/<number>` and the exception in `exception.log`. See
  [Logging](/docs/{{version}}/logging).
- **Template hints** show the template and block class of every block on the storefront. They appear after the
  configuration and page caches are cleaned:

  ```bash
  bin/magento dev:template-hints:enable
  bin/magento cache:clean config full_page
  ```

  Turn them off with `bin/magento dev:template-hints:disable` and clean the same caches.

- **Query log** writes every SQL query to `var/debug/db.log`:

  ```bash
  bin/magento dev:query-log:enable
  bin/magento dev:query-log:disable
  ```

- **DI configuration** of a class, including its preference, constructor arguments and plugins:

  ```bash
  bin/magento dev:di:info "Magento\Catalog\Api\ProductRepositoryInterface"
  ```

- **Xdebug** slows Mage-OS down a lot, so Docker setups such as Warden run it in a separate PHP container that only
  gets the requests you debug.
  [Development workflows](/docs/{{version}}/recommended-development-workflows#content-debug) shows the setup.
- **XSD validation in the IDE.** `bin/magento dev:urn-catalog:generate --ide=phpstorm .idea/misc.xml` maps the
  `urn:magento:` schema locations to the XSD files, so PhpStorm validates and completes XML files.

## Build a first module and theme

These pages take you from here to working code, each with complete, tested files:

- **A module:** [Module development](/docs/{{version}}/module-development) creates a module with `registration.php`
  and `etc/module.xml`, enables it, and adds a configuration value and a storefront controller.
- **A storefront page:** [Storefront controllers and routing](/docs/{{version}}/storefront-controllers-and-routing)
  maps a URL to a controller, and [Layouts, blocks and templates](/docs/{{version}}/layouts-blocks-and-templates)
  renders the page with a template and a view model.
- **Changes to core behaviour:** [Events and observers](/docs/{{version}}/events) runs your code when an event is
  dispatched, and [Plugins](/docs/{{version}}/plugins) changes what a public method does or returns.
- **A theme:** [Theme development](/docs/{{version}}/theme-development) creates a theme with `theme.xml` and
  `registration.php` on Luma or Hyvä, and applies it.

Check your code against the coding standard as described in [Coding standards](/docs/{{version}}/coding-standards)
and [Static testing](/docs/{{version}}/static-testing).

## Related pages

- [Architectural overview](/docs/{{version}}/overview-of-the-architectural-components)
- [Module development](/docs/{{version}}/module-development)
- [Theme development](/docs/{{version}}/theme-development)
- [CLI commands](/docs/{{version}}/cli-commands)
- [Service contracts](/docs/{{version}}/service-contracts)
- [Development workflows](/docs/{{version}}/recommended-development-workflows)
- [Unit testing](/docs/{{version}}/unit-testing)
- [Glossary of terms](/docs/{{version}}/glossary-of-terms)
