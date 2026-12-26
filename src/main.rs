//! pachinko: a small in-memory work queue served over HTTP/JSON.

mod http;
mod queue;

use std::error::Error;
use std::io::{self, Write};
use std::num::{NonZeroU64, NonZeroUsize};
use std::process::ExitCode;
use std::sync::Arc;
use std::time::Duration;

use clap::{Args, Parser};
use tokio::net::TcpListener;
use tokio::signal::unix::{SignalKind, signal};

use crate::queue::{Config, Queue};

/// A small in-memory work queue served over HTTP/JSON.
#[derive(Parser)]
#[command(version)]
enum Cli {
    /// Serve one queue until SIGTERM or ctrl-c.
    Serve(ServeArgs),
}

#[derive(Args)]
#[command(allow_negative_numbers = true)]
struct ServeArgs {
    /// The address to listen on; port 0 picks a free port
    #[arg(long, default_value = "127.0.0.1:8080")]
    listen: String,

    /// How long a lease lasts after its last pull, ack, nack or renew; at least 0
    #[arg(long, default_value_t = Config::default().lease_ttl_ms)]
    lease_ttl_ms: i64,

    /// How many lapses in a row park a pocket; at least 1
    #[arg(long, default_value_t = Config::default().max_consecutive_expiries)]
    max_consecutive_expiries: i64,

    /// The most records one pull hands out; at least 1
    #[arg(long, default_value_t = Config::default().max_pull_batch)]
    max_pull_batch: i64,

    /// How long a superseded or stale version is kept; at least 0
    #[arg(long, default_value_t = Config::default().superseded_ttl_ms)]
    superseded_ttl_ms: i64,

    /// How long a dead letter is kept; at least 0
    #[arg(long, default_value_t = Config::default().dead_letter_ttl_ms)]
    dead_letter_ttl_ms: i64,

    /// The largest request body read; at least 1
    #[arg(long, default_value = "16777216")]
    max_body_bytes: NonZeroUsize,

    /// How long to wait between two ticks, which lapse leases and drop shed records; at least 1
    #[arg(long, default_value = "1000")]
    sweep_ms: NonZeroU64,
}

#[tokio::main]
async fn main() -> ExitCode {
    let Cli::Serve(args) = Cli::parse();
    match serve(args).await {
        Ok(()) => ExitCode::SUCCESS,
        Err(error) => {
            // Nothing is left to do when standard error is gone too.
            drop(writeln!(io::stderr(), "pachinko: {error}"));
            ExitCode::FAILURE
        }
    }
}

async fn serve(args: ServeArgs) -> Result<(), Box<dyn Error>> {
    let queue = Arc::new(Queue::start(Config {
        lease_ttl_ms: args.lease_ttl_ms,
        max_consecutive_expiries: args.max_consecutive_expiries,
        max_pull_batch: args.max_pull_batch,
        superseded_ttl_ms: args.superseded_ttl_ms,
        dead_letter_ttl_ms: args.dead_letter_ttl_ms,
    })?);
    let listener = TcpListener::bind(&args.listen).await?;
    let mut terminate = signal(SignalKind::terminate())?;
    let mut interrupt = signal(SignalKind::interrupt())?;
    let stop = async move {
        tokio::select! {
            _ = terminate.recv() => {}
            _ = interrupt.recv() => {}
        }
    };
    tokio::spawn(tick_every(
        Duration::from_millis(args.sweep_ms.get()),
        Arc::clone(&queue),
    ));
    writeln!(io::stdout(), "listening on {}", listener.local_addr()?)?;
    let router = http::router(queue, args.max_body_bytes.get());
    axum::serve(listener, router)
        .with_graceful_shutdown(stop)
        .await?;
    Ok(())
}

async fn tick_every(sweep: Duration, queue: Arc<Queue>) {
    loop {
        tokio::time::sleep(sweep).await;
        queue.tick();
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::queue::{PullOutcome, RecordName};

    fn parse(flags: &[&str]) -> Result<ServeArgs, clap::Error> {
        let args = ["pachinko", "serve"].iter().chain(flags);
        Cli::try_parse_from(args).map(|Cli::Serve(args)| args)
    }

    #[test]
    fn the_defaults_are_the_documented_ones() {
        let args = parse(&[]).unwrap();
        assert_eq!(args.listen, "127.0.0.1:8080");
        assert_eq!(args.lease_ttl_ms, 300_000);
        assert_eq!(args.max_consecutive_expiries, 3);
        assert_eq!(args.max_pull_batch, 100);
        assert_eq!(args.superseded_ttl_ms, 43_200_000);
        assert_eq!(args.dead_letter_ttl_ms, 43_200_000);
        assert_eq!(args.max_body_bytes.get(), 16_777_216);
        assert_eq!(args.sweep_ms.get(), 1_000);
    }

    #[test]
    fn the_listen_address_may_name_a_host() {
        assert_eq!(
            parse(&["--listen", "localhost:0"]).unwrap().listen,
            "localhost:0"
        );
    }

    #[test]
    fn the_transports_own_flags_are_at_least_one() {
        assert!(parse(&["--sweep-ms", "0"]).is_err());
        assert!(parse(&["--max-body-bytes", "0"]).is_err());
    }

    #[tokio::test]
    async fn a_start_that_breaks_bounds_is_refused_and_names_each() {
        let flags = ["--lease-ttl-ms", "-1", "--max-pull-batch", "0"];
        let refused = serve(parse(&flags).unwrap()).await.unwrap_err();
        assert_eq!(
            refused.to_string(),
            "invalid configuration: the config breaks PullBatchPositive, LeaseTtlNonNegative"
        );
    }

    #[tokio::test(start_paused = true)]
    async fn the_ticker_lapses_a_lease_nobody_renews() {
        let queue = Arc::new(Queue::start(Config::default()).unwrap());
        let name = RecordName::new("a".to_owned(), "k1".to_owned()).unwrap();
        queue.publish(name, 1, Vec::new()).unwrap();
        assert!(matches!(queue.pull("c1", 1), PullOutcome::Batch(_)));

        let sweep = Duration::from_secs(1);
        tokio::spawn(tick_every(sweep, Arc::clone(&queue)));
        tokio::time::sleep(Duration::from_secs(299)).await;
        assert!(queue.lease("c1").is_some());
        tokio::time::sleep(Duration::from_secs(2)).await;
        assert!(queue.lease("c1").is_none());
    }
}
