// App activation only. No keystrokes, coordinate-based clicks or System Events.
ObjC.import('AppKit')
function run(argv){
 const app = n=>$.NSRunningApplication.runningApplicationWithProcessIdentifier(Number(n))
 const ui=app(argv[1])
 if(argv[0]==='chat'){
  ui.unhide
  ui.activateWithOptions($.NSApplicationActivateIgnoringOtherApps)
 } else {
  ui.hide
  const ml=app(argv[2])
  try { ml.activateWithOptions($.NSApplicationActivateIgnoringOtherApps) } catch(e) { }
 }
}
