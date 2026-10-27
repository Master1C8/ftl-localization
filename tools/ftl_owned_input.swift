// Explicitly owner-authorized fallback only. Never send input before the
// authorization, exact run/PID/hash/deadline gate and unique window checks.
import Foundation
import AppKit
import CoreGraphics
import ApplicationServices

func fail(_ message:String) -> Never {
    FileHandle.standardError.write(Data((message+"\n").utf8));exit(2)
}
let root="/Users/antonkrutov/Desktop/FTL"
let args=CommandLine.arguments
if args.count==2 && args[1]=="--describe" {
    print("FTL-only fallback: explicit authorization JSON; guarded task PID/window; client1280x720. Physical pointer input requires an actual system hit-test owned by this PID; physical keys require this PID active. No general typing or other app input.")
    exit(0)
}
guard args.count>=5 else { fail("No input sent: --authorization FILE --run RUN ACTION [X Y] required") }
guard args[1]=="--authorization",args[3]=="--run",args.count>=6 else { fail("No input sent: invalid explicit arguments") }
let authPath=args[2],run=URL(fileURLWithPath:args[4]).standardizedFileURL.path,action=args[5]
guard let data=FileManager.default.contents(atPath:authPath),
      let auth=(try? JSONSerialization.jsonObject(with:data)) as? [String:Any],
      auth["ownerApproved"] as? Bool==true,
      auth["task"] as? String=="FTL multilingual native QA",
      let allowed=auth["allowedRunRoot"] as? String,
      allowed==root+"/dist/validation/multilingual-integration-20261026",
      run.hasPrefix(allowed+"/") else { fail("No input sent: missing explicit owner authorization for this task/run") }
let keys:[String:CGKeyCode]=["escape":53,"1":18,"i":34,"o":31,"space":49]
guard ["click","hover","focus","activate"].contains(action)||keys[action] != nil else { fail("No input sent: action is outside the bounded capability set") }
var point:CGPoint?=nil
if action=="click"||action=="hover" {
    guard args.count==8,let x=Double(args[6]),let y=Double(args[7]),x.isFinite,y.isFinite,
          x>=0,x<1280,y>=0,y<720 else { fail("No input sent: client coordinate outside1280x720") }
    point=CGPoint(x:x,y:y)
}
let gate=Process();gate.executableURL=URL(fileURLWithPath:"/usr/bin/env")
gate.arguments=["python3","-B",run+"/frozen/check_multilingual_session.py","--run",run+"/native"]
let output=Pipe();gate.standardOutput=output;gate.standardError=Pipe()
do {try gate.run()}catch {fail("No input sent: cannot run independent session gate")}
gate.waitUntilExit()
let result=output.fileHandleForReading.readDataToEndOfFile()
guard gate.terminationStatus==0,
      let state=(try? JSONSerialization.jsonObject(with:result)) as? [String:Any],
      state["state"] as? String=="guarded-live",
      let pid=state["pid"] as? Int32 else {fail("No input sent: session/PID/hash/deadline gate rejected run")}
let inputTag=Int64(0x46544c000000)|Int64(pid)
let isolationPath=run+"/native/input-isolation.json"
if FileManager.default.fileExists(atPath:isolationPath) {
    guard let bytes=FileManager.default.contents(atPath:isolationPath),
          let isolation=(try? JSONSerialization.jsonObject(with:bytes)) as? [String:Any],
          isolation["pid"] as? Int32==pid,isolation["tag"] as? Int64==inputTag,
          isolation["active"] as? Bool==true,isolation["disabled"] as? Bool==false,
          let heartbeat=isolation["timestamp"] as? Double,Date().timeIntervalSince1970-heartbeat<2,
          let filterPid=isolation["filterPid"] as? Int32,kill(filterPid,0)==0 else {fail("No input sent: process-specific QA mouse isolation is not live")}
}
// CoreGraphics pointer/key delivery does not require an NSApplication instance.
// Creating AppKit's application object for every bounded input can stall before
// delivery in system appearance/window initialization. Focus alone needs AppKit.
if action=="focus" { _ = NSApplication.shared }
let windows=(CGWindowListCopyWindowInfo([.optionOnScreenOnly,.excludeDesktopElements],kCGNullWindowID) as? [[String:Any]] ?? []).filter {
    ($0[kCGWindowOwnerPID as String] as? Int32)==pid
      && ($0[kCGWindowLayer as String] as? Int)==0
      && ($0[kCGWindowName as String] as? String)=="FTL: Faster Than Light"
}
guard windows.count==1,
      let bounds=windows[0][kCGWindowBounds as String] as? [String:CGFloat],
      bounds["Width"]==1280,bounds["Height"]==748,
      let originX=bounds["X"],let originY=bounds["Y"] else {fail("No input sent: unique owned nominal FTL window not available")}
