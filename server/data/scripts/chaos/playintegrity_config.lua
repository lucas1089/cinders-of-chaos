-- Play Integrity for the official Android client (O828; playintegrity.lua, playintegrity_core.lua; server/README.md
-- "Raising the cost of a memory dump (O828)", docs/CLIENT_HARDENING.md). Off by default: the owner turns it on after the
-- Google setup of the README section. chaos-ctl.sh hardening-status prints these values.
if not Chaos then
	dofile("data/scripts/chaos/chaos_constants.lua")
end

Chaos.playIntegrity = {
	-- the server switch. false: no Android client is asked, nothing changes (the default)
	enabled = false,
	-- "log": a device that fails is logged only. "enforce": it gets the message and is logged out after kickDelay seconds.
	mode = "log",
	-- the command that asks Google about a token, run in the background with the token file's path as its one argument
	-- (it writes <file>.verdict next to it). "" = no verifier: every token is "unverified", logged and let in.
	-- The repository's verifier: "python3 -I <checkout>/server/deploy/play_integrity_verify.py one"
	verifier = "",
	-- where the token files go (created by the server; the verifier removes the token and leaves the verdict)
	spoolDir = "data/chaos_playintegrity",
	-- seconds the client has to send its token, and the verifier to answer, after the nonce
	tokenTimeout = 30,
	verdictTimeout = 20,
	kickDelay = 4,
	-- only clients whose hello says release build (CHAOS_HARDEN_RUNTIME) are asked; a development APK is left alone.
	-- The hello is the client's own word: set false to ask every Android client.
	onlyRelease = true,
	-- what a verdict must say (Google's decoded token, tokenPayloadExternal)
	packageName = "com.cindersofchaos.client",
	requireDevice = true, -- deviceRecognitionVerdict has MEETS_DEVICE_INTEGRITY (a real, not rooted, certified device)
	requireApp = true, -- appRecognitionVerdict PLAY_RECOGNIZED (the APK Google Play has, not a rebuilt one)
	requireLicensed = false, -- appLicensingVerdict LICENSED (installed from Play): false while the APK is also sideloaded
	maxAgeSeconds = 300, -- requestDetails.timestampMillis no older than this
	-- an APK built without the Play Integrity library answers "unavailable": "enforce" refuses it only when this is true
	refuseUnavailable = false,
}
