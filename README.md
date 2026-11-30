# Automotive Manufacturing Workflow Data Programme

Licensing anonymised, real-world automotive manufacturing workflows (quality, process engineering, engineering change, maintenance and more) from OEMs and suppliers. The records are turned into expert-verified training tasks and simulated environments for AI labs.

## Documents

| Document | Purpose |
|---|---|
| [docs/SCOPE.md](docs/SCOPE.md) | Scope document: what we ask from automotive manufacturers and suppliers, how they benefit, governance, phases |
| [docs/Scope_Document.docx](docs/Scope_Document.docx) | Word version of the scope document, for sharing with vendors |

To regenerate the Word version after editing the Markdown:

```bash
pandoc docs/SCOPE.md -o docs/Scope_Document.docx --reference-doc=docs/reference.docx
```
