---
description: MageOS_PasskeyAuth in Mage-OS 4.2.0 adds passkey sign-in for customers and a Passkey provider for Admin two-factor login, with settings, CLI, events and APIs.
keywords: Mage-OS, MageOS_PasskeyAuth, passkey, WebAuthn, FIDO2, two-factor authentication, 2FA, customer login, security:tfa:passkey:reset-all
---

# MageOS_PasskeyAuth (passkeys)

[TOC]

`MageOS_PasskeyAuth` (package `mage-os/module-passkey-auth`, version 1.0.2 in Mage-OS 4.0.0 to 4.2.0) does two separate
things with WebAuthn passkeys, built on `web-auth/webauthn-lib`:

- **Customers** sign in to the storefront without a password. They register passkeys on a "My Passkeys" page, sign in
  with a button or the browser's autofill, and get an email when a passkey is added or removed. REST and GraphQL offer
  the same flow to headless storefronts.
- **Admin users** get a fifth two-factor provider named "Passkey", next to Google Authenticator, Duo, Authy and U2F.

See [Mage-OS modules](/docs/{{version}}/mage-os-modules) for the other bundled features.

## What the module does and whether it is active

- The module depends on `Magento_TwoFactorAuth`, so both must be enabled. On the sandbox used for this page both were
  disabled, the local development default, and `bin/magento module:enable Magento_TwoFactorAuth MageOS_PasskeyAuth`
  followed by `setup:upgrade` turned them on. Check yours with `bin/magento module:status MageOS_PasskeyAuth`.
- Once the module is enabled, the Admin provider is available at once: `bin/magento security:tfa:providers` lists
  `passkey: Passkey`.
- The customer feature is off: `customer/passkey/enabled` is `0`. Switching it on adds the "Sign in with Passkey" button
  to the login page, the "Passkeys" link in the account menu and the enrollment banner.
- WebAuthn only works on HTTPS, and the relying party ID is taken from the store's base URL. Nothing is configured for
  it. A customer can have at most 10 passkeys.

## Install version 1.1.0

