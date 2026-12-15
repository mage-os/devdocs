---
description: Schedule tasks in Mage-OS. Install the system crontab, declare jobs in crontab.xml, add a cron group and check the cron_schedule table.
keywords: Mage-OS, cron, cron jobs, crontab.xml, cron_groups.xml, cron:run, cron:install, cron_schedule
---

# Cron jobs

[TOC]

Mage-OS runs its scheduled tasks through a single system cron entry. Every minute, `bin/magento cron:run`
plans the upcoming runs of all jobs in the `cron_schedule` table and executes the runs that are due. Core
depends on it for indexing, sending emails, cleaning caches and sessions, running message queue consumers (see
[Cron and consumers](/docs/{{version}}/message-queues#content-cron-and-consumers)) and more, so every installation needs
a working cron.

## Install the system crontab

Run this once per installation, as the system user that owns the Mage-OS files (not as root):

```bash
bin/magento cron:install
```

The command adds a block to that user's crontab. It runs `bin/magento cron:run` every minute with the PHP binary
that ran `cron:install` and appends the output to `var/log/magento.cron.log`:

```text
#~ MAGENTO START <hash of the installation path>
* * * * * /usr/bin/php /var/www/html/bin/magento cron:run >> /var/www/html/var/log/magento.cron.log 2>&1
#~ MAGENTO END <hash of the installation path>
```

The log usually stays empty: `cron:run` prints its "Ran jobs by schedule." message only in a terminal, so only
errors end up there.

If the block already exists, `cron:install` stops with "Crontab has already been generated and saved"; add
`--force` to write it again. `bin/magento cron:remove` removes the block.

To switch cron off for an installation, for example on a copy of the production database, set
`'cron' => ['enabled' => 0]` in `app/etc/env.php`. `cron:run` then prints "Cron is disabled. Jobs were not run."

## Create a cron job

A job needs a class and an entry in `etc/crontab.xml`. The `instance` attribute must name the class exactly,
including its namespace:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_Cron:etc/crontab.xsd">
    <group id="default">
        <job name="vendor_module_cleanup_items" instance="Vendor\Module\Cron\CleanupItems" method="execute">
            <schedule>15 3 * * *</schedule>
        </job>
    </group>
</config>
```

`Cron/CleanupItems.php`:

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

`ItemCleaner` stands for your own class that does the work.

Jobs run in the `crontab` area, so `etc/crontab/di.xml` and `etc/crontab/events.xml` apply to them. No store view is
emulated: a job that renders storefront templates or needs the locale and design of a store view wraps that work in
`Magento\Store\Model\App\Emulation::startEnvironmentEmulation()` and `stopEnvironmentEmulation()`.

| Part | Description |
|------|-------------|
| `group id` | The cron group. Use `default` unless the job needs its own group (see below). |
| `job name` | Job code, unique across all modules. Start it with your module name. It is stored in `cron_schedule.job_code`. |
| `instance`, `method` | The class and its public method. The object manager creates the class, so constructor injection works. The method receives the `Magento\Cron\Model\Schedule` of the run as its only argument; declare the parameter only if you need it. Its return value is ignored. |
| `<schedule>` | A cron expression with five fields: minute, hour, day of month, month, day of week. `15 3 * * *` runs daily at 03:15 in the timezone of the default store view: **Timezone** (`general/locale/timezone`) of the default website, or of the default scope when the website doesn't set one. |
| `<config_path>` | Optional. A configuration path whose value is the cron expression, for example a field in your [system.xml](/docs/{{version}}/system_xml). When the value is set, it wins over `<schedule>`; when neither gives an expression, the job doesn't run. |

Run `bin/magento cache:flush` after you add or change a job. `cron:run` only adds new runs to `cron_schedule`
every 15 minutes in the `default` group and remembers the last time in the cache, so the flush also makes the
next `cron:run` schedule the new job.

A job that throws an exception is marked `error` and the message is saved with the run. If you catch an
exception and only log it, the run counts as `success`.

## Use your own cron group

Jobs of one group run one after the other. Put long-running jobs, such as feed exports or imports, into a group
of their own, so they don't delay the jobs in `default`. A new group must be declared in
`etc/cron_groups.xml`, or its jobs are never scheduled and never run:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_Cron:etc/cron_groups.xsd">
    <group id="vendor_module">
        <schedule_generate_every>15</schedule_generate_every>
        <schedule_ahead_for>20</schedule_ahead_for>
        <schedule_lifetime>15</schedule_lifetime>
        <history_cleanup_every>10</history_cleanup_every>
        <history_success_lifetime>60</history_success_lifetime>
        <history_failure_lifetime>4320</history_failure_lifetime>
        <use_separate_process>1</use_separate_process>
    </group>
</config>
```

Set all seven values: an option you leave out counts as `0`, and with `schedule_ahead_for` at `0` the group
never gets any runs. The example copies the values of the core `default` group, except `use_separate_process`.
With `use_separate_process` at `1`, `cron:run` starts the group in its own background process and writes that
process's output to `var/log/magento.cron.<group>.log`. The
[cron_groups.xml reference](/docs/{{version}}/cron_groups_xml) explains every option.

The values in `cron_groups.xml` are only defaults of the configuration paths `system/cron/<group>/<option>`.
**Stores > Configuration > Advanced > System > Cron (Scheduled Tasks)** shows the options of every group, and a value
saved there wins.

Then assign jobs to the group in `etc/crontab.xml`. One file can hold several `<group>` elements:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_Cron:etc/crontab.xsd">
    <group id="vendor_module">
        <job name="vendor_module_export_feed" instance="Vendor\Module\Cron\ExportFeed" method="execute">
            <schedule>0 * * * *</schedule>
        </job>
    </group>
</config>
```

To change the schedule of a core or third-party job, declare it again in your `etc/crontab.xml`: the same group, the
same `name`, `instance` and `method`, and your `<schedule>`. The files are merged by job name, so add the original
module to `<sequence>` in your `etc/module.xml` to be read after it.

## Run cron manually

```bash
# Everything that is due
bin/magento cron:run

# Only one group, or everything except one group
bin/magento cron:run --group=vendor_module
bin/magento cron:run --exclude-group=index
```

`cron:run` only runs jobs whose scheduled time has come. For a group with `use_separate_process` set to `1`, it
returns right away, also with `--group`, and the jobs run in the background. During development, call
`cron:run` a few times, a minute apart, or let the system crontab do it.

`bin/magento` has no command that runs a single job right away. n98-magerun2 has one. Mage-OS installs it as
`vendor/bin/n98-magerun2` (package `n98/magerun2-dist`, a dependency of `mage-os/product-community-edition`, so it's
there with `composer install --no-dev` too). It runs the job at once and records the run in `cron_schedule`:

```bash
vendor/bin/n98-magerun2 sys:cron:run vendor_module_cleanup_items
```

## Check what ran

There is no `cron:status` command. Every planned and executed run is a row in the `cron_schedule` table:

```sql
SELECT job_code, status, scheduled_at, executed_at, finished_at, messages
FROM cron_schedule
WHERE job_code = 'vendor_module_cleanup_items'
ORDER BY scheduled_at DESC
LIMIT 20;
```

| Status | Meaning |
|--------|---------|
| `pending` | Planned, not started yet. |
| `running` | Started and not finished. If the process died, the next run of the same job sets this row to `error`. |
| `success` | Finished without an exception. |
| `missed` | Not started within the group's `schedule_lifetime` after its scheduled time, so it was skipped. `messages` contains "Cron Job ... is missed at ...". |
| `error` | The job threw an exception. `messages` contains the message. |

```text diagram=cron-window
10:00   Due, but the previous run holds the lock  →  pending
        Next attempt with the lock free, given a 15-minute window
        ├─ 10:08   8 minutes late   →  running
        └─ 10:16  16 minutes late   →  missed
```

A run doesn't start while the previous run of the same job still holds its lock: it stays `pending`, and
`var/log/cron.log` gets the warning "Could not acquire lock for cron job: ...". Old rows are deleted after the
group's history lifetimes. Cron also logs to `var/log/cron.log`: when each job starts, when it finishes and the
exceptions it throws. The output of the crontab entry itself goes to `var/log/magento.cron.log`.

If nothing appears in `cron_schedule` at all, check `crontab -l` as the file owner and the cron setting in
`app/etc/env.php`. If only your job is missing, check its group, flush the cache and check `var/log/cron.log`.

## Stop scheduling one job

Find its group and job name in `etc/crontab.xml`. If it has a `config_path`, start with the setting at that
path. For a fixed schedule, override `crontab/<group>/jobs/<job-name>/schedule/cron_expr` with an empty value
at default scope. There is no `disabled` attribute. See
[Change or switch off a job](/docs/{{version}}/crontab_xml#content-change-or-switch-off-a-job-of-another-module)
for both approaches.

Flush the configuration cache and let the scheduler run. Use the query above with the job's code to check
for new rows. A schedule change doesn't stop a process already running. Don't use a manual run of the job
to check whether cron still schedules it.

## Run cron on several servers

Use one scheduler for a shared database. Install the system crontab on one node or use a scheduler that starts
one instance of each command. When moving the role, stop new starts on the old node, let active jobs finish,
then check `cron_schedule` on the new node.

Mage-OS locks a group during schedule generation and cleanup. It takes a separate lock for the group and job
code before running a job and checks that the row is still pending. If more than one node can run cron, check
`lock/provider` in `app/etc/env.php`. A database lock requires the nodes to use the same lock namespace and
database server. Local file locks on different hosts can't coordinate them. Keep jobs safe to retry even with
a shared lock.

## Test a job

Call `CleanupItems::execute()` twice against the same fixture in an integration test. Check that the first
run removes only the intended rows and that the second leaves the remaining rows unchanged. See
[Test cron jobs and queue consumers](/docs/{{version}}/integration-testing#content-test-cron-jobs-and-queue-consumers).
This tests the work itself. Also check the group, schedule and final status with `cron:run` and `cron_schedule`.

## Best practices

- Keep each run short and safe to repeat. Process large amounts of data in batches, or publish messages to a
  queue from the job and do the work in a consumer, see [Message queues](/docs/{{version}}/message-queues).
- Let exceptions that mean "this run failed" reach cron, so the run is marked `error`.
- Validate a cron expression that the Admin can change: one invalid expression stops every job of its group. See
  [Let the Admin set the schedule](/docs/{{version}}/crontab_xml#content-let-the-admin-set-the-schedule).
- Monitor the last successful run of each critical job. A working system crontab can still leave one job failing.

## Related pages

- [cron_groups.xml](/docs/{{version}}/cron_groups_xml)
- [system.xml](/docs/{{version}}/system_xml)
- [Indexers](/docs/{{version}}/indexers)
- [CLI commands](/docs/{{version}}/cli-commands)
- [crontab.xml](/docs/{{version}}/crontab_xml)
- [Integration testing](/docs/{{version}}/integration-testing): run a cron job in a test
