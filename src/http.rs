//! The wire: requests become messages to the queue, and its replies become JSON.

use std::num::NonZeroUsize;
use std::sync::Arc;

use axum::extract::State;
use axum::http::StatusCode;
use axum::response::{IntoResponse, Response};
use axum::routing::{get, post};
use axum::{Json, Router};
use serde::Deserialize;
use serde_json::{Value, json, value::RawValue};
use uuid::Uuid;

use crate::queue::{Batch, Queue, Record, Refusal};

/// Every message is a `POST` of a JSON object to `/<message>`.
pub fn router(queue: Arc<Queue>) -> Router {
    Router::new()
        .route("/publish", post(publish))
        .route("/pull", post(pull))
        .route("/ack", post(ack))
        .route("/renew", post(renew))
        .route("/release", post(release))
        .route("/healthz", get("ok"))
        .with_state(queue)
}

#[derive(Deserialize)]
struct Publish {
    pocket_key: String,
    record_key: String,
    rank: i64,
    payload: Box<RawValue>,
}

#[derive(Deserialize)]
struct Pull {
    consumer_id: String,
    limit: NonZeroUsize,
}

#[derive(Deserialize)]
struct Ack {
    lease_id: Uuid,
    record_key: String,
}

/// The body of both `/renew` and `/release`.
#[derive(Deserialize)]
struct LeaseOnly {
    lease_id: Uuid,
}

async fn publish(State(queue): State<Arc<Queue>>, Json(body): Json<Publish>) -> Json<Value> {
    let record = Record {
        record_key: body.record_key,
        rank: body.rank,
        payload: body.payload,
    };
    Json(json!({ "outcome": queue.publish(body.pocket_key, record) }))
}

async fn pull(
    State(queue): State<Arc<Queue>>,
    Json(body): Json<Pull>,
) -> Result<Json<Batch>, StatusCode> {
    queue
        .pull(&body.consumer_id, body.limit)
        .map(Json)
        .ok_or(StatusCode::NO_CONTENT)
}

async fn ack(
    State(queue): State<Arc<Queue>>,
    Json(body): Json<Ack>,
) -> Result<StatusCode, Refusal> {
    queue
        .ack(body.lease_id, &body.record_key)
        .map(|()| StatusCode::NO_CONTENT)
}

async fn renew(
    State(queue): State<Arc<Queue>>,
    Json(body): Json<LeaseOnly>,
) -> Result<StatusCode, Refusal> {
    queue.renew(body.lease_id).map(|()| StatusCode::NO_CONTENT)
}

async fn release(State(queue): State<Arc<Queue>>, Json(body): Json<LeaseOnly>) -> StatusCode {
    queue.release(body.lease_id);
    StatusCode::NO_CONTENT
}

impl IntoResponse for Refusal {
    fn into_response(self) -> Response {
        (StatusCode::CONFLICT, Json(json!({ "error": self }))).into_response()
    }
}

#[cfg(test)]
mod tests {
    use std::time::Duration;

    use axum::body::{Body, to_bytes};
    use axum::http::{Request, header::CONTENT_TYPE};
    use tower::ServiceExt;

    use super::*;

    fn new_router() -> Router {
        router(Arc::new(Queue::new(Duration::from_secs(300))))
    }

    /// Sends one request and returns the status and the body, as text.
    async fn send(router: &Router, request: Request<Body>) -> (u16, String) {
        let response = router.clone().oneshot(request).await.unwrap();
        let status = response.status().as_u16();
        let body = to_bytes(response.into_body(), usize::MAX).await.unwrap();
        (status, String::from_utf8(body.to_vec()).unwrap())
    }

    async fn post(router: &Router, path: &str, body: impl ToString) -> (u16, String) {
        let request = Request::post(path)
            .header(CONTENT_TYPE, "application/json")
            .body(Body::from(body.to_string()))
            .unwrap();
        send(router, request).await
    }

    fn reply(status: u16, body: &str) -> (u16, String) {
        (status, body.to_owned())
    }

    #[tokio::test]
    async fn every_route_gives_every_reply() {
        let router = &new_router();
        let health = Request::get("/healthz").body(Body::empty()).unwrap();
        assert_eq!(send(router, health).await, reply(200, "ok"));

        for (rank, outcome) in [(2, "created"), (3, "superseded"), (1, "stale")] {
            let record =
                json!({"pocket_key": "a", "record_key": "k1", "rank": rank, "payload": null});
            assert_eq!(
                post(router, "/publish", record).await,
                (200, json!({ "outcome": outcome }).to_string())
            );
        }

        let (status, batch) =
            post(router, "/pull", json!({"consumer_id": "w1", "limit": 10})).await;
        let batch: Value = serde_json::from_str(&batch).unwrap();
        let lease_id = &batch["lease_id"];
        assert_eq!(status, 200);
        assert_eq!(
            batch,
            json!({
                "lease_id": lease_id,
                "pocket_key": "a",
                "ttl_ms": 300_000,
                "records": [{"record_key": "k1", "rank": 3, "payload": null}],
            })
        );
        assert_eq!(
            post(router, "/pull", json!({"consumer_id": "w2", "limit": 10})).await,
            reply(204, "")
        );

        let lease = json!({ "lease_id": lease_id });
        let ack = json!({"lease_id": lease_id, "record_key": "k1"});
        let not_active = reply(409, r#"{"error":"lease_not_active"}"#);
        let not_held = reply(409, r#"{"error":"record_not_held"}"#);
        assert_eq!(post(router, "/renew", &lease).await, reply(204, ""));
        assert_eq!(post(router, "/ack", &ack).await, reply(204, ""));
        assert_eq!(post(router, "/ack", &ack).await, not_held);
        assert_eq!(post(router, "/release", &lease).await, reply(204, ""));
        assert_eq!(post(router, "/release", &lease).await, reply(204, ""));
        assert_eq!(post(router, "/ack", &ack).await, not_active);
        assert_eq!(post(router, "/renew", &lease).await, not_active);
    }

    #[tokio::test]
    async fn a_payload_is_returned_byte_for_byte() {
        let router = &new_router();
        let payload = r#"{"b": 1, "a": [1.0, 12345678901234567890123]}"#;
        let record =
            format!(r#"{{"pocket_key":"a","record_key":"k1","rank":1,"payload":{payload}}}"#);
        post(router, "/publish", record).await;

        let (_, batch) = post(router, "/pull", json!({"consumer_id": "w1", "limit": 1})).await;
        assert!(
            batch.contains(&format!(r#""payload":{payload}"#)),
            "{batch}"
        );
    }

    #[tokio::test]
    async fn a_limit_of_zero_is_rejected() {
        let pull = json!({"consumer_id": "w1", "limit": 0});
        assert_eq!(post(&new_router(), "/pull", pull).await.0, 422);
    }
}
