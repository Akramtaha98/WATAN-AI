# Security reporting

Do not disclose credentials or exploitable private deployment details in public issues or pull requests. Contact a repository maintainer privately through an existing trusted channel, or use GitHub's private vulnerability-reporting feature if enabled.

Include the affected component, a minimal reproduction using synthetic data, impact, and a proposed mitigation. Redact tokens, private URLs, personal data and notebook outputs.

If a credential is exposed, revoke/rotate it at the provider. Removing it from the current file does not revoke access or remove it from Git history. Coordinate any history rewrite with the repository owner.

No security support window or production-readiness guarantee is declared. See [release acceptance](../docs/production-readiness.md) for verification work.
