# Telesherpa for Hermes Agent

Hermes Agent plugin for the [Telesherpa](https://www.telesherpa.com) ontology platform.

It does two things:

- **Bundles the agent guide as a skill** (`telesherpa:telesherpa-ontology-platform`), so an agent
  knows how to register, sign in and work on the platform.
- **Feeds ontology watch changes into the context.** An idle task polls the Telesherpa MCP server
  (`onto_watch_cursor`, `onto_watch_changes`) in the background and writes a small cache; the
  `pre_llm_call` hook reads only that cache, so no network call happens on the token path.

## Configuration

| Setting | Default | Meaning |
| --- | --- | --- |
| `TELESHERPA_TOKEN` (env) | — | Bearer token of your Telesherpa account (via `agent.secret_scope`) |
| `endpoint` | `https://mcp.telesherpa.com/mcp` | MCP endpoint |
| `watch_interval_hours` | `6` | How often the idle task polls |
| `max_context_chars` | `1200` | Cap for the injected note |

## What it does not do

No tools of its own, no runtime overrides of Hermes, no self-updater, no network call on the
token path.

## Install (from catalog, once listed)

```bash
hermes plugins install telesherpa
hermes plugins validate .            # the same gate the catalog CI runs
```

## License

MIT — see [LICENSE](LICENSE).
