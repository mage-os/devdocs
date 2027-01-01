---
description: Reference for acl.xml in Mage-OS. Declare admin ACL resources under Magento_Backend::admin and check them in controllers, menus, config and APIs.
keywords: Mage-OS, acl.xml, ACL resources, admin permissions, Magento_Backend::admin, ADMIN_RESOURCE, user roles, webapi resources
---

# acl.xml

[TOC]

`etc/acl.xml` declares the access control list (ACL) resources of a module: the tree of permissions an
administrator ticks when editing a user role or an integration. The file declares resources only. Roles and
the resources granted to them are stored in the database (`authorization_role`, `authorization_rule`) and
managed under **System > Permissions > User Roles**. The files are read by
`Magento\Framework\Acl\AclResource\Config\Reader\Filesystem` and cached in the `config` cache, so run
`bin/magento cache:flush` after a change.

## Location and merging

- Path: `<module>/etc/acl.xml`. There are no area-specific variants.
- All files are merged into one tree. Resources are matched by `id` at every level, so a module adds children
  to an existing resource by repeating that resource (and its parents) by `id`, without a `title`.
- Schema: `urn:magento:framework:Acl/etc/acl.xsd` for each file. In developer mode the merged tree is also
  validated against `urn:magento:framework:Acl/etc/acl_merged.xsd`, which requires a `title` on every
  resource.
- `Magento_Backend` declares two top-level resources: `Magento_Backend::all` (the root resource, granted by
  **Resource Access: All**, which stores a rule for `Magento_Backend::all` in `authorization_rule`) and
  `Magento_Backend::admin`. Only resources nested under
  `Magento_Backend::admin` appear in the role editor and in the API permissions of integrations, so put all
  of yours there.

## Example

`app/code/Vendor/Module/etc/acl.xml` adds a "Vendor Items" node with three permissions, and a permission for
the module's section under **Stores > Configuration**:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Acl/etc/acl.xsd">
    <acl>
        <resources>
            <resource id="Magento_Backend::admin">
                <resource id="Vendor_Module::items" title="Vendor Items" translate="title" sortOrder="100">
                    <resource id="Vendor_Module::items_view" title="View Items" translate="title" sortOrder="10"/>
                    <resource id="Vendor_Module::items_save" title="Edit Items" translate="title" sortOrder="20"/>
                    <resource id="Vendor_Module::items_delete" title="Delete Items" translate="title" sortOrder="30"/>
                </resource>
                <resource id="Magento_Backend::stores">
                    <resource id="Magento_Backend::stores_settings">
                        <resource id="Magento_Config::config">
                            <resource id="Vendor_Module::config" title="Vendor Items Section" translate="title"
                                      sortOrder="200"/>
                        </resource>
                    </resource>
                </resource>
            </resource>
        </resources>
    </acl>
