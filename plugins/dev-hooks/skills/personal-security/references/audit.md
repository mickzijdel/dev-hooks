# Audit: laptop and accounts

An audit is a rerun, not a fresh plan. The checks live in one **checklist file** in the
person's own repo (a notes or sandbox repo, never this public one), and each audit updates it.

## Find or start the checklist

1. Look for the path in memory, then for an earlier `security/*checklist*.md` or
   `*security-plan*.md` in the person's notes or sandbox repo.
2. None: create `security/personal-security-checklist.md` there from the template below, and
   save its path to memory.
3. Rerun every row; tick it with the date and the observed value, so the next run can diff.
   Research only what is new since the last run (a new device, a new threat, a new install).

Each row says whether it was **seen** (read by a command or a screen) or **told** (the person's
answer). Reread every seen row; a contradiction is a regression, so report it and correct the
row. A told row stands until something observed contradicts it or the thing it describes is
replaced (a new phone, router, carrier or account); then ask about that thing only. An accepted
risk is raised again only when a fact behind it changed, naming the fact. Record kinds of
place ("on paper, at home"), never a secret, code or passphrase.

## Laptop checks

Read-only, no root unless marked. Root-only checks go to the person as one script.

- **Firewall:** read the config (`/etc/ufw/ufw.conf` `ENABLED=`), not the unit state.
  `ufw status verbose` needs root.
- **Listeners:** `ss -lntup` and anything not on loopback; `docker ps --format
  '{{.Names}} {{.Ports}}'` (published ports bypass ufw). Fix an unwanted one with
  `dev-hooks:expose-service`, whose audit for a second way in is the one home for that check.
- **Remote ways in:** `tailscale serve status`, `tailscale funnel status`, an sshd, Syncthing
  peers (the device names identify the phone).
- **Root boundary:** `id` (docker, input, sudo groups), NOPASSWD lines in `/etc/sudoers.d/`
  (root), root units whose `ExecStart` runs a user-owned file (`systemctl cat`), udev rules
  that give the user write on `/dev/uinput` (fake keystrokes into a sudo-warm terminal).
- **Updates:** which origins unattended-upgrades covers (third-party repos often aren't),
  `fwupdmgr security` (HSI level), and running kernel vs installed (`uname -r`).
- **Disk:** `lsblk -f` (LUKS, swap inside it), `mokutil --sb-state`.
- **Credentials:** SSH keys without a passphrase (`ssh-keygen -y -P '' -f <key> >/dev/null`
  succeeds only on an unprotected key and prints nothing), modes of credential files via
  `stat`, plaintext `.env` files (`fd -H -I '^\.env$'`, then `dev-hooks:env-to-fnox`), secret
  names exported into every process (names only: `env | cut -d= -f1 | rg -i
  'token|secret|key|pass'`).
- **Install cooldowns:** global release-age settings for npm, uv, pnpm and Bundler; the table
  lives in `dev-hooks:dev-env-setup`.
- **Browsers:** extension count per profile, stale profiles, saved logins (count hostnames
  only, never usernames or passwords), whether the browser offers to save passwords.
- **Agent config:** Claude Code allow rules that run arbitrary code (`Bash(find:*)`,
  `Bash(xargs:*)`, `Bash(* --help)`), and browser automation that launches unsandboxed (probe
  the renderer's `Seccomp`).
- **Backups:** a copy of the backup password off the laptop, and a dated test restore.

## Account checks (tiered)

Most of these need the person's eyes. Hand them over as STE steps and record the answers.

- **Tier 1, the recovery chain:** the email account that every other reset goes through
  (hardware key or passkey, recovery options, a recovery phrase on paper only), the password
  manager, the phone carrier (SIM PIN, the carrier login's 2FA, any port-out lock), the phone
  (theft protection, remote lock).
- **Tier 2:** each domain's registrar lock and expiry by RDAP (`curl -s
  https://rdap.org/domain/<domain> | jq '.status, .events'`; whois is often not installed) and
  mail records (`dig +short MX`, `TXT`, `TXT _dmarc.<domain>`); GitHub 2FA, keys and token
  scopes; services still on SMS codes that offer TOTP or a passkey.
- **Tier 3:** messenger registration locks, cloud bridges that can read SMS codes, an offline
  backup.

## Practices (interview)

What no setting records. Ask in a full audit only, as one numbered list answerable in a few
words, joined with the account questions so the person answers once, and only for rows the
checklist lacks or marks unknown. Never test them (no simulated phishing message or call), and
give a practice's reason only where the answer shows it isn't in place.

- **Sign-ins** start from a bookmark, a typed address or the password manager, never a link in
  a message; when autofill offers nothing, the address is checked before pasting.
- **Requests for money, codes or new payment details** are confirmed on a second channel they
  already have, even from a known sender.
- **Callers** claiming a bank, carrier or vendor get no data or code; a one-time code is never
  read aloud.
- **Stepping away:** laptop and phone locked every time; unknown USB drives not plugged in;
  their own charger or a power-only cable on public ports.
- **Who knows the unlock codes**, or has had the unlocked phone alone: yes makes a stalkerware
  check on the phone required, not optional.
- **Travel:** devices shut down, not slept, before a border crossing or in a hotel room.
- **Sharing:** identity documents sent out with unneeded fields covered by opaque blocks (blur
  can be reversed) and a visible note naming recipient, purpose and date; passwords shared
  through the password manager, never a message.
- **Paper:** recovery printouts and superseded backup codes shredded.

An answer is self-report: record it as told. A practice not in place is optional hardening,
listed apart from findings with the attack it would stop and no severity of its own. It joins a
finding only when an observed fact completes the chain (reading codes to callers matters more
while SMS still recovers the recovery-chain email), and that chain is reported once, under the
finding.

## Checklist template

```markdown
# Personal security checklist

Last run: YYYY-MM-DD. Sources: <links behind each tier>.

## Laptop
- [ ] Firewall enabled in config — seen YYYY-MM-DD: <observed>
- [ ] No unexpected non-loopback listener — YYYY-MM-DD: <list>
- [ ] …one line per check above

## Accounts
### Tier 1
- [ ] Recovery-chain email: <factor>, recovery phrase on paper — YYYY-MM-DD
### Tier 2
### Tier 3

## Practices (told)
- [ ] Sign-ins start from a bookmark or the password manager — YYYY-MM-DD: <answer>

## Open
- <finding> — <who acts> — <since>
```
