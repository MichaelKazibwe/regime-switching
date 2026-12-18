# Institutional controls and operator handoff

The offline verifier covers a single institution, jurisdiction, mandate, image, release, strategy, design and set of limits. Its highest result is eligibility for an external decision on shadow use. The committee votes in the packet are evidence for that review. The verifier grants neither publication nor trading authority.

## 1. Trusted attestations

Run the offline verifier in the operations environment, which already carries the locked cryptography dependency.

```sh
.venv/bin/python institutional_authorization.py \
  --packet PATH_TO_PRIVATE_REVIEW_DIRECTORY/packet.json \
  --trust PATH_TO_INSTITUTION_MANAGED_TRUST_REGISTRY \
  --trust-sha256 INDEPENDENTLY_PINNED_SHA256
```

The trust pin must come through a trusted channel independent of the submitter. Rotate it when the institution removes or revokes a principal. Keep signing keys with the institution's managed signers. The demonstration code in the tests generates ephemeral fixture keys. Do not copy fixture credentials or signatures into an operational packet.

A registry has `schema_version` 1, `institution` and `principals` keyed by delegated identity. Each principal has an Ed25519 `public_key` as 64 hex characters, `roles`, `jurisdictions`, `uses`, `valid_from`, `valid_until` and explicit `revoked`. Provision true independence when delegating the model risk role. The verifier checks the signed identifier and role. Organizational independence and calendar authenticity require independently controlled enrollment and timestamping.

A packet has `schema_version` 1, `scope`, `artifacts` and `attestations`. Scope binds `institution`, `jurisdiction`, `mandate_sha256`, `release_id`, `image_sha256`, `strategy`, `design_id`, `limits_sha256` and `use` set to `SHADOW_ONLY`. Digest fields use lowercase hexadecimal without a prefix. Evidence references have a relative `path` and `sha256`. Attestations contain a `receipt` and hex `signature`. Receipts specify `signer`, `gate`, `scope_id` as the canonical scope fingerprint, `status`, UTC-offset `issued_at` and `expires_at`, and a mapping of evidence names to hashes. Sign the canonical, domain-bound bytes produced by `signed_message`. Include `shadow_limits` in every attestation.

The expected gate names, delegated roles and evidence names are defined in `institutional_authorization.GATES`. Committee voters must use distinct identities and keys, separate from the other packet reviewers. Two valid votes are the minimum. The pinned trust registry can specify a higher integer `committee_quorum`. Counsel and the institution must confirm the applicable quorum before enrollment. Expired latest approvals cannot restore an older approval. A live FAIL blocks the gate. A strictly newer authorized decision can supersede an earlier decision by the same reviewer. Conflicting same-time reviews fail closed.

## 2. Prospective model trial

Add a `dependence_blocks` mapping from each planned first session to its predeclared block to the frozen protocol before generating the design receipt. Use the existing prospective registry before the first window. Have independent model risk countersign the exact design and anchor it in an institution-controlled, independently timestamped store before the first market open. Local signed timestamps alone do not prove the record existed at that time. The separate `registration_witness` principal signs the same design and an externally timestamped `timestamp_receipt` with `design_sha256`, `external_receipt_id` and offset-aware `observed_at`. Observation and witness signature must both precede the first market open. The registry must delegate this role to a principal independent of the other reviewers. The verifier authenticates the delegated witness's signed assertion. The witness verifies the authority and receipt from the external timestamping service.

The gate checks that every planned window is supplied and qualified, both cost cases are present, no episode is reused and the turnover cap holds. Each block contributes its weakest window margin relative to the economic hurdle, using the weaker cost case. The one-sided exact order-statistic lower bound for median margin and the exact binomial lower bound for hurdle wins both need to clear their thresholds with four-strategy multiplicity adjustment. Both rely on the blocks being independent and representative of the intended evaluation population. Statistical power, dependence, practical effect size and economic suitability still require independent review. Unsupported or incomplete data block the result. They cannot be replaced with historical windows.

## 3. Exact release qualification

Bind all evidence to one institution, use and release. Counsel signs the mandate, rights and custody package. Investment risk reviews funding, eligibility, liquidity and settlement. Operations signs the machine-readable `release_evidence` plus separate recovery and rollback drill artifacts. That document carries the exact `release_id` and `image_sha256` with `checks` for clean release, image scan, access isolation, liquidity and settlement replay, restore, rollback and incident ownership. The verifier checks that the signed receipt corresponds to that release and those named checks. It does not independently rerun the production drills. Use existing release and paper tools to obtain evidence on the target environment.

The first live institutional exit requires the institution's pinned trust registry and delegated reviewers, signed mandate and limits, current provider and custody evidence, a frozen witnessed design with completed independent results, and exact-image operating evidence. No such complete packet was supplied for this run. The temporary fixtures represent no institution's evidence. Existing prototype publication and execution gates are separate from this offline institutional review.

The portfolio qualification gate also requires a signed scoped institutional risk report. See the [institutional risk and ALM packet contract](INSTITUTIONAL_RISK_AND_ALM.md) for calculation boundaries and the underlying evidence requirements.
