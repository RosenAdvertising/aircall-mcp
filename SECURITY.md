# Reporting a security issue

Use [GitHub private vulnerability reporting](https://github.com/RosenAdvertising/aircall-mcp/security/advisories/new) if enabled. Otherwise, use the [maintainer's website](https://rosenadvertising.com/) to request a private reporting channel. Keep sensitive details out of public issues.

Include the affected version, transport, operating system and steps to reproduce with synthetic records. Remove tokens, authorization headers, recording links, transcripts and contact details. Rotate exposed credentials in Aircall and restart the server after updating them.

Keep the optional HTTP transport on loopback unless an authenticated TLS proxy on a private network protects it. Restrict the server account to the permissions needed for your work.
