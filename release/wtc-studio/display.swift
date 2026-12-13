import CoreGraphics
import Foundation
import AppKit
let d = CGMainDisplayID()
let options = [kCGDisplayShowDuplicateLowResolutionModes as String: true] as CFDictionary
let modes = (CGDisplayCopyAllDisplayModes(d, options) as? [CGDisplayMode]) ?? []
func label(_ m:CGDisplayMode) -> String {
    return "\(m.width)x\(m.height) @ \(m.pixelWidth)x\(m.pixelHeight)"
}
func report(_ note:String){
    if let m=CGDisplayCopyDisplayMode(d){print(note, label(m))}
}
print("Capture permission:", CGPreflightScreenCaptureAccess())
report("Initial:")
print("Supported modes (logical @ pixels):",Set(modes.map(label)).sorted().joined(separator:" | "))
let target = ProcessInfo.processInfo.environment["STUDIO_WIDTH"] == "1280" ? 1280 : 1920
let wish = [(target,target * 9 / 16)]
for (w,h) in wish {
    let choices=modes.filter{$0.pixelWidth==w && $0.pixelHeight==h && $0.width==w && $0.height==h}
    guard let m=choices.max(by:{$0.width<$1.width}) else { continue }
    if let initial=CGDisplayCopyDisplayMode(d), label(initial)==label(m){break}
    let err = CGDisplaySetDisplayMode(d,m,nil)
    print("Request",label(m),err.rawValue)
    if err == .success { break }
}
Thread.sleep(forTimeInterval:1.7)
report("Selected:")
print("Main bounds:", CGDisplayBounds(d), "Display ID:", d)
if CommandLine.arguments.count>1 {
    try "ready".write(toFile:CommandLine.arguments[1],atomically:true,encoding:.utf8)
    Thread.sleep(forTimeInterval:2400)
}
