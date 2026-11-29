---
title: "The phone can't be a TollGate"
description: "Two models for selling internet from a phone, what Android actually permits, and an experiment that rules out one of them."
status: "research / questions open"
date: 2026-11-29
---

# The phone can't be a TollGate

A router can be a TollGate because a router has `netfilter`. It can hold a packet, drop it,
count the bytes, and release it when money arrives. That is the whole mechanism: money in,
firewall rule out.

A phone has no `netfilter`. A normal Android app cannot see, hold, or drop another device's
packets. So if you want to sell internet *from a phone*, something else has to be the valve.

There are exactly two places to put it, and they are not variations on a theme — they are
different products with different economics. This note separates them, then answers one question
with an experiment rather than an opinion: **can an Android app be a hotspot and a relay at the
same time, and can it even see its hotspot clients?**

The short version: **no, and no** — unless the phone is rooted or you ship the device yourself.
But that conclusion is narrower than it sounds, and FIPS turns out to be on the right side of it.

## The two models

![Two panels. Left: Model A, where three customer devices each run fips2go with their own key and
address, reaching a seller phone that only peels, and an exit that bills each peer's own address.
Right: Model B, where keyless customers take pooled addresses from a seller phone that must forward
their traffic, and an exit that sees one pool address rather than per-customer identity. A red
arithmetic panel below shows that a sequential address pool collapses every customer onto the same
inner IPv4.](assets/phone-models-a-b.png)

*Above: in Model A the customer brings a key, so nothing has to be translated. In Model B the
customer brings nothing, so the phone must become a relay — and the exit loses the ability to tell
customers apart by address.*

### Model A — every customer is a peer

The customer runs a FIPS node on their own device. They have their own key, therefore their own
`fd…` address, therefore their own identity on the mesh. When they buy access, the seller's phone
simply seats *their* address into a paid exit account.

This is elegant because nothing has to be invented. The exit already bills by address, and a
key-derived address is unique in practice. No translation layer, no address pool, no mapping table
that can drift.

The cost is entirely in distribution: **the customer must have an app.**

### Model B — the customer is carried

The customer brings nothing but a device. They associate to the seller's hotspot and get a plain
DHCP lease. The seller's phone terminates their traffic, assigns them an address out of a pool it
controls, and re-originates that traffic onto the mesh under *its own* key.

The customer needs no software at all — which is why this model keeps pulling people back to it.
The cost is that the phone must become a relay.

### Why the distinction matters more than it looks

The exit derives each member's inner IPv4 from bytes 1–3 of the member's address:

```
bits  = (addr[1] << 16 | addr[2] << 8 | addr[3]) & 0x3FFFFF
inner = 100.64.(bits >> 8).(bits & 0xFF)
```

With key-derived addresses those bytes are effectively random, so collisions are rare. With a
**sequential address pool they collide by construction**. I checked this rather than trusting the
formula:

| address | bytes 1–3 | inner IPv4 |
|---|---|---|
| `fd11:2233:4455:6677:8899:aabb:ccdd:0001` | 11, 22, 33 | 100.81.34.51 |
| `fd11:99aa:bb11:2233:4455:6677:8899:aabb` | 99, aa, bb | 100.81.153.170 |
| `fd01::1` | 00, 00, 00 | 100.65.0.0 |
| `fd01::2` | 00, 00, 00 | **100.65.0.0** |
| `fd01::3` | 00, 00, 00 | **100.65.0.0** |
| `fd01:0a2b:3c4d::1` | 0a, 2b, 3c | 100.65.10.43 |
| `fd01:0a2b:3c4e::1` | 0a, 2b, 3c | **100.65.10.43** |

A naive `fd01::1, ::2, ::3` pool gives every customer the same inner IPv4. The exit gives the first
claimant a v4 seat and marks everyone else `no4` — IPv6-only, which fips2go cannot use. So a naive
pool produces **one working customer and N−1 dead ones**, and it fails in a way that looks like it
is working.

The fix is pool-shaped, not daemon-side: vary bytes 1–3 per customer, i.e. a /48 each.
`fd01:0b00:0000::2` → `100.65.11.0`, `fd01:0b01:0000::2` → `100.65.11.1`, and so on.

