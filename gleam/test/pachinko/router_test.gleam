import gleam/list
import pachinko/router.{
  Ack, Health, Nack, Publish, PublishBatch, Pull, ReadLease, Ready, Release,
  Renew, UnknownPath, WithBody, WrongMethod,
}

// Expected routes: docs/reference/http-api.md, "Routes", "Names in the PUT path"
// and "Error codes", and the rulings O2, O36 and O37.

const id = "019a5d3b-6c40-74c3-98c4-dc0c0c073800"

/// The ten combinations of method and path. Every other method on these paths is
/// wrong.
fn routes() -> List(#(String, String, router.Route)) {
  let lease = "/leases/" <> id
  [
    #("GET", "/healthz", Health),
    #("GET", "/readyz", Ready),
    #("PUT", "/records/p/k", WithBody(Publish("p/k"))),
    #("POST", "/records", WithBody(PublishBatch)),
    #("POST", "/consumers/c/pull", WithBody(Pull("c"))),
    #("GET", "/consumers/c/lease", ReadLease("c")),
    #("POST", lease <> "/ack", WithBody(Ack(id))),
    #("POST", lease <> "/nack", WithBody(Nack(id))),
    #("POST", lease <> "/renew", WithBody(Renew(id))),
    #("POST", lease <> "/release", WithBody(Release(id))),
  ]
}

pub fn each_route_is_found_by_method_and_path_test() -> Nil {
  use #(method, path, route) <- list.each(routes())
  assert router.find(method:, path:) == Ok(route)
}

pub fn every_other_method_is_wrong_test() -> Nil {
  let methods = [
    "GET", "PUT", "POST", "DELETE", "PATCH", "HEAD", "OPTIONS", "FOO", "get",
  ]
  use #(allowed, path, _route) <- list.each(routes())
  use method <- list.each(list.filter(methods, fn(one) { one != allowed }))
  assert router.find(method:, path:) == Error(WrongMethod(allowed:))
}

pub fn a_name_in_the_path_stays_raw_test() -> Nil {
  let names = [
    "", "k", "my-bucket/2026/receipt.pdf", "a/x%2Fy", "a/x%252Fy", "%GG", "./k",
    "../k", "/", "p//k", "pull", "a/lease",
  ]
  use name <- list.each(names)
  assert router.find(method: "PUT", path: "/records/" <> name)
    == Ok(WithBody(Publish(name)))
}

/// Nothing stands below /records/ but names (decision 0030).
pub fn records_with_and_without_a_slash_differ_test() -> Nil {
  let put_only = Error(WrongMethod(allowed: "PUT"))
  assert router.find(method: "GET", path: "/records/") == put_only
  assert router.find(method: "POST", path: "/records/") == put_only
  let post_only = Error(WrongMethod(allowed: "POST"))
  assert router.find(method: "PUT", path: "/records") == post_only
  assert router.find(method: "GET", path: "/records") == post_only
}

pub fn an_id_in_the_path_stays_raw_and_may_be_empty_test() -> Nil {
  use raw <- list.each(["", "%2F", "%00", "%GG", "a+b", ".", ".."])
  assert router.find(method: "POST", path: "/consumers/" <> raw <> "/pull")
    == Ok(WithBody(Pull(raw)))
  assert router.find(method: "GET", path: "/consumers/" <> raw <> "/lease")
    == Ok(ReadLease(raw))
  assert router.find(method: "POST", path: "/leases/" <> raw <> "/ack")
    == Ok(WithBody(Ack(raw)))
}

pub fn any_other_path_is_unknown_test() -> Nil {
  let paths = [
    "",
    "/",
    "*",
    "/health",
    "/healthz/",
    "//healthz",
    "/%68ealthz",
    "/readyz/",
    "/Records",
    "/records2",
    "/consumers",
    "/consumers/",
    "/consumers/c",
    "/consumers/c/",
    "/consumers/c/ack",
    "/consumers/c/pull/",
    "/consumers/a/b/pull",
    "/consumers/pull",
    "//consumers/c/pull",
    "/leases",
    "/leases/" <> id,
    "/leases/" <> id <> "/",
    "/leases/" <> id <> "/pull",
    "/leases/" <> id <> "/ack/",
    "/leases/a/b/ack",
  ]
  use path <- list.each(paths)
  use method <- list.each(["GET", "PUT", "POST"])
  assert router.find(method:, path:) == Error(UnknownPath)
}
