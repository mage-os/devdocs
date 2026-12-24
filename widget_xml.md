---
description: widget.xml reference for Mage-OS. Declare a widget, its parameters and parameter types, its supported containers and how template options work.
keywords: Mage-OS, widget.xml, widget, parameters, parameter types, containers, template, BlockInterface, CMS widget, widget instance
---

# widget.xml

[TOC]

`widget.xml` declares widgets: blocks that merchants add to CMS pages and blocks with the editor's Insert Widget button,
or place on storefront pages under Content > Widgets. The file names the block class, the parameters of the Admin form,
and the layout containers and templates the widget supports. `Magento\Widget\Model\Config\Reader` reads it; run
`bin/magento cache:clean config` after a change. For a step-by-step introduction, see
[Widgets](/docs/{{version}}/widgets).

## Location and merging

- Path: `<module>/etc/widget.xml`. The file is global.
- Files merge by `widget` `id`, `parameter` `name`, `option` `name`, `container` `name` and `template` `name`, so a
  module can add parameters, template options or containers to another module's widget.
- Schema: `urn:magento:module:Magento_Widget:etc/widget.xsd`. After merging, every widget needs `class`,
  `label` and `description`, and every `container` at least one `template`.

## Example

A widget that lists FAQ questions. `etc/widget.xml`:

```xml
<?xml version="1.0"?>
<widgets xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_Widget:etc/widget.xsd">
    <widget id="vendor_faq_questions" class="Vendor\Module\Block\Widget\Questions">
        <label translate="true">FAQ Questions</label>
        <description translate="true">List of FAQ questions</description>
        <parameters>
            <parameter name="title" xsi:type="text" visible="true" sort_order="10">
                <label translate="true">Title</label>
            </parameter>
            <parameter name="limit" xsi:type="text" visible="true" required="true" sort_order="20">
                <label translate="true">Number of Questions</label>
                <value>5</value>
            </parameter>
            <parameter name="show_answers" xsi:type="select" visible="true" sort_order="30"
                       source_model="Magento\Config\Model\Config\Source\Yesno">
                <label translate="true">Show Answers</label>
            </parameter>
            <parameter name="answer_length" xsi:type="text" visible="true" sort_order="40">
                <label translate="true">Answer Length</label>
                <description translate="true">Number of characters. Leave empty to show the full answer.</description>
                <depends>
                    <parameter name="show_answers" value="1"/>
                </depends>
            </parameter>
            <parameter name="template" xsi:type="select" visible="true" required="true" sort_order="50">
                <label translate="true">Template</label>
                <options>
                    <option name="default" value="Vendor_Module::widget/questions/list.phtml" selected="true">
                        <label translate="true">List</label>
                    </option>
                    <option name="accordion" value="Vendor_Module::widget/questions/accordion.phtml">
                        <label translate="true">Accordion</label>
                    </option>
                </options>
            </parameter>
        </parameters>
        <containers>
            <container name="content">
                <template name="list" value="default"/>
                <template name="accordion" value="accordion"/>
            </container>
            <container name="sidebar.additional">
                <template name="list" value="default"/>
            </container>
        </containers>
    </widget>
</widgets>
```

The block class must implement `Magento\Widget\Block\BlockInterface` and be declared in a `widget.xml`; for any other
class, the
`{{widget}}` directive renders nothing. The parameter values arrive as block data, so `$block->getData('limit')` returns
the "Number of Questions" value:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Block\Widget;

use Magento\Framework\View\Element\Template;
use Magento\Widget\Block\BlockInterface;

class Questions extends Template implements BlockInterface
{
    protected $_template = 'Vendor_Module::widget/questions/list.phtml';