## The experiment: can Android be a hotspot *and* a relay?

This is the question that decides whether Model B exists at all. Two sub-questions:

1. **May an app run a WiFi hotspot and a `VpnService` at the same time?**
2. **Can it see the MAC addresses of its hotspot clients?**

I answered these from AOSP source rather than from blog posts, because this is the kind of thing
where folklore is confidently wrong in both directions.

### Result 1 — a normal app cannot see its hotspot clients at all

`WifiManager.SoftApCallback` is annotated `@SystemApi @hide`. That means an ordinary app cannot
even *register* to be told who connected. Client enumeration is not a matter of permissions; the
callback interface itself is not in the public SDK.

The per-client control APIs are all `@SystemApi @hide` as well:

| API | Purpose | Annotation |
|---|---|---|
| `SoftApConfiguration.setBlockedClientList()` | refuse a MAC | `@SystemApi @hide` |
| `SoftApConfiguration.setAllowedClientList()` | allow a MAC | `@SystemApi @hide` |
| `SoftApConfiguration.setMaxNumberOfClients()` | cap clients | `@SystemApi @hide` |
| `SoftApConfiguration.setClientControlByUserEnabled()` | enable per-client approval | `@SystemApi @hide` |
| `WifiManager.SoftApCallback` | observe clients | `@SystemApi @hide` |
| `WifiManager.startSoftAp()` | run the AP | `@hide` |

And the permission behind them:

```xml
<permission android:name="android.permission.NETWORK_SETTINGS"
    android:protectionLevel="signature" />
```

`signature` is the decisive word. It does not mean "dangerous, ask the user." It means **only apps
signed with the platform key may hold it**. No Play Store app can, no matter what it declares in its
manifest. Root can grant it; nothing else can.

### Result 2 — a `VpnService` does not see tethered traffic

From AOSP's own `VpnService` documentation:

> "Each read from the descriptor retrieves an outgoing packet **which was routed to the interface**."

The tun receives traffic **routed to it**. Tethered client traffic is not routed to your app's tun —
it is forwarded by the tethering stack, out the upstream interface, through kernel forwarding. Two
different paths.

`addRoute()` lets you route *destinations* into the tun, but the source is still the phone's own
stack. There is no public API to redirect `wlan1`→`wlan0` forwarding into a userspace tun, and
`addAllowedApplication()` filters by *package name* — installed apps — not by network interface or
hardware address. A tethered client is not a package your app can name.

GrapheneOS maintainers say the same thing from the user side: hotspot traffic is not routed through
the VPN. And `VPNHotspot` — the app that does share a VPN over a hotspot — ships its whole product
behind **"root required"** for exactly this reason. Three independent confirmations.

### So what *does* work

| | hotspot client visibility | relay customer traffic |
|---|---|---|
| stock Android | **no** | **no** |
| rooted Android | yes (iptables/`NETWORK_SETTINGS`) | yes |
| iOS | no API exists | no |
| dedicated hardware you ship | yes | yes |

**A phone-as-TollGate is a rooted-Android product or a dedicated device — not a normal app, and not
iOS at all.**

## The bypass blocks IP forwarding. It does not block a UDP socket.

![Two panels, same naming as the previous figure. Left, in green: Model A, the peer model, where
customer and seller are both fips nodes and a customer phone's packet arrives at the seller's node as
an ordinary UDP datagram. Right, in red: Model B, the gateway model, where only the seller runs fips
and a keyless device's traffic is forwarded in the kernel, never entering the app's tun, so it cannot
be counted or sold. A middle band states the one-sentence distinction.](assets/phone-bypass.png)

That distinction is the whole thing, and it is narrower than "the phone can't be a gate."

> **Blocked:** intercepting packets that *other devices* send toward the internet. That path is
> kernel forwarding, and it never enters a userspace tun.
>
> **Allowed:** receiving UDP that another device addresses *to you*. That is an ordinary socket,
> bound to an interface your app chose.

A **gateway** needs the first. A **mesh peer** needs only the second. And FIPS only ever needed the
second.

### Why FIPS's own access model dodges the bypass entirely

From `docs/how-to/set-up-open-access-ssid.md`, describing FIPS's standard access network:

