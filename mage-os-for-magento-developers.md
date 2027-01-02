---
description: Where Mage-OS 4.2.0 differs from stock Magento Open Source and from what tutorials and AI assistants assume, with known issues and workarounds.
keywords: Mage-OS, Magento Open Source, differences, compiled plugins, interceptors, OpenSearch, Valkey, two-factor authentication, Varnish, known issues
---

# Mage-OS for Magento developers

[TOC]

Mage-OS 4.2.0 is Magento Open Source 2.4.9 plus community fixes, extra modules and changed defaults. Most Magento
documentation, tutorials and AI assistants describe stock Magento, and a few of their instructions fail on Mage-OS or
behave differently. This page lists those differences. Read it before you follow a Magento guide, and give it to your AI
assistant. [Overview of Mage-OS](/docs/{{version}}/overview-of-mage-os) explains the project, and
[Core features](/docs/{{version}}/core-features) lists the modules Mage-OS adds, and
[Mage-OS modules](/docs/{{version}}/mage-os-modules) documents each of them.
[Inspect a project before you change it](/docs/{{version}}/inspect-a-project) lists the commands that show what a
project runs, and rules for AI assistants.

## What stays the same

- PHP namespaces and module names (`Magento\Catalog`, `Magento_Catalog`), `bin/magento`, `app/code`, `di.xml`, layout
  XML, `db_schema.xml` and the web APIs work as in Magento 2.4.9.
- For shared code, require the `magento/*` package with a constraint that
  includes the version Mage-OS replaces. For example, `mage-os/framework` 4.2.0
  satisfies `magento/framework` `^103.0` through its `replace` entry for
  103.0.9. [Modules added by Mage-OS](/docs/{{version}}/mage-os-modules) can
  have their own package versions.

## Install and requirements

- **PHP 8.3, 8.4 or 8.5.** The `mage-os/product-community-edition` package requires `~8.3.0||~8.4.0||~8.5.0`.
- **Packages come from `https://repo.mage-os.org/`** and are installed to `vendor/mage-os/`. Install a project with
  `composer create-project --repository-url=https://repo.mage-os.org/ mage-os/project-community-edition .`
- **The version command** prints both versions: `bin/magento --version` shows
  `Mage-OS CLI 4.2.0 (based on Magento 2.4.9)`.
- **An interactive installer** runs with `bin/magento install`. It asks for the environment, database, admin user,
  store, search engine, Redis, RabbitMQ and theme (Hyvä or Luma). `bin/magento setup:install` still works. See the
  [installation guide](/docs/{{version}}/installation-guide).
- **Hyvä isn't bundled.** A project starts with Luma; no `hyva-themes/*` package is installed unless you choose Hyvä in
  the installer or require it yourself. See [Choosing a frontend stack](/docs/{{version}}/choosing-a-frontend-stack).
- **The project template requires two Composer plugins.** `mage-os/composer-root-update-plugin` adds
  `composer require-commerce`, which moves the pinned Mage-OS versions in the root `composer.json` to a new release.
  `mage-os/composer-dependency-version-audit-plugin` warns during `composer install` and `composer update` when
  packagist.org has a higher version of a package than your other repositories, and stops when the package is required
  with a version range. See [Versions and updates](/docs/{{version}}/versions-and-updates).
- **Some upstream modules are missing.** Mage-OS 4.2.0 doesn't install the Adobe IMS and Adobe Stock modules, Advanced
  Reporting (`Magento_Analytics`) or `Magento_Marketplace`. Check `bin/magento module:status` before you rely on a core
  module you know from Magento.
  [Migrate from Magento Open Source](/docs/{{version}}/migrate-magento-open-source-to-mage-os) says what to do when an
  extension requires one of them.

## Services

- **Search is OpenSearch.** `--search-engine` accepts `opensearch` and `elasticsearch8`. There is no MySQL search
  engine: `bin/magento setup:upgrade` stops on a store that still uses it.
- **Valkey works as cache and page cache.** `setup:config:set --cache-backend` and `--page-cache` accept `redis` and
  `valkey`. Give each installation separate logical databases for its caches. In 4.0.0 to 4.2.0, `cache:flush` clears
  the shared `cache:all_ids` index even when installations in the same database have different cache prefixes.
