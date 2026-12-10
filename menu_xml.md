---
description: menu.xml reference for Mage-OS. Add, update and remove Admin menu items, link them to an ACL resource and build the hierarchy with parent.
keywords: Mage-OS, menu.xml, Admin menu, add, update, remove, ACL resource, parent, sortOrder, dependsOnConfig
---

# menu.xml

[TOC]

`menu.xml` adds items to the Admin menu, changes existing items or removes them. `Magento\Backend\Model\Menu\Config`
reads the files of all enabled modules, builds the menu and caches it in the
`config` cache. The rendered menu is cached in the `block_html` cache, so run
`bin/magento cache:clean config block_html` after a change. Every item needs an ACL resource from
[acl.xml](/docs/{{version}}/acl_xml): an admin user only sees the items that their role allows.

## Location and merging

- Path: `<module>/etc/adminhtml/menu.xml`. Only modules can contain it, not themes.
- The files are not merged element by element. Mage-OS collects every `add`, `update` and
  `remove` instruction of all modules and applies them to the item with the same `id`. An
  `update` overrides the attributes of an `add`, whatever the module order, and
  `remove` hides the item and its children. Two `add` instructions with the same `id` throw an exception.
- The hierarchy comes only from the `parent` attribute. `add` elements can't be nested.
- Schema: `urn:magento:module:Magento_Backend:etc/menu.xsd`.

## Example

A module adds an "FAQ" section with a "Questions" link to the Content menu. `etc/adminhtml/menu.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_Backend:etc/menu.xsd">
    <menu>
        <add id="Vendor_Module::faq" title="FAQ" translate="title" module="Vendor_Module"
             sortOrder="60" parent="Magento_Backend::content" resource="Vendor_Module::faq"/>
        <add id="Vendor_Module::faq_questions" title="Questions" translate="title" module="Vendor_Module"
             sortOrder="10" parent="Vendor_Module::faq" action="vendor_faq/question/index"
             resource="Vendor_Module::faq_questions"/>
    </menu>
</config>
```

- `Vendor_Module::faq` has no `action`, so it's a heading in the Content flyout; `Vendor_Module::faq_questions` is the
  link below it.
- `action="vendor_faq/question/index"` is an Admin route: `vendor_faq` is the route `id` from `etc/adminhtml/routes.xml`
  (see [routes.xml](/docs/{{version}}/routes_xml)), followed by controller and action. The link uses the route's
  `frontName`.
