---
description: Create a Mage-OS CMS widget with widget.xml, a block and a template, and place widgets in CMS content, widget instances or layout XML.
keywords: Mage-OS widget, CMS widget, widget.xml, BlockInterface, widget directive, Catalog Products List, ProductsList, widget instance
---

# Widgets

[TOC]

A widget is a block with settings that merchants can fill in and place without a developer: in CMS pages and
blocks, or in page regions through widget instances. Mage-OS ships widgets such as **Catalog Products List**
(`Magento\CatalogWidget\Block\Product\ProductsList`) and the FAQ widget of
[MageOS_Faq](/docs/{{version}}/mage-os-module-faq), and modules can add their own.

## How widgets are placed

There are three ways to put a widget on a page:

- **In CMS content.** While editing a CMS page or block in Page Builder, the **Insert Widget...** button of an
  **HTML Code** element inserts a `{{widget}}` directive into the content. With `MageOS_PageBuilderWidget`, the
  **CMS Widget** content type of Page Builder places a widget without HTML; see
  [Page Builder modules](/docs/{{version}}/mage-os-module-page-builder-widget-and-template-import-export).
- **As a widget instance.** **Content > Elements > Widgets > Add Widget** places a widget into a container of
  selected pages (for example all product pages) for a theme and store views, without touching content. An instance
  belongs to one theme, so when a store view moves to another theme, for example from Luma to Hyvä, create its
  instances again for the new theme. Only containers with a `label` in layout XML are offered.
- **In layout XML.** A developer adds the widget's block class like any other block.

Widget instances are stored in `widget_instance` (with the theme in `theme_id`) and the pages they're placed on in
`widget_instance_page`. Each placement becomes a layout update in `layout_update`, linked through
`widget_instance_page_layout` and `layout_link`.

## Create a widget

A widget needs three parts: a declaration in `etc/widget.xml`, a block class that implements
`Magento\Widget\Block\BlockInterface`, and a template. The example below adds a "Notice box" with a heading, a
text and a style.

### etc/widget.xml

```xml
<?xml version="1.0"?>
<widgets xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_Widget:etc/widget.xsd">
    <widget id="vendor_module_notice" class="Vendor\Module\Block\Widget\Notice" is_email_compatible="false">
        <label translate="true">Notice Box</label>
        <description translate="true">A highlighted box with a heading and a short text.</description>
        <parameters>
            <parameter name="heading" xsi:type="text" visible="true" required="true" sort_order="10">
                <label translate="true">Heading</label>
            </parameter>
            <parameter name="text" xsi:type="text" visible="true" required="false" sort_order="20">
                <label translate="true">Text</label>
            </parameter>
            <parameter name="style" xsi:type="select" visible="true" required="true" sort_order="30">
                <label translate="true">Style</label>
                <options>
                    <option name="info" value="info" selected="true">
                        <label translate="true">Info</label>
                    </option>
                    <option name="warning" value="warning">
                        <label translate="true">Warning</label>
                    </option>
                </options>
            </parameter>
            <parameter name="show_icon" xsi:type="select" visible="true" required="false" sort_order="40"
                       source_model="Magento\Config\Model\Config\Source\Yesno">
                <label translate="true">Show Icon</label>
            </parameter>
        </parameters>
    </widget>
</widgets>
```

- `id` is unique, `class` is the block. `<label>` and `<description>` are shown when merchants pick a widget.
- Each `<parameter>` becomes a form field. `text` is an input, `select` and `multiselect` take `<options>` or a
  `source_model`. For a Yes/No field, use `select` with `Magento\Config\Model\Config\Source\Yesno`.
- `is_email_compatible="true"` also offers the widget in the newsletter template and queue editors.

The [widget.xml reference](/docs/{{version}}/widget_xml) lists every element and parameter type, including the
`block` type for a chooser of products, categories or CMS blocks, `<depends>` for fields that appear only for a
certain value of another field, and the template options per container.

### The block

The parameters arrive as block data, so the block only has to implement `BlockInterface` and name its default
template. `Block/Widget/Notice.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Block\Widget;

use Magento\Framework\View\Element\Template;
use Magento\Widget\Block\BlockInterface;

class Notice extends Template implements BlockInterface
{
    /**
     * @var string
     */
    protected $_template = 'Vendor_Module::widget/notice.phtml';

    public function getStyle(): string
    {
        return $this->getData('style') === 'warning' ? 'warning' : 'info';
    }
}
```

### The template

`view/frontend/templates/widget/notice.phtml` reads the parameters with `getData()` and escapes them:

