import Flutter
import UIKit
import UserNotifications

@main
@objc class AppDelegate: FlutterAppDelegate, FlutterImplicitEngineDelegate {
  private var bridge: FlutterMethodChannel?
  private var pending: [String:String]?
  private var listening = false
  private var registrationFailure: String?
  override func application(_ application: UIApplication, didFailToRegisterForRemoteNotificationsWithError error: Error) {
    let e = error as NSError
    registrationFailure = "\(e.domain) (\(e.code)) · \(e.localizedDescription)"
    super.application(application, didFailToRegisterForRemoteNotificationsWithError: error)
  }
  override func application(_ application: UIApplication, didRegisterForRemoteNotificationsWithDeviceToken deviceToken: Data) {
    registrationFailure = nil
    super.application(application, didRegisterForRemoteNotificationsWithDeviceToken: deviceToken)
  }

  override func application(_ application: UIApplication,
    didFinishLaunchingWithOptions launchOptions: [UIApplication.LaunchOptionsKey: Any]?) -> Bool {
    let result = super.application(application, didFinishLaunchingWithOptions: launchOptions)
    let center = UNUserNotificationCenter.current()
    center.delegate = self
    let actions = [("approve","Kabul et"),("reject","Reddet")].map {
      UNNotificationAction(identifier: $0.0, title: $0.1, options: [.authenticationRequired,.foreground])
    }
    center.setNotificationCategories([UNNotificationCategory(identifier:"GUARDIAN", actions:actions,intentIdentifiers:[],options:[])])
    return result
  }
  func didInitializeImplicitFlutterEngine(_ engineBridge: FlutterImplicitEngineBridge) {
    GeneratedPluginRegistrant.register(with: engineBridge.pluginRegistry)
    guard let registrar = engineBridge.pluginRegistry.registrar(forPlugin:"GuardianDecisions") else { return }
    bridge = FlutterMethodChannel(name:"pcguardian/actions",binaryMessenger:registrar.messenger())
    bridge?.setMethodCallHandler { [weak self] call, result in
      if call.method == "notifyUpdate", let args = call.arguments as? [String:String],
         let version = args["version"], let body = args["body"] {
        let content = UNMutableNotificationContent()
        content.title = "PC Guardian v" + version
        content.body = body
        let request = UNNotificationRequest(identifier: "guardian.version", content: content, trigger: nil)
        UNUserNotificationCenter.current().add(request) { error in
          DispatchQueue.main.async { result(error == nil) }
        }
        return
      }
      if call.method == "source" {
        let link = "sidestore://source?url=https://raw.githubusercontent.com/hamzahayriburan-bit/PC-Guardian/updates/mobile/source.json"
        guard let url = URL(string: link) else { result(false); return }
        UIApplication.shared.open(url, options: [:]) { success in result(success) }
        return
      }
      if call.method == "registerAPNs" {
        self?.registrationFailure = nil
        UIApplication.shared.registerForRemoteNotifications()
        result(Bundle.main.bundleIdentifier)
        return
      }
      if call.method == "apnsFailure" {
        result(self?.registrationFailure)
        return
      }
      guard call.method == "ready" else { result(FlutterMethodNotImplemented);return }
      self?.listening = true
      result(self?.pending)
      self?.pending = nil
    }
  }
  override func userNotificationCenter(_ center: UNUserNotificationCenter,
     didReceive response: UNNotificationResponse, withCompletionHandler completionHandler: @escaping () -> Void) {
    let content = response.notification.request.content
    let op = response.actionIdentifier
    if content.categoryIdentifier == "GUARDIAN" && ["approve","reject"].contains(op) {
      var data = ["op":op]
      for key in ["id","game","minutes","kind"] { data[key] = content.userInfo[key] as? String }
      if listening {bridge?.invokeMethod("decision",arguments:data)} else {pending=data}
      completionHandler()
      return
    }
    super.userNotificationCenter(center,didReceive:response,withCompletionHandler:completionHandler)
  }
}
