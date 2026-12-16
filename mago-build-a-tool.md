---
description: Add a tool to the Mago AI assistant from your own module in Mage-OS 4.2.0, from the scaffold command to a test in the chat.
keywords: Mage-OS, Mago, ToolInterface, ToolRegistry, mago:tool:create, mago:tool:verify, PiiClass, custom skill, di.xml
---

# Build a tool for Mago

[TOC]

A tool is what lets Mago read or change something. Your module adds one with a PHP class and one `di.xml` entry. Nothing
in `vendor/mago-assistant/magento2-mago` is edited. This page builds a small read tool, `vendor_newsletter_stats`, which
counts newsletter subscribers by status, and runs it in the chat. The commands and output below come from a Mage-OS
4.0.0 store with Mago 1.1.0, the version Mage-OS 4.1.0 ships as well. Read
[Mago AI assistant](/docs/{{version}}/mago-ai-assistant) first if you don't know how a tool call runs.

## Tool manifests

From Mago 1.2.0 in Mage-OS 4.2.0, a module can expose existing Admin REST routes to the chat through
`etc/mago_tools.xml`. The module needs no PHP dependency on Mago. To see the draft for the bundled RMA module
without writing any files, run

```bash
bin/magento mago:tool:manifest MageOS_RMA
```

The command reads `etc/webapi.xml` and skips routes for guests and customers. For your own module, replace
`MageOS_RMA` with its module name. Review the ACL resources, resolve the `TODO` entries and decide which response
fields the provider may see. Save the result as `etc/mago_tools.xml` in your module and flush the configuration
cache. Grant the tool to each user under **Stores > Mago Assistant > Skills & Permissions**.
See `docs/manifest-tools.md` in the Mago package for the format.

For logic that has no REST route, implement the PHP tool below.

## What a tool has to answer

A tool implements `MagoAssistant\Mago\Api\Tool\ToolInterface`:

| Method | What Mago does with it |
|--------|------------------------|
| `getName()` | The id of the tool. It must equal the item name in `di.xml`. |
| `getDescription()` | Sent to the model with every request. The model picks tools by this text. |
| `getParameterSchema()` | A JSON Schema of the parameters, sent with the description. |
| `getMagentoAcl(array $input = [])` | The Magento ACL resource the Admin user needs for this call. |
| `isReadOnly()` and `isReadOnlyAction(array $input)` | `false` means the call is a write and waits for a confirmation. |
| `getFieldClassification(string $action = '')` | Which result fields the model may see. |
| `getInstructions()` | Sent to the model once, after its first call of the tool. |
| `execute(array $params)` | Runs the call and returns an array. |

## 1. Decide before you write code

| Question | Answer for the example |
|----------|------------------------|
| Tool name, in snake_case and starting with your vendor or module | `vendor_newsletter_stats` |
| Module | `Vendor_MagoNewsletter` |
| Read or write | Read |
| Which Magento resource guards this data in the Admin | `Magento_Newsletter::subscriber` |
| Which fields come back, and are any of them personal data | Five counts, no personal data |

Choose the resource of the Admin page that shows the same data. A tool that touches no Magento data returns
`MagoAssistant\Mago\Api\Acl::MAGO_PER_USER` instead and then needs an explicit grant per user under **Skills &
Permissions**. An empty resource is refused for everyone.

## 2. Scaffold the module

```bash
bin/magento mago:tool:create vendor_newsletter_stats \
    Vendor_MagoNewsletter \
    --acl=Magento_Newsletter::subscriber --access=read
```

```text
Created app/code/Vendor/MagoNewsletter/composer.json
Created app/code/Vendor/MagoNewsletter/registration.php
Created app/code/Vendor/MagoNewsletter/etc/module.xml
Created app/code/Vendor/MagoNewsletter/etc/di.xml
Created app/code/Vendor/MagoNewsletter/Service/Tool/VendorNewsletterStats.php
Created app/code/Vendor/MagoNewsletter/README.md

Next steps, from the Magento root:
  bin/magento module:enable Vendor_MagoNewsletter
  bin/magento setup:upgrade
  bin/magento mago:tool:verify vendor_newsletter_stats '{}'
```

`--acl` and `--access` are required. `--path` writes the module somewhere else than `app/code`, and `--class` and
`--package` override the generated class and Composer names. According to the module's guide, an existing directory is
not overwritten.

The scaffold registers the tool in `etc/di.xml`, inside the usual `<config>` root element:

```xml
<type name="MagoAssistant\Mago\Service\Tool\ToolRegistry">
    <arguments>
        <argument name="tools" xsi:type="array">
            <item name="vendor_newsletter_stats" xsi:type="object">
                Vendor\MagoNewsletter\Service\Tool\VendorNewsletterStats
            </item>
        </argument>
    </arguments>
</type>
```

Two things to fix by hand:

- `etc/module.xml` lists only `MagoAssistant_Mago` in `<sequence>`. Add the modules your tool reads from, here
  `Magento_Newsletter`, and add them to `require` in `composer.json`.
- The generated `composer.json` requires the release line of the installed Mago, `^1.2` on Mage-OS 4.2.0. Mago 1.1.0,
  in Mage-OS 4.0.0 and 4.1.0, writes `^2.0` instead, so change it to `^1.1` there before you install the module with
  Composer. In `app/code` the file is not evaluated.

## 3. Write the class

The scaffold returns empty values everywhere. This is the finished tool:

```php
<?php

declare(strict_types=1);

namespace Vendor\MagoNewsletter\Service\Tool;

use Magento\Newsletter\Model\ResourceModel\Subscriber\CollectionFactory;
use Magento\Newsletter\Model\Subscriber;
use MagoAssistant\Mago\Api\Tool\ToolInterface;
use MagoAssistant\Mago\Service\Privacy\PiiClass;

class VendorNewsletterStats implements ToolInterface
{
    private const STATUSES = [
        'subscribed' => Subscriber::STATUS_SUBSCRIBED,
        'not_active' => Subscriber::STATUS_NOT_ACTIVE,
        'unsubscribed' => Subscriber::STATUS_UNSUBSCRIBED,
        'unconfirmed' => Subscriber::STATUS_UNCONFIRMED,
    ];

    public function __construct(
        private readonly CollectionFactory $collectionFactory
    ) {
    }

    public function getName(): string
    {
        return 'vendor_newsletter_stats';
    }

    public function getDescription(): string
    {
        return 'Count newsletter subscribers by status (subscribed, '
            . 'not active, unsubscribed, unconfirmed), '
            . 'for every store view or for one. '
            . 'Returns counts only, never e-mail addresses.';
    }

    public function getParameterSchema(): array
    {
        return [
            'type' => 'object',
            'properties' => [
                'store_id' => [
                    'type' => 'integer',
                    'description' => 'Store view id to count for. '
                        . 'Leave out to count every store view.',
                ],
            ],
        ];
    }

    public function getMagentoAcl(array $input = []): string
    {
        return 'Magento_Newsletter::subscriber';
    }

    public function isReadOnly(): bool
    {
        return true;
    }

    public function isReadOnlyAction(array $input): bool
    {
        return true;
    }

    public function getFieldClassification(string $action = ''): array
    {
        return [
            'total' => [PiiClass::PUBLIC],
            'subscribed' => [PiiClass::PUBLIC],
            'not_active' => [PiiClass::PUBLIC],
            'unsubscribed' => [PiiClass::PUBLIC],
            'unconfirmed' => [PiiClass::PUBLIC],
        ];
    }

    public function getInstructions(): string
    {
        return 'Lead with the subscribed count. '
            . '"not_active" and "unconfirmed" are people who have not '
            . 'confirmed their subscription yet.';
    }

    public function execute(array $params): array
    {
        $result = ['total' => 0];
        foreach (self::STATUSES as $key => $status) {
            $collection = $this->collectionFactory->create();
            $collection->addFieldToFilter('subscriber_status', $status);
            if (isset($params['store_id'])) {
                $collection->addFieldToFilter(
                    'store_id',
                    (int)$params['store_id']
                );
            }
            $result[$key] = $collection->getSize();
            $result['total'] += $result[$key];
        }

        return $result;
    }
}
```

What matters in each method:

- **Description.** Say what the tool does and what it does not return. Keep it short, because every request carries it.
- **Parameters.** The model fills in what the schema offers. Offer only parameters that are safe to receive.
- **Field classification.** Each key of the result needs a rule from `MagoAssistant\Mago\Service\Privacy\PiiClass`.
  `[PiiClass::PUBLIC]` sends the value. `[PiiClass::TOKENISE, 'email']` sends a token such as `mago://email_1`, which
  the panel turns back into the value for the Admin user. `[PiiClass::STRIP]` never sends it. A key without a rule is
  removed, and the rules match keys by name at every depth of the result.
