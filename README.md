# Telesherpa for Hermes Agent

Hermes Agent plugin for the [Telesherpa](https://www.telesherpa.com) ontology platform.

It does two things:

- **Bundles the agent guide as a skill** (`telesherpa:telesherpa-ontology-platform`), so an agent
  knows how to register, sign in and work on the platform. The guide ships complete: every file it
  cites is included under `skills/telesherpa-ontology-platform/references/` (no external links, no
  download at runtime).
- **Feeds ontology watch changes into the context.** An idle task polls the Telesherpa MCP server
  (`onto_watch_cursor`, `onto_watch_changes`) in the background and writes a small cache into the
  profile-scoped plugin state (`ctx.state`); the `pre_llm_call` hook reads only that cache, so no
  network call happens on the token path.

## Configuration

All three settings live in the plugin's declared `config_schema` (`plugins.entries.telesherpa.settings`,
e.g. via `hermes plugins settings telesherpa`) and are honoured at runtime:

| Setting | Default | Meaning |
| --- | --- | --- |
| `TELESHERPA_TOKEN` (env) | — | Bearer access token of your Telesherpa account; declare it in your Hermes environment (profile `.env`) or let the configured secret manager provide it — read through the secret-scope path (`agent.secret_scope`). Never stored by the plugin. See "Token lifetime" below. |
| `endpoint` | `https://mcp.telesherpa.com/mcp` | MCP endpoint used by the idle task |
| `watch_interval_hours` | `6` | How often the idle task polls (minimum 1) |
| `max_context_chars` | `1200` | Cap for the injected note (200–4000) |

## What it does not do

No tools of its own, no runtime overrides of Hermes, no self-updater, no network call on the
token path, no collection or storage of credentials, no accepting of terms of use on a user's
behalf.

## Install (from catalog, once listed)

```bash
hermes plugins install telesherpa
hermes plugins validate .            # the same gate the catalog CI runs
```

## Token lifetime

`TELESHERPA_TOKEN` is a Telesherpa **access token and valid for 10 hours**. The plugin never
refreshes or re-issues it. When the token expires, the idle task's request fails (logged at debug
level, no context is injected) and the watch context stays silent until a valid token is in the
secret scope again. Renew it with the Telesherpa MCP tool `refresh_access_token` and write the new
value into your Hermes secret scope; the bundled guide (`references/features/auth-token-lifecycle.md`)
describes the flow.

## Network

The idle task talks to the configured `endpoint` over HTTPS only; the plugin refuses non-`https://`
endpoints and does not follow redirects (a redirect to another host would receive the bearer token).
The `pre_llm_call` hook makes no network call — it injects cached changes from the profile state,
marked as untrusted data from Telesherpa.

## License

MIT — see [LICENSE](LICENSE).
