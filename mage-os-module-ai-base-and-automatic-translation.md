---
description: Configure AI providers and track token usage with MageOS_AiBase, translate products, categories and CMS content with MageOS_AutomaticTranslation.
keywords: Mage-OS, MageOS_AiBase, MageOS_AutomaticTranslation, AI, OpenAI, Anthropic, DeepL, Gemini, translation, token usage
---

# AI Base and Automatic Translation modules

[TOC]

Mage-OS 4.2.0 ships two AI modules that have no code in common:

- `MageOS_AiBase` (`mage-os/module-ai-base`) stores AI provider credentials, gives other modules one PHP client and
  records how many tokens each module uses. Mago requires `^1.0`. Run `composer show --locked mage-os/module-ai-base`
  to check your version. The examples below use 1.1.0.
- `MageOS_AutomaticTranslation` (`mage-os/module-automatic-translation`, version 2.4.3 in Mage-OS 4.2.0, 2.4.2 in
  4.1.0 and 2.4.0 in 4.0.0) translates products, categories and CMS content. It has its own engine settings (DeepL,
  OpenAI, Google Gemini) and does not use `MageOS_AiBase` in 4.0.0 to 4.2.0:
  nothing in its source refers to it, and its API keys are not shared with it.

Both modules only add Admin screens, CLI commands and cron jobs. They don't change the storefront.

## What the modules do

### MageOS_AiBase

- **Providers.** OpenAI, Anthropic, Google Gemini, Azure OpenAI, DeepSeek, OpenRouter, Opper, Hugging Face, Ollama, LM
  Studio, OpenCode Zen, a self-hosted OpenCode server and any OpenAI-compatible endpoint. An Admin user adds each one as
  a row under **Stores > Configuration > Mage-OS > AI Configuration**. API keys are stored encrypted.
- **One client.** `MageOS\AiBase\Api\AiClientFactoryInterface` returns an `AiClientInterface` with `complete()`,
  `chat()` and `streamChat()`. It is built on the Symfony AI platform library and translates options such as
  `max_tokens` and `tool_choice` for each provider.
- **Usage tracking.** Every call made through that client is logged with token counts (never prompts or answers) and
  shown under **Reports > Mage-OS AI > AI Token Usage** and by `bin/magento mageos:ai:usage`.

A fresh 4.1.0 installation has no provider configured, so AiBase does nothing until a module asks for a client. Only the
OpenAI and Anthropic bridges (`symfony/ai-open-ai-platform`, `symfony/ai-anthropic-platform`) are installed with it. The
other providers can be configured, but the built-in client and **Test Connection** work only after you install their
bridge package (for example `symfony/ai-ollama-platform`). The Admin form lists the missing packages next to the
provider buttons. AI Base 1.1.0 requires Symfony AI `^0.15`. When upgrading to Mage-OS 4.2.0, check that any extra
`symfony/ai-*-platform` packages in your project's `composer.json` allow that version.

### MageOS_AutomaticTranslation

- **Products.** A cron job (or `bin/magento mage-os:translate:products`) translates the selected text attributes of
  products into every store view where the module is enabled. A product is flagged with the store-view attributes
  `skip_translation` and `last_translation_date` and is not translated again until the flag is cleared or the
  retranslation period has passed.
- **Select attributes.** A second job translates the option labels of the chosen select and multiselect attributes.
- **Categories, CMS pages and blocks.** On 4.2.0 use **Translate** on the
  category form. On CMS pages and blocks, duplicate the content first.
  **Generate translations** opens a language and field selector.
  **Save & Translate** overwrites the selected fields on the current
  record. It does not create another language version.
- **Engines.** DeepL, OpenAI and Google Gemini. You can add an engine (see below).

### Automatic Translation 2.4.4

