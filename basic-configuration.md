---
description: How Mage-OS 4.2 reads env.php, config.php, the database and environment variables, which value wins, and which command sets each one.
keywords: Mage-OS, configuration, app/etc/env.php, app/etc/config.php, setup:config:set, config:set, config:show, lock-env, lock-config, app:config:dump, app:config:import, deploy mode, MAGE_MODE, environment variables, CONFIG__, encryption key, Admin path
---

# Basic configuration

[TOC]

Mage-OS reads its configuration from two files in `app/etc`, the database and environment variables. This page shows
what belongs where, which command writes each setting, and which value wins when the same setting is in several places.
The original examples ran on Mage-OS 4.0.0 with Valkey, RabbitMQ and Varnish. Mage-OS 4.1.0 doesn't change the
code it describes. Mage-OS 4.2.0 fixes `--session-save=valkey` and `config:set` with a lock option for a list value,
as the notes below say.

## Where the configuration lives

| Source | Holds | Written by | In Git |
|--------|-------|------------|--------|
| `app/etc/env.php` | Database, cache, session and queue connections, encryption key, Admin path, deploy mode, settings locked for this environment | `setup:install`, `setup:config:set`, `deploy:mode:set`, `cache:enable`, `config:set --lock-env` | No |
| `app/etc/config.php` | Enabled modules, websites and store views, themes, settings locked for every environment | `module:enable`, `module:disable`, `app:config:dump`, `config:set --lock-config` | Yes |
| Database (`core_config_data`) | Settings from **Stores > Configuration** | The Admin, `config:set` | No |
| Environment variables | Single settings and `env.php` sections for one server or container | The web server, PHP-FPM, the shell | No |
| `etc/config.xml` of each module | Default values | The module | Yes |

