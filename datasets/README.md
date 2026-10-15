# Datasets

| Folder | Contents |
|---|---|
| `source/` | Source DBP advisory export used by dataset tooling |
| `scraped/` | Cleaned scraping outputs; raw/resumable caches are ignored |
| `generated/` | Generated QA sets for experiments |
| `training/` | Historical training/validation/test splits and derived variants |

Dataset files are preserved unchanged by the repository reorganization. Filenames and row counts do not prove quality or independence. Record origin, collection date, permissions, transformation steps and any synthetic generation before using or redistributing data.

Check duplicate and semantic overlap across all train/validation/test variants. A benchmark that overlaps a training source is not independent evidence of improvement. Review teacher explanations and cited rules with a Malay language specialist.

Build and scrape utilities now live in [scripts/datasets/](../scripts/datasets/). Chroma databases and runtime ingestion queues are provisioned separately and are not this folder's versioned datasets.
