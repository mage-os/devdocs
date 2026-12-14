---
description: routes.xml reference for Mage-OS. Map a front name to your module's controllers in the storefront and Admin, or add controllers to an existing route.
keywords: Mage-OS, routes.xml, router, route, frontName, controller, standard router, admin router, before, after
---

# routes.xml

[TOC]

`routes.xml` connects the first segment of a URL, the front name, to the modules whose controllers handle the request.
`Magento\Framework\App\Route\Config` reads it separately for each area and caches it in the `config` cache, so run
`bin/magento cache:clean config` after a change. The list of controller classes is cached in the `compiled_config`
cache: after you add a controller class to an installed module, run `bin/magento cache:clean compiled_config`, or its
URL returns 404. In production mode, Mage-OS reads the list from `generated/metadata/` instead, which
`bin/magento setup:di:compile` writes, so a new controller needs a new build.

## Location and merging

| Area | File | Router `id` |
|------|------|-------------|
| Storefront | `<module>/etc/frontend/routes.xml` | `standard` |
| Admin | `<module>/etc/adminhtml/routes.xml` | `admin` |

- Mage-OS reads only these two files. A global `etc/routes.xml` is ignored, and so is any other router `id`: the route
  configuration of an area only uses that area's default router.
- Files merge by `router` `id`, `route` `id` and `module` `name`. A module can therefore add its controllers to a route
  that another module declares, see
  [Add controllers to an existing route](#content-add-controllers-to-an-existing-route).
- Schema: `urn:magento:framework:App/etc/routes.xsd`.

A request is matched like this:

| URL | Controller class |
|-----|------------------|
| `https://example.com/<frontName>/<controller>/<action>` | `<Vendor>\<Module>\Controller\<Controller>\<Action>` |
| `https://example.com/<admin path>/<frontName>/<controller>/<action>` | `<Vendor>\<Module>\Controller\Adminhtml\<Controller>\<Action>` |

A missing controller or action segment defaults to `index`. Segments after the action are read as key/value pairs:
`/faq/question/view/id/5` passes the parameter `id` with the value `5`, which the controller reads with
`$this->getRequest()->getParam('id')`, like a query parameter (`?id=5`).

The route `id` is used in two other places: URLs are generated from it
(`$urlBuilder->getUrl('<route id>/<controller>/<action>')` replaces the route `id` with the `frontName`), and it starts
the layout handle of the page (`<route id>_<controller>_<action>`, see [Layout XML](/docs/{{version}}/layout_xml)).
`getUrl('vendor_faq/question/view', ['id' => 5, '_query' => ['page' => 2]])` builds
`https://example.com/faq/question/view/id/5/?page=2`.

If no router matches a URL, for example because the front name is known but no controller class exists, the storefront
shows the CMS page set as **CMS No Route Page** under **Stores > Configuration > General > Web > Default Pages**.

## Example

Storefront route, `etc/frontend/routes.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:App/etc/routes.xsd">
    <router id="standard">
        <route id="vendor_faq" frontName="faq">
            <module name="Vendor_Module"/>
        </route>
    </router>
</config>
```

`https://example.com/faq/question/view` runs `Vendor\Module\Controller\Question\View`, and its layout handle is
`vendor_faq_question_view`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Controller\Question;

use Magento\Framework\App\Action\HttpGetActionInterface;
use Magento\Framework\View\Result\Page;
use Magento\Framework\View\Result\PageFactory;

class View implements HttpGetActionInterface
{
    public function __construct(
        private readonly PageFactory $pageFactory
    ) {
    }

    public function execute(): Page
    {
        return $this->pageFactory->create();
    }
}
```

Admin route, `etc/adminhtml/routes.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:App/etc/routes.xsd">
    <router id="admin">
        <route id="vendor_faq" frontName="vendor_faq">
            <module name="Vendor_Module" before="Magento_Backend"/>
        </route>
    </router>
</config>
```

`https://example.com/<admin path>/vendor_faq/question/index/` runs
`Vendor\Module\Controller\Adminhtml\Question\Index`. Admin controllers extend `Magento\Backend\App\Action`, which checks
the `ADMIN_RESOURCE` ACL resource before `execute()` runs:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Controller\Adminhtml\Question;

use Magento\Backend\App\Action;
use Magento\Framework\App\Action\HttpGetActionInterface;
use Magento\Framework\Controller\ResultFactory;
use Magento\Framework\Controller\ResultInterface;

class Index extends Action implements HttpGetActionInterface
{
    public const ADMIN_RESOURCE = 'Vendor_Module::faq_questions';

    public function execute(): ResultInterface
    {
        /** @var \Magento\Backend\Model\View\Result\Page $page */
        $page = $this->resultFactory->create(ResultFactory::TYPE_PAGE);
        $page->setActiveMenu('Vendor_Module::faq_questions');
        $page->getConfig()->getTitle()->prepend(__('Questions'));

        return $page;
    }
}
```

Route ids only need to be unique within their area, so the storefront and the Admin route can both use `vendor_faq`.

## Reference

### config

The root element. Contains one or more `router` elements, each `id` once.

### router

Contains one or more `route` elements.

| Attribute | Required | Description |
|-----------|----------|-------------|
| `id` | yes | `standard` in `etc/frontend/routes.xml`, `admin` in `etc/adminhtml/routes.xml`. Allowed characters: `[A-Za-z0-9_-]`, at least 3. |

### route

Child of `router`. Contains one or more `module` elements. `id` and `frontName` must each be unique within the router.

| Attribute | Required | Description |
|-----------|----------|-------------|
| `id` | yes | Route id. Allowed characters: `[A-Za-z0-9_]`, at least 3. |
| `frontName` | yes, after merging | First URL segment. Allowed characters: `[A-Za-z0-9_-]`. Leave it out when you only add a module to a route that another module declares. |

### module

Child of `route`. Has no content. Mage-OS searches the modules of a route in order and runs the first matching
controller class.

| Attribute | Required | Description |
|-----------|----------|-------------|
| `name` | yes | Module whose `Controller` directory (`Controller\Adminhtml` in the Admin) is searched, for example `Vendor_Module`. |
| `before` | no | Module name. Search this module before the named one. If the named module isn't in the list, this module goes first. |
| `after` | no | Module name. Search this module after the named one. If the named module isn't in the list, this module goes last. |

`before` and `after` only see modules whose `routes.xml` was read before yours, so add the named module to the
`<sequence>` in your [module.xml](/docs/{{version}}/module_xml). Without it, `after` can put your module in front of the
named one.

## Add controllers to an existing route

Repeat the route `id` without `frontName` and add your module. The following file makes
`https://example.com/customer/faq/index` run `Vendor\Module\Controller\Faq\Index`, next to the controllers of
`Magento_Customer`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:App/etc/routes.xsd">
    <router id="standard">
        <route id="customer">
            <module name="Vendor_Module" before="Magento_Customer"/>
        </route>
    </router>
</config>
```

Core modules add Admin controllers to the `adminhtml` route (front name `admin`) the same way, with
`before="Magento_Backend"`.

To change what a core controller does, write a [plugin](/docs/{{version}}/plugins) on it: it survives upgrades better.
Because the first matching class wins, `before` could also let a controller with the same path replace a core
controller, but your copy then misses every change that later releases make to the original.

## Front names that collide

A front name belongs to one route per area. When two modules declare different route ids with the same `frontName`,
developer mode stops every request of that area with an error that names the file read second:

```text
Invalid Document
Error in merged XML after reading /var/www/html/app/code/Vendor/Other/etc/frontend/routes.xml
Element 'route': Duplicate key-sequence ['faq'] in unique identity-constraint 'uniqueRouteFrontName'.
```

Default and production mode don't validate the merged configuration. There, the route that is read first, in module
load order, gets the front name: `/faq/index/index` ran the controller of `Vendor_Module`, and every controller of the
other route returned 404, including those that `Vendor_Module` doesn't have. Two modules that use the same route id
don't collide: their modules are merged into one route, as in
[Add controllers to an existing route](#content-add-controllers-to-an-existing-route), and for a controller path that
both have, the module searched first wins. The Admin router reads its routes the same way.

Before you choose a front name, search the area's routes for it:

```bash
grep -rn 'frontName="faq"' vendor/*/*/etc/frontend/routes.xml app/code/*/*/etc/frontend/routes.xml
```

```text
app/code/Vendor/Module/etc/frontend/routes.xml:5:        <route id="vendor_faq" frontName="faq">
app/code/Vendor/Other/etc/frontend/routes.xml:5:        <route id="other_faq" frontName="faq">
```

Two lines with different route ids are a collision. This was tested on Mage-OS 4.0.0 in developer and default mode;
Mage-OS 4.1.0 and 4.2.0 don't change the routing code.

## Other routers

URLs that don't follow the `<frontName>/<controller>/<action>` pattern, such as CMS pages and product URL rewrites, are
matched by other routers (for example `cms` and `urlrewrite`). They are classes registered with
`Magento\Framework\App\RouterList` in an area's `di.xml` and don't read `routes.xml`. See
[di.xml](/docs/{{version}}/di_xml).
[Add a custom router](/docs/{{version}}/storefront-controllers-and-routing#content-add-a-custom-router) shows a complete
example.

## Related pages

- [menu.xml](/docs/{{version}}/menu_xml) and [acl.xml](/docs/{{version}}/acl_xml) for Admin pages
- [Layout XML](/docs/{{version}}/layout_xml)
- [webapi.xml](/docs/{{version}}/webapi_xml) for REST and SOAP routes
- [Module development](/docs/{{version}}/module-development)
- [Storefront controllers and routing](/docs/{{version}}/storefront-controllers-and-routing)
- [Admin grids and forms](/docs/{{version}}/admin-grids-and-forms) for Admin controllers with a grid and a form