</config>
```

`Magento_Backend::admin`, `Magento_Backend::stores`, `Magento_Backend::stores_settings` and
`Magento_Config::config` are core resources. They appear without a `title` only to place the new resources
in the tree, the same way core modules such as `Magento_Customer` do it.

## Reference

### config, acl, resources

`<config>` is the root element. It contains exactly one `<acl>`, which contains exactly one `<resources>`.
None of them has attributes. `<resources>` contains any number of `<resource>` elements.

### resource

Appears in `<resources>` or inside another `<resource>`, at any depth. The nesting is the tree shown in the
role editor.

| Attribute | Required | Description |
|-----------|----------|-------------|
| `id` | yes | Resource id in the form `Vendor_Module::name`. After `::` only letters, digits and underscores are allowed. Unique across the merged tree. |
| `title` | yes, after merging | Label in the role editor, 3 to 50 characters. Leave it out only when you reference a resource that another module declares. |
| `translate` | no | Attributes to translate. Core files use `translate="title"`. |
| `sortOrder` | no | Position among the siblings, an integer. Default `0`. |
| `disabled` | no | `true` removes the resource and its children from the tree. Only the literal value `true` is recognized. |

New resources are not granted to existing roles. Roles with **Resource Access: All** can use them right away;
for other roles, tick them under **System > Permissions > User Roles > Role Resources**. To give an integration access,
tick the resource on the **API** tab of the integration;
[Integration tokens](/docs/{{version}}/web-api-overview#content-integration-tokens) shows how to call the API with it.

A typo in the `id` of a parent resource that you reference doesn't nest your resources under it: it creates a new
resource without a `title`. In developer mode, the validation against `acl_merged.xsd` then fails with an error about
the missing `title` attribute.

## Check a resource

The resource ids are referenced in these places:

| Where | How |
|-------|-----|
| Admin controller | Constant `ADMIN_RESOURCE` in a class that extends `Magento\Backend\App\Action`. The action checks it before `execute()` runs. The inherited default is `Magento_Backend::admin`. |
| `etc/adminhtml/menu.xml` | Required `resource` attribute of `<add>`. The menu item is hidden without the permission. |
| `etc/adminhtml/system.xml` | `<resource>` element of a `<section>`. The section is hidden without the permission. |
| `etc/webapi.xml` | `<resource ref="..."/>` in the `<resources>` of a route. Besides ACL ids, `webapi.xml` accepts `self` and `anonymous`. |
| UI component grid or form | `<aclResource>` in the `dataSource`. `mui/index/render` checks it before it returns rows; see [Admin grids and forms](/docs/{{version}}/admin-grids-and-forms#content-data-source-and-collection). |
| Button of a grid or form | `<aclResource>` in the `<button>`, or `aclResource` in the array a button class returns. The button is hidden without the permission; see [Hide actions by permission](/docs/{{version}}/admin-grids-and-forms#content-hide-actions-by-permission). |
| Layout XML | `aclResource` attribute of a `block` or `uiComponent`. The element is rendered only with the permission; see [Layout XML](/docs/{{version}}/layout_xml). |
| Your own code | `Magento\Framework\AuthorizationInterface::isAllowed('Vendor_Module::items_delete')`, for example in a block or a UI component's data provider. |

Without the permission, an Admin controller shows the page "Sorry, you need permissions to view this content.", and
a REST route answers HTTP 401 with `The consumer isn't authorized to access %resources.`

An admin controller:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Controller\Adminhtml\Item;

use Magento\Backend\App\Action;
use Magento\Framework\App\Action\HttpGetActionInterface;
use Magento\Framework\Controller\ResultFactory;
use Magento\Framework\Controller\ResultInterface;

class Index extends Action implements HttpGetActionInterface
{
    public const ADMIN_RESOURCE = 'Vendor_Module::items_view';

    public function execute(): ResultInterface
    {
        return $this->resultFactory->create(ResultFactory::TYPE_PAGE);
    }
}
```

A menu item in `etc/adminhtml/menu.xml`:

```xml
<add id="Vendor_Module::items_grid" title="Vendor Items" translate="title" module="Vendor_Module"
     sortOrder="100" parent="Magento_Catalog::catalog" action="vendor_module/item/index"
     resource="Vendor_Module::items_view"/>
```

A configuration section in `etc/adminhtml/system.xml`:

```xml
<section id="vendor_module" translate="label" sortOrder="200" showInDefault="1" showInWebsite="1" showInStore="1">
    <label>Vendor Items</label>
    <tab>catalog</tab>
    <resource>Vendor_Module::config</resource>
</section>
```

A REST route in `etc/webapi.xml`:

```xml
<route url="/V1/vendor-module/items/:itemId" method="GET">
    <service class="Vendor\Module\Api\ItemRepositoryInterface" method="getById"/>
    <resources>
        <resource ref="Vendor_Module::items_view"/>
    </resources>
</route>
```

## Related pages

- [menu.xml](/docs/{{version}}/menu_xml)
- [system.xml](/docs/{{version}}/system_xml)
- [webapi.xml](/docs/{{version}}/webapi_xml)
- [routes.xml](/docs/{{version}}/routes_xml)
- [Admin pages](/docs/{{version}}/working-with-adminhtml)
- [Security features](/docs/{{version}}/security-features)
- [Add a custom authorization provider](/docs/{{version}}/add-a-custom-authorization-provider)
