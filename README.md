# brickline-ios-ci
CI-only copy of the Brickline Web iOS (Capacitor) shell. Builds for the iOS Simulator and records an App Review screen video. No secrets, no app source: the app content is the live website.

## wrap/invoices, wrap/social, wrap/mail (2026-11-27)
Same Capacitor URL-loader shell for Brickline Invoices (invoices.bricklineweb.com), Brickline Social (social.bricklineweb.com) and Brickline Mail (bricklinemail.com).
Only config, Info.plist, icons and splash images; the app content is the live website. Workflow `build-wrappers.yml` builds them unsigned for iOS devices (no secrets).
