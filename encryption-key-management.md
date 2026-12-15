---
description: Rotate the Mage-OS encryption key, re-encrypt stored values, deploy the key list across nodes and verify that integrations still work.
keywords: Mage-OS, encryption key, crypt/key, env.php, encryption:key:change, encryption:data:re-encrypt, key rotation, EncryptorInterface, JWT
---

# Encryption key management

[TOC]

Mage-OS generates a key at installation and stores it in `app/etc/env.php` under `crypt/key`. It protects
values the store needs to read again, such as a carrier's API credentials. Customer and Admin passwords are
hashed separately. Changing the key doesn't reset those passwords.

On Mage-OS 4.2.0 there is no **Manage Encryption Key** page in the Admin. Use `bin/magento` as the file
system owner. Changing the key and re-encrypting existing data are two separate operations.

## How rolling keys work

`crypt/key` is a single string. After a rotation it contains several keys separated by line breaks. The
[encryptor](https://github.com/mage-os/mageos-magento2/blob/4.1.0/lib/internal/Magento/Framework/Encryption/Encryptor.php)
uses the last one for writes. For reads it looks up the key by its position, starting at zero.

| Step | Existing setting | Newly saved setting |
|---|---|---|
| Install with one key | `0:3:…` | `0:3:…` |
| Append a second key | `0:3:…` | `1:3:…` |
| Re-encrypt both settings | `1:3:…` | `1:3:…` |

```text diagram=key-rotation
After appending key 1              After re-encryption
Existing setting  0:3:… → key 0    Existing setting  1:3:… → key 1
New setting       1:3:… → key 1    New setting       1:3:… → key 1
Key positions     [0] [1]          Key positions     [0] [1]
```

The first number is the key position. The second identifies the cipher. Both settings remain readable
immediately after the rotation because both keys are present.

> **Warning**
> Never replace the first key with the new one, remove an entry or reorder the list. Even a value already
> re-encrypted with key 1 can become unreadable if key 1 moves to position 0. On Mage-OS 4.1.0 a missing
> key returned an empty string. `setup:config:set --key` replaces the key and can cause the same data loss.

## Prepare a rotation

1. Rehearse on an isolated copy. Back up the database and its matching key list. Protect them separately
   and test the restore. Keep the keys out of Git, logs, command arguments and support tickets.
2. Identify every process that reads or writes encrypted data. Include cron, queue consumers, import jobs
   and any servers outside the web pool. Check which process manages `env.php` on each node.
3. List the registered re-encryptors and compare the list with the encrypted fields your extensions store.

```bash
bin/magento encryption:data:list-re-encryptors
```

On a Mage-OS 4.1.0 installation the list included the following two handlers.

| Name | What it rewrites |
|---|---|
| `core_config_data` | The entire `value` of rows beginning with two numbers separated and followed by colons, such as `0:3:…` |
| `sales_order_payment` | The `cc_number_enc` column |

The
[configuration handler](https://github.com/mage-os/mageos-magento2/blob/4.1.0/app/code/Magento/Config/Model/Data/ReEncryptorList/CoreConfigDataReEncryptor/Handler.php)
matches the stored text. It doesn't consult `system.xml` or descend into JSON. In a test, it rewrote a
single encrypted value and left a copy inside a JSON array untouched. Check custom tables, 2FA settings
and serialized credentials separately. An extension can register its own
[re-encryptor](https://developer.adobe.com/commerce/php/development/security/data-encryption/).

## Change the key in env.php

Take the store out of service and pause background writers. Maintenance mode alone doesn't stop a running
consumer. On **one** node with a writable `app/etc/env.php`, run the following command once.

```bash
bin/magento encryption:key:change
```

```text
Encryption key has been updated successfully.
```

The command generates a random key, appends it to `crypt/key`, writes `env.php` and cleans the cache.
It leaves database rows alone. If a deployment system generates `env.php`, run the command on a protected
writable copy with the current key list. Update the secret that supplies `crypt/key` in the deployment
system, preserving all line breaks and the order. A later deployment must keep the new list.

Distribute the **same list** to every node, preserving each node's other settings. Running the command
independently on two servers gives different keys the same position. Restart long-running processes with
the new configuration before allowing them to handle work.

## Re-encrypt and verify

Run the handlers by name. With no names the command runs all registered handlers.

```bash
bin/magento encryption:data:re-encrypt core_config_data sales_order_payment
```

```text
Executing 'core_config_data' re-encryptor...
Done successfully in 0:00:00.
Executing 'sales_order_payment' re-encryptor...
Done successfully in 0:00:00.
```

- Check the result of **each** handler. On Mage-OS 4.1.0 an unknown name printed `could not be found!`
  and still returned exit code 0. Investigate errors before retrying or reopening the store.
- Test reading an existing setting and saving a new one across nodes. Verify a carrier or payment provider
  with a sandbox request. Check Admin sign-in and 2FA. Keep plaintext and ciphertext out of the logs.
- Request fresh Admin and customer API tokens. The default JWT implementation uses the newest key, so tokens
  issued before the rotation fail with HTTP 401.
- Resume workers and traffic after the checks pass. Back up the new key list. To roll back, restore a
  consistent database and key list together. Restoring only the old file loses access to new writes.

If a key was exposed, also revoke and replace the credentials it could decrypt. Re-encrypting today's
database can't protect a copy someone already obtained.

## Related pages

- [Store secrets encrypted](/docs/{{version}}/best-practices-for-secure-development#content-store-secrets-encrypted)
- [Basic configuration](/docs/{{version}}/basic-configuration#content-encryption-key)
- [Security features](/docs/{{version}}/security-features#content-api-token-lifetimes)
- [Reporting security issues](/docs/{{version}}/reporting-security-issues)
