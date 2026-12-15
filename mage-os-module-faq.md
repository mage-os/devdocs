---
description: MageOS_Faq adds an FAQ Manager, a widget, a Page Builder element and FAQPage JSON-LD to Mage-OS 4.2.0. Table, widget, extension points and removal.
keywords: Mage-OS, MageOS_Faq, FAQ, FAQPage, JSON-LD, widget, Page Builder, structured data, FAQ Manager
---

# MageOS_Faq module

[TOC]

`MageOS_Faq` (package `mage-os/module-faq`, version 1.1.0 in Mage-OS 4.0.0 to 4.2.0) manages FAQ entries and shows them
on the storefront. It adds an FAQ Manager to the Admin, a widget and a Page Builder element that render a group of
entries, and a matching `FAQPage` JSON-LD block. It depends on [MageOS_Seo](/docs/{{version}}/mage-os-module-seo), which
holds the FAQ source pool and the menu, and the FAQs reach the `llms` documents of
[MageOS_Aeo](/docs/{{version}}/mage-os-module-aeo) through that pool. The repository is
[mage-os/module-faq](https://github.com/mage-os/module-faq).

## Status after installation

The module is enabled and has no configuration section:

```bash
bin/magento module:status MageOS_Faq
```

```text
MageOS_Faq : Module is enabled
```

Nothing shows on the storefront until you create FAQ entries and place the widget. The `FAQPage` JSON-LD follows the
structured data switch of MageOS_Seo (`mageos_seo_general/structured_data/enabled`). With that setting at `0`, the test
page still showed the questions and had no `FAQPage` node.

## Configuration

There are no `system.xml` or `config.xml` settings. The FAQs live in the FAQ Manager, under **Marketing > SEO > FAQ
Manager** (`mageos_faq/faq/index`, ACL `MageOS_Faq::faq`, below `MageOS_Seo::seo` in the role editor). The grid has the
columns ID, Group Identifier, Store, Question, Sort Order, Active and Action, the button **Add New FAQ**, a keyword
search and mass actions to delete, enable and disable. The form has these fields:

| Field | Meaning |
|-------|---------|
| Group Identifier | Lowercase letters, digits, `-` and `_`, up to 128 characters. Entries with the same identifier form a group. |
| Store | A store view, or all store views (store ID 0) |
| Question | Up to 512 characters |
| Answer | Text |
| Sort Order | Entries of a group are listed by this number |
| Active | An inactive entry isn't shown |

An identifier outside the allowed characters is refused, in the form and in code. Saving `Bad Group!` through the
repository threw `CouldNotSaveException`: "The FAQ group identifier can only contain lowercase letters, digits, - and _,
up to 128 characters."

To update several rows, select them in the grid and choose **Actions**.
**Disable**, **Enable** and **Delete** each changed the selected test
entry on 4.2.0. The grid reported how many entries it changed.

### Show a group

Place the widget **SEO FAQ List** (`mageos_faq_list`) in a CMS page or block, with the group and an optional heading:

```text
{{widget type="MageOS\Faq\Block\Widget\FaqList" identifier="shipping" heading="Shipping questions"}}
```

On the test store, a CMS page with this directive rendered plain `<details>` elements, with no JavaScript:

```html
<div class="mageos-faq">
    <h2 class="mageos-faq__heading">Shipping questions</h2>
    <details class="mageos-faq__item">
        <summary class="mageos-faq__question">How long does shipping take?</summary>
        <div class="mageos-faq__answer">Two to four working days.</div>
    </details>
</div>
```

and, at the end of the body, one JSON-LD script with the same questions:

```json
{"@context":"https://schema.org","@type":"FAQPage","mainEntity":[{"@type":"Question","name":"How long does shipping take?","acceptedAnswer":{"@type":"Answer","text":"Two to four working days."}}]}
```

The Page Builder element **FAQ** stores the same directive in a `<div data-content-type="mageos_faq">`. It is available
when `Magento_PageBuilder` is enabled. In Page Builder, drag **FAQ** from
**Add Content** into a row. Open **Edit**, choose **FAQ Group**, optionally
set a heading and save. On 4.2.0 the stage showed **Group: shipping**.
Check the actual answers on the storefront. The CSS classes are
`mageos-faq`, `mageos-faq__heading`, `__item`, `__question` and `__answer`.

Keep the widget outside any parent block that caches its own HTML.
With a parent `cache_lifetime` of 900, the second request reused the
answers without registering the group for JSON-LD. Saving a new answer
left the old text in the parent block.

The built-in full page cache works differently. A shared group on two
store views showed the global question and each view's own question.
After warming both pages, saving the shared answer through the repository
made the next request a cache miss on each view. Both the HTML and the
`FAQPage` JSON-LD showed the new answer. The next requests were hits.

## CLI commands, cron jobs and tables

The module has no console command, cron job, queue or web API route. It stores its data in one table:

| Table | Columns |
|-------|---------|
| `mageos_faq` | `entity_id`, `identifier`, `store_id`, `question`, `answer`, `sort_order`, `is_active`, `updated_at` |

`store_id` references `store` and cascades on delete. A full-text index covers `question`, `answer` and `identifier`.

Cache identities: a page that shows a group carries the cache tag `mageos_faq_group_<identifier>`. Saving or deleting an
entry purges the tag of its group, so only the pages that show it are purged.

## How to extend it

Everything in `MageOS\Faq\Api` is `@api`: `FaqRepositoryInterface`, `FaqCollectorInterface` and `Data\FaqInterface`. The
model dispatches `mageos_faq_save_after` and `mageos_faq_delete_after`. `FaqInterface` is extensible through
`etc/extension_attributes.xml`.

### Example: read and write entries through the repository

`FaqInterface` has no DI preference, so create a new entry with `MageOS\Faq\Model\FaqFactory`, not
`Api\Data\FaqInterfaceFactory`. Saving and listing worked in a script on the test store. `setIsActive()` takes a bool.

```php
<?php

declare(strict_types=1);

use Magento\Framework\Api\SearchCriteriaBuilder;
use Magento\Framework\Api\SortOrderBuilder;
use MageOS\Faq\Api\FaqRepositoryInterface;
use MageOS\Faq\Model\FaqFactory;

// Inside a class, inject these. Here: $om is the object manager of a bin/magento script.
$repo = $om->get(FaqRepositoryInterface::class);

$faq = $om->get(FaqFactory::class)->create();
$faq->setIdentifier('shipping')
    ->setStoreId(0)
    ->setQuestion('How long does shipping take?')
    ->setAnswer('Two to four working days.')
    ->setSortOrder(10)
    ->setIsActive(true);
$repo->save($faq);

$criteria = $om->get(SearchCriteriaBuilder::class)
    ->addFilter('identifier', 'shipping')
    ->addFilter('is_active', 1)
    ->setSortOrders([$om->get(SortOrderBuilder::class)->setField('sort_order')->setAscendingDirection()->create()])
    ->create();
$results = $repo->getList($criteria);
echo $results->getTotalCount();
```

`save()` throws `CouldNotSaveException`, `getById()` throws `NoSuchEntityException`, and `delete()` throws
`CouldNotDeleteException`.

### Example: an FAQ source from somewhere else

To serve FAQs from another place, implement `MageOS\Seo\Api\FaqSourceProviderInterface` and add it to the source pool.
The `llms` documents of MageOS_Aeo read the same pool, so the new group can be picked under **FAQ Groups** there. The
table source of this module is registered the same way. A throwaway module `Docs_FaqExample` held this class:

```php
<?php

declare(strict_types=1);

namespace Docs\FaqExample\Model;

use MageOS\Seo\Api\FaqSourceProviderInterface;

class StaticFaqSource implements FaqSourceProviderInterface
{
    public function getFaqs(string $identifier, int $storeId): array
    {
        if ($identifier !== 'warranty') {
            return [];
        }

        return [
            ['question' => 'How long is the warranty?', 'answer' => 'Two years.'],
        ];
    }

    public function getIdentifiers(): array
    {
        return ['warranty'];
    }
}
```

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <type name="MageOS\Seo\Api\FaqSourcePoolInterface">
        <arguments>
            <argument name="sources" xsi:type="array">
                <item name="docs_static" xsi:type="object">Docs\FaqExample\Model\StaticFaqSource</item>
            </argument>
        </arguments>
    </type>
</config>
```

The module's `module.xml` lists `MageOS_Seo` and `MageOS_Faq` in its `<sequence>`. With `mageos_aeo/llms_txt/faq_groups`
set to `shipping,warranty` and `bin/magento seo:rebuild -g llms`, `/llms.txt` listed the three questions of both groups.
The FAQ widget lists only groups of the FAQ table, so a source like this one feeds the `llms` documents, not the widget.

Layout: the block `mageos_faq.json_ld` is in `before.body.end` (`view/frontend/layout/default.xml`). The Admin handles
are `mageos_faq_faq_index`, `mageos_faq_faq_edit` and `pagebuilder_mageos_faq_form`.

## Luma and Hyvä

The markup is plain `<details>` and `<summary>`, so the widget needs no theme code. Magento's LESS reset hides the
browser triangle of `summary` on Luma and Blank, and the module's `_module.less` restores it for
`.mageos-faq__question`. On Mage-OS 4.1.0 with a child of `Hyva/default` 1.5.7, the triangle was visible and
the questions opened and closed without a compatibility module. Hyvä doesn't compile the module's LESS.
Add any extra styling in the theme. See
[Widgets in Luma and Hyvä](/docs/{{version}}/widgets#content-widgets-in-luma-and-hyvä).

## Turn it off or remove it

`MageOS_Faq` can be disabled on its own, as no module depends on it:

```bash
bin/magento module:disable MageOS_Faq
bin/magento setup:upgrade
bin/magento cache:flush
```

**Warning:** on the test store, `setup:upgrade` with the module disabled dropped the table `mageos_faq`, and enabling
the module again created an empty one. Back up the table before you disable the module:

```bash
warden env exec -T db mysqldump -umagento -pmagento magento mageos_faq > mageos_faq.sql
```

With the module disabled, a CMS page that holds the widget directive still returned HTTP 200 and showed no questions and
no `FAQPage` node. The setting `mageos_aeo/llms_txt/faq_groups` kept its value. After the rows were restored from the
dump, the page showed the questions again. If retiring the FAQ feature, remove its widgets from your content before
disabling the module.

## Known problems

- **No preference for `FaqInterface`.** ([module-faq#9](https://github.com/mage-os/module-faq/issues/9))
  `Api\Data\FaqInterfaceFactory::create()` fails with "Cannot instantiate interface MageOS\Faq\Api\Data\FaqInterface".
  Use `MageOS\Faq\Model\FaqFactory`.
- **Disabling the module drops the table.** See above.
