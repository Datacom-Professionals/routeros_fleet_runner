# Security

Use a unique, SELECT-only inventory database account and a separate Fleet
Runner database account. Protect the environment file with mode `0640`, rotate
credentials through normal MSP procedures, and never paste secrets into job
names, descriptions, or scripts.

The application uses password hashes, CSRF tokens, HttpOnly/SameSite cookies,
optional Secure cookies, host allowlisting, and TLS/security headers. Apache
must terminate valid HTTPS in production. Keep Gunicorn bound only to
`127.0.0.1:8085`; firewall policy is not a substitute for the loopback bind.

Paramiko loads system host keys and rejects unknown keys by default. Maintain
known-host records for the service account. `SSH_HOST_KEY_POLICY=auto_add` is
available for controlled bootstrap only and weakens protection against
machine-in-the-middle attacks.
Application sanitization replaces the inventory password if a router echoes it,
and persisted unexpected errors contain exception types rather than raw
exception text. Structured logs never include script, output, usernames, IP
addresses, or credential objects.

Terminal output is untrusted and rendered escaped by Jinja. Database backups
contain scripts and router output and therefore require the same access control
and retention review as production audit data.

The Apache site disables forward-proxy behavior, preserves the intended Host,
and forwards client/protocol/host context to Flask. Only one trusted proxy hop
is configured in Flask, so do not place another proxy in front without reviewing
`ProxyFix` and the forwarded-header trust boundary.
