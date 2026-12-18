"""Replay Digestwerk policy against two signed DDBapi images, isolated from GHCR writes."""

import json
import os
import tempfile
import time
from contextlib import ExitStack
from pathlib import Path

from delivery.audit import Inspector, smoke
from delivery.cluster import RolloutFailure
from delivery.publish import reconcile
from delivery.tools import Registry, run
from tests.registry_acceptance import FixedDatabase, PodCluster, REGISTRY, local_http
from tests.test_delivery import MemoryIssues


class DDBapiPod(PodCluster):
    def wait_ready(self, value):
        # Also checks the pod's local imageID against the manifest config.
        assert self.running() == {value}
        path = "/health/missing" if value == self.bad_probe else "/health"
        for _ in range(12):
            try:
                with local_http("http://" + self.address + path, timeout=2) as response:
                    if response.status == 200 and response.read() == b"OK":
                        return
            except OSError:
                time.sleep(0.25)
        raise RolloutFailure(f"Readiness failed for {value} on {path}")


def exercise(registry, pod):
    source = Registry("ghcr.io/mbuechner/ddbapi/ddbapi")
    base, patch = os.environ["BASE"], os.environ["PATCH"]
    for value, version in [(base, "6.17.1"), (patch, "6.17.2")]:
        Inspector(source, Path.cwd(), f"pkg:npm/qs@{version}", [], print).verify(value)
        run("regctl", "image", "copy", source.ref(value), registry.image + ":" + version)
        assert registry.lookup(version) == value
        print(f"Verified signature, signed CycloneDX and qs {version} for {value}")

    feed, issues = FixedDatabase(), MemoryIssues()

    def deliver(value):
        def approve(target):
            ref = registry.ref(target)
            run("podman", "pull", "--tls-verify=false", ref)
            smoke("podman", ref, 8080, "/health", uid=54321)

        problems = reconcile(value, registry, pod, feed, approve, lambda: True, log=print)
        issues.sync(problems, "http://localhost/drill")
        return problems

    assert not deliver(base)
    feed.blocked = patch
    for attempt in range(3):
        problems = deliver(patch)
        assert any("TEST-001" in problem for problem in problems)
        assert registry.lookup("rolling") == base and pod.running() == {base}
        assert issues.writes == ["POST"]
        print(f"Fixture HIGH #{attempt + 1}: one incident, rolling={base}")

    feed.blocked = None
    assert not deliver(patch)
    assert issues.issue["state"] == "closed"
    assert pod.running() == {patch}
    healthy_id = registry.config_digest(patch)

    # Reuse the other signed image and fail its deployment probe only in this pod.
    pod.bad_probe = base
    problems = deliver(base)
    assert any("/health/missing" in problem for problem in problems)
    assert pod.attempts == [base, patch, base, patch]
    assert registry.lookup("withdrawn-" + base[7:]) == base
    assert deliver(base) and pod.attempts == [base, patch, base, patch]
    assert registry.lookup("rolling") == patch and pod.running() == {patch}
    pod.wait_ready(patch)
    image_id = json.loads(run("podman", "inspect", pod.container))[0]["Image"]
    assert image_id.removeprefix("sha256:") == healthy_id[7:]
    version = run("podman", "exec", pod.container, "node", "-p", "require('qs/package.json').version")
    assert version == "6.17.2"
    print(f"Restored rolling={patch} pod={pod.pod} imageID={healthy_id} /health=200 qs={version}")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as work, ExitStack() as cleanup:
        cid = run("podman", "run", "-d", "-p", "127.0.0.1::5000", REGISTRY)
        cleanup.callback(run, "podman", "rm", "-f", "-v", cid)
        host = run("podman", "port", cid, "5000/tcp").splitlines()[0]
        assert host.startswith("127.0.0.1:")
        os.environ["REGCTL_CONFIG"] = str(Path(work) / "regctl.json")
        run("regctl", "registry", "set", host, "--tls", "disabled")
        registry = Registry(host + "/drill/ddbapi")
        pod = DDBapiPod(registry)
        cleanup.callback(pod.stop)
        exercise(registry, pod)
