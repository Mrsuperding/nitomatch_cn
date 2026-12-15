# Security policy

NitoMatch runs locally: the server listens on `localhost` and processes video files you
choose. Security issues still matter (for example a crafted video or upload that could
read or write files outside the data folder, or the server being reachable from the
network when it should not be).

## Reporting a vulnerability

Please **do not open a public issue**. Use GitHub's private reporting:
**Security → Report a vulnerability** on the repository page. Include what is affected,
how to reproduce it and the impact you expect. You will get an answer as soon as possible;
fixes are released before details are made public.

## Supported versions

Only the latest version on `main` receives fixes.

## Running it safely

- Keep the default `localhost` binding; do not expose port 8000 to the internet.
- The Docker image publishes port 8000 on your machine only through `docker compose`;
  put an authenticating reverse proxy in front if you deploy it on a server.
