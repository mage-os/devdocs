---
description: How Mage-OS builds storefront pages from layout XML, containers, blocks, templates and view models, with a working product list example.
keywords: Mage-OS layout XML, layout handle, container, block, template, phtml, view model, ArgumentInterface, escaper, page_configuration.xsd
---

# Layouts, blocks and templates

[TOC]

Every storefront page is assembled from layout XML. The layout places containers and blocks on the page,
blocks render `.phtml` templates, and view models give templates their data. This works the same in Luma and Hyvä
themes; the last section of this page says what differs.

## Layout files and handles

Layout files are named after a *handle*. Mage-OS loads the handles of the current request and merges every file
with that name from all modules and the active theme chain:

| Handle | Applies to |
|--------|-----------|
| `default` | every page |
| `cms_index_index` | the home page |
| `catalog_product_view` | product pages |
| `<route>_<controller>_<action>` | the page of that controller action, for example `checkout_cart_index` |

A module keeps its layout files in `view/frontend/layout/`; a theme keeps them in `<Vendor_Module>/layout/`.
Each file is a `<page>` element validated by `page_configuration.xsd`. This is
`view/frontend/layout/vendor_module_story_index.xml`, for the page of the controller
`Vendor\Module\Controller\Story\Index` with the route ID `vendor_module`:

```xml
<?xml version="1.0"?>
<page xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      layout="1column"
      xsi:noNamespaceSchemaLocation="urn:magento:framework:View/Layout/etc/page_configuration.xsd">
    <head>
        <title>Our story</title>
    </head>
    <body>
        <referenceBlock name="breadcrumbs" remove="true"/>
    </body>
</page>
```

The optional `layout` attribute sets the page layout (columns). `<head>` adds assets and meta data, `<body>`
changes the page structure. The [Layout XML](/docs/{{version}}/layout_xml) page lists every instruction, the page
layouts and where they're defined, the page-specific handles such as `catalog_product_view_id_<id>`, and
`<update handle="..."/>`.

## Containers and blocks

The body of a page is a tree of two element types:

- A **container** has no PHP class and no template. It renders its children in order, optionally wrapped in an
  HTML element. `htmlTag`, `htmlClass`, `htmlId` and `label` exist only on containers. Examples: `content`,
  `sidebar.main`, `footer`.
- A **block** is a PHP object that produces HTML, usually by rendering a template. Its class defaults to
  `Magento\Framework\View\Element\Template`. Examples: `logo`, `breadcrumbs`.

You add new elements with `<block>` and `<container>`, and change existing ones with `<referenceBlock>` and
`<referenceContainer>`. `view/frontend/layout/default.xml`, which applies to every page:

```xml
<?xml version="1.0"?>
<page xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:noNamespaceSchemaLocation="urn:magento:framework:View/Layout/etc/page_configuration.xsd">
    <body>
        <referenceContainer name="content">
            <container name="vendor.promo" htmlTag="section" htmlClass="vendor-promo" before="-">
                <block class="Magento\Framework\View\Element\Template"
                       name="vendor.promo.banner"
                       template="Vendor_Module::promo/banner.phtml"/>
            </container>
        </referenceContainer>
        <referenceBlock name="report.bugs" remove="true"/>
    </body>
</page>
```

- `before` and `after` take a sibling's name; `-` means first (`before="-"`) or last (`after="-"`).
- `<move element="..." destination="..."/>` puts an existing element into another parent.
- On `referenceBlock` and `referenceContainer`, `remove="true"` removes the element; `display="false"` hides it
  but keeps it in the structure.
- `ifconfig="section/group/field"` on a block renders it only when that config flag is set.

> **Warning**
> `cacheable="false"` on a single block makes the whole page uncacheable for the full page cache. Load
> customer-specific data with JavaScript instead, as a [customer section](/docs/{{version}}/private-content-on-luma).

## Templates

A template is a `.phtml` file in the module's `view/frontend/templates/` directory (or in the theme's
`<Vendor_Module>/templates/`). Layout refers to it as `Vendor_Module::path/to/file.phtml`. Mage-OS makes four
variables available in every template:

- `$block`: the block that renders the template.
- `$escaper`: `Magento\Framework\Escaper`.
- `$secureRenderer`: `Magento\Framework\View\Helper\SecureHtmlRenderer`, for `<script>` and `<style>` tags.
- `$localeFormatter`: `Magento\Framework\Locale\LocaleFormatter`, which formats numbers for the store's locale
  (`formatNumber()`).

Escape every value you print, using the method that matches the context:

| Context | Method |
|---------|--------|
| HTML text | `$escaper->escapeHtml($value)` |
| HTML attribute | `$escaper->escapeHtmlAttr($value)` |
| URL in `href` or `src` | `$escaper->escapeUrl($url)` |
| String inside JavaScript | `$escaper->escapeJs($value)` |

Mark output that is already safe HTML (for example a rendered child block) with `/* @noEscape */` so the coding
standard knows it is intentional. Translate texts with `__('Text')`.

### Child blocks

A container renders its children by itself; a block doesn't. When layout XML puts a `<block>` inside another
`<block>`, the parent's template decides where the child appears:

- `$block->getChildHtml('alias')` renders one child. The alias is the child's `as` attribute, or its name if it has
  none.
- `$block->getChildHtml()` without an argument renders all children in their layout order.
- `$block->getChildBlock('alias')` returns the child block object, and `getChildNames()` the names of all children.

