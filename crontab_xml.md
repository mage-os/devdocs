---
description: Reference for crontab.xml in Mage-OS. Declare cron jobs with instance, method, schedule or config_path, and assign them to a cron group.
keywords: Mage-OS, crontab.xml, cron jobs, cron schedule, config_path, cron group, cron:run, cron_schedule
---

# crontab.xml

[TOC]

`etc/crontab.xml` declares a module's cron jobs: which class and method to run, when, and in which cron
group. `bin/magento cron:run`, started every minute by the system crontab, reads the merged configuration
through `Magento\Cron\Model\Config\Reader\Xml`, writes upcoming runs to the `cron_schedule` table and executes
the runs that are due. The configuration is cached in the `config` cache, so run `bin/magento cache:flush`
after a change. Only files named `crontab.xml` are read; a file with any other name, such as
`cron_jobs.xml`, is ignored.

## Location and merging

- Path: `<module>/etc/crontab.xml`. There are no area-specific variants.
- Files are merged by group `id` and, inside a group, by job `name`. A module that loads after another one
  (`<sequence>` in [module.xml](/docs/{{version}}/module_xml)) can repeat its group and job with all required
  attributes to change the job; the configuration is usually the better way, see
  [Change or switch off a job of another module](#content-change-or-switch-off-a-job-of-another-module).
- Schema: `urn:magento:module:Magento_Cron:etc/crontab.xsd`.

## Example

`etc/crontab.xml` with one job in the core `default` group and one in the module's own `vendor_module`
group, which is declared in [cron_groups.xml](/docs/{{version}}/cron_groups_xml):

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_Cron:etc/crontab.xsd">
    <group id="default">
        <job name="vendor_module_cleanup_items" instance="Vendor\Module\Cron\CleanupItems" method="execute">
            <schedule>15 3 * * *</schedule>
        </job>
    </group>
    <group id="vendor_module">
        <job name="vendor_module_export_feed" instance="Vendor\Module\Cron\ExportFeed" method="execute">
            <schedule>0 * * * *</schedule>
            <config_path>vendor_module/feed/cron_expression</config_path>
        </job>
    </group>
</config>
```

The cleanup job runs daily at 03:15. The export job takes its expression from the configuration value
`vendor_module/feed/cron_expression` and falls back to `<schedule>` (hourly) while that value is empty.
Cron evaluates the expression in the timezone of the default store view. A
**Timezone** setting on the default website overrides the default scope
(**Stores > Configuration > General > General > Locale Options**).
`cron_schedule` stores times in UTC. With UTC at default scope and
`Europe/Berlin` on the default website, `15 3 * * *` matches 02:15 UTC in
January and 01:15 UTC in July.

The job class of the cleanup job. `ItemCleaner` stands for your own class:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Cron;

use Psr\Log\LoggerInterface;
use Vendor\Module\Model\ItemCleaner;

class CleanupItems
{
    public function __construct(
        private readonly ItemCleaner $itemCleaner,
        private readonly LoggerInterface $logger
    ) {
    }

    public function execute(): void
    {
        $deleted = $this->itemCleaner->deleteExpired();
        $this->logger->info(sprintf('Vendor_Module: deleted %d expired items', $deleted));
    }
}
```

The class is created with the object manager, so constructor injection works. The method receives the
`Magento\Cron\Model\Schedule` of the run as its only argument; declare the parameter only if you need it.
If the method throws, the run is marked `error` and the exception is logged; otherwise it's marked
`success`.

Jobs run in the `crontab` area, so configuration in `etc/crontab/di.xml` and `etc/crontab/events.xml` applies, on top
of the global files. There is no HTTP request, no session and no logged-in customer; read store-specific configuration
with an explicit store ID.

## Reference

### config

Root element. Contains one or more `<group>` elements.

### group

| Attribute | Required | Description |
|-----------|----------|-------------|
| `id` | yes | Cron group of the jobs: `default`, another core group (`index`, `consumers`) or a group declared in a `cron_groups.xml`. |

Contains one or more `<job>` elements. Job names must be unique within the group.

> **Warning**
> A group id that no `cron_groups.xml` declares has no "schedule ahead" time, so its jobs are never
> scheduled and never run, not even with `bin/magento cron:run --group=<id>`.

### job

| Attribute | Required | Description |
|-----------|----------|-------------|
| `name` | yes | Job code, stored in `cron_schedule.job_code`. Prefix it with your module name. |
| `instance` | yes | Class to run. |
| `method` | yes | Public method to call, usually `execute`. |

Child elements, both optional, in this order:

| Element | Description |
|---------|-------------|
| `<schedule>` | Cron expression with five space-separated fields: minute, hour, day of month, month, day of week. For example `*/5 * * * *`. |
| `<config_path>` | Configuration path whose value is the cron expression, for example a field of your `system.xml`. When the value is set, it wins over `<schedule>`. |

A job without an expression (no `<schedule>` and an empty `config_path` value) is not scheduled, and its
pending runs are removed at the group's next history cleanup. This is how a configurable job is switched off.

## Run and check cron jobs

```bash
bin/magento cron:install
bin/magento cron:run
bin/magento cron:run --group=vendor_module
```

`cron:install` adds a `* * * * *` entry for `bin/magento cron:run` to the crontab of the current system user,
and `cron:remove` removes it. `cron:run` processes all groups once; `--group` limits it to one group and
`--exclude-group` skips a group. A group with `use_separate_process` runs in a background process, so
`cron:run` can return before its jobs have run. If `app/etc/env.php` contains `'cron' => ['enabled' => 0]`,
`cron:run` prints "Cron is disabled. Jobs were not run." and runs nothing.

Every run is a row in `cron_schedule` with the status `pending`, `running`, `success`, `missed` or `error`,
plus the error message in `messages`. Cron also logs to `var/log/cron.log`.

To run one job right away, use the n98-magerun2 that Mage-OS installs:
`vendor/bin/n98-magerun2 sys:cron:run vendor_module_cleanup_items`.
[Cron jobs](/docs/{{version}}/cron-jobs#content-check-what-ran) has a query for the history of a job and explains the
statuses, including what happens when the previous run of a job still holds its lock and when runs are missed after
downtime.

## Change or switch off a job of another module

There is no `disabled` attribute. Cron merges the `crontab.xml` files with the configuration values under
`crontab/<group>/jobs/<job code>/schedule/cron_expr` of the default scope, and such a value replaces the job's
`<schedule>`. An empty value leaves the job without an expression, so it's no longer scheduled. Everything in this
section was run on Mage-OS 4.0.0 with the `newsletter_send_all` job of `Magento_Newsletter` (`*/5 * * * *`); Mage-OS
4.1.0 and 4.2.0 don't change the cron code.

**Configuration (recommended).** Set the value in your module's `etc/config.xml`, and add the module that declares
the job to your `<sequence>`. This file runs the job every 15 minutes; `<cron_expr/>` would switch it off:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_Store:etc/config.xsd">
    <default>
        <crontab>
            <default>
                <jobs>
                    <newsletter_send_all>
                        <schedule>
                            <cron_expr>*/15 * * * *</cron_expr>
                        </schedule>
                    </newsletter_send_all>
                </jobs>
            </default>
        </crontab>
    </default>
</config>
```

To change a job on one environment only, for example to switch it off on staging, put the same path under `system`
in `app/etc/env.php` or `app/etc/config.php`; these values win over `config.xml` and the database, see
[Which value wins](/docs/{{version}}/basic-configuration#content-which-value-wins). n98-magerun2 writes it for you:

```bash
vendor/bin/n98-magerun2 config:env:set system.default.crontab.default.jobs.newsletter_send_all.schedule.cron_expr ""
```

`bin/magento config:set` doesn't accept the path, because no `system.xml` declares it:
`The "crontab/default/jobs/newsletter_send_all/schedule/cron_expr" path doesn't exist. Verify and try again.`

If the job has a `config_path`, a value at that path wins over `<schedule>` and over this override. Change the value
at the `config_path` instead, usually a setting in the Admin.

**Repeat the job in your crontab.xml.** Declare the same group and job name with the original `instance` and `method`
and your own `<schedule>`. This changes the expression, but can't switch the job off: `<schedule>` must have five
fields. `etc/crontab.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_Cron:etc/crontab.xsd">
    <group id="default">
        <job name="newsletter_send_all" instance="Magento\Newsletter\Model\Observer" method="scheduledSend">
            <schedule>*/20 * * * *</schedule>
        </job>
    </group>
</config>
```

**A plugin, as the last resort.** An after plugin on `Magento\Cron\Model\ConfigInterface::getJobs()` removes the job
from the merged configuration. Declare it for `Magento\Cron\Model\ConfigInterface` in `etc/di.xml`.
`Plugin/DisableCronJobPlugin.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Plugin;

use Magento\Cron\Model\ConfigInterface;

class DisableCronJobPlugin
{
    /**
     * @param array<string, array<string, array<string, mixed>>> $jobs
     * @return array<string, array<string, array<string, mixed>>>
     */
    public function afterGetJobs(ConfigInterface $subject, array $jobs): array
    {
        unset($jobs['default']['newsletter_send_all']);

        return $jobs;
    }
}
```

Unlike an empty expression, this leaves the job's pending rows in `cron_schedule`: the cleanup only looks at jobs that
are configured. They no longer run; delete them with
`DELETE FROM cron_schedule WHERE job_code = 'newsletter_send_all' AND status = 'pending'`.

Check the result after a cache clean. `vendor/bin/n98-magerun2 sys:cron:list` shows the expression that applies, also
for jobs with a `config_path`, and the next `cron:run` schedules the job with it:

```bash
bin/magento cache:clean config
vendor/bin/n98-magerun2 sys:cron:list | grep newsletter_send_all
bin/magento cron:run --group=default
```

```text
| newsletter_send_all                                        | default                     | */15 | *    | * | * | *  |
```

```sql
SELECT job_code, status, scheduled_at FROM cron_schedule WHERE job_code = 'newsletter_send_all';
```

```text
job_code             status   scheduled_at
newsletter_send_all  pending  2026-12-10 14:30:00
newsletter_send_all  pending  2026-12-10 14:45:00
```

With an empty value, `sys:cron:list` shows `-` in every column, no new runs are scheduled, and the group's next history
cleanup (`history_cleanup_every`, 10 minutes for `default`) deletes the pending ones and logs
`<n> cron jobs were cleaned` to `var/log/cron.log`.

## Let the Admin set the schedule

Give the job a `<config_path>`, as the export job in the [example](#content-example) does, and declare a field with that
path in `etc/adminhtml/system.xml`. Show the field only in the default scope: cron schedules a job once for the whole
installation. `etc/adminhtml/system.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_Config:etc/system_file.xsd">
    <system>
        <section id="vendor_module" translate="label" type="text" sortOrder="500" showInDefault="1">
            <label>Feed Export</label>
            <tab>service</tab>
            <resource>Vendor_Module::config</resource>
            <group id="feed" translate="label" type="text" sortOrder="10" showInDefault="1">
                <label>Schedule</label>
                <field id="cron_expression" translate="label comment" type="text" sortOrder="10" showInDefault="1">
                    <label>Export Schedule</label>
                    <comment>Cron expression, for example */30 * * * *. Leave empty to export every hour.</comment>
                    <backend_model>Vendor\Module\Model\Config\Backend\CronExpression</backend_model>
                </field>
            </group>
        </section>
    </system>
</config>
```

Validate the value. An invalid expression doesn't only break this job: whenever `cron:run` generates the schedule of
the group (every `schedule_generate_every` minutes, and after a cache flush), it stops with
`Invalid cron expression: every hour` before it runs any job of the group, and the jobs declared after this one in the
group are never scheduled ([mageos-magento2#530](https://github.com/mage-os/mageos-magento2/issues/530)). Core has no
backend model for a cron expression field. The example below uses
`Magento\Cron\Model\Schedule` to check each entry in a comma-separated list. The
matcher stops at the first match, so testing `0,*/x` as a single field against
minute zero would hide the invalid step. Put the class in
`Model/Config/Backend/CronExpression.php`.

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model\Config\Backend;

use Magento\Cron\Model\ScheduleFactory;
use Magento\Framework\App\Cache\TypeListInterface;
use Magento\Framework\App\Config\ScopeConfigInterface;
use Magento\Framework\App\Config\Value;
use Magento\Framework\Data\Collection\AbstractDb;
use Magento\Framework\Exception\CronException;
use Magento\Framework\Exception\LocalizedException;
use Magento\Framework\Model\Context;
use Magento\Framework\Model\ResourceModel\AbstractResource;
use Magento\Framework\Registry;

class CronExpression extends Value
{
    public function __construct(
        Context $context,
        Registry $registry,
        ScopeConfigInterface $config,
        TypeListInterface $cacheTypeList,
        private readonly ScheduleFactory $scheduleFactory,
        ?AbstractResource $resource = null,
        ?AbstractDb $resourceCollection = null,
        array $data = []
    ) {
        parent::__construct($context, $registry, $config, $cacheTypeList, $resource, $resourceCollection, $data);
    }

    public function beforeSave()
    {
        $expression = trim((string) $this->getValue());
        $parts = preg_split('/\s+/', $expression, -1, PREG_SPLIT_NO_EMPTY);
        if ($expression !== '') {
            try {
                if (count($parts) !== 5) {
                    throw new CronException(__('Expected five fields.'));
                }
                $schedule = $this->scheduleFactory->create();
                foreach ($parts as $part) {
                    foreach (explode(',', $part) as $entry) {
                        $schedule->matchCronExpression($entry, 0);
                    }
                }
            } catch (CronException $e) {
                throw new LocalizedException(
                    __('"%1" is not a valid cron expression: %2', $expression, $e->getMessage())
                );
            }
        }
        $this->setValue($expression);

        return parent::beforeSave();
    }
}
```

Both `*/x * * * *` and `0,*/x * * * *` raise a validation error before the value
is saved. `bin/magento config:set` runs the same check. The example checks
syntax only, so `61 * * * *` passes and never matches. Saving `*/30 * * * *`
stores it in `core_config_data`, and the job follows it from the next
`cron:run`.

```text
path                                scope    scope_id  value
vendor_module/feed/cron_expression  default  0         */30 * * * *

job_code                   status   scheduled_at
vendor_module_export_feed  pending  2026-12-10 14:30:00
vendor_module_export_feed  pending  2026-12-10 15:00:00
```

> **Warning**
> In Mage-OS 4.0.0 to 4.2.0, the fields **Reconciliation sweep schedule (cron expression)** and **Oversold stock
> sweep schedule (cron expression)** under **Stores > Configuration > Catalog > Inventory > Source-Level Reservations**
> accept any text ([mageos-inventory#27](https://github.com/mage-os/mageos-inventory/issues/27)). Their jobs are in the
> `default` group and are scheduled even with both sweeps switched off. A mistyped value stops every schedule
> generation of that group before any job runs, and the `default` jobs that come after the two sweep jobs, such as
> `bulk_cleanup`, `sitemap_generate` and `catalog_product_alert`, are never scheduled. Enter five space-separated
> fields, such as the default `0 * * * *`.

## Related pages

- [cron_groups.xml](/docs/{{version}}/cron_groups_xml)
- [Cron jobs](/docs/{{version}}/cron-jobs)
- [system.xml](/docs/{{version}}/system_xml)
- [CLI commands](/docs/{{version}}/cli-commands)
