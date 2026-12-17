"""Build the local preview plugin and test the Rust pack reader, without starting or linking a game."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess

from native import audit, check, sha

LAB = Path(os.environ.get("AVATAR_LAB", Path.cwd()/"local"))
BASE = Path(os.environ.get("AVATAR_BASE", LAB/"payload"))
TOOL = Path(os.environ.get("AVATAR_RUST", LAB/"rust"))
SYSROOT = Path(os.environ.get("AVATAR_SYSROOT", LAB/"msvc-std"))
TEST = r'''
use std::io::Read;
mod reader {include!("classic_reader.rs");}
fn main() {
    let mut f = std::fs::File::open(std::env::args().nth(1).unwrap()).unwrap();
    let pack = reader::load(&mut |b| f.read(b).ok()).expect("wrong 313 pack");
    assert_eq!(&pack[0][..4], b"glTF");
    assert_eq!(&pack[3][120..124], &4096u32.to_le_bytes());
    assert!(reader::load(&mut |_| Some(0)).is_none());
    println!("Rust classic_reader OK");
}
'''


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("preview",type=Path)
    p.add_argument("--base",type=Path,default=BASE)
    p.add_argument("--rust",type=Path,default=TOOL)
    p.add_argument("--sysroot",type=Path,default=SYSROOT)
    p.add_argument("--cargo-home",type=Path,default=LAB/"mod-cargo")
    p.add_argument("--llvm-bin",type=Path,default=LAB/"qa/gpu/llvm/bin")
    p.add_argument("--reader-only",action="store_true")
    args = p.parse_args()
    root = args.preview.resolve()
    folder = root/"Models"
    info = audit(args.base, folder)
    tool = args.rust.resolve()
    guest = root/"Wardrobe"
    reader = guest/"viper-main/crates/viper-rt/src/classic_reader.rs"
    check(reader.is_file() and (tool/"bin/rustc.exe").is_file(), "missing guest source or compiler")
    dest = root/("reader-test" if args.reader_only else "build")
    dest.mkdir()
    env = {k:v for k,v in os.environ.items() if not k.upper().startswith(("RUST","CARGO_", "VIPER_", "LARP_", "VODKA_"))}
    linker = tool/"lib/rustlib/x86_64-pc-windows-gnu/bin"
    env.update(PATH=os.pathsep.join(map(str,[args.llvm_bin.resolve(),tool/"bin",linker,linker/"self-contained",env["PATH"]])),
               RUSTC=str(tool/"bin/rustc.exe"), CARGO_INCREMENTAL="0", CARGO_TARGET_DIR=str(dest/"target"),
               CARGO_HOME=str(args.cargo_home.resolve()), CARGO_NET_OFFLINE="true")
    def run(command, cwd=dest):
        subprocess.run(command,cwd=cwd,env=env,check=True)
    shutil.copyfile(reader,dest/"classic_reader.rs")
    (dest/"read.rs").write_text(TEST,"utf8")
    run([env["RUSTC"],"--edition=2021","-C","link-self-contained=yes","-C","codegen-units=1",
         "-C","linker=x86_64-w64-mingw32-clang","-C","link-arg=-lunwind","read.rs","-o","read.exe"])
    run([dest/"read.exe",folder/"Classic290.pack"])
    if args.reader_only:
        return
    flags = ["--sysroot",str(args.sysroot.resolve())]
    for arg in ["/NOENTRY","/NODEFAULTLIB","/DYNAMICBASE","/Brepro"]:
        flags += ["-C","link-arg="+arg]
    for path,name in [(root,"preview"),(Path.home(),"user"),(args.cargo_home.resolve(),"registry")]:
        flags += ["--remap-path-prefix="+str(path)+"="+name]
    env.update(CARGO_ENCODED_RUSTFLAGS="\x1f".join(flags))
    run([tool/"bin/cargo.exe","build","--offline","--locked","--release","--target",
         "x86_64-pc-windows-msvc","-j","1"],guest/"plugin")
    dll = dest/"target/x86_64-pc-windows-msvc/release/tifa_native.dll"
    body = dll.read_bytes()
    check(all(t in body for t in (b"TIFA READY", b"NATIVE_BOUND", b"CLASSIC mount"))
          and b"FLOW rig vertices=" not in body, "unexpected preview module markers")
    shutil.copyfile(dll,dest/"tifa_native.dll")
    print("Guest SHA256",sha(dll),"pack", info["pack_sha256"],"still requires linked image and paired host")


if __name__ == "__main__":
    main()
