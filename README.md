[![DDBapi](https://github.com/mbuechner/ddbapi/actions/workflows/ddbapi.yml/badge.svg)](https://github.com/mbuechner/ddbapi/actions/workflows/ddbapi.yml)

# DDBapi — API Documentation

One Express service serves the customized Swagger UI for the Deutsche Digitale Bibliothek. Open `http://localhost:8080/`. Readiness is `GET /health` (HTTP 200, `OK`).

```bash
docker run --rm -p 127.0.0.1:8080:8080 ghcr.io/mbuechner/ddbapi/ddbapi:verified
# In another terminal
curl -fsS http://127.0.0.1:8080/health
```

For development use Node.js 26 and npm with the committed `package-lock.json`. The tests start the service on port 8080 and check readiness, UI assets and proxy redirects.

```bash
npm ci --ignore-scripts
npm test
docker build --platform linux/amd64 -t ddbapi .
npm start
```

## Delivery and evidence

[Renovate](renovate.json) uses the [shared preset](https://github.com/mbuechner/digestwerk/blob/main/default.json). The npm override lets Renovate track Express's transitive `qs` patch separately. The self-hosted runner used manual merges after `ddbapi / checks` and GitGuardian passed. Keep majors for review. Recurring runs, branch protection and repository auto-merge remain open. Until checks are enforced, run with `RENOVATE_TOKEN` set and auto-merge disabled.

```bash
RENOVATE_CONFIG='{"force":{"automerge":false}}' renovate mbuechner/ddbapi
```

[Digestwerk](.github/workflows/ddbapi.yml) publishes `ddbapi-<commit>` from `master` and builds the tagged root context for `linux/amd64`. It reuses `candidate-<commit>` on retries and daily at 08:17 Europe/Berlin. Syft must find Swagger UI and OS packages. Trivy blocks CRITICAL and fixable HIGH findings. A new `verified` digest requires an anonymous pull, read-only HTTP smoke test and verified Cosign image signature and CycloneDX attestation. The old `ghcr.io/mbuechner/ddbapi:latest` is no longer updated.

| Check on 2026-12-18 | Result |
| --- | --- |
| [Initial release](https://github.com/mbuechner/ddbapi/actions/runs/50256401502) | `sha256:8fb1d966491ebc26c3f5bf37273c5eb91c2f517e895da60ea3f3a5d28a4c861b` |
| [Node base only #5](https://github.com/mbuechner/ddbapi/pull/5) | [One build](https://github.com/mbuechner/ddbapi/actions/runs/50256800584), [zero builds on rescan](https://github.com/mbuechner/ddbapi/actions/runs/50256947982), both `sha256:35122961c7a99bbaeaeec45d971f94c46932a6741bcb18b351f4156f4aea1182` |
| [Renovate #6](https://github.com/mbuechner/ddbapi/pull/6) → [published release](https://github.com/mbuechner/ddbapi/releases/tag/ddbapi-ad4cf01ac2a7d6d0aa47b7e17ecbcd9ad45cdcc2) → [signed patch](https://github.com/mbuechner/ddbapi/actions/runs/50257309661) | `qs` 6.17.1 → 6.17.2, 82 npm and 19 Alpine packages, zero Trivy findings. Patch digest below. |
| [Isolated Podman drill](https://github.com/mbuechner/ddbapi/actions/runs/50257693543) | Three identical HIGH fixtures, one in-memory incident, local `rolling` stayed on the base build. After patch promotion a bad readiness path triggered rollback to the patch. Pod `imageID` matched its manifest config `sha256:6d60fd0bb7bc5732a2738117219309bb14eab5d2089a0ddea08df17c1694ed3c`, HTTP 200. Retry skipped the withdrawn image. |

Recheck the historical patch with Bash, Cosign 3 and GitHub CLI. The scan-only run leaves tags untouched. Run artifacts include the inventory and Trivy report for 30 days.

```bash
digest=sha256:6e3dd0891f44f6d884d2b996ec5803229f149b32dc8d6ee66da66b673a9fac4c
image=ghcr.io/mbuechner/ddbapi/ddbapi@$digest
identity=(--certificate-identity https://github.com/mbuechner/digestwerk/.github/workflows/delivery.yml@56b281c21174a277294ab227e365f2c596605792
          --certificate-oidc-issuer https://token.actions.githubusercontent.com
          --certificate-github-workflow-repository mbuechner/ddbapi)
cosign verify "${identity[@]}" "$image"
cosign verify-attestation "${identity[@]}" --type cyclonedx "$image"
gh workflow run ddbapi.yml --ref master -f digest="$digest"
gh workflow run rollback.yml --ref master
```

No approved test namespace was available. Live delivery ends at GHCR. OpenShift ImageStream import, deployment trigger, cluster rollback and live pod `imageID` remain untested.

## Base path / OpenShift route

Set `BASE_PATH=/app/ddbapi` when the proxy keeps that prefix. The service normalizes surrounding slashes, redirects the entry URL to its trailing-slash form (308) and keeps root routes available for proxies rewriting to `/`.

```bash
docker run --rm -p 127.0.0.1:8080:8080 -e BASE_PATH=/app/ddbapi ghcr.io/mbuechner/ddbapi/ddbapi:verified
```

If external OpenAPI URLs fail to load in the browser, check the target server's CORS settings.