guard let windowID=windows[0][kCGWindowNumber as String] as? Int64 else {fail("No input sent: owned window number unavailable")}
func bindMouseToOwnedWindow(_ event:CGEvent) {
    event.setIntegerValueField(.eventSourceUserData,value:inputTag)
    event.setIntegerValueField(.mouseEventWindowUnderMousePointer,value:windowID)
    event.setIntegerValueField(.mouseEventWindowUnderMousePointerThatCanHandleThisEvent,value:windowID)
}
func ownedWindowAt(_ location:CGPoint) -> Bool {
    guard CGRect(x:originX,y:originY,width:1280,height:748).contains(location) else {return false}
    // The Dock publishes a screen-sized layer20 window, and CUA draws a
    // noninteractive cursor overlay. Bounds/z-order alone falsely reject an
    // unobscured FTL point. Ask the system's actual accessibility hit-test;
    // never click through an interactive window owned by another process.
    var element:AXUIElement?
    guard AXUIElementCopyElementAtPosition(AXUIElementCreateSystemWide(),Float(location.x),Float(location.y),&element) == .success,
          let target=element else {return false}
    var hitPID:pid_t=0
    return AXUIElementGetPid(target,&hitPID) == .success && hitPID==pid
}
func pointOwnershipDiagnostic(_ location:CGPoint) -> String {
    var element:AXUIElement?
    let status=AXUIElementCopyElementAtPosition(AXUIElementCreateSystemWide(),Float(location.x),Float(location.y),&element)
    var hitPID:pid_t=0
    if let target=element {_ = AXUIElementGetPid(target,&hitPID)}
    let front=NSWorkspace.shared.frontmostApplication?.processIdentifier ?? 0
    return "point=\(location) hitStatus=\(status.rawValue) hitPID=\(hitPID) expectedPID=\(pid) frontmostPID=\(front) active=\(NSRunningApplication(processIdentifier:pid)?.isActive ?? false) physical=\(String(describing:CGEvent(source:nil)?.location))"
}
@discardableResult func verifiedFocus() -> Bool {
    guard let app=NSRunningApplication(processIdentifier:pid),app.bundleIdentifier=="com.example.FTL" else {fail("No input sent: test application identity changed")}
    let recovered = !app.isActive
    if recovered {
        let accepted=app.activate(options:[.activateIgnoringOtherApps])
        let deadline=Date().addingTimeInterval(2)
        while !app.isActive && Date()<deadline {RunLoop.current.run(until:Date().addingTimeInterval(0.02))}
        print("Exact-PID focus recovery accepted=\(accepted) active=\(app.isActive)")
    }
    guard app.isActive else {fail("No input sent: exact test PID could not regain focus")}
    let current=(CGWindowListCopyWindowInfo([.optionOnScreenOnly,.excludeDesktopElements],kCGNullWindowID) as? [[String:Any]] ?? []).first{($0[kCGWindowNumber as String] as? Int64)==windowID && ($0[kCGWindowOwnerPID as String] as? Int32)==pid}
    guard let b=current?[kCGWindowBounds as String] as? [String:CGFloat],b["X"]==originX,b["Y"]==originY,b["Width"]==1280,b["Height"]==748 else {fail("No input sent: owned window moved during focus recovery; observe it again")}
    return recovered
}
guard CGPreflightPostEventAccess() else {fail("No input sent: macOS event-posting permission is unavailable; no permission prompt was requested")}
func frame() -> UInt64? {
    guard let data=FileManager.default.contents(atPath:run+"/native/scene-state.json"),
          let value=(try? JSONSerialization.jsonObject(with:data)) as? [String:Any],
          (value["pid"] as? Int32)==pid else {return nil}
    return value["frame"] as? UInt64
}
func moveAndVerify(_ event:CGEvent,_ location:CGPoint) {
    event.timestamp=DispatchTime.now().uptimeNanoseconds
    event.post(tap:.cghidEventTap)
    let deadline=Date().addingTimeInterval(1)
    while Date()<deadline {
        if let p=CGEvent(source:nil)?.location,abs(p.x-location.x)<1,abs(p.y-location.y)<1 {
            guard ownedWindowAt(location) else {fail("No button sent: target lost interactive ownership after physical move")}
            guard let before=frame() else {fail("No button sent: native movement observation missing")}
            let observed=Date().addingTimeInterval(1.6)
            while Date()<observed {
                if let during=frame(),during>before+2 {return}
                Thread.sleep(forTimeInterval:0.02)
            }
            fail("No button sent: native frame did not advance after physical movement")
        }
        Thread.sleep(forTimeInterval:0.02)
    }
    let actual=CGEvent(source:nil)?.location
    fail("No button sent: physical pointer did not reach the verified FTL point; expected=\(location) actual=\(String(describing:actual)) active=\(NSRunningApplication(processIdentifier:pid)?.isActive ?? false) frame=\(String(describing:frame()))")
}
func placeNativePointer(_ client:CGPoint) {
    // FTL's SIL backend has two input modes. In grabbed mode it ignores
    // absolute coordinates and adds NSEvent.deltaX/deltaY to _mouse_pos.
    // Two clamped negative moves also consume its just_grabbed first-event
    // discard. Then a relative move from the known origin places the cursor.
    // In absolute mode the final event's location places it normally. Every
    // event is posted only to the exact verified test PID/window.
    let steps:[(CGPoint,Int64,Int64)]=[(CGPoint(x:0,y:0),-4096,-4096),(CGPoint(x:0,y:0),-4096,-4096),(client,Int64(client.x.rounded()),Int64(client.y.rounded()))]
    for (point,dx,dy) in steps {
        guard let before=frame(),let move=CGEvent(mouseEventSource:nil,mouseType:.mouseMoved,mouseCursorPosition:CGPoint(x:originX+point.x,y:originY+28+point.y),mouseButton:.left) else {fail("No button sent: bounded native pointer event unavailable")}
        bindMouseToOwnedWindow(move)
        move.setIntegerValueField(.mouseEventDeltaX,value:dx)
        move.setIntegerValueField(.mouseEventDeltaY,value:dy)
        move.timestamp=DispatchTime.now().uptimeNanoseconds
        move.postToPid(pid)
        let deadline=Date().addingTimeInterval(1.6)
        var observed=false
        while Date()<deadline {
            if let during=frame(),during>before+2 {observed=true;break}
            Thread.sleep(forTimeInterval:0.02)
        }
        guard observed else {fail("No button sent: native pointer event did not span an observed frame")}
    }
}
func holdAcrossNativeFrame(_ down:CGEvent,_ up:CGEvent) {
    guard let before=frame() else {fail("No input sent: native frame observation missing")}
    // Targeted client buttons bypass macOS's inactive-window first-click
    // activation discard. The physical pointer has separately reached the
    // owned point and survived a completed native frame before this event.
    let targetClient = action == "click"
    down.timestamp=DispatchTime.now().uptimeNanoseconds
    if targetClient {
        if verifiedFocus() {
            guard ownedWindowAt(down.location),let move=CGEvent(mouseEventSource:nil,mouseType:.mouseMoved,mouseCursorPosition:down.location,mouseButton:.left) else {fail("No button sent: recovered point is not owned by test FTL")}
            bindMouseToOwnedWindow(move);moveAndVerify(move,down.location)
            placeNativePointer(CGPoint(x:down.location.x-originX,y:down.location.y-originY-28))
        }
        // AppKit's application status is run-loop updated. Native pointer
        // placement waits for game frames; refresh status before the final
        // foreground/AX guard rather than trusting its earlier cached value.
        RunLoop.current.run(until:Date().addingTimeInterval(0.02))
        guard ownedWindowAt(down.location),NSRunningApplication(processIdentifier:pid)?.isActive==true else {fail("No button sent: verified test FTL lost active point ownership; "+pointOwnershipDiagnostic(down.location))}
        down.post(tap:.cgSessionEventTap)
    } else {down.post(tap:.cghidEventTap)}
    let started=Date(),deadline=Date().addingTimeInterval(1.6)
    var during=before
    while Date()<deadline {
        during=frame() ?? before
        if during>before+2 && Date().timeIntervalSince(started)>=0.3 {break}
        Thread.sleep(forTimeInterval:0.02)
    }
    // Release even when a frame stalls; never leave a synthetic button held.
    up.timestamp=DispatchTime.now().uptimeNanoseconds
    if NSRunningApplication(processIdentifier:pid)?.isActive != true {
        // A focus change during the hold must not deliver its release to an
        // unrelated application. Release only the exact task-owned process.
        up.postToPid(pid)
    } else if targetClient {up.post(tap:.cgSessionEventTap)} else {up.post(tap:.cghidEventTap)}
    print("Native input delivery pid=\(pid) active=\(NSRunningApplication(processIdentifier:pid)?.isActive ?? false) targetClient=\(targetClient) frameBefore=\(before) frameDuringPress=\(during) physicalPointer=\(String(describing:CGEvent(source:nil)?.location))")
    guard during>before+2 else {fail("Native frame did not advance during held input; release sent, inspect the exact run")}
}
if action=="activate" {
    // A physical titlebar click can request normal macOS activation. It is
    // permitted only when the first onscreen window at that point is this exact
    // guarded FTL window. Occlusion by any other app rejects before event creation.
    let candidates=stride(from:128,through:1152,by:32).map{CGPoint(x:originX+CGFloat($0),y:originY+14)}
    guard let location=candidates.first(where:ownedWindowAt) else {fail("No input sent: no unoccluded verified FTL titlebar activation point")}
    guard let down=CGEvent(mouseEventSource:nil,mouseType:.leftMouseDown,mouseCursorPosition:location,mouseButton:.left),
          let up=CGEvent(mouseEventSource:nil,mouseType:.leftMouseUp,mouseCursorPosition:location,mouseButton:.left) else {fail("No input sent: activation click creation failed")}
    down.setIntegerValueField(.mouseEventClickState,value:1);up.setIntegerValueField(.mouseEventClickState,value:1)
    bindMouseToOwnedWindow(down);bindMouseToOwnedWindow(up)
    guard let move=CGEvent(mouseEventSource:nil,mouseType:.mouseMoved,mouseCursorPosition:location,mouseButton:.left) else {fail("No input sent: activation pointer creation failed")}
    bindMouseToOwnedWindow(move);moveAndVerify(move,location)
    holdAcrossNativeFrame(down,up)
} else if action=="focus" {
    guard let app=NSRunningApplication(processIdentifier:pid),app.bundleIdentifier=="com.example.FTL" else {fail("No input sent: app identity mismatch")}
    let accepted=app.activate(options:[])
    // Activation is a request. Pump this helper's run loop so its immediate exit
    // cannot be mistaken for a verified native focus transition.
    let deadline=Date().addingTimeInterval(2)
    while !app.isActive && Date()<deadline {
        RunLoop.current.run(until:Date().addingTimeInterval(0.05))
    }
    print("Activation request accepted=\(accepted), verifiedTargetActive=\(app.isActive)")
    guard app.isActive else {fail("Focus request did not activate the verified test app; no click/key sent")}
} else if let key=keys[action] {
    verifiedFocus()
    guard let app=NSRunningApplication(processIdentifier:pid),app.isActive else {fail("No input sent: verified test FTL is not the active application")}
    guard let down=CGEvent(keyboardEventSource:nil,virtualKey:key,keyDown:true),
          let up=CGEvent(keyboardEventSource:nil,virtualKey:key,keyDown:false) else {fail("No input sent: key event creation failed")}
    holdAcrossNativeFrame(down,up)
} else if let client=point {
    verifiedFocus()
    let location=CGPoint(x:originX+client.x,y:originY+28+client.y)
    guard let move=CGEvent(mouseEventSource:nil,mouseType:.mouseMoved,mouseCursorPosition:location,mouseButton:.left) else {fail("No input sent: pointer event creation failed")}
    bindMouseToOwnedWindow(move)
    if action=="hover" {
        guard ownedWindowAt(location) else {fail("No input sent: hover point is not interactively owned by verified test FTL")}
        moveAndVerify(move,location)
        placeNativePointer(client)
    }
    else {
        guard ownedWindowAt(location) else {fail("No input sent: click point is occluded by a different window")}
        guard let down=CGEvent(mouseEventSource:nil,mouseType:.leftMouseDown,mouseCursorPosition:location,mouseButton:.left),
              let up=CGEvent(mouseEventSource:nil,mouseType:.leftMouseUp,mouseCursorPosition:location,mouseButton:.left) else {fail("No input sent: pointer event creation failed")}
        down.setIntegerValueField(.mouseEventClickState,value:1)
        up.setIntegerValueField(.mouseEventClickState,value:1)
        bindMouseToOwnedWindow(down);bindMouseToOwnedWindow(up)
        // Native SDL polls the physical pointer. A target-only move followed
        // by a physical button event clicks the previous physical location.
        moveAndVerify(move,location)
        placeNativePointer(client)
        holdAcrossNativeFrame(down,up)
    }
}
print("Input dispatched to verified task PID \(pid): \(action). Delivery and next UI state require independent verification.")
