---
description: Layout XML reference for Mage-OS. Handles, page configuration, page layout and generic layout files, with block, container, move, arguments and head.
keywords: Mage-OS, layout XML, layout handle, page_configuration.xsd, page_layout, block, container, referenceBlock, referenceContainer, move, arguments, view model
---

# Layout XML

[TOC]

Layout XML files describe the structure of a page: its containers and blocks, the templates that render them, and the
assets in `<head>`. There is no file called `layout.xml`. Each file is named after a layout handle, for example
`catalog_product_view.xml`. For every request, `Magento\Framework\View\Model\Layout\Merge` merges the files of all
modules and of the active theme (including its parents) for the handles of that request, and caches the result in the
`layout` cache. Run `bin/magento cache:clean layout full_page` after a change.

## Location and merging

There are three kinds of layout files, each with its own root element and schema:

| Kind | Path in a module | Root | Schema |
|------|------------------|------|--------|
| Page configuration | `view/<area>/layout/<handle>.xml` | `<page>` | `urn:magento:framework:View/Layout/etc/page_configuration.xsd` |
| Generic layout | `view/<area>/layout/<handle>.xml` | `<layout>` | `urn:magento:framework:View/Layout/etc/layout_generic.xsd` |
| Page layout | `view/<area>/page_layout/<layout id>.xml` | `<layout>` | `urn:magento:framework:View/Layout/etc/page_layout.xsd` |

- `<area>` is `frontend`, `adminhtml`, or `base` for both.
- Page configuration files are the normal case: they change the `<head>` and `<body>` of full pages.
- Generic layouts have no `<head>` or `<body>`. They're used for content without a page around it, for example Admin
  grids loaded with AJAX (`adminhtml_dashboard_customersmost.xml`), and for handles that code loads into a layout of its
  own, for example `catalog_product_prices.xml`, which the price renderer `Magento\Framework\Pricing\Render` loads.
- Page layouts define the skeleton of the page: the containers for header, columns and footer.
  `Magento_Theme` ships `empty` (in `view/base`), `1column`, `2columns-left`, `2columns-right` and
  `3columns`. A page layout must also be declared in `view/<area>/layouts.xml`
  (`urn:magento:framework:View/PageLayout/etc/layouts.xsd`) to appear in the Admin.

Themes use the same file names in a module directory:

| Theme path | Effect |
|------------|--------|
| `app/design/frontend/<Vendor>/<theme>/<Module_Name>/layout/<handle>.xml` | Merged with the module's file and the parent theme's file. |
| `.../<Module_Name>/layout/override/base/<handle>.xml` | Replaces the module's file. |
| `.../<Module_Name>/layout/override/theme/<Parent_Vendor>/<parent_theme>/<handle>.xml` | Replaces the parent theme's file. |

The same pattern applies to `page_layout`. Prefer merging over overriding: an overridden file stops receiving changes
from upgrades.

Mage-OS loads these handles for a storefront page:

- `default` on every page.
- The full action name `<route id>_<controller>_<action>`, for example `catalog_product_view` or `cms_index_index`.
- Page-specific handles, for example `catalog_product_view_type_simple` and `catalog_product_view_id_42` on product
  pages, `catalog_category_view_type_layered` (anchor categories; `_type_default` for others) and
  `catalog_category_view_id_<id>` on category pages, and `cms_page_view_id_<identifier>` on CMS pages.
- A selectable layout update that a merchant chose for the page under **Design > Custom Layout Update**. Mage-OS offers
  every handle file named `cms_page_view_selectable_<identifier>_<name>.xml`,
  `catalog_category_view_selectable_<category id>_<name>.xml` or `catalog_product_view_selectable_<sku>_<name>.xml` as
  an option for that page, category or product.

To see the handles of a request, print `$block->getLayout()->getUpdate()->getHandles()` in a template.
`bin/magento dev:template-hints:enable` shows the template and block class of every block on the storefront;
`dev:template-hints:disable` turns the hints off.

The page layout (`1column`, ...) isn't one of these handles: a `layout/1column.xml` file has no effect. To change a page
layout, add `view/<area>/page_layout/<layout id>.xml`; it merges with the core file of the same name.

Files are merged in module load order, then the theme files from the top parent down to the active theme. An instruction
that names a block or container that doesn't exist on the page is ignored without an error, so check the name when a
change doesn't show.

