---
description: Install Catalog Data AI on Mage-OS 4.2, generate a missing product description with OpenAI and review it before saving it to the catalog.
keywords: Mage-OS Lab, MageOS_CatalogDataAI, OpenAI, product descriptions, attribute extraction, mageosEnrichProductProcessor
---

# Catalog Data AI

[TOC]

`MageOS_CatalogDataAI` generates product text and extracts attribute values
from existing product data. For example, an editor can generate a short
description for a product, check the draft and approve it in the Admin.
Catalog Data AI is an optional
[Mage-OS Lab module](https://mage-os.org/labs/?project=module-catalog-data-ai).
This guide covers
[version 2.0.7](https://github.com/mage-os-lab/module-catalog-data-ai/releases/tag/2.0.7)
on Mage-OS 4.2.0.

## Before you install

> **Warning**
> Test 2.0.7 on a disposable store first. On Mage-OS 4.2.0 in default mode,
> enabling the module broke the **Content > Pages** and **Blog > Posts**
> grids. Turning off AI generation in the configuration left both grids
> broken. Disabling the module and flushing the cache restored them.

In this release, the module's `etc/adminhtml/di.xml` replaces the collection
list for `Magento\Framework\View\Element\UiComponent\DataProvider\CollectionFactory`
with its three grids. Check **Content > Pages** before and after installation.
If you see `Not registered handle cms_page_listing_data_source`, stop the
rollout. Restore the previous deployment and database together if needed.

We tested single-field and batch generation with local test clients. We
also sent a request through RabbitMQ and approved the result in the Admin.
These checks did not contact OpenAI.

## Install the module

Run these commands from the project root on a development store.

```bash
composer require mage-os/module-catalog-data-ai:2.0.7
bin/magento module:enable MageOS_CatalogDataAI
bin/magento setup:upgrade
bin/magento cache:flush
bin/magento module:status MageOS_CatalogDataAI
bin/magento queue:consumers:list
```

Look for `MageOS_CatalogDataAI : Module is enabled` and the consumer
`mageosEnrichProductProcessor`. Generation is off until you configure it.

If you used the old `catalog_ai/` configuration paths, `setup:upgrade`
moves saved database values to `ai_integration/catalog_ai/`. At each scope,
an existing value at the new path wins. Update deployment scripts,
environment variables and locked configuration separately.

## Check what leaves the store

The module uses its own OpenAI client and API key. Calls bypass the
provider settings and token usage report in `MageOS_AiBase`.

- **Text generation.** The client sends the system prompt, the resolved
  field instructions and shared product context. Even a prompt that only
  mentions `{{name}}` can send other populated attributes marked searchable
  or visible on the storefront. Check both flags on custom attributes.
- **Length limit.** Under **Advanced Settings**, **Product Context Max Value
  Length** limits each context value to 500 characters by default. Zero
  disables truncation. Values inserted directly into prompts through
  `{{attribute_code}}` bypass that limit.
- **Extraction.** The request includes the resolved extraction prompt and
  the rule's source values. Check the source attributes separately.

The review table `mageos_catalogai_product_enrichment` stores resolved
prompts, generated values, edits and decisions. Restrict access to the
table, backups and review screen accordingly.

## Generate and review one description

Use a test store with synthetic products. Before enabling generation,
create a simple product named **Canvas daypack** with SKU `demo-daypack`.
Leave **Short Description** empty and save the product.

### Configure the provider and prompt

1. At **Default Config** scope, open **Stores > Configuration > Services >
   AI Integration > AI Data Enrichment > Settings**. Enter the **OpenAI API
   key** and the organization and project IDs for your account as needed.
   Save the configuration. The module stores the key encrypted.
2. Reopen **Settings** and select an **OpenAI API Model** that supports
   chat completions with structured outputs. The dropdown lists the
   account's models after the credentials are saved.
3. Keep **Enrichment Cache** set to **Yes**. Change **Approval Workflow**
   from the default **Auto-Approve (apply immediately)** to
   **Require Approval (hold for review)**.
4. Under **Product Fields Auto-Generation > Attribute Prompts**, keep only
   the `short_description` row for this test. Enter
   `Write one sentence about {{name}}. Use only the supplied facts.`
5. Set **Enabled** to **Yes** and save the configuration. Refresh the
   configuration cache if prompted.

> **Warning**
> Turning off **Enrichment Cache** applies generated text directly to the
> product, even if you previously selected **Require Approval**. Keep the
> cache on throughout the test.

### Process the product

Go to **Catalog > Products**, note the product ID, select only
`demo-daypack` and choose
**Actions > AI Enrich(Safe)**. Confirm the action. The success message
means the product was queued. If no worker is already running and the
test queue has one message, process it from the project root.

```bash
bin/magento queue:consumers:start mageosEnrichProductProcessor --max-messages=1
```

1. Open **Catalog > AI Enrichment Review**. Look for a **Pending** row
   with the product ID and `short_description`. The product field should
   still be empty.
2. Check the generated text, the store and the current product value.
   Approval writes to that store even if someone edited the field after
   generation. Select the row, choose **Actions > Approve Selected** and
   confirm with **OK**.
3. Check that the row is **Applied** and reopen the product in the same
   scope. **Short Description** should contain the approved text.

To change a draft before applying it, edit **Applied Value** on the
review form, set **Status** to **Approved** and save.

## Choose when to generate content

Automatic generation runs when a product is new and the module has an
API key. With **Asynchronous enrichment** off, the product save waits for
the provider. With it on, the module queues work after the save commits.
Saving an existing product again does not trigger generation.

All three product grid actions use the queue regardless of that setting.

| Action | Effect |
| --- | --- |
| **AI Enrich(Safe)** | Fills only null or empty string values. |
| **AI Enrich** | Can replace existing values in configured fields. |
| **AI Extract Attributes** | Always holds new results for review. |

Export the original values before using **AI Enrich**. In both tests,
safe mode preserved a manual edit. Overwrite mode restored the approved
text when the inputs matched the cached result. In the batch test, the
edit also changed the product context, so the module requested a new
draft and held it for review.

Both `mageos.product.enrich` and `mageos.product.extract` go to
`mageos.product.enrich.queue`. Run `mageosEnrichProductProcessor` through
the standard `consumers_runner` cron job or a supervised worker. The module
declares no cron job or CLI command of its own.

### If a field stays empty

- Check the queue worker and the review grid first. A pending or denied
  result can be reused on the same product. Flushing the Magento cache
  leaves review rows in the database.
- Check the attribute prompts for the product's store view. A default
  mask can fill a metadata field before generation, so the safe action
  skips it. Check the saved value before changing any masks.
- Check matching **Catalog > AI Prompt Rules**. The highest-priority
  active match for the store and product overrides the configured prompt.
  The target must still have a row in **Attribute Prompts**. Use
  **Preview for SKU** and **Preview Prompt** to see placeholder values
  without saving the rule or calling OpenAI.

## Manage access and extraction rules

Under **System > Permissions > User Roles**, grant **AI Integration Section**
(`Magento_Backend::ai_integration`) only to administrators who can manage
all settings in that section. It can include other modules' settings.
The Catalog permissions **AI Enrichment Review**, **AI Prompt Rules** and
**AI Extraction Rules** are separate. Reviewers can write to products
by approving results.

To extract a material from a product description, create a rule under
**Catalog > AI Extraction Rules**. Choose `description` under **Source
Attributes**. Enter the code of an existing material attribute under
**Target Attribute Code** and ask for one material in **Extraction Prompt**.
For a dropdown, map answers to option IDs in **Value Mapping (JSON)**.
For example, use `{"Canvas":"42"}` if Canvas has option ID 42. Save and
enable the rule. Run **AI Extract Attributes** on one product and verify
the mapped value in **AI Enrichment Review** before approving it.

## Extend the module

Use constructor arguments in your module's `etc/di.xml` to customize
`MageOS\CatalogDataAI\Model\Product\Enricher`. Its interfaces live under
`MageOS\CatalogDataAI\Api`.

- Supply a `ProductContextBuilderInterface` as `contextBuilder` to limit
  shared context to approved attributes. Audit prompt placeholders and
  extraction rules separately.
- Supply an `AiClientInterface` as `aiClient` to implement
  `generate()` for one field at a time. Implement `BatchAiClientInterface`
  to generate multiple fields in one call. Missing or empty results fall
  back to `generate()`. Extraction uses `Model\OpenAiClient` directly.
- Use `EnrichmentRepositoryInterface::getList()` to read review records.
  Filter by product and store. The module can reuse raw generated text
  across products with matching inputs, but each has its own decision.

## Stop generation and restore values

Set **Enabled** to **No** and refresh the configuration cache to stop new
requests. Already queued work can still run. Pause the consumer first if
you need to prevent further provider calls, including any automatic
restart by cron or a process supervisor. Check the queue before resuming.

Deny pending drafts you no longer want. Deleting a review or disabling
the module leaves applied product values in place. Restore the original
values from your export in the affected store views.

## Related pages

- [Mage-OS modules](/docs/{{version}}/mage-os-modules)
- [AI Base and Automatic Translation modules](/docs/{{version}}/mage-os-module-ai-base-and-automatic-translation)
- [Message queues](/docs/{{version}}/message-queues)
- [di.xml](/docs/{{version}}/di_xml)