[Version 1.1.0](https://github.com/mage-os/module-passkey-auth/releases/tag/1.1.0) is newer than the version in
Mage-OS 4.2.0. It fixes these problems of 1.0.2:

- On Hyvä, with several passkeys listed, **Delete** and **Rename** act on the last passkey instead of the selected one.
- A customer who deletes a passkey in the account is signed out with an error.
- The Hyvä Tailwind build leaves out the module's templates.
- An admin user can't verify their identity with a passkey before setting up another two-factor provider.
- A passkey prompt or request that never finishes leaves the page waiting.

It requires PHP 8.3 or later and `magento/module-two-factor-auth` 1.1.8 or later, which means Magento Open Source 2.4.9
or Mage-OS 3.0 at the earliest. Mage-OS 4.2.0 meets both requirements, but `mage-os/product-community-edition` 4.2.0
requires exactly version 1.0.2, so Composer refuses `mage-os/module-passkey-auth:^1.1`. Install 1.1.0 with an
[inline alias](https://getcomposer.org/doc/articles/aliases.md#require-inline-alias), which makes it count as 1.0.2:

```bash
composer require "mage-os/module-passkey-auth:1.1.0 as 1.0.2"
bin/magento setup:upgrade
bin/magento cache:flush
```

On a Hyvä store, then run `bin/magento hyva:config:generate` and
[rebuild the theme's CSS](/docs/{{version}}/hyva-getting-started#content-build-the-css).

The alias pins the module. Before you upgrade Mage-OS, remove it, so that Composer installs the version of the new
release:

```bash
composer remove --no-update mage-os/module-passkey-auth
```

Three classes outside the module's API have new constructor arguments in 1.1.0. Update your code if you extend one of
them or set its arguments in `di.xml`:

| Class in `MageOS\PasskeyAuth` | New arguments |
|------------------------------|---------------|
| `Block\Account\Passkeys` | `WebAuthnConfigInterface`, before `$data` |
| `Controller\Account\Delete` | `CredentialRepositoryInterface` |
| `Model\CustomerSignOut` | `Magento\Customer\Model\Visitor`, `Magento\Customer\Model\ResourceModel\Visitor` and `Magento\Framework\Stdlib\DateTime` |

## Configuration

Customer settings are under **Stores > Configuration > Customers > Customer Configuration > Passkey Authentication**
(section `customer`, group `passkey`; default and website scope). The fields below the first one only show when
"Enable Passkey Authentication" is `Yes`, and the last three only when email notifications are on. Defaults are from
`etc/config.xml`, read back on a running store.

| Admin field | Path | Default |
|-------------|------|---------|
| Enable Passkey Authentication | `customer/passkey/enabled` | `0` |
| Prompt After Password Login | `customer/passkey/prompt_after_login` | `1` |
| Prompt After Account Creation | `customer/passkey/prompt_on_registration` | `0` |
| Email Customer When Passkeys Change | `customer/passkey/notify_credential_changes` | `1` |
| Passkey Notification Email Sender | `customer/passkey/notification_email_identity` | `general` |
| Passkey Added Email Template | `customer/passkey/added_email_template` | `customer_passkey_added_email_template` |
| Passkey Removed Email Template | `customer/passkey/removed_email_template` | `customer_passkey_removed_email_template` |

```bash
bin/magento config:set customer/passkey/enabled 1
bin/magento cache:flush
```

`Model\Config` sets user verification to `preferred`, attestation to
`none` and resident key to `preferred`. It also passes a 60-second timeout
hint to the browser. These values are fixed. To control the Admin provider,
use the two-factor settings of `Magento_TwoFactorAuth`, for example
`twofactorauth/general/force_providers`.

```bash
bin/magento config:set twofactorauth/general/force_providers passkey
```

> **Warning**
> In Mage-OS 4.0.0 and 4.1.0, don't add `--lock-env` or `--lock-config` to this command: it writes an array to
> `app/etc/env.php` or `app/etc/config.php` and breaks the CLI and the Admin
> ([mageos-magento2#441](https://github.com/mage-os/mageos-magento2/issues/441)). Mage-OS 4.2.0 writes the list as a
> comma-separated string.

### Customer notification emails

Both default emails in version 1.0.2 link to **My Passkeys**. To
[customize a notification in the Admin](/docs/{{version}}/email-templates#content-edit-templates-in-the-admin),
load **Passkey Added to Account** or **Passkey Removed from Account**.

In version 1.1.0,
[both templates](https://github.com/mage-os/module-passkey-auth/pull/29)
offer **Insert Variable > Passkeys Page URL**. This inserts
`{{var this.getUrl($store,'passkey/account')}}` for use in a link's
`href` attribute.

### Admin menu and ACL

**Customers > Customer Passkeys** (route `mageos_passkey/credentials/index`) lists every registered customer passkey
with ID, customer email, name, created and last used, and a Revoke action. Revoke asks for confirmation, deletes the
passkey and, according to the module's README, signs the customer out and sends the removal email. ACL resources are
`MageOS_PasskeyAuth::credentials` for the grid and `MageOS_PasskeyAuth::credentials_delete` for revoking.

## CLI commands, cron jobs and database tables

### CLI commands

| Command | What it does |
|---------|--------------|
| `bin/magento security:tfa:passkey:reset-all [-f\|--force]` | Removes the Passkey 2FA registration of every admin user |

The command lists the admin users that have a passkey registered and asks
`Reset passkey 2FA for all listed users? [y/N]`. With `--force` it skips the question. Without a registered passkey it
prints `No admin users have passkey 2FA configured.` Run with `--no-interaction` and without `--force`, it answers the
question with "no" and prints `Aborted.`

```bash
bin/magento security:tfa:passkey:reset-all --force
```

```text
Found 1 admin user(s) with passkey 2FA configured:
  - admin
Reset 1 passkey configuration(s) for 1 admin user(s).
```

The admin user then has to register a passkey again.

### Cron jobs

`etc/crontab.xml` defines one job in the `default` group:

| Job | Class | Schedule | Purpose |
|-----|-------|----------|---------|
| `passkey_challenge_cleanup` | `MageOS\PasskeyAuth\Cron\ChallengeCleanup` | `*/5 * * * *` | Deletes expired rows from `passkey_challenge` |

After `bin/magento cron:run --group=default` the job showed up in `cron_schedule` with status `pending` at 5-minute
steps. A challenge lives for 300 seconds. See [Cron jobs](/docs/{{version}}/cron-jobs).

### Database tables

| Table | Content |
|-------|---------|
| `passkey_credential` | One row per customer passkey: `customer_id` (foreign key to `customer_entity`), `credential_id`, `credential_id_hash` (unique), `public_key`, `user_handle`, `sign_count`, `transports`, `friendly_name`, `aaguid`, `created_at`, `last_used_at` |
| `passkey_challenge` | Single-use challenges: `token` (unique), `challenge_data`, `type`, `customer_id`, `created_at` |

The Admin passkey is not in these tables. It is stored in the `tfa_user_config` table of `Magento_TwoFactorAuth`,
in the encoded config of the user under the provider code `passkey` (credential ID, relying party ID, AAGUID, sign
count, `last_used_at`).

## How to extend it

### Events

All events are constants on `MageOS\PasskeyAuth\Model\PasskeyEvents`.

| Event | When | Data |
|-------|------|------|
| `passkey_credential_register_after` | A customer passkey was stored | `customer_id`, `entity_id`, `credential_id`, `credential` |
| `passkey_registration_failure` | Registration failed validation | `customer_id`, `reason` (`verification_failed`), `message` |
| `passkey_authentication_success` | A passkey sign-in succeeded | `customer_id`, `entity_id`, `credential_id`, `credential` |
| `passkey_authentication_failure` | A passkey sign-in failed | `credential_id`, `customer_id` (null when no credential matches), `reason` (`credential_not_found` or `verification_failed`), `message` |
| `passkey_credential_remove_after` | A passkey was deleted by the customer or an admin | `customer_id`, `entity_id`, `credential_id`, `credential` |

The module itself observes the register and remove events to send the notification emails. REST, SOAP and GraphQL
sign-ins also dispatch the core `customer_login` event (the module adds an observer on `passkey_authentication_success`
in the `webapi_rest`, `webapi_soap` and `graphql` areas), and the storefront sign-in dispatches it through the customer
session.

A request with an unknown or expired challenge token is rejected with a warning in `system.log`
(`Passkey authentication rejected`). In the test it did not dispatch `passkey_authentication_failure`.

Example 1: log every passkey sign-in and failure. This ran on Mage-OS 4.0.0 in a throwaway module `Docs_PasskeyDemo`.

`etc/module.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Module/etc/module.xsd">
    <module name="Docs_PasskeyDemo">
        <sequence>
            <module name="MageOS_PasskeyAuth"/>
        </sequence>
    </module>
</config>
```

`etc/events.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Event/etc/events.xsd">
    <event name="passkey_authentication_success">
        <observer name="docs_passkey_demo_log_login" instance="Docs\PasskeyDemo\Observer\LogPasskeyLogin"/>
    </event>
    <event name="passkey_authentication_failure">
        <observer name="docs_passkey_demo_log_failure" instance="Docs\PasskeyDemo\Observer\LogPasskeyLogin"/>
    </event>
</config>
```

`Observer/LogPasskeyLogin.php`:

```php
<?php

declare(strict_types=1);

namespace Docs\PasskeyDemo\Observer;

use Magento\Framework\Event\Observer;
use Magento\Framework\Event\ObserverInterface;
use Psr\Log\LoggerInterface;

class LogPasskeyLogin implements ObserverInterface
{
    public function __construct(
        private readonly LoggerInterface $logger
    ) {
    }

    public function execute(Observer $observer): void
    {
        $this->logger->info('Passkey event ' . $observer->getEvent()->getName(), [
            'customer_id' => $observer->getData('customer_id'),
            'entity_id' => $observer->getData('entity_id'),
            'reason' => $observer->getData('reason'),
        ]);
    }
}
```

After a customer signed in with a passkey, `var/log/system.log` contained:

```text
main.INFO: Passkey event passkey_authentication_success {"customer_id":201,"entity_id":1,"reason":null} []
```

The XML files validate against the framework schemas, the PHP files pass `php -l`, and generated code was deleted after
enabling the module (compiled plugins, see
[bundled interceptor module](/docs/{{version}}/mage-os-bundled-third-party-modules)).

### Service contracts, web API and GraphQL

The interfaces in `Api/` are the extension surface. Each is bound with a preference in `etc/di.xml`, so you can replace
one the same way: `RegistrationOptionsInterface`, `RegistrationVerifierInterface`, `AuthenticationOptionsInterface`,
`AuthenticationVerifierInterface`, `CredentialRepositoryInterface`, `CredentialManagementInterface`,
`CustomerPasskeyManagementInterface` and `WebAuthnConfigInterface` (relying party ID, origins and the fixed WebAuthn
parameters).

REST routes (`etc/webapi.xml`). `self` routes need a customer token, `anonymous` routes need none:

| Method and route | Access | Purpose |
|------------------|--------|---------|
| `POST /V1/passkey/registration/options` | self | Options for `navigator.credentials.create()` |
| `POST /V1/passkey/registration/verify` | self | Verify the attestation, store the passkey |
| `POST /V1/passkey/authentication/options` | anonymous | Options for `navigator.credentials.get()` |
| `POST /V1/passkey/authentication/verify` | anonymous | Verify the assertion, return a customer token |
| `GET /V1/passkey/credentials` | self | List the customer's passkeys |
| `PUT /V1/passkey/credentials/:entityId` | self | Rename a passkey |
| `DELETE /V1/passkey/credentials/:entityId` | self | Delete a passkey |

Example 2: ask for sign-in options with the REST API. This is the start of a headless sign-in. On the test store it
returned the challenge, the relying party ID and the allowed credential of the customer:

```bash
curl -s -X POST https://app.shop.test/rest/V1/passkey/authentication/options \
  -H 'Content-Type: application/json' -d '{"email":"passkey.demo@example.com"}'
```

```json
"{\"challenge\":\"cq3M...\",\"timeout\":60000,\"rpId\":\"app.mageos-docs.test\",\"allowCredentials\":[{\"type\":\"public-key\",\"id\":\"stR5...\",\"transports\":[\"internal\"]}],\"userVerification\":\"preferred\",\"challengeToken\":\"10a9...\"}"
```

The response is a JSON string. Pass the options to `navigator.credentials.get()`, then send `challengeToken` and the
serialized assertion to `/V1/passkey/authentication/verify`. For an email without a passkey, or without an account, the
options contain a decoy credential, so the response doesn't show whether the account exists. A call to a `self` route
without a token returned "The consumer isn't authorized to access %resources." The verify step needs a real
authenticator and was run only through the storefront here.

GraphQL (`etc/schema.graphqls`): the query `customerPasskeys` and the mutations `createPasskeyRegistrationOptions`,
`verifyPasskeyRegistration`, `createPasskeyAuthenticationOptions`, `verifyPasskeyAuthentication` (returns
`customer_token`), `renameCustomerPasskey` and `deleteCustomerPasskey`. The options come back as a string in
`options_json`. Send each anonymous operation in a separate request.

For an unknown email, the first request returned options with a decoy
credential.

```graphql
mutation { createPasskeyAuthenticationOptions(email: "nobody@example.com") { options_json } }
```

The second request lists the signed-in customer's passkeys. Without a customer
token, it returned "The current customer isn't authorized."

```graphql
query { customerPasskeys { id name } }
```

See [GraphQL APIs](/docs/{{version}}/graphql-apis) and
[REST APIs](/docs/{{version}}/rest-apis).

### Layout handles and Admin provider

Storefront: `default` (adds the script block), `customer_account_login` (the button, block
`MageOS\PasskeyAuth\Block\Login\PasskeyButton` in `form.additional.info`), `customer_account` (the menu link),
`passkey_account_index` (the My Passkeys page at `/passkey/account`) and `checkout_index_index` (the conditional sign-in
at checkout), each with a `hyva_` counterpart. The customer data section `passkey` is invalidated after login, account
creation, registration and deletion. Admin: `mageos_passkey_credentials_index`, `tfa_passkey_auth` and
`tfa_passkey_configure`, and in version 1.1.0 `tfa_passkey_verifyidentity`. The provider is the virtual type
`MageOS\PasskeyAuth\Model\Provider\Passkey`, added to `Magento\TwoFactorAuth\Api\ProviderPoolInterface` in
`etc/di.xml`, with the engine
`MageOS\PasskeyAuth\Model\AdminTfa\Engine` (code `passkey`).
[Add a two-factor authentication provider](/docs/{{version}}/add-a-two-factor-authentication-provider) explains the
provider pool and the sign-in flow it plugs into.

## Luma and Hyvä support

- **Luma:** tested on the Luma theme with a Chromium virtual authenticator. The login page showed the "Sign in with
  Passkey" button. After a password login the account page showed the banner "Sign in faster with a passkey" with
  "Set up" and "Not now". "Set up" opened `/passkey/account`, "Add a Passkey" asked for a name and registered the
  passkey, and a later visit to the login page signed the customer in through the browser's autofill without a click.
  The row in `passkey_credential` showed `sign_count` 3 and a `last_used_at` value.
- **Admin:** the Passkey provider was tested on the M137 Admin theme with the same virtual authenticator, see the next
  section.
- **Hyvä:** the module ships `hyva_` layout files and Alpine.js templates and scripts under
  `view/frontend/templates/hyva/` and `view/frontend/web/js/hyva/`. On Mage-OS 4.1.0 with Hyvä 1.5.7, the
  **Sign in with Passkey** button loaded on a child of `Hyva/default` and on `Hyva/default-csp` with strict CSP.
  That check covered rendering and script initialization only. Version 1.1.0 was tested on Mage-OS 4.2.0 with a child of
  `Hyva/default` 1.5.7 and a virtual authenticator: adding, renaming and deleting a passkey and signing in through
  autofill worked.
- **Hyvä Tailwind build:** version 1.1.0 registers itself, and `hyva:config:generate` lists
  `vendor/mage-os/module-passkey-auth` in `app/etc/hyva-themes.json`. Version 1.0.2 doesn't, so
  [include it in the theme's build](/docs/{{version}}/hyva-module-compatibility#content-add-your-templates-to-the-tailwind-build).
- **Devices:** a real device (phone, security key) was not tested.

### Where customers land after passkey sign-in

In Hyvä 1.5.2, clicking **Sign In** in the header saves the current URL in
the `login_redirect` cookie. When `customer/startup/redirect_dashboard` is
`0`, passkey sign-in uses that URL first. In module version 1.0.2, this can
send a customer who just signed back in to the "You have signed out" page.

In version 1.1.0,
[passkey sign-in ignores that destination](https://github.com/mage-os/module-passkey-auth/pull/27)
when the URL path ends in `/customer/account/logoutSuccess`, with or without
a trailing slash. The module uses the destination saved in the session or
the referring page, falling back to **My Account**. A search URL such as
`/catalogsearch/result/?q=logoutSuccess` still takes the customer back to
the search results.

### Passkey timeouts, retries and deletion

This section describes version 1.1.0. In this version,
[passkey requests time out](https://github.com/mage-os/module-passkey-auth/pull/30)
on Luma and Hyvä and during Admin passkey setup and sign-in. If the prompt
stops responding, the page lets you try again.

The module's JavaScript waits up to 30 seconds for options, 5 minutes for
the browser prompt and 2 minutes for verification. The browser can close
the prompt earlier. The 5-minute limit matches the lifetime of a challenge.

**Sign in with Passkey** pauses autofill and waits up to one second for
the browser to finish cancelling the autofill request before opening the
prompt. An immediate retry after a timeout gives the previous prompt the
same time to close. If you build a custom sign-in button, await
`passkeyCore.abortConditional()` before opening the prompt and call
`passkeyCore.restartConditional()` if sign-in fails.

On **My Passkeys**, Hyvä renames or deletes the selected row even when
the customer has several passkeys. The customer stays signed in after
deleting a passkey, and their other sessions end.

After a deletion, Luma and Hyvä use the WebAuthn Signal API where available
to tell the browser which credentials remain for the same user handle. This
can stop the browser from offering the deleted passkey.

The storefront `POST /passkey/account/delete` response includes
`accepted_credentials` with base64url-encoded `id` and `user_handle` values.
An empty list means no passkeys remain. If the lookup fails, the response
contains `null` and the page skips the signal.

### Setting up the Admin provider

1. Enable `Magento_TwoFactorAuth` and `MageOS_PasskeyAuth`. Optionally force the provider:
   `bin/magento config:set twofactorauth/general/force_providers passkey`.
2. Sign in to the Admin. A user without a configured provider lands on `tfa/tfa/requestconfig` with the text "An E-mail
   was sent to you with further instructions". The email contains a one-time link. This happened with
   `force_providers` set to `passkey` as well.
3. The link leads to `/tfa/passkey/configure` ("Register Your Passkey"). **Register Passkey** asks the browser for a
   passkey and opens the dashboard.
4. On later sign-ins, the password step is followed by the passkey prompt. In the test the `last_used_at` and
   `sign_count` of the registration were updated.

On Mage-OS 4.2.0 the setup email arrived in Mailpit even with `passkey`
as the only provider. Opening the link and registering a virtual
authenticator in Chromium led to the dashboard.

In version 1.1.0, an admin user can also verify their identity with the passkey before setting up another provider. On
"How do you want to verify identity?", the **Passkey** link opens `tfa/passkey/verifyidentity`. On Mage-OS 4.2.0, the
configure page of Google Authenticator opened after the passkey prompt. See
[Switching providers](/docs/{{version}}/add-a-two-factor-authentication-provider#content-switching-providers).

## How to turn it off or remove it

- **Customer passkeys off:** `bin/magento config:set customer/passkey/enabled 0` and `cache:flush`. The button, the link
  and the banners disappear. Stored passkeys stay in the table.
- **Admin provider off:** there is no setting. Remove the module, or don't use the provider.
- **Disable the module:** `bin/magento module:disable MageOS_PasskeyAuth`. Disabling the two-factor module alone fails:

  ```text
  Cannot disable Magento_TwoFactorAuth because modules depend on it:
  MageOS_PasskeyAuth: MageOS_PasskeyAuth->Magento_TwoFactorAuth
  ```

  To turn 2FA off on a development store, disable both:
  `bin/magento module:disable MageOS_PasskeyAuth Magento_TwoFactorAuth`. After that the Admin login went straight to the
  dashboard.
- **Disabling and `setup:upgrade` drops the tables.** After `module:disable MageOS_PasskeyAuth` and `setup:upgrade`,
  `passkey_credential` and `passkey_challenge` were gone, with every customer passkey. Enabling the module again
  re-created them empty, so every customer has to register again. Back up the tables first if that matters.
- **With `force_providers` set to `passkey`, disabling the module** didn't produce an error. The Admin login showed the
  `requestconfig` page again, and `security:tfa:providers` no longer listed the provider.

## Known problems

- **Version 1.0.2 can delete the wrong passkey on Hyvä.** When a customer with several passkeys clicks **Delete** on
  **My Passkeys**, the module deletes the last passkey in the list, while the page removes the row that was clicked.
  **Rename** has the same fault. [Install version 1.1.0](#content-install-version-110).
- **Version 1.0.2 signs customers out when they delete a passkey.** The next page fails with "The session has expired,
  please login again.", in developer mode with HTTP 500. Version 1.1.0
  [keeps the current session](https://github.com/mage-os/module-passkey-auth/pull/34).
- **No passkey sign-in works over plain HTTP** or on a host that is not the store's base URL host. Browsers reject the
  ceremony.
- **First-time Admin setup needs the emailed link.** A forced `passkey` provider doesn't skip it (see the setup steps).
  If the store sends no mail, generate the link as described above.
- **`security:tfa:passkey:reset-all --no-interaction` does nothing.** The confirmation defaults to "no". Use `--force`.
- **Rate limits, from the code:** options requests are limited to 10 per 60 seconds, failed sign-ins to 5 per 900
  seconds (`Model\RateLimiter`). They were not tested.
- **Customer notifications.** With change notifications enabled,
  Mailpit captured the addition and removal emails on Mage-OS 4.2.0.
  The Admin revocation service expired both open customer sessions.
  Check the first request after revocation as well as the email.
- **Physical devices.** These tests used a virtual authenticator.
  Sign-in with a hardware key remains untested.

