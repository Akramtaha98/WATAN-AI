# Historical deployment material

These PDFs and snapshots document earlier deployments. They are retained for provenance, not as current H200 instructions. Start with the [deployment overview](../deployment/README.md).

| Location | Contents |
|---|---|
| This folder's PDFs | Original faculty deployment guides |
| `deployment/` | Earlier NVIDIA environment, Compose, deployment and server-check snapshots |
| `artifacts/crawler.out` | Previously tracked crawler run output; historical evidence only |

The snapshots are not active environment files and contain machine-specific assumptions. Do not execute archived shell or Compose files as part of current deployment. Use fresh configuration and keep credentials outside Git.

The PDFs contain outdated GPU names and log-string checks. Their deployment advice can disagree with both the newer AMD/Vulkan path and the H200/vLLM engine. For the older AMD procedure, read the limitations in the [archived AMD guide](../deployment/amd-vulkan.md).
