//! `wsbridge-rs [options]` (see `wsbridge::USAGE`): the WebSocket bridge of the Cloudflare tunnel (O826). Binds the
//! listen address and runs the accept loop of `lib.rs`; nothing else.
#![forbid(unsafe_code)]

use std::net::TcpListener;
use std::sync::Arc;
use wsbridge::{serve, Config, State};

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    if args.iter().any(|a| a == "-h" || a == "--help") {
        println!("{}", wsbridge::USAGE);
        return;
    }
    let cfg = match Config::parse(&args) {
        Ok(c) => c,
        Err(e) => {
            eprintln!("wsbridge: {e}");
            std::process::exit(2);
        }
    };
    let listener = match TcpListener::bind(cfg.listen) {
        Ok(l) => l,
        Err(e) => {
            eprintln!("wsbridge: cannot listen on {}: {e}", cfg.listen);
            std::process::exit(1);
        }
    };
    let routes: Vec<String> = cfg.routes.iter().map(|(p, t)| format!("{p} -> {t}")).collect();
    let source = cfg.source.map_or("system".to_string(), |s| s.to_string());
    eprintln!(
        "wsbridge: listening on {} ({}), source {source}, {} a player address at most, CF-Connecting-IP {}",
        cfg.listen,
        routes.join(", "),
        cfg.max_per_ip,
        if cfg.allow_missing_cf_ip {
            "optional (DEVELOPMENT)"
        } else {
            "required"
        }
    );
    if let Err(e) = serve(listener, Arc::new(cfg), Arc::new(State::default())) {
        eprintln!("wsbridge: {e}");
        std::process::exit(1);
    }
}
