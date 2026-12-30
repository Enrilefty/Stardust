// Chooses the built-in network, and compiles Fathom, the Syzygy tablebase prober, when the `syzygy`
// feature is on.
//
// STARDUST_NET=/path/to/v5.nnue builds in that network instead of nets/stardust.nnue: version 5's
// file is over GitHub's 100 MB limit, so it is not in the repository. STARDUST_NAME is the name
// the engine then gives itself.
fn main() {
    let set = |name: &str| std::env::var(name).ok().filter(|v| !v.is_empty());
    let root = std::env::var("CARGO_MANIFEST_DIR").unwrap();
    let net = set("STARDUST_NET").unwrap_or_else(|| format!("{root}/nets/stardust.nnue"));
    let name = set("STARDUST_NAME")
        .unwrap_or_else(|| format!("Stardust {}", std::env::var("CARGO_PKG_VERSION").unwrap()));
    println!("cargo:rustc-env=NET_FILE={net}");
    println!("cargo:rustc-env=ENGINE_NAME={name}");
    println!("cargo:rerun-if-changed={net}");
    println!("cargo:rerun-if-env-changed=STARDUST_NET");
    println!("cargo:rerun-if-env-changed=STARDUST_NAME");
    println!("cargo:rerun-if-changed=fathom");
    #[cfg(feature = "syzygy")]
    {
        let mut build = cc::Build::new();
        build.file("fathom/tbprobe.c").include("fathom").opt_level(3).warnings(false);
        if std::env::var("CARGO_CFG_TARGET_OS").as_deref() == Ok("macos") {
            build.flag("-mmacosx-version-min=11.0"); // the version Rust links for
        }
        if std::env::var("CARGO_CFG_TARGET_ENV").as_deref() == Ok("msvc") {
            build.flag("/std:c11").flag("/experimental:c11atomics");
        }
        build.compile("fathom");
    }
}
