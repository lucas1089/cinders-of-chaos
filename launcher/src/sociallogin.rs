//! "Entrar com Google" / "Entrar com Discord" (O903; server/README.md "Login with Google or Discord (O903)").
//!
//! The launcher never sees a password, a token or a provider secret. It asks the website which providers are on
//! (`chaos_oauth.php?a=providers`, next to the launcher feed), shows one button for each, and a click starts the game
//! with `CINDERS_SOCIAL=<provider>` beside the start ticket. The game (client module `client_chaos_sociallogin`) then
//! runs the whole login itself: the system browser, the code check and the one-time game token. A site without the
//! keys, or an answer that is not understood, shows no button.
use crate::net::Fetch;

/// The environment variable the game reads (only these values; anything else is ignored by the game).
pub const ENV: &str = "CINDERS_SOCIAL";
/// The website endpoint next to the feed.
pub const OAUTH_NAME: &str = "chaos_oauth.php";

const FETCH_SECS: u32 = 8;
const MAX_BYTES: u64 = 16 * 1024;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Provider {
    Google,
    Discord,
}

impl Provider {
    pub const ALL: [Provider; 2] = [Provider::Google, Provider::Discord];

    /// The value of `CINDERS_SOCIAL` and the website's key.
    pub fn key(self) -> &'static str {
        match self {
            Provider::Google => "google",
            Provider::Discord => "discord",
        }
    }

    pub fn name(self) -> &'static str {
        match self {
            Provider::Google => "Google",
            Provider::Discord => "Discord",
        }
    }

    pub fn from_key(k: &str) -> Option<Provider> {
        Provider::ALL.into_iter().find(|p| p.key() == k)
    }
}

/// `https://site/chaos_launcher_feed.php` -> `https://site/chaos_oauth.php?a=providers`; `None` unless https and the feed.
pub fn providers_url(feed: &str) -> Option<String> {
    let base = feed.strip_suffix(crate::config::FEED_NAME)?;
    if !base.starts_with("https://") || base.contains(['?', '#', ' ']) || !base.ends_with('/') {
        return None;
    }
    Some(format!("{base}{OAUTH_NAME}?a=providers"))
}

/// The providers of an answer `{"ok": true, "providers": [{"key": "google", ...}]}`: known keys only, in our order.
pub fn parse(bytes: &[u8]) -> Vec<Provider> {
    let Ok(v) = serde_json::from_slice::<serde_json::Value>(bytes) else {
        return Vec::new();
    };
    if v.get("ok").and_then(|o| o.as_bool()) != Some(true) {
        return Vec::new();
    }
    let keys: Vec<&str> = v
        .get("providers")
        .and_then(|p| p.as_array())
        .map(|a| a.iter().filter_map(|p| p.get("key").and_then(|k| k.as_str())).collect())
        .unwrap_or_default();
    Provider::ALL.into_iter().filter(|p| keys.contains(&p.key())).collect()
}

/// Asks the website (a small, short request; any failure: no buttons).
pub fn load(fetch: &dyn Fetch, feed: Option<&str>) -> Vec<Provider> {
    let Some(url) = feed.and_then(providers_url) else {
        return Vec::new();
    };
    match fetch.get_small(&url, FETCH_SECS, MAX_BYTES) {
        Ok(bytes) => parse(&bytes),
        Err(_) => Vec::new(),
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::net::FetchError;
    use std::path::Path;
    use std::sync::Mutex;

    struct Fake {
        answer: Result<Vec<u8>, FetchError>,
        asked: Mutex<Vec<String>>,
    }

    impl Fetch for Fake {
        fn get(&self, _url: &str) -> Result<Vec<u8>, FetchError> {
            panic!("the providers must use get_small")
        }
        fn get_small(&self, url: &str, secs: u32, max: u64) -> Result<Vec<u8>, FetchError> {
            assert!(secs <= 10 && max <= 16 * 1024);
            self.asked.lock().unwrap().push(url.to_string());
            self.answer.clone()
        }
        fn download(&self, _: &str, _: &Path, _: &mut dyn FnMut(u64)) -> Result<(), FetchError> {
            unreachable!()
        }
    }

    #[test]
    fn the_endpoint_sits_next_to_the_feed() {
        assert_eq!(
            providers_url("https://site.test/chaos_launcher_feed.php").as_deref(),
            Some("https://site.test/chaos_oauth.php?a=providers")
        );
        assert_eq!(
            providers_url("https://site.test/sub/chaos_launcher_feed.php").as_deref(),
            Some("https://site.test/sub/chaos_oauth.php?a=providers")
        );
        assert_eq!(providers_url("http://site.test/chaos_launcher_feed.php"), None);
        assert_eq!(providers_url("https://site.test/other.php"), None);
        assert_eq!(providers_url("https://site.test/x?y=/chaos_launcher_feed.php"), None);
    }

    #[test]
    fn known_providers_only_in_our_order() {
        let a = br#"{"ok":true,"providers":[{"key":"discord","name":"Discord"},{"key":"evil"},{"key":"google"}]}"#;
        assert_eq!(parse(a), vec![Provider::Google, Provider::Discord]);
        assert!(parse(br#"{"ok":true,"providers":[]}"#).is_empty());
        assert!(parse(br#"{"ok":false,"providers":[{"key":"google"}]}"#).is_empty());
        assert!(parse(b"<html>").is_empty());
        assert!(parse(b"").is_empty());
    }

    #[test]
    fn load_asks_once_and_fails_quietly() {
        let f = Fake {
            answer: Ok(br#"{"ok":true,"providers":[{"key":"google"}]}"#.to_vec()),
            asked: Mutex::new(vec![]),
        };
        assert_eq!(
            load(&f, Some("https://site.test/chaos_launcher_feed.php")),
            vec![Provider::Google]
        );
        assert_eq!(
            f.asked.lock().unwrap().as_slice(),
            ["https://site.test/chaos_oauth.php?a=providers"]
        );
        let dead = Fake {
            answer: Err(FetchError::http(500, "x")),
            asked: Mutex::new(vec![]),
        };
        assert!(load(&dead, Some("https://site.test/chaos_launcher_feed.php")).is_empty());
        assert!(load(&dead, None).is_empty());
        assert!(dead.asked.lock().unwrap().len() == 1);
    }

    #[test]
    fn keys_match_the_game() {
        for p in Provider::ALL {
            assert_eq!(Provider::from_key(p.key()), Some(p));
        }
        assert_eq!(Provider::from_key("evil"), None);
        // the game module reads the same variable and the same keys
        let core = include_str!("../../client/overlay/modules/client_chaos_sociallogin/sociallogin_core.lua");
        assert!(core.contains(&format!("C.ENV = '{ENV}'")));
        for p in Provider::ALL {
            assert!(core.contains(&format!("{} = '{}'", p.key(), p.name())), "{p:?}");
        }
    }
}
