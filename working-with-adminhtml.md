---
description: Add Admin pages to Mage-OS. Admin routes, controllers with ADMIN_RESOURCE, ACL, menu and configuration, form keys, and grids and forms as UI components.
keywords: Mage-OS, adminhtml, Admin, admin route, admin controller, ADMIN_RESOURCE, acl.xml, menu.xml, system.xml, form key, UI components
---

# Admin pages

[TOC]

`adminhtml` is the area of the Admin panel. Its configuration lives in `etc/adminhtml/`, its layouts, templates
and UI components in `view/adminhtml/`, and its controllers in `Controller/Adminhtml/`. For storefront controllers,
see [Storefront controllers and routing](/docs/{{version}}/storefront-controllers-and-routing). An Admin page for a
module's own entity is made of these files:

| File | Purpose |
|------|---------|
| `etc/adminhtml/routes.xml` | Connects a front name to the module's Admin controllers. |
| `Controller/Adminhtml/<Controller>/<Action>.php` | One class per action. |
| `etc/acl.xml` | Permissions that Admin user roles can grant. |
| `etc/adminhtml/menu.xml` | The menu entry. |
| `etc/adminhtml/system.xml` | Settings under **Stores > Configuration**. |
| `view/adminhtml/layout/<route id>_<controller>_<action>.xml` | The layout of a page. |
| `view/adminhtml/ui_component/<name>.xml` | Grids (listings) and forms. |

The examples add Admin pages for the `vendor_module_item` table and the repository from
[Database access and ORM](/docs/{{version}}/database-access-and-orm).

## Admin route

`etc/adminhtml/routes.xml` uses the `admin` router:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:App/etc/routes.xsd">
    <router id="admin">
        <route id="vendor_module" frontName="vendor_module">
            <module name="Vendor_Module" before="Magento_Backend"/>
        </route>
    </router>
</config>
```

Admin URLs have the form `https://example.com/<admin path>/<frontName>/<controller>/<action>`, so
`https://example.com/<admin path>/vendor_module/item/index` runs
`Vendor\Module\Controller\Adminhtml\Item\Index`. The admin path is the `backend/frontName` value in
`app/etc/env.php`. `bin/magento info:adminuri` prints it, and `bin/magento setup:config:set --backend-frontname=<path>`
changes it. See [routes.xml](/docs/{{version}}/routes_xml) for the attributes.

`before="Magento_Backend"` follows the core modules. On a route with its own front name it changes nothing, because
`Magento_Backend` isn't in that route. It matters when a module adds controllers to the `adminhtml` route; see
[Add controllers to an existing route](/docs/{{version}}/routes_xml#content-add-controllers-to-an-existing-route).

## Controllers

An Admin controller extends `Magento\Backend\App\Action` and implements one interface per HTTP method it answers,
for example `Magento\Framework\App\Action\HttpGetActionInterface` and `HttpPostActionInterface`. Requests with any
other method get a 404 response, and the reason ("cannot be accessed with POST method") is logged at debug level, so
it shows up in `var/log/debug.log` only while debug logging is on. Before `execute()` runs, Mage-OS checks that the
Admin user is logged in and that their role grants the ACL resource in `ADMIN_RESOURCE`. If it doesn't, the user gets
the page "Sorry, you need permissions to view this content." with HTTP status 403.

> **Warning**
> Always set `ADMIN_RESOURCE`. The inherited value is `Magento_Backend::admin`, which every Admin user has, so a
> controller without its own constant is open to all of them.

`Controller/Adminhtml/Item/Index.php` shows the item list:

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
        /** @var \Magento\Backend\Model\View\Result\Page $page */
        $page = $this->resultFactory->create(ResultFactory::TYPE_PAGE);
        $page->setActiveMenu('Vendor_Module::items_grid');
        $page->getConfig()->getTitle()->prepend(__('Vendor Items'));

        return $page;
    }
}
```

The content of the page comes from its layout file, `view/adminhtml/layout/vendor_module_item_index.xml` (route
`id`, controller and action). `setActiveMenu()` highlights the menu item. Admin handles, page layouts and the form key
are on [layout.xml](/docs/{{version}}/layout_xml#content-admin-pages).

`Controller/Adminhtml/Item/Save.php` receives the form. It accepts only POST, needs its own permission, and saves
through the repository:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Controller\Adminhtml\Item;

use Magento\Backend\App\Action;
use Magento\Backend\App\Action\Context;
use Magento\Framework\App\Action\HttpPostActionInterface;
use Magento\Framework\Controller\Result\Redirect;
use Magento\Framework\Exception\LocalizedException;
use Vendor\Module\Api\Data\ItemInterfaceFactory;
use Vendor\Module\Api\ItemRepositoryInterface;

class Save extends Action implements HttpPostActionInterface
{
    public const ADMIN_RESOURCE = 'Vendor_Module::items_save';

    public function __construct(
        Context $context,
        private readonly ItemRepositoryInterface $itemRepository,
        private readonly ItemInterfaceFactory $itemFactory
    ) {
        parent::__construct($context);
    }

    public function execute(): Redirect
    {
        $request = $this->getRequest();
        $itemId = (int)$request->getParam('item_id');

        try {
            $item = $itemId ? $this->itemRepository->getById($itemId) : $this->itemFactory->create();
            $item->setSku((string)$request->getParam('sku'));
            $item->setTitle((string)$request->getParam('title'));
            $item->setIsActive((bool)$request->getParam('is_active'));
            $this->itemRepository->save($item);
            $this->messageManager->addSuccessMessage(__('The item has been saved.'));
        } catch (LocalizedException $e) {
            $this->messageManager->addErrorMessage($e->getMessage());
        }

        return $this->resultRedirectFactory->create()->setPath('*/*/');
    }
}
```

