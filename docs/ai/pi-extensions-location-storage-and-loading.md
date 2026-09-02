---
layout: page
title: AI - Pi Extensions: Location, Storage, and Loading
parent: AI
---

# Pi Extensions: Location, Storage, and Loading

[pi](https://github.com/earendil-works/pi-coding-agent) is a coding agent whose behavior can be extended through **extensions**. Extensions are TypeScript modules that hook into lifecycle events, register custom tools for the LLM, add commands, and more.

This article explains **where** extensions live on the system, **how** they are structured, and **how** pi knows to use and invoke one. The two different paths are compared: extensions from the npm route (installed packages) and extensions from the manual auto-discover route.

## Table of Contents

- [What an extension is](#what-an-extension-is)
- [The entry point determines the directory](#the-entry-point-determines-the-directory)
- [Route 1: Extensions from npm packages](#route-1-extensions-from-npm-packages)
- [Route 2: Manual extensions in the auto-discover route](#route-2-manual-extensions-in-the-auto-discover-route)
- [How pi recognizes and invokes an extension](#how-pi-recognizes-and-invokes-an-extension)
- [Structure of an extension package](#structure-of-an-extension-package)
- [Conclusion](#conclusion)

---

## What an extension is

An extension is a TypeScript module that by default exports a **factory function**. This function receives an `ExtensionAPI` instance and connects to it through pi:

```typescript
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";

export default function (pi: ExtensionAPI) {
  pi.on("session_start", async (_event, ctx) => {
    ctx.ui.notify("Extension loaded!", "info");
  });

  pi.registerTool({
    name: "greet",
    label: "Greet",
    description: "Greets someone by name",
    // ...
  });
}
```

Important: pi loads extensions via [jiti](https://github.com/unjs/jiti). This means **TypeScript is executed directly, without a build step**.

## The entry point determines the directory

There is **no mandated pi-standard directory** for extension source code. pi only cares about the **entry point** you declare in `package.json` under `pi.extensions`. The directory is freely choosable.

The three styles described in the docs:

```
1. Single File          2. Directory + index.ts              3. Package with dependencies
~/.pi/agent/            ~/.pi/agent/                         ~/.pi/agent/
  extensions/             extensions/                          my-ext/
  my-extension.ts         my-extension/                      package.json
                          index.ts        ← Entry Point      src/index.ts  ← Entry Point
                          tools.ts                             ...
                          utils.ts
```

> **Note on `src/`:** In the official example extensions (`examples/extensions/`), the entry point is almost always placed **directly as `index.ts` in the package root** — **not** in `src/`. The `src/` in the docs only appears in the illustrative example of the "Package with dependencies" style. It is a general TypeScript/npm convention, not a pi-specific requirement.

## Route 1: Extensions from npm packages

Installed extensions usually do **not** live in a `~/.pi/agent/extensions/` folder, but in pi's **npm folder**:

```
~/.pi/agent/
├── npm/
│   ├── package.json              ← your dependencies
│   ├── package-lock.json
│   └── node_modules/
│       ├── pi-zentui/
│       ├── pi-web-access/
│       ├── pi-mcp-adapter/
│       └── @juicesharp/
│           ├── rpiv-todo/
│           └── rpiv-ask-user-question/
├── settings.json
└── ...
```

The connection is created through a three-step chain:

**1. `settings.json` → `packages` lists the packages:**

```json
{ "packages": [
  "npm:pi-zentui",
  "npm:pi-web-access",
  "npm:pi-mcp-adapter",
  "npm:@juicesharp/rpiv-ask-user-question",
  "npm:@juicesharp/rpiv-todo"
]}
```

pi installs these packages on startup into `~/.pi/agent/npm/node_modules/`.

**2. Each package declares a `pi.extensions` entry in its `package.json`** — this is the anchor pi uses to recognize that the package ships an extension:

```json
// e.g. pi-zentui
{ "pi": { "extensions": ["./extensions"] } }

// e.g. rpiv-todo
{ "pi": { "extensions": ["./index.ts"] } }

// pi-mcp-adapter can declare both
{ "pi": { "extensions": ["./index.ts"], "skills": ["./skills"] } }
```

**3. pi loads the specified entry point** (file or directory with `index.ts`) via jiti.

A special case is **pi-zentui**: it packs everything into a subfolder and points at the folder:

```json
{ "files": ["extensions"], "pi": { "extensions": ["./extensions"] } }
```

pi resolves `./extensions` and finds `extensions/zentui/index.ts`.

## Route 2: Manual extensions in the auto-discover route

The folder `~/.pi/agent/extensions/` (or `.pi/extensions/` in the project) is the **manual auto-discover route** for extensions you place **directly as files** — i.e. without an npm package. It is clearly separate from the npm route.

| Location | Scope |
|---|---|
| `~/.pi/agent/extensions/*.ts` | Global (all projects) |
| `~/.pi/agent/extensions/*/index.ts` | Global (subdirectory) |
| `.pi/extensions/*.ts` | Project-local |
| `.pi/extensions/*/index.ts` | Project-local (subdirectory) |

Additional paths can be added via `settings.json`:

```json
{
  "extensions": [
    "/path/to/local/extension.ts",
    "/path/to/local/extension/dir"
  ]
}
```

Extensions in the auto-discover route can be hot-reloaded with `/reload`. Extensions tested only with `pi -e ./path.ts` are active for that single run only.

## How pi recognizes and invokes an extension

Not by a fixed folder name, but by **three levels**:

| Level | What | How pi recognizes it |
|---|---|---|
| **Declaration** | `settings.json` → `packages` | Package is installed |
| **Entry Point** | `package.json` → `pi.extensions` | Lists the `.ts` files/directories |
| **Contract** | Default-exported factory function | `pi.on(...)`, `pi.registerTool(...)`, `pi.registerCommand(...)` |

The actual "invocation" happens through the **lifecycle events** and registered **tools/commands** that pi processes during a run:

```
pi starts
  │
  ├─► project_trust
  ├─► session_start
  └─► resources_discover
      │
      ▼
  user sends a prompt
      │
      ├─► (extensions: check commands first)
      ├─► input
      ├─► before_agent_start
      ├─► agent_start
      │
      │   ┌─── turn (repeats while the LLM calls tools) ───┐
      │   │     ├─► tool_call        (can be blocked)       │
      │   │     ├─► tool_result     (can modify result)     │
      │   │     └─► ...                                         │
      │   └─► turn_end
      │
      ├─► agent_end
      └─► agent_settled
```

The most important events:

| Event | Purpose |
|---|---|
| `session_start` | Session started / loaded / reloaded |
| `tool_call` | The LLM called a tool — can be blocked |
| `tool_result` | Tool result can be modified |
| `before_agent_start` | Inject a message or modify the system prompt |
| `input` | Intercept, transform, or process user input |
| `resources_discover` | Contribute skill/prompt/theme paths |

## Structure of an extension package

A typical package has an `index.ts` as the entry point (default export = factory function) plus a modular remainder:

```
~/.pi/agent/npm/node_modules/@juicesharp/rpiv-todo/
├── package.json          ← pi.extensions: ["./index.ts"]
├── index.ts              ← Entry Point (factory)
├── config.ts
├── locales/
├── state/                ← store, selectors, reducer ...
├── tool/                 ← registerTool logic
└── view/                 ← TUI components
```

Available imports for extensions:

| Package | Purpose |
|---|---|
| `@earendil-works/pi-coding-agent` | Extension types (`ExtensionAPI`, `ExtensionContext`, events) |
| `typebox` | Schema definitions for tool parameters |
| `@earendil-works/pi-ai` | AI utilities (`StringEnum` for Google-compatible enums) |
| `@earendil-works/pi-tui` | TUI components for custom rendering |

npm dependencies also work: create a `package.json` next to the extension, run `npm install`, and imports from `node_modules/` are resolved automatically. Node.js built-in modules (`node:fs`, `node:path`, …) are also available.

## Conclusion

- There is **no prescribed source-code directory** for extensions. pi looks at the entry point declared in `pi.extensions`.
- **npm packages** land in `~/.pi/agent/npm/node_modules/` and are installed via the `packages` entry in `settings.json`. The anchor is `pi.extensions` in the package's `package.json`.
- **Manual extensions** are placed directly in `~/.pi/agent/extensions/` (global) or `.pi/extensions/` (project-local).
- pi recognizes an extension by the combination of **declaration** (`packages` / `pi.extensions`) and **contract** (default-exported factory function with `pi.on`, `pi.registerTool`, `pi.registerCommand`).
- On the `src/` vs `extensions/` discussion: both are possible. For a pure pi extension, `extensions/` is even particularly close to the auto-discover path `~/.pi/agent/extensions/`.
