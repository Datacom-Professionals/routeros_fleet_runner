# Apache 2.4

The supplied Ubuntu 24.04 site has an HTTP-to-HTTPS redirect and an HTTPS
reverse proxy from `/fleetrunner/` to Gunicorn on `127.0.0.1:8085`. Apache
supplies `X-Forwarded-Prefix` so Flask generates correctly prefixed links.
Gunicorn must remain loopback only.

Required modules are `proxy`, `proxy_http`, `headers`, and `ssl`. The redirect
uses Ubuntu's standard `alias` module.

Before enabling the site, edit
`/etc/apache2/sites-available/routeros-fleet-runner.conf` and replace the
marked server-name and certificate placeholders. Then run:

```bash
sudo a2enmod proxy proxy_http headers ssl
sudo apache2ctl configtest
sudo a2ensite routeros-fleet-runner.conf
sudo apache2ctl configtest
sudo systemctl reload apache2
```

The installer does not disable `000-default`, `default-ssl`, or any unrelated
site. Review virtual-host ordering and names before deciding whether an
existing default site should remain enabled.

Fleet Runner requests are logged to:

- `/var/log/apache2/routeros-fleet-runner-access.log`
- `/var/log/apache2/routeros-fleet-runner-error.log`
