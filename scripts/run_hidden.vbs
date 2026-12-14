' Run a .cmd without a console window: wscript run_hidden.vbs "C:\path\to\script.cmd"
CreateObject("WScript.Shell").Run """" & WScript.Arguments(0) & """", 0, True
