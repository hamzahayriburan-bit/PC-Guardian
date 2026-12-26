# PC Guardian Mobile

A Flutter companion for the Windows PC Guardian client. Both phones connect directly over local Wi-Fi. The Windows administrator panel can stay closed.

## Pair a device

1. In the Windows client, open Remote Management. Set an application password and display the local IP address and device code.
2. On the same trusted private network, open the mobile app. Enter the private IPv4 address, the full 32-character code from the PC and the application password. On iOS, allow local network access.
3. Choose Everyday or Gaming. Check the category before confirming a change. Adding minutes manually clears the pending request for that category. Use Accept or Decline to send a reply.
4. Disconnect to clear the session. The password stays in memory during the session. The app polls every five seconds while visible and has no background push service.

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