    public function getLimit(): int
    {
        return max(1, (int) $this->getData('limit'));
    }
}
```

Inserted into a CMS page, the widget becomes a directive with the parameter values as attributes:

```text
{{widget type="Vendor\Module\Block\Widget\Questions" title="Shipping" limit="5" show_answers="1" template="Vendor_Module::widget/questions/list.phtml"}}
```

On the storefront, the directive is replaced by the output of the block, rendered with the selected template. The two
templates of the example aren't shown here; [Widgets](/docs/{{version}}/widgets#content-the-template) builds a complete
widget with its template. Parameter values are merchant input, so escape them in the template like any other value.
In a Hyvä theme, the templates must work without Luma JavaScript; see
[Widgets in Luma and Hyvä](/docs/{{version}}/widgets#content-widgets-in-luma-and-hyvä).

Widget output is part of the page that contains it, and the full page cache stores it with the page. If the widget
shows data that changes, such as products or questions, implement `Magento\Framework\DataObject\IdentityInterface` in
the block and return the cache tags of that data from `getIdentities()`. The page cache adds them to the page, so
cleaning a tag when the data is saved also cleans the page.

## Reference

### widgets

The root element. Contains any number of `widget` elements.

### widget

Contains `label`, `description`, `parameters` and `containers`, each at most once and in any order.

| Attribute | Required | Description |
|-----------|----------|-------------|
| `id` | yes | Unique widget id, a valid XML name (`xs:ID`). |
| `class` | yes, after merging | Block class; must implement `Magento\Widget\Block\BlockInterface`. It becomes the `type` of the directive. |
| `is_email_compatible` | no | `true` makes the widget available in the editor of newsletter templates and the newsletter queue. |
| `placeholder_image` | no | Image the editor shows in place of the widget, as `Vendor_Module::images/file.png`. |
| `ttl` | no | Integer. Don't set it: core sets it on some widgets, but the widget configuration reader of Mage-OS 4.2 ignores it. |

`label` (name in the widget type list) and `description` (text below it) are required after merging. Both take
`translate="true"`.

### parameters and parameter

`parameters` contains one or more `parameter` elements: the fields of the widget form. Each
`parameter` contains an optional `label`, `description` and `depends`, in this order, followed by elements that depend
on its type.

| Attribute | Required | Description |
|-----------|----------|-------------|
| `name` | yes | Data key of the value on the block, for example `limit`. A parameter named `template` sets the block's template, see [Templates](#content-templates). |
| `xsi:type` | yes | Parameter type, see the next table. |
| `required` | no | Any value except `false` makes the field required. |
| `visible` | no | `true` (default) shows the field in the form; any other value, such as `false`, hides it. |
| `sort_order` | no | Integer position in the form. |

| `xsi:type` | Form field | Type-specific content |
|------------|------------|-----------------------|
| `text` | Text input | Optional `<value>`: the default value. |
| `select` | Dropdown | `<options>` with `option` elements, or a `source_model` attribute with a class that has `toOptionArray()`, such as `Magento\Config\Model\Config\Source\Yesno`. |
| `multiselect` | Multi-select | Like `select`. |
| `block` | Custom renderer, for example an entity chooser | A required `<block class="...">` with an optional `<data>` that passes `item` elements to the renderer. Core example: `Magento\Cms\Block\Adminhtml\Block\Widget\Chooser` in the CMS Static Block widget. See [Chooser parameters](#content-chooser-parameters). |
| `conditions` | Rule conditions | A required `class` attribute, for example `Magento\CatalogWidget\Block\Product\Widget\Conditions` in the Catalog Products List widget. |

There is no boolean type. For a Yes/No field, use a `select` with the source model
`Magento\Config\Model\Config\Source\Yesno`, as `show_answers` in the example does.

### depends

Child of `parameter`. Contains `parameter` elements; the field is shown only when the other parameters have the given
values.

| Attribute (of `depends/parameter`) | Required | Description |
|-----------|----------|-------------|
| `name` | yes | Name of the other parameter. |
| `value` | yes | Value it must have. |

### options and option

`options` is a child of a `select` or `multiselect` parameter and contains one or more `option` elements. Each
`option` contains a required `label`.

| Attribute | Required | Description |
|-----------|----------|-------------|
| `name` | yes | Option name, unique in the parameter. Container templates refer to it. |
| `value` | yes, after merging | Stored value, for a `template` parameter the template path. |
| `selected` | no | `true` makes the option the default. |

### containers, container and template

`containers` contains one or more `container` elements: the layout containers that a widget instance (Content > Widgets)
can be placed in. Each `container` contains one or more `template` elements.

| Attribute (of `container`) | Required | Description |
|-----------|----------|-------------|
| `name` | yes | Name of a layout container, for example `content` or `sidebar.additional`. |

| Attribute (of `template`) | Required | Description |
|-----------|----------|-------------|
| `name` | yes | Key of the entry, unique in the container. |
| `value` | yes | `name` of an `option` of the widget's `template` parameter. |

## Templates

The `template` parameter is a normal `select` parameter whose option values are template paths. Its selected value is
passed to the block as `template`, which replaces the block's default `$_template`.

- In the editor, the merchant picks any option of the `template` parameter.
- For a widget instance, the Template field lists only the options that the chosen container allows: Mage-OS looks up
  the `template` entries of that `container` and resolves each `value` to the option with that `name`. In the example,
  the `content` container offers both templates, `sidebar.additional` only the list.
- Without `<containers>`, a widget instance can be placed in every container that has a `label` in the layout of any
  theme, including the header and footer, and all template options are offered. List the containers your templates
  are made for.

Use `Vendor_Module::` paths in option values. A path without a module prefix, like `widget/static_block/default.phtml`
in `Magento_Cms`, is resolved relative to the module of the block class.

## Chooser parameters

A parameter of type `block` renders its form field with the class in `<block>`; the widget configuration keeps it as
the parameter's `helper_block`. Core ships choosers that open a grid or tree and store the ID of what the merchant
picks:

| Chooser class (`<block class="...">`) | Picks | Stored value |
|---------------------------------------|-------|--------------|
| `Magento\Catalog\Block\Adminhtml\Product\Widget\Chooser` | Product | `product/<id>`, or `product/<id>/<category id>` when a category of the chooser's tree was selected first |
| `Magento\Catalog\Block\Adminhtml\Category\Widget\Chooser` | Category | `category/<id>` |
| `Magento\Cms\Block\Adminhtml\Block\Widget\Chooser` | CMS block | The block ID |
| `Magento\Cms\Block\Adminhtml\Page\Widget\Chooser` | CMS page | The page ID |

To let the merchant limit the FAQ widget to one product, add this parameter to `<parameters>` of the example. The
`button` item of `<data>` sets the label of the button:

```xml
<parameter name="product_id" xsi:type="block" visible="true" sort_order="25">
    <label translate="true">Product</label>
    <description translate="true">Show only the questions about this product.</description>
    <block class="Magento\Catalog\Block\Adminhtml\Product\Widget\Chooser">
        <data>
            <item name="button" xsi:type="array">
                <item name="open" xsi:type="string" translate="true">Select Product...</item>
            </item>
        </data>
    </block>
