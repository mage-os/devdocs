---
description: The commands that show what a Mage-OS project runs before you change it, the n98-magerun2 shortcuts, and rules for AI assistants.
keywords: inspect Mage-OS project, bin/magento --version, deploy:mode:show, generated/metadata, applied theme, Hyvä or Luma, module:status, env.php, indexer:show-mode, cron_schedule, queue consumers, n98-magerun2, sys:info, Warden, AI assistant
---

# Inspect a project before you change it

[TOC]

Before you change a Mage-OS project, find out what it runs: the release and the deploy mode, the storefront and its
theme, the modules and the project's own code, the services it connects to, and how indexers, cron and queue consumers
run. This page lists the commands that answer these questions, with the output they print, and the rules an AI
assistant should follow before it changes anything. Give it to your assistant together with
[Mage-OS for Magento developers](/docs/{{version}}/mage-os-for-magento-developers).

The examples ran on Mage-OS 4.0.0 in developer mode, in a Warden environment with Valkey, OpenSearch,
RabbitMQ, Varnish and Luma. The project had a module in `app/code`, an extension in a Composer path repository and a
child theme of Luma. We also checked `config:store:get` and `sys:check` with
n98-magerun2 10.2.0 on Mage-OS 4.2.0, and `sys:info` and `sys:check` with n98-magerun2 10.3.0 on Mage-OS 4.2.0.

## Run the commands in a container

Run the commands in the project root. In a Warden project, run them in the `php-fpm` container:

```bash
warden env exec -T php-fpm bin/magento --version
warden env exec -T php-fpm bash -c 'bin/magento deploy:mode:show && bin/magento indexer:show-mode'
warden db connect -e "SELECT code, name FROM store"
```

