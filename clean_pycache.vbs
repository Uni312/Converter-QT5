Option Explicit

Dim fso, root, count
Set fso = CreateObject("Scripting.FileSystemObject")

If WScript.Arguments.Count > 0 Then
    root = WScript.Arguments(0)
Else
    root = fso.GetParentFolderName(WScript.ScriptFullName)
End If

If Not fso.FolderExists(root) Then
    WScript.Echo "目录不存在: " & root
    WScript.Quit 1
End If

count = 0
CleanFolder fso.GetFolder(root)

WScript.Echo ""
WScript.Echo "共删除 " & count & " 个 __pycache__ 目录"

Sub CleanFolder(folder)
    Dim sub_, subFolder, subSub
    ' 先递归子目录，再删自己，避免边遍历边删
    For Each sub_ In folder.SubFolders
        Set subFolder = sub_
        If LCase(subFolder.Name) = "__pycache__" Then
            On Error Resume Next
            fso.DeleteFolder subFolder.Path, True
            If Err.Number = 0 Then
                WScript.Echo "已删除: " & subFolder.Path
                count = count + 1
            Else
                WScript.Echo "删除失败: " & subFolder.Path & " -> " & Err.Description
                Err.Clear
            End If
            On Error GoTo 0
        Else
            CleanFolder subFolder
        End If
    Next
End Sub