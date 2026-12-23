# SiPy Project Ideas Register

## Purpose

This document is a lightweight register for recording potential SiPy
improvements, research directions, architectural possibilities, and other
project ideas that have not yet entered formal assessment.

Entries are exploratory. Recording an idea here preserves it for future
consideration; it does not constitute an approved feature, an implementation
assignment, or a roadmap commitment.

## Governance principles

1. Recording an idea does not authorise implementation.
2. Ideas may be revised, merged, deferred, or discarded.
3. Ideas with sufficient merit should proceed through the established
   proposal and assessment process.
4. Accepted architectural decisions and formal implementation status remain
   governed by the appropriate project documentation (`AGENTS.md`).
5. This register does not duplicate the formal roadmap and is not a second
   project status record.

## Entry structure

Each idea should use the following fields where applicable. Not every field
needs to be completed when an idea is first recorded.

- **Idea:** Short descriptive title.
- **Problem or opportunity:** Why the idea is worth considering.
- **Proposed direction:** A possible approach, without implying a final design.
- **Expected benefit:** Its potential contribution to SiPy.
- **Dependencies:** Relevant technical prerequisites, projects, or decisions.
- **Status:** Proposed, under assessment, deferred, accepted, rejected, or
  implemented.
- **Notes:** Relevant discussion, constraints, or decisions.

## Register

### Research Project Management and Provenance

- **Idea:** Research Project Management and Provenance (formerly P17-01).
- **Problem or opportunity:** Scientific research often involves related
  datasets, analysis scripts, workspaces, results, figures, and execution
  records. SiPy currently provides individual capabilities, but a coherent
  way to organise and trace these artefacts as part of a research project
  would improve reproducibility and research continuity.
- **Proposed direction:** Explore a research-project management capability
  that could eventually provide:
  - Research project identification and metadata.
  - Registration and organisation of research artefacts.
  - Relationships between datasets, scripts, workspaces, analytical results,
    and figures.
  - Execution provenance linking analyses to their inputs and outputs.
  - A future interoperability convention with ProjEB.
- **Expected benefit:** Provide a coherent research workflow in SiPy,
  improving organisation, traceability, and reproducibility without turning
  SiPy into a general-purpose project management system.
- **Dependencies:**
  - ProjEB must first reach a sufficiently stable architectural stage,
    particularly regarding its storage model, configuration, path
    resolution, backup and export behaviour, and schema migration.
  - Any future interoperability convention must be assessed independently
    before implementation.
- **Status:** Deferred. Deferred deliberately to avoid premature commitments
  to persistent storage, directory structures, or application integration
  that may require subsequent migration or rework. Existing SiPy workspace
  management and execution logging remain useful in the meantime.
- **Notes:** Architectural boundaries:
  - SiPy and ProjEB must remain independently useful applications.
  - ProjEB owns its notebook records, database, and attachments.
  - SiPy owns its datasets, scripts, workspaces, results, figures, and
    execution records.
  - Do not introduce a shared database or direct application dependency
    merely to achieve interoperability.
  - A future shared project convention should be considered only after both
    applications' relevant storage and path-handling models are sufficiently
    mature.