- **Instructions.** They reach the model after its first call, so use them for how to present the result, not for how
  to call the tool.
- **Errors.** For an expected failure, return an array with an `error` key. The model receives it and can explain it.

## 4. Enable and verify

```bash
bin/magento module:enable Vendor_MagoNewsletter
bin/magento setup:upgrade
bin/magento mago:tool:verify vendor_newsletter_stats '{}'
```

`mago:tool:verify` checks the declarations, runs one call and prints what the model would see. Run on the scaffold
with only `execute()` and the parameter filled in, it failed with exit code 1. Long lines are wrapped:

```text
Tool: vendor_newsletter_stats
      (Vendor\MagoNewsletter\Service\Tool\VendorNewsletterStats)
  [ok] Name "vendor_newsletter_stats" is valid for every provider
  [fail] Description is empty: the model picks tools by their description
  [ok] Parameter schema is an object schema
  [ok] ACL resource without input: Magento_Newsletter::subscriber
  [ok] This call reads: it runs without confirmation
  [warn] Field classification is empty: the model only ever sees "error"
What the model sees:
[]
  [fail] Undeclared fields, stripped before the model sees them:
         total, subscribed, not_active, unsubscribed, unconfirmed
```

The last line is the one to remember. A tool that returns data and classifies nothing gives the model an empty result,
and the assistant then answers as if nothing was found. With the finished class and four test subscribers the command
passed:

```text
  [ok] Description is set
  [ok] Field classification has 5 valid rule(s)
What the model sees:
{
    "total": 4,
    "subscribed": 2,
    "not_active": 0,
    "unsubscribed": 1,
    "unconfirmed": 1
}
  [ok] Every returned field is classified
```

The command also prints the tool definition as it goes to the provider. A call that writes is skipped unless you pass
`--allow-write`, and `--show-raw` also prints the unfiltered result, which can contain customer data.

## 5. Try it in the chat

Ask "How many newsletter subscribers do we have?" in the chat. On the test store, asked over the REST route:

- The tool list sent to the provider grew from 23 to 24 tools.
- The tool result that went back to the provider held the same five counts as the verify output above.
- After the call, the request contained a system message `[Instructions for vendor_newsletter_stats]` with the text
  from `getInstructions()`.
- For an Admin user whose role lacks `Magento_Newsletter::subscriber`, the call was refused with "Access denied: you do
  not have the required Magento permission (Magento_Newsletter::subscriber) to use the vendor_newsletter_stats tool".

To disable the tool per user, open **Stores > Mago Assistant > Skills & Permissions** (**Admin Assistant** in 1.1.0).

### Try it without a real model

The examples in this section were run against a small script that answers like an OpenAI chat completions endpoint,
so no provider was paid and every answer was predictable. To do the same:

1. Install the bridge for local runtimes, `symfony/ai-lm-studio-platform`, with Composer.

2. On the test store, open **Stores > Configuration > Mage-OS > AI Configuration** and add an **LM Studio** service
   alongside any existing providers. Give it the label `Fake provider`, the model `fake-model` and the base URL of the
   script as seen from PHP (for example `http://127.0.0.1:8099` when both run in the same container). Enable and save
   the new row. Under **Mago Assistant > API Settings > AI Service**, select **Fake provider** and save. The bridge
   sends its requests to `/v1/chat/completions` below the base URL.

3. Let the script answer the first request of a question with a tool call:

   ```json
   {
     "id": "chatcmpl-1",
     "object": "chat.completion",
     "created": 1796230000,
     "model": "fake-model",
     "choices": [{
       "index": 0,
       "message": {
         "role": "assistant",
         "content": "",
         "tool_calls": [{
           "id": "call_0",
           "type": "function",
           "function": {"name": "vendor_newsletter_stats", "arguments": "{}"}
         }]
       },
       "finish_reason": "tool_calls"
     }],
     "usage": {
       "prompt_tokens": 1200,
       "completion_tokens": 40,
       "total_tokens": 1240
     }
   }
   ```

4. Answer the next request, which contains the tool result, with a `message` that has text in `content` and no
   `tool_calls`, and with the `finish_reason` `stop`.

This form is what `POST /V1/mago/chat` uses. The chat panel asks for a streamed answer with `"stream": true`, so the
script must then send the same content as `chat.completion.chunk` events. Keep such a service out of production
stores.

## Tools that write

