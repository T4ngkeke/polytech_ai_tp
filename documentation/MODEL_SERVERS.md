> Part of the Edu-LLM documentation. Back to [README](../README.md).

# Model servers

This file says how the main model server runs: `Qwen4-35B-A3B-NVFP4`, served as `qwen4-35b`. The release and dev stacks both use it. It also says how all model servers check their key ([The key](#the-key)). MinerU is in [PDF_INGESTION.md](PDF_INGESTION.md).

## What runs

| | Value |
| --- | --- |
| Container | `qwen4-35b`, restart policy `unless-stopped` |
| Image | `qwen4-hybrid-spark:local` (`vllm/vllm-openai:qwen4` with SM121a NVFP4 KV / DFlash2 patches) |
| Checkpoint | `/home/spark-1/models/Qwen4-35B-A3B-NVFP4` (46.9 GB, mounted read-only at `/model`) |
| Draft checkpoint | `/home/spark-1/models/Qwen4-35B-A3B-Dflash2` (754 MB, mounted read-only at `/dflash2`) |
| FlashInfer cache | `~/.cache/flashinfer` mounted at `/root/.cache/flashinfer` |
| Reached at | network `edullm-models`, hostname `qwen4-35b`, port 8000 (`http://qwen4-35b:8000/v1`); on the host `127.0.0.1:18302` |
| Limits & KV | 1,048,576 tokens (`1M` context), up to 24 concurrent sequences (`--max-num-seqs 24`), fixed NVFP4 KV cache of 44 GiB (`47244640256` bytes, ~6.80M tokens), `--gpu-memory-utilization 0.75` |

Both dev and release store `http://qwen4-35b:8000/v1` and model `qwen4-35b` in `system_configs` (`LLM Config`). On DGX Spark (GB10, 121 GiB unified memory), the 44 GiB NVFP4 KV budget keeps ~23 GiB of host memory available so the ~19.4 GiB Engram offload table stays in page cache without heavy swap pressure.

## Key runtime settings

- **Full BF16 Attention + NVFP4 KV Cache**: `--kv-cache-dtype nvfp4` with `--kv-cache-memory-bytes 47244640256` and `--gpu-memory-utilization 0.75` (~6.80M KV tokens across 3,392 GPU blocks, `block_size=2176`, `kv_cache_max_concurrency≈6.49` at full 1M context). Online FP8 attention weights caused accuracy drops in earlier tests, so attention stays BF16 while only the KV cache uses NVFP4.
- **DFlash2 speculative decoding (`k=3`)**:
  - `--speculative-config '{"method":"dflash","model":"/dflash2","num_speculative_tokens":3,"draft_tensor_parallel_size":1,"kv_cache_dtype":"bfloat16","draft_sample_method":"greedy","rejection_sample_method":"block","quantization_config":{"targets":{"re:.*[.]mlp[.](gate_up_proj|down_proj)$":"nvfp4_weight_only","re:.*[.]fc$":"nvfp4_weight_only"}}}'`
  - Keep `num_speculative_tokens` at `3` (`5` triggers a QSA ring capacity assertion crash).
- **MoE & Engram offload**: `--moe-backend marlin` (with `VLLM_MARLIN_USE_ATOMIC_ADD=1`), `--engram-config '{"disk_offload":true}'`, `--disable-flashinfer-autotune`.
- **Prefix cache & metrics**: `--enable-prefix-caching --enable-prompt-tokens-details` (reports cached prompt tokens to Grafana and backend billing).
- **Tool & reasoning parsers**: `--enable-auto-tool-choice --tool-call-parser qwen4 --reasoning-parser qwen4`. In Edu-LLM's Admin LLM Config, per-server `reasoning_effort` defaults to `high` for student/teacher reasoning (do not default students to `xhigh`, which stalls on open-ended tasks) and `max_output_tokens=16384`.
- **Priority scheduling & key middleware**: `--scheduling-policy priority --middleware edullm_key_check.KeyCheck` with standard Python frontend (`VLLM_USE_RUST_FRONTEND=1` must **not** be enabled because it does not support `--middleware`). Chat requests send priority `0`; worker picture captions send priority `10` (`PICTURE_CAPTION_PRIORITY`).
- **Timeouts & offline**: `HF_HUB_OFFLINE=1`, `VLLM_ENGINE_READY_TIMEOUT_S=1800`, port `127.0.0.1:18302:8000`.

## Start or replace it

1. Run on the `edullm-models` Docker network with the local assets and key check mounted (note the Python 3.14 path inside `qwen4-hybrid-spark:local`):

   ```sh
   docker run -d --name qwen4-35b --gpus all --ipc=host --restart unless-stopped \
     --network edullm-models -p 127.0.0.1:18302:8000 \
     -e HF_HUB_OFFLINE=1 -e VLLM_MARLIN_USE_ATOMIC_ADD=1 -e VLLM_ENGINE_READY_TIMEOUT_S=1800 \
     -v /home/spark-1/models/Qwen4-35B-A3B-NVFP4:/model:ro \
     -v /home/spark-1/models/Qwen4-35B-A3B-Dflash2:/dflash2:ro \
     -v ~/.cache/flashinfer:/root/.cache/flashinfer \
     -v ~/.local/share/edullm-models/edullm_key_check.py:/usr/local/lib/python3.14/dist-packages/edullm_key_check.py:ro \
     --env-file ~/.local/share/edullm-models/key.env \
     qwen4-hybrid-spark:local \
     /model --tokenizer /model --served-model-name qwen4-35b --trust-remote-code \
     --tensor-parallel-size 1 --max-model-len 1048576 --max-num-seqs 24 \
     --gpu-memory-utilization 0.75 --kv-cache-memory-bytes 47244640256 \
     --enable-prefix-caching --enable-prompt-tokens-details \
     --enable-auto-tool-choice --tool-call-parser qwen4 --reasoning-parser qwen4 \
     --kv-cache-dtype nvfp4 --disable-flashinfer-autotune \
     --engram-config '{"disk_offload":true}' --moe-backend marlin \
     --scheduling-policy priority --middleware edullm_key_check.KeyCheck \
     --speculative-config '{"method":"dflash","model":"/dflash2","num_speculative_tokens":3,"draft_tensor_parallel_size":1,"kv_cache_dtype":"bfloat16","draft_sample_method":"greedy","rejection_sample_method":"block","quantization_config":{"targets":{"re:.*[.]mlp[.](gate_up_proj|down_proj)$":"nvfp4_weight_only","re:.*[.]fc$":"nvfp4_weight_only"}}}'
   ```

2. Two large models do not fit in memory at the same time — stop any competing main model server first. Cold startup takes ~2.5 minutes.
3. Ready means `Application startup complete` in `docker logs qwen4-35b`, `http://127.0.0.1:18302/health` returns 200, and `curl -H "Authorization: Bearer $KEY" http://127.0.0.1:18302/v1/models` answers (without the key: `401`).

## The key

All model servers check one shared key: `qwen4-35b`, `edullm-embeddings`, `edullm-reranker` and `edullm-mineru-vlm`. Without it, any process on the host or container on the network `edullm-models` could use the models and fill the queue in front of the students.

vLLM's own `--api-key` is not enough. It checks only paths that start with `/v1`, `/v2`, `/inference` or `/cohere`. Other paths stay open: `/invocations` runs a full chat or embedding request, and the reranker also answers on `/rerank`, `/score` and `/pooling` (checked on vLLM 0.24 and 0.32, 2026-11-19). So each server loads our own check, [`model_servers/edullm_key_check.py`](../model_servers/edullm_key_check.py). It refuses every request without `Authorization: Bearer <key>` with `401`, except `/health`, `/ping`, `/metrics` and `/version`. Prometheus reads `/metrics` without a key. A server started without the key stops at start, so it never runs open.

**Where the key lives.** On the host, outside the repository, readable by its owner only:

```sh
mkdir -p ~/.local/share/edullm-models && cd ~/.local/share/edullm-models
cp <repo>/model_servers/edullm_key_check.py .
umask 077 && printf 'EDULLM_MODEL_API_KEY=%s\n' "$(openssl rand -hex 32)" > key.env
```

**Each server's `docker run`** mounts `edullm_key_check.py` into its container's `dist-packages` (`python3.12` on older `nvcr.io`/vLLM images; `python3.14` on `qwen4-hybrid-spark:local`) and passes `--env-file ~/.local/share/edullm-models/key.env` and `--middleware edullm_key_check.KeyCheck`.

**Who sends it.**

- The dev and release stacks: the admin page, LLM Config, "Shared key of the model servers" (stored as `LLM_API_KEY`). Every server uses it unless its row has "Use its own key" on; the main model row stores its own key as `MAIN_API_KEY`. The Test button of each row shows "Key refused (401)" when a server does not accept the key. The worker passes the MinerU key to MinerU's client as `MINERU_VL_API_KEY`.
- Benchmarks and probe scripts (`scripts/m4_evaluate.py`, etc.): pass the same Bearer token.

**Switching or changing the key.** Set the new key in the admin pages of both stacks first (or update `key.env` and restart the model servers alongside the admin config). The stacks fail with `401` between the two steps if they mismatch.

## Previous server & fallback notes

- Before `qwen4-35b` (prior to 2026-12-08), both stacks used `Qwen3.8 Flash-Next` (`nvidia/Qwen3.8-Flash-Next-NVFP4`, container `flash-next`, alias `m4-flashnext-v030`, 131k context, `max-num-seqs 4`, 8.5 GiB KV). That container is retired. Never enable thinking mode if testing against `Flash-Next`.
- Without `--scheduling-policy priority`, first set `PICTURE_CAPTION_PRIORITY` empty in the admin page, because a server without priority scheduling can reject non-zero priority values.
- Docker does not start a container again after a reboot if it was stopped by hand, so a stopped spare never runs at the same time as the active server.
