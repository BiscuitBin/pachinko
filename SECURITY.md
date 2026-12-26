# Security policy

pachinko has no authentication and no TLS, keeps everything in memory, and listens on
`127.0.0.1:8080` by default. Anyone who can reach the listener can publish, pull and ack. Put it
behind something that authenticates before exposing it beyond the local machine.

## Reporting a vulnerability

Report suspected vulnerabilities through
[GitHub's private vulnerability reporting](https://github.com/BiscuitBin/pachinko/security/advisories/new).
Please do not open a public issue for anything you believe is exploitable. Include the affected
commit, what you did, what happened and what you expected.

Only `main` is supported; fixes land there.