Mage-OS 4.2.0 ships with Automatic Translation 2.4.3.
[Version 2.4.4](https://github.com/mage-os/module-automatic-translation/releases/tag/2.4.4)
was released separately. Check which version your project uses with
`composer show --locked mage-os/module-automatic-translation`.

- **Product retries.** If a translation fails, the job finishes the other
  products and store views before reporting the failure to the CLI or cron.
  The job saves the translated text, `last_translation_date` and
  `skip_translation` in one transaction per product and store view. A failed
  save rolls back all three, so the product stays eligible for retry.
  Check `var/log/translate-product.log` for the SKU, store view and attribute.
  Fix the cause and run `bin/magento mage-os:translate:products` again or
  wait for the next scheduled run.

```text diagram=translation-retry
Automatic Translation 2.4.4     German       French
Shirt                            saved        saved
Mug                              rolled back  saved
Box                              saved        saved

Mug in German  →  text, last_translation_date and skip_translation roll back
Next run       →  retry that product and store view  →  save “Tasse”
```

- **DeepL.** The product job fetches the supported languages once and
  chooses the target language for each store view. If DeepL rejects a
  regional code as deprecated, the job retries once with the base language.
- **Gallery image alt text.** The job translates all nonblank labels for a
  product before writing any of them. A failed or empty translation leaves
  the labels unchanged. Existing images keep their store view position and
  visibility. New store view labels inherit both from the default scope.
  Gallery writes are separate from the product text transaction.
- **Page Builder.** In Text, Heading and HTML Code blocks, translating the
  link text in `<a href="/Sale">Sale</a>` leaves `/Sale` unchanged. The
  module preserves attributes, scripts, styles and HTML Code encoding.
  The Admin still translates widget fields such as `title` and preserves
  the widget type.

## Is it active after installation?

Both modules were enabled on the fresh 4.1.0 store and after the upgrade to 4.2.0.

```bash
bin/magento module:status MageOS_AiBase MageOS_AutomaticTranslation
```

```text
MageOS_AiBase : Module is enabled
MageOS_AutomaticTranslation : Module is enabled
```

Enabled does not mean working. AiBase needs a provider row, and AutomaticTranslation is off (**Enable** is `No` in every
scope) and has no engine selected, so no translation happens and no API call is made until you configure it.

## Configuration

### AI Base

Admin path: **Stores > Configuration > Mage-OS > AI Configuration** (section `mageos_ai`, ACL resource
`MageOS_AiBase::configuration`).

| Group | Field | Config path | Scope | Default |
|-------|-------|-------------|-------|---------|
| Services | Configured Services | `mageos_ai/services/configuration` | default, website, store view | none |
| Usage Tracking | Enable Usage Tracking | `mageos_ai/usage/enabled` | default | `1` |
| Usage Tracking | Raw Usage Retention (Days) | `mageos_ai/usage/retention_days` | default | `30` |
| Usage Tracking | Daily Usage Retention (Days) | `mageos_ai/usage/daily_retention_days` | default | `730` |
| Usage Tracking | Cleanup Cron Schedule | `mageos_ai/usage/cron_expr` | default | `0 3 * * *` |

`mageos_ai/services/configuration` holds one JSON object. Each key is a generated row id, and the value names the
provider code and its fields. Credentials are encrypted. This is how a row looks in `core_config_data` (the key is
replaced here):

```json
{"_1796057893883_883":{"openai":{"api_key":"<encrypted>","model":"gpt-5.4","_label":"Docs mock","_enabled":"1"}}}
```

Fields per provider, from the provider classes: OpenAI, Anthropic, Google Gemini, DeepSeek and OpenRouter take an API
key and a model. Azure OpenAI adds an endpoint. Ollama, LM Studio and OpenAI-compatible take a base URL. OpenCode Zen
and OpenCode Custom have their own URL, credential and model fields. **Test Connection** and the model refresh button
appear on a saved row. Changing a row's base URL or endpoint clears its saved key, so enter the key again.

To check a local Ollama installation, install `symfony/ai-ollama-platform`
and use a base URL reachable from the PHP process. On 4.2.0 with bridge
0.15.0, **Test Connection** returned `OK` and **Refresh Models** listed
11 locally installed models. With the services value locked in
`app/etc/env.php`, the model field was disabled. The two checks still
worked on the saved row.

The Cleanup Cron Schedule is validated: `bin/magento config:set mageos_ai/usage/cron_expr "not a cron"` is refused with
`The cleanup cron schedule "not a cron" is not a cron expression Magento can read`.

### Automatic Translation

Admin path: **Stores > Configuration > Services > AI Integration** (section `ai_integration`, group
`automatic_translation`). The module has no `config.xml`, so nothing has a default: an unset yes/no field reads as `No`
and the rest are empty.

| Field | Config path (below `ai_integration/automatic_translation/`) | Scope |
|-------|------|-------|
| Enable | `general/enable` | store view |
| Source language | `general/source_language` (a locale code such as `en_US`) | default |
| Destination language | the store view's `general/locale/code`, shown read-only | store view |
| Product text attributes to translate | `catalog/text_attribute_to_translate` | store view |
| Product select/multiselect attributes to translate | `catalog/select_attribute_to_translate` | store view |
| Enable periodic retranslation | `catalog/enable_periodic_retranslation` | store view |
| Retranslation period (in days) | `catalog/retranslation_period` | store view |
| Translate disabled products | `catalog/translate_disabled` | store view |
| Generate url rewrites in automatic translation | `catalog/enable_url_rewrite` | store view |
| Product translation cron expression | `catalog/product_translation_cron` | default |
| Select attributes translation cron expression | `catalog/select_attribute_translation_cron` | default |
| Engine | `translations_engine/engine` (the translator class name) | default |
| DeepL auth key | `translations_engine/deepl_auth_key` (encrypted) | default |
| OpenAI Organization ID | `translations_engine/openai_org_id` | default |
| OpenAI Api Key | `translations_engine/openai_api_key` (encrypted) | default |
| OpenAI Project ID | `translations_engine/openai_project_id` (encrypted) | default |
| OpenAI GPT model | `translations_engine/openai_model` | default |
| Gemini API key | `translations_engine/gemini_api_key` (encrypted) | default |
| Google Gemini model | `translations_engine/gemini_model` | default |

The model lists for OpenAI and Gemini are filled from the provider's API after you save a valid key, so they stay empty
without one. The key fields only appear for the selected engine.

Saving a cron expression (in the Admin or with `config:set`) also writes the path the cron system reads:

```text
crontab/translate_products/jobs/mageos_translate_products/schedule/cron_expr
crontab/translate_select_attributes/jobs/mageos_translate_select_attributes/schedule/cron_expr
```

Until you save an expression, the jobs have no schedule and never run (checked: no `mageos_translate_*` rows appear in
`cron_schedule`).

> **Warning**
> In Mage-OS 4.0.0 to 4.2.0, the two translation cron expression fields accept any text
> ([module-automatic-translation#84](https://github.com/mage-os/module-automatic-translation/issues/84)). A value such
> as `every hour` is saved, and from then on every schedule generation of the job's group fails, so the job is never
> scheduled again. Enter five space-separated fields, such as `0 * * * *`.

## CLI commands, cron jobs and database tables

| Command | What it does |
|---------|--------------|
| `bin/magento mageos:ai:usage` | Prints totals and a per-consumer table. Options: `--period=today\|month\|year` (default `month`), `--consumer=`, `--store=` (store id), `--format=table\|json`. |
| `bin/magento mage-os:translation:test -t "text" -l de_DE [-s en_US]` | Translates one string with the configured engine. |
| `bin/magento mage-os:translate:products` | Runs the product translation job once, in the foreground. |
| `bin/magento mage-os:translate:product-select-attribute-options` | Runs the select-option job once. |

`mageos:ai:usage` prints `AI usage tracking is disabled.` when tracking is off, `No usage recorded for this period.`
when the log is empty, and exits with an error for an unknown period (`week`) or store.

Cron jobs:

| Job | Group | Schedule |
|-----|-------|----------|
| `mageos_ai_usage_roll_up` | `default` | `mageos_ai/usage/cron_expr`, default `0 3 * * *` |
| `mageos_translate_products` | `translate_products` | `crontab/translate_products/.../cron_expr`, none by default |
| `mageos_translate_select_attributes` | `translate_select_attributes` | `crontab/translate_select_attributes/.../cron_expr`, none by default |

The roll-up job adds whole days of `mageos_ai_usage_log` that are older than the raw retention to
`mageos_ai_usage_daily`, deletes those raw rows and then deletes daily rows older than the daily retention. A test run
with a log row dated 40 days back produced one daily row and removed the raw row. The two translation groups are
declared in `cron_groups.xml` with `use_separate_process` set to `1`.

Without periodic retranslation, the product job translates at most 100 products per store view per run (newest first).
Two runs on the 1,200-product sample catalog flagged 100 and then 200 products. Run the command again, or let cron
repeat, until none are left.

With periodic retranslation enabled, version 2.4.3 in Mage-OS 4.2.0 runs two queries per store view. Each returns
up to 100 products, newest first. The first selects products with a missing or expired translation date. The second
selects products whose translation is still current but whose `skip_translation` flag is clear.

Tables (both from AiBase, both created by `setup:upgrade`): `mageos_ai_usage_log` (one row per call: service, model,
consumer, store id, input, output, total, cache and reasoning tokens, `streamed`, `failed`, `created_at`) and
`mageos_ai_usage_daily` (daily totals with a unique key on date, service, model, consumer and store).
AutomaticTranslation adds no tables. Its data patches create two product attributes, `skip_translation` and
`last_translation_date`, both store-view scoped, and move the old `automatic_translation/...` config paths to the new
ones. In version 2.4.0 (Mage-OS 4.0.0) the old rows stayed in `core_config_data`, with the API keys readable in plain
text. Version 2.4.1 adds the patch `DeleteLegacyConfigPaths`, which deletes them. On a store upgraded to 4.1.0 the patch
was applied and no `automatic_translation/%` rows were left. Version 2.4.2 only replaces the abandoned DeepL Composer
package `deeplcom/deepl-php` with `deepl/deepl-php`. The module writes its own log files,
`var/log/translate-product.log` and `var/log/translate-attribute.log`, when a translation fails.

## Admin screens and ACL

| Where | Route | ACL resource |
|-------|-------|--------------|
| Stores > Configuration > Mage-OS > AI Configuration | `adminhtml/system_config/edit/section/mageos_ai` | `MageOS_AiBase::configuration` |
| Reports > Mage-OS AI > AI Token Usage | `mageos_ai/usage/index` | `MageOS_AiBase::usage` |
| Test Connection, refresh models | `mageos_ai/service/test`, `mageos_ai/service/refreshModels` | `MageOS_AiBase::configuration` |
| Stores > Configuration > Services > AI Integration | `adminhtml/system_config/edit/section/ai_integration` | `Magento_Backend::ai_integration` |

The usage page shows the total, a per-day trend by consumer or by service, and a grid of single calls from the raw
retention window.

## Extend it

### Call an AI provider from your module

`MageOS\AiBase\Api\AiClientFactoryInterface` and the other interfaces under `MageOS\AiBase\Api` are marked `@api`. Ask
the factory for a client and name your module as the consumer, so its calls show up in the usage report:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Console;

use MageOS\AiBase\Api\AiClientFactoryInterface;
use Symfony\Component\Console\Command\Command;
use Symfony\Component\Console\Input\InputArgument;
use Symfony\Component\Console\Input\InputInterface;
use Symfony\Component\Console\Output\OutputInterface;

class Ask extends Command
{
    public function __construct(private readonly AiClientFactoryInterface $aiClientFactory)
    {
        parent::__construct();
    }

    protected function configure(): void
    {
        $this->setName('vendor:ai:ask')->addArgument('prompt', InputArgument::REQUIRED);
    }

    protected function execute(InputInterface $input, OutputInterface $output): int
    {
        $client = $this->aiClientFactory->create(consumer: 'Vendor_Module');
        $output->writeln($client->getServiceCode() . ' / ' . $client->getModel());
        $output->writeln($client->complete((string) $input->getArgument('prompt')));

        return Command::SUCCESS;
    }
}
```

Register it in `etc/di.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <type name="Magento\Framework\Console\CommandListInterface">
        <arguments>
            <argument name="commands" xsi:type="array">
                <item name="vendor_ai_ask" xsi:type="object">Vendor\Module\Console\Ask</item>
            </argument>
        </arguments>
    </type>
</config>
```

`create()` takes an optional provider code and uses the first configured row (with an installed bridge) otherwise. It
throws a `LocalizedException` when nothing is configured. Without a provider row this is what the command printed:

```text
No AI service configured. Configure one under Stores > Configuration > Mage-OS > AI Configuration.
```

Failures from a provider come back as the typed exceptions in `MageOS\AiBase\Exceptions` (`AiAuthenticationException`,
`AiRateLimitedException`, `AiTransientException`, `AiInvalidRequestException`, `AiContentFilteredException`,
`AiToolCallException`, and `AiRequestNotSentException`), all `LocalizedException` subclasses.

For conversations, build a request with `ChatRequestBuilderInterface` (`withSystemMessage()`, `withUserMessage()`,
`withTool()`, `withToolResult()`) and call `chat()` or `streamChat()`. `ChatResponseInterface` has `getText()`,
`getToolCalls()` and `getUsage()`.

### Let the Admin choose the service

Use `MageOS\AiBase\Model\Config\Source\ConfiguredServiceWithAutomatic` (or `ConfiguredService`, without the automatic
option) as the source model of a field. The stored value is the row id, or an empty string for "Automatic (first usable
service)":

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_Config:etc/system_file.xsd">
    <system>
        <section id="vendor_module" translate="label" type="text" sortOrder="900" showInDefault="1" showInWebsite="1"
                 showInStore="1">
            <label>Vendor AI example</label>
            <tab>general</tab>
            <resource>Magento_Config::config</resource>
            <group id="general" translate="label" type="text" sortOrder="10" showInDefault="1" showInWebsite="1"
                   showInStore="1">
                <label>General</label>
                <field id="ai_service" translate="label" type="select" sortOrder="10" showInDefault="1"
                       showInWebsite="1" showInStore="1">
                    <label>AI service</label>
                    <source_model>MageOS\AiBase\Model\Config\Source\ConfiguredServiceWithAutomatic</source_model>
                </field>
            </group>
        </section>
    </system>
</config>
```

Read the value and turn it into a client with `createById()`. This command also uses the request builder:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Console;

use Magento\Framework\App\Config\ScopeConfigInterface;
use MageOS\AiBase\Api\AiClientFactoryInterface;
use MageOS\AiBase\Api\ChatRequestBuilderInterface;
use Symfony\Component\Console\Command\Command;
use Symfony\Component\Console\Input\InputInterface;
use Symfony\Component\Console\Output\OutputInterface;

class Chat extends Command
{
    public function __construct(
        private readonly AiClientFactoryInterface $aiClientFactory,
        private readonly ChatRequestBuilderInterface $requestBuilder,
        private readonly ScopeConfigInterface $scopeConfig
    ) {
        parent::__construct();
    }

    protected function configure(): void
    {
        $this->setName('vendor:ai:chat');
    }

    protected function execute(InputInterface $input, OutputInterface $output): int
    {
        $serviceId = (string) $this->scopeConfig->getValue('vendor_module/general/ai_service');
        $client = $serviceId === ''
            ? $this->aiClientFactory->create(consumer: 'Vendor_Module')
            : $this->aiClientFactory->createById($serviceId, 'Vendor_Module');

        $request = $this->requestBuilder
            ->withSystemMessage('You write product teasers.')
            ->withUserMessage('Teaser for a blue mug.')
            ->build();
        $response = $client->chat($request, ['max_tokens' => 100]);

        $output->writeln($response->getText());
        $output->writeln('tokens: ' . $response->getUsage()?->getTotalTokens());

        return Command::SUCCESS;
    }
}
```

`createById()` throws `The selected AI service (id "_nope") is not available...` for an unknown id.

### Test without an API key

The bundled client takes an optional Symfony `HttpClientInterface` in its constructor. A test module can pass a
`MockHttpClient` and so run the whole stack (factory, bridge, usage log) with no network call. This is how the examples
on this page were run. The fake answers the OpenAI Responses API:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Http;

use Symfony\Component\HttpClient\MockHttpClient;
use Symfony\Component\HttpClient\Response\MockResponse;

class FakeOpenAiClient extends MockHttpClient
{
    public function __construct()
    {
        parent::__construct(static function (string $method, string $url, array $options): MockResponse {
            return new MockResponse(
                json_encode([
                    'id' => 'resp_fake',
                    'object' => 'response',
                    'status' => 'completed',
                    'model' => 'gpt-5.4',
                    'output' => [[
                        'type' => 'message',
                        'role' => 'assistant',
                        'content' => [['type' => 'output_text', 'text' => 'Fake reply from ' . $url]],
                    ]],
                    'usage' => ['input_tokens' => 12, 'output_tokens' => 7, 'total_tokens' => 19],
                ], JSON_THROW_ON_ERROR),
                ['http_code' => 200, 'response_headers' => ['content-type: application/json']]
            );
        });
    }
}
```

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <type name="MageOS\AiBase\Model\Client\ClientFactory">
        <arguments>
            <argument name="httpClient" xsi:type="object">Vendor\Module\Http\FakeOpenAiClient</argument>
        </arguments>
    </type>
</config>
```

Add a row without the Admin through `MageOS\AiBase\Api\ServiceImporterInterface::import()`. It validates the field names
(`import('openai', ['apikey' => 'x'])` is refused with `The AI service "openai" has no field named apikey. Its fields
are: api_key, model.`) and returns the new row id:

```php
$rowId = $serviceImporter->import('openai', ['api_key' => 'sk-test-not-real', 'model' => 'gpt-5.4'], 'Test row');
```

With that in place, `bin/magento vendor:ai:ask "hi"` printed the following, and `mageos:ai:usage` then listed one call
with 12 input and 7 output tokens for the consumer `Vendor_Module`:

```text
openai / gpt-5.4
Fake reply from https://api.openai.com/v1/responses
```

**Test Connection** in the Admin used the same fake and showed `OK (8ms): Fake reply from ...`. Its call is logged with
the consumer `unknown`, so it counts in the usage report.

### Add a translation engine

An engine is a class that implements `MageOS\AutomaticTranslation\Api\TranslatorInterface`. The `Engine` field stores
its class name, and `TranslatorFactory` creates it through the object manager. An after plugin on
`TranslationEngineList::toOptionArray` puts it into the dropdown. This example "translates" by upper-casing, which makes
the result easy to see:

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Model\Translator;

use MageOS\AutomaticTranslation\Api\TranslatorInterface;

class Shout implements TranslatorInterface
{
    public function translate(string $text, string $targetLang, ?string $sourceLang = null): string
    {
        return strtoupper($text) . ' [' . ($sourceLang ?? '?') . '>' . $targetLang . ']';
    }
}
```

```php
<?php

declare(strict_types=1);

namespace Vendor\Module\Plugin;

use MageOS\AutomaticTranslation\Model\Config\Source\TranslationEngineList;
use Vendor\Module\Model\Translator\Shout;

class AddEngine
{
    /**
     * @param array<int, array{value: string, label: string|\Magento\Framework\Phrase}> $result
     * @return array<int, array{value: string, label: string|\Magento\Framework\Phrase}>
     */
    public function afterToOptionArray(TranslationEngineList $subject, array $result): array
    {
        $result[] = ['value' => Shout::class, 'label' => 'Shout (test engine)'];

        return $result;
    }
}
```

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <type name="MageOS\AutomaticTranslation\Model\Config\Source\TranslationEngineList">
        <plugin name="vendor_module_engine" type="Vendor\Module\Plugin\AddEngine"/>
    </type>
</config>
```

Select it and run the commands (`rm -rf generated/code/Vendor` and `cache:flush` after adding the plugin):

```bash
bin/magento config:set ai_integration/automatic_translation/translations_engine/engine 'Vendor\Module\Model\Translator\Shout'
bin/magento mage-os:translation:test -t "Hello" -s en_US -l de_DE
```

```text
HELLO [en_US>de_DE]
```

With a store view `de` (locale `de_DE`), **Enable** set to `1` for it, the source language `en_US` and `name` as text
attribute, `bin/magento mage-os:translate:products` wrote `CONFIGURABLE PRODUCT 16 [en_US>de_DE]` as the store-view name
of the sample product and set `skip_translation` and `last_translation_date` for it. The same run for the select
attribute `mysize` stored `MY SMALL [en_US>de_DE]` as the German option label.

A plugin around `TranslatorInterface::translate()` of `MageOS\AutomaticTranslation\Model\Translator` already exists
(`Plugin\TranslatorChunkPlugin`): it splits long text into chunks and calls the engine once per chunk, so your engine
can receive a part of a long text.

### Other extension points

- **Providers.** A new provider is a class implementing `MageOS\AiBase\Api\Data\AiServiceConfigurationInterface`, added
  to the `services` argument of `MageOS\AiBase\Model\ServiceRegistry` in `di.xml`. It also needs an entry in the
  `bridges` argument of `MageOS\AiBase\Model\Client\BridgeRegistry` (factory class, package, dialect) to work with the
  bundled client. This was read from `di.xml`, not run.
- **Usage data.** `UsageStatsInterface` returns the totals and breakdowns the dashboard uses.
- **Translation services.** `ProductTranslatorInterface`, `TranslateProductsInterface` and
  `TranslateSelectAttributesInterface` are preferences in `di.xml`, so you can replace the product translation with a
  `<preference>` or wrap it with a plugin.
- **Events and web API.** Neither module dispatches events or declares web API routes.

### What the Admin buttons save

On 4.2.0, the category and product buttons use **Translate**. The CMS
page and block buttons use **Generate translations**. The save plugins
look for `translate=true`. The CMS dialog also submits
`translationLanguage` and `translationFields`. The save controller receives
the translated values before it writes the record.

The test used a custom `TranslatorInterface` implementation calling a
local Ollama model through AI Base. The bundled translation engines
still use their own settings. Selecting only **Title** and `de_DE` on a
CMS page and a block saved German titles on those same records.
**Translate** on a category in the German store view saved the localized
category name.

On the product form in a store view, **Translate** was available. In
**All Store Views**, only the **Skip translation** and **Last translation
date** fields were visible. Form modifiers named `translation-stores`
add store selection to the product and category forms.

## Luma and Hyvä

Neither module has files in `view/frontend`. Both add only `adminhtml` layout, templates and UI components, so they
behave the same with Luma, Hyvä or a headless storefront. They do not translate or alter storefront output at runtime:
translated text is saved to the store view's data and shown by the theme as usual.

## Turn it off or remove it

```bash
bin/magento module:disable MageOS_AutomaticTranslation
bin/magento module:disable MageOS_AiBase
```

Both commands worked with the other module enabled, because the modules are independent. Findings from a test with
`setup:upgrade` afterwards:

- Disabling `MageOS_AiBase` and running `bin/magento setup:upgrade` dropped `mageos_ai_usage_log` and
  `mageos_ai_usage_daily`. Enabling it again and running `setup:upgrade` created them empty. Usage history is gone, so
  export it first (`bin/magento mageos:ai:usage --period=year --format=json`).
- The configured services (`mageos_ai/services/configuration`), the translation config rows and the two product
  attributes (`skip_translation`, `last_translation_date`) stayed.
- `module:disable` doesn't stop you from disabling `MageOS_AiBase` while your own module, which injects
  `AiClientFactoryInterface`, is still enabled. In the test, every `bin/magento` command then failed with `Cannot
  instantiate interface MageOS\AiBase\Api\AiClientFactoryInterface`. Disable the consumer first. Flushing the cache from
  the CLI failed too, so delete the cache backend contents (Valkey or Redis) by hand to recover.

## Known problems

- **ACL resource missing.**
  ([module-automatic-translation#81](https://github.com/mage-os/module-automatic-translation/issues/81)) The **AI
  Integration** section uses `Magento_Backend::ai_integration`, which no `acl.xml` in the installation declares (checked
  by walking the ACL resource tree). A role that does not have access to all resources has no checkbox for that section
  in the role editor. Version 2.4.3, in Mage-OS 4.2.0, declares the resource. Mage-OS 4.1.0 ships 2.4.2.
- **Two settings pages for AI.** AI Base (`Mage-OS` tab) and Automatic Translation (`Services` tab) keep separate
  credentials. A provider configured in one is not visible in the other.
- **Provider coverage.** The live check used local Ollama. DeepL,
  OpenAI and Gemini were not contacted.
