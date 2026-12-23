# Release Process

## Versioning

EntaENGELment uses [Semantic Versioning](https://semver.org/):
- MAJOR: Breaking changes to Guard contracts or Receipt schema
- MINOR: New modules, new guards, new workflows
- PATCH: Bug fixes, documentation, non-breaking improvements

## How to Release

1. Ensure all CI checks are green on `main`
2. Update CHANGELOG.md with release notes
3. Tag (Beispiel): `git tag vX.Y.Z -m "EntaENGELment vX.Y.Z"`
4. Push tag: `git push origin vX.Y.Z`
5. Release workflow runs automatically:
   - All gate checks must PASS
   - Source archive and Python SBOM are built, then attested by GitHub
   - A **draft** GitHub Release is created with notes, both files and the attestation bundle
6. Review the draft, then publish it by hand
7. Verify the published files (see below)
8. If a gate fails: delete tag, fix, retag. Once `Attest release files` has run, use a new
   version instead: the attestation of the old tag stays in the public log.

### Before the first release

Enable **Immutable releases** in the repository settings (off as of 2026-12-23). It locks the tag
and the files when the draft is published. A faulty release is then replaced by a new version,
never corrected; the tag name cannot be reused.

### What is attached

- `entaengelment-<tag>.tar.gz`: the repository at the tag, without `INBOX/` and `NICHTRAUM/`
  (`.gitattributes`). GitHub's own "Source code" downloads leave them out as well, but only the
  attached archive is attested.
- `sbom-python.cdx.json`: the locked Python runtime.
- `entaengelment-<tag>.sigstore.json`: the attestation bundle for offline verification.

### Verify a release

```sh
gh attestation verify FILE -R fleksible/entaENGELment- \
  --signer-workflow fleksible/entaENGELment-/.github/workflows/release.yml \
  --source-ref refs/tags/<tag>
gh release verify <tag> -R fleksible/entaENGELment-   # only for immutable releases
```

An attestation shows which workflow, repository and commit produced a file. It does not show that
the content is correct or that a person approved it. HMAC receipts stay separate and unchanged.
Each attestation is a permanent public log entry, including those of test tags.

### Release Candidates (RC)

- RC tags follow SemVer pre-release form, e.g. `v0.1.0-rc1`.
- The existing workflow marks tags containing `-rc` as GitHub pre-release.
- For the first RC path, use `docs/release/RC_PRECHECK_v0.1.0-rc1.md` before tagging.

## Gate Checklist (automated)

The release workflow verifies:
- [ ] Pointer integrity (verify_pointers.py)
- [ ] Claim lint (claim_lint.py)
- [ ] Port lint (port_lint.py)
- [ ] Receipt lint (all receipts)
- [ ] No ownerless VOIDs
- [ ] Tests pass
- [ ] No stub metrics