- The controller should declare `public const ADMIN_RESOURCE = 'Vendor_Module::faq_questions';` and call
  `$resultPage->setActiveMenu('Vendor_Module::faq_questions')`, so that Content is highlighted in the menu bar and the
  page title shows the menu path ("Questions / FAQ / Content"). The
  [routes.xml](/docs/{{version}}/routes_xml#content-example) example has that controller.

The two ACL resources go into `etc/acl.xml`, below the resources of their parent menu items:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Acl/etc/acl.xsd">
    <acl>
        <resources>
            <resource id="Magento_Backend::admin">
                <resource id="Magento_Backend::content">
                    <resource id="Vendor_Module::faq" title="FAQ" translate="title" sortOrder="60">
                        <resource id="Vendor_Module::faq_questions" title="Questions" translate="title" sortOrder="10"/>
                    </resource>
                </resource>
            </resource>
        </resources>
    </acl>
</config>
```

## Reference

### config and menu

`config` is the root element and contains exactly one `menu` element. `menu` contains any number of `add`,
`update` and `remove` elements in any order.

### add

Creates a menu item.

| Attribute | Required | Description |
|-----------|----------|-------------|
| `id` | yes | Unique item id, by convention `Vendor_Module::name`. Allowed characters: `[A-Za-z0-9/_:]`, at least 3. |
| `title` | yes | Label, 3 to 50 characters. |
| `module` | yes | Module that owns the item. The item is hidden when the output of this module is disabled (`advanced/modules_disable_output/<Module>` set to `1`). |
| `resource` | yes | ACL resource, for example `Vendor_Module::faq_questions`. The item is shown only if the admin user's role allows it. |
| `parent` | no | `id` of the parent item. Without `parent`, the item is a top-level entry of the left menu bar. |
| `action` | no | Admin route path `<route id>/<controller>/<action>`; allowed characters `[a-zA-Z0-9/_-]`. Items without `action` only group their children. It can't hold query parameters or an external URL: for those, point the item at a controller of your own that redirects. |
| `sortOrder` | no | Integer position among the siblings. |
| `dependsOnModule` | no | Module name. The item is shown only if this module is enabled. |
| `dependsOnConfig` | no | Config path, for example `vendor_faq/general/enabled`. The item is shown only if this flag is set. The flag is read when the menu is rendered, and the rendered menu is cached, so a changed setting shows after `bin/magento cache:clean config block_html`. |
| `toolTip` | no | Tooltip text, 3 to 50 characters. |
| `target` | no | `target` of the link, for example `_blank`. |
| `translate` | no | Attributes to translate, normally `title`. |

### update

Changes attributes of an item that another `add` creates. Takes the same attributes as `add`; only
`id` is required. Use it to rename an item, change its `sortOrder` or `resource`, or move it under another `parent`.

### remove

Removes an item and all its children.

| Attribute | Required | Description |
|-----------|----------|-------------|
| `id` | yes | `id` of the item to remove. |

## Change or remove core items

Find the `id` of an item in the `etc/adminhtml/menu.xml` of the module that adds it, for example by its title:

```bash
grep -rn 'title="Cache Management"' vendor/mage-os/*/etc/adminhtml/menu.xml
```

The top-level items of Mage-OS 4.1, with their `sortOrder`:

| Item | `id` | `sortOrder` |
|------|------|-------------|
| Dashboard | `Magento_Backend::dashboard` | 10 |
| Sales | `Magento_Sales::sales` | 15 |
| Catalog | `Magento_Catalog::catalog` | 20 |
| Customers | `Magento_Customer::customer` | 30 |
| Marketing | `Magento_Backend::marketing` | 40 |
| Content | `Magento_Backend::content` | 50 |
| Reports | `Magento_Reports::report` | 60 |
| Stores | `Magento_Backend::stores` | 70 |
| System | `Magento_Backend::system` | 80 |

A new top-level item with `sortOrder="75"` appears between Stores and System. To check a change, clean the caches and
reload the Admin as a user whose role allows the item's resource.

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_Backend:etc/menu.xsd">
    <menu>
        <update id="Magento_Backend::system_cache" title="Caches" sortOrder="5"/>
        <remove id="Magento_Backend::system_design_schedule"/>
    </menu>
</config>
```

Removing a menu item doesn't block its page: the URL still works for users whose role allows the controller's ACL
resource. Restrict the role in System > Permissions > User Roles instead.

## Top-level items

This section was checked on Mage-OS 4.0.0 in both Admin themes: M137, the default, and Magento/backend. The later M137
releases don't change the menu styles.

### Icon

A new top-level item appears in the menu bar with a generic icon. `Magento\Backend\Block\Menu` gives each item the
CSS class `item-<name>`, where `<name>` is the part of the `id` after `::`, lowercase, with `-` instead of `_`:
`Vendor_Module::feed` gets `item-feed`, next to `level-0`. The vendor and module aren't part of the class, so an item
`Vendor_Module::catalog` would get the icon and styles of Catalog; give the item a name of its own.

The icon is a glyph of the Admin icon font, set as `content` of the link's `:before`. Put the rule into the module's
`view/adminhtml/web/css/source/_module.less`, which the Admin theme compiles into its `styles.css`. That file is
imported before the theme's menu styles, so the selector needs `.level-0` to win over the default icon of
`.admin__menu .level-0 > a:before`:

```less
.admin__menu {
    .level-0.item-feed {
        > a {
            &:before {
                content: @icon-export__content;
            }
        }
    }
}
```

The `@icon-*__content` variables are listed in
`vendor/mage-os/theme-adminhtml-backend/web/css/source/variables/_icons.less`. In developer mode, delete the compiled
Admin files and reload the page without the browser cache, because the URL of `styles.css` doesn't change:

```bash
rm -rf pub/static/adminhtml var/view_preprocessed/*
```

In production mode, `bin/magento setup:static-content:deploy` compiles the file.

### Depth

The menu has three levels: the top-level item in the bar, headings in its flyout, and links below the headings. A
level-1 item without `action` is a heading when it has children and isn't shown when it has none; with an `action`
it's a link. Items on level 3 and deeper are rendered, but at the same indent as level 2, so the flyout no longer shows
which item they belong to. Keep to three levels.

## Related pages

- [acl.xml](/docs/{{version}}/acl_xml)
- [routes.xml](/docs/{{version}}/routes_xml)
- [system.xml](/docs/{{version}}/system_xml): settings pages appear under Stores > Configuration, not in `menu.xml`.
- [Working with Adminhtml](/docs/{{version}}/working-with-adminhtml)
- [Admin grids and forms](/docs/{{version}}/admin-grids-and-forms): the grid and form a menu entry usually opens
