#!/usr/bin/env python3
"""Official clean build, stamp, and byte-identity verification script for CoD4 cod4rad.exe.

Compiles every translation unit from src/ into an empty output directory using
pinned VC8 SP1 (14.00.50727.762), links cod4rad.exe normally, applies only the documented
PE build stamps (COFF TimeDateStamp, Debug TimeDateStamp, RSDS GUID/age) to a stamped copy,
and verifies literal SHA-256 and stamp-only equivalence against the reference binary.
Never executes any reference or produced executable.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
PROFILE = ROOT / "tools" / "build_profile.json"
DEFAULT_REF = Path(os.environ.get("COD4RAD_REFERENCE", ROOT.parent / "reference" / "original" / "bin" / "cod4rad.exe"))
DEFAULT_VC = Path(os.environ.get("COD4RAD_VC_DIR", ROOT / "external" / "vc7"))
DEFAULT_SDK = Path(os.environ.get("COD4RAD_PSDK_DIR", ROOT / "external" / "platformsdk"))

EXPECTED_CL_SHA256 = "71c93ca5bddc9b2816d0e053cac2b952f926f6b9321fab6b1ab6e8603621324c"
EXPECTED_LINK_SHA256 = "16beda175e8e83f45187c0cd18eed06d0ec26a401d0bbc3544074c57eeebaff5"
EXPECTED_REF_SIZE = 733184
EXPECTED_REF_SHA256 = "9180c33b6390bdf0f0f7f8abbeebf2c1f98cae54c7ad091060ef813e88e3b5f7"

RETAIL_COFF_TIMESTAMP = 0x46AFCD27
RETAIL_DEBUG_TIMESTAMP = 0x46AFCD27
RETAIL_RSDS_GUID = bytes.fromhex("e2cb703467d9e94c932780cc96ae2770")
RETAIL_RSDS_AGE = 1
RETAIL_PDB_PATH = r"C:\trees\cod3\cod3src\cod2rad\Release\cod2rad.pdb"

CREATION_FLAGS = 0x08000000 | 0x00004000
WARNING_RE = re.compile(r":\s*warning\s+[A-Z]+\d+\s*:", re.IGNORECASE)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def make_env(vc: Path, sdk: Path, temp_dir: Path) -> dict[str, str]:
    env = {
        k: v
        for k, v in os.environ.items()
        if k.upper() not in ("CL", "_CL_", "LINK", "_LINK_", "INCLUDE", "LIB", "LIBPATH")
    }
    env["INCLUDE"] = os.pathsep.join([str(vc / "include"), str(sdk / "Include")])
    env["LIB"] = os.pathsep.join([str(vc / "lib"), str(sdk / "Lib")])
    env["PATH"] = os.pathsep.join([str(vc / "bin"), str(vc.parent / "Common7/IDE"), env.get("PATH", "")])
    env["TMP"] = env["TEMP"] = str(temp_dir)
    return env


def run_hidden(command: list[str], cwd: Path, env: dict[str, str], timeout: int = 240) -> subprocess.CompletedProcess:
    cwd.mkdir(parents=True, exist_ok=True)
    return subprocess.run(
        command,
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        errors="replace",
        timeout=timeout,
        creationflags=CREATION_FLAGS,
        stdin=subprocess.DEVNULL,
    )


def parse_pe_stamp_locations(image: bytes) -> dict:
    """Locate allowed PE build-stamp byte ranges without external dependencies."""
    pe = struct.unpack_from("<I", image, 0x3C)[0]
    coff_ts_off = pe + 8
    checksum_off = pe + 24 + 64
    magic = struct.unpack_from("<H", image, pe + 24)[0]
    dd_off = pe + 24 + (96 if magic == 0x10B else 112)
    dbg_rva, dbg_size = struct.unpack_from("<II", image, dd_off + 6 * 8)
    nsec = struct.unpack_from("<H", image, pe + 6)[0]
    sec0 = pe + 24 + struct.unpack_from("<H", image, pe + 20)[0]

    def rva_to_off(rva: int) -> int | None:
        for i in range(nsec):
            vs, va, rs, rp = struct.unpack_from("<IIII", image, sec0 + i * 40 + 8)
            if va <= rva < va + max(vs, rs):
                return rp + rva - va
        return None

    allowed = set(range(coff_ts_off, coff_ts_off + 4)) | set(range(checksum_off, checksum_off + 4))
    dbg_ts_offs = []
    rsds_offs = []
    if dbg_rva:
        dbg_off = rva_to_off(dbg_rva)
        if dbg_off is not None:
            for k in range(dbg_size // 28):
                entry_off = dbg_off + k * 28
                dbg_ts_offs.append(entry_off + 4)
                allowed |= set(range(entry_off + 4, entry_off + 8))
                typ, _sz, _rva, ptr = struct.unpack_from("<IIII", image, entry_off + 12)
                if typ == 2 and image[ptr : ptr + 4] == b"RSDS":
                    rsds_offs.append(ptr + 4)
                    allowed |= set(range(ptr + 4, ptr + 24))
    return {
        "pe_off": pe,
        "coff_ts_off": coff_ts_off,
        "checksum_off": checksum_off,
        "dbg_ts_offs": dbg_ts_offs,
        "rsds_offs": rsds_offs,
        "allowed_offsets": allowed,
    }


def apply_documented_stamps(raw_image: bytes) -> tuple[bytes, int]:
    """Write only the documented PE metadata stamps into a copy of the linked image."""
    locs = parse_pe_stamp_locations(raw_image)
    out = bytearray(raw_image)
    struct.pack_into("<I", out, locs["coff_ts_off"], RETAIL_COFF_TIMESTAMP)
    struct.pack_into("<I", out, locs["checksum_off"], 0)
    for off in locs["dbg_ts_offs"]:
        struct.pack_into("<I", out, off, RETAIL_DEBUG_TIMESTAMP)
    for off in locs["rsds_offs"]:
        out[off : off + 16] = RETAIL_RSDS_GUID
        struct.pack_into("<I", out, off + 16, RETAIL_RSDS_AGE)
    changed = {i for i, (a, b) in enumerate(zip(raw_image, out)) if a != b}
    if not changed <= locs["allowed_offsets"]:
        raise RuntimeError("Stamp policy modified bytes outside allowed PE metadata fields")
    return bytes(out), len(changed)


def compare_with_reference(raw_image: bytes, ref_image: bytes) -> dict:
    """Reproduce pe_stamp_diff.py classification directly on the unstamped output."""
    if len(raw_image) != len(ref_image):
        return {
            "reference_size": len(ref_image),
            "candidate_size": len(raw_image),
            "differing_bytes": abs(len(raw_image) - len(ref_image)),
            "outside_stamp_fields": abs(len(raw_image) - len(ref_image)),
            "first_non_stamp_offsets": [],
            "verdict": "SIZE DIFFERS",
        }
    allowed = parse_pe_stamp_locations(ref_image)["allowed_offsets"]
    diff = [i for i in range(len(ref_image)) if ref_image[i] != raw_image[i]]
    bad = [i for i in diff if i not in allowed]
    return {
        "reference_size": len(ref_image),
        "candidate_size": len(raw_image),
        "differing_bytes": len(diff),
        "outside_stamp_fields": len(bad),
        "first_non_stamp_offsets": [hex(x) for x in bad[:20]],
        "verdict": "IDENTICAL (stamps only)" if not bad else "NOT IDENTICAL",
    }


def compile_tu(
    item: dict,
    vc: Path,
    sdk: Path,
    obj_root: Path,
) -> dict:
    rel = item["tu"]
    source = SRC / rel
    tu_dir = obj_root / Path(rel).with_suffix("")
    tu_dir.mkdir(parents=True, exist_ok=True)
    obj_path = tu_dir / (Path(rel).stem + ".obj")
    pdb_path = tu_dir / "compiler.pdb"
    log_path = tu_dir / "compile.log"
    command = [
        str(vc / "bin/cl.exe"),
        *item["flags"],
        "/I" + str(SRC),
        "/I" + str(SRC / "src/universal"),
        "/I" + str(source.parent),
        "/Fo" + str(obj_path),
        "/Fd" + str(pdb_path),
        str(source),
    ]
    result = run_hidden(command, tu_dir, make_env(vc, sdk, tu_dir), timeout=180)
    output_text = result.stdout + result.stderr
    log_path.write_text(
        "COMMAND " + subprocess.list2cmdline(command) + "\n" + output_text,
        encoding="utf-8",
    )
    warnings = [line.strip() for line in output_text.splitlines() if WARNING_RE.search(line)]
    return {
        "tu": rel,
        "source_sha256": sha256_file(source),
        "flags": item["flags"],
        "exit_code": result.returncode,
        "object": str(obj_path),
        "object_sha256": sha256_file(obj_path) if result.returncode == 0 and obj_path.is_file() else None,
        "log": str(log_path),
        "warning_count": len(warnings),
        "warnings": warnings,
        "output": output_text if result.returncode != 0 else "",
    }


def snapshot_sources() -> tuple[dict[str, str], str]:
    files = {
        p.relative_to(SRC).as_posix(): sha256_file(p)
        for p in sorted(SRC.rglob("*"))
        if p.is_file()
    }
    digest = sha256_bytes(json.dumps(files, sort_keys=True).encode("utf-8"))
    return files, digest


def prepare_empty_output(out_dir: Path, clean: bool) -> Path:
    resolved = out_dir.resolve()
    build_root = (ROOT / "build").resolve()
    if resolved.exists():
        if any(resolved.iterdir()):
            if not clean:
                raise RuntimeError(
                    f"Output directory is not empty: {resolved} (pass --clean or choose an empty directory)"
                )
            if resolved == build_root or not resolved.is_relative_to(build_root):
                raise RuntimeError(
                    f"Refusing to clean directory outside {build_root}: {resolved}"
                )
            shutil.rmtree(resolved)
    resolved.mkdir(parents=True, exist_ok=True)
    if any(resolved.iterdir()):
        raise RuntimeError(f"Output directory is not empty after preparation: {resolved}")
    return resolved


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out",
        type=Path,
        default=ROOT / "build" / "official",
        help="Output directory (must be empty unless --clean is used; default: build/official)",
    )
    parser.add_argument(
        "--clean",
        action="store_true",
        default=False,
        help="Remove existing contents of --out before building (restricted to build/*)",
    )
    parser.add_argument("--vc", type=Path, default=DEFAULT_VC, help="Path to VC8 SP1 Vc7 directory")
    parser.add_argument("--sdk", type=Path, default=DEFAULT_SDK, help="Path to Platform SDK 2003 R2 directory")
    parser.add_argument("--ref", type=Path, default=DEFAULT_REF, help="Optional path to reference cod4rad.exe")
    parser.add_argument("--jobs", type=int, default=3, help="Parallel compiler workers (default: 3, max: 3)")
    parser.add_argument("--show-warnings", action="store_true", help="Print every compiler warning line")
    args = parser.parse_args()

    jobs = max(1, min(3, args.jobs))
    vc = args.vc.resolve()
    sdk = args.sdk.resolve()
    cl_path = vc / "bin/cl.exe"
    link_path = vc / "bin/link.exe"
    if sha256_file(cl_path) != EXPECTED_CL_SHA256:
        raise RuntimeError(f"cl.exe SHA-256 mismatch: {cl_path}")
    if sha256_file(link_path) != EXPECTED_LINK_SHA256:
        raise RuntimeError(f"link.exe SHA-256 mismatch: {link_path}")

    profile = json.loads(PROFILE.read_text(encoding="utf-8"))
    sources = profile["sources"]
    out_dir = prepare_empty_output(args.out, clean=args.clean)
    obj_root = out_dir / "objects"
    link_dir = out_dir / "link"
    obj_root.mkdir(parents=True, exist_ok=True)
    link_dir.mkdir(parents=True, exist_ok=True)

    started_utc = datetime.datetime.now(datetime.timezone.utc).isoformat()
    t0 = time.monotonic()
    src_before, src_sha_before = snapshot_sources()

    print(f"Compiling {len(sources)} translation units into empty {out_dir} (jobs={jobs})...", flush=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
        records = list(pool.map(lambda item: compile_tu(item, vc, sdk, obj_root), sources))

    src_after, src_sha_after = snapshot_sources()
    if src_before != src_after:
        raise RuntimeError("src/ changed during clean build")

    failed = [r for r in records if r["exit_code"] != 0]
    total_warnings = sum(r["warning_count"] for r in records)
    warned_tus = [r for r in records if r["warning_count"] > 0]
    if args.show_warnings:
        for r in warned_tus:
            for line in r["warnings"]:
                print(f"  WARN [{r['tu']}] {line}", flush=True)
    print(
        f"Compiled {len(records) - len(failed)}/{len(records)} TUs "
        f"({total_warnings} warnings across {len(warned_tus)} TUs).",
        flush=True,
    )
    if failed:
        for r in failed:
            print(f"COMPILE FAILED: {r['tu']} (rc={r['exit_code']})\n{r['output'][-4000:]}", file=sys.stderr, flush=True)
        return 1

    rsp_path = link_dir / "objects.rsp"
    rsp_path.write_text("\n".join(f'"{r["object"]}"' for r in records) + "\n", encoding="utf-8")
    raw_exe = link_dir / "cod4rad.exe"
    map_path = link_dir / "cod4rad.map"
    pdb_path = link_dir / "cod4rad.pdb"
    link_cmd = [
        str(link_path),
        "/nologo",
        "/INCREMENTAL:NO",
        "/MACHINE:X86",
        "/BASE:0x400000",
        "/DEBUG",
        profile["link_optimization"],
        "/SUBSYSTEM:CONSOLE,4.00",
        "/STACK:2097152,4096",
        "/FILEALIGN:4096",
        "/TSAWARE:NO",
        "/MANIFEST:NO",
        "/OUT:" + str(raw_exe),
        "/MAP:" + str(map_path),
        "/PDB:" + str(pdb_path),
        "/PDBALTPATH:" + RETAIL_PDB_PATH,
        "@" + str(rsp_path),
        "winmm.lib",
        "kernel32.lib",
        "user32.lib",
        "gdi32.lib",
        "/LARGEADDRESSAWARE",
        "/FIXED",
    ]
    link_res = run_hidden(link_cmd, link_dir, make_env(vc, sdk, link_dir), timeout=240)
    (link_dir / "link.log").write_text(
        "COMMAND " + subprocess.list2cmdline(link_cmd) + "\n" + link_res.stdout + link_res.stderr,
        encoding="utf-8",
    )
    if link_res.returncode != 0 or not raw_exe.is_file():
        print(f"LINK FAILED (rc={link_res.returncode}):\n{(link_res.stdout + link_res.stderr)[-4000:]}", file=sys.stderr, flush=True)
        return 1

    raw_bytes = raw_exe.read_bytes()
    raw_sha = sha256_bytes(raw_bytes)
    stamped_bytes, stamp_bytes_changed = apply_documented_stamps(raw_bytes)
    stamped_exe = link_dir / "cod4rad_stamped.exe"
    stamped_exe.write_bytes(stamped_bytes)
    stamped_sha = sha256_bytes(stamped_bytes)
    exact_match = (len(stamped_bytes) == EXPECTED_REF_SIZE) and (stamped_sha == EXPECTED_REF_SHA256)

    ref_comparison = None
    if args.ref and args.ref.is_file():
        ref_bytes = args.ref.read_bytes()
        if sha256_bytes(ref_bytes) != EXPECTED_REF_SHA256:
            raise RuntimeError(f"Reference binary SHA-256 mismatch: {args.ref}")
        ref_comparison = compare_with_reference(raw_bytes, ref_bytes)

    elapsed = round(time.monotonic() - t0, 2)
    receipt = {
        "schema": "cod4rad.official_build.v1",
        "started_utc": started_utc,
        "finished_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "seconds": elapsed,
        "clean_empty_output": True,
        "output_dir": str(out_dir),
        "source_tree_sha256": src_sha_before,
        "source_file_count": len(src_before),
        "compiler_sha256": EXPECTED_CL_SHA256,
        "linker_sha256": EXPECTED_LINK_SHA256,
        "compiled_tus": len(records),
        "total_warnings": total_warnings,
        "warnings_by_tu": {r["tu"]: r["warnings"] for r in warned_tus},
        "raw_executable": str(raw_exe),
        "raw_size": len(raw_bytes),
        "raw_sha256": raw_sha,
        "stamped_executable": str(stamped_exe),
        "stamped_size": len(stamped_bytes),
        "stamped_sha256": stamped_sha,
        "expected_sha256": EXPECTED_REF_SHA256,
        "stamp_bytes_changed": stamp_bytes_changed,
        "reference_comparison": ref_comparison,
        "identical": exact_match and (ref_comparison is None or ref_comparison["outside_stamp_fields"] == 0),
        "output_executed": False,
    }
    receipt_path = out_dir / "BUILD_RECEIPT.json"
    receipt_path.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")

    print(f"LINKED {len(raw_bytes)} bytes in {elapsed}s", flush=True)
    print(f"RAW SHA-256     : {raw_sha}", flush=True)
    print(f"STAMPED SHA-256 : {stamped_sha}", flush=True)
    print(f"EXPECTED SHA-256: {EXPECTED_REF_SHA256}", flush=True)
    if ref_comparison is not None:
        print(
            f"REF COMPARE     : sizes {ref_comparison['reference_size']} {ref_comparison['candidate_size']} | "
            f"differing bytes {ref_comparison['differing_bytes']} | "
            f"outside stamp fields {ref_comparison['outside_stamp_fields']} | "
            f"{ref_comparison['verdict']}",
            flush=True,
        )
    print("RESULT          : " + ("IDENTICAL (stamps only)" if receipt["identical"] else "NOT IDENTICAL"), flush=True)
    print(f"RECEIPT         : {receipt_path}", flush=True)
    return 0 if receipt["identical"] else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        print("ERROR: " + str(exc), file=sys.stderr, flush=True)
        sys.exit(1)
