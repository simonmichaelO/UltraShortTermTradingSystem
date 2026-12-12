"""Exact native storage-adapter source over simulated faults and host scratch files.

No MT5/terminal or broker access. No compile or run of TickframeFoundation.mq5.
Host filesystem evidence is NOT Windows/MT5 durability, locking or latency proof.
"""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import zlib

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "Stage2CheckpointCodec"))
import check_checkpoint_codec as codec
native = codec.native
HEADER = codec.EA / "Include/USTS/Recovery/UstsCheckpointStore.mqh"
INCLUDE = r"#include <USTS\Recovery\UstsCheckpointCodec.mqh>"
CALLS = codec.CALLS | {
    "UstsS2StoreScopeValid", "UstsS2StoreName", "UstsS2StoreRecordFits", "UstsS2StoreClose",
    "UstsS2StoreReadText", "UstsS2SaveCheckpoint", "UstsS2LoadCheckpoint", "ResetLastError",
    "GetLastError", "FileClose", "FileOpen", "FileSize", "FileReadString", "FileIsExist",
    "FileWriteString", "FileFlush", "FileMove",
}
MUTATIONS = [
    ("export success on write error", "if(!wrote || !flushed || !closed)", "if((!wrote || !flushed || !closed) && false)"),
    ("skip candidate conflict checks", "!UstsS2StoreRecordFits(known, c)", "false"),
    ("ignore partial quarantine on load", "if(FileIsExist(partial, 0))", "if(false)"),
    ("accept wrong filename generation", "candidate.generation != generation", "false"),
    ("keep stale load output", "UstsS2InitCheckpoint(c);\n   if(!UstsS2StoreScopeValid", "if(!UstsS2StoreScopeValid"),
    ("ignore final readback mismatch", "if(readback != text) return(USTS_S2_STORE_CONTENT_FAILED);\n   verified_generation", "if(false) return(USTS_S2_STORE_CONTENT_FAILED);\n   verified_generation"),
    ("ignore read-close error", "if(!read_ok || !closed)", "if(!read_ok || (!closed && false))"),
    ("ignore load generation floor", "if(generation < known.minimum_generation)", "if(false)"),
]


def load():
    codec.load()  # validates exact codec and recovery dependencies
    probe = (HERE / "UstsCheckpointStoreCompile.mq5").read_text()
    native.check_source(probe, [
        '#property description "Tickframe storage header type-check only; never attach or execute in MT5."',
        r"#include <USTS\Recovery\UstsCheckpointStore.mqh>"], {"OnStart"})
    header = HEADER.read_text()
    native.check_source(header, ["#ifndef USTS_S2_CHECKPOINT_STORE_MQH",
        "#define USTS_S2_CHECKPOINT_STORE_MQH", INCLUDE, "#endif"], CALLS)
    if header.count(INCLUDE) != 1:
        raise AssertionError("Expected one codec include")
    dependency = codec.HEADER.read_text().replace(codec.RECOVERY_INCLUDE,
        (codec.EA / "Include/USTS/Recovery/UstsRecoveryState.mqh").read_text(), 1)
    source = header.replace(INCLUDE, dependency, 1)
    shim = native.CPP_SHIM + '\nstring IntegerToString(const long v) { return std::to_string(v); }\n'
    return shim, source


def compile_source(source, cxx, directory, name):
    cpp = directory / (name + ".cpp")
    exe = directory / name
    cpp.write_text(source)
    result = subprocess.run([cxx,"-std=c++17","-Wall","-Wextra","-Werror","-pedantic",
        "-Wno-unused-parameter","-fsanitize=undefined","-fno-sanitize-recover=undefined",
        str(cpp),"-o",str(exe)],text=True,capture_output=True,timeout=45)
    if result.returncode:
        raise AssertionError(result.stderr)
    return exe


def run(exe, *args, ok=True):
    result = subprocess.run([str(exe), *args],capture_output=True,text=True,timeout=10)
    if result.stderr or (result.returncode != (0 if ok else 1)):
        raise AssertionError(f"Unexpected host result: {result.returncode}\n{result.stdout}\n{result.stderr}")
    return result.stdout.strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cxx",default="g++")
    args = parser.parse_args()
    shim, source = load()
    memory = (HERE/"memory_file_shim.hpp").read_text()
    tests = (HERE/"store_faults.cpp").read_text()
    with TemporaryDirectory(prefix="tickframe-store-") as folder:
        temp=Path(folder)
        exe=compile_source(shim+memory+source+tests,args.cxx,temp,"faults")
        output=run(exe)
        expected="CHECKPOINT_STORE_FAULTS 198 checked; 0 failed"
        if output!=expected:
            raise AssertionError(f"Expected {expected!r}, got {output!r}")
        print(f"Simulated file faults, exact native adapter source: {output}")
        for label, old, new in MUTATIONS:
            if source.count(old)!=1:
                raise AssertionError(f"{label}: mutation anchor is not unique")
            exe=compile_source(shim+memory+source.replace(old,new,1)+tests,args.cxx,temp,"mutant")
            output=run(exe,ok=False)
            if "FAILED " not in output:
                raise AssertionError(f"{label}: no assertion detected mutation")
        root=temp/"files";root.mkdir()
        host=(HERE/"host_file_shim.hpp").read_text().replace("HOST_ROOT",json.dumps(str(root)))
        exe=compile_source(shim+host+source+(HERE/"store_host_check.cpp").read_text(),args.cxx,temp,"host")
        print(run(exe,"write"));print(run(exe,"read"))  # distinct closed processes
        old=root/"tickframe_cp_fixture-account_demo_1.cp"
        final=root/"tickframe_cp_fixture-account_demo_2.cp"
        partial=root/"tickframe_cp_fixture-account_demo_2.part"
        old_bytes=old.read_bytes();saved=final.read_bytes()
        prefix=b"TFCP1|fixture-account|demo|2|100|10000|15000|1|1|"
        if saved!=prefix+str(zlib.adler32(prefix)).encode()+b"\n":
            raise AssertionError("Host file does not match independent golden bytes")
        for end in range(len(saved)):
            final.write_bytes(saved[:end]);run(exe,"read",ok=False)
        final.write_bytes(saved);partial.write_bytes(b"torn");run(exe,"read",ok=False)
        partial.unlink();final.unlink();run(exe,"read",ok=False)
        if old.read_bytes()!=old_bytes:
            raise AssertionError("Older immutable file changed")
        print(f"HOST_STORE rejection checks: {len(saved)} truncations, ambiguous partial, missing exact generation; old bytes unchanged")
    print(f"CHECKPOINT_STORE mutations caught {len(MUTATIONS)}/{len(MUTATIONS)}; NOT MetaEditor/Windows durability evidence")


if __name__=="__main__":
    main()
