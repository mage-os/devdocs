---
description: The third-party packages in Mage-OS 4.0.0 (interceptors, Varnish, Ignition, Mago and more), with each one's purpose, settings, commands and how to disable it.
keywords: Mage-OS, bundled modules, Creatuity_Interception, VarnishExtended, Pci4Compatibility, Ignition, Mago, ScopeHint, CustomAdminLogo, magerun2
---

# Bundled third-party modules

[TOC]

Mage-OS 4.0.0 installs eight third-party packages next to its own modules. Seven are Magento modules, and all seven were
enabled on a fresh installation (`bin/magento module:status <name>`). The eighth, `n98/magerun2-dist`, is a command line
tool. Each section tells you what the package does, the settings and commands a developer needs, and how to turn it off.
Everything below was run on a Mage-OS 4.0.0 developer-mode store with Luma. For the modules by Mage-OS itself, see [Core
features](/docs/{{version}}/core-features).

| Package | Version | Module | Purpose |
|---------|---------|--------|---------|
| `creatuity/magento2-interceptors` | 1.3.8 | `Creatuity_Interception` | Compiles plugin calls into interceptor classes |
| `elgentos/magento2-varnish-extended` | 2.0.7 | `Elgentos_VarnishExtended` | Extended Varnish VCL generation and settings |
| `aligent/magento2-pci-4-compatibility` | 1.4.2 | `Aligent_Pci4Compatibility` | PCI DSS 4.0 rules for Admin accounts |
| `swissup/module-ignition` | 1.3.4 | `Swissup_Ignition` | Error page with stack trace |
| `mago-assistant/magento2-mago` | 1.1.0 | `MagoAssistant_Mago` | AI assistant in the Admin |
| `avstudnitz/scopehint2` | 2.0.0 | `AvS_ScopeHint` | Shows values set in narrower scopes |
| `element119/module-custom-admin-logo` | 2.0.0 | `Element119_CustomAdminLogo` | Custom Admin logos |
| `n98/magerun2-dist` | 10.1.0 | none | `vendor/bin/n98-magerun2` |

Disabling a module with `module:disable` and running `setup:upgrade` also drops its database tables. Mago is the only
module here with tables. The others need a `cache:flush` after the change.

## Creatuity_Interception

**What it does.** It replaces the generator of interceptor classes, so the plugin calls are written into the interceptor
code instead of being looked up at run time. It also adds the cache type `compiled_plugins`. Mage-OS 4.0.0 uses it by
default. After you add, change or remove a plugin, delete `generated/code/*` and `generated/metadata/*` and flush the
cache. See [Plugins](/docs/{{version}}/plugins).

**Verified.** With the module enabled, the generated `generated/code/Magento/Catalog/Model/Product/Interceptor.php` had
no `pluginList->getNext` call and called the plugin directly:

```php
return $this->____plugin_catalogInventoryAfterLoad()->afterLoad($this, $result, ...\array_values($arguments));
```

The plugin lists are in `generated/metadata/staticcache/<area>_global_primary_compiled_plugins.php` (`frontend`,
`adminhtml`, `crontab` and `graphql`).

**Settings and commands.** None. `bin/magento cache:status` lists the type:

```text
compiled_plugins: 1
```

The preferences for the generator are in the module's `di.xml`, and you can override them to fall back to Magento's
generator.

**Turn it off.**

```shell
bin/magento module:disable Creatuity_Interception
bin/magento setup:upgrade
rm -rf generated/code/* generated/metadata/*
bin/magento cache:flush
```

After that, the store answered with HTTP 200, `cache:status` had no `compiled_plugins`, and the regenerated interceptor
had 221 `pluginList->getNext` calls. Enabling it again and rebuilding gave back the compiled interceptor.

## Elgentos_VarnishExtended

**What it does.** It extends the command `varnish:vcl:generate` (with the module disabled, the command has no
`--enable-bfcache` option), adds Varnish settings, and ships a VCL template (`etc/varnish6.vcl`) with configurable
tracking parameter stripping. The settings only matter when **Stores > Configuration > Advanced > System > Full Page
Cache > Caching Application** is Varnish. They show in the group **Varnish Configuration**:

| Path | Default |
|------|---------|
| `system/full_page_cache/varnish/enable_bfcache` | `1` |
| `system/full_page_cache/varnish/enable_media_cache` | `0` |
| `system/full_page_cache/varnish/enable_static_cache` | `0` |
| `system/full_page_cache/varnish/enable_404_cache` | `1` |
| `system/full_page_cache/varnish/tracking_parameters` | a list of over 100 parameters such as `_ga`, `fbclid` and `gclid` |
| `system/full_page_cache/varnish/pass_on_cookie_presence` | empty |
| `system/full_page_cache/varnish/use_xkey_vmod` | `0` |
| `system/full_page_cache/varnish/use_soft_purging` | `0` |
| `system/full_page_cache/varnish/grace_period` | no default of its own (Magento's `system/full_page_cache/default/grace_period` is `300`) |

**Command.** A VCL isn't applied by saving the settings. Generate it, load it and activate it:

```shell
bin/magento varnish:vcl:generate --backend-host=nginx --backend-port=80 --access-list=php-fpm \
  --grace-period=300 --input-file=vendor/elgentos/magento2-varnish-extended/etc/varnish6.vcl \
  --output-file=var/varnish6.vcl
```

On the test store this wrote 271 lines and exited with 0. Without the options, the command fails:

```shell
bin/magento varnish:vcl:generate
```

```text
explode(): Argument #2 ($string) must be of type string, null given
```

(`Model/Config.php` line 110, `getAccessList()`). With `--access-list` but without `--grace-period`, it fails with a
TypeError for `$gracePeriod` in `VCLGenerator::__construct()`. Always pass `--backend-host`, `--backend-port`,
`--access-list` and `--grace-period`. The Production deployment page of this documentation has the full procedure. The
Varnish tests of the module are `.vtc` files in `tests/varnish`, which run in Docker with `make test`. They weren't run
here.

**Turn it off.** `bin/magento module:disable Elgentos_VarnishExtended` and `cache:flush`. The core command then ran
without the options of this module and wrote 258 lines of VCL from Magento's own template. The settings above stop
applying.

## Aligent_Pci4Compatibility

**What it does.** It tightens the rules for Admin accounts to match PCI DSS 4.0:

| Rule | Effect | Where |
|------|--------|-------|
| Password | At least 12 characters, with a letter and a digit | A plugin on `Magento\User\Model\UserValidationRules` |
| Idle session | Setting limited to 60 to 900 seconds | `admin/security/session_lifetime` (validated when saved in the Admin) |
| Lockout | Failures limited to 1 to 10, lock time at least 30 minutes | `admin/security/lockout_failures`, `admin/security/lockout_threshold` |
| Inactive accounts | An account with no login for 90 days (or none and created more than 90 days ago) is disabled | Cron job `aligent_disable_inactive_accounts`, group `default`, `30 1 * * *` |

The module also shows a session expiry warning dialog in the Admin and adds the route `pci4` for the session extension.
The limits apply when the Admin saves **Stores > Configuration > Advanced > Admin > Security**, and the 12 characters
when the Admin form checks a password. They don't apply to other ways of setting the values. On the test store:

- `admin/security/session_lifetime` was `7200` (Magento's default), above the limit of 900. The module doesn't change
  stored values, so you have to lower it.
- `bin/magento admin:user:create` accepted the password `Abc12345`, with 8 characters.
- The cron job's code, run from a script, disabled a user whose `logdate` was 100 days old and kept one with 10 days.

**Command.** `bin/magento aligent:pci4:disable-inactive-accounts` is registered, but it fails in version 1.4.2 (see the
known problems below). Use the cron job.

**Turn it off.** `bin/magento module:disable Aligent_Pci4Compatibility` removed the command from `bin/magento list`. The
password rule and the limits go with it. Check your PCI obligations before you do this on a production store.

## Swissup_Ignition

**What it does.** It wraps `Magento\Framework\App\Http::launch()` with a plugin and renders uncaught exceptions with the
Ignition error page (spatie/ignition), with the stack trace, the code and suggested fixes. The page shows in developer
mode. The module adds a route `_ignition`, a storefront router (sort order 75) and a CSP entry for
`ingress.flareapp.io`.

**Verified.** A throwaway controller that threw `RuntimeException` answered with HTTP 500, the header
`X-Ignition-Error-Page: 1` and a page of about 1 MB that contained the message. `var/log/exception.log` stayed empty.
With the module disabled, the same request gave Magento's own 3 KB developer error page with the message, also without a
log entry.

**Settings.** In developer mode only, under **Stores > Configuration > Advanced > Developer > Ignition**:

| Path | Purpose |
|------|---------|
| `swissup_ignition/general/api_key` | Project key for sending PHP and JS errors to flareapp.io. Reports go to Flare only outside developer mode, according to the code. |
| `swissup_ignition/general/enable_js_reporting` | Report JavaScript errors too |

The page exposes `window.swissupIgnition` (`stackTrace`, `message`, `report`) and the DOM nodes
`#swissup-ignition-stacktrace` and `#swissup-ignition-message`, so a browser test can read the error.

**Turn it off.** `bin/magento module:disable Swissup_Ignition` and `cache:flush`. To add your own suggested fixes, add a
solution provider to `Swissup\Ignition\Model\IgnitionFactory`, argument `solutionProviders` (not tried).

## MagoAssistant_Mago

**What it does.** Mago is an AI chat assistant in the Admin. It reads store data, answers questions from the Admin
documentation, and changes settings after confirmation. It needs a provider, which you configure with `MageOS_AiBase`
under **Stores > Configuration > Mage-OS > AI Configuration**. The provider calls go from your store to the provider you
choose. Without a provider the assistant can't answer, and none was configured here.

**Active?** The module is enabled, and the assistant is off: `mago/general/enabled` is `0`. With it at `0`, the Admin
dashboard had no Mago markup. Set to `1`, the dashboard contained the chat panel (`#mago-chat`).

**Settings.** Under **Stores > Configuration > Mago Assistant**, with ACL `MagoAssistant_Mago::config`:

| Path | Default |
|------|---------|
| `mago/general/enabled` | `0` |
| `mago/api/ai_service`, `mago/api/max_tokens`, `mago/api/streaming` | automatic, `4096`, `1` |
| `mago/chat/language`, `system_prompt`, `answer_widgets`, `max_tool_iterations`, `assistant_name`, `accent_color`, `text_color` | `answer_widgets` `1`, `max_tool_iterations` `10`, name `Mago` |
| `mago/voice/enabled` | `0` |
| `mago/tools/max_response_tokens`, `allow_reindex`, `customer_notification_interval` | `4000`, `0`, `60` |
| `mago/privacy/history_retention_days` | `90` |
| `mago/debug/debug`, `payload_retention_days` | `0`, `30` |
| `mago/addons/enabled` | `0` (`1` fetches a list from `askmago.com`) |
| `mago/docs/enabled` | `0` (`1` fetches the documentation from GitHub: `source_repo`, `ref`, `top_k`, `cron_expr`) |

The menu is under **Stores**: Statistics, Conversations, Answer Feedback, Skills & Permissions and Configuration.

**Commands, cron and tables.**

| Item | Name |
|------|------|
| Commands | `mago:docs:index [-f]`, `mago:tool:create <tool> <module> --acl=... --access=read\|write`, `mago:tool:verify <tool> [<params>]` |
| Cron | `mago_docs_sync` (from `mago/docs/cron_expr`, default `0 4 1 * *`), `mago_usage_clean_payloads` (`0 3 * * *`), `mago_prune_conversations` (`0 4 * * *`) |
| Tables | `mago_conversation`, `mago_message`, `mago_flag`, `mago_skill_permission`, `mago_usage_log`, `mago_doc`, `mago_pii_token` |
| REST | `POST /V1/mago/chat`, `GET /V1/mago/conversations`, `GET` and `DELETE /V1/mago/conversations/:conversationId`, `POST /V1/mago/confirm/:messageId`, `POST /V1/mago/reject/:messageId`, `POST /V1/mago/indexers/reindex` and `/reindex-all` |
| ACL | `MagoAssistant_Mago::assistant_read`, `assistant_write`, `conversations`, `flags`, `statistics`, `skills`, `reindex_all` |

Third-party skills are added through DI. The module's `docs/skills-architecture.md` describes it, and `mago:tool:create`
scaffolds a module. Neither was tried here.

**Turn it off.** Set `mago/general/enabled` to `0`, or disable the module. After `module:disable MagoAssistant_Mago` and
`setup:upgrade`, the Admin worked and all seven `mago_*` tables were gone. Enabling it again created them empty, so
export the conversations first if you need them.

## AvS_ScopeHint

**What it does.** In the Admin, it shows where a value is overridden in a narrower scope, and the configuration path of
each field. On the test store, with `general/store_information/name` set for the default store view, the field in
**Stores > Configuration > General** got a badge and the text "1 × Website: base (1 override(s)) Default Store View
default Scope Hint Test", and the field showed `Path: general/store_information/name`. Fields without an override got no
badge. It also covers the product and category forms and the product grid.

**Settings.** Under **Stores > Configuration > Advanced > Developer > Debug** (developer mode):

| Path | Default |
|------|---------|
| `dev/debug/show_path_in_adminhtml` | `1` |
| `dev/debug/show_attribute_code_in_adminhtml` | `1` |
| `dev/debug/scopehint_legacy_tooltip` | `0` |
| `dev/debug/scopehint_max_stores` | `50` |

**Extend.** Implement `AvS\ScopeHint\Api\OverrideSourceInterface` (`supports()` and `getOverrides()`) and add it to
`AvS\ScopeHint\Service\OverrideSourcePool`, argument `sources`, with a `sortOrder`. The module registers sources for
Page Builder products and for EAV products and categories. A custom source wasn't tried.

**Turn it off.** `bin/magento module:disable AvS_ScopeHint`. To keep the module and hide the path, set
`dev/debug/show_path_in_adminhtml` to `0`.

## Element119_CustomAdminLogo

**What it does.** It replaces the Admin logo on the login page and in the Admin header. The fields are under **Stores >
Configuration > Advanced > Admin > Admin Logos**, which saves the files to `pub/media/admin/logo/custom/login` and
`.../menu` (JPG, JPEG, GIF and PNG):

| Path | Field |
|------|-------|
| `admin/e119_admin_logos/login` | Login Page |
| `admin/e119_admin_logos/menu` | Menu |

**Verified.** With a PNG in `pub/media/admin/logo/custom/login/` and the file name saved in
`admin/e119_admin_logos/login`, the login page's `<img class="logo-img">` pointed to
`/media/admin/logo/custom/login/docs-logo.png`. With the module disabled, it showed the theme logo (`mage-os-icon.svg`)
again. `bin/magento config:set admin/e119_admin_logos/login docs-logo.png` saved `NULL`: the image field's backend model
expects an upload, so upload the file in the Admin, or write the file name into `core_config_data` yourself.

**Turn it off.** Disable the module, or remove the value of the field. The default logo returns.

## n98/magerun2-dist

**What it does.** It is the tool n98-magerun2 (version 10.1.0, by valantic CEC) in `vendor/bin/n98-magerun2`. It isn't a
Magento module, and it adds no setting, table or cron job.

```shell
vendor/bin/n98-magerun2 --version
```

```text
n98-magerun2 10.1.0 (commit: ca4be30) by valantic CEC
```

On the test store, `list --raw` printed 256 commands. The largest groups are `dev` (35), `sys` (23), `setup` (15),
`config` (15), `db` (12), `indexer` (11), `cache` (10) and `admin` (10). `sys:info` identifies the installation as
Magento 2.4.9, Community, distribution Mage-OS, and `sys:cron:list` shows the jobs of the modules on this page and of
the MageOS modules:

```shell
vendor/bin/n98-magerun2 sys:cron:list
```

`config:env:set <key> <value>` writes to `app/etc/env.php`, also for keys that `config:set` refuses. This is how
settings without a field in `system.xml`, such as the Content Security Policy ones, can be set.

**Turn it off.** Don't run it. To remove it, run `composer remove n98/magerun2-dist`, which only deletes the tool.

## Known problems

- **`aligent:pci4:disable-inactive-accounts` always fails.** It prints "Undefined variable $e" in
  `Console/DisableInactiveAccounts.php` line 49, because the `catch` block names the variable `$t` but reads `$e`, and
  the call before it passes a `Phrase` to `OutputInterface::writeln()`, which throws a `TypeError` under `strict_types`.
  The cron job isn't affected.
- **Elgentos `varnish:vcl:generate` needs every option.** See above.
- **Disabling Mago drops its tables.** See above.
- **`config:set` can't set the Element119 logo fields.** See above.
- **Not tested:** the session expiry dialog, flareapp.io reporting, the Mago chat with a provider, and the VCL on a real
  Varnish.
