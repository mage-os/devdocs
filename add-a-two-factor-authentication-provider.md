---
description: Add your own Admin two-factor authentication provider to Mage-OS with an engine, a Provider virtual type, Admin sign-in pages and a REST token route.
keywords: Mage-OS two-factor authentication, 2FA provider, Magento_TwoFactorAuth, ProviderInterface, EngineInterface, ProviderPoolInterface, TfaSessionInterface, tfa_user_config, force_providers, security:tfa:providers, security:tfa:reset, email one-time code, admin token, MageOS_PasskeyAuth
---

# Add a two-factor authentication provider

[TOC]

`Magento_TwoFactorAuth` (package `mage-os/module-two-factor-auth`) asks every Admin user for a second factor after the
password. It ships four providers: Google Authenticator, Duo Security, Authy and U2F. `MageOS_PasskeyAuth` adds a fifth,
Passkey, from its own module, and your module can add a provider the same way. This page explains how the two-factor
module finds providers and runs the sign-in, then builds `Vendor_EmailOtp`, a provider that emails a 6-digit one-time
code, with Admin pages and a REST route that returns admin tokens.

For the 2FA settings, the CLI commands and how to switch 2FA off on a development machine, see
[Admin two-factor authentication](/docs/{{version}}/security-features#content-admin-two-factor-authentication). For the
Passkey provider, see [MageOS_PasskeyAuth (passkeys)](/docs/{{version}}/mage-os-module-passkey-auth).

Every sample on this page was run on Mage-OS 4.0.0 with `Magento_TwoFactorAuth` and `MageOS_PasskeyAuth` enabled.
Mage-OS 4.1.0 ships the same two-factor module and the same `MageOS_PasskeyAuth` 1.0.2. Two-factor authentication
protects the Admin only: the Luma and Hyvä storefronts and customer accounts are not involved.

## How a provider is declared

### The provider pool

Every provider is an object in the `providers` argument of `Magento\TwoFactorAuth\Api\ProviderPoolInterface` (class
`Magento\TwoFactorAuth\Model\ProviderPool`). `Magento_TwoFactorAuth` adds `google`, `duo_security`, `authy` and
`u2fkey` in its `etc/di.xml`, and `MageOS_PasskeyAuth` adds `passkey`:

```xml
<type name="Magento\TwoFactorAuth\Api\ProviderPoolInterface">
    <arguments>
        <argument name="providers" xsi:type="array">
            <item name="passkey" xsi:type="object">MageOS\PasskeyAuth\Model\Provider\Passkey</item>
        </argument>
    </arguments>
</type>
```

The item name must be the provider code, because `ProviderPool::getProviderByCode()` looks providers up by their key.
Everything else reads the pool:

| Where | What it uses | What that means for a new provider |
|-------|--------------|------------------------------------|
| `bin/magento security:tfa:providers` | every provider in the pool | Listed even when its engine is disabled |
| **Stores > Configuration > Security > 2FA > Providers to use** (`twofactorauth/general/force_providers`) | every provider in the pool | Can be selected. The backend model `ForceProviders` drops codes that aren't in the pool and stores the rest in pool order |
| `TfaInterface::getForcedProviders()` and `getUserProviders($userId)` | the selected providers whose engine is enabled | Only these are used at sign-in |
| `TfaInterface::getAllowedUrls()` | the configure, auth and extra actions of every provider in the pool | These Admin pages open before the second factor |
| The **2FA** tab of the Admin user edit page | enabled providers that a user has set up and that allow a reset | Shows a **Reset** button for the provider |

`getUserProviders()` returns the selected providers for every user; Mage-OS 4.2 has no provider choice per user. A
provider that isn't selected in **Providers to use** is never offered, even though the CLI lists it.

### The Provider class and its arguments

A provider implements `Magento\TwoFactorAuth\Api\ProviderInterface`. All built-in providers and Passkey are virtual
types of `Magento\TwoFactorAuth\Model\Provider`, which implements it from constructor arguments:

| Argument | Type | Used for |
|----------|------|----------|
| `engine` | `EngineInterface` | `isEnabled()` decides whether the provider is offered. The provider's own controllers call its `verify()` |
| `code` | string | Key of the provider's data in `tfa_user_config`, value in `force_providers`, argument of `security:tfa:reset` |
| `name` | string | Label in **Providers to use**, in `security:tfa:providers`, in the provider lists of the sign-in pages and on the reset button of the Admin user page |
| `icon` | string | View file ID of the icon in the provider lists of the sign-in pages |
| `configureAction` | string | Admin route of the page where a user sets up the provider. `tfa/tfa/index` sends users there |
| `authAction` | string | Admin route of the page that asks for the second factor. `tfa/tfa/index` sends users there once the provider is active |
| `extraActions` | array | Further Admin routes the provider's pages use, such as form and AJAX targets. They must open before the second factor. The key `verifyidentity` has a special meaning, see [Switching providers](#content-switching-providers) |
| `canReset` | bool | `isResetAllowed()`. With `false`, the 2FA tab of the Admin user edit page shows no reset button. `security:tfa:reset` doesn't check it |

`userConfigManager` is the sixth argument; the object manager fills it. The methods that take a user ID read and write
the provider's entry in `tfa_user_config`:

| Method | What it does |
|--------|--------------|
| `isConfigured($userId)` | `true` when the user has any data stored for this provider |
| `isActive($userId)` | `true` when that data contains `active => true` |
| `activate($userId)` | Merges `active => true` into the data |
| `resetConfiguration($userId)` | Deletes the data |

### The engine

`Magento\TwoFactorAuth\Api\EngineInterface` has two methods:

- `isEnabled(): bool` tells whether the provider can be used at all. Google, U2F and Passkey always return `true`. Authy
  returns `true` once its API key is set, Duo Security once it is selected and its credentials are set.
- `verify(UserInterface $user, DataObject $request): bool` checks a second factor. The two-factor module never calls it
  on its own: the provider's controllers and web API services call it and then grant access.

Everything else a provider needs, such as sending a code or building WebAuthn options, is up to you. The Passkey engine,
`MageOS\PasskeyAuth\Model\AdminTfa\Engine`, adds `getRegistrationOptions()`, `activate()` and
`getAuthenticationOptions()`, and its controllers call them.

### Per-user data in tfa_user_config

The setup of each Admin user is one row in `tfa_user_config`, deleted with the user (foreign key to `admin_user`):

| Column | Content |
|--------|---------|
| `config_id` | Primary key |
| `user_id` | The Admin user |
| `encoded_config` | One array entry per provider code, serialized and encrypted with the store's encryption key |
| `encoded_providers` | A list of provider codes (`getProvidersCodes()`). `getUserProviders()` doesn't read it |
| `default_provider` | The provider `tfa/tfa/index` opens first |

Read and write it through `Magento\TwoFactorAuth\Api\UserConfigManagerInterface`: `getProviderConfig()` and
`setProviderConfig()` for the whole entry of a provider (`null` deletes it), `addProviderConfig()` to merge keys into
it, `activateProviderConfiguration()`, `isProviderConfigurationActive()`, `getDefaultProvider()` and
`setDefaultProvider()`. The Admin passkey of `MageOS_PasskeyAuth` is stored here too, under the code `passkey`. Because
the entries are encrypted, rotating the encryption key affects them, see
[Encryption key rotation](/docs/{{version}}/security-features#content-encryption-key-rotation).

## What happens after the password check

The Admin sign-in form checks the password as it does without 2FA. From then on, every Admin request dispatches
`controller_action_predispatch`, and `Magento\TwoFactorAuth\Observer\ControllerActionPredispatch` (declared in the
module's `etc/adminhtml/events.xml`) decides where the user may go:

1. Requests for one of the allowed actions pass, see [Allowed actions](#content-allowed-actions). So do all requests
   once `TfaSessionInterface::isGranted()` returns `true` for the session.
2. A user who hasn't activated any of the selected providers is redirected to `tfa/tfa/requestconfig`. The observer also
   sets a flag in `TfaProviderSessionInterface` that allows setting up a provider in this session.
3. A user who has an active provider is redirected to `tfa/tfa/index` with a new configuration token in the URL.
4. A user without the ACL resource `Magento_TwoFactorAuth::tfa` is redirected to `tfa/tfa/accessdenied`.
5. If no selected provider is enabled, the user goes to `tfa/tfa/index`, which forwards to `tfa/tfa/requestconfig`. That
   page emails a user with `Magento_TwoFactorAuth::config` a link that leads to `tfa/tfa/configure`, where they choose
   the providers for the store.

`tfa/tfa/requestconfig` shows "An E-mail was sent to you with further instructions" and sends the email once per session
(template `tfa_admin_user_config_required`, subject "2FA configuration required for" and the user's name). The link in
it is `tfa/tfa/index/tfat/<token>`. `Magento\TwoFactorAuth\Model\UserConfig\SignedTokenManager` builds the token from a
JSON object with `user_id`, `tfa_configuration` and the issue time `iss`, plus an HMAC-SHA256 signature made with the
encryption key. It is valid for one hour. `Magento\TwoFactorAuth\Model\UserConfig\HtmlAreaTokenVerifier` accepts the
token from the `tfat` parameter, keeps it in the `tfa-ct` cookie for the next requests, and signing out deletes the
cookie.

`tfa/tfa/index` (`Controller\Adminhtml\Tfa\Index`) then picks the page:

- the auth action of the user's default provider, if it is selected and active;
- otherwise the auth action of any other selected provider that the user has activated;
- otherwise the configure action of the first selected provider the user hasn't activated.

With the example provider of this page already set up, the browser followed these redirects after the sign-in form:

```text
POST /backend/admin/                     302  /backend/admin/
GET  /backend/admin/                     302  /backend/tfa/tfa/index/tfat/eyJ1c2VyX2lkIjoxLCJ0ZmFf.../
GET  /backend/tfa/tfa/index/tfat/.../    302  /backend/tfa/emailotp/auth/
GET  /backend/tfa/emailotp/auth/         200
```

The provider's own controllers finish the job:

- **Configure:** the controllers extend `Magento\TwoFactorAuth\Controller\Adminhtml\AbstractConfigureAction`. Its
  `_isAllowed()` requires a valid configuration token, and its `dispatch()` requires the flag in
  `TfaProviderSessionInterface`; without them the user is sent back to `tfa/tfa/requestconfig`. When the user has proven
  the new factor, the controller calls `ProviderInterface::activate($userId)`,
  `UserConfigManagerInterface::setDefaultProvider()` and `TfaSessionInterface::grantAccess()`.
- **Auth:** the controllers extend `Magento\TwoFactorAuth\Controller\Adminhtml\AbstractAction`, which redirects the
  request away when `_isAllowed()` returns `false`. After a successful `verify()`, they call
  `TfaSessionInterface::grantAccess()`.

`Magento\TwoFactorAuth\Model\TfaSession` stores the flag `2fa_passed` in the Admin session. Signing out ends the
session, so the next sign-in asks for the second factor again.

### Allowed actions

`Magento\TwoFactorAuth\Model\Tfa::getAllowedUrls()` returns the actions that open before the second factor: the sign-in,
sign-out and forgotten-password pages, the `tfa/tfa/*` pages listed above (`accessdenied`, `requestconfig`,
`configurelater`, `configure`, `configurepost`, `index`, `verifyidentity` and `verifyidentityrequest`), and the
`configureAction`, `authAction` and `extraActions` of every provider in the pool. It turns each route into a full action
name by replacing `/` with `_` and compares it with the request's full action name, which is made of the route ID, the
controller and the action.

Two things follow from that:

- Add your controllers to the existing `tfa` route, as `MageOS_PasskeyAuth` does, so that `tfa/emailotp/auth` matches
  `tfa_emailotp_auth`. A route of your own works only if its front name and its ID are the same.
- Any Admin request of your pages that isn't declared, such as a form target or an AJAX call, is redirected to the 2FA
  page. And every declared action opens for any signed-in Admin user before the second factor, even while your provider
  isn't selected. Check in each controller's `_isAllowed()` that the provider is selected for the user
  (`TfaInterface::getProviderIsAllowed()`) and that it is active (auth pages) or not active yet (configure pages), as
  the built-in controllers do.

### Switching providers

With more than one provider selected, the configure and auth pages can show "Select a different 2FA provider" (block
`Magento\TwoFactorAuth\Block\ChangeProvider` with the `Magento_TwoFactorAuth/js/change_provider` component). For a
provider the user hasn't set up yet, the link opens `tfa/tfa/providerselection/provider/<code>`, which asks
"How do you want to verify identity?". The user proves their identity with a provider they already use, through the URL
in that provider's `verifyidentity` extra action, or with **Send me a link via email** (`tfa/tfa/verifyidentity`).
After that, the configure page of the new provider opens.

> **Warning**
> In Mage-OS 4.0.0 to 4.2.0, `tfa/tfa/providerselection` links an active provider that has no `verifyidentity` extra
> action to the store's home page
> ([mageos-security-package#15](https://github.com/mage-os/mageos-security-package/issues/15)). The Passkey provider of
> `MageOS_PasskeyAuth` 1.0.2 has none
> ([module-passkey-auth#26](https://github.com/mage-os/module-passkey-auth/issues/26)), so a user who signs in with a
> passkey and selects another provider sees a "Passkey" link that leads to the storefront. Use **Send me a link via
> email** on that page, or
> [install version 1.1.0](/docs/{{version}}/mage-os-module-passkey-auth#content-install-version-110), which adds
> the action. Declare `verifyidentity` in your own provider.

## Build an email code provider

`Vendor_EmailOtp` adds the provider `vendor_email_otp` ("Email code"). After the password, it emails a 6-digit code
to the address of the Admin user, and the user types it in. It is small, but it handles the code the way a real
provider must:

- The code comes from `random_int()`, is valid for 10 minutes and allows 5 attempts. A new code can be sent once a
  minute at most.
- Only a hash of the code is stored: an HMAC-SHA256 of the user ID and the code, keyed with the store's encryption key
  (`EncryptorInterface::hash()`). A plain SHA-256 of a 6-digit code would be useless, because trying all million codes
  takes seconds.
- `hash_equals()` compares the hashes in constant time, and a code is deleted once it was used.
- Code, expiry and attempts live in the provider's entry in `tfa_user_config`, not in the session, so signing in again
  doesn't reset them.
- `isEnabled()` returns `false` while email sending is switched off (`system/smtp/disable`), because the provider can't
  work then.

Email as a second factor is only as strong as the mailbox: anyone who can read the Admin user's mail and knows the
password can sign in. The settings **Retry attempt limit for Two-Factor Authentication** and **Two-Factor
Authentication lockout time (seconds)** don't protect it: only the Google and Authy controllers read them, the Passkey
provider and this example don't. Add a lockout of your own if you need one.

```text
app/code/Vendor/EmailOtp/
├── Api/
│   └── EmailOtpAuthenticateInterface.php
├── Controller/
│   └── Adminhtml/
│       └── Emailotp/
│           ├── Auth.php
│           ├── Authpost.php
│           ├── Configure.php
│           ├── Configurepost.php
│           └── Send.php
├── Model/
│   ├── Authenticate.php
│   └── Engine.php
├── etc/
│   ├── adminhtml/
│   │   └── routes.xml
│   ├── di.xml
│   ├── email_templates.xml
│   ├── module.xml
│   └── webapi.xml
├── registration.php
└── view/
    └── adminhtml/
        ├── email/
        │   └── code.html
        ├── layout/
        │   ├── tfa_emailotp_auth.xml
        │   ├── tfa_emailotp_configure.xml
        │   └── vendor_email_otp_screen.xml
        ├── templates/
        │   └── code.phtml
        └── web/
            └── images/
                └── email.svg
```

The web API files `Api/EmailOtpAuthenticateInterface.php`, `Model/Authenticate.php` and `etc/webapi.xml` are explained
in [Admin tokens through the web API](#content-admin-tokens-through-the-web-api).

### Register the module

`registration.php`:

```php
<?php

declare(strict_types=1);

use Magento\Framework\Component\ComponentRegistrar;

ComponentRegistrar::register(ComponentRegistrar::MODULE, 'Vendor_EmailOtp', __DIR__);
```

`etc/module.xml`. The sequence loads `Magento_TwoFactorAuth` first:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Module/etc/module.xsd">
    <module name="Vendor_EmailOtp">
        <sequence>
            <module name="Magento_TwoFactorAuth"/>
        </sequence>
    </module>
</config>
```

### Declare the provider

`etc/di.xml` defines the provider as a virtual type of `Magento\TwoFactorAuth\Model\Provider`, adds it to the pool
under its code and binds the web API interface:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <virtualType name="Vendor\EmailOtp\Model\Provider" type="Magento\TwoFactorAuth\Model\Provider">
        <arguments>
            <argument name="engine" xsi:type="object">Vendor\EmailOtp\Model\Engine</argument>
            <argument name="code" xsi:type="const">Vendor\EmailOtp\Model\Engine::CODE</argument>
            <argument name="name" xsi:type="string">Email code</argument>
            <argument name="icon" xsi:type="string">Vendor_EmailOtp::images/email.svg</argument>
            <argument name="configureAction" xsi:type="string">tfa/emailotp/configure</argument>
            <argument name="authAction" xsi:type="string">tfa/emailotp/auth</argument>
            <argument name="extraActions" xsi:type="array">
                <item name="configurepost" xsi:type="string">tfa/emailotp/configurepost</item>
                <item name="authpost" xsi:type="string">tfa/emailotp/authpost</item>
                <item name="send" xsi:type="string">tfa/emailotp/send</item>
                <item name="verifyidentity" xsi:type="string">tfa/tfa/verifyidentity</item>
            </argument>
            <argument name="canReset" xsi:type="boolean">true</argument>
        </arguments>
    </virtualType>

    <type name="Magento\TwoFactorAuth\Api\ProviderPoolInterface">
        <arguments>
            <argument name="providers" xsi:type="array">
                <item name="vendor_email_otp" xsi:type="object">Vendor\EmailOtp\Model\Provider</item>
            </argument>
        </arguments>
    </type>

    <preference for="Vendor\EmailOtp\Api\EmailOtpAuthenticateInterface" type="Vendor\EmailOtp\Model\Authenticate"/>
</config>
```

`xsi:type="const"` takes the code from `Engine::CODE`, so it is written once. `extraActions` lists the two form targets
and the resend action. `verifyidentity` points to the core action that emails a verification link: for a provider that
proves access to the mailbox, that link proves the same.

### The engine

`Model/Engine.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\EmailOtp\Model;

use Magento\Framework\App\Area;
use Magento\Framework\App\Config\ScopeConfigInterface;
use Magento\Framework\DataObject;
use Magento\Framework\Encryption\EncryptorInterface;
use Magento\Framework\Mail\Template\TransportBuilder;
use Magento\TwoFactorAuth\Api\EngineInterface;
use Magento\TwoFactorAuth\Api\UserConfigManagerInterface;
use Magento\User\Api\Data\UserInterface;

class Engine implements EngineInterface
{
    public const CODE = 'vendor_email_otp';
    private const LIFETIME = 600;
    private const MAX_ATTEMPTS = 5;
    private const RESEND_DELAY = 60;

    public function __construct(
        private readonly UserConfigManagerInterface $userConfigManager,
        private readonly EncryptorInterface $encryptor,
        private readonly TransportBuilder $transportBuilder,
        private readonly ScopeConfigInterface $scopeConfig
    ) {
    }

    public function isEnabled(): bool
    {
        return !$this->scopeConfig->isSetFlag('system/smtp/disable');
    }

    public function verify(UserInterface $user, DataObject $request): bool
    {
        $userId = (int)$user->getId();
        $config = $this->userConfigManager->getProviderConfig($userId, self::CODE) ?? [];
        if (!$this->isPending($config)) {
            return false;
        }
        $code = trim((string)$request->getData('tfa_code'));
        $isValid = hash_equals($config['challenge']['hash'], $this->hash($userId, $code));
        if ($isValid) {
            unset($config['challenge']);
        } else {
            $config['challenge']['attempts']++;
        }
        $this->userConfigManager->setProviderConfig($userId, self::CODE, $config);

        return $isValid;
    }

    public function hasPendingCode(UserInterface $user): bool
    {
        $config = $this->userConfigManager->getProviderConfig((int)$user->getId(), self::CODE) ?? [];

        return $this->isPending($config);
    }

    public function sendCode(UserInterface $user): bool
    {
        $userId = (int)$user->getId();
        $config = $this->userConfigManager->getProviderConfig($userId, self::CODE) ?? [];
        if (($config['challenge']['sent_at'] ?? 0) > time() - self::RESEND_DELAY) {
            return false;
        }
        $code = sprintf('%06d', random_int(0, 999999));
        $config['challenge'] = [
            'hash' => $this->hash($userId, $code),
            'sent_at' => time(),
            'expires_at' => time() + self::LIFETIME,
            'attempts' => 0,
        ];
        $this->userConfigManager->setProviderConfig($userId, self::CODE, $config);

        $this->transportBuilder
            ->setTemplateIdentifier('vendor_email_otp_code')
            ->setTemplateOptions(['area' => Area::AREA_ADMINHTML, 'store' => 0])
            ->setTemplateVars(['code' => $code, 'minutes' => self::LIFETIME / 60])
            ->setFromByScope($this->scopeConfig->getValue('admin/emails/forgot_email_identity'))
            ->addTo($user->getEmail(), $user->getFirstName() . ' ' . $user->getLastName())
            ->getTransport()
            ->sendMessage();

        return true;
    }

    private function isPending(array $config): bool
    {
        return isset($config['challenge'])
            && $config['challenge']['expires_at'] >= time()
            && $config['challenge']['attempts'] < self::MAX_ATTEMPTS;
    }

    private function hash(int $userId, string $code): string
    {
        return $this->encryptor->hash($userId . ':' . $code);
    }
}
```

- `verify()` reads `tfa_code` from the request object, so the same method serves the Admin form and the web API.
- A code counts as pending while it exists, hasn't expired and has attempts left. `verify()` returns `false` without
  comparing anything when no code is pending, and each wrong code uses up one attempt.
- `sendCode()` returns `false` instead of sending when the last code went out less than a minute ago. The new code
  replaces the old one.
- The email is sent from the Admin area and store 0, with the sender of the Admin password emails
  (`admin/emails/forgot_email_identity`), as the two-factor module does for its own emails.

### The email template

`etc/email_templates.xml`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_Email:etc/email_templates.xsd">
    <template id="vendor_email_otp_code" label="Admin Sign-in Code" file="code.html" type="html"
              module="Vendor_EmailOtp" area="adminhtml"/>
</config>
```

`view/adminhtml/email/code.html`:

```html
<!--@subject {{trans "Your Admin sign-in code"}} @-->
<!--@vars {
"var code":"Sign-in code",
"var minutes":"Minutes until the code expires"
} @-->

<p>{{trans "Your sign-in code is %code." code=$code}}</p>
<p>{{trans "It expires in %minutes minutes. If you didn't try to sign in, change your password." minutes=$minutes}}</p>
```

See [Email templates](/docs/{{version}}/email-templates) for the template syntax.

### Admin route and controllers

`etc/adminhtml/routes.xml` adds the module to the `tfa` route of the two-factor module, so the pages live under
`tfa/emailotp/*`:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:App/etc/routes.xsd">
    <router id="admin">
        <route id="tfa" frontName="tfa">
            <module name="Vendor_EmailOtp" before="Magento_TwoFactorAuth"/>
        </route>
    </router>
</config>
```

The configure page sends a code when none is pending and shows the form. Its `_isAllowed()` adds the provider checks to
the token check of `AbstractConfigureAction`.

`Controller/Adminhtml/Emailotp/Configure.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\EmailOtp\Controller\Adminhtml\Emailotp;

use Magento\Backend\App\Action\Context;
use Magento\Backend\Model\Auth\Session;
use Magento\Framework\App\Action\HttpGetActionInterface;
use Magento\Framework\Controller\ResultFactory;
use Magento\Framework\Controller\ResultInterface;
use Magento\TwoFactorAuth\Api\TfaInterface;
use Magento\TwoFactorAuth\Controller\Adminhtml\AbstractConfigureAction;
use Magento\TwoFactorAuth\Model\UserConfig\HtmlAreaTokenVerifier;
use Vendor\EmailOtp\Model\Engine;

class Configure extends AbstractConfigureAction implements HttpGetActionInterface
{
    public function __construct(
        Context $context,
        HtmlAreaTokenVerifier $tokenVerifier,
        private readonly Session $session,
        private readonly TfaInterface $tfa,
        private readonly Engine $engine
    ) {
        parent::__construct($context, $tokenVerifier);
    }

    public function execute(): ResultInterface
    {
        $user = $this->session->getUser();
        if (!$this->engine->hasPendingCode($user)) {
            $this->engine->sendCode($user);
        }

        return $this->resultFactory->create(ResultFactory::TYPE_PAGE);
    }

    protected function _isAllowed(): bool
    {
        $user = $this->session->getUser();

        return parent::_isAllowed()
            && $user !== null
            && $this->tfa->getProviderIsAllowed((int)$user->getId(), Engine::CODE)
            && !$this->tfa->getProvider(Engine::CODE)->isActive((int)$user->getId());
    }
}
```

The form posts to `configurepost`. A correct code activates the provider, makes it the default and grants access.

`Controller/Adminhtml/Emailotp/Configurepost.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\EmailOtp\Controller\Adminhtml\Emailotp;

use Magento\Backend\App\Action\Context;
use Magento\Backend\Model\Auth\Session;
use Magento\Framework\App\Action\HttpPostActionInterface;
use Magento\Framework\Controller\ResultInterface;
use Magento\Framework\DataObjectFactory;
use Magento\TwoFactorAuth\Api\TfaInterface;
use Magento\TwoFactorAuth\Api\TfaSessionInterface;
use Magento\TwoFactorAuth\Api\UserConfigManagerInterface;
use Magento\TwoFactorAuth\Controller\Adminhtml\AbstractConfigureAction;
use Magento\TwoFactorAuth\Model\UserConfig\HtmlAreaTokenVerifier;
use Vendor\EmailOtp\Model\Engine;

class Configurepost extends AbstractConfigureAction implements HttpPostActionInterface
{
    public function __construct(
        Context $context,
        HtmlAreaTokenVerifier $tokenVerifier,
        private readonly Session $session,
        private readonly TfaInterface $tfa,
        private readonly TfaSessionInterface $tfaSession,
        private readonly UserConfigManagerInterface $userConfigManager,
        private readonly DataObjectFactory $dataObjectFactory,
        private readonly Engine $engine
    ) {
        parent::__construct($context, $tokenVerifier);
    }

    public function execute(): ResultInterface
    {
        $user = $this->session->getUser();
        $request = $this->dataObjectFactory->create(['data' => $this->getRequest()->getParams()]);
        if (!$this->engine->verify($user, $request)) {
            $this->messageManager->addErrorMessage(__('The code is wrong or has expired.'));

            return $this->resultRedirectFactory->create()->setPath('tfa/emailotp/configure');
        }

        $userId = (int)$user->getId();
        $this->tfa->getProvider(Engine::CODE)->activate($userId);
        $this->userConfigManager->setDefaultProvider($userId, Engine::CODE);
        $this->tfaSession->grantAccess();

        return $this->resultRedirectFactory->create()->setPath($this->_backendUrl->getStartupPageUrl());
    }

    protected function _isAllowed(): bool
    {
        $user = $this->session->getUser();

        return parent::_isAllowed()
            && $user !== null
            && $this->tfa->getProviderIsAllowed((int)$user->getId(), Engine::CODE)
            && !$this->tfa->getProvider(Engine::CODE)->isActive((int)$user->getId());
    }
}
```

The auth page opens on every later sign-in. It only opens for users who have activated the provider.

`Controller/Adminhtml/Emailotp/Auth.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\EmailOtp\Controller\Adminhtml\Emailotp;

use Magento\Backend\App\Action\Context;
use Magento\Backend\Model\Auth\Session;
use Magento\Framework\App\Action\HttpGetActionInterface;
use Magento\Framework\Controller\ResultFactory;
use Magento\Framework\Controller\ResultInterface;
use Magento\TwoFactorAuth\Api\TfaInterface;
use Magento\TwoFactorAuth\Api\UserConfigManagerInterface;
use Magento\TwoFactorAuth\Controller\Adminhtml\AbstractAction;
use Vendor\EmailOtp\Model\Engine;

class Auth extends AbstractAction implements HttpGetActionInterface
{
    public function __construct(
        Context $context,
        private readonly Session $session,
        private readonly TfaInterface $tfa,
        private readonly UserConfigManagerInterface $userConfigManager,
        private readonly Engine $engine
    ) {
        parent::__construct($context);
    }

    public function execute(): ResultInterface
    {
        $user = $this->session->getUser();
        $this->userConfigManager->setDefaultProvider((int)$user->getId(), Engine::CODE);
        if (!$this->engine->hasPendingCode($user)) {
            $this->engine->sendCode($user);
        }

        return $this->resultFactory->create(ResultFactory::TYPE_PAGE);
    }

    protected function _isAllowed(): bool
    {
        $user = $this->session->getUser();

        return $user !== null
            && $this->tfa->getProviderIsAllowed((int)$user->getId(), Engine::CODE)
            && $this->tfa->getProvider(Engine::CODE)->isActive((int)$user->getId());
    }
}
```

`Controller/Adminhtml/Emailotp/Authpost.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\EmailOtp\Controller\Adminhtml\Emailotp;

use Magento\Backend\App\Action\Context;
use Magento\Backend\Model\Auth\Session;
use Magento\Framework\App\Action\HttpPostActionInterface;
use Magento\Framework\Controller\ResultInterface;
use Magento\Framework\DataObjectFactory;
use Magento\TwoFactorAuth\Api\TfaInterface;
use Magento\TwoFactorAuth\Api\TfaSessionInterface;
use Magento\TwoFactorAuth\Controller\Adminhtml\AbstractAction;
use Vendor\EmailOtp\Model\Engine;

class Authpost extends AbstractAction implements HttpPostActionInterface
{
    public function __construct(
        Context $context,
        private readonly Session $session,
        private readonly TfaInterface $tfa,
        private readonly TfaSessionInterface $tfaSession,
        private readonly DataObjectFactory $dataObjectFactory,
        private readonly Engine $engine
    ) {
        parent::__construct($context);
    }

    public function execute(): ResultInterface
    {
        $request = $this->dataObjectFactory->create(['data' => $this->getRequest()->getParams()]);
        if (!$this->engine->verify($this->session->getUser(), $request)) {
            $this->messageManager->addErrorMessage(__('The code is wrong or has expired.'));

            return $this->resultRedirectFactory->create()->setPath('tfa/emailotp/auth');
        }
        $this->tfaSession->grantAccess();

        return $this->resultRedirectFactory->create()->setPath($this->_backendUrl->getStartupPageUrl());
    }

    protected function _isAllowed(): bool
    {
        $user = $this->session->getUser();

        return $user !== null
            && $this->tfa->getProviderIsAllowed((int)$user->getId(), Engine::CODE)
            && $this->tfa->getProvider(Engine::CODE)->isActive((int)$user->getId());
    }
}
```

**Send a new code** posts to `send`, which serves both pages. Before the provider is active, it also requires the
configuration token, so it can't be used to send mail to a user who hasn't opened the emailed link.

`Controller/Adminhtml/Emailotp/Send.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\EmailOtp\Controller\Adminhtml\Emailotp;

use Magento\Backend\App\Action\Context;
use Magento\Backend\Model\Auth\Session;
use Magento\Framework\App\Action\HttpPostActionInterface;
use Magento\Framework\Controller\ResultInterface;
use Magento\TwoFactorAuth\Api\TfaInterface;
use Magento\TwoFactorAuth\Controller\Adminhtml\AbstractAction;
use Magento\TwoFactorAuth\Model\UserConfig\HtmlAreaTokenVerifier;
use Vendor\EmailOtp\Model\Engine;

class Send extends AbstractAction implements HttpPostActionInterface
{
    public function __construct(
        Context $context,
        private readonly Session $session,
        private readonly TfaInterface $tfa,
        private readonly HtmlAreaTokenVerifier $tokenVerifier,
        private readonly Engine $engine
    ) {
        parent::__construct($context);
    }

    public function execute(): ResultInterface
    {
        $user = $this->session->getUser();
        if ($this->engine->sendCode($user)) {
            $this->messageManager->addSuccessMessage(__('We sent you a new code.'));
        } else {
            $this->messageManager->addErrorMessage(__('Wait a minute before you request a new code.'));
        }
        $isActive = $this->tfa->getProvider(Engine::CODE)->isActive((int)$user->getId());

        return $this->resultRedirectFactory->create()
            ->setPath($isActive ? 'tfa/emailotp/auth' : 'tfa/emailotp/configure');
    }

    protected function _isAllowed(): bool
    {
        $user = $this->session->getUser();
        if ($user === null || !$this->tfa->getProviderIsAllowed((int)$user->getId(), Engine::CODE)) {
            return false;
        }

        return $this->tfa->getProvider(Engine::CODE)->isActive((int)$user->getId())
            || $this->tokenVerifier->isConfigTokenProvided();
    }
}
```

The controllers implement `HttpPostActionInterface` or `HttpGetActionInterface`, so the Admin accepts only that method
and checks the form key of every POST.

### Pages

Both pages use the layout of the Admin sign-in page (`admin_login`) and the `tfa_screen` handle, which adds the
**Logout** link. A shared handle holds the form block and the "Select a different 2FA provider" block, and each page
sets the heading and the form target.

`view/adminhtml/layout/vendor_email_otp_screen.xml`:

```xml
<?xml version="1.0"?>
<page xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:noNamespaceSchemaLocation="urn:magento:framework:View/Layout/etc/page_configuration.xsd">
    <update handle="admin_login"/>
    <update handle="tfa_screen"/>
    <body>
        <referenceContainer name="login.content">
            <block class="Magento\Backend\Block\Template" name="vendor.email.otp.form"
                   template="Vendor_EmailOtp::code.phtml"/>
            <block class="Magento\TwoFactorAuth\Block\ChangeProvider" name="change-provider"
                   template="Magento_TwoFactorAuth::tfa/change_provider.phtml">
                <arguments>
                    <argument name="provider" xsi:type="string">vendor_email_otp</argument>
                    <argument name="jsLayout" xsi:type="array">
                        <item name="components" xsi:type="array">
                            <item name="tfa-change-provider" xsi:type="array">
                                <item name="component" xsi:type="string">Magento_TwoFactorAuth/js/change_provider</item>
                            </item>
                        </item>
                    </argument>
                </arguments>
            </block>
        </referenceContainer>
    </body>
</page>
```

`view/adminhtml/layout/tfa_emailotp_configure.xml`:

```xml
<?xml version="1.0"?>
<page xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:noNamespaceSchemaLocation="urn:magento:framework:View/Layout/etc/page_configuration.xsd">
    <update handle="vendor_email_otp_screen"/>
    <body>
        <referenceBlock name="vendor.email.otp.form">
            <arguments>
                <argument name="heading" xsi:type="string" translate="true">Set up sign-in with email codes</argument>
                <argument name="post_route" xsi:type="string">tfa/emailotp/configurepost</argument>
            </arguments>
        </referenceBlock>
    </body>
</page>
```

`view/adminhtml/layout/tfa_emailotp_auth.xml`:

```xml
<?xml version="1.0"?>
<page xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:noNamespaceSchemaLocation="urn:magento:framework:View/Layout/etc/page_configuration.xsd">
    <update handle="vendor_email_otp_screen"/>
    <body>
        <referenceBlock name="vendor.email.otp.form">
            <arguments>
                <argument name="heading" xsi:type="string" translate="true">Enter your sign-in code</argument>
                <argument name="post_route" xsi:type="string">tfa/emailotp/authpost</argument>
            </arguments>
        </referenceBlock>
    </body>
</page>
```

The template is a plain HTML form, so it needs no JavaScript. Messages from the controllers appear above it, because the
`admin_login` layout moves the `messages` block into `login.content`.

`view/adminhtml/templates/code.phtml`:

```php
<?php
/** @var \Magento\Backend\Block\Template $block */
/** @var \Magento\Framework\Escaper $escaper */
$formKey = $escaper->escapeHtmlAttr($block->getFormKey());
?>
<form method="post" action="<?= $escaper->escapeUrl($block->getUrl($block->getData('post_route'))) ?>">
    <fieldset class="admin__fieldset">
        <legend class="admin__legend">
            <span><?= $escaper->escapeHtml($block->getData('heading')) ?></span>
        </legend>
        <p><?= $escaper->escapeHtml(__('We emailed you a 6-digit code. It is valid for 10 minutes.')) ?></p>
        <input name="form_key" type="hidden" value="<?= /* @noEscape */ $formKey ?>"/>
        <div class="admin__field _required">
            <label for="tfa_code" class="admin__field-label">
                <span><?= $escaper->escapeHtml(__('Code')) ?></span>
            </label>
            <div class="admin__field-control">
                <input id="tfa_code" name="tfa_code" class="admin__control-text" type="text" required autofocus
                       inputmode="numeric" pattern="[0-9]{6}" maxlength="6" autocomplete="one-time-code"/>
            </div>
        </div>
        <div class="form-actions">
            <div class="actions">
                <button type="submit" class="action-login action-primary">
                    <span><?= $escaper->escapeHtml(__('Verify')) ?></span>
                </button>
            </div>
        </div>
    </fieldset>
</form>
<form method="post" action="<?= $escaper->escapeUrl($block->getUrl('tfa/emailotp/send')) ?>">
    <input name="form_key" type="hidden" value="<?= /* @noEscape */ $formKey ?>"/>
    <button type="submit" class="action-secondary">
        <span><?= $escaper->escapeHtml(__('Send a new code')) ?></span>
    </button>
</form>
```

`view/adminhtml/web/images/email.svg` is the icon in the provider lists:

```xml
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="48" height="48" fill="none" stroke="#514943" stroke-width="1.5"><rect x="2" y="5" width="20" height="14" rx="2"/><path d="m3 6 9 7 9-7"/></svg>
```

## Enable and test the provider

Enable the module with the two-factor modules. On a development store they are often disabled; `MageOS_PasskeyAuth`
depends on `Magento_TwoFactorAuth`, so both are enabled together:

```bash
bin/magento module:enable Magento_TwoFactorAuth MageOS_PasskeyAuth Vendor_EmailOtp
bin/magento setup:upgrade
bin/magento security:tfa:providers
```

```text
          google: Google Authenticator
    duo_security: Duo Security
           authy: Authy
          u2fkey: U2F (Yubikey and others)
         passkey: Passkey
vendor_email_otp: Email code
```

Select the provider. **Stores > Configuration > Security > 2FA > General > Providers to use** now lists "Email code"
after "Passkey", and the CLI sets the same value:

```bash
bin/magento config:set twofactorauth/general/force_providers vendor_email_otp
```

```text
Value was saved.
```

Don't add `--lock-env` to this command, see the warning in
[Admin two-factor authentication](/docs/{{version}}/security-features#content-admin-two-factor-authentication).

The store must send email. On Warden, every email ends up in Mailpit at `https://webmail.warden.test/`, see
[Catch outgoing email](/docs/{{version}}/recommended-development-workflows#content-catch-outgoing-email).

### The Admin flow

These steps ran in a browser on the M137 Admin theme of the test store:

1. **Sign in.** After the password, the Admin opens `tfa/tfa/requestconfig` with "You need to configure Two-Factor
   Authorization in order to proceed to your store's admin area". The email "2FA configuration required for Admin User"
   contains the setup link.
2. **Open the link.** `tfa/tfa/index` forwards to `tfa/emailotp/configure`, "Set up sign-in with email codes", and the
   email "Your Admin sign-in code" arrives: "Your sign-in code is 583032. It expires in 10 minutes."
3. **Enter the code.** The dashboard opens. The provider's entry for the user is now `['active' => true]`; the code
   entry is gone.
4. **Sign out and in again.** The Admin opens `tfa/emailotp/auth`, "Enter your sign-in code", and a new code arrives.
   Opening `admin/dashboard` before entering it leads back to this page.
5. **Wrong code.** The page shows "The code is wrong or has expired." After five wrong codes, the correct code was
   rejected too.
6. **Send a new code.** Within a minute of the last code, the page shows "Wait a minute before you request a new code.",
   after that "We sent you a new code."
7. **Expired code.** With the stored timestamps moved 11 minutes back, the correct code was rejected, and the page sent
   a new one.
8. **Correct code.** The dashboard opens.

While a code is pending, the provider's entry holds `challenge` with `hash`, `sent_at`, `expires_at` and `attempts`.
The table only shows encrypted data and the default provider:

```sql
SELECT user_id, default_provider, LEFT(encoded_config, 4) AS encrypted FROM tfa_user_config;
```

```text
user_id  default_provider  encrypted
1        vendor_email_otp  0:3:
```

Without JavaScript the flow works the same: the setup link, the configure form and the code form also worked with
`curl` and a cookie file. A POST without the form key didn't reach the controller, and a GET to `tfa/emailotp/authpost`
returned 404.

### Reset a user

Open the user under **System > Permissions > All Users**. Its **2FA** tab lists "Email code" under "Providers defined by
admin" and shows a **Reset Email code** button. On the command line:

```bash
bin/magento security:tfa:reset admin vendor_email_otp
```

```text
Provider Email code has been reset for user admin
```

The provider's entry is deleted, and the next sign-in leads to `tfa/tfa/requestconfig` and a new setup email. The
default provider stays `vendor_email_otp`.

### Several providers

With `force_providers` set to `google,vendor_email_otp`, the auth page showed "Select a different 2FA provider" with
Google Authenticator. Its link opened `tfa/tfa/providerselection/provider/google`, which listed "Email code". That link
goes to the `verifyidentity` action of the provider, `tfa/tfa/verifyidentity`: "You need to verify identity in order to
proceed to configure new Two-Factor Authorization". The email "2FA user identity verification required for Admin User"
linked to `tfa/tfa/verifyidentityrequest/tfat/<token>`, which opened `tfa/google/configure`. Without the
`verifyidentity` item in `di.xml`, the "Email code" entry linked to the store's home page, as described in
[Switching providers](#content-switching-providers).

### When the engine is disabled

With `system/smtp/disable` set to `1`, `isEnabled()` returns `false`. `security:tfa:providers` still listed the
provider, but `getForcedProviders()` skipped it. With `vendor_email_otp` as the only selected provider, the next sign-in
went to `tfa/tfa/requestconfig`, which asks for the store-wide 2FA setup, and that email couldn't be sent, so the Admin
user couldn't get past that page. After `bin/magento config:set system/smtp/disable 0`, the sign-in led to the code
page again. Keep a provider selected that doesn't depend on email, so that a mail problem doesn't lock everybody out.

## Admin tokens through the web API

`Magento_TwoFactorAuth` declares `POST /V1/integration/admin/token` again in its `etc/webapi.xml`, and because it loads
after `Magento_Integration`, its service `Magento\TwoFactorAuth\Model\AdminAccessTokenService` replaces the original.
It checks the password with the original token service, then throws an error instead of returning the token, see
[Admin tokens and two-factor authentication](/docs/{{version}}/web-api-overview#content-admin-tokens-and-two-factor-authentication).
For a user who has set up the example provider, the response lists it (shortened, HTTP 400):

```bash
curl -s -X POST https://app.shop.test/rest/V1/integration/admin/token \
  -H 'Content-Type: application/json' -d '{"username":"admin","password":"<password>"}'
```

```json
{"message":"Please use the 2fa provider-specific endpoints to obtain a token.","parameters":{"active_providers":["vendor_email_otp"]}}
```

The built-in providers have their own routes in `Magento_TwoFactorAuth`'s `etc/webapi.xml`, all with the `anonymous`
resource. The setup routes take the `tfat` token from the setup email:

| Provider | Set up | Get an admin token |
|----------|--------|--------------------|
| Google Authenticator | `POST /V1/tfa/provider/google/configure`, `POST /V1/tfa/provider/google/activate` | `POST /V1/tfa/provider/google/authenticate` |
| Duo Security | `POST /V1/tfa/provider/duo_security/configure`, `POST /V1/tfa/provider/duo_security/activate` | `POST /V1/tfa/provider/duo_security/authenticate` |
| Authy | `POST /V1/tfa/provider/authy/configure`, `POST /V1/tfa/provider/authy/activate` | `POST /V1/tfa/provider/authy/authenticate`, `POST /V1/tfa/provider/authy/send-token/:via`, `POST /V1/tfa/provider/authy/authenticate-onetouch` |
| U2F | `POST /V1/tfa/provider/u2fkey/configure`, `POST /V1/tfa/provider/u2fkey/activate` | `POST /V1/tfa/provider/u2fkey/authentication-challenge`, then `POST /V1/tfa/provider/u2fkey/verify` |

`MageOS_PasskeyAuth` 1.0.2 adds no route for admin tokens; its REST routes are for customers. When the token call
emails a setup link, **Configuration Email URL for Web API** (`twofactorauth/general/webapi_notification_url`) can
replace the link, with `:tfat` where the token goes.

A custom provider that supports API sign-in needs the same as
`Magento\TwoFactorAuth\Model\Provider\Engine\Google\Authenticate`:

1. A service interface with full docblock types, because the web API reads them, see
   [Create a web API endpoint](/docs/{{version}}/create-a-web-api-endpoint).
2. A route in `etc/webapi.xml` with the `anonymous` resource. The password is the authentication.
3. A call to `Magento\Integration\Api\AdminTokenServiceInterface::createAdminAccessToken()` first. It checks the
   password, throttles failed attempts for the user name as the original route does, and returns the token.
4. A check that the provider is selected and active for the user.
5. The code check through the engine. Only then does the service return the token.

Setting up the provider through the API, as Google's `configure` and `activate` routes do with the `tfat` token, isn't
part of this example. Users set up email codes in the Admin first.

`Api/EmailOtpAuthenticateInterface.php`:

```php
<?php

declare(strict_types=1);

namespace Vendor\EmailOtp\Api;

/**
 * Admin token with an emailed one-time code.
 *
 * @api
 */
interface EmailOtpAuthenticateInterface
{
    /**
     * Check the password and email a sign-in code to the admin user.
     *
     * @param string $username
     * @param string $password
     * @return bool
     */
    public function sendCode(string $username, string $password): bool;

    /**
     * Check the password and the emailed code and return an admin token.
     *
     * @param string $username
     * @param string $password
     * @param string $otp
     * @return string
     */
    public function createAdminAccessToken(string $username, string $password, string $otp): string;
}
```

`Model/Authenticate.php` checks the password before anything else, so a caller without the password learns nothing
about the user's 2FA setup:

```php
<?php

declare(strict_types=1);

namespace Vendor\EmailOtp\Model;

use Magento\Framework\DataObjectFactory;
use Magento\Framework\Exception\AuthorizationException;
use Magento\Framework\Exception\LocalizedException;
use Magento\Integration\Api\AdminTokenServiceInterface;
use Magento\TwoFactorAuth\Api\TfaInterface;
use Magento\User\Model\User;
use Magento\User\Model\UserFactory;
use Vendor\EmailOtp\Api\EmailOtpAuthenticateInterface;

class Authenticate implements EmailOtpAuthenticateInterface
{
    public function __construct(
        private readonly AdminTokenServiceInterface $adminTokenService,
        private readonly UserFactory $userFactory,
        private readonly TfaInterface $tfa,
        private readonly DataObjectFactory $dataObjectFactory,
        private readonly Engine $engine
    ) {
    }

    public function sendCode(string $username, string $password): bool
    {
        // Checks the password. The token is not returned.
        $this->adminTokenService->createAdminAccessToken($username, $password);
        if (!$this->engine->sendCode($this->getUser($username))) {
            throw new LocalizedException(__('Wait a minute before you request a new code.'));
        }

        return true;
    }

    public function createAdminAccessToken(string $username, string $password, string $otp): string
    {
        $token = $this->adminTokenService->createAdminAccessToken($username, $password);
        $request = $this->dataObjectFactory->create(['data' => ['tfa_code' => $otp]]);
        if (!$this->engine->verify($this->getUser($username), $request)) {
            throw new AuthorizationException(__('The code is wrong or has expired.'));
        }

        return $token;
    }

    private function getUser(string $username): User
    {
        $user = $this->userFactory->create()->loadByUsername($username);
        $userId = (int)$user->getId();
        if (!$this->tfa->getProviderIsAllowed($userId, Engine::CODE)
            || !$this->tfa->getProvider(Engine::CODE)->isActive($userId)
        ) {
            throw new LocalizedException(__('Email codes are not set up for this user.'));
        }

        return $user;
    }
}
```

`etc/webapi.xml`:

```xml
<?xml version="1.0"?>
<routes xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:module:Magento_Webapi:etc/webapi.xsd">
    <route url="/V1/tfa/provider/vendor_email_otp/send" method="POST">
        <service class="Vendor\EmailOtp\Api\EmailOtpAuthenticateInterface" method="sendCode"/>
        <resources>
            <resource ref="anonymous"/>
        </resources>
    </route>
    <route url="/V1/tfa/provider/vendor_email_otp/authenticate" method="POST">
        <service class="Vendor\EmailOtp\Api\EmailOtpAuthenticateInterface" method="createAdminAccessToken"/>
        <resources>
            <resource ref="anonymous"/>
        </resources>
    </route>
</routes>
```

The preference for the interface is in `etc/di.xml` above. Request a code, then the token:

```bash
curl -s -X POST https://app.shop.test/rest/V1/tfa/provider/vendor_email_otp/send \
  -H 'Content-Type: application/json' -d '{"username":"admin","password":"<password>"}'
```

```text
true
```

```bash
curl -s -X POST https://app.shop.test/rest/V1/tfa/provider/vendor_email_otp/authenticate \
  -H 'Content-Type: application/json' -d '{"username":"admin","password":"<password>","otp":"<code>"}'
```

```text
"eyJraWQiOiIxIiwiYWxnIjoiSFMyNTYifQ..."
```

The token worked as a bearer token, for example for `GET /V1/tfa/forced-providers`, which returned the provider with
its code, name, icon and actions. The other answers on the test store:

| Request | HTTP status | Message |
|---------|-------------|---------|
| `send` again within a minute | 400 | Wait a minute before you request a new code. |
| `send` with a wrong password | 401 | The account sign-in was incorrect or your account is disabled temporarily. Please wait and try again later. |
| `authenticate` with a wrong code, or with a code that was used already | 401 | The code is wrong or has expired. |
| `send` or `authenticate` after `security:tfa:reset` | 400 | Email codes are not set up for this user. |

Wrong codes sent to the API use up the same five attempts as the Admin form.

## Related pages

- [Security features](/docs/{{version}}/security-features): 2FA settings, CLI commands and how to switch 2FA off on a
  development machine
- [MageOS_PasskeyAuth (passkeys)](/docs/{{version}}/mage-os-module-passkey-auth): the Passkey provider
- [Web API overview](/docs/{{version}}/web-api-overview): admin tokens with two-factor authentication
- [Create a web API endpoint](/docs/{{version}}/create-a-web-api-endpoint)
- [di.xml](/docs/{{version}}/di_xml): virtual types and array arguments
- [Email templates](/docs/{{version}}/email-templates)
- [Layout XML](/docs/{{version}}/layout_xml)
- [Add a custom authorization provider](/docs/{{version}}/add-a-custom-authorization-provider): accept other
  credentials for the web APIs

## Frequently asked questions

### Why doesn't the Admin ask for my provider although security:tfa:providers lists it?

The command lists every provider in the pool. The sign-in only uses providers that are selected in
`twofactorauth/general/force_providers` and whose engine returns `true` from `isEnabled()`. Select the provider under
**Stores > Configuration > Security > 2FA > Providers to use**, or with `bin/magento config:set`.

### Why does my provider's form send me back to the 2FA page instead of running my controller?

Before the second factor, the Admin only opens actions that a provider declares as `configureAction`, `authAction` or in
`extraActions`, compared by full action name. On the test store, a POST to `tfa/emailotp/send` without its
`extraActions` item was redirected to `tfa/tfa/index` and never reached the controller. Declare every route your pages
use, and add your controllers to the `tfa` route, so that the route path and the full action name match.

### Do the 2FA retry limit and lockout settings protect a custom provider?

No. `twofactorauth/general/twofactorauth_retry` and `twofactorauth/general/auth_lock_expire` are read only by the Google
and Authy controllers of `Magento_TwoFactorAuth`. A custom provider must limit attempts itself, as the example on this
page does with five attempts per code.

### How do I reset an Admin user's setup of a custom provider?

Run `bin/magento security:tfa:reset <user> <provider-code>`, for example `security:tfa:reset admin vendor_email_otp`, or
use the **Reset** button on the **2FA** tab of the Admin user. The user sets the provider up again through the emailed
link at the next sign-in.

### Can a custom provider return admin tokens for the REST API?

Yes, through a route of its own. With 2FA on, `POST /V1/integration/admin/token` never returns a token. Add a service
that checks the password with `Magento\Integration\Api\AdminTokenServiceInterface`, verifies the code with your engine
and only then returns the token, as `Vendor_EmailOtp` does with `POST /V1/tfa/provider/vendor_email_otp/authenticate`.