`setPath('*/*/')` redirects to the same route and controller with the default action, `index`. The redirect and
message objects come from the parent class, along with `resultFactory` and `getRequest()`. Other dependencies are
constructor arguments after `Context`. On an error, this short version loses what the user entered;
[Admin grids and forms](/docs/{{version}}/admin-grids-and-forms#content-save-controller) keeps it with
`DataPersistorInterface` and returns to the form.

The logged-in Admin user is `Magento\Backend\Model\Auth\Session::getUser()`, a `Magento\User\Model\User` or `null`.

## ACL resources

`etc/acl.xml` declares the permissions. `Magento_Backend::admin` is the root of the tree; the core resources
`Magento_Backend::stores`, `Magento_Backend::stores_settings` and `Magento_Config::config` only place the
configuration permission below **Stores > Settings > Configuration**:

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

The resources show up in **System > Permissions > User Roles > Role Resources**. Outside controllers, check them
with `Magento\Framework\AuthorizationInterface::isAllowed('Vendor_Module::items_delete')`. See
[acl.xml](/docs/{{version}}/acl_xml).

## Menu entry

`etc/adminhtml/menu.xml` adds a "Vendor Items" heading with one link to the **Catalog** menu. `action` is
`<route id>/<controller>/<action>`, and `resource` hides the entry from users without the permission. The entry
also stays hidden when the role lacks the resource of a parent menu item, here `Magento_Catalog::catalog`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_Backend:etc/menu.xsd">
    <menu>
        <add id="Vendor_Module::items" title="Vendor Items" translate="title" module="Vendor_Module"
             sortOrder="100" parent="Magento_Catalog::catalog" resource="Vendor_Module::items"/>
        <add id="Vendor_Module::items_grid" title="Manage Items" translate="title" module="Vendor_Module"
             sortOrder="10" parent="Vendor_Module::items" action="vendor_module/item/index"
             resource="Vendor_Module::items_view"/>
    </menu>
</config>
```

See [menu.xml](/docs/{{version}}/menu_xml); [Top-level items](/docs/{{version}}/menu_xml#content-top-level-items)
covers the icon and the depth of an entry of its own in the menu bar.

## Configuration settings

`etc/adminhtml/system.xml` adds a section to **Stores > Configuration**. Its `<resource>` is the configuration
permission from `acl.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_Config:etc/system_file.xsd">
    <system>
        <section id="vendor_module" translate="label" type="text" sortOrder="200"
                 showInDefault="1" showInWebsite="1" showInStore="1">
            <label>Vendor Items</label>
            <tab>catalog</tab>
            <resource>Vendor_Module::config</resource>
            <group id="general" translate="label" type="text" sortOrder="10"
                   showInDefault="1" showInWebsite="1" showInStore="1">
                <label>General</label>
                <field id="enabled" translate="label" type="select" sortOrder="10"
                       showInDefault="1" showInWebsite="1" showInStore="1" canRestore="1">
                    <label>Enable Vendor Items</label>
                    <source_model>Magento\Config\Model\Config\Source\Yesno</source_model>
                </field>
            </group>
        </section>
    </system>
</config>
```

The value is stored under the path `vendor_module/general/enabled`, its default goes into `etc/config.xml`, and
code reads it with `Magento\Framework\App\Config\ScopeConfigInterface`. See
[system.xml](/docs/{{version}}/system_xml).

## Form keys and secret URL keys

`Magento\Backend\App\Request\BackendValidator` checks every Admin request before the action runs:

- A POST request needs a valid `form_key` parameter. UI component forms send it automatically. In your own
  templates, add it as a hidden field:

  ```html
  <input name="form_key" type="hidden" value="<?= $escaper->escapeHtmlAttr($block->getFormKey()) ?>">
  ```

  Admin pages also define the global JavaScript variable `FORM_KEY` for AJAX requests.
- Other requests need the secret `key` parameter in the URL while **Stores > Configuration > Advanced > Admin >
  Security > Add Secret Key to URLs** is on (`admin/security/use_form_key`, the default). Build Admin URLs with
  `getUrl()` of an Admin block or of `Magento\Backend\Model\UrlInterface`, which add the key.

A request that fails the check never reaches `execute()`. It's redirected to the Admin startup page (the dashboard
by default) without an error message. If the request has the parameter `isAjax=true`, it gets a JSON response
instead, for example `{"error":true,"message":"Invalid Form Key. Please refresh the page."}`.

## Render an Admin template

The index controller above returns a page. For a short page with a store view selector, put the following
layout in `view/adminhtml/layout/vendor_module_item_index.xml`. The handle starts with the route ID.
The `adminhtml` area selects the layout directory. It only appears at the start of the handle when it is
also the route ID, as in `adminhtml_system_config_edit`.

```xml
<?xml version="1.0"?>
<page xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:noNamespaceSchemaLocation="urn:magento:framework:View/Layout/etc/page_configuration.xsd">
    <body>
        <referenceContainer name="page.main.actions">
            <block class="Magento\Backend\Block\Store\Switcher" name="vendor.items.switcher"
                   template="Magento_Backend::store/switcher.phtml"/>
        </referenceContainer>
        <referenceContainer name="content">
            <block class="Magento\Backend\Block\Template" name="vendor.items.intro"
                   template="Vendor_Module::item/intro.phtml"/>
        </referenceContainer>
    </body>
</page>
```

`view/adminhtml/templates/item/intro.phtml`

```php
<?php
/** @var \Magento\Backend\Block\Template $block */
/** @var \Magento\Framework\Escaper $escaper */
?>
<p><?= $escaper->escapeHtml(__('Manage the items for the selected store view.')) ?></p>
```

Flush the cache and open **Catalog > Vendor Items > Manage Items**. You should see the text under the page
title. In a multi-store installation, choose a store view, confirm the switch and check the `store`
parameter in the new URL. Single-store mode hides the switcher.

The switcher changes the URL. Your code must validate the selected store and apply it to the collection or
configuration read. Decide what **All Store Views** means before adding a filter. For a settings page that also
offers website scope, see `Magento_Config/view/adminhtml/layout/adminhtml_system_config_edit.xml`. It enables
`switch_websites` and `switch_store_views`. For ordinary configuration fields, use `system.xml` so the Admin
handles scope and inheritance for you.

## Test the controller

Extend `Magento\TestFramework\TestCase\AbstractBackendController` in the `adminhtml` area. For this controller
set `$resource` to `Vendor_Module::items_view` and `$uri` to `backend/vendor_module/item/index` if the integration
installation uses the default `backend` front name. The inherited tests check access with and without the
permission. Keep the default denial status of 403. In a third test, dispatch the URI and assert that the body
contains the text from `intro.phtml`. See
[Test controllers](/docs/{{version}}/integration-testing#content-test-controllers) for the test class and setup.

## Grids and forms

Admin grids and forms are UI components. A listing is declared in
`view/adminhtml/ui_component/vendor_module_item_listing.xml` with a data source and columns, and the layout file of
the page renders it:

```xml
<?xml version="1.0"?>
<page xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:noNamespaceSchemaLocation="urn:magento:framework:View/Layout/etc/page_configuration.xsd">
    <body>
        <referenceContainer name="content">
            <uiComponent name="vendor_module_item_listing"/>
        </referenceContainer>
    </body>
</page>
```

[Admin grids and forms](/docs/{{version}}/admin-grids-and-forms) builds a complete listing and form for a custom table:
data source, collection in `di.xml`, mass action, and the save and delete controllers.

> **Note**
> The grid and form container blocks (`Magento\Backend\Block\Widget\Grid`, `Grid\Container`, `Grid\Extended` and
> `Form\Container`) are deprecated in favor of UI components. Don't use them for new code.

After adding or changing Admin XML files, run `bin/magento cache:flush`. New controller classes need
`bin/magento setup:di:compile` in production mode.

## The order form in several browser tabs

> **Warning**
> In Mage-OS 4.0.0 to 4.2.0, submitting a new order can cancel an existing one
> ([magento2#39315](https://github.com/magento/magento2/issues/39315)). It
> happens when an Admin user prepares an order in one tab, opens an existing
> order with **Edit** in another tab and then submits the first tab. Finish or
> cancel one order form before you open another. The
> [fix on `main`](https://github.com/mage-os/mageos-magento2/pull/603)
> is unreleased.

**Create New Order**, **Edit** and **Reorder** in the Admin keep the quote and the ID of the edited order in the
session `Magento\Backend\Model\Session\Quote`. All tabs of the browser share it, so the order opened last applies to
every open form. Submitting an edited order creates a replacement and cancels the original.

With the fix, the form posts the ID of the order it was rendered for. The value is empty for new orders and reorders:

```php
<input type="hidden" name="edited_order_id"
       value="<?= $escaper->escapeHtmlAttr((string)$block->getCreateOrderModel()->getSession()->getOrderId()) ?>"/>
```

`Magento\Sales\Controller\Adminhtml\Order\Create\Save`, which also saves edited orders, compares the value with the
session. If they differ, it creates and cancels nothing, shows an error message and returns to the form. That form now
belongs to the order in the session, so check the page title before you submit it.

Two cases aren't covered:

- **Requests without the field:** they are saved without the check. If your module or Admin theme overrides
  `Magento_Sales::order/create/form.phtml`, add the field to the `<form>` in your copy.
- **Two new orders:** the value is empty in both tabs, so the check passes. Both forms still share one quote, and
  submitting the first tab creates an order with the products of the second
  ([#622](https://github.com/mage-os/mageos-magento2/issues/622)).

## Related pages

- [routes.xml](/docs/{{version}}/routes_xml)
- [acl.xml](/docs/{{version}}/acl_xml)
- [menu.xml](/docs/{{version}}/menu_xml)
- [system.xml](/docs/{{version}}/system_xml)
- [Admin grids and forms](/docs/{{version}}/admin-grids-and-forms)
- [Layout XML](/docs/{{version}}/layout_xml)
- [Database access and ORM](/docs/{{version}}/database-access-and-orm)
- [MageOS_AdminActivityLog (audit log)](/docs/{{version}}/mage-os-module-admin-activity-log): records Admin actions;
  [adminactivity.xml](/docs/{{version}}/adminactivity_xml) adds your own entities
- [MageOS_PasskeyAuth (passkeys)](/docs/{{version}}/mage-os-module-passkey-auth): a passkey provider for Admin
  two-factor authentication
- [Admin theme switcher and the M137 Admin theme](/docs/{{version}}/mage-os-module-theme-adminhtml-switcher): a second
  Admin theme, and child themes for your own Admin CSS and templates
