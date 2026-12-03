"""Minimal Ollama HTTP client (stdlib only, Python 3.8+).

- gen_line(): raw /api/generate, streamed, stops at the first newline (client closes the stream), so we can
  distinguish newline / end-of-sequence (EOS) / length cap exactly.
- chat_json(): /api/chat with a JSON-schema `format`, non-streamed.
All calls are retried on transport errors and timed; token counts come from eval_count/prompt_eval_count when
Ollama reports them (streamed lines aborted at a newline count streamed chunks instead).
"""
from __future__ import annotations

import json
import os
import socket
import time
import urllib.error
import urllib.request

DEFAULT_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434")
NUM_CTX = 4096
KEEP_ALIVE = "4h"


class LLMError(Exception):
    pass


class Ollama(object):
    def __init__(self, url=None, timeout=900, retries=4):
        self.url = (url or DEFAULT_URL).rstrip("/")
        self.timeout = timeout
        self.retries = retries

    # ---------------------------------------------------------------------------------------------
    def _post(self, path, payload, stream=False, timeout=None):
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(self.url + path, data=data, method="POST",
                                     headers={"Content-Type": "application/json"})
        return urllib.request.urlopen(req, timeout=timeout or self.timeout)

    def get(self, path, timeout=30):
        req = urllib.request.Request(self.url + path, method="GET")
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))

    def post_json(self, path, payload, timeout=None):
        last = None
        for k in range(self.retries + 1):
            try:
                with self._post(path, payload, timeout=timeout) as r:
                    body = r.read().decode("utf-8", "replace")
                try:
                    return json.loads(body)
                except ValueError:
                    lastobj = None
                    for ln in body.splitlines():
                        ln = ln.strip()
                        if ln:
                            try:
                                lastobj = json.loads(ln)
                            except ValueError:
                                pass
                    if lastobj is None:
                        raise LLMError("unparseable response: %r" % body[:200])
                    return lastobj
            except urllib.error.HTTPError as e:
                body = e.read().decode("utf-8", "replace")[:500]
                last = LLMError("HTTP %s: %s" % (e.code, body))
                if e.code in (400, 404):
                    raise last
            except (urllib.error.URLError, socket.timeout, ConnectionError, OSError) as e:
                last = LLMError("transport: %r" % (e,))
            time.sleep(min(30, 2 * (k + 1)))
        raise last

    # ---------------------------------------------------------------------------------------------
    def gen_line(self, model, prompt, seed, temperature=0.7, top_p=0.9, top_k=40, repeat_penalty=1.0,
                 num_predict=80, num_ctx=NUM_CTX):
        """Sample one line. Returns dict(text, kind in newline|eos|length|other, tokens, wall, ...)."""
        payload = {"model": model, "prompt": prompt, "raw": True, "stream": True, "keep_alive": KEEP_ALIVE,
                   "options": {"temperature": temperature, "top_p": top_p, "top_k": top_k,
                               "repeat_penalty": repeat_penalty, "seed": int(seed), "num_predict": num_predict,
                               "num_ctx": num_ctx}}
        last = None
        for k in range(self.retries + 1):
            t0 = time.time()
            acc, chunks, kind, final = "", 0, None, None
            try:
                r = self._post("/api/generate", payload, stream=True)
                try:
                    while True:
                        ln = r.readline()
                        if not ln:
                            break
                        ln = ln.strip()
                        if not ln:
                            continue
                        obj = json.loads(ln.decode("utf-8", "replace"))
                        if "error" in obj:
                            raise LLMError("ollama error: %s" % obj["error"])
                        piece = obj.get("response", "")
                        if piece:
                            chunks += 1
                            acc += piece
                            if "\n" in acc:
                                kind = "newline"
                                break
                        if obj.get("done"):
                            final = obj
                            dr = obj.get("done_reason", "")
                            kind = "eos" if dr == "stop" else ("length" if dr == "length" else (dr or "other"))
                            break
                finally:
                    try:
                        r.close()
                    except Exception:
                        pass
                if kind is None:
                    raise LLMError("stream ended without done")
                text = acc.split("\n", 1)[0] if kind == "newline" else acc
                tokens = chunks
                if final is not None and final.get("eval_count") is not None:
                    tokens = int(final["eval_count"])
                return {"text": text, "kind": kind, "tokens": tokens, "chunks": chunks,
                        "wall": time.time() - t0, "seed": int(seed),
                        "prompt_eval_count": (final or {}).get("prompt_eval_count"),
                        "tail": acc[len(text):][:20]}
            except urllib.error.HTTPError as e:
                body = e.read().decode("utf-8", "replace")[:500]
                last = LLMError("HTTP %s: %s" % (e.code, body))
                if e.code in (400, 404):
                    raise last
            except (urllib.error.URLError, socket.timeout, ConnectionError, OSError, ValueError) as e:
                last = LLMError("transport: %r" % (e,))
            time.sleep(min(30, 2 * (k + 1)))
        raise last

    # ---------------------------------------------------------------------------------------------
    def capabilities(self, model):
        if not hasattr(self, "_caps"):
            self._caps = {}
        if model not in self._caps:
            try:
                self._caps[model] = list(self.show(model).get("capabilities") or [])
            except Exception:
                self._caps[model] = []
        return self._caps[model]

    def chat_json(self, model, system, user, schema, seed=0, temperature=0.0, num_predict=768,
                  num_ctx=NUM_CTX):
        payload = {"model": model, "stream": False, "keep_alive": KEEP_ALIVE, "format": schema,
                   "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                   "options": {"temperature": temperature, "seed": int(seed), "num_predict": num_predict,
                               "num_ctx": num_ctx}}
        if "thinking" in self.capabilities(model):
            payload["think"] = False  # thinking models: disable reasoning traces for structured output
        t0 = time.time()
        res = self.post_json("/api/chat", payload)
        content = ((res.get("message") or {}).get("content")) or ""
        parsed, err = None, None
        try:
            parsed = json.loads(content)
        except ValueError as e:
            err = "json: %s" % e
        return {"content": content, "parsed": parsed, "error": err, "wall": time.time() - t0,
                "thinking_len": len(((res.get("message") or {}).get("thinking")) or ""),
                "eval_count": res.get("eval_count"), "prompt_eval_count": res.get("prompt_eval_count"),
                "done_reason": res.get("done_reason")}

    def chat_text(self, model, system, user, seed=0, temperature=0.0, num_predict=120, num_ctx=NUM_CTX):
        payload = {"model": model, "stream": False, "keep_alive": KEEP_ALIVE,
                   "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                   "options": {"temperature": temperature, "seed": int(seed), "num_predict": num_predict,
                               "num_ctx": num_ctx}}
        if "thinking" in self.capabilities(model):
            payload["think"] = False
        res = self.post_json("/api/chat", payload)
        return ((res.get("message") or {}).get("content")) or "", res

    def generate_raw_text(self, model, prompt, seed=0, temperature=0.0, num_predict=120, num_ctx=NUM_CTX):
        payload = {"model": model, "prompt": prompt, "raw": True, "stream": False, "keep_alive": KEEP_ALIVE,
                   "options": {"temperature": temperature, "seed": int(seed), "num_predict": num_predict,
                               "num_ctx": num_ctx}}
        res = self.post_json("/api/generate", payload)
        return res.get("response", ""), res

    def version(self):
        return self.get("/api/version")

    def tags(self):
        return self.get("/api/tags")

    def show(self, model):
        return self.post_json("/api/show", {"model": model})

    def digest(self, model):
        try:
            for m in self.tags().get("models", []):
                if m.get("name") == model or m.get("model") == model:
                    return m.get("digest")
        except Exception:
            return None
        return None
