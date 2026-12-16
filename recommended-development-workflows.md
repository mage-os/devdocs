---
description: The daily Mage-OS development loop with the command to run after each change, path repositories, Composer patches, test data, email and debugging.
keywords: Mage-OS development workflow, developer mode, cache:clean, compiled_config, generated/code, setup:upgrade, Composer path repository, cweagans/composer-patches, n98-magerun2 db:dump, Mailpit, Xdebug, Warden, query log, template hints, Ignition, code review checklist, gitignore
---

# Development workflows

[TOC]

This page is the loop you repeat every day on a Mage-OS project: change a file, run the command that makes the change
visible, check the result. It lists that command for each kind of change, then covers an extension that you develop
inside a project, patches for code in `vendor/`, production-like data, email, debugging and a review checklist. It
assumes an installed store in developer mode; see
[Getting started with Mage-OS development](/docs/{{version}}/getting-started-with-mage-os-development#content-switch-to-developer-mode).
On a project you don't know yet, start with
[Inspect a project before you change it](/docs/{{version}}/inspect-a-project).

The examples ran on Mage-OS 4.0.0 in developer mode, in a Warden environment with Varnish, Valkey, Luma
and a Hyvä child theme. We also checked `config:store:get` with n98-magerun2
10.2.0 on Mage-OS 4.2.0. With Warden, run `bin/magento`,
`composer` and `vendor/bin/*` in the PHP container, for example `warden env exec -T php-fpm bin/magento cache:flush`,
and `npm` on the machine that has Node.js.

## What to run after a change

| You changed | Run in developer mode |
|-------------|-----------------------|
| PHP code inside a method | Nothing. If the page is in the page cache: `bin/magento cache:clean full_page` |
| The constructor of a class | `rm -rf generated/code/Vendor/Module` |
| A preference, argument or virtual type in `di.xml` | `bin/magento cache:clean config full_page` |
| A plugin in `di.xml`: added, removed, reordered or disabled | `rm -rf generated/code/* generated/metadata/*`, then `bin/magento cache:flush` |
| `events.xml`, or a new controller class | `bin/magento cache:clean compiled_config full_page` |
| `routes.xml`, `config.xml` or `system.xml` | `bin/magento cache:clean config full_page` |
| Layout XML | `bin/magento cache:clean layout block_html full_page` |
| A template (`.phtml`) | `bin/magento cache:clean block_html full_page` |
| A translation CSV file | `bin/magento cache:clean translate layout block_html full_page` |
| `db_schema.xml` | `bin/magento setup:db-declaration:generate-whitelist --module-name=Vendor_Module`, then `bin/magento setup:upgrade` |
| A new data or schema patch | `bin/magento setup:upgrade` |
| A new module, or its `module.xml` | `bin/magento module:enable Vendor_Module`, then `bin/magento setup:upgrade` |
| Hyvä: Tailwind classes in a template or layout file | `npm run watch` in the theme's `web/tailwind` directory, or `npm run build` once |
| Luma: a LESS file | `rm -rf pub/static/frontend/Vendor/theme var/view_preprocessed/pub/static/frontend/Vendor/theme` |
| Luma: a JavaScript file in `view/frontend/web/` | Nothing. Reload with the browser cache disabled |
| `requirejs-config.js` | `bin/magento cache:clean full_page`, then load a page |

What each row is based on, as tested on the store:

- **Page cache.** With Varnish as the page cache, `cache:clean full_page` purges Varnish. Without it, a cached page
  keeps showing the old output after every other command in the table. Add `block_html` when the output comes from a
  block that caches its HTML (a block with a cache lifetime): after a template change, `cache:clean full_page` alone
  still showed the old HTML of such a block.
- **Constructors.** Mage-OS generates interceptors, factories and proxies into `generated/code/`, and they copy the
  constructor of their class. Every controller has an interceptor. After a new parameter was added to a controller's
  constructor, the page failed with `Too few arguments to function
  Vendor\Workflow\Controller\Index\Index::__construct(), 1 passed in
  /var/www/html/generated/code/Vendor/Workflow/Controller/Index/Index/Interceptor.php` until the module's directory in
  `generated/code/` was deleted. `cache:flush` doesn't help.
- **Plugins.** `creatuity/magento2-interceptors` writes the plugin calls into the interceptor classes and keeps the
  plugin lists in `generated/metadata/`. Adding, removing or disabling a plugin showed no effect after `cache:flush`,
  even for the first plugin of a class; only deleting both directories did. A change inside an existing plugin method is
  ordinary PHP code. See [Plugins](/docs/{{version}}/plugins) and
  [Dependency injection in practice](/docs/{{version}}/dependency-injection-in-practice#content-what-to-run-after-a-change).
- **Observers and controllers.** Mage-OS caches the list of observers and the list of controller classes in the
  `compiled_config` cache type, not in `config`. A new controller returned 404 and a disabled observer kept running
  after `cache:clean config`; `cache:clean compiled_config` fixed both. A change to `routes.xml` needs `config`.
- **`setup:upgrade`** applies `db_schema.xml` and new patches, and deletes `generated/code`, `generated/metadata`,
  `pub/static` and `var/view_preprocessed`, so it also covers the constructor, plugin and LESS rows: a second plugin ran
  after `setup:upgrade` without any other command. It took 5 to 9 seconds on the test store.
  `bin/magento setup:db:status` exits with `2` when an upgrade is needed and `0` when the database is up to date. A data
  patch that has already run doesn't run again when you change it: Mage-OS lists the applied patches in the `patch_list`
  table. Write a new patch instead.
- **`cache:flush`** cleans every cache type, so it covers every row that only cleans caches. The next requests are
  slower, because every cache is rebuilt.
- **OPcache.** Warden's PHP image checks PHP files for changes every 2 seconds (`opcache.revalidate_freq=2`). A request
  sent right after a change, or right after the generated code was deleted, can still run the old file.

Don't run `bin/magento setup:di:compile` in developer mode. As long as `generated/metadata/` holds the compiled
configuration, Mage-OS ignores your changes to `di.xml`; see
[Getting started with Mage-OS development](/docs/{{version}}/getting-started-with-mage-os-development#content-switch-to-developer-mode).

### Frontend builds

- **Hyvä.** Keep `npm run watch` running in `app/design/frontend/Vendor/theme/web/tailwind` while you work. In developer
  mode, `pub/static` links to the theme's `web/css/styles.css`, so a new class is served as soon as the build has
  written it. When stdin is closed, as in a script or a background job of an AI assistant, the Tailwind CLI stops
  watching after the first build; run `npm run watch -- --watch=always` there instead, or `npm run build` after each
  change. Installing the theme and the build files is in
  [Getting started with Hyvä](/docs/{{version}}/hyva-getting-started#content-build-the-css).
- **Luma.** Mage-OS compiles LESS on the first request for a stylesheet and keeps the result. The row in the table
  deletes it for one theme. For a faster loop, use Grunt as described in
  [Styling Luma themes with LESS](/docs/{{version}}/styling-luma-themes-with-less#content-the-grunt-workflow).
  JavaScript files are links to your source files in developer mode, so only the browser cache stands between a change
  and the page. See [JavaScript in Luma themes](/docs/{{version}}/javascript-in-luma-themes#content-requirejs-configjs).

## The project in Git

Copy `.gitignore.sample` from the project root to `.gitignore`. It ignores `app/etc/env.php`, `auth.json`, `vendor/`,
`generated/`, `var/`, `pub/static/` and the uploaded files in `pub/media/`, and it tracks `app/etc/config.php`.

Commit:

- `composer.json` and `composer.lock`,
- `app/etc/config.php`, the list of enabled modules and the settings that are the same everywhere,
- your code in `app/code/`, `app/design/` and `app/i18n/`, and extensions you develop in the project (see below),
- `patches/` and `patches.lock.json`, if you patch packages (see below).

Add what `.gitignore.sample` misses: it ignores `node_modules/` only in the project root, not in a Hyvä theme's
`web/tailwind/` directory, and it doesn't cover folders that extensions create in `pub/media/`.

> **Warning**
> In Mage-OS 4.0.0 to 4.2.0, `.gitignore.sample` doesn't ignore the `env.php` backups that `bin/magento install` writes
> ([mageos-magento2#496](https://github.com/mage-os/mageos-magento2/issues/496)). Add `/app/etc/env.php.backup.*` to
> `.gitignore`.

Settings that are the same in every environment go into `config.php` with `bin/magento config:set --lock-config`, and
values for one environment stay in `env.php`. Export your websites, store views and themes with
`bin/magento app:config:dump scopes themes` and commit the result. The build runs without a database and needs at least
the websites and store views (`scopes`); see
[Deploying to production](/docs/{{version}}/production-deployment#content-build-and-deploy).
[Basic configuration](/docs/{{version}}/basic-configuration#content-shared-configuration-in-configphp) explains both
files, the lock options and `app:config:import`, and [Directory structure](/docs/{{version}}/directory-structure) lists
every directory of the project.

## Develop an extension in a path repository

An extension that you develop for one project, or that you want to try in a real project before you release it, can live
in the project and still be installed with Composer. Put it in `extensions/`:

```text
extensions/module-greeting/
├── Controller/Index/Index.php
├── etc/
│   ├── frontend/routes.xml
│   └── module.xml
├── composer.json
└── registration.php
```

Its `composer.json` loads `registration.php` and maps the namespace to the package root:

```json
{
    "name": "vendor/module-greeting",
    "description": "Answers /greeting with a short text",
    "type": "magento2-module",
    "license": "proprietary",
    "require": {
        "php": "~8.3.0||~8.4.0||~8.5.0",
        "magento/framework": "^103.0"
    },
    "autoload": {
        "files": [
            "registration.php"
        ],
        "psr-4": {
            "Vendor\\Greeting\\": ""
        }
    }
}
```

Add the directory as a path repository, require the package and enable the module:

```bash
composer config repositories.vendor-greeting '{"type": "path", "url": "extensions/module-greeting", "options": {"symlink": true}}'
composer require vendor/module-greeting:@dev
bin/magento module:enable Vendor_Greeting
bin/magento setup:upgrade
```

- Composer creates `vendor/vendor/module-greeting` as a link to `../../extensions/module-greeting`. The link is
  relative, so it works on the host and in the container. A change to a file in `extensions/` is live; run the command
  from the table above as for any module.
- The package version is `dev-` plus the branch that is checked out in the Git repository that contains the directory,
  so the require needs `@dev`. `composer.lock` records the path and the commit.
- Commit `extensions/`, `composer.json` and `composer.lock` together, so every checkout and the build install the same
  code.

An extension that several projects use gets its own repository and tagged versions instead. The files, the version
constraints and the ways to install it from Git or a private repository are in
[Create and package an extension](/docs/{{version}}/create-and-package-an-extension).

## Patch code in vendor/

Change core or third-party behavior with a plugin, an observer, layout XML or a theme. When a bug can only be fixed in
the package itself, apply a patch with Composer, never an edit in `vendor/`: the next `composer install` overwrites
edits. The example backports a one-line fix that ships with Mage-OS 4.2.0 to a 4.0.0 or 4.1.0 store
([mageos-magento2#475](https://github.com/mage-os/mageos-magento2/pull/475)).

Install the plugin `cweagans/composer-patches`:

```bash
composer config allow-plugins.cweagans/composer-patches true
composer require cweagans/composer-patches:^2.0
```

Paths in a patch are relative to the package. A commit in
[mage-os/mageos-magento2](https://github.com/mage-os/mageos-magento2) uses the paths of that repository, such as
`app/code/Magento/LoginAsCustomerFrontendUi/view/...`, while the package `mage-os/module-login-as-customer-frontend-ui`
starts at `view/`. `git diff --relative` writes the patch in the right form from a clone of the repository:

```bash
mkdir -p patches
git -C ../mageos-magento2 diff f1e85e19c1e^ f1e85e19c1e --relative=app/code/Magento/LoginAsCustomerFrontendUi -- '*.less' > patches/login-as-customer-logo-height.patch
```

```diff
diff --git a/view/frontend/web/css/source/_module.less b/view/frontend/web/css/source/_module.less
index 87fd531740b..e436b1d07b5 100644
--- a/view/frontend/web/css/source/_module.less
+++ b/view/frontend/web/css/source/_module.less
@@ -30,6 +30,7 @@
 
                 .logo-img {
                     display: block;
+                    max-height: 38px;
                 }
             }
 
```

Declare the patch in the `extra` section of the project's `composer.json`, with a description that names the upstream
fix:

```json
{
    "extra": {
        "patches": {
            "mage-os/module-login-as-customer-frontend-ui": {
                "Cap the Login as Customer logo height (mage-os/mageos-magento2#475)": "patches/login-as-customer-logo-height.patch"
            }
        }
    }
}
```

Then write the lock file of the patches, reinstall the package with the patch, and update the hash in `composer.lock`,
which changed with `composer.json`:

```bash
composer patches-relock
composer patches-repatch
composer update --lock
```

```text
  - Installing mage-os/module-login-as-customer-frontend-ui (4.0.0): Extracting archive
  - Patching mage-os/module-login-as-customer-frontend-ui
```

`patches.lock.json` records each patch with its checksum. Commit it with the patch, `composer.json` and `composer.lock`;
`composer install` applies the patches on every checkout and in the build. After the LESS row of the table above, the
Luma stylesheet contained the new `max-height: 38px` rule.

When a patch no longer applies, for example after an upgrade to a release that contains the fix, Composer stops with
`No available patcher was able to apply patch patches/... to mage-os/module-...`. Remove the entry from `composer.json`
and run `composer patches-relock` again.

Send the fix upstream, so you can drop the patch: core and Mage-OS module fixes go to Mage-OS as described in
[Contributing to Mage-OS](/docs/{{version}}/contributing-to-mage-os#content-mage-os-or-magento-open-source), fixes for
other packages to their vendor.

## Work with production-like data

Copy the production database without customer, order, quote, admin and log data. n98-magerun2 ships with Mage-OS. On the
production or staging server, dump the database with the `@development` table group, which keeps the structure of those
tables and leaves out their rows. Add `importexport_importdata` and `magento_operation`: `@development` keeps them, and
they can hold customer data and passwords from imports and bulk API requests, see
[Import and export data](/docs/{{version}}/import-and-export-data):

```bash
vendor/bin/n98-magerun2 db:dump --strip="@development importexport_importdata magento_operation" --compression=gzip var/dev.sql.gz
```

On your machine, import it, create an admin user, set the base URLs and rebuild the indexes:

```bash
vendor/bin/n98-magerun2 db:import --compression=gzip --drop-tables var/dev.sql.gz
bin/magento admin:user:create --admin-user=admin --admin-password='Admin123!' --admin-email=admin@example.com --admin-firstname=Local --admin-lastname=Admin
bin/magento config:set web/unsecure/base_url https://app.shop.test/
bin/magento config:set web/secure/base_url https://app.shop.test/
bin/magento indexer:reindex
bin/magento cache:flush
```

On the test store with 1,200 products, 200 customers and 80 orders, the dump took less than a second and kept all
products and no customers, orders or admin users. `db:import` recreated the default admin role ("Default authorization
role inserted"), so `admin:user:create` worked. The dump keeps `core_config_data`, including the production values of
payment and API settings; override them for your machine with `config:set --lock-env` (see
[Basic configuration](/docs/{{version}}/basic-configuration#content-lock-a-setting-in-a-file)).
`vendor/bin/n98-magerun2 customer:create dev@example.com 'Admin123!' Dev User base` adds a test customer.

## Catch outgoing email

Warden runs Mailpit for all environments: the service is called `mailhog`, and its web interface is at
`https://webmail.warden.test/`. The PHP containers set `sendmail_path` to `mhsendmail` with
`--smtp-addr='mailhog:1025'`, and the default mail transport of Mage-OS, `sendmail`, sends through PHP's
`sendmail_path`. Every email of the store ends up in Mailpit without a setting. On the test store, the storefront
contact form produced a "Contact Form" message to `hello@example.com` in Mailpit. Other environments need a mail catcher
of their own, or the SMTP settings of **Stores > Configuration > Advanced > System > Mail Sending Settings** pointed to
one.

## Debug

**Error page.** In developer mode, an uncaught exception shows the Ignition error page with the stack trace, from the
bundled module `Swissup_Ignition`. The exception isn't written to `var/log/exception.log`. A controller that threw a
`RuntimeException` answered with HTTP 500 and the header `X-Ignition-Error-Page: 1`. See
[Bundled third-party modules](/docs/{{version}}/mage-os-bundled-third-party-modules#content-swissupignition).

**Template hints** show the template file of every block on the storefront:

```bash
bin/magento dev:template-hints:enable
bin/magento cache:clean config full_page
```

Turn them off with `bin/magento dev:template-hints:disable` and clean the same caches.

**Query log.** Mage-OS writes every SQL query to `var/debug/db.log`, the queries of `bin/magento` commands included:

```bash
bin/magento dev:query-log:enable --include-call-stack=false
bin/magento dev:query-log:disable
```

Without `--include-call-stack=false`, each query gets a stack trace: one page request wrote 784 KB. To log only slow
queries, add `--include-all-queries=false` and a threshold in seconds, for example `--query-time-threshold=0.0005`; on
the test store, that kept 2 of the 20 queries of a page.

**Xdebug with Warden.** Warden runs a second PHP container, `php-debug`, with Xdebug, and sends requests that carry the
cookie `XDEBUG_SESSION` there; Xdebug browser extensions set it. Use Warden's Xdebug 3 image with `PHP_XDEBUG_3=1` in
the project's `.env` (the default that `warden env-init` writes), then run `warden env up`. With `PHP_XDEBUG_3=0`, the
container ran Xdebug 3 with Xdebug 2 settings, so `xdebug.mode` was `develop`, which doesn't include step debugging. The
IDE listens on port 9003 and maps `/var/www/html` to the project root. `warden debug` opens a shell in the `php-debug`
container. Two things kept requests from reaching the IDE on the test machine:

- Varnish answered a request for a cached page with the debug cookie itself (`X-Cache: HIT`), so PHP didn't run. Clean
  `full_page`, or disable it while you debug.
- The host firewall (ufw on the Linux test machine) dropped connections from the containers to port 9003 ("Time-out
  connecting to debugging client" in the Xdebug log), while the same port answered from the host. Allow incoming
  connections on that port from the Docker networks.

**n98-magerun2** has commands for the daily work besides the database dump:

```bash
vendor/bin/n98-magerun2 config:store:get web/secure/base_url
vendor/bin/n98-magerun2 db:query "SELECT COUNT(*) FROM customer_entity"
vendor/bin/n98-magerun2 sys:cron:run indexer_reindex_all_invalid
vendor/bin/n98-magerun2 dev:console -n -e 'echo get_class($di->get(\Magento\Catalog\Api\ProductRepositoryInterface::class)), PHP_EOL;'
```

Since n98-magerun2 10.2.0, the first command shows the effective base URL.
Add `--scope=stores --scope-id=<code>` to `config:store:get` to see the URL
for a store view, even when it inherits the URL.

`sys:cron:run` runs one cron job right away, and `dev:console`
runs PHP code in an initialized application (here it printed `Magento\Catalog\Model\ProductRepository\Interceptor`).
The commands that show what a project runs, and those that print secrets, are on
[Inspect a project before you change it](/docs/{{version}}/inspect-a-project#content-faster-answers-with-n98-magerun2).
Logs, `bin/magento dev:di:info` and the other built-in tools are in
[Getting started with Mage-OS development](/docs/{{version}}/getting-started-with-mage-os-development#content-debug).

## Review checklist

Check these points in every review of Mage-OS code, besides what the change is meant to do:

- **No edits in `vendor/` or in core files.** Changes to a package are Composer patches that link an issue (see
  [above](#content-patch-code-in-vendor)).
- **A plugin or an observer before a preference.** A preference replaces the class for the whole application, and only
  one preference per type wins. See
  [Plugin, observer or preference](/docs/{{version}}/plugins#content-plugin-observer-or-preference).
- **No `ObjectManager::getInstance()`.** Dependencies come through the constructor. See
  [Dependency injection in practice](/docs/{{version}}/dependency-injection-in-practice).
- **Tables in `db_schema.xml`, with an updated `db_schema_whitelist.json`.** `setup:upgrade` only drops tables and
  columns that the whitelist lists. See
  [db_schema_whitelist.json](/docs/{{version}}/db_schema_xml#content-dbschemawhitelistjson).
- **Data changes in data patches.** See [Data patches](/docs/{{version}}/database-access-and-orm#content-data-patches).
- **An ACL resource on every Admin controller.** `ADMIN_RESOURCE` is set and declared in `acl.xml`. See
  [Admin pages](/docs/{{version}}/working-with-adminhtml#content-controllers) and
  [acl.xml](/docs/{{version}}/acl_xml).
- **Escaped output.** Templates escape every value with `$escaper`. See
  [Escape all output](/docs/{{version}}/best-practices-for-secure-development#content-escape-all-output).
- **The coding standard passes.** `vendor/bin/phpcs --standard=Magento2 app/code/Vendor` reports no errors. See
  [Coding standards](/docs/{{version}}/coding-standards).
- **Storefront code fits the theme.** Templates for Hyvä use Alpine.js, not RequireJS. See
  [Hyvä compatibility modules](/docs/{{version}}/hyva-module-compatibility).
- **`app/etc/config.php` is committed** when the change enables or disables a module, and `env.php` isn't.

## Tests, CI and upgrades

For a module in its own repository, see
[Check an extension with GitHub Actions](/docs/{{version}}/check-an-extension-with-github-actions).

Run the coding standard, PHPStan and your tests in CI on every pull request, and compile the code there once:
[Static testing](/docs/{{version}}/static-testing), [Unit testing](/docs/{{version}}/unit-testing),
[Integration testing](/docs/{{version}}/integration-testing) and the
[build check in CI](/docs/{{version}}/production-deployment#content-build-check-in-ci) show how. Mage-OS fixes only its
latest release, so plan regular upgrades as described in [Versions and updates](/docs/{{version}}/versions-and-updates).

## Related pages

- [Getting started with Mage-OS development](/docs/{{version}}/getting-started-with-mage-os-development)
- [Dependency injection in practice](/docs/{{version}}/dependency-injection-in-practice)
- [Plugins](/docs/{{version}}/plugins)
- [Cache management](/docs/{{version}}/cache-management)
- [Basic configuration](/docs/{{version}}/basic-configuration)
- [Create and package an extension](/docs/{{version}}/create-and-package-an-extension)
- [Getting started with Hyvä](/docs/{{version}}/hyva-getting-started)
- [Deploying to production](/docs/{{version}}/production-deployment)
- [Mage-OS for Magento developers](/docs/{{version}}/mage-os-for-magento-developers)

## Frequently asked questions

### Why doesn't my new plugin run after bin/magento cache:flush?

Mage-OS compiles plugin calls into the interceptor classes with `creatuity/magento2-interceptors` and keeps the plugin
lists in `generated/metadata/`. Run `rm -rf generated/code/* generated/metadata/*` and then `bin/magento cache:flush`.
The same applies when you remove, reorder or disable a plugin.

### Why does a page fail with "Too few arguments to function ...::__construct()" after I changed a constructor?

The generated interceptor in `generated/code/` still has the old constructor and passes the old arguments. Delete the
module's directory in `generated/code/`, for example `rm -rf generated/code/Vendor/Module`. Every controller has an
interceptor, so this happens with each new controller dependency.

### Why does my new controller return 404 after bin/magento cache:clean config?

Mage-OS keeps the list of controller classes in the `compiled_config` cache type, not in `config`. Run
`bin/magento cache:clean compiled_config`. The same cache holds the observers from `events.xml`.

### Why doesn't Xdebug stop at my breakpoint in Warden?

Check three things: `PHP_XDEBUG_3=1` in the project's `.env` followed by `warden env up`, a page that isn't in Varnish
(clean `full_page`, because Varnish answers cached pages without PHP), and a host firewall that lets the container
connect to port 9003 on your machine.

### Should I commit patches.lock.json?

Yes. `cweagans/composer-patches` 2 writes it with `composer patches-relock`, and `composer install` uses it to apply the
same patches on every checkout and in the build. Commit it together with the `patches/` directory, `composer.json` and
`composer.lock`.
