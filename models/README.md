# Model artifacts

`qwen_dbp_v3/adapter/` preserves the existing v3 adapter configuration, tokenizer and upstream model-card metadata.

**Adapter weights are not committed.** This directory alone cannot load a working LoRA adapter. Provision compatible weights separately and confirm the base-model identity and artifact checksums on the serving machine.

The model card inside the adapter directory is historical/upstream metadata; its license fields do not establish a license for this entire repository or its datasets.

Training and merging utilities are in [scripts/training/](../scripts/training/). They retain their existing output/default paths. In particular, the v2 merge utility still expects its separately provisioned v2 adapter; do not point it at v3 metadata as a substitute.

The old `qwen_dbp_v3/adapter` path is now `models/qwen_dbp_v3/adapter`. Update any external jobs that directly reference that versioned metadata path. Active model servers can have their own external weight paths; do not relocate those without checking the serving configuration.