Site-wide `<head>` assets usually go into `default_head_blocks.xml`, which `Magento_Theme` uses for the same purpose.

> **Note**
> Hyvä and Luma themes use the same layout XML, but block and container names can differ between themes. Check the
> layout files of the theme you build on before you reference a name. With a Hyvä theme active, the Hyvä theme module
> also loads a `hyva_` copy of every handle, such as `hyva_catalog_product_view`, so a module can change Hyvä pages in
> `hyva_catalog_product_view.xml` without affecting Luma.

## Example

`app/code/Vendor/Module/view/frontend/layout/catalog_product_view.xml` adds a block with a view model to the product
page, moves the SKU to the top of the product info column, removes the "Email" link and loads a stylesheet:

```xml
<?xml version="1.0"?>
<page xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:noNamespaceSchemaLocation="urn:magento:framework:View/Layout/etc/page_configuration.xsd">
    <head>
        <css src="Vendor_Module::css/delivery-info.css"/>
    </head>
    <body>
        <referenceContainer name="product.info.main">
            <block name="vendor.module.delivery.info"
                   template="Vendor_Module::product/delivery-info.phtml"
                   after="product.info.price">
                <arguments>
                    <argument name="view_model" xsi:type="object">Vendor\Module\ViewModel\DeliveryInfo</argument>
                    <argument name="title" xsi:type="string" translate="true">Delivery</argument>
                </arguments>
            </block>
        </referenceContainer>
        <move element="product.info.sku" destination="product.info.main" before="-"/>
        <referenceBlock name="product.info.mailto" remove="true"/>
    </body>
</page>
```

The block has no `class`, so it's a `Magento\Framework\View\Element\Template`. The logic lives in the view model, which
must implement `Magento\Framework\View\Element\Block\ArgumentInterface`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\ViewModel;

use Magento\Framework\App\Config\ScopeConfigInterface;
use Magento\Framework\View\Element\Block\ArgumentInterface;
use Magento\Store\Model\ScopeInterface;

class DeliveryInfo implements ArgumentInterface
{
    public function __construct(
        private readonly ScopeConfigInterface $scopeConfig
    ) {
    }

    public function getDeliveryText(): string
    {
        return (string) $this->scopeConfig->getValue('vendor_delivery/general/text', ScopeInterface::SCOPE_STORE);
    }
}
```

The template, `view/frontend/templates/product/delivery-info.phtml`, reads the arguments with `getData()` and escapes
everything it prints:

```php
<?php
/** @var \Magento\Framework\View\Element\Template $block */
/** @var \Magento\Framework\Escaper $escaper */
/** @var \Vendor\Module\ViewModel\DeliveryInfo $viewModel */
$viewModel = $block->getData('view_model');
?>
<div class="vendor-delivery-info">
    <strong><?= $escaper->escapeHtml($block->getData('title')) ?></strong>
    <p><?= $escaper->escapeHtml($viewModel->getDeliveryText()) ?></p>
