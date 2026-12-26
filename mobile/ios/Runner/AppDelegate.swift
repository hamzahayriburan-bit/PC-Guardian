import Flutter
import UIKit
import UserNotifications

@main
@objc class AppDelegate: FlutterAppDelegate, FlutterImplicitEngineDelegate {
  private var bridge: FlutterMethodChannel?
  private var pending: [String:String]?
  private var listening = false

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
