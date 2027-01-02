//// The routes of docs/reference/http-api.md, "Routes". They are found in the raw
//// path, before anything is decoded, so that an encoded slash in a name or an id
//// moves no boundary (docs/decisions/0030-record-names-and-put-route.md).

import gleam/bool
import gleam/result

/// What is raw here is for pachinko/wire to decode and to check.
pub type Route {
  Health
  Ready
  ReadLease(raw_consumer_id: String)
  WithBody(route: BodyRoute)
}

/// A route that reads a body.
pub type BodyRoute {
  /// `raw_name` is all that follows `/records/`, and may be empty.
  Publish(raw_name: String)
  PublishBatch
  Pull(raw_consumer_id: String)
  Ack(raw_lease_id: String)
  Nack(raw_lease_id: String)
  Renew(raw_lease_id: String)
  Release(raw_lease_id: String)
}

pub type Miss {
  UnknownPath
  /// The path has one route, with this method.
  WrongMethod(allowed: String)
}

/// `path` comes without its query.
pub fn find(method method: String, path path: String) -> Result(Route, Miss) {
  use #(allowed, route) <- result.try(
    find_path(path) |> result.replace_error(UnknownPath),
  )
  use <- bool.guard(
    when: method != allowed,
    return: Error(WrongMethod(allowed:)),
  )
  Ok(route)
}

/// The one method that a path has, and its route.
fn find_path(path: String) -> Result(#(String, Route), Nil) {
  case path {
    "/healthz" -> Ok(#("GET", Health))
    "/readyz" -> Ok(#("GET", Ready))
    "/records" -> Ok(#("POST", WithBody(PublishBatch)))
    "/records/" <> raw_name -> Ok(#("PUT", WithBody(Publish(raw_name))))
    _ ->
      case split(path, on: "/", options: [Global]) {
        ["", "consumers", raw_id, "lease"] -> Ok(#("GET", ReadLease(raw_id)))
        ["", "consumers", raw_id, "pull"] -> post(Pull(raw_id))
        ["", "leases", raw_id, "ack"] -> post(Ack(raw_id))
        ["", "leases", raw_id, "nack"] -> post(Nack(raw_id))
        ["", "leases", raw_id, "renew"] -> post(Renew(raw_id))
        ["", "leases", raw_id, "release"] -> post(Release(raw_id))
        _ -> Error(Nil)
      }
  }
}

fn post(route: BodyRoute) -> Result(#(String, Route), Nil) {
  Ok(#("POST", WithBody(route)))
}

type SplitOption {
  /// Split at each match and not only at the first.
  Global
}

/// `gleam/string` splits between grapheme clusters, and a path is bytes.
@external(erlang, "binary", "split")
fn split(
  path: String,
  on separator: String,
  options options: List(SplitOption),
) -> List(String)