> "The network intentionally provides **no internet**… After that, the network is marked 'connected,
> no internet' (unvalidated) and the phone keeps **cellular as its default route** while staying
> associated — normal apps never notice the FIPS network exists. **FIPS apps bind their sockets to
> the Wi-Fi network explicitly**, so mesh traffic flows over Wi-Fi while everything else uses
> cellular."

Read that again, because it inverts the premise. There is no "bypass" to defeat because there is
nothing being routed that needs intercepting. The open `!FIPS` SSID serves DHCP and mDNS and
*deliberately no upstream*. Every device keeps cellular for normal internet. FIPS traffic is a **UDP
conversation between peers** on the Wi-Fi link, and each FIPS app binds its socket to that interface
on purpose.

So the traffic that would have been "bypassed" doesn't exist. The phone isn't carrying anyone's
internet — it's peering. That is also why `fips2go` is a **per-app split tunnel** rather than a
network-wide intercept, and why Myco is the same shape: peer-to-peer app sharing over a FIPS mesh,
no gateway duty.

### What this rules out, precisely

**Ruled out on stock Android:**

- fips2go as a seller to customers who don't run FIPS — it is a per-app tunnel; it never sees them.
- Myco as a gateway — same platform limit, and it isn't trying to.
- `tollgate-android` selling to non-FIPS devices. Its README says *"FIPS mesh networking solves the
  Android gateway problem — no firewall rules or OS fork needed."* That claim is **true for taking
  payment and true for peering, but false for gatewaying keyless devices.** Worth correcting before
  someone builds on it.

**Not ruled out at all:**

- A phone selling access **to devices that already speak FIPS.** Every customer holds a key, gets an
  address, and is seated into a paid exit account. No interception anywhere. Works on stock Android.
- A phone selling **exit access by identity.** Metering happens at the exit, keyed on who is asking,
  not on an address the phone had to intercept.

## Where the valve actually goes

