# Rust checks, 2027-01-01

The offline analyzer is a single Rust binary. Compile all targets with warnings denied, including dead code and unused crate dependencies. Run Clippy and formatting through the same pinned toolchain locally and in CI. Revisit export analysis when we introduce a library with public APIs.
