#!/bin/sh
# Checks offline that the layouts which should compile do, and work, and that each other form fails
# with exactly the errors in expected/. The compiler's full output is kept in target/errors/.
set -eu
cd "$(dirname "$0")"
export CARGO_TERM_COLOR=never
out=target/errors
mkdir -p "$out"

cargo check --offline --locked --all-targets
cargo test --offline --locked --lib
# A stored view, once `RecordQueue` is no longer `Send`, `Sync` or safe to unwind.
cargo test --offline --locked --lib --features c_unbounded

for form in c_stored_rc c_stored_arc c_stored_mut c_unbounded_send \
    q7_own_answers q7_own_held_set q7_steps; do
    full=$out/$form.txt
    if cargo check --offline --locked --all-targets --features "$form" >"$full" 2>&1; then
        echo "$form compiled, and should not have" >&2
        exit 1
    fi
    sed -n '/^error\[E/p' "$full" | LC_ALL=C sort >"$out/$form.errors"
    if ! diff "expected/$form.txt" "$out/$form.errors" >&2; then
        echo "$form failed, but not with the errors in expected/$form.txt; see $full" >&2
        exit 1
    fi
    echo "does not compile, as expected: $form"
    sed 's/^/    /' "$out/$form.errors"
done
