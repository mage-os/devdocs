---
description: UI components and Knockout in Luma themes and the Mage-OS admin - uiComponent, jsLayout, Knockout templates, imports and exports, and an admin listing.
keywords: Mage-OS UI components, Knockout, uiComponent, uiElement, jsLayout, scope binding, imports, exports, links, listing, dataSource, DataProvider
---

# UI components in Luma and the Admin

[TOC]

> **Note**
> This page applies to Luma-based themes and to the admin, which always uses UI components. Hyvä themes don't use
> UI components or Knockout on the storefront; see [Choosing a frontend stack](/docs/{{version}}/choosing-a-frontend-stack).

UI components are JavaScript objects from the `Magento_Ui` module that render themselves with Knockout templates.
On the Luma storefront they power the minicart, the checkout and everything that shows customer data on pages from
the full page cache. In the admin, grids and forms are UI components declared in XML.

## The building blocks

| Name | Module | What it is |
|------|--------|------------|
| `uiElement` | `Magento_Ui/js/lib/core/element/element` | Base class: `defaults`, `template`, `imports`/`exports`/`links`/`listens`, `tracks`. |
| `uiComponent` / `uiCollection` | `Magento_Ui/js/lib/core/collection` | An element that can have child components. Extend it for your own views. |
| `uiRegistry` | `Magento_Ui/js/lib/registry/registry` | Holds every component by name. |
| `Magento_Ui/js/core/app` | | Creates components from a JSON layout (`jsLayout`). |

The aliases on the left are defined in `Magento_Ui`'s `view/base/requirejs-config.js`.

## Don't call ko.applyBindings()

Mage-OS already applies Knockout to the whole page. `Magento_Ui/js/lib/knockout/bootstrap`, which `mage/bootstrap`
loads on every Luma page, installs Mage-OS's template engine and calls `ko.applyBindings()` on the document when
the DOM is ready. Calling it again on markup inside the page fails with "You cannot apply bindings multiple times
to the same element", and a view model you bind yourself is not in the registry, so no other component can talk to
it. Instead, create a component through `Magento_Ui/js/core/app` and attach it to markup with the `scope` binding,
as shown below.

## A storefront component step by step

This component greets logged-in customers by first name. It works on pages from the full page cache because the
name comes from customer data, which Mage-OS loads per visitor with JavaScript.

### 1. Declare the component in layout XML

`view/frontend/layout/default.xml` adds a block whose `jsLayout` argument lists the component, its JavaScript
module and its configuration:

```xml
<?xml version="1.0"?>
<page xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:noNamespaceSchemaLocation="urn:magento:framework:View/Layout/etc/page_configuration.xsd">
    <body>
        <referenceContainer name="header.panel">
            <block class="Magento\Framework\View\Element\Template"
                   name="vendor.greeting"
                   template="Vendor_Module::greeting.phtml">
                <arguments>
                    <argument name="jsLayout" xsi:type="array">
                        <item name="components" xsi:type="array">
                            <item name="vendorGreeting" xsi:type="array">
                                <item name="component" xsi:type="string">Vendor_Module/js/view/greeting</item>
                                <item name="config" xsi:type="array">
                                    <item name="template" xsi:type="string">Vendor_Module/greeting</item>
                                </item>
                            </item>
                        </item>
                    </argument>
                </arguments>
            </block>
        </referenceContainer>
    </body>
</page>
```

`vendorGreeting` becomes the component's name in the registry. Values under `config` override the component's
`defaults`. Because all layout files are merged, other modules and themes can change this configuration with a
`referenceBlock` on `vendor.greeting`.

### 2. Bind it in the template

`view/frontend/templates/greeting.phtml` binds the markup to the component with `scope` and hands the `jsLayout` to
`Magento_Ui/js/core/app`:

```php
<?php
/**
 * @var \Magento\Framework\View\Element\Template $block
 */
?>
<div class="vendor-greeting" data-bind="scope: 'vendorGreeting'">
    <!-- ko template: getTemplate() --><!-- /ko -->
</div>
<script type="text/x-magento-init">
{
    ".vendor-greeting": {
        "Magento_Ui/js/core/app": <?= /* @noEscape */ $block->getJsLayout() ?>
    }
}
</script>
```

`$block->getJsLayout()` returns the `jsLayout` argument as JSON. Core templates such as
`Magento_Catalog::product/compare/link.phtml` use the same pattern.

### 3. Write the component

`view/frontend/web/js/view/greeting.js`:

