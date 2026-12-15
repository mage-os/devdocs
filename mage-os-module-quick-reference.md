---
description: Check the 15 bundled Mage-OS modules in 4.2.0, their defaults, cron jobs and database tables. See which features need setup and where to configure them.
keywords: Mage-OS 4.2.0, bundled modules, Mage-OS Lab, module status, cron jobs, database tables
---

# Bundled modules in Mage-OS 4.2.0

[TOC]

Mage-OS 4.2.0 includes all 15 modules below. If you found one through
[Mage-OS Lab](https://mage-os.org/labs/), check your store before running
`composer require`. For example, a store can have `MageOS_RMA` enabled while
customers still see no return button. Storefront returns are off by default.

## Check your installation

From the project root, check the installed module and its locked package.

```bash
bin/magento module:status MageOS_RMA
composer show --locked mage-os/module-rma
composer why --locked mage-os/module-rma
```

On a fresh 4.2.0 installation, the first command printed
`MageOS_RMA : Module is enabled`. Composer showed version 2.6.2 and confirmed
that `mage-os/product-community-edition` requires it. To offer returns, go to
**Stores > Configuration > Sales > RMA - Return Management** and check
**Enable RMA** for the order's website. The order must also qualify for a
return.

To list the enabled modules from the bundled vendors, run this filter.

```bash
bin/magento module:status --enabled | grep -E '^(MageOS_|Aligent_|AvS_|Creatuity_|Element119_|Elgentos_|MagoAssistant_|Swissup_)'
```

The same installation returned 22 names, including `AvS_ScopeHint`. These cover
15 Mage-OS modules and
[seven third-party modules](/docs/{{version}}/mage-os-bundled-third-party-modules).
A customized store can have extra modules from the same vendors. To see
which ones are disabled, replace `--enabled` with `--disabled`.

## What to expect on a new store

Open a module name for its configuration guide or **Lab** for the project.
Versions come from the 4.2.0 installation's `composer.lock`. The counts
include jobs that need configuration and the tables each module declares
in `db_schema.xml`. The modules declare 34 tables in total. Modules with
zero tables can still write to shared tables.

### Storefront and customers

- [`MageOS_RMA`](/docs/{{version}}/mage-os-module-rma)\
  2.6.2 · 0 jobs · 12 tables · [Lab](https://mage-os.org/labs/?project=module-rma)\
  Storefront returns are off. Enable them per website and check eligible order
  statuses.
- [`MageOS_PasskeyAuth`](/docs/{{version}}/mage-os-module-passkey-auth)\
  1.0.2 · 1 job · 2 tables · [Lab](https://mage-os.org/labs/?project=module-passkey-auth)\
  The Admin two-factor provider is available. Customer passkey sign-in is off.
- [`MageOS_ThemeOptimization`](/docs/{{version}}/mage-os-module-theme-optimization)\
  2.4.0 · 0 jobs · 0 tables · [Lab](https://mage-os.org/labs/?project=module-theme-optimization)\
  Prefetch, view transitions and back/forward cache support are on. Browser
  support varies.
- [`MageOS_PageBuilderWidget`](/docs/{{version}}/mage-os-module-page-builder-widget-and-template-import-export#content-mageospagebuilderwidget)\
  1.5.0 · 0 jobs · 0 tables · [Lab](https://mage-os.org/labs/?project=module-page-builder-widget)\
  Editors can drag **CMS Widget** into a Page Builder row.
- [`MageOS_PageBuilderTemplateImportExport`](/docs/{{version}}/mage-os-module-page-builder-widget-and-template-import-export#content-mageospagebuildertemplateimportexport)\
  1.9.1 · 1 job · 2 tables · [Lab](https://mage-os.org/labs/?project=module-pagebuilder-template-import-export)\
  ZIP import and export are available. Scheduled Dropbox sync is off.

### Search, content and feeds

- [`MageOS_Seo`](/docs/{{version}}/mage-os-module-seo)\
  2.2.1 · 0 jobs · 4 tables · [Lab](https://mage-os.org/labs/?project=module-seo)\
  Structured data and social tags are on. Save an Organization and create a
  Site Map entry for those outputs.
- [`MageOS_Aeo`](/docs/{{version}}/mage-os-module-aeo)\
  1.1.2 · 1 job · 0 tables · [Lab](https://mage-os.org/labs/?project=module-aeo)\
  The three AI feeds and crawler rules are off. Enable the outputs you want
  per store view.
- [`MageOS_Faq`](/docs/{{version}}/mage-os-module-faq)\
  1.1.0 · 0 jobs · 1 table · [Lab](https://mage-os.org/labs/?project=module-faq)\
  The FAQ Manager is available. Create entries and place their group in a
  widget or Page Builder.
- [`MageOS_ShoppingFeed`](/docs/{{version}}/mage-os-module-shopping-feed)\
  1.2.5 · 2 jobs · 7 tables · [Lab](https://mage-os.org/labs/?project=module-shopping-feed)\
  Scheduling is on. Create and configure a feed before expecting a file.

### Admin and operations

- [`MageOS_AdminActivityLog`](/docs/{{version}}/mage-os-module-admin-activity-log)\
  2.0.4 · 1 job · 4 tables · [Lab](https://mage-os.org/labs/?project=module-admin-activity-log)\
  Admin change and login logging is on. Check the retention settings.
- [`MageOS_ThemeAdminhtmlSwitcher`](/docs/{{version}}/mage-os-module-theme-adminhtml-switcher)\
  1.2.1 · 0 jobs · 0 tables · [Lab](https://mage-os.org/labs/?project=module-theme-adminhtml-switcher)\
  The M137 Admin theme is selected.
- [`MageOS_InventoryReservationsGrid`](/docs/{{version}}/mage-os-module-inventory-reservations-grid-and-extension-directory#content-mageosinventoryreservationsgrid)\
  1.0.5 · 0 jobs · 0 tables · [Lab](https://mage-os.org/labs/?project=module-inventory-reservations-grid)\
  The grid can clean balanced reservations. Mass deletion is off.
- [`MageOS_ExtensionDirectory`](/docs/{{version}}/mage-os-module-inventory-reservations-grid-and-extension-directory#content-mageosextensiondirectory)\
  1.1.0 · 0 jobs · 0 tables · [Lab](https://mage-os.org/labs/?project=directory)\
  Admins can browse and shortlist extensions. The directory leaves
  installation to the developer.

### AI and translation

- [`MageOS_AiBase`](/docs/{{version}}/mage-os-module-ai-base-and-automatic-translation#content-mageosaibase)\
  1.1.0 · 1 job · 2 tables · [Lab](https://mage-os.org/labs/?project=module-ai-base)\
  Usage tracking is on. Configure a provider before making AI requests.
- [`MageOS_AutomaticTranslation`](/docs/{{version}}/mage-os-module-ai-base-and-automatic-translation#content-mageosautomatictranslation)\
  2.4.3 · 2 jobs · 0 tables · [Lab](https://mage-os.org/labs/?project=module-automatic-translation)\
  Translation is off. Select an engine and configure its credentials
  separately from AI Base.

## Check a missing cron job

The 15 modules declare nine jobs. Running only the `default` group skips
all four Shopping Feed and Automatic Translation jobs. Look up the job
code in `cron_schedule` and check its group and schedule. Times are UTC.

### Default group

- `passkey_challenge_cleanup` runs every five minutes.
- `mageos_update_remote_templates_informations` runs at midnight.
- `mageos_aeo_regenerate_feeds` runs at 02:30.
- `admin_activity_clearlog` runs at 03:00.
- `mageos_ai_usage_roll_up` runs at 03:00 unless you change the schedule.

### Other groups

- `mageos_shopping_feed` runs `mageos_shopping_feed_schedule` at ten minutes
  past each hour and `mageos_shopping_feed_process` every minute.
- `translate_products` runs `mageos_translate_products` on the schedule you
  set in the Admin.
- `translate_select_attributes` runs `mageos_translate_select_attributes`.
  It needs its own schedule.

### Check the result

Use the [cron history](/docs/{{version}}/cron-jobs#content-check-what-ran)
to check whether a job ran. A successful run can still leave you with no
output. For example, Shopping Feed needs a configured feed, and AEO only
generates the documents you enable.

[RMA temporary upload cleanup](/docs/{{version}}/mage-os-module-rma#content-cron-jobs)
adds a daily job on the module's `main` branch. This change is unreleased.
RMA 2.6.2 in Mage-OS 4.2.0 has no scheduled job. The separate `rma:cleanup`
command cancels stale returns.

## Before disabling a module

Use the feature's configuration switch when you only need to hide it.
Disabling a module and running `setup:upgrade` can drop tables that no
enabled module declares. Back up the data first. For example, turning off
storefront returns keeps the return history, while disabling `MageOS_RMA`
and upgrading the schema can remove all 12 RMA tables.

Check the dependency chain with `composer why --locked`. Two modules
come in through other packages. Mago requires AI Base, and
the M137 Admin theme requires the Admin theme switcher.
