---
description: Store payment tokens in the Mage-OS vault, pay later orders with them, and show them in checkout, customer account, Admin and GraphQL.
keywords: Mage-OS, vault, payment token, Magento_Vault, vault_payment_token, PaymentTokenInterface, VaultPaymentInterface, vault_authorize, vault_sale, vault_capture, is_active_payment_token_enabler, stored payment methods, customerPaymentTokens, deletePaymentToken, Instant Purchase, payment gateway
---

# Add a vault-enabled payment method

[TOC]

The vault lets a customer pay later orders with a card or account they used before, without entering it again.
Mage-OS doesn't store card numbers for this. The payment provider keeps the card and returns a token for it, and
Mage-OS stores that token with a few details to show the customer, such as the last four digits. `Magento_Vault`
provides the tables, the services, the lists in the checkout, the customer account and the Admin, and a payment method
that pays with a stored token through the commands of the provider's payment method.

This page explains how a payment method plugs into the vault, from the Mage-OS 4.2 code and from PayPal Payflow Pro
(`Magento_Paypal`), the vault provider that Mage-OS ships. It then builds `Vendor_VaultPayment`, a card payment method
on the payment gateway pattern with a fake gateway client, and connects it to every place that shows stored tokens.
Building a payment method itself is only covered as far as the vault needs it;
[payment.xml](/docs/{{version}}/payment_xml) covers payment groups and card types, and
[Customize the Luma checkout](/docs/{{version}}/customize-the-luma-checkout#content-payment-method-renderers) the
checkout renderer of a simple method.

Every sample on this page was run on Mage-OS 4.0.0 in developer mode with Luma. Mage-OS 4.1.0 and 4.2.0 change none of
the vault, payment, quote, checkout and Instant Purchase code involved.
The Hyvä check used Mage-OS 4.2.0.

## How the vault works

### Two payment methods per provider

A vault-enabled integration has two payment methods:

| Method | Payflow Pro | Example on this page | Role |
|--------|-------------|----------------------|------|
| Provider method | `payflowpro` | `vendor_card` | Takes a new card, sends it to the provider and gets a token back when the customer wants the card stored |
| Vault method | `payflowpro_cc_vault` | `vendor_card_vault` | Pays with a stored token. A virtual type of `Magento\Vault\Model\Method\Vault` that runs commands of the provider method |

Both are payment methods with their own settings under `payment/<code>/`. The `_cc_vault` suffix is a convention; any
code works. `Magento\Vault\Api\PaymentMethodListInterface` (`Magento\Vault\Model\PaymentMethodList`) returns the active
payment methods whose instance implements `Magento\Vault\Model\VaultPaymentInterface`. The checkout, the Admin and
Instant Purchase find vault methods through it, and `getProviderCode()` of each vault method connects it to the
provider method and its tokens.

### The token tables

`Magento_Vault` stores tokens in `vault_payment_token`:

| Column | Content |
|--------|---------|
| `entity_id` | Token ID |
| `customer_id` | The customer, or `NULL` for a token from a guest order. The foreign key to `customer_entity` deletes the tokens with the customer. |
| `website_id` | The website of the store the order was placed in |
| `public_hash` | The ID of the token outside the server: the checkout, GraphQL and the delete form use it. Unique. |
| `payment_method_code` | The code of the provider method, such as `payflowpro`, not of the vault method |
| `type` | `card` or `account` |
| `created_at` | Creation time |
| `expires_at` | The token is no longer offered from this time on |
| `gateway_token` | The provider's token, sent to the provider when the token pays. It never leaves the server. |
| `details` | JSON for display. Payflow Pro stores `cc_type`, `cc_last_4`, `cc_exp_month` and `cc_exp_year`. |
| `is_active` | `0` once the token is deleted |
| `is_visible` | `1` if the customer asked to store the card; `0` for tokens the customer didn't ask for and for deleted tokens |

A unique key over `payment_method_code`, `customer_id` and `gateway_token` keeps a provider token from being stored
twice for one customer.

`vault_payment_token_order_payment_link` links order payments (`sales_order_payment.entity_id`) to tokens. Each order
that stored a token or paid with one gets a row, and both foreign keys cascade on delete. The plugin
`Magento\Vault\Plugin\PaymentVaultAttributesLoad` on
`Magento\Sales\Api\Data\OrderPaymentInterface::getExtensionAttributes()` uses the link to fill the extension attribute
`vault_payment_token` of an order payment loaded from the database.

### Tokens in code

`Magento\Vault\Api\Data\PaymentTokenInterface`, implemented by `Magento\Vault\Model\PaymentToken`, has a getter and a
setter for each column; `details` is `getTokenDetails()` and `setTokenDetails()` and holds a JSON string. The services:

| Interface or class | What it does |
|--------------------|--------------|
| `Magento\Vault\Api\Data\PaymentTokenFactoryInterface` | `create($type)` returns a new token of a type from its `tokenTypes` argument: `card` or `account`. Another type throws `LogicException: There is no such payment token type`. `Magento\Vault\Model\CreditCardTokenFactory` and `AccountPaymentTokenFactory` create one type each. |
| `Magento\Vault\Api\PaymentTokenManagementInterface` | `getByPublicHash($hash, $customerId)` and `getByGatewayToken()` look up a token; a customer ID of `0` or `null` finds only tokens without a customer. `getByPaymentId()` reads the link table, `getListByCustomerId()` returns all tokens of a customer. `saveTokenWithPaymentLink()` and `addLinkToOrderPayment()` store tokens and links. |
| `Magento\Vault\Model\PaymentTokenManagement::getVisibleAvailableTokens()` | Not in the interface. The tokens of a customer that are visible, active and expire later than today 00:00 UTC. The storefront and GraphQL list these. |
| `Magento\Vault\Api\PaymentTokenRepositoryInterface` | `getList()` with search criteria, `getById()`, `save()` and `delete()`. `delete()` keeps the row: it sets `is_active` and `is_visible` to `0`. |
| `Magento\Vault\Model\CustomerTokenManagement` | `getCustomerSessionTokens()`: the visible available tokens of the customer signed in to the storefront |

`Magento_Vault` has no `webapi.xml`, so there is no REST endpoint for tokens. GraphQL can list and delete them; see
[GraphQL](#content-graphql).

## Declare the vault method

### The vault facade

The vault method is a virtual type of `Magento\Vault\Model\Method\Vault`. Payflow Pro declares it in the `etc/di.xml`
of `Magento_Paypal` as `PayflowProCreditCardVaultFacade` with these arguments:

| Argument | Payflow Pro | Purpose |
|----------|-------------|---------|
| `code` | `payflowpro_cc_vault` | The code of the vault method |
| `config` | `PayflowProVaultPaymentConfig`, a `Magento\Payment\Gateway\Config\Config` for the vault code | Reads `active` of the vault method |
| `valueHandlerPool` | `PayflowProVaultPaymentValueHandlerPool`, based on `VaultPaymentValueHandlerPool` | Reads all other settings of the vault method, such as `title`, `can_use_internal` and `instant_purchase` |
| `vaultProvider` | `Magento\Paypal\Model\Payflow\Transparent` | The provider method |
| `commandManagerPool` | Not set; `Magento\Payment\Gateway\Command\CommandManagerPool` | Finds the commands of the provider method |

`Magento_Vault` defines the virtual types `VaultPaymentDefaultValueHandler` and `VaultPaymentValueHandlerPool` as bases
for the value handler. The configuration of the vault method names the virtual type in `model`. Payflow Pro sets
`model`, `title` and `instant_purchase` in its `config.xml`, and its **Vault Enabled** field writes
`payment/payflowpro_cc_vault/active` through `config_path`.

The facade answers some questions itself and passes the others to the provider method:

| Method | Answer |
|--------|--------|
| `isActive()`, `isAvailable()` | The provider method's answer and `active` of the vault method |
| `getTitle()` | `title` of the vault method |
| `canUseInternal()` | `can_use_internal` of the vault method; if that isn't set, the provider method's answer |
| `canAuthorize()`, `canCapture()` | The provider method's answer and its setting `can_authorize_vault` or `can_capture_vault` |
| `canUseCheckout()`, `canUseForCountry()`, `canUseForCurrency()`, `getConfigPaymentAction()`, `getInfoBlockType()`, `isGateway()`, `validate()` | The provider method's answer |
| `authorize()`, `capture()` | Run the commands `vault_authorize` and `vault_sale` of the provider method |
| `order()`, `refund()`, `void()`, `cancel()`, `acceptPayment()`, `denyPayment()`, `initialize()` | Throw `DomainException: Not implemented`; `canRefund()` and `canVoid()` return `false` |
| `getFormBlockType()` | `Magento\Vault\Block\Form`, the token list of Admin order creation |
| `assignData()` | Dispatches `payment_method_assign_data_vault` and `payment_method_assign_data_vault_<provider code>`, then calls `assignData()` of the provider method |

The payment action comes from the provider method, so `payment/<provider code>/payment_action` decides whether a stored
card is authorized or charged.

### What the provider method registers

The facade doesn't use the command pool of the provider method directly. `authorize()` and `capture()` ask
`Magento\Payment\Gateway\Command\CommandManagerPool` for the command manager registered under the provider code and run
`executeByCode()` on it. The provider module therefore adds:

- an entry in the `executors` argument of `CommandManagerPool`, keyed by the provider code, with a
  `Magento\Payment\Gateway\Command\CommandManager` whose command pool contains `vault_authorize` and `vault_sale`.
  Without it, placing an order with a stored card fails with "The "vendor_card" command executor isn't defined.
  Verify the executor and try again.";
- `can_authorize_vault` and `can_capture_vault` set to `1` in its configuration. They only feed `canAuthorize()` and
  `canCapture()` of the facade. With `can_authorize_vault` set to `0`, a stored card was still authorized on the test
  store, because Mage-OS doesn't ask `canAuthorize()` when it places an order. With the payment action
  `authorize_capture`, Mage-OS captures the new invoice only if `canCapture()` returns `true`.

Payflow Pro registers `PayflowproCommandManager` under `payflowpro`, with a command pool that contains only the two
vault commands. Its payments with a new card run in `Transparent`, which is built on `AbstractMethod`, not through
commands.

### Which commands run

| Order | Payment action of the provider method | Command of the provider method |
|-------|----------------------------------------|--------------------------------|
| New card | `authorize` | `authorize` |
| New card | `authorize_capture` | `sale` if `can_sale` is set, otherwise `capture` |
| Stored card | `authorize` | `vault_authorize` |
| Stored card | `authorize_capture` | `vault_sale` |
| Invoice of an authorized order, captured online | | `capture` |

After `vault_authorize` or `vault_sale`, the facade sets the payment method of the order payment to the provider code.
The order is saved with the provider method, and every later operation, such as capturing the invoice, a refund or a
void, runs the commands of the provider method. The additional information `method_title` keeps the title of the vault
method.

No core code runs a command named `vault_capture`. The name comes from the Braintree module, which was part of
Magento Open Source until 2.4.0. Its `capture` command was a strategy: it captured the authorization, but ran
`vault_capture` to charge the stored token again when an earlier capture of the order existed or the authorization had
expired. A provider that needs this builds the same logic into its own `capture` command.

## How a token is saved

1. The customer asks to store the card. In the Luma checkout, `Magento_Vault/js/view/payment/vault-enabler` adds
   `additional_data.is_active_payment_token_enabler` to the payment data while
   `window.checkoutConfig.vault.<vault code>.is_enabled` is true. `Magento\Vault\Model\Ui\VaultConfigProvider` sets
   that flag when the vault method is active and a customer is signed in. REST and GraphQL clients send the flag
   themselves.
2. `Magento\Vault\Observer\VaultEnableAssigner` copies the flag into the additional information of the payment. It
   listens to `payment_method_assign_data`, which the provider method dispatches in `assignData()`.
3. A response handler of the provider command creates a token with `PaymentTokenFactoryInterface`, sets the gateway
   token, `expires_at` and the details, and puts it into the extension attribute `vault_payment_token` of the order
   payment. `Magento_Vault` declares this attribute for `Magento\Sales\Api\Data\OrderPaymentInterface` in its
   `extension_attributes.xml`.
4. `Magento\Vault\Observer\AfterPaymentSaveObserver` saves the token on `sales_order_payment_save_after`. A token with a
   gateway token and without an entity ID gets the customer ID of the order, `is_active` 1, the payment method code of
   the order payment, the website, `is_visible` from the flag of step 1, and a public hash. The hash is a hash of the
   customer ID (the gateway token for guests), the method code, the type and the details. A token that already has an
   entity ID, because the order paid with it, only gets a new link.
5. `PaymentTokenManagement::saveTokenWithPaymentLink()` looks for a token of the customer with the same public hash
   first. If it finds one and either of them is visible, it saves the new token into that row.

The observer stores every token that the handler creates. Payflow Pro creates a token on every authorization and stores
it with `is_visible` 0 when the customer didn't ask for it. The example on this page asks its provider for a token only
when a signed-in customer opted in.

Because the public hash is built from the details, a second card with the same details replaces the first one. On the
test store, saving the same test card again updated the existing row with the new gateway token, made it active and
visible again even after the customer had deleted it, and linked it to the new order. If the provider returns a value
that identifies the card, add it to the details.

## How a stored token pays

```text diagram=vault-payment
Checkout           Mage-OS                                      Provider
Public hash   →    Look up by hash and quote customer
                   Load the token for the order payment
                   Send the gateway token                  →    Authorize or charge
                   Link the saved order payment to the token
```

1. The client sends the code of the vault method and the public hash in `additional_data`. The Luma renderer for
   stored cards does this in `getData()`; REST clients send the same; GraphQL clients use the input of the payment
   method, see [GraphQL](#content-graphql).
2. `assignData()` of the facade dispatches `payment_method_assign_data_vault`.
   `Magento\Vault\Observer\PaymentTokenAssigner` looks the token up by the public hash and the customer of the quote
   and, if it finds one, replaces the additional information of the quote payment with `customer_id` and `public_hash`.
3. When the order is placed, `authorize()` or `capture()` of the facade loads the token again with `getByPublicHash()`
   and sets it as the extension attribute `vault_payment_token`. It throws
   `LogicException: Public hash should be defined` or `No token found` if that fails.
4. The facade adds the token details to the order payment with `addData()`. Details named like columns of
   `sales_order_payment`, such as `cc_type`, `cc_last_4`, `cc_exp_month` and `cc_exp_year`, fill those columns.
5. The facade runs `vault_authorize` or `vault_sale`. The request builder of the provider reads the gateway token from
   the extension attribute.
6. The facade sets the method of the order payment to the provider code, and `AfterPaymentSaveObserver` links the token
   to the order payment.

Before the request builder of your vault commands sends the gateway token to the provider, check that the token is
active and hasn't expired, as the example below does.

## Where tokens show up

### Luma checkout

The Luma checkout shows the stored cards of the signed-in customer above the other payment methods:

- `Magento\Vault\Model\Ui\TokensConfigProvider` adds `checkoutConfig.payment.vault`. For each active vault method, it
  takes the entry for the provider code from its `tokenUiComponentProviders` argument, an implementation of
  `Magento\Vault\Model\Ui\TokenUiComponentProviderInterface`. That provider returns a
  `Magento\Vault\Model\Ui\TokenUiComponentInterface` for each token: the JavaScript component and its configuration,
  usually the vault code, the public hash and the details. The entries are keyed `<vault code>_<token ID>`. A
  provider method without an entry has no stored cards in the checkout.
- `Magento\Vault\Model\Ui\VaultConfigProvider` adds `checkoutConfig.vault.<vault code>.is_enabled` for the
  **Save for later use** checkbox.
- The `checkout_index_index.xml` of `Magento_Vault` adds the renderer list `vault`. Its component
  `Magento_Vault/js/view/payment/vault` creates a renderer for each entry of `checkoutConfig.payment.vault` in a group
  of its own, shown first. The renderers extend `Magento_Vault/js/view/payment/method-renderer/vault`.
- The plugin `Magento\Vault\Plugin\PaymentVaultConfigurationProcess` on
  `Magento\Checkout\Block\Checkout\LayoutProcessor` removes the renderers of inactive payment methods, but keeps the
  `vault` list while a vault method is active. It replaces the plugin `ProcessPaymentConfiguration` of
  `Magento_Payment`, which `Magento_Vault` disables.
- Selecting a stored card sends `POST /V1/carts/mine/set-payment-information` with the method `<vault code>_<token ID>`.
  The plugin `Magento\Vault\Plugin\PaymentVaultInformationManagement` on
  `Magento\Checkout\Api\PaymentInformationManagementInterface::savePaymentInformation()` turns it back into the vault
  code.

### Stored Payment Methods in the customer account

`Magento_Vault` adds **Stored Payment Methods** to the customer account navigation. The page `vault/cards/listaction`
requires a signed-in customer, and its layout `vault_cards_listaction.xml` contains two lists:

| Block | Class | Lists tokens of type |
|-------|-------|----------------------|
| `vault.cards.list` | `Magento\Vault\Block\Customer\CreditCards` | `card` |
| `vault.token.list` | `Magento\Vault\Block\Customer\AccountTokens` | `account` |

Each list takes the visible available tokens of the customer and renders each token with the first child block that
implements `Magento\Vault\Block\TokenRendererInterface` and whose `canRender()` returns `true`. A provider adds its
renderer as a child block in its own `vault_cards_listaction.xml`. A token without a renderer isn't shown, and neither
is a token of another type. `Magento\Vault\Block\AbstractCardRenderer` is the base for cards:
`getTokenDetails()` returns the decoded details, and `getIconForType()` returns the card icon of
`Magento\Payment\Model\CcConfigProvider`. The template `Magento_Vault::customer_account/credit_card.phtml` shows the
last four digits, the expiry date, the icon and a **Delete** button, which posts the public hash to
`vault/cards/deleteaction`.

### Admin order creation

An admin user can pay an order with a stored card of the customer in **Sales > Orders > Create New Order**:

- The vault method appears only if `canUseInternal()` returns `true`. Set `can_use_internal` on the vault method;
  otherwise the facade asks the provider method, whose card form may not work in the Admin.
- The plugin `Magento\Vault\Plugin\PaymentMethodProcess` on `Magento\Payment\Block\Form\Container::getMethods()` hides
  vault methods without tokens for the customer.
- The form block `Magento\Vault\Block\Form` adds a child block for each token that
  `Magento\Vault\Model\Ui\Adminhtml\TokensConfigProvider` returns. That class asks the entry for the provider code in
  its own `tokenUiComponentProviders` argument, in `etc/adminhtml/di.xml`; the component name is the block class and the
  configuration becomes the block data, including the template. It lists the active, visible, unexpired tokens of the
  customer for the website of the order or without a website. For an order without a customer, such as a reorder of a
  guest order, it uses the token linked to the payment of the original order.
- The provider's layout sets the template `Magento_Vault::form/vault.phtml` for the vault code with
  `setMethodFormTemplate`, in `sales_order_create_index.xml` and `sales_order_create_load_block_billing_method.xml`.
  The template contains the hidden field `payment[public_hash]` and starts `Magento_Vault/js/vault`, which selects the
  first token. The provider's token template and script copy the public hash of the selected token into the field.

### Instant Purchase

`Magento_InstantPurchase` shows an **Instant Purchase** button on the Luma product page. It places the order with a
stored token, the default shipping and billing addresses of the customer and the cheapest shipping method. It needs
`sales/instant_purchase/active` (**Stores > Configuration > Sales > Sales > Instant Purchase**, enabled by default) and
a vault method that supports it:

- `Magento\InstantPurchase\PaymentMethodIntegration\IntegrationsManager` treats an active vault method as supported if
  `payment/<vault code>/instant_purchase` is a group in the configuration, unless it contains `supported` with a value
  other than `1`.
- The group can name classes: `tokenFormat`
  (`Magento\InstantPurchase\PaymentMethodIntegration\PaymentTokenFormatterInterface`) for the text in the confirmation,
  by default the title of the vault method; `available` (`AvailabilityCheckerInterface`); and `additionalInformation`
  (`PaymentAdditionalInformationProviderInterface`) for extra additional information on the payment.
- `Magento\InstantPurchase\Model\PaymentMethodChoose\LastCreatedPaymentTokenChooser` picks the newest visible, active,
  unexpired token of the customer whose provider method is supported.

The order is placed with the vault method, and the additional information of the payment contains `instant-purchase`
with the value `true`.

### GraphQL

`Magento_VaultGraphQl` adds two operations for a signed-in customer:

| Operation | Result |
|-----------|--------|
| Query `customerPaymentTokens` | The visible available tokens of the customer with `public_hash`, `payment_method_code`, `type` and `details`, the JSON string of the details column |
| Mutation `deletePaymentToken(public_hash)` | Deletes the token like the repository does and returns `result` and the remaining tokens |

`type` is the enum `PaymentTokenTypeEnum`, which has only `card` and `account`.

To pay with a token, the client needs a way to send the public hash. `PaymentMethodInput` of `Magento_QuoteGraphQl`
has only `code` and `purchase_order_number`, so each payment method adds a field of its own to it, and an entry in
`Magento\QuoteGraphQl\Model\Cart\Payment\AdditionalDataProviderPool` that turns the field into `additional_data`. For
Payflow Pro, `Magento_PaypalGraphQl` adds `payflowpro_cc_vault: VaultTokenInput` with `public_hash`.

`available_payment_methods` of the cart lists the vault method while it's active, on the test store also for guests and
for customers without tokens.

### Delete and expire tokens

- A customer deletes a token in the customer account or with `deletePaymentToken`. Both call `delete()` of the
  repository, which sets `is_active` and `is_visible` to `0` and keeps the row and its links. Neither tells the
  provider, so the provider token stays valid. A second `deletePaymentToken` for the same token returns `true` again
  ([magento/magento2#36137](https://github.com/magento/magento2/issues/36137)).
- The Admin has no page for tokens. Deleting a customer deletes their token rows through the foreign key.
- No cron job deactivates expired tokens. `expires_at` works as a filter: the checkout, the customer account, GraphQL,
  Admin order creation and Instant Purchase offer a token only if it expires later than today 00:00 UTC. A token with
  `expires_at` `NULL` is never offered. Payflow Pro sets the first day after the card's expiry month, at most one year
  ahead.

## Build a vault-enabled payment method

`Vendor_VaultPayment` adds the card method **Card (Vendor)** (`vendor_card`) on the payment gateway pattern, with a
fake gateway client instead of a provider, and its vault method **Stored cards (Vendor)** (`vendor_card_vault`). It
authorizes or charges a card, stores a token when the customer asks for it, pays with stored tokens, and shows them in
the Luma checkout, the customer account, Admin order creation, Instant Purchase and GraphQL.

### Module files

The module lives in `app/code/Vendor/VaultPayment`:

```text
Vendor/VaultPayment/
├── Block/Customer/CardRenderer.php                  token row in Stored Payment Methods
├── Gateway/
│   ├── Http/Client/FakeClient.php                   answers like a gateway, without calling one
│   ├── Http/TransferFactory.php
│   ├── Request/
│   │   ├── CaptureDataBuilder.php
│   │   ├── CardDataBuilder.php                      nonce and "store in vault" for a new card
│   │   ├── PaymentDataBuilder.php                   amount, currency, order number
│   │   ├── SettlementDataBuilder.php                capture right away
│   │   └── VaultDataBuilder.php                     gateway token for a stored card
│   ├── Response/
│   │   ├── PaymentDetailsHandler.php                transaction ID and card data on the payment
│   │   └── VaultDetailsHandler.php                  creates the token
│   └── Validator/ResponseValidator.php
├── Model/
│   ├── Adminhtml/Source/PaymentAction.php
│   ├── GraphQl/AdditionalDataProvider.php
│   ├── InstantPurchase/TokenFormatter.php
│   └── Ui/
│       ├── Adminhtml/TokenUiComponentProvider.php
│       └── TokenUiComponentProvider.php
├── Observer/DataAssignObserver.php                  copies the nonce into the payment
├── etc/
│   ├── adminhtml/di.xml
│   ├── adminhtml/system.xml
│   ├── config.xml
│   ├── di.xml
│   ├── events.xml
│   ├── frontend/di.xml
│   ├── graphql/di.xml
│   ├── module.xml
│   └── schema.graphqls
├── registration.php
└── view/
    ├── adminhtml/
    │   ├── layout/sales_order_create_index.xml
    │   ├── layout/sales_order_create_load_block_billing_method.xml
    │   ├── templates/vault/token.phtml
    │   └── web/js/vault.js
    └── frontend/
        ├── layout/checkout_index_index.xml
        ├── layout/vault_cards_listaction.xml
        └── web/
            ├── js/view/payment/vendor-card.js
            ├── js/view/payment/method-renderer/vendor-card.js
            ├── js/view/payment/method-renderer/vendor-card-vault.js
            └── template/payment/vendor-card.html
```

`registration.php`:

```php
<?php

declare(strict_types=1);

use Magento\Framework\Component\ComponentRegistrar;

ComponentRegistrar::register(ComponentRegistrar::MODULE, 'Vendor_VaultPayment', __DIR__);
```

`etc/module.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Module/etc/module.xsd">
    <module name="Vendor_VaultPayment">
        <sequence>
            <module name="Magento_Payment"/>
            <module name="Magento_Sales"/>
            <module name="Magento_Checkout"/>
            <module name="Magento_Vault"/>
            <module name="Magento_QuoteGraphQl"/>
        </sequence>
    </module>
</config>
```

### Configuration

`etc/config.xml` declares both methods. Both are off until you enable them:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_Store:etc/config.xsd">
    <default>
        <payment>
            <vendor_card>
                <model>VendorCardFacade</model>
                <active>0</active>
                <title>Card (Vendor)</title>
                <payment_action>authorize</payment_action>
                <is_gateway>1</is_gateway>
                <can_use_checkout>1</can_use_checkout>
                <can_authorize>1</can_authorize>
                <can_capture>1</can_capture>
                <can_sale>1</can_sale>
                <can_authorize_vault>1</can_authorize_vault>
                <can_capture_vault>1</can_capture_vault>
                <debug>0</debug>
            </vendor_card>
            <vendor_card_vault>
                <model>VendorCardVaultFacade</model>
                <active>0</active>
                <title>Stored cards (Vendor)</title>
                <can_use_internal>1</can_use_internal>
                <instant_purchase>
                    <tokenFormat>Vendor\VaultPayment\Model\InstantPurchase\TokenFormatter</tokenFormat>
                </instant_purchase>
            </vendor_card_vault>
        </payment>
    </default>
</config>
```

The flags that matter for the vault:

- `can_authorize_vault` and `can_capture_vault` on the provider method feed `canAuthorize()` and `canCapture()` of the
  facade.
- `can_sale` lets the payment action `authorize_capture` run the `sale` command for a new card in one request.
- `can_use_internal` on the vault method offers stored cards in Admin order creation. The provider method doesn't set
  it, because the example has no card form for the Admin.
- `instant_purchase` makes the vault method available for Instant Purchase and names the formatter for the
  confirmation.

`etc/adminhtml/system.xml` adds the settings to **Stores > Configuration > Sales > Payment Methods**. The field
**Vault Enabled** belongs to the provider's group but writes the setting of the vault method:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_Config:etc/system_file.xsd">
    <system>
        <section id="payment">
            <group id="vendor_card" translate="label" type="text" sortOrder="900"
                   showInDefault="1" showInWebsite="1" showInStore="1">
                <label>Card (Vendor)</label>
                <field id="active" translate="label" type="select" sortOrder="10"
                       showInDefault="1" showInWebsite="1">
                    <label>Enabled</label>
                    <source_model>Magento\Config\Model\Config\Source\Yesno</source_model>
                </field>
                <field id="vault_active" translate="label" type="select" sortOrder="20"
                       showInDefault="1" showInWebsite="1">
                    <label>Vault Enabled</label>
                    <source_model>Magento\Config\Model\Config\Source\Yesno</source_model>
                    <config_path>payment/vendor_card_vault/active</config_path>
                </field>
                <field id="title" translate="label" type="text" sortOrder="30"
                       showInDefault="1" showInWebsite="1" showInStore="1">
                    <label>Title</label>
                </field>
                <field id="vault_title" translate="label" type="text" sortOrder="40"
                       showInDefault="1" showInWebsite="1" showInStore="1">
                    <label>Vault Title</label>
                    <config_path>payment/vendor_card_vault/title</config_path>
                </field>
                <field id="payment_action" translate="label" type="select" sortOrder="50"
                       showInDefault="1" showInWebsite="1">
                    <label>Payment Action</label>
                    <source_model>Vendor\VaultPayment\Model\Adminhtml\Source\PaymentAction</source_model>
                </field>
                <field id="debug" translate="label" type="select" sortOrder="60" showInDefault="1">
                    <label>Debug</label>
                    <source_model>Magento\Config\Model\Config\Source\Yesno</source_model>
                </field>
            </group>
        </section>
    </system>
</config>
```

`Model/Adminhtml/Source/PaymentAction.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\VaultPayment\Model\Adminhtml\Source;

use Magento\Framework\Data\OptionSourceInterface;
use Magento\Payment\Model\MethodInterface;

class PaymentAction implements OptionSourceInterface
{
    public function toOptionArray(): array
    {
        return [
            ['value' => MethodInterface::ACTION_AUTHORIZE, 'label' => __('Authorize Only')],
            ['value' => MethodInterface::ACTION_AUTHORIZE_CAPTURE, 'label' => __('Authorize and Capture')],
        ];
    }
}
```

`bin/magento config:set` accepts only paths that a `system.xml` declares, so without the **Payment Action** field,
`config:set payment/vendor_card/payment_action` fails with "The "payment/vendor_card/payment_action" path doesn't
exist."

### The methods and the commands

`etc/di.xml` declares the provider method as a `Magento\Payment\Model\Method\Adapter`, the vault method as a
`Magento\Vault\Model\Method\Vault` with the provider method as `vaultProvider`, and one command pool for both. The
command manager under `vendor_card` in `CommandManagerPool` is how the facade finds `vault_authorize` and `vault_sale`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <!-- The provider method: payment/vendor_card -->
    <virtualType name="VendorCardFacade" type="Magento\Payment\Model\Method\Adapter">
        <arguments>
            <argument name="code" xsi:type="string">vendor_card</argument>
            <argument name="formBlockType" xsi:type="string">Magento\Payment\Block\Form</argument>
            <argument name="infoBlockType" xsi:type="string">Magento\Payment\Block\Info</argument>
            <argument name="valueHandlerPool" xsi:type="object">VendorCardValueHandlerPool</argument>
            <argument name="commandPool" xsi:type="object">VendorCardCommandPool</argument>
        </arguments>
    </virtualType>
    <virtualType name="VendorCardConfig" type="Magento\Payment\Gateway\Config\Config">
        <arguments>
            <argument name="methodCode" xsi:type="string">vendor_card</argument>
        </arguments>
    </virtualType>
    <virtualType name="VendorCardValueHandler" type="Magento\Payment\Gateway\Config\ConfigValueHandler">
        <arguments>
            <argument name="configInterface" xsi:type="object">VendorCardConfig</argument>
        </arguments>
    </virtualType>
    <virtualType name="VendorCardValueHandlerPool" type="Magento\Payment\Gateway\Config\ValueHandlerPool">
        <arguments>
            <argument name="handlers" xsi:type="array">
                <item name="default" xsi:type="string">VendorCardValueHandler</item>
            </argument>
        </arguments>
    </virtualType>

    <!-- The vault method: payment/vendor_card_vault -->
    <virtualType name="VendorCardVaultFacade" type="Magento\Vault\Model\Method\Vault">
        <arguments>
            <argument name="code" xsi:type="string">vendor_card_vault</argument>
            <argument name="config" xsi:type="object">VendorCardVaultConfig</argument>
            <argument name="valueHandlerPool" xsi:type="object">VendorCardVaultValueHandlerPool</argument>
            <argument name="vaultProvider" xsi:type="object">VendorCardFacade</argument>
        </arguments>
    </virtualType>
    <virtualType name="VendorCardVaultConfig" type="Magento\Payment\Gateway\Config\Config">
        <arguments>
            <argument name="methodCode" xsi:type="string">vendor_card_vault</argument>
        </arguments>
    </virtualType>
    <virtualType name="VendorCardVaultValueHandler" type="VaultPaymentDefaultValueHandler">
        <arguments>
            <argument name="configInterface" xsi:type="object">VendorCardVaultConfig</argument>
        </arguments>
    </virtualType>
    <virtualType name="VendorCardVaultValueHandlerPool" type="VaultPaymentValueHandlerPool">
        <arguments>
            <argument name="handlers" xsi:type="array">
                <item name="default" xsi:type="string">VendorCardVaultValueHandler</item>
            </argument>
        </arguments>
    </virtualType>

    <!-- Commands. The vault facade finds them through the command manager registered for vendor_card. -->
    <virtualType name="VendorCardCommandPool" type="Magento\Payment\Gateway\Command\CommandPool">
        <arguments>
            <argument name="commands" xsi:type="array">
                <item name="authorize" xsi:type="string">VendorCardAuthorizeCommand</item>
                <item name="sale" xsi:type="string">VendorCardSaleCommand</item>
                <item name="capture" xsi:type="string">VendorCardCaptureCommand</item>
                <item name="vault_authorize" xsi:type="string">VendorCardVaultAuthorizeCommand</item>
                <item name="vault_sale" xsi:type="string">VendorCardVaultSaleCommand</item>
            </argument>
        </arguments>
    </virtualType>
    <virtualType name="VendorCardCommandManager" type="Magento\Payment\Gateway\Command\CommandManager">
        <arguments>
            <argument name="commandPool" xsi:type="object">VendorCardCommandPool</argument>
        </arguments>
    </virtualType>
    <type name="Magento\Payment\Gateway\Command\CommandManagerPool">
        <arguments>
            <argument name="executors" xsi:type="array">
                <item name="vendor_card" xsi:type="string">VendorCardCommandManager</item>
            </argument>
        </arguments>
    </type>

    <virtualType name="VendorCardAuthorizeCommand" type="Magento\Payment\Gateway\Command\GatewayCommand">
        <arguments>
            <argument name="requestBuilder" xsi:type="object">VendorCardAuthorizeRequest</argument>
            <argument name="handler" xsi:type="object">VendorCardResponseHandler</argument>
            <argument name="transferFactory" xsi:type="object">Vendor\VaultPayment\Gateway\Http\TransferFactory</argument>
            <argument name="client" xsi:type="object">Vendor\VaultPayment\Gateway\Http\Client\FakeClient</argument>
            <argument name="validator" xsi:type="object">Vendor\VaultPayment\Gateway\Validator\ResponseValidator</argument>
        </arguments>
    </virtualType>
    <virtualType name="VendorCardSaleCommand" type="VendorCardAuthorizeCommand">
        <arguments>
            <argument name="requestBuilder" xsi:type="object">VendorCardSaleRequest</argument>
        </arguments>
    </virtualType>
    <virtualType name="VendorCardCaptureCommand" type="VendorCardAuthorizeCommand">
        <arguments>
            <argument name="requestBuilder" xsi:type="object">Vendor\VaultPayment\Gateway\Request\CaptureDataBuilder</argument>
            <argument name="handler" xsi:type="object">Vendor\VaultPayment\Gateway\Response\PaymentDetailsHandler</argument>
        </arguments>
    </virtualType>
    <virtualType name="VendorCardVaultAuthorizeCommand" type="VendorCardAuthorizeCommand">
        <arguments>
            <argument name="requestBuilder" xsi:type="object">VendorCardVaultAuthorizeRequest</argument>
            <argument name="handler" xsi:type="object">Vendor\VaultPayment\Gateway\Response\PaymentDetailsHandler</argument>
        </arguments>
    </virtualType>
    <virtualType name="VendorCardVaultSaleCommand" type="VendorCardVaultAuthorizeCommand">
        <arguments>
            <argument name="requestBuilder" xsi:type="object">VendorCardVaultSaleRequest</argument>
        </arguments>
    </virtualType>

    <!-- Requests -->
    <virtualType name="VendorCardAuthorizeRequest" type="Magento\Payment\Gateway\Request\BuilderComposite">
        <arguments>
            <argument name="builders" xsi:type="array">
                <item name="payment" xsi:type="string">Vendor\VaultPayment\Gateway\Request\PaymentDataBuilder</item>
                <item name="card" xsi:type="string">Vendor\VaultPayment\Gateway\Request\CardDataBuilder</item>
            </argument>
        </arguments>
    </virtualType>
    <virtualType name="VendorCardSaleRequest" type="Magento\Payment\Gateway\Request\BuilderComposite">
        <arguments>
            <argument name="builders" xsi:type="array">
                <item name="authorize" xsi:type="string">VendorCardAuthorizeRequest</item>
                <item name="settlement" xsi:type="string">Vendor\VaultPayment\Gateway\Request\SettlementDataBuilder</item>
            </argument>
        </arguments>
    </virtualType>
    <virtualType name="VendorCardVaultAuthorizeRequest" type="Magento\Payment\Gateway\Request\BuilderComposite">
        <arguments>
            <argument name="builders" xsi:type="array">
                <item name="payment" xsi:type="string">Vendor\VaultPayment\Gateway\Request\PaymentDataBuilder</item>
                <item name="vault" xsi:type="string">Vendor\VaultPayment\Gateway\Request\VaultDataBuilder</item>
            </argument>
        </arguments>
    </virtualType>
    <virtualType name="VendorCardVaultSaleRequest" type="Magento\Payment\Gateway\Request\BuilderComposite">
        <arguments>
            <argument name="builders" xsi:type="array">
                <item name="authorize" xsi:type="string">VendorCardVaultAuthorizeRequest</item>
                <item name="settlement" xsi:type="string">Vendor\VaultPayment\Gateway\Request\SettlementDataBuilder</item>
            </argument>
        </arguments>
    </virtualType>

    <!-- Responses -->
    <virtualType name="VendorCardResponseHandler" type="Magento\Payment\Gateway\Response\HandlerChain">
        <arguments>
            <argument name="handlers" xsi:type="array">
                <item name="payment" xsi:type="string">Vendor\VaultPayment\Gateway\Response\PaymentDetailsHandler</item>
                <item name="vault" xsi:type="string">Vendor\VaultPayment\Gateway\Response\VaultDetailsHandler</item>
            </argument>
        </arguments>
    </virtualType>

    <!-- Client and logging to var/log/payment.log while payment/vendor_card/debug is 1 -->
    <virtualType name="VendorCardLogger" type="Magento\Payment\Model\Method\Logger">
        <arguments>
            <argument name="config" xsi:type="object">VendorCardConfig</argument>
        </arguments>
    </virtualType>
    <type name="Vendor\VaultPayment\Gateway\Http\Client\FakeClient">
        <arguments>
            <argument name="logger" xsi:type="object">VendorCardLogger</argument>
        </arguments>
    </type>
</config>
```

All commands share the client, the transfer factory and the validator; they differ in the request they build and in
the handlers. Only the commands for a new card run `VaultDetailsHandler`. The vault commands don't need it, because
their token already exists.

### The fake gateway client

A real client sends the request to the provider's API over HTTPS with the credentials from the configuration, and
returns the decoded answer. This one decides the answer from the request: a nonce of `fake-declined-nonce` or an empty
nonce is declined, other requests are approved with a random transaction ID, and a request for a new card returns the
card data of a test Visa card and, if `store_in_vault` is set, a token. It logs the request and the answer to
`var/log/payment.log` through `Magento\Payment\Model\Method\Logger` while `payment/vendor_card/debug` is `1`.
`Gateway/Http/Client/FakeClient.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\VaultPayment\Gateway\Http\Client;

use Magento\Payment\Gateway\Http\ClientInterface;
use Magento\Payment\Gateway\Http\TransferInterface;
use Magento\Payment\Model\Method\Logger;

/**
 * Answers like a card gateway without calling one. Replace it with a client for your provider's API.
 */
class FakeClient implements ClientInterface
{
    public function __construct(
        private readonly Logger $logger
    ) {
    }

    public function placeRequest(TransferInterface $transferObject): array
    {
        $request = $transferObject->getBody();
        $response = $this->answer($request);
        $this->logger->debug(['request' => $request, 'response' => $response]);

        return $response;
    }

    private function answer(array $request): array
    {
        $nonce = $request['payment_method_nonce'] ?? null;
        if ($nonce === '' || $nonce === 'fake-declined-nonce') {
            return ['status' => 'declined', 'message' => 'The card was declined.'];
        }

        $response = [
            'status' => 'approved',
            'transaction_id' => 'fake-txn-' . bin2hex(random_bytes(4)),
        ];
        if ($nonce !== null) {
            $response['card'] = ['type' => 'VI', 'last4' => '1111', 'exp_month' => '12', 'exp_year' => '2030'];
            if (!empty($request['store_in_vault'])) {
                $response['token'] = 'fake-tok-' . bin2hex(random_bytes(8));
            }
        }

        return $response;
    }
}
```

`Gateway/Http/TransferFactory.php` wraps the request for the client:

```php
<?php

declare(strict_types=1);

namespace Vendor\VaultPayment\Gateway\Http;

use Magento\Payment\Gateway\Http\TransferBuilder;
use Magento\Payment\Gateway\Http\TransferFactoryInterface;
use Magento\Payment\Gateway\Http\TransferInterface;

class TransferFactory implements TransferFactoryInterface
{
    public function __construct(
        private readonly TransferBuilder $transferBuilder
    ) {
    }

    public function create(array $request): TransferInterface
    {
        return $this->transferBuilder
            ->setMethod('POST')
            ->setBody($request)
            ->build();
    }
}
```

`Gateway/Validator/ResponseValidator.php` fails the command unless the answer is approved. `GatewayCommand` then
throws a `CommandException` with "Transaction has been declined. Please try again later.", unless an error message
mapper is configured:

```php
<?php

declare(strict_types=1);

namespace Vendor\VaultPayment\Gateway\Validator;

use Magento\Payment\Gateway\Helper\SubjectReader;
use Magento\Payment\Gateway\Validator\AbstractValidator;
use Magento\Payment\Gateway\Validator\ResultInterface;

class ResponseValidator extends AbstractValidator
{
    public function validate(array $validationSubject): ResultInterface
    {
        $response = SubjectReader::readResponse($validationSubject);
        if (($response['status'] ?? '') === 'approved') {
            return $this->createResult(true);
        }

        return $this->createResult(false, [__((string) ($response['message'] ?? 'The payment was declined.'))]);
    }
}
```

### Requests

`Gateway/Request/PaymentDataBuilder.php` adds what every payment request needs. `getCurrencyCode()` of the order
adapter returns the base currency, which matches the base amount that Mage-OS passes to the command:

```php
<?php

declare(strict_types=1);

namespace Vendor\VaultPayment\Gateway\Request;

use Magento\Payment\Gateway\Helper\SubjectReader;
use Magento\Payment\Gateway\Request\BuilderInterface;

class PaymentDataBuilder implements BuilderInterface
{
    public function build(array $buildSubject): array
    {
        $order = SubjectReader::readPayment($buildSubject)->getOrder();

        return [
            'amount' => number_format((float) SubjectReader::readAmount($buildSubject), 2, '.', ''),
            'currency' => $order->getCurrencyCode(),
            'order_id' => $order->getOrderIncrementId(),
        ];
    }
}
```

`Gateway/Request/CardDataBuilder.php` adds the nonce of a new card and asks for a token only if a signed-in customer
opted in. With a real provider, the nonce comes from the provider's card form in the browser, so card numbers never
reach Mage-OS:

```php
<?php

declare(strict_types=1);

namespace Vendor\VaultPayment\Gateway\Request;

use Magento\Payment\Gateway\Helper\SubjectReader;
use Magento\Payment\Gateway\Request\BuilderInterface;
use Magento\Vault\Model\Ui\VaultConfigProvider;

class CardDataBuilder implements BuilderInterface
{
    public function build(array $buildSubject): array
    {
        $paymentDO = SubjectReader::readPayment($buildSubject);
        $payment = $paymentDO->getPayment();
        $storeInVault = (bool) $payment->getAdditionalInformation(VaultConfigProvider::IS_ACTIVE_CODE)
            && $paymentDO->getOrder()->getCustomerId() !== null;

        return [
            'payment_method_nonce' => (string) $payment->getAdditionalInformation('payment_method_nonce'),
            'store_in_vault' => $storeInVault,
        ];
    }
}
```

`Gateway/Request/VaultDataBuilder.php` sends the gateway token of the stored card instead. It refuses deleted and
expired tokens, which the facade doesn't check (see the warning in
[How a stored token pays](#content-how-a-stored-token-pays)). It throws a `CommandException`, because the GraphQL
`placeOrder` mutation shows the message of a `CommandException`, but replaces the message of a plain
`LocalizedException` with "A server error stopped your order from being placed":

```php
<?php

declare(strict_types=1);

namespace Vendor\VaultPayment\Gateway\Request;

use DateTimeImmutable;
use DateTimeZone;
use Magento\Payment\Gateway\Command\CommandException;
use Magento\Payment\Gateway\Helper\ContextHelper;
use Magento\Payment\Gateway\Helper\SubjectReader;
use Magento\Payment\Gateway\Request\BuilderInterface;
use Magento\Vault\Api\Data\PaymentTokenInterface;

class VaultDataBuilder implements BuilderInterface
{
    public function build(array $buildSubject): array
    {
        $payment = SubjectReader::readPayment($buildSubject)->getPayment();
        ContextHelper::assertOrderPayment($payment);
        $token = $payment->getExtensionAttributes()->getVaultPaymentToken();

        // The vault facade loads the token by its public hash without checking these flags.
        if (!$token->getIsActive() || $this->isExpired($token)) {
            throw new CommandException(__('The stored card is no longer available. Choose another payment method.'));
        }

        return ['payment_method_token' => $token->getGatewayToken()];
    }

    private function isExpired(PaymentTokenInterface $token): bool
    {
        $utc = new DateTimeZone('UTC');

        return $token->getExpiresAt() !== null
            && new DateTimeImmutable($token->getExpiresAt(), $utc) <= new DateTimeImmutable('now', $utc);
    }
}
```

`Gateway/Request/SettlementDataBuilder.php` turns an authorization into a charge for `sale` and `vault_sale`:

```php
<?php

declare(strict_types=1);

namespace Vendor\VaultPayment\Gateway\Request;

use Magento\Payment\Gateway\Request\BuilderInterface;

class SettlementDataBuilder implements BuilderInterface
{
    public function build(array $buildSubject): array
    {
        return ['submit_for_settlement' => true];
    }
}
```

`Gateway/Request/CaptureDataBuilder.php` captures the authorization whose ID `PaymentDetailsHandler` stored in
`cc_trans_id`:

```php
<?php

declare(strict_types=1);

namespace Vendor\VaultPayment\Gateway\Request;

use Magento\Payment\Gateway\Helper\SubjectReader;
use Magento\Payment\Gateway\Request\BuilderInterface;

class CaptureDataBuilder implements BuilderInterface
{
    public function build(array $buildSubject): array
    {
        $payment = SubjectReader::readPayment($buildSubject)->getPayment();

        return [
            'transaction_id' => $payment->getCcTransId(),
            'amount' => number_format((float) SubjectReader::readAmount($buildSubject), 2, '.', ''),
        ];
    }
}
```

The nonce reaches the payment through `additional_data`. `etc/events.xml` registers an observer for the event that
the adapter of `vendor_card` dispatches in `assignData()`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Event/etc/events.xsd">
    <event name="payment_method_assign_data_vendor_card">
        <observer name="vendor_card_data_assign" instance="Vendor\VaultPayment\Observer\DataAssignObserver"/>
    </event>
</config>
```

`Observer/DataAssignObserver.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\VaultPayment\Observer;

use Magento\Framework\Event\Observer;
use Magento\Payment\Observer\AbstractDataAssignObserver;
use Magento\Quote\Api\Data\PaymentInterface;

class DataAssignObserver extends AbstractDataAssignObserver
{
    public function execute(Observer $observer): void
    {
        $additionalData = $this->readDataArgument($observer)->getData(PaymentInterface::KEY_ADDITIONAL_DATA);
        if (!is_array($additionalData) || empty($additionalData['payment_method_nonce'])) {
            return;
        }

        $this->readPaymentModelArgument($observer)->setAdditionalInformation(
            'payment_method_nonce',
            (string) $additionalData['payment_method_nonce']
        );
    }
}
```

### Create the token

`Gateway/Response/PaymentDetailsHandler.php` stores the transaction ID and the card data on the order payment and
removes the nonce, which can't be used twice:

```php
<?php

declare(strict_types=1);

namespace Vendor\VaultPayment\Gateway\Response;

use Magento\Payment\Gateway\Helper\ContextHelper;
use Magento\Payment\Gateway\Helper\SubjectReader;
use Magento\Payment\Gateway\Response\HandlerInterface;

class PaymentDetailsHandler implements HandlerInterface
{
    public function handle(array $handlingSubject, array $response): void
    {
        $payment = SubjectReader::readPayment($handlingSubject)->getPayment();
        ContextHelper::assertOrderPayment($payment);

        $payment->setTransactionId($response['transaction_id']);
        $payment->setCcTransId($response['transaction_id']);
        $payment->setIsTransactionClosed(false);
        $payment->unsAdditionalInformation('payment_method_nonce');

        if (isset($response['card'])) {
            $payment->setCcType($response['card']['type']);
            $payment->setCcLast4($response['card']['last4']);
            $payment->setCcExpMonth($response['card']['exp_month']);
            $payment->setCcExpYear($response['card']['exp_year']);
        }
    }
}
```

`Gateway/Response/VaultDetailsHandler.php` turns the token in the answer into a vault token and sets it as the
extension attribute of the order payment. `AfterPaymentSaveObserver` of `Magento_Vault` saves it when the order is
saved. The details use the keys of Payflow Pro, which are columns of `sales_order_payment`, so the facade fills those
columns for orders paid with the token. The token expires after the card's expiry month:

```php
<?php

declare(strict_types=1);

namespace Vendor\VaultPayment\Gateway\Response;

use DateTimeImmutable;
use DateTimeZone;
use Magento\Framework\Serialize\Serializer\Json;
use Magento\Payment\Gateway\Helper\ContextHelper;
use Magento\Payment\Gateway\Helper\SubjectReader;
use Magento\Payment\Gateway\Response\HandlerInterface;
use Magento\Sales\Api\Data\OrderPaymentExtensionInterfaceFactory;
use Magento\Vault\Api\Data\PaymentTokenFactoryInterface;

class VaultDetailsHandler implements HandlerInterface
{
    public function __construct(
        private readonly PaymentTokenFactoryInterface $paymentTokenFactory,
        private readonly OrderPaymentExtensionInterfaceFactory $paymentExtensionFactory,
        private readonly Json $json
    ) {
    }

    public function handle(array $handlingSubject, array $response): void
    {
        if (empty($response['token']) || empty($response['card'])) {
            return;
        }

        $payment = SubjectReader::readPayment($handlingSubject)->getPayment();
        ContextHelper::assertOrderPayment($payment);
        $card = $response['card'];

        $token = $this->paymentTokenFactory->create(PaymentTokenFactoryInterface::TOKEN_TYPE_CREDIT_CARD);
        $token->setGatewayToken($response['token']);
        $token->setExpiresAt($this->getExpiresAt((int) $card['exp_year'], (int) $card['exp_month']));
        $token->setTokenDetails($this->json->serialize([
            'cc_type' => $card['type'],
            'cc_last_4' => $card['last4'],
            'cc_exp_month' => $card['exp_month'],
            'cc_exp_year' => $card['exp_year'],
        ]));

        $extensionAttributes = $payment->getExtensionAttributes() ?? $this->paymentExtensionFactory->create();
        $extensionAttributes->setVaultPaymentToken($token);
        $payment->setExtensionAttributes($extensionAttributes);
    }

    private function getExpiresAt(int $year, int $month): string
    {
        // The card can be used until the end of its expiry month.
        return (new DateTimeImmutable(sprintf('%04d-%02d-01', $year, $month), new DateTimeZone('UTC')))
            ->modify('+1 month')
            ->format('Y-m-d 00:00:00');
    }
}
```

### Show stored cards in the customer account

`view/frontend/layout/vault_cards_listaction.xml` adds the renderer to the card list of the customer account:

```xml
<?xml version="1.0"?>
<page xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:noNamespaceSchemaLocation="urn:magento:framework:View/Layout/etc/page_configuration.xsd">
    <body>
        <referenceBlock name="vault.cards.list">
            <block class="Vendor\VaultPayment\Block\Customer\CardRenderer" name="vendor.card.renderer"
                   template="Magento_Vault::customer_account/credit_card.phtml"/>
        </referenceBlock>
    </body>
</page>
```

`Block/Customer/CardRenderer.php` renders the tokens of `vendor_card` with the template of `Magento_Vault`:

```php
<?php

declare(strict_types=1);

namespace Vendor\VaultPayment\Block\Customer;

use Magento\Vault\Api\Data\PaymentTokenInterface;
use Magento\Vault\Block\AbstractCardRenderer;

class CardRenderer extends AbstractCardRenderer
{
    public function canRender(PaymentTokenInterface $token): bool
    {
        return $token->getPaymentMethodCode() === 'vendor_card';
    }

    public function getNumberLast4Digits(): string
    {
        return (string) $this->getTokenDetails()['cc_last_4'];
    }

    public function getExpDate(): string
    {
        return $this->getTokenDetails()['cc_exp_month'] . '/' . $this->getTokenDetails()['cc_exp_year'];
    }

    public function getIconUrl(): string
    {
        return (string) $this->getIconForType($this->getTokenDetails()['cc_type'])['url'];
    }

    public function getIconHeight(): int
    {
        return (int) $this->getIconForType($this->getTokenDetails()['cc_type'])['height'];
    }

    public function getIconWidth(): int
    {
        return (int) $this->getIconForType($this->getTokenDetails()['cc_type'])['width'];
    }
}
```

### Add the Luma checkout renderers

`etc/frontend/di.xml` registers the token component provider for the checkout under the provider code:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <type name="Magento\Vault\Model\Ui\TokensConfigProvider">
        <arguments>
            <argument name="tokenUiComponentProviders" xsi:type="array">
                <item name="vendor_card" xsi:type="object">Vendor\VaultPayment\Model\Ui\TokenUiComponentProvider</item>
            </argument>
        </arguments>
    </type>
</config>
```

`Model/Ui/TokenUiComponentProvider.php` returns the renderer component for a stored card. `code` is the vault method,
which the renderer sends as the payment method:

```php
<?php

declare(strict_types=1);

namespace Vendor\VaultPayment\Model\Ui;

use Magento\Framework\Serialize\Serializer\Json;
use Magento\Vault\Api\Data\PaymentTokenInterface;
use Magento\Vault\Model\Ui\TokenUiComponentInterface;
use Magento\Vault\Model\Ui\TokenUiComponentInterfaceFactory;
use Magento\Vault\Model\Ui\TokenUiComponentProviderInterface;

class TokenUiComponentProvider implements TokenUiComponentProviderInterface
{
    public function __construct(
        private readonly TokenUiComponentInterfaceFactory $componentFactory,
        private readonly Json $json
    ) {
    }

    public function getComponentForToken(PaymentTokenInterface $paymentToken): TokenUiComponentInterface
    {
        return $this->componentFactory->create([
            'config' => [
                'code' => 'vendor_card_vault',
                TokenUiComponentProviderInterface::COMPONENT_DETAILS => $this->json->unserialize(
                    $paymentToken->getTokenDetails() ?: '{}'
                ),
                TokenUiComponentProviderInterface::COMPONENT_PUBLIC_HASH => $paymentToken->getPublicHash(),
            ],
            'name' => 'Vendor_VaultPayment/js/view/payment/method-renderer/vendor-card-vault',
        ]);
    }
}
```

`view/frontend/web/js/view/payment/method-renderer/vendor-card-vault.js` extends the vault renderer of
`Magento_Vault` and reads the details. Its `getData()`, inherited, sends the vault code and the public hash:

```javascript
define([
    'Magento_Vault/js/view/payment/method-renderer/vault'
], function (VaultComponent) {
    'use strict';

    return VaultComponent.extend({
        getToken: function () {
            return this.publicHash;
        },

        getMaskedCard: function () {
            return this.details['cc_last_4'];
        },

        getExpirationDate: function () {
            return this.details['cc_exp_month'] + '/' + this.details['cc_exp_year'];
        },

        getCardType: function () {
            return this.details['cc_type'];
        }
    });
});
```

The provider method needs a renderer of its own, registered as described in
[Customize the Luma checkout](/docs/{{version}}/customize-the-luma-checkout#content-register-the-renderer).
`view/frontend/layout/checkout_index_index.xml`:

```xml
<?xml version="1.0"?>
<page xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:noNamespaceSchemaLocation="urn:magento:framework:View/Layout/etc/page_configuration.xsd">
    <body>
        <referenceBlock name="checkout.root">
            <arguments>
                <argument name="jsLayout" xsi:type="array">
                    <item name="components" xsi:type="array">
                        <item name="checkout" xsi:type="array">
                            <item name="children" xsi:type="array">
                                <item name="steps" xsi:type="array">
                                    <item name="children" xsi:type="array">
                                        <item name="billing-step" xsi:type="array">
                                            <item name="children" xsi:type="array">
                                                <item name="payment" xsi:type="array">
                                                    <item name="children" xsi:type="array">
                                                        <item name="renders" xsi:type="array">
                                                            <item name="children" xsi:type="array">
                                                                <item name="vendor-card" xsi:type="array">
                                                                    <item name="component" xsi:type="string">Vendor_VaultPayment/js/view/payment/vendor-card</item>
                                                                    <item name="methods" xsi:type="array">
                                                                        <item name="vendor_card" xsi:type="array">
                                                                            <item name="isBillingAddressRequired" xsi:type="boolean">true</item>
                                                                        </item>
                                                                    </item>
                                                                </item>
                                                            </item>
                                                        </item>
                                                    </item>
                                                </item>
                                            </item>
                                        </item>
                                    </item>
                                </item>
                            </item>
                        </item>
                    </item>
                </argument>
            </arguments>
        </referenceBlock>
    </body>
</page>
```

`view/frontend/web/js/view/payment/vendor-card.js`:

```javascript
define([
    'uiComponent',
    'Magento_Checkout/js/model/payment/renderer-list'
], function (Component, rendererList) {
    'use strict';

    rendererList.push({
        type: 'vendor_card',
        component: 'Vendor_VaultPayment/js/view/payment/method-renderer/vendor-card'
    });

    return Component.extend({});
});
```

`view/frontend/web/js/view/payment/method-renderer/vendor-card.js` uses `vault-enabler` of `Magento_Vault` for the
**Save for later use** checkbox and adds its value to the payment data:

```javascript
define([
    'Magento_Checkout/js/view/payment/default',
    'Magento_Vault/js/view/payment/vault-enabler'
], function (Component, VaultEnabler) {
    'use strict';

    return Component.extend({
        defaults: {
            template: 'Vendor_VaultPayment/payment/vendor-card',
            nonce: 'fake-valid-nonce'
        },

        initialize: function () {
            this._super();
            this.vaultEnabler = new VaultEnabler();
            this.vaultEnabler.setPaymentCode(this.getVaultCode());

            return this;
        },

        initObservable: function () {
            this._super().observe(['nonce']);

            return this;
        },

        getData: function () {
            var data = {
                method: this.getCode(),
                'additional_data': {
                    'payment_method_nonce': this.nonce()
                }
            };

            this.vaultEnabler.visitAdditionalData(data);

            return data;
        },

        isVaultEnabled: function () {
            return this.vaultEnabler.isVaultEnabled();
        },

        getVaultCode: function () {
            return 'vendor_card_vault';
        }
    });
});
```

`view/frontend/web/template/payment/vendor-card.html` has a test field for the nonce where a real integration loads
the provider's card form:

```html
<div class="payment-method" data-bind="css: {'_active': (getCode() == isChecked())}">
    <div class="payment-method-title field choice">
        <input type="radio"
               name="payment[method]"
               class="radio"
               data-bind="attr: {'id': getCode()}, value: getCode(), checked: isChecked, click: selectPaymentMethod, visible: isRadioButtonVisible()">
        <label data-bind="attr: {'for': getCode()}" class="label"><span data-bind="text: getTitle()"></span></label>
    </div>
    <div class="payment-method-content">
        <!-- ko foreach: getRegion('messages') -->
        <!-- ko template: getTemplate() --><!-- /ko -->
        <!--/ko-->
        <div class="payment-method-billing-address">
            <!-- ko foreach: $parent.getRegion(getBillingAddressFormName()) -->
            <!-- ko template: getTemplate() --><!-- /ko -->
            <!--/ko-->
        </div>
        <!-- The provider's card form goes here. It returns the nonce; this test input stands in for it. -->
        <div class="field">
            <label class="label" data-bind="attr: {'for': getCode() + '_nonce'}">
                <span data-bind="i18n: 'Test nonce'"></span>
            </label>
            <div class="control">
                <input type="text" class="input-text" data-bind="attr: {'id': getCode() + '_nonce'}, textInput: nonce">
            </div>
        </div>
        <!-- ko if: (isVaultEnabled())-->
        <div class="field choice">
            <input type="checkbox"
                   class="checkbox"
                   data-bind="attr: {'id': getCode() + '_enable_vault'}, checked: vaultEnabler.isActivePaymentTokenEnabler">
            <label class="label" data-bind="attr: {'for': getCode() + '_enable_vault'}">
                <span data-bind="i18n: 'Save for later use.'"></span>
            </label>
        </div>
        <!-- /ko -->
        <div class="checkout-agreements-block">
            <!-- ko foreach: $parent.getRegion('before-place-order') -->
            <!-- ko template: getTemplate() --><!-- /ko -->
            <!--/ko-->
        </div>
        <div class="actions-toolbar">
            <div class="primary">
                <button class="action primary checkout"
                        type="submit"
                        data-bind="click: placeOrder, attr: {title: $t('Place Order')}, css: {disabled: !isPlaceOrderActionAllowed()}, enable: (getCode() == isChecked())"
                        disabled>
                    <span data-bind="i18n: 'Place Order'"></span>
                </button>
            </div>
        </div>
    </div>
</div>
```

### Pay with stored cards in the Admin

`etc/adminhtml/di.xml` registers the token component provider for the Admin:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <type name="Magento\Vault\Model\Ui\Adminhtml\TokensConfigProvider">
        <arguments>
            <argument name="tokenUiComponentProviders" xsi:type="array">
                <item name="vendor_card" xsi:type="object">Vendor\VaultPayment\Model\Ui\Adminhtml\TokenUiComponentProvider</item>
            </argument>
        </arguments>
    </type>
</config>
```

`Model/Ui/Adminhtml/TokenUiComponentProvider.php` returns a template block for each token:

```php
<?php

declare(strict_types=1);

namespace Vendor\VaultPayment\Model\Ui\Adminhtml;

use Magento\Framework\Serialize\Serializer\Json;
use Magento\Framework\View\Element\Template;
use Magento\Vault\Api\Data\PaymentTokenInterface;
use Magento\Vault\Model\Ui\TokenUiComponentInterface;
use Magento\Vault\Model\Ui\TokenUiComponentInterfaceFactory;
use Magento\Vault\Model\Ui\TokenUiComponentProviderInterface;

class TokenUiComponentProvider implements TokenUiComponentProviderInterface
{
    public function __construct(
        private readonly TokenUiComponentInterfaceFactory $componentFactory,
        private readonly Json $json
    ) {
    }

    public function getComponentForToken(PaymentTokenInterface $paymentToken): TokenUiComponentInterface
    {
        return $this->componentFactory->create([
            'config' => [
                TokenUiComponentProviderInterface::COMPONENT_DETAILS => $this->json->unserialize(
                    $paymentToken->getTokenDetails() ?: '{}'
                ),
                TokenUiComponentProviderInterface::COMPONENT_PUBLIC_HASH => $paymentToken->getPublicHash(),
                'template' => 'Vendor_VaultPayment::vault/token.phtml',
            ],
            'name' => Template::class,
        ]);
    }
}
```

`view/adminhtml/layout/sales_order_create_index.xml` sets the form template of `Magento_Vault` for the vault method
when the page loads:

```xml
<?xml version="1.0"?>
<page xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:noNamespaceSchemaLocation="urn:magento:framework:View/Layout/etc/page_configuration.xsd">
    <body>
        <referenceBlock name="order_create_billing_form">
            <action method="setMethodFormTemplate">
                <argument name="method" xsi:type="string">vendor_card_vault</argument>
                <argument name="template" xsi:type="string">Magento_Vault::form/vault.phtml</argument>
            </action>
        </referenceBlock>
    </body>
</page>
```

`view/adminhtml/layout/sales_order_create_load_block_billing_method.xml` does the same when the payment block is
reloaded, for example after the shipping method changes:

```xml
<?xml version="1.0"?>
<page xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:noNamespaceSchemaLocation="urn:magento:framework:View/Layout/etc/page_configuration.xsd">
    <body>
        <referenceBlock name="order.create.billing.method.form">
            <action method="setMethodFormTemplate">
                <argument name="method" xsi:type="string">vendor_card_vault</argument>
                <argument name="template" xsi:type="string">Magento_Vault::form/vault.phtml</argument>
            </action>
        </referenceBlock>
    </body>
</page>
```

`view/adminhtml/templates/vault/token.phtml` renders one token as a radio button:

```php
<?php
/**
 * @var \Magento\Framework\View\Element\Template $block
 * @var \Magento\Framework\Escaper $escaper
 */

use Magento\Vault\Model\Ui\TokenUiComponentProviderInterface;

$details = $block->getData(TokenUiComponentProviderInterface::COMPONENT_DETAILS);
$id = $escaper->escapeHtmlAttr($block->getData('id'));
?>
<div class="admin__field" id="payment_<?= /* @noEscape */ $id ?>" data-mage-init='<?= $escaper->escapeHtmlAttr(
    json_encode([
        'Vendor_VaultPayment/js/vault' => [
            'container' => 'payment_' . $block->getData('id'),
            'publicHash' => $block->getData(TokenUiComponentProviderInterface::COMPONENT_PUBLIC_HASH),
        ],
    ])
) ?>'>
    <div class="admin__field-control control">
        <input type="radio" id="token_switcher_<?= /* @noEscape */ $id ?>" name="payment[token_switcher]"/>
        <label for="token_switcher_<?= /* @noEscape */ $id ?>">
            <?= $escaper->escapeHtml(__(
                'Card ending %1 (expires %2/%3)',
                $details['cc_last_4'],
                $details['cc_exp_month'],
                $details['cc_exp_year']
            )) ?>
        </label>
    </div>
</div>
```

`view/adminhtml/web/js/vault.js` copies the public hash of the selected token into `payment[public_hash]`.
`Magento_Vault/js/vault` selects the first token while the payment block loads, which can happen before this
component starts, so the component also copies the hash of a token that is already selected:

```javascript
define([
    'jquery',
    'uiComponent'
], function ($, Component) {
    'use strict';

    return Component.extend({
        initialize: function () {
            var $switcher;

            this._super();
            $switcher = $('#' + this.container).find('[name="payment[token_switcher]"]');
            $switcher.on('click', this.setPaymentDetails.bind(this));

            // Magento_Vault/js/vault may have selected this token before this component was initialized.
            if ($switcher.is(':checked')) {
                this.setPaymentDetails();
            }

            return this;
        },

        setPaymentDetails: function () {
            $('#edit_form').find('[name="payment[public_hash]"]').val(this.publicHash);
        }
    });
});
```

Without that check, the hidden field stayed empty on the test store after the payment block was reloaded, although
the token was selected.

### Support Instant Purchase

`Model/InstantPurchase/TokenFormatter.php`, named in `config.xml`, shows the card in the confirmation:

```php
<?php

declare(strict_types=1);

namespace Vendor\VaultPayment\Model\InstantPurchase;

use Magento\Framework\Serialize\Serializer\Json;
use Magento\InstantPurchase\PaymentMethodIntegration\PaymentTokenFormatterInterface;
use Magento\Vault\Api\Data\PaymentTokenInterface;

class TokenFormatter implements PaymentTokenFormatterInterface
{
    public function __construct(
        private readonly Json $json
    ) {
    }

    public function formatPaymentToken(PaymentTokenInterface $paymentToken): string
    {
        $details = $this->json->unserialize($paymentToken->getTokenDetails() ?: '{}');

        return (string) __(
            'Card ending %1 (expires %2/%3)',
            $details['cc_last_4'] ?? '',
            $details['cc_exp_month'] ?? '',
            $details['cc_exp_year'] ?? ''
        );
    }
}
```

### Accept the public hash in GraphQL

`etc/schema.graphqls` adds an input for each method to `PaymentMethodInput`:

```graphql
input PaymentMethodInput {
    vendor_card: VendorCardInput @doc(description: "Input for the Card (Vendor) payment method.")
    vendor_card_vault: VendorCardVaultInput @doc(description: "Input for payments with a card stored by Card (Vendor).")
}

input VendorCardInput @doc(description: "A new card for the Card (Vendor) payment method.") {
    payment_method_nonce: String! @doc(description: "The single-use nonce that the provider's card form returned.")
    is_active_payment_token_enabler: Boolean @doc(description: "Whether to store the card in the vault.")
}

input VendorCardVaultInput @doc(description: "A card stored in the vault.") {
    public_hash: String! @doc(description: "The public hash of the payment token.")
}
```

`Model/GraphQl/AdditionalDataProvider.php` passes the input object of a method on as `additional_data`:

```php
<?php

declare(strict_types=1);

namespace Vendor\VaultPayment\Model\GraphQl;

use Magento\QuoteGraphQl\Model\Cart\Payment\AdditionalDataProviderInterface;

/**
 * Passes the input object named after the payment method on as additional_data.
 */
class AdditionalDataProvider implements AdditionalDataProviderInterface
{
    public function __construct(
        private readonly string $methodCode
    ) {
    }

    public function getData(array $data): array
    {
        return $data[$this->methodCode] ?? [];
    }
}
```

`etc/graphql/di.xml` registers it for both methods:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <type name="Magento\QuoteGraphQl\Model\Cart\Payment\AdditionalDataProviderPool">
        <arguments>
            <argument name="dataProviders" xsi:type="array">
                <item name="vendor_card" xsi:type="object">VendorCardAdditionalDataProvider</item>
                <item name="vendor_card_vault" xsi:type="object">VendorCardVaultAdditionalDataProvider</item>
            </argument>
        </arguments>
    </type>
    <virtualType name="VendorCardAdditionalDataProvider"
                 type="Vendor\VaultPayment\Model\GraphQl\AdditionalDataProvider">
        <arguments>
            <argument name="methodCode" xsi:type="string">vendor_card</argument>
        </arguments>
    </virtualType>
    <virtualType name="VendorCardVaultAdditionalDataProvider"
                 type="Vendor\VaultPayment\Model\GraphQl\AdditionalDataProvider">
        <arguments>
            <argument name="methodCode" xsi:type="string">vendor_card_vault</argument>
        </arguments>
    </virtualType>
</config>
```

`PaymentTokenAssigner` of `Magento_Vault` finds the token by the `public_hash` in `additional_data`; the vault method
needs no plugin for GraphQL.

### Enable the module

```bash
bin/magento module:enable Vendor_VaultPayment
bin/magento setup:upgrade
bin/magento config:set payment/vendor_card/active 1
bin/magento config:set payment/vendor_card_vault/active 1
bin/magento config:set payment/vendor_card/debug 1
```

The rest of this section uses GraphQL at `https://app.shop.test/graphql` with the token of a customer from the
`generateCustomerToken` mutation in the header `Authorization: Bearer <customer-token>`, and a cart of that customer
with a product, a shipping address, a billing address and the flat rate shipping method, as for any GraphQL order.

### Store a card

Pay with a new card and ask to store it:

```graphql
mutation {
  setPaymentMethodOnCart(input: {
    cart_id: "<cart-id>"
    payment_method: {
      code: "vendor_card"
      vendor_card: {payment_method_nonce: "fake-valid-nonce", is_active_payment_token_enabler: true}
    }
  }) {
    cart { selected_payment_method { code title } }
  }
}
```

```graphql
mutation {
  placeOrder(input: {cart_id: "<cart-id>"}) {
    orderV2 { number }
    errors { message }
  }
}
```

The order was placed (`"number": "000000021"` on the test store), and `var/log/payment.log` shows the request of the
`authorize` command and the answer with the token (shortened):

```text
'request' => array (
  'amount' => '12.22',
  'currency' => 'USD',
  'order_id' => '000000021',
  'payment_method_nonce' => 'fake-valid-nonce',
  'store_in_vault' => true,
),
'response' => array (
  'status' => 'approved',
  'transaction_id' => 'fake-txn-cab71ce9',
  'card' => array ('type' => 'VI', 'last4' => '1111', 'exp_month' => '12', 'exp_year' => '2030'),
  'token' => 'fake-tok-06bba4e95c7ab50c',
),
```

`AfterPaymentSaveObserver` stored the token and linked it to the order payment:

```sql
SELECT entity_id, customer_id, payment_method_code, type, expires_at, gateway_token, details, is_active, is_visible
FROM vault_payment_token WHERE customer_id = 202;
```

```text
entity_id: 2
customer_id: 202
payment_method_code: vendor_card
type: card
expires_at: 2031-01-01 00:00:00
gateway_token: fake-tok-06bba4e95c7ab50c
details: {"cc_type":"VI","cc_last_4":"1111","cc_exp_month":"12","cc_exp_year":"2030"}
is_active: 1
is_visible: 1
```

With `is_active_payment_token_enabler` `false`, or for a guest, the request contained `'store_in_vault' => false` and
no token was stored.

### List the token

```graphql
{
  customerPaymentTokens {
    items { public_hash payment_method_code type details }
  }
}
```

```json
{
  "data": {
    "customerPaymentTokens": {
      "items": [
        {
          "public_hash": "0277493978a0b3bd8e0b124e45a9de6c6fbc4bc0f806a9ce4c4fa68b569ce41d",
          "payment_method_code": "vendor_card",
          "type": "card",
          "details": "{\"cc_type\":\"VI\",\"cc_last_4\":\"1111\",\"cc_exp_month\":\"12\",\"cc_exp_year\":\"2030\"}"
        }
      ]
    }
  }
}
```

### Pay with the stored card

In a new cart, select the vault method with the public hash, then place the order as before:

```graphql
mutation {
  setPaymentMethodOnCart(input: {
    cart_id: "<cart-id>"
    payment_method: {
      code: "vendor_card_vault"
      vendor_card_vault: {public_hash: "<public-hash>"}
    }
  }) {
    cart { selected_payment_method { code title } }
  }
}
```

The order `000000022` was placed. Its request carried the gateway token and no settlement flag, so `vault_authorize`
ran:

```text
'request' => array (
  'amount' => '12.22',
  'currency' => 'USD',
  'order_id' => '000000022',
  'payment_method_token' => 'fake-tok-06bba4e95c7ab50c',
),
```

Both orders are saved with the provider method and linked to token 2. The card data of the second order comes from the
token details (public hash shortened):

```sql
SELECT o.increment_id, p.method, p.cc_type, p.cc_last_4, p.additional_information, l.payment_token_id
FROM sales_order o
JOIN sales_order_payment p ON p.parent_id = o.entity_id
JOIN vault_payment_token_order_payment_link l ON l.order_payment_id = p.entity_id
WHERE o.increment_id IN ('000000021', '000000022');
```

```text
increment_id  method       cc_type  cc_last_4  additional_information                                                                      payment_token_id
000000021     vendor_card  VI       1111       {"is_active_payment_token_enabler":true,"method_title":"Card (Vendor)"}                     2
000000022     vendor_card  VI       1111       {"customer_id":202,"public_hash":"0277...e41d","method_title":"Stored cards (Vendor)"}      2
```

### Capture and charge

Capturing the invoice of the second order runs the `capture` command of the provider method, because the order now
belongs to `vendor_card`. With an admin token:

```bash
curl -X POST https://app.shop.test/rest/V1/order/<order-id>/invoice \
  -H "Authorization: Bearer <admin-token>" \
  -H "Content-Type: application/json" \
  -d '{"capture": true}'
```

The answer was the invoice ID, and the log shows the capture request for the authorization of `vault_authorize`:

```text
'request' => array (
  'transaction_id' => 'fake-txn-c1d749d9',
  'amount' => '12.22',
),
```

The payment action decides between `vault_authorize` and `vault_sale`:

```bash
bin/magento config:set payment/vendor_card/payment_action authorize_capture
```

The next order with the stored card sent the settlement flag, so `vault_sale` ran, and the order was invoiced and paid
when it was placed:

```text
'request' => array (
  'amount' => '12.22',
  'currency' => 'USD',
  'order_id' => '000000023',
  'payment_method_token' => 'fake-tok-06bba4e95c7ab50c',
  'submit_for_settlement' => true,
),
```

### Check the Luma storefront and the Admin

Signed in as the customer on the test store:

- **Stored Payment Methods** in the customer account listed the card as "ending 1111", "12/2030" with the Visa icon
  and a **Delete** button, at desktop width and at 390 px. **Delete** removed it with the message "Stored Payment
  Method was successfully removed" and showed "You have no stored payment methods."
- On the payment step of the checkout, the stored card appeared as "ending 1111 (expires: 12/2030)" above
  **Select a new payment method**, which listed **Card (Vendor)** with the test nonce and **Save for later use**,
  checked by default. Placing the order with the stored card sent:

  ```json
  {
      "paymentMethod": {
          "method": "vendor_card_vault",
          "additional_data": {
              "public_hash": "<public-hash>"
          }
      }
  }
  ```

  With **Save for later use** unchecked, a new card sent `"is_active_payment_token_enabler": false` and no token was
  stored. The browser console showed no errors.
- **Instant Purchase** on the product page showed "Card ending 1111 (expires 12/2030)" from the token formatter and
  "Cheapest price" as the shipping method. **OK** placed the order with the vault method.
- In **Sales > Orders > Create New Order** for the customer, **Stored cards (Vendor)** listed "Card ending 1111
  (expires 12/2030)", selected automatically, and **Submit Order** placed the order with the stored card. Before
  `can_use_internal` was set on the vault method, only Check / Money order was offered.

### Delete the token

```graphql
mutation {
  deletePaymentToken(public_hash: "<public-hash>") {
    result
    customerPaymentTokens { items { public_hash } }
  }
}
```

```json
{
  "data": {
    "deletePaymentToken": {
      "result": true,
      "customerPaymentTokens": {
        "items": []
      }
    }
  }
}
```

The row stays with `is_active` and `is_visible` set to `0`. An order with the public hash of the deleted token stops in
`VaultDataBuilder`:

```text
Unable to place order: The stored card is no longer available. Choose another payment method.
```

### What a real provider integration adds

- A client that calls the provider's API, with credentials stored encrypted
  (`Magento\Config\Model\Config\Backend\Encrypted`) and marked as sensitive, and an error message mapper for the
  provider's error codes.
- The provider's card form or SDK in the checkout and in the Admin, which returns the nonce. Its scripts and frames
  need entries in the [Content Security Policy](/docs/{{version}}/content-security-policy).
- The commands `void`, `refund` and `cancel`, and a `capture` command that charges the token again when the
  authorization can't be captured any more.
- A call to the provider when a customer deletes a token, for example in a plugin on
  `PaymentTokenRepositoryInterface::delete()`.
- A check of `is_active` and `expires_at` in every vault request, as in `VaultDataBuilder`.

## Hyvä

The checkout renderers on this page are Knockout components of the Luma checkout. On a Hyvä store, they apply when
the checkout runs as the Luma checkout through the theme fallback, as described in
[Customize the Luma checkout](/docs/{{version}}/customize-the-luma-checkout#content-the-checkout-on-hyvä). Hyvä
Checkout, a separate product, integrates payment methods with Magewire; the frontend files of this page don't apply
there.

On Mage-OS 4.2.0 with Hyvä Default 1.5.7 and Luma Checkout 1.1.7, selecting
**Card (Vendor)** and **Save for later use** placed an order and saved the
test card. **Stored Payment Methods** showed the card ending in 1111 in
both themes. For the same customer with default addresses, Luma showed
**Instant Purchase** and placed an order with the stored card. The Hyvä
product page had no Instant Purchase button. Hyvä Checkout itself was
not tested.

## Related pages

- [Add a payment provider](/docs/{{version}}/add-a-payment-provider)
- [payment.xml](/docs/{{version}}/payment_xml): payment groups, card types and multishipping
- [Customize the Luma checkout](/docs/{{version}}/customize-the-luma-checkout): checkout layout, config providers and
  payment renderers
- [extension_attributes.xml](/docs/{{version}}/extension_attributes_xml)
- [di.xml](/docs/{{version}}/di_xml): virtual types and arguments
- [Events and observers](/docs/{{version}}/events)
- [system.xml](/docs/{{version}}/system_xml)
- [GraphQL APIs](/docs/{{version}}/graphql-apis)
- [schema.graphqls](/docs/{{version}}/schema_graphqls)
- [Content Security Policy](/docs/{{version}}/content-security-policy)

## Frequently asked questions

### Why doesn't a stored card appear in the checkout or in the customer account?

Mage-OS offers a token only if it's active, visible and expires later than today 00:00 UTC; a token with `expires_at`
`NULL` never appears. The checkout also needs an entry for the provider code in `tokenUiComponentProviders` of
`Magento\Vault\Model\Ui\TokensConfigProvider`, and the customer account needs a token of type `card` or `account` and
a renderer block whose `canRender()` accepts it.

### Why does an order with a stored card fail with "command executor isn't defined"?

The vault method runs `vault_authorize` and `vault_sale` through the command manager registered for the provider code
in the `executors` argument of `Magento\Payment\Gateway\Command\CommandManagerPool`. Register a `CommandManager` with
the provider's command pool there. GraphQL only answers "A server error stopped your order from being placed"; the
message is in `var/log/exception.log`.

### Why isn't the vault method offered in Admin order creation?

The vault method asks `can_use_internal` of its own configuration and falls back to the provider method, which usually
doesn't allow the Admin. Set `payment/<vault code>/can_use_internal` to `1`. The customer also needs an active, visible,
unexpired token for the website of the order, and the provider has to register a token component provider for
`Magento\Vault\Model\Ui\Adminhtml\TokensConfigProvider`.

### Does deleting a stored card remove the token at the payment provider?

No. The customer account and `deletePaymentToken` only set `is_active` and `is_visible` to `0`, and nothing calls the
provider. Delete the token at the provider in your module, and check `is_active` and `expires_at` in your vault
request builder before you charge a token.

### Why is an order paid with a stored card saved with the provider's payment method code?

The vault method sets the method of the order payment to the provider code after `vault_authorize` or `vault_sale`, so
that invoices, refunds and voids of the order run the provider's commands. The title of the vault method stays in the
additional information as `method_title`.