![Two panels. Top in blue: the hotspot valve, where an unpaid customer is associated but refused
association or blocked by MAC, and a paid customer is re-admitted. Bottom in violet: the relay, where
a keyless customer's traffic is terminated at a tun, mapped to a stable pool address, and
re-originated under the phone's own key toward the exit.](assets/phone-two-valves.png)

Two distinct mechanisms get called "the valve," and conflating them causes most of the confusion.

**The association valve** is real and crude: refuse the device. Block its MAC, or deauthenticate it
and let it rejoin. Its granularity is one device, on or off. No byte metering, no per-destination
rules, no "you have 200 KB left." But it is the right shape if you are selling **time on an access
point** rather than bytes on a link: session = association, money = "may associate until T."

**The byte valve** is what a router does with `netfilter`, and what the exit node does with its
accounts. That one requires the packet path, and on a phone it requires root.

The useful decomposition: **metering by bytes at the exit, admission by association at the hotspot.**
Each mechanism runs where it can actually work.

On a phone there is no `by_v6` to key on at the exit either, because **the exit never sees the
customer's address at all** — it sees the phone. So the relay design is not "patch the daemon": it
is that the app maps MAC → pool address and `put`s **one account per customer** carrying that
address. The exit already bills by address and already accepts arbitrary addresses. Zero daemon
changes for that path.

Which means the honest reading of Model B on rooted Android is that you should not port `fips-exitd`
at all. What is left after stripping the mesh, the key and the inner==outer check is **a hotspot NAT
with a byte counter** — a smaller, separate component. The three real items:

1. **Hotspot NAT with a userspace byte counter** — new component, not a `fips-exitd` patch.
2. **Pool addresses that vary bytes 1–3** — a /48 per customer, as computed above.
3. **State that survives being killed.** Android kills background processes. A memory-only ledger
   either refunds or strands everyone, and both are money bugs. Your app needs its own persistent
   ledger because the exit's is memory-only too.

## Proof of work as payment: measured, and it does not hold

If a customer has no wallet and no app, one obvious idea is to let them mine their own ecash — hand
them a block template, take the shares. It is worth killing properly rather than waving away, so it
was measured.

SHA-256d was compiled to `wasm32` with `clang -O3` (midstate, two compressions per nonce), run in
V8, and self-checked by reproducing the genesis block hash. Result: **833 kH/s on one core** of an
i5-8350U, which cross-checks against real in-browser phone measurements (Pixel 9 ≈ 837 kH/s, Galaxy
S24 ≈ 1.24 MH/s, iPhone 12 ≈ 620 kH/s).

At today's chain state (difficulty 145.09 T, hashprice ≈ $25.84/PH/day):

| | value |
|---|---|
| one hash | $2.99e-19 |
| a mid-range phone, full CPU, 24/7 | **$2.2e-8/day** |
| 30 seconds of phone work | $7.5e-12 |
| one sat (one 21 MiB step) | 1.99e15 hashes = **75 years of a Pixel 9** |
| days to earn $0.50 | 23 million |

The gap is about **eleven orders of magnitude**, and it is structural: block difficulty is a global
constant you cannot negotiate, so a share's expected value is fixed at ~$1e-19 no matter what you
price your access at.

The variants that get proposed do not survive either:

- **Anti-Sybil gate** — the only sound use, and weak: a phone at 0.84 MH/s against a GPU at 2.5 GH/s
  is a 3,000× attacker advantage, and a few minutes of free-tier cloud VM mints a week of tokens.
- **Pay expected value** — impossible. The payment is eight orders below one sat, the smallest
  representable token.
- **Lottery** — a ticket is worth $9e-12; to be worth $0.50 the jackpot must be ~$10^16.

**Real ecash mining does exist**, and it is worth knowing about: `vnprc/hashpool` is a Stratum V2
fork where each accepted share mints an **eHash** Cashu token, with a working CDK mint. But it is
**testnet4-only and early**, and the Cashu blog's own announcement says "your ehash will be rugged."
No project anywhere does browser → ecash.

So: don't call it "mine and pay." If PoW appears at all it is *"prove you're human"* — difficulty 4–5,
about a second — or a free tier gated by work rather than money. The honest mining path is an ASIC or
a Bitaxe behind the gate, where the numbers are thin but real, not a browser.

## What FIPS already gives you

![Two panels. Left: a toolkit app containing a MAC and hotspot layer above the fips library, with
the TUN handoff between them shown as app-owned, and a red box listing what fips should not learn.
Right: the three separated layers — app, fips library, fips-exitd — and the list of what fips must
add.](assets/phone-fips-library.png)

The crate is `fips-mesh` with an explicit `[lib] name = "fips"`. It is a **library** with binaries
attached — not a daemon you must shell out to. CI has an `android-check` job cross-compiling
`aarch64-linux-android` and `armv7-linux-androideabi`, and its comment says it outright: *"FIPS runs
on Android as an embedded library — the host app owns the TUN (an Android VpnService), so there are
no daemon binaries to package."*

The embedder seam is already built:

```rust
Node::enable_app_owned_tun()       -> (TunOutboundTx, Receiver<Vec<u8>>)
Node::enable_app_owned_udp_fd()    -> Receiver<AppOwnedUdpSocket>
Node::enable_app_owned_ble_radio() -> Arc<BleRadioSlot>
```

**Your app owns the fd, FIPS owns the packets.** The relay loop lives in your code — read the tun,
push to `TunOutboundTx`; pull from the `Receiver`, write to the tun. On Android the platform TUN
stubs are deliberately no-ops, with the comment *"FIPS never creates or configures a system TUN
here."*

So the layering is:

1. **Your app** — MAC, lease, session, price, Cashu, pool address.
2. **fips library** — key, mesh, tun packets, udp fds, BLE. Transport only.
3. **`fips-exitd`** — accounts, bytes, `until`, enforcement. The *other* daemon, on the exit node.

Note what is absent from layer 2: nothing about MACs, leases, DHCP, pricing or sessions. **FIPS should
never learn what a MAC is.** It authenticates a *key* per link via Noise IK; a MAC cannot be a key.
"Derive a key from a MAC" is the thing to avoid — a MAC is an assertion about who is asking, not
entropy, and TollGate already derives MAC *from* pubkey, never the reverse, for exactly this reason.

The remaining work is not where you would expect: the **binding layer** (no JNI or UniFFI in-tree;
Rust→Kotlin glue is real engineering), getting the app-owned TUN path **blessed as supported**
rather than internal, and an Android build recipe beyond `cargo check`. iOS is new work, not
existing.

## What this means for Model A

![Five tiers stacked, each with three columns: what the customer brings, what it needs, and whether
it works on a plain-HTTP captive portal. Tier 3, a native FIPS app, is post-purchase. Tier 2, a PWA,
needs service workers and so needs HTTPS. Tier 1b, camera QR scanning, needs HTTPS and is blocked in
the iOS captive browser anyway. Tier 1a, pasting a token into a page, works on plain HTTP because
Cashu needs only getRandomValues and shipped JavaScript. Tier 0, a typed Cashu string, needs no
JavaScript at all and is immune to the certificate question.](assets/phone-access-ladder.png)

Read the figure by its right-hand column, because that column is the whole argument.

**Tiers 0 and 1a work over plain HTTP. Tiers 1b and 2 do not.** That is the cascade: the only things
you can sell before a certificate exists are a pasted token and a typed string, so both have to be
complete sales paths rather than conveniences. Everything above them is a later upgrade, and tier 3
is not on the cascade at all, because an installed app does not get served by the portal.

The three columns then say *why* each tier sits where it does. Tier 2 needs `navigator.storage` and a
service worker, and both are absent on HTTP — so a PWA is impossible pre-auth there, quite apart from
the manual install step. Tier 1b needs `getUserMedia`, and the token itself would be fine on HTTP but
the camera is not, and on iOS it is reported blocked in the captive-portal browser even on HTTPS. Tier
1a needs only `getRandomValues` plus one bundled script, which is why it survives. Tier 0 needs a
typed string.

Two of the prerequisites are things a design review would not think to ask. Cashu needs **no**
`crypto.subtle` — a hand-written BDHKE matched `cashu-ts` byte for byte on an insecure origin — so the
wallet is fine, but `getRandomValues` is the only randomness API that works there, and that is a detail
that decides whether your library loads. And WebCrypto has **no secp256k1 at all**, so shipping WASM is
mandatory on both transports; HTTPS does not buy you the curve.

The practical consequence is a sizing rule rather than a feature: a tier-1a wallet is about 30 KB
gzipped if the four NUT-00 calls are hand-written, versus 77 KB for a bundled `cashu-ts`, and 100
outputs blind in about 0.4–0.8 s of throttled JavaScript. First paint is the whole game on a captive
portal, so those two numbers matter more than the API surface.

Model A needs an app on every customer device, without exception, and the reason is structural: to be
a peer you must have an `fd…` address, send packets with it as the inner source, and complete the
Noise IK handshake. A browser can do none of the three. A PWA cannot either — not because of Cashu,
but because **a PWA cannot be a packet-originating endpoint.** It can pay; it cannot be routed.

That leaves distribution as the real problem, and it is worse than it looks:

- **App store** — works, but the customer must know in advance. Inside a captive portal sheet they
  cannot install.
- **APK from the portal** — technically possible, but Android demands "allow unknown sources,"
  several dialogs, and the download runs over the connection they have not paid for yet.
- **iOS** — no sideloading without a developer account or TestFlight, and TestFlight invites are not
  captive-portal-shaped. De facto: App Store only, installed beforehand.

Which is why the practical key is a **small free allowance before payment** (say 10 MB). Without it
the customer cannot download the app they need in order to pay. That single design decision is what
makes Model A usable at all.

Meanwhile the zero-install path is not a PWA wallet — a Cashu token is a **bearer string**. The exit
can redeem it against the mint without the client doing any cryptography. Sell a QR, accept a pasted
string. That works on any phone with a camera.

### The tiers above 1a need a certificate — and one I understated

I originally drew the captive-portal wallet as working from a plain-HTTP page. Tier 1a does work there,
but 1b and 2 do not, and this is the single hardest prerequisite in the design. It was measured on this
LAN rather than assumed —
a page served from `http://192.168.x.x` was probed for each API:

| API | `http://192.168.x.x` | `https://192.168.x.x` |
|---|---|---|
| `crypto.subtle` | **`undefined`** | object |
| Service Worker | **absent** | registers |
| `caches` | **`undefined`** | object |
| `navigator.storage` | **absent** | present |
| `crypto.getRandomValues` | works | works |
| `localStorage` / IndexedDB | work | work |

That is by specification: W3C Secure Contexts grants "potentially trustworthy" only to `https`,
`127.0.0.0/8`, `::1/128` and `localhost`. A 192.168 address is not on the list. So a plain-HTTP
captive portal loses `crypto.subtle`, service workers, the camera and install prompts in one stroke.

The trap underneath it: `crypto.getRandomValues` keeps working in an insecure context, so
`if (crypto)` passes and `.digest()` throws later. And WebCrypto has no secp256k1 at all — only
P-256/384/521 and Ed25519/X25519 — so Cashu's BDHKE and Schnorr need shipped WASM **regardless** of
transport.

The good news, also measured: Cashu does not need `crypto.subtle`. A hand-written NUT-00 BDHKE on
`@noble/curves` produced byte-identical `B_` and `C` to cashu-ts, in an insecure origin where
`subtle` was `undefined`. The crypto is not the blocker. **The certificate is.** A self-signed cert
does not help either — nobody taps through a warning in a captive-portal mini-browser, so the portal
needs a real CA-trusted name resolving to the router. That is a deployment problem, and it gates
every tier above 0.

## If value ever touches the browser

One finding deserves to be a design rule rather than a caveat, because it is where a zero-install flow
quietly loses money.

A captive-portal tab is destroyed after authentication — that is normal captive-portal behaviour, not a
bug. The WBA's captive-portal documentation states that browser behaviour varies in "memory usage,
local storage, JavaScript support," and that written cookies are destroyed when the mini-browser
closes. `navigator.storage.persist()` returned **false** for an ephemeral portal origin in testing, and
a portal tab will essentially never be granted persistent storage.

The loss scenario, spelled out:

1. Customer connects, the portal generates a seed into IndexedDB, mints 64 sats, pays.
2. The router sees a valid unspent token and provisions access.
3. The captive-portal tab closes. **The change proofs are gone.**
4. If the seed lived in the same evicted store, there is nothing to restore from.

That is the default outcome, not an edge case. So the rule is: **never let the browser hold value
across the auth boundary.** Value should exist only as (a) a BOLT11 invoice the user pays, or (b) a
token the router has already accepted. No change, no leftovers. Price in exact sats per step so there
is no change proof to lose, and use NUT-08 to sweep any Lightning overpayment — that is precisely what
it is for.

On iOS the pressure is stronger: WebKit's ITP deletes all script-writable storage after seven days of
Safari use without interaction on the site. Home-Screen web apps are exempt from that cap, but a
captive-portal tab is not, and an installed PWA is post-purchase by definition. (I had this backwards
earlier — the seven-day cap does not apply to installed web apps, only to script-written cookies and to
ordinary tabs.)

One further note for anyone building the portal: Android's captive portal is a **WebView** by default,
not real Chrome, unless the portal implements RFC 8908 and returns
`x-android-use-custom-tabs: 361335020`. That is a cheap win with a large capability difference, and it
was verified against AOSP.

## Verdict

- **On stock Android: Model B is impossible.** Not "hard" — impossible. Two independent
  signature/permission walls.
- **On rooted Android: Model B is possible**, and cheaper to build than Model A because you don't
  have to distribute anything to customers. But it is a hotspot NAT with a counter, not a port of
  `fips-exitd`.
- **On iOS: both models are impossible** for the seller's side. Don't promise it.
- **Model A works on stock Android for the seller**, but requires an app on every *customer* device,
  which is the harder problem of the two.

The bypass question resolves in FIPS's favour: because FIPS's access model uses an internet-less SSID
and explicit socket binding, **stock Android can peer and sell even though it cannot gateway.**
"Phone can't be a gateway" is true. "FIPS on a phone can't sell access" is false — it just can't sell
it to devices that don't run FIPS.

## Open questions, for fr34aky

These are the ones I cannot answer from code, and they decide the shape of any build. I would rather
put them plainly than guess:

1. **Is `enable_app_owned_tun` supported for third-party embedders, with a stable signature?** The
   seam clearly exists and CI guards the Android cfg paths, but these read as internal hooks for
   fips2go rather than a published embedding API. If they are stable, a toolkit app can depend on
   fips instead of forking it. If not, that is the conversation to have before anyone builds.

2. **Can a relay forward in userspace with per-customer addressing, or does it need the nftables
   gateway module?** `gateway/nat.rs` drives nftables through the rustables netlink API, and
   `control.rs` states that gateway operation requires root. A userspace forwarding loop fits the
   `VpnService`-shaped TUN that Android hands an app; nftables forces root. This decides whether a
   phone-as-gate is a rooted product or something a normal app can do.

3. **On stock Android, is a paid-exit peer model in scope at all** — a phone that sells exit access to
   other FIPS devices, with no gateway duty? That is the one shape the platform does not obstruct,
   and I would like to know whether it conflicts with how you see paid exits being sold.

4. **Should `ACCESS=paid` be advertised on a TollGate-gated exit?** My reading is no: the word means
   "my own paid service runs here" and would send buyers to a shop that does not exist. A
   TollGate-fronted exit should be found through TollGate's own advertisement instead. Worth
   confirming, because it is a naming decision that is hard to reverse.

5. **The one contract gap I could not work around:** `drop <account>` deletes immediately, and a
   later `usage <name>` answers `err no-account`. A gate that settles *after* dropping loses the last
   window of every session. Is "settle then drop" acceptable, or would you rather have a readable
   post-life for a dropped account?

## Method

Everything above came from source, not summaries.

- **Android APIs**: AOSP `packages/modules/Wifi/.../SoftApConfiguration.java` and `WifiManager.java`
  at `refs/heads/main`, read for `@SystemApi`/`@hide` annotations and Javadoc. Permission protection
  levels from `frameworks/base/core/res/AndroidManifest.xml`.
- **VpnService semantics**: `frameworks/base/core/java/android/net/VpnService.java` — the class
  Javadoc on routing, plus `addRoute()`/`addAllowedApplication()` docs.
- **The tethering bypass**: corroborated three ways — the AOSP Javadoc above; GrapheneOS maintainers
  stating hotspot traffic is not routed through the VPN; and `VPNHotspot`'s README, whose entire
  product ships behind "root required" because of it.
- **FIPS's access model**: `docs/how-to/set-up-open-access-ssid.md`.
- **fips2go / Myco / tollgate-android**: their READMEs — per-app split tunnel, peer-to-peer nsite
  sharing over a FIPS mesh, and a payment client respectively.
- **Exit accounting**: `fips-exit` `src/main.rs` — `inner_ipv4()`, `seat()`, `by_v6`,
  `MAX_MEMBERS = 32`, `HOLD_DOWN = 300s`.
- **FIPS embedding**: `fips-upstream` `Cargo.toml`, `.github/workflows/ci.yml` `android-check`,
  `src/node/mod.rs` `enable_app_owned_*`, `src/ipv6tun/tun.rs` Android platform stubs.
- **Pool arithmetic**: computed, not assumed — the table above was generated by evaluating the actual
  `inner_ipv4()` bit logic against real addresses.
- **Secure-context behaviour**: probed against a page served from this LAN over both plain HTTP and
  HTTPS — `crypto.subtle`, service workers, `caches` and `navigator.storage` all absent over HTTP.
  Crypto feasibility cross-checked by hand-writing NUT-00 BDHKE and byte-matching `B_` and `C`
  against `cashu-ts` in an insecure origin.
- **Proof-of-work numbers**: SHA-256d compiled to `wasm32` with `clang -O3`, run in V8, self-checked
  by reproducing the genesis block hash; cross-checked against published in-browser phone hashrates.
- **Browser capability matrix**: 20 API rows against iOS and Android behaviour, drawn from
  caniuse/MDN BCD, WebKit's storage-policy posts and AOSP; uncertain items marked unverified rather
  than guessed.

**What I did not do:** run this on a physical Android device. There was no device and no Android SDK
on this machine, so I confirmed the two walls at the API-definition level, which is where the
constraint actually lives. A rooted phone would falsify or confirm it in five minutes: the fastest
check is whether `setBlockedClientList` throws `SecurityException` on a non-platform-signed build.
