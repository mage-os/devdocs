---
description: Reference for cron_groups.xml in Mage-OS. What each cron group option does, the core group values, and how to declare your own group.
keywords: Mage-OS, cron_groups.xml, cron group, schedule_ahead_for, schedule_lifetime, use_separate_process, cron history
---

# cron_groups.xml

[TOC]

`etc/cron_groups.xml` declares cron groups and the scheduler settings of each group: how often and how far
ahead runs are planned, when a run counts as missed, how long history is kept, and whether the group runs in
its own process. Jobs are assigned to a group in [crontab.xml](/docs/{{version}}/crontab_xml), not here. The
files are read by `Magento\Cron\Model\Groups\Config\Reader\Xml`. Their values become the defaults of the
configuration paths `system/cron/<group id>/<option>`, which can be changed per installation under
**Stores > Configuration > Advanced > System > Cron (Scheduled Tasks)**. Run `bin/magento cache:flush` after a
change.

## Location and merging

- Path: `<module>/etc/cron_groups.xml`. There are no area-specific variants.
- Files are merged by group `id`. A module that declares `<group id="default">` changes the settings of every
  job in the core `default` group, so declare a group id of your own instead.
- Schema: `urn:magento:module:Magento_Cron:etc/cron_groups.xsd`.

## Example

`etc/cron_groups.xml` of a module whose feed export should not wait for, or block, the `default` group:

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

Jobs join the group with `<group id="vendor_module">` in `crontab.xml`. A group that a `crontab.xml` uses but no
`cron_groups.xml` declares has no settings, so its jobs are never scheduled; see
[crontab.xml](/docs/{{version}}/crontab_xml#content-group).

After `bin/magento cache:flush`, **Stores > Configuration > Advanced > System > Cron (Scheduled Tasks)** shows a block
for the group. `bin/magento cron:run --group=vendor_module` then adds `pending` rows for the group's jobs to
`cron_schedule`, and runs them once they're due. [Check what ran](/docs/{{version}}/cron-jobs#content-check-what-ran)
has the query.

`bin/magento cron:install` adds one crontab entry that runs `cron:run` for all groups every minute. A group with
`use_separate_process` set to `1` gets its own background process from that entry.

## Reference

### config

Root element. Contains one or more `<group>` elements with unique ids.

### group

| Attribute | Required | Description |
|-----------|----------|-------------|
| `id` | yes | Group id. Lowercase letters, digits and underscores only (`[a-z0-9_]+`). |

The child elements are optional in the XSD but must appear in this order. All times are in minutes.

> **Warning**
> Set all seven options. An option you leave out has no default and counts as `0`, and with `schedule_ahead_for` at
> `0` no job of the group is ever scheduled.

| Element | Description |
|---------|-------------|
| `schedule_generate_every` | How often `cron:run` adds `pending` runs of the group's jobs to `cron_schedule`. Accepts an optional `tooltip` attribute, shown next to the field in the Admin. |
| `schedule_ahead_for` | How far into the future runs are generated. |
| `schedule_lifetime` | A pending run that hasn't started within this time after its scheduled time is marked `missed` and skipped. |
| `history_cleanup_every` | How often old rows of the group are deleted from `cron_schedule`. The cleanup also marks runs that have been `running` for more than a day as `error`. |
| `history_success_lifetime` | How long `success` rows are kept. |
| `history_failure_lifetime` | How long `error` and `missed` rows are kept. Leftover `pending` rows are deleted after the longer of the two lifetimes. |
| `use_separate_process` | `1`: `cron:run` starts `bin/magento cron:run --group=<id>` as a background process for this group, so a slow group doesn't delay the others. That happens also when you run `cron:run --group=<id>` yourself: the command returns before the jobs have run. `0`: the jobs run in the main `cron:run` process. |

### Core groups

The groups declared by core modules in Mage-OS 4.1.0:

| Option | `default` (Magento_Cron) | `index` (Magento_Indexer) | `consumers` (Magento_MessageQueue) |
|--------|--------------------------|---------------------------|------------------------------------|
| `schedule_generate_every` | 15 | 1 | 15 |
| `schedule_ahead_for` | 20 | 4 | 20 |
| `schedule_lifetime` | 15 | 2 | 15 |
| `history_cleanup_every` | 10 | 10 | 10 |
| `history_success_lifetime` | 60 | 60 | 60 |
| `history_failure_lifetime` | 4320 | 4320 | 600 |
| `use_separate_process` | 0 | 1 | 1 |

Modules bundled with Mage-OS 4.1.0 declare more groups: `translate_products` and
`translate_select_attributes` (`MageOS_AutomaticTranslation`) and `mageos_shopping_feed`
(`MageOS_ShoppingFeed`) use the values of `index` with a `history_failure_lifetime` of 600; `mago` and
`mago_docs` use 15, 20, 20, 60, 60, 600 and 0. They belong to `MagoAssistant_Mago` from the third-party package
`mago-assistant/magento2-mago`, an AI assistant for the Admin that Mage-OS bundles; see
[Mago AI assistant](/docs/{{version}}/mago-ai-assistant).

## Change the settings of an existing group

Don't redeclare a core group in your module. To change its settings for one installation, open
**Stores > Configuration > Advanced > System > Cron (Scheduled Tasks)**: every group has its own block,
"Cron configuration options for group:<id>". The values are saved under `system/cron/<id>/<option>` and
override the XML.

## Related pages

- [crontab.xml](/docs/{{version}}/crontab_xml)
- [Cron jobs](/docs/{{version}}/cron-jobs)
- [CLI commands](/docs/{{version}}/cli-commands)
