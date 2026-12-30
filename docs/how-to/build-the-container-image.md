---
title: "Build the container image"
kind: "how-to"
audience: [contributor, maintainer, operator, agent]
canonical_for: [container_image_workflow]
requires: []
---

# Build the container image

Building the image needs a running Docker daemon, and the network for the first build. The
build targets `linux/amd64`; other host architectures need Docker's emulation.

```console
just image
docker run --rm pachinko:dev
```

The container prints `pachinko <version>` and exits 0. The image contains no shell, so you
cannot open one in it.

If the build fails with `Rust base image mismatch`, the `Dockerfile`'s `rust` tag and
`rust-toolchain.toml` disagree. Update the tag, its digest and `rust-toolchain.toml`
together, and `rust-version` in `Cargo.toml` when the minor version changes.

CI builds and runs the image on every pull request and publishes none
([decision 0015](../decisions/0015-container-image.md)).
