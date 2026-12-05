# Research Experiment 001: source index

Governing preservation issue: [ThingAmaJig #8](https://github.com/bdonaldharris/ThingAmaJig/issues/8).

The original pilot compared full and progressive skill loading. Its existing public source record is the maintainer's [Research Experiment 001: Progressive Skill Loading comment on Builder Garage #24](https://github.com/bdonaldharris/builder-garage/issues/24#issuecomment-7360420377).

- Original archive: [builder-garage-research-pilot.zip](https://github.com/user-attachments/files/35774917/builder-garage-research-pilot.zip), linked in that comment.
- Research subject: [Builder Garage Testbed #14](https://github.com/bdonaldharris/builder-garage-testbed/issues/14).
- Archived pinned testbed baseline: [665a4ace0d09f974a8291bbd1c71ac27c7698ec0](https://github.com/bdonaldharris/builder-garage-testbed/commit/665a4ace0d09f974a8291bbd1c71ac27c7698ec0), recorded in the archive's `inputs/environment.json`.
- Reported pinned Builder Garage skill revision: [1e93bc7a678e6020149a4746c7eb8229989809f1](https://github.com/bdonaldharris/builder-garage/commit/1e93bc7a678e6020149a4746c7eb8229989809f1), skill `application-implementation-workflow`.

## Handoff verification status (2026-12-03)

The public issue comment and its archive link were located during handoff preparation on 2026-12-03. At that time the archive had not been downloaded, its checksum manifest had not been verified, and no trial had been replayed. The comment's prior-verification and replay claims were reported historical findings, not fresh verification.

## Follow-up verification (2026-12-05)

The attachment downloaded successfully. The 183,553-byte ZIP has 132 entries (107 files and 25 directories); all 106 files listed in its `SHA256SUMS` manifest verified. The downloaded archive's measured SHA-256 is `fe8f6b67ca8b62a2da57733844b00284d433490c33d9cf75ac668a5ffd13b2d7`. This hash was measured locally; it is not a publisher-signed checksum. The archive includes the reported inputs, six trial patches and handoffs, evaluator/scoring outputs, blinded review packets and rubric, calibration records, replay logs/scripts, baseline fixture, environment details, and report. See the [Issue #8 discovery record](../discovery/issue-008-chirp-skill-loading-pilot.md) for the itemized inventory and evidence distinctions.

The archive records the full testbed baseline SHA `665a4ace0d09f974a8291bbd1c71ac27c7698ec0`, which resolves in GitHub, and the skill revision above. Builder Garage Issue #24's source comment contains the shorter, 37-character baseline identifier (`665a4ace0d09f974a8291bbd1c71ac7698ec0`); Issue #8 copied it in the handoff text. The archive's 40-character value is used here, with the discrepancy documented in the discovery record.

Manifest verification confirms archive consistency with its included hashes, not authorship or execution history. The historical results remain those reported in the source comment and archived records. No pilot or replay code was executed for this follow-up. Guidance-byte counts are not token consumption; exact model revision, comparable token use, cost, and model-only elapsed time are unavailable. The pilot is preliminary and does not establish statistical equivalence.

Preserve the original GitHub attachment and its provenance rather than repackaging it. No Builder Garage or testbed source, branch, issue, pull request, release, or verification history was changed, and the pilot was not rerun.
