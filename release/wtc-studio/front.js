// Keep Harness visible throughout. MATLAB owns and raises its own figures.
ObjC.import('AppKit')
function run(argv){
 const ui=$.NSRunningApplication.runningApplicationWithProcessIdentifier(Number(argv[1]))
 if(argv[0]==='chat') ui.activateWithOptions($.NSApplicationActivateIgnoringOtherApps)
}
