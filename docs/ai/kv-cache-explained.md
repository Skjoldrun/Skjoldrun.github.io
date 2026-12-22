---
layout: page
title: AI - KV Cache explained
parent: AI
---

# KV Cache explained

The **KV cache** is the reason a local model server answers your second prompt much faster than your first. It keeps the *keys and values* of the attention mechanism for every token the server has already processed, so a new request only computes the tokens it has not seen before — instead of recomputing the whole conversation from scratch.

## What gets stored

A transformer reads a prompt layer by layer. In every attention layer each token produces a **key** and a **value** vector, and every generated token attends to all previous keys and values. During generation the model appends one token at a time:

```text
prompt:      [t1] [t2] [t3] [t4]
generation:  [t5] [t6] ...

Without a cache, token t6 would recompute keys and values for t1..t5.
With the cache, those stay in memory ("the slot") and only the new
tokens are prefilled.
```

The memory footprint is predictable — this formula decides how much context a model can serve next to its weights:

```text
KV bytes per token = 2 (K+V) x layers x kv_heads x head_dim x bytes_per_element
```

## Prefix reuse — and why the order matters

The cache is reused by **prefix**: tokens `0..k` are only reused when they are the *same tokens in the same order* as before. From the first differing token onward, every cached entry was computed against a context that no longer applies — so everything after it is recomputed.

That single rule explains most cache misses in practice:

| What breaks reuse | Why |
|---|---|
| A volatile token at the top (timestamp, session id) | One differing early token invalidates the whole prefix |
| A different slot (concurrency, routing) | The cache lives in the slot — a request routed elsewhere starts cold |
| Context window full | Eviction forces a re-prefill |
| Chat template / format change | The template turns messages into tokens; a different rendering invalidates every cached prefix |

## Reading the hit rate

Server responses report it directly (llama.cpp `timings` object):

| Field | Meaning |
|---|---|
| `cache_n` | Tokens reused from the cache |
| `prompt_n` | Tokens actually processed (prefilled) |

A high `cache_n` with a small `prompt_n` means the prefix (system prompt + history) is reused and only your new message is paid for. TUIs often show this as a percentage ("cache hit rate").

## Where it matters

- **Latency**: the saving is proportional to the shared prefix — long instruction blocks with short follow-up questions benefit most. This dominates *time-to-first-token*.
- **Memory**: the KV cache sits next to the model weights. Context size x slots x KV bytes per token has to fit into RAM together with the weights.
- **Agent design**: keep instruction files short and stable, and never put volatile material at the top of the system prompt.

## Deep dive

* [Pi coding agent: system prompt, AGENTS.md and KV cache](/docs/ai/pi-agent-system-prompt-kv-cache) — how coding agents assemble prompts and what specifically throws the cache away
* [AI - llama.cpp router: GGUF download and tuning](/docs/ai/llama-cpp-router-gguf-download-config) — plugging the KV math into `models.ini` sizing

---

*Concept article — the idea applies to most LLM servers; the examples come from llama.cpp.*