- **Sessions in Valkey need Mage-OS 4.2.0 for the `valkey` handler.** In 4.0.0 and 4.1.0, `--session-save=valkey` is
  accepted but stores sessions in PHP's file storage
  ([mageos-magento2#435](https://github.com/mage-os/mageos-magento2/issues/435)). Use `--session-save=redis` with the
  Valkey host there.
- **Varnish configuration comes from a bundled module.** `bin/magento varnish:vcl:generate` belongs to
  `elgentos/magento2-varnish-extended`. In 4.0.0 to 4.2.0 it needs all of its options and a fix of the generated file
  before Varnish accepts it ([mageos-magento2#439](https://github.com/mage-os/mageos-magento2/issues/439)).
  [Deploying to production](/docs/{{version}}/production-deployment#content-full-page-cache-varnish) has the command.
- **No database replicas.** A `slave_connection` section in `app/etc/env.php` is ignored. See
  [Basic configuration](/docs/{{version}}/basic-configuration).

## Code and caches

- **Plugins are compiled.** `creatuity/magento2-interceptors` generates the plugin calls into the interceptor
  classes, and the plugin list is kept in `generated/metadata/`. After you add, change or remove a plugin
  declaration, `bin/magento cache:flush` isn't enough: in developer mode, delete `generated/code/*` and
  `generated/metadata/*` first. [Plugins](/docs/{{version}}/plugins) has the commands, also for production mode.
- **There are 16 cache types.** `compiled_plugins`, from the interceptor module, is the extra one.
- **Objects can be lazy.** On PHP 8.4 and later, after `setup:di:compile`, the object manager creates most core
  objects only when they are first used. The same goes for your own classes if their constructor does nothing but
  assign its parameters. So don't rely on a dependency's constructor having run.
  `#[\Magento\Framework\ObjectManager\Attribute\NonLazy]` on a class makes it eager, and
  `'lazy_object_loading_disabled' => true` in `app/etc/env.php` turns the feature off. See the
  [architectural overview](/docs/{{version}}/overview-of-the-architectural-components).
- **The storefront has eight routers.** Mage-OS adds two to the six of Magento Open Source: one for `llms.txt`
  (`MageOS_Aeo`) and one for the Ignition error page (`Swissup_Ignition`). CMS pages normally go through the URL
  rewrite router.
- **Language packages are empty.** The `mage-os/language-*` packages only contain `language.xml` and
  `registration.php`, no translations.
- **Developer mode shows the Ignition error page.** `swissup/module-ignition` renders uncaught exceptions in the
  browser, and developer mode doesn't write them to `var/log/exception.log`. In default and production mode, the error
  page shows a report number and the report is in `var/report/`.

## Storefront and Admin

- **The Admin uses the M137 theme.** `admin/system_admin_design/active_theme` is `MageOS/m137-admin-theme`, a child of
  `Magento/backend` with its own fonts, colors and icons. Admin CSS, screenshots and MFTF selectors made on Magento
  can differ. See [Admin theme switcher](/docs/{{version}}/mage-os-module-theme-adminhtml-switcher).
- **The storefront keeps pages in the back/forward cache, prefetches links and animates page changes.**
  `MageOS_ThemeOptimization` turns all three on by default. A page restored from the back/forward cache doesn't run its
  load handlers again; the module refreshes only the customer data. Switch the features off with
  `system/bfcache/general/enable`, `system/speculation_rules/enable` and `system/view_transitions/enable`. See
  [Theme optimization](/docs/{{version}}/mage-os-module-theme-optimization).

## Admin and API security

- **Two-factor authentication is on by default.** `Magento_TwoFactorAuth` offers several providers, such as Google
  Authenticator, and with `MageOS_PasskeyAuth` passkeys. To turn it off on a development machine, disable
  `Magento_TwoFactorAuth` together with `MageOS_PasskeyAuth`, which depends on it, as described in
  [Turn off 2FA on a development machine](/docs/{{version}}/installation-guide#content-turn-off-2fa-on-a-development-machine).
  Don't force a provider with `config:set --lock-env twofactorauth/general/force_providers`: see the known issues.
- **Admin passwords need 12 characters.** `Aligent_Pci4Compatibility` replaces the password rules with a minimum of 12
  characters. `setup:install` accepts a shorter password, but code that validates one, such as the fixture generator,
  doesn't.
- **Admin and customer tokens expire after 60 minutes.** The settings are `webapi/jwtauth/admin_expiration` and
  `webapi/jwtauth/customer_expiration`.

## Tools

- **Tests and standards:** PHPUnit 12, `mage-os/magento-coding-standard` for `phpcs --standard=Magento2`, and
  `mage-os/magento2-functional-testing-framework` in the same version as Mage-OS. See
  [Unit testing](/docs/{{version}}/unit-testing) and [Coding standards](/docs/{{version}}/coding-standards).
- **magerun2** ships with Mage-OS: `vendor/bin/n98-magerun2`. Its `config:env:set` writes a value to `app/etc/env.php`,
  also for a path without a field in `system.xml`, which `bin/magento config:set` rejects (the Content Security Policy
  settings, for example). Its commands for inspecting a project, and those that print secrets, are on
  [Inspect a project before you change it](/docs/{{version}}/inspect-a-project#content-faster-answers-with-n98-magerun2).
- **Other bundled packages:** `swissup/module-ignition`, `avstudnitz/scopehint2`, `element119/module-custom-admin-logo`
  and `mago-assistant/magento2-mago`, an AI assistant for the Admin.

## Known issues in 4.0.0 to 4.2.0

Keep each workaround until your installed version includes the fix. All issues are on
[mage-os/mageos-magento2](https://github.com/mage-os/mageos-magento2/issues) unless the link says otherwise.

Mage-OS 4.2.0 fixes these issues of 4.0.0 and 4.1.0. Their workarounds are still on the pages linked from the table
until you upgrade:

- [#435](https://github.com/mage-os/mageos-magento2/issues/435): `--session-save=valkey` stores sessions in files.
  Use `--session-save=redis` with the Valkey host.
- [#440](https://github.com/mage-os/mageos-magento2/issues/440): `setup:performance:generate-fixtures` stops at
  "Generating admin users". See [Performance testing](/docs/{{version}}/performance-testing).
- [#441](https://github.com/mage-os/mageos-magento2/issues/441): `config:set --lock-env ...force_providers` (or
  `--lock-config`) writes an array to `env.php` (or `config.php`) and breaks `bin/magento` and the Admin. Run
  `config:set` without a lock option.
- [#499](https://github.com/mage-os/mageos-magento2/issues/499): `POST /V1/salesRules` saves the free shipping
  constants, such as `FREE_WITH_MATCHING_ITEMS`, as `0`. Send `1` or `2`.
- [#502](https://github.com/mage-os/mageos-magento2/issues/502): a PHP `Error` in a queue handler ends the consumer,
  and the message is acknowledged without being handled. See
  [Message queues](/docs/{{version}}/message-queues#content-when-a-handler-fails).
- [#504](https://github.com/mage-os/mageos-magento2/issues/504): the hourly `messagequeue_clean_outdated_locks` job
  deletes all queue locks. Make queue handlers safe to run twice for the same message.
- [#537](https://github.com/mage-os/mageos-magento2/issues/537): an OpenSearch password with `#`, `/` or `?` breaks
  the connection. See [Secured clusters](/docs/{{version}}/search#content-secured-clusters).
- [#528](https://github.com/mage-os/mageos-magento2/issues/528): Composer 2.9 and later can't install or update to 4.1.0
  or older, because every `predis/predis` 2.x release has a security advisory. See
  [Versions and updates](/docs/{{version}}/versions-and-updates#content-before-you-upgrade).

n98-magerun2 10.3.0 fixes n98-magerun2#2232, #2233 and #2236. Mage-OS requires `n98/magerun2-dist` `^10.0`, so
`composer update n98/magerun2-dist` installs it without a new Mage-OS release. The workarounds below are for stores
that stay on 10.2.0 or earlier.

| Issue | What happens | Workaround |
|-------|--------------|------------|
| [#436](https://github.com/mage-os/mageos-magento2/issues/436) | The installer's Hyvä step writes the project key as the Composer user name | Choose Luma in the installer and install Hyvä afterwards. The [fix on `main`](https://github.com/mage-os/mageos-magento2/pull/452) is unreleased. See [Getting started with Hyvä](/docs/{{version}}/hyva-getting-started). |
| [#437](https://github.com/mage-os/mageos-magento2/issues/437) | The installer offers Elasticsearch 7, and its option to disable 2FA fails | Choose OpenSearch. Disable both 2FA modules as shown above. The fix on `main` is unreleased. |
| [#439](https://github.com/mage-os/mageos-magento2/issues/439) | `varnish:vcl:generate` fails or writes a VCL that Varnish rejects | See [Deploying to production](/docs/{{version}}/production-deployment). |
| [#442](https://github.com/mage-os/mageos-magento2/issues/442) | `migrateDataFromAnotherTable` copies columns by position, and the old table is dropped | Declare the columns in the order of the old table. See [db_schema.xml](/docs/{{version}}/db_schema_xml). |
| [#443](https://github.com/mage-os/mageos-magento2/issues/443) | Async bulk routes with a path parameter return 400 | Send the changes one by one to the async endpoint. See [Asynchronous and bulk routes](/docs/{{version}}/create-a-web-api-endpoint#content-asynchronous-and-bulk-routes). The fix on `main` is unreleased. |
| [#444](https://github.com/mage-os/mageos-magento2/issues/444) | `grunt spec` hangs | Install jasmine-core 5. See [JavaScript testing](/docs/{{version}}/javascript-testing). The fix on `main` is unreleased. |
| [#445](https://github.com/mage-os/mageos-magento2/issues/445) | `dev:tests:run unit` exits with 1 even when every test passes | Run PHPUnit directly. See [Unit testing](/docs/{{version}}/unit-testing). |
| [#446](https://github.com/mage-os/mageos-magento2/issues/446) | `bin/magento` fails on an empty database when an old `env.php` is present | Move `app/etc/env.php` away before you install. See [Troubleshooting](/docs/{{version}}/troubleshooting-common-installation-issues). |
| [#450](https://github.com/mage-os/mageos-magento2/issues/450) | `#env()` placeholders and `MAGENTO_DC_` variables don't reach the database connection in `env.php` | Set the whole `db` section with `MAGENTO_DC__OVERRIDE`. See [Basic configuration](/docs/{{version}}/basic-configuration). |
| [module-passkey-auth#24](https://github.com/mage-os/module-passkey-auth/issues/24) | `MageOS_PasskeyAuth` 1.0.2 isn't registered for the Hyvä Tailwind build. Fixed in 1.1.0, not in Mage-OS 4.2.0 | [Install version 1.1.0](/docs/{{version}}/mage-os-module-passkey-auth#content-install-version-110), or include the module in the theme's [Tailwind configuration](/docs/{{version}}/hyva-module-compatibility#content-add-your-templates-to-the-tailwind-build). |
| [module-passkey-auth#30](https://github.com/mage-os/module-passkey-auth/pull/30) | On Hyvä, `MageOS_PasskeyAuth` 1.0.2 deletes or renames the last passkey in the list instead of the selected one. Fixed in 1.1.0, not in Mage-OS 4.2.0 | [Install version 1.1.0](/docs/{{version}}/mage-os-module-passkey-auth#content-install-version-110). |
| [module-admin-activity-log#43](https://github.com/mage-os/module-admin-activity-log/issues/43) | A second `adminactivity.xml` that adds an action or a `skip_edit_fields` field makes every Admin page return HTTP 500 | Add only new `<module>` entries. See [adminactivity.xml](/docs/{{version}}/adminactivity_xml#content-what-a-second-file-can-change). |
| [module-admin-activity-log#44](https://github.com/mage-os/module-admin-activity-log/pull/44) | An object in a product's original data can cause the Activity Log to miss the entire edit | The fix on `main` is unreleased. See [MageOS_AdminActivityLog](/docs/{{version}}/mage-os-module-admin-activity-log#content-known-problems). |
| [module-theme-adminhtml-switcher#12](https://github.com/mage-os/module-theme-adminhtml-switcher/issues/12) | A configured Admin theme that can't be loaded, for example after a database import or after removing its package, makes every Admin page return HTTP 500 | Delete the configuration row, or run `setup:upgrade` if only the row in the `theme` table is missing. The fix on `main` is unreleased. See [Admin theme switcher](/docs/{{version}}/mage-os-module-theme-adminhtml-switcher#content-known-problems). |
| [module-shopping-feed#39](https://github.com/mage-os/module-shopping-feed/issues/39) | `allow_output_limit="false"` and `filter="false"` in `mageos_shopping_feed.xml` are read as true. Fixed in 1.3.0, not in Mage-OS 4.2.0 | Leave the attributes out. See [mageos_shopping_feed.xml](/docs/{{version}}/mageos_shopping_feed_xml#content-known-problems). |
| [module-shopping-feed#53](https://github.com/mage-os/module-shopping-feed/issues/53) | A Shopping Feed run that matches no products replaces the published and uploaded file with one without products, and the feed shows **Completed** | After you change a filter, look for `Added 0 rows` in the log of the feed. The [fix on `main`](https://github.com/mage-os/module-shopping-feed/pull/64) is unreleased. See [MageOS_ShoppingFeed](/docs/{{version}}/mage-os-module-shopping-feed#content-known-problems). |
| [module-aeo#25](https://github.com/mage-os/module-aeo/issues/25) | The AI crawler rules of `MageOS_Aeo` can block every crawler, including Googlebot, when the last group in the store's own `robots.txt` has no `Allow` or `Disallow` line | End that group with an empty `Disallow:` line. See [MageOS_Aeo](/docs/{{version}}/mage-os-module-aeo#content-configuration). |
| [magento2#41431](https://github.com/magento/magento2/issues/41431) | The Flat Rate carrier ignores a cart price rule with **Free Shipping: For shipment with matching items** | Use **For matching items only** for Flat Rate. See [Add a custom shipping carrier](/docs/{{version}}/add-custom-shipping-carrier#content-free-shipping-from-a-cart-price-rule). |
| [#492](https://github.com/mage-os/mageos-magento2/issues/492) | `module:enable` doesn't check the Composer `require` of the module you enable | Enable the modules it requires first. See [Module development](/docs/{{version}}/module-development). |
| [#493](https://github.com/mage-os/mageos-magento2/issues/493) | `bin/magento install` loops forever without a terminal | Run the wizard in a terminal. Use `setup:install` in scripts. The [fix on `main`](https://github.com/mage-os/mageos-magento2/pull/621), which exits with an error, is unreleased. |
| [#496](https://github.com/mage-os/mageos-magento2/issues/496) | The `env.php` backup of `bin/magento install` isn't in `.gitignore.sample` | Add `/app/etc/env.php.backup.*` to `.gitignore`. |
| [#497](https://github.com/mage-os/mageos-magento2/issues/497) | `config:set` for a website or store view prints "Value was saved." but saves nothing when the value is locked at the default scope | Lock the value for that scope. See [Basic configuration](/docs/{{version}}/basic-configuration#content-lock-a-setting-in-a-file). |
| [#501](https://github.com/mage-os/mageos-magento2/issues/501) | The core `DeleteButton` of UI component forms also shows on new-record forms, and clicking it throws a JavaScript error | Use your own button class. See [Admin grids and forms](/docs/{{version}}/admin-grids-and-forms#content-buttons). |
| [#503](https://github.com/mage-os/mageos-magento2/issues/503) | `queue:consumers:restart` and `setup:upgrade` don't stop consumers started without `--max-messages` | Restart such consumers on every deployment. See [Message queues](/docs/{{version}}/message-queues#content-options-of-queueconsumersstart). |
| [#505](https://github.com/mage-os/mageos-magento2/issues/505) | `$t()` returns array methods for texts such as `with` or `length` on locales without JavaScript translations | Don't translate a single lower-case word that is an array method name. See [Internationalization (i18n)](/docs/{{version}}/i18n#content-javascript-translations). |
| [#513](https://github.com/mage-os/mageos-magento2/issues/513) | Advanced search returns HTTP 500 when the selected search engine registers no `ItemCollectionProvider` factory | Register the engine in that class's `factories` argument. See [Add a custom search engine](/docs/{{version}}/add-a-custom-search-engine#content-what-an-engine-registers). |
| [#514](https://github.com/mage-os/mageos-magento2/issues/514) | A product import file with `additional_attributes` but no `product_type` column fails validation with `Undefined array key "product_type"` | Add a `product_type` column; it may be empty. See [Import and export data](/docs/{{version}}/import-and-export-data#content-clear-a-value). |
| [#515](https://github.com/mage-os/mageos-magento2/issues/515) | The product export writes the attribute's default label to `configurable_variation_labels` instead of the product's own label | Correct the labels in the file before you import it. The [fix on `main`](https://github.com/mage-os/mageos-magento2/pull/620) is unreleased. See [Import and export data](/docs/{{version}}/import-and-export-data#content-configurable-products). |
| [#517](https://github.com/mage-os/mageos-magento2/issues/517) | GraphQL argument defaults of `false`, `0`, `""`, `"0"` or an enum value never reach the resolver | Set these defaults in the resolver. See [schema.graphqls](/docs/{{version}}/schema_graphqls#content-arguments-and-default-values). |
| [#518](https://github.com/mage-os/mageos-magento2/issues/518) | `setup:upgrade` doesn't remove the triggers of a table removed from `mview.xml`, and inserts into it fail once the indexer is set to realtime | Switch the indexer to realtime before you remove the table. See [mview.xml](/docs/{{version}}/mview_xml#content-triggers). |
| [magento2#33386](https://github.com/magento/magento2/issues/33386) | `setup:upgrade` rebuilds every indexer trigger, even without changes, and waits for or fails on tables that a long transaction uses | Upgrade in maintenance mode with cron, exports and backups stopped. The fix on `main` is unreleased. See [Indexers](/docs/{{version}}/indexers#content-an-upgrade-waits-for-table-locks). |
| [#519](https://github.com/mage-os/mageos-magento2/issues/519) | One `cache:clean config` keeps the old `backend_model` of a `config.xml` path | Run `cache:flush`. The fix on `main` is unreleased. See [config.xml](/docs/{{version}}/config_xml#content-backendmodel). |
| [#520](https://github.com/mage-os/mageos-magento2/issues/520) | Consumers on the `amqp` connection ignore `maxIdleTime` | Use a positive `--max-messages` limit and set `consumers_wait_for_messages` to `0`. The [fix on `main`](https://github.com/mage-os/mageos-magento2/pull/619) is unreleased. See [Message queue XML](/docs/{{version}}/message_queue_xml#content-consumer). |
| [magento2#41867](https://github.com/magento/magento2/issues/41867) | After a module order change, `setup:upgrade --keep-generated` leaves `config.xml` values merged in the old order | Run `cache:clean config` after it. See [module.xml](/docs/{{version}}/module_xml#content-what-the-order-changes). |
| [#521](https://github.com/mage-os/mageos-magento2/issues/521) | `GET /V1/products` sorted by `price` through a store view leaves out disabled and out-of-stock products and lowers `total_count` | Sort by price through `/rest/all/V1/products`. The fix on `main` is unreleased. See [REST APIs](/docs/{{version}}/rest-apis). |
| [#522](https://github.com/mage-os/mageos-magento2/issues/522) | Cache backend class names of older releases in `env.php`, such as `Cm_Cache_Backend_Redis`, and an unreachable Valkey or Redis silently cache to `var/cache/` | Use `redis`, `valkey` or `symfony_l2`. See [Scalability options and recommendations](/docs/{{version}}/scalability-options-and-recommendations#content-local-copies-of-the-cache-l2-cache). |
| [#523](https://github.com/mage-os/mageos-magento2/issues/523) | `module:uninstall --remove-data` skips `Setup/Uninstall.php` of a module without `setup_version` | Set `setup_version` in `etc/module.xml` if the module ships an uninstall class. See [Create and package an extension](/docs/{{version}}/create-and-package-an-extension#content-remove-an-extension-with-moduleuninstall). |
| [#525](https://github.com/mage-os/mageos-magento2/issues/525), [creatuity/magento2-interceptors#34](https://github.com/creatuity/magento2-interceptors/issues/34) | Integration tests don't pick up a new plugin or extension attribute, even with `TESTS_CLEANUP` enabled | Clean `compiled_plugins` and delete the test instance's generated code. See [Integration testing](/docs/{{version}}/integration-testing#content-plugins-and-compiled-interceptors). |
| [#526](https://github.com/mage-os/mageos-magento2/issues/526) | `npx grunt static` fails: wrong `vendor/magento` paths and the ESLint 8 option `useEslintrc` | Run ESLint directly. See [Static testing](/docs/{{version}}/static-testing). |
| [#527](https://github.com/mage-os/mageos-magento2/issues/527) | MFTF suites fail at their end with Selenium 4 | Set `SELENIUM_CLOSE_ALL_SESSIONS=false`. See [Functional testing](/docs/{{version}}/functional-testing). |
| [mageos-security-package#15](https://github.com/mage-os/mageos-security-package/issues/15), [module-passkey-auth#26](https://github.com/mage-os/module-passkey-auth/issues/26) | The 2FA provider selection page links the Passkey provider to the storefront home page. Fixed in `MageOS_PasskeyAuth` 1.1.0, not in Mage-OS 4.2.0 | Use **Send me a link via email** on that page, or [install version 1.1.0](/docs/{{version}}/mage-os-module-passkey-auth#content-install-version-110). See [Add a two-factor authentication provider](/docs/{{version}}/add-a-two-factor-authentication-provider#content-switching-providers). |
| [n98-magerun2#2232](https://github.com/netz98/n98-magerun2/issues/2232) | `n98-magerun2 sys:info` 10.2.0 and earlier reports the Composer plugins, the coding standard, the functional testing framework and the MSI modules as `not installed` | Fixed in 10.3.0. On older releases, use `composer show`. See [Inspect a project before you change it](/docs/{{version}}/inspect-a-project#content-faster-answers-with-n98-magerun2). |
| [n98-magerun2#2233](https://github.com/netz98/n98-magerun2/issues/2233) | `n98-magerun2 sys:check` 10.2.0 and earlier reports that `db.connection.default.initStatements` is missing | Fixed in 10.3.0. On older releases, ignore the line: the key is optional. |
| [#530](https://github.com/mage-os/mageos-magento2/issues/530) | One invalid cron expression stops the schedule generation of its cron group, and the jobs declared after it are never scheduled | Validate cron expression fields on save. See [crontab.xml](/docs/{{version}}/crontab_xml#content-let-the-admin-set-the-schedule). |
| [mageos-inventory#27](https://github.com/mage-os/mageos-inventory/issues/27) | The source reservation sweep schedule fields accept any text, and a typo stops the `default` cron group, even with the sweeps off | Enter five space-separated fields, such as `0 * * * *`. See [crontab.xml](/docs/{{version}}/crontab_xml#content-let-the-admin-set-the-schedule). |
| [magento2#12412](https://github.com/magento/magento2/issues/12412) | **Save & Duplicate** fails when a redirect, category, CMS page or custom rewrite already uses the next numbered URL key of the product | Change the URL key of the original product for the time of the copy. The fix on `main` is unreleased. See [URL keys of duplicated products](/docs/{{version}}/storefront-controllers-and-routing#content-url-keys-of-duplicated-products). |
| [magento2#21364](https://github.com/magento/magento2/issues/21364) | The REST API rejects an array of option IDs for a multiselect attribute with HTTP 400 | Send the IDs as a comma-separated string. The fix on `main` is unreleased. See [Multiselect attributes](/docs/{{version}}/rest-apis#content-multiselect-attributes). |
| [magento2#38488](https://github.com/magento/magento2/issues/38488) | A source item saved over REST with a source code in another case, such as `Warehouse_Bravo`, is stored that way, and the product grid in the Admin fails with HTTP 400 | Delete the source item and save it with the correct code. The fix on `main` is unreleased. See [Upper and lower case in source codes](/docs/{{version}}/rest-apis#content-upper-and-lower-case-in-source-codes). |
| [mageos-inventory#28](https://github.com/mage-os/mageos-inventory/issues/28) | The REST routes for low-quantity notifications and stock source links store the source code as sent. `Default` gets past the check that keeps the default source out of custom stocks | Send the code exactly as `GET /V1/inventory/sources` returns it. See [Upper and lower case in source codes](/docs/{{version}}/rest-apis#content-upper-and-lower-case-in-source-codes). |
| [#531](https://github.com/mage-os/mageos-magento2/issues/531) | In layout XML, `<script type="module">`, `.svg` links and `<meta http-equiv>` don't render as declared, and `<meta property>` fails the schema check | Write such tags in a template in `head.additional`. The fix on `main` is unreleased. See [layout.xml](/docs/{{version}}/layout_xml#content-head). |
| [#516](https://github.com/mage-os/mageos-magento2/issues/516) | A reindex with `MAGE_INDEXER_THREADS_COUNT` above 1 fails with "Fail in child process" when the cache uses Valkey or Redis, and can leave the indexer in `Processing` | Leave the variable unset. See [Reindex in parallel](/docs/{{version}}/indexers#content-reindex-in-parallel). |
| [#533](https://github.com/mage-os/mageos-magento2/issues/533) | A search through `Api\Search\SearchCriteriaBuilder` without `addSortOrder()` fails with `Could not perform search query.` | Call `addSortOrder()`, for example with `relevance`. See [Query the search from code](/docs/{{version}}/search#content-php). |
| [#534](https://github.com/mage-os/mageos-magento2/issues/534) | Stopwords are removed case-sensitively, so "The yellow" keeps "The" and matches almost every product | None in configuration. See [Stopwords and stemming](/docs/{{version}}/search#content-stopwords-and-stemming). |
| [#535](https://github.com/mage-os/mageos-magento2/issues/535) | All store views share one cached stopword list, the one of the locale searched first | None in configuration. See [Stopwords and stemming](/docs/{{version}}/search#content-stopwords-and-stemming). |
| [#536](https://github.com/mage-os/mageos-magento2/issues/536) | A partial reindex of `catalogsearch_fulltext` ignores errors from OpenSearch, so rejected product changes are lost without a log entry | Run a full reindex after an indexing problem is fixed. See [The index is read-only](/docs/{{version}}/search#content-the-index-is-read-only). |
| [#485](https://github.com/mage-os/mageos-magento2/issues/485) | With the file cache, processes that save entries with the same tag at the same time lose tag entries, so a clean by tag misses some of them | Run `bin/magento cache:flush`, or keep the cache in Valkey. The fix on `main` is unreleased. See [Files in var/cache](/docs/{{version}}/cache-management#content-files-in-varcache). |
| [#540](https://github.com/mage-os/mageos-magento2/issues/540) | `insertArray()` of the database adapter ignores `INSERT_ON_DUPLICATE` and throws a `DuplicateException` when a row exists | Use `insertOnDuplicate()`. See [Insert rows by column list](/docs/{{version}}/database-access-and-orm#content-insert-rows-by-column-list). The fix on `main` is unreleased. |
| [#555](https://github.com/mage-os/mageos-magento2/issues/555) | An apostrophe in a translation can hide the Luma header greeting after sign-in, and `$&` in a name appears as `%1` | Update the [header greeting in your theme](/docs/{{version}}/i18n#content-translate-the-header-greeting-in-luma). The fix on `main` is unreleased. |
| [#561](https://github.com/mage-os/mageos-magento2/issues/561) | Luma can reload the cart form twice even when the row subtotals match the quote | Apply the [cart subtotal patch](/docs/{{version}}/customize-the-luma-checkout#content-how-luma-checks-the-cart-subtotal) to `mage-os/module-checkout`. The fix on `main` is unreleased. |
| [#580](https://github.com/mage-os/mageos-magento2/issues/580) | Luma reloads the `cart` section on every view of the cart and the checkout when the cart subtotal is shown including tax | Apply the [cart section patch](/docs/{{version}}/customize-the-luma-checkout#content-how-luma-checks-the-cart-section) to `mage-os/module-checkout`. The fix on `main` is unreleased. |
| [#582](https://github.com/mage-os/mageos-magento2/issues/582) | With critical CSS enabled, images and fonts with relative URLs in `critical.css` return 404 | Apply the [critical CSS patch](/docs/{{version}}/styling-luma-themes-with-less#content-critical-css-merging-and-minification) to `mage-os/module-theme`. The fix on `main` is unreleased. |
| [#584](https://github.com/mage-os/mageos-magento2/issues/584) | Extensions that build email attachments with `MimePartInterfaceFactory` send the email without them, and nothing is logged | Apply the [attachment patch](/docs/{{version}}/email-templates#content-attachments-built-with-mimepartinterfacefactory) to `mage-os/framework`. The fix on `main` is unreleased. |
| [#589](https://github.com/mage-os/mageos-magento2/issues/589) | Order items from multishipping checkout are saved with `is_virtual = NULL`. Orders with a separately shipped bundle that has virtual items stay in `processing`, and invoices don't deduct the stock of virtual items | Ship the virtual items too and correct the stock, or apply the patch. The fix on `main` is unreleased. See [Order items in multishipping orders](/docs/{{version}}/fieldset_xml#content-order-items-in-multishipping-orders). |
| [#591](https://github.com/mage-os/mageos-magento2/issues/591) | The Luma page of a product without images shows a broken image until the gallery has loaded, and the placeholder has no `alt` text | Apply the [gallery placeholder patch](/docs/{{version}}/view_xml#content-placeholders-on-the-luma-product-page) to `mage-os/module-catalog`. The fix on `main` is unreleased. |
| [#597](https://github.com/mage-os/mageos-magento2/issues/597) | The gallery image has no `alt` text after a shopper selects a configurable variant whose image has no label | Fill in the image's **Alt Text**, or apply the [variant image patch](/docs/{{version}}/view_xml#content-alt-text-of-configurable-variant-images) to `mage-os/module-configurable-product`. The fix on `main` is unreleased. |
| [#801](https://github.com/mage-os/mageos-magento2/issues/801) | Moving a category in the Admin with a store view selected deletes the URL rewrites of the category and its subcategories in the other store views, so their pages return 404 there | Move categories only in **All Store Views**. The [fix on `main`](https://github.com/mage-os/mageos-magento2/pull/802) is unreleased. |
| [#803](https://github.com/mage-os/mageos-magento2/issues/803) | Moving or deleting a category reads and locks the whole `url_rewrite` table once for the category and each of its subcategories. In large stores this is slow, and saving other URL rewrites meanwhile can fail with a lock wait timeout | Move and delete categories outside busy hours. The [fix on `main`](https://github.com/mage-os/mageos-magento2/pull/804) is unreleased. |
| [#805](https://github.com/mage-os/mageos-magento2/issues/805) | In Luma, **Add to Cart** returns HTTP 500 when the product page was opened with `wishlist_next` in its URL. The product is in the cart anyway | Remove the parameter from your links. The [fix on `main`](https://github.com/mage-os/mageos-magento2/pull/806) is unreleased. |
| [#807](https://github.com/mage-os/mageos-magento2/issues/807) | In Luma, a customer who opens the wish list before logging in can't add products to it in that session, and no message is shown | None in configuration. The [fix on `main`](https://github.com/mage-os/mageos-magento2/pull/808) is unreleased. |
| [#814](https://github.com/mage-os/mageos-magento2/issues/814) | GraphQL returns a `sample_url` for links of downloadable products that have no sample. The URL redirects to the home page | None in configuration. The [fix on `main`](https://github.com/mage-os/mageos-magento2/pull/815), which returns `null`, is unreleased. |
| [#817](https://github.com/mage-os/mageos-magento2/issues/817) | `formatPrecision()` and `formatTxt()` of `Magento\Directory\Model\Currency` format a price without decimals when the precision is `null` | Pass the number of decimals, or leave the `precision` option out. The [fix on `main`](https://github.com/mage-os/mageos-magento2/pull/818) is unreleased. |
| [#832](https://github.com/mage-os/mageos-magento2/issues/832) | A refund changes a shipped order to **Complete** or **Closed** although another invoice is still pending. An invoice created through the REST API can do the same | After a refund in the Admin, add a comment to the order, which sets the status back to **Processing**. In integrations, check `total_due`. See [REST APIs](/docs/{{version}}/rest-apis#content-orders). |
| [PR #773](https://github.com/mage-os/mageos-magento2/pull/773) | With many waiting messages in the MySQL queue, each read by a consumer sorts the whole backlog and gets slow | Use RabbitMQ for large queues. The fix on `main` is unreleased. See [Message queues](/docs/{{version}}/message-queues#content-the-database-connection). |
| [PR #778](https://github.com/mage-os/mageos-magento2/pull/778) | **Average Order** on the Admin dashboard counts canceled orders when their status is a custom one or the label of the `canceled` status was changed | None in configuration. The fix on `main` is unreleased. With aggregated data, it still counts canceled orders whose status is also assigned to another state. |
| [PR #823](https://github.com/mage-os/mageos-magento2/pull/823) | **Content > Pages** offers adding, editing, enabling, disabling and deleting pages to Admin users whose role lacks **Save Page** or **Delete Page**. The server refuses these actions with HTTP 403 | None needed: nothing is changed without the permission. The fix on `main`, which hides the actions, is unreleased. See [Admin grids and forms](/docs/{{version}}/admin-grids-and-forms#content-hide-actions-by-permission). |
| [PR #760](https://github.com/mage-os/mageos-magento2/pull/760) | Integration tests that reset the application can accumulate unused web API error processors in memory | Run smaller groups of tests in separate PHP processes. The fix on `main` is unreleased. See [Memory use in controller tests](/docs/{{version}}/integration-testing#content-memory-use-in-controller-tests). |
| [magento2#37870](https://github.com/magento/magento2/issues/37870) | Queue consumers reuse products, categories and stock items loaded for earlier messages, so handlers work with outdated data | Reset the repositories at the start of the handler. The fix on `main` is unreleased. See [Load current data in a handler](/docs/{{version}}/message-queues#content-load-current-data-in-a-handler). |
| [magento2#42083](https://github.com/magento/magento2/issues/42083) | Category and search pages answer an invalid page number, such as `?p=0` or `?p=abc`, with status 200 instead of a redirect. On category pages, each such URL is cached separately | None in configuration. The fix on `main` is unreleased. See [Page numbers in category and search URLs](/docs/{{version}}/cache-management#content-page-numbers-in-category-and-search-urls). |
| [magento2#42084](https://github.com/magento/magento2/issues/42084) | Category and search pages answer a page number past the last page with status 200 and an empty listing | None in configuration. The fix on `main` is unreleased. See [Pages past the last page](/docs/{{version}}/cache-management#content-pages-past-the-last-page). |
| [magento2#41770](https://github.com/magento/magento2/issues/41770) | Requests more than 10,000 products into a listing and past its end fail: category and search pages with an error, GraphQL with `total_count: 0` | None in configuration. The fix on `main` is unreleased. See [Page numbers far past the last result](/docs/{{version}}/search#content-page-numbers-far-past-the-last-result). |
| [magento2#41832](https://github.com/magento/magento2/issues/41832) | On PHP 8.5 in developer mode, the details window of a bulk action fails when it's rendered without a `uuid` parameter | Pass the `uuid`. The fix on `main` is unreleased. See [Follow a bulk operation](/docs/{{version}}/message-queues#content-follow-a-bulk-operation). |
| [magento2#39315](https://github.com/magento/magento2/issues/39315) | Submitting a new order in the Admin cancels an existing order that was opened with **Edit** in another tab | Finish or cancel one order form before you open another. The fix on `main` is unreleased. See [The order form in several browser tabs](/docs/{{version}}/working-with-adminhtml#content-the-order-form-in-several-browser-tabs). |
| [magento2#38284](https://github.com/magento/magento2/issues/38284) | A category page without layered navigation that is opened while the search engine is down is cached with an empty listing and stays empty after the engine is back | Run `bin/magento cache:clean full_page` after the outage. The fix on `main` is unreleased. See [Category pages stay empty after an outage](/docs/{{version}}/search#content-category-pages-stay-empty-after-an-outage). |
| [magento2#40888](https://github.com/magento/magento2/issues/40888) | Checkout offers no shipping method at all while the API of an enabled UPS, DHL or USPS carrier is unreachable | Disable the carrier until its API is back. The fix on `main` is unreleased. See [Countries and errors](/docs/{{version}}/add-custom-shipping-carrier#content-countries-and-errors). |
| [magento2#40302](https://github.com/magento/magento2/issues/40302) | On PHP 8.4 and 8.5, `POST /V1/invoice/:invoiceId/refund` fails with HTTP 400 when it refunds the full invoiced quantity of a product | Use `POST /V1/order/:orderId/refund`. It creates an offline credit memo, so refund the money at the payment provider too. The [fix on `main`](https://github.com/mage-os/mageos-magento2/pull/599) is unreleased. |
| [magento2#41789](https://github.com/magento/magento2/issues/41789) | A shipped order with a pending invoice becomes **Complete** or **Closed** when less than 1.00 is due | None in configuration. The pending invoice can still be captured. The [fix on `main`](https://github.com/mage-os/mageos-magento2/pull/820), which keeps the order in **Processing**, is unreleased. |
| [module-page-builder-widget#23](https://github.com/mage-os/module-page-builder-widget/issues/23) | The CMS Widget element of Page Builder drops a widget without a preview template (developer mode) or without a `template` parameter | Declare `previewTemplates`, or use a Text or HTML Code element. The fix on `master` is unreleased. See [widget.xml](/docs/{{version}}/widget_xml#content-widgets-in-page-builder-content). |
| [module-page-builder-widget#33](https://github.com/mage-os/module-page-builder-widget/pull/33) | On PHP 8.5, the CMS Widget element of Page Builder drops Catalog Products List and Catalog New Products List when they have more than one page | Set **Number of Products per Page** to at least **Number of Products to Display**. The fix on `master` is unreleased. See [Known problems](/docs/{{version}}/mage-os-module-page-builder-widget-and-template-import-export#content-known-problems). |
| [n98-magerun2#2236](https://github.com/netz98/n98-magerun2/issues/2236) | `n98-magerun2 dev:module:observer:list` 10.2.0 and earlier lists disabled observers as active and fails in scripts without an area | Fixed in 10.3.0. On older releases, pass the area and check the `events.xml` files. See [events.xml](/docs/{{version}}/events_xml#content-list-the-observers-of-an-event). |
