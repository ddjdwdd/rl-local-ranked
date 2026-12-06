# Drive the Rocket League window: rl_win.ps1 shot <file> | click <x> <y> [dbl]   (x,y = pixels inside the window image, as in the saved screenshots)
param([string]$Cmd, [string]$P1, [string]$P2, [string]$P3)
Add-Type -AssemblyName System.Windows.Forms,System.Drawing
Add-Type @"
using System;using System.Runtime.InteropServices;
public class RLW{
 [DllImport("user32.dll")]public static extern bool GetWindowRect(IntPtr h,out R r);
 [DllImport("user32.dll")]public static extern bool SetForegroundWindow(IntPtr h);
 [DllImport("user32.dll")]public static extern bool SetCursorPos(int x,int y);
 [DllImport("user32.dll")]public static extern void mouse_event(uint f,uint x,uint y,uint d,UIntPtr e);
 [StructLayout(LayoutKind.Sequential)]public struct R{public int L,T,Rt,B;}}
"@
$p = Get-Process RocketLeague; $h = $p.MainWindowHandle
[RLW]::SetForegroundWindow($h) | Out-Null; Start-Sleep -Milliseconds 300
$r = New-Object RLW+R; [RLW]::GetWindowRect($h, [ref]$r) | Out-Null
if ($Cmd -eq 'shot') {
  $bmp = New-Object Drawing.Bitmap ($r.Rt-$r.L), ($r.B-$r.T); [Drawing.Graphics]::FromImage($bmp).CopyFromScreen($r.L,$r.T,0,0,$bmp.Size); $bmp.Save($P1); "saved $P1 ($($bmp.Width)x$($bmp.Height))"
} elseif ($Cmd -eq 'click') {
  $x = $r.L + [int]$P1; $y = $r.T + [int]$P2
  [RLW]::SetCursorPos($x,$y) | Out-Null; Start-Sleep -Milliseconds 150
  [RLW]::mouse_event(2,0,0,0,[UIntPtr]::Zero); Start-Sleep -Milliseconds 80; [RLW]::mouse_event(4,0,0,0,[UIntPtr]::Zero)
  if ($P3 -eq 'dbl') { Start-Sleep -Milliseconds 120; [RLW]::mouse_event(2,0,0,0,[UIntPtr]::Zero); Start-Sleep -Milliseconds 80; [RLW]::mouse_event(4,0,0,0,[UIntPtr]::Zero) }
  "clicked $x,$y"
}
