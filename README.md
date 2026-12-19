# Telesherpa for Hermes Agent

Hermes Agent plugin for the [Telesherpa](https://www.telesherpa.com) ontology platform.

It does two things:

- **Bundles the agent guide as a skill** (`telesherpa:telesherpa-ontology-platform`), so an agent
  knows how to register, sign in and work on the platform.
- **Feeds ontology watch changes into the context.** An idle task polls the Telesherpa MCP server
  (`onto_watch_cursor`, `onto_watch_changes`) in the background and writes a small cache into the
  profile-scoped plugin state (`ctx.state`); the `pre_llm_call` hook reads only that cache, so no
  network call happens on the token path.

## Configuration

All three settings live in the plugin's declared `config_schema` (`plugins.entries.telesherpa.settings`,
e.g. via `hermes plugins settings telesherpa`) and are honoured at runtime:

| Setting | Default | Meaning |
| --- | --- | --- |
| `TELESHERPA_TOKEN` (env) | — | Bearer token of your Telesherpa account; declare it in your Hermes environment (profile `.env`) or let the configured secret manager provide it — read through the secret-scope path (`agent.secret_scope`). Never stored by the plugin. |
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

## License

MIT — see [LICENSE](LICENSE).
