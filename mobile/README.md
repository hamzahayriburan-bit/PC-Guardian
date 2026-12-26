# PC Guardian Mobile

A Flutter companion for the Windows PC Guardian client. Both phones connect directly over local Wi-Fi. The Windows administrator panel can stay closed.

## Pair a device

1. In the Windows client, open Remote Management. Set an application password and display the local IP address and device code.
2. On the same trusted private network, open the mobile app. Enter the private IPv4 address, the full 32-character code from the PC and the application password. On iOS, allow local network access.
3. Choose Everyday or Gaming. Check the category before confirming a change. Adding minutes manually clears the pending request for that category. Use Accept or Decline to send a reply.
4. Disconnect to clear the session. Disconnecting leaves any enabled notification subscription active. Version 0.2.0 adds optional Firebase alerts. Enabling them stores the connection details in secure storage so the notification actions can send decisions. Turn them off before disconnecting to remove those saved details.

The app checks the TLS certificate against the supplied code before sending credentials over TCP 47836. Do not forward this port to the internet. If a change times out, check the balance before repeating it.

## Development

Use Flutter 3.50.4 and Dart 3.14. Run these commands inside this folder.

```sh
flutter pub get
flutter analyze
flutter test
flutter build apk --release
```

The Android configuration uses local debug signing for personal testing. Configure a private release keystore before store distribution. On macOS with Xcode, use `flutter build ios --release --no-codesign` to check compilation. A signed build with a registered bundle identifier and provisioning is required to install on an iPhone. Keep signing files and credentials outside the repository.



## Mobile data and notifications (0.2.0)

Use a Windows client with Tailscale support (3.0.1 or later) and enroll the phone and Windows PC in the same private tailnet. Use the PC's 100.x address when enabling alerts so a tap can reach it away from home. Restrict access to TCP 47836 for the intended devices. No router forwarding is needed.

An unconfigured build can manage computers directly. Alerts additionally need Firebase client settings, a sender on the Windows client, and an APNs-enabled profile matching the iOS bundle. The GitHub artifact is unsigned and excludes project-specific Firebase settings. For local packaging, supply the Android Firebase resources to the app and include GoogleService-Info.plist in the iOS app bundle before signing. Never bundle a service account key. Notification data contains the category, duration, request ID and decision. Passwords and free-text reasons stay out of push payloads.