`-T` runs the command without a terminal, so it also works in scripts and for an AI assistant, which has none.
`warden db connect -e` runs SQL from the host. Other Docker setups work the same way, for example with
`docker compose exec -T <php-service> bin/magento --version`. The rest of this page shows the commands as you type them
inside the container.
[Set up a local store with Warden](/docs/{{version}}/installation-guide#content-set-up-a-local-store-with-warden)
installs one.

## The questions and the commands

| Question | Command | Needs the database |
|----------|---------|--------------------|
| Which Mage-OS release? | `bin/magento --version` | No |
| Which deploy mode? | `bin/magento deploy:mode:show` | Yes |
| Is the code compiled? | `test -f generated/metadata/global.php` | No |
| Which theme does a store view use? | `bin/magento config:show --scope=stores --scope-code=<code> design/theme/theme_id` | Yes |
| Which modules are enabled? | `bin/magento module:status`, or read `app/etc/config.php` | Yes, or no for the file |
| Where is the project's own code? | `find app/code app/design -name registration.php`, `composer config repositories` | No |
| Which cache, page cache, session and queue back ends? | `vendor/bin/n98-magerun2 config:env:show <key>`, or read `app/etc/env.php` | No |
| Which search engine and caching application? | `bin/magento config:show <path>` | Yes |
| Which indexers update on save, which by schedule? | `bin/magento indexer:show-mode` | Yes |
| Does cron run? | `crontab -l`, then the `cron_schedule` table | Yes, for the table |
| Which queue consumers are there, and which run? | `bin/magento queue:consumers:list`, `pgrep -af queue:consumers:start` | Yes, for the list |

On an installed store, every `bin/magento` command except `--version` stops when the database can't be reached:
`bin/magento` creates all its commands at start-up, and one of them reads the store configuration from the database.
The error is `Exception during console commands initialization: SQLSTATE[HY000] [2002] ...`. The files in the table
and a few n98-magerun2 commands still answer in that case; see
[Faster answers with n98-magerun2](#content-faster-answers-with-n98-magerun2).

## Version, deploy mode and compiled code

```bash
bin/magento --version
bin/magento deploy:mode:show
test -f generated/metadata/global.php && echo compiled || echo "not compiled"
```

```text
Mage-OS CLI 4.0.0 (based on Magento 2.4.9)
Current application mode: developer. (Note: Environment variables may override this value.)
not compiled
```

- `--version` prints the Mage-OS release and the Magento Open Source release it is based on.
- The mode is `developer`, `default` or `production`.
  [Deploy modes](/docs/{{version}}/basic-configuration#content-deploy-modes) explains what each one changes and how a
  `MAGE_MODE` environment variable of the web server overrides it.
- `bin/magento setup:di:compile` writes the compiled configuration to `generated/metadata/`: `global.php`, one file per
  area and the plugin lists. Mage-OS uses it whenever `global.php` exists, in every mode. On a store without compiled
  code, `generated/metadata/` holds only the `staticcache` directory that the compiled-plugins module writes.

A production store should say `production` and `compiled`. A development store says `developer` and `not compiled`:
with compiled code in developer mode, Mage-OS ignores your changes to `di.xml`, as described in
[Development workflows](/docs/{{version}}/recommended-development-workflows#content-what-to-run-after-a-change).

## Storefront and theme

The theme is set per store view, website or default scope. `config:show` with a store view's scope prints the theme ID
that applies to it, inherited values included:

```bash
bin/magento config:show --scope=stores --scope-code=default design/theme/theme_id
```

```text
5
```

An empty result means that no scope sets a theme, and the store view uses `Magento/luma`, the default of the
`Magento_Theme` module. `bin/magento store:list` lists the store view codes. The `theme` table maps the ID to the theme
and its parent:

```bash
vendor/bin/n98-magerun2 db:query "SELECT t.theme_id, t.theme_path, p.theme_path AS parent FROM theme t LEFT JOIN theme p ON p.theme_id = t.parent_id WHERE t.area = 'frontend'"
```

```text
theme_id  theme_path     parent
1         Magento/blank  NULL
4         Magento/luma   Magento/blank
5         Vendor/theme   Magento/luma
```

Follow the parents to the root theme. A chain that leads to a `Hyva/` theme, such as `Hyva/default` or
`Hyva/default-csp`, is a Hyvä storefront: templates use Alpine.js and Tailwind CSS, and Luma's RequireJS and Knockout
JavaScript doesn't load. A chain that ends in `Magento/blank`, as here, is Luma. `composer show "hyva-themes/*"` lists
the installed Hyvä packages and prints nothing on a Luma store.
[Choosing a frontend stack](/docs/{{version}}/choosing-a-frontend-stack) compares the two.

The storefront's HTML gives the same answer without the database or the command line: the static file URLs contain
the theme of the store view you open.

```bash
curl -s https://app.shop.test/ | grep -o 'frontend/[^/]*/[^/]*/' | sort -u
```

```text
frontend/Vendor/theme/
```

## Modules and the project's own code

`app/etc/config.php` lists every module with `1` (enabled) or `0` (disabled). `bin/magento module:status` reads the
same list:

```bash
bin/magento module:status --disabled
```

```text
Magento_TwoFactorAuth
MageOS_PasskeyAuth
```

Modules that start with neither `Magento_` nor `MageOS_` are the
[bundled third-party modules](/docs/{{version}}/mage-os-bundled-third-party-modules) and those the project added:

```bash
vendor/bin/n98-magerun2 dev:module:list --format=csv | grep -v -E '^(Magento|MageOS)_'
```

```text
Name,"(Schema) Version",Status
Aligent_Pci4Compatibility,,enabled
AvS_ScopeHint,,enabled
Creatuity_Interception,,enabled
Element119_CustomAdminLogo,,enabled
Elgentos_VarnishExtended,,enabled
MagoAssistant_Mago,,enabled
Swissup_Ignition,,enabled
Vendor_ErpSync,,enabled
Vendor_Module,,enabled
```

The project's own code lives in `app/code/`, `app/design/` and in Composer packages that the project develops itself,
usually in a path repository:

```bash
find app/code app/design -name registration.php
composer config repositories
composer show --direct --no-dev
```

```text
app/code/Vendor/Module/registration.php
app/design/frontend/Vendor/theme/registration.php
{"0":{"name":"erp-sync","type":"path","url":"extensions/module-erp-sync"},"1":{"type":"composer","url":"https://repo.mage-os.org/"},"packagist.org":{"type":"composer","url":"https://repo.packagist.org"}}
mage-os/composer-dependency-version-audit-plugin 4.0.0  Validating packages...
mage-os/composer-root-update-plugin              4.0.0  Plugin to look ahea...
mage-os/product-community-edition                4.0.0  eCommerce Platform ...
symfony/finder                                   7.4.25 Finds files and dir...
vendor/module-erp-sync                           1.0.0
```

- A repository of type `path` holds packages from a directory of the project, here `extensions/module-erp-sync`.
  Composer links them into `vendor/`, so an edit in `extensions/` is live. Edit the package there, not in `vendor/`;
  see
  [Develop an extension in a path repository](/docs/{{version}}/recommended-development-workflows#content-develop-an-extension-in-a-path-repository).
- `composer show --direct --no-dev` lists the packages that `composer.json` requires, the extensions from other
  vendors among them. `composer show --path <package>` prints where a package is installed.
- Patches that the project applies to packages are in `patches/` and in the `extra` > `patches` section of
  `composer.json`; see
  [Patch code in vendor/](/docs/{{version}}/recommended-development-workflows#content-patch-code-in-vendor).

## Services: cache, sessions, search and queues

The connections to the cache, the page cache, the session storage and the message broker are in `app/etc/env.php`.
The file also holds the database password and the encryption key, so read single keys instead of printing it:

```bash
for key in cache.frontend.default.backend cache.frontend.page_cache.backend session.save \
    queue.default_connection queue.amqp.host lock.provider; do
    printf '%s: ' "$key"
    vendor/bin/n98-magerun2 config:env:show "$key" 2>/dev/null || echo '(not set)'
done
bin/magento config:show catalog/search/engine
bin/magento config:show system/full_page_cache/caching_application
```

```text
cache.frontend.default.backend: valkey
cache.frontend.page_cache.backend: valkey
session.save: redis
queue.default_connection: (not set)
queue.amqp.host: rabbitmq
lock.provider: db
opensearch
2
```

| Key or path | What it tells you | When it's not set |
|-------------|-------------------|-------------------|
| `cache.frontend.default.backend` | Storage of the cache types: `valkey`, `redis` or another backend | Files in `var/cache/` |
| `cache.frontend.page_cache.backend` | Storage of the built-in full-page cache | Files in `var/page_cache/` |
| `session.save` | Session storage: `files`, `db`, `redis` (also for a Valkey server) or `valkey`. Before Mage-OS 4.2.0, `valkey` stores the sessions in files ([mageos-magento2#435](https://github.com/mage-os/mageos-magento2/issues/435)) | `files` |
| `queue.default_connection`, `queue.amqp`, `queue.stomp` | Message broker | Queues in the database when neither `amqp` nor `stomp` is set |
| `lock.provider` | Where locks are kept | `db` |
| `catalog/search/engine` | Search engine, `opensearch` or `elasticsearch8` | |
| `system/full_page_cache/caching_application` | `1`: built-in full-page cache, `2`: Varnish | `1` |

With Varnish, `http_cache_hosts` in `env.php` lists the hosts that receive purge requests. Where each setting comes
from and how to change it is on [Basic configuration](/docs/{{version}}/basic-configuration), the services themselves
on [Deploying to production](/docs/{{version}}/production-deployment#content-connect-the-services), and the queue
connections on [Message queues](/docs/{{version}}/message-queues#content-connections-database-rabbitmq-and-stomp).

## Indexers, cron and queue consumers

```bash
bin/magento indexer:show-mode
```

```text
Stock:                                             Update on Save
Design Config Grid:                                Update by Schedule
Customer Grid:                                     Update by Schedule
Category Products:                                 Update on Save
Inventory:                                         Update by Schedule
Catalog Search:                                    Update on Save
```

An indexer on Update by Schedule depends on cron. `bin/magento indexer:status` adds the status of each index and the
backlog of the scheduled ones. [Indexers](/docs/{{version}}/indexers) explains the two modes.

Cron runs `bin/magento cron:run` from the crontab of the user who owns the files. `bin/magento cron:install` writes
this block:

```bash
crontab -l
```

```text
#~ MAGENTO START 69dd2b02e1f3a65918182048ea4e29979a849d8942e8f53ed20a4bf10e529b36
* * * * * /usr/bin/php /var/www/html/bin/magento cron:run >> /var/www/html/var/log/magento.cron.log 2>&1
#~ MAGENTO END 69dd2b02e1f3a65918182048ea4e29979a849d8942e8f53ed20a4bf10e529b36
```

In a Warden environment, the crontab of the `php-fpm` container stays empty until you run `bin/magento cron:install`
there. Whether cron really runs shows in the `cron_schedule` table:

```bash
vendor/bin/n98-magerun2 db:query "SELECT status, COUNT(*) AS jobs, MAX(executed_at) AS last_run FROM cron_schedule GROUP BY status"
```

```text
status   jobs  last_run
pending  279   NULL
success  35    2026-12-09 15:37:01
```

No rows, or a `last_run` far in the past, means that cron doesn't run.
[Cron jobs](/docs/{{version}}/cron-jobs#content-check-what-ran) explains the statuses.

`bin/magento queue:consumers:list` prints the consumers, 25 on the test store. By default, cron starts a consumer
when its queue has messages, unless `cron_consumers_runner.cron_run` in `env.php` is `false`; then a process manager
such as systemd or Supervisor has to run them. The consumers that run right now are processes on the server:

```bash
pgrep -af queue:consumers:start
```

```text
1158 php bin/magento queue:consumers:start exportProcessor --max-messages=100
```

[Cron and consumers](/docs/{{version}}/message-queues#content-cron-and-consumers) explains how cron starts them.

## Faster answers with n98-magerun2

Mage-OS 4 installs n98-magerun2 as `vendor/bin/n98-magerun2`. Several of its commands answer the questions above in one
call. It also runs every `bin/magento` command. Some of its commands print secrets, so check the last column before you
paste output into a ticket or an AI chat:

| Command | What it prints | Needs the database | Prints secrets |
|---------|----------------|--------------------|----------------|
| `sys:info` | Release, deploy mode, session and search back ends, module, product and customer counts | Yes | The encryption key and the Admin path |
| `sys:info <key>` | One row, such as `sys:info "distribution version"` | Yes | Only if you ask for `"crypt key"` |
| `sys:check` | Base URLs, directories, PHP extensions, MySQL version, required `env.php` keys and, since 10.2.0, uncacheable blocks in `default.xml` (`CACHE`) | Yes | No |
| `dev:module:list` | Modules with status; `--vendor=<name>`, `--only-enabled`, `--only-disabled` | No | No |
| `dev:theme:list` | Installed themes with their IDs | Yes | No |
| `store:list`, `sys:store:config:base-url:list` | Store views, and their base URLs | Yes | No |
| `config:env:show <key>` | One value from `app/etc/env.php` | No | Only for a password or key |
| `config:env:show` | All of `app/etc/env.php` | No | Yes: every password and the encryption key |
| `config:store:get <path>` | The effective value, including inherited values with `--scope` (10.2.0 and later) | Yes | Can expose plain text from `config.php` and `env.php`. Encrypted values stay encrypted without `--decrypt` |
| `cache:list` | Cache types and whether they're enabled | No | No |
| `indexer:list` | Indexers with status and last update | Yes | No |
| `sys:cron:list` | All cron jobs with their schedule | Yes | No |
| `db:info <key>` | One value of the database connection, such as `db:info dbname` | No | Only for `password` |
| `db:info` | The database connection | No | Yes: the password, three times |
| `db:query "<sql>"` | The result of a query | Yes | Depends on the query |

`config:store:get` reads the value Mage-OS gets after merging module XML
defaults, database values and the `system` sections of `app/etc/config.php`
and `app/etc/env.php`. Without `--scope`, it lists the default value and
any explicit website or store view overrides. To include inherited values
for one store view, use `--scope=stores` and pass its code or ID.

```bash
vendor/bin/n98-magerun2 config:store:get web/secure/base_url \
    --scope=stores --scope-id=default
```

On the test store, only the default scope had a database row. The command
printed the same URL for store view `default`. The `Updated At` column is
blank because the merged value has no single timestamp. Both `--update-script`
and `--magerun-script` export effective values, so don't use them to back up
database overrides.

The `CACHE` check in `sys:check` scans the base and frontend `default.xml`
layouts of enabled modules and all registered storefront themes, even
inactive ones. It reports the file and line of each block with
`cacheable="false"` or `cacheable="0"`. Check the output for these errors
even when the command exits with status `0`.

`bin/magento config:show` prints `******` for passwords and keys. `sys:info` gives most of this page in one table,
shortened here to the rows that matter. The package rows are from n98-magerun2 10.3.0:

```bash
vendor/bin/n98-magerun2 sys:info
```

```text
| Version                                          | 2.4.9                                                     |
| Distribution                                     | Mage-OS                                                   |
| Distribution Version                             | 4.0.0                                                     |
| Admin URI                                        | backend                                                   |
| Application Mode                                 | developer                                                 |
| Session                                          | redis                                                     |
| Crypt Key                                        | base64<redacted>                                          |
| Search Engine                                    | opensearch                                                |
| Module Count                                     | 342                                                       |
| Product Count                                    | 1200                                                      |
| Magento Composer Root Update Plugin              | installed                                                 |
| MSI Packages                                     | installed                                                 |
| Hyva Theme Module                                | not installed                                             |
```

> **Warning**
> In n98-magerun2 10.2.0 and earlier, the `sys:info` rows for the two Composer plugins, the coding standard, the
> functional testing framework and the inventory (MSI) modules say `not installed`, although Mage-OS installs these
> packages under their `mage-os/*` names ([n98-magerun2#2232](https://github.com/netz98/n98-magerun2/issues/2232)).
> Fixed in 10.3.0, which `composer update n98/magerun2-dist` installs. On older releases, use `composer show` for
> packages.

When the database can't be reached, magerun2 prints `Magento Core Commands cannot be loaded` and runs only its own
commands. Of those in the table, `dev:module:list`, `config:env:show`, `db:info` and `cache:list` still work, because
they read `app/etc/config.php` and `app/etc/env.php`.

## Rules for AI assistants

Give these rules to an AI assistant that works on a Mage-OS project, for example in its `AGENTS.md` or `CLAUDE.md`
file:

- **Inspect first.** Run the commands on this page before the first change, and run `bin/magento deploy:mode:show`
  before every command that changes the store. Run commands without a terminal (`warden env exec -T`, `-n` for
  `bin/magento`).
- **Never edit `vendor/` or core files.** `vendor/` isn't in Git, and Composer replaces a package's files when it
  installs or updates the package, so the edit is lost. Change behavior with a plugin, an observer, a preference,
  layout XML or a theme in the project's own code. Fix a package with a Composer patch, as described in
  [Patch code in vendor/](/docs/{{version}}/recommended-development-workflows#content-patch-code-in-vendor).
- **Check the code you change** against the
  [secure development checklist](/docs/{{version}}/best-practices-for-secure-development).
  Use synthetic customer data and sandbox credentials. Check that test orders
  cannot trigger real payments or send email to customers.
- **Check for performance regressions** on a test store. Compare the
  [same operation before and after the change](/docs/{{version}}/performance-testing#content-check-a-change-for-regressions).
  Check for queries per item, unbounded collections and lost cache hits.
  Report the data size, cache state, results and what you couldn't test.
- **Before a store goes live**, work through the
  [production checklist](/docs/{{version}}/production-deployment#content-production-checklist)
  with the store owner.
- **Clean what the change needs.** The table in
  [What to run after a change](/docs/{{version}}/recommended-development-workflows#content-what-to-run-after-a-change)
  lists the cache types to clean for each kind of change.
- **Delete generated code only when that table says so:** the module's directory in `generated/code/` after a
  constructor change, and `generated/code/*` and `generated/metadata/*` after a plugin was added, removed or reordered.
  Don't run `setup:di:compile` in developer mode.
- **Keep secrets out of the output.** Don't print `app/etc/env.php` or run
  `sys:info`, `db:info` or `config:env:show` without a key. Limit
  `config:store:get` to non-sensitive paths and never use `--decrypt`.
  Write passwords in examples as `CHANGE_ME`.
- **Use `setup:install`, not `bin/magento install`.** In Mage-OS 4.0.0 to 4.2.0, the interactive installer loops
  forever without a terminal ([mageos-magento2#493](https://github.com/mage-os/mageos-magento2/issues/493)). The
  [fix on `main`](https://github.com/mage-os/mageos-magento2/pull/621), which exits with an error, is unreleased.

On a store in production mode, don't run these commands:

| Command | What happens | Instead |
|---------|--------------|---------|
| `bin/magento setup:upgrade` without `--keep-generated` | Empties `generated/code`, `generated/metadata`, `pub/static` and `var/view_preprocessed`. The store runs without compiled code, and static files that are missing return 404. | `bin/magento setup:upgrade --keep-generated`, in a deployment as in [Deploy](/docs/{{version}}/production-deployment#content-deploy) |
| `bin/magento deploy:mode:set developer` or `default` | Empties the same directories and `var/cache`. In developer mode, visitors see the Ignition error page with the stack trace. | Reproduce the problem on a development copy |
| `bin/magento deploy:mode:set production` without `--skip-compilation` | Puts the store into maintenance mode until the code is compiled and the static files are deployed | Build the code before the deployment, as in [Build](/docs/{{version}}/production-deployment#content-build) |
| `bin/magento cache:flush` | Empties the whole cache storage, even with a type such as `layout`, and purges Varnish; every page is built again. On a storage that other installations share, it also deletes their shared index. | `bin/magento cache:clean <type>`, see [Cache management](/docs/{{version}}/cache-management#content-manage-the-cache-on-the-command-line) |

On the test store, `cache:clean layout` deleted 33 of 948 keys in Valkey, and `cache:flush layout` deleted all of them.

Projects created from the Mage-OS 4 project template also require
[inchoo/magento-bricklayer](https://github.com/Inchoo/magento-bricklayer) for development. It is an MCP server that
gives an AI assistant the runtime state of the store, such as plugins, preferences and configuration.
`vendor/bin/bricklayer inspect` prints a short summary of the installation.

## Related pages

- [Mage-OS for Magento developers](/docs/{{version}}/mage-os-for-magento-developers): where Mage-OS differs from
  Magento Open Source, and the known issues
- [Development workflows](/docs/{{version}}/recommended-development-workflows): the command to run after each change
- [Basic configuration](/docs/{{version}}/basic-configuration): `env.php`, `config.php` and the deploy modes
- [Installation guide](/docs/{{version}}/installation-guide): install Mage-OS and set up a Warden store
- [Cache management](/docs/{{version}}/cache-management), [Indexers](/docs/{{version}}/indexers),
  [Cron jobs](/docs/{{version}}/cron-jobs) and [Message queues](/docs/{{version}}/message-queues)
- [Choosing a frontend stack](/docs/{{version}}/choosing-a-frontend-stack): Hyvä and Luma
- [Bundled third-party modules](/docs/{{version}}/mage-os-bundled-third-party-modules): the modules and tools that
  Mage-OS installs from other vendors, n98-magerun2 among them

## Frequently asked questions

### Which commands still work when the database is down?

`bin/magento --version` and the files: `app/etc/config.php` for the modules, `app/etc/env.php` for the services,
`composer.json` and `composer.lock` for the packages, and `generated/metadata/global.php` for compiled code. Of the
n98-magerun2 commands, `dev:module:list`, `config:env:show`, `db:info` and `cache:list` still work. Every other
`bin/magento` command stops at start-up with `Exception during console commands initialization`.

### How do I tell whether a store runs Hyvä or Luma?

Get the theme ID of the store view with
`bin/magento config:show --scope=stores --scope-code=<code> design/theme/theme_id` and follow the parents in the
`theme` table. A chain that leads to a `Hyva/` theme is Hyvä, one that ends in `Magento/blank` is Luma. Without the
command line, look at the static file URLs in the storefront's HTML, which contain `frontend/<Vendor>/<theme>/`.

### Can I paste the output of n98-magerun2 sys:info into a ticket or an AI chat?

Not as it is. `sys:info` prints the encryption key, and `db:info` and `config:env:show` without a key print the
database password. Remove these values first, or ask for single values, such as `sys:info "distribution version"`.

### Why does n98-magerun2 sys:check report that db.connection.default.initStatements is missing?

Mage-OS 4 no longer writes the deprecated `SET NAMES utf8;` statement to `app/etc/env.php`, and `setup:upgrade` removes
it from existing files. When it was the only statement, the key is gone. `sys:check` in n98-magerun2 10.2.0 and earlier
still expects the key ([n98-magerun2#2233](https://github.com/netz98/n98-magerun2/issues/2233)); the line doesn't point
to a problem. Fixed in 10.3.0, which no longer checks the key.

### Why is there a generated/metadata directory on a store that isn't compiled?

The compiled-plugins module that Mage-OS bundles keeps a cache in `generated/metadata/staticcache`. The code counts as
compiled only when `generated/metadata/global.php` exists, which `setup:di:compile` writes.
