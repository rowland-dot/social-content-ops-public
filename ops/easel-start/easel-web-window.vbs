' Runs the Easel web workspace with no window, so it takes no space on the taskbar (owner's request, 2026-11-14).
' easel-start.sh opens this file through explorer.exe, because a process started straight from Claude's shell call is closed when the call ends.
' bash -i so nvm loads Node. The server's output goes to /tmp/easel-web.log inside WSL: read it when the workspace does not answer.
Set fso = CreateObject("Scripting.FileSystemObject")
root = fso.GetParentFolderName(fso.GetParentFolderName(fso.GetParentFolderName(WScript.ScriptFullName)))
CreateObject("WScript.Shell").Run "wsl.exe -d Ubuntu --cd """ & root & """ -- bash -ic "".venv/bin/easel web --port 7860 >> /tmp/easel-web.log 2>&1""", 0, False
