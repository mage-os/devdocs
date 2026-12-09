---
description: The security features built into Mage-OS, such as admin 2FA, passkeys and Argon2id hashing, and how to use them safely in your own code.
keywords: Mage-OS security, admin 2FA, passkeys, password hashing, Argon2id, escaper, XSS, SQL injection, file upload, admin path, session cookie
---

# Security features

[TOC]

Mage-OS ships with security features for the admin, for stored passwords, and for the code you write. This page shows
how to configure and use them, and which common advice doesn't apply.

## Secure Configuration

### File Permissions

Don't reset permissions with blanket commands such as `find . -type f -exec chmod 644 {} \;`. They remove the execute
bit from `bin/magento` and make `app/etc/env.php`, which holds the database password and the encryption key, readable
for every user on the server. Give the web server write access only to the directories Mage-OS writes to, such as
`var/`, `generated/`, `pub/static/` and `pub/media/`, and keep `app/etc/env.php` readable only for the users that run
Mage-OS.

### Admin Path

Don't use `admin` as the admin path. `setup:install` generates a random path such as `admin_x1y2z3a` when you leave out
`--backend-frontname`, but the interactive `bin/magento install` suggests `admin`. The path is the `backend` `frontName`
in `app/etc/env.php`:

```php
'backend' => [
    'frontName' => 'your_custom_admin_path'
],
```

Set it with `bin/magento setup:config:set --backend-frontname=your_custom_admin_path`, or with the same option during
`setup:install`. The new path works at once, and the old one returns 404. **Stores > Configuration > Advanced > Admin >
Admin Base URL > Use Custom Admin Path** (`admin/url/use_custom_path` and `admin/url/custom_path`) overrides the value in
`env.php`. **Use Custom Admin URL** (`admin/url/custom`) is something else: it moves the admin to a different base URL.

Use strong, unique passwords for admin accounts, and restrict access to the admin path to known IP addresses in your web
server configuration.

### Two-Factor Authentication

Two-factor authentication (2FA) is mandatory for admin users. `Magento_TwoFactorAuth` is enabled by default. Choose the
providers admin users must use under **Stores > Configuration > Security > 2FA > Providers to use**
(`twofactorauth/general/force_providers`): Google Authenticator, Duo Security, Authy, U2F security keys, or Passkey,
which Mage-OS 4 adds with the `MageOS_PasskeyAuth` module. The module also adds passkey sign-in for customers, which is
off by default (**Stores > Configuration > Customers > Customer Configuration > Passkey Authentication**,
`customer/passkey/enabled`). As long as no provider is selected, the first admin who signs in gets an email with a link
to choose them. Each admin user then sets up a provider at their first login. Don't disable 2FA on an installation that can be reached from the
internet.

