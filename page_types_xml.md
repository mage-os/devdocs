---
description: page_types.xml reference for Mage-OS. Offer a storefront page of your module in the Specified Page list of widget instances in the Admin.
keywords: Mage-OS, page_types.xml, page type, widget instance, Specified Page, layout handle, Content > Widgets
---

# page_types.xml

[TOC]

`etc/frontend/page_types.xml` names storefront pages for the Admin. Its only use in Mage-OS is the **Page** list of
a widget instance: in **Content > Widgets**, a layout update with **Display on: Specified Page** offers one entry per
page type, and the widget is then added to the page with that layout handle. Without a page type, a module's page
can't be chosen there. `Magento\Framework\View\Layout\PageType\Config` reads the files for
`Magento\Widget\Block\Adminhtml\Widget\Instance\Edit\Chooser\Layout`, which renders the list.

## Location and merging

- Path: `<module>/etc/frontend/page_types.xml`. Only the `frontend` area is read; an `etc/page_types.xml` was ignored
  on the test store.
- Files merge by type `id`.
- The merged file is cached in the `config` cache as `page_types_config`. Run `bin/magento cache:clean config` after a
  change.
- Schema: `urn:magento:framework:View/Layout/etc/page_types.xsd`.

## Example

The FAQ page of a module with the route `vendorfaq` (see [routes.xml](/docs/{{version}}/routes_xml)) and the action
`index/index`. `etc/frontend/page_types.xml`:

```xml
<?xml version="1.0"?>
<page_types xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
            xsi:noNamespaceSchemaLocation="urn:magento:framework:View/Layout/etc/page_types.xsd">
    <type id="vendorfaq_index_index" label="FAQ Page"/>
</page_types>
```

After `bin/magento cache:clean config`, the page list of the widget instance form had 97 entries instead of 96, with
`vendorfaq_index_index` labelled "FAQ Page", sorted by label among the core pages such as `contact_index_index`
("Contact Us Form" from `Magento_Contact`).

## Reference

### page_types

The root element. Contains one or more `type` elements.

### type

Has no content.

| Attribute | Required | Description |
|-----------|----------|-------------|
| `id` | yes | Layout handle of the page: `<route id>_<controller>_<action>`, see [Layout XML](/docs/{{version}}/layout_xml). Must be a valid XML ID, so it can't start with a digit. |
| `label` | yes | Name shown in the Admin. Mage-OS translates it. |

Everything on this page was run on Mage-OS 4.0.0 in developer mode. Mage-OS 4.1.0 and 4.2.0 don't change the code that
reads `page_types.xml`.

## Related pages

- [widget.xml](/docs/{{version}}/widget_xml)
- [Layout XML](/docs/{{version}}/layout_xml)
- [routes.xml](/docs/{{version}}/routes_xml)
