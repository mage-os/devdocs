---
description: The Mago settings in Mage-OS 4.2.0, the access checks behind each tool call, stored and masked data, REST routes, commands, cron jobs and tables.
keywords: Mage-OS, Mago, MagoAssistant_Mago, configuration, ACL, skill permissions, privacy, PII masking, REST API, cron
---

# Mago configuration and permissions

[TOC]

This page is the reference for running Mago: where its settings are, who may do what with it, what it stores, what
leaves the store and how to turn it off. [Mago AI assistant](/docs/{{version}}/mago-ai-assistant) explains how a chat
turn works. The role, chat and REST examples ran on Mage-OS 4.0.0 with Mago 1.1.0. Mage-OS 4.2.0 ships Mago 1.2.0.
The two new chat settings and the manifest command below were checked on the 4.2.0 store.

## Configuration

Admin path: **Stores > Configuration > Mago Assistant > General**. The section is `mago`, and its ACL resource is
`MagoAssistant_Mago::config`. The tables follow the groups on that page.

**General and API Settings**

| Field | Config path | Default |
|-------|-------------|---------|
| Enabled | `mago/general/enabled` | `0` |
| AI Service | `mago/api/ai_service` | Empty: the first usable service |
| Max Tokens | `mago/api/max_tokens` | `4096` |
| Enable Streaming | `mago/api/streaming` | `1` |

**Chat Settings**

| Field | Config path | Default |
|-------|-------------|---------|
| Response Language | `mago/chat/language` | Auto-detect |
| System Prompt | `mago/chat/system_prompt` | Empty |
| Answer Widgets | `mago/chat/answer_widgets` | `1` |
| Image Uploads (1.2.0) | `mago/chat/image_uploads` | `0` |
| Display Mode (1.2.0) | `mago/chat/display_mode` | `both` |
| Max Tool Iterations | `mago/chat/max_tool_iterations` | `10` |
| Assistant Name | `mago/chat/assistant_name` | `Mago` |
| Accent Color | `mago/chat/accent_color` | `#F26322` |
| Text Color on Accent | `mago/chat/text_color` | `#FFFFFF` |

**Voice Input, Tools and Add-ons**

| Field | Config path | Default |
|-------|-------------|---------|
| Enabled (Voice Input) | `mago/voice/enabled` | `0` |
| Max Tool Response Tokens | `mago/tools/max_response_tokens` | `4000` |
| Allow reindexing | `mago/tools/allow_reindex` | `0` |
| Customer E-mail Interval (minutes) | `mago/tools/customer_notification_interval` | `60` |
| Show new add-ons | `mago/addons/enabled` | `0` |

**Documentation**

| Field | Config path | Default |
|-------|-------------|---------|
| Enable documentation grounding | `mago/docs/enabled` | `0` |
| Source repository | `mago/docs/source_repo` | `mage-os/mirror-commerce-admin.en` |
| Source branch / commit | `mago/docs/ref` | `main` |
| Results per search | `mago/docs/top_k` | `5` |
| Sync schedule | `mago/docs/cron_expr` | `0 4 1 * *`, monthly |

**Privacy & Data Retention, Debug & Logging**

| Field | Config path | Default |
|-------|-------------|---------|
| Conversation History Retention (Days) | `mago/privacy/history_retention_days` | `90` |
| Debug Mode | `mago/debug/debug` | `0` |
| Payload Retention (Days) | `mago/debug/payload_retention_days` | `30` |

Most fields exist in the default scope only. You can set **AI Service** and the **Chat Settings** fields per website
and store view, except for **Image Uploads**, **Display Mode** and **Max Tool Iterations**.

Notes on single fields:

- **AI Service** lists the rows configured in
  [MageOS_AiBase](/docs/{{version}}/mage-os-module-ai-base-and-automatic-translation). API keys, models and endpoints
  are managed there, not in Mago.
- **System Prompt** is added after Mago's built-in prompt. It does not replace it.
- **Answer Widgets** adds a block to every request that tells the model how to answer with stat cards, charts and
  tables. Set it to `0` to get text answers and a shorter prompt.
- **Display Mode** shows the header button (`button`), the chat bar at the bottom of Admin pages (`chat_bar`) or
  both (`both`).
- **Image Uploads** lets users attach PNG, JPEG, WebP or GIF files to a message. The provider needs a model that
  accepts images. Remove personal data from screenshots before sending them to the provider.