</div>
```

## Reference

Names of blocks and containers may contain `[a-zA-Z0-9-_.]` and start with a letter or digit. Aliases (`as`) and
positions (`before`, `after`) start with a letter.

### page

Root element of page configuration files. Contains `html`, `head`, `body` and `update` elements.

| Attribute | Required | Description |
|-----------|----------|-------------|
| `layout` | no | Page layout of the page, for example `1column` or `2columns-left`. |
| `label` | no | Name of the handle in the Admin, used together with `design_abstraction`. |
| `design_abstraction` | no | `custom` or `page_layout`. Lists the handle as a page that widget instances can be placed on (Content > Widgets). Core example: `customer_account.xml`. |

### layout

Root element of page layout and generic layout files. A page layout contains `container`, `referenceContainer`,
`move`, `update`, `head` and `body`; a generic layout contains `block`, `container`,
`referenceBlock`, `referenceContainer`, `move`, `update` and `uiComponent`.

### body

Child of `page`. Contains `block`, `container`, `referenceBlock`, `referenceContainer`, `move`,
`uiComponent` and `attribute`. `<attribute name="class" value="page-faq"/>` adds an attribute to the
`<body>` tag; `<html>` takes the same `attribute` element for the `<html>` tag.

### block

Child of `body`, `container`, `block`, `referenceBlock`, `referenceContainer` or a generic `layout`. Contains
`arguments`, `action`, `block`, `container`, `referenceBlock` and `uiComponent`.

| Attribute | Required | Description |
|-----------|----------|-------------|
| `name` | no | Unique name. Without a name, other files can't reference the block. |
| `class` | no | Block class. Default: `Magento\Framework\View\Element\Template`. |
| `template` | no | Template as `Vendor_Module::path/file.phtml`, relative to `view/<area>/templates/` of the module. |
| `as` | no | Alias, used by the parent's template in `$block->getChildHtml('alias')`. |
| `before`, `after` | no | Position among the siblings: the name of a sibling, or `-` for the first (`before="-"`) or last (`after="-"`) position. |
| `ifconfig` | no | Config path. The block is rendered only if this flag is set. |
| `aclResource` | no | ACL resource. The block is rendered only if the admin user is allowed it. `acl` is a deprecated alias. |
| `group` | no | Adds the block to a named group of its parent, for example the `detailed_info` tabs of the product page. |
| `cacheable` | no | Default `true`. `false` turns off the full page cache for every page that contains the block; avoid it on storefront pages. |
| `ttl` | no | Cache lifetime in seconds. With Varnish as the full page cache, a block with a `ttl` on a cacheable page is rendered as a separate ESI request that Varnish caches for that time. The built-in cache ignores it. |
| `output` | no | Only `1`: render the element as a root output element. |

### container

Child of the same parents as `block`. A container has no class or template; it renders its children, optionally inside
an HTML element. Contains `block`, `container`, `referenceBlock`, `referenceContainer` and `uiComponent`.

| Attribute | Required | Description |
|-----------|----------|-------------|
| `name` | no | Unique name. Without a name, other files can't reference the container. |
| `label` | no | Name shown in the Admin. Only containers with a `label` can be chosen when a widget instance is placed. |
| `htmlTag` | no | Wrapping element: `aside`, `article`, `dd`, `div`, `dl`, `fieldset`, `footer`, `h1` to `h6`, `header`, `main`, `nav`, `ol`, `p`, `section`, `table`, `tfoot` or `ul`. |
| `htmlClass` | no | CSS classes of the wrapping element. |
| `htmlId` | no | `id` of the wrapping element. |
| `as`, `before`, `after`, `output` | no | As for `block`. |

### referenceBlock and referenceContainer

Change an element that another file declares. `referenceBlock` contains `arguments`, `action`, `block`,
`container`, `referenceBlock`, `referenceContainer` and `uiComponent`; `referenceContainer` contains `block`,
`container`, `referenceBlock`, `referenceContainer` and `uiComponent`.

| Attribute | Required | Description |
|-----------|----------|-------------|
| `name` | yes | Name of the existing element. |
| `display` | no | `false` hides the element without removing it, so another file can show it again with `display="true"`. Default `true`. |
| `remove` | no | `true` removes the element and its children. |
| `template` | no | `referenceBlock` only: replace the template. |
| `class` | no | `referenceBlock` only: replace the block class. |
| `group` | no | `referenceBlock` only: add the block to a named group of its parent, as for `block`. |
| `htmlTag`, `htmlClass`, `htmlId`, `label` | no | `referenceContainer` only: change the wrapping element or the label. |

### move

Moves an element to another parent. Allowed in `body`, in page layouts and in generic layouts.

| Attribute | Required | Description |
|-----------|----------|-------------|
| `element` | yes | Name of the block or container to move. |
| `destination` | yes | Name of the new parent. |
| `as` | no | Alias in the new parent. |
| `before`, `after` | no | Position in the new parent, as for `block`. |

### Removing elements and assets

- In `body`: `<referenceBlock name="..." remove="true"/>` or `<referenceContainer name="..." remove="true"/>`.
- In `head`: `<remove src="..."/>` removes an asset that another file adds.

A `<remove name="..."/>` element is only allowed in the merged layout schema; page configuration files can't use it in
`<body>`.

### update

Includes the instructions of another handle. Allowed in `page`, page layouts and generic layouts.

| Attribute | Required | Description |
|-----------|----------|-------------|
| `handle` | yes | Handle to include. Core example: `2columns-left.xml` starts with `<update handle="1column"/>`. |

### arguments and argument

`arguments` is a child of `block` or `referenceBlock` and contains `argument` elements. Each argument becomes data of
the block: read it with `$block->getData('name')`.

| Attribute | Required | Description |
|-----------|----------|-------------|
| `name` | yes | Data key. Unique per block. |
| `xsi:type` | yes | One of the types below. |
| `translate` | no | `string` only: `true` translates the value. |
| `shared` | no | `object` only: `false` creates a new instance instead of the shared one. |

| `xsi:type` | Value |
|------------|-------|
| `string` | The text. |
| `boolean` | `true` or `false`. |
| `number` | A number. |
| `null` | No value. |
| `array` | `item` children, each with `name` and `xsi:type`; items can nest. |
| `object` | A class name. The object must implement `Magento\Framework\View\Element\Block\ArgumentInterface`; this is how you pass view models. |
| `options` | `model` attribute with a class implementing `Magento\Framework\Data\OptionSourceInterface`; the value is its option array. |
| `url` | `path` attribute plus optional `param` children; the value is the URL. |
| `helper` | `helper="Class::method"` plus optional `param` children; the value is the method's return value. |

### action

Calls a public method of the block. Child of `block` or `referenceBlock`; contains `argument` elements, passed to the
method in order.

| Attribute | Required | Description |
|-----------|----------|-------------|
| `method` | yes | Method name, for example `setTemplate`. |
| `ifconfig` | no | Config path. The method is called only if this flag is set. |

Prefer `arguments`: they work for every block and keep the logic out of XML.

### head

Child of `page` (and allowed in page layouts). Contains `title`, `css`, `script`, `link`, `font`, `meta`, `remove` and
`attribute`. `Magento\Framework\View\Page\Config\Renderer` copies every attribute of `css`, `script` and `link`
except `src`, `src_type`, `order` and `ie_condition` into the HTML tag as it is, so the attribute does what HTML makes
of it. The table says what came out on Mage-OS 4.0.0 with Luma; Mage-OS 4.1.0 and 4.2.0 don't change the code.

| Element | Attributes and their effect |
|---------|-----------------------------|
| `title` | Text: the page title. |
| `css` | `src` (required). Rendered as `<link rel="stylesheet" type="text/css" media="all">`; with any other attribute, `media="all"` is left out. `media`, `crossorigin` and `integrity` work. `rel` is written after `rel="stylesheet"`, so the browser ignores it: `rel="preload"` doesn't preload. `as`, `defer`, `hreflang`, `sizes`, `target`, `charset` and `rev` are written, but do nothing on a stylesheet. |
| `script` | `src` (required). Rendered as `<script type="text/javascript">`. `async`, `defer`, `crossorigin` and `integrity` work; `charset` is written but deprecated in HTML. `type` is written after `type="text/javascript"`, so the browser ignores it (see the warning below). |
| `link` | `src` (required). The other attributes, such as `rel`, `type`, `sizes`, `media`, `hreflang`, `as` and `crossorigin`, are written as they are; a `link` without `rel` does nothing. A `src` with the extension `.js` becomes a `<script>`, one with `.css` a stylesheet, and one with `.svg`, `.ttf`, `.eot`, `.woff` or `.woff2` a font preload without your attributes. |
| `font` | `src` (required). Always rendered as `<link rel="preload" as="font" crossorigin="anonymous">`; other attributes are dropped. |
| `meta` | `name` and `content` (required). `name="charset"` renders `<meta charset>`, `name="content_type"` and `name="x_ua_compatible"` render the `http-equiv` tags, and a `name` that starts with `og:` renders `property`. The `charset`, `http-equiv` and `scheme` attributes are ignored. A `property` attribute fails the schema check in developer mode. |
| `remove` | `src` (required): asset to remove. |
| `attribute` | `name`, `value`: an attribute of the `<head>` tag. |

Three attributes are read by Mage-OS instead of being written:

- `src_type`: `resource` (default), `controller` or `url`. `src` is an asset path: `Vendor_Module::css/file.css` for
  `view/<area>/web/css/file.css` of a module, `css/file.css` for the theme's `web` directory, a route path with
  `controller`, or a full URL with `url`.
- `order` (`css`, `link` and `font`): an integer that sorts the elements of one `<head>`, lowest first. Every layout
  file has its own `<head>`, so `order` can't move an asset in front of those of another file, such as the theme's
  `default_head_blocks.xml`.
- `ie_condition`: wraps the tag in `<!--[if IE 9]>` and `<![endif]-->`. Current browsers read that as a comment and
  don't load the asset, so the attribute only hides an asset.

> **Warning**
> In Mage-OS 4.0.0 to 4.2.0, three head elements don't render what they declare
> ([mageos-magento2#531](https://github.com/mage-os/mageos-magento2/issues/531)): `<script type="module">` is written
> as `<script type="text/javascript" type="module">`, so the browser runs it as a classic script; a `link` to a `.svg`
> file of a theme or module, such as an SVG favicon, becomes a font preload without your `rel` and `type`; and every
> `<meta http-equiv="...">` renders `<meta name="" content="...">`, so only the last one is left. Write such tags in a
> template and add the block to the `head.additional` block with `referenceBlock`, as `Magento_Catalog` does for the
> Open Graph tags in `catalog_product_opengraph.xml`.
>
> The [fix on `main`](https://github.com/mage-os/mageos-magento2/pull/786) is unreleased. With it, a `type` on
> `script` replaces `text/javascript`, a `link` to a `.svg` file keeps its attributes, and `<meta http-equiv="...">` and
> `<meta property="...">` render as declared. An SVG file declared with `font` is still preloaded as a font.

In Hyvä themes, styles come from the Tailwind build instead of `css` elements.

### uiComponent

Renders a UI component declared in `view/<area>/ui_component/<name>.xml`, for example
`<uiComponent name="vendor_faq_question_listing"/>`. Attributes: `name`, `component`, `as`, `before`, `after`, `output`,
`aclResource`, `ifconfig`, `group`, `cacheable`, `ttl`. See [UI components](/docs/{{version}}/ui-components).

## Admin pages

Admin layout files go into `view/adminhtml/layout/`. The points below come from the layout files of `Magento_Backend`
and `Magento_Theme` and a test page on Mage-OS 4.0.0 with the M137 Admin theme; Mage-OS 4.1.0 and 4.2.0 don't change
them.

- **Handles.** An Admin page loads `default` and the full action name `<route id>_<controller>_<action>` of its Admin
  route, for example `adminhtml_dashboard_index` (route `adminhtml` of `Magento_Backend`). The test page for the Admin
  controller on [routes.xml](/docs/{{version}}/routes_xml#content-example) printed `default vendor_faq_question_index`.
- **Page layouts.** `Magento_Backend` sets `admin-1column` in its `default.xml`. `admin-2columns-left` adds a side
  column with the `left` container, which edit pages use for their tabs (`catalog_category_edit.xml`); `admin-empty`
  has only `content`. `admin-login` is the login page's, and `admin-popup` the one of the account activity window
  (`security_session_activity.xml`). Set the layout with `<page layout="admin-2columns-left">`; the body gets the
  class `page-layout-admin-2columns-left`.
- **Form key.** `Magento_Backend` adds the block `formkey`, a hidden `form_key` input, to the `page.formkey` container
  of every page, and the page defines the JavaScript variable `FORM_KEY`. A form that you render yourself gets the
  key from `$block->getFormKey()` of a `Magento\Backend\Block\Template`. Don't include the `formkey` handle that some
  core files still use: it declares the same block directly in `<body>`, and with `<update handle="formkey"/>` the test
  page had no `form_key` input at all.
- **`editor` handle.** `<update handle="editor"/>` adds `Magento_Backend::js/bootstrap/editor.js`, which loads the
  Insert Variable dialog (`Magento_Variable/variables`) and the media browser (`mage/adminhtml/browser`), and the styles
  of their windows (`prototype/windows/themes/default.css`). It loads no editor. Core includes it on pages with
  WYSIWYG fields, such as `cms_page_edit.xml`, `cms_block_edit.xml` and `catalog_category_edit.xml`.
- **`popup` handle.** `<update handle="popup"/>` removes the `header` container and the `menu` block. A controller that
  calls `setActiveMenu()` then fails with `Call to a member function setActive() on false`.

The handles printed above came from a template with
`<?= $escaper->escapeHtml(implode(' ', $block->getLayout()->getUpdate()->getHandles())) ?>`; handles included with
`<update>` are merged, but not listed.

## Related pages

- [Layouts, blocks and templates](/docs/{{version}}/layouts-blocks-and-templates)
- [Theme development](/docs/{{version}}/theme-development)
- [view.xml](/docs/{{version}}/view_xml)
- [widget.xml](/docs/{{version}}/widget_xml)
- [routes.xml](/docs/{{version}}/routes_xml): the route id starts the handle name.
- [Admin grids and forms](/docs/{{version}}/admin-grids-and-forms) for Admin listings and forms
- [UI components in Luma](/docs/{{version}}/ui-components) for the storefront
