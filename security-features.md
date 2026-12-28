---
description: Admin 2FA, passkeys, PCI rules, audit log, reCAPTCHA, security.txt, key rotation, API tokens, HTTPS and sessions in Mage-OS 4.2, with settings and commands.
keywords: Mage-OS security, two-factor authentication, security:tfa:reset, passkeys, Aligent_Pci4Compatibility, admin activity log, reCAPTCHA, security.txt, encryption:key:change, encryption:data:re-encrypt, JWT token lifetime, HSTS, admin path, session fixation, Argon2id, file uploads
---

# Security features

[TOC]

This page lists the security features of Mage-OS 4.2 with their settings and the commands that manage them. The rules
for your own module code (form keys, escaping, ACL, SQL, request input, CSP and encrypted settings) are on
[Best practices for secure development](/docs/{{version}}/best-practices-for-secure-development).

Everything on this page was run on Mage-OS 4.0.0 in developer mode. Mage-OS 4.1.0 changes one of these features, the
Admin session ID at sign-in (see [Admin sessions](#content-admin-sessions)), and updates `Aligent_Pci4Compatibility`
from 1.4.2 to 1.4.3. Mage-OS 4.2.0 fixes `config:set --lock-env` for the list of forced 2FA providers.

| Feature | Module | After installation |
|---------|--------|--------------------|
| [Admin two-factor authentication](#content-admin-two-factor-authentication) | `Magento_TwoFactorAuth` | On |
| [Passkeys](#content-passkeys) | `MageOS_PasskeyAuth` | Admin provider available, customer sign-in off |
| [PCI DSS 4.0 rules for Admin accounts](#content-pci-dss-40-rules-for-admin-accounts) | `Aligent_Pci4Compatibility` | On |
| [CAPTCHA after failed sign-ins](#content-passwords-and-lockouts) | `Magento_Captcha` | On |
| [Admin activity log](#content-admin-activity-log) | `MageOS_AdminActivityLog` | On |
| [Google reCAPTCHA](#content-google-recaptcha) | `Magento_ReCaptcha*` | Off until you add keys |
| [`security.txt`](#content-securitytxt) | `Magento_Securitytxt` | Off |
| [Encryption key rotation](#content-encryption-key-rotation) | `Magento_EncryptionKey` | Command line |
| [Content Security Policy](#content-content-security-policy) | `Magento_Csp` | On, mostly in report-only mode |

## Admin two-factor authentication

Every Admin user needs a second factor to sign in. `Magento_TwoFactorAuth` is enabled after installation; the first
sign-in asks for the setup, as described in
[Sign in to the Admin](/docs/{{version}}/installation-guide#content-sign-in-to-the-admin). List the providers:

```bash
bin/magento security:tfa:providers
```

```text
          google: Google Authenticator
    duo_security: Duo Security
           authy: Authy
          u2fkey: U2F (Yubikey and others)
         passkey: Passkey
```

Passkey comes from `MageOS_PasskeyAuth`; the others are part of Magento Open Source. Duo Security and Authy need an
account with that service: they are offered only after you enter their API credentials. To add a provider of your
own, see [Add a two-factor authentication provider](/docs/{{version}}/add-a-two-factor-authentication-provider).

The settings are under **Stores > Configuration > Security > 2FA**, in the default scope:

| Field | Path | Default |
|-------|------|---------|
| Providers to use | `twofactorauth/general/force_providers` | empty |
| Retry attempt limit for Two-Factor Authentication | `twofactorauth/general/twofactorauth_retry` | `10` |
| Two-Factor Authentication lockout time (seconds) | `twofactorauth/general/auth_lock_expire` | `300` |
| Google > Leeway | `twofactorauth/google/leeway` | `29` |

These commands manage 2FA from the command line:

| Command | What it does |
|---------|--------------|
| `security:tfa:providers` | Lists the provider codes. |
| `security:tfa:google:set-secret <user> <secret>` | Sets the Google Authenticator secret of an Admin user. |
| `security:tfa:reset <user> <provider>` | Removes the setup of one provider for one Admin user, for example after a lost phone. |
| `security:tfa:passkey:reset-all [--force]` | Removes the passkey of every Admin user. Without `--force`, it asks first. |

Choose the providers, then reset an Admin user who lost their device:

```bash
bin/magento config:set twofactorauth/general/force_providers google
bin/magento security:tfa:reset admin google
```

```text
Value was saved.
Provider Google Authenticator has been reset for user admin
```

> **Warning**
> In Mage-OS 4.0.0 and 4.1.0, don't add `--lock-env` when you set `twofactorauth/general/force_providers`
> ([mageos-magento2#441](https://github.com/mage-os/mageos-magento2/issues/441)). The value is written to
> `app/etc/env.php` as an array, and the Admin and the `bin/magento` commands fail with "Type Error occurred when
> creating object: Magento\TwoFactorAuth\Model\Provider\Engine\DuoSecurity". To recover, remove the entry from
> `env.php` and clear the cache storage directly, because `bin/magento cache:flush` fails too: `rm -rf var/cache/*` for
> the file cache, or `FLUSHDB` on the cache database of Valkey or Redis. Mage-OS 4.2.0 writes the value as a
> comma-separated string.

With 2FA on, `POST /V1/integration/admin/token` doesn't return a token. It answers "Please use the 2fa
provider-specific endpoints to obtain a token." Send the current code to the endpoint of the provider instead, for
example `POST /V1/tfa/provider/google/authenticate` with `username`, `password` and `otp`; see
[Admin tokens and two-factor authentication](/docs/{{version}}/web-api-overview#content-admin-tokens-and-two-factor-authentication).

To turn 2FA off on a development machine, follow
[Turn off 2FA on a development machine](/docs/{{version}}/installation-guide#content-turn-off-2fa-on-a-development-machine):
`MageOS_PasskeyAuth` depends on `Magento_TwoFactorAuth`, so both are disabled together. Never turn 2FA off on a store
that can be reached from the internet.

## Passkeys

`MageOS_PasskeyAuth` adds WebAuthn passkeys in two places:

- **Admin users:** Passkey is a 2FA provider with the code `passkey`. Select it in **Providers to use**, and Admin users
  register a passkey as their second factor. `bin/magento security:tfa:passkey:reset-all --force` removes them all.
- **Customers:** customers sign in to the storefront with a passkey instead of a password. This is off after
  installation.

Turn passkeys on for customers:

```bash
bin/magento config:set customer/passkey/enabled 1
bin/magento cache:flush
```

The Luma sign-in page then shows a "Sign in with Passkey" button. Customers manage their passkeys in their account, and
**Customers > Customer Passkeys** lists all of them, with an action to revoke one.

Passkeys work only over HTTPS. [MageOS_PasskeyAuth](/docs/{{version}}/mage-os-module-passkey-auth) describes the
settings, the REST and GraphQL endpoints and the events.

> **Warning**
> Mage-OS 4.0.0 to 4.2.0 ship `MageOS_PasskeyAuth` 1.0.2. On Hyvä, this version can delete the wrong passkey when a
> customer has several, so a passkey the customer meant to remove still signs in. It also isn't registered for the
> Hyvä Tailwind build ([module-passkey-auth#24](https://github.com/mage-os/module-passkey-auth/issues/24)).
> [Install version 1.1.0](/docs/{{version}}/mage-os-module-passkey-auth#content-install-version-110), which fixes both.

## PCI DSS 4.0 rules for Admin accounts

`Aligent_Pci4Compatibility` tightens the rules for Admin accounts to match PCI DSS 4.0:

| Rule | Value |
|------|-------|
| Admin password | At least 12 characters, with a letter and a digit |
| Admin Session Lifetime | 60 to 900 seconds |
| Maximum Login Failures to Lockout Account | 1 to 10 |
| Lockout Time | At least 30 minutes |
| Inactive Admin accounts | Disabled after 90 days without a sign-in, by the cron job `aligent_disable_inactive_accounts` at 01:30 |

The Admin checks the password when an Admin user is saved, and the limits when you save **Stores > Configuration >
Advanced > Admin > Security**. Other ways around the forms aren't checked: `bin/magento admin:user:create` accepts a
shorter password, and `bin/magento config:set admin/security/session_lifetime 3600` is saved. Keep these values within
the limits yourself. The module is described in detail in
[Bundled third-party modules](/docs/{{version}}/mage-os-bundled-third-party-modules#content-aligentpci4compatibility).

> **Note**
> In Mage-OS 4.0.0 and 4.1.0, `bin/magento aligent:pci4:disable-inactive-accounts` stops with an error
> ([aligent/magento2-pci-4-compatibility#25](https://github.com/aligent/magento2-pci-4-compatibility/issues/25)). On
> these releases, let the cron job disable inactive accounts. Version 1.4.4 of the module, in Mage-OS 4.2.0, fixes the
> command.

## Passwords and lockouts

### Admin users

The sign-in rules are under **Stores > Configuration > Advanced > Admin > Security**, in the default scope. The
defaults are Magento's; `Aligent_Pci4Compatibility` limits some of them, as shown above.

| Field | Path | Default |
|-------|------|---------|
| Maximum Login Failures to Lockout Account | `admin/security/lockout_failures` | `6` |
| Lockout Time (minutes) | `admin/security/lockout_threshold` | `30` |
| Password Lifetime (days) | `admin/security/password_lifetime` | `90` |
| Password Change | `admin/security/password_is_forced` | `1` (Forced) |
| Recovery Link Expiration Period (hours) | `admin/security/password_reset_link_expiration_period` | `2` |
| Password Reset Protection Type | `admin/security/password_reset_protection_type` | `1` (By IP and Email) |
| Max Number of Password Reset Requests | `admin/security/max_number_password_reset_requests` | `5` |
| Min Time Between Password Reset Requests | `admin/security/min_time_between_password_reset_requests` | `10` (minutes) |
| Add Secret Key to URLs | `admin/security/use_form_key` | `1` |
| Admin Session Lifetime (seconds) | `admin/security/session_lifetime` | `900` |
| Admin Account Sharing | `admin/security/admin_account_sharing` | `0` |

Unlock an Admin user who is locked out after failed sign-ins:

```bash
bin/magento admin:user:unlock admin
```

```text
The user account "admin" has been unlocked
```

For a user who isn't locked, the command prints `The user account "admin" was not locked or could not be unlocked`.

`Magento_Captcha` adds a second barrier: after 3 failed attempts, the Admin sign-in and password reset forms show a
CAPTCHA image (**Stores > Configuration > Advanced > Admin > CAPTCHA**, `admin/captcha/*`). The customer sign-in and
forgot-password forms do the same (**Stores > Configuration > Customers > Customer Configuration > CAPTCHA**,
`customer/captcha/*`).

### Customers

The customer rules are under **Stores > Configuration > Customers > Customer Configuration > Password Options**:

| Field | Path | Default |
|-------|------|---------|
| Maximum Login Failures to Lockout Account | `customer/password/lockout_failures` | `10` |
| Lockout Time (minutes) | `customer/password/lockout_threshold` | `10` |
| Minimum Password Length | `customer/password/minimum_password_length` | `8` |
| Number of Required Character Classes | `customer/password/required_character_classes_number` | `3` |

### Password hashing

Mage-OS hashes Admin and customer passwords with Argon2id and a random salt. The stored value has the form
`<hash>:<salt>:3_32_2_67108864`: version 3 (Argon2id), the hash length, and the operations and memory limits. All Admin
users and customers on the test store had this form. An older hash, for example of an imported customer, is replaced
with an Argon2id hash when the customer or Admin user signs in the next time. `bin/magento customer:hash:upgrade`
wraps the old hashes of all customers in an Argon2id hash at once.

If your module stores a secret that it checks later, use the same API and pass `true` as the second argument of
`getHash()`. Without it, `getHash()` returns an unsalted HMAC-SHA256 hash keyed with the encryption key, which isn't
safe for passwords:

```php
$hash = $this->encryptor->getHash($password, true);
if ($this->encryptor->isValidHash($password, $hash)) {
    // The password is valid.
}
```

Here, `$this->encryptor` is an instance of `Magento\Framework\Encryption\EncryptorInterface`.

## Admin activity log

`MageOS_AdminActivityLog` records what Admin users create, change and delete,
including the old and new values of tracked fields. It also logs every Admin
sign-in, failed sign-in and sign-out with IP address and browser. The module
is on after installation.
Read the logs under **System > Admin Activity > Activity Log** and **Login Log**. Rows older than 30 days are deleted by
a daily cron job (`admin/admin_activity/clearlog`). The module logs only what happens in the Admin: changes made
through the REST API or with `bin/magento` aren't logged. See
[MageOS_AdminActivityLog](/docs/{{version}}/mage-os-module-admin-activity-log) for the settings, the tables and how to
log your own entities.

## Google reCAPTCHA

The `Magento_ReCaptcha*` modules protect forms with Google reCAPTCHA. They do nothing until you choose a reCAPTCHA type
for a form and enter the keys from the [reCAPTCHA Admin console](https://www.google.com/recaptcha/admin). The settings
are in two sections:

- **Stores > Configuration > Security > Google reCAPTCHA Admin Panel** (`recaptcha_backend`), with the forms
  `user_login` and `user_forgot_password`.
- **Stores > Configuration > Security > Google reCAPTCHA Storefront** (`recaptcha_frontend`), with the forms
  `customer_login`, `customer_forgot_password`, `customer_create`, `customer_edit`, `contact`, `newsletter`,
  `product_review`, `sendfriend`, `wishlist`, `place_order`, `coupon_code`, `paypal_payflowpro` and
  `resend_confirmation_email`.

Each section has a group of keys per type: `type_recaptcha` for reCAPTCHA v2 ("I am not a robot"), `type_invisible`
for v2 Invisible and `type_recaptcha_v3` for v3 Invisible. Set the keys of the type, then the type for each form. For
the Admin sign-in with v3:

```bash
bin/magento config:set recaptcha_backend/type_recaptcha_v3/public_key <site-key>
bin/magento config:set recaptcha_backend/type_recaptcha_v3/private_key <secret-key>
bin/magento config:set recaptcha_backend/type_for/user_login recaptcha_v3
bin/magento cache:flush
```

The keys are stored encrypted. Use `recaptcha_frontend` and the storefront form codes in the same way. A form with a
type also protects its API: with `customer_login` set, `POST /V1/integration/customer/token` answered "ReCaptcha
validation failed, please try again". Such requests need a reCAPTCHA token in the `X-ReCaptcha` header, so plan this
before you turn reCAPTCHA on for a headless storefront.

> **Warning**
> In Mage-OS 4.2.0, if your [Content Security Policy](/docs/{{version}}/content-security-policy) blocks inline scripts
> on the storefront, the reCAPTCHA of the Luma newsletter form stays outside the form and **Subscribe** stays disabled.
> The [fix on `main`](https://github.com/mage-os/mageos-security-package/pull/11) is unreleased. If your theme overrides
> `Magento_ReCaptchaNewsletter::recaptcha_newsletter.phtml`, render its script with `$secureRenderer` too. With the
> built-in full page cache, cached pages stay affected by [#763](https://github.com/mage-os/mageos-magento2/issues/763).

In Mage-OS 4.2.0, the three reCAPTCHA type modules (v2 checkbox, v2 invisible and v3) require
`Magento_ReCaptchaWebapiGraphQl`, and without that package every request fails with an "Interface not found" error for
its `ReCaptchaConfigInterface`. On `main`, the types [implement `Magento\ReCaptchaUi\Model\ReCaptchaConfigInterface`
instead](https://github.com/mage-os/mageos-security-package/pull/13), which is unreleased. The GraphQL interface
remains as a deprecated child of it. Type your code and plugins against the `ReCaptchaUi` interface, because the
type configurations implement the GraphQL one only while `Magento_ReCaptchaWebapiGraphQl` is enabled.

Likewise, in Mage-OS 4.2.0 `Magento_ReCaptchaContact` requires `magento/module-contact-graph-ql` and
`Magento_ReCaptchaResendConfirmationEmail` requires `magento/module-customer-graph-ql`, so you can't remove those
GraphQL modules with Composer and keep the two reCAPTCHA modules. On `main`, that requirement
[is dropped](https://github.com/mage-os/mageos-security-package/pull/14), which is unreleased. The GraphQL mutations
stay protected as before. Both `WebapiConfigProvider` classes of these modules now take the name of the GraphQL
resolver they protect from `etc/di.xml` (`contactUsResolverClass` and `resendConfirmationEmailResolverClass`). Code that
creates or extends these classes must pass that argument. Don't override it: any other value, including an empty
string, turns the reCAPTCHA check off for `contactUs` or `resendConfirmationEmail`.

If wrong keys lock you out of the Admin, turn reCAPTCHA off for the Admin forms on the command line:

```bash
bin/magento security:recaptcha:disable-for-user-login
bin/magento security:recaptcha:disable-for-user-forgot-password
bin/magento cache:flush
```

The commands print nothing and clear the type of the form. The storefront widgets were checked with Luma. Hyvä renders
reCAPTCHA with its own templates and reads the same settings; see
[reCAPTCHA in custom forms](https://docs.hyva.io/hyva-themes/view-utilities/recaptcha-in-custom-forms.html).

To use Cloudflare Turnstile instead of Google, there is an optional module without a release yet. It adds Turnstile as
another type in the same two sections. See
[Optional Mage-OS Lab modules](/docs/{{version}}/mage-os-modules#content-optional-mage-os-lab-modules) before you try
it. A Hyvä store needs a second package.

## security.txt

`Magento_Securitytxt` serves a [`security.txt`](https://www.rfc-editor.org/rfc/rfc9116) file that tells researchers
how to report a vulnerability. It is off after installation: `/.well-known/security.txt` returns 404. The settings are
under **Stores > Configuration > Security > Security.txt** (`magento_securitytxt_securitytxt`, default and website
scope):

```bash
bin/magento config:set magento_securitytxt_securitytxt/general/enabled 1
bin/magento config:set magento_securitytxt_securitytxt/contact_information/email security@example.com
bin/magento config:set magento_securitytxt_securitytxt/other_information/policy https://example.com/security-policy
bin/magento config:set magento_securitytxt_securitytxt/other_information/preferred_languages "en, de"
bin/magento cache:flush
```

`https://shop.example.com/.well-known/security.txt` then returns:

```text
Contact: mailto:security@example.com
Policy: https://example.com/security-policy
Preferred-Languages: en, de
```

Set the policy: its default is `https://magento.com/security`. The other fields are `contact_information/phone`,
`contact_information/contact_page`, and `encryption`, `acknowledgements` and `hiring` in `other_information`. A text
in `other_information/signature_text` is served as `/.well-known/security.txt.sig`. The module has no field for the
`Expires` line that RFC 9116 requires.

## Encryption key rotation

Rotate the key if a copy of `app/etc/env.php` may have leaked. `bin/magento encryption:key:change` appends a key
and invalidates existing Admin and customer API tokens. Re-encrypt stored values separately. Follow
[Encryption key management](/docs/{{version}}/encryption-key-management) for backups, deployment and verification.

On the test store, `MageOS_AiBase` added a handler for credentials in `mageos_ai/services/configuration`.
The Admin 2FA configuration in `tfa_user_config`, passkeys included, stayed on the old key. Keep every key in
its original position so those values remain readable.

## API token lifetimes

The Admin and customer tokens from `POST /V1/integration/admin/token` and `POST /V1/integration/customer/token` are
JSON Web Tokens. Their lifetime is set under **Stores > Configuration > Services > Magento Web API > JWT
Authentication**:

| Field | Path | Default |
|-------|------|---------|
| Customer JWT Expires In | `webapi/jwtauth/customer_expiration` | `60` (minutes) |
| Admin User JWT Expires In | `webapi/jwtauth/admin_expiration` | `60` (minutes) |
| Algorithm to sign/encrypt JWTs used for authentication | `webapi/jwtauth/jwt_alg` | `HS256` |

On the test store, both tokens had `exp` 3600 seconds after `iat`. After
`bin/magento config:set webapi/jwtauth/customer_expiration 30`, a new customer token was valid for 1800 seconds.
**Services > OAuth > Access Token Expiration** (`oauth/access_token_lifetime/customer`, 1 hour, and
`oauth/access_token_lifetime/admin`, 4 hours) belongs to the older opaque tokens: setting the customer value to 5 hours
didn't change the JWT.

Token requests are rate-limited per user name under **Services > OAuth > Authentication Locks**: after
`oauth/authentication_lock/max_failures_count` (6) failed requests, the account can't get a token for
`oauth/authentication_lock/timeout` (1800) seconds. On the test store, the seventh request, with the right password,
answered "The account sign-in was incorrect or your account is disabled temporarily. Please wait and try again
later." The failures are stored in `oauth_token_request_log`.

Access tokens of integrations work as bearer tokens only when `oauth/consumer/enable_integration_as_bearer` is on; it
is off by default. [Authentication](/docs/{{version}}/web-api-overview#content-authentication) explains the token
types and how to get them.

## HTTPS

Serve the storefront and the Admin only over HTTPS. Set both base URLs to `https://`, as in
[Set the store URL and locale](/docs/{{version}}/installation-guide#content-set-the-store-url-and-locale). The secure
settings are in **Stores > Configuration > General > Web > Base URLs (Secure)**:

| Field | Path | Default |
|-------|------|---------|
| Secure Base URL | `web/secure/base_url` | your `https://` URL |
| Use Secure URLs on Storefront | `web/secure/use_in_frontend` | `1` |
| Use Secure URLs in Admin | `web/secure/use_in_adminhtml` | `1` |
| Enable HTTP Strict Transport Security (HSTS) | `web/secure/enable_hsts` | empty (off) |
| Upgrade Insecure Requests | `web/secure/enable_upgrade_insecure` | empty (off) |
| Offloader header | `web/secure/offloader_header` | `X-Forwarded-Proto` |

```bash
bin/magento config:set web/secure/enable_hsts 1
bin/magento config:set web/secure/enable_upgrade_insecure 1
bin/magento cache:flush
```

With both on, the responses carry these headers. They are sent only while both "Use Secure URLs" settings are `1`:

```text
strict-transport-security: max-age=31536000
content-security-policy: upgrade-insecure-requests;
```

When a load balancer or Varnish ends TLS and talks to the web server over HTTP, it must send the header named in
`web/secure/offloader_header` with the value `https`. Without it, Mage-OS doesn't recognize the request as secure.
Every response also carries `X-Frame-Options: SAMEORIGIN` and `X-Content-Type-Options: nosniff`. The storefront value
of `X-Frame-Options` is `x-frame-options` in `app/etc/env.php`; the Admin always sends `SAMEORIGIN`.

## Admin URL path

Don't use `admin` as the Admin path. The `bin/magento install` wizard asks for the path and warns if you keep `admin`;
`setup:install` generates a random path when you leave out `--backend-frontname`. Change it later with:

```bash
bin/magento setup:config:set --backend-frontname=shopadmin
bin/magento info:adminuri
```

```text
Admin URI: /shopadmin
```

The new path works at once, and the old one returns 404. The path is the `backend` `frontName` in `app/etc/env.php`.
**Stores > Configuration > Advanced > Admin > Admin Base URL > Use Custom Admin Path** (`admin/url/use_custom_path`
and `admin/url/custom_path`) overrides it from the database. **Use Custom Admin URL** (`admin/url/custom`) is
something else: it moves the Admin to a different base URL, such as a host name that only your network resolves.
Also allow the Admin path only from known IP addresses in your web server configuration.

## Admin sessions

- **Lifetime:** an Admin session ends after **Admin Session Lifetime** (`admin/security/session_lifetime`, 900
  seconds) without a request. The Admin cookie, named `admin`, has the Admin path as its path, this lifetime as
  `Max-Age`, and the flags `Secure`, `HttpOnly` and `SameSite=Lax`.
- **One session per user:** with **Admin Account Sharing** (`admin/security/admin_account_sharing`) at `0`, the
  default, a new sign-in of the same Admin user ends the user's other sessions. On the test store, the first browser
  got the sign-in page after a second sign-in.
- **New session ID at sign-in:** Mage-OS gives the session a new ID when an Admin user signs in, so an ID that an
  attacker planted before the sign-in (session fixation) isn't signed in. In Mage-OS 4.0.0 the user was already in the
  session data when the ID changed, so the old ID stayed signed in as well: a request with the cookie from before the
  sign-in opened the dashboard. Mage-OS 4.1.0 and later store the user only under the new ID
  ([mageos-magento2#426](https://github.com/mage-os/mageos-magento2/pull/426)); with that change, the old cookie got
  the sign-in page. Customer sessions already worked this way: the old ID was signed out.
- **Secret keys in URLs:** **Add Secret Key to URLs** (`admin/security/use_form_key`, on by default) adds a key to every
  Admin URL. A link without a valid key, for example from an email, redirects to the dashboard instead of running the
  action.

## Storefront session cookies

The storefront session cookie is `PHPSESSID`. It gets the `Secure` flag when the secure and unsecure base URLs are the
same and the request uses HTTPS, and always `SameSite=Lax`. The other flags are in
**Stores > Configuration > General > Web > Default Cookie Settings**:

| Field | Path | Default |
|-------|------|---------|
| Cookie Lifetime | `web/cookie/cookie_lifetime` | `3600` (seconds) |
| Cookie Path | `web/cookie/cookie_path` | empty: the base path |
| Cookie Domain | `web/cookie/cookie_domain` | empty: the host of the request |
| Use HTTP Only | `web/cookie/cookie_httponly` | `1` |
| Cookie Restriction Mode | `web/cookie/cookie_restriction` | `0` |

On the test store, the session cookie came as
`PHPSESSID=…; Max-Age=3600; path=/; domain=app.mageos-docs2.test; secure; HttpOnly; SameSite=Lax`.
**Session Validation Settings** (`web/session/use_remote_addr`, `use_http_via`, `use_http_x_forwarded_for` and
`use_http_user_agent`) end a session when that value of the request changes. They are all off by default.

## File uploads

`general/file/protected_extensions` lists the file extensions that the uploader of `Magento_MediaStorage` never
accepts: `php`, `php3`, `php4`, `php5`, `php7`, `php8`, `phtml`, `phar`, `pht`, `phpt`, `htaccess`, `jsp`, `pl`, `py`,
`asp`, `aspx`, `sh`, `cgi`, `htm`, `html`, `shtml`, `shtm`, `xhtml`, `xht`, `hta`, `htc`, `mht`, `mhtml`, `svg`, `svgz`
and `xml`. The list has no field in the Admin; it is set in the `config.xml` of `Magento_Store`.

Create the uploader with `Magento\MediaStorage\Model\File\UploaderFactory` and pass the extensions you expect to
`setAllowedExtensions()`. A test with the uploader gave these results:

| File | Allowed extensions | Result |
|------|--------------------|--------|
| `shell.php` | `php`, `jpg` | Rejected: "Disallowed file type." |
| `notes.txt` with PHP code | `txt` | Accepted |
| `image.jpg` with PHP code | `jpg` | Accepted |
| `image.jpg` with PHP code, image check added | `jpg` | Rejected: "Disallowed file type." |

The extension check looks only at the file name. For images, also check the content, as the core image uploads do:

```php
$uploader->addValidateCallback('image', $this->imageAdapterFactory->create(), 'validateUploadFile');
```

Here, `$this->imageAdapterFactory` is an instance of `Magento\Framework\Image\AdapterFactory`. Store files that
shouldn't be public outside `pub/`, and never build a path for `include` or `require` from user input.

## File ownership and the document root

[Set file ownership and permissions](/docs/{{version}}/installation-guide#content-set-file-ownership-and-permissions)
and [Server setup](/docs/{{version}}/server-setup-and-configuration#content-file-ownership-and-permissions) give the
owner, the modes and the commands. For security, three points matter:

- Point the document root to `pub/`. Then `app/etc/env.php`, `var/` and `vendor/` can't be requested.
- Remove the access of other users to `app/etc/env.php`, which holds the database password and the encryption key:
  `chmod o-rwx app/etc/env.php` changed its mode from `-rw-r--r--` to `-rw-r-----` on the test store.
- Start from the web server configuration in `nginx.conf.sample` or `.htaccess`. `nginx.conf.sample` denies
  `/media/customer/`, `/media/customer_address/`, `/media/downloadable/`, `/media/import/` and
  `/media/custom_options/`, and passes PHP files to PHP only for the entry points it lists, such as `index.php`,
  `get.php` and `static.php`.

Check from outside that `env.php` can't be downloaded:

```bash
curl -s -o /dev/null -w '%{http_code}\n' https://shop.example.com/app/etc/env.php
```

The answer must be `404`; the test store answered `404`.

## Content Security Policy

`Magento_Csp` sends a Content Security Policy header with every storefront and Admin response, so the browser knows
which scripts, styles and connections a page may use. After installation, the policy is in report-only mode, except
on the payment pages. Subresource Integrity checks the scripts of the payment pages after a static content deployment.
[Content Security Policy](/docs/{{version}}/content-security-policy) explains the policy, how to switch to restrict
mode and how to allow a host.

## Rules for module code

[Best practices for secure development](/docs/{{version}}/best-practices-for-secure-development) is the checklist for
the code you write: POST requests with a form key, escaping, `ADMIN_RESOURCE` and `webapi.xml` resources, bound SQL
values, request input, CSP-compatible scripts, encrypted settings and logging without personal data.

## Security updates and reporting

Mage-OS fixes only its latest release, and its releases include the security patches of Magento Open Source, so
update promptly. See [Versions and updates](/docs/{{version}}/versions-and-updates). To report a vulnerability, see
[Reporting security issues](/docs/{{version}}/reporting-security-issues).

## Frequently asked questions

### How do I rotate the encryption key in Mage-OS?

Run `bin/magento encryption:key:change` and then `bin/magento encryption:data:re-encrypt`. The first command adds a new
key to `app/etc/env.php`, the second encrypts the stored settings and payment data again with it. API tokens issued
before the change stop working, and the 2FA setup of the Admin users stays encrypted with the old key.

### Can I remove the old encryption key from env.php after the rotation?

No. Encrypted values refer to their key by its position in the list. With the first key removed, the new key moves to
position 0, and values that were re-encrypted with it can't be decrypted any more.

### Why does /V1/integration/admin/token return "Please use the 2fa provider-specific endpoints to obtain a token"?

Two-factor authentication is on. Request the Admin token from the endpoint of the user's provider instead, for example
`POST /V1/tfa/provider/google/authenticate` with `username`, `password` and the current `otp` from the authenticator
app.

### How long are Admin and customer API tokens valid?

60 minutes. They are JSON Web Tokens, and their lifetime is `webapi/jwtauth/admin_expiration` and
`webapi/jwtauth/customer_expiration` in minutes. The OAuth settings `oauth/access_token_lifetime/*` don't change it.

### How do I unlock an Admin user after too many failed sign-ins?

Run `bin/magento admin:user:unlock <username>`. The lock otherwise ends after **Lockout Time (minutes)**, 30 minutes by
default.