- **Allow reindexing** is off because a full reindex can load the server for a long time. With it off, `/index reindex`
  still shows its confirmation card, and after **Allow** the tool fails with "Reindexing is disabled. Enable it in
  Stores > Configuration > Mago Assistant > Tools > Allow reindexing." With it on, the reindex is queued and needs a
  running `async.operations.all` consumer. Check the operation result as
  well as the queue response. On 4.2.0 the consumer rejected a queued
  request while the assistant was disabled. With the assistant enabled
  it completed `catalog_category_product` and the indexer was ready.
- **Source repository** is the Mage-OS mirror of Adobe's Commerce Admin documentation by default.
- **Payload Retention** and **Conversation History Retention** accept `0` for "keep forever".

The read-only **Version** field under **General** can show `v0.0.0` when
the module's `composer.json` has no `version` field. Check the installed
package with `composer show mago-assistant/magento2-mago`. On Mage-OS
4.2.0 this reported `v1.2.0` while the Admin field still read `v0.0.0`.

## Admin screens

The menu group is **Stores > Mago Assistant** in 1.2.0 and **Stores > Admin Assistant** in 1.1.0.
The screens use the Admin route `mago`, for example
`mago/conversations/index`. [Who can do what](#content-who-can-do-what) lists the ACL resource of each screen.

| Menu item | Shows |
|-----------|-------|
| Statistics | Requests, tokens, estimated cost and active users for today, 7 days, 30 days or all time, a daily trend, the top users and the most used skills. |
| Conversations | The conversations of every Admin user, with message count, estimated cost and skills used. A row opens the transcript. |
| Answer Feedback | The answers Admin users rated in the panel, with status, rating, note and model. |
| Skills & Permissions | One row per tool with its type, read or write. **Edit** sets the permission per Admin user. |
| Configuration | The settings above. |

## Who can do what

Three checks stand between a tool call and its result. All three run in PHP for every call, whatever the model asks
for.

### 1. The assistant resources of the role

| ACL resource | Grants |
|--------------|--------|
| `MagoAssistant_Mago::assistant_read` | The chat panel and every read action. |
| `MagoAssistant_Mago::assistant_write` | Write actions, each still behind its confirmation card. |
| `MagoAssistant_Mago::conversations` | The Conversations screen, with the transcripts of **every** Admin user. |
| `MagoAssistant_Mago::conversations_delete` | Deleting conversations. |
| `MagoAssistant_Mago::flags` | The Answer Feedback screen. It also needs the Conversations resource. |
| `MagoAssistant_Mago::flags_export` | Exporting answer feedback. |
| `MagoAssistant_Mago::flags_delete` | Deleting answer feedback. |
| `MagoAssistant_Mago::statistics` | The Statistics screen. |
| `MagoAssistant_Mago::skills_read` | Viewing the per-user skill permissions. |
| `MagoAssistant_Mago::skills_write` | Editing the per-user skill permissions. |
| `MagoAssistant_Mago::reindex_all` | The REST route that reindexes all indexers. |
| `MagoAssistant_Mago::config` | The configuration section. |

A user without `assistant_write` is not offered write tools at all: they are left out of the tool list that goes to
the provider, and tools with read and write actions are offered with their read actions only. According to the source,
a user without `assistant_read` sees a notice in the panel instead of the chat.

### 2. The skill permission of the user

Under **Stores > Mago Assistant > Skills & Permissions > Edit**, choose **Default (ACL)**, **Read Only**,
**Read & Write** or **Disabled** per tool and Admin user. Mago stores these choices in `mago_skill_permission`.
The role decides by default for built-in tools. A tool from an `etc/mago_tools.xml` manifest needs an explicit
grant for each user.

### 3. The Magento resource of the data

Every tool names the Magento ACL resource that guards its data, for example `Magento_Sales::sales_order` for
`order_manager`. The Admin user must hold it, as for the Admin page with the same data. A tool that runs a web API
route also needs the resources of that route. [Skills and commands](/docs/{{version}}/mago-skills-and-commands) lists
the resource of every built-in tool.

### What this looks like

Tested with a role that holds `MagoAssistant_Mago::assistant_read`, the dashboard and the catalog resources, and
nothing else:

- The provider was offered 21 of the 23 tools. The write-only tools `config_writer` and `content_generator` were
  missing. `cache_manager` was offered with `status` only, and `cms_data` with its four list and get actions.
- "How many products do we have?" was answered, because the role holds `Magento_Catalog::products`.
- For "Who placed order 000000001?" the tool call was refused. The model received "Access denied: you do not have the
  required Magento permission (Magento_Sales::sales_order) to use the order_manager tool".
- A write call that the model made anyway got "Tool not found: config_writer". No card was shown.
- After setting `product_data` to **Disabled** for this user, the tool was no longer offered, and a call to it got
  "Tool not found: product_data".

Tools for data the role may not read stay in the list, like `order_manager` here, so the model can tell the user which
permission is missing.

## Privacy and stored data

### What the provider does not get

Every tool declares for each field of its result whether it is public, replaced by a token or removed. This is the
tool's `getFieldClassification()`. A field without a declaration is removed. Tokens look like `mago://email_1`.
Observed on the test store:

| Data | What the provider received |
|------|----------------------------|
| An order from `order_manager` | `mago://order_1` for the number, `mago://name_1`, `mago://email_1` and `mago://url_1` for the Admin link. Status, date and total in clear. |
| A customer from `customer_data` | Tokens for id, name, e-mail, city and telephone. The country in clear. |
| The setting `trans_email/ident_general/email` from `config_reader` | A `masked_value` with the token `mago://config_1`. |
| An e-mail address the Admin user typed | "Find customer roni_cost@example.com please" arrived as "Find customer mago://email_1 please". |

After these conversations, neither the customer's name nor the e-mail address was in any request sent to the provider.

The panel replaces the tokens with the real values in the browser, as text, after the answer is rendered. Admin links
contain the secret URL key, which is why they are tokens too.

What masking does not cover: text the Admin user types is checked for patterns such as e-mail addresses, and a name
typed in a sentence has no pattern. Do not paste customer data into the chat. Passwords, API keys and payment settings
are not masked but refused: `config_reader` and `config_writer` do not return them at all. That part was read from the
source.

### What is stored

| Table | Content |
|-------|---------|
| `mago_conversation` | One row per conversation: Admin user, title, dates. |
| `mago_message` | Messages, tool calls and tool results, with tokens in place of personal data. `pending_confirmation` marks a proposed write. |
| `mago_pii_token` | The value behind each token, per conversation, encrypted with the store's encryption key. |
| `mago_usage_log` | One row per provider call: Admin user, provider, model, token counts and tool names. The full request and response are stored only while **Debug Mode** is on. |
| `mago_flag` | Answer feedback. |
| `mago_skill_permission` | The per-user skill permissions. |
| `mago_doc` | The indexed documentation, if documentation grounding is on. |

Deleting a conversation deletes its messages and its tokens through foreign keys with cascade.

Log files: `var/log/mago-error.log`, and with **Debug Mode** on a daily `var/log/mago-debug-<date>.log`. After a
debug-mode conversation about an order, the debug log did not contain the customer's name or e-mail address.

### What leaves the store

| Connection | When |
|------------|------|
| Your AI provider | On every chat message that is not a slash command. |
| `api.github.com` and `raw.githubusercontent.com` | Only with documentation grounding on, when the index is built. |
| `askmago.com` | With **Show new add-ons** on, to fetch `addons.json`. |
| Browser speech service | With **Voice Input** on and user consent. |

On Mago 1.2.0, the add-on feed client returned ten entries. Chromium
with a simulated speech recognizer showed the consent card before
starting recognition. The transcript filled the input and was not
sent automatically. No microphone or external speech service was used.

## REST API

The routes need an **Admin user** token. With two-factor authentication enabled, use the authentication endpoint for
the Admin user’s configured provider (for Google Authenticator, `POST /V1/tfa/provider/google/authenticate`).
On installations with the two-factor module disabled, `POST /V1/integration/admin/token` issues the token.
Resources without a module name belong to `MagoAssistant_Mago`.

Use an Admin token for chat. On Mago 1.2.0, OAuth-signed requests with
an integration granted `assistant_read` returned HTTP 200 on both
`GET /V1/mago/conversations` and `POST /V1/mago/chat`. The decoded body
reported `This endpoint requires an admin user token.` Check for an error
in the body before using the response.

```text
Route                                           ACL resource
POST   /V1/mago/chat                            assistant_read
GET    /V1/mago/conversations                   assistant_read
GET    /V1/mago/conversations/:conversationId   assistant_read
DELETE /V1/mago/conversations/:conversationId   assistant_write
POST   /V1/mago/confirm/:messageId              assistant_write
POST   /V1/mago/reject/:messageId               assistant_write
POST   /V1/mago/indexers/reindex                Magento_Indexer::invalidate
POST   /V1/mago/indexers/reindex-all            Magento_Indexer::invalidate
                                                and reindex_all
```

A question over REST:

```bash
curl -s -X POST https://app.shop.test/rest/V1/mago/chat \
  -H "Authorization: Bearer <admin token>" \
  -H "Content-Type: application/json" \
  -d '{"message":"How many products do we have?"}'
```

The response body is a JSON string with JSON inside, so decode it twice. Decoded, it reads:

```json
{
  "conversation_id": 1,
  "message_id": 2,
  "content": "The catalog has 2040 products: 2040 enabled and 0 disabled.",
  "tool_calls": [],
  "tool_calls_display": [],
  "pending_confirmation": false
}
```

Things that differ from the panel:

- **A write returns `pending_confirmation: true`** and the proposed `tool_calls`. Confirm it with
  `POST /V1/mago/confirm/<message_id>`. For an irreversible action or one marked with a caution, review the impact
  and send `"acknowledged": true` in the body. See
  [Changes need a confirmation](/docs/{{version}}/mago-ai-assistant#content-changes-need-a-confirmation).
- **Selecting actions.** In Mago 1.2.0, if several calls need confirmation, send the IDs of the ones you approve,
  for example `{"toolCallIds":["call_1"]}`. Use IDs from the proposal. An omitted or empty selection or an unknown
  ID leaves the proposal pending. After a valid selection Mago skips the other calls.
- **A refused confirmation comes back with HTTP 200** and an `error` key, for example "This action has already been
  handled. Nothing was run again."
- **The content holds the real values**, not tokens. It can contain text a customer wrote, such as a review. Show it as
  plain text or sanitize it.
- **Slash commands are not handled.** `/cache status` is sent to the provider like any other message.

> **Note**
> [Mago #503](https://github.com/mago-assistant/mago/pull/503) is on the
> `release` branch and is unreleased. With this fix, you can keep using the
> same `conversation_id` after confirming, rejecting or ignoring a proposal.
> Sending a new message skips any unanswered proposal. When you confirm a
> proposal, `tool_results` lists the results of its calls. If the response has
> `pending_confirmation: true`, show `tool_calls_display` and ask the admin
> to review the next proposal separately. Use the new `message_id` to confirm
> or reject it. Take any IDs for `toolCallIds` from the new `tool_calls`.

## CLI commands, cron jobs and logs

| Command | What it does |
|---------|--------------|
| `mago:docs:index` | Builds the documentation index. It skips an unchanged source unless you add `--force`. It prints "Skipped: disabled" while documentation grounding is off. |
| `mago:tool:create` | Scaffolds a module with a new tool. It takes the tool name and the module name, and `--acl` and `--access` are required. See [Build a tool](/docs/{{version}}/mago-build-a-tool). |
| `mago:tool:manifest` | In 1.2.0, prints a draft tool manifest from a module's REST routes. See [Tool manifests](/docs/{{version}}/mago-build-a-tool#content-tool-manifests). |
| `mago:tool:verify` | Checks a tool and shows what the model gets from one call. It takes the tool name and the parameters as JSON. `--allow-write` also runs a write, and `--show-raw` prints the unfiltered result. |

| Cron job | Schedule | What it does |
|----------|----------|--------------|
| `mago_usage_clean_payloads` | `0 3 * * *` | Empties the stored request and response of usage rows older than the payload retention. Token counts stay. |
| `mago_prune_conversations` | `0 4 * * *` | Deletes conversations older than the history retention, with their messages and tokens. |
| `mago_docs_sync` | **Sync schedule**, monthly by default | Rebuilds the documentation index when the source repository has changed. |

The jobs run in the cron groups `mago` and `mago_docs`. The two cleanup jobs were run by calling their classes on aged
test rows: a conversation dated 100 days back was deleted with its messages, and a usage row dated 40 days back lost
its payload and kept its token count. The schedule itself was not waited for.

## Turn it off

- **Switch the assistant off** with `bin/magento config:set mago/general/enabled 0`. The panel disappears, and the
  chat controllers and REST routes refuse to work. Conversations and settings stay.
- **Disable the module** with `bin/magento module:disable MagoAssistant_Mago`. If you then run `setup:upgrade`, the
  seven `mago_*` tables are dropped, as described under
  [Bundled third-party modules](/docs/{{version}}/mage-os-bundled-third-party-modules). Enabling the module again
  creates them empty, so export the conversations first if you need them.

## Known problems

- **The Version field shows `v0.0.0`.** See above.
- **`/help` shows HTML entities.** In the panel, the command list printed `/cache clean &lt;type&gt; [type...]`.
