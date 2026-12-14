---
description: How Mage-OS identifies web API callers and checks their ACL, and how to accept tokens from an external identity provider for an integration.
keywords: Mage-OS, authorization provider, authentication, UserContextInterface, CompositeUserContext, TokenUserContext, UserTokenReaderInterface, CompositeTokenReader, AuthorizationInterface, WebapiRoleLocator, ACL, integration, JWT, RS256, identity provider, GraphQL, webapi.xml
---

# Add a custom authorization provider

[TOC]

Every web API request answers two questions in Mage-OS. Authentication finds out who is calling: an admin user, an
integration, a customer or a guest. Authorization decides whether that caller may use the route or resource, from the
access control list (ACL). The two are separate, so a module can add a new way to authenticate, such as access tokens
from an identity provider, and map the caller to a type that Mage-OS already knows. The ACL then works unchanged.

This page explains how REST, SOAP and GraphQL identify the caller and check the ACL in Mage-OS 4.2, and where a module
plugs in. It then builds `Vendor_IdpToken`, which accepts RS256-signed access tokens of an external identity provider
for integrations, and restricts them by scope with a plugin on the web API authorization. For the built-in tokens and
how to get them, see [Authentication](/docs/{{version}}/web-api-overview#content-authentication). For declaring ACL
resources, see [acl.xml](/docs/{{version}}/acl_xml).

Every sample on this page was run on Mage-OS 4.0.0 in developer mode; Mage-OS 4.1.0 and 4.2.0 don't change the code
involved. `Magento_TwoFactorAuth` was disabled on the test store, so `POST /V1/integration/admin/token` returned admin
tokens directly; with two-factor authentication, see
[Admin tokens through the web API](/docs/{{version}}/add-a-two-factor-authentication-provider#content-admin-tokens-through-the-web-api).
The web APIs don't depend on the storefront theme, so Luma and Hyvä behave the same.

## Authentication: who is calling

### User types

Code that needs to know the caller asks for `Magento\Authorization\Model\UserContextInterface`. It has two methods,
`getUserId()` and `getUserType()`, and four types:

| Constant | Value | Caller | `getUserId()` returns |
|----------|-------|--------|-----------------------|
| `USER_TYPE_INTEGRATION` | 1 | An integration from **System > Extensions > Integrations** | `integration.integration_id` |
| `USER_TYPE_ADMIN` | 2 | An admin user | `admin_user.user_id` |
| `USER_TYPE_CUSTOMER` | 3 | A customer | `customer_entity.entity_id` |
| `USER_TYPE_GUEST` | 4 | Anyone else | `0` |

The web API role locator reads both values to find the caller's ACL role, the `%customer_id%` parameter of
[webapi.xml](/docs/{{version}}/webapi_xml) routes is filled only for customers, and GraphQL copies both into the
resolver context. A provider that maps its callers to one of these types gets all of that for free.

### The composite user context

`Magento_Authorization` sets `Magento\Authorization\Model\CompositeUserContext` as the preference for
`UserContextInterface`. The composite has a list of user contexts in its `userContexts` argument. Each item has a
`type`, the context object, and a `sortOrder`; items without either are dropped. The composite asks the contexts in
ascending sort order, and the first one whose `getUserType()` returns a type and whose `getUserId()` doesn't return
`null` identifies the caller for the rest of the request.

Modules add contexts per area in `etc/<area>/di.xml`, so REST, SOAP and GraphQL use the same composite class with
different lists. On the test store, `bin/magento dev:di:info 'Magento\Authorization\Model\CompositeUserContext' <area>`
listed these:

| Area | Sort order | Context | Declared in | Identifies |
|------|-----------|---------|-------------|------------|
| `webapi_rest` | 10 | `Magento\Webapi\Model\Authorization\TokenUserContext` | `Magento_Webapi` | The owner of a bearer token, see [Bearer tokens](#content-bearer-tokens) |
| `webapi_rest` | 20 | `Magento\Customer\Model\Authorization\CustomerSessionUserContext` | `Magento_Customer` | The customer of the storefront session. A plugin of `Magento_Webapi` returns the ID only for requests with `X-Requested-With: XMLHttpRequest` |
| `webapi_rest` | 30 | `Magento\User\Model\Authorization\AdminSessionUserContext` | `Magento_User` | The admin user of the Admin session |
| `webapi_rest` | 40 | `Magento\Webapi\Model\Authorization\OauthUserContext` | `Magento_Webapi` | An active integration that signs the request with OAuth 1.0a |
| `webapi_rest` | 100 | `Magento\Webapi\Model\Authorization\GuestUserContext` | `Magento_Webapi` | Every request, as a guest with ID 0 |
| `webapi_soap` | 5 | `OauthUserContext` | `Magento_Webapi` | As in REST |
| `webapi_soap` | 10 | `TokenUserContext` | `Magento_Webapi` | As in REST |
| `webapi_soap` | 15 | `Magento\Webapi\Model\Authorization\SoapUserContext` | `Magento_Webapi` | An integration whose access token is sent as a bearer token, if that is allowed |
| `webapi_soap` | 100 | `GuestUserContext` | `Magento_Webapi` | Every request |
| `graphql` | 10 | `TokenUserContext` | `Magento_GraphQl` | As in REST |
| `graphql` | 20 | `CustomerSessionUserContext` | `Magento_Customer` | The customer of the session cookie. `graphql/session/disable` turns sessions off |
| `graphql` | 100 | `GuestUserContext` | `Magento_GraphQl` | Every request |
| `adminhtml` | 30 | `AdminSessionUserContext` | `Magento_Ui` | The signed-in admin user |
| `frontend` | 10 | `CustomerSessionUserContext` | `Magento_Customer` | The signed-in customer |

The guest context always answers, so every web API request has a caller. Because the token context comes first in REST
and GraphQL, a valid bearer token wins over a session cookie. A context that can't identify the caller returns
`null`, and the composite asks the next one: a REST request with an unusable bearer token ends as a guest request.
`OauthUserContext` is stricter. Once the `Authorization` header starts with `OAuth`, it validates the signature and
throws an exception for a bad one. On the test store, an OAuth header with an unknown consumer key answered HTTP 401
with `A consumer having the specified key does not exist` on `GET /V1/products`.

### Bearer tokens

`TokenUserContext` reads the `Authorization` header. It needs exactly two parts separated by a space, the first being
`Bearer` in any case. It passes the second part to two composites of `Magento_Integration`:

- `Magento\Integration\Api\UserTokenReaderInterface` (class `Magento\Integration\Model\CompositeTokenReader`) turns the
  string into a `Magento\Integration\Api\Data\UserToken`: a user context with ID and type, plus a
  `UserTokenDataInterface` with the issue and expiry times. Its `readers` argument holds
  `Magento\Integration\Model\OpaqueToken\Reader` under the key `5` and `Magento\JwtUserToken\Model\Reader` under `10`.
  The composite tries them in the order of the array, which is the order in which the modules' `di.xml` files were
  merged, not the order of the keys. The first reader that doesn't throw a
  `Magento\Integration\Api\Exception\UserTokenException` wins.
- `Magento\Integration\Api\UserTokenValidatorInterface` (class `Magento\Integration\Model\CompositeUserTokenValidator`)
  then runs every validator in its `validators` argument. `expiration` rejects expired tokens except those of
  integrations, and `jwt_revoked` rejects tokens issued before the tokens of their user were revoked.

| Reader | Accepts | User types |
|--------|---------|------------|
| `OpaqueToken\Reader` | A row in `oauth_token` that isn't revoked. Integration access tokens only if **Allow OAuth Access Tokens to be used as standalone Bearer tokens** (`oauth/consumer/enable_integration_as_bearer`) is on | Admin, customer, integration |
| `JwtUserToken\Model\Reader` | A JWT signed with the store's keys, with the claims `uid`, `utypid`, `iat` and `exp`. This is what `/V1/integration/admin/token` and `/V1/integration/customer/token` return | Admin, customer |

If no reader accepts the token, or a validator rejects it, `TokenUserContext` returns `null` and the request goes on to
the next context. In REST and SOAP that makes it a guest request. GraphQL is stricter: `Magento_CustomerGraphQl`
registers `Magento\CustomerGraphQl\Controller\HttpRequestValidator\AuthorizationRequestValidator`, which reads and
validates every bearer token before the query runs. If that fails, it answers HTTP 401 with the message of the
exception, such as `Composite reader could not read a token`, even for public queries.

### Where a module plugs in

A module adds an authentication method in one of two places:

- **A token reader**, for credentials sent as `Authorization: Bearer <token>`. Add your reader to the `readers` argument
  of `Magento\Integration\Model\CompositeTokenReader` in the global `etc/di.xml`. `TokenUserContext` then identifies
  your callers in REST, SOAP and GraphQL, and the GraphQL request validator accepts your tokens. Throw
  `UserTokenException` for every token that isn't yours or isn't valid, so that the next reader gets its turn. The
  example on this page uses this extension point.
- **A user context**, for credentials in another header, such as a request signature or a client certificate that a
  proxy forwards. Add an item with `type` and `sortOrder` to the `userContexts` argument of
  `Magento\Authorization\Model\CompositeUserContext` in `etc/webapi_rest/di.xml`, `etc/webapi_soap/di.xml` and
  `etc/graphql/di.xml`, below 100 so that it runs before the guest context. Return `null` from `getUserId()` when your
  header is missing, and throw an exception for a bad credential, as `OauthUserContext` does; returning `null` would
  make the request a guest request. Don't use a user context for a new kind of bearer token: GraphQL's request
  validator only asks the token readers and answers HTTP 401 for any bearer token they don't accept.

Either way, map your callers to one of the four user types. The Admin manages ACL roles only for admin users and
integrations, and `self`, `%customer_id%` and the customer checks of GraphQL only know customers.

## Authorization: what the caller may do

### AuthorizationInterface, policy and role locator

All ACL checks go through `Magento\Framework\AuthorizationInterface::isAllowed($resource)`. `app/etc/di.xml` sets
`Magento\Framework\Authorization` as its preference, which asks two collaborators:

- `Magento\Framework\Authorization\RoleLocatorInterface::getAclRoleId()` returns the caller's ACL role. The preference
  depends on the area: `Magento\Backend\Model\Authorization\RoleLocator` in `adminhtml` (the role of the admin user in
  the Admin session), and `Magento\Webapi\Model\WebapiRoleLocator` in `webapi_rest`, `webapi_soap` and `graphql`.
- `Magento\Framework\Authorization\PolicyInterface::isAllowed($roleId, $resourceId)`, which is
  `Magento\Framework\Authorization\Policy\Acl` in every area (set by `Magento_Backend`). It returns `false` when there
  is no role. For a resource that the ACL doesn't know, it checks whether the role may access everything.

The ACL is built by `Magento\Framework\Acl\Builder` from the resources of all `acl.xml` files and the roles and rules
in `authorization_role` and `authorization_rule`.

### Roles of admin users and integrations

`WebapiRoleLocator` asks the composite user context for the caller and loads the row of `authorization_role` with that
`user_id` and `user_type`:

- An admin user has a row with `role_type` `U` and `user_type` 2, whose `parent_id` is the user role assigned under
  **System > Permissions > All Users**. The rules come from that parent role.
- An integration has a row with `role_type` `U`, `user_type` 1 and `role_name` `1<integration ID>`, and its own rules.
  `Magento\Integration\Model\Plugin\Integration` creates and updates them when the integration is saved, from the
  resources on its **API** tab. Activating the integration isn't needed for that; it only creates the OAuth
  credentials.
- Customers and guests have no row, so the policy denies them every ACL resource.

On the test store, saving the integration "ERP connector" with **Catalog > Inventory > Products** created the role
`11` with `user_type` 1 and rules for `Magento_Catalog::products`, its two children and its parents up to
`Magento_Backend::admin`.

### Web API routes

REST and SOAP check the `<resources>` of the route before they call the service:
`Magento\Webapi\Controller\Rest\RequestValidator` for REST and `Magento\Webapi\Controller\Soap\Request\Handler` for
SOAP call `Magento\Framework\Webapi\Authorization::isAllowed()` with the list of resources. It returns `true` only if
`AuthorizationInterface::isAllowed()` allows every resource in the list. Otherwise the request fails with HTTP 401 and
`The consumer isn't authorized to access %resources.`

Two resource IDs aren't in the ACL. `Magento_Webapi` and `Magento_Customer` handle them with plugins on
`Magento\Framework\Authorization`, declared in `etc/webapi_rest/di.xml` and `etc/webapi_soap/di.xml`:

- `anonymous`: `Magento\Webapi\Model\Plugin\GuestAuthorization` returns `true` without asking the role locator.
- `self`: `Magento\Customer\Model\Plugin\CustomerAuthorization` asks `Magento\Customer\Model\Customer\Authorization`,
  which allows it for a customer caller who belongs to the website of the current store.

The schema of `/rest/<store>/schema` and the WSDL list only the routes that `Magento\Framework\Webapi\Authorization`
allows for the caller. How to declare routes and resources is explained in
[webapi.xml](/docs/{{version}}/webapi_xml) and [Create a web API endpoint](/docs/{{version}}/create-a-web-api-endpoint).

### GraphQL resolvers

GraphQL has no route-level ACL check, and the `anonymous` and `self` plugins aren't declared in the `graphql` area. Each
resolver decides on its own, with what the context passed to `resolve()` offers:

- `$context->getUserId()` and `$context->getUserType()`, filled from the composite user context by
  `Magento\CustomerGraphQl\Model\Context\AddUserInfoToContext`.
- `$context->getExtensionAttributes()->getIsCustomer()`, `true` for a customer caller (with accounts shared per
  website, only on that website). Customer resolvers check it and throw
  `Magento\Framework\GraphQl\Exception\GraphQlAuthorizationException` with `The current customer isn't authorized.`
  otherwise.
- `AuthorizationInterface::isAllowed()`, which uses `WebapiRoleLocator` in the `graphql` area, so admin tokens and
  integrations get their ACL. Among the core GraphQL modules, only the `generateCustomerTokenAsAdmin` mutation of
  `Magento_LoginAsCustomerGraphQl` uses it.

`Magento\GraphQl\Controller\GraphQl` answers HTTP 401 for errors of the category `graphql-authentication` and HTTP 403
for `graphql-authorization`.

### Admin controllers

Admin controllers extend `Magento\Backend\App\AbstractAction`, whose `dispatch()` calls `_isAllowed()`, which returns
`$this->_authorization->isAllowed(static::ADMIN_RESOURCE)`. The constant defaults to `Magento_Backend::admin`; set it
to your resource, as shown in [acl.xml](/docs/{{version}}/acl_xml#content-check-a-resource). In the `adminhtml` area,
the role locator takes the role from the admin user of the Admin session, so web API tokens play no part there.

## Accept tokens from an external identity provider

Mage-OS doesn't accept OAuth 2.0 access tokens from an identity provider such as Keycloak or Microsoft Entra ID. A
company that already issues tokens to its systems with the client credentials grant would otherwise give each system
an integration token of Mage-OS too. `Vendor_IdpToken` accepts the provider's tokens instead:

- A token is a JWT signed with RS256. The module checks the signature against the provider's public key, and the
  claims `iss` (issuer), `aud` (audience), `exp` (expiry), `nbf` (not before, optional) and `iat` (issue time), with 60
  seconds of leeway for clock differences.
- The claim `client_id` names the client, as in the JWT access token profile (RFC 9068). A map in `app/etc/env.php`
  assigns each client to an integration by name. The caller becomes that integration, so the resources on the
  integration's **API** tab apply.
- The settings live in `app/etc/env.php`, not in the Admin: whoever can change the trusted key can sign tokens for
  every mapped integration. The module stores no secret. The public key isn't one, and the signature check runs in
  OpenSSL through the JWT framework of Mage-OS (`Magento\Framework\Jwt`), so the module compares no secret values
  itself.
- A token that fails any check is treated like any other unusable bearer token: REST and SOAP continue as a guest,
  which only `anonymous` routes allow, and GraphQL answers HTTP 401.

The module also adds a GraphQL query that is protected by the ACL, so that the integration's resources can be tested
in GraphQL too, and in [Change the authorization decision](#content-change-the-authorization-decision) a plugin that
limits tokens without the scope `write` to reading.

### Module files

```text
app/code/Vendor/IdpToken/
├── Model/
│   ├── Config.php
│   ├── Resolver/
│   │   └── ProductCost.php
│   ├── TokenData.php
│   └── TokenReader.php
├── Plugin/
│   └── RequireWriteScope.php
├── etc/
│   ├── di.xml
│   ├── module.xml
│   ├── schema.graphqls
│   └── webapi_rest/
│       └── di.xml
└── registration.php
```

`Plugin/RequireWriteScope.php` and `etc/webapi_rest/di.xml` belong to
[Restrict tokens by scope](#content-restrict-tokens-by-scope); the module works without them.

### Register the module

`registration.php`:

```php
<?php

declare(strict_types=1);

use Magento\Framework\Component\ComponentRegistrar;

ComponentRegistrar::register(ComponentRegistrar::MODULE, 'Vendor_IdpToken', __DIR__);
```

`etc/module.xml`. The sequence makes sure that `Magento_Integration` and `Magento_JwtUserToken` add their readers
before this module adds its own:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:Module/etc/module.xsd">
    <module name="Vendor_IdpToken">
        <sequence>
            <module name="Magento_Integration"/>
            <module name="Magento_JwtUserToken"/>
            <module name="Magento_Webapi"/>
            <module name="Magento_GraphQl"/>
        </sequence>
    </module>
</config>
```

### Settings in env.php

Add the settings to `app/etc/env.php`. `issuer` and `audience` must match the `iss` and `aud` claims that the provider
writes into its tokens; the provider's documentation or a decoded token shows them. `public_key` is the provider's
signing key in PEM format (shortened here), and `clients` maps each client ID to the name of an integration:

```php
    'vendor_idp_token' => [
        'issuer' => 'https://idp.example.com/realms/shop',
        'audience' => 'mage-os-api',
        'public_key' => '-----BEGIN PUBLIC KEY-----
MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEAuLcB6/6hB1cCq3MX40bx
...
-----END PUBLIC KEY-----',
        'clients' => [
            'erp-connector' => 'ERP connector',
            'order-export' => 'Order export',
        ],
    ],
```

`Model/Config.php` reads them through `Magento\Framework\App\DeploymentConfig`. The module is off until issuer, audience
and key are set:

```php
<?php

declare(strict_types=1);

namespace Vendor\IdpToken\Model;

use Magento\Framework\App\DeploymentConfig;

class Config
{
    private const PATH = 'vendor_idp_token/';

    public function __construct(
        private readonly DeploymentConfig $deploymentConfig
    ) {
    }

    public function isEnabled(): bool
    {
        return $this->getIssuer() !== '' && $this->getAudience() !== '' && $this->getPublicKey() !== '';
    }

    public function getIssuer(): string
    {
        return (string)$this->deploymentConfig->get(self::PATH . 'issuer');
    }

    public function getAudience(): string
    {
        return (string)$this->deploymentConfig->get(self::PATH . 'audience');
    }

    public function getPublicKey(): string
    {
        return (string)$this->deploymentConfig->get(self::PATH . 'public_key');
    }

    public function getIntegrationName(string $clientId): ?string
    {
        $clients = $this->deploymentConfig->get(self::PATH . 'clients');

        return is_array($clients) && isset($clients[$clientId]) ? (string)$clients[$clientId] : null;
    }
}
```

### The token reader

`Model/TokenData.php` carries the issue and expiry times that `UserTokenDataInterface` requires, plus the scopes of
the token for the plugin later on:

```php
<?php

declare(strict_types=1);

namespace Vendor\IdpToken\Model;

use Magento\Integration\Api\Data\UserTokenDataInterface;

class TokenData implements UserTokenDataInterface
{
    /**
     * @param \DateTimeImmutable $issued
     * @param \DateTimeImmutable $expires
     * @param string[] $scopes
     */
    public function __construct(
        private readonly \DateTimeImmutable $issued,
        private readonly \DateTimeImmutable $expires,
        private readonly array $scopes
    ) {
    }

    public function getIssued(): \DateTimeImmutable
    {
        return $this->issued;
    }

    public function getExpires(): \DateTimeImmutable
    {
        return $this->expires;
    }

    /**
     * Scopes from the scope claim of the token.
     *
     * @return string[]
     */
    public function getScopes(): array
    {
        return $this->scopes;
    }
}
```

`Model/TokenReader.php` does the work. It throws `UserTokenException` for everything that isn't a valid token of the
provider, so that the composite reader moves on, and returns a `UserToken` with a
`Magento\Integration\Model\CustomUserContext` of type `USER_TYPE_INTEGRATION` otherwise:

```php
<?php

declare(strict_types=1);

namespace Vendor\IdpToken\Model;

use Magento\Authorization\Model\UserContextInterface;
use Magento\Framework\Jwt\ClaimInterface;
use Magento\Framework\Jwt\JwkFactory;
use Magento\Framework\Jwt\Jws\JwsSignatureJwks;
use Magento\Framework\Jwt\JwtManagerInterface;
use Magento\Framework\Jwt\Payload\ClaimsPayloadInterface;
use Magento\Framework\Stdlib\DateTime\DateTime;
use Magento\Integration\Api\Data\UserToken;
use Magento\Integration\Api\Exception\UserTokenException;
use Magento\Integration\Api\IntegrationServiceInterface;
use Magento\Integration\Api\UserTokenReaderInterface;
use Magento\Integration\Model\CustomUserContext;

class TokenReader implements UserTokenReaderInterface
{
    private const LEEWAY = 60;

    public function __construct(
        private readonly Config $config,
        private readonly JwtManagerInterface $jwtManager,
        private readonly JwkFactory $jwkFactory,
        private readonly IntegrationServiceInterface $integrationService,
        private readonly DateTime $dateTime
    ) {
    }

    public function read(string $token): UserToken
    {
        if (!$this->config->isEnabled() || substr_count($token, '.') !== 2) {
            throw new UserTokenException('Not an identity provider token');
        }
        $claims = $this->verify($token);
        $now = $this->dateTime->gmtTimestamp();
        if (($claims['iss'] ?? null) !== $this->config->getIssuer()
            || !in_array($this->config->getAudience(), (array)($claims['aud'] ?? []), true)
            || !is_numeric($claims['iat'] ?? null)
            || !is_numeric($claims['exp'] ?? null)
            || (int)$claims['exp'] + self::LEEWAY < $now
            || (int)($claims['nbf'] ?? 0) - self::LEEWAY > $now
        ) {
            throw new UserTokenException('The token is not for this store or has expired');
        }
        $integrationName = $this->config->getIntegrationName((string)($claims['client_id'] ?? ''));
        $integration = $integrationName === null ? null : $this->integrationService->findByName($integrationName);
        if (!$integration || !$integration->getId()) {
            throw new UserTokenException('No integration for this client');
        }

        return new UserToken(
            new CustomUserContext((int)$integration->getId(), UserContextInterface::USER_TYPE_INTEGRATION),
            new TokenData(
                new \DateTimeImmutable('@' . (int)$claims['iat']),
                new \DateTimeImmutable('@' . (int)$claims['exp']),
                preg_split('/\s+/', (string)($claims['scope'] ?? ''), -1, PREG_SPLIT_NO_EMPTY)
            )
        );
    }

    /**
     * Checks the RS256 signature and returns the claims.
     *
     * @param string $token
     * @return array<string, mixed>
     */
    private function verify(string $token): array
    {
        try {
            $key = $this->jwkFactory->createVerifyRs256($this->config->getPublicKey());
            $payload = $this->jwtManager->read($token, [new JwsSignatureJwks($key)])->getPayload();
        } catch (\Throwable $exception) {
            throw new UserTokenException('Invalid identity provider token', $exception);
        }
        if (!$payload instanceof ClaimsPayloadInterface) {
            throw new UserTokenException('The token has no claims');
        }

        return array_map(fn (ClaimInterface $claim) => $claim->getValue(), $payload->getClaims());
    }
}
```

- `substr_count($token, '.') !== 2` skips tokens that can't be a signed JWT, such as the opaque tokens of
  `oauth_token`, before any cryptography runs.
- `JwkFactory::createVerifyRs256()` builds a key that only verifies RS256, so a token whose header names another
  algorithm, such as `HS256` or `none`, is rejected.
- `verify()` catches every `\Throwable`, including the `TypeError` that a broken key in `env.php` causes, and throws a
  `UserTokenException` instead. A broken key then rejects the tokens of the provider instead of turning every request
  with an unreadable JWT into an error. On the test store, REST and GraphQL both answered HTTP 401.
- `findByName()` loads the integration whose **Name** matches the map; there is no check of its status. Integrations
  that never were activated work, because their ACL role exists from the moment they are saved.

### Register the reader

`etc/di.xml` adds the reader to the composite. Its key is a name, because the composite doesn't sort by key:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <type name="Magento\Integration\Model\CompositeTokenReader">
        <arguments>
            <argument name="readers" xsi:type="array">
                <item name="vendor_idp_token" xsi:type="object">Vendor\IdpToken\Model\TokenReader</item>
            </argument>
        </arguments>
    </type>
</config>
```

Enable the module:

```bash
bin/magento module:enable Vendor_IdpToken
bin/magento setup:upgrade
```

`bin/magento dev:di:info 'Magento\Integration\Model\CompositeTokenReader'` then lists the reader last:

```text
| readers |                | {                                                                          |
|         |                |     "5": "instance of Magento\\Integration\\Model\\OpaqueToken\\Reader",   |
|         |                |     "10": "instance of Magento\\JwtUserToken\\Model\\Reader",              |
|         |                |     "vendor_idp_token": "instance of Vendor\\IdpToken\\Model\\TokenReader" |
|         |                | }                                                                          |
```

Admin and customer tokens are accepted by the first two readers and never reach it.

### A GraphQL query protected by the ACL

`etc/schema.graphqls` adds `vendorProductCost`, which returns the cost of a product, a value the storefront queries
don't expose. `@cache(cacheable: false)` keeps the answer out of the full page cache, so that a response to a GET
request is never served to another caller:

```graphql
type Query {
    vendorProductCost(sku: String! @doc(description: "The SKU of the product.")): Float
        @resolver(class: "Vendor\\IdpToken\\Model\\Resolver\\ProductCost")
        @doc(description: "The cost of a product. Needs the ACL resource Magento_Catalog::products.")
        @cache(cacheable: false)
}
```

`Model/Resolver/ProductCost.php` checks the ACL resource of the product routes with `AuthorizationInterface`, as
[GraphQL resolvers](#content-graphql-resolvers) describes:

```php
<?php

declare(strict_types=1);

namespace Vendor\IdpToken\Model\Resolver;

use Magento\Catalog\Api\ProductRepositoryInterface;
use Magento\Framework\AuthorizationInterface;
use Magento\Framework\Exception\NoSuchEntityException;
use Magento\Framework\GraphQl\Config\Element\Field;
use Magento\Framework\GraphQl\Exception\GraphQlAuthorizationException;
use Magento\Framework\GraphQl\Exception\GraphQlNoSuchEntityException;
use Magento\Framework\GraphQl\Query\ResolverInterface;
use Magento\Framework\GraphQl\Schema\Type\ResolveInfo;

class ProductCost implements ResolverInterface
{
    public function __construct(
        private readonly AuthorizationInterface $authorization,
        private readonly ProductRepositoryInterface $productRepository
    ) {
    }

    public function resolve(Field $field, $context, ResolveInfo $info, ?array $value = null, ?array $args = null)
    {
        if (!$this->authorization->isAllowed('Magento_Catalog::products')) {
            throw new GraphQlAuthorizationException(__('The consumer isn\'t authorized to read product costs.'));
        }
        try {
            $product = $this->productRepository->get($args['sku']);
        } catch (NoSuchEntityException $exception) {
            throw new GraphQlNoSuchEntityException(__('The product "%1" doesn\'t exist.', $args['sku']));
        }
        $cost = $product->getCustomAttribute('cost')?->getValue();

        return $cost === null ? null : (float)$cost;
    }
}
```

### Create the integrations

Create two integrations under **System > Extensions > Integrations > Add New Integration**, with your Admin password
under **Current User Identity Verification**, and save them. Don't activate them; this module doesn't use the OAuth
credentials that activation creates.

| Name | Resources on the **API** tab |
|------|------------------------------|
| ERP connector | **Catalog > Inventory > Products** (`Magento_Catalog::products`) |
| Order export | **Sales > Operations > Orders > Actions > View** (`Magento_Sales::actions_view`) |

To test without an identity provider, create a key pair with OpenSSL and put the content of `idp-public.pem` into
`public_key`. The private key stands in for the provider; keep it outside the project:

```bash
openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:2048 -out idp-private.pem
openssl pkey -in idp-private.pem -pubout -out idp-public.pem
```

These shell functions sign tokens the way the provider would, with the claims the module checks:

```bash
b64url() { openssl base64 -A | tr '+/' '-_' | tr -d '='; }

# mint <client_id> <scope> [<seconds valid>] [<private key>]
mint() {
  local now header payload signature
  now=$(date +%s)
  header=$(printf '{"alg":"RS256","typ":"at+jwt"}' | b64url)
  payload=$(printf '{"iss":"https://idp.example.com/realms/shop","aud":"mage-os-api","client_id":"%s","sub":"%s","scope":"%s","iat":%d,"exp":%d}' \
    "$1" "$1" "$2" "$now" "$((now + ${3:-300}))" | b64url)
  signature=$(printf '%s.%s' "$header" "$payload" | openssl dgst -sha256 -sign "${4:-idp-private.pem}" | b64url)
  printf '%s.%s.%s\n' "$header" "$payload" "$signature"
}
```

`source` the functions in the directory of the key, then call, for example, `mint erp-connector read` for a token of
"ERP connector" with the scope `read`, valid for 5 minutes.

### Test with REST

The token of "ERP connector" reads products:

```bash
curl -gs 'https://app.shop.test/rest/V1/products?searchCriteria[pageSize]=1&fields=items[sku,name]' \
  -H "Authorization: Bearer $(mint erp-connector read)"
```

```json
{"items":[{"sku":"product_dynamic_1","name":"Simple Product 1"}]}
```

`-g` stops curl from reading the square brackets as a pattern.

Orders aren't among its resources, so `GET /V1/orders` fails with HTTP 401 (shortened; developer mode adds a `trace`):

```bash
curl -gs 'https://app.shop.test/rest/V1/orders?searchCriteria[pageSize]=1' \
  -H "Authorization: Bearer $(mint erp-connector read)"
```

```json
{"message":"The consumer isn't authorized to access %resources.","parameters":{"resources":"Magento_Sales::actions_view"}}
```

The token of "Order export" is the other way round: `GET /V1/orders` returned the first order, and `GET /V1/products`
failed with `"resources":"Magento_Catalog::products"`. These requests also failed on `GET /V1/products` with the same
HTTP 401 and message as a request without a token:

| Token | Why it is rejected |
|-------|--------------------|
| Signed with another private key | Signature |
| `exp` 120 seconds ago | Expired; 30 seconds ago still passed because of the leeway |
| `aud` `other-api`, or `iss` of another server | Not for this store |
| `client_id` that isn't in `clients` | No integration |
| Payload changed after signing | Signature |
| Header `alg` `HS256` signed with the public key as secret, or `alg` `none` | Algorithm |

A token with a list as audience, `"aud":["account","mage-os-api"]`, passed. The default tokens kept working: an admin
token read products, and a customer token read `GET /V1/customers/me` but got HTTP 401 on `GET /V1/products`. A token
of the provider got HTTP 401 with `"resources":"self"` on `GET /V1/customers/me`, because an integration isn't a
customer.

A rejected token doesn't block routes with the `anonymous` resource: `GET /V1/directory/currency` answered
`{"base_currency_code":"USD"}` with a token signed by another key, as it does with a made-up bearer token or none at
all. That is the behavior of `TokenUserContext` for every bearer token.

SOAP uses the same `TokenUserContext`. The WSDL of `catalogProductRepositoryV1`, requested with the token of "ERP
connector", listed the four operations of the service. With the token of "Order export", the request failed with
HTTP 401 and `The consumer isn't authorized to access %resources.`

The resource `Magento_Catalog::products` covers changing products too. Without the plugin of the next section, the
`read` token of "ERP connector" set the cost of a product:

```bash
curl -s -X PUT 'https://app.shop.test/rest/all/V1/products/product_dynamic_1' \
  -H "Authorization: Bearer $(mint erp-connector read)" -H 'Content-Type: application/json' \
  -d '{"product":{"sku":"product_dynamic_1","custom_attributes":[{"attribute_code":"cost","value":"12.50"}]}}'
```

The response is the saved product, with `{"attribute_code":"cost","value":"12.500000"}` among its
`custom_attributes`.

### Test with GraphQL

```bash
curl -s https://app.shop.test/graphql -H 'Content-Type: application/json' \
  -H "Authorization: Bearer $(mint erp-connector read)" \
  -d '{"query":"{ vendorProductCost(sku: \"product_dynamic_1\") }"}'
```

```json
{"data":{"vendorProductCost":12.5}}
```

With the token of "Order export", the resolver denies access with HTTP 403:

```json
{"errors":[{"message":"The consumer isn't authorized to read product costs.","locations":[{"line":1,"column":3}],"path":["vendorProductCost"],"extensions":{"category":"graphql-authorization"}}],"data":{"vendorProductCost":null}}
```

The other cases on the test store:

| Request | Result |
|---------|--------|
| `vendorProductCost` without a token, or with a customer token | HTTP 403, `The consumer isn't authorized to read product costs.` |
| `vendorProductCost` with an admin token | HTTP 200, `12.5` |
| `vendorProductCost` with an expired token or one signed by another key | HTTP 401, `Composite reader could not read a token`, category `graphql-authentication` |
| `products` query with a token signed by another key | HTTP 401, the same message: GraphQL rejects the token before the query runs |
| `products` query with the token of "ERP connector" | HTTP 200 |
| `customer` query with the token of "ERP connector" | HTTP 403, `The current customer isn't authorized.` |
| `customer` query with a customer token | HTTP 200 |

### What a production module adds

- **Keys from the provider.** Providers publish their keys as a JSON Web Key Set at the `jwks_uri` of their OpenID
  configuration and rotate them. Fetch the set, cache it, and pick the key by the `kid` header of the token, instead
  of a single key in `env.php`.
- **The token type.** RFC 9068 access tokens have the header `typ` `at+jwt`. Checking it keeps ID tokens of the same
  provider out.
- **Revocation.** Mage-OS can't revoke these tokens. Keep their lifetime short at the provider, and remove a client
  from `clients` or delete the integration to lock it out at once.
- **Logging.** Rejected tokens leave no trace. Log the reason at debug level if you need to find out why a client is
  rejected, but never the token.

## Change the authorization decision

### Choose the extension point

Sometimes the ACL isn't enough, for example when a token should get less than its integration's resources. The
decision has several extension points, from narrow to broad:

| Extension point | What it changes | Risk |
|-----------------|-----------------|------|
| After plugin on `Magento\Framework\Webapi\Authorization::isAllowed()` in `etc/webapi_rest/di.xml` | The route check of REST requests, and which routes the REST schema lists | Lowest. It runs after the ACL, and a plugin that only turns `true` into `false` can't open a route |
| Plugin on `Magento\Framework\Authorization::isAllowed()` in an API area, as `Magento_Webapi` and `Magento_Customer` do for `anonymous` and `self` | Every ACL check in that area: route checks, the checks of extension attributes in REST responses, the checks of GraphQL resolvers | Medium. A mistake opens or closes resources everywhere in the area |
| Preference for `Magento\Framework\Authorization\RoleLocatorInterface` in an API area | Which role a caller gets | High. It replaces `WebapiRoleLocator` for every caller of the area |
| Preference for `Magento\Framework\Authorization\PolicyInterface` | Every ACL decision in every area, including the Admin | Highest |

Prefer the first. It needs no knowledge of the ACL internals, leaves the Admin and GraphQL alone and can only make
access stricter. GraphQL has no route check; restrict a query in its resolver, or with a plugin on
`Magento\Framework\Authorization` declared in `etc/graphql/di.xml`.

### Restrict tokens by scope

Identity providers give each token the scopes that the client asked for and may have, in the claim `scope`. With
`Plugin/RequireWriteScope.php`, a token of the provider needs the scope `write` for every REST request other than
`GET`:

```php
<?php

declare(strict_types=1);

namespace Vendor\IdpToken\Plugin;

use Magento\Framework\Webapi\Authorization;
use Magento\Framework\Webapi\Rest\Request;
use Magento\Integration\Api\Exception\UserTokenException;
use Vendor\IdpToken\Model\TokenData;
use Vendor\IdpToken\Model\TokenReader;

class RequireWriteScope
{
    private const WRITE_SCOPE = 'write';

    public function __construct(
        private readonly Request $request,
        private readonly TokenReader $tokenReader
    ) {
    }

    public function afterIsAllowed(Authorization $subject, bool $result, array $aclResources): bool
    {
        if (!$result
            || $aclResources === ['anonymous']
            || $this->request->getHttpMethod() === Request::HTTP_METHOD_GET
        ) {
            return $result;
        }
        $header = (string)$this->request->getHeader('Authorization');
        if (!preg_match('/^bearer (\S+)$/i', $header, $matches)) {
            return $result;
        }
        try {
            $data = $this->tokenReader->read($matches[1])->getData();
        } catch (UserTokenException $exception) {
            return $result;
        }

        return $data instanceof TokenData && in_array(self::WRITE_SCOPE, $data->getScopes(), true);
    }
}
```

- The after plugin receives the result and the arguments of `isAllowed()`. It returns `false` only when the ACL said
  `true`, the route isn't `anonymous`, the request isn't a `GET`, and the bearer token is a valid token of the provider
  without `write`. Everything else passes unchanged.
- Routes whose only resource is `anonymous` are left alone: anyone may call them without a token, so denying them to a
  token protects nothing.
- The plugin reads the token again with the reader of the module. Admin and customer tokens and the access tokens of
  integrations make it throw `UserTokenException`, so they aren't affected.

`etc/webapi_rest/di.xml` declares the plugin for REST only:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <type name="Magento\Framework\Webapi\Authorization">
        <plugin name="vendor_idp_token_require_write_scope" type="Vendor\IdpToken\Plugin\RequireWriteScope"/>
    </type>
</config>
```

Mage-OS compiles plugin calls into the generated interceptors, so a new plugin on a core class needs the generated
code deleted, as described in [Plugins](/docs/{{version}}/plugins):

```bash
rm -rf generated/code/* generated/metadata/*
bin/magento cache:flush
```

On the test store, deleting only `generated/code/Vendor` and `generated/code/Magento/Framework/Webapi` wasn't enough:
the interceptor came back without the plugin. After the full deletion, the `read` token from the test above can no
longer change the product:

```bash
curl -s -X PUT 'https://app.shop.test/rest/all/V1/products/product_dynamic_1' \
  -H "Authorization: Bearer $(mint erp-connector read)" -H 'Content-Type: application/json' \
  -d '{"product":{"sku":"product_dynamic_1","custom_attributes":[{"attribute_code":"cost","value":"13.00"}]}}'
```

```json
{"message":"The consumer isn't authorized to access %resources.","parameters":{"resources":"Magento_Catalog::products"}}
```

The message names the resource of the route, as for any failed route check. With `$(mint erp-connector 'read write')`
the same request returned the product. `GET` requests with the `read` token, `PUT` with an admin token and
`POST /V1/guest-carts` with the `read` token still worked, and `vendorProductCost` in GraphQL still returned the cost.
`bin/magento dev:di:info 'Magento\Framework\Webapi\Authorization' webapi_soap` and the same for `graphql` list no
plugin.

## Admin sign-in with an external identity provider

Admin sign-in doesn't use the user contexts or the token readers. `Magento\Backend\App\Action\Plugin\Authentication`
forwards every Admin request without a session to the sign-in form. Only the actions in its `$_openActions` list
(`forgotpassword`, `resetpassword`, `resetpasswordpost`, `logout` and `refresh`, matched by action name) open without
one. The form posts to `Magento\Backend\Model\Auth::login()`, which checks the password through
`Magento\Backend\Model\Auth\Credential\StorageInterface` (`Magento\User\Model\User`), stores the user with
`Magento\Backend\Model\Auth\Session::setUser()` and `processLogin()`, and dispatches `backend_auth_user_login_success`.

Single sign-on with OpenID Connect therefore needs an Admin action that opens without a session to receive the
provider's answer. That action verifies the ID token, loads the matching `admin_user`, and signs the user in the way
`Auth::login()` does. The admin user's role then decides what the user may do, as after a password sign-in.
`Magento_TwoFactorAuth` still asks for the second factor, because it checks a flag in the Admin session, not how the
user signed in; see
[What happens after the password check](/docs/{{version}}/add-a-two-factor-authentication-provider#content-what-happens-after-the-password-check).
This page doesn't build it.

## Related pages

- [Web API overview](/docs/{{version}}/web-api-overview): the built-in tokens and how to get them
- [webapi.xml](/docs/{{version}}/webapi_xml): routes, `self` and `anonymous`
- [acl.xml](/docs/{{version}}/acl_xml): declare and check ACL resources
- [Create a web API endpoint](/docs/{{version}}/create-a-web-api-endpoint)
- [GraphQL APIs](/docs/{{version}}/graphql-apis)
- [Add a two-factor authentication provider](/docs/{{version}}/add-a-two-factor-authentication-provider)
- [Plugins](/docs/{{version}}/plugins)
- [Security features](/docs/{{version}}/security-features)

## Frequently asked questions

### Why does GraphQL answer "Composite reader could not read a token" for my custom bearer token?

`Magento_CustomerGraphQl` checks every `Authorization: Bearer` header with the token readers before the query runs and
answers HTTP 401 if none of them accepts the token, even for public queries. A user context alone isn't enough for a
new kind of bearer token: add a reader to `Magento\Integration\Model\CompositeTokenReader`, which REST and SOAP use as
well.

### Why does a REST request with an expired or invalid token still succeed?

The route has the `anonymous` resource. `TokenUserContext` ignores a token that no reader accepts, so the request
continues as a guest, and guests may call `anonymous` routes. Routes protected by an ACL resource answer HTTP 401 with
`The consumer isn't authorized to access %resources.` in that case.

### Does an integration need to be activated before its ACL applies?

No. Saving the integration creates its role in `authorization_role` with the resources of its **API** tab. Activation
creates the OAuth consumer credentials and access token. On the test store, tokens of the example module mapped to
integrations with the status Inactive got exactly their resources.

### Can a customer token call a route that needs an ACL resource?

No. Customers have no ACL role, so the policy denies every ACL resource; a customer token only passes `self` and
`anonymous` routes. On the test store, a customer token got HTTP 401 on `GET /V1/products` and HTTP 200 on
`GET /V1/customers/me`.

### Why doesn't my new plugin on Magento\Framework\Webapi\Authorization run?

Mage-OS compiles the plugin calls into the generated interceptor, and an interceptor generated before your plugin
existed doesn't call it. Run `rm -rf generated/code/* generated/metadata/*` and `bin/magento cache:flush`, then check
with `bin/magento dev:di:info 'Magento\Framework\Webapi\Authorization' webapi_rest` that the plugin is listed.
