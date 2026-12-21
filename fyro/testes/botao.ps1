param([int]$Id,[string]$Saida)
Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes,System.Drawing
Add-Type @"
using System;using System.Runtime.InteropServices;
public class W{[DllImport("user32.dll")]public static extern bool PrintWindow(IntPtr h,IntPtr d,uint f);
[DllImport("user32.dll")]public static extern bool GetWindowRect(IntPtr h,out R r);[DllImport("user32.dll")]public static extern bool ScreenToClient(IntPtr h,ref P p);[DllImport("user32.dll")]public static extern bool PostMessage(IntPtr h,uint m,IntPtr w,IntPtr l);public struct P{public int X,Y;}public struct R{public int L,T,Ri,B;}}
"@
$A=[System.Windows.Automation.AutomationElement]
$c=New-Object System.Windows.Automation.PropertyCondition($A::ProcessIdProperty,$Id)
$w=$A::RootElement.FindFirst('Children',$c)
"janela: " + $w.Current.Name
$b=New-Object System.Windows.Automation.PropertyCondition($A::ControlTypeProperty,[System.Windows.Automation.ControlType]::Button)
$todos=$w.FindAll('Descendants',$b)
($todos | % { $_.Current.Name }) -join ' | '
$alvo=$todos | ? { $_.Current.Name -like 'Fyro*' } | select -First 1
if($alvo){ $q=$alvo.Current.BoundingRectangle; $hw=[IntPtr]$w.Current.NativeWindowHandle
$pt=New-Object W+P; $pt.X=[int]($q.X+$q.Width/2); $pt.Y=[int]($q.Y+$q.Height/2); [void][W]::ScreenToClient($hw,[ref]$pt)
$l=[IntPtr](($pt.Y -shl 16) -bor $pt.X)
[void][W]::PostMessage($hw,0x200,[IntPtr]0,$l); Start-Sleep -m 200; [void][W]::PostMessage($hw,0x201,[IntPtr]1,$l); Start-Sleep -m 80; [void][W]::PostMessage($hw,0x202,[IntPtr]0,$l); "clicado" }
Start-Sleep 4
$h=[IntPtr]$w.Current.NativeWindowHandle; $r=New-Object W+R; [void][W]::GetWindowRect($h,[ref]$r)
$bmp=New-Object Drawing.Bitmap(($r.Ri-$r.L),($r.B-$r.T)); $g=[Drawing.Graphics]::FromImage($bmp); $d=$g.GetHdc()
[void][W]::PrintWindow($h,$d,2); $g.ReleaseHdc($d); $bmp.Save($Saida)