```javascript
define([
    'uiComponent',
    'Magento_Customer/js/customer-data'
], function (Component, customerData) {
    'use strict';

    return Component.extend({
        defaults: {
            template: 'Vendor_Module/greeting'
        },

        initialize: function () {
            this._super();
            this.customer = customerData.get('customer');

            return this;
        },

        isLoggedIn: function () {
            return !!this.customer().firstname;
        }
    });
});
```

`customerData.get('customer')` returns a Knockout observable with the `customer` section, so the template updates
as soon as the data arrives.

### 4. Write the Knockout template

The template ID `Vendor_Module/greeting` points to `view/frontend/web/template/greeting.html`:

```html
<p class="vendor-greeting-text" if="isLoggedIn()">
    <span translate="'Welcome back,'"></span>
    <span text="customer().firstname"></span>
</p>
```

Run `bin/magento cache:flush` after the layout change.

## Knockout templates

Knockout templates are `.html` files in `web/template/`. Mage-OS's template engine accepts standard Knockout syntax
(`data-bind` and `<!-- ko -->` comments) plus shorthand that it converts to bindings:

- Attributes such as `text`, `if`, `ifnot`, `visible`, `css`, `attr`, `click` and `event`:
  `<span text="title"></span>` is `<span data-bind="text: title"></span>`.
- `translate="'Some text'"` (attribute) or `<translate args="'Some text'"/>` (element) translates a string.
- `<render/>` renders the component's template; `<each args="...">` loops like `foreach`.

The shorthand works only in `.html` templates loaded by the template engine. In `.phtml` markup, use standard
`data-bind` syntax, as in the `scope` example above.

The `text` binding escapes its value. `html` inserts raw HTML, so never use it with data a visitor can change.

## imports, exports, links and listens

Components exchange data through the registry. You declare the connections in `defaults` (or in `config` in
`jsLayout`), using `<component name>:<property>`:

```javascript
define([
    'uiComponent'
], function (Component) {
    'use strict';

    return Component.extend({
        defaults: {
            cartCount: 0,
            isOpen: false,
            query: '',
            tracks: {
                cartCount: true,
                isOpen: true,
                query: true
            },
            imports: {
                cartCount: 'vendorCart:count'
            },
            exports: {
                isOpen: 'vendorSidebar:visible'
            },
            links: {
                query: 'vendorSearch:query'
            },
            listens: {
                cartCount: 'onCartCountChange'
            }
        },

        onCartCountChange: function (count) {
            this.isOpen = count > 0;
        }
    });
});
```

| Option | Effect |
|--------|--------|
| `imports` | Copies the other component's property into this one and keeps it in sync. |
| `exports` | Writes this property into the other component whenever it changes. |
| `links` | Both directions. |
| `listens` | Calls a method of this component when the property changes. |
| `tracks` | Makes the properties observable, so templates update. |

Names can use template strings that refer to the component's own properties, for example
`'${ $.provider }:data.title'` or `'${ $.parentName }:visible'`. Admin grids and forms use this heavily.

## Change an existing component

- **Configuration:** change the `jsLayout` of the block in your own layout file. All `jsLayout` arguments of a
  block are merged, so you only add the items you change.
- **Behavior:** write a [mixin](/docs/{{version}}/javascript-in-luma-themes). For a UI component, the mixin receives
  the component class and returns an extended class; `this._super()` calls the original method:

```javascript
define(function () {
    'use strict';

    return function (Component) {
        return Component.extend({
            initialize: function () {
                this._super();
                // your additions

                return this;
            }
        });
    };
});
```

Register it in `requirejs-config.js` under `config.mixins`, keyed by the component's module ID, for example
`Magento_Catalog/js/view/compare-products`.

## Admin: a listing with a data source

Admin grids (listings) and forms are declared in XML files in `view/adminhtml/ui_component/`, named after the
component. A grid of a custom table `vendor_module_item` needs three files.

`view/adminhtml/ui_component/vendor_module_item_listing.xml` defines the listing, its data source and its columns:

```xml
<?xml version="1.0"?>
<listing xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_Ui:etc/ui_configuration.xsd">
    <argument name="data" xsi:type="array">
        <item name="js_config" xsi:type="array">
            <item name="provider" xsi:type="string">vendor_module_item_listing.vendor_module_item_listing_data_source</item>
        </item>
    </argument>
    <settings>
        <spinner>vendor_module_item_columns</spinner>
        <deps>
            <dep>vendor_module_item_listing.vendor_module_item_listing_data_source</dep>
        </deps>
    </settings>
    <dataSource name="vendor_module_item_listing_data_source" component="Magento_Ui/js/grid/provider">
        <settings>
            <storageConfig>
                <param name="indexField" xsi:type="string">item_id</param>
            </storageConfig>
            <updateUrl path="mui/index/render"/>
        </settings>
        <aclResource>Vendor_Module::items_view</aclResource>
        <dataProvider class="Magento\Framework\View\Element\UiComponent\DataProvider\DataProvider"
                      name="vendor_module_item_listing_data_source">
            <settings>
                <requestFieldName>id</requestFieldName>
                <primaryFieldName>item_id</primaryFieldName>
            </settings>
        </dataProvider>
    </dataSource>
    <listingToolbar name="listing_top">
        <bookmark name="bookmarks"/>
        <columnsControls name="columns_controls"/>
        <filters name="listing_filters"/>
        <paging name="listing_paging"/>
    </listingToolbar>
    <columns name="vendor_module_item_columns">
        <column name="item_id">
            <settings>
                <filter>textRange</filter>
                <label translate="true">ID</label>
                <sorting>asc</sorting>
            </settings>
        </column>
        <column name="title">
            <settings>
                <filter>text</filter>
                <label translate="true">Title</label>
            </settings>
        </column>
        <column name="created_at" class="Magento\Ui\Component\Listing\Columns\Date"
                component="Magento_Ui/js/grid/columns/date">
            <settings>
                <filter>dateRange</filter>
                <dataType>date</dataType>
                <label translate="true">Created</label>
            </settings>
        </column>
    </columns>
</listing>
```

- The provider name is always `<listing name>.<data source name>`.
- `<settings>` configures the component: `spinner` names the columns component that shows the loader, `deps`
  makes the listing wait for its data source.
- The data source loads its rows through `mui/index/render` and requires the ACL resource in `aclResource`.
- `indexField`, `primaryFieldName` and the ID column use the table's primary key, here `item_id`. A column the
  table doesn't have fails as soon as the grid sorts by it (`Unknown column ... in 'ORDER BY'`).
- `bookmark` saves each admin user's grid view (columns, order, filters) in the `ui_bookmark` table. After you
  change the columns, a saved view can still show the old layout; delete the listing's rows in `ui_bookmark`
  (`namespace` = listing name) while you develop.
- `Magento\Framework\View\Element\UiComponent\DataProvider\DataProvider` is a generic data provider. It looks up
  the collection for the data source name in `etc/di.xml`.

`etc/di.xml` maps the data source name to a grid collection. A virtual type of
`Magento\Framework\View\Element\UiComponent\DataProvider\SearchResult` reads the table through your resource
model:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <virtualType name="Vendor\Module\Model\ResourceModel\Item\Grid\Collection"
                 type="Magento\Framework\View\Element\UiComponent\DataProvider\SearchResult">
        <arguments>
            <argument name="mainTable" xsi:type="string">vendor_module_item</argument>
            <argument name="resourceModel" xsi:type="string">Vendor\Module\Model\ResourceModel\Item</argument>
        </arguments>
    </virtualType>
    <type name="Magento\Framework\View\Element\UiComponent\DataProvider\CollectionFactory">
        <arguments>
            <argument name="collections" xsi:type="array">
                <item name="vendor_module_item_listing_data_source" xsi:type="string">Vendor\Module\Model\ResourceModel\Item\Grid\Collection</item>
            </argument>
        </arguments>
    </type>
</config>
```

The layout file of the admin page renders the listing. Its name follows the page's route, controller and action,
for example `view/adminhtml/layout/vendor_module_item_index.xml`:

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

The admin route, controller, ACL resource and menu entry are covered in
[Working with Adminhtml](/docs/{{version}}/working-with-adminhtml), [routes.xml](/docs/{{version}}/routes_xml),
[acl.xml](/docs/{{version}}/acl_xml) and [menu.xml](/docs/{{version}}/menu_xml). The table and resource model are
covered in [db_schema.xml](/docs/{{version}}/db_schema_xml) and
[Database access and ORM](/docs/{{version}}/database-access-and-orm).

Forms work the same way: a `<form>` with a `dataSource` that uses `Magento_Ui/js/form/provider` and a data provider
class, plus `<fieldset>` and `<field>` elements. The `MageOS_Faq` module in `vendor/mage-os/module-faq` is a compact,
complete example of both: `view/adminhtml/ui_component/mageos_faq_listing.xml`, `mageos_faq_form.xml` and
`Ui/DataProvider/Faq/FormDataProvider.php`.

Run `bin/magento cache:flush` after changing UI component XML.
