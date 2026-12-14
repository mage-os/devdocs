---
description: Run Mage-OS 4.1 on several web nodes behind a load balancer, with shared sessions, cache and media, Varnish, cron, queue workers, OpenSearch and the database.
keywords: Mage-OS, scalability, load balancer, nginx, web nodes, Valkey, Redis, sessions, remote storage, S3, Varnish, cron, RabbitMQ, OpenSearch, database, CDN
---

# Scalability options and recommendations

[TOC]

A single well-configured server carries a lot of traffic. Start with
[Performance best practices](/docs/{{version}}/performance-best-practices): production mode, Varnish and Valkey make the
biggest difference, and a bigger server is simpler than several small ones. When one web server is no longer enough,
run several web nodes behind a load balancer and move everything they share to central services:

| Part | On one server | With several web nodes |
|------|---------------|------------------------|
| Code, `generated/`, `pub/static/` | Built on the server | The same build deployed to every node |
| Cache and sessions | Files in `var/` | Valkey (or Redis) |
| `pub/media/` | Local folder | Shared storage or remote storage (S3) |
| Full page cache | Varnish | Varnish in front of all nodes |
| Cron | Runs on the server | Runs on one node only |
| Queue consumers | Started by cron | RabbitMQ, consumers on a worker node |
| Search and database | Local services | Dedicated servers, one endpoint each |

## Put the web nodes behind a load balancer

Every web node runs nginx and PHP-FPM with the same code, the same `app/etc/env.php` and `app/etc/config.php`, and the
same `generated/` and `pub/static/` files. Build once and deploy the result to all nodes, so that the static file
versions match. [Deploying to production](/docs/{{version}}/production-deployment#content-build-and-deploy) has the
build and the deploy script. On several nodes, run its database steps (`setup:upgrade` or `app:config:import`) once,
from one node. `maintenance:enable` writes `var/.maintenance.flag` on the node where it runs, so enable it on every node
that doesn't share `var/`. Then switch the release and reload PHP-FPM on every node.

The load balancer must pass on the original host name and protocol. With nginx:

```nginx
upstream mageos_web {
    server 10.0.0.11:8080;
    server 10.0.0.12:8080;
}

server {
    listen 443 ssl;
    server_name shop.example.com;
    ssl_certificate     /etc/ssl/certs/shop.example.com.pem;
    ssl_certificate_key /etc/ssl/private/shop.example.com.key;

    location / {
        proxy_pass http://mageos_web;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
```

Without the two `Host` and `X-Forwarded-Proto` lines, nginx sends the upstream name (`mageos_web`) as the host and
plain HTTP. Mage-OS doesn't recognize its base URL in that request and redirects to it
(`web/url/redirect_to_base`); the redirected request arrives the same way, and the browser ends up in a redirect loop.
Mage-OS treats a request as HTTPS when the header named in `web/secure/offloader_header` (default
`X-Forwarded-Proto`) says `https`.

For health checks, let the load balancer request `/health_check.php` on each node: it answers 200 when the database and
the cache storage respond, and 500 otherwise, so the load balancer takes the node out of rotation.

Mage-OS reads the client's IP address from `X-Forwarded-For` (`alternativeHeaders` of
`Magento\Framework\HTTP\PhpEnvironment\RemoteAddress` in the core `app/etc/di.xml`), and falls back to `REMOTE_ADDR`.
By default it takes the first address in the header, which the client can set itself. List every proxy that adds to the
header (with the addresses from the table below: the TLS terminator, Varnish and the internal load balancer) as
`trustedProxies` in a module's `etc/di.xml`; Mage-OS then drops them from the header and takes the last remaining
address:

