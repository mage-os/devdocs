---
description: adminactivity.xml reference for Mage-OS. Choose the Admin actions and models that MageOS_AdminActivityLog logs, and what a second file can change.
keywords: Mage-OS, adminactivity.xml, MageOS_AdminActivityLog, admin activity log, skip_fields, skip_edit_fields, action_alias
---

# adminactivity.xml

[TOC]

`etc/adminactivity.xml` belongs to [MageOS_AdminActivityLog](/docs/{{version}}/mage-os-module-admin-activity-log). It
lists the Admin controller actions whose model saves and deletes are logged, the models to watch, and the fields to
leave out of the log. The module's own file covers 30 areas such as products, orders and CMS pages. Another module adds
its own file to log its entities.

The module page has a tested example that logs a new entity, including the `ModelResolver` allowlist entry in `di.xml`
that the XML alone doesn't provide:
[Track another entity](/docs/{{version}}/mage-os-module-admin-activity-log#content-track-another-entity). This page
lists every element and what a second file can and can't change.

Everything on this page was run on Mage-OS 4.0.0 with MageOS_AdminActivityLog 2.0.4, the version that Mage-OS 4.1.0
and 4.2.0 also ship.

## Location and merging

- Path: `<module>/etc/adminactivity.xml`. Only the global `etc/` file is read.
- Schema: `urn:magento:module:MageOS_AdminActivityLog:etc/adminactivity.xsd`. In developer mode each file is
  validated on its own, so a file must be complete even if it only changes one value.
- The reader is a virtual type `AAConfigReader` (`Magento\Framework\Config\Reader\Filesystem`), and
  `MageOS\AdminActivityLog\Model\Config\Converter` turns the result into an array. It is cached in the `config` cache
  as `MageOS_admin_activity_cache`. Run `bin/magento cache:clean config` after a change.
- Files merge in module load order, and only `<module>` is merged by an ID (`name`). Every other repeated element has
  no ID, so a second file can add a new `<module>` and replace the single-value elements of an existing one, but it
  can't add to a list. See [What a second file can change](#content-what-a-second-file-can-change).
- Add `MageOS_AdminActivityLog` to the `<sequence>` of your [module.xml](/docs/{{version}}/module_xml), so the core
  file is the base and yours is merged into it.

## Elements

The root `<config>` has three children, in any order.

### actions

`<actions>` holds the labels of the action types that the **Action** column of the activity grid shows.

| Element | Attribute | Description |
|---------|-----------|-------------|
| `action` | `id` (required) | An action alias, for example `save`, `massDelete` or `reorder`. Used by `action_alias` below. |
| `action/label` | `translate="true"` | The label in the grid. Translated and sorted by label. |

The module's file defines 22 aliases: `view`, `save` (label "New"), `edit`, `delete`, `massDelete`, `massStatus`,
`massEdit`, `massSubscribe`, `massUnsubscribe`, `massAssignGroup`, `massDisable`, `massEnable`, `reorder`, `hold`,
`unhold`, `cancel`, `addComment`, `massCancel`, `massHold`, `massUnhold`, `assign` and `unassign`. An `action_alias`
that isn't in this list is still logged, and the grid shows the raw alias instead of a label.

### skip_edit_fields

`<skip_edit_fields>` lists field names (`<field>` children) that are never logged when an existing entity changes, for
any module. The module's file lists 31, such as `default_billing`, `url_key_create_redirect` and `rp_token`. They
apply to edits only, not to new or deleted entities.

### modules

`<modules>` holds one `<module>` per area. The `name` attribute (required) is the area's ID. It's stored with each
log entry, and the [MageOS_AdminActivityLog](/docs/{{version}}/mage-os-module-admin-activity-log) code checks a few of
the module's own IDs, such as `sales_order` and `system_configuration`, by name.

| Child | Description |
|-------|-------------|
| `label` | The text of the **Module** column, with `translate="true"`. |
| `models` | One `<class name="..."/>` per model class. A save or delete is logged only if the model is an instance of one of them. |
| `events` | One `<event>` per controller action, see below. |
| `config` | How the entries of this area are logged, see below. |

`<event>` attributes:

| Attribute | Description |
|-----------|-------------|
| `controller_action` (required) | The full action name of the Admin controller, lowercase with underscores, for example `catalog_product_save`. |
| `action_alias` (required) | The action type that is stored, one of the IDs under `<actions>`. |
| `post_dispatch` | The name of a method of `MageOS\AdminActivityLog\Model\Handler\PostDispatch`, called when the action runs. The only method is `productUpdate`, which the module uses for product mass actions (`catalog_product_massStatus` and `catalog_product_action_attribute_save`) because they don't save product models one by one. Any other name is ignored. |

`<config>` children. `configpath`, `editurl` and `itemfield` are required when `<config>` is present:

| Child | Attribute | Description |
|-------|-----------|-------------|
| `configpath` | `constant` | The name of a constant of `MageOS\AdminActivityLog\Model\Config\ActivityConfig`, such as `MODULE_PRODUCT`. Entries are logged only while the setting behind it is on. The module page lists the 18 names. |
| `editurl` | `url` | The Admin path that the log entry links to. Placeholders: `{{module}}` (route name), `{{controller}}`, `{{action}}`, `{{field}}` (always `id`) and `{{id}}` (model ID). |
| `itemfield` | `field` | The model field shown as the item name, for example `name` or `title`. |
| `skip_fields` | | `<field>` children: fields that are not logged for this area. For edits they are added to `<skip_edit_fields>`. |
| `trackfield` | `method` | Legacy: the name of a method that returns the skipped fields. Kept for older files; if `skip_fields` is set, it wins. No file of the module uses it. Use `skip_fields`. |

The products entry of the module's own file, shortened:

```xml
<module name="catalog_products">
    <label translate="true">Catalog Product</label>
    <models>
        <class name="Magento\Catalog\Model\Product"/>
    </models>
    <events>
        <event controller_action="catalog_product_save" action_alias="save"/>
        <event controller_action="catalog_product_massStatus" action_alias="massStatus"
               post_dispatch="productUpdate"/>
    </events>
    <config>
        <skip_fields>
            <field>form_key</field>
            <field>current_product_id</field>
        </skip_fields>
        <configpath constant="MODULE_PRODUCT"/>
        <editurl url="{{module}}/{{controller}}/edit/id/{{id}}"/>
        <itemfield field="name"/>
    </config>
</module>
```

## What a second file can change

These were tried with a test module loaded after `MageOS_AdminActivityLog`:

| Change in your file | Result |
|---------------------|--------|
| A new `<module name="...">` | Merged. This is how you log your own entities. |
| `label` or the `config` values `configpath`, `editurl` and `itemfield` of an existing module | Replaced. All three `config` values must be in your file, or developer mode reports `Element 'config': Missing child element(s)`. |
| A new `<action>` under `<actions>` | The Admin returns HTTP 500: `More than one node matching the query: /config/actions/action`. |
| A `<field>` under the global `<skip_edit_fields>` | HTTP 500: `More than one node matching the query: /config/skip_edit_fields/field`. |
| A new `<event>`, `<class>` or `<field>` in an existing module | HTTP 500: `More than one node matching the query: /config/modules/module[@name='catalog_products']/events/event`. |

Even the Admin sign-in page returned 500 once the `config` cache was cleaned. Removing the entry and cleaning the cache
again brought it back.

> **Warning**
> In Mage-OS 4.0.0 to 4.2.0, a second `adminactivity.xml` can only add new `<module>` entries and replace the `label`
> and `config` of existing ones; any other addition makes every Admin page return HTTP 500
> ([module-admin-activity-log#43](https://github.com/mage-os/module-admin-activity-log/issues/43)). Log your own
> entities with a new `<module>`.

If your module loads before `MageOS_AdminActivityLog`, your file is the base and the order of the failure flips: with a
new `<action>` in it, the module's 22 actions were merged into that one node and only the last, `unassign`, was left.
Every other alias then has no label. Add the sequence.

So in your own `<module>`, use one of the 22 existing aliases as `action_alias`, list your fields in its own
`<skip_fields>`, and to log another controller action of a core area, add a new `<module>` with its own `name`,
`models` and `events` instead of extending the existing one.

Example: rename the products area and show the SKU instead of the name as the item:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:module:MageOS_AdminActivityLog:etc/adminactivity.xsd">
    <modules>
        <module name="catalog_products">
            <label translate="true">Product</label>
            <config>
                <configpath constant="MODULE_PRODUCT"/>
                <editurl url="{{module}}/{{controller}}/edit/id/{{id}}"/>
                <itemfield field="sku"/>
            </config>
        </module>
    </modules>
</config>
```

After `bin/magento cache:clean config`, `MageOS\AdminActivityLog\Model\Config` returned the label "Product" and the
item field `sku` for `catalog_products`. Its events and its 19 skipped fields were unchanged.
