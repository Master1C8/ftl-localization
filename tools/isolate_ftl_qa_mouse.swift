// Reversible mouse isolation for the exact owner-authorized test FTL PID.
// This is a process-specific tap, never a system-wide event filter. No keys
// are observed or filtered; mouse events destined for other apps are untouched.
import Foundation
import CoreGraphics
import Darwin

func fail(_ value:String)->Never {fputs(value+"\n",stderr);exit(2)}
let args=CommandLine.arguments
guard args.count==3,args[1]=="--run" else {fail("Explicit owned run required")}
let run=URL(fileURLWithPath:args[2]).standardizedFileURL
let root="/Users/antonkrutov/Desktop/FTL"
guard run.path.hasPrefix(root+"/dist/validation/multilingual-integration-20261026/") else {fail("Not an owned test run")}
let authURL=URL(fileURLWithPath:root+"/dist/validation/multilingual-integration-20261026/coregraphics-owner-authorization.json")
guard let data=try? Data(contentsOf:authURL),let auth=(try? JSONSerialization.jsonObject(with:data)) as? [String:Any],auth["ownerApproved"] as? Bool==true,auth["task"] as? String=="FTL multilingual native QA" else {fail("No explicit FTL-only owner authorization")}
let gate=Process();gate.executableURL=URL(fileURLWithPath:"/usr/bin/env")
gate.arguments=["python3","-B",run.path+"/frozen/check_multilingual_session.py","--run",run.path+"/native"]
let pipe=Pipe(),gateErrors=Pipe();gate.standardOutput=pipe;gate.standardError=gateErrors;try gate.run();gate.waitUntilExit()
let gateBytes=pipe.fileHandleForReading.readDataToEndOfFile()
let gateErrorText=String(data:gateErrors.fileHandleForReading.readDataToEndOfFile(),encoding:.utf8) ?? "unreadable gate stderr"
guard gate.terminationStatus==0,let state=(try? JSONSerialization.jsonObject(with:gateBytes)) as? [String:Any],state["state"] as? String=="guarded-live",let pid=state["pid"] as? Int32,let remaining=state["remainingSeconds"] as? Double else {fail("Owned live PID/hash/deadline gate rejected run: exit=\(gate.terminationStatus) stderr=\(gateErrorText.prefix(4000)) stdout=\((String(data:gateBytes,encoding:.utf8) ?? "unreadable").prefix(1000))")}
guard CGPreflightListenEventAccess(),CGPreflightPostEventAccess() else {fail("Existing CoreGraphics permissions insufficient; no permission prompt requested")}
let tag=Int64(0x46544c000000)|Int64(pid)
let output=run.appendingPathComponent("native/input-isolation.json")
let deadline=Date().addingTimeInterval(remaining-5)
var passed=0,dropped=0,disabled=false
func write(_ active:Bool) {
    let row:[String:Any]=["pid":pid,"filterPid":getpid(),"tag":tag,"active":active,"passed":passed,"dropped":dropped,"disabled":disabled,"timestamp":Date().timeIntervalSince1970,"scope":"Only mouse events routed to this exact QA FTL process; no keys or other apps"]
    if let bytes=try? JSONSerialization.data(withJSONObject:row,options:.sortedKeys) {try? bytes.write(to:output,options:.atomic)}
}
let callback:CGEventTapCallBack={_,type,event,_ in
    if type == .tapDisabledByTimeout || type == .tapDisabledByUserInput {disabled=true;return Unmanaged.passUnretained(event)}
    if event.getIntegerValueField(.eventSourceUserData)==tag {passed+=1;return Unmanaged.passUnretained(event)}
    dropped+=1;return nil
}
var mask:CGEventMask=0
for type:CGEventType in [.mouseMoved,.leftMouseDown,.leftMouseUp,.leftMouseDragged,.rightMouseDown,.rightMouseUp,.rightMouseDragged,.otherMouseDown,.otherMouseUp,.otherMouseDragged,.scrollWheel] {mask |= UInt64(1)<<type.rawValue}
guard let tap=CGEvent.tapCreateForPid(pid:pid,place:.headInsertEventTap,options:.defaultTap,eventsOfInterest:mask,callback:callback,userInfo:nil) else {fail("PID-specific mouse tap unavailable; no global fallback")}
let source=CFMachPortCreateRunLoopSource(kCFAllocatorDefault,tap,0)
CFRunLoopAddSource(CFRunLoopGetCurrent(),source,.commonModes)
write(true)
var last=Date.distantPast
while Date()<deadline && !disabled && kill(pid,0)==0 && !FileManager.default.fileExists(atPath:run.path+"/native/restoration.json") {
    CFRunLoopRunInMode(.defaultMode,0.1,false)
    if Date().timeIntervalSince(last)>0.5 {write(true);last=Date()}
}
CFMachPortInvalidate(tap);write(false)
if disabled {exit(3)}