> **Warning**
> In Mage-OS 4.0.0 and 4.1.0, set the providers in the admin or with `bin/magento config:set
> twofactorauth/general/force_providers google`, without `--lock-env`
> ([mageos-magento2#441](https://github.com/mage-os/mageos-magento2/issues/441)). With `--lock-env`, the value is saved
> as an array in `app/etc/env.php`, and every `bin/magento` command and the admin then fail with a type error. Remove
> the entry from `env.php` and clear the cache storage directly, because `bin/magento cache:flush` fails too.

## Secure Coding Practices

### Input Validation

Escaping is not validation. Check input on the server before you use it: cast IDs with `(int)`, compare values against
a list of allowed values, and reject everything else.

### Cross-Site Scripting (XSS) Prevention

Escape every value when you output it, with the method for its context: `escapeHtml()`, `escapeHtmlAttr()`,
`escapeUrl()`, `escapeJs()`, or `escapeCss()`. In templates, use the `$escaper` variable
(`Magento\Framework\Escaper`). The `escapeHtml()` method on blocks is deprecated.

```php
<a href="<?= $escaper->escapeUrl($block->getUrl('vendor_module/item/view')) ?>">
    <?= $escaper->escapeHtml($block->getTitle()) ?>
</a>
```

### SQL Injection Prevention

Use repositories where they exist. When you write a query, bind values with placeholders instead of concatenating them
into the SQL:

```php
$connection = $this->resourceConnection->getConnection();
$query = $connection->select()->from('table')->where('column = ?', $value);
```

### Password Hashing

Mage-OS hashes customer and admin passwords with Argon2id and a random salt; it doesn't use bcrypt. The stored value has
the form `<hash>:<salt>:3_32_2_67108864`: version 3 (Argon2id), the hash length, and the operations and memory limits.

If your module stores a secret that it checks later, use the same API and pass `true` as the second argument of
`getHash()`. Without it, `getHash()` returns an unsalted HMAC-SHA256 hash, keyed with the encryption key, which isn't
safe for passwords.

```php
$hash = $this->encryptor->getHash($password, true);
if ($this->encryptor->isValidHash($password, $hash)) {
    // Password is valid
}
```

Here, `$this->encryptor` is an instance of `Magento\Framework\Encryption\EncryptorInterface`.

## Secure File Handling

### File Uploads

Restrict uploads to the file types you expect. Create the uploader with `Magento\MediaStorage\Model\File\UploaderFactory`
and pass the allowed extensions to `setAllowedExtensions()`. This uploader also rejects the extensions listed in
`general/file/protected_extensions`, such as `php` and `htaccess`, even when you allow them. The check looks only at the
file name: a PHP file named `image.jpg` passes. For images, also check the content, as the core image uploads do:

```php
$uploader->addValidateCallback('image', $this->imageAdapterFactory->create(), 'validateUploadFile');
```

Here, `$this->imageAdapterFactory` is an instance of `Magento\Framework\Image\AdapterFactory`. Store files that shouldn't
be public outside `pub/`.

### File Inclusion

Never build a path for `include` or `require` from user input. Escaping functions such as `escapeHtml()` don't remove
`../`, so they don't prevent directory traversal. Map the input to a fixed list of known files and include only those.

### File Download

When providing file downloads to users, ensure that sensitive files are not accessible to unauthorized users. Implement
proper authentication and authorization checks before allowing file downloads.

## User Authentication and Authorization

### Password Policies

For admin users, **Stores > Configuration > Advanced > Admin > Security** sets the number of failed logins that locks
an account, the password lifetime, and whether a password change is forced. For customers, **Stores > Configuration >
Customers > Customer Configuration > Password Options** sets the minimum password length and the number of required
character classes.

Mage-OS 4 also enables `Aligent_Pci4Compatibility` for PCI DSS 4.0. When an admin user is saved, it requires a password
of at least 12 characters with letters and digits; `bin/magento admin:user:create` doesn't check this. In the admin,
**Admin Session Lifetime** accepts at most 900 seconds, **Maximum Login Failures to Lockout Account** at most 10, and
**Lockout Time** at least 30 minutes. A daily cron job deactivates admin accounts that haven't signed in for 90 days.

### Role-Based Access Control

Assign admin users to roles under **System > Permissions > User Roles**, and give each role only the resources it
needs. Protect your own admin controllers with an `ADMIN_RESOURCE` constant that names an ACL resource from your
module's `etc/acl.xml`.

### Secure Session Management

There is no `cookie_secure` setting. The session cookie gets the `Secure` flag automatically when the secure and
unsecure base URLs are the same HTTPS URL and the request uses HTTPS. The `HttpOnly` flag is set by
**Stores > Configuration > General > Web > Default Cookie Settings > Use HTTP Only** (`web/cookie/cookie_httponly`,
enabled by default), and the session cookie is sent with `SameSite=Lax`. The admin session cookie gets the same flags.
Set the admin timeout with **Stores > Configuration > Advanced > Admin > Security > Admin Session Lifetime (seconds)**
(`admin/security/session_lifetime`).

## Secure Communication

### HTTPS Configuration

Serve the whole store over HTTPS: use `https://` for both the secure and unsecure base URLs, obtain and install a valid
TLS certificate, and configure your web server accordingly.

### Secure APIs

When developing custom APIs, ensure that they are properly secured. Use OAuth or token-based authentication to protect
API endpoints and validate user access. Implement rate limiting and consider using API gateways for additional security.

### Secure Payment Gateways

When integrating payment gateways, choose trusted providers that adhere to PCI DSS (Payment Card Industry Data Security
Standard) compliance. Implement secure payment methods, such as tokenization, to prevent storing sensitive payment
information in your database.

## Security Updates and Reporting

Only the latest Mage-OS release is supported, and Mage-OS security releases follow Adobe's security patches, so update
promptly. To report a vulnerability, see [Reporting security issues](/docs/{{version}}/reporting-security-issues).
