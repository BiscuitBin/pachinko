# pachinko

`pachinko` will serve `libpachinko`'s queue over HTTP/JSON and supply its real effects.
Today the binary prints `pachinko <version>` and exits; nothing is served.

```console
cargo run -p pachinko --locked
```

- [HTTP API](../../docs/reference/http-api.md): HTTP design.
- [Configuration](../../docs/reference/configuration.md): service flags.
- [Decision 0019](../../docs/decisions/0019-service-runtime-tokio-and-http.md): service
  runtime.
- [API reference](https://biscuitbin.github.io/pachinko/pachinko/).

Not published on crates.io. Licensed under [Apache-2.0](../../LICENSE).