```php
<?php
/**
 * @var \Vendor\Module\Block\Widget\Notice $block
 * @var \Magento\Framework\Escaper $escaper
 */
?>
<div class="vendor-notice vendor-notice-<?= $escaper->escapeHtmlAttr($block->getStyle()) ?>">
    <?php if ($block->getData('show_icon')): ?>
        <span class="vendor-notice-icon" aria-hidden="true"></span>
    <?php endif; ?>
    <strong><?= $escaper->escapeHtml($block->getData('heading')) ?></strong>
    <?php if ($block->getData('text')): ?>
        <p><?= $escaper->escapeHtml($block->getData('text')) ?></p>
    <?php endif; ?>
</div>
```

Run `bin/magento setup:upgrade` for a new module, or `bin/magento cache:flush` after changing `widget.xml` of an
enabled one. The widget then shows up in the widget list of the editor and of **Content > Elements > Widgets**.

### Caching

A widget is a block, so it is cached like one: its HTML only with a `cache_lifetime`, and as part of every cached page
it appears on. A widget that shows entities should implement `IdentityInterface`, so saving them purges the pages; see
[Cache the HTML of a block](/docs/{{version}}/cache-management#content-cache-the-html-of-a-block). The core **Catalog
Products List** widget keeps its HTML for a day (`cache_lifetime` 86400) and returns the tags of the products it lists.
[Example: newest products on the home page](/docs/{{version}}/layouts-blocks-and-templates#content-example-newest-products-on-the-home-page)
shows how a list also picks up new products.

## Use a widget in CMS content

The editor writes a directive like this one; you can also type it into the HTML of a CMS page or block:

```text
{{widget type="Vendor\Module\Block\Widget\Notice" heading="Free shipping" text="On all orders this week" style="info" show_icon="1"}}
```

`type` is the block class and every other attribute becomes block data. The directive renders only if the class
is declared in a `widget.xml` and implements `BlockInterface`; otherwise it outputs nothing.

CMS pages and blocks process the directives when they render. To render content with directives in your own code,
pass it through the filter that `Magento\Cms\Model\Template\FilterProvider` returns:
`$filterProvider->getBlockFilter()->filter($html)`, or `getPageFilter()` for page content.

## Use a widget in layout XML

Layout XML can use a widget block directly. This adds a product grid of eight products to the home page
(`view/frontend/layout/cms_index_index.xml`):

```xml
<?xml version="1.0"?>
<page xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:noNamespaceSchemaLocation="urn:magento:framework:View/Layout/etc/page_configuration.xsd">
    <body>
        <referenceContainer name="content">
            <block class="Magento\CatalogWidget\Block\Product\ProductsList"
                   name="vendor.home.products"
                   template="Magento_CatalogWidget::product/widget/content/grid.phtml"
                   after="-">
                <arguments>
                    <argument name="products_count" xsi:type="number">8</argument>
                    <argument name="conditions_encoded" xsi:type="string">^[`1`:^[`type`:`Magento||CatalogWidget||Model||Rule||Condition||Combine`,`aggregator`:`all`,`value`:`1`,`new_child`:``^]^]</argument>
                </arguments>
            </block>
        </referenceContainer>
    </body>
</page>
```

- `products_count` limits the number of products (default 10).
- `conditions_encoded` holds the product conditions in the encoded format the Admin writes (`^[` and `^]` stand
  for braces, backticks for quotes, `||` for a backslash). The value above is the empty rule, so it matches all
  visible products. Always pass conditions: without them, the page fails with
  `foreach() argument must be of type array|object, null given`. To get the value for specific categories or
  attributes, configure the widget once in a CMS block and copy its `conditions_encoded`.

The arguments are the same as the attributes of the widget's `{{widget}}` directive.

## Widgets in Luma and Hyvä

A widget template is a regular template. Luma widget templates often initialize JavaScript with
`data-mage-init`, which doesn't run on Hyvä. Check the widget on a published page, including any buttons or
other controls. A preview in the Admin uses a different theme.

On Mage-OS 4.1.0 with a child of `Hyva/default` 1.5.7, a CMS page with a Page Builder text row and these
widgets rendered without a compatibility module.

| Widget | What to check on the page |
|---|---|
| CMS Static Block | The selected block's content appears. Any scripts inside it must also work on Hyvä. |
| CMS Page Link | The link has the specified text and points to the selected page in the current store view. |
| Catalog Products List | The standard grid template resolves to Hyvä's `Magento_CatalogWidget/templates/product/widget/content/grid.phtml`. The test grid showed the three requested products. |
| [SEO FAQ List](/docs/{{version}}/mage-os-module-faq#content-show-a-group) | The questions expand with native `<details>` elements. The module's LESS styles need a Tailwind equivalent. |

For a custom widget that depends on RequireJS, see
[Hyvä compatibility modules](/docs/{{version}}/hyva-module-compatibility). To make Tailwind classes in a widget
template part of the build, register the module that contains the template. Classes typed directly into a CMS
block live in the database, outside the template scan.
