"""Shared write receipts for Living Pen JSON exporters.

Every approved write prints one JSON receipt (path, bytes, sha256); a missing approval prints
what would be written instead of exiting silently. No file is created without approval.
"""
import hashlib
import json
from pathlib import Path


def approval_needed(out, capability):
    print(json.dumps({'ok': False, 'status': 'approval_required', 'capability': capability,
                      'would_write': str(out), 'hint': 'rerun with --approve-write after explicit approval'},
                     ensure_ascii=False))
    return 3


def write_json_receipt(out, data, capability, indent=None, **extra):
    """Exclusive-create JSON write, then print and return the receipt."""
    out = Path(out)
    text = json.dumps(data, ensure_ascii=False, indent=indent)
    with out.open('x', encoding='utf8') as f:
        f.write(text)
    raw = out.read_bytes()
    receipt = dict(ok=True, capability=capability, output=str(out), bytes=len(raw),
                   sha256=hashlib.sha256(raw).hexdigest(), **extra)
    print(json.dumps(receipt, ensure_ascii=False))
    return receipt
