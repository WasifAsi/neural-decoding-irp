"""CHECK: what is inside one MATLAB v7.3 (.mat / HDF5) file?

Supports research-log entry "2026-12-08 — Look inside the data files".
Prints the tree of groups and datasets (shape, dtype, MATLAB class), small values, and
follows the first object reference of each cell array. Generic HDF5 walker; it does not
use irp.data because it is meant for files whose layout is not known yet.

Usage:
    python scripts/checks/inspect_mat.py                 # first Chewie session
    python scripts/checks/inspect_mat.py path/to/file.mat
"""
import sys
from pathlib import Path

import h5py
import numpy as np

from irp.paths import load_paths

MAX_CHILDREN = 40


def describe_ref(f, ref):
    """Follow one MATLAB object reference and describe what it points to."""
    try:
        obj = f[ref]
    except Exception as e:  # noqa: BLE001
        return f"<bad ref: {e}>"
    if isinstance(obj, h5py.Dataset):
        mcls = obj.attrs.get("MATLAB_class", b"").decode() if obj.attrs.get("MATLAB_class") is not None else ""
        text = ""
        if mcls == "char" and obj.size < 200:
            text = " = '" + "".join(chr(c) for c in np.array(obj).ravel()) + "'"
        return f"Dataset shape={obj.shape} dtype={obj.dtype} class={mcls}{text}"
    return f"Group keys={list(obj.keys())[:MAX_CHILDREN]}"


def walk(f, node, indent=0):
    pad = "  " * indent
    for i, (name, obj) in enumerate(node.items()):
        if i >= MAX_CHILDREN:
            print(f"{pad}... ({len(node) - MAX_CHILDREN} more)")
            break
        if name == "#refs#":
            print(f"{pad}#refs# (internal storage, {len(obj)} items) - skipped")
            continue
        if isinstance(obj, h5py.Group):
            print(f"{pad}[G] {name}  attrs={dict(obj.attrs)}")
            walk(f, obj, indent + 1)
        else:
            mcls = obj.attrs.get("MATLAB_class")
            mcls = mcls.decode() if isinstance(mcls, bytes) else mcls
            line = f"{pad}[D] {name}  shape={obj.shape} dtype={obj.dtype} class={mcls}"
            if obj.dtype == h5py.ref_dtype and obj.size > 0:
                first = obj[()].ravel()[0]
                line += f"\n{pad}     first ref -> {describe_ref(f, first)}"
            elif obj.size and obj.size <= 10 and obj.dtype.kind in "fiu":
                line += f"  values={np.array(obj).ravel().tolist()}"
            print(line)


def main():
    if len(sys.argv) > 1:
        path = Path(sys.argv[1])
    else:
        root = load_paths()["data_root"]
        path = sorted(root.rglob("Chewie_*.mat"))[0]
    print(f"FILE: {path}  ({path.stat().st_size / 1e6:.1f} MB)\n")
    with h5py.File(path, "r") as f:
        walk(f, f)


if __name__ == "__main__":
    main()
