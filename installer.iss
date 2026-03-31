; Inno Setup Script for KidsClip AutoEditor
; Download Inno Setup from https://jrsoftware.org/isinfo.php

[Setup]
AppName=KidsClip AutoEditor
AppVersion=1.0.0
AppPublisher=SPINAI
AppPublisherURL=mailto:spinaiceo@gmail.com
AppSupportURL=mailto:spinaiceo@gmail.com
DefaultDirName={autopf}\KidsClipAutoEditor
DefaultGroupName=KidsClip AutoEditor
OutputDir=installer_output
OutputBaseFilename=KidsClipAutoEditor_Setup_v1.0
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest
SetupIconFile=assets\icon.ico
UninstallDisplayIcon={app}\KidsClipAutoEditor.exe

[Languages]
Name: "korean"; MessagesFile: "compiler:Languages\Korean.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
; Main application files (from PyInstaller dist)
Source: "dist\KidsClipAutoEditor\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\KidsClip AutoEditor"; Filename: "{app}\KidsClipAutoEditor.exe"
Name: "{group}\{cm:UninstallProgram,KidsClip AutoEditor}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\KidsClip AutoEditor"; Filename: "{app}\KidsClipAutoEditor.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\KidsClipAutoEditor.exe"; Description: "KidsClip AutoEditor 실행"; Flags: nowait postinstall skipifsilent
