//! pachinko: a small in-memory work queue served over HTTP/JSON.

mod http;
mod queue;

use std::net::SocketAddr;
use std::sync::Arc;
use std::time::Duration;

use clap::Parser;
use tokio::net::TcpListener;

use crate::queue::Queue;

/// A small in-memory work queue served over HTTP/JSON.
#[derive(Parser)]
#[command(version)]
struct Args {
    /// The address to listen on; port 0 picks a free port.
    #[arg(long, default_value = "127.0.0.1:8080")]
    listen: SocketAddr,

    /// How long a lease lasts after its last pull, ack or renew, in milliseconds.
    #[arg(long, default_value_t = 300_000)]
    lease_ttl_ms: u64,
}

#[tokio::main]
async fn main() -> std::io::Result<()> {
    let args = Args::parse();
    let queue = Queue::new(Duration::from_millis(args.lease_ttl_ms));
    let listener = TcpListener::bind(args.listen).await?;
    println!("listening on http://{}", listener.local_addr()?);
    axum::serve(listener, http::router(Arc::new(queue))).await
}
