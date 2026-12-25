# Security checklist (beta VPS)

Use [the current security plan](SEGURANCA.md) and [beta readiness checks](BETA_READINESS.md) for release decisions.
The steps below describe the original Linux kit. For systemd installations use [LAUNCH.md](LAUNCH.md), sections 3 to 7
and “Updating the live server”. Check the active service, paths, web server and firewall before applying kit instructions.
Do not run both installation procedures on the same host.

Original audit of 2026-10-16. Setup: one Ubuntu 24.04 VPS running the Linux server package (its own MariaDB on 127.0.0.1:3307,
user `chaos`, in a screen) and the website (Apache, PHP, Let's Encrypt). Domain on Cloudflare DNS.

Rules for every step: secrets never go into the repository, a chat, a screenshot or an issue. You type them into
GitHub and into files on the VPS yourself.

## 1. What the code already does

| Area | Protection | Where |
|---|---|---|
| Login encryption | the server can use our own RSA key (several during a rotation) and warns about the public default key | engine patch 0046, `server/tools/rsa_key.py` |
| Login encryption | the client encrypts with the key from the release secret `CHAOS_RSA_PUBLIC` | client patch 0072, `client/tools/set_rsa_key.py` |
| Session encryption | the client's XTEA key is random (it came from the clock before) | client patch 0072 |
| Password guessing in the game | 20 failures per IP or 50 per account in 10 min block it for 15 min | engine patch 0047 |
| Password guessing on the site | login rate limits and salted PBKDF2 for new hashes, with migration of older hashes at login | website/README.md "Passwords" |
| Other clients and bots | client guard (HMAC handshake, build check, module hello) | server/README.md "Client guard" |
| Releases | the package workflow fails without the key secrets unless `allow_dev_key` is ticked | `windows-package.yml` |
| Client updates | Ed25519-signed manifest, every file hash-checked | docs/LAUNCH.md "Client updates" |
| Game requests | request validation, rate limits and protocol fuzz tests for covered handlers | server/README.md "Protocol fuzz test" |
| SQL | escaping, numeric checks and regression tests for covered queries | docs/LAUNCH.md section 10 |
| Website | CSRF tokens, CSP, HSTS, Secure + HttpOnly + SameSite=Lax cookie, denied internals | website/README.md "Web server" |
| VPS | firewall, fail2ban, security updates, sysctl, Apache headers, SSH keys only, permission checks | `tools/linux/harden_vps.sh` |

## 2. What you must do, in order

### 2.1 An SSH key (on your PC)
1. `ssh-keygen -t ed25519` (set a passphrase).
2. On the VPS, as root, make your own user if you only have root: `adduser NAME`, then `usermod -aG sudo NAME`.
3. From your PC: `ssh-copy-id NAME@VPS`.
4. Open a new terminal: `ssh NAME@VPS` (SSH must not ask for a password), then `sudo -v`.

### 2.2 Harden the VPS
Get `tools/linux/harden_vps.sh` (in the release's Linux server package, or the repository).
1. `sudo ./harden_vps.sh --admin-user NAME --dry-run`. Read what it would change.
2. `sudo ./harden_vps.sh --admin-user NAME`. Firewall, fail2ban, updates, sysctl, Apache, checks.
3. Read every WARNING and fix it (for example a file with the wrong mode, MariaDB on a public address).
4. Keep this session open. Log in with your key in a second terminal.
5. `sudo ./harden_vps.sh --admin-user NAME --lock-ssh`. Passwords and root logins over SSH end.
6. Test again in a new terminal before you close the old one. To undo: delete
   `/etc/ssh/sshd_config.d/10-chaos-hardening.conf`, then `sudo systemctl reload ssh`.

The direct kit profile permits SSH with a rate limit, 80, 443, 7171 and 7172. Check the effective rules
again after any firewall change, especially if using a tunnel or gateways. See section 2.9.

### 2.3 Client guard key (`CHAOS_CLIENT_KEY`)
1. On your PC: `openssl rand -hex 32`. Store it in your password manager.
2. GitHub: Settings, Secrets and variables, Actions, New repository secret. Name `CHAOS_CLIENT_KEY`, value the 64 hex
   digits.
3. On the VPS, as `chaos`: edit `chaos.env` of the server package (`nano chaos.env`). Paste it after
   `CHAOS_CLIENT_KEY=`. Mode stays 600.
4. Check after the next restart: the console says `>> Client guard: enforce, 1 key(s)` and the HMAC self-test passes.
   `server/data/logs/clientguard.log` shows `verified` for your own login.

### 2.4 Our own RSA login key (`CHAOS_RSA_PUBLIC`)
1. On the VPS, as `chaos`:
   `python3 -I server/tools/rsa_key.py gen --out "$HOME/chaos-rsa/login-$(date +%Y%m%d).pem"`.
2. It prints a fingerprint and a long number (the public modulus). The number is public, but keep it out of the repo.
3. GitHub: New repository secret (or variable) `CHAOS_RSA_PUBLIC`, value that number.
4. Keep the private key out of releases and source control. Protect any recovery copy in encrypted offline storage.
   Use `rsa_key.py check --key FILE` to check it.

### 2.5 Build the release
Actions, Windows package, Run workflow:
- `server_host`: the game's DNS name (for example `play.example.org`), never the IP.
- `site_url`: `https://` and the site's name.
- `client_build`: one higher than the last release.
- `allow_dev_key`: off.

Check the release notes: "built with the official key" and "Login encryption ...: our own key". The build log
prints the RSA fingerprint; it must match step 2.4.

### 2.6 Switch the server
1. Stop the server (`./stop-server.sh`).
2. Follow the kit update procedure in [LAUNCH.md](LAUNCH.md). Take a verified backup before replacing files.
   Keep the previous compatible package available. Preserve the private environment, database and player data.
3. Check that the installed server reads `CHAOS_RSA_KEY_FILE`. Use the absolute path of the approved private key.
   For a planned change, keep a previous trusted key only for a fixed transition period. Never add the public
   development key or a compromised key to keep older clients working.
4. Start the game with player access closed. Compare the expected public fingerprint with the server log.
   Confirm client guard enforcement and the allowed builds with an official client and a development client.
5. After the transition remove the previous key and obsolete builds, restart and repeat the login checks.
   If any check fails, hold publication. Only roll back to a still trusted release.

### 2.7 Website
1. `sudo ls -l /etc/chaos/`: `site.env` mode 600, `payments.env` mode 640 root:www-data (admin app: Pagamentos (doações) >
   Estado says `env_ok=yes`); `config.local.php` not world-readable.
2. `php.ini`: `expose_php = Off`, `display_errors = Off`.
3. `systemctl list-timers | grep certbot`: certificate renewal runs.
4. `curl -sI https://SITE/ | grep -i -e strict-transport -e x-frame -e server:`: HSTS and X-Frame-Options present,
   `Server: Apache` without a version.

### 2.8 Backups

For the managed server, use the coordinated backup and restore procedure in [LAUNCH.md](LAUNCH.md), section 7.
Verify a recent remote file, its encryption and an isolated restore. The transfer log can say `offsite: done`
with `encryption none`. Record both results. Keep a protected copy beyond the reach of the transfer account.
The kit's manual database export below covers the database alone. It does not replace a complete recovery rehearsal.

1. Database every day: `mariadb/bin/mariadb-dump --no-defaults --socket="$(cat run/socket.txt)" -u "$(id -un)" chaos`
   (tools/linux/server/README.txt), for example from cron.
2. Copy the dumps off the VPS, encrypted (`age` or `gpg`). Keep the decryption key off the VPS.
3. Test a restore once on another machine.
4. Keep the updater signing key backed up offline in encrypted storage and protect emergency access separately.
   If the game server RSA private key is lost, create a new pair and build a new client. See section 2.11.

### 2.9 Cloudflare (DNS)
- `@` and `www` (the website): proxy on (orange cloud) if you want it, SSL/TLS mode **Full (strict)**. First, in the
  admin app: Comandos > Ações rápidas > Sistema (VPS) > Site pela Cloudflare > Ligar (`chaos-ctl.sh site-cloudflare on`), so Apache sees the visitor's real address (the site's
  login limits count per address).
- **Direct TCP.** The game hostname uses DNS only and reveals its destination address. The web proxy alone
  cannot carry the raw game protocol.
- **Cloudflare WebSocket tunnel.** Use the tunnel hostname and a client built with `CHAOS_WS_URL`.
  Follow [server/README.md](../server/README.md) O826. Verify logins and reconnects through the tunnel
  before closing public TCP access to 7171 and 7172. Keep the bridge on loopback. Check 8090, spectator
  traffic, SSH and the website separately. The tunnel firewall can leave 8090 open.
- **Dedicated gateways.** Follow [LAUNCH.md](LAUNCH.md), “Gateways and DDoS”. Preserve authorized gateway routes.
- Recheck both IPv4 and IPv6. Keep an independent administrative recovery path.
- Turn on "Always Use HTTPS". Leave "Development Mode" off.

### 2.10 Every week
- `sudo fail2ban-client status sshd`; `sudo ufw status`.
- Reboot when `/var/run/reboot-required` exists (after the daily save).
- Read `server/data/logs/clientguard.log` for kicks, and the console for `[Login limit]` lines.
- Delete `first-start-account.txt` once the staff password was changed in the game.

### 2.11 Key rotation (yearly, or at once after a leak)
- For scheduled changes, follow steps 2.4 to 2.6 for the login key. For the client guard, allow both trusted
  keys only during the scheduled migration, then retire the old key.
- After suspected exposure, suspend affected releases, revoke compromised access, assess affected accounts
  and follow [the incident plan](SEGURANCA.md#11-incidentes-e-reabertura). Do not apply the overlap period.
- Treat the updater signing key separately. A replacement trust key requires a new package distributed
  through an independently verified channel. See [LAUNCH.md](LAUNCH.md), “Client updates”.

## 3. Legacy ENC3 packing (assessed, not enabled)

This decision applies to ENC3 only. The sprite pair, signed updater and runtime hardening have separate controls.
See [the current plan](SEGURANCA.md) and [client hardening](CLIENT_HARDENING.md).

The base client can pack its files as "ENC3" (zlib plus XXTEA, `--encrypt`). The key of each file is stored in the
file's own header, next to fixed constants. Anyone with the file can decrypt it, so this is obfuscation, not
encryption. Its costs: every update must ship packed files, one unpacked file stops the client, the 600 MB
`Tibia.spr` is over its 512 MB limit, and Lua bytecode is still easy to decompile. Real encryption would need a key
inside the exe, which a debugger reads in minutes. Decision: not enabled. What protects the game is the server's
own checks, the client guard and the signed updater (integrity, not secrecy).

## 4. Limits that stay

- The 10.98 protocol: 1024-bit RSA without padding, XTEA without a MAC. Only a new transport would fix that.
- The client guard key is inside every client; a skilled attacker can extract it.
- Direct DNS exposes the destination. A tunnel cannot erase previous DNS records or protect unrelated public services.
- Someone who knows an account name can block its game login for 15 minutes (50 wrong passwords from 3+ IPs).