```xml
<?xml version="1.0"?>
<config xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
        xsi:noNamespaceSchemaLocation="urn:magento:framework:ObjectManager/etc/config.xsd">
    <type name="Magento\Framework\HTTP\PhpEnvironment\RemoteAddress">
        <arguments>
            <argument name="trustedProxies" xsi:type="array">
                <item name="tls_terminator" xsi:type="string">10.0.0.5</item>
                <item name="varnish_1" xsi:type="string">10.0.0.30</item>
                <item name="varnish_2" xsi:type="string">10.0.0.31</item>
                <item name="internal_load_balancer" xsi:type="string">10.0.0.10</item>
            </argument>
        </arguments>
    </type>
</config>
```

With Varnish, the load balancer or TLS terminator sends its requests to Varnish, and Varnish sends them to the web nodes
(see below).

## Share sessions and cache

With file-based sessions, a customer whose next request lands on another node loses the login and the cart. With a
file-based cache, cleaning the cache only affects one node. Keep both in Valkey (or Redis), with separate database
numbers for the cache, the page cache and the sessions. Use the commands in
[Connect the services](/docs/{{version}}/production-deployment#content-connect-the-services), with the address of the
Valkey server instead of `127.0.0.1`, and the `redis` session handler that page describes.

The commands write to `app/etc/env.php`; copy that file to all nodes. The cache command stops with an error if it can't
reach the server, but the session command saves its settings without checking them. With Varnish, the page cache backend
(`--page-cache`) isn't used. See [server setup](/docs/{{version}}/server-setup-and-configuration) for installing Valkey,
and [Valkey memory and persistence](/docs/{{version}}/production-deployment#content-valkey-memory-and-persistence) for
the memory limits and a separate instance for the sessions.

Sticky sessions at the load balancer aren't needed. Every node reads the session from Valkey, and the lock that keeps a
visitor's parallel requests from overwriting each other's session data is stored in Valkey as well, so it works across
nodes; [Session locking](/docs/{{version}}/performance-best-practices#content-session-locking) describes its settings.

All nodes must use the same cache key prefix. `setup:install` and `setup:config:set` write one to `id_prefix` in the
`cache` section of `env.php`, derived from the installation path, and the copied `env.php` carries it to every node.
Without an `id_prefix`, Mage-OS derives the prefix from the path of `app/etc/`, so nodes or release directories with
different paths wouldn't find each other's entries. Several environments on one Valkey server need their own database
numbers, not only their own prefixes; see the `cache:flush` notes in
[Cache management](/docs/{{version}}/cache-management#content-manage-the-cache-on-the-command-line).

### High availability for Valkey

The cache connects to exactly one host and port: Mage-OS 4.1 has no Sentinel or cluster options for it. The `redis`
session handler supports Valkey Sentinel with `--session-save-redis-sentinel-servers` (a comma-separated list of
Sentinel addresses), `--session-save-redis-sentinel-master` (the name of the primary), and
`--session-save-redis-sentinel-verify-master` and `--session-save-redis-sentinel-connect-retries`. Neither the cache
nor the sessions support Valkey Cluster. For a cache that survives the loss of its server, give Mage-OS an address that
always points to the current primary, for example a virtual IP address that moves with it.

When Mage-OS can't connect to Valkey while it sets up the cache for a request, it doesn't fail: it uses a file cache in
`var/cache/` for that request. In a test with the cache code of 4.0.0 and Valkey stopped, the `valkey` backend fell
back to Symfony's file system adapter, and nothing was logged
([mageos-magento2#522](https://github.com/mage-os/mageos-magento2/issues/522)). The store keeps working during an
outage, but each node then has its own cache, and cache cleans in that time don't reach Valkey. Run
`bin/magento cache:flush` once Valkey is back.

### Local copies of the cache (L2 cache)

With many nodes, large cache entries cost network traffic on every request. The backend `symfony_l2` keeps a copy of
each entry on the node (`local_backend`, `file` by default) in front of the shared cache (`remote_backend`, `redis` by
default), and checks a hash in the shared cache to detect when the local copy is stale. Its options are
`remote_backend_options`, `local_backend_options`, `use_stale_cache` (`false`) and `cleanup_percentage` (`90`) in the
`backend_options` of the cache frontend in `env.php`; no `setup:config:set` option writes them.

> **Warning**
> In Mage-OS 4.0.0 and 4.1.0, every cache backend name of older releases silently selects a file cache in `var/cache/`
> on each node: `Cm_Cache_Backend_Redis`, `Magento\Framework\Cache\Backend\Redis`, `...\Valkey` and
> `...\RemoteSynchronizedCache`, with or without a leading backslash
> ([mageos-magento2#522](https://github.com/mage-os/mageos-magento2/issues/522)). The first `setup:upgrade` to 4.x
> converts the exact `Redis` and `Valkey` class names once; a value copied in later stays. Check that the `backend` of
> every cache frontend in `env.php` is `redis`, `valkey` or `symfony_l2`.

## Share media files

Uploads go to `pub/media/` on the node that handles the Admin request, so all nodes need the same files. There are two
ways:

- **Shared storage:** mount the same network file system (for example NFS) as `pub/media/` on every node.
- **Remote storage:** `Magento_RemoteStorage` stores media files and the import and export files in an S3 bucket
  instead of the local file system. In the bucket, the import and export files are under `import_export/`.

Configure remote storage on one node, synchronize the existing files, and copy `app/etc/env.php` to the other nodes:

```bash
bin/magento setup:config:set -n \
    --remote-storage-driver=aws-s3 \
    --remote-storage-bucket=shop-media \
    --remote-storage-region=eu-central-1 \
    --remote-storage-key=AWS_ACCESS_KEY_ID \
    --remote-storage-secret=AWS_SECRET_ACCESS_KEY
bin/magento remote-storage:sync
```

`setup:config:set` writes a test file to the bucket and stops with an error if it can't. `--remote-storage-prefix`
stores the files under a folder in the bucket. `aws-s3` is the only remote driver; for S3-compatible services, also
pass `--remote-storage-endpoint` and, if the service needs path-style URLs, `--remote-storage-path-style=1`.

Media URLs don't change. With the `nginx.conf.sample` that ships with Mage-OS, a web node passes a request for an
image under `/media/` that it doesn't have to `pub/get.php`, which copies the file from the bucket to the node and
serves it. Other media files, such as PDFs, aren't passed on: proxy them to the bucket. A CDN (see "Use a CDN"
below) keeps most media requests away from the web nodes. Test product images, image resizing and imports before you
switch a live store. `remote-storage:sync` copies the media files only; import and export files that already exist
stay on the node.

### Files in var/

Without remote storage, some files in `var/` are written on one node and read on another. Mount these directories
from shared storage on every node, like `pub/media/`:

| Directory | Written by | Read by |
|-----------|------------|---------|
| `var/export/` | The `exportProcessor` consumer, on the worker node | The Admin's export grid and download |
| `var/importexport/` | The upload in **System > Data Transfer > Import** | The import, which starts in a later Admin request |
| `var/import_history/` | Each import, with a copy of the file and its error report | **System > Data Transfer > Import History** |

`var/.maintenance.flag` belongs to the node where `maintenance:enable` runs, as described above. Logs (`var/log/`) and
error reports (`var/report/`) stay on each node; collect them centrally. With the cache and sessions in Valkey,
`var/cache/`, `var/page_cache/` and `var/session/` aren't used. Mage-OS writes sitemap files below `pub/`, at the path
set for each sitemap, on the node that generates them, usually the cron node; choose a path below `/media/` so that
every node serves them.

## Use Varnish in front of all nodes

The nginx sample above balances straight to the web nodes: that is the setup without Varnish. With Varnish, a request
goes from the TLS terminator to Varnish, from Varnish to an internal load balancer and from there to a web node. The
examples use these addresses:

| Address | Role |
|---------|------|
| `10.0.0.5:443` | TLS terminator and public load balancer, the nginx server above |
| `10.0.0.30:6081`, `10.0.0.31:6081` | Varnish servers |
| `10.0.0.10:8080` | Internal load balancer for the web nodes |
| `10.0.0.11:8080`, `10.0.0.12:8080` | Web nodes (nginx and PHP-FPM) |
| `10.0.0.13` | Cron and worker node |

Varnish caches pages for all nodes, so a page is only rendered once. The VCL that `bin/magento varnish:vcl:generate`
creates has a single backend: point `--backend-host` and `--backend-port` at an internal load balancer for the web
nodes, or edit the VCL to balance between them yourself.

Purge requests come from the node that changes the data, so every node that runs Mage-OS must be allowed to purge (here
the web nodes 10.0.0.11 and 10.0.0.12, and the cron and worker node 10.0.0.13), and Mage-OS must know every Varnish
server:

```bash
bin/magento varnish:vcl:generate --backend-host=10.0.0.10 --backend-port=8080 \
    --access-list=10.0.0.11 --access-list=10.0.0.12 --access-list=10.0.0.13 \
    --grace-period=300 --output-file=var/default.vcl
sed -i 's/&#123;/{/g' var/default.vcl
bin/magento setup:config:set -n --http-cache-hosts=10.0.0.30:6081,10.0.0.31:6081
```

Copy `var/default.vcl` to every Varnish server and check it with `varnishd -C -f <file>` before you load it.

The command above includes the workarounds that the VCL generator needs in 4.0.0 and 4.1.0; see
[Full page cache: Varnish](/docs/{{version}}/production-deployment#content-full-page-cache-varnish).

Mage-OS sends every purge to each server in the list. If one doesn't answer, the others are still purged and
`var/log/system.log` gets an `Unresponsive cache server(s) hit` warning, but each purge request waits up to 10 seconds
for the missing server, which slows down saves and cache cleans. Remove a Varnish server from `--http-cache-hosts`
before you take it down.

## Run the Admin on its own node

Imports, exports, reindexing and large grids make Admin requests slow and heavy. A separate Admin node keeps them away
from the nodes that serve customers. It runs the same code, `env.php` and shared directories as the web nodes; often
it's also the cron and worker node. There are two ways to send the Admin to it:

- **By path:** the load balancer sends requests whose path starts with the Admin path (`bin/magento info:adminuri`)
  to the Admin node, and everything else to the web nodes. Mage-OS needs no change.
- **By host name:** set **Stores > Configuration > Advanced > Admin > Admin Base URL > Use Custom Admin URL**
  (`admin/url/use_custom`) to **Yes** and **Custom Admin URL** (`admin/url/custom`) to a base URL ending with `/`, such
  as `https://admin.example.com/`, and point that host name at the Admin node. Mage-OS then serves the Admin only when
  the request's host name and port match this URL; on the storefront host name, the Admin path no longer opens the
  Admin. [Admin URL path](/docs/{{version}}/security-features#content-admin-url-path) describes the related settings.

## Run cron on one node

Install the crontab (`bin/magento cron:install`) on exactly one node, for example a separate admin or worker node that
customers don't reach. Cron runs indexers, emails, cleanups and, by default, the queue consumers; running it on every
node only adds load. Mage-OS uses locks so that cron groups and consumers don't run twice at once. The default lock
provider, `db`, stores them in the shared database and works across nodes; the `file` provider (`--lock-provider=file`)
only works on a single server.

If the cron node fails, install the crontab on another node. The locks are named database locks (`GET_LOCK`), which
the database releases when the connection that holds them ends. A node that crashes without closing its connections
keeps its locks until the database drops them after `wait_timeout`, 8 hours by default on MariaDB 11.8. Until then, the
new cron node logs "Could not acquire lock for cron group" and skips that group. Find the connection that holds a group
lock and end it. The lock name starts with the database name from `env.php` and `|`, here `magento`:

```sql
SELECT IS_USED_LOCK('magento|CRON_default');
KILL <connection-id>;
```

The core groups are `default`, `index` and `consumers`; bundled modules and extensions add more, such as
`mageos_shopping_feed`. Repeat the check for each group the new node skips. In a test, a client that vanished from the
network kept its lock until `KILL`, or until `wait_timeout` ran out. Jobs that the failed node left in the `running`
state are set to `error` with the message "Time out" once they were scheduled more than a day ago. Installing the
crontab on a second node at the same time doesn't run a job twice, because each job takes its own lock, but that
node's group processes wait up to 60 seconds for the group lock and then log the warning above.

## Run queue consumers on a worker node

On several nodes, use RabbitMQ for the message queues: run the command in
[Message queues: RabbitMQ](/docs/{{version}}/production-deployment#content-message-queues-rabbitmq) with the address of
the RabbitMQ server. Run the consumers on a worker node under a process manager such as systemd or Supervisor:

```bash
bin/magento queue:consumers:list
bin/magento queue:consumers:start product_action_attribute.update
```

Stop cron from starting consumers by setting `cron_run` to `false` in the `cron_consumers_runner` section of
`app/etc/env.php`. If you keep cron in charge, `multiple_processes` starts more than one process per consumer:

```php
'cron_consumers_runner' => [
    'cron_run' => true,
    'multiple_processes' => [
        'product_action_attribute.update' => 2,
    ],
],
```

Cron normally passes `--max-messages=10000`. With
`--consumers-wait-for-messages=0` (`queue/consumers_wait_for_messages` in
`env.php`), a consumer with a limit exits when the queue is empty. By default
cron starts it again only when a later run finds messages waiting.

Under a process manager, keep `consumers_wait_for_messages` at `1` for consumers
with a message limit so the manager doesn't restart them over and over on an
empty queue. A standard consumer without `--max-messages` ignores this setting
and keeps running the old code across deployments. Restart it on every
deployment.
[Message queues](/docs/{{version}}/message-queues#content-cron-and-consumers) explains which consumers cron starts.

## Run OpenSearch as a cluster

Mage-OS connects to one OpenSearch host and port (`catalog/search/opensearch_server_hostname` and
`catalog/search/opensearch_server_port`). To use a cluster of several OpenSearch nodes, put a load balancer or a
coordinating node in front of it and point Mage-OS there with the `config:set --lock-env` commands in
[Search engine: OpenSearch](/docs/{{version}}/production-deployment#content-search-engine-opensearch). If several
environments share a cluster, give each its own `catalog/search/opensearch_index_prefix`.

## Scale the database

Mage-OS sends reads and writes to the same database connection, `db/connection/default` in `app/etc/env.php`. Give the
database a dedicated server with enough memory for the InnoDB buffer pool to hold the active data, and scale it up
before you look elsewhere.

Read/write splitting with `db/slave_connection` in `env.php` is an Adobe Commerce feature. Mage-OS has no
implementation of it: it doesn't send any query to a `slave_connection`, so every query still goes to the main
database. Replicas are still useful for backups, reporting and failover, as long as Mage-OS connects to a single
endpoint that always points to the primary.

## Use a CDN

A CDN serves static files and media from locations close to your customers and takes that traffic off your servers.
Point the static and media base URLs to the CDN, which fetches the files from your store:

```bash
bin/magento config:set web/secure/base_static_url https://cdn.example.com/static/
bin/magento config:set web/secure/base_media_url https://cdn.example.com/media/
bin/magento config:set web/unsecure/base_static_url https://cdn.example.com/static/
bin/magento config:set web/unsecure/base_media_url https://cdn.example.com/media/
```

Clean the cache afterwards (`bin/magento cache:clean config full_page`). Static file URLs contain a deployment
version, so customers get the new files after every deployment.

## Related pages

- [Performance best practices](/docs/{{version}}/performance-best-practices)
- [Deploying to production](/docs/{{version}}/production-deployment)
- [Message queues](/docs/{{version}}/message-queues)
- [Cache management](/docs/{{version}}/cache-management)