`env.php` is specific to one environment. `config.php` is the same on every environment of a project and is deployed
with the code. [Which value wins](#content-which-value-wins) explains the order in which Mage-OS reads them.

## First settings after the installation

The [installation guide](/docs/{{version}}/installation-guide#content-set-the-store-url-and-locale) sets the base URLs,
URL rewrites, locale, time zone and currency with `bin/magento config:set`. It also sets the Admin path with
`--backend-frontname`; to change it later, see
[Admin path and other connections](#content-admin-path-and-other-connections).

Set the store name and the sender addresses of the emails as well:

```bash
bin/magento config:set general/store_information/name "Example Shop"
bin/magento config:set trans_email/ident_general/name "Example Shop"
bin/magento config:set trans_email/ident_general/email shop@example.com
bin/magento config:set trans_email/ident_sales/name "Example Shop Sales"
bin/magento config:set trans_email/ident_sales/email sales@example.com
bin/magento config:set contact/email/recipient_email support@example.com
```

`trans_email/ident_*` are the senders under **Stores > Configuration > General > Store Email Addresses**: `general`
(General Contact), `sales` (Sales Representative), `support`, `custom1` and `custom2`. The welcome email of a new
customer uses the General Contact, order emails use the Sales Representative. On the test store, the welcome email
then came from "Example Shop <shop@example.com>" with the subject "Welcome to Example Shop". `config:set` rejects an
invalid address with `The "not-an-email" email address is incorrect.` The contact form sends to
`contact/email/recipient_email`.

### Import currency rates from the ECB

From Mage-OS 4.2.0 you can import rates from the European Central Bank without an API key. For a test store with
**EUR** as the base currency, include **EUR** and **USD** in **Allowed Currencies** under
**Stores > Configuration > General > Currency Setup > Currency Options**.

1. Go to **Stores > Currency > Currency Rates**. Choose **European Central Bank (ECB)** as the import service.
2. Click **Import** and check the proposed USD rate in the EUR row. Click **Save Currency Rates** to keep it.
3. For automatic updates, open **Currency Setup > Scheduled Import Settings**, set **Enabled** to **Yes**, select
   the same service and choose a start time and frequency. Save the configuration and check that
   [cron](/docs/{{version}}/cron-jobs) runs.

Check the saved service with `bin/magento config:show currency/import/service`. It should print `ecb`.

If a target currency is missing from the feed, the importer logs a warning and leaves its saved rate alone. Other
rates can still change. If the base currency is missing, the importer reports that it can't retrieve the base rate
and can't calculate the other rates for that base.

## Deploy modes

The deploy mode is stored as `MAGE_MODE` in `env.php`:

| Mode | Errors | Static files and generated classes | Use for |
|------|--------|------------------------------------|---------|
| `developer` | Shown in the browser with the stack trace (the Ignition error page that Mage-OS bundles) | Created on the first request | Local development |
| `default` | "There has been an error processing your request" with an error log record number; details in `var/report/` | Created on the first request | Not recommended; a new installation starts in this mode |
| `production` | Like `default` | Only what `setup:di:compile` and `setup:static-content:deploy` created; a missing static file returns 404 | Live stores |

In production mode, the Admin also hides **Stores > Configuration > Advanced > Developer**. Show and switch the mode:

```bash
bin/magento deploy:mode:show
bin/magento deploy:mode:set developer
```

```text
Current application mode: default. (Note: Environment variables may override this value.)
Enabled developer mode.
```

Switching to `developer` or `default` empties `var/cache`, `generated/code`, `generated/metadata`,
`var/view_preprocessed` and `pub/static`, so the next requests are slower. `deploy:mode:set default` works, although
`--help` only lists `developer` and `production`. Switching to `production` compiles the code and deploys the static
files, unless you add `--skip-compilation`;
[Deploying to production](/docs/{{version}}/production-deployment#content-production-mode) covers this and the build
that replaces it.

The note in the output refers to a `MAGE_MODE` environment variable. If PHP sees one, for example from
`fastcgi_param MAGE_MODE` in nginx, it overrides `env.php` for that process; `deploy:mode:show` still prints the value
from `env.php`. Keep the mode in `env.php` only.

## Settings in env.php

The installation writes `app/etc/env.php`: `bin/magento install` or `bin/magento setup:install`, which the wizard
runs. Change it afterwards with `bin/magento setup:config:set` and the
other commands in the table instead of editing it, because the commands check what you enter. Before
`setup:config:set` changes an existing value, it asks, for example,
"Overwrite the existing configuration for backend-frontname?[Y/n]"; `-n` answers yes. It tests the database, cache and
RabbitMQ connections before it saves them, and stops with "Parameter validation failed" if one fails. Every run prints
"We saved default values for these options: ..." with a list of options you didn't use; the message is harmless.

| Section | Holds | Written by |
|---------|-------|------------|
| `backend` | `frontName`, the Admin path | `setup:config:set --backend-frontname` |
| `crypt` | `key`, the encryption key | `setup:install`; see [Encryption key](#content-encryption-key) |
| `db` | The database connection and `table_prefix` | `--db-host`, `--db-name`, `--db-user`, `--db-password`, `--db-prefix`, `--db-ssl-*` |
| `resource` | The connection the setup uses | `setup:install` |
| `cache` | Storage of the cache and page cache, `id_prefix`, `graphql/id_salt`, `allow_parallel_generation` | `--cache-backend`, `--cache-backend-valkey-*` or `-redis-*`, `--page-cache`, `--page-cache-valkey-*` or `-redis-*`, `--cache-id-prefix`, `--page-cache-id-prefix`, `--allow-parallel-generation`, `--id_salt` |
| `session` | Session storage | `--session-save`, `--session-save-redis-*` |
| `queue` | RabbitMQ (AMQP) or STOMP connection, default queue connection, consumer behavior | `--amqp-*`, `--stomp-*`, `--queue-default-connection` (`db`, `amqp` or `stomp`), `--consumers-wait-for-messages` |
| `lock` | Where Mage-OS keeps locks, for example for cron jobs and the configuration cache | `--lock-provider` (`db`, `cache`, `file` or `zookeeper`), `--lock-db-prefix`, `--lock-file-path`, `--lock-zookeeper-*` |
| `MAGE_MODE` | The [deploy mode](#content-deploy-modes) | `deploy:mode:set` |
| `http_cache_hosts` | The Varnish servers that receive purge requests | `--http-cache-hosts=host:port,host:port` |
| `system` | Settings locked for this environment | `config:set --lock-env`; see [Lock a setting](#content-lock-a-setting-in-a-file) |
| `cache_types` | Which cache types are enabled (`1`) or disabled (`0`) | `cache:enable`, `cache:disable` |
| `cron_consumers_runner` | Whether cron starts the queue consumers | No command; see [Settings without a command](#content-settings-without-a-command) |
| `x-frame-options` | The `X-Frame-Options` header of the storefront | No command; see [Settings without a command](#content-settings-without-a-command) |
| `remote_storage` | `driver`: `file` (local `pub/media`) or an S3 bucket | `--remote-storage-*`; see [Scalability](/docs/{{version}}/scalability-options-and-recommendations) |
| `config` | `async`: save the Admin configuration in the background | `--config-async` |
| `dev` | Debug logging | `--enable-debug-logging`, `--enable-syslog-logging`; see [Logging](/docs/{{version}}/logging) |
| `downloadable_domains` | Hosts that may serve the files of downloadable products | `downloadable:domains:add`, `downloadable:domains:remove`, `downloadable:domains:show` |
| `directories` | `document_root_is_pub`, deprecated | `--document-root-is-pub`; it has no effect, Mage-OS 4 always serves `pub/` |
| `install` | `date` of the installation; Mage-OS treats the store as installed while it's set | `setup:install`; don't remove it |

`bin/magento setup:config:set --help` lists every option.

### Admin path and other connections

```bash
bin/magento setup:config:set -n --backend-frontname=shopadmin
bin/magento info:adminuri
```

```text
Admin URI: /shopadmin
```

The new path works on the next request; the old one returns 404. The other options work the same way, for example
`--lock-provider=db --lock-db-prefix=shop_` writes:

```php
'lock' => [
    'provider' => 'db',
    'config' => [
        'prefix' => 'shop_'
    ]
],
```

`setup:install` with Valkey options writes the `cache` and `session` sections like this (shortened):

```php
'cache' => [
    'frontend' => [
        'default' => [
            'id_prefix' => '69d_',
            'backend' => 'valkey',
            'backend_options' => [
                'server' => 'valkey',
                'database' => '0',
                'port' => '6379',
                'compress_data' => '1',
                'serializer' => 'igbinary'
            ]
        ],
        'page_cache' => [
            'id_prefix' => '69d_',
            'backend' => 'valkey',
            'backend_options' => [
                'server' => 'valkey',
                'database' => '1',
                'port' => '6379'
            ]
        ]
    ],
    'allow_parallel_generation' => false
],
'session' => [
    'save' => 'redis',
    'redis' => [
        'host' => 'valkey',
        'port' => '6379',
        'database' => '2',
        'max_concurrency' => '20',
        'disable_locking' => '0'
    ]
],
```

[Deploying to production](/docs/{{version}}/production-deployment#content-connect-the-services) shows the
`setup:config:set` commands for Valkey, the sessions, RabbitMQ and Varnish, and
[Cache management](/docs/{{version}}/cache-management#content-cache-storage) explains the cache storage.

> **Note**
> Mage-OS 4.0.0 and 4.1.0 store sessions in files when you set `--session-save=valkey`
> ([mageos-magento2#435](https://github.com/mage-os/mageos-magento2/issues/435)). On these releases, use
> `--session-save=redis` with the Valkey host, as in the `session` section above.

Mage-OS 4.0.0 to 4.2.0 read and write through the `default` database connection only. A `slave_connection` section
under `db` is ignored, even when its host can't be reached. To scale the database, see
[Scalability options and recommendations](/docs/{{version}}/scalability-options-and-recommendations).

### Encryption key

`crypt/key` encrypts sensitive data, such as the passwords and API keys of payment and shipping methods in the
configuration. `setup:install` generates it. The value can hold several keys, separated by line breaks: Mage-OS
encrypts with the last one and decrypts with the key that encrypted the value. Back up `env.php` of every environment;
without its key, the encrypted values can't be read.

`setup:config:set --key` replaces the key without keeping the old one. On the test store, a value encrypted before
the change was decrypted as an empty string afterwards. To change the key of an installed store, use
`bin/magento encryption:key:change` to append a key, then `bin/magento encryption:data:re-encrypt` to rewrite the
values covered by the registered handlers. See [Encryption key management](/docs/{{version}}/encryption-key-management).

### Settings without a command

No `bin/magento` command writes `cron_consumers_runner` and `x-frame-options`. Add them to `env.php` by hand:

```php
'cron_consumers_runner' => [
    'cron_run' => false,
    'max_messages' => 1000,
    'consumers' => [
        'product_action_attribute.update'
    ]
],
'x-frame-options' => 'DENY',
```

- `cron_run` set to `false` stops `bin/magento cron:run` from starting the queue consumers, for example when a process
  manager runs them. When it's `true` (the default), `consumers` limits cron to
  the listed consumers. Run `bin/magento queue:consumers:list` for their names.
  `max_messages` sets the default message limit (10000). With `0`, cron starts
  consumers without a limit. See
  [Cron and consumers](/docs/{{version}}/message-queues#content-cron-and-consumers)
  for per-consumer overrides.
- `x-frame-options` sets the header of the storefront, `SAMEORIGIN` by default. The Admin always sends `SAMEORIGIN`.

The bundled magerun2 writes these keys as well, for example
`vendor/bin/n98-magerun2 config:env:set cron_consumers_runner.cron_run false --input-format=json`. It rewrites the
whole file with double quotes.

## After you edit env.php by hand

1. Check the syntax with `php -l app/etc/env.php`. A broken `env.php` stops every request and every `bin/magento`
   command.
2. Make PHP read the new file. In production, OPcache usually doesn't check files for changes
   (`opcache.validate_timestamps=0`), so reload PHP-FPM. With the check on, OPcache sees the change after
   `opcache.revalidate_freq` seconds; on the test store, the new Admin path and `X-Frame-Options` header worked two
   seconds after the edit, without a cache flush.
3. If you changed the `system` section, run `bin/magento app:config:import`. It writes the values to the database and
   cleans the configuration cache. Until then, `bin/magento app:config:status` exits with `2`, and every storefront
   request that isn't served from the page cache fails with HTTP 500 and "The configuration file has changed. Run the
   "app:config:import" or the "setup:upgrade" command to synchronize the configuration." If you removed the whole
   `system` section, the import reports "Nothing to import", and the old values stay in effect until
   `bin/magento cache:clean config`.

Changes to the connections take effect with the next request as well. When the test store's cache moved to another
Valkey database, the next page request filled the new database. The old cache entries stay where they were.

## Shared configuration in config.php

`app/etc/config.php` holds the configuration that is the same in every environment of a project. Commit it, and
deploy it with the code. Copy `.gitignore.sample` to `.gitignore`: it tracks `config.php` and ignores `env.php`.

### Modules

The `modules` section lists every module with `1` (enabled) or `0` (disabled):

```php
'modules' => [
    'Magento_Store' => 1,
    'Magento_TwoFactorAuth' => 0,
    'MageOS_PasskeyAuth' => 0,
],
```

`bin/magento module:enable` and `module:disable` change it, and `setup:upgrade` adds modules that aren't listed yet.
Because the file is in Git, every environment runs the same set of modules. See
[Module development](/docs/{{version}}/module-development) for enabling your own modules.

### Export with app:config:dump

`bin/magento app:config:dump` writes configuration from the database to the files. Name the types you want:

```bash
bin/magento app:config:dump scopes themes
```

```text
Done. Config types dumped: scopes, themes
```

| Type | What it exports |
|------|-----------------|
| `scopes` | Websites, stores and store views. A build without a database needs them, see [Deploying to production](/docs/{{version}}/production-deployment#content-build-and-deploy). |
| `themes` | The registered themes. |
| `system` | Every setting of **Stores > Configuration**, including the defaults of all modules. |
| `i18n` | Translations saved in the database. |

Without arguments, the command exports all four. On the test store, that added more than 5,000 lines to `config.php`
and 369 to `env.php`: settings marked as sensitive or environment-specific, such as the base URLs, go to `env.php`, and
the command lists the `CONFIG__...` variables you can use for the sensitive ones instead. Every exported setting with
a value becomes read-only in the Admin. Export `scopes` and `themes`, and lock single settings with
`config:set --lock-config` instead.

### Import with app:config:import

When a deployment brings a changed `config.php`, or someone edited the `system` section of `env.php`, write the files
to the database. On the test store, a store view renamed to "English" in `config.php` gave:

```bash
bin/magento app:config:status
bin/magento app:config:import -n
```

```text
Config files have changed. Run app:config:import or setup:upgrade command to synchronize configuration.
Processing configurations data from configuration file...
Stores were processed
```

`app:config:status` exits with `0` when the files and the database match and with `2` when an import is needed.
`app:config:import` asks before it changes websites, stores or store views ("These Stores will be updated: English. Do
you want to continue [yes/no]?") and fails with "Import failed: Aborted." without an answer, so scripts need `-n`.
`bin/magento setup:upgrade` imports the files as well.

## Store settings with config:set and config:show

`bin/magento config:set` saves a setting of **Stores > Configuration** to the database, the same as the Admin, and
cleans the configuration cache. `config:show` prints it:

```bash
bin/magento config:set general/store_information/name "Example Shop"
bin/magento config:set --scope=websites --scope-code=base general/store_information/name "Example Shop EU"
bin/magento config:show general/store_information/name
```

- `--scope` is `default` (the default), `websites` or `stores`. With `websites` or `stores`, `--scope-code` is the code
  of the website or store view. [Scopes](/docs/{{version}}/scopes-websites-stores-and-store-views) explains how the
  scopes inherit values.
- `config:set` only accepts paths that a `system.xml` declares; see [system.xml](/docs/{{version}}/system_xml).
- `config:show` without a path prints every saved value. It shows values from the database, the two files and
  environment variables, but not the defaults from `config.xml`, and it masks sensitive values as `******`.

### Lock a setting in a file

`--lock-env` (`-e`) saves the value to the `system` section of `env.php`, `--lock-config` (`-c`) to `config.php`:

```bash
bin/magento config:set --lock-config dev/js/minify_files 1
bin/magento config:set --lock-env general/store_information/name "Example Shop"
```

```text
Value was saved in app/etc/config.php and locked.
Value was saved in app/etc/env.php and locked.
```

A locked setting is read-only in the Admin. `config:set` without a lock option then fails with "The value you set has
already been locked. To change the value, use the --lock-env option." Run it again with the option the value was
locked with. Use `--lock-config` for settings that are the same in every environment and `--lock-env` for those that
differ, such as the OpenSearch host.

A value locked at the default scope is read-only for every website and store view too. To give one of them its own
value, lock the value for that scope, with `--scope` and `--scope-code`.

> **Warning**
> In Mage-OS 4.0.0 to 4.2.0, the message always names `--lock-env`, also for a value locked with `--lock-config`
> ([mageos-magento2#498](https://github.com/mage-os/mageos-magento2/issues/498)). And for a website or store view whose
> value is locked at the default scope, `config:set` without a lock option prints "Value was saved." but saves nothing
> ([mageos-magento2#497](https://github.com/mage-os/mageos-magento2/issues/497)).

> **Warning**
> In Mage-OS 4.0.0 and 4.1.0, don't lock `twofactorauth/general/force_providers` with `--lock-env` or
> `--lock-config` ([mageos-magento2#441](https://github.com/mage-os/mageos-magento2/issues/441)). The command writes
> the providers as an array, and every following `bin/magento` command fails with "explode(): Argument #2 ($string)
> must be of type string, array given"; the Admin returns HTTP 500. Mage-OS 4.2.0 writes the list as a comma-separated
> string. On older releases, run `config:set` without a lock option. To repair, remove the entry from the file and
> flush the cache storage directly, for example with `FLUSHALL` in Valkey, because `bin/magento cache:flush` fails as
> well.

### Which value wins

For one setting, Mage-OS reads in this order, and the last one found wins:

1. the default in the module's `etc/config.xml`,
2. the database,
3. `app/etc/config.php`,
4. `app/etc/env.php`,
5. a `CONFIG__...` environment variable.

This test sets the same path in every place, one after the other:

```bash
bin/magento config:set general/store_information/name "From the database"
bin/magento config:set --lock-config general/store_information/name "From config.php"
bin/magento config:set --lock-env general/store_information/name "From env.php"
bin/magento config:show general/store_information/name
CONFIG__DEFAULT__GENERAL__STORE_INFORMATION__NAME="From the environment" bin/magento config:show general/store_information/name
```

```text
Value was saved.
Value was saved in app/etc/config.php and locked.
Value was saved in app/etc/env.php and locked.
From env.php
From the environment
```

After each step, `config:show` and code that reads the value with `ScopeConfigInterface` returned the newest source;
for the variable, the code did so once the configuration cache was rebuilt with it, see
[Store settings](#content-store-settings). The database row still held "From the database".

The order applies within one scope. Scopes are resolved first: a store view value beats a website value, which beats
the default, whatever their source. After `config:set --scope=stores --scope-code=default` had saved "Store view in
the database", the default store view kept that value although "From env.php" was locked at the default scope. Only
`config:set --lock-env --scope=stores --scope-code=default` replaced it.

## Environment variables

Four mechanisms set values from the environment, for example in a container or a deployment pipeline:

| Mechanism | What it changes |
|-----------|-----------------|
| `CONFIG__<SCOPE>__<PATH>` | A setting of **Stores > Configuration**, not `env.php`. |
| `MAGENTO_DC__OVERRIDE` | Whole top-level sections of `env.php`, given as JSON. |
| `#env(NAME, "default")` in `env.php` | A single value, if Mage-OS reads it by its own key. |
| `MAGENTO_DC_<PATH>` | A single value, with the same limit and some more. |

### Store settings

Set `CONFIG__DEFAULT__<PATH>` for the default scope, with the path in upper case and `/` written as `__`. For websites
and store views, use `CONFIG__WEBSITES__<WEBSITE CODE>__<PATH>` and `CONFIG__STORES__<STORE VIEW CODE>__<PATH>`:

```bash
bin/magento config:show general/store_information/name
CONFIG__DEFAULT__GENERAL__STORE_INFORMATION__NAME="Example Shop" bin/magento config:show general/store_information/name
```

If the database holds `Old Name`, the first command prints `Old Name` and the second `Example Shop`. The variable wins
over the database and both files, as shown above.

`config:show` reads the variables directly, but the store reads them through the configuration cache, and the cache
keeps what the process saw that rebuilt it. On the test store, `bin/magento cache:clean config` without the variable
rebuilt the cache at once, and code then read the old value even in a process that had the variable. Set the variable
for every PHP process (PHP-FPM, cron and the CLI), then run `bin/magento cache:clean config`.

### Sections of env.php

`MAGENTO_DC__OVERRIDE` holds a JSON object. Each top-level key replaces the whole section of the same name in
`env.php`, so repeat every setting of that section:

```bash
MAGENTO_DC__OVERRIDE='{"backend":{"frontName":"admin-test"}}' bin/magento info:adminuri
```

This prints `Admin URI: /admin-test`. The same works for the `db` section, so you can set the whole connection from the
environment.

### Single values

A string value in `env.php` can name an environment variable, with a default for when the variable is empty or
missing:

```php
'backend' => [
    'frontName' => '#env(ADMIN_PATH, "admin")'
],
```

With `ADMIN_PATH=shop-admin`, `bin/magento info:adminuri` prints `/shop-admin`, and without the variable `/admin`.
This works for values that Mage-OS reads by their own key, such as `backend/frontName`.

A variable named `MAGENTO_DC_<PATH>` does the same without touching `env.php`: write the path in upper case with `/`
as `__`, for example `MAGENTO_DC_INSTALL__DATE`. Mage-OS lowercases the name, so it can't address a key with capital
letters: `MAGENTO_DC_BACKEND__FRONTNAME` is ignored.

> **Warning**
> In Mage-OS 4.0.0 to 4.2.0, neither mechanism reaches the database connection
> ([mageos-magento2#450](https://github.com/mage-os/mageos-magento2/issues/450)). `#env(DB_HOST, "db")` stays a literal
> host name, and every command fails with "getaddrinfo for #env(DB_HOST, "db") failed";
> `MAGENTO_DC_DB__CONNECTION__DEFAULT__HOST` is ignored. Use `MAGENTO_DC__OVERRIDE` with the whole `db` section.

## Related pages

- [Installation guide](/docs/{{version}}/installation-guide)
- [Deploying to production](/docs/{{version}}/production-deployment)
- [Scopes: websites, stores and store views](/docs/{{version}}/scopes-websites-stores-and-store-views)
- [CLI commands](/docs/{{version}}/cli-commands)
- [Cache management](/docs/{{version}}/cache-management)
- [Directory structure](/docs/{{version}}/directory-structure)
- [Security features](/docs/{{version}}/security-features)

## Frequently asked questions

### Should app/etc/env.php be committed to Git?

No. It holds the database password and the encryption key and differs between environments. Commit
`app/etc/config.php` instead, and keep a backup of each `env.php`, because the encrypted data of that environment can't
be read without its key.

### Why does config:set say "The value you set has already been locked"?

The setting is in the `system` section of `app/etc/env.php` or `app/etc/config.php`, written by `config:set --lock-env`
or `--lock-config` or by `app:config:dump`. Run `config:set` again with the lock option that wrote it. To unlock the
setting, remove the entry from the file and run `bin/magento app:config:import` and `bin/magento cache:clean config`.

### Why does the storefront return "The configuration file has changed" after I edited env.php?

The `system` section of `env.php` or `config.php` no longer matches the database. Run `bin/magento app:config:import`;
`bin/magento app:config:status` exits with `2` until you do. Other sections of `env.php`, such as the Admin path, don't
need an import.

### Does a CONFIG__ environment variable override a value locked in env.php?

Yes. A `CONFIG__...` variable beats the database, `config.php` and `env.php` for its scope. The store reads it through
the configuration cache, so set it for PHP-FPM, cron and the CLI alike and run `bin/magento cache:clean config`.

### Can I change the encryption key with setup:config:set --key?

Only on a new installation. On an installed store, `--key` replaces the key, and values encrypted with the old key
can't be decrypted anymore. Use `bin/magento encryption:key:change`, then follow the steps to
[re-encrypt stored data](/docs/{{version}}/encryption-key-management#content-re-encrypt-and-verify).