</parameter>
```

The block turns the stored value into an ID:

```php
public function getProductId(): ?int
{
    $parts = explode('/', (string) $this->getData('product_id'));

    return $parts[0] === 'product' && isset($parts[1]) ? (int) $parts[1] : null;
}
```

In the widget form of the editor, **Select Product...** opened a product grid with a category tree. After a click on
"Simple Product 2", the field showed the product name and the directive got `product_id="product/2"`. On the
storefront, `getProductId()` returned 2. The directive keeps only the ID, so check that the product still exists
before you use it.

## Widgets in Page Builder content

A CMS page or block edited with Page Builder takes a widget in three places. All three were tested with the FAQ widget
of the example and the product chooser above, on Mage-OS 4.0.0 with Luma, and rendered the widget with its frontend
template on the storefront:

- **Text** element: the editor toolbar of the element has an **Insert Widget** button. It opens the **Insert Widget**
  form and inserts the directive into the text. The stage shows the widget as a placeholder with the widget's label.
- **HTML Code** element: **Insert Widget...** above the code field appends the directive to the code. The stage shows
  the directive as text.
- **CMS Widget** element of `MageOS_PageBuilderWidget`, which Mage-OS adds to Page Builder: the element has the widget
  form in its settings and shows a preview of the widget on the stage. The preview needs `previewTemplates` in
  `widget.xml`, under the schema of that module; see
  [Declare the preview of your own widget](/docs/{{version}}/mage-os-module-page-builder-widget-and-template-import-export#content-declare-the-preview-of-your-own-widget).
  For the example, with one preview template for both options:

```xml
<previewTemplates>
    <previewTemplate name="Vendor_Module::widget/questions/list.phtml" xsi:type="string">Vendor_Module::widget-preview/questions.phtml</previewTemplate>
    <previewTemplate name="Vendor_Module::widget/questions/accordion.phtml" xsi:type="string">Vendor_Module::widget-preview/questions.phtml</previewTemplate>
</previewTemplates>
```

> **Warning**
> In Mage-OS 4.0.0 to 4.2.0 (`mage-os/module-page-builder-widget` 1.5.0), the CMS Widget element drops a widget that
> has no preview template, in developer mode: the build request returns `null` for the directive, the stage shows
> "Widget preview not available", and the page is saved with an empty element
> ([module-page-builder-widget#23](https://github.com/mage-os/module-page-builder-widget/issues/23)). In default and
> production mode the widget is kept without a preview. Declare `previewTemplates` as above, or use a Text or HTML Code
> element. The [fix on `master`](https://github.com/mage-os/module-page-builder-widget/pull/24) is unreleased. It keeps
> the widget without a preview.

A widget with `previewTemplates` only validates while `MageOS_PageBuilderWidget` is enabled, because the
`Magento_Widget` schema doesn't know the element.

> **Warning**
> In Mage-OS 4.0.0 to 4.2.0, the CMS Widget element saves the first option of every `select` parameter that has a
> `source_model` ([module-page-builder-widget#25](https://github.com/mage-os/module-page-builder-widget/issues/25)):
> **Show Answers** set to "No" was saved as `show_answers="1"`. Use a Text or HTML Code element for such widgets. The
> [fix on `master`](https://github.com/mage-os/module-page-builder-widget/pull/26) is unreleased. It keeps the selected
> option, but doesn't correct widgets that were already saved.

## Related pages

- [Widgets](/docs/{{version}}/widgets): create and place a widget step by step.
- [Layout XML](/docs/{{version}}/layout_xml): containers and their labels.
- [system.xml](/docs/{{version}}/system_xml): source models.
- [Layouts, blocks and templates](/docs/{{version}}/layouts-blocks-and-templates)
- [Cache management](/docs/{{version}}/cache-management)
