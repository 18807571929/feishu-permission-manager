' 静默启动 autofill.py（不弹黑窗）
Set WshShell = CreateObject("WScript.Shell")
WshShell.Run "python """ & CreateObject("Scripting.FileSystemObject").GetParentFolderName(WScript.ScriptFullName) & "\autofill.py""", 0, False
