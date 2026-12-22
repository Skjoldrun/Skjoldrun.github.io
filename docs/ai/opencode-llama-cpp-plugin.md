---
layout: page
title: opencode llama.cpp plugin with API key support
parent: AI
redirect_from:
  - /docs/other/opencode-llama-cpp-plugin
  - /docs/other/opencode-llama-cpp-plugin.html
---

# opencode llama.cpp plugin with API key support

When you run local LLMs behind a llama.cpp server or router, your model list changes all the time: models get swapped in and out, quantizations get updated, new GGUFs get downloaded. Maintaining that list by hand in every `opencode.json` is tedious and drifts out of sync quickly. This plugin keeps OpenCode's `llama.cpp` provider in sync automatically - and unlike most similar plugins, it also works with **authenticated endpoints** by sending an `Authorization: Bearer` header on every request.

Repository: [github.com/Skjoldrun/opencode-llama.cpp](https://github.com/Skjoldrun/opencode-llama.cpp)

## The problem: protected `/v1/models` endpoints

Many llama.cpp deployments are not running on bare localhost. A typical router setup listens on a LAN address and requires an API key - unauthenticated requests get rejected with `401 Unauthorized`.

That breaks naive discovery plugins hard, because they treat *any* non-OK response as "server offline":

```text
Plugin startup
   |
   +--> GET /v1/models  (no Authorization header)
   |        |
   |        +--> 401 {"error": {"message": "Invalid API Key"}}
   |
   +--> response.ok == false
   |
   +--> console.warn("llama.cpp appears to be offline")   <-- silently wrong
```

The server is perfectly healthy - it just demands credentials. Without key support you get no discovered models, no error toast, nothing. This plugin sends the key from your provider config on every request, which turns the picture around:

```text
Plugin startup
   |
   +--> GET /v1/models  (Authorization: Bearer <apiKey>)
   |
   +--> 200 OK, 9 models
   |
   +--> merge into config.provider["llama.cpp"].models
```

## Features

| Feature | What it does |
|---|---|
| Auto-detection | Finds a llama.cpp server on localhost ports 1234, 8080, 11434 when no provider is configured |
| Dynamic model discovery | Queries `/v1/models` at startup and merges found models into the provider config |
| API key support | Sends `Authorization: Bearer <apiKey>` whenever `options.apiKey` is set |
| Health check | Verifies reachability before attempting anything |
| Smart name formatting | Turns `Qwen3-Coder-30B-A3B-Instruct-Q4_K_M` into readable display names |
| Model merging | Adds newly discovered models without overwriting manually pinned ones |
| Chat-time validation | The `chat.params` hook checks that the selected model is actually loaded before sending |

## Installation

### From npm

Add the plugin to your global (`~/.config/opencode/opencode.json`) or project-level `opencode.json`:

```json
{
  "$schema": "https://opencode.ai/config.json",
  "plugin": [
    "@skjoldrun/opencode-plugin-llama.cpp@latest"
  ]
}
```

OpenCode resolves npm plugins automatically on startup - no extra install step needed.

> **Tip:** Restart opencode after changing the config. Config and plugins are loaded once at startup and are not hot-reloaded.

### From source

Clone, install, verify:

```bash
git clone https://github.com/Skjoldrun/opencode-llama.cpp.git
cd opencode-llama.cpp
corepack pnpm install
corepack pnpm exec vitest run
```

Then point your config at the checkout:

```json
{
  "$schema": "https://opencode.ai/config.json",
  "plugin": [
    "file:///absolute/path/to/opencode-llama.cpp/src/index.ts"
  ]
}
```

Alternatively drop a single-file variant into `~/.config/opencode/plugin/` - opencode auto-loads every `.ts` file in that directory.

## Configuration

The plugin manages the provider with the ID `llama.cpp` - the key must match exactly. Minimal setup for a remote, authenticated router:

```json
{
  "$schema": "https://opencode.ai/config.json",
  "provider": {
    "llama.cpp": {
      "npm": "@ai-sdk/openai-compatible",
      "name": "llama.cpp (router)",
      "options": {
        "baseURL": "http://my-router.lan:13405/v1",
        "apiKey": "your-api-key"
      },
      "models": {}
    }
  },
  "model": "llama.cpp/Qwen3-Coder-30B-A3B-Instruct-Q4_K_M"
}
```

On the next startup the empty `models` map gets populated from the server's `/v1/models` endpoint (in memory - your config file stays untouched). Manually listed models survive; only genuinely new IDs get added.

| Option | Required | Description |
|---|---|---|
| `baseURL` | recommended | OpenAI-compatible base URL including `/v1`. Defaults to `http://127.0.0.1:1234/v1`. |
| `apiKey` | optional | Sent as `Authorization: Bearer <apiKey>` on all plugin requests. Omit it for open servers - then no header is sent at all. |
| `models` | optional | Hand-pinned models with custom names, limits and capability flags. Discovery merges alongside them. |

Without any configured provider, the plugin probes localhost ports 1234, 8080 and 11434 and creates the provider itself if it finds something.

## How it works

The plugin registers three hooks into opencode's lifecycle:

```text
startup                     chat request
   |                            |
   v                            v
+---------------------------------------------+
| config hook                                 |
|   1. read provider["llama.cpp"]             |
|      baseURL + optional apiKey              |
|   2. health check  GET /v1/models           |
|   3. discovery     GET /v1/models           |
|   4. merge missing model ids                |
+---------------------------------------------+
   |                            |
   |                            v
   |            +------------------------------+
   |            | chat.params hook             |
   |            |   is model.id really loaded? |
   |            |   yes -> annotate output     |
   |            |   no  -> suggestions/toast   |
   |            +------------------------------+
   v
provider list shows llama.cpp/<model>
```

Discovery results are cached (15 s TTL) so switching models back and forth does not hammer the router.

## Gotchas

> **Provider naming matters.** The hook looks up exactly `config.provider["llama.cpp"]`. A provider named `llama-router` or `mynas-llm` will simply be ignored - rename the key (and the `model` reference) if you migrate an existing setup.

> **401 looks like downtime.** If discovery suddenly stops working, check whether the API key changed on the server before assuming the router crashed. The plugin logs `[opencode-llama-cpp] llama.cpp appears to be offline` in that case.

> **pnpm build scripts.** Recent pnpm versions refuse esbuild's postinstall script by default (`ERR_PNPM_IGNORED_BUILDS`). Running binaries directly via `pnpm exec vitest run` sidesteps it, or approve once via `pnpm approve-builds`.

## Development

The project is a small TypeScript codebase with vitest coverage for the hooks, including tests that assert the `Authorization` header is present when (and only when) an API key is configured:

```bash
corepack pnpm install
corepack pnpm exec tsc --noEmit    # typecheck
corepack pnpm exec vitest run      # tests
corepack pnpm lint                 # eslint
```

CI runs typecheck and tests on every push to `main`.

## See also

* Server-side setup of the router used above: [llama.cpp router - GGUF download and tuning](/docs/linux/llama-cpp-router-gguf-download-config.md)
* opencode permission configuration: [opencode sudo permissions](/docs/linux/opencode-sudo-permissions.md)
* OpenCode vs Pi comparison: [OpenCode vs Pi](/docs/other/opencode-vs-pi-comparison.md)