A child that the parent's template never asks for isn't rendered. To render a list of blocks without a template of
your own, use the block class `Magento\Framework\View\Element\Text\ListText`, which outputs all its children.

To find the block and template behind a part of a page, turn on the template hints described in
[Getting started with Mage-OS development](/docs/{{version}}/getting-started-with-mage-os-development#content-debug).

## View models

Templates should not contain logic, and you rarely need your own block class. Put the logic in a view model
instead: a plain class that implements `Magento\Framework\View\Element\Block\ArgumentInterface`. It gets its
dependencies through the constructor, and layout XML passes it to a standard `Template` block as an
`xsi:type="object"` argument. Unlike custom blocks, view models don't depend on the block constructor, so they
survive upgrades and are easy to test. Hyvä templates use view models the same way.

### Example: newest products on the home page

`ViewModel/NewProducts.php` loads the newest enabled, visible products of the current store:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\ViewModel;

use Magento\Catalog\Api\Data\ProductInterface;
use Magento\Catalog\Model\Product\Attribute\Source\Status;
use Magento\Catalog\Model\Product\Visibility;
use Magento\Catalog\Model\ResourceModel\Product\CollectionFactory;
use Magento\Framework\View\Element\Block\ArgumentInterface;
use Magento\Store\Model\StoreManagerInterface;

class NewProducts implements ArgumentInterface
{
    public function __construct(
        private readonly CollectionFactory $collectionFactory,
        private readonly Visibility $visibility,
        private readonly StoreManagerInterface $storeManager,
    ) {
    }

    /**
     * @return ProductInterface[]
     */
    public function getProducts(int $limit = 5): array
    {
        $collection = $this->collectionFactory->create();
        $collection->addStoreFilter($this->storeManager->getStore())
            ->addAttributeToSelect('name')
            ->addAttributeToFilter('status', Status::STATUS_ENABLED)
            ->setVisibility($this->visibility->getVisibleInCatalogIds())
            ->addUrlRewrite()
            ->addAttributeToSort('created_at', 'DESC')
            ->setPageSize($limit)
            ->setCurPage(1);

        return $collection->getItems();
    }
}
```

`view/frontend/layout/cms_index_index.xml` adds a block to the home page and hands it the view model and a
title:

```xml
<?xml version="1.0"?>
<page xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:noNamespaceSchemaLocation="urn:magento:framework:View/Layout/etc/page_configuration.xsd">
    <body>
        <referenceContainer name="content">
            <block class="Magento\Framework\View\Element\Template"
                   name="vendor.new.products"
                   template="Vendor_Module::product/new-products.phtml"
                   after="-">
                <arguments>
                    <argument name="view_model" xsi:type="object">Vendor\Module\ViewModel\NewProducts</argument>
                    <argument name="title" xsi:type="string" translate="true">New in our shop</argument>
                </arguments>
            </block>
        </referenceContainer>
    </body>
</page>
```

`view/frontend/templates/product/new-products.phtml` reads both arguments with `getData()` and escapes everything
it prints:

```php
<?php
/**
 * @var \Magento\Framework\View\Element\Template $block
 * @var \Magento\Framework\Escaper $escaper
 * @var \Vendor\Module\ViewModel\NewProducts $viewModel
 */
$viewModel = $block->getData('view_model');
$products = $viewModel->getProducts();
if (!$products) {
    return;
}
?>
<div class="block vendor-new-products">
    <h2><?= $escaper->escapeHtml($block->getData('title')) ?></h2>
    <ul>
        <?php foreach ($products as $product): ?>
            <li>
                <a href="<?= $escaper->escapeUrl($product->getProductUrl()) ?>">
                    <?= $escaper->escapeHtml($product->getName()) ?>
                </a>
            </li>
        <?php endforeach; ?>
    </ul>
</div>
```

Run `bin/magento cache:flush` after adding or changing layout files and templates.

Some things to keep in mind with this example:

- Don't print `$product->getPrice()`. It ignores special prices, catalog price rules, tax and currency. Catalog
  lists render prices through the pricing framework; see `getProductPrice()` in
  `Magento\Catalog\Block\Product\ListProduct` and its use in `Magento_Catalog::product/list.phtml`.
- The full page cache stores the block's HTML together with the home page. Saving a product doesn't refresh the
  home page, so a new product appears once that page's cache entry is cleaned or expires.

## Custom block classes

A block class of your own (extending `Magento\Framework\View\Element\Template`) is only worth it when you need
block behavior, such as a custom cache key (`getCacheKeyInfo()`) or a block that implements
`Magento\Widget\Block\BlockInterface` for [widgets](/docs/{{version}}/widgets). For data, use a view model.

## Luma and Hyvä

Layout XML, blocks and view models are identical in both stacks, and a Hyvä theme reads the same layout handles. The
templates differ: Luma templates initialize JavaScript with `data-mage-init` or `text/x-magento-init` (see
[JavaScript in Luma themes](/docs/{{version}}/javascript-in-luma-themes)), while Hyvä templates use Alpine.js and
Tailwind (see [Alpine.js components in Hyvä](/docs/{{version}}/hyva-alpine-components)). That is why modules with Luma
templates need a compatibility module on Hyvä; see
[Hyvä module compatibility](/docs/{{version}}/hyva-module-compatibility).
