#!/bin/sh
# CI helper for the cached Rust toolchain.
#
# Subcommands:
#   image-os    Print the runner image OS label (for cache keys).
#   cache-env   Print image-os, toolchain-dir and toolchain-hash for GITHUB_OUTPUT.
#   prune       Remove share/doc and share/man from the pinned toolchain (CI only).
#   verify      Prove pinned toolchain and components offline; on failure, delete,
#               reinstall via `just install-toolchain`, prune, and prove again.
#               Deletion refuses to run unless GITHUB_ACTIONS is true.
set -eu

require_github_actions() {
    if [ "${GITHUB_ACTIONS:-}" != 'true' ]; then
        printf 'ci-toolchain: refusing to delete or prune toolchain outside GITHUB_ACTIONS=true\n' >&2
        exit 2
    fi
}

toolchain_info() {
    rustup_home="${RUSTUP_HOME:-$HOME/.rustup}"
    pin=$(sed -n 's/^channel = "\(.*\)"$/\1/p' rust-toolchain.toml)
    if [ -z "$pin" ]; then
        printf 'ci-toolchain: could not read channel from rust-toolchain.toml\n' >&2
        exit 1
    fi
    host=$(cd / && RUSTUP_AUTO_INSTALL=0 rustc -vV 2>/dev/null | sed -n 's/^host: //p' || true)
    if [ -z "$host" ]; then
        case "$(uname -s):$(uname -m)" in
            Linux:x86_64) host='x86_64-unknown-linux-gnu' ;;
            Linux:aarch64) host='aarch64-unknown-linux-gnu' ;;
            Darwin:arm64) host='aarch64-apple-darwin' ;;
            Darwin:x86_64) host='x86_64-apple-darwin' ;;
            *) printf 'ci-toolchain: could not determine Rust host triple\n' >&2; exit 1 ;;
        esac
    fi
    tc_name="${pin}-${host}"
    tc_dir="${rustup_home}/toolchains/${tc_name}"
    tc_hash="${rustup_home}/update-hashes/${tc_name}"
}

print_image_os() {
    image_os="${ImageOS:-}"
    if [ -z "$image_os" ] && [ -f /etc/os-release ]; then
        os_id=$(sed -n 's/^ID=//p' /etc/os-release | tr -d '"' | head -n 1)
        os_ver=$(sed -n 's/^VERSION_ID=//p' /etc/os-release | tr -d '"' | head -n 1)
        [ -n "$os_id" ] && [ -n "$os_ver" ] && image_os="${os_id}-${os_ver}"
    fi
    [ -n "$image_os" ] || image_os=$(uname -s)
    printf '%s\n' "$image_os"
}

cache_env() {
    toolchain_info
    printf 'image-os=%s\n' "$(print_image_os)"
    printf 'toolchain-dir=%s\n' "$tc_dir"
    printf 'toolchain-hash=%s\n' "$tc_hash"
}

prove_toolchain() {
    RUSTUP_AUTO_INSTALL=0 just check-toolchain || return 1
    RUSTUP_AUTO_INSTALL=0 rustc --version || return 1
    RUSTUP_AUTO_INSTALL=0 cargo --version || return 1
    RUSTUP_AUTO_INSTALL=0 rustfmt --version || return 1
    RUSTUP_AUTO_INSTALL=0 clippy-driver --version || return 1
    RUSTUP_AUTO_INSTALL=0 rustdoc --version || return 1
    sysroot=$(RUSTUP_AUTO_INSTALL=0 rustc --print sysroot) || return 1
    version_out=$(RUSTUP_AUTO_INSTALL=0 rustc -vV) || return 1
    active_host=$(printf '%s\n' "$version_out" | sed -n 's/^host: //p')
    [ -n "$sysroot" ] && [ -n "$active_host" ] || return 1
    "$sysroot/lib/rustlib/$active_host/bin/llvm-profdata" --version || return 1
}

[ "$#" -eq 1 ] || { printf 'Usage: ci-toolchain.sh <image-os|cache-env|prune|verify>\n' >&2; exit 2; }

case "$1" in
    image-os)
        print_image_os
        ;;
    cache-env)
        cache_env
        ;;
    prune)
        require_github_actions
        toolchain_info
        rm -rf "$tc_dir/share/doc" "$tc_dir/share/man"
        ;;
    verify)
        if prove_toolchain; then
            exit 0
        fi
        require_github_actions
        printf 'ci-toolchain: restored toolchain failed proof; deleting and reinstalling\n' >&2
        toolchain_info
        rustup toolchain uninstall "$tc_name" || true
        rm -rf "$tc_dir" "$tc_hash"
        just install-toolchain
        rm -rf "$tc_dir/share/doc" "$tc_dir/share/man"
        prove_toolchain
        ;;
    *)
        printf 'ci-toolchain: unknown subcommand: %s\n' "$1" >&2
        exit 2
        ;;
esac
