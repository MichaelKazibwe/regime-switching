"""Retire explicitly recorded failed pilot image tags after a healthy replacement."""

import argparse
from datetime import datetime, timezone
from pathlib import Path
import re
import subprocess

from research_publisher import docker_command
from strategy_integrity import file_hash, strict_json
from strategy_receipts import atomic_json

DIGEST = re.compile(r"sha256:[0-9a-f]{64}")
TAG = re.compile(r"regime-pilot(?:-qa)?:[a-zA-Z0-9][a-zA-Z0-9_.-]{0,127}")
LOCAL_CONTAINER = "regime-pilot-local-pilot-1"


def retire(queue, *, apply=False, invoke=None):
    """Dry-run by default; Docker's non-forced removal is the final guard."""
    queue = Path(queue)
    if queue.is_symlink():
        raise ValueError("Retirement queue must be a regular local file")
    queue_hash = file_hash(queue)
    spec = strict_json(queue)
    if file_hash(queue) != queue_hash:
        raise ValueError("Retirement queue changed during validation")
    receipt = strict_json(queue.parent / "rollout.json")
    replacement, rollback = receipt["image"],receipt["previous_image"]
    source = receipt["source_commit"]
    if (receipt["status"] != "PASSED_LOCAL_ROLLOUT" or receipt["ready"] is not True
            or replacement == rollback or not all(DIGEST.fullmatch(i) for i in (replacement,rollback))
            or not re.fullmatch(r"[0-9a-f]{40}",source)):
        raise ValueError("A qualified replacement and distinct rollback digest are required")

    if invoke is None:
        def invoke(*args):
            return subprocess.run(docker_command()+list(args), text=True, capture_output=True,
                                  timeout=45, check=True).stdout.strip()

    def image_id(ref):
        return invoke("image","inspect",ref,"--format","{{.Id}}")

    def require_replacement():
        live = invoke("inspect",LOCAL_CONTAINER,"--format","{{.Image}} {{.State.Running}} {{.State.Health.Status}}")
        if live != f"{replacement} true healthy" or image_id(rollback) != rollback:
            raise ValueError("Running pilot is not the healthy qualified replacement or rollback image is unavailable")

    entries = spec["failed_images"]
    if not isinstance(entries,list) or len(entries)>100:
        raise ValueError("Bounded explicit retirement list required")
    seen = set()
    for entry in entries:
        tag,digest = entry["tag"],entry["image"]
        if (not TAG.fullmatch(tag) or not DIGEST.fullmatch(digest) or tag in seen
                or digest in (replacement,rollback) or not entry.get("failure_evidence")
                or entry["corrected_by"] != source):
            raise ValueError("Malformed, uncorrected or protected retirement entry")
        seen.add(tag)

    require_replacement()
    known = set(invoke("image","ls","--format","{{.Repository}}:{{.Tag}}").splitlines())
    rows = []
    for entry in entries:
        tag,digest = entry["tag"],entry["image"]
        if tag not in known:
            status = "ALREADY_ABSENT"
        elif image_id(tag) != digest:
            status = "TAG_DIGEST_CHANGED"
        elif invoke("ps","-aq","--filter",f"ancestor={digest}"):
            status = "HELD_BY_CONTAINER"
        elif apply:
            require_replacement()
            if image_id(tag) != digest:
                status = "TAG_DIGEST_CHANGED"
            else:
                invoke("image","rm",tag)
                status = "RETIRED"
        else:
            status = "ELIGIBLE"
        rows.append(dict(tag=tag,image=digest,status=status))
    return dict(queue_sha256=queue_hash,checked_at=datetime.now(timezone.utc).isoformat(),replacement=replacement,
                rollback=rollback,apply=apply,images=rows)


def run_local(root):
    directory = Path(root) / "var/pilot-maintenance"
    queue = directory / "retirements.json"
    if not queue.is_file():
        return
    latest = directory / "latest-retirement.json"
    previous = strict_json(latest) if latest.is_file() else {}
    if (previous.get("queue_sha256") == file_hash(queue)
            and all(row["status"] in {"ALREADY_ABSENT","RETIRED","TAG_DIGEST_CHANGED"} for row in previous["images"])):
        return
    record = retire(queue,apply=True)
    if any(row["status"] == "RETIRED" for row in record["images"]):
        atomic_json(directory/"last-retirement-change.json",record)
    atomic_json(latest,record)


if __name__ == "__main__":
    import json
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--queue",type=Path,default=Path("var/pilot-maintenance/retirements.json"))
    parser.add_argument("--apply",action="store_true")
    args = parser.parse_args()
    result = retire(args.queue,apply=args.apply)
    if args.apply:
        atomic_json(args.queue.parent/"latest-retirement.json",result)
    print(json.dumps(result,indent=2))