A write tool returns `false` from `isReadOnly()`. A tool with an `action` parameter answers per call in
`isReadOnlyAction()`, and an unknown action must count as a write. Mago then shows the confirmation card with the
tool's description and the arguments, and runs `execute()` only after **Allow**. The interfaces in
`MagoAssistant\Mago\Api\Tool` add to that:

| Interface | Use it when |
|-----------|-------------|
| `IrreversibleToolInterface` | The action cannot be undone, such as a delete, a refund or an e-mail. `getImpacts()` returns the lines for the card, and the user must tick a box. |
| `HighImpactToolInterface` | The action can be reverted but changes something to weigh first. `getCautions()` returns the lines. |
| `ValidatingToolInterface` | A proposal can be refused before the card is shown. `findRefusal()` returns the reason. |
| `ActionScopedToolInterface` | The tool has read and write actions, and a user with read access should see only the read ones. |
| `AvailabilityAwareToolInterface` | The tool depends on an optional module. `isAvailable()` hides it when the module is off. |
| `PresentableToolInterface` | The tool sets its own title and status line in the panel. |

To read or write through an existing web API route, inject `MagoAssistant\Mago\Api\InternalApiClientInterface`. It runs
the route in the same PHP process, as the Admin user who is chatting, with that user's ACL. This section was read from
the source. No write tool was built for this page.

## Extension points

In Mago 1.2.0, every interface under `MagoAssistant\Mago\Api` carries
`@api`. Patch and minor releases preserve existing method signatures and
documented behavior. A minor release can add a documented method that
your implementation must then provide. Prefer calling an interface when
you can. Mago keeps deprecated methods for at least one minor release
and removes them only in a major release. See
[Extending Mago](https://github.com/mago-assistant/mago/blob/v1.2.0/docs/extending.md)
for the versioning rules and the JavaScript API.

The PHP names below are relative to `MagoAssistant\Mago`.
To offer a [download](/docs/{{version}}/mago-ai-assistant#content-limits-to-know)
for a read-only list, implement `Api\Tool\ExportableToolInterface` on
the tool or `Api\Skill\ExportableActionInterface` on a skill action.
Read the rows in pages and respect the `$maxRows` passed to `exportRows()`.

Register providers, policies and prompt contributors in `etc/di.xml`.

- **Panel settings.** Add an `Api\PanelConfigProviderInterface` to
  `panelConfigProviders` on `Block\Adminhtml\ChatPanel`. Its `getConfig()`
  adds keys to `window.MAGO_CONFIG`. Mago's own keys take precedence.
- **Conversation access.** Add an `Api\Conversation\ConversationPolicyInterface`
  to `policies` on `Model\Conversation\CompositePolicy`. Use `filterListed()`
  to hide conversations and `assertWritable()` to refuse a message or a
  confirmation, for example on an archived conversation.
- **System prompt.** Add an `Api\Ai\PromptContributorInterface` to
  `contributors` on `Model\Ai\CompositePromptContributor`. Mago appends
  the text from `contribute()` to the prompt for an Admin user's request.
- **Browser input.** Inject `Api\Ai\PromptRequestContextInterface` into
  your contributor. Call `get()` with your module's key to read its
  `requestContext` data. Before using an ID from the browser, check
  that the Admin user has access to the record.

To change the welcome screen, reference the `mago.conversation` block in
your module's `view/adminhtml/layout/default.xml`. Set the string arguments
`welcome_title` and `welcome_text`. To place content below the text, add
a child block with `as="mago.welcome.extra"`.

To send a message from another module, call
`Api\ChatServiceInterface::processMessage()`. Leave these methods to
Mago's confirmation card, even though their interfaces carry `@api`.

- `Api\ChatServiceInterface` defines `prepareToolConfirmation()` and
  `executeConfirmedTools()`.
- `Api\ConversationRepositoryInterface` defines
  `isPendingConfirmationExpired()`, `claimPendingConfirmation()` and
  `resolveConfirmation()`.

## Known problems

- **The scaffold requires Mago `^2.0`.** See step 2.
- **`mago:tool:verify` runs without an Admin user.** For `docs_search` it answered "You do not have permission to
  access this data", while the same call worked in the chat. For a tool that checks the Admin user itself, the chat is
  the test.
- **Disabling a tool's module and running `setup:upgrade` drops that module's tables**, like for every module. Don't
  test "module disabled" on a database you need.

The module's own guide is `vendor/mago-assistant/magento2-mago/docs/building-a-tool.md`. It is written for developers
and for coding agents: point your `AGENTS.md` at it.